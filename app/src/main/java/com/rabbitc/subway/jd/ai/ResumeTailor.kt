package com.rabbitc.subway.jd.ai

import com.rabbitc.subway.jd.parse.AiConfig
import com.rabbitc.subway.jd.parse.DirectionDetector
import com.rabbitc.subway.jd.parse.JdFields
import com.rabbitc.subway.jd.parse.UserProfile

/**
 * 结构化 md 简历定制：以主稿（md2resume 格式）为基线，按 JD 产出定制底稿。
 *
 * 硬约束来自 boss-agent-cli AGENTS.md：
 * - 数字全部来自主稿，不编；
 * - 严格两页可容纳的量（约 90 行 md）；
 * - 弱项目稀释可信度——按 JD 相关性挑 1~3 个项目，不全列。
 */
class ResumeTailor(
    private val client: AiClient? = null,
    private val endpoint: AiConfig? = null,
) {

    /** 生成定制简历 md 底稿。 */
    fun tailor(jd: JdFields, profile: UserProfile, resumeMainMd: String, intent: String? = null): String {
        val client = client ?: throw IllegalStateException("AI 客户端未配置")
        val endpoint = endpoint?.takeIf { it.apiKey.isNotBlank() }
            ?: throw IllegalStateException("API Key 未配置")
        val corpus = (listOf(jd.jdText, jd.title, jd.company).filterNotNull() + jd.skills).joinToString("\n")
        val direction = DirectionDetector.detect(corpus)

        val system = """
            你是简历定制助手。输入是一份真实主简历 md 与一个 JD，输出针对该 JD 的定制简历底稿 md。
            硬约束：
            1. 数字、经历、项目细节一律来自主简历，禁止编造或夸大；
            2. 保持 md2resume 输入格式：头部字段（# 姓名 / intention: / phone: / email: / major: / education: / github: / theme: / version:）+ ## 二级标题段落（个人优势/公司项目/个人项目/工作经历/教育经历），条目「### 标题 | 起始 | 结束」；
            3. 「个人优势」按与 JD 的相关度重排并微调措辞（不得改数字），首条必须直击 JD 核心要求；
            4. 项目按相关性挑 1~3 个，弱相关的删除——简历上多一个弱项目会稀释主项目可信度；
            5. 「技能标签」按 JD 关键词调整顺序（仍然只用主简历里出现过的技能）；
            6. intention 行写本次 JD 的目标岗位；version 行注明「定制版（岗位名）」；
            7. 总量控制在两页 A4 可排下的规模（md 正文不超过 90 行）。
            只输出 md 正文，不要任何解释。
        """.trimIndent()

        val user = buildString {
            appendLine("【JD 信息】")
            appendLine("公司：${jd.company ?: "未知"}；岗位：${jd.title ?: "未知"}；薪资：${jd.salary ?: "未写"}")
            appendLine("方向判定：$direction")
            jd.skills.takeIf { it.isNotEmpty() }?.let { appendLine("技能标签：${it.joinToString("、")}") }
            jd.jdText?.let { appendLine("JD 正文：\n$it") }
            intent?.let { appendLine("补充定制要求：$it") }
            appendLine()
            appendLine("【偏好行业】${profile.preferredIndustries.joinToString("、")}")
            appendLine("【偏好标签】${profile.preferredTags.joinToString("、")}")
            appendLine()
            appendLine("【主简历 md】")
            append(resumeMainMd)
        }
        return client.complete(endpoint, listOf(
            AiClient.Message("system", system),
            AiClient.Message("user", user),
        )).trim()
    }
}
