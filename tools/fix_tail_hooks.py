# -*- coding: utf-8 -*-
"""修线路两端的「回头钩」：轨道在终点附近先拐出去再绕回来，看起来像打结。

做法（两端各做一次）：
从端点出发，记录到各点的距离；找到第一个「之后 5 个点距离持续变大」的位置 m，
说明钩子结束、主线从 m 开始，于是丢掉 1..m-1 这段（保留端点本身）。
只删短钩：删除弧长超过 2 km 时放弃，避免把真实展线当钩子削掉。

用法：python tools/fix_tail_hooks.py [城市 ...] [--dry] [--smooth 1]
"""
import argparse
import json
import math
import sys

sys.path.insert(0, r"D:\Desktop\Workspace\MetroAndroid\tools")
import osm_tracks as ot

ROOT = r"D:\Desktop\Workspace\MetroAndroid\app\src\main\assets\map"
CITIES = ["北京", "上海", "广州", "深圳", "合肥"]


def dist(a, b):
    return math.hypot((a[0] - b[0]) * 96000.0, (a[1] - b[1]) * 111000.0)


def trim_front(pts, look=30, need=5, max_trim_m=2000.0):
    n = len(pts)
    if n < 12:
        return pts, 0
    base = pts[0]
    L = min(look, n - 3)
    d = [dist(base, pts[i]) for i in range(L + 1)]
    m = None
    for i in range(2, L - need + 1):
        if all(d[j] < d[j + 1] for j in range(i, i + need)):
            m = i
            break
    if not m or m <= 2:
        return pts, 0
    arc = sum(dist(pts[i - 1], pts[i]) for i in range(1, m + 1))
    if arc > max_trim_m:
        return pts, 0
    return [pts[0]] + pts[m:], m - 1


def trim_back(pts, **kw):
    rev, k = trim_front(pts[::-1], **kw)
    return rev[::-1], k


def chaikin(pts, iters=1):
    for _ in range(iters):
        if len(pts) < 3:
            return pts
        out = [pts[0]]
        for a, b in zip(pts, pts[1:]):
            out.append([a[0] * 0.75 + b[0] * 0.25, a[1] * 0.75 + b[1] * 0.25])
            out.append([a[0] * 0.25 + b[0] * 0.75, a[1] * 0.25 + b[1] * 0.75])
        out.append(pts[-1])
        pts = out
    return pts


ap = argparse.ArgumentParser()
ap.add_argument("cities", nargs="*", default=CITIES)
ap.add_argument("--dry", action="store_true")
ap.add_argument("--smooth", type=int, default=0)
a = ap.parse_args()

for city in (a.cities or CITIES):
    path = ROOT + "\\" + city + "地铁.json"
    data = json.load(open(path, encoding="utf-8"))
    S = {s["name"]: (s["lon"], s["lat"]) for s in data["stations"]}
    total = 0
    for lid, ln in data["lines"].items():
        g = ln.get("geometry")
        if not isinstance(g, dict):
            continue
        for tr in g["tracks"]:
            pts, k1 = trim_front(tr["path"])
            pts, k2 = trim_back(pts)
            if k1 or k2:
                if a.smooth:
                    pts = chaikin(pts, a.smooth)
                tr["path"] = [[round(p[0], 7), round(p[1], 7)] for p in pts]
                total += k1 + k2
                print("  %s %s：删前 %d 点 / 后 %d 点" % (lid, tr["id"], k1, k2))
        tracks = {t["id"]: t for t in g["tracks"]}
        cd = {i: ot.cumdist(t["path"]) for i, t in tracks.items()}
        for i, t in tracks.items():
            t["length_km"] = round(cd[i][-1], 3)
        for sp in g.get("spans") or []:
            i = sp.get("track")
            if i not in tracks:
                continue
            an, bn = sp.get("from"), sp.get("to")
            if an not in S or bn not in S:
                continue
            ak, _, _, _ = ot.project(tracks[i]["path"], cd[i], *S[an])
            bk, _, _, _ = ot.project(tracks[i]["path"], cd[i], *S[bn])
            L = cd[i][-1]
            sp["from_km"] = round(min(max(ak, 0), L), 4)
            sp["to_km"] = round(min(max(bk, 0), L), 4)
    print("%s：共删 %d 个端点钩子" % (city, total))
    if not a.dry:
        json.dump(data, open(path, "w", encoding="utf-8", newline="\n"),
                  ensure_ascii=False, indent=1)

print("dry-run" if a.dry else "已写入")
