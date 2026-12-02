package com.rabbitc.subway.jd.ai

import com.rabbitc.subway.jd.parse.AiConfig
import com.rabbitc.subway.jd.parse.DirectionDetector
import com.rabbitc.subway.jd.parse.JdFields
import com.rabbitc.subway.jd.parse.UserProfile

/**
 * 招呼语生成：AI 主路径（DeepSeek）+ 模板降级（对齐 boss-agent-cli build_greeting）。
 *
 * AI 版会把「个人信息配置」（项目集/优势/期望）附进 prompt，按 JD 方向挑事实，
 * 输出格式同模板口径：第一段自我介绍 + 两段项目事实 + 结尾动作，附短版。
 */
class GreetingGenerator(
    private val client: AiClient? = null,
    private val endpoint: AiConfig? = null,
) {

    data class Result(val text: String, val source: String, val direction: String)

    fun generate(jd: JdFields, profile: UserProfile, location: String? = null): Result {
        val corpus = (listOf(jd.jdText, jd.title, jd.company).filterNotNull() + jd.skills).joinToString("\n")
        val direction = DirectionDetector.detect(corpus)
        val ai = runCatching { aiGreeting(jd, profile, direction, location) }.getOrNull()
        if (!ai.isNullOrBlank()) return Result(ai, "ai", direction)
        return Result(templateGreeting(jd, profile, direction, location), "template", direction)
    }

    // ---------------- AI ----------------
    private fun aiGreeting(jd: JdFields, profile: UserProfile, direction: String, location: String?): String? {
        val client = client ?: return null
        val ep = endpoint?.takeIf { it.apiKey.isNotBlank() } ?: return null
        val facts = profile.directionFacts[direction] ?: profile.directionFacts["general"] ?: emptyList()
        val closing = profile.directionClosing[direction] ?: profile.directionClosing["general"].orEmpty()
        val projects = profile.projects.filter { p ->
            p.tags.any { tag -> DirectionDetector.detail(jd.jdText ?: "").keys.any { tag.contains(it, true) } } ||
                (jd.jdText?.contains(p.name, ignoreCase = true) == true)
        }.ifEmpty { profile.projects.take(2) }

        val system = """
            你是求职招呼语写手。要求：
            1. 只使用给出的真实事实与数字，禁止编造任何经历、数字、技术细节；
            2. 招呼语结构（与参考格式一致）：第一段自我介绍（姓名/学历届别/投递岗位），第二、三段各一个带数字的项目事实（从事实素材里挑与 JD 最相关的），结尾一句动作（约面试时间）；
            3. 语气自然口语化，每段 1-2 句，不要空洞形容词，不要出现「贵公司」这类客套堆砌；
            4. 用简体中文，总长不超过 220 字；
            5. 输出后另起一行加「---」，再给一个只含前两段的短版（时间原因可只发前两段）。
        """.trimIndent()

        val user = buildString {
            appendLine("【岗位信息】")
            appendLine("公司：${jd.company ?: "未知"}")
            appendLine("岗位：${jd.title ?: "未知"}${if (location.isNullOrBlank()) "" else "（$location）"}")
            appendLine("薪资：${jd.salary ?: "未写"}；经验：${jd.experience ?: "未写"}；学历：${jd.education ?: "未写"}")
            jd.jdText?.let { appendLine("【JD 正文】\n$it") }
            if (jd.skills.isNotEmpty()) appendLine("【技能标签】${jd.skills.joinToString("、")}")
            appendLine()
            appendLine("【我的信息】${profile.name}，${profile.graduationYear} 届 ${profile.major} ${profile.degree}")
            appendLine("【方向素材（$direction）】")
            facts.forEach { appendLine("- $it") }
            if (projects != facts && projects.isNotEmpty()) {
                appendLine("【候选项目集】")
                projects.forEach { p ->
                    appendLine("- ${p.name}：${p.points.joinToString("；")}")
                }
            }
            appendLine("【结尾参考】$closing")
            appendLine("请生成招呼语。")
        }
        return client.complete(ep, listOf(
            AiClient.Message("system", system),
            AiClient.Message("user", user),
        )).trim()
    }

    // ---------------- 模板降级（boss-agent-cli build_greeting 口径）----------------
    fun templateGreeting(jd: JdFields, profile: UserProfile, direction: String, location: String?): String {
        val facts = profile.directionFacts[direction] ?: profile.directionFacts["general"] ?: emptyList()
        val closing = profile.directionClosing[direction] ?: profile.directionClosing["general"].orEmpty()
        val company = jd.company?.takeIf { it.isNotBlank() }
        val position = jd.title ?: "这个岗位"
        val lines = listOf(
            "您好，我是${profile.name}，${profile.graduationYear} 届 ${profile.major} ${profile.degree}，投的是${company?.plus("的") ?: ""}$position${if (location.isNullOrBlank()) "" else "（$location）"}。",
            facts.getOrNull(0) ?: "",
            facts.getOrNull(1) ?: "",
            "$closing 这周周四或周五方便约个时间。",
        )
        val full = lines.joinToString("\n")
        val short = lines.take(3).joinToString("\n") + "\n这周周四或周五方便约个时间。"
        return "$full\n\n---\n时间原因可只发前两段：\n$short"
    }
}
