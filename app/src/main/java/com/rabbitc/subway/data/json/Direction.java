package com.rabbitc.subway.data.json;

import com.google.gson.annotations.SerializedName;

import java.util.List;

/**
 * 线路运行方向模型，定义一条地铁线路某一运行方向的详细信息。
 * 包含方向类型（快车/环线）、起止站点、途经站点列表以及衔接站点信息。
 */
public class Direction {

    /** MetroLang 方向 ID，用于共线关系。 */
    public String id;

    /** 该方向是否为快车/大站车（JSON: "is_fast"） */
    @SerializedName("is_fast")
    public boolean isFast;

    /** 该方向的起始站点名称 */
    public String start;

    /** 该方向的终点站点名称 */
    public String end;

    /** 该方向是否为环线（JSON: "is_loop"） */
    @SerializedName("is_loop")
    public boolean isLoop;

    /** 环线方向类型，取值如 "inner"（内环）或 "outer"（外环）（JSON: "direction_type"） */
    @SerializedName("direction_type")
    public String directionType;

    /** 该方向上按顺序排列的车站列表 */
    public List<DirectionStation> station;

    /** 该方向包含的全程/区间交路。 */
    public List<Routing> routings;

    /** 是否为远期规划方向（JSON: "is_future"） */
    @SerializedName("is_future")
    public boolean isFuture;

    /**
     * 该方向未来会被撤销/拆除，当前仍在运营（JSON: "is_future_removed"）。
     *
     * <p>与 {@link #isFuture} 对称：is_future 表示未来才开通，
     * is_future_removed 表示现在有、未来没有。例如广州 3 号线支线（天河客运站）。
     * 未来模式开启时该方向不参与建图。
     */
    @SerializedName("is_future_removed")
    public boolean isFutureRemoved;

    /** 该方向衔接的另一线路站点（用于汇入其他线路等场景）（JSON: "connect_station"） */
    @SerializedName("connect_station")
    public String connectStation;

    /** 该方向经过的其他方向键列表，用于复杂线路的路径描述（JSON: "via_directions"） */
    @SerializedName("via_directions")
    public List<String> viaDirections;

    /** 路段敷设类型叠加：高架/地面段声明（JSON: "segment_types"） */
    @SerializedName("segment_types")
    public List<SegmentType> segmentTypes;
}
