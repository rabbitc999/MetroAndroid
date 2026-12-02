package com.rabbitc.subway.update

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

/**
 * 版本比较是这段逻辑里唯一会「悄悄判错」的地方：
 * 判新了会天天弹窗，判旧了等于没有更新通道。所以单独钉几条。
 */
class UpdateCheckerTest {

    @Test
    fun `tag 带 v 前缀也能比`() {
        assertTrue(UpdateChecker.isNewer("v1.2.0", "1.0.0"))
        assertTrue(UpdateChecker.isNewer("v1.0.0", "0.9.9"))
    }

    @Test
    fun `本机版本带 flavor 后缀时按数字段比较`() {
        // versionName 实际是 1.0.0-full / 1.0.0-lite
        assertFalse(UpdateChecker.isNewer("v1.0.0", "1.0.0-full"))
        assertTrue(UpdateChecker.isNewer("v1.0.1", "1.0.0-lite"))
    }

    @Test
    fun `按数字比而不是按字符串比`() {
        assertTrue(UpdateChecker.isNewer("v1.10.0", "1.9.0"))
        assertTrue(UpdateChecker.isNewer("v1.2.0", "1.10.0").not())
    }

    @Test
    fun `位数不同时缺失位按 0 算`() {
        assertFalse(UpdateChecker.isNewer("v1.0", "1.0.1"))
        assertTrue(UpdateChecker.isNewer("v1.0.1", "1.0"))
        assertFalse(UpdateChecker.isNewer("v1.0.0", "1.0"))
    }

    @Test
    fun `远端解析不出数字时不误报`() {
        assertFalse(UpdateChecker.isNewer(null, "1.0.0"))
        assertFalse(UpdateChecker.isNewer("", "1.0.0"))
        assertFalse(UpdateChecker.isNewer("nightly", "1.0.0"))
    }

    // ==================== 发行版资产挑选 ====================

    private val release = """
        {"tag_name":"v1.2.0","html_url":"https://github.com/rabbitc999/MetroAndroid/releases/tag/v1.2.0",
         "assets":[
           {"name":"app-full-release.apk","browser_download_url":"https://x/full.apk"},
           {"name":"app-lite-release.apk","browser_download_url":"https://x/lite.apk"},
           {"name":"notes.txt","browser_download_url":"https://x/notes.txt"}
         ]}
    """.trimIndent()

    @Test
    fun `lite 版挑 lite 包，full 版挑 full 包`() {
        val root = com.google.gson.JsonParser.parseString(release).asJsonObject
        assertEquals("https://x/lite.apk", UpdateChecker.pickApk(root, lite = true))
        assertEquals("https://x/full.apk", UpdateChecker.pickApk(root, lite = false))
    }

    @Test
    fun `没有同名包时退回第一个 apk，没有 apk 时返回空`() {
        val onlyLite = com.google.gson.JsonParser
            .parseString("""{"assets":[{"name":"app.apk","browser_download_url":"https://x/only.apk"}]}""")
            .asJsonObject
        assertEquals("https://x/only.apk", UpdateChecker.pickApk(onlyLite, lite = false))

        val noApk = com.google.gson.JsonParser
            .parseString("""{"assets":[{"name":"notes.txt","browser_download_url":"https://x/n.txt"}]}""")
            .asJsonObject
        assertNull(UpdateChecker.pickApk(noApk, lite = false))

        val noAssets = com.google.gson.JsonParser.parseString("""{"tag_name":"v1"}""").asJsonObject
        assertNull(UpdateChecker.pickApk(noAssets, lite = false))
    }
}
