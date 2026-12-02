# -*- coding: utf-8 -*-
"""上海未来线注入：22崇明线 / 21一期+东延伸 / 19一期 / 23一期 / 20一期及东延伸 /
15南延 / 市域机场线后通段。参照 inject_sz_15_22.py 模板。

站表来源（2026-12 调研）：
  22崇明线  官方 8 站：金吉路—申江路—高宝路—凌空北路—长兴岛—陈家镇—东滩—裕安
            42.23km / 120km/h / 6A / 深紫色 / 2026 底-2027
  21一期+东延伸 官方 23 站（2026-11 公布暂名）：东靖路—浦东机场T3航站楼
            42km / 100km/h / 6A / 金黄 #E9C765 / 2027
  19一期    34 站：虹建路—上海宝山站，46.16km / 80km/h / 6A / 淡橙 / 分段 2027-2031
  23一期    初设批复 22 站（暂名）：上海体育场—闵行开发区，28.6km / 80km/h / 6A /
            灰绿 / 2028
  20一期及东延伸 21 站（正式站名）：交通路—北新园路，28.4km / 80km/h / 6A / 绿 /
            西段 2030 / 东段 2030 / 中段 2032
  15南延    望园路—紫竹高新区 4 新站（西闸公路预留不注入），10.26km / 2027 底
  SYJ后通段 浦东1号2号航站楼—浦东机场T3航站楼—上海东站，2027 年中

坐标：高德地铁站 POI（geocode_metro）为主，MANUAL 手工锚点兜底。
用法：
  python inject_sh_future.py --fetch   # 采集坐标，输出 miss 清单
  python inject_sh_future.py --write   # 注入 JSON（要求无 miss）
"""
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, ROOT and os.path.join(ROOT, "tools"))
from geo_amap import geocode_metro  # noqa: E402

MAP = os.path.join(ROOT, "app", "src", "main", "assets", "map", "上海地铁.json")
OUT = os.path.join(ROOT, "tools", "out", "sh_future_coords.json")
FACTOR = 1.06   # 市区线路网系数（曲线系数）

S22 = ["金吉路", "申江路", "高宝路", "凌空北路", "长兴岛", "陈家镇", "东滩", "裕安"]
S21 = ["东靖路", "杨高北路", "佳林路", "金桥", "云桥路", "浦东足球场", "龙东大道",
       "广兰路", "古桐南路", "张衡路", "学林路", "博宇路", "康南路", "康桥东",
       "申江南路", "迪士尼", "唐黄路", "川沙路", "施新路", "闻居路", "金闻路",
       "上海东站", "浦东机场T3航站楼"]
S19 = ["虹建路", "联曹路", "景洪路", "华泾路", "三林南", "凌兆新村", "东方体育中心",
       "德州路", "后滩", "世博大道", "中华艺术宫南", "华丰路", "南码头路", "塘桥",
       "潍坊路", "商城路", "浦东南路", "提篮桥", "周家嘴路", "海伦路", "甜爱路",
       "上海外国语大学", "凉城路", "广灵四路", "车站北路", "虹湾路", "一二八纪念路",
       "呼玛东路", "江杨南路", "泰和路", "兰岗路", "铁山路", "铁通路", "上海宝山站"]
S23 = ["上海体育场", "龙漕路", "龙启路", "上海植物园", "龙瑞路", "徐浦大桥",
       "华泾路", "景联路", "龙吴路", "澄江路", "墨江路", "吴泾北", "放鹤路",
       "紫龙路", "江川东路", "紫竹高新区", "沪金高速", "东川路", "金平路",
       "华宁路", "文井路", "闵行开发区"]
S20 = ["交通路", "上海西站", "真华路", "新村路", "平利路", "大宁公园", "上海马戏城",
       "凉城路", "广灵二路", "车站南路", "万安路", "江湾镇", "上海财经大学",
       "三门路", "上海体育大学", "嫩江路", "共青森林公园", "浦东北路", "张杨北路",
       "台南西路", "北新园路"]
