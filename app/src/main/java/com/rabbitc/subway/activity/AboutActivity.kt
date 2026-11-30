package com.rabbitc.subway.activity

import android.content.Intent
import android.net.Uri
import android.os.Bundle
import android.view.View
import android.widget.TextView
import android.widget.Toast
import androidx.appcompat.app.AppCompatActivity
import com.rabbitc.subway.R

/**
 * 关于作者页（原为 dialog_about.xml + AlertDialog，现已改成独立全屏页）。
 * 页面结构由 activity_about.xml 定义，这里只负责标题、返回与两个外链。
 */
class AboutActivity : AppCompatActivity() {

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        title = "关于"
        setContentView(R.layout.activity_about)

        findViewById<TextView>(R.id.editorTitle).text = "关于"
        findViewById<View>(R.id.editorBackBtn).setOnClickListener { finish() }
        findViewById<TextView>(R.id.aboutVersion).text = appVersionName()

        findViewById<View>(R.id.aboutGithubRow).setOnClickListener {
            openUrl("https://github.com/rabbitc999/MetroAndroid")
        }
        findViewById<View>(R.id.aboutBilibiliRow).setOnClickListener { openBilibiliSpace() }
    }

    /** 版本号从包信息里读，避免依赖 BuildConfig（本项目未开启 buildConfig 生成）。 */
    private fun appVersionName(): String = try {
        val info = packageManager.getPackageInfo(packageName, 0)
        info.versionName ?: "1.0"
    } catch (error: Exception) {
        "1.0"
    }

    private fun openUrl(url: String) {
        try {
            startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(url)))
        } catch (error: Exception) {
            Toast.makeText(this, "无法打开链接", Toast.LENGTH_SHORT).show()
        }
    }

    /** 优先用 bilibili:// 拉起客户端，未安装时回退到网页。 */
    private fun openBilibiliSpace() {
        try {
            startActivity(Intent(Intent.ACTION_VIEW, Uri.parse("bilibili://space/291318539"))
                .setPackage("tv.danmaku.bili"))
        } catch (error: Exception) {
            openUrl("https://space.bilibili.com/291318539")
        }
    }
}
