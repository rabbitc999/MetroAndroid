# -*- coding: utf-8 -*-
"""从 OSM route relation 生成 App 的**线级轨道图** `lines[id].geometry`。

结构
----
```jsonc
"lines": {
  "SD": {
    "geometry": {
      "tracks": [
        { "id": "T1", "path": [[lon, lat], ...], "length_km": 36.21 }
      ],
      "spans": [
        { "track": "T1", "from": "北新桥", "to": "东直门",
          "from_km": 0.0,  "to_km": 1.28 }
      ]
    }
  }
}
```

为什么是**线级**而不是 direction 级
-----------------------------------
OSM 的两个方向常常是**两套独立的 way**（首都机场线 20 vs 16 个 way，交集只有 1），
而且**站序会漏站**（首都机场线的 relation 漏了「望京南」，但 way 几何是全的）。
所以：
  · 轨道挂在**线**上，两个方向共用一份 → 渲染时同线只画一个方向；
  · 站序以 **App 自己的 direction 为准**，OSM 只提供「线位」；
  · 几何来自 OSM 的 way 成员，**比 App 的 waypoints 更真实**（OSM 是实测路网）。

三个关键的算法决策
------------------
1. **按 relation 成员顺序拼接，而不是几何贪心缝合。**
   OSM 的 route relation 里 way 成员**本来就是按线路顺序排的**，相邻成员首尾相接
   （间隙 0.0 m）。用几何贪心反而会把「站内联络线」（首都机场线北新桥往西的 1.26 km
   存车线）误当成主线开头，把一条连续的链切成两段。

2. **用 OSM stop 锚点算里程，而不是拿 App 站坐标去投影。**
   App 的站坐标有真实误差（首都机场线「北新桥」偏西 1360 m、「东直门」偏南 ~600 m），
   用它投影会导致正线链被判「离站太远」而丢弃，最后只剩那条 1.26 km 的支线。
   OSM 的 stop 成员自带坐标，是轨道里程的权威锚点。

3. **序列对齐（DP）App 站序 ↔ OSM stop 序。**
   两边都会漏站（OSM 漏未来站「望京南」，App 漏 OSM 多出的站）。
   用带间隙罚分的编辑距离对齐，才能既认出已对齐的站，又留出「未匹配站」的位置。

处理链
------
1. **关系匹配**：按 App 方向的站名集合与 OSM relation stop 名做软匹配 F1，
   再用颜色做二次确认（避免「1 号线」在城际/国铁里重名）。
2. **建轨道**：按 relation 成员顺序拼 way，接不上的 way 单独成链（站内联络线/存车线）。
3. **去重**：几何重合度 ≥85% 的链只保留长的那条
   （两个方向各画一套 way 时会产出近乎重合的双线）。
4. **抽稀**：Douglas-Peucker（默认 6 m）—— OSM way 顶点密度极高，不抽稀 JSON 会爆。
5. **平滑**：Chaikin 切角（默认 2 轮）—— 圆滑且**不产生过冲**，
   真实轨道用 Catmull-Rom 会甩出凸包。
6. **算 spans**：DP 对齐出的 OSM stop 锚点投影到轨道 → 沿线里程；
   未匹配的 App 站（如未来站「望京南」）取轨道上离它最近的点。
7. **写回** `lines[id].geometry`，`MetroGraph` / `MetroV2` 零改动。

用法
----
    python tools/osm_tracks.py --city 北京 --list        # 看 App 线 ↔ OSM relation 匹配
    python tools/osm_tracks.py --city 北京 --dry          # 只算不写
    python tools/osm_tracks.py --city 北京 --apply
    python tools/osm_tracks.py --city 北京 --lines SD --apply  # 只做某条线
    python tools/osm_tracks.py --city 北京 --apply --fix-stations  # 顺带修正站坐标
"""

from __future__ import annotations

import argparse
import json
import math
import os
import re
import sys
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
APP_DIR = os.path.join(HERE, "..", "app", "src", "main", "assets", "map")

OSM_FILE = {
    "上海": "G:/上海地铁~江苏地铁.json", "北京": "G:/北京地铁.json",
    "广州": "G:/广州地铁.json", "深圳": "G:/深圳地铁.json", "合肥": "G:/合肥地铁.json",
}
NET = {"上海": ["上海地铁"], "北京": ["北京地铁", "北京市郊铁路"], "广州": ["广州地铁"],
       "深圳": ["深圳地铁"], "合肥": ["合肥轨道交通"]}
URBAN = ("subway", "light_rail", "tram", "monorail", "metro")
GAP_KM = 0.6          # way 断口判定
RDP_EPS_M = 6.0       # 抽稀容差（米）
CHAIKIN = 2           # 平滑轮数
SNAP_M = 400.0        # OSM stop 吸附到车站要素的距离上限
MAX_OFFSET_KM = 0.35  # 站离轨道超过这个距离算没对上
MAX_ANCHOR_DM = 500.0 # OSM 锚点与 App 原坐标的最大允许偏差（超出视为误匹配）
ALIGN_GAP = 0.55      # 序列对齐的间隙罚分
ALIGN_BONUS = 2.0     # 序列对齐的匹配奖励
MIN_SIM = 0.30        # 站名相似度下限


# ------------------------------------------------------------------ 几何
def hav_m(lon1, lat1, lon2, lat2):
    R = 6371008.8
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = p2 - p1
    dl = math.radians(lon2 - lon1)
    h = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * R * math.asin(min(1.0, math.sqrt(h)))


def hav_km(lon1, lat1, lon2, lat2):
    return hav_m(lon1, lat1, lon2, lat2) / 1000.0


def cumdist(pts):
    out = [0.0]
    for i in range(1, len(pts)):
        out.append(out[-1] + hav_km(pts[i - 1][0], pts[i - 1][1], pts[i][0], pts[i][1]))
    return out


