package com.rabbitc.subway.jd.chat

import com.rabbitc.subway.jd.ai.AiClient
import com.rabbitc.subway.jd.parse.AiConfig
import kotlin.math.ceil

/**
 * 上下文计量（对应 dsh 的 token-meter）：固定 4 字符/token 启发式，
 * 不调用模型、不改内容。压缩与 UI 共用同一结果，保证读数一致。
 */
object TokenMeter {
    const val CHARS_PER_TOKEN = 4
    const val BLOCK_OVERHEAD = 4
    const val ROLE_OVERHEAD = 4

    fun message(msg: ChatMsg): Int {
        val text = ceil(msg.text.length.toDouble() / CHARS_PER_TOKEN).toInt() + ROLE_OVERHEAD
        val images = msg.images.size * 1024 // 图片按路由视觉 token 粗估；详见 estimateImages
        return text + images + BLOCK_OVERHEAD
    }

    /** 有视觉定价时用 provider 返回的价格覆盖粗估。 */
    fun estimateImages(msg: ChatMsg, visualTokens: List<Int>): Int {
        if (msg.images.isEmpty()) return 0
        return visualTokens.sum() + msg.images.size * BLOCK_OVERHEAD
    }

    fun surface(surface: Surface): Int = surface.modelMessages().sumOf { message(it) }

    fun toolsJson(tools: String): Int =
        if (tools.isEmpty()) 0 else ceil(tools.length.toDouble() / CHARS_PER_TOKEN).toInt() + BLOCK_OVERHEAD
}

/**
 * 提示词装配（dsh 的 PromptAssembly）：sections + tools 一次装配。
 * JD 档案与个人配置为系统段；对话历史为 surface；工具为预留扩展位。
 */
data class PromptAssembly(val sections: List<String>, val tools: String = "") {
    fun systemText(): String = sections.joinToString("\n\n").trim()

    companion object {
        fun jdBase(jdContext: String, profileContext: String) = PromptAssembly(
            listOfNotNull(
                ("你是求职助手，帮助用户分析 JD、优化招呼语和定制简历。回答简洁、具体、可执行。" +
                    "需要卡片或图表时，可以用 ```svg 或 ```html 输出自包含内容（不引用外部资源），App 会渲染成图。")
                    .takeIf { jdContext.isNotBlank() || profileContext.isNotBlank() },
                jdContext.takeIf { it.isNotBlank() },
                profileContext.takeIf { it.isNotBlank() },
            )
        )
    }
}

/** 压缩策略（对应 compaction-basic 的默认口径）。 */
data class CompactPolicy(
    val thresholdRatio: Double = 0.8,
    val headroomTokens: Int = 65536,
    val retainRatio: Double = 0.16,
    val windowTokens: Int = 1_000_000,
    val outputReserve: Int = 4096,
) {
    val threshold: Int
        get() = kotlin.math.floor(
            minOf(windowTokens * thresholdRatio, (windowTokens - outputReserve - headroomTokens).toDouble())
        ).toInt().coerceAtLeast(1)

    val retainTokens: Int get() = ((windowTokens - outputReserve) * retainRatio).toInt().coerceAtLeast(1)
}

/**
 * 压缩引擎：压力触发后摘要最旧平衡范围，保留近期尾部。
 *
 * 事务语义与 dsh 一致：start → summary + replace → end；崩溃留下未匹配 start
 * 作为 busy 信号，而不是假成功。原始事件全部保留，回放确定性。
 */
class CompactionEngine(
    private val log: EventLog,
    private val client: AiClient,
    private val endpoint: AiConfig,
    private val policy: CompactPolicy = CompactPolicy(),
) {
    /**
     * 自动压缩：若当前压力未越阈值返回 null。
     * [force] 用于提供方确认溢出后的恢复，绕过阈值做最大平衡缩减。
     */
    fun compactIfNeeded(force: Boolean = false): CompactResult? {
        if (log.activeLock() != null) return null
        val surface = foldSurface(log.events)
        val pressure = TokenMeter.surface(surface)
        if (!force && pressure <= policy.threshold) return null

        // 保留尾部预算内的消息；前面的作为摘要候选。
        var kept = 0
        var cut = surface.nodes.size
        for (i in surface.nodes.indices.reversed()) {
            val cost = TokenMeter.message(surface.nodes[i].message)
            if (kept + cost > policy.retainTokens) break
            kept += cost
            cut = i
        }
        if (cut <= 1) return null // 只剩系统头，无法安全压缩

        val selected = surface.nodes.subList(1, cut) // 不碰 system 头
        if (selected.size < 2) return null
        // 工具配对边界：末尾若是未回答的 assistant tool_call，往前退一格。
        var endIdx = cut - 1
        while (endIdx > 1 && !toolPairingBalancedAt(log.events, surface.nodes[endIdx].seq)) endIdx--
        if (endIdx <= 1) return null

        val startSeq = surface.nodes[1].seq
        val endSeq = surface.nodes[endIdx].seq
        val shadowedSeqs = surface.nodes.subList(1, endIdx + 1).map { it.seq }
        val shadowedTokens = shadowedSeqs.sumOf { seq ->
            surface.nodes.firstOrNull { it.seq == seq }?.let { TokenMeter.message(it.message) } ?: 0
        }

        val startEv = log.append(SessionEvent.COMPACT_START, turn = null)
        try {
            val toSummarize = surface.nodes.subList(1, endIdx + 1).map { it.message }
            val prompt = buildString {
                appendLine("把以下对话压缩成一段简洁的中文摘要，保留目标、结论、文件与待办，不要遗漏关键约束：")
                toSummarize.forEach { appendLine("${it.role}: ${it.text}") }
            }
            val summary = client.complete(endpoint, listOf(AiClient.Message("user", prompt))).trim()
            if (summary.isBlank() || summary.length >= toSummarize.sumOf { it.text.length }) {
                log.append(SessionEvent.COMPACT_END, turn = null, error = "SUMMARY_NOT_SHORTER")
                return null
            }
            // 仅日志事件：保存原始摘要，便于回放与审计（对应 dsh 的 compaction/summary）
            log.append(
                type = SessionEvent.COMPACT_SUMMARY,
                summary = summary,
                shadowedSeqs = shadowedSeqs,
                shadowedTokens = shadowedTokens,
                turn = null,
                provider = endpoint.provider,
                model = endpoint.model,
            )
            val summaryMsg = ChatMsg(
                role = "user",
                text = "这是之前对话的压缩摘要。基于它继续，不要复述。\n\n<compacted-summary>\n$summary\n</compacted-summary>",
                source = MsgSource.COMPACTION,
            )
            log.append(
                type = SessionEvent.USER,
                message = summaryMsg,
                surfaceOp = SurfaceOp.replace(startSeq, endSeq),
                summary = summary,
                shadowedSeqs = shadowedSeqs,
                shadowedTokens = shadowedTokens,
                provider = endpoint.provider,
                model = endpoint.model,
            )
            log.append(SessionEvent.COMPACT_END, turn = null)
            return CompactResult(startEv.seq, summary, shadowedSeqs, shadowedTokens)
        } catch (e: Exception) {
            log.append(SessionEvent.COMPACT_END, turn = null, error = e.message ?: "SUMMARY_FAILED")
            return null
        }
    }

    data class CompactResult(
        val startSeq: Long,
        val summary: String,
        val shadowedSeqs: List<Long>,
        val shadowedTokens: Int,
    )
}
