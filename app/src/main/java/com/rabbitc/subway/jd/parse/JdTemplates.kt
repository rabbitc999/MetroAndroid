package com.rabbitc.subway.jd.parse

import kotlinx.serialization.Serializable
import kotlinx.serialization.json.Json

/**
 * 招呼语模板与 AI 提示词（可外置为 `filesDir/jd/templates.json`，设置页可编辑）。
 *
 * 四个可编辑项：
 * - [greetingFull]  招呼语正文（降级模板，无 Key 时用）
 * - [greetingShort] 招呼语短版（正文里的 `{{short}}` 会替换成它）
 * - [greetingAiSystem] AI 写招呼语的 system 提示词
 * - [resumeAiSystem]   AI 定制简历的 system 提示词
 *
 * 占位符写法 `{{name}}`，可用变量见 [PLACEHOLDERS]；未知占位符原样保留（便于用户写注释）。
 */
@Serializable
data class JdTemplates(
    val greetingFull: String = TPL_GREETING_FULL,
    val greetingShort: String = TPL_GREETING_SHORT,
    val greetingAiSystem: String = TPL_GREETING_SYSTEM,
    val resumeAiSystem: String = TPL_RESUME_SYSTEM,
) {
    companion object {
        val DEFAULT: JdTemplates = JdTemplates()

        /** 招呼语正文可用变量；设置页「占位符说明」直接读这里。 */
        val PLACEHOLDERS: List<Pair<String, String>> = listOf(
            "name" to "姓名",
            "year" to "毕业年份",
            "major" to "专业",
            "degree" to "学历",
            "company" to "公司名（没有则空）",
            "company_of" to "「公司名的」（没有则空）",
            "position" to "岗位名（没有则「这个岗位」）",
            "location" to "「（商圈）」（没有则空）",
            "fact1" to "方向素材第 1 条",
            "fact2" to "方向素材第 2 条",
            "closing" to "结尾语（按方向）",
            "direction" to "方向 key（embedded / ai / backend…）",
            "salary" to "薪资原文",
            "experience" to "经验要求",
            "education" to "学历要求",
            "skills" to "JD 技能标签（顿号分隔）",
            "short" to "短版招呼语（仅正文可用）",
        )

        private val json = Json {
            ignoreUnknownKeys = true
            prettyPrint = true
            encodeDefaults = true
        }

        fun fromJson(text: String?): JdTemplates {
            if (text.isNullOrBlank()) return DEFAULT
            return runCatching { json.decodeFromString(serializer(), text) }.getOrDefault(DEFAULT)
        }

        fun toJson(t: JdTemplates): String = json.encodeToString(serializer(), t)
    }
}

/** 占位符替换与排版清理。 */
object JdTemplateRender {

    private val PH = Regex("""\{\{\s*([a-zA-Z_0-9]+)\s*}}""")
    private val PH_ONLY_LINE = Regex("""^\s*\{\{\s*([a-zA-Z_0-9]+)\s*}}\s*$""")

    /**
     * 把 `{{key}}` 换成 [vars] 里的值。
     *
     * 两条细节：
     * - **整行只有一个空占位符**（如素材缺失时的 `{{fact2}}`）→ 整行去掉，不留空行；
     * - **未知 key**（用户写错的占位符）→ 原样保留，方便在界面上看出写错了。
     */
    fun fill(text: String, vars: Map<String, String>): String =
        text.split("\n").mapNotNull { line ->
            PH_ONLY_LINE.find(line)?.let { m ->
                val v = vars[m.groupValues[1]]
                if (v != null && v.isEmpty()) return@mapNotNull null
            }
            PH.replace(line) { m -> vars[m.groupValues[1]] ?: m.value }
        }.joinToString("\n")

    /** 行尾空白清掉、连续空行压成一个、整体 trim（占位符为空时不留空洞）。 */
    fun tidy(text: String): String =
        text.replace(Regex("""[ \t]+$""", RegexOption.MULTILINE), "")
            .replace(Regex("""\n{3,}"""), "\n\n")
            .trim()

