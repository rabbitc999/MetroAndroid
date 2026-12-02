package com.rabbitc.subway.activity

import android.app.AlertDialog
import android.content.Intent
import android.os.Bundle
import android.text.InputType
import android.util.Log
import android.view.View
import android.widget.Button
import android.widget.EditText
import android.widget.TextView
import androidx.appcompat.app.AppCompatActivity
import com.rabbitc.subway.R
import com.rabbitc.subway.jd.JdAnalyzer
import com.rabbitc.subway.jd.JdPipeline
import com.rabbitc.subway.jd.JdRecord
import com.rabbitc.subway.jd.JdStores
import com.rabbitc.subway.jd.JdUi
import com.rabbitc.subway.jd.parse.JobScorer

/**
 * JD 详情：看分、改通勤模式、手填公司站、生成招呼语/定制简历、改投递状态。
 *
 * 评分与匹配都是「解析时算好存快照」，进页面不做重活；只有点「重算」或切换模式
 * 才会重新跑一次通勤（可能要调高德定位，走后台线程）。
 */
class JdDetailActivity : AppCompatActivity() {

    private lateinit var id: String
    private var record: JdRecord? = null
    private var mode = JobScorer.CommuteMode.METRO

    private lateinit var headTitle: TextView
    private lateinit var statusBtn: TextView
    private lateinit var aiStatus: TextView
    private lateinit var greetingPreview: TextView
    private lateinit var modeMetroBtn: Button
    private lateinit var modeWalkBtn: Button
    private lateinit var modeManualBtn: Button

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContentView(R.layout.activity_jd_detail)

        id = intent.getStringExtra(EXTRA_ID).orEmpty()
        if (id.isBlank()) {
            finish()
            return
        }

        headTitle = findViewById(R.id.jdDetailHeadTitle)
        statusBtn = findViewById(R.id.jdStatusBtn)
        aiStatus = findViewById(R.id.dvAiStatus)
        greetingPreview = findViewById(R.id.dvGreetingPreview)
        modeMetroBtn = findViewById(R.id.btnModeMetro)
        modeWalkBtn = findViewById(R.id.btnModeWalk)
        modeManualBtn = findViewById(R.id.btnModeManual)

