# -*- coding: utf-8 -*-
"""贴贴算法：把每个站投影到它所属线路的轨道上，写 stations[].platform_coords。

* 每条线用自己的 geometry 轨道（多条 track 取最近的）；
* 站点单线：直接把站点坐标挪到投影点；
* 多线站：站点坐标保留，写 platform_coords[lineId]（渲染时每个换乘站
  按本线平台点画点/站名）；
* 只写 platform_coords，不动 spans / next（里程口径不变）。

用法：python tools/snap_stations.py <城市> [--line ID] [--dry]
"""
import argparse
import json
import sys

sys.path.insert(0, r"D:\Desktop\Workspace\MetroAndroid\tools")
import osm_tracks as ot

ROOT = r"D:\Desktop\Workspace\MetroAndroid\app\src\main\assets\map"

ap = argparse.ArgumentParser()
ap.add_argument("city")
ap.add_argument("--line", default=None)
ap.add_argument("--dry", action="store_true")
a = ap.parse_args()

path = ROOT + "\\" + a.city + "地铁.json"
data = json.load(open(path, encoding="utf-8"))
stations = {s["name"]: s for s in data["stations"]}

# 站点 ↔ 线路（只看有 geometry 的线）
line_of_station = {}
for lid, ln in data["lines"].items():
    if a.line and lid != a.line:
        continue
    if not isinstance(ln.get("geometry"), dict):
        continue
    for dr in ln.get("direction") or []:
        for st in dr.get("station") or []:
            line_of_station.setdefault(st["name"], set()).add(lid)

moved = written = 0
for name, lids in line_of_station.items():
    st = stations.get(name)
    if not st:
        continue
    proj = {}
    for lid in lids:
        g = data["lines"][lid]["geometry"]
        best = (1e18, None)
        for tr in g["tracks"]:
            cd = ot.cumdist(tr["path"])
            km, off, _, _ = ot.project(tr["path"], cd, st["lon"], st["lat"])
            if off < best[0]:
                best = (off, ot._point_at_km(tr["path"], cd, km))
        if best[1] is None:
            continue
        proj[lid] = [round(best[1][0], 6), round(best[1][1], 6)]
    if not proj:
        continue
    coords = st.setdefault("platform_coords", {})
    for lid, p in proj.items():
        if coords.get(lid) != p:
            coords[lid] = p
            written += 1
    if len(lids) == 1:
        only = next(iter(proj))
        p = proj[only]
        if (round(st["lon"], 6), round(st["lat"], 6)) != tuple(p):
            st["lon"], st["lat"] = p
            moved += 1

print("%s：写入 platform_coords %d 处，单线站挪点 %d 个（涉及 %d 站有轨道）"
      % (a.city, written, moved, len(line_of_station)))
if not a.dry:
    json.dump(data, open(path, "w", encoding="utf-8", newline="\n"),
              ensure_ascii=False, indent=1)
    print("已写入", path)
else:
    print("dry-run，未写盘")
