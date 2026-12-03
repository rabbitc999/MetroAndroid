# -*- coding: utf-8 -*-
"""深圳地铁.json 注入城际铁路（运营 + 在建 + 规划）。

加入的线路：
  SS    穗深城际（2019-12-15 开通，中堂—深圳机场段；广州段放在广州文件里）
  SSJQ  穗深城际机前段（在建，深圳机场—前海，15.15 km）
  SD    深大城际（在建，T4 枢纽—聚龙，69.2 km；远期大亚湾段单列为 SD2）
  SD2   深大城际大亚湾段（规划，聚龙—大亚湾）
  SH    深惠城际（在建，前保—坪地，58.9 km）
  ZZ    深广中轴城际（规划，皇岗口岸—松山湖，深圳段 44 km / 全线 121 km）

同名口径（照 metro-lang v2 规范）：
  · **同城同名即同站**：城际站与地铁站同名（深圳机场 / 机场东 / 五和 / 西丽 /
    深圳北 / 前海…）直接合并成一个站点对象，`lines[]` 里同时挂地铁线和城际线，
    建图时天然生成换乘边 —— 不需要写 transfers。
  · 只有跨城同名才加 `站名 (城市)` 后缀（见 inject_dg_metro.py 里的说明）。
  · 站名稍有差异但其实是同一枢纽的（东莞西 vs 东莞西站），统一写成地铁那侧的名字，
    这样能合并成功。

坐标口径：
  · 与地铁共站的直接复用 stations[] 里的真实坐标（表里写 None）。
  · 城际独有站按公开站位给近似值（百米~公里级）。在建/规划站 OSM 上多为
    construction/proposed，绘制精度对规划足够。

幂等：按线 id 先删后建；只清自己建的、没有 lines 记录的站。
"""

import io
import json
import math
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
JSON_PATH = os.path.join(ROOT, "app", "src", "main", "assets", "map", "深圳地铁.json")

# (站名, 纬度, 经度, 城市)。纬度 None = 复用站点表里同名站的坐标。
# ---------------------------------------------------------------- 穗深城际
SS = [
    ("中堂",         23.090000, 113.660000, "东莞"),
    ("望牛墩",       23.048000, 113.639000, "东莞"),
    ("东莞西站",     None,       None,       "东莞"),   # 与东莞 1 号线同站
    ("洪梅",         22.993000, 113.610000, "东莞"),
    ("沙田",         22.905000, 113.600000, "东莞"),
    ("厚街",         22.935000, 113.675000, "东莞"),
    ("虎门北",       22.822000, 113.683000, "东莞"),
    ("虎门东",       22.815000, 113.720000, "东莞"),
    ("长安西",       22.795000, 113.780000, "东莞"),
    ("长安",         22.812000, 113.800000, "东莞"),
    ("沙井西",       22.735000, 113.795000, "深圳"),
    ("福海西",       22.680000, 113.800000, "深圳"),
    ("机场",         None,       None,       "深圳"),
]
# ------------------------------------------------- 穗深城际机前段（在建）
SSJQ = [
    ("机场",         None,       None,       "深圳"),
    ("西乡",         None,       None,       "深圳"),
    ("宝安",         None,       None,       "深圳"),
    ("前海湾",       None,       None,       "深圳"),
]
# ------------------------------------------------------------- 深大城际
SD = [
    ("T4枢纽",       22.628000, 113.812000, "深圳"),
    ("机场东",       None,       None,       "深圳"),
    ("黄麻布",       22.655000, 113.845000, "深圳"),
    ("石岩中心",     22.680000, 113.935000, "深圳"),
    ("龙胜",         None,       None,       "深圳"),
    ("民治北",       22.640000, 114.045000, "深圳"),
    ("五和",         None,       None,       "深圳"),
    ("白坭坑",       22.655000, 114.145000, "深圳"),
    ("大运",         None,       None,       "深圳"),
    ("坪山高铁站",   None,       None,       "深圳"),
    ("聚龙",         22.710000, 114.360000, "深圳"),
]
SD2 = [
    ("聚龙",         22.710000, 114.360000, "深圳"),
    ("龙盛五路",     22.740000, 114.420000, "惠州"),
    ("大亚湾",       22.760000, 114.530000, "惠州"),
]
# ------------------------------------------------------------- 深惠城际
SH = [
    ("前保",         22.520000, 113.885000, "深圳"),
    ("怡海",         22.528000, 113.918000, "深圳"),
    ("鲤鱼门",       None,       None,       "深圳"),
    ("西丽",         None,       None,       "深圳"),
    ("深圳北站",     None,       None,       "深圳"),
    ("五和",         None,       None,       "深圳"),
    ("平湖",         None,       None,       "深圳"),
    ("凤岗",         22.752000, 114.140000, "东莞"),
    ("大运北",       22.725000, 114.205000, "深圳"),
    ("龙城广场",     None,       None,       "深圳"),
    ("坪地",         22.760000, 114.300000, "深圳"),
]
# ------------------------------------------------------- 深广中轴城际（规划）
ZZ = [
    ("皇岗口岸",     None,       None,       "深圳"),
    ("岗厦北",       None,       None,       "深圳"),
    ("民乐",         None,       None,       "深圳"),
    ("五和",         None,       None,       "深圳"),
    ("岗头西",       22.660000, 114.055000, "深圳"),
    ("观湖",         22.700000, 114.060000, "深圳"),
    ("九龙山",       22.720000, 113.995000, "深圳"),
    ("光明科学城",   22.755000, 113.935000, "深圳"),
    ("松山湖南",     22.905000, 113.895000, "东莞"),
    ("松山湖",       None,       None,       "东莞"),   # 与东莞 1 号线同站
]