def rdp(pts, eps_m):
    """Douglas-Peucker。pts = [(lon,lat),...]，eps 单位**米**。

    注意：垂距必须在**局部平面（米）**里算。
    直接拿经纬度差去和「米」比较，量纲差 10^5 倍，中间点会被全部删光。
    """
    if len(pts) < 3:
        return list(pts)
    lat0 = math.radians(sum(p[1] for p in pts) / len(pts))
    kx = 111320.0 * math.cos(lat0)
    ky = 110540.0
    q = [(p[0] * kx, p[1] * ky) for p in pts]
    keep = {0, len(pts) - 1}
    stack = [(0, len(pts) - 1)]
    while stack:
        i, j = stack.pop()
        if j <= i + 1:
            continue
        ax, ay = q[i]
        bx, by = q[j]
        dx, dy = bx - ax, by - ay
        L = math.hypot(dx, dy)
        best, idx = -1.0, -1
        for k in range(i + 1, j):
            px, py = q[k]
            if L < 1e-12:
                d = math.hypot(px - ax, py - ay)
            else:
                d = abs(dx * (py - ay) - dy * (px - ax)) / L
            if d > best:
                best, idx = d, k
        if best > eps_m:
            keep.add(idx)
            stack.append((i, idx))
            stack.append((idx, j))
    return [pts[k] for k in sorted(keep)]


def chaikin(pts, iters=1):
    """Chaikin 切角：每段替换成 1/4、3/4 两点。圆滑且不越出凸包。"""
    for _ in range(iters):
        if len(pts) < 3:
            break
        out = [pts[0]]
        for i in range(len(pts) - 1):
            ax, ay = pts[i]
            bx, by = pts[i + 1]
            out.append((ax * 0.75 + bx * 0.25, ay * 0.75 + by * 0.25))
            out.append((ax * 0.25 + bx * 0.75, ay * 0.25 + by * 0.75))
        out.append(pts[-1])
        pts = out
    return pts


def _local(chain, lon, lat):
    """以 (lon,lat) 为原点的局部平面坐标（米）。"""
    kx = 111320.0 * math.cos(math.radians(lat))
    ky = 110540.0
    return [((p[0] - lon) * kx, (p[1] - lat) * ky) for p in chain]


def project(chain, cd, lon, lat):
    """点到折线的**真实垂距投影**。

    返回 (沿线里程 km, 垂距 m, 顶点索引 i, 段内比例 t)。
    比「最近顶点」准得多 —— 抽稀后顶点间距可能上百米。
    """
    if not chain:
        return 0.0, 1e9, 0, 0.0
    pts = _local(chain, lon, lat)
    best = (1e18, 0, 0.0, 0.0)
    for i in range(len(chain) - 1):
        ax, ay = pts[i]
        bx, by = pts[i + 1]
        dx, dy = bx - ax, by - ay
        L2 = dx * dx + dy * dy
        if L2 < 1e-12:
            t = 0.0
        else:
            t = (-ax * dx - ay * dy) / L2
            t = 0.0 if t < 0 else (1.0 if t > 1 else t)
        px, py = ax + t * dx, ay + t * dy
        d = math.hypot(px, py)
        if d < best[0]:
            km = cd[i] + (cd[i + 1] - cd[i]) * t
            best = (d, i, t, km)
    d0 = math.hypot(pts[0][0], pts[0][1])
    if d0 < best[0]:
        best = (d0, 0, 0.0, cd[0])
    dn = math.hypot(pts[-1][0], pts[-1][1])
    if dn < best[0]:
        best = (dn, len(chain) - 1, 0.0, cd[-1])
    return best[3], best[0], best[1], best[2]


def dedupe_pts(pts):
    out = [pts[0]]
    for p in pts[1:]:
        if hav_km(out[-1][0], out[-1][1], p[0], p[1]) > 1e-6:
            out.append(p)
    return out


# ------------------------------------------------------------------ 轨道构建
def ordered_ways(rel, ways, way_by_id):
    """按 relation 成员顺序取出 way 几何（成员顺序即线路顺序）。

    **不能按端点去重**：同一个 way 在 route relation 里出现两次是合法的
    （上/下行两个成员，方向相反），首都机场线的 3 号航站楼支线就靠这个
    表达「出去再回来」。按端点去重会把回程那一半丢掉。
    """
    out = []
    for mi, m in enumerate(rel.get("members") or []):
        if m.get("type") != "way":
            continue
        ref = m.get("ref")
        pts = ways.get((rel["id"], mi)) or way_by_id.get(ref)
        if not pts or len(pts) < 2:
            continue
        out.append(pts)
    return out


def stitch_ordered(way_list, gap_km=GAP_KM):
    """按成员顺序拼接 way，自动纠正方向。

    接不上的 way（间隙 > gap_km）单独成链 —— 通常是站内联络线、存车线、
    或者出站匝道。主线依然完整，只是多出几条短链。
    """
    chains, cur = [], []
    for w in way_list:
        if not cur:
            cur = list(w)
            continue
        d_fwd = hav_km(cur[-1][0], cur[-1][1], w[0][0], w[0][1])
        d_rev = hav_km(cur[-1][0], cur[-1][1], w[-1][0], w[-1][1])
        if min(d_fwd, d_rev) <= gap_km:
            cur.extend(w if d_fwd <= d_rev else w[::-1])
        else:
            chains.append(cur)
            cur = list(w)
    if cur:
        chains.append(cur)
    return [c for c in (dedupe_pts(x) for x in chains) if len(c) >= 2]


