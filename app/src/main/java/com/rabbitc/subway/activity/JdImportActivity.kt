package com.rabbitc.subway.activity

import android.content.Intent
import android.net.Uri
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.text.Editable
import android.text.TextWatcher
import android.view.View
import android.widget.Button
import android.widget.EditText
import android.widget.TextView
import androidx.activity.result.contract.ActivityResultContracts
import androidx.appcompat.app.AppCompatActivity
import com.rabbitc.subway.R
import com.rabbitc.subway.jd.JdPipeline
import com.rabbitc.subway.jd.JdRecord
import com.rabbitc.subway.jd.JdStores
import com.rabbitc.subway.jd.JdUi
import com.rabbitc.subway.jd.ocr.JdOcrEngine
import com.rabbitc.subway.jd.ocr.JdOcrLoader
import com.rabbitc.subway.jd.parse.JdParser
import com.rabbitc.subway.jd.parse.JdRules
import com.rabbitc.subway.jd.parse.JobScorer
import kotlinx.coroutines.runBlocking

/**
 * 导入页：粘贴文本或选截图识别，实时预览解析结果，保存时算通勤 + 评分。
 *
 * lite 版不打包 ML Kit（[createJdOcr] 返回 null），截图入口会提示改用粘贴。
 */
class JdImportActivity : AppCompatActivity() {

    private lateinit var input: EditText
    private lateinit var preview: TextView
    private lateinit var hint: TextView
    private lateinit var modeTextBtn: Button
    private lateinit var modeShotBtn: Button

    private val handler = Handler(Looper.getMainLooper())
    private var ocr: JdOcrEngine? = null
    private var pendingParse: Runnable? = null
    private var source = JdRecord.SOURCE_TEXT

    private val pickImage = registerForActivityResult(ActivityResultContracts.GetContent()) { uri: Uri? ->
        if (uri != null) runOcr(uri)
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContentView(R.layout.activity_jd_import)

        input = findViewById(R.id.jdInput)
        preview = findViewById(R.id.jdPreview)
        hint = findViewById(R.id.jdImportHint)
        modeTextBtn = findViewById(R.id.jdModeTextBtn)
        modeShotBtn = findViewById(R.id.jdModeShotBtn)
        rules = JdStores.profile(this).loadRules()

        findViewById<View>(R.id.jdImportBackBtn).setOnClickListener { finish() }
        modeTextBtn.setOnClickListener { source = JdRecord.SOURCE_TEXT; updateModeUi() }
        modeShotBtn.setOnClickListener { pickShot() }
        findViewById<View>(R.id.jdSaveBtn).setOnClickListener { save() }

        input.addTextChangedListener(object : TextWatcher {
            override fun beforeTextChanged(s: CharSequence?, a: Int, b: Int, c: Int) = Unit
            override fun onTextChanged(s: CharSequence?, a: Int, b: Int, c: Int) = Unit
            override fun afterTextChanged(s: Editable?) {
                schedulePreview()
            }
        })

        // 从别处「分享」或 adb 调试直接带文本进来时，先填好再让用户确认
        intent.getStringExtra(EXTRA_TEXT)?.takeIf { it.isNotBlank() }?.let { pre ->
            input.setText(pre)
            input.setSelection(pre.length)
        }

        if (intent.getStringExtra(EXTRA_MODE) == "shot") {
            source = JdRecord.SOURCE_SHOT
            updateModeUi()
            pickShot()
        } else {
            updateModeUi()
        }
    }

    override fun onDestroy() {
        handler.removeCallbacksAndMessages(null)
        ocr?.close()
        ocr = null
        super.onDestroy()
    }

    private fun updateModeUi() {
        val shot = source == JdRecord.SOURCE_SHOT
        // 选中态用主蓝，未选中用软蓝（沿用 QqChipButton / .Primary 的既有配色）
        modeTextBtn.setBackgroundTintList(getColorStateList(if (shot) R.color.qq_blue_soft else R.color.qq_blue))
        modeTextBtn.setTextColor(getColor(if (shot) R.color.qq_blue_dark else R.color.white))
        modeShotBtn.setBackgroundTintList(getColorStateList(if (shot) R.color.qq_blue else R.color.qq_blue_soft))
        modeShotBtn.setTextColor(getColor(if (shot) R.color.white else R.color.qq_blue_dark))
        hint.text = if (shot) {
            "截图识别会按行读出文字，识别后可直接修改再保存"
        } else {
            "把 BOSS 详情页文字整段贴进来，识别率最高"
        }
    }

