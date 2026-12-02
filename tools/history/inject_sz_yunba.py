# -*- coding: utf-8 -*-
"""深圳坪山云巴 1 号线注入（special 小运量胶轮，仿 LH 有轨电车建模）。

官方口径（百度百科 / 深圳政府在线 / 广东省交通运输厅）：
  2022-12-28 开通，坪山高铁站—比亚迪北，8.506km 全高架，11 站。
  4 编组云巴（比亚迪 SkyShuttle），80km/h，GoA4 无人驾驶。
  换乘：坪山高铁站↔16号线坪山站/高铁坪山站（邻近独立节点）、
        坪山中心↔14号线（同名共享节点）、龙背↔16号线东纵纪念馆（邻近）。
  燕子岭站与 19 号线燕子岭（在建）同名不同位，共享既有节点（相距约 1km）。

颜色：官方未公布线路色，暂定 #5B8FD9。
用法：
  python inject_sz_yunba.py --fetch
  python inject_sz_yunba.py --write
"""
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools"))
from geo_amap import geocode_metro  # noqa: E402

MAP = os.path.join(ROOT, "app", "src", "main", "assets", "map", "深圳地铁.json")
OUT = os.path.join(ROOT, "tools", "out", "sz_yunba_coords.json")
FACTOR = 1.05

YB1 = ["坪山高铁站", "站前路东", "文化聚落", "坪山中心", "中芯国际",
       "综合保税区", "燕子岭", "未来城", "自然博物馆西", "龙背", "比亚迪北"]
OFFICIAL_KM = 8.506

# 高德无 POI 时的手工锚点（WGS-84）
MANUAL = {}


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


def hav_km(a, b):
    lon1, lat1 = a
    lon2, lat2 = b
    ml = 111.32 * math.cos(math.radians((lat1 + lat2) / 2))
    return math.sqrt(((lon1 - lon2) * ml) ** 2 + ((lat1 - lat2) * 110.57) ** 2)


def fetch():
    coords = {}
    if os.path.exists(OUT):
        coords = json.load(open(OUT, encoding="utf-8"))
    data = json.load(open(MAP, encoding="utf-8"))
    by = {s["name"]: s for s in data["stations"]}
    for n in YB1:
        if n in by or n in coords:
            continue
        r = geocode_metro("深圳", n)
        if not r:
            continue
        wlon, wlat = gcj2wgs(r[0], r[1])
        coords[n] = [round(wlon, 6), round(wlat, 6)]
    for n, c in MANUAL.items():
        coords[n] = list(c)
    json.dump(coords, open(OUT, "w", encoding="utf-8", newline="\n"),
              ensure_ascii=False, indent=1)
    missing = [n for n in YB1 if n not in by and n not in coords]
    if missing:
        print("缺坐标:", "、".join(missing))
        return False
    print(f"坐标齐全: {len(coords)} 条")
    return True


def write():
    data = json.load(open(MAP, encoding="utf-8"))
    if "SZYB1" in data["lines"]:
        sys.exit("SZYB1 已存在")
    coords = json.load(open(OUT, encoding="utf-8"))
    stations = data["stations"]
    by = {s["name"]: s for s in stations}

    missing = [n for n in YB1 if n not in by and n not in coords]
    if missing:
        sys.exit(f"缺坐标: {missing}")
    c = {n: ((by[n]["lon"], by[n]["lat"]) if n in by else tuple(coords[n]))
         for n in YB1}
    total = sum(hav_km(c[a], c[b]) for a, b in zip(YB1, YB1[1:])) * FACTOR
    print(f"SZYB1: {len(YB1)} 站 里程 {total:.2f} km（官方 {OFFICIAL_KM}）")
    if abs(total - OFFICIAL_KM) > 2.0:
        sys.exit(f"里程偏差过大: {total:.2f}")

    def mk_dir(did, names, seg_types):
        st = []
        for i, n in enumerate(names):
            nxt = round(hav_km(c[n], c[names[i + 1]]) * FACTOR, 6) \
                if i < len(names) - 1 else None
            st.append({"name": n, "next": nxt, "dwell_time": None, "city": "深圳"})
        return {"id": did, "start": names[0], "end": names[-1],
                "is_loop": False, "is_fast": False, "direction_type": "",
                "station": st, "routings": [], "express_stops": [],
                "is_future": False, "is_future_removed": False,
                "connect_station": None, "via_directions": [],
                "segment_types": seg_types}

    def seg_types(names):
        return [{"from": a, "to": b, "type": "elevated"}
                for a, b in zip(names, names[1:])]

    rev = list(reversed(YB1))
    data["lines"]["SZYB1"] = {
        "name": "坪山云巴1号线", "english_name": None, "city": "",
        "color": "#5B8FD9", "open_year": 2022, "maxspeed": 80,
        "formation": ["云巴4节"], "power_kw": 0, "brake": 0,
        "special": True, "disabled": False, "pending": [], "image": None,
        "link": ["https://baike.baidu.com/item/%E6%B7%B1%E5%9C%B3%E4%BA%91%E5%B7%B4"],
        "resource_links": [],
        "direction": [mk_dir("SZYB1_0", YB1, seg_types(YB1)),
                      mk_dir("SZYB1_1", rev, seg_types(rev))]}
    data["history"]["canon"]["SZYB1"] = "SZYB1_0"

    # 新运营公司
    if not any(o.get("Id") == "SZYB" for o in data["operator_companies"]):
        data["operator_companies"].append({
            "Id": "SZYB", "Name": "深圳市坪山云巴交通运营有限公司",
            "ShortName": "深圳云巴", "EnName": "Shenzhen Pingshan Yunba",
            "Country": "中国", "City": "深圳", "Founded": 2022,
            "Website": None, "Hotline": None,
            "Description": "负责坪山云巴1号线的运营。",
            "LogoBase64": None, "Lines": ["SZYB1"]})

    for n in YB1:
        if n in by:
            continue
        lon, lat = coords[n]
        stations.append({"name": n, "lon": lon, "lat": lat, "city": "深圳",
                         "otherNames": [], "lines": []})

    data["update_date"] = "2026-12-02"
    json.dump(data, open(MAP, "w", encoding="utf-8", newline="\n"),
              ensure_ascii=False, indent=2)
    print(f"写盘完成: {len(stations)} 站, {len(data['lines'])} 线")


def main():
    if "--fetch" in sys.argv:
        fetch()
    elif "--write" in sys.argv:
        write()
    else:
        print(__doc__)


if __name__ == "__main__":
    main()
