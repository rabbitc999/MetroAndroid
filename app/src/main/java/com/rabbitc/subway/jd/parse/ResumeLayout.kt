package com.rabbitc.subway.jd.parse

/**
 * md2resume 格式 md → 排版块序列（纯 Kotlin，JVM 可单测）。
 *
 * 约定（同 boss-agent-cli md2resume.py）：
 * - `# 姓名`；头部 `key: value`（intention/phone/email/major/education/github/version/theme…）
 * - `## 分区`；`### 条目 | 起始 | 结束`（结束为空显示「至今」）
 * - `- **小标题** 正文`；缩进一层的 `-` 是子条目
 * - `技能标签: A, B` 展开为标签列表
 */
object ResumeLayout {

    sealed class Block {
        data class Name(val text: String) : Block()
        data class Meta(val key: String, val value: String) : Block()
        data class SectionTitle(val text: String) : Block()
        data class ItemTitle(val title: String, val start: String?, val end: String?) : Block()
        data class Bullet(val bold: String?, val text: String) : Block()
        data class TagRow(val tags: List<String>) : Block()
    }

    private val HEAD_KEYS = setOf(
        "intention", "phone", "email", "major", "education", "github", "version",
    )

    private val BOLD_RE = Regex("""^\*\*(.+?)\*\*\s*(.*)$""")
    private val TAG_KEYS = setOf("技能标签")

    fun parse(md: String): List<Block> {
        val out = ArrayList<Block>()
        val lines = md.lines().map { it.trimEnd() }
        var i = 0
        while (i < lines.size) {
            val raw = lines[i]
            val t = raw.trim()
            i++
            if (t.isEmpty() || t.startsWith("<!--")) continue
            when {
                t.startsWith("### ") -> {
                    val parts = t.removePrefix("### ").split('|').map { it.trim() }
                    val title = parts.getOrNull(0).orEmpty()
                    val start = parts.getOrNull(1)?.takeIf { it.isNotEmpty() }
                    val end = parts.getOrNull(2)?.takeIf { it.isNotEmpty() } ?: if (start != null) "至今" else null
                    out.add(Block.ItemTitle(title, start, end))
                }
                t.startsWith("## ") -> out.add(Block.SectionTitle(t.removePrefix("## ").trim()))
                t.startsWith("# ") -> out.add(Block.Name(t.removePrefix("# ").trim()))
                t.startsWith("- ") || t.startsWith("  - ") || (raw.startsWith(" ") && t.startsWith("- ")) -> {
                    val body = t.removePrefix("- ").trim()
                    val m = BOLD_RE.find(body)
                    if (m != null) out.add(Block.Bullet(m.groupValues[1], m.groupValues[2]))
                    else out.add(Block.Bullet(null, body))
                }
                else -> {
                    // 头部字段：key: value
                    val idx = t.indexOf(':').let { if (it < 0) t.indexOf('：') else it }
                    if (idx > 0) {
                        val key = t.substring(0, idx).trim().lowercase()
                        val value = t.substring(idx + 1).trim()
                        if (key.length <= 12 && key.none { c -> c > 'z' || (c < 'a' && c !in "0123456789_") }) {
                            // ascii 短字段名：属于简历头部；theme 等内部字段直接丢弃
                            if (key in HEAD_KEYS) {
                                if (key in TAG_KEYS) {
                                    out.add(Block.TagRow(value.split(',', '，', '、').map { it.trim() }.filter { it.isNotEmpty() }))
                                } else {
                                    out.add(Block.Meta(key, value))
                                }
                            }
                            continue
                        }
                    }
                    // 非结构正文行按无粗体条目处理
                    out.add(Block.Bullet(null, t))
                }
            }
        }
        return out
    }
}
