package com.rabbitc.subway.activity;

import android.annotation.SuppressLint;
import android.content.Intent;
import android.graphics.Color;
import android.os.Bundle;
import android.text.TextUtils;
import android.view.Gravity;
import android.view.View;
import android.widget.ListView;
import android.widget.TableLayout;
import android.widget.TableRow;
import android.widget.TextView;
import android.widget.Toast;

import androidx.annotation.NonNull;
import androidx.core.content.ContextCompat;

import com.rabbitc.subway.R;
import com.rabbitc.subway.adapter.LineLegendAdapter;
import com.rabbitc.subway.data.DataCache;
import com.rabbitc.subway.data.NetworkMileage;
import com.rabbitc.subway.data.LineLegendItem;
import com.rabbitc.subway.data.parse.SpecialLineRule;
import com.rabbitc.subway.data.parse.Surcharge;
import com.rabbitc.subway.data.parse.FareSegment;
import com.rabbitc.subway.data.parse.LinearExtension;
import com.rabbitc.subway.data.json.MetroData;
import com.rabbitc.subway.data.json.OperatorCompany;
import com.rabbitc.subway.utils.AppDrawer;
import com.rabbitc.subway.utils.BottomNavHelper;
import com.rabbitc.subway.utils.LegendBuilder;
import com.rabbitc.subway.utils.WidgetUtils;
import com.rabbitc.subway.widget.LegendListView;
import com.rabbitc.subway.widget.DragTipView;
import com.rabbitc.subway.widget.StartEndBar;

import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;

/**
 * 城市信息页面：展示城市基本信息、票价表、线路列表（图例）。
 */
public class CityInfoActivity extends BaseActivity {

    // ---------- 常量 ----------
    private static final int REQUEST_LINE_DETAIL = 100;

    /**
     * 从底栏进入（顶层页）的标记。
     * <p>
     * 作为底栏第三个 tab 时，本页没有「上一页」可回，标题栏不该出现返回箭头；
     * 从主界面抽屉（城市信息）进来时仍是二级页，保留返回箭头。
     * </p>
     */
    public static final String EXTRA_AS_TAB = "extra_as_tab";

    // ---------- 视图 ----------
    private TextView tvCityName, tvVersion, tvUpdateDate, tvTotalMileage, tvFutureMileage, tvOperators;
    private View cityFutureRow;
    private TableLayout priceTable;
    private LegendListView lineListView;

    // ---------- 数据 ----------
    private final List<LineLegendItem> legendItems = new ArrayList<>();
    private LineLegendAdapter legendAdapter;
    private String startStation;
    private String endStation;
    private StartEndBar startEndBar;
    /** 有路线时浮在页面上的 Tip 球；点击提示本次查询的起终点。 */
    private DragTipView tipBubble;

    // ---------- 生命周期 ----------

    /**
     * 数据就绪后加载并展示城市综合信息。
     *
     * <p>依次执行以下展示：
     * <ol>
     *   <li><b>基本信息</b>：城市名称、文件版本、更新日期、线路总里程（含规划建设里程）</li>
     *   <li><b>票价表</b>：分段计价规则、线性扩展规则和特殊线路计价规则</li>
     *   <li><b>线路列表</b>：使用图例列表展示所有线路，支持点击跳转到 {@link DirectionInfoActivity}</li>
     * </ol>
     *
     * @param savedInstanceState 保存的实例状态
     */
    @Override
    protected void onDataReady(Bundle savedInstanceState) {
        setContentView(R.layout.activity_city_info);

        // 右滑抽屉与查询页共用同一份 include_drawer_panel 布局与绑定逻辑
        AppDrawer.bind(this);

        initViews();
        restoreIntentState();
        displayCityInfo();
        displayPriceTable();
        displayLineList();
    }

    /** 页面恢复时刷新抽屉资料卡（头像/昵称可能在编辑资料页被改过）。 */
    @Override
    protected void onResume() {
        super.onResume();
        AppDrawer.refreshProfile(this);
    }

    /**
     * 处理从线路详情页返回的结果。
     *
     * <p>当用户在 {@link DirectionInfoActivity} 中设置了新的起终点后，
     * 回传结果更新当前页面的起终点显示。
     *
     * @param requestCode 请求码
     * @param resultCode  结果码
     * @param data        返回的 Intent 数据
     */
    @Override
    protected void onActivityResult(int requestCode, int resultCode, Intent data) {
        super.onActivityResult(requestCode, resultCode, data);
        if (requestCode == REQUEST_LINE_DETAIL && resultCode == RESULT_OK && data != null) {
            String newStart = data.getStringExtra("start_station");
            String newEnd = data.getStringExtra("end_station");
            if (newStart != null) startStation = newStart;
            if (newEnd != null) endStation = newEnd;
            updateStartEndDisplay();
        }
    }