LINES = {
    "SS": dict(name="穗深城际", stations=SS, length=None, color="#6E4B9E",
               maxspeed=200, formation=["8CRH6"], future=False, status="运营",
               open="2019-12-15", hours=("06:00", "23:00"), headway=1800),
    "SSJQ": dict(name="穗深城际机前段", stations=SSJQ, length=15.15, color="#6E4B9E",
                 maxspeed=160, formation=["8CRH6"], future=True, status="在建",
                 open="2026-12-28", hours=("06:00", "23:00"), headway=1800),
    "SD": dict(name="深大城际", stations=SD, length=69.2, color="#E4572E",
               maxspeed=160, formation=["8CRH6"], future=True, status="在建",
               open="2027-12-28", hours=("06:00", "23:00"), headway=1800),
    "SD2": dict(name="深大城际大亚湾段", stations=SD2, length=17.7, color="#E4572E",
                maxspeed=160, formation=["8CRH6"], future=True, status="规划",
                open="2030-12-28", hours=("06:00", "23:00"), headway=3600),
    "SH": dict(name="深惠城际", stations=SH, length=58.9, color="#00A0A0",
               maxspeed=160, formation=["8CRH6"], future=True, status="在建",
               open="2027-12-28", hours=("06:00", "23:00"), headway=1800),
    "ZZ": dict(name="深广中轴城际", stations=ZZ, length=44.0, color="#7A4EA0",
               maxspeed=160, formation=["8CRH6"], future=True, status="规划",
               open="2032-12-28", hours=("06:00", "23:00"), headway=1800),
}
ORDER = ["SS", "SSJQ", "SD", "SD2", "SH", "ZZ"]
CITIES = ("深圳", "东莞", "惠州")


def dist_km(a, b):
    dx = (a[1] - b[1]) * 111320.0 * math.cos(math.radians((a[0] + b[0]) / 2))
    dy = (a[0] - b[0]) * 110574.0
    return math.hypot(dx, dy) / 1000.0


def scaled_next(sts, official_km):
    raw = [dist_km(sts[i], sts[i + 1]) for i in range(len(sts) - 1)]
    if official_km is None:
        return [round(d, 2) for d in raw]
    k = official_km / sum(raw)
    out = [round(d * k, 2) for d in raw]
    out[-1] = round(out[-1] + (official_km - sum(out)), 2)
    return out


