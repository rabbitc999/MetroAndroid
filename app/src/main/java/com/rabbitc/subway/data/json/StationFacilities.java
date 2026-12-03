package com.rabbitc.subway.data.json;

import java.util.List;

/**
 * 站点无障碍与便民设施（JSON: {@code stations[].accessibility}）。
 *
 * <p>数据由 {@code tools/fetch_accessibility.py} 从运营方官网逐站抓取，
 * 一条记录对应官网的一句位置描述。目前收录：</p>
 * <ul>
 *   <li>北京（bjsubway.com）：卫生间 / 无障碍卫生间 / 母婴室 / 直梯 /
 *       坡道 / 盲道 / 升降平台 / 爬楼车 / 招援设备</li>
 *   <li>上海（m.shmetro.com）：逐线卫生间（分费区内/外）、无障碍卫生间、
 *       无障碍电梯（含自助/非自助）</li>
 *   <li>深圳（szmc.net）：无障碍卫生间 / 第三卫生间 / 盲道 / 无障碍电梯位置</li>
 * </ul>
 *
 * <p>广州、合肥官网没有逐站设施数据，站点上不会有这个字段，
 * 界面显示「暂无收录」而不是编一句「卫生间」。</p>
 */
public class StationFacilities {

    /** 数据来源说明（如「北京地铁官网」） */
    public String source;

    /** 抓取日期 yyyy-MM-dd */
    public String updated;

    /** 卫生间：kind = normal / accessible / third */
    public List<StationFacilityItem> toilets;

    /** 母婴室 */
    public List<StationFacilityItem> nursing;

    /** 垂直电梯（含无障碍电梯） */
    public List<StationFacilityItem> elevators;

    /** 坡道 */
    public List<StationFacilityItem> ramps;

    /** 招援 / 求助按钮 */
    public List<StationFacilityItem> helpPoints;

    /** 其他设施：升降平台、爬楼车等 */
    public List<StationFacilityItem> extras;

    /** 盲道：available / partial / none */
    public String tactilePaving;

    /** 是否完全没有可用条目（避免 UI 拿到空对象当有数据渲染） */
    public boolean isEmpty() {
        return (toilets == null || toilets.isEmpty())
                && (nursing == null || nursing.isEmpty())
                && (elevators == null || elevators.isEmpty())
                && (ramps == null || ramps.isEmpty())
                && (helpPoints == null || helpPoints.isEmpty())
                && (extras == null || extras.isEmpty())
                && (tactilePaving == null || tactilePaving.isEmpty());
    }
}