S15_EXT = ["紫光路", "环城北路", "东方美谷大道", "望园路"]   # 接紫竹高新区
SYJ_EXT = ["浦东机场T3航站楼", "上海东站"]                    # 接浦东1号2号航站楼

# 手工锚点（AMap 无 POI 或命中错误 POI 时兜底；WGS-84，与 JSON 站表同口径）
MANUAL = {
    # 浦东机场 T3（四期在建，位于 T2 南侧/卫星厅西侧，位置为估计值）
    "浦东机场T3航站楼": (121.7894, 31.1439),
    # 23号线吴泾段：AMap 在建 POI 不可靠，按初设站序在 放鹤路(31.0502)~
    # 景联路(31.1033) 之间沿龙吴路线性内插
    "吴泾北": (121.4512, 31.0608),
    "龙吴路": (121.4505, 31.0922),
    # 沪金高速站（东川路/S4 交叉口东南）：AMap 命中奉贤段高速 POI，
    # 取 东川路~紫竹高新区 中点
    "沪金高速": (121.4306, 31.0236),
}

LINES = [
    # key, name, color, open_year, maxspeed, formation, stations, official_km, link
    ("S22", "22号线(崇明线)", "#5D3A9B", 2026, 120, ["6A"], S22, 42.23,
     "https://baike.baidu.com/item/%E4%B8%8A%E6%B5%B7%E5%9C%B0%E9%93%8122%E5%8F%B7%E7%BA%BF"),
    ("S21", "21号线", "#E9C765", 2027, 100, ["6A"], S21, 42.0,
     "https://baike.baidu.com/item/%E4%B8%8A%E6%B5%B7%E5%9C%B0%E9%93%8121%E5%8F%B7%E7%BA%BF"),
    ("S19", "19号线", "#FFA46B", 2027, 80, ["6A"], S19, 46.16,
     "https://baike.baidu.com/item/%E4%B8%8A%E6%B5%B7%E5%9C%B0%E9%93%8119%E5%8F%B7%E7%BA%BF"),
    ("S23", "23号线", "#82B49A", 2028, 80, ["6A"], S23, 28.6,
     "https://baike.baidu.com/item/%E5%9C%B0%E9%93%8123%E5%8F%B7%E7%BA%BF"),
    ("S20", "20号线", "#4CA757", 2030, 80, ["6A"], S20, 28.4,
     "https://baike.baidu.com/item/%E4%B8%8A%E6%B5%B7%E5%9C%B0%E9%93%8120%E5%8F%B7%E7%BA%BF"),
]


def hav_km(a, b):
    lon1, lat1 = a
    lon2, lat2 = b
    ml = 111.32 * math.cos(math.radians((lat1 + lat2) / 2))
    return math.sqrt(((lon1 - lon2) * ml) ** 2 + ((lat1 - lat2) * 110.57) ** 2)


def all_new_names(data):
    """需要新增坐标的站 = 全部注入站 - JSON 既有站。"""
    by = {s["name"] for s in data["stations"]}
    names = []
    seen = set()
    for spec in LINES:
        for n in spec[6]:
            if n not in by and n not in seen:
                seen.add(n)
                names.append(n)
    for n in S15_EXT + SYJ_EXT:
        if n not in by and n not in seen:
            seen.add(n)
            names.append(n)
    return names


