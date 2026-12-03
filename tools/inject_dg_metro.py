# -*- coding: utf-8 -*-
"""把东莞轨道交通 1/2 号线注入深圳地铁.json（同一个文件里装两个城市）。

为什么放深圳文件：深圳线和东莞线在「未来」模式通过 6 号线支线北延（深理工—梅塘）
连成一张网，放一个文件才能建出一张图；城市靠 `lines[].city` / `stations[].city`
区分，根级 `other_cities` 登记「东莞」。

脱网处理（本脚本的重点）：
- 东莞 1/2 号线**现在模式是独立的连通分量**，与深圳任何站都不通——这是真实状态，
  不是 bug。跨市路线必须只在「未来」模式出现（靠 6 支线北延那条 is_future 方向）。
- 所以这里不加任何 `is_future` 标记，也不人为造连接；脱网由建图算法自然得到，
  验证见末尾 assert 与 route_planner 复核。

坐标来源：OSM（免费无 key），`railway=station` 节点，2026-12-03 采集。
距离：站间大圆距离，再按官方全长等比缩放（1 号线 57.478km/24 段、2 号线 37.74km/14 段），
这样 `next` 之和 = 官方里程。

幂等：先删掉 DG1/DG2 及其站点再重建。
"""

import copy
import io
import json
import math
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
JSON_PATH = os.path.join(ROOT, "app", "src", "main", "assets", "map", "深圳地铁.json")

# 东莞轨道交通 1 号线：东莞西站 → 梅塘，25 站，57.478 km，6B，2025-11-28 开通
DG1 = [
    ("东莞西站", 23.012457, 113.622502), ("厚德", 23.012297, 113.656252),
    ("昌平", 23.019603, 113.682467), ("人民医院", 23.029052, 113.693612),
    ("曲海", 23.034758, 113.711813), ("坝头", 23.024416, 113.722235),
    ("元美", 23.019469, 113.735228), ("中心广场", 23.017329, 113.747907),
    ("市民中心", 23.014350, 113.754960), ("立新", 23.006559, 113.767608),
    ("东城南", 22.990205, 113.769927), ("同沙公园", 22.973453, 113.769725),
    ("牛山", 22.962941, 113.770760), ("连平", 22.931780, 113.801050),
    ("大岭山", 22.916711, 113.827549), ("金桔", 22.914116, 113.846694),
    ("广东医大", 22.924209, 113.862264), ("松山湖", 22.931974, 113.868969),
    ("松佛", 22.936047, 113.896772), ("大朗", 22.930827, 113.921956),
    ("荔香公园", 22.920705, 113.946088), ("凤山", 22.912437, 113.965435),
    ("黄江", 22.896846, 113.993416), ("黄牛埔", 22.875428, 113.991347),
    ("梅塘", 22.845149, 113.980172),
]

# 东莞轨道交通 2 号线：东莞火车站 → 虎门火车站，15 站，37.74 km，6B，2016-05-27 开通
# 注：OSM 里有两个「茶山」，取靠近东莞火车站与榴花公园之间的那个（另一个在广深铁路上）
DG2 = [
    ("东莞火车站", 23.091439, 113.855716), ("茶山", 23.082977, 113.841294),
    ("榴花公园", 23.083032, 113.809417), ("下桥", 23.065396, 113.782995),
    ("天宝", 23.049290, 113.773623), ("东城", 23.035666, 113.771364),
    ("旗峰公园", 23.022798, 113.762731), ("市民中心", 23.014350, 113.754960),
    ("西平", 22.996849, 113.741305), ("蛤地", 22.980841, 113.723891),
    ("陈屋", 22.961224, 113.685807), ("寮厦", 22.943851, 113.668541),
    ("珊美", 22.929467, 113.659805), ("展览中心", 22.904873, 113.656527),
    ("虎门火车站", 22.862260, 113.666568),
]

LINES = {
    "DG1": dict(name="东莞1号线", stations=DG1, length=57.478, color="#0B4EA2",
                open="2025-11-28"),
    "DG2": dict(name="东莞2号线", stations=DG2, length=37.740, color="#D7000F",
                open="2016-05-27"),
}

# 运营参数（2026-10-06 起：两端 06:30 首班、23:00 末班；高峰 5 分 55 秒）
OPEN_TIMES = {"DG1": ("06:30", "23:00"), "DG2": ("06:30", "23:30")}
HEADWAY_PEAK = 355
HEADWAY_OFF = 380

