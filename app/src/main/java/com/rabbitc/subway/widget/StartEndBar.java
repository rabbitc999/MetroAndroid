// com.rabbitc.subway.widget.StartEndBar.java
package com.rabbitc.subway.widget;

import android.content.Context;
import android.content.res.TypedArray;
import android.util.AttributeSet;
import android.view.LayoutInflater;
import android.view.View;
import android.view.ViewGroup;
import android.view.ViewGroup.MarginLayoutParams;
import android.widget.Button;
import android.widget.LinearLayout;
import android.widget.TextView;

import androidx.annotation.Nullable;

import com.rabbitc.subway.R;

/**
 * 起终点站点栏控件，用于显示和切换当前查询的起点和终点站点。
 * <p>
 * 支持从 XML 属性设置起终点文本、提示文本和返回按钮可见性。
 * 通过 {@link OnStartEndClickListener} 回调返回按钮点击事件。
 * </p>
 */
public class StartEndBar extends LinearLayout {

    private TextView tvStart;
    private TextView tvEnd;
    private TextView tvHint;
    private TextView tvHeadTitle;
    private LinearLayout headBar;
    private LinearLayout selectionRow;
    private Button btnBack;
    /** 右侧 40dp 占位：与返回按钮对称保证标题居中，返回键隐藏时一并隐藏。 */
    private View headSpacer;

    /** 由 {@code app:alwaysShowSelection} 控制：两端都未选时是否仍显示这一行（地图页需要）。 */
    private boolean alwaysShowSelection;

    /** 头部栏自带的下边距（QqHeadBar 的 12dp marginBottom），起终点行隐藏时一并收起。 */
    private int headBarBottomMargin;

    private OnStartEndClickListener listener;

    /**
     * 起终点栏回调接口。
     */
    public interface OnStartEndClickListener {
        /**
         * 当用户点击返回按钮时回调。
         */
        void onBackClick();
    }

    /**
     * 通过代码创建 StartEndBar 实例。
     *
     * @param context 上下文
     */
    public StartEndBar(Context context) {
        this(context, null);
    }

    /**
     * 从 XML 布局中创建 StartEndBar 实例。
     *
     * @param context 上下文
     * @param attrs   属性集，可包含 {@code R.styleable.StartEndBar} 中定义的属性
     */
    public StartEndBar(Context context, @Nullable AttributeSet attrs) {
        this(context, attrs, 0);
    }

    /**
     * 从 XML 布局中创建 StartEndBar 实例（含默认样式属性）。
     *
     * @param context      上下文
     * @param attrs        属性集
     * @param defStyleAttr 默认样式属性
     */
    public StartEndBar(Context context, @Nullable AttributeSet attrs, int defStyleAttr) {
        super(context, attrs, defStyleAttr);
        init(context, attrs);
    }

    private void init(Context context, AttributeSet attrs) {
        LayoutInflater.from(context).inflate(R.layout.view_start_end_bar, this, true);

        tvStart = findViewById(R.id.tv_start);
        tvEnd = findViewById(R.id.tv_end);
        tvHint = findViewById(R.id.tv_hint);
        btnBack = findViewById(R.id.btn_back);
        headSpacer = findViewById(R.id.head_spacer);
        selectionRow = findViewById(R.id.selectionRow);
        headBar = findViewById(R.id.headBar);
        tvHeadTitle = findViewById(R.id.tv_head_title);

        btnBack.setOnClickListener(v -> {
            if (listener != null) listener.onBackClick();
        });

        // 记录头部栏自带的下边距（QqHeadBar 的 12dp marginBottom），
        // 起终点行整行隐藏时要把这段边距一并收起，否则白底会把它染成一条白边
        if (headBar.getLayoutParams() instanceof MarginLayoutParams) {
            headBarBottomMargin = ((MarginLayoutParams) headBar.getLayoutParams()).bottomMargin;
        }

        // 从 XML 读取自定义属性
        if (attrs != null) {
            TypedArray a = context.obtainStyledAttributes(attrs, R.styleable.StartEndBar);
            String startText = a.getString(R.styleable.StartEndBar_startText);
            String endText = a.getString(R.styleable.StartEndBar_endText);
            String hintText = a.getString(R.styleable.StartEndBar_hintText);
            boolean showBack = a.getBoolean(R.styleable.StartEndBar_showBackButton, false);
            boolean showHint = a.getBoolean(R.styleable.StartEndBar_showHint, false);
            alwaysShowSelection = a.getBoolean(R.styleable.StartEndBar_alwaysShowSelection, false);
            String titleText = a.getString(R.styleable.StartEndBar_titleText);
            a.recycle();

            if (startText != null) tvStart.setText(startText);
            if (endText != null) tvEnd.setText(endText);
            if (hintText != null) tvHint.setText(hintText);
            setTitle(titleText);
            showBackButton(showBack);
            tvHint.setVisibility(showHint ? View.VISIBLE : View.GONE);
        }
        // 详情类页面（城市详情 / 线路详情 / 方向详情）没有选中站点时不该露出「未选择 → 未选择」这一行
        updateSelectionVisibility();
    }

