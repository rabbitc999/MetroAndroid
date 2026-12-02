# -*- coding: utf-8 -*-
"""
向四城地铁 JSON 的 direction 注入 segment_types（高架/地面段叠加声明）。

数据来源：2026-12 web 调研（上海市交通委 2022-08 官方盘点、广州地铁台风
停运露天站名单、深圳地铁官网工程概况、北京交通发展研究院年报 + 各线百科）。

条目格式：direction.segment_types = [{from, to, type}]
- from/to 为站名，type ∈ elevated（高架）/ ground（地面）；underground 为默认
  画法，不需要声明。
- RANGES 里写「起讫站名」区间（含两端），注入时按各方向实际站序展开成相邻
  站对；区间与方向顺序无关（自动 min/max）。
- 幂等：direction 已有 segment_types 时跳过。
"""
import json
import os

MAP_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                       "app/src/main/assets/map")

# city -> {lineId: [(from, to, type), ...]}  区间含两端站
RANGES = {
    "上海地铁.json": {
        "S1": [("富锦路", "汶水路", "elevated"), ("锦江乐园", "莘庄", "ground")],
        "S2": [("远东大道", "海天三路", "elevated"), ("海天三路", "浦东1号2号航站楼", "ground")],
        "S3": [("友谊路", "龙漕路", "elevated"), ("石龙路", "上海南站", "ground"),
               ("铁力路", "江杨北路", "ground")],
        "S4": [("宝山路", "虹桥路", "elevated")],   # 共线段与 3 号线同轨同标记
        "S5": [("春申路", "莘庄", "ground"), ("奉浦大道", "春申路", "elevated"),
               ("东川路", "闵行开发区", "elevated")],
        "S6": [("五莲路", "港城路", "elevated")],
        "S7": [("罗南新村", "美兰湖", "elevated")],
        "S8": [("浦江镇", "沈杜公路", "elevated")],
        "S9": [("松江大学城", "泗泾", "elevated")],
        "S10": [("双江路", "基隆路", "elevated")],
        "S11": [("南翔", "嘉定北", "elevated"), ("花桥", "上海汽车城", "elevated"),
                ("罗山路", "康新公路", "elevated"), ("上海赛车场", "昌吉东路", "ground"),
                ("昌吉东路", "上海汽车城", "ground")],
        "S16": [("龙阳路", "野生动物园", "elevated"), ("惠南东", "书院", "elevated")],
        "S17": [("徐盈路", "赵巷", "elevated"), ("朱家角", "西岑", "elevated")],
        "CF": [("龙阳路", "浦东1号2号航站楼", "elevated")],
        "PJX": [("汇臻路", "沈杜公路", "elevated")],
        "SJT1": [("仓华路", "新桥火车站", "ground")],
        "SJT2": [("松江大学城", "龙马路", "ground")],
    },
    "北京地铁.json": {
        "B1": [("四惠", "四惠东", "ground"), ("四惠东", "高碑店", "elevated"),
               ("高碑店", "传媒大学", "ground"), ("传媒大学", "双桥", "elevated"),
               ("双桥", "临河里", "elevated"), ("临河里", "土桥", "ground")],
        "B4": [("安河桥北", "北宫门", "ground"), ("新宫", "西红门", "elevated"),
               ("西红门", "高米店北", "elevated")],
        "B5": [("大屯路东", "立水桥南", "elevated"), ("立水桥南", "立水桥", "ground"),
               ("立水桥", "天通苑北", "elevated")],
        "B8": [("朱辛庄", "育知路", "elevated", None, 0.35),
               ("五福堂", "德茂", "elevated"), ("德茂", "瀛海", "elevated")],
        "B13": [("西直门", "柳芳", "ground")],
        "B14": [("张郭庄", "郭庄子", "elevated")],
        "B15": [("后沙峪", "孙河", "elevated")],
        "YZ": [("旧宫", "经海路", "elevated")],
        "FS": [("稻田", "阎村东", "elevated")],
        "CP": [("昌平西山口", "朱辛庄", "elevated")],
        "YF": [("阎村东", "燕山", "elevated")],
        "S1": [("苹果园", "石厂", "elevated")],
        "SD": [("2号航站楼", "3号航站楼", "elevated", 0.75, None),
               ("望京南", "三元桥", "elevated", None, 0.95),
               ("3号航站楼", "望京南", "elevated")],
        "DXJ": [("大兴新城", "大兴机场", "elevated")],
        "XJ": [("巴沟", "香山", "ground")],
        "YT1": [("老观里", "定海园", "ground")],
    },
    "广州地铁.json": {
        "G1": [("坑口", "西塱", "ground")],
        "G4": [("官桥", "金洲", "elevated")],
        "G5": [("坦尾", "滘口", "elevated")],
        "G6": [("浔峰岗", "沙贝", "elevated")],
        "G21": [("长平", "金坑", "elevated"), ("朱村", "山田", "elevated")],
        "F2": [("仙涌", "林岳西", "elevated")],
        "F3": [("广教", "伦教", "elevated"), ("佛山大学", "南海大学城", "elevated")],
        "THZ1": [("广州塔", "万胜围", "ground")],
        "THP1": [("地铁香雪", "新丰路", "ground")],
        "THP2": [("地铁香雪", "开源大道东", "ground")],
    },
    "深圳地铁.json": {
        "SZ1": [("固戍", "机场东", "elevated")],
        "SZ3": [("草埔", "六约", "elevated"), ("横岗", "梨园", "elevated")],
        "SZ4": [("上梅林", "白石龙", "ground"), ("白石龙", "清湖北", "elevated")],
        "SZ5": [("塘朗", "长岭陂", "elevated")],
        "SZ6": [("深圳北", "阳台山东", "elevated"), ("官田", "上屋", "elevated"),
                ("长圳", "红花山", "elevated"), ("公明广场", "松岗公园", "elevated")],
        "SZ11": [("碧海湾", "机场", "elevated"), ("福永", "沙井", "elevated")],
    },
}