def simplify_chain(chain, tol_m=40.0, roundtrip_min_km=5.0):
    """把含**上下行双线**的链压成一条单向路径。

    市郊铁路的 OSM way 有些城市是**上下行分开**的两套，顺序拼接后会变成
    「A→…→Z→…→A」的往返；渲染只需要一条单向轨道，所以这里把往返段去掉。
    （北京实测 S501 是**单向** 146.8 km，与官方 144.6 km 吻合，不要误以为
    是往返翻倍 —— 怀密线单程就是 144.6 km。）

    两条必要的约束：
    · **环线要展开**：2 号线是环，首尾重合，若按往返处理会把整条线压成一个点。
      环线改成「展开成直线」（去掉末尾那个与起点重复的点），视觉上仍是完整的圈。
    · **只压「整链往返」**：市郊铁路的 way 是上下行两套，拼接后是
      「A→…→Z→…→A」，必须压掉后半段（否则里程翻倍，里程表全错）。
      但**局部的折返是真实几何**，不能压 —— 首都机场线去 3 号航站楼再折回来
      就是真实轨道（往返段只有 3.8 km，且在链的中部），压掉会丢掉整个航站楼支线。
      所以只有「重复段的起点就是链首、终点就是链尾」才判定为整链往返。
    """
    if len(chain) < 3:
        return list(chain)
    # 1) 环线展开
    if hav_m(chain[0][0], chain[0][1], chain[-1][0], chain[-1][1]) <= 150:
        chain = chain[:-1]
        if len(chain) < 3:
            return chain
    # 2) 去整链往返
    lat0 = sum(p[1] for p in chain) / len(chain)
    kx = 111320.0 * math.cos(math.radians(lat0))
    ky = 110540.0
    first = {}
    keep = [True] * len(chain)
    for i, (lon, lat) in enumerate(chain):
        ci, cj = int(lon * kx / tol_m), int(lat * ky / tol_m)
        hit = None
        for di in (-1, 0, 1):
            for dj in (-1, 0, 1):
                for idx in first.get((ci + di, cj + dj), ()):
                    if abs(lon - chain[idx][0]) * kx <= tol_m and \
                            abs(lat - chain[idx][1]) * ky <= tol_m:
                        hit = idx
                        break
                if hit is not None:
                    break
            if hit is not None:
                break
        if hit is None:
            first.setdefault((ci, cj), []).append(i)
            continue
        seg_km = cumdist(chain[hit:i + 1])[-1]
        if hit == 0 and i == len(chain) - 1 and seg_km >= roundtrip_min_km:
            for m in range(hit + 1, i + 1):
                keep[m] = False
    return [p for p, k in zip(chain, keep) if k]


def _points_near_end(chain, end, within_km=1.0, max_pts=12):
    """从 chain 的某一端（0=链首、-1=链尾）往链内取 `within_km` 内的点。

    不含接口点本身 —— 接口点是两条链共用的，拿它比永远重合。
    """
    pts = chain if end == 0 else chain[::-1]
    out, acc = [], 0.0
    for i in range(1, len(pts)):
        acc += hav_km(pts[i - 1][0], pts[i - 1][1], pts[i][0], pts[i][1])
        if acc > within_km or len(out) >= max_pts:
            break
        out.append(pts[i])
    return out


def _same_corridor(a, ea, b, eb, tol_m=120.0, within_km=1.0):
    """接口之后两条链是否还共用同一条走廊（= Y 形分叉，不能缝成一条）。

    首都机场线的区间段（分叉点 → 北新桥）与主线在分叉点**各自走开**：一侧往西、
    一侧往东，接口之后没有重合 → 是断开的续接，应该缝起来。

    S2 线相反：「南口 → 沙城」和「南口 → 延庆」两支在接口（南口）之后还并线
    十几公里，缝起来会得到一条「延庆→南口→沙城」的假 103 km 链（里程虚高、
    沿线里程全错）。这种必须留成两条轨道。
    """
    pa = _points_near_end(a, ea, within_km)
    pb = _points_near_end(b, eb, within_km)
    if not pa or not pb:
        return False
    kx = 111320.0 * math.cos(math.radians(pa[0][1]))
    ky = 110540.0
    cell = max(tol_m, 60.0)
    grid = defaultdict(list)
    for lon, lat in pb:
        grid[(int(lon * kx / cell), int(lat * ky / cell))].append((lon, lat))
    for lon, lat in pa:
        ci, cj = int(lon * kx / cell), int(lat * ky / cell)
        for di in (-1, 0, 1):
            for dj in (-1, 0, 1):
                for plon, plat in grid.get((ci + di, cj + dj), ()):
                    if math.hypot((plon - lon) * kx, (plat - lat) * ky) <= tol_m:
                        return True
    return False


def _chain_km(chain):
    return sum(hav_km(chain[i][0], chain[i][1], chain[i + 1][0], chain[i + 1][1])
               for i in range(len(chain) - 1))


def link_chains(chains, gap_km=0.35):
    """把**端点相接**的链串成完整轨道。

    首都机场线就是典型：relation 的第一个 way 是「分叉点 → 北新桥」的区间段
    （往西 1.26 km），后面的 way 是主线（往东）。两者共用分叉点，
    按成员顺序拼接时会切成两条链，但它们**本来是一条线**。

    两条约束：
    · 接口之后还共用走廊的（Y 形分叉）不缝 —— S2 的沙城/延庆两支在「南口」
      共点，缝起来会得到假的 103 km 链，判据见 `_same_corridor()`；
    · 但**短链**（≤1.5 km，站内联络线 / 存车线 / 站台股道）例外：它本来就会
      贴着主线走一段，是线路的一部分（怀密线古北口那条 0.69 km 就是站台股道，
      不缝的话「古北口」站会落在外面那条小链上，主线少掉终点）。
    """
    chains = [list(c) for c in chains]
    while True:
        best = None
        for i in range(len(chains)):
            for j in range(i + 1, len(chains)):
                for ei in (0, -1):
                    for ej in (0, -1):
                        d = hav_km(chains[i][ei][0], chains[i][ei][1],
                                   chains[j][ej][0], chains[j][ej][1])
                        if d > gap_km:
                            continue
                        if min(_chain_km(chains[i]), _chain_km(chains[j])) > 1.5 and \
                                _same_corridor(chains[i], ei, chains[j], ej):
                            continue
                        if best is None or d < best[0]:
                            best = (d, i, j, ei, ej)
        if best is None:
            return chains
        _, i, j, ei, ej = best
        a, b = chains[i], chains[j]
        ai = a if ei == -1 else a[::-1]     # 相接端变成 ai 的尾
        bj = b if ej == 0 else b[::-1]      # 相接端变成 bj 的头
        merged = dedupe_pts(ai + bj)
        chains = [c for k, c in enumerate(chains) if k not in (i, j)]
        chains.append(merged)


