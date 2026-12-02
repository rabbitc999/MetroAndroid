package com.rabbitc.subway.jd.ocr

import android.content.Context
import android.net.Uri
import com.google.mlkit.vision.common.InputImage
import com.google.mlkit.vision.text.TextRecognition
import com.google.mlkit.vision.text.chinese.ChineseTextRecognizerOptions
import com.rabbitc.subway.jd.parse.JdLine
import kotlinx.coroutines.suspendCancellableCoroutine

/**
 * ML Kit 中文文本识别（bundled 离线模型，无需 GMS）。
 *
 * 输出按行展平为 [JdLine]（坐标归一化到图片宽高比例，供解析器侧栏过滤）。
 */
class JdOcr : JdOcrEngine {

    private val recognizer by lazy {
        TextRecognition.getClient(ChineseTextRecognizerOptions.Builder().build())
    }

    /** 识别单张图片（相册 URI）。 */
    override suspend fun recognize(context: Context, uri: Uri): List<JdLine> {
        val image = InputImage.fromFilePath(context, uri)
        return recognize(image)
    }

    suspend fun recognize(image: InputImage): List<JdLine> =
        suspendCancellableCoroutine { cont ->
            recognizer.process(image)
                .addOnSuccessListener { result ->
                    val w = image.width.toFloat().coerceAtLeast(1f)
                    val h = image.height.toFloat().coerceAtLeast(1f)
                    val lines = result.textBlocks.flatMap { block ->
                        block.lines.map { line ->
                            val box = line.boundingBox
                            JdLine(
                                text = line.text,
                                left = (box?.left ?: 0) / w,
                                top = (box?.top ?: 0) / h,
                                right = (box?.right ?: 0) / w,
                                bottom = (box?.bottom ?: 0) / h,
                            )
                        }
                    }
                    cont.resumeWith(Result.success(lines))
                }
                .addOnFailureListener { e ->
                    cont.resumeWith(Result.failure(RuntimeException("OCR 失败: ${e.message}", e)))
                }
        }

    override fun close() {
        recognizer.close()
    }
}

/** full flavor：提供 ML Kit 实现（main 侧通过 JdOcrLoader 反射调用）。 */
fun createJdOcr(): JdOcrEngine? = JdOcr()
