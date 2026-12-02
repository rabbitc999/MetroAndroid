package com.rabbitc.subway.jd.parse

import kotlinx.serialization.Serializable

/** OCR 行：文本 + 包围盒（相对图片宽高的比例坐标，用于侧栏/浮层过滤）。 */
data class JdLine(
    val text: String,
    val left: Float = 0f,
    val top: Float = 0f,
    val right: Float = 0f,
    val bottom: Float = 0f,
) {
    val isEmpty: Boolean get() = text.isBlank()
}

/** 解析出的 JD 结构化字段，口径对齐 boss-agent-cli 评分器（match_score.py 的 JobItem）。 */
@Serializable
data class JdFields(
    var title: String? = null,
    var salary: String? = null,
    var salaryMinK: Int? = null,
    var salaryMaxK: Int? = null,
    var salaryMonths: Int? = null,
    var city: String? = null,
    var district: String? = null,
    var area: String? = null,
    var experience: String? = null,
    var education: String? = null,
    var hrName: String? = null,
    var hrCompany: String? = null,
    var hrTitle: String? = null,
    var skills: List<String> = emptyList(),
    var company: String? = null,
    var companyStage: String? = null,
    var companyScale: String? = null,
    var companyIndustry: String? = null,
    var jdText: String? = null,
    var responsibilities: List<String> = emptyList(),
    var requirements: List<String> = emptyList(),
    var welfare: List<String> = emptyList(),
) {
    /** 是否拿到了最少可用信息（评分器可跑）。 */
    val usable: Boolean get() = !title.isNullOrBlank() && !salary.isNullOrBlank()
}