# ---- 跨城重名消歧（本脚本最关键的坑） ----
# 站名在这个文件里是**全局唯一键**：建图（metro_route_core）用 `方向|站名` 做节点、
# 用站名聚合 `station_lines` 生成换乘边；Android 侧 MetroV2 的 `stations` 也是按站名
# 索引的 JSON 字典。所以一旦两个城市有同名站，它们的换乘边就会串在一起，把东莞线网
# 偷偷接到深圳线网上，「现在模式脱网」直接失效。
#
# 口径照 metro-lang（同作者项目）v2 JSON 规范：
#   `doc/01-metrolang-reference.md`：「同名站跨城市时内部键为 `城市::站名`，
#     导出 JSON 用 `站名 (城市)`」
# 也就是：
#   · 同城同名 → 视为同一个站，合并（城际接地铁站就是靠这条自动生成换乘边）
#   · 跨城同名 → 加城市后缀 `站名 (城市)`，原站名进 otherNames 供搜索
#
# 东莞「市民中心」是真实官方站名（原鸿福路站，2024 年东莞轨道交通局批复更名，
# 1/2 号线在此站内换乘），不是数据错误，不能删，只能按上述规则加后缀。
CITY_SUFFIX = " (东莞)"
# 消歧后额外保留的检索别名（otherNames 只用于展示/搜索，不参与建图）
EXTRA_ALIASES = {"市民中心": ["鸿福路"]}


def disp(name, taken=None):
    """东莞站名在文件里的最终写法。taken 为「已被别的城市占用」的站名集合。"""
    if taken and name in taken:
        return name + CITY_SUFFIX
    return name


def dist_km(a, b):
    dx = (a[2] - b[2]) * 111320.0 * math.cos(math.radians((a[1] + b[1]) / 2))
    dy = (a[1] - b[1]) * 110574.0
    return math.hypot(dx, dy) / 1000.0


def scaled_next(stations, official_km):
    """站间直线距离，按官方全长等比缩放，求和正好等于官方里程。"""
    raw = [dist_km(stations[i], stations[i + 1]) for i in range(len(stations) - 1)]
    k = official_km / sum(raw)
    out = [round(d * k, 2) for d in raw]
    # 缩放后四舍五入的零头补到最后一段，保证合计不漂
    out[-1] = round(out[-1] + (official_km - sum(out)), 2)
    return out


def build_direction(lid, cfg, rev, taken):
    sts = list(reversed(cfg["stations"])) if rev else cfg["stations"]
    nxt = scaled_next(sts, cfg["length"])
    body = []
    for i, (name, _lat, _lon) in enumerate(sts):
        body.append({"name": disp(name, taken), "next": nxt[i] if i < len(nxt) else None,
                     "dwell_time": None})
    return {
        "id": "%s_%d" % (lid, 1 if rev else 0),
        "start": disp(sts[0][0], taken), "end": disp(sts[-1][0], taken),
        "is_loop": False, "is_fast": False, "direction_type": "",
        "routings": [], "express_stops": [],
        "is_future": False, "is_future_removed": False,
        "connect_station": None, "via_directions": [],
        "station": body,
    }


