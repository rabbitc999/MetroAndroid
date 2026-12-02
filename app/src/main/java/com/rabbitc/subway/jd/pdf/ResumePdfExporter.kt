package com.rabbitc.subway.jd.pdf

import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Paint
import android.graphics.Typeface
import android.graphics.pdf.PdfDocument
import android.text.Layout
import android.text.SpannableStringBuilder
import android.text.StaticLayout
import android.text.Spanned
import android.text.style.StyleSpan
import com.rabbitc.subway.jd.parse.ResumeLayout
import com.rabbitc.subway.jd.parse.ResumeLayout.Block
import java.io.File

/**
 * 结构化简历 md → A4 PDF（android.graphics.pdf 离线渲染，无需 LaTeX）。
 *
 * 版式：A4 595×842pt，页边距 42pt；姓名 20pt 加粗、分区标题 13pt 加粗带分隔线、
 * 条目标题 11pt 加粗（时间右对齐）、正文 9.5pt 行距 1.35。页满自动换页。
 *
 * 注：排版质量不及桌面 xelatex（resume.cls）链路；后者由 boss-agent-cli
 * `md2resume.py` 负责，App 侧产物（md 文件）可直接交给它编译出刊印级 PDF。
 */
class ResumePdfExporter {

    data class Result(val file: File, val pages: Int)

    private val pageW = 595
    private val pageH = 842
    private val margin = 42f
    private val textWidth = (pageW - margin * 2).toInt()

    fun export(md: String, outFile: File): Result {
        val blocks = ResumeLayout.parse(md)
        val doc = PdfDocument()
        var pageNo = 1
        var page = doc.startPage(pageInfo(pageNo))
        var canvas: Canvas = page.canvas
        var y = margin

        fun newPageIfNeeded(height: Float) {
            if (y + height > pageH - margin) {
                doc.finishPage(page)
                pageNo++
                page = doc.startPage(pageInfo(pageNo))
                canvas = page.canvas
                y = margin
            }
        }

        fun draw(layout: StaticLayout) {
            newPageIfNeeded(layout.height.toFloat())
            canvas.save()
            canvas.translate(margin, y)
            layout.draw(canvas)
            canvas.restore()
            y += layout.height + 2f
        }

        fun textPaint(size: Float, bold: Boolean = false, color: Int = Color.rgb(34, 34, 34)) =
            android.text.TextPaint(Paint.ANTI_ALIAS_FLAG).apply {
                textSize = size
                typeface = if (bold) Typeface.create(Typeface.DEFAULT, Typeface.BOLD) else Typeface.DEFAULT
                this.color = color
            }

        fun layout(text: CharSequence, paint: android.text.TextPaint, indent: Int = 0, lineSpacing: Float = 1.35f) =
            StaticLayout.Builder.obtain(text, 0, text.length, paint, textWidth - indent)
                .setAlignment(Layout.Alignment.ALIGN_NORMAL)
                .setLineSpacing(0f, lineSpacing)
                .build()

        val namePaint = textPaint(20f, bold = true)
        val metaPaint = textPaint(9.5f)
        val sectionPaint = textPaint(13f, bold = true)
        val itemPaint = textPaint(11f, bold = true)
        val datePaint = textPaint(9f, color = Color.rgb(110, 110, 110))
        val bodyPaint = textPaint(9.5f)

        for (b in blocks) {
            when (b) {
                is Block.Name -> draw(layout(b.text, namePaint))
                is Block.Meta -> draw(layout("${metaLabel(b.key)}：${b.value}", metaPaint))
                is Block.TagRow -> draw(layout("技能标签：" + b.tags.joinToString(" · "), metaPaint))
                is Block.SectionTitle -> {
                    y += 8f
                    draw(layout(b.text, sectionPaint))
                    newPageIfNeeded(10f)
                    val lp = Paint().apply {
                        strokeWidth = 0.8f
                        color = Color.rgb(180, 180, 180)
                    }
                    canvas.drawLine(margin, y, pageW - margin, y, lp)
                    y += 10f
                }
                is Block.ItemTitle -> {
                    val date = listOfNotNull(b.start, b.end).joinToString(" - ")
                    val dateW = if (date.isEmpty()) 0f else datePaint.measureText(date)
                    val head = layout(b.title, itemPaint, indent = (dateW + 10f).toInt())
                    newPageIfNeeded(head.height.toFloat())
                    canvas.save()
                    canvas.translate(margin, y)
                    head.draw(canvas)
                    canvas.restore()
                    if (date.isNotEmpty()) {
                        canvas.drawText(date, pageW - margin - dateW, y + itemPaint.textSize, datePaint)
                    }
                    y += head.height + 4f
                }
                is Block.Bullet -> {
                    val span = SpannableStringBuilder()
                    span.append("· ")
                    val hangIndent = (bodyPaint.measureText("· ")).toInt()
                    if (b.bold != null) {
                        val start = span.length
                        span.append("${b.bold}：")
                        span.setSpan(StyleSpan(Typeface.BOLD), start, span.length, Spanned.SPAN_EXCLUSIVE_EXCLUSIVE)
                    }
                    span.append(b.text)
                    val sl = StaticLayout.Builder
                        .obtain(span, 0, span.length, bodyPaint, textWidth - hangIndent)
                        .setAlignment(Layout.Alignment.ALIGN_NORMAL)
                        .setLineSpacing(0f, 1.35f)
                        .setIndents(intArrayOf(hangIndent, 0), null)
                        .build()
                    draw(sl)
                }
            }
        }
        doc.finishPage(page)
        outFile.parentFile?.mkdirs()
        outFile.outputStream().use { doc.writeTo(it) }
        doc.close()
        return Result(outFile, pageNo)
    }

    /** 头部字段的中文标签（theme 属内部字段原样输出不渲染——parse 已只透传白名单键）。 */
    private fun metaLabel(key: String): String = when (key) {
        "intention" -> "求职意向"
        "phone" -> "电话"
        "email" -> "邮箱"
        "major" -> "专业"
        "education" -> "学历"
        "github" -> "GitHub"
        "version" -> "版本"
        else -> key
    }

    private fun pageInfo(no: Int) = PdfDocument.PageInfo.Builder(pageW, pageH, no).create()
}
