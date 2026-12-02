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

    /**
     * 区段起点比例（JSON: "r0"，0~1，可选）。
     * <p>沿方向站序的该站对采样轨道，从比例 r0 处开始叠加（如朱辛庄站出站才入地，
     * 只标站前一段高架）。缺省 0 = 整段起。</p>
     */
    public Double r0;

    /**
     * 区段终点比例（JSON: "r1"，0~1，可选）。
     * <p>沿方向站序的该站对采样轨道，到比例 r1 处结束叠加。缺省 1 = 整段到头。</p>
     */
    public Double r1;
}
