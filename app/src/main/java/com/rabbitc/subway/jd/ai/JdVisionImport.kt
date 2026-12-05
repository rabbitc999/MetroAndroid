package com.rabbitc.subway.jd.ai

import android.content.Context
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.net.Uri
import android.util.Base64
import com.rabbitc.subway.jd.JdPipeline
import com.rabbitc.subway.jd.JdStores
import com.rabbitc.subway.jd.parse.JdRules
import java.io.ByteArrayOutputStream
import kotlin.math.max

/**
 * 图片导入 JD：用视觉模型把招聘截图转成纯文本，再交给现有 JdParser 建档案。
 *
 * OCR 模块已删除，这里不再走本地识别；所有识别都在用户配置的 OpenAI 兼容端点上完成。
 * 图片先压到最长边 1600、JPEG 85，再按 vision 要求编码成 base64 data-url，避免请求过大。
 */
object JdVisionImport {

    private const val MAX_EDGE = 1600
    private val PROMPT = """
        你是招聘信息抽取助手。请读取这张 JD 截图，只输出一个 JSON 对象，不要输出 JSON 以外的任何文字：
        {
          "rawText": "完整 JD 正文，保留原文顺序与换行",
          "title": "职位名",
          "company": "公司全称（注意公司卡片、侧栏、logo 旁、页面底部的公司名）",
          "salary": "如 15-25K·13薪",
          "salaryMinK": 15,
          "salaryMaxK": 25,
          "salaryMonths": 13,
          "city": "深圳",
          "district": "南山区",
          "area": "西乡",
          "address": "公司详细地址，如 宝安区雪花科创城 1 栋 6 楼",
          "experience": "1-3年",
          "education": "本科",
          "companyStage": "已上市",
          "companyScale": "1000-9999人",
          "companyIndustry": "智能硬件",
          "companyWebsite": "公司官网，没有填 null",
          "jobType": "全职",
          "department": "研发部",
          "headcount": "招 2 人",
          "workSchedule": "双休",
          "publishedAt": "3 天前",
          "deadline": "2026-12-31",
          "skills": ["C", "FreeRTOS"],
          "responsibilities": ["职责原文 1", "职责原文 2"],
          "requirements": ["要求原文 1", "要求原文 2"],
          "welfare": ["五险一金", "双休"],
          "hrName": "黄女士",
          "hrCompany": "安克创新",
          "hrTitle": "HR"
        }
        看不清或截图里没有的字段填 null；数组没有内容填 []；不要编造。
        rawText 必须尽量完整，职位描述和任职要求要逐条保留。
    """.trimIndent()

    /** 阻塞调用，调用方放后台线程；返回结构化字段 + 合并后的原文。 */
    fun recognize(context: Context, uri: Uri, rules: JdRules = JdRules.DEFAULT): JdVisionImportParser.Result {
        val dataUrl = imageDataUrl(context, uri)
            ?: throw IllegalStateException("图片读取失败")
        val cfg = JdStores.profile(context).loadAiConfig()
        val endpoint = cfg.copy(apiKey = JdPipeline.resolveKey(context, cfg.apiKey))
        if (endpoint.apiKey.isBlank()) throw IllegalStateException("先在设置里填 AI API Key")
        val answer = AiClient().complete(
            endpoint,
            listOf(AiClient.Message("user", PROMPT, listOf(dataUrl))),
        )
        if (answer.isBlank()) throw IllegalStateException("没有识别到内容")
        return JdVisionImportParser.parse(answer, rules)
    }

    private fun imageDataUrl(context: Context, uri: Uri): String? {
        val bitmap = context.contentResolver.openInputStream(uri)?.use {
            BitmapFactory.decodeStream(it)
        } ?: return null
        val scaled = scale(bitmap, MAX_EDGE)
        val bytes = ByteArrayOutputStream().use { out ->
            scaled.compress(Bitmap.CompressFormat.JPEG, 85, out)
            out.toByteArray()
        }
        if (scaled !== bitmap) scaled.recycle()
        val b64 = Base64.encodeToString(bytes, Base64.NO_WRAP)
        return "data:image/jpeg;base64,$b64"
    }

    private fun scale(src: Bitmap, maxEdge: Int): Bitmap {
        val longest = max(src.width, src.height)
        if (longest <= maxEdge) return src
        val ratio = maxEdge.toFloat() / longest
        return Bitmap.createScaledBitmap(
            src,
            (src.width * ratio).toInt().coerceAtLeast(1),
            (src.height * ratio).toInt().coerceAtLeast(1),
            true,
        )
    }

}