def sample_chain(chain, step_m=50.0):
    """按里程等距采样链上的点。

    不能直接用「抽稀后的顶点」做比对：OSM 的 way 顶点密度差异很大，
    抽稀后 28 km 的线只剩 21 个点，两条几乎重合的链也匹配不上
    （实测重合度 0.65，达不到 0.85 的判重阈值），于是回程链和主线都被保留，
    缝合后会串成 55 km 的往返假链。
    """
    cd = cumdist(chain)
    out = []
    for i in range(len(chain)):
        out.append(chain[i])
        if i + 1 >= len(chain):
            break
        seg_km = cd[i + 1] - cd[i]
        n = max(1, int(seg_km * 1000.0 / step_m))
        ax, ay = chain[i]
        bx, by = chain[i + 1]
        for k in range(1, n + 1):
            t = float(k) / n
            out.append((ax + (bx - ax) * t, ay + (by - ay) * t))
    return out


def chain_overlap(a_pts, b_pts, kx, ky, tol_m=150.0, q=0.90):
    """a 的采样点到 b 的最近距离的 q 分位数（米）。越小 = 越重合。

    用「90% 的采样点都在对方 150 m 内」来判重 —— 允许一条链比另一条
    短一截（回程链常常缺一段匝道），但不会把「共线但不同区间」误判成同一条。
    """
    cell = max(tol_m, 60.0)
    grid = defaultdict(list)
    for lon, lat in b_pts:
        grid[(int(lon * kx / cell), int(lat * ky / cell))].append((lon, lat))
    ds = []
    for lon, lat in a_pts:
        ci, cj = int(lon * kx / cell), int(lat * ky / cell)
        best = 1e18
        for di in (-1, 0, 1):
            for dj in (-1, 0, 1):
                for plon, plat in grid.get((ci + di, cj + dj), ()):
                    ddx = (plon - lon) * kx
                    ddy = (plat - lat) * ky
                    d = ddx * ddx + ddy * ddy
                    if d < best:
                        best = d
        ds.append(math.sqrt(best))
    if not ds:
        return 1e9
    ds.sort()
    idx = min(len(ds) - 1, int(len(ds) * q))
    return ds[idx]


def dedupe_chains(chains, tol_m=150.0, q=0.90):
    """几何重合的链只保留长的那条（两个方向各画一套 way 会产出重影双线）。

    排序按**长度**而不是点数 —— 点数会被抽稀前的冗余顶点干扰。
    """
    if not chains:
        return []
    lat0 = sum(c[0][1] for c in chains) / len(chains)
    kx = 111320.0 * math.cos(math.radians(lat0))
    ky = 110540.0
    samples = [sample_chain(c, 50.0) for c in chains]
    order = sorted(range(len(chains)), key=lambda i: -cumdist(chains[i])[-1])
    kept, kept_idx = [], []
    for i in order:
        dup = False
        for ki in kept_idx:
            if chain_overlap(samples[i], samples[ki], kx, ky, tol_m, q) <= tol_m:
                dup = True
                break
        if not dup:
            kept.append(chains[i])
            kept_idx.append(i)
    return kept


# ------------------------------------------------------------------ OSM 载入
def load_osm(path):
    d = json.load(open(path, encoding="utf-8"))
    ways = {}          # 合成 id -> [(lon,lat)]（way 成员的内联几何）
    way_by_id = {}     # 真实 way id -> [(lon,lat)]
    stations = defaultdict(list)   # name -> [(lon,lat)]
    relations = []
    for e in d.get("elements", []):
        if e.get("type") == "node":
            t = e.get("tags") or {}
            if e.get("lat") is None:
                continue
            is_station = (t.get("public_transport") == "station"
                          or t.get("railway") in ("station", "halt", "platform"))
            if is_station:
                nm = t.get("name") or t.get("name:zh") or ""
                if nm:
                    stations[nm].append((e["lon"], e["lat"]))
        elif e.get("type") == "way":
            g = e.get("geometry") or []
            pts = [(p["lon"], p["lat"]) for p in g if p.get("lon") is not None]
            if len(pts) >= 2:
                way_by_id[e["id"]] = pts
        elif e.get("type") == "relation":
            t = e.get("tags") or {}
            if t.get("type") != "route":
                continue
            route = t.get("route")
            net = t.get("network") or ""
            # 市郊铁路（S2/S6xx）在 OSM 里是 route=train，必须单独放进来；
            # 国铁的 train relation（network 为空）不要，否则会把京广线之类也捞进来。
            is_urban = route in URBAN
            is_suburban = route == "train" and "市郊" in net
            if is_urban or is_suburban:
                relations.append(e)
    # relation 里的 way 成员带内联几何。
    # **key 必须带成员序号**：同一个 way 在 route relation 里可能出现两次
    # （上/下行两个成员，方向相反），用 ref 做 key 会让后一个成员
    # 覆盖前一个的方向，拼接出来的链方向就错了。
    for r in relations:
        for mi, m in enumerate(r.get("members") or []):
            if m.get("type") != "way":
                continue
            g = m.get("geometry") or []
            pts = [(p["lon"], p["lat"]) for p in g if p.get("lon") is not None]
            if len(pts) >= 2:
                ways[(r["id"], mi)] = pts
    return ways, way_by_id, stations, relations


def build_station_grid(stations):
    """车站要素的空间索引（0.05° 网格）。"""
    grid = defaultdict(list)
    for nm, lst in stations.items():
        for lon, lat in lst:
            grid[(int(lat * 20), int(lon * 20))].append((nm, lon, lat))
    return grid


def relation_stops(rel, grid):
    """relation 的 stop 成员 → [(站名, lon, lat)]，**保持成员顺序**。

    OSM 的 stop 成员顺序就是线路顺序，是里程锚点的权威来源。
    stop 节点本身通常没有 name，要按坐标吸附到附近的车站要素。
    """
    out = []
    for m in rel.get("members") or []:
        if m.get("type") != "node":
            continue
        role = (m.get("role") or "")
        if not (role.startswith("stop") or role == "platform"):
            continue
        if m.get("lat") is None:
            continue
        lat, lon = m["lat"], m["lon"]
        best, bd = None, 1e18
        gi, gj = int(lat * 20), int(lon * 20)
        for di in (-1, 0, 1):
            for dj in (-1, 0, 1):
                for nm, lo, la in grid.get((gi + di, gj + dj), ()):
                    d = hav_m(lon, lat, lo, la)
                    if d < bd:
                        best, bd = (nm, lo, la), d
        if best and bd <= SNAP_M:
            out.append((best[0], best[1], best[2]))
        else:
            out.append((None, lon, lat))
    return out


