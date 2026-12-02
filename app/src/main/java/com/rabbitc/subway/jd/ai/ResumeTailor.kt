package com.rabbitc.subway.jd.ai

import com.rabbitc.subway.jd.parse.AiConfig
import com.rabbitc.subway.jd.parse.DirectionDetector
import com.rabbitc.subway.jd.parse.JdFields
import com.rabbitc.subway.jd.parse.JdTemplateRender
import com.rabbitc.subway.jd.parse.JdTemplates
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
    private val templates: JdTemplates = JdTemplates.DEFAULT,
) {

    /** 生成定制简历 md 底稿。 */
    fun tailor(jd: JdFields, profile: UserProfile, resumeMainMd: String, intent: String? = null): String {
        val client = client ?: throw IllegalStateException("AI 客户端未配置")
        val endpoint = endpoint?.takeIf { it.apiKey.isNotBlank() }
            ?: throw IllegalStateException("API Key 未配置")
        val corpus = (listOf(jd.jdText, jd.title, jd.company).filterNotNull() + jd.skills).joinToString("\n")
        val direction = DirectionDetector.detect(corpus)

        // system 提示词来自 templates.json（设置页可编辑），支持 {{name}}/{{position}} 等占位符
        val system = JdTemplateRender.prompt(templates.resumeAiSystem, jd, profile, direction, null)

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
