package com.rabbitc.subway.jd.parse

import kotlinx.serialization.Serializable
import kotlinx.serialization.json.Json

/**
 * 评分口径配置（全部可动态覆盖，JSON 持久化）。
 *
 * 默认值逐项对齐 boss-agent-cli `job-search/score.py`（2026-11-27 校准版）；
 * 团队其他人可按自己的通勤/薪资观感改 `scoring.json`，不影响代码。
 */
@Serializable
data class ScoringConfig(
    // ---- 通勤（tanh 曲线）----
    val commuteFull: Double = 20.0,
    val commuteZeroMinutes: Double = 180.0,       // 单程 >= 此值记 0 分
    val commuteAlpha: Double = 0.007292925,       // 80 分钟 = 10 分锚点
    // METRO 模式：地铁分钟 + (站距km×10 + 20) 接驳步行
    val metroWalkMinutesPerKm: Double = 10.0,
    val metroWalkBaseMinutes: Double = 20.0,
    // WALK 模式（纯步行，不坐地铁）：距离km×12 + 基准10
    val walkMinutesPerKm: Double = 12.0,
    val walkBaseMinutes: Double = 10.0,

    // ---- 薪资（tanh，5k 生存线 / 20k 满分）----
    val salaryZeroK: Double = 5.0,
    val salaryFullK: Double = 20.0,
    val salaryMax: Double = 20.0,
    val salaryAlpha: Double = 0.32425,

    // ---- 待遇（0~40）----
    val benefitInsuranceMax: Double = 5.0,
    val benefitLeaveMax: Double = 15.0,
    val benefitOvertimeMax: Double = 15.0,
    val benefitAllowanceMax: Double = 5.0,

    // ---- 附加 ----
    val extraEach: Double = 2.0,
    val fitThreshold: Double = 0.60,

    // ---- 经验缩水系数（乘总分）----
    val experienceFactors: Map<String, Double> = mapOf(
        "不限" to 1.0, "应届" to 1.0, "1年以内" to 1.0,
        "1-3年" to 0.90, "3-5年" to 0.8, "5-10年" to 0.6, "10年以上" to 0.0,
    ),

    // ---- 档位阈值 ----
    val tierDirect: Double = 80.0,
    val tierKey: Double = 70.0,
    val tierMaybe: Double = 55.0,
    val tierWatch: Double = 50.0,

    // ---- 字段匹配评分（match_score.py 口径）的权重 ----
    val matchCity: Int = 25,
    val matchSalary: Int = 25,
    val matchExperience: Int = 20,
    val matchEducation: Int = 15,
    val matchKeyword: Int = 10,
    val matchWelfare: Int = 5,

    // ---- 学历序（match 口径用）----
    val educationOrder: List<String> = listOf(
        "初中及以下", "高中", "中专/中技", "大专", "本科", "硕士", "博士",
    ),
) {
    companion object {
        val DEFAULT = ScoringConfig()

        private val json = Json { ignoreUnknownKeys = true }

        /** 从 JSON 读配置；坏文件/缺字段按默认值兜底。 */
        fun fromJson(text: String?): ScoringConfig {
            if (text.isNullOrBlank()) return DEFAULT
            return runCatching { json.decodeFromString(serializer(), text) }.getOrDefault(DEFAULT)
        }
    }
}
