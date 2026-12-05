# -*- coding: utf-8 -*-
"""所有线路的「末端区间」重插值：删掉终点附近的怪钩，再用平滑曲线补回。

对每条线、每段轨道、两端各一次：
1. 端点最近站 = 终点 B，方向站序里 B 的前一站 = A；
2. A、B 之间的轨道点若最大转折 >45°，整段删掉；
3. 用三次 Hermite（起点切线沿用 A 之前的走向）从 A 到 B 插 10 个点。

用法：python tools/fix_terminal_segments.py [城市 ...] [--dry] [--turn 45]
"""
import argparse
import json
import math
import sys

sys.path.insert(0, r"D:\Desktop\Workspace\MetroAndroid\tools")
import osm_tracks as ot

ROOT = r"D:\Desktop\Workspace\MetroAndroid\app\src\main\assets\map"
CITIES = ["北京", "上海", "广州", "深圳", "合肥"]


def turn(a, b, c):
    ax, ay = b[0] - a[0], b[1] - a[1]
    bx, by = c[0] - b[0], c[1] - b[1]
    na, nb = math.hypot(ax, ay), math.hypot(bx, by)
    if na < 1e-12 or nb < 1e-12:
        return 0.0
    return math.degrees(math.acos(max(-1, min(1, (ax * bx + ay * by) / (na * nb)))))


def max_turn(pts):
    return max((turn(pts[i - 1], pts[i], pts[i + 1]) for i in range(1, len(pts) - 1)), default=0.0)


def hermite(a, b, t1, n=10):
    out = []
    for i in range(1, n):
        t = i / float(n)
        h00 = 2 * t ** 3 - 3 * t ** 2 + 1
        h10 = t ** 3 - 2 * t ** 2 + t
        h01 = -2 * t ** 3 + 3 * t ** 2
        out.append([h00 * a[0] + h10 * t1[0] + h01 * b[0],
                    h00 * a[1] + h10 * t1[1] + h01 * b[1]])
    return out


ap = argparse.ArgumentParser()
ap.add_argument("cities", nargs="*", default=CITIES)
ap.add_argument("--dry", action="store_true")
ap.add_argument("--turn", type=float, default=45.0)
ap.add_argument("--lines", nargs="*", default=None, help="只处理这些线 id")
a = ap.parse_args()

for city in (a.cities or CITIES):
    P = ROOT + "\\" + city + "地铁.json"
    d = json.load(open(P, encoding="utf-8"))
    S = {s["name"]: (s["lon"], s["lat"]) for s in d["stations"]}
    n_fixed = 0
    only = set(a.lines or [])
    for lid, ln in d["lines"].items():
        if only and lid not in only:
            continue
        g = ln.get("geometry")
        if not isinstance(g, dict):
            continue
        dr = next((x for x in ln.get("direction") or [] if not x.get("is_future")), None)
        if dr is None and ln.get("direction"):
            dr = ln["direction"][0]
        if not dr or len(dr["station"]) < 3:
            continue
        seq = [x["name"] for x in dr["station"]]
        ends = [(seq[-2], seq[-1]), (seq[1], seq[0])]   # (A, B)
        for tr in g["tracks"]:
            path = tr["path"]
            if len(path) < 20:
                continue
            cd = ot.cumdist(path)
            L = cd[-1]
            for an, bn in ends:
                if an not in S or bn not in S:
                    continue
                ka, _, _, _ = ot.project(path, cd, *S[an])
                kb, _, _, _ = ot.project(path, cd, *S[bn])
                lo, hi = min(ka, kb), max(ka, kb)
                if hi - lo < 0.05:
                    continue
                # B 必须是轨道端点（km≈0 或 km≈L）
                if not (kb < 0.3 or kb > L - 0.3):
                    continue
                inside = [path[i] for i, k in enumerate(cd) if lo < k < hi]
                if len(inside) < 3:
                    continue
                mt = max_turn(inside)
                if mt <= a.turn:
                    continue
                A, B = S[an], S[bn]
                k0 = max(0.0, min(L, ka - 0.2)) if kb > L - 0.3 else min(L, ka + 0.2)
                p0 = ot._point_at_km(path, cd, k0)
                t1 = ((A[0] - p0[0]) * 0.30, (A[1] - p0[1]) * 0.30)
                mid = hermite(A, B, t1, n=10)
                keep = [p for i, p in enumerate(path) if not (lo < cd[i] < hi)]
                ai = min(range(len(keep)),
                         key=lambda i: (keep[i][0] - A[0]) ** 2 + (keep[i][1] - A[1]) ** 2)
                tr["path"] = [[round(p[0], 7), round(p[1], 7)]
                              for p in (keep[:ai + 1] + mid + keep[ai + 1:])]
                n_fixed += 1
                print("  %s %s %s→%s：转折 %.0f° → 重插值" % (lid, tr["id"], an, bn, mt))
        tracks = {t["id"]: t for t in g["tracks"]}
        cd2 = {i: ot.cumdist(t["path"]) for i, t in tracks.items()}
        for i, t in tracks.items():
            t["length_km"] = round(cd2[i][-1], 3)
        for sp in g.get("spans") or []:
            i = sp.get("track")
            if i not in tracks:
                continue
            ak, _, _, _ = ot.project(tracks[i]["path"], cd2[i], *S[sp["from"]])
            bk, _, _, _ = ot.project(tracks[i]["path"], cd2[i], *S[sp["to"]])
            LL = cd2[i][-1]
            sp["from_km"] = round(min(max(ak, 0), LL), 4)
            sp["to_km"] = round(min(max(bk, 0), LL), 4)
    if not a.dry:
        json.dump(d, open(P, "w", encoding="utf-8", newline="\n"),
                  ensure_ascii=False, indent=1)
    print("%s：处理 %d 处末端区间" % (city, n_fixed))

print("dry-run" if a.dry else "已写入")