# ------------------------------------------------------------------ 站名匹配
INVIS = re.compile(r"[-‎‏﻿]")
BRACKET = re.compile(r"[（(].*?[)）]")


def name_key(s):
    """站名规范化键：去不可见字符、去括号补充、去尾部「站/地铁站」。

    OSM 常带前缀（「首都机场2号航站楼」），App 不带（「2号航站楼」），
    所以匹配要靠包含关系，不能靠严格相等。
    """
    if not s:
        return ""
    s = INVIS.sub("", s)
    s = BRACKET.sub("", s)
    s = re.sub(r"(地铁站|火车站|机场站|站)$", "", s.strip())
    return s.strip()


def soft_sim(a, b):
    """两个站名的相似度（0~1）。"""
    ak, bk = name_key(a), name_key(b)
    if not ak or not bk:
        return 0.0
    if ak == bk:
        return 1.0
    if len(ak) >= 2 and len(bk) >= 2 and (ak in bk or bk in ak):
        # 长度比惩罚：包含但长度差很多，可信度下降
        return 0.15 + 0.85 * min(len(ak), len(bk)) / max(len(ak), len(bk))
    return 0.0


def soft_overlap(app_names, osm_names):
    """两边做贪心软匹配，返回命中数。"""
    used = set()
    hits = 0
    for a in app_names:
        ak = name_key(a)
        if not ak:
            continue
        for i, b in enumerate(osm_names):
            if i in used:
                continue
            if soft_sim(a, b) >= MIN_SIM:
                used.add(i)
                hits += 1
                break
    return hits


def soft_f1(app_names, osm_names):
    """软匹配的 F1：既看 App 的召回率，也看 OSM 的精确率。"""
    if not app_names or not osm_names:
        return 0.0
    hits = soft_overlap(app_names, osm_names)
    if not hits:
        return 0.0
    return 2.0 * hits / (len(app_names) + len(osm_names))


def seq_align(app_names, osm_names):
    """序列对齐：App 站序 ↔ OSM stop 序。

    带间隙罚分的编辑距离 DP，返回 {app_index: osm_index}。
    两边都可能漏站（OSM 漏未来站，App 漏 OSM 多出的站），
    所以「未匹配」必须是合法结果，不能硬凑。

    返回 (pairs, app_unmatched, osm_unmatched)
    """
    n, m = len(app_names), len(osm_names)
    NEG = -1e18
    dp = [[NEG] * (m + 1) for _ in range(n + 1)]
    bt = [[None] * (m + 1) for _ in range(n + 1)]
    dp[0][0] = 0.0
    for i in range(n + 1):
        for j in range(m + 1):
            base = dp[i][j]
            if base == NEG:
                continue
            if i < n and j < m:
                s = soft_sim(app_names[i], osm_names[j])
                if s >= MIN_SIM:
                    v = base + s * ALIGN_BONUS - 0.25
                    if v > dp[i + 1][j + 1]:
                        dp[i + 1][j + 1] = v
                        bt[i + 1][j + 1] = ("M", i, j)
            if i < n:      # App 的站 OSM 没有 → 跳过
                v = base - ALIGN_GAP
                if v > dp[i + 1][j]:
                    dp[i + 1][j] = v
                    bt[i + 1][j] = ("A", i, j)
            if j < m:      # OSM 的站 App 没有 → 跳过
                v = base - ALIGN_GAP
                if v > dp[i][j + 1]:
                    dp[i][j + 1] = v
                    bt[i][j + 1] = ("O", i, j)
    pairs = {}
    i, j = n, m
    while (i, j) != (0, 0):
        b = bt[i][j]
        if b is None:
            break
        k, pi, pj = b
        if k == "M":
            pairs[pi] = pj
        i, j = pi, pj
    app_unmatched = [i for i in range(n) if i not in pairs]
    osm_unmatched = [j for j in range(m) if j not in set(pairs.values())]
    return pairs, app_unmatched, osm_unmatched


def align_both(app_names, osm_names):
    """考虑 OSM 站序与 App **正序或反序**一致。

    OSM relation 的方向常与 App 的方向相反（首都机场线 rel 2062998 是
    「北新桥 → 2号航站楼」，App 的 SD_0 是「2号航站楼 → 北新桥」），
    单向 DP 对齐会把整条线错开，所以两种都试，取覆盖更多 App 站的。
    """
    p1 = seq_align(app_names, osm_names)
    m = len(osm_names) - 1
    rev = list(reversed(osm_names))
    p2 = seq_align(app_names, rev)
    p2b = ({ai: (m - oj) for ai, oj in p2[0].items()}, p2[1], p2[2])
    return p1 if len(p1[0]) >= len(p2b[0]) else p2b


def color_dist(c1, c2):
    def parse(c):
        if not c:
            return None
        c = c.strip().lstrip("#")
        if len(c) == 3:
            c = "".join(ch * 2 for ch in c)
        try:
            return (int(c[0:2], 16), int(c[2:4], 16), int(c[4:6], 16))
        except ValueError:
            return None
    a, b = parse(c1), parse(c2)
    if not a or not b:
        return 999
    return sum((x - y) ** 2 for x, y in zip(a, b)) ** 0.5


