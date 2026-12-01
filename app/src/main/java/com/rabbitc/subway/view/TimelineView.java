package com.rabbitc.subway.view;

import android.content.Context;
import android.graphics.Canvas;
import android.graphics.Paint;
import android.text.TextPaint;
import android.util.AttributeSet;
import android.view.MotionEvent;
import android.view.View;

import androidx.annotation.NonNull;
import androidx.annotation.Nullable;
import androidx.core.content.ContextCompat;

import com.rabbitc.subway.R;

import java.util.ArrayList;
import java.util.List;

/**
 * 开通日时间轴：一条等距刻度尺，拖一下换一个开通日。
 *
 * <p><b>为什么不用 SeekBar：</b>SeekBar 的可用轨道 = 控件宽 - 左右 padding - 滑块宽，
 * 这个值拿到手才知道，外面对不齐；而历史页恰好需要「每一档一根刻度」，刻度必须和滑块
 * 停的位置严格重合，否则用户看到的是刻度在 1999，实际落到 2000。这里所有几何都由
 * {@link #xOf(int)} 一个函数算，刻度、进度、滑块共用，天然不会错位。</p>
 *
 * <p><b>刻度密度：</b>48 档在 1000px 上每档约 21px，全部画成短刻度；年份首档画高一档，
 * 年份文字用贪心避让——放不下就不放，宁可少几个年份，也不让字叠在一起。</p>
 */
public class TimelineView extends View {

    /** 换档回调。拖动过程中 {@code settled=false}，松手补一次 {@code settled=true}。 */
    public interface OnIndexChangedListener {
        void onIndexChanged(int index, boolean fromUser, boolean settled);
    }

    private static final int TRACK_COLOR = R.color.qq_line;
    private static final int TICK_COLOR = R.color.timeline_tick;
    private static final int ACCENT_COLOR = R.color.metro_accent;
    private static final int LABEL_COLOR = R.color.qq_muted;

    private final Paint trackPaint = new Paint(Paint.ANTI_ALIAS_FLAG);
    private final Paint tickPaint = new Paint(Paint.ANTI_ALIAS_FLAG);
    private final Paint progressPaint = new Paint(Paint.ANTI_ALIAS_FLAG);
    private final Paint knobFillPaint = new Paint(Paint.ANTI_ALIAS_FLAG);
    private final Paint knobRingPaint = new Paint(Paint.ANTI_ALIAS_FLAG);
    private final TextPaint labelPaint = new TextPaint(Paint.ANTI_ALIAS_FLAG);

    private final List<String> dates = new ArrayList<>();
    /** 每一档的年份（和 dates 等长），避免每帧再切字符串。 */
    private final List<String> years = new ArrayList<>();

    private int index = 0;
    private float padH;
    private float trackY;
    private float labelBaseline;
    private float knobR;

    /** 每一档的线网总里程（km），等长于 dates；null 时不画曲线。 */
    private float[] kmSeries;
    private final Paint curveFillPaint = new Paint(Paint.ANTI_ALIAS_FLAG);
    private final Paint curveStrokePaint = new Paint(Paint.ANTI_ALIAS_FLAG);
    private android.graphics.Path curvePath = new android.graphics.Path();

    private boolean dragging;
    private OnIndexChangedListener listener;

    public TimelineView(Context context) {
        this(context, null);
    }

    public TimelineView(Context context, @Nullable AttributeSet attrs) {
        this(context, attrs, 0);
    }

