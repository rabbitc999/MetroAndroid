# -*- coding: utf-8 -*-
"""深圳 15 号线（首条环线）+ 22 号线一期注入（整线未来，仿北京 B22 模板）。

官方口径（百科 / 深圳政府在线 / 南方+ 2026-10 站名示意）：
  15号线：草绿色 Pantone 376C ≈ #94C83D，32.21km / 24 站环线（起止听海），
          4/6 节 A 型、80km/h、预计 2028-06 开通，SZMC 运营。环线 B2 模式
          （松江 T2 同款：全环站表双方向，末站 next=闭合缺口，is_loop:true）。
  22号线：柠檬黄 Pantone 107C ≈ #FCD425，一期 34.2km / 21 站（上沙→黎光），
          6/8 节 A 型（初期 6A）、100km/h、2028，SZMC 运营。

坐标：高德「(在建)15号线 / (在建)22号线」官方 POI 为主；4 站无在建 POI 用
锚点/插值（红荔西=香蜜西—香梅北插值、北环中学=北环大道莲花北村锚、
横岭=横岭村、鹭湖北=鹭湖—松元厦插值）。
"""
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
MAP = os.path.join(ROOT, "app", "src", "main", "assets", "map", "深圳地铁.json")
FACTOR = 1.02

SZ15 = ["前保", "通港路", "铁路公园", "月亮湾公园", "四海", "东滨路", "名海",
        "深大南", "深大北", "麻雀岭", "朗山路", "西丽高铁站", "打石山", "同乐关",
        "洪浪北", "宝安公园", "流塘", "西乡公园", "坪洲", "海城", "金港",
        "铲湾中", "铲湾南", "听海"]
SZ22 = ["上沙", "香蜜西", "红荔西", "香梅北", "北环中学", "凯丰", "民乐", "横岭",
        "民治", "民治北", "油松", "松和", "岗头北", "风门坳", "观湖", "鹭湖",
        "鹭湖北", "松元厦", "桂花", "库坑", "黎光"]

