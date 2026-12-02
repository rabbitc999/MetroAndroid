package com.rabbitc.subway.activity

import android.content.ClipData
import android.content.ClipboardManager
import android.content.Context
import android.content.Intent
import android.os.Bundle
import android.view.View
import android.widget.EditText
import android.widget.TextView
import androidx.activity.result.contract.ActivityResultContracts
import androidx.appcompat.app.AppCompatActivity
import androidx.core.content.FileProvider
import com.rabbitc.subway.R
import com.rabbitc.subway.jd.JdImages
import com.rabbitc.subway.jd.JdRecord
import com.rabbitc.subway.jd.JdStores
import com.rabbitc.subway.jd.JdUi
import com.rabbitc.subway.jd.pdf.ResumePdfExporter
import java.io.File

/**
 * 全屏文本页：招呼语 / 定制简历 / 简历主稿的查看与人工微调。
 *
 * 三条内容走同一个页面，靠 [EXTRA_KIND] 区分落库位置：
 * - [KIND_GREETING] → 档案的 greeting
 * - [KIND_RESUME] → 档案的 tailoredResumeMd
 * - [KIND_MAIN_RESUME] → 简历主稿（AI 定制的基线）
 *
 * 版面保持系统状态栏（不做 immersive），与工程其他页一致。
 */
class JdTextActivity : AppCompatActivity() {

    private lateinit var content: EditText
    private lateinit var titleView: TextView
    private lateinit var recordId: String
    private lateinit var kind: String
    private var original: String = ""
    private lateinit var images: JdImages

    /** 选图 → 落到素材目录 → 把 md 图片引用插到光标处。 */
    private val pickImage = registerForActivityResult(ActivityResultContracts.GetContent()) { uri ->
        if (uri == null) return@registerForActivityResult
        JdUi.bg {
            val name = images.import(uri)
            JdUi.ui(this) {
                if (name == null) {
                    JdUi.toast(this, "图片读取失败")
                } else {
                    insertAtCursor("![图片]($name)\n")
                    JdUi.toast(this, "已插入 $name（导出 PDF 时按证件照尺寸排版）")
                }
            }
        }
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContentView(R.layout.activity_jd_text)

        recordId = intent.getStringExtra(EXTRA_ID).orEmpty()
        kind = intent.getStringExtra(EXTRA_KIND) ?: KIND_GREETING

        content = findViewById(R.id.jdTextContent)
        titleView = findViewById(R.id.jdTextTitle)
        images = JdImages(this)

        titleView.text = when (kind) {
            KIND_GREETING -> "招呼语"
            KIND_RESUME -> "定制简历"
            else -> "简历主稿"
        }
        findViewById<View>(R.id.jdTextPdfBtn).visibility =
            if (kind == KIND_GREETING) View.GONE else View.VISIBLE
        findViewById<View>(R.id.jdTextImgBtn).visibility =
            if (kind == KIND_GREETING) View.GONE else View.VISIBLE

        findViewById<View>(R.id.jdTextBackBtn).setOnClickListener { finish() }
        findViewById<View>(R.id.jdTextSaveBtn).setOnClickListener { save() }
        findViewById<View>(R.id.jdTextCopyBtn).setOnClickListener { copy() }
        findViewById<View>(R.id.jdTextRevertBtn).setOnClickListener { content.setText(original) }
        findViewById<View>(R.id.jdTextPdfBtn).setOnClickListener { exportPdf() }
        findViewById<View>(R.id.jdTextImgBtn).setOnClickListener { pickImage.launch("image/*") }

        load()
    }

    private fun load() {
        JdUi.bg {
            val text = when (kind) {
                KIND_GREETING, KIND_RESUME -> {
                    val r = JdStores.records(this).get(recordId)
                    if (kind == KIND_GREETING) r?.greeting.orEmpty() else r?.tailoredResumeMd.orEmpty()
                }
                else -> JdStores.profile(this).loadResumeMd()
            }
            JdUi.ui(this) {
                original = text
                content.setText(text)
                content.setSelection(content.text.length)
            }
        }
    }

    private fun save() {
        val text = content.text.toString()
        JdUi.bg {
            when (kind) {
                KIND_GREETING, KIND_RESUME -> {
                    val store = JdStores.records(this)
                    val r = store.get(recordId)
                    if (r == null) {
                        JdUi.toast(this, "档案已不存在")
                        return@bg
                    }
                    store.upsert(
                        if (kind == KIND_GREETING) r.copy(greeting = text)
                        else r.copy(tailoredResumeMd = text)
                    )
                }
                else -> JdStores.profile(this).saveResumeMd(text)
            }
            original = text
            JdUi.toast(this, "已保存")
        }
    }

    private fun copy() {
        val cm = getSystemService(Context.CLIPBOARD_SERVICE) as ClipboardManager
        cm.setPrimaryClip(ClipData.newPlainText(titleView.text, content.text.toString()))
        JdUi.toast(this, "已复制到剪贴板")
    }

    /** md 简历 → A4 PDF（两页门禁），落到 filesDir/jd/exports 再交给系统打开。 */
    private fun exportPdf() {
        val md = content.text.toString()
        if (md.isBlank()) {
            JdUi.toast(this, "内容为空")
            return
        }
        val name = when (kind) {
            KIND_RESUME -> "定制简历"
            else -> "简历主稿"
        }
        JdUi.toast(this, "正在生成 PDF…")
        JdUi.bg {
            runCatching {
                val dir = File(filesDir, "jd/exports").apply { mkdirs() }
                val out = File(dir, "$name-${System.currentTimeMillis()}.pdf")
                ResumePdfExporter().export(md, out, images.dir)
            }.onSuccess { result ->
                JdUi.ui(this) {
                    JdUi.toast(this, "已导出 ${result.pages} 页：${result.file.name}")
                    openPdf(result.file)
                }
            }.onFailure { e ->
                JdUi.ui(this) { JdUi.toast(this, "导出失败：${e.message}") }
            }
        }
    }

    /** 在光标处插入文本（没有焦点就追加到末尾）。 */
    private fun insertAtCursor(text: String) {
        val start = content.selectionStart.coerceAtLeast(0)
        val end = content.selectionEnd.coerceAtLeast(0)
        val sb = StringBuilder(content.text)
        sb.replace(minOf(start, end), maxOf(start, end), text)
        content.setText(sb)
        content.setSelection((minOf(start, end) + text.length).coerceAtMost(sb.length))
    }

    private fun openPdf(file: File) {
        runCatching {
            val uri = FileProvider.getUriForFile(this, "$packageName.fileprovider", file)
            startActivity(
                Intent(Intent.ACTION_VIEW)
                    .setDataAndType(uri, "application/pdf")
                    .addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
            )
        }.onFailure {
            JdUi.toast(this, "没有能打开 PDF 的应用，文件已存到 ${file.absolutePath}")
        }
    }

    companion object {
        const val EXTRA_ID = "jd_id"
        const val EXTRA_KIND = "kind"
        const val KIND_GREETING = "greeting"
        const val KIND_RESUME = "resume"
        const val KIND_MAIN_RESUME = "main_resume"
    }
}