    /**
     * 退出当前页面时将起终点信息回传给上级 Activity。
     *
     * <p>将 {@code startStation} 和 {@code endStation} 封装到结果 Intent 中，
     * 通过 {@link #setResult(int, Intent)} 传递给发起方。
     */
    @Override
    public void finish() {
        Intent resultIntent = new Intent();
        if (startStation != null) resultIntent.putExtra("start_station", startStation);
        if (endStation != null) resultIntent.putExtra("end_station", endStation);
        setResult(RESULT_OK, resultIntent);
        super.finish();
    }

    // ---------- 初始化 ----------
    private void initViews() {
        tvCityName = findViewById(R.id.cityName);
        tvVersion = findViewById(R.id.cityVersion);
        tvUpdateDate = findViewById(R.id.cityUpdateDate);
        tvTotalMileage = findViewById(R.id.cityTotalMileage);
        priceTable = findViewById(R.id.cityPriceTable);
        lineListView = findViewById(R.id.legendListView);
        tvFutureMileage = findViewById(R.id.cityFutureMileage);
        cityFutureRow = findViewById(R.id.cityFutureRow);
        tvOperators = findViewById(R.id.cityOperators);
        legendAdapter = new LineLegendAdapter(this, legendItems);
        lineListView.setAdapter(legendAdapter);
        startEndBar = findViewById(R.id.startEndBar);
        startEndBar.setOnStartEndClickListener(this::finish);
        // 起终点行取消，改为可拖动的悬浮 Tip（与线路详情页一致）：
        // 起终点行只在 StartEndBar 内部显示，这里从不写值，所以它始终是隐藏的
        tipBubble = findViewById(R.id.tipBubble);
        tipBubble.setOnTipClickListener(this::showStartEndTip);

        // 底栏第三个 tab 就是本页；作为顶层页进来时去掉标题栏的返回箭头
        BottomNavHelper.attach(this, R.id.nav_city);
        if (getIntent().getBooleanExtra(EXTRA_AS_TAB, false)) {
            startEndBar.showBackButton(false);
        }
    }

    private void restoreIntentState() {
        startStation = getIntent().getStringExtra("start_station");
        endStation = getIntent().getStringExtra("end_station");
        updateStartEndDisplay();
    }

    // ---------- 显示城市基本信息 ----------
    @SuppressLint("SetTextI18n")
    private void displayCityInfo() {
        DataCache cache = DataCache.getInstance();
        String city = cache.getKeyCity();
        String version = cache.getVersion();
        String updateDate = cache.getUpdateDate();

        // 同一物理区间在城市路网里程中只计一次。
        double totalFuture = NetworkMileage.total(cache.getMetroData(), true);
        double totalCurrent = NetworkMileage.total(cache.getMetroData(), false);

        // 未来里程无法统计时（数据缺失为 0，或与当前里程一致）不显示该瓷片
        boolean hasFuture = totalFuture > 0 && Math.abs(totalFuture - totalCurrent) > 1e-3;

        String mileageFutureStr = String.format(Locale.CHINA, "%.1f km", totalFuture);
        String mileageStr = String.format(Locale.CHINA, "%.1f km", totalCurrent);

        tvCityName.setText("" + (TextUtils.isEmpty(city) ? "未知" : city));
        tvVersion.setText("" + (TextUtils.isEmpty(version) ? "未知" : version));
        tvUpdateDate.setText("" + (TextUtils.isEmpty(updateDate) ? "未知" : updateDate));
        MetroData metroData = cache.getMetroData();
        if (metroData != null && metroData.operatorCompanies != null && !metroData.operatorCompanies.isEmpty()) {
            List<String> names = new ArrayList<>();
            for (OperatorCompany company : metroData.operatorCompanies) {
                if (!TextUtils.isEmpty(company.Name)) names.add(company.Name);
            }
            tvOperators.setText("" + (names.isEmpty() ? "暂无数据" : TextUtils.join("、", names)));
        } else {
            tvOperators.setText("暂无数据");
        }

        tvTotalMileage.setText("" + mileageStr);
        if (hasFuture) {
            cityFutureRow.setVisibility(View.VISIBLE);
            tvFutureMileage.setText("" + mileageFutureStr);
        } else {
            // 整行隐藏：只隐藏值会留下「未来总里程」空瓷片和一行空白
            cityFutureRow.setVisibility(View.GONE);
        }
    }

