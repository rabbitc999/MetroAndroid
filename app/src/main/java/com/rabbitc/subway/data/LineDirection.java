package com.rabbitc.subway.data;

import com.rabbitc.subway.data.json.SegmentType;

import java.util.List;

/**
 * 线路方向信息，表示某条线路的一个行驶方向。
 * <p>
 * 包含该方向的起终点、沿途站点及未来规划标记。
 * </p>
 */
public class LineDirection {

    /** 方向起点站名 */
    public String start;

    /** 方向终点站名 */
    public String end;

    /** 沿途站点列表（按顺序） */
    public List<String> stations;

    /** 是否为规划线路 */
    public boolean isFuture;

    /** 线路ID */
    public String lineID;

    /** 路段敷设类型叠加（高架/地面段声明），可为 null */
    public List<SegmentType> segmentTypes;

    /**
     * 绘图模式：空/默认走 Catmull-Rom 平滑曲线；{@code "polyline"} 走折线。
     * <p>
     * 折线给形状点稀疏、站间距几十公里的线路（城际、市郊铁路）用：Catmull-Rom
     * 的切向量取前后站连线的半向量，跨度一大曲线就被甩出去，画出离谱的绕行。
     * </p>
     */
    public String geometry;

    /** 创建一个线路方向模型。 */
    public LineDirection(String lineID, String start, String end, List<String> stations,
                         boolean isFuture) {
        this(lineID, start, end, stations, isFuture, null);
    }

    /** 创建一个线路方向模型（带敷设类型叠加）。 */
    public LineDirection(String lineID, String start, String end, List<String> stations,
                         boolean isFuture, List<SegmentType> segmentTypes) {
        this.lineID = lineID;
        this.start = start;
        this.end = end;
        this.stations = stations;
        this.isFuture = isFuture;
        this.segmentTypes = segmentTypes;
    }
}