# ------------------------------------------------------------------ 主流程
def match_relations(app_line, dirs, osm_rels, stops_cache, grid, min_f1=0.45, min_cov=0.5):
    """给一条 App 线（或**某一个方向**）找出对应的 OSM relation 列表。

    `min_cov` 是**覆盖率闸门**：候选 relation 的停靠站必须至少有这么大比例
    能按顺序对上某个 App 方向。只靠站名集合的 F1 会把「18 号线 ↔ 13 号线」
    这种共走廊线路配在一起（18 号线只跟 13 号线共用几个站，几何却是 13 号线的），
    加上顺序对齐的覆盖率就能挡掉。
    """
    app_names = set()
    for d in dirs:
        app_names.update(d["names"])
    scored = []
    for r in osm_rels:
        t = r.get("tags") or {}
        key = r["id"]
        if key not in stops_cache:
            stops_cache[key] = relation_stops(r, grid)
        stops = [s[0] for s in stops_cache[key] if s[0]]
        if not stops:
            continue
        j = soft_f1(app_names, stops)
        if j < min_f1:
            continue
        cov = 0.0
        for d in dirs:
            if not d["names"]:
                continue
            pairs, _, _ = align_both(d["names"], stops)
            cov = max(cov, float(len(pairs)) / len(d["names"]))
        if cov < min_cov:
            continue
        cdist = color_dist(t.get("colour"), app_line.get("color"))
        # 颜色是二次确认：站名 F1 不高、颜色又差很远的，基本是**共走廊的另一条线**。
        # 典型：18 号线（紫 #5652A0）只剩 13 号线（黄 #F9E700）可配，F1 0.51、
        # 颜色距离 273 —— 不挡掉就会把 13 号线的轨道写到 18 号线上。
        if cdist != 999 and cdist > 160 and j < 0.8:
            continue
        scored.append((j - cdist / 255.0 * 0.15, j, cdist, r))
    scored.sort(key=lambda x: -x[0])
    return scored


def _stations_on_track(tk, name, anchor, app_station, loose_anchor=None):
    """把一个站投影到轨道上，**所有候选坐标取垂距最小的那个**。

    候选有三个：通过闸门的 OSM 锚点、没通过闸门的 OSM 锚点（`loose`）、App 原坐标。
    OSM 的 stop 节点一般更权威（App 坐标有 6~400 m 误差），但反过来也成立：
    App 的「八达岭」偏东 845 m、OSM stop 却在轨道旁 13 m —— 只因为与 App 坐标
    相差超过 `MAX_ANCHOR_DM` 就被闸门丢掉，这一段 span 就没了。三个都算、取更近的，
    既有「雁栖湖」（OSM 有个同名点远在 3.7 km 外，App 坐标反而贴着轨道）也不会被带偏。
    """
    best = None
    for src in (anchor, loose_anchor, app_station):
        if not src:
            continue
        lon, lat = src[0], src[1]
        km, off, i, t = project(tk["path"], tk["_cd"], lon, lat)
        if best is None or off < best[1]:
            best = (km, off, i, t, (lon, lat))
    return best


