package com.rabbitc.subway.network;

import android.content.Context;
import android.os.Build;
import android.os.Handler;
import android.os.Looper;
import android.util.Log;

import java.io.DataInputStream;
import java.io.DataOutputStream;
import java.io.IOException;
import java.net.Inet4Address;
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.net.NetworkInterface;
import java.net.ServerSocket;
import java.net.Socket;
import java.util.Collections;
import java.util.List;
import java.util.concurrent.atomic.AtomicBoolean;

/**
 * 手机端同步服务端 —— 让另一台手机（或电脑端）连过来，双向合并记录。
 *
 * <p>协议与 {@link TcpSyncClient} 完全一致，见 {@link SyncProtocol}。
 * 两端角色对称：一端开监听当接收端，另一端用 TcpSyncClient 连过去。</p>
 *
 * <p>连接建立后的动作（两个方向一次做完）：</p>
 * <ol>
 *   <li>推送本机的打卡、行程、投递记录、求职配置、简历主稿给对方，对方合并入库</li>
 *   <li>反向请求同样这五类记录，本机合并入库</li>
 * </ol>
 *
 * <p>合并口径各不相同（打卡按站点+时间戳、投递记录按 id + 更新时间、配置逐字段补缺），
 * 见 {@code CheckInManager.mergeFromJson} 与 {@code JdSync}。所以两边都开过、
 * 来回同步几次也不会出现重复记录或被旧数据盖掉新改动。</p>
 */
public class TcpSyncServer {

    private static final String TAG = "TcpSyncServer";

    /** 回调都在主线程。 */
    public interface Callback {
        void onStarted(int port);

        void onError(String message);

        void onPeerConnected(String peerName, String peerIp);

        void onPeerDisconnected(String reason);

        void onLog(String message);
    }

    private final Context context;
    private final Callback callback;
    private final Handler mainHandler = new Handler(Looper.getMainLooper());
    private final AtomicBoolean running = new AtomicBoolean(false);

    private volatile ServerSocket serverSocket;
    private volatile Socket peerSocket;
    private Thread acceptThread;

    public TcpSyncServer(Context context, Callback callback) {
        this.context = context.getApplicationContext();
        this.callback = callback;
    }

    // ======================== 对外 API ========================

    /**
     * 开始监听。已在监听时重复调用无效果。
     *
     * @param port 端口，传 0 或非法值用 {@link SyncProtocol#DEFAULT_PORT}
     * @return false 表示端口被占用或权限不足
     */
    public boolean start(int port) {
        if (running.get()) return true;
        final int usePort = (port > 0 && port < 65536) ? port : SyncProtocol.DEFAULT_PORT;
        try {
            ServerSocket socket = new ServerSocket();
            socket.setReuseAddress(true);
            socket.bind(new InetSocketAddress(usePort));
            serverSocket = socket;
        } catch (IOException e) {
            Log.e(TAG, "监听失败", e);
            notifyError("端口 " + usePort + " 被占用");
            return false;
        }

        running.set(true);
        acceptThread = new Thread(() -> acceptLoop(usePort), "sync-accept");
        acceptThread.start();
        notifyStarted(usePort);
        return true;
    }

    /** 停止监听并断开当前连接。 */
    public void stop() {
        running.set(false);
        closeQuietly(peerSocket);
        closeQuietly(serverSocket);
        peerSocket = null;
        serverSocket = null;
    }

    public boolean isRunning() {
        return running.get();
    }

    /** 当前是否已有一台设备连着；同一时刻只服务一个对端。 */
    public boolean hasPeer() {
        Socket socket = peerSocket;
        return socket != null && socket.isConnected() && !socket.isClosed();
    }

    // ======================== 监听与握手 ========================

    private void acceptLoop(int port) {
        notifyLog("正在监听 " + port + "，等另一台设备连过来");
        while (running.get()) {
            Socket socket;
            try {
                socket = serverSocket.accept();
            } catch (IOException e) {
                if (running.get()) notifyLog("等待连接中断: " + e.getMessage());
                break;
            }
            if (hasPeer()) {
                notifyLog("已有设备连接，拒绝新的连接");
                closeQuietly(socket);
                continue;
            }
            peerSocket = socket;
            try {
                serve(socket);
            } catch (IOException e) {
                notifyLog("连接中断: " + e.getMessage());
            } finally {
                closeQuietly(socket);
                peerSocket = null;
                notifyPeerDisconnected("连接已关闭");
            }
        }
    }

