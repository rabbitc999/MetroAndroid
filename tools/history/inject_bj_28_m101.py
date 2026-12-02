# -*- coding: utf-8 -*-
"""北京 28 号线（CBD 线）一期 + M101 线一期注入（整线未来线，仿 B22 模板）。

官方口径（百科 + 轨道交通 Wiki 标志色一览）：
  28号线：橄榄绿 Pantone 371C ≈ #536222，8.877km / 9 站（东大桥→广渠东路），
          6 节 LB 型、80km/h、预计 2029 年开通，京城地铁（JCS）运营。
  M101线：≈ #5ED5B8，一期 14 站（商务园→张家湾东），3A、100km/h、2027。

建模 = 整线未开通（北京 22 号线模式）：direction 全部 is_future:true（现在模式
不建图、未来模式放行、列表为空时兜底展示规划方向），无 history ops，canon 挂
方向 id。距离按相邻站直线 ×1.02（B22 校准比例 1.018）。全部新站坐标取高德
「(在建)28号线/(在建)M101线」官方 POI。
"""
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
MAP = os.path.join(ROOT, "app", "src", "main", "assets", "map", "北京地铁.json")
FACTOR = 1.02

# 高德在建站点 POI（tools/out/bj_28_m101_coords.json 复核过）
COORDS = {
    # 28号线新站
    "光华路": (116.469555, 39.913574),
    "景辉街": (116.469547, 39.909845),
    "茂兴西路": (116.482682, 39.902267),
    "广渠路": (116.504037, 39.893106),
    "广渠东路": (116.508774, 39.887362),
    # M101 新站
    "商务园": (116.650174, 39.946660),
    "通顺路": (116.658189, 39.928740),
    "通州会议中心": (116.673576, 39.932126),
    "龙旺庄": (116.684938, 39.930288),
    "通胡大街": (116.690780, 39.915028),
    "玉带河大街": (116.699120, 39.907106),
    "行政办公西区": (116.715578, 39.900419),
    "北京大剧院": (116.719127, 39.885345),
    "体育中心": (116.719642, 39.865152),
    "张家湾西": (116.721445, 39.858216),
    "张家湾": (116.733146, 39.851659),
    "张家湾东": (116.744021, 39.851672),
}
L28 = ["东大桥", "金台夕照", "光华路", "景辉街", "大望路",
       "茂兴西路", "大郊亭", "广渠路", "广渠东路"]
M101 = ["商务园", "通顺路", "通州会议中心", "龙旺庄", "通胡大街", "玉带河大街",
        "北京通州站", "行政办公西区", "北京大剧院", "体育中心",
        "张家湾西", "张家湾", "张家湾东"]


def hav_km(a, b):
    lon1, lat1 = a
    lon2, lat2 = b
    ml = 111.32 * math.cos(math.radians((lat1 + lat2) / 2))
    return math.sqrt(((lon1 - lon2) * ml) ** 2 + ((lat1 - lat2) * 110.57) ** 2)


def main():
    with open(MAP, encoding="utf-8") as f:
        data = json.load(f)

    stations = data["stations"]
    by = {s["name"]: s for s in stations}

    if "B28" in data["lines"] or "M101" in data["lines"]:
        sys.exit("B28 / M101 已存在，勿重复注入")
    if "B28" in data["history"]["canon"] or "M101" in data["history"]["canon"]:
        sys.exit("canon 已有 B28 / M101")
    for n in COORDS:
        if n in by:
            sys.exit("新站与既有站重名: %s" % n)
    for n in set(L28 + M101) - set(COORDS):
        if n not in by:
            sys.exit("既有换乘站缺失: %s" % n)

    coords = {}
    for n in set(L28 + M101):
        if n in COORDS:
            coords[n] = COORDS[n]
        else:
            coords[n] = (by[n]["lon"], by[n]["lat"])

    def dists(names):
        out = {}
        for a, b in zip(names, names[1:]):
            d = round(hav_km(coords[a], coords[b]) * FACTOR, 6)
            out[(a, b)] = d
            out[(b, a)] = d
        return out

    d28 = dists(L28)
    total28 = sum(d28[(a, b)] for a, b in zip(L28, L28[1:]))
    dm = dists(M101)
    totalm = sum(dm[(a, b)] for a, b in zip(M101, M101[1:]))
    print("28号线 %.2f km（官方 8.877）/ M101 %.2f km" % (total28, totalm))
    if abs(total28 - 8.877) > 2.0:
        sys.exit("28号线里程偏差过大: %.2f" % total28)
    if not (10.0 < totalm < 25.0):
        sys.exit("M101 里程超出合理区间: %.2f" % totalm)

    def mk_dir(line_id, dir_idx, names, dist):
        st = []
        for i, n in enumerate(names):
            nxt = dist[(names[i], names[i + 1])] if i < len(names) - 1 else None
            st.append({"name": n, "next": nxt, "dwell_time": None, "city": "北京"})
        return {"id": "%s_%d" % (line_id, dir_idx), "start": names[0],
                "end": names[-1], "is_loop": False, "is_fast": False,
                "direction_type": "", "station": st, "routings": [],
                "express_stops": [], "is_future": True,
                "is_future_removed": False, "connect_station": None,
                "via_directions": []}

    def mk_line(name, color, year, maxspeed, formation, dirs, link):
        return {"name": name, "english_name": None, "city": "", "color": color,
                "open_year": year, "maxspeed": maxspeed, "formation": formation,
                "power_kw": 0, "brake": 0, "special": False, "disabled": False,
                "pending": [], "image": "", "link": [link],
                "resource_links": [], "direction": dirs}

    data["lines"]["B28"] = mk_line(
        "28号线", "#536222", 2029, 80, ["6LB"],
        [mk_dir("B28", 0, L28, d28), mk_dir("B28", 1, list(reversed(L28)), d28)],
        "https://baike.baidu.com/item/%E5%8C%97%E4%BA%AC%E5%9C%B0%E9%93%8128%E5%8F%B7%E7%BA%BF")
    data["lines"]["M101"] = mk_line(
        "M101线", "#5ED5B8", 2027, 100, ["3A"],
        [mk_dir("M101", 0, M101, dm), mk_dir("M101", 1, list(reversed(M101)), dm)],
        "https://baike.baidu.com/item/%E5%8C%97%E4%BA%AC%E5%9C%B0%E9%93%81M101%E7%BA%BF")

    # 新站入 stations（lines 数组留空，与京穗沪惯例一致）
    for n, (lon, lat) in COORDS.items():
        stations.append({"name": n, "lon": lon, "lat": lat, "city": "北京",
                         "otherNames": [], "lines": []})

    # canon（仿 B22：挂从城区端出发的方向）
    data["history"]["canon"]["B28"] = "B28_0"
    data["history"]["canon"]["M101"] = "M101_0"

    # 运营公司
    for op in data["operator_companies"]:
        if op.get("Id") == "JCS" and "B28" not in op["Lines"]:
            op["Lines"].append("B28")
        if op.get("Id") == "BJSUBWAY" and "M101" not in op["Lines"]:
            op["Lines"].append("M101")

    data["update_date"] = "2026-12-02"

    out = json.dumps(data, ensure_ascii=False, indent=2)
    with open(MAP, "w", encoding="utf-8", newline="\n") as f:
        f.write(out)
    print("写盘完成: %d 站, %d 线" % (len(stations), len(data["lines"])))


if __name__ == "__main__":
    main()
