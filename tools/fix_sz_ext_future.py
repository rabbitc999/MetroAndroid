# -*- coding: utf-8 -*-
"""把三条未建延伸段写进深圳线网：10 号线东延、11 号线北延、6 号线支线北延。

坐标来源（全部免费、无需 key，且与线网同为 WGS-84）：
- 底图：OSM 官方 /api/0.6/map 按小 bbox 分块下载，缓存于 tools/out/osm/
- 10 号线东延：官方表述「东莞段沿龙平路敷设」，5 站全部落在龙平路走廊上，
  用道路几何 + 沿线公交站/村口要素定点
- 11 号线北延：深莞边界即茅洲河（lat≈22.79503），碧头正北约 2 km 为长安汽车站
- 6 号线支线北延：东莞 1 号线梅塘站，OSM 有 railway=station 节点

里程处理与 13 号线未来方向一致：已开通站的 next 保留官方里程，
只给接缝站（双拥街 / 深理工 / 碧头）和新增站按大圆距离重算。

幂等：先删掉同名站与同 id 方向，再重建。
"""

import copy
import io
import json
import math
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
JSON_PATH = os.path.join(ROOT, "app", "src", "main", "assets", "map", "深圳地铁.json")

# 站名 → (lat, lon, city, otherNames, 依据)
NEW_STATIONS = {
    "龙平西路": (22.715320, 114.144968, "东莞", ["宏盈"],
              "龙平路×宏盈路，百度百科「龙平西路和宏盈路交界处」，旁即恒大绿洲花园"),
    "龙平东路": (22.717531, 114.161434, "东莞", ["沙岭"],
              "凤岗汽车客运站（龙平东路 137 号）/沙岭东江花园旁的龙平路路面点"),
    "油柑埔": (22.719688, 114.174620, "东莞", ["油甘埔"],
             "龙平路南岸村路段，距凤岗天安深创谷约 1.0 km（官宣口径）"),
    "官井头": (22.724211, 114.187080, "东莞", [],
            "龙平路官井头村委公交站路段"),
    "大运城邦": (22.725317, 114.199040, "东莞", [],
             "龙平路大运城邦公交站路段"),
    "长安汽车站": (22.803783, 113.817323, "东莞", ["长安汽车总站"],
               "OSM 长安汽车站 bus_station 多边形中心，碧头正北 1.96 km"),
    "梅塘": (22.845149, 113.980172, "东莞", [],
           "OSM 东莞 1 号线梅塘站 railway=station，距深理工 4.25 km"),
}

# 线路 id → 延伸段新站（按正向顺序）
EXTENSIONS = {
    "SZ10": ["龙平西路", "龙平东路", "油柑埔", "官井头", "大运城邦", "黄阁坑"],
    "SZ11": ["长安汽车站"],        # 11 号线延伸在碧头以北，即原方向起点端
    "SZ6_Z": ["梅塘"],
}
TAIL_AT_HEAD = {"SZ11"}


def dist_km(a, b):
    dx = (a[1] - b[1]) * 111320.0 * math.cos(math.radians((a[0] + b[0]) / 2))
    dy = (a[0] - b[0]) * 110574.0
    return math.hypot(dx, dy) / 1000.0


def dump(data):
    with io.open(JSON_PATH, "w", encoding="utf-8", newline="\n") as fp:
        fp.write(json.dumps(data, ensure_ascii=False, indent=2))


def entry(name, next_km=None):
    """新站只给里程，运行时间交给 MetroGraph 现算（与 13 号线东角头同处理）。"""
    return {"name": name, "next": next_km, "dwell_time": None}


