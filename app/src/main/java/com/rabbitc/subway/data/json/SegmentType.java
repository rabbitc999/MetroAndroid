package com.rabbitc.subway.data.json;

import com.google.gson.annotations.SerializedName;

/**
 * 路段敷设类型叠加（JSON: "segment_types"）。
 *
 * <p>声明某方向上「某站对区间」的敷设方式，用于地图与线路概览图
 * 把高架/地面段画成空心胶囊样式。type 取值：elevated（高架）/ ground（地面）/
 * underground（地下，即默认画法，无需叠加）。</p>
 */
public class SegmentType {

    /** 区段起点站名（JSON: "from"） */
    public String from;

    /** 区段终点站名（JSON: "to"） */
    public String to;

    /** 敷设类型：elevated / ground / underground（JSON: "type"） */
    @SerializedName("type")
    public String type;
}