    private fun pickShot() {
        val engine = ocr ?: JdOcrLoader.create()
        if (engine == null) {
            hint.text = "当前版本不含截图识别（精简版未打包 OCR 模型），请改用粘贴文本"
            source = JdRecord.SOURCE_TEXT
            updateModeUi()
            return
        }
        ocr = engine
        source = JdRecord.SOURCE_SHOT
        updateModeUi()
        pickImage.launch("image/*")
    }

    private fun runOcr(uri: Uri) {
        val engine = ocr ?: return
        hint.text = "正在识别截图…"
        JdUi.bg {
            runCatching { runBlocking { engine.recognize(this@JdImportActivity, uri) } }
                .onSuccess { lines ->
                    val text = lines.joinToString("\n") { it.text }
                    JdUi.ui(this) {
                        input.setText(text)
                        hint.text = "已识别 ${lines.size} 行，可修正后保存"
                    }
                }
                .onFailure { e ->
                    JdUi.ui(this) { hint.text = "识别失败：${e.message}" }
                }
        }
    }

    /** 解析规则（设置页可改），进页面时读一次。 */
    private var rules: JdRules = JdRules.DEFAULT

    /** 输入停顿 400ms 再解析，避免每个字符都跑一遍正则。 */
    private fun schedulePreview() {
        pendingParse?.let { handler.removeCallbacks(it) }
        val task = Runnable { updatePreview() }
        pendingParse = task
        handler.postDelayed(task, 400)
    }

    private fun updatePreview() {
        val text = input.text.toString()
        if (text.isBlank()) {
            preview.text = "等待输入…"
            return
        }
        val f = JdParser.parseText(text, rules)
        preview.text = buildString {
            append("职位：").append(f.title ?: "未识别").append('\n')
            append("薪资：").append(f.salary ?: "未识别").append('\n')
            append("城市：").append(listOfNotNull(f.city, f.district, f.area).joinToString("·").ifBlank { "未识别" }).append('\n')
            append("经验/学历：").append(f.experience ?: "-").append(" / ").append(f.education ?: "-").append('\n')
            append("公司：").append(f.company ?: "未识别")
            if (!f.companyScale.isNullOrBlank()) append(" · ").append(f.companyScale)
            if (f.welfare.isNotEmpty()) append('\n').append("福利：").append(f.welfare.joinToString("、"))
            if (!f.usable) append('\n').append("⚠ 缺少职位名或薪资，可能贴得不完整")
        }
    }

    private fun save() {
        val text = input.text.toString().trim()
        if (text.isBlank()) {
            JdUi.toast(this, "先粘贴 JD 内容")
            return
        }
        // 用设置页配好的规则解析：之前漏传 rules，界面里改的词表/正则在保存时没生效
        val record = JdPipeline.recordFromText(text, source, rules)
        if (!record.fields.usable) {
            JdUi.toast(this, "没识别到职位名或薪资，检查一下文本是否完整")
            return
        }
        JdUi.toast(this, "正在算通勤与评分…")
        JdUi.bg {
            val analyzed = runCatching {
                JdPipeline.analyze(this, record, JobScorer.CommuteMode.METRO)
            }.getOrElse { record }
            JdStores.records(this).upsert(analyzed)
            JdUi.ui(this) {
                JdUi.toast(this, "已保存：${JdUi.fmt(analyzed.scoreTotal)} 分 · ${analyzed.tier}")
                // 城市没地铁 / 定位不到时通勤是 0，明确告诉用户还有「手填分钟」这条路
                if (analyzed.commuteMinutes <= 0.0) {
                    JdUi.toast(this, "通勤没算出来，可在详情页「手填分钟」直接填")
                }
                setResult(RESULT_OK, Intent().putExtra(JdDetailActivity.EXTRA_ID, analyzed.id))
                finish()
            }
        }
    }

    companion object {
        const val EXTRA_MODE = "mode"
        const val EXTRA_TEXT = "text"
    }
}