    /**
     * 起终点行可见性：XML 显式给了文案（地图页）就常驻，否则有任一端选中才显示。
     *
     * <p>行被隐藏时同步把头部栏的下边距清零：本控件的白底背景会覆盖子 View 的
     * margin 区域，留着 12dp 下边距就会在浅蓝标题下面露出一条白边。
     */
    private void updateSelectionVisibility() {
        if (selectionRow == null || headBar == null) return;
        boolean visible = alwaysShowSelection
                || getStartStation() != null
                || getEndStation() != null;
        selectionRow.setVisibility(visible ? View.VISIBLE : View.GONE);
        if (headBar.getLayoutParams() instanceof MarginLayoutParams) {
            MarginLayoutParams marginParams = (MarginLayoutParams) headBar.getLayoutParams();
            marginParams.bottomMargin = visible ? headBarBottomMargin : 0;
            headBar.setLayoutParams(marginParams);
        }
    }

    /** 是否允许在两端都未选时仍显示起终点行。 */
    public void setAlwaysShowSelection(boolean always) {
        this.alwaysShowSelection = always;
        updateSelectionVisibility();
    }

    // ----- 公共方法 -----
    /**
     * 设置浅蓝色通栏标题；传 null / 空串时隐藏标题栏。
     */
    public void setTitle(String title) {
        if (headBar == null || tvHeadTitle == null) return;
        if (title == null || title.isEmpty()) {
            headBar.setVisibility(View.GONE);
        } else {
            tvHeadTitle.setText(title);
            headBar.setVisibility(View.VISIBLE);
        }
    }

    /**
     * 设置起点站点名称。
     *
     * @param station 站点名称，{@code null} 时显示"未选择"
     */
    public void setStartStation(String station) {
        tvStart.setText(station != null ? station : "未选择");
        updateSelectionVisibility();
    }

    /**
     * 设置终点���点名称。
     *
     * @param station 站点名称，{@code null} 时显示"未选择"
     */
    public void setEndStation(String station) {
        tvEnd.setText(station != null ? station : "未选择");
        updateSelectionVisibility();
    }

    /**
     * 同时设置起点和终点站点名称。
     *
     * @param start 起点站名
     * @param end   终点站名
     */
    public void setStartEnd(String start, String end) {
        tvStart.setText(start != null ? start : "未选择");
        tvEnd.setText(end != null ? end : "未选择");
        updateSelectionVisibility();
    }

    /**
     * 设置返回按钮的可见性。
     *
     * @param show {@code true} 显示返回按钮，{@code false} 隐藏
     */
    public void showBackButton(boolean show) {
        btnBack.setVisibility(show ? View.VISIBLE : View.GONE);
        // 标题居中依赖「左 40dp 返回键 + 右 40dp 占位」对称；只藏一边标题就会偏 20dp
        if (headSpacer != null) {
            headSpacer.setVisibility(show ? View.VISIBLE : View.GONE);
        }
    }

    /**
     * 设置提示文本内容。
     *
     * @param hint 提示文字
     */
    public void setHintText(String hint) {
        tvHint.setText(hint);
    }

    /**
     * 设置提示文本的可见性。
     *
     * @param show {@code true} 显示提示，{@code false} 隐藏
     */
    public void showHint(boolean show) {
        tvHint.setVisibility(show ? View.VISIBLE : View.GONE);
    }

    /**
     * 设置起终点栏点击监听器（返回按钮）。
     *
     * @param listener 点击监听器，可为 {@code null}
     */
    public void setOnStartEndClickListener(OnStartEndClickListener listener) {
        this.listener = listener;
    }

    /**
     * 获取起点站点名称。
     *
     * @return 站点名称，若为"未选择"则返回 {@code null}
     */
    public String getStartStation() {
        String text = tvStart.getText().toString().trim();
        return text.isEmpty() || "未选择".equals(text) ? null : text;
    }

    /**
     * 获取终点站点名称。
     *
     * @return 站点名称，若为"未选择"则返回 {@code null}
     */
    public String getEndStation() {
        String text = tvEnd.getText().toString().trim();
        return text.isEmpty() || "未选择".equals(text) ? null : text;
    }
}