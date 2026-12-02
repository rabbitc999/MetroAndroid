package com.rabbitc.subway.jd.parse

import kotlin.math.round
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
    /**
     * 旧口径：直接按 BOSS 标签查表。仅在拿不到「我的经验年限」时兜底
     * （见 [ExperienceRules] 的新算法：按「要求年限 − 我的年限」的差值曲线折损）。
     */
    val experienceFactors: Map<String, Double> = mapOf(
        "不限" to 1.0, "应届" to 1.0, "1年以内" to 1.0,
        "1-3年" to 0.90, "3-5年" to 0.8, "5-10年" to 0.6, "10年以上" to 0.0,
    ),

    // ---- 经验折损曲线（与通勤同思路：tanh，差值越大折得越狠） ----
    /** 最大折损比例：0.4 = 系数最低到 0.6。 */
    val expPenaltyMax: Double = 0.4,
    /** 年差达到几年时吃满折损。 */
    val expGapZero: Double = 5.0,
    /** 曲线陡度：差值 1 年时的折损 ≈ 该值的一半。 */
    val expAlpha: Double = 0.35,
    /** 岗位要求年限无法识别时的兜底系数。 */
    val expUnknownFactor: Double = 1.0,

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
    // ==================== 比例换算 ====================

    /** 待遇四项满分合计。 */
    fun benefitFull(): Double =
        benefitInsuranceMax + benefitLeaveMax + benefitOvertimeMax + benefitAllowanceMax

    /** 附加项满分合计（5 项 × 单项分值）。 */
    fun extraFull(): Double = extraEach * 5

    /** 评分上限（通勤 + 待遇 + 薪资 + 附加）。 */
    fun totalMax(): Double = commuteFull + benefitFull() + salaryMax + extraFull()

    /** 四大项占比（百分比，四舍五入到 1 位）。 */
    fun weights(): List<Double> {
        val total = totalMax().takeIf { it > 0 } ?: return listOf(0.0, 0.0, 0.0, 0.0)
        return listOf(commuteFull, benefitFull(), salaryMax, extraFull())
            .map { round(it / total * 1000) / 10.0 }
    }

    /**
     * 按「四项满分」重建配置 —— 这就是 UI 上的「自定义评分比例」。
     *
     * 待遇内部四项按原比例缩放（默认 5 : 15 : 15 : 5），附加分由满分反推单项分值，
     * 所以只改比例不会改变各维度内部的高低关系。
     */
    fun withScale(
        commuteFull: Double,
        benefitFull: Double,
        salaryMax: Double,
        extraFull: Double,
    ): ScoringConfig {
        val oldBenefit = benefitFull().takeIf { it > 0 } ?: 40.0
        val k = benefitFull / oldBenefit
        return copy(
            commuteFull = commuteFull.coerceAtLeast(0.0),
            benefitInsuranceMax = round(benefitInsuranceMax * k),
            benefitLeaveMax = round(benefitLeaveMax * k),
            benefitOvertimeMax = round(benefitOvertimeMax * k),
            benefitAllowanceMax = round(benefitAllowanceMax * k),
            salaryMax = salaryMax.coerceAtLeast(0.0),
            extraEach = round((extraFull.coerceAtLeast(0.0)) / 5),
        )
    }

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
