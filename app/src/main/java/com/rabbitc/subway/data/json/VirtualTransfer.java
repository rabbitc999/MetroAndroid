package com.rabbitc.subway.data.json;

import com.google.gson.annotations.SerializedName;

import java.util.List;

/**
 * 虚拟换乘模型，定义两个物理上不相连的站点之间的虚拟换乘关系。
 * 用于计算需出站再入站的换乘路径及时间。
 * <p>
 * JSON 侧统一用下划线命名（{@code station_a} / {@code time_minutes} …），
 * 同时通过 {@code alternate} 兼容早期驼峰写法。
 * </p>
 */
public class VirtualTransfer {

    /** 换乘起始站名 */
    @SerializedName(value = "station_a", alternate = {"stationA"})
    public String stationA;

    /** 换乘目的站名 */
    @SerializedName(value = "station_b", alternate = {"stationB"})
    public String stationB;

    /** 虚拟换乘所需时间（分钟），即两站之间的出站步行时间 */
    @SerializedName(value = "time_minutes", alternate = {"timeMinutes"})
    public int timeMinutes;

    /** 是否需要重新安检 */
    @SerializedName(value = "security_check", alternate = {"securityCheck"})
    public boolean securityCheck;

    /** 换乘途经的方向键列表，用于指定特定方向的换乘路径 */
    @SerializedName(value = "via_directions", alternate = {"viaDirections"})
    public List<String> viaDirections;

    /**
     * 未来撤销：现在模式可用，未来模式下这条虚拟换乘不再存在
     * （例如深理工↔梅塘的步行接驳，未来由 6 支线北延取代）。
     */
    @SerializedName(value = "future_removed", alternate = {"futureRemoved"})
    public Boolean futureRemoved;
}
