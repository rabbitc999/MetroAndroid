package com.rabbitc.subway.activity

import android.content.Intent
import android.os.Bundle
import android.view.View
import android.widget.EditText
import android.widget.TextView
import androidx.appcompat.app.AppCompatActivity
import com.rabbitc.subway.R
import com.rabbitc.subway.jd.JdStores
import com.rabbitc.subway.jd.JdUi
import com.rabbitc.subway.jd.parse.AiConfig
import com.rabbitc.subway.jd.parse.ScoringConfig
import com.rabbitc.subway.jd.parse.UserProfile

/**
 * 求职设置：DeepSeek Key / 评分口径 / 个人信息与求职期望 / 简历主稿入口。
 *
 * 三份配置分别落 `filesDir/jd/` 下的 ai.json、scoring.json、profile.json；
 * 口径全暴露成输入框，别人用这套代码时不用改代码就能改观感。
 */
class JdSettingsActivity : AppCompatActivity() {

    private lateinit var store: com.rabbitc.subway.jd.parse.ProfileStore

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContentView(R.layout.activity_jd_settings)
        store = JdStores.profile(this)

        findViewById<View>(R.id.jdSetBackBtn).setOnClickListener { finish() }
        findViewById<View>(R.id.jdSetSaveBtn).setOnClickListener { save() }
        findViewById<View>(R.id.btnResetScoring).setOnClickListener { fillScoring(ScoringConfig.DEFAULT) }
        findViewById<View>(R.id.jdResumeMainRow).setOnClickListener {
            startActivity(
                Intent(this, JdTextActivity::class.java)
                    .putExtra(JdTextActivity.EXTRA_KIND, JdTextActivity.KIND_MAIN_RESUME)
            )
        }

        JdUi.bg {
            val profile = store.loadProfile()
            val ai = store.loadAiConfig()
            val cfg = store.loadScoringConfig()
            val resumeLen = store.loadResumeMd().lines().size
            JdUi.ui(this) {
                fillProfile(profile)
                fillAi(ai)
                fillScoring(cfg)
                findViewById<TextView>(R.id.tvResumeMainHint).text =
                    "AI 定制的基线，当前 $resumeLen 行；点开可编辑并导出 PDF"
            }
        }
    }

    // ==================== 回填 ====================

    private fun fillAi(c: AiConfig) {
        ed(R.id.edKey, c.apiKey)
        ed(R.id.edBaseUrl, c.baseUrl)
        ed(R.id.edModel, c.model)
    }

    private fun fillScoring(c: ScoringConfig) {
        ed(R.id.edCommuteFull, num(c.commuteFull))
        ed(R.id.edCommuteZero, num(c.commuteZeroMinutes))
        ed(R.id.edSalaryFullK, num(c.salaryFullK))
        ed(R.id.edTierDirect, num(c.tierDirect))
        ed(R.id.edTierKey, num(c.tierKey))
        ed(R.id.edTierMaybe, num(c.tierMaybe))
        ed(R.id.edTierWatch, num(c.tierWatch))
    }

    private fun fillProfile(p: UserProfile) {
        ed(R.id.edName, p.name)
        ed(R.id.edDegree, p.degree)
        ed(R.id.edPhone, p.phone)
        ed(R.id.edEmail, p.email)
        ed(R.id.edMajor, p.major)
        ed(R.id.edGradYear, p.graduationYear.toString())
        ed(R.id.edExpectCity, p.expectCity.orEmpty())
        ed(R.id.edExpectSalary, p.expectSalary.orEmpty())
        ed(R.id.edExpectExperience, p.expectExperience.orEmpty())
        ed(R.id.edExpectEducation, p.expectEducation.orEmpty())
        ed(R.id.edExpectKeywords, p.expectKeywords.orEmpty())
        ed(R.id.edIndustries, p.preferredIndustries.joinToString(","))
        ed(R.id.edTags, p.preferredTags.joinToString(","))
    }

    // ==================== 保存 ====================

    private fun save() {
        JdUi.bg {
            val oldProfile = store.loadProfile()
            val profile = oldProfile.copy(
                name = txt(R.id.edName),
                degree = txt(R.id.edDegree),
                phone = txt(R.id.edPhone),
                email = txt(R.id.edEmail),
                major = txt(R.id.edMajor),
                graduationYear = txt(R.id.edGradYear).toIntOrNull() ?: oldProfile.graduationYear,
                expectCity = txt(R.id.edExpectCity).ifBlank { null },
                expectSalary = txt(R.id.edExpectSalary).ifBlank { null },
                expectExperience = txt(R.id.edExpectExperience).ifBlank { null },
                expectEducation = txt(R.id.edExpectEducation).ifBlank { null },
                expectKeywords = txt(R.id.edExpectKeywords).ifBlank { null },
                preferredIndustries = splitCsv(txt(R.id.edIndustries)),
                preferredTags = splitCsv(txt(R.id.edTags)),
            )
            store.saveProfile(profile)

            store.saveAiConfig(
                AiConfig(
                    baseUrl = txt(R.id.edBaseUrl).ifBlank { "https://api.deepseek.com/v1" },
                    model = txt(R.id.edModel).ifBlank { "deepseek-chat" },
                    apiKey = txt(R.id.edKey),
                )
            )

            val old = store.loadScoringConfig()
            store.saveScoringConfig(
                old.copy(
                    commuteFull = numOr(R.id.edCommuteFull, old.commuteFull),
                    commuteZeroMinutes = numOr(R.id.edCommuteZero, old.commuteZeroMinutes),
                    salaryFullK = numOr(R.id.edSalaryFullK, old.salaryFullK),
                    tierDirect = numOr(R.id.edTierDirect, old.tierDirect),
                    tierKey = numOr(R.id.edTierKey, old.tierKey),
                    tierMaybe = numOr(R.id.edTierMaybe, old.tierMaybe),
                    tierWatch = numOr(R.id.edTierWatch, old.tierWatch),
                )
            )

            JdUi.ui(this) {
                JdUi.toast(this, "已保存")
                finish()
            }
        }
    }

    // ==================== 小工具 ====================

    private fun ed(id: Int, value: String?) {
        findViewById<EditText>(id).setText(value.orEmpty())
    }

    private fun txt(id: Int): String = findViewById<EditText>(id).text.toString().trim()

    private fun numOr(id: Int, fallback: Double): Double {
        val v = txt(id).toDoubleOrNull()
        return if (v == null || v <= 0) fallback else v
    }

    private fun splitCsv(raw: String): List<String> =
        raw.split(',', '，', '、', ' ')
            .map { it.trim() }
            .filter { it.isNotEmpty() }

    private fun num(v: Double): String =
        if (v == v.toLong().toDouble()) v.toLong().toString() else v.toString()
}