def build_line_geometry(app_line, dirs, rels, ways, way_by_id, stations,
                        stops_cache, grid,
                        rdp_eps=RDP_EPS_M, chaikin_iters=CHAIKIN):
    """生成 tracks + spans，同时给出站坐标修正建议。"""
    # 1. 收集所有 relation 的 way —— **每个 relation 按成员顺序单独拼接**！
    #    两个方向的 way 混在一起缝，会把「A 去 + A 回」接成一条 54 km 的假链
    #    （inject_waypoints.py 的注释就记着这个坑：拼出 157 km 的 56 km 线路）。
    chains = []
    for r in rels:
        for c in stitch_ordered(ordered_ways(r, ways, way_by_id)):
            chains.append(simplify_chain(c))     # 先去掉上下行往返
    # 1b. 先去重：两个方向各一套 way 会产出近乎重合的双线
    #     （必须在缝合之前，否则回程链会跟主线+区间段串成 55 km 的往返假链）
    chains = dedupe_chains(chains)
    # 1c. 再缝合：把被切开的区间段（联络线 / 首末段）接回主线
    chains = link_chains(chains)
    # 1d. 缝合后可能产生新的重影，再去一次
    chains = dedupe_chains(chains)
    if not chains:
        return None

    # 2. 抽稀 + 平滑
    tracks = []
    for i, ch in enumerate(chains):
        simp = rdp(ch, rdp_eps)
        sm = chaikin(simp, chaikin_iters)
        cd = cumdist(sm)
        tracks.append({"id": "T%d" % (i + 1), "path": sm, "length_km": round(cd[-1], 3),
                       "_cd": cd, "_raw": ch})

    # 3. 站锚点：DP 对齐 App 站序与 OSM stop 序（双向）
    #    anchor[app_name] = (lon, lat, 来源)
    #    **距离闸门**：锚点与 App 原坐标相差 >MAX_ANCHOR_DM 的不采用 ——
    #    规划站（如「上地软件园」「龙泽西」）在 OSM 里还没有自己的 station 要素，
    #    stop 节点会被吸附到相邻的已建站（实测偏差 800~3100 m），采信就会把
    #    App 的站坐标拽到别的站上去。
    anchors = {}
    loose = {}      # 全部 OSM 锚点（不过闸门）；只给**投影**用，不给站坐标修正用
    rejected = {}
    for r in rels:
        stops = stops_cache.get(r["id"]) or []
        stop_names = [s[0] for s in stops]
        for d in dirs:
            if d.get("future"):
                continue
            pairs, app_un, _ = align_both(d["names"], stop_names)
            for ai, oj in pairs.items():
                nm = d["names"][ai]
                lon, lat = stops[oj][1], stops[oj][2]
                a = stations.get(nm)
                # 松散锚点：App 坐标本身有 6~400 m 误差（八达岭偏东 845 m），
                # 被 500 m 闸门挡掉的锚点未必是错的，投影时还要用（见 _stations_on_track）。
                lp = loose.get(nm)
                if lp is None or (a and hav_m(a[0], a[1], lon, lat) < hav_m(a[0], a[1], lp[0], lp[1])):
                    loose[nm] = (lon, lat)
                if a:
                    dist = hav_m(a[0], a[1], lon, lat)
                    if dist > MAX_ANCHOR_DM:
                        prev = rejected.get(nm)
                        if prev is None or dist > prev:
                            rejected[nm] = dist
                        continue
                prev = anchors.get(nm)
                if prev is None:
                    anchors[nm] = (lon, lat, "osm")
                else:
                    # 同一站多个锚点：取与 App 原坐标更接近的那个
                    if a:
                        d1 = hav_m(a[0], a[1], lon, lat)
                        d0 = hav_m(a[0], a[1], prev[0], prev[1])
                        if d1 < d0:
                            anchors[nm] = (lon, lat, "osm")

    # 4. 每个方向：给每个站找一条轨道 + 里程
    spans = []
    used_tracks = set()
    dir_report = []
    for d in dirs:
        names = d["names"]
        if d.get("future"):
            dir_report.append((d.get("id"), None, 0, 0.0, "规划线，不生成轨道"))
            continue
        # 4a. 逐站找最佳轨道（覆盖率最高、垂距最小）
        per_station = []
        for nm in names:
            st = stations.get(nm)
            a = anchors.get(nm)
            cands = []
            for tk in tracks:
                r = _stations_on_track(tk, nm, a[:2] if a else None, st, loose.get(nm))
                if r is None:
                    continue
                km, off, vi, t, _ = r
                cands.append((off, tk["id"], km, vi))
            if not cands:
                per_station.append(None)
                continue
            cands.sort(key=lambda c: c[0])
            per_station.append(cands)
        # 4b. 站落在轨道上（垂距 ≤ 阈值）才算数
        ok = [c[0] is not None and c[0][0] <= MAX_OFFSET_KM * 1000 for c in per_station]
        # 4c. 逐**站对**出 span：一条线可能有多条轨道（支线 / Y 形分叉 / 上下行分离），
        #     相邻两站必须落在**同一条**轨道上才算一段，换轨处留白。
        #     旧做法是「连续站段挑一条轨道覆盖整段」——S2 线这种 Y 形线
        #     （南口→沙城 / 南口→延庆）没有任何一条轨道能覆盖「延庆→康庄→沙城」，
        #     整段会被丢掉，于是整条线出不了 spans。
        total_pairs = max(1, len(names) - 1)
        covered = 0
        for i in range(len(names) - 1):
            if not (ok[i] and ok[i + 1]):
                continue
            best = None
            for tk in tracks:
                a1, a2 = anchors.get(names[i]), anchors.get(names[i + 1])
                r1 = _stations_on_track(tk, names[i], a1[:2] if a1 else None,
                                        stations.get(names[i]), loose.get(names[i]))
                r2 = _stations_on_track(tk, names[i + 1], a2[:2] if a2 else None,
                                        stations.get(names[i + 1]), loose.get(names[i + 1]))
                if r1 is None or r2 is None:
                    continue
                if r1[1] > MAX_OFFSET_KM * 1000 or r2[1] > MAX_OFFSET_KM * 1000:
                    continue
                if abs(r2[0] - r1[0]) < 0.005:
                    continue
                score = -(r1[1] + r2[1])
                if best is None or score > best[0]:
                    best = (score, tk, r1[0], r2[0])
            if best is None:
                continue
            _, tk, k1, k2 = best
            used_tracks.add(tk["id"])
            covered += 1
            spans.append({"track": tk["id"], "from": names[i], "to": names[i + 1],
                          "from_km": round(k1, 4), "to_km": round(k2, 4),
                          "_i1": _vertex_at(tk, k1), "_i2": _vertex_at(tk, k2)})
        dir_report.append((d.get("id"), None, covered, 0.0,
                           "" if covered == total_pairs else "覆盖 %d/%d 段" % (covered, total_pairs)))

    if not spans:
        return None

    # 5. 把轨道顶点吸附到站点真实坐标（线要正好穿过站点标记）
    #    用 **OSM 锚点**（OSM stop 坐标），不是 App 坐标 ——
    #    App 的站坐标有真实误差（首都机场线「北新桥」偏西 1360 m），
    #    吸到 App 坐标上会把轨道拉歪。
    by_track = defaultdict(list)
    for sp in spans:
        by_track[sp["track"]].append(sp)
    for tid, group in by_track.items():
        tk = next(t for t in tracks if t["id"] == tid)
        path = tk["path"]
        for sp in group:
            for key, idx in (("from", sp["_i1"]), ("to", sp["_i2"])):
                a = anchors.get(sp[key])
                target = (a[0], a[1]) if a else stations.get(sp[key])
                if not target or idx >= len(path):
                    continue
                # 只有当这个顶点确实对应这个站（离得不远）才吸附
                if hav_m(path[idx][0], path[idx][1], target[0], target[1]) <= 400:
                    path[idx] = target
        tk["_cd"] = cumdist(path)

    out_tracks = []
    for tk in tracks:
        if tk["id"] not in used_tracks:
            continue
        out_tracks.append({"id": tk["id"],
                           "path": [[round(p[0], 6), round(p[1], 6)] for p in tk["path"]],
                           "length_km": round(cumdist(tk["path"])[-1], 3)})
    out_spans = [{k: v for k, v in sp.items() if not k.startswith("_")} for sp in spans]

    # 6. 站坐标修正建议
    fixes = {}
    for nm, (lon, lat, src) in anchors.items():
        st = stations.get(nm)
        if not st:
            continue
        dist = hav_m(st[0], st[1], lon, lat)
        if dist >= 20:
            fixes[nm] = {"old": [round(st[0], 6), round(st[1], 6)],
                         "new": [round(lon, 6), round(lat, 6)],
                         "dist_m": round(dist, 1), "src": src}
    return {"tracks": out_tracks, "spans": out_spans,
            "_fixes": fixes, "_dirs": dir_report, "_rejected": rejected}


def _vertex_at(tk, km):
    """里程 → 最近顶点索引。"""
    cd = tk["_cd"]
    bi, bd = 0, 1e18
    for i, c in enumerate(cd):
        d = abs(c - km)
        if d < bd:
            bd, bi = d, i
    return bi


