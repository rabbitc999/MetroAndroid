package com.rabbitc.subway.data.parse;

import java.util.List;

/**
 * 计价系统在运行时的规则对象（由 {@code DataParser} 从 JSON 转换而来）。
 */
public class FareSystemRule {

    /** 系统 id */
    public String id;

    /** 展示名 */
    public String name = "";

    /** ladder / perKm / flat */
    public String mode = "ladder";

    /** 起步价（perKm）或单一票价（flat） */
    public Double baseFare;

    /** 每公里单价（perKm） */
    public Double ratePerKm;

    /** 最低票价 */
    public Double minFare;

    /** 保留小数位，0 = 取整；null = 保留原值 */
    public Integer roundTo;

    /** 同系统内连续段是否合并计价 */
    public boolean combine = true;

    /** ladder 模式的阶梯（可为空，为空时回落到根级 price.segments） */
    public List<FareSegment> segments;

    /** ladder 模式的线性延伸（可为空，回落根级） */
    public LinearExtension linearExtension;

    /** 兜底票价 */
    public Double defaultFare;

    /** 数据里人工写的规则说明，城市信息页原样展示 */
    public String note;

    /** true 表示这套系统就是根级 price 那套（metro），直接走 calcBaseFare */
    public boolean inherited;

    /**
     * 按里程算这套系统的票价。
     *
     * @param distance 该系统内累计里程（km）
     * @return 票价（元），未配置时返回 null 让调用方回落
     */
    public Double fareFor(double distance) {
        if (distance <= 0) {
            return 0.0;
        }
        Double raw;
        String m = mode != null ? mode : "ladder";
        if ("flat".equals(m)) {
            raw = baseFare != null ? baseFare : defaultFare;
        } else if ("perKm".equals(m)) {
            double base = baseFare != null ? baseFare : 0.0;
            double rate = ratePerKm != null ? ratePerKm : 0.0;
            raw = base + rate * distance;
        } else {
            // ladder：本系统自带阶梯表就用它，否则交给调用方回落根级 price.segments
            raw = ladderFare(distance);
        }
        if (raw == null) {
            return null;
        }
        if (minFare != null && raw < minFare) {
            raw = minFare;
        }
        if (roundTo != null) {
            double p = Math.pow(10, roundTo);
            raw = Math.round(raw * p) / p;
            if (roundTo == 0) {
                raw = (double) Math.round(raw);
            }
        }
        return raw;
    }

    /**
     * 本系统自带的里程阶梯。没有配置阶梯时返回 null，
     * 由调用方回落到根级 {@code price.segments}（metro 那套）。
     */
    private Double ladderFare(double distance) {
        if (segments == null || segments.isEmpty()) {
            return null;
        }
        double maxFare = 0.0;
        for (FareSegment fs : segments) {
            if (distance >= fs.rangeStart && distance < fs.rangeEnd) {
                return fs.fare;
            }
            if (fs.fare > maxFare) {
                maxFare = fs.fare;
            }
        }
        // 超出阶梯尾端时走线性延伸（北京市郊铁路「每 1 元可乘 20 公里」）
        if (linearExtension != null && distance >= linearExtension.threshold) {
            return linearExtension.baseFare
                    + (distance - linearExtension.threshold) * linearExtension.ratePerKm;
        }
        return maxFare;
    }
}
