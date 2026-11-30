package com.rabbitc.subway.activity

import android.os.Bundle
import android.view.View
import android.widget.EditText
import android.widget.TextView
import android.widget.Toast
import androidx.appcompat.app.AppCompatActivity
import androidx.appcompat.widget.SwitchCompat
import com.rabbitc.subway.R
import com.rabbitc.subway.utils.FutureMode

/** 设置页：高德 Web 服务 API Key + 未来模式开关，界面由 activity_setting.xml 定义。 */
class SettingActivity : AppCompatActivity() {
    private lateinit var keyInput: EditText
    private lateinit var statusView: TextView
    private lateinit var futureSwitch: SwitchCompat
    private lateinit var futureStatus: TextView

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        title = "设置"
        setContentView(R.layout.activity_setting)
        findViewById<TextView>(R.id.editorTitle).text = "设置"

        FutureMode.init(this)

        keyInput = findViewById(R.id.amapKeyInput)
        statusView = findViewById(R.id.amapKeyStatus)
        futureSwitch = findViewById(R.id.amapFutureModeSwitch)
        futureStatus = findViewById(R.id.amapFutureModeStatus)

        keyInput.setText(currentKey())
        keyInput.setSelection(keyInput.text?.length ?: 0)

        findViewById<View>(R.id.editorBackBtn).setOnClickListener { finish() }
        findViewById<View>(R.id.amapKeySaveBtn).setOnClickListener { saveKey() }
        findViewById<View>(R.id.amapKeyClearBtn).setOnClickListener { clearKey() }

        setupFutureMode()
        refreshStatus()
    }

    private fun setupFutureMode() {
        futureSwitch.isChecked = FutureMode.isEnabled()
        refreshFutureStatus()
        futureSwitch.setOnCheckedChangeListener { _, checked ->
            FutureMode.setEnabled(this, checked)
            refreshFutureStatus()
            Toast.makeText(
                this,
                if (checked) "未来模式已开启，返回查询页重新规划即可生效" else "未来模式已关闭",
                Toast.LENGTH_SHORT
            ).show()
        }
    }

    private fun refreshFutureStatus() {
        futureStatus.text = if (FutureMode.isEnabled()) {
            "已开启 · 规划时包含未开通线路与远期站点"
        } else {
            "已关闭 · 仅规划已开通线路"
        }
    }

    private fun preferences() = getSharedPreferences("amap_settings", MODE_PRIVATE)

    private fun currentKey(): String = preferences().getString("amap_api_key", "").orEmpty()

    private fun saveKey() {
        val key = keyInput.text.toString().trim()
        preferences().edit().putString("amap_api_key", key).apply()
        keyInput.setText(key)
        keyInput.setSelection(key.length)
        refreshStatus()
        Toast.makeText(this, if (key.isEmpty()) "已清空 API Key" else "API Key 已保存", Toast.LENGTH_SHORT).show()
    }

    private fun clearKey() {
        preferences().edit().remove("amap_api_key").apply()
        keyInput.setText("")
        refreshStatus()
        Toast.makeText(this, "已清空 API Key", Toast.LENGTH_SHORT).show()
    }

    private fun refreshStatus() {
        val key = currentKey()
        statusView.text = if (key.isBlank()) {
            "未设置"
        } else {
            "已保存（${maskKey(key)}）"
        }
    }

    private fun maskKey(key: String): String {
        return if (key.length <= 10) "${key.length} 位" else "${key.take(6)}***${key.takeLast(4)}"
    }
}