def wgs2gcj(lon, lat):
    a = 6378245.0
    ee = 0.00669342162296594323
    def tlat(x, y):
        ret = -100.0 + 2.0 * x + 3.0 * y + 0.2 * y * y + 0.1 * x * y + 0.2 * math.sqrt(abs(x))
        ret += (20.0 * math.sin(6.0 * x * math.pi) + 20.0 * math.sin(2.0 * x * math.pi)) * 2.0 / 3.0
        ret += (20.0 * math.sin(y * math.pi) + 40.0 * math.sin(y / 3.0 * math.pi)) * 2.0 / 3.0
        ret += (160.0 * math.sin(y / 12.0 * math.pi) + 320 * math.sin(y * math.pi / 30.0)) * 2.0 / 3.0
        return ret
    def tlon(x, y):
        ret = 300.0 + x + 2.0 * y + 0.1 * x * x + 0.1 * x * y + 0.1 * math.sqrt(abs(x))
        ret += (20.0 * math.sin(6.0 * x * math.pi) + 20.0 * math.sin(2.0 * x * math.pi)) * 2.0 / 3.0
        ret += (20.0 * math.sin(x * math.pi) + 40.0 * math.sin(x / 3.0 * math.pi)) * 2.0 / 3.0
        ret += (150.0 * math.sin(x / 12.0 * math.pi) + 300.0 * math.sin(x / 30.0 * math.pi)) * 2.0 / 3.0
        return ret
    dlat = tlat(lon - 105.0, lat - 35.0)
    dlon = tlon(lon - 105.0, lat - 35.0)
    radlat = lat / 180.0 * math.pi
    magic = 1 - ee * math.sin(radlat) ** 2
    sqrtmagic = math.sqrt(magic)
    dlat = (dlat * 180.0) / ((a * (1 - ee)) / (magic * sqrtmagic) * math.pi)
    dlon = (dlon * 180.0) / (a / sqrtmagic * math.cos(radlat) * math.pi)
    return (lon + dlon, lat + dlat)


def gcj2wgs(lon, lat):
    wlon, wlat = lon, lat
    for _ in range(3):
        glon, glat = wgs2gcj(wlon, wlat)
        wlon += lon - glon
        wlat += lat - glat
    return (wlon, wlat)


def fetch(data):
    """采集坐标并缓存到 OUT；打印 miss 清单。POI 为 GCJ-02，转 WGS-84 落盘。"""
    coords = {}
    if os.path.exists(OUT):
        coords = json.load(open(OUT, encoding="utf-8"))
    misses = []
    for n in all_new_names(data):
        if n in coords:
            continue
        r = geocode_metro("上海", n)
        if not r:
            misses.append(n)
            continue
        wlon, wlat = gcj2wgs(r[0], r[1])
        coords[n] = [round(wlon, 6), round(wlat, 6)]
    # 补手工锚点
    for n, c in MANUAL.items():
        coords[n] = list(c)
    json.dump(coords, open(OUT, "w", encoding="utf-8", newline="\n"),
              ensure_ascii=False, indent=1)
    missing = [n for n in all_new_names(data) if n not in coords]
    if missing:
        print(f"--- {len(missing)} 站无坐标（需补 MANUAL 或搜索）---")
        for spec in LINES:
            seg = [n for n in spec[6] if n in missing]
            if seg:
                print(f"{spec[0]}: {'、'.join(seg)}")
        for n in S15_EXT + SYJ_EXT:
            if n in missing:
                print(f"EXT: {n}")
        return False
    print(f"坐标齐全: {len(coords)} 条 -> {OUT}")
    return True


def build_dir(did, start, end, names, coords, is_loop=False):
    st = []
    for i, n in enumerate(names):
        nxt = None
        if i < len(names) - 1:
            nxt = round(hav_km(coords[n], coords[names[i + 1]]) * FACTOR, 6)
        elif is_loop:
            nxt = round(hav_km(coords[n], coords[names[0]]) * FACTOR, 6)
        st.append({"name": n, "next": nxt, "dwell_time": None, "city": "上海"})
    return {"id": did, "start": start, "end": end, "is_loop": is_loop,
            "is_fast": False, "direction_type": "", "station": st,
            "routings": [], "express_stops": [], "is_future": True,
            "is_future_removed": False, "connect_station": None,
            "via_directions": []}