    /** 招呼语渲染：先渲染短版，再把 `{{short}}` 填进正文。 */
    fun greeting(
        tpl: JdTemplates,
        jd: JdFields,
        profile: UserProfile,
        direction: String,
        location: String?,
    ): String {
        val vars = variables(jd, profile, direction, location)
        val short = tidy(fill(tpl.greetingShort, vars))
        return tidy(fill(tpl.greetingFull, vars + ("short" to short)))
    }

    /** AI 提示词渲染：同一套变量，模板里没写占位符就等于原样使用。 */
    fun prompt(text: String, jd: JdFields, profile: UserProfile, direction: String, location: String?): String =
        fill(text, variables(jd, profile, direction, location)).trim()

    fun variables(
        jd: JdFields,
        profile: UserProfile,
        direction: String,
        location: String?,
    ): Map<String, String> {
        val facts = profile.directionFacts[direction] ?: profile.directionFacts["general"] ?: emptyList()
        val company = jd.company?.takeIf { it.isNotBlank() }
        return mapOf(
            "name" to profile.name,
            "year" to profile.graduationYear.toString(),
            "major" to profile.major,
            "degree" to profile.degree,
            "company" to company.orEmpty(),
            "company_of" to (company?.let { "${it}的" } ?: ""),
            "position" to (jd.title ?: "这个岗位"),
            "location" to (location?.takeIf { it.isNotBlank() }?.let { "（$it）" } ?: ""),
            "fact1" to (facts.getOrNull(0) ?: ""),
            "fact2" to (facts.getOrNull(1) ?: ""),
            "closing" to (profile.directionClosing[direction] ?: profile.directionClosing["general"].orEmpty()),
            "direction" to direction,
            "salary" to (jd.salary ?: ""),
            "experience" to (jd.experience ?: ""),
            "education" to (jd.education ?: ""),
            "skills" to jd.skills.joinToString("、"),
        )
    }
}

// ==================== 默认模板（等于改造前的写死文案） ====================

private const val TPL_GREETING_FULL = """您好，我是{{name}}，{{year}} 届 {{major}} {{degree}}，投的是{{company_of}}{{position}}{{location}}。
{{fact1}}
{{fact2}}
{{closing}} 这周周四或周五方便约个时间。

---
时间原因可只发前两段：
{{short}}"""

private const val TPL_GREETING_SHORT = """您好，我是{{name}}，{{year}} 届 {{major}} {{degree}}，投的是{{company_of}}{{position}}{{location}}。
{{fact1}}
{{fact2}}
这周周四或周五方便约个时间。"""

private const val TPL_GREETING_SYSTEM = """你是求职招呼语写手。要求：
1. 只使用给出的真实事实与数字，禁止编造任何经历、数字、技术细节；
2. 招呼语结构（与参考格式一致）：第一段自我介绍（姓名/学历届别/投递岗位），第二、三段各一个带数字的项目事实（从事实素材里挑与 JD 最相关的），结尾一句动作（约面试时间）；
3. 语气自然口语化，每段 1-2 句，不要空洞形容词，不要出现「贵公司」这类客套堆砌；
4. 用简体中文，总长不超过 220 字；
5. 输出后另起一行加「---」，再给一个只含前两段的短版（时间原因可只发前两段）。"""

private const val TPL_RESUME_SYSTEM = """你是简历定制助手。输入是一份真实主简历 md 与一个 JD，输出针对该 JD 的定制简历底稿 md。
硬约束：
1. 数字、经历、项目细节一律来自主简历，禁止编造或夸大；
2. 保持 md2resume 输入格式：头部字段（# 姓名 / intention: / phone: / email: / major: / education: / github: / theme: / version:）+ ## 二级标题段落（个人优势/公司项目/个人项目/工作经历/教育经历），条目「### 标题 | 起始 | 结束」；头部允许一行写 2~3 个字段（用 | 分隔），节省版面；
3. 「个人优势」按与 JD 的相关度重排并微调措辞（不得改数字），首条必须直击 JD 核心要求；
4. 项目按相关性挑 1~3 个，弱相关的删除——简历上多一个弱项目会稀释主项目可信度；
5. 「技能标签」按 JD 关键词调整顺序（仍然只用主简历里出现过的技能）；
6. intention 行写本次 JD 的目标岗位；version 行注明「定制版（岗位名）」；
7. 总量控制在两页 A4 可排下的规模（md 正文不超过 90 行）。
只输出 md 正文，不要任何解释。"""