def main():
    with io.open(JSON_PATH, encoding="utf-8") as fp:
        data = json.load(fp)

    # 1) 幂等：清掉旧的 DG 线路、站点、历史记录
    for lid in LINES:
        data["lines"].pop(lid, None)
        data["history"]["canon"].pop(lid, None)
        data["open_times"] = [x for x in data["open_times"] if x.get("line_id") != lid]
        data["headway_rules"] = [x for x in data["headway_rules"] if x.get("id") != lid]
    dg_names = set()
    for cfg in LINES.values():
        dg_names |= {s[0] for s in cfg["stations"]}
    # 「已被别的城市占用」的站名 → 这批东莞站要加城市后缀
    foreign = {s["name"] for s in data["stations"] if s.get("city") != "东莞"}
    taken = {n for n in dg_names if n in foreign}
    dg_disp = {disp(n, taken) for n in dg_names}

    def is_dg_station(s):
        if s.get("city") != "东莞":
            return False
        base = s["name"]
        if base.endswith(CITY_SUFFIX):
            base = base[:-len(CITY_SUFFIX)]
        return base in dg_names

    # 只摘掉 DG 的线路记录；如果这个站还挂着别的线（穗深城际就在东莞西站），保留站对象
    kept, drop = [], 0
    for s in data["stations"]:
        if is_dg_station(s):
            rest = [x for x in s.get("lines", []) if x.get("id") not in LINES]
            if rest:
                s["lines"] = rest
                kept.append(s)
                continue
            drop += 1
            continue
        kept.append(s)
    data["stations"] = kept
    if drop:
        print("清掉旧的东莞站 %d 个" % drop)
    # 防御：把历史污染（DG 方向被挂到别的城市的同名站上）一并清掉
    for s in data["stations"]:
        if s.get("city") != "东莞":
            kept = [x for x in s.get("lines", []) if x.get("id") not in LINES]
            if len(kept) != len(s.get("lines", [])):
                print("清理跨城误挂：%s(%s) 去掉 DG 方向 %d 条"
                      % (s["name"], s.get("city"), len(s["lines"]) - len(kept)))
                s["lines"] = kept
    data["transfers"] = [t for t in data["transfers"]
                         if (t.get("station") not in dg_disp
                             or t.get("from") not in LINES or t.get("to") not in LINES)]
    data["history"]["ops"] = [o for o in data["history"]["ops"]
                              if o.get("line") not in LINES]

    # 2) 线路
    for lid, cfg in LINES.items():
        data["lines"][lid] = {
            "name": cfg["name"], "english_name": None, "city": "东莞",
            "color": cfg["color"], "open_year": int(cfg["open"][:4]),
            "maxspeed": 120, "formation": ["6B"], "power_kw": None, "brake": None,
            "special": False, "disabled": False, "pending": [], "image": None,
            "link": [], "resource_links": [],
            "direction": [build_direction(lid, cfg, False, taken),
                          build_direction(lid, cfg, True, taken)],
        }
        data["history"]["canon"][lid] = "%s_0" % lid
        data["history"]["ops"].append({
            "date": cfg["open"], "op": "open", "line": lid,
            "from": disp(cfg["stations"][0][0], taken),
            "to": disp(cfg["stations"][-1][0], taken)})
        st, en = OPEN_TIMES[lid]
        data["open_times"].append({"line_id": lid, "start_time": st, "end_time": en})
        data["headway_rules"].append({"id": lid, "periods": [
            {"from": st, "to": "07:00", "seconds": HEADWAY_OFF,
             "days": ["mon", "tue", "wed", "thu", "fri"]},
            {"from": "07:00", "to": "09:00", "seconds": HEADWAY_PEAK,
             "days": ["mon", "tue", "wed", "thu", "fri"]},
            {"from": "09:00", "to": "17:30", "seconds": HEADWAY_OFF,
             "days": ["mon", "tue", "wed", "thu", "fri"]},
            {"from": "17:30", "to": "19:30", "seconds": HEADWAY_PEAK,
             "days": ["mon", "tue", "wed", "thu", "fri"]},
            {"from": "19:30", "to": en, "seconds": HEADWAY_OFF,
             "days": ["mon", "tue", "wed", "thu", "fri"]},
            {"from": st, "to": en, "seconds": HEADWAY_OFF,
             "days": ["sat", "sun"]},
        ]})

    # 3) 站点（梅塘 已存在，只补线路记录）
    # 索引必须按 (城市, 站名) 查：早先按站名全局索引，东莞「市民中心」命中了深圳同名站，
    # 把 DG1/DG2 的方向挂到深圳站对象上，两城从此连通。这里修正。
    by_key = {(s.get("city"), s["name"]): s for s in data["stations"]}
    for lid, cfg in LINES.items():
        start, end = disp(cfg["stations"][0][0], taken), disp(cfg["stations"][-1][0], taken)
        for raw, lat, lon in cfg["stations"]:
            name = disp(raw, taken)
            rec = by_key.get(("东莞", name))
            if rec is None:
                other = list(EXTRA_ALIASES.get(raw, []))
                if name != raw:
                    # 被消歧过：原站名留作别名，搜索「市民中心」还能找到东莞这个站
                    other.insert(0, raw)
                rec = {"name": name, "lon": lon, "lat": lat, "city": "东莞",
                       "otherNames": other, "lines": [], "link": []}
                data["stations"].append(rec)
                by_key[("东莞", name)] = rec
            for a, b in ((start, end), (end, start)):
                if not any(x.get("id") == lid and x.get("start") == a
                           and x.get("end") == b for x in rec["lines"]):
                    rec["lines"].append({"id": lid, "start": a, "end": b})

    # 4) 市民中心 1↔2 站内换乘（用消歧后的站名，否则会落到深圳同名站上去）
    for a, b in (("DG1", "DG2"), ("DG2", "DG1")):
        data["transfers"].append({
            "station": disp("市民中心", taken), "from": a, "to": b, "type": "OPERATING",
            "time": 180, "base_transfer_time_seconds": 180,
            "transfer_calibration_factor": 1.0, "transfer_time_source": "type_default"})

    # 5) 根级：登记第二个城市
    if "东莞" not in data["other_cities"]:
        data["other_cities"].append("东莞")

    # 6) 校验
    all_names = {s["name"] for s in data["stations"]}
    for lid, cfg in LINES.items():
        ln = data["lines"][lid]
        assert len(ln["direction"]) == 2
        for dr in ln["direction"]:
            sts = dr["station"]
            assert len(sts) == len(cfg["stations"]), (dr["id"], len(sts))
            assert sts[0]["name"] == dr["start"] and sts[-1]["name"] == dr["end"]
            assert sts[-1]["next"] is None
            for s in sts[:-1]:
                assert isinstance(s["next"], (int, float)) and s["next"] > 0, (dr["id"], s["name"])
            assert all(s["name"] in all_names for s in sts)
            total = sum(s["next"] for s in sts[:-1])
            assert abs(total - cfg["length"]) < 0.05, (dr["id"], total)
        print("%-4s %-8s %2d 站  %6.2f km（官方 %6.2f）  %s → %s"
              % (lid, ln["name"], len(ln["direction"][0]["station"]),
                 sum(s["next"] for s in ln["direction"][0]["station"][:-1]),
                 cfg["length"], ln["direction"][0]["start"], ln["direction"][0]["end"]))

    # 脱网自检 1：东莞站名不能与深圳任何站重名（同名即会串网）
    sz_names = {s["name"] for s in data["stations"] if s.get("city") == "深圳"}
    clash = dg_disp & sz_names
    assert not clash, "东莞与深圳重名（会意外连通）：%s" % clash
    if taken:
        print("跨城重名已消歧：%s" % "、".join("%s → %s" % (n, disp(n, taken))
                                          for n in sorted(taken)))
    else:
        print("跨城重名：无")

    # 脱网自检 2：同一站点对象不能同时挂着深圳线和东莞线
    mixed = {s["name"]: s.get("city") for s in data["stations"]
             if {x["id"] for x in s.get("lines", [])} & set(LINES)
             and any(x["id"].startswith("SZ") for x in s.get("lines", []))}
    assert not mixed, "站点同时挂两城线路：%s" % mixed
    print("混挂站点：无")

    # 脱网自检 3：站名在文件里必须唯一（Android 侧 stations 是按站名字典）
    seen, dup = set(), set()
    for s in data["stations"]:
        (dup if s["name"] in seen else seen).add(s["name"])
    assert not dup, "站名重复（Android 字典会静默覆盖）：%s" % dup

    data["update_date"] = "2026-12-03"
    with io.open(JSON_PATH, "w", encoding="utf-8", newline="\n") as fp:
        fp.write(json.dumps(data, ensure_ascii=False, indent=2))
    print("\n已写回 %s" % JSON_PATH)

    # 脱网自检 4：真正建一次图，确认东莞线网与深圳线网没有连成一片
    check_disconnected()
    return 0