def main():
    with io.open(JSON_PATH, encoding="utf-8") as fp:
        data = json.load(fp)

    # 1) 幂等：清掉上次结果
    data["stations"] = [s for s in data["stations"] if s["name"] not in NEW_STATIONS]
    for lid in EXTENSIONS:
        canon = data["history"]["canon"][lid]
        data["lines"][lid]["direction"] = [
            d for d in data["lines"][lid]["direction"]
            if d["id"] == canon or not d.get("is_future")]

    # 2) 未来方向的两个端点（供站点 lines[] 引用）
    future_ends = {}
    for lid, tail in EXTENSIONS.items():
        canon = data["history"]["canon"][lid]
        base = [d for d in data["lines"][lid]["direction"] if d["id"] == canon][0]
        future_ends[lid] = ((tail[-1], base["end"]) if lid in TAIL_AT_HEAD
                            else (base["start"], tail[-1]))

    # 3) 加站点
    owner = {n: lid for lid, tail in EXTENSIONS.items() for n in tail}
    for name, (lat, lon, city, alias, _src) in NEW_STATIONS.items():
        rec = {"name": name, "lon": lon, "lat": lat, "city": city,
               "otherNames": alias, "lines": []}
        lid = owner.get(name)
        if lid:
            start, end = future_ends[lid]
            rec["lines"] = [
                {"id": lid, "start": start, "end": end, "status": "pending"},
                {"id": lid, "start": end, "end": start, "status": "pending"},
            ]
        data["stations"].append(rec)
    coord = {s["name"]: (s["lat"], s["lon"]) for s in data["stations"]}

    # 4) 生成未来方向：以同向的开通方向为模板，保证已开通站的官方里程不被覆盖
    for lid, tail in EXTENSIONS.items():
        line = data["lines"][lid]
        canon = data["history"]["canon"][lid]
        base_dirs = [d for d in line["direction"] if not d.get("is_future")]
        fwd = [d for d in base_dirs if d["id"] == canon][0]
        rev = [d for d in base_dirs if d["id"] != canon][0]

        for src, num, is_rev in ((fwd, 2, False), (rev, 3, True)):
            dr = copy.deepcopy(src)
            dr["id"] = "%s_%d" % (lid, num)
            dr["is_future"] = True
            dr["is_future_removed"] = False

            sts = dr["station"]
            prepend = (lid in TAIL_AT_HEAD) != is_rev
            seq = list(reversed(tail)) if prepend else list(tail)
            if prepend:
                sts = [entry(n) for n in seq] + sts
            else:
                sts = sts + [entry(n) for n in seq]
            dr["start"], dr["end"] = sts[0]["name"], sts[-1]["name"]

            # 只重算「接缝站与新站」的 next，其余保留官方里程
            for i, st in enumerate(sts):
                if i == len(sts) - 1:
                    st["next"] = None
                    continue
                if st["name"] in tail or sts[i + 1]["name"] in tail:
                    st["next"] = round(dist_km(coord[st["name"]],
                                               coord[sts[i + 1]["name"]]), 2)
                    # 区间变了，旧的实测/校准时间不再成立，交给 fill_ext_run_times 重算
                    for k in ("run_time_seconds", "run_time_source",
                              "run_time_calibration_factor", "base_run_time_seconds"):
                        st.pop(k, None)
            dr["station"] = sts
            line["direction"].append(dr)

    # 5) 接缝站补上未来方向的线路记录
    touched = {"黄阁坑": "SZ10", "双拥街": "SZ10", "碧头": "SZ11", "深理工": "SZ6_Z"}
    for st in data["stations"]:
        lid = touched.get(st["name"])
        if not lid:
            continue
        start, end = future_ends[lid]
        for a, b in ((start, end), (end, start)):
            if not any(x.get("id") == lid and x.get("start") == a
                       and x.get("end") == b for x in st["lines"]):
                st["lines"].append({"id": lid, "start": a, "end": b,
                                    "status": "pending"})

    # 6) 换乘记录：黄阁坑 10/16 号线互转（未开通，标 PENDING）
    TRANSFERS = [("黄阁坑", "SZ10", "SZ16")]
    drop = {(n, frozenset((a, b))) for n, a, b in TRANSFERS}
    data["transfers"] = [
        t for t in data["transfers"]
        if (t["station"], frozenset((t["from"], t["to"]))) not in drop]
    for name, a, b in TRANSFERS:
        for x, y in ((a, b), (b, a)):
            data["transfers"].append({
                "station": name, "from": x, "to": y, "type": "PENDING",
                "time": 180, "base_transfer_time_seconds": 180,
                "transfer_calibration_factor": 1.0,
                "transfer_time_source": "type_default"})

    # 7) 校验
    all_names = {s["name"] for s in data["stations"]}
    for lid, tail in EXTENSIONS.items():
        line = data["lines"][lid]
        open_dirs = [d for d in line["direction"] if not d.get("is_future")]
        fut = [d for d in line["direction"] if d.get("is_future")]
        assert len(fut) == 2, (lid, len(fut))
        assert len(open_dirs) == 2, (lid, len(open_dirs))
        open_next = {s["name"]: s["next"] for s in open_dirs[0]["station"]}
        # 接缝站（开通方向的头尾）里程本来就要变，不参与一致性比对
        seam = {open_dirs[0]["station"][0]["name"], open_dirs[0]["station"][-1]["name"]}
        for dr in fut:
            sts = dr["station"]
            assert sts[0]["name"] == dr["start"] and sts[-1]["name"] == dr["end"], dr["id"]
            assert sts[-1]["next"] is None, dr["id"]
            for i, s in enumerate(sts[:-1]):
                assert isinstance(s["next"], (int, float)) and s["next"] > 0, (dr["id"], s["name"])
            for s in sts:
                assert s["name"] in all_names, (dr["id"], s["name"])
            # 已开通站的里程必须与开通方向一致
            if dr["id"].endswith("_2"):
                for s in sts:
                    if s["name"] in open_next and s["name"] not in tail and s["name"] not in seam:
                        assert s["next"] == open_next[s["name"]], (dr["id"], s["name"])
        # 站名不重复
        for dr in fut:
            names = [s["name"] for s in dr["station"]]
            assert len(names) == len(set(names)), (dr["id"], "重复站名")
        print("%-6s %-22s 开通 %2d 站 / 未来 %2d 站  %s → %s" % (
            lid, line["name"], len(open_dirs[0]["station"]), len(fut[0]["station"]),
            fut[0]["start"], fut[0]["end"]))

    data["update_date"] = "2026-12-03"
    dump(data)
    print("\n已写回 %s" % JSON_PATH)
    return 0


if __name__ == "__main__":
    sys.exit(main())