        findViewById<View>(R.id.jdDetailBackBtn).setOnClickListener { finish() }
        statusBtn.setOnClickListener { pickStatus() }
        modeMetroBtn.setOnClickListener { switchMode(JobScorer.CommuteMode.METRO) }
        modeWalkBtn.setOnClickListener { switchMode(JobScorer.CommuteMode.WALK) }
        modeManualBtn.setOnClickListener { switchMode(JobScorer.CommuteMode.MANUAL) }
        findViewById<View>(R.id.btnRecompute).setOnClickListener { recompute(null) }
        findViewById<View>(R.id.btnPickStation).setOnClickListener { askStation() }
        findViewById<View>(R.id.btnGreeting).setOnClickListener { generateGreeting() }
        findViewById<View>(R.id.btnResume).setOnClickListener { generateResume() }
        greetingPreview.setOnClickListener { openText(JdTextActivity.KIND_GREETING) }
        findViewById<View>(R.id.btnDelete).setOnClickListener { confirmDelete() }
    }

    override fun onResume() {
        super.onResume()
        load()
    }

    // ==================== 数据 ====================

    private fun load() {
        JdUi.bg {
            val r = JdStores.records(this).get(id)
            JdUi.ui(this) {
                if (r == null) {
                    finish()
                    return@ui
                }
                record = r
                mode = runCatching { JobScorer.CommuteMode.valueOf(r.mode) }
                    .getOrDefault(JobScorer.CommuteMode.METRO)
                bind(r)
            }
        }
    }

    private fun bind(r: JdRecord) {
        val f = r.fields
        headTitle.text = f.title ?: "JD 详情"

        tv(R.id.dvJobTitle, f.title ?: "（未识别到职位名）")
        tv(R.id.dvSalary, f.salary ?: "薪资未识别")
        tv(R.id.dvCompany, buildString {
            append(f.company ?: "公司未识别")
            JdUi.stageLabel(f.companyStage).takeIf { it.isNotEmpty() }?.let { append(" ").append(it) }
            f.companyScale?.takeIf { it.isNotBlank() }?.let { append(" · ").append(it) }
            f.companyIndustry?.takeIf { it.isNotBlank() }?.let { append(" · ").append(it) }
        })
        tv(R.id.dvLocation, r.location.ifBlank { "位置未识别" })
        tv(R.id.dvExpEdu, "${f.experience ?: "经验未识别"} / ${f.education ?: "学历未识别"}")

        val hrText = listOfNotNull(f.hrName, f.hrTitle).joinToString(" · ")
        findViewById<TextView>(R.id.dvHr).apply {
            text = hrText.ifBlank { "招聘者未识别" }
            visibility = if (hrText.isBlank() && f.hrCompany.isNullOrBlank()) View.GONE else View.VISIBLE
        }
        findViewById<TextView>(R.id.dvSkills).apply {
            text = if (f.skills.isEmpty()) "技能标签未识别" else f.skills.joinToString(" / ")
            visibility = View.VISIBLE
        }

        tv(R.id.dvTotal, JdUi.fmt(r.scoreTotal))
        tv(R.id.dvScoreMax, "/ ${JdUi.fmt(r.scoreMax)}")
        tv(R.id.dvTier, r.tier.ifBlank { "未评分" })
        tv(R.id.dvVerdict, r.verdict)
        tv(R.id.dvExpNote, "经验系数：${r.expNote.ifBlank { "—" }}")

        val parts = r.scoreParts
        tv(R.id.dvCommutePart, parts.getOrElse(0) { "通勤 —" })
        tv(R.id.dvBenefitPart, parts.getOrElse(1) { "待遇 —" })
        tv(R.id.dvSalaryPart, parts.getOrElse(2) { "薪资 —" })
        tv(R.id.dvExtraPart, parts.getOrElse(3) { "附加 —" })

        tv(R.id.dvCommuteText, r.commuteText.ifBlank { "通勤未计算" })
        tv(R.id.dvMatchScore, "${r.matchScore} / 100")
        tv(R.id.dvMatchDetail, r.matchDetail.ifBlank { "暂无可比字段" })
        statusBtn.text = r.status

        val dirLabel = JdAnalyzer.directionLabel(r.direction)
        aiStatus.text = buildString {
            append("方向：").append(dirLabel)
            append(" · 招呼语：").append(if (r.greeting.isNullOrBlank()) "未生成" else "已生成")
            append(" · 简历：").append(if (r.tailoredResumeMd.isNullOrBlank()) "未生成" else "已生成")
        }
        greetingPreview.text = r.greeting?.takeIf { it.isNotBlank() }
            ?: "招呼语会显示在这里，点卡片可全屏查看与微调"

        updateModeUi()
    }

    private fun tv(viewId: Int, text: String) {
        findViewById<TextView>(viewId).text = text
    }

    private fun updateModeUi() {
        listOf(
            modeMetroBtn to JobScorer.CommuteMode.METRO,
            modeWalkBtn to JobScorer.CommuteMode.WALK,
            modeManualBtn to JobScorer.CommuteMode.MANUAL,
        ).forEach { (btn, m) ->
            val on = mode == m
            btn.setBackgroundTintList(getColorStateList(if (on) R.color.qq_blue else R.color.qq_blue_soft))
            btn.setTextColor(getColor(if (on) R.color.white else R.color.qq_blue_dark))
        }
        // 手填模式下「公司最近站」没有意义，先收起来，免得点了一头雾水
        findViewById<View>(R.id.btnPickStation).visibility =
            if (mode == JobScorer.CommuteMode.MANUAL) View.GONE else View.VISIBLE
    }

    // ==================== 交互 ====================

    private fun switchMode(target: JobScorer.CommuteMode) {
        // 手填模式要先问分钟数，问完再算，所以不先切 UI
        if (target == JobScorer.CommuteMode.MANUAL) {
            askMinutes()
            return
        }
        if (target == mode) return
        mode = target
        updateModeUi()
        recompute(null)
    }

    /**
     * 手填门到门单程分钟。
     *
     * 这是「所在城市没有地铁」的兜底：不查路网、不要求配住处站、也不要求公司能定位，
     * 填一个时间照样出通勤分。
     */
    private fun askMinutes() {
        val input = EditText(this).apply {
            hint = "单程分钟，如 45"
            inputType = InputType.TYPE_CLASS_NUMBER or InputType.TYPE_NUMBER_FLAG_DECIMAL
            setText(record?.manualMinutes?.takeIf { it > 0 }?.let { JdUi.fmt(it) }.orEmpty())
            setPadding(40, 30, 40, 30)
        }
        AlertDialog.Builder(this)
            .setTitle("手填通勤分钟")
            .setMessage("所在城市没有地铁、或不想按路网算时用这个：填从家到公司的单程分钟（含步行与换乘）。")
            .setView(input)
            .setPositiveButton("按这个算") { _, _ ->
                val v = input.text.toString().trim().toDoubleOrNull() ?: 0.0
                if (v <= 0) {
                    JdUi.toast(this, "填一个大于 0 的分钟数")
                    return@setPositiveButton
                }
                mode = JobScorer.CommuteMode.MANUAL
                updateModeUi()
                recompute(null, v)
            }
            .setNegativeButton("取消", null)
            .show()
    }

    private fun recompute(manualStation: String?, manualMinutes: Double? = null) {
        val r = record ?: return
        JdUi.toast(this, "重算中…")
        JdUi.bg {
            val updated = runCatching {
                JdPipeline.analyze(this, r, mode, manualStation, manualMinutes)
            }.getOrElse {
                JdUi.toast(this, "重算失败：${it.message}")
                r
            }
            JdStores.records(this).upsert(updated)
            JdUi.ui(this) {
                record = updated
                bind(updated)
                JdUi.toast(this, "已更新：${JdUi.fmt(updated.scoreTotal)} 分 · ${updated.tier}")
            }
        }
    }

    private fun askStation() {
        val input = EditText(this).apply {
            hint = "公司最近的地铁站名"
            inputType = InputType.TYPE_CLASS_TEXT
            setText(record?.manualStation.orEmpty())
            setPadding(40, 30, 40, 30)
        }
        AlertDialog.Builder(this)
            .setTitle("手填公司最近站")
            .setMessage("POI 定位不准或没有高德 Key 时，直接指定一个站更靠谱；清空则恢复自动定位。")
            .setView(input)
            .setPositiveButton("重算") { _, _ ->
                recompute(input.text.toString().trim())
            }
            .setNegativeButton("取消", null)
            .show()
    }

    private fun pickStatus() {
        val r = record ?: return
        val items = JdRecord.ALL_STATUS.toTypedArray()
        AlertDialog.Builder(this)
            .setTitle("投递状态")
            .setItems(items) { _, which ->
                val updated = r.copy(status = items[which])
                record = updated
                statusBtn.text = updated.status
                JdUi.bg { JdStores.records(this).updateStatus(r.id, updated.status) }
            }
            .setNegativeButton("取消", null)
            .show()
    }

    private fun generateGreeting() {
        val r = record ?: return
        aiStatus.text = "正在生成招呼语…"
        JdUi.bg {
            runCatching { JdPipeline.greeting(this, r) }
                .onSuccess { result ->
                    val updated = JdStores.records(this).upsert(r.copy(greeting = result.text))
                    JdUi.ui(this) {
                        record = updated
                        bind(updated)
                        JdUi.toast(this, if (result.source == "ai") "招呼语已生成" else "AI 不可用，已用模板生成")
                        openText(JdTextActivity.KIND_GREETING)
                    }
                }
                .onFailure { e ->
                    Log.e(TAG, "生成招呼语失败", e)
                    JdUi.ui(this) {
                        aiStatus.text = "生成失败：${e.message}"
                        JdUi.toast(this, "生成失败：${e.message}")
                    }
                }
        }
    }

    private fun generateResume() {
        val r = record ?: return
        aiStatus.text = "正在定制简历（约 20~60 秒）…"
        JdUi.bg {
            runCatching { JdPipeline.tailoredResume(this, r) }
                .onSuccess { md ->
                    val updated = JdStores.records(this).upsert(r.copy(tailoredResumeMd = md))
                    JdUi.ui(this) {
                        record = updated
                        bind(updated)
                        JdUi.toast(this, "定制简历已生成")
                        openText(JdTextActivity.KIND_RESUME)
                    }
                }
                .onFailure { e ->
                    Log.e(TAG, "定制简历失败", e)
                    JdUi.ui(this) {
                        aiStatus.text = "定制失败：${e.message}"
                        JdUi.toast(this, "定制失败：${e.message}")
                    }
                }
        }
    }

    private fun openText(kind: String) {
        val r = record ?: return
        val content = when (kind) {
            JdTextActivity.KIND_GREETING -> r.greeting.orEmpty()
            else -> r.tailoredResumeMd.orEmpty()
        }
        if (content.isBlank()) {
            JdUi.toast(this, "还没有内容，先点生成")
            return
        }
        startActivity(
            Intent(this, JdTextActivity::class.java)
                .putExtra(JdTextActivity.EXTRA_ID, r.id)
                .putExtra(JdTextActivity.EXTRA_KIND, kind)
        )
    }

    private fun confirmDelete() {
        val r = record ?: return
        AlertDialog.Builder(this)
            .setTitle("删除档案")
            .setMessage("删除后这份 JD 的评分、招呼语、定制简历都会一起删掉，无法撤销。")
            .setPositiveButton("删除") { _, _ ->
                JdUi.bg {
                    JdStores.records(this).delete(r.id)
                    JdUi.ui(this) { finish() }
                }
            }
            .setNegativeButton("取消", null)
            .show()
    }

    companion object {
        const val EXTRA_ID = "jd_id"

        /** AI 失败时连堆栈一起打出来，否则用户只看到半行 message，没法定位。 */
        private const val TAG = "JdDetail"
    }
}
