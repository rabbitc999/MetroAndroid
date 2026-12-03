# -*- coding: utf-8 -*-
"""重建广州「佛莞城际」（FD）的站表与里程。

原数据站表是错的：写成了 广州南站→陈村→北滘→伦教→龙江→东莞西站，
其中陈村/北滘/伦教/龙江属于**广佛南环**，不在佛莞线上；结果
龙江→东莞西站 硬拉出 56.7 km 的直线，把线画成了横穿珠三角的大斜线。

官方站表（广东省交通运输厅 / 央广网 2022、2024-05-26 开通）：
    广州南站（番禺）— 广州长隆 — 东环（原番禺大道）— 官桥（官桥北）
    — 广州莲花山（莲花）— 麻涌 — 东莞西站（望洪）
7 站，正线 36.681 km，设计 200 km/h。

站坐标全部取 OSM `rail_st_gz.json`（广东城际铁路运营有限公司节点）。
幂等：按线 id 先清后建。

用法：python tools/fix_gz_fd.py
"""

import json
import math
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MAP_PATH = os.path.join(ROOT, "app", "src", "main", "assets", "map", "广州地铁.json")
OSM_PATH = os.path.join(ROOT, "tools", "out", "osm_json", "rail_st_gz.json")

LID = "FD"
NAME = "佛莞城际"
LENGTH = 36.681
COLOR = "#8E44AD"

# (站名, OSM 站名, 城市, 备注)
STATIONS = [
    ("广州南站", None, "广州", "城际番禺站，与 2/7/22 号线、广珠城际同站"),
    ("广州长隆", "广州长隆", "广州", "原长隆站"),
    ("东环", "东环", "广州", "原番禺大道站"),
    ("官桥北", "官桥北", "广州", "原官桥站"),
    ("广州莲花山", "广州莲花山", "广州", "原莲花站，接琶洲支线"),
    ("麻涌", "麻涌", "广州", ""),
    ("东莞西站", None, "东莞", "原望洪站，接穗深/莞惠"),
]


def hav(a, b):
    return math.hypot((b[0] - a[0]) * 111.0,
                      (b[1] - a[1]) * 111.0 * math.cos(math.radians((a[0] + b[0]) / 2)))


def main():
    data = json.load(open(MAP_PATH, encoding="utf-8"))
    osm = json.load(open(OSM_PATH, encoding="utf-8"))
    idx = {}
    for r in osm:
        idx.setdefault(r["name"], []).append(r)

    stations = {s["name"]: s for s in data["stations"]}
    line = data["lines"].get(LID)
    if not line:
        raise SystemExit("广州文件里没有 %s" % LID)

    # 旧站表里的站，重建后若没人用就清掉
    old_names = set()
    for d in line.get("direction") or []:
        for st in d.get("station") or []:
            old_names.add(st["name"])

    # ---- 1. 建/更新站对象 ----
    order = []
    for nm, osm_name, city, note in STATIONS:
        st = stations.get(nm)
        if st is None:
            if osm_name is None:
                raise SystemExit("站 %s 不存在且没有 OSM 来源" % nm)
            hits = idx.get(osm_name) or []
            if not hits:
                raise SystemExit("OSM 里找不到 %s" % osm_name)
            h = hits[0]
            st = {"name": nm, "lat": round(h["lat"], 6), "lon": round(h["lon"], 6),
                  "city": city, "otherNames": [], "lines": [], "link": []}
            stations[nm] = st
            data["stations"].append(st)
            print("  新建站 %-8s %.5f,%.5f" % (nm, h["lat"], h["lon"]))
        else:
            if osm_name:
                hits = idx.get(osm_name) or []
                if hits:
                    st["lat"] = round(hits[0]["lat"], 6)
                    st["lon"] = round(hits[0]["lon"], 6)
            print("  复用站 %-8s %.5f,%.5f" % (nm, st["lat"], st["lon"]))
        # 挂线（去掉旧的 FD 记录后重加）
        st["lines"] = [x for x in (st.get("lines") or []) if x.get("id") != LID]
        order.append(nm)

    # ---- 2. 站间里程：直线 × 缩放，总和 = 官方 36.681 km ----
    coords = [(stations[n]["lat"], stations[n]["lon"]) for n in order]
    raw = [hav(coords[i], coords[i + 1]) for i in range(len(order) - 1)]
    k = LENGTH / sum(raw)
    nexts = [round(r * k, 3) for r in raw]
    nexts[-1] = round(LENGTH - sum(nexts[:-1]), 3)
    print("  直线合计 %.2f km -> 缩放 ×%.3f" % (sum(raw), k))

    # ---- 3. 方向（两侧各按自己的站序算 next，末站 next=0） ----
    def build_station_list(names, segs):
        return [{"name": n, "next": (segs[i] if i < len(segs) else 0),
                 "dwell_time": None, "city": stations[n]["city"]}
                for i, n in enumerate(names)]

    fwd_names = list(order)
    fwd_segs = list(nexts)
    rev_names = list(reversed(order))
    rev_raw = [hav((stations[rev_names[i]]["lat"], stations[rev_names[i]]["lon"]),
                   (stations[rev_names[i + 1]]["lat"], stations[rev_names[i + 1]]["lon"]))
               for i in range(len(rev_names) - 1)]
    rev_segs = [round(r * k, 3) for r in rev_raw]
    rev_segs[-1] = round(LENGTH - sum(rev_segs[:-1]), 3)

    base = (line.get("direction") or [{}])[0]
    new_dirs = []
    for idx_d, (names, segs) in enumerate([(fwd_names, fwd_segs), (rev_names, rev_segs)]):
        d = dict(base)
        d.update({"id": "%s_%d" % (LID, idx_d), "start": names[0], "end": names[-1],
                  "is_loop": False, "is_future": False, "is_future_removed": False,
                  "via_directions": [], "station": build_station_list(names, segs)})
        d.pop("waypoints", None)
        new_dirs.append(d)
    line["direction"] = new_dirs
    line["name"] = NAME
    line["color"] = line.get("color") or COLOR
    line["maxspeed"] = 200

    # 站对象 lines[] 补 FD（两个方向）
    for n in order:
        stations[n].setdefault("lines", [])
        stations[n]["lines"].append({"id": LID, "start": order[0], "end": order[-1]})
        stations[n]["lines"].append({"id": LID, "start": order[-1], "end": order[0]})

    # ---- 4. 清理孤立站（旧站表独有、且没有任何线引用） ----
    used = set()
    for L in data["lines"].values():
        for d in L.get("direction") or []:
            for s in d.get("station") or []:
                used.add(s["name"])
    drop = [n for n in old_names - used if n in stations and not stations[n].get("lines")]
    for n in drop:
        data["stations"] = [s for s in data["stations"] if s["name"] != n]
        print("  清理孤立站 %s" % n)

    data["stations"] = [s for s in data["stations"] if s["name"] != "__never__"]
    with open(MAP_PATH, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
    print("FD %s 重建完成：%d 站 %.3f km" % (NAME, len(order), LENGTH))
    print("  " + " → ".join(order))


if __name__ == "__main__":
    main()