def main():
    ap = argparse.ArgumentParser(description="从 OSM 生成 App 的线级轨道图")
    ap.add_argument("--city", required=True)
    ap.add_argument("--lines", nargs="*", help="只处理这些线 id")
    ap.add_argument("--apply", action="store_true", help="真正写回 App JSON")
    ap.add_argument("--dry", action="store_true", help="只统计不写")
    ap.add_argument("--list", action="store_true", help="列出匹配情况")
    ap.add_argument("--eps", type=float, default=RDP_EPS_M)
    ap.add_argument("--chaikin", type=int, default=CHAIKIN)
    ap.add_argument("--fix-stations", action="store_true",
                    help="同时把 stations[].lon/lat 修正到 OSM 锚点")
    ap.add_argument("--report", help="把详细报告写成 JSON")
    args = ap.parse_args()

    app_path = os.path.join(APP_DIR, "%s地铁.json" % args.city)
    osm_path = OSM_FILE[args.city]
    app = json.load(open(app_path, encoding="utf-8"))
    ways, way_by_id, osm_stations, osm_rels = load_osm(osm_path)
    grid = build_station_grid(osm_stations)

    # 只保留本市 network 的 relation
    prefixes = NET[args.city]
    rels = []
    for r in osm_rels:
        t = r.get("tags") or {}
        net = t.get("network") or ""
        if any(net.startswith(p) for p in prefixes) or \
                (not net and (t.get("name") or "").startswith(args.city)):
            rels.append(r)

    stations = {s["name"]: (s["lon"], s["lat"]) for s in app["stations"]}
    stops_cache = {}
    todo = args.lines or list(app["lines"].keys())

    print("%s：App %d 线，OSM %d relation" % (args.city, len(app["lines"]), len(rels)))
    ok = fail = 0
    report = {"city": args.city, "lines": {}, "station_fixes": {}}
    for lid in todo:
        ln = app["lines"].get(lid)
        if not ln:
            continue
        dirs = []
        for d in ln.get("direction") or []:
            dirs.append({"id": d.get("id"), "future": bool(d.get("is_future")),
                         "names": [s["name"] for s in d.get("station") or []]})
        scored = match_relations(ln, dirs, rels, stops_cache, grid)
        if not scored:
            print("  %-14s 无匹配" % (ln.get("name") or lid))
            fail += 1
            continue
        top = scored[0]
        used = [s for s in scored if s[1] >= top[1] - 0.15]
        rel_ids = [s[3]["id"] for s in used]
        # 按**方向**再各自匹配一次：一条 App 线可能有支线方向
        # （1 号线八通支线、13 号线西二环支线），只靠整条线匹配会把它塞到主线上，
        # 表现为该方向平均垂距上千米。线级轨道图本来就该有多条轨道。
        rel_objs = {s[3]["id"]: s[3] for s in used}
        for d in dirs:
            sd = match_relations(ln, [d], rels, stops_cache, grid, min_f1=0.32)
            if sd:
                r = sd[0][3]
                if r["id"] not in rel_objs:
                    rel_objs[r["id"]] = r
        rel_list = list(rel_objs.values())
        rel_ids = list(rel_objs.keys())
        g = build_line_geometry(ln, dirs, rel_list, ways, way_by_id,
                                stations, stops_cache, grid, args.eps, args.chaikin)
        if not g:
            print("  %-14s 匹配 rel %s 但没建出轨道" % (ln.get("name") or lid, rel_ids))
            fail += 1
            continue
        fixes = g.pop("_fixes")
        dirs_rep = g.pop("_dirs")
        rejected = g.pop("_rejected")
        npts = sum(len(t["path"]) for t in g["tracks"])
        print("  %-14s rel %-20s 轨道 %d 条 / %d 点 / %.1f km / spans %d%s" % (
            ln.get("name") or lid, ",".join(str(x) for x in rel_ids),
            len(g["tracks"]), npts, sum(t["length_km"] for t in g["tracks"]), len(g["spans"]),
            ("  站修正 %d" % len(fixes)) if fixes else ""))
        for did, tid, nst, avg_off, note in dirs_rep:
            if tid:
                print("        %-8s → %s  %d 站%s" % (did, tid, nst, ("  " + note) if note else ""))
            elif note:
                print("        %-8s  %s" % (did, note))
        for nm, fx in fixes.items():
            report["station_fixes"].setdefault(nm, fx)
        for nm, dist in rejected.items():
            report.setdefault("rejected_anchors", {}).setdefault(nm, dist)
        report["lines"][lid] = {"name": ln.get("name"), "rels": rel_ids,
                                "tracks": [(t["id"], len(t["path"]), t["length_km"]) for t in g["tracks"]],
                                "spans": len(g["spans"]), "fixes": fixes}
        ok += 1
        if args.apply:
            # 兼容旧字段：S2/怀密/通密三线原来用 `geometry: "polyline"` 表示折线模式，
            # 新结构是对象，直接覆盖会把「折线」这个语义丢掉（城际跨度大，改回
            # Hermite 会被甩出弯）。转存成 geometry.polyline = true。
            old_geom = ln.get("geometry")
            if isinstance(old_geom, str) and old_geom == "polyline":
                g["polyline"] = True
            ln["geometry"] = g
            if args.fix_stations and fixes:
                for s in app["stations"]:
                    fx = fixes.get(s["name"])
                    if fx:
                        s["lon"], s["lat"] = fx["new"][0], fx["new"][1]
        elif args.list:
            print("      tracks:", [(t["id"], len(t["path"]), t["length_km"]) for t in g["tracks"]])
            print("      spans[:4]:", g["spans"][:4])

    if args.apply:
        with open(app_path, "w", encoding="utf-8", newline="\n") as fp:
            json.dump(app, fp, ensure_ascii=False, indent=1)
        print("已写回 %s（成功 %d 条，失败 %d 条%s）" % (
            app_path, ok, fail, "，已修正站坐标" if args.fix_stations else ""))
    else:
        print("匹配成功 %d 条，失败 %d 条（未写盘，加 --apply 生效）" % (ok, fail))

    if args.report:
        with open(args.report, "w", encoding="utf-8", newline="\n") as fp:
            json.dump(report, fp, ensure_ascii=False, indent=1)
        print("报告：%s（站坐标修正 %d 处）" % (args.report, len(report["station_fixes"])))


if __name__ == "__main__":
    sys.exit(main())
