package com.rabbitc.subway.jd.ai

import com.rabbitc.subway.jd.parse.AiConfig
import kotlinx.serialization.Serializable
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.add
import kotlinx.serialization.json.buildJsonObject
import kotlinx.serialization.json.put
import kotlinx.serialization.json.putJsonArray
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.RequestBody.Companion.toRequestBody
import java.io.IOException
import java.util.concurrent.TimeUnit

/** 端点配置复用 parse.AiConfig（baseUrl/model/temperature/maxOutputTokens/apiKey）。 */
typealias Endpoint = AiConfig

/**
 * OpenAI 兼容聊天客户端（参考 ai-companion OpenAiCompatibleClient，非流式精简版）。
 *
 * DeepSeek：baseUrl=https://api.deepseek.com/v1, model=deepseek-chat。
 * API Key 仅在请求头中使用，不写日志。
 */
open class AiClient(
    private val http: OkHttpClient = OkHttpClient.Builder()
        .connectTimeout(20, TimeUnit.SECONDS)
        .readTimeout(180, TimeUnit.SECONDS)
        .writeTimeout(60, TimeUnit.SECONDS)
        .build(),
) {
    @Serializable
    data class Message(val role: String, val content: String)

    private val json = Json { ignoreUnknownKeys = true; isLenient = true }

    class AiException(message: String, val statusCode: Int = -1) : Exception(message)

    /**
     * 非流式补全。返回 assistant 文本。
     *
     * `open` 只为单元测试能覆写它截获「真正发出去的 messages」，运行时没有子类。
     */
    open fun complete(endpoint: Endpoint, messages: List<Message>): String {
        val body = buildJsonObject {
            put("model", endpoint.model)
            put("temperature", endpoint.temperature)
            put("max_tokens", endpoint.maxOutputTokens)
            put("stream", false)
            putJsonArray("messages") {
                messages.forEach {
                    add(buildJsonObject {
                        put("role", it.role)
                        put("content", it.content)
                    })
                }
            }
        }.toString()

        val request = Request.Builder()
            .url(normalizeUrl(endpoint.baseUrl))
            .header("Authorization", "Bearer ${endpoint.apiKey}")
            .post(body.toRequestBody("application/json".toMediaType()))
            .build()
        try {
            http.newCall(request).execute().use { resp ->
                val text = resp.body?.string().orEmpty()
                if (!resp.isSuccessful) throw AiException("HTTP ${resp.code}: ${text.take(300)}", resp.code)
                val parsed = json.decodeFromString(Response.serializer(), text)
                return parsed.choices.firstOrNull()?.message?.content.orEmpty()
            }
        } catch (e: IOException) {
            throw AiException("网络错误：${e.message}")
        }
    }

    @Serializable
    data class Response(val choices: List<Choice> = emptyList()) {
        @Serializable
        data class Choice(val message: Message? = null)
    }

    companion object {
        /** 用户可填 `https://host/v1` 或 `https://host/v1/chat/completions`。 */
        fun normalizeUrl(baseUrl: String): String {
            val t = baseUrl.trim().trimEnd('/')
            return if (t.endsWith("/chat/completions")) t else "$t/chat/completions"
        }
    }
}
