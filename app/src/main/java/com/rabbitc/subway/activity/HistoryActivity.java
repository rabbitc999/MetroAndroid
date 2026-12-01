package com.rabbitc.subway.activity;

import android.os.Bundle;
import android.view.View;
import android.text.TextUtils;
import android.util.Log;
import android.widget.ScrollView;
import android.widget.TextView;
import android.widget.Toast;

import androidx.core.view.ViewCompat;
import androidx.core.view.WindowInsetsCompat;

import com.rabbitc.subway.R;
import com.rabbitc.subway.data.DataCache;
import com.rabbitc.subway.data.DataLoader;
import com.rabbitc.subway.view.SubwayMapView;
import com.rabbitc.subway.view.TimelineView;

import org.json.JSONArray;
import org.json.JSONObject;

import java.util.ArrayList;
import java.util.Collections;
import java.util.HashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

/**
 * 历史线路页：拖动时间轴，看线网从 1969 年长成今天这张网。
 *
 * <p><b>这一页为什么独立成 Activity：</b>时间轴、日期、刻度、站点清单至少占 150dp，
 * 卡片里的地图只有 300dp 高，塞进去就只剩一半；全屏地图页虽然没有卡片，但它靠满屏
 * 显示线网吃饭，压一条底栏同样吃亏。历史浏览和「现在/未来」是两种完全不同的读图方式，
 * 分开一页，各自的布局都能按自己的需要长。</p>
 *
 * <p><b>数据完全来自现有线网 JSON 的 {@code history} 节点：</b>那是 171 条 CRUD 差量
 * （create / open / close / station_status / rename / service / merge），不是每档一份快照。
 * 本页只做三件事：读日期列表、驱动时间轴、显示 WebView 回传的那一档统计。
 * 快照推导、三种站点状态、断口、站名的时代叫法，全部在页内 JS 里完成
 * （app/src/main/assets/history.js，口径见 doc/09-历史时间轴方案.md）。</p>
 */
public class HistoryActivity extends BaseActivity {

    private static final String TAG = "HistoryActivity";

    private SubwayMapView mapView;
    private TextView tvDate;
    private TextView tvCounter;
    private TextView tvStats;
    private TextView tvNote;
    private TextView tvStationList;
    private ScrollView stationPanel;
    private TimelineView timeline;

    /** 有事件的日期，升序。时间轴的下标直接对应这个数组。 */
    private final List<String> dates = new ArrayList<>();

    /** 本次进程内记住每个城市最后浏览到的档位，重进历史页时接着看（状态保持）。 */
    private static final Map<String, Integer> sLastTier = new HashMap<>();

    /** 当前城市（地图文件名），作为 {@link #sLastTier} 的键；进程死亡自愈后再取一次。 */
    private String cityKey = "";

    @Override
    protected void onDataReady(Bundle savedInstanceState) {
        try {
            setContentView(R.layout.activity_history);
        } catch (Exception e) {
            Log.e(TAG, "历史页布局加载失败", e);
            finish();
            return;
        }

        // 顶栏让出状态栏：API 35 起页面是 edge-to-edge，且 StatusBarBackdrop 会在顶部
        // 盖一条 qq_head 色带，不给顶部内边距的话「返回 / 站点」会被压在色带底下。
        final View root = findViewById(R.id.historyRoot);
        ViewCompat.setOnApplyWindowInsetsListener(root, (v, insets) -> {
            v.setPadding(0, insets.getInsets(WindowInsetsCompat.Type.systemBars()).top, 0, 0);
            return insets;
        });

        mapView = findViewById(R.id.historyMapView);
        tvDate = findViewById(R.id.tvHistoryDate);
        tvCounter = findViewById(R.id.tvHistoryCounter);
        tvStats = findViewById(R.id.tvHistoryStats);
        tvNote = findViewById(R.id.tvHistoryNote);
        tvStationList = findViewById(R.id.tvHistoryStationList);
        stationPanel = findViewById(R.id.historyStationPanel);
        timeline = findViewById(R.id.seekHistory);

        findViewById(R.id.btnHistoryBack).setOnClickListener(v -> finish());
        findViewById(R.id.btnHistoryStations).setOnClickListener(v -> toggleStationPanel());

        if (!loadDates()) {
            Toast.makeText(this, "当前城市还没有历史数据", Toast.LENGTH_SHORT).show();
            finish();
            return;
        }
        cityKey = TextUtils.isEmpty(DataLoader.getActiveMapName(this))
                ? "unknown" : DataLoader.getActiveMapName(this);

        setUpTimeline();

        mapView.setHistoryCallback(new SubwayMapView.HistoryCallback() {
            @Override
            public void onHistoryStats(String json) {
                runOnUiThread(() -> bindStats(json));
            }

            @Override
            public void onHistoryStation(String json) {
                runOnUiThread(() -> showStationInfo(json));
            }
        });
        // 数据注入完成（onMapReady）后自动进历史模式并渲染最后一档
        mapView.setHistoryAutoEnter(true);
        mapView.setData();
    }

