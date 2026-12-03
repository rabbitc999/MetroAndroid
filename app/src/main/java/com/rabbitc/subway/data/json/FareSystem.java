package com.rabbitc.subway.data.json;

import com.google.gson.annotations.SerializedName;

import java.util.List;

/**
 * 计价系统（票价体系）模型。
 *
 * <p>一条线网里可能同时存在多套互不相通的票价体系：城市轨道按里程阶梯、
 * 珠三角城际按「起步价 + 每公里单价」、北京市郊铁路又是另一套低价表。
 * 每个系统各自定义计价参数，并用 {@code combine} 决定同系统内的连续乘车
 * 是否合并计费；跨系统<b>一律分开</b>结算（各自收一次起步价），
 * 除非在 price 上显式打开 {@code mergeAcrossSystems}。</p>
 *
 * <p>数据示例：</p>
 * <pre>
 * "systems": [
 *   {"id": "intercity", "name": "城际铁路", "mode": "perKm",
 *    "baseFare": 5, "ratePerKm": 0.55, "minFare": 3, "roundTo": 1},
 *   {"id": "tram", "name": "有轨电车", "mode": "flat", "baseFare": 2, "combine": false}
 * ]
 * </pre>
 */
public class FareSystem {

    /** 系统 id，线路通过 {@code lines[].fare_system} 引用（JSON: "id"） */
    public String id;

    /** 展示名（JSON: "name"） */
    public String name;

    /** 计价方式：ladder（里程阶梯）/ perKm（起步价 + 单价）/ flat（单一票价）（JSON: "mode"） */
    public String mode;

    /** 起步价或单一票价（JSON: "baseFare"） */
    @SerializedName("baseFare")
    public Double baseFare;

    /** 每公里单价（JSON: "ratePerKm"） */
    @SerializedName("ratePerKm")
    public Double ratePerKm;

    /** 最低票价（JSON: "minFare"） */
    @SerializedName("minFare")
    public Double minFare;

    /** 结果保留小数位，0 表示取整（JSON: "roundTo"） */
    @SerializedName("roundTo")
    public Integer roundTo;

    /** 同系统内连续乘车是否合并计价，默认 true（JSON: "combine"） */
    public Boolean combine;

    /** mode=ladder 时的阶梯区间，缺省回落到根级 price.segments */
    public List<FareSegment> segments;

    /** mode=ladder 时的线性延伸，缺省回落到根级 price.linearExtension */
    @SerializedName("linearExtension")
    public LinearExtension linearExtension;

    /** 默认票价（mode 未给出或数据缺失时兜底）（JSON: "defaultFare"） */
    @SerializedName("defaultFare")
    public Double defaultFare;

    /** 人工撰写的规则说明，直接展示给用户（JSON: "note"） */
    public String note;
}