    // ---------- 显示票价表 ----------
    @SuppressLint("DefaultLocale")
    private void displayPriceTable() {
        if (priceTable == null) return;
        priceTable.removeAllViews();

        DataCache cache = DataCache.getInstance();

        TableRow titleNormalRow = new TableRow(this);
        TextView titleNormal = new TextView(this);
        titleNormal.setText("分段计价");
        titleNormal.setTextSize(16);
        titleNormal.setTextColor(ContextCompat.getColor(this, R.color.qq_text));
        titleNormal.setTypeface(android.graphics.Typeface.DEFAULT_BOLD);
        titleNormal.setPadding(0, 16, 0, 8);
        titleNormalRow.addView(titleNormal);

        // ========== 表头 ==========
        TableRow headerRow = new TableRow(this);
        headerRow.setBackgroundColor(ContextCompat.getColor(this, R.color.qq_blue_soft));
        headerRow.setPadding(0, 0, 0, 0);

        TextView tv1 = createTableTextView("里程区间(km)", ContextCompat.getColor(this, R.color.qq_blue_dark));
        tv1.setPadding(16, 10, 8, 10);
        tv1.setGravity(Gravity.START);
        headerRow.addView(tv1);

        TextView tv2 = createTableTextView("票价(元)", ContextCompat.getColor(this, R.color.qq_blue_dark));
        tv2.setPadding(8, 10, 16, 10);
        tv2.setGravity(Gravity.END);
        headerRow.addView(tv2);

        priceTable.addView(titleNormalRow);
        priceTable.addView(headerRow);

        // ========== 分段规则 ==========
        List<FareSegment> segments = cache.getFareSegments();
        boolean hasData = false;
        int rowIndex = 0;

        if (segments != null && !segments.isEmpty()) {
            for (FareSegment fs : segments) {
                String range = String.format("%.0f ~ %.0f", fs.rangeStart, fs.rangeEnd);
                String fare = String.format("%.1f 元", fs.fare);
                addStyledRow(range, fare, rowIndex++ % 2 == 0);
                hasData = true;
            }
        }

        // ========== 线性扩展 ==========
        LinearExtension le = cache.getLinearExtension();
        if (le != null && le.threshold > 0) {
            String range = "> " + (int) le.threshold + " km";
            String fare = String.format("附加部分每公里 %.2f 元", le.ratePerKm);
            addStyledRow(range, fare, rowIndex++ % 2 == 0);
            hasData = true;
        }

        if (!hasData) {
            addStyledRow("暂无分段规则", "—", true);
        }

        // ========== 特殊线路 ==========
        List<SpecialLineRule> specials = cache.getSpecialLineRules();
        if (specials != null && !specials.isEmpty()) {

            // 特殊线路标题（占两列）
            TableRow titleRow = new TableRow(this);
            TextView titleTv = new TextView(this);
            titleTv.setText("特殊线路");
            titleTv.setTextSize(16);
            titleTv.setTextColor(ContextCompat.getColor(this, R.color.qq_text));
            titleTv.setTypeface(android.graphics.Typeface.DEFAULT_BOLD);
            titleTv.setPadding(0, 16, 0, 8);
            titleRow.addView(titleTv);
            priceTable.addView(titleRow);

            // 特殊线路表头
            TableRow specialHeader = new TableRow(this);
            specialHeader.setBackgroundColor(ContextCompat.getColor(this, R.color.qq_blue_soft));
            specialHeader.setPadding(0, 0, 0, 0);

            TextView sh1 = createTableTextView("线路名称", ContextCompat.getColor(this, R.color.qq_blue_dark));
            sh1.setPadding(16, 10, 8, 10);
            sh1.setGravity(Gravity.START);
            specialHeader.addView(sh1);

            TextView sh2 = createTableTextView("计价规则", ContextCompat.getColor(this, R.color.qq_blue_dark));
            sh2.setPadding(8, 10, 16, 10);
            sh2.setGravity(Gravity.END);
            specialHeader.addView(sh2);

            priceTable.addView(specialHeader);

            Map<String, String> lineNameMap = cache.getLineNameMap();
            // 同一条线路可能有多条规则（分段加价、双向各一条），表格里按线路合并成一行，
            // 否则北京大兴机场线会出现 3 行一模一样的「大兴机场线」。
            Map<String, List<SpecialLineRule>> byLine = new LinkedHashMap<>();
            for (SpecialLineRule r : specials) {
                byLine.computeIfAbsent(r.lineId, k -> new ArrayList<>()).add(r);
            }
            int specialIndex = 0;
            for (Map.Entry<String, List<SpecialLineRule>> entry : byLine.entrySet()) {
                String displayName = lineNameMap != null ? lineNameMap.get(entry.getKey()) : entry.getKey();
                if (TextUtils.isEmpty(displayName)) displayName = entry.getKey();
                String fareInfo = getFareInfo(entry.getValue());
                addStyledRow(displayName, fareInfo, specialIndex++ % 2 == 0);
            }
        }
    }

