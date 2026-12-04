# -*- coding: utf-8 -*-
"""把有轨电车 / 云巴的站坐标从 GCJ-02 回算到 WGS-84（上海松江、深圳龙华）。

背景（AGENTS.md §13.7）：`stations[]` 里混进了 66 个高德 GCJ-02 坐标，典型是
上海松江有轨电车 SJT1/SJT2 全线、深圳龙华有轨电车 LH 的 8 个站，系统性东偏
约 480~600 m。后果是站名/站点标记整体压在真实线位（OSM，WGS-84）旁边，跟底图
对不上。

做法不是盲目套 `gcj2wgs()`（清湖、松江体育中心这些站本来就是 WGS，回算反而
会偏 500 m），而是拿 OSM 同名车站节点当判据：

1. 在 OSM 导出里按**站名精确匹配**找车站节点；
2. 当前坐标离同名节点 < 250 m → 本来就是 WGS，不动；
3. 否则把当前坐标按 GCJ-02 反算，必须落在**某个**同名节点 50 m 内才改
   （同一站常有多个站台/出入口节点，取离反算点最近的那个）；
4. 改完打印每站位移，方便 `git diff` 复核。

用法：
    python tools/fix_tram_coords.py --city 上海 --dry
    python tools/fix_tram_coords.py --city 深圳
"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from verify_station_coords import dist_m, gcj2wgs  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
MAP_DIR = os.path.join(HERE, "..", "app", "src", "main", "assets", "map")

# 城市 -> (App 地图文件, OSM 导出, 要回算的线 id)
CITIES = {
    "上海": ("上海地铁.json", "G:/上海地铁~江苏地铁.json", ("SJT1", "SJT2")),
    "深圳": ("深圳地铁.json", "G:/深圳地铁.json", ("LH",)),
    "广州": ("广州地铁.json", "G:/广州地铁.json", ("THZ1", "THP1", "THP2")),
}

MIN_OFFSET_M = 250.0   # 离 OSM 同名站这么远才可能是 GCJ-02（实际约 480~600 m）
ANCHOR_M = 50.0        # 反算后必须落在 OSM 同名节点这么近，才认定当前是 GCJ-02


def osm_station_nodes(path):
    d = json.load(open(path, encoding="utf-8"))
    out = {}
    for e in d.get("elements") or []:
        if e.get("type") != "node":
            continue
        t = e.get("tags") or {}
        if not (t.get("railway") in ("station", "halt", "tram_stop", "platform")
                or t.get("public_transport") in ("station", "platform")):
            continue
        nm = t.get("name") or t.get("name:zh")
        if not nm:
            continue
        out.setdefault(nm, []).append((e["lon"], e["lat"]))
    return out


def main():
    ap = argparse.ArgumentParser(description="有轨电车/云巴站坐标 GCJ-02 → WGS-84")
    ap.add_argument("--city", required=True, choices=sorted(CITIES))
    ap.add_argument("--dry", action="store_true", help="只报告不写盘")
    ap.add_argument("--osm", help="覆盖默认 OSM 导出路径")
    args = ap.parse_args()

    app_name, osm_path, lines = CITIES[args.city]
    app_path = os.path.join(MAP_DIR, app_name)
    osm_path = args.osm or osm_path
    app = json.load(open(app_path, encoding="utf-8"))
    nodes = osm_station_nodes(osm_path)
    by_name = {s["name"]: s for s in app["stations"]}

    changed = []
    for lid in lines:
        ln = app["lines"].get(lid)
        if not ln:
            continue
        names = []
        for d in ln.get("direction") or []:
            for s in d.get("station") or []:
                if s["name"] not in names:
                    names.append(s["name"])
        for nm in names:
            st = by_name.get(nm)
            if not st:
                continue
            cur = (st["lon"], st["lat"])
            cand = nodes.get(nm) or []
            if not cand:
                continue
            best = min(cand, key=lambda p: dist_m(cur[0], cur[1], p[0], p[1]))
            d_cur = dist_m(cur[0], cur[1], best[0], best[1])
            if d_cur < MIN_OFFSET_M:
                continue
            # 判据：把当前坐标按 GCJ-02 反算后，必须落在**某个** OSM 同名节点 50 m 内。
            w = gcj2wgs(cur[0], cur[1])
            near = min(cand, key=lambda p: dist_m(w[0], w[1], p[0], p[1]))
            if dist_m(w[0], w[1], near[0], near[1]) > ANCHOR_M:
                continue
            changed.append((lid, nm, cur, near, d_cur))
            if not args.dry:
                st["lon"], st["lat"] = round(near[0], 6), round(near[1], 6)

    for lid, nm, cur, new, d in changed:
        print("  %-4s %-14s (%.6f, %.6f) -> (%.6f, %.6f)  现在离 OSM 同名站 %.0f m"
              % (lid, nm, cur[0], cur[1], new[0], new[1], d))
    print("%s：%d 站需要回算" % ("dry-run" if args.dry else "已写回", len(changed)))
    if not args.dry and changed:
        with open(app_path, "w", encoding="utf-8", newline="\n") as fp:
            json.dump(app, fp, ensure_ascii=False, indent=1)
        print("写回", app_path)


if __name__ == "__main__":
    sys.exit(main())
