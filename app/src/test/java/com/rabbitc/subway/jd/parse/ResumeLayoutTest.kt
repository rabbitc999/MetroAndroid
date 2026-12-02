package com.rabbitc.subway.jd.parse

import com.rabbitc.subway.jd.parse.ResumeLayout.Block
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

/** ResumeLayout：md2resume 格式 md → 排版块（用 AI 定制产出的真实 md 断言）。 */
class ResumeLayoutTest {

    private val md = """
        # 小兔糖糖_OvO
        intention: 嵌入式软件工程师
        phone: 199-6623-6803
        email: rabbitc999@outlook.com
        theme: ink
        version: 定制版（嵌入式软件工程师）

        ## 个人优势
        - **MCU控制与RTOS开发** 熟悉 STM32、ESP32-S3 等 Cortex-M 平台；用 C/C++ 与 FreeRTOS 做任务划分。
        - **技能标签** C, C++, FreeRTOS, STM32

        ## 个人项目
        ### STM32H7 多任务智能车主控 | 2025年04月 | 2026年08月
        - **项目概述** 双核异构主控（STM32H7 和 K230）：FreeRTOS 按实时性划分任务。
          - **高速串行通信** DMA 双缓冲加环形 FIFO 做到两路零丢包。
        ### 在职项目 | 2026年08月
        - **项目内容** 独立负责触摸屏 HMI 和切片软件适配两条线。
    """.trimIndent()

    @Test
    fun `parse blocks`() {
        val blocks = ResumeLayout.parse(md)
        assertEquals(Block.Name("小兔糖糖_OvO"), blocks[0])
        assertEquals(Block.Meta("intention", "嵌入式软件工程师"), blocks[1])
        assertTrue(blocks[5] is Block.SectionTitle && (blocks[5] as Block.SectionTitle).text == "个人优势")
        // 条目时间：起止齐全 / 只有起始 → 至今
        val item = blocks.filterIsInstance<Block.ItemTitle>().first()
        assertEquals("STM32H7 多任务智能车主控", item.title)
        assertEquals("2025年04月", item.start)
        assertEquals("2026年08月", item.end)
        val item2 = blocks.filterIsInstance<Block.ItemTitle>().last()
        assertEquals("2026年08月", item2.start)
        assertEquals("至今", item2.end)
        // 粗体条目与子条目
        val bullets = blocks.filterIsInstance<Block.Bullet>()
        assertTrue(bullets.any { it.bold == "MCU控制与RTOS开发" })
        assertTrue(bullets.any { it.bold == "高速串行通信" })
    }

    @Test
    fun `theme not rendered as meta`() {
        val blocks = ResumeLayout.parse(md)
        assertTrue("theme 是内部字段，不应产出 Meta 块",
            blocks.none { it is Block.Meta && it.key == "theme" })
    }

    @Test
    fun `empty md safe`() {
        assertTrue(ResumeLayout.parse("").isEmpty())
    }
}