    private void serve(Socket socket) throws IOException {
        socket.setTcpNoDelay(true);
        DataInputStream input = new DataInputStream(socket.getInputStream());
        DataOutputStream output = new DataOutputStream(socket.getOutputStream());

        String peerIp = socket.getInetAddress() == null
                ? "?" : socket.getInetAddress().getHostAddress();

        // 先自我介绍，再等对端的 Hello
        SyncProtocol.writeFrame(output, SyncProtocol.welcome(localName()));
        String peerName = peerIp;
        byte[] first = SyncProtocol.readFrame(input);
        Log.i(TAG, "serve: first=" + (first == null ? "null"
                : ("len=" + first.length + " type=" + first[0])));
        if (first == null) return;
        if (first[0] == SyncProtocol.MSG_HELLO) {
            String name = SyncProtocol.readShortString(first, 1);
            if (!name.isEmpty()) peerName = name;
        }
        notifyPeerConnected(peerName, peerIp);

        // 一次连接里把两个方向都做完：先推自己的，再拉对方的。
        // 每一帧都必须过 writeFrame 套上长度头 —— 之前这里直接 output.write(payload)，
        // 对端会把 payload 首字节当帧长读，第一次同步就卡死（56 MB 的假帧）。
        for (byte recordType : SyncProtocol.ALL_RECORD_TYPES) {
            SyncProtocol.writeFrame(output, SyncProtocol.pushRecords(recordType,
                    SyncRecordCodec.export(context, recordType)));
        }
        for (byte recordType : SyncProtocol.ALL_RECORD_TYPES) {
            SyncProtocol.writeFrame(output, SyncProtocol.requestRecords(recordType));
        }
        output.flush();
        Log.i(TAG, "serve: pushes flushed");
        notifyLog("已推送本机记录，并请求对方记录");

        // 之后进入收发循环
        while (running.get()) {
            byte[] payload = SyncProtocol.readFrame(input);
            if (payload == null) break;
            handle(payload, output);
        }
    }

    private void handle(byte[] payload, DataOutputStream output) throws IOException {
        byte type = payload[0];
        switch (type) {
            case SyncProtocol.MSG_PING:
                SyncProtocol.writeFrame(output, new byte[]{SyncProtocol.MSG_PONG});
                break;

            case SyncProtocol.MSG_RECORDS_DATA: {
                // [type][记录类型][4字节长度][JSON]
                if (payload.length < 6) return;
                byte recordType = payload[1];
                String json = SyncProtocol.readSizedString(payload, 2);
                if (json == null) return;
                SyncRecordCodec.Result result = SyncRecordCodec.merge(context, recordType, json);
                notifyLog(result.message);
                break;
            }

            case SyncProtocol.MSG_RECORDS_RESULT: {
                // [type][记录类型][1字节成功][2字节长度][消息]
                if (payload.length < 5) return;
                String message = SyncProtocol.readShortString(payload, 3);
                if (!message.isEmpty()) notifyLog("对方：" + message);
                break;
            }

            case SyncProtocol.MSG_DISCONNECT:
                running.set(false);
                break;

            case SyncProtocol.MSG_SYNC_DATA:
                // 手机之间不互传地图包，收到就忽略（电脑端推地图走的是 TcpSyncClient）
                notifyLog("收到地图推送，手机互传暂不处理");
                break;

            default:
                notifyLog("未知消息: 0x" + Integer.toHexString(type & 0xFF));
                break;
        }
    }

    // ======================== 本机信息 ========================

    /** 本机在局域网里的 IPv4，取不到就返回 null。 */
    public static String localIpv4() {
        try {
            List<NetworkInterface> interfaces = Collections.list(NetworkInterface.getNetworkInterfaces());
            for (NetworkInterface ni : interfaces) {
                if (!ni.isUp() || ni.isLoopback()) continue;
                for (InetAddress address : Collections.list(ni.getInetAddresses())) {
                    if (address instanceof Inet4Address && !address.isLoopbackAddress()) {
                        return address.getHostAddress();
                    }
                }
            }
        } catch (Exception e) {
            Log.w(TAG, "取本机 IP 失败", e);
        }
        return null;
    }

    private String localName() {
        String model = Build.MODEL == null ? "Android" : Build.MODEL.trim();
        return model.isEmpty() ? "Android" : model;
    }

    // ======================== 回调封装 ========================

    private void notifyStarted(int port) {
        mainHandler.post(() -> {
            if (callback != null) callback.onStarted(port);
        });
    }

    private void notifyError(String message) {
        mainHandler.post(() -> {
            if (callback != null) callback.onError(message);
        });
    }

    private void notifyPeerConnected(String name, String ip) {
        mainHandler.post(() -> {
            if (callback != null) callback.onPeerConnected(name, ip);
        });
    }

    private void notifyPeerDisconnected(String reason) {
        mainHandler.post(() -> {
            if (callback != null) callback.onPeerDisconnected(reason);
        });
    }

    private void notifyLog(String message) {
        Log.i(TAG, message);
        mainHandler.post(() -> {
            if (callback != null) callback.onLog(message);
        });
    }

    private static void closeQuietly(java.io.Closeable closeable) {
        if (closeable == null) return;
        try {
            closeable.close();
        } catch (IOException ignored) {
            // 关闭失败无所谓，进程退出会一起回收
        }
    }
}