    // ========== 新增辅助方法 ==========
    private void addStyledRow(String col1, String col2, boolean isEven) {
        TableRow row = new TableRow(this);
        int bgColor = isEven ? ContextCompat.getColor(this, R.color.qq_field) : getResources().getColor(R.color.white);
        row.setBackgroundColor(bgColor);
        row.setPadding(0, 0, 0, 0);

        TextView tv1 = new TextView(this);
        tv1.setText(col1);
        tv1.setTextColor(ContextCompat.getColor(this, R.color.qq_text));
        tv1.setTextSize(14);
        tv1.setPadding(16, 10, 8, 10);
        tv1.setGravity(Gravity.START);
        row.addView(tv1);

        TextView tv2 = new TextView(this);
        tv2.setText(col2);
        tv2.setTextColor(ContextCompat.getColor(this, R.color.qq_blue_dark));
        tv2.setTextSize(14);
        tv2.setPadding(8, 10, 16, 10);
        tv2.setGravity(Gravity.END);
        // 价格加粗
        if (col2.contains("元") || col2.contains("+")) {
            tv2.setTypeface(android.graphics.Typeface.DEFAULT_BOLD);
            tv2.setTextColor(ContextCompat.getColor(this, R.color.qq_blue_dark));
        }
        row.addView(tv2);

        priceTable.addView(row);
    }

    @NonNull
    private TextView createTableTextView(String text, int textColor) {
        TextView tv = new TextView(this);
        tv.setText(text);
        tv.setPadding(8, 8, 8, 8);
        tv.setGravity(Gravity.CENTER);
        tv.setTextColor(textColor);
        return tv;
    }

    @NonNull
    private static String getFareInfo(List<SpecialLineRule> rules) {
        Double wholeLine = null;
        double maxSurcharge = 0;
        boolean hasSurcharge = false;
        for (SpecialLineRule r : rules) {
            if (r.all != null) {
                wholeLine = wholeLine == null ? r.all : Math.max(wholeLine, r.all);
            }
            if (r.surcharge != null) {
                for (Surcharge sur : r.surcharge) {
                    hasSurcharge = true;
                    if (sur.price > maxSurcharge) maxSurcharge = sur.price;
                }
            }
        }
        if (wholeLine != null) {
            return "全程 " + wholeLine + "元";
        }
        if (hasSurcharge) {
            return "基础+附加费(最高" + maxSurcharge + "元)";
        }
        return "未知";
    }

    // ---------- 显示线路列表（图例） ----------
    private void displayLineList() {
        legendItems.clear();
        legendItems.addAll(LegendBuilder.buildLegendItems(DataCache.getInstance(), true));
        legendAdapter.notifyDataSetChanged();

        // 点击跳转线路详情
        lineListView.setItems(legendItems);
        lineListView.setOnItemSelectedListener(this::openStationLineDetailActivity);
        lineListView.setOnItemLongClickListener(this::openStationLineDetailActivity);

        // 关键：强制重新测量 ListView 高度，使其完全展开
        WidgetUtils.setListViewHeightBasedOnChildren(lineListView);
    }

    private void openStationLineDetailActivity(LineLegendItem item) {
        Intent intent = new Intent(this, DirectionInfoActivity.class);
        intent.putExtra(DirectionInfoActivity.EXTRA_LINE_ID, item.lineId);
        // 起终点直接取本页字段（StartEndBar 那一行已不显示，不能从控件里读）
        if (!TextUtils.isEmpty(startStation)) intent.putExtra("start_station", startStation);
        if (!TextUtils.isEmpty(endStation)) intent.putExtra("end_station", endStation);
        startActivityForResult(intent, REQUEST_LINE_DETAIL);
    }

    // ---------- 更新起终点显示 ----------
    /** 起终点不再占一整行：有路线时露出悬浮 Tip，无路线时连球都不出现。 */
    private void updateStartEndDisplay() {
        boolean hasRoute = !TextUtils.isEmpty(startStation) || !TextUtils.isEmpty(endStation);
        tipBubble.setVisibility(hasRoute ? View.VISIBLE : View.GONE);
    }

    /** 点击悬浮球时的 Toast：起点 / 终点（哪端没设置就不提哪端）。 */
    private void showStartEndTip() {
        String message;
        if (!TextUtils.isEmpty(startStation) && !TextUtils.isEmpty(endStation)) {
            message = startStation + " → " + endStation;
        } else if (!TextUtils.isEmpty(startStation)) {
            message = "起点：" + startStation;
        } else if (!TextUtils.isEmpty(endStation)) {
            message = "终点：" + endStation;
        } else {
            message = "尚未设置起终点";
        }
        Toast.makeText(this, message, Toast.LENGTH_SHORT).show();
    }
}
