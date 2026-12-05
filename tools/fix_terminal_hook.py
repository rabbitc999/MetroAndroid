# -*- coding: utf-8 -*-
"""通用：修某条线在某个终点站处的「回头钩」——删掉钩子段，用插值补回。

用法：python tools/fix_terminal_hook.py <城市> <线id> <站名> [--end end|start] [--dry]
"""
import argparse
import json
import math
import sys

sys.path.insert(0, r"D:\Desktop\Workspace\MetroAndroid\tools")
import osm_tracks as ot

ROOT = r"D:\Desktop\Workspace\MetroAndroid\app\src\main\assets\map"

ap = argparse.ArgumentParser()
ap.add_argument("city")
ap.add_argument("line")
ap.add_argument("station")
ap.add_argument("--end", choices=["start", "end"], default="end")
ap.add_argument("--dry", action="store_true")
a = ap.parse_args()

P = ROOT + "\\" + a.city + "地铁.json"
d = json.load(open(P, encoding="utf-8"))
st = {s["name"]: s for s in d["stations"]}[a.station]
zx, zy = st["lon"], st["lat"]


def dm(q):
    return math.hypot((q[0] - zx) * 96000.0, (q[1] - zy) * 111000.0)


g = d["lines"][a.line]["geometry"]
for tr in g["tracks"]:
    pts = tr["path"]
    if a.end == "start":
        if dm(pts[0]) > 2:
            continue
        seq = pts[:60]
        ds = [dm(q) for q in seq]
        k = None
        for i in range(2, len(ds) - 2):
            if ds[i] > 120 and ds[i + 1] > ds[i] and ds[i + 2] >= ds[i + 1]:
                k = i
                break
        if k is None:
            print("没找到钩子（start）")
            continue
        print("钩子到第 %d 点（%.0f m）" % (k, sum(dm(seq[i]) for i in range(1, k + 1))))
        interp = [[round(zx + (pts[k][0] - zx) * t, 7),
                   round(zy + (pts[k][1] - zy) * t, 7)] for t in [i / 6.0 for i in range(1, 6)]]
        tr["path"] = [pts[0]] + interp + pts[k:]
    else:
        if dm(pts[-1]) > 2:
            continue
        tail = pts[-60:][::-1]
        ds = [dm(q) for q in tail]
        k = None
        for i in range(2, len(ds) - 2):
            if ds[i] > 120 and ds[i + 1] > ds[i] and ds[i + 2] >= ds[i + 1]:
                k = i
                break
        if k is None:
            print("没找到钩子（end）")
            continue
        anchor = tail[k]
        print("钩子到倒序第 %d 点（%.0f m，锚点 %s）" % (k, ds[k], anchor))
        interp = [[round(zx + (anchor[0] - zx) * t, 7),
                   round(zy + (anchor[1] - zy) * t, 7)] for t in [i / 6.0 for i in range(1, 6)]]
        tr["path"] = pts[:-(k + 1)] + interp + [pts[-1]]
    print("  %s 处理后点数 %d" % (tr["id"], len(tr["path"])))

    tracks = {t["id"]: t for t in g["tracks"]}
    cd = {i: ot.cumdist(t["path"]) for i, t in tracks.items()}
    for i, t in tracks.items():
        t["length_km"] = round(cd[i][-1], 3)
    S = {s["name"]: (s["lon"], s["lat"]) for s in d["stations"]}
    for sp in g.get("spans") or []:
        i = sp.get("track")
        if i not in tracks:
            continue
        ak, _, _, _ = ot.project(tracks[i]["path"], cd[i], *S[sp["from"]])
        bk, _, _, _ = ot.project(tracks[i]["path"], cd[i], *S[sp["to"]])
        L = cd[i][-1]
        sp["from_km"] = round(min(max(ak, 0), L), 4)
        sp["to_km"] = round(min(max(bk, 0), L), 4)

if not a.dry:
    json.dump(d, open(P, "w", encoding="utf-8", newline="\n"),
              ensure_ascii=False, indent=1)
    print("已写入", P)
else:
    print("dry-run")