COORDS = {
    # 15号线（高德在建 POI）
    "前保": (113.876137, 22.508442),
    "通港路": (113.883760, 22.496961),
    "铁路公园": (113.889969, 22.502908),
    "月亮湾公园": (113.899343, 22.500306),
    "四海": (113.921742, 22.500336),
    "东滨路": (113.932170, 22.506027),
    "名海": (113.932484, 22.514884),
    "深大南": (113.935675, 22.526016),
    "深大北": (113.935662, 22.539632),
    "麻雀岭": (113.936050, 22.546248),
    "朗山路": (113.939151, 22.556803),
    "西丽高铁站": (113.943532, 22.565158),
    "打石山": (113.938976, 22.572347),
    "同乐关": (113.925026, 22.570790),
    "洪浪北": (113.910585, 22.574543),
    "宝安公园": (113.903681, 22.581591),
    "流塘": (113.889292, 22.583729),
    "西乡公园": (113.882626, 22.578524),
    "海城": (113.864575, 22.561376),
    "金港": (113.861817, 22.553403),
    "铲湾中": (113.864971, 22.536610),
    "铲湾南": (113.867669, 22.528366),
    "听海": (113.874467, 22.513613),
    # 22号线（高德在建 POI + 4 站锚点/插值）
    "香蜜西": (114.033174, 22.535217),      # 在建 POI
    "红荔西": (114.033000, 22.544500),      # 香蜜西—香梅北插值（香蜜湖路走廊）
    "北环中学": (114.052500, 22.561300),    # 北环大道莲花北村·北环中学锚
    "横岭": (114.046468, 22.610369),        # 横岭村（民治大道）
    "油松": (114.038572, 22.640214),        # 在建 POI（22/25 共用点位）
    "松和": (114.045686, 22.653398),        # 在建 POI（27号线同名站点位）
    "凯丰": (114.063621, 22.568998),
    "民治北": (114.037208, 22.631399),
    "岗头北": (114.060400, 22.665234),
    "风门坳": (114.066558, 22.671523),
    "观湖": (114.070953, 22.689538),
    "鹭湖": (114.072142, 22.699307),
    "鹭湖北": (114.068500, 22.710300),      # 鹭湖—松元厦插值
    "桂花": (114.050137, 22.731223),
    "库坑": (114.033544, 22.737340),
    "黎光": (114.038447, 22.757226),
}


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
    if "SZ15" in data["lines"] or "SZ22" in data["lines"]:
        sys.exit("SZ15 / SZ22 已存在，勿重复注入")

    existing = {"坪洲", "洪浪北", "上沙", "香梅北", "民乐", "民治", "松元厦",
                "铁路公园", "四海", "深大南", "西丽高铁站", "流塘"}
    for n in set(SZ15 + SZ22) - existing:
        if n in by:
            sys.exit("未预期的新站重名: %s" % n)
    for n in existing:
        if n not in by:
            sys.exit("既有换乘站缺失: %s" % n)
    coords = {}
    for n in set(SZ15 + SZ22):
        if n in by:                      # 既有换乘站沿用既有坐标（口径一致）
            coords[n] = (by[n]["lon"], by[n]["lat"])
        else:
            coords[n] = COORDS[n]

    def dists(names):
        out = {}
        for a, b in zip(names, names[1:]):
            d = round(hav_km(coords[a], coords[b]) * FACTOR, 6)
            out[(a, b)] = d
            out[(b, a)] = d
        return out

    d15 = dists(SZ15)
    gap = round(hav_km(coords["听海"], coords["前保"]) * FACTOR, 6)  # 环线闭合缺口
    total15 = sum(d15[(a, b)] for a, b in zip(SZ15, SZ15[1:])) + gap
    d22 = dists(SZ22)
    total22 = sum(d22[(a, b)] for a, b in zip(SZ22, SZ22[1:]))
    print("15号线 %.2f km（官方 32.21）/ 22号线 %.2f km（官方 34.2）"
          % (total15, total22))
    if abs(total15 - 32.21) > 3.0:
        sys.exit("15号线里程偏差过大: %.2f" % total15)
    if abs(total22 - 34.2) > 4.0:
        sys.exit("22号线里程偏差过大: %.2f" % total22)

    def mk_st(names, dist, closing=None):
        st = []
        for i, n in enumerate(names):
            if i < len(names) - 1:
                nxt = dist[(names[i], names[i + 1])]
            else:
                nxt = closing  # 环线末站 = 闭合缺口
            st.append({"name": n, "next": nxt, "dwell_time": None, "city": "深圳"})
        return st

    # 15 号线环线（B2 模式：全环站表双方向，末站 next=闭合缺口）
    dir0 = {"id": "SZ15_0", "start": "前保", "end": "听海", "is_loop": True,
            "is_fast": False, "direction_type": "", "station": mk_st(SZ15, d15, gap),
            "routings": [], "express_stops": [], "is_future": True,
            "is_future_removed": False, "connect_station": None,
            "via_directions": []}
    rev15 = list(reversed(SZ15))
    dir1 = {"id": "SZ15_1", "start": "听海", "end": "前保", "is_loop": True,
            "is_fast": False, "direction_type": "",
            "station": mk_st(rev15, d15, gap),
            "routings": [], "express_stops": [], "is_future": True,
            "is_future_removed": False, "connect_station": None,
            "via_directions": []}
    dir22_0 = {"id": "SZ22_0", "start": "上沙", "end": "黎光", "is_loop": False,
               "is_fast": False, "direction_type": "",
               "station": mk_st(SZ22, d22),
               "routings": [], "express_stops": [], "is_future": True,
               "is_future_removed": False, "connect_station": None,
               "via_directions": []}
    dir22_1 = {"id": "SZ22_1", "start": "黎光", "end": "上沙", "is_loop": False,
               "is_fast": False, "direction_type": "",
               "station": mk_st(list(reversed(SZ22)), d22),
               "routings": [], "express_stops": [], "is_future": True,
               "is_future_removed": False, "connect_station": None,
               "via_directions": []}

    def mk_line(name, color, year, maxspeed, formation, dirs, link):
        return {"name": name, "english_name": None, "city": "", "color": color,
                "open_year": year, "maxspeed": maxspeed, "formation": formation,
                "power_kw": None, "brake": None, "special": False,
                "disabled": False, "pending": [], "image": None,
                "link": [link], "resource_links": [], "direction": dirs}

    data["lines"]["SZ15"] = mk_line(
        "15号线", "#94C83D", 2028, 80, ["4A/6A"], [dir0, dir1],
        "https://baike.baidu.com/item/%E6%B7%B1%E5%9C%B3%E5%9C%B0%E9%93%8115%E5%8F%B7%E7%BA%BF/10338997")
    data["lines"]["SZ22"] = mk_line(
        "22号线", "#FCD425", 2028, 100, ["6A/8A"], [dir22_0, dir22_1],
        "https://baike.baidu.com/item/%E6%B7%B1%E5%9C%B3%E5%9C%B0%E9%93%8122%E5%8F%B7%E7%BA%BF")

    for n, (lon, lat) in COORDS.items():
        if n in existing:
            continue
        stations.append({"name": n, "lon": lon, "lat": lat, "city": "深圳",
                         "otherNames": [], "lines": []})

    data["history"]["canon"]["SZ15"] = "SZ15_0"
    data["history"]["canon"]["SZ22"] = "SZ22_0"
    for op in data["operator_companies"]:
        if op.get("Id") == "SZMC":
            for k in ("SZ15", "SZ22"):
                if k not in op["Lines"]:
                    op["Lines"].append(k)

    data["update_date"] = "2026-12-02"
    out = json.dumps(data, ensure_ascii=False, indent=2)
    with open(MAP, "w", encoding="utf-8", newline="\n") as f:
        f.write(out)
    print("写盘完成: %d 站, %d 线" % (len(stations), len(data["lines"])))


if __name__ == "__main__":
    main()