def append_to_line(data, key, ext_names, coords, tail_from):
    """在既有线两个方向上追加站：一端尾插、另一端前插。

    tail_from = 原始终点站名（如 紫竹高新区）。只改动受影响的相邻 next，
    不重算既有区间距离。
    """
    ln = data["lines"][key]
    by = {s["name"]: s for s in data["stations"]}

    def coord(n):
        if n in coords:
            return tuple(coords[n])
        s = by[n]
        return (s["lon"], s["lat"])

    def dist(a, b):
        return round(hav_km(coord(a), coord(b)) * FACTOR, 6)

    for dr in ln["direction"]:
        names = [s["name"] for s in dr["station"]]
        if names[-1] == tail_from:
            # 尾插：旧终点 next 指向第一个新站
            dr["station"][-1]["next"] = dist(tail_from, ext_names[0])
            for i, n in enumerate(ext_names):
                nxt = dist(n, ext_names[i + 1]) if i < len(ext_names) - 1 else None
                dr["station"].append(
                    {"name": n, "next": nxt, "dwell_time": None, "city": "上海"})
            dr["end"] = ext_names[-1]
        elif names[0] == tail_from:
            # 前插（反向）：新站按逆序插入头部，最后一个新站 next 指向旧起点
            rev = list(reversed(ext_names))
            for i, n in enumerate(rev):
                nxt = dist(n, rev[i + 1]) if i < len(rev) - 1 else dist(n, tail_from)
                dr["station"].insert(
                    i, {"name": n, "next": nxt, "dwell_time": None, "city": "上海"})
            dr["start"] = ext_names[0]
        else:
            raise AssertionError(f"{dr['id']} 不衔接 {tail_from}")


def write(data, coords):
    if os.path.exists(OUT.replace("sh_future_coords", "sh_future_done")):
        sys.exit("已注入过，勿重复")
    stations = data["stations"]
    by = {s["name"]: s for s in stations}

    for key, name, color, year, maxspeed, formation, names, km, link in LINES:
        if key in data["lines"]:
            sys.exit(f"{key} 已存在")
        assert abs(sum(1 for _ in names) - len(names)) == 0
        missing = [n for n in names if n not in coords and n not in by]
        if missing:
            sys.exit(f"{key} 缺坐标: {missing}")
        c = {n: ((by[n]["lon"], by[n]["lat"]) if n in by else tuple(coords[n]))
             for n in names}
        total = sum(hav_km(c[a], c[b]) for a, b in zip(names, names[1:])) * FACTOR
        print(f"{key}: {len(names)} 站 里程 {total:.2f} km（官方 {km}）")
        if abs(total - km) > 6.0:
            sys.exit(f"{key} 里程偏差过大: {total:.2f} vs {km}")
        d0 = build_dir(f"{key}_0", names[0], names[-1], names, c)
        d1 = build_dir(f"{key}_1", names[-1], names[0], list(reversed(names)), c)
        data["lines"][key] = {
            "name": name, "english_name": None, "city": "", "color": color,
            "open_year": year, "maxspeed": maxspeed, "formation": formation,
            "power_kw": None, "brake": None, "special": False,
            "disabled": False, "pending": [], "image": None, "link": [link],
            "resource_links": [], "direction": [d0, d1]}
        data["history"]["canon"][key] = f"{key}_0"

    # 15 南延 + SYJ 后通段（追加到既有线）
    for n in S15_EXT + SYJ_EXT:
        if n not in coords and n not in by:
            sys.exit(f"延伸缺坐标: {n}")
    append_to_line(data, "S15", S15_EXT, coords, "紫竹高新区")
    append_to_line(data, "SYJ", SYJ_EXT, coords, "浦东1号2号航站楼")
    print("S15 南延 +4 站, SYJ 后通段 +2 站")

    for n in set(all_new_names(data)):
        if n in by:
            continue
        lon, lat = coords[n]
        stations.append({"name": n, "lon": lon, "lat": lat, "city": "上海",
                         "otherNames": [], "lines": []})

    data["update_date"] = "2026-12-02"
    json.dump(data, open(MAP, "w", encoding="utf-8", newline="\n"),
              ensure_ascii=False, indent=2)
    open(OUT.replace("sh_future_coords", "sh_future_done"), "w").write("ok")
    print(f"写盘完成: {len(stations)} 站, {len(data['lines'])} 线")


def main():
    data = json.load(open(MAP, encoding="utf-8"))
    if "--fetch" in sys.argv:
        fetch(data)
    elif "--write" in sys.argv:
        coords = json.load(open(OUT, encoding="utf-8"))
        write(data, coords)
    else:
        print(__doc__)


if __name__ == "__main__":
    main()