    // ==================== 数据 ====================

    /**
     * 从线网 JSON 里读出 {@code history.ops[].date}，去重升序。
     *
     * <p>这里只读日期，不读 op 内容——op 的语义（尤其是 merge 和 station_status）
     * 只有页内 JS 那套推导器说了算，原生层再实现一遍必然两套口径对不上。</p>
     */
    private boolean loadDates() {
        String json = DataCache.getInstance().getJsonData();
        if (TextUtils.isEmpty(json)) {
            // 进程被回收后从最近任务回到本页时，DataCache 是空的，直接读 prefs 里
            // 上次用的那张图补上；否则页面会「秒退」，看起来像崩了。
            String active = DataLoader.getActiveMapName(this);
            if (!TextUtils.isEmpty(active) && DataLoader.loadMapByName(this, active)) {
                json = DataCache.getInstance().getJsonData();
            }
        }
        if (TextUtils.isEmpty(json)) return false;
        try {
            JSONObject root = new JSONObject(json);
            JSONObject history = root.optJSONObject("history");
            if (history == null) return false;
            JSONArray ops = history.optJSONArray("ops");
            if (ops == null || ops.length() == 0) return false;
            Set<String> uniq = new LinkedHashSet<>();
            for (int i = 0; i < ops.length(); i++) {
                String d = ops.optJSONObject(i).optString("date", "");
                if (d.length() == 10) uniq.add(d);
            }
            dates.clear();
            dates.addAll(uniq);
            Collections.sort(dates);
            return !dates.isEmpty();
        } catch (Exception e) {
            Log.e(TAG, "解析 history.ops 失败", e);
            return false;
        }
    }

    private void setUpTimeline() {
        timeline.setDates(dates);
        // 状态保持：同一城市重进历史页，接着上次看到的档位继续；首次进到最后
        Integer last = sLastTier.get(cityKey);
        int start = (last != null && last >= 0 && last < dates.size()) ? last : dates.size() - 1;
        mapView.setHistoryEnterIso(dates.get(start));   // JS 初始渲染同一档，别各画各的
        timeline.setIndex(start);
        tvCounter.setText("第 " + (start + 1) + "/" + dates.size() + " 个开通日");
        tvDate.setText(formatCnDate(dates.get(start)));

        timeline.setOnIndexChangedListener((index, fromUser, settled) -> {
            if (!fromUser) return;
            // 拖动中只更新文字，地图等松手——每帧重放 + 重绘会明显掉帧
            tvDate.setText(formatCnDate(dates.get(index)));
            tvCounter.setText("第 " + (index + 1) + "/" + dates.size() + " 个开通日");
            if (settled) applyIndex(index);
        });
    }

    /** 用户换档（拖时间轴 / 点时间轴）。 */
    private void applyIndex(int index) {
        applyIndexInternal(index);
    }

    /** 渲染某一档：同步时间轴、文字，然后让 JS 重放 ops 并重绘。 */
    private void applyIndexInternal(int index) {
        if (index < 0 || index >= dates.size()) return;
        timeline.setIndex(index);
        sLastTier.put(cityKey, index);      // 状态保持：重进时回到这一档
        String iso = dates.get(index);
        tvDate.setText(formatCnDate(iso));
        tvCounter.setText("第 " + (index + 1) + "/" + dates.size() + " 个开通日");
        // immediate=true：按钮/松手是「一次性跳档」，不需要 120ms 防抖
        mapView.callJs("javascript:historySetDate('" + iso + "', true);");
    }

