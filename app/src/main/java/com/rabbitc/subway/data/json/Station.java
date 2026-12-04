package com.rabbitc.subway.data.json;

import com.google.gson.annotations.SerializedName;

import java.util.List;
import java.util.Map;

/**
 * 地铁站点数据模型（v3：MetroLang JSON 数组条目），表示一个地铁车站的完整信息。
 *
 * <p>站点自带 {@link #name} 身份字段，同名车站允许跨城市共存；
 * 无障碍设施（{@link #accessibility}）直接内联在站点条目上，
 * 不再依赖旧版根级 facilities 字典。</p>
 */
public class Station {

    /** 站点名称（身份字段，数组不按站名建索引） */
    public String name;

    /** 站点经度（WGS-84 坐标系） */
    public double lon;

    /** 站点纬度（WGS-84 坐标系） */
    public double lat;

    /** 站点所属城市名称 */
    public String city;

    /** 多语言别名列表（MetroLang OTHER_NAME / OTHER_NAMES） */
    public List<String> otherNames;

    /** 该站点途经的线路方向摘要列表 */
    public List<StationLine> lines;

    /** 内联的无障碍设施信息；站点没有任何设施时该字段不存在 */
    public StationFacilities accessibility;

    /**
     * 各线路在本站的**实际站台坐标**（JSON: "platform_coords"）。
     * 形如 {@code {"B13": [lon, lat]}}；多线共站时每条线走自己的位置，
     * 缺省则回落到站点主坐标。
     *
     * <p>不放 `lines[]` 里是有意的：MetroGraph 一旦看到 lines 条目就不再走
     * 「按方向站点表补全」的兜底，而一条 StationLine 只能带一组 start/end，
     * 会丢掉反向方向。</p>
     */
    @SerializedName("platform_coords")
    public Map<String, double[]> platformCoords;

    /** 站点相关链接（如百科词条），由 MetroV2 把 JSON 数组归一化成字符串 */
    public String link;

    /** 链接数组原值，供站点详情页优先展示 */
    @SerializedName("resource_links")
    public List<String> resourceLinks;

    public Map<String, Object> transfers;
}