def check_disconnected():
    """验证「东莞地铁与深圳地铁之间没有直接换乘」。

    加城际之后口径要更细：穗深城际（2019 年就开通了）确实把两市接上了，
    梅塘→深圳机场经「东莞 1 号线 → 东莞西站 → 穗深城际 → 深圳机场」是**真实可达**的。
    所以不能再断言「两城完全不连通」，而是断言：把城际线剔掉以后，
    东莞地铁 1/2 号线与深圳地铁必须还是两个独立分量（即跨市地铁延长段没开通）。
    """
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from route_planner import CityData

    INTERCITY = {"SS", "SSJQ", "SD", "SD2", "SH", "ZZ", "GF", "F3"}

    def components(city, drop_intercity):
        seen, comps = set(), []
        keys = list(city.graph)
        for node in keys:
            if node in seen:
                continue
            if drop_intercity and node.split("|", 1)[0] in INTERCITY:
                seen.add(node)
                continue
            stack, comp = [node], set()
            while stack:
                cur = stack.pop()
                if cur in comp:
                    continue
                comp.add(cur)
                seen.add(cur)
                stack.extend(n for n in city.graph[cur]
                             if n not in comp
                             and not (drop_intercity
                                      and n.split("|", 1)[0] in INTERCITY))
            comps.append(comp)
        return comps

    def probe(comps, stations):
        hit = set()
        for i, comp in enumerate(comps):
            for node in comp:
                if node.rsplit("|", 1)[-1] in stations:
                    hit.add(i)
                    break
        return hit

    SZ_PROBE = {"福田口岸", "双拥街", "深理工", "碧头"}
    DG_PROBE = {"东莞西站", "梅塘", "虎门火车站", disp("市民中心", {"市民中心"})}
    for future in (False, True):
        city = CityData(JSON_PATH, future_mode=future)
        comps = components(city, drop_intercity=True)
        sz, dg = probe(comps, SZ_PROBE), probe(comps, DG_PROBE)
        print("  [%s模式·只看地铁] %d 个连通分量；东莞地铁与深圳地铁%s"
              % ("未来" if future else "现在", len(comps),
                 "连通" if sz & dg else "不连通"))
        if not future:
            assert not (sz & dg), "现在模式东莞地铁与深圳地铁不应直接连通"
    print("  脱网判定：地铁层面现在不通（城际那条约 2019 年就通了，属真实连通）")


if __name__ == "__main__":
    sys.exit(main())