    // ==================== 显示 ====================

    /**
     * 日期格式化只有这一个出口。
     *
     * <p>用字符串切，不用 {@code SimpleDateFormat("yyyy-MM-dd")} 再 toString，也不用
     * {@code new Date().toLocaleDateString()}：后者会把 ISO 当 UTC 解析，设备时区在
     * 西半球时 1969-10-01 会显示成 9 月 30 日，本地测不出来。</p>
     */
    private static String formatCnDate(String iso) {
        String[] p = iso.split("-");
        if (p.length != 3) return iso;
        return p[0] + "年" + Integer.parseInt(p[1]) + "月" + Integer.parseInt(p[2]) + "日";
    }

    private void bindStats(String json) {
        try {
            JSONObject o = new JSONObject(json);
            int lines = o.optInt("lines");
            int stations = o.optInt("stations");
            int transfers = o.optInt("transfers");
            int deferred = o.optJSONArray("deferred") == null ? 0 : o.optJSONArray("deferred").length();
            int closed = o.optJSONArray("closed") == null ? 0 : o.optJSONArray("closed").length();

            StringBuilder sb = new StringBuilder();
            sb.append("线路 ").append(lines)
                    .append(" · 站点 ").append(stations)
                    .append(" · 换乘 ").append(transfers);
            if (deferred > 0) sb.append(" · 暂缓 ").append(deferred);
            if (closed > 0) sb.append(" · 停运 ").append(closed);

            double km = o.optDouble("km", -1);
            if (km >= 0) sb.append(" · 里程 ").append(new java.text.DecimalFormat("0.#").format(km)).append(" km");

            tvStats.setText(sb.toString());

            // 里程曲线交给时间轴自己画（x 位置和刻度共用一套几何，天然对齐）
            JSONArray kmArr = o.optJSONArray("kmSeries");
            if (kmArr != null && kmArr.length() > 1) {
                float[] series = new float[kmArr.length()];
                for (int i = 0; i < kmArr.length(); i++) series[i] = (float) kmArr.optDouble(i, 0);
                timeline.setKmSeries(series);
            }

            JSONArray notes = o.optJSONArray("notes");
            if (notes != null && notes.length() > 0) {
                StringBuilder n = new StringBuilder();
                for (int i = 0; i < notes.length(); i++) {
                    if (i > 0) n.append("；");
                    n.append(notes.optString(i));
                }
                tvNote.setText(n.toString());
            } else {
                tvNote.setText("本日无线路变化");
            }
            tvStationList.setText(buildStationList(o));
        } catch (Exception e) {
            Log.e(TAG, "解析统计失败", e);
        }
    }

    /**
     * 站点清单：本档新增的站 + 按线路分组的全部可见站。
     *
     * <p>换乘站后面标 {@code ⇄}，暂缓标 {@code (暂缓)}，停运标 {@code (停运)}——
     * 这三种信息都在页内算好了，这里只做排版。</p>
     */

    /** 从线名里取线号：“13 号线”→ 13，“八通线”→ Integer.MAX_VALUE（排最后）。 */
    private static int lineNumber(String name) {
        if (name == null) return Integer.MAX_VALUE;
        int i = 0;
        while (i < name.length() && Character.isDigit(name.charAt(i))) i++;
        if (i == 0) return Integer.MAX_VALUE;
        try {
            return Integer.parseInt(name.substring(0, i));
        } catch (NumberFormatException e) {
            return Integer.MAX_VALUE;
        }
    }