    public TimelineView(Context context, @Nullable AttributeSet attrs, int defStyleAttr) {
        super(context, attrs, defStyleAttr);
        float d = getResources().getDisplayMetrics().density;

        knobR = 7f * d;
        padH = knobR + 4f * d;
        trackPaint.setColor(ContextCompat.getColor(context, TRACK_COLOR));
        trackPaint.setStrokeWidth(3f * d);
        trackPaint.setStrokeCap(Paint.Cap.ROUND);

        tickPaint.setColor(ContextCompat.getColor(context, TICK_COLOR));
        tickPaint.setStrokeWidth(1.4f * d);
        tickPaint.setStrokeCap(Paint.Cap.ROUND);

        progressPaint.setColor(ContextCompat.getColor(context, ACCENT_COLOR));
        progressPaint.setStrokeWidth(3f * d);
        progressPaint.setStrokeCap(Paint.Cap.ROUND);

        curveFillPaint.setColor(ContextCompat.getColor(context, R.color.qq_blue_soft));
        curveFillPaint.setStyle(Paint.Style.FILL);
        curveStrokePaint.setColor(ContextCompat.getColor(context, ACCENT_COLOR));
        curveStrokePaint.setStrokeWidth(1.6f * d);
        curveStrokePaint.setStyle(Paint.Style.STROKE);
        curveStrokePaint.setStrokeJoin(Paint.Join.ROUND);

        knobFillPaint.setColor(0xFFFFFFFF);
        knobFillPaint.setStyle(Paint.Style.FILL);
        knobRingPaint.setColor(ContextCompat.getColor(context, ACCENT_COLOR));
        knobRingPaint.setStyle(Paint.Style.STROKE);
        knobRingPaint.setStrokeWidth(3f * d);

        labelPaint.setColor(ContextCompat.getColor(context, LABEL_COLOR));
        labelPaint.setTextSize(9.5f * d);
        labelPaint.setTextAlign(Paint.Align.LEFT);
    }

    // ==================== 数据 ====================

    /** 设置全部开通日（ISO {@code yyyy-MM-dd}，升序）。下标即档位。 */
    public void setDates(@NonNull List<String> isoDates) {
        dates.clear();
        dates.addAll(isoDates);
        years.clear();
        for (String iso : dates) {
            years.add(iso.length() >= 4 ? iso.substring(0, 4) : iso);
        }
        if (index >= dates.size()) index = Math.max(0, dates.size() - 1);
        invalidate();
    }

    /** 设置每档里程（km），画在年份标签和轨道之间；每档 x 位置复用 {@link #xOf}。 */
    public void setKmSeries(float[] v) {
        kmSeries = v;
        invalidate();
    }

    public void setOnIndexChangedListener(OnIndexChangedListener l) {
        listener = l;
    }

    public int getIndex() {
        return index;
    }

    /** 外部（上一档/下一档按钮）设置档位，不回调，避免和调用方互相踢皮球。 */
    public void setIndex(int i) {
        if (dates.isEmpty()) return;
        int clamped = Math.max(0, Math.min(dates.size() - 1, i));
        if (clamped == index) {
            invalidate();
            return;
        }
        index = clamped;
        invalidate();
    }

    // ==================== 几何 ====================

    private float xOf(int i) {
        int n = dates.size();
        if (n <= 1) return getWidth() / 2f;
        float usable = getWidth() - padH * 2f;
        return padH + usable * i / (n - 1f);
    }

    private int indexOfX(float x) {
        int n = dates.size();
        if (n <= 1) return 0;
        float usable = getWidth() - padH * 2f;
        if (usable <= 0) return 0;
        float t = (x - padH) / usable;
        return Math.max(0, Math.min(n - 1, Math.round(t * (n - 1))));
    }

    @Override
    protected void onSizeChanged(int w, int h, int oldw, int oldh) {
        super.onSizeChanged(w, h, oldw, oldh);
        float d = getResources().getDisplayMetrics().density;
        // 上方留给年份文字（约 12dp 行高），下方留给旋钮半径
        labelBaseline = 12f * d;
        trackY = h - knobR - 3f * d;
    }

    @Override
    protected void onMeasure(int widthMeasureSpec, int heightMeasureSpec) {
        int d = (int) getResources().getDisplayMetrics().density;
        int desired = 58 * d;
        int h = resolveSize(desired, heightMeasureSpec);
        int w = resolveSize(getSuggestedMinimumWidth(), widthMeasureSpec);
        setMeasuredDimension(w, h);
    }

    // ==================== 绘制 ====================

