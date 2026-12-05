package com.rabbitc.subway.data;

import java.io.Serializable;

/**
 * 行程分段信息，用于展示路径中每一段的具体细节。
 * <p>
 * 由 {@link com.rabbitc.subway.algorithm.MetroGraph#getRouteSegments(List)} 构建。
 * </p>
 */
public class RouteSegment implements Serializable {
    private static final long serialVersionUID = 1L;

    /** 该段起点站名 */
    public String startStation;

    /** 线路ID */
    public String lineId;

    /** 线路显示名称 */
    public String lineName;

    /** 行驶方向描述（如 "番禺广场" 或 "内环"） */
    public String direction;

    /** 该段终点站名 */
    public String endStation;

    /** 该段内经过的站点数（区间数） */
    public int stationCount;

    /** 方向键（lineId|start|end） */
    public String dirKey;

    /** 该段起点是否需要出站换乘（仅对非首段有效） */
    public boolean isOutStationTransfer;

    /**
     * 异名换乘（虚拟换乘）的站外步行分钟数。
     * <p>大于 0 表示这一段是「从上一段终点站走出站、步行到本段起点站」，
     * 两座站不是同一个站；0 表示同站换乘。</p>
     */
    public int virtualWalkMinutes;

    /**
     * 本段下车后还要站外步行到的车站名（终点正好落在虚拟换乘另一头时使用）。
     * <p>非空表示「在这里下车，走出站步行到 {@code walkOutTo} 就是目的地」，
     * 这段步行不坐车，所以不再生成乘车段。</p>
     */
    public String walkOutTo;

    /** 下车后站外步行的分钟数，配合 {@link #walkOutTo} 使用。 */
    public int walkOutMinutes;

    /** 本段是否为「站外步行」段（虚拟换乘的步行那一截，不坐车） */
    public boolean isWalk;

    /** 步行段的分钟数（{@link #isWalk} 为 true 时有效） */
    public int walkMinutes;

    /** 创建一段已完成方向和站点聚合的路线展示模型。 */
    public RouteSegment(String startStation, String lineId, String lineName,
                        String direction, String endStation, int stationCount,
                        boolean isOutStationTransfer, String dirKey) {
        this.startStation = startStation;
        this.lineId = lineId;
        this.lineName = lineName;
        this.direction = direction;
        this.endStation = endStation;
        this.stationCount = stationCount;
        this.isOutStationTransfer = isOutStationTransfer;
        this.dirKey = dirKey;
    }
}