    private String buildStationList(JSONObject o) {
        StringBuilder sb = new StringBuilder();
        try {
            JSONArray added = o.optJSONArray("newStations");
            if (added != null && added.length() > 0) {
                sb.append("◤ 本档新增 ").append(added.length()).append(" 站\n ");
                for (int i = 0; i < added.length(); i++) {
                    if (i > 0) sb.append("、");
                    sb.append(added.optString(i));
                }
                sb.append("\n\n");
            }

            JSONArray transferNames = o.optJSONArray("transferNames");
            Set<String> transfers = new LinkedHashSet<>();
            if (transferNames != null) {
                for (int i = 0; i < transferNames.length(); i++) transfers.add(transferNames.optString(i));
            }

            JSONArray groups = o.optJSONArray("groups");
            if (groups == null) return sb.toString();

            // 按线号排：JSON 里的顺序是建线先后，“2 号线、1 号线、13 号线”
            // 这样排下来读着很乱；无号的（八通线、机场线…）放最后。
            List<JSONObject> ordered = new ArrayList<>();
            for (int g = 0; g < groups.length(); g++) {
                JSONObject line = groups.optJSONObject(g);
                if (line != null) ordered.add(line);
            }
            Collections.sort(ordered, (a, b) -> {
                int na = lineNumber(a.optString("name"));
                int nb = lineNumber(b.optString("name"));
                if (na != nb) return na < nb ? -1 : 1;
                return a.optString("name").compareTo(b.optString("name"));
            });

            for (JSONObject line : ordered) {
                sb.append("◤ ").append(line.optString("name"))
                        .append("  ").append(line.optInt("count")).append(" 站");
                if (line.optInt("segments") > 1) {
                    sb.append("（").append(line.optInt("segments")).append(" 段运营，中间未贯通）");
                }
                sb.append("\n ");
                JSONArray sts = line.optJSONArray("stations");
                int col = 0;
                for (int i = 0; sts != null && i < sts.length(); i++) {
                    JSONObject st = sts.optJSONObject(i);
                    String name = st.optString("name");
                    // 回调里字段叫 label（当年的叫法），不是 display
                    String label = st.optString("label");
                    String text = (TextUtils.isEmpty(label) || label.equals(name))
                            ? name : label + "（今 " + name + "）";
                    String status = st.optString("status", "");
                    if ("deferred".equals(status)) text += "(暂缓)";
                    else if ("closed".equals(status)) text += "(停运)";
                    if (transfers.contains(name)) text += "⇄";

                    sb.append(text).append("  ");
                    col += text.length() + 2;
                    if (col > 26) {
                        sb.append("\n ");
                        col = 0;
                    }
                }
                sb.append("\n\n");
            }
        } catch (Exception e) {
            Log.e(TAG, "生成站点清单失败", e);
        }
        return sb.toString();
    }

    /** 历史模式不做规划：点站只报「这一档它属于哪几条线、什么状态」。 */
    private void showStationInfo(String json) {
        try {
            JSONObject o = new JSONObject(json);
            String label = o.optString("label");
            String name = o.optString("name");
            String status = o.optString("status", "");
            StringBuilder sb = new StringBuilder();
            sb.append(TextUtils.isEmpty(label) || label.equals(name) ? name : label + "（今 " + name + "）");
            JSONArray lines = o.optJSONArray("lines");
            if (lines != null && lines.length() > 0) {
                sb.append(" · 途经 ");
                for (int i = 0; i < lines.length(); i++) {
                    if (i > 0) sb.append(" / ");
                    sb.append(lines.optJSONObject(i).optString("name"));
                }
            }
            if ("deferred".equals(status)) sb.append(" · 暂缓开通（车过不停）");
            else if ("closed".equals(status)) sb.append(" · 临时停运");
            tvNote.setText(sb.toString());
        } catch (Exception e) {
            Log.e(TAG, "解析站点信息失败", e);
        }
    }

    private void toggleStationPanel() {
        boolean show = stationPanel.getVisibility() != android.view.View.VISIBLE;
        stationPanel.setVisibility(show ? android.view.View.VISIBLE : android.view.View.GONE);
        if (show && tvStationList.getText().length() == 0) {
            tvStationList.setText("正在统计当前这一档的站点…");
        }
    }

    @Override
    protected void onDestroy() {
        if (mapView != null) mapView.setHistoryCallback(null);
        super.onDestroy();
    }
}