    @Override
    protected void onDraw(@NonNull Canvas c) {
        int n = dates.size();
        if (n == 0) return;
        float d = getResources().getDisplayMetrics().density;

        float x0 = xOf(0);
        float x1 = xOf(n - 1);
        c.drawLine(x0, trackY, x1, trackY, trackPaint);

        // 刻度：年份首档高一倍，其余短刻度；刻度画在轨道上方，不压手
        for (int i = 0; i < n; i++) {
            float x = xOf(i);
            boolean yearStart = i == 0 || !years.get(i).equals(years.get(i - 1));
            float len = (yearStart ? 7f : 4f) * d;
            c.drawLine(x, trackY - len, x, trackY - 1f * d, tickPaint);
        }

        // 已走过的部分
        float kx = xOf(index);
        if (kx > x0) c.drawLine(x0, trackY, kx, trackY, progressPaint);

        // 里程曲线：档位等距，纵轴是这一档的线网总里程。
        // 画成「细线 + 浅色填充」当背景用，别抢轨道的戏。
        if (kmSeries != null && kmSeries.length == n) {
            float top = labelBaseline + 6f * d;
            float bottom = trackY - 9f * d;
            float max = 1f;
            for (float v : kmSeries) max = Math.max(max, v);
            curvePath.reset();
            for (int i = 0; i < n; i++) {
                float x = xOf(i);
                float y = bottom - (bottom - top) * (kmSeries[i] / max);
                if (i == 0) curvePath.moveTo(x, y);
                else curvePath.lineTo(x, y);
            }
            android.graphics.Path fill = new android.graphics.Path();
            fill.set(curvePath);
            fill.lineTo(xOf(n - 1), bottom);
            fill.lineTo(x0, bottom);
            fill.close();
            c.drawPath(fill, curveFillPaint);
            c.drawPath(curvePath, curveStrokePaint);

            // 当前档的标记：一个小点，加一根淡色竖线接到轨道上
            float mx = xOf(index);
            float my = bottom - (bottom - top) * (kmSeries[index] / max);
            c.drawLine(mx, my, mx, trackY, tickPaint);
            knobFillPaint.setColor(ContextCompat.getColor(getContext(), ACCENT_COLOR));
            c.drawCircle(mx, my, 3.2f * d, knobFillPaint);
            knobFillPaint.setColor(0xFFFFFFFF);
        }

        // 年份文字：贪心避让，放不下就跳过
        labelPaint.setColor(ContextCompat.getColor(getContext(), LABEL_COLOR));
        float minGap = labelPaint.measureText("0000") + 10f * d;
        float lastRight = -Float.MAX_VALUE;
        for (int i = 0; i < n; i++) {
            if (i != 0 && years.get(i).equals(years.get(i - 1))) continue;
            float x = xOf(i);
            // 贴着右边界的那几年会被截断，索性不画
            if (x + labelPaint.measureText(years.get(i)) > getWidth() - 2f * d) continue;
            if (x < lastRight + 2f * d) continue;
            c.drawText(years.get(i), x, labelBaseline, labelPaint);
            lastRight = x + minGap;
        }

        // 滑块：白底 + 蓝环，压在轨道上也能看清当前位置
        c.drawCircle(kx, trackY, knobR, knobFillPaint);
        c.drawCircle(kx, trackY, knobR - 1.5f * d, knobRingPaint);
    }

    // ==================== 交互 ====================

    @Override
    public boolean onTouchEvent(MotionEvent e) {
        if (dates.isEmpty()) return false;
        switch (e.getActionMasked()) {
            case MotionEvent.ACTION_DOWN:
                dragging = true;
                // 别让外层 ScrollView 把拖动抢走，否则拖到一半变成滚动页面
                if (getParent() != null) getParent().requestDisallowInterceptTouchEvent(true);
                handleTouch(e.getX(), false);
                return true;
            case MotionEvent.ACTION_MOVE:
                if (!dragging) return false;
                handleTouch(e.getX(), false);
                return true;
            case MotionEvent.ACTION_UP:
            case MotionEvent.ACTION_CANCEL:
                if (!dragging) return false;
                dragging = false;
                if (getParent() != null) getParent().requestDisallowInterceptTouchEvent(false);
                handleTouch(e.getX(), true);
                performClick();
                return true;
            default:
                return super.onTouchEvent(e);
        }
    }

    @Override
    public boolean performClick() {
        super.performClick();
        return true;
    }

    private void handleTouch(float x, boolean settled) {
        int i = indexOfX(x);
        boolean changed = i != index;
        index = i;
        invalidate();
        if (listener != null && (changed || settled)) {
            listener.onIndexChanged(i, true, settled);
        }
    }
}
