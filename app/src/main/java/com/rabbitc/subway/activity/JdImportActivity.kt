package com.rabbitc.subway.activity

import android.content.Intent
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.text.Editable
import android.text.TextWatcher
import android.view.View
import android.widget.EditText
import android.widget.TextView
import androidx.appcompat.app.AppCompatActivity
import com.rabbitc.subway.R
import com.rabbitc.subway.jd.JdPipeline
import com.rabbitc.subway.jd.JdStores
import com.rabbitc.subway.jd.JdUi
import com.rabbitc.subway.jd.parse.JdParser
import com.rabbitc.subway.jd.parse.JdRules
import com.rabbitc.subway.jd.parse.JobScorer

/**
 * 导入页：粘贴 JD 文本，实时预览解析结果，保存时算通勤 + 评分。
 *
 * 图像识别（截图 OCR）已移除，只保留文本粘贴。
 */
class JdImportActivity : AppCompatActivity() {

    private lateinit var input: EditText
    private lateinit var preview: TextView
    private lateinit var hint: TextView

    private val handler = Handler(Looper.getMainLooper())
    private var pendingParse: Runnable? = null

    /** 解析规则（设置页可改），进页面时读一次。 */
    private var rules: JdRules = JdRules.DEFAULT

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContentView(R.layout.activity_jd_import)

        input = findViewById(R.id.jdInput)
        preview = findViewById(R.id.jdPreview)
        hint = findViewById(R.id.jdImportHint)
        rules = JdStores.profile(this).loadRules()

        findViewById<View>(R.id.jdImportBackBtn).setOnClickListener { finish() }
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
    }

    override fun onDestroy() {
        handler.removeCallbacksAndMessages(null)
        super.onDestroy()
    }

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
            append("经验/学历：").append(f.experience ?: "-").append(" / ").append(f.education ?: '-').append('\n')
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
        val record = JdPipeline.recordFromText(
            text, com.rabbitc.subway.jd.JdRecord.SOURCE_TEXT, rules
        )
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
        const val EXTRA_TEXT = "text"
    }
}
