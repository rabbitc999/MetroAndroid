package com.rabbitc.subway.jd.chat

import android.content.Context
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.util.Base64
import java.io.ByteArrayOutputStream
import java.io.File

/**
 * 会话图片存储（dsh 的 spill 思路：大内容外置，事件只记地址）。
 *
 * 图片压到最长边 1024、JPEG 0.8，存 `filesDir/jd/chats/images/<jdId>_<seq>_<n>.jpg`。
 * 发送时读回并编码为 OpenAI vision 需要的 base64 data-url。
 */
class ChatImageStore(private val dir: File) {
    private val imagesDir = File(dir, "images").apply { mkdirs() }

    fun save(jdId: String, seq: Long, index: Int, bitmap: Bitmap): String {
        val scaled = scale(bitmap, 1024)
        val name = "${jdId.safeName()}_${seq}_${index}.jpg"
        val out = File(imagesDir, name)
        ByteArrayOutputStream().use { bos ->
            scaled.compress(Bitmap.CompressFormat.JPEG, 80, bos)
            out.writeBytes(bos.toByteArray())
        }
        if (scaled !== bitmap) scaled.recycle()
        return name
    }

    /** 聊天里渲染缩略图 / 全屏预览用；文件被清理时返回 null。 */
    fun file(name: String): File? = File(imagesDir, name).takeIf { it.isFile }

    fun dataUrl(name: String): String? {
        val f = File(imagesDir, name)
        if (!f.exists()) return null
        val b64 = Base64.encodeToString(f.readBytes(), Base64.NO_WRAP)
        return "data:image/jpeg;base64,$b64"
    }

    fun delete(vararg names: String) {
        names.forEach { File(imagesDir, it).delete() }
    }

    fun deleteJd(jdId: String) {
        imagesDir.listFiles { f -> f.name.startsWith(jdId.safeName() + "_") }?.forEach { it.delete() }
    }

    private fun scale(src: Bitmap, max: Int): Bitmap {
        val w = src.width; val h = src.height
        if (w <= max && h <= max) return src
        val ratio = if (w > h) max.toFloat() / w else max.toFloat() / h
        return Bitmap.createScaledBitmap(src, (w * ratio).toInt().coerceAtLeast(1),
            (h * ratio).toInt().coerceAtLeast(1), true)
    }

    private fun String.safeName() = map { if (it.isLetterOrDigit() || it == '-' || it == '_') it else '_' }.joinToString("")

    companion object {
        fun from(context: Context) = ChatImageStore(File(context.filesDir, "jd/chats"))
    }
}

/** 每条 JD 一份会话日志。 */
class ChatSessionStore(private val dir: File) {
    init { dir.mkdirs() }

    fun log(jdId: String): EventLog = EventLog(File(dir, "${jdId.safeName()}.jsonl"))

    fun delete(jdId: String) {
        File(dir, "${jdId.safeName()}.jsonl").delete()
    }

    private fun String.safeName() = map { if (it.isLetterOrDigit() || it == '-' || it == '_') it else '_' }.joinToString("")

    companion object {
        fun from(context: Context) = ChatSessionStore(File(context.filesDir, "jd/chats"))
    }
}