def main():
    with io.open(JSON_PATH, encoding="utf-8") as fp:
        data = json.load(fp)

    # ---- 0) 跨城重名消歧：`站名 (城市)`（metro-lang v2 规范） ----
    # 例：深圳 14 号线已有「沙田」，穗深城际东莞沙田镇是完全不同的地方，必须区分。
    existing = {s["name"]: s for s in data["stations"]}
    for cfg in LINES.values():
        fixed = []
        for name, lat, lon, city in cfg["stations"]:
            rec = existing.get(name)
            if rec and rec.get("city") and rec["city"] != city and lat is not None:
                fixed.append(("%s (%s)" % (name, city), lat, lon, city))
            elif rec and rec.get("city") and rec["city"] != city:
                raise SystemExit("跨城重名且需复用坐标，请显式给坐标：%s" % name)
            else:
                fixed.append((name, lat, lon, city))
        cfg["stations"] = fixed

    # ---- 1) 幂等清理 ----
    old_names = set()
    for lid in ORDER:
        old = data["lines"].pop(lid, None)
        if old:
            for d in old.get("direction") or []:
                old_names |= {s["name"] for s in d.get("station") or []}
        data["history"]["canon"].pop(lid, None)
        data["open_times"] = [x for x in data["open_times"] if x.get("line_id") != lid]
        data["headway_rules"] = [x for x in data["headway_rules"] if x.get("id") != lid]
    data["history"]["ops"] = [o for o in data["history"]["ops"] if o.get("line") not in LINES]
    data["transfers"] = [t for t in data["transfers"]
                         if not ({t.get("from"), t.get("to")} & set(LINES))]
    if old_names:
        used = set()
        for line in data["lines"].values():
            for d in line.get("direction") or []:
                used |= {s["name"] for s in d.get("station") or []}
        data["stations"] = [s for s in data["stations"]
                            if not (s["name"] in old_names and not s.get("lines")
                                    and s["name"] not in used)]

    # ---- 2) 站名 → 坐标；同城同名合并 ----
    by_name = {s["name"]: s for s in data["stations"]}
    coord = {}
    for cfg in LINES.values():
        for name, lat, lon, city in cfg["stations"]:
            if lat is None:
                rec = by_name.get(name)
                assert rec, "%s 需要复用坐标但站点表里没有" % name
                coord[name] = (rec["lat"], rec["lon"])
            else:
                coord[name] = (lat, lon)

    # ---- 3) 建线与方向 ----
    for lid in ORDER:
        cfg = LINES[lid]
        sts = cfg["stations"]
        coords = [coord[s[0]] for s in sts]
        nxt = scaled_next(coords, cfg["length"])

        def build(rev):
            idx = list(range(len(sts)))
            if rev:
                idx.reverse()
            body = []
            for pos, i in enumerate(idx):
                if pos == len(idx) - 1:
                    n = None
                else:
                    n = nxt[i - 1] if rev else nxt[i]
                body.append({"name": sts[i][0], "next": n,
                             "dwell_time": None, "city": sts[i][3]})
            return {
                "id": "%s_%d" % (lid, 1 if rev else 0),
                "start": sts[idx[0]][0], "end": sts[idx[-1]][0],
                "is_loop": False, "is_fast": False, "direction_type": "",
                "station": body, "routings": [], "express_stops": [],
                "is_future": cfg["future"], "is_future_removed": False,
                "connect_station": None, "via_directions": [],
            }

        data["lines"][lid] = {
            "name": cfg["name"], "english_name": None, "city": "",
            "color": cfg["color"], "open_year": int(cfg["open"][:4]),
            "maxspeed": cfg["maxspeed"], "formation": cfg["formation"],
            "power_kw": 0, "brake": 0, "special": False, "disabled": False,
            "pending": [], "image": "",
            "link": ["https://baike.baidu.com/item/%s" % cfg["name"]],
            "resource_links": [],
            "direction": [build(False), build(True)],
        }
        data["history"]["canon"][lid] = "%s_0" % lid

        if not cfg["future"]:
            data["history"]["ops"].append({
                "date": cfg["open"], "op": "open", "line": lid,
                "from": sts[0][0], "to": sts[-1][0]})
            st, en = cfg["hours"]
            data["open_times"].append({"line_id": lid, "start_time": st, "end_time": en})
            hw = cfg["headway"]
            data["headway_rules"].append({"id": lid, "periods": [
                {"from": st, "to": en, "seconds": hw,
                 "days": ["mon", "tue", "wed", "thu", "fri"]},
                {"from": st, "to": en, "seconds": hw, "days": ["sat", "sun"]},
            ]})

    # ---- 4) 站点表：补点位。同城同名已有站直接复用，不新建 ----
    for lid in ORDER:
        cfg = LINES[lid]
        for name, lat, lon, city in cfg["stations"]:
            rec = by_name.get(name)
            if rec is None:
                rec = {"name": name, "lon": lon, "lat": lat, "city": city,
                       "otherNames": [], "lines": [], "link": []}
                data["stations"].append(rec)
                by_name[name] = rec

    # 城际线路也要登记到所在站的 lines[]，否则 Android 侧「本站有哪些线」看不到城际
    for lid in ORDER:
        cfg = LINES[lid]
        sts = cfg["stations"]
        start, end = sts[0][0], sts[-1][0]
        for name, _la, _lo, _city in sts:
            rec = by_name[name]
            for a, b in ((start, end), (end, start)):
                if not any(x.get("id") == lid and x.get("start") == a
                           and x.get("end") == b for x in rec["lines"]):
                    rec["lines"].append({"id": lid, "start": a, "end": b})

    for c in ("东莞", "惠州"):
        if c not in data["other_cities"]:
            data["other_cities"].append(c)

    # ---- 5) 校验 ----
    for lid in ORDER:
        cfg = LINES[lid]
        ln = data["lines"][lid]
        for dr in ln["direction"]:
            assert len(dr["station"]) == len(cfg["stations"])
            assert dr["station"][-1]["next"] is None
            total = sum(s["next"] for s in dr["station"][:-1])
            if cfg["length"]:
                assert abs(total - cfg["length"]) < 0.06, (lid, total)
        total = sum(s["next"] for s in ln["direction"][0]["station"][:-1])
        print("%-4s %-14s %2d 站 %7.2f km  %s → %s%s"
              % (lid, ln["name"], len(cfg["stations"]), total,
                 ln["direction"][0]["start"], ln["direction"][0]["end"],
                 "  [%s]" % cfg["status"]))

    data["update_date"] = "2026-12-03"
    with io.open(JSON_PATH, "w", encoding="utf-8", newline="\n") as fp:
        fp.write(json.dumps(data, ensure_ascii=False, indent=2))
    print("\n已写回 %s" % JSON_PATH)
    return 0


if __name__ == "__main__":
    sys.exit(main())
