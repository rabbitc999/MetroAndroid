package com.rabbitc.subway.utils;

import static android.content.Context.INPUT_METHOD_SERVICE;

import android.content.Context;
import android.graphics.Color;
import android.graphics.Path;
import android.graphics.PointF;
import android.view.View;
import android.view.inputmethod.InputMethodManager;

import java.util.ArrayList;
import java.util.List;

/**
 * 图形与视图工具类。
 * <p>
 * 提供平滑路径生成（Catmull-Rom 样条插值）、颜色亮度判断及软键盘隐藏等辅助方法，
 * 供地铁线路图绘制及界面交互使用。
 * </p>
 */
public class GraphicsViewUtils {
    /**
     * 通过 Catmull-Rom 样条插值生成平滑路径。
     *
     * @param points              控制点列表
     * @param closed              是否闭合路径
     * @param segmentsPerSegment  每段插值细分数
     * @return 平滑 Path 对象
     */
    public static Path createSmoothPath(List<PointF> points, boolean closed, int segmentsPerSegment) {
        Path path = new Path();
        List<PointF> samples = createSmoothPoints(points, closed, segmentsPerSegment);
        if (samples.isEmpty()) return path;
        boolean first = true;
        for (PointF p : samples) {
            if (first) {
                path.moveTo(p.x, p.y);
                first = false;
            } else {
                path.lineTo(p.x, p.y);
            }
        }
        return path;
    }

    /**
     * 折线版路径：逐点直线连接，拐角靠 Paint 的 ROUND join 抹圆。
     *
     * @param points 控制点列表
     * @param closed 是否闭合
     * @return 折线 Path
     */
    public static Path createPolylinePath(List<PointF> points, boolean closed) {
        Path path = new Path();
        if (points == null || points.size() < 2) return path;
        path.moveTo(points.get(0).x, points.get(0).y);
        for (int i = 1; i < points.size(); i++) {
            path.lineTo(points.get(i).x, points.get(i).y);
        }
        if (closed) path.close();
        return path;
    }

    /**
     * 折线采样点：与 {@link #createSmoothPoints(List, boolean, int)} 严格同样的索引口径
     * （站点 i 落在第 i * segmentsPerSegment 个采样上、末站不含），只是相邻点之间
     * 线性插值。这样高架/计费叠加层按「第几段第几个采样」取点的逻辑不用改。
     */
    public static List<PointF> createPolylinePoints(List<PointF> points, boolean closed,
                                                    int segmentsPerSegment) {
        List<PointF> samples = new ArrayList<>();
        if (points == null || points.size() < 2) return samples;
        int seg = Math.max(1, segmentsPerSegment);
        int n = points.size();
        int last = closed ? n : n - 1;   // 闭合时多一段（末点 → 首点）
        for (int i = 0; i < last; i++) {
            PointF a = points.get(i);
            PointF b = points.get((i + 1) % n);
            for (int j = 0; j < seg; j++) {
                float t = (float) j / seg;
                samples.add(new PointF(a.x + (b.x - a.x) * t, a.y + (b.y - a.y) * t));
            }
        }
        return samples;
    }

    /**
     * 与 {@link #createSmoothPath(List, boolean, int)} 完全同源的采样点版本：
     * 返回平滑折线的采样点列表（站点 i 恰好落在第 i * segmentsPerSegment 个采样上，
     * 末站不含在内——与既有路径行为一致）。供需要在平滑路径上截取子段
     * （如高架段叠加）的视图复用。
     */
    public static List<PointF> createSmoothPoints(List<PointF> points, boolean closed, int segmentsPerSegment) {
        List<PointF> samples = new ArrayList<>();
        if (points == null || points.size() < 2) return samples;
        if (points.size() == 2) {
            samples.add(points.get(0));
            samples.add(points.get(1));
            return samples;
        }
        List<PointF> pts = new ArrayList<>(points);
        if (pts.size() < 4) {
            samples.addAll(pts);
            return samples;
        }
        List<PointF> expanded = new ArrayList<>();
        if (closed) {
            int n = pts.size();
            expanded.add(pts.get(n - 2));
            expanded.add(pts.get(n - 1));
            expanded.addAll(pts);
            expanded.add(pts.get(0));
            expanded.add(pts.get(1));
        } else {
            PointF first = pts.get(0);
            PointF second = pts.get(1);
            PointF last = pts.get(pts.size() - 1);
            PointF prevLast = pts.get(pts.size() - 2);
            expanded.add(new PointF(first.x - (second.x - first.x), first.y - (second.y - first.y)));
            expanded.addAll(pts);
            expanded.add(new PointF(last.x + (last.x - prevLast.x), last.y + (last.y - prevLast.y)));
        }

        for (int i = 0; i < expanded.size() - 3; i++) {
            PointF p0 = expanded.get(i);
            PointF p1 = expanded.get(i + 1);
            PointF p2 = expanded.get(i + 2);
            PointF p3 = expanded.get(i + 3);
            for (int j = 0; j < segmentsPerSegment; j++) {
                float t = (float) j / segmentsPerSegment;
                float t2 = t * t;
                float t3 = t2 * t;
                float x = 0.5f * ((2 * p1.x) +
                        (-p0.x + p2.x) * t +
                        (2 * p0.x - 5 * p1.x + 4 * p2.x - p3.x) * t2 +
                        (-p0.x + 3 * p1.x - 3 * p2.x + p3.x) * t3);
                float y = 0.5f * ((2 * p1.y) +
                        (-p0.y + p2.y) * t +
                        (2 * p0.y - 5 * p1.y + 4 * p2.y - p3.y) * t2 +
                        (-p0.y + 3 * p1.y - 3 * p2.y + p3.y) * t3);
                samples.add(new PointF(x, y));
            }
        }
        return samples;
    }

    /**
     * 判断颜色是否明亮（用于决定文字颜色）。
     *
     * @param color 颜色值
     * @return true 表示亮色
     */
    public static boolean isColorBright(int color) {
        double luminance = 0.299 * Color.red(color) + 0.587 * Color.green(color) + 0.114 * Color.blue(color);
        return luminance > 160;
    }

    /**
     * 隐藏软键盘。
     *
     * @param context 上下文
     * @param view    当前获得焦点的视图
     */
    public static void hideKeyboard(Context context, View view) {
        if (view != null) {
            InputMethodManager imm = (InputMethodManager) context.getSystemService(INPUT_METHOD_SERVICE);
            if (imm != null) {
                imm.hideSoftInputFromWindow(view.getWindowToken(), 0);
            }
        }
    }
}
