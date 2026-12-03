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
 * - 弱项目稀释可信度——按 JD 相关性从主稿已有项目里最多挑 4 个，不全列。
 */
class ResumeTailor(
    private val client: AiClient? = null,
    private val endpoint: AiConfig? = null,
    private val templates: JdTemplates = JdTemplates.DEFAULT,
) {

    /**
     * 生成定制简历 md 底稿。
     *
     * @param rawJdText JD 的**原文**（截图 OCR / PDF 识别 / 手打粘贴的完整文本）。
     *   必须原样发给 AI：结构化字段是规则解析出来的，只保留职位/薪资/技能这些碎片，
     *   JD 真正的要求、加分项、业务背景往往只在原文里，解析不出就等于没告诉 AI。
     */
    fun tailor(
        jd: JdFields,
        profile: UserProfile,
        resumeMainMd: String,
        intent: String? = null,
        rawJdText: String? = null,
    ): String {
        val client = client ?: throw IllegalStateException("AI 客户端未配置")
        val endpoint = endpoint?.takeIf { it.apiKey.isNotBlank() }
            ?: throw IllegalStateException("API Key 未配置")
        val corpus = (listOf(jd.jdText, jd.title, jd.company).filterNotNull() + jd.skills).joinToString("\n")
        val direction = DirectionDetector.detect(corpus)

        // system 提示词来自 templates.json（设置页可编辑），支持 {{name}}/{{position}} 等占位符
        val system = JdTemplateRender.prompt(templates.resumeAiSystem, jd, profile, direction, null)

        // 原文优先：有原文就整段发过去，解析出的 jdText 只是其中一段，拿它当唯一来源会丢信息
        val jdBody = rawJdText?.takeIf { it.isNotBlank() } ?: jd.jdText

        val user = buildString {
            appendLine("【JD 信息】")
            appendLine("公司：${jd.company ?: "未知"}；岗位：${jd.title ?: "未知"}；薪资：${jd.salary ?: "未写"}")
            appendLine("方向判定：$direction")
            jd.skills.takeIf { it.isNotEmpty() }?.let { appendLine("技能标签：${it.joinToString("、")}") }
            jdBody?.let {
                appendLine()
                appendLine("【JD 原文】")
                appendLine("下面这段是从截图/PDF 里识别（OCR）出来的文本，可能有错字、漏字、断行错乱或串行；")
                appendLine("请按语义理解其本意，不要因为个别错别字误判要求。")
                appendLine("===== 原文开始 =====")
                appendLine(it.trim())
                appendLine("===== 原文结束 =====")
            }
            intent?.takeIf { it.isNotBlank() }?.let { appendLine("补充定制要求：$it") }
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