def expand_range(names, a, b, seg_type, r0=None, r1=None):
    """把站名区间展开成相邻站对；返回 [{from,to,type,r0?,r1?}] 列表。
    r0/r1 只在单站对区间时有意义（多站对无法拆比例）。"""
    if a not in names or b not in names:
        return []
    ia, ib = names.index(a), names.index(b)
    lo, hi = min(ia, ib), max(ia, ib)
    out = []
    for i in range(lo, hi):
        e = {"from": names[i], "to": names[i + 1], "type": seg_type}
        if r0 is not None:
            e["r0"] = r0
        if r1 is not None:
            e["r1"] = r1
        out.append(e)
    return out


def inject(city_file, line_ranges):
    path = os.path.join(MAP_DIR, city_file)
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    total = 0
    skipped_lines = []
    for line_id, ranges in line_ranges.items():
        line = data["lines"].get(line_id)
        if line is None:
            skipped_lines.append(line_id)
            continue
        for direction in line["direction"]:
            if direction.get("segment_types"):
                continue  # 幂等：已有声明不覆盖
            names = [s["name"] for s in direction["station"]]
            entries = []
            for t in ranges:
                a, b, seg_type = t[0], t[1], t[2]
                r0 = t[3] if len(t) > 3 else None
                r1 = t[4] if len(t) > 4 else None
                entries.extend(expand_range(names, a, b, seg_type, r0, r1))
            if entries:
                direction["segment_types"] = entries
                total += len(entries)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
        f.write("\n")
    print(f"{city_file}: 注入 {total} 条 segment_types"
          + (f"；未找到线路: {skipped_lines}" if skipped_lines else ""))


def main():
    for city_file, line_ranges in RANGES.items():
        inject(city_file, line_ranges)


if __name__ == "__main__":
    main()
