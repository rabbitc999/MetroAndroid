package com.rabbitc.subway.activity

import android.annotation.SuppressLint
import android.os.Bundle
import android.text.TextUtils
import android.view.View
import android.widget.Button
import android.widget.EditText
import android.widget.TextView
import android.widget.Toast
import androidx.appcompat.app.AppCompatActivity
import com.rabbitc.subway.R
import com.rabbitc.subway.network.SyncProtocol
import com.rabbitc.subway.network.TcpSyncClient
import com.rabbitc.subway.network.TcpSyncServer
import com.rabbitc.subway.network.SyncCallback

/**
 * 多端同步页 —— 两台设备互换记录与求职助手的数据。
 *
 * 两端角色对称：一台开「开始接收」当服务端，另一台填它的地址点「连接」。
 * 连上后一次做完两个方向：先推自己的数据给对方，再请求对方的数据合并进本机。
 *
 * 互换内容：打卡记录、历史行程、投递记录、求职配置（个人信息/评分口径/AI 端点/解析规则/招呼语模板）、
 * 简历主稿。合并口径按「不破坏本机已有内容」定：记录按 id/时间戳去重取新，
 * 配置逐字段补缺，简历主稿本机改过就保留本机。API Key 不同步。
 *
 * 全部走局域网 TCP，不经过任何服务器；电脑端（MetroEditor）仍可用同一个协议连进来。
 */
class SyncActivity : AppCompatActivity() {

    private var server: TcpSyncServer? = null
    private var client: TcpSyncClient? = null

    private lateinit var localAddr: TextView
    private lateinit var localStatus: TextView
    private lateinit var serveBtn: Button
    private lateinit var logView: TextView

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        title = "多端同步"
        setContentView(R.layout.activity_sync)

        findViewById<TextView>(R.id.editorTitle).text = "多端同步"
        findViewById<View>(R.id.editorBackBtn).setOnClickListener { finish() }

        localAddr = findViewById(R.id.syncLocalAddr)
        localStatus = findViewById(R.id.syncLocalStatus)
        serveBtn = findViewById(R.id.syncServeBtn)
        logView = findViewById(R.id.syncLog)

        localAddr.text = hostAddress()

        serveBtn.setOnClickListener { toggleServer() }
        findViewById<Button>(R.id.syncConnectBtn).setOnClickListener { connectToPeer() }
    }

    // ==================== 本机地址 ====================

    @SuppressLint("SetTextI18n")
    private fun hostAddress(): String {
        val ip = TcpSyncServer.localIpv4()
        return if (ip == null) {
            "没取到本机 IP，确认两台设备连在同一个 Wi-Fi"
        } else {
            "$ip : ${SyncProtocol.DEFAULT_PORT}"
        }
    }

    // ==================== 接收端 ====================

    private fun toggleServer() {
        val running = server?.isRunning() == true
        if (running) {
            server?.stop()
            server = null
            serveBtn.text = "开始接收"
            localStatus.text = "未开启"
            appendLog("已停止监听")
            return
        }
        if (server == null) {
            server = TcpSyncServer(this, object : TcpSyncServer.Callback {
                override fun onStarted(port: Int) {
                    localStatus.text = "监听中 · 等待对方连接"
                    appendLog("开始监听 $port")
                }

                override fun onError(message: String) {
                    localStatus.text = "启动失败"
                    appendLog("启动失败：$message")
                    serveBtn.text = "开始接收"
                }

                override fun onPeerConnected(peerName: String, peerIp: String) {
                    localStatus.text = "已连接 · $peerName"
                    appendLog("已连接：$peerName（$peerIp）")
                    Toast.makeText(this@SyncActivity, "已连接：$peerName", Toast.LENGTH_SHORT).show()
                }

                override fun onPeerDisconnected(reason: String) {
                    localStatus.text = "监听中 · 等待对方连接"
                    appendLog("对方断开：$reason")
                }

                override fun onLog(message: String) {
                    appendLog(message)
                }
            })
        }
        if (server?.start(SyncProtocol.DEFAULT_PORT) == true) {
            serveBtn.text = "停止接收"
        }
    }

    // ==================== 主动连接 ====================

    private fun connectToPeer() {
        val ip = findViewById<EditText>(R.id.syncPeerIp).text.toString().trim()
        val portText = findViewById<EditText>(R.id.syncPeerPort).text.toString().trim()
        if (TextUtils.isEmpty(ip)) {
            Toast.makeText(this, "先填对方设备上显示的地址", Toast.LENGTH_SHORT).show()
            return
        }
        val port = portText.toIntOrNull()
        if (port == null || port <= 0 || port > 65535) {
            Toast.makeText(this, "端口无效", Toast.LENGTH_SHORT).show()
            return
        }

        client?.disconnect()
        client = TcpSyncClient(this, object : SyncCallback {
            override fun onConnected(serverName: String) {
                appendLog("已连上：$serverName")
            }

            override fun onDisconnected(reason: String) {
                appendLog("连接断开：$reason")
            }

            override fun onDataSynced(fileName: String, success: Boolean, message: String) {
                appendLog((if (success) "同步成功：" else "同步失败：") + fileName + " " + message)
            }

            override fun onLog(message: String) {
                appendLog(message)
            }
        })
        client?.connect(ip, port)
        appendLog("正在连接 $ip:$port …")
    }

    // ==================== 日志 ====================

    /** 只留最近 40 行，够看清一次同步的过程，又不会把页面撑太长。 */
    private fun appendLog(line: String) {
        val old = logView.text?.toString().orEmpty()
        val lines = if (old.isEmpty() || old.startsWith("还没有记录")) {
            emptyList()
        } else {
            old.split("\n")
        }
        val merged = (lines + line).takeLast(40)
        logView.text = merged.joinToString("\n")
    }

    override fun onDestroy() {
        super.onDestroy()
        server?.stop()
        server = null
        client?.disconnect()
        client = null
    }
}
