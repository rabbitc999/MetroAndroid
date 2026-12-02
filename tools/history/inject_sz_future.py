# -*- coding: utf-8 -*-
"""深圳未来线注入：17 / 19 / 25 / 27 / 29 / 32 一期 + 20号线二期（机场北→白石洲）。

站表来源（2026-12 调研）：
  17号线一期  官方 18 站：侨社—上李朗，18.62km / 80km/h / 6A / 2028
  19号线一期  官方 12 站：南塘围—聚龙，14.5km / 80km/h / 4A / 2029（坪山）
  20号线二期  官方 11 站：机场东—白石洲（机场北不含，接既有 SZ20），
            24.8km / 120km/h / 6A/8A / 2028
  25号线一期  官方 14 站：石龙—吉华医院，16.5km / 80km/h / 6A / 2028
  27号线一期  22 站：松坪村—杨美（松坪村—岗头西 19 站为官方分段口径，
            fandom 一期表含 吉华医院/杨美北/杨美），25.1km / 80km/h / 6A / 2029
  29号线一期  9 站：兴东—红树湾南（白石路站缓建未列入），11.16km / 80km/h /
            4A/6A / 2028
  32号线一期  溪涌—葵涌东 5 站，9.4km / 2028（大鹏新区）

颜色：官方未全部公布，取近邻色系暂定。
用法：
  python inject_sz_future.py --fetch
  python inject_sz_future.py --write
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
OUT = os.path.join(ROOT, "tools", "out", "sz_future_coords.json")
FACTOR = 1.03

SZ17 = ["侨社", "嘉宾", "老街", "大塘龙", "笋岗", "笋岗北", "罗湖北", "德兴",
        "罗岗", "百鸽笼", "求水山", "南岭", "南岭北", "丹竹头", "石芽岭",
        "下李朗", "深朗", "上李朗"]
SZ19 = ["南塘围", "坪山人民医院", "汤坑", "锦龙", "新围", "宝山", "新和",
        "坪山剧院", "坪山中心", "燕子岭", "南布", "聚龙"]
SZ25 = ["石龙", "创意城", "石凹", "华昌", "华富", "龙华公园", "龙华", "景龙",
        "油福", "油松", "上油松", "黄君山", "贝尔路", "吉华医院"]
SZ27 = ["松坪村", "西丽高铁站", "文光", "西丽", "丽山", "丽水", "深大丽湖",
        "南科大", "长岭陂", "北站西广场", "民丰路", "白石龙", "樟坑", "民宝",
        "华城", "银泉", "油福", "松和", "岗头西", "吉华医院", "杨美北", "杨美"]
SZ29 = ["兴东", "西丽西", "西丽高铁站", "西丽东", "珠光", "大沙河公园东",
        "白石洲北", "白石洲", "红树湾南"]
SZ32 = ["溪涌", "上洞", "土洋", "葵涌", "葵涌东"]
SZ20_EXT = ["机场东", "狮子山公园", "航城大道东", "西乡公园", "文汇", "甲岸",
            "中山公园西", "南头古城", "深大", "高新园", "白石洲"]  # 首站已存在

MANUAL = {
    # 预留填充：fetch 后按 miss 清单补（WGS-84）
}

LINES = [
    # key, name, color, open_year, maxspeed, formation, stations, official_km
    ("SZ17", "17号线", "#C165A8", 2028, 80, ["6A"], SZ17, 18.62),
    ("SZ19", "19号线", "#F1A03C", 2029, 80, ["4A"], SZ19, 14.5),
    ("SZ25", "25号线", "#2E9CB5", 2028, 80, ["6A"], SZ25, 16.5),
    ("SZ27", "27号线", "#8A6FBF", 2029, 80, ["6A"], SZ27, 25.1),
    ("SZ29", "29号线", "#E96D5F", 2028, 80, ["4A/6A"], SZ29, 11.16),
    ("SZ32", "32号线", "#79B857", 2028, 80, ["6A"], SZ32, 9.4),
]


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


def all_new_names(data):
    by = {s["name"] for s in data["stations"]}
    names, seen = [], set()
    for spec in LINES:
        for n in spec[6]:
            if n not in by and n not in seen:
                seen.add(n)
                names.append(n)
    for n in SZ20_EXT:
        if n not in by and n not in seen:
            seen.add(n)
            names.append(n)
    return names


def fetch(data):
    coords = {}
    if os.path.exists(OUT):
        coords = json.load(open(OUT, encoding="utf-8"))
    for n in all_new_names(data):
        if n in coords:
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
    missing = [n for n in all_new_names(data) if n not in coords]
    if missing:
        print(f"--- {len(missing)} 站无坐标 ---")
        for spec in LINES:
            seg = [n for n in spec[6] if n in missing]
            if seg:
                print(f"{spec[0]}: {'、'.join(seg)}")
        seg = [n for n in SZ20_EXT if n in missing]
        if seg:
            print(f"SZ20_EXT: {'、'.join(seg)}")
        return False
    print(f"坐标齐全: {len(coords)} 条")
    return True


def build_dir(did, start, end, names, coords):
    st = []
    for i, n in enumerate(names):
        nxt = round(hav_km(coords[n], coords[names[i + 1]]) * FACTOR, 6) \
            if i < len(names) - 1 else None
        st.append({"name": n, "next": nxt, "dwell_time": None, "city": "深圳"})
    return {"id": did, "start": start, "end": end, "is_loop": False,
            "is_fast": False, "direction_type": "", "station": st,
            "routings": [], "express_stops": [], "is_future": True,
            "is_future_removed": False, "connect_station": None,
            "via_directions": []}


def append_to_line(data, key, ext_names, coords, anchor):
    """在既有线两个方向追加站：anchor 为衔接既有站名。"""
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
        if names[-1] == anchor:
            dr["station"][-1]["next"] = dist(anchor, ext_names[0])
            for i, n in enumerate(ext_names):
                nxt = dist(n, ext_names[i + 1]) if i < len(ext_names) - 1 else None
                dr["station"].append(
                    {"name": n, "next": nxt, "dwell_time": None, "city": "深圳"})
            dr["end"] = ext_names[-1]
        elif names[0] == anchor:
            rev = list(reversed(ext_names))
            for i, n in enumerate(rev):
                nxt = dist(n, rev[i + 1]) if i < len(rev) - 1 else dist(n, anchor)
                dr["station"].insert(
                    i, {"name": n, "next": nxt, "dwell_time": None, "city": "深圳"})
            dr["start"] = ext_names[0]
        else:
            raise AssertionError(f"{dr['id']} 不衔接 {anchor}")


def write(data, coords):
    if os.path.exists(OUT.replace("sz_future_coords", "sz_future_done")):
        sys.exit("已注入过，勿重复")
    stations = data["stations"]
    by = {s["name"]: s for s in stations}

    for key, name, color, year, maxspeed, formation, names, km in LINES:
        if key in data["lines"]:
            sys.exit(f"{key} 已存在")
        missing = [n for n in names if n not in coords and n not in by]
        if missing:
            sys.exit(f"{key} 缺坐标: {missing}")
        c = {n: ((by[n]["lon"], by[n]["lat"]) if n in by else tuple(coords[n]))
             for n in names}
        total = sum(hav_km(c[a], c[b]) for a, b in zip(names, names[1:])) * FACTOR
        print(f"{key}: {len(names)} 站 里程 {total:.2f} km（官方 {km}）")
        if abs(total - km) > 4.0:
            sys.exit(f"{key} 里程偏差过大: {total:.2f} vs {km}")
        d0 = build_dir(f"{key}_0", names[0], names[-1], names, c)
        d1 = build_dir(f"{key}_1", names[-1], names[0], list(reversed(names)), c)
        data["lines"][key] = {
            "name": name, "english_name": None, "city": "", "color": color,
            "open_year": year, "maxspeed": maxspeed, "formation": formation,
            "power_kw": None, "brake": None, "special": False,
            "disabled": False, "pending": [], "image": None, "link": [],
            "resource_links": [], "direction": [d0, d1]}
        data["history"]["canon"][key] = f"{key}_0"

    append_to_line(data, "SZ20", SZ20_EXT[1:], coords, "机场北")
    print("SZ20 二期 +10 站（机场北→白石洲）")

    for n in set(all_new_names(data)):
        if n in by:
            continue
        lon, lat = coords[n]
        stations.append({"name": n, "lon": lon, "lat": lat, "city": "深圳",
                         "otherNames": [], "lines": []})

    data["update_date"] = "2026-12-02"
    json.dump(data, open(MAP, "w", encoding="utf-8", newline="\n"),
              ensure_ascii=False, indent=2)
    open(OUT.replace("sz_future_coords", "sz_future_done"), "w").write("ok")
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
