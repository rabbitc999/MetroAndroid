package com.rabbitc.subway.data.json;

/**
 * 单条无障碍设施记录（JSON 数组元素）。
 *
 * <p>一个站的一类设施往往不止一处：换乘站四条线各有一个卫生间，
 * 位置能细到「2号线站台 开往车公庄方向车尾」；无障碍卫生间还可能和
 * 普通卫生间不在同一层。所以设施一律用列表表达，不用单个对象。</p>
 *
 * <p>字段按类别裁剪使用：</p>
 * <ul>
 *   <li>toilets / nursing：{@link #kind}、{@link #line}、{@link #where}、{@link #area}</li>
 *   <li>elevators：{@link #scope}、{@link #from}、{@link #to}、{@link #selfService}</li>
 *   <li>extras：{@link #name} + {@link #where}</li>
 * </ul>
 */
public class StationFacilityItem {

    /** 设施细分：normal / accessible / third（仅卫生间有） */
    public String kind;

    /** 设施名（extras 用，如「升降平台」「爬楼车」） */
    public String name;

    /** 所属线路，如「2号线」；换乘站按线路分别记录，可能为空 */
    public String line;

    /** 具体位置原文，直接照抄运营方官网，不做改写 */
    public String where;

    /**
     * 所在区域：paid（付费区内）/ unpaid（付费区外）/ outside（车站外）/ mixed（内外都有）。
     * 官网没写清楚时为 null——宁可不说，也别让乘客按错方向出站再进站。
     */
    public String area;

    /** 电梯类型：entrance（出入口）/ concourse（站厅）/ platform（站台）/ street（地面） */
    public String scope;

    /** 电梯起点（同上取值） */
    public String from;

    /** 电梯终点（同上取值） */
    public String to;

    /** 电梯是否自助启动 */
    public Boolean selfService;

    /** 备注，如「临时停用（2026-10-19 起）」 */
    public String note;
}
