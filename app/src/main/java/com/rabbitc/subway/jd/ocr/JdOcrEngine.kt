package com.rabbitc.subway.jd.ocr

import com.rabbitc.subway.jd.parse.JdLine
import android.content.Context
import android.net.Uri

/**
 * 截图文字识别引擎抽象。
 *
 * full 版由 ML Kit 中文离线模型实现，lite 版不打包 OCR 模型（工厂返回 null，
 * 导入页降级为纯文本粘贴）。具体实现放在 flavor 源集里，main 通过
 * [JdOcrLoader] 反射取用，避免 main 直接依赖 ML Kit。
 */
interface JdOcrEngine {
    /** 识别单张图片（相册 URI），输出归一化坐标的文本行。 */
    suspend fun recognize(context: Context, uri: Uri): List<JdLine>

    fun close()
}

/**
 * 在 main 源集里加载 flavor 提供的 OCR 实现。
 *
 * 两个 flavor 都提供同名文件 `jd/ocr/JdOcrProvider.kt`（JVM 类名一致），
 * 只有返回值不同：full 给 [JdOcrEngine] 实例，lite 给 null。
 * 用反射而不是直接引用，是为了让 main 不依赖 ML Kit —— lite 版可以不打包那 20MB 模型。
 */
object JdOcrLoader {

    private const val PROVIDER = "com.rabbitc.subway.jd.ocr.JdOcrProviderKt"

    fun create(): JdOcrEngine? = runCatching {
        val m = Class.forName(PROVIDER).getDeclaredMethod("createJdOcr")
        m.invoke(null) as? JdOcrEngine
    }.getOrNull()
}
