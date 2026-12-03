# -*- coding: utf-8 -*-
"""北京地铁.json 注入市郊铁路与城际（用户口径：市郊铁路 S 系 + 怀兴城际 + 京雄 R1）。

加入的线路（口径来自北京市交通委 2026-06 的运营信息）：
  S2    S2 线（延庆线）      南口—延庆（沙城）   78.3 km  5 站  运营
        ⚠ 2025-10-25 因东北环线建设，黄土店站停运，运营区段改为南口—延庆
  FZX   城市副中心线         良乡—乔庄东       63.7 km  9 站  运营
  HMX   怀柔—密云线          北京北—古北口     144.6 km 7 站  运营
  TMX   通密线               通州西—密云北      83.4 km  5 站  运营（主线，支线到怀柔北省略）
  HXX   怀兴城际             怀柔南—大兴机场    96.0 km  6 站  在建
  R1    京雄城际 R1（机场快线）大兴机场—雄安     85.8 km  4 站  在建

站名口径：与地铁站同名就合并（北京西站 / 北京站 / 清河站 / 顺义 / 大兴机场 / 西直门…），
自动生成换乘边；市郊铁路站与地铁站不同址的（北京北 vs 西直门、北京东 vs 大望路、
通州西 vs 通州北关）保持**不同站名**，宁可不换乘也不误连。

⚠ 底图 bbox 目前只到 lat 40.25 / lon 115.96~117.10（见 basemap），
   所以延庆、八达岭、雁栖湖、密云北、古北口、雄安这些站在地图上会画不出背景。
   数据（里程/时间/规划）是对的，等底图扩容后才看得全，已在 AGENTS.md 记为遗留。

幂等：按线 id 先删后建；只清自己建的、没有 lines 记录的站。
"""

import io
import json
import math
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
JSON_PATH = os.path.join(ROOT, "app", "src", "main", "assets", "map", "北京地铁.json")

# (站名, 纬度, 经度, 城市)；纬度 None = 复用站点表同名站
S2 = [
    ("南口",     40.220000, 116.130000, "北京"),
    ("八达岭",   40.355000, 116.005000, "北京"),
    ("延庆",     40.455000, 115.975000, "北京"),
    ("康庄",     40.425000, 115.900000, "北京"),
    ("沙城",     40.440000, 115.520000, "河北"),
]
FZX = [
    ("良乡",     39.725000, 116.133000, "北京"),
    ("房山东",   39.730000, 116.190000, "北京"),
    ("后吕村",   39.790000, 116.250000, "北京"),
    ("衙门口东", 39.885000, 116.235000, "北京"),
    ("北京西站", None,       None,       "北京"),
    ("北京站",   None,       None,       "北京"),
    ("北京东",   39.906000, 116.477000, "北京"),
    ("中仓",     39.900000, 116.630000, "北京"),
    ("乔庄东",   39.895000, 116.690000, "北京"),
]
HMX = [
    ("北京北",   39.945000, 116.348000, "北京"),
    ("清河站",   None,       None,       "北京"),
    ("昌平北",   40.220000, 116.220000, "北京"),
    ("雁栖湖",   40.400000, 116.660000, "北京"),
    ("怀柔北",   40.420000, 116.630000, "北京"),
    ("黑山寺",   40.520000, 116.750000, "北京"),
    ("古北口",   40.690000, 117.150000, "北京"),
]
TMX = [
    ("通州西",   39.890000, 116.660000, "北京"),
    ("顺义",     None,       None,       "北京"),
    ("牛栏山",   40.190000, 116.630000, "北京"),
    ("怀柔",     40.310000, 116.630000, "北京"),
    ("密云北",   40.380000, 116.850000, "北京"),
]
HXX = [
    ("怀柔南",     40.310000, 116.680000, "北京"),
    ("怀柔科学城", 40.360000, 116.670000, "北京"),
    ("顺义西",     40.140000, 116.610000, "北京"),
    ("城市副中心", 39.910000, 116.680000, "北京"),
    ("亦庄东",     39.790000, 116.550000, "北京"),
    ("大兴机场",   None,       None,       "北京"),
]
R1 = [
    ("大兴机场",  None,       None,       "北京"),
    ("永清",      39.320000, 116.500000, "河北"),
    ("霸州",      39.120000, 116.400000, "河北"),
    ("雄安",      39.040000, 115.980000, "河北"),
]

LINES = {
    "S2": dict(name="S2线", stations=S2, length=78.3, color="#6A8E3A",
               maxspeed=120, formation=["8NDJ3"], future=False, status="运营",
               open="2008-08-06", hours=("06:00", "22:00"), headway=7200),
    "FZX": dict(name="城市副中心线", stations=FZX, length=63.7, color="#C8102E",
                maxspeed=160, formation=["8CRH6"], future=False, status="运营",
                open="2017-12-31", hours=("06:00", "22:30"), headway=5400),
    "HMX": dict(name="怀柔—密云线", stations=HMX, length=144.6, color="#1F7A5C",
                maxspeed=160, formation=["8CRH6"], future=False, status="运营",
                open="2017-12-31", hours=("06:00", "21:30"), headway=5400),
    "TMX": dict(name="通密线", stations=TMX, length=83.4, color="#2C6E9B",
                maxspeed=120, formation=["8CRH6"], future=False, status="运营",
                open="2020-06-30", hours=("06:00", "21:00"), headway=10800),
    "HXX": dict(name="怀兴城际", stations=HXX, length=96.0, color="#8E44AD",
                maxspeed=200, formation=["8CRH6"], future=True, status="在建",
                open="2028-12-28", hours=("06:00", "23:00"), headway=1800),
    "R1": dict(name="京雄城际R1", stations=R1, length=85.8, color="#B03A2E",
               maxspeed=200, formation=["8CRH6"], future=True, status="在建",
               open="2027-12-28", hours=("06:00", "23:00"), headway=1800),
}
ORDER = ["S2", "FZX", "HMX", "TMX", "HXX", "R1"]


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

    existing = {s["name"]: s for s in data["stations"]}
    for cfg in LINES.values():
        fixed = []
        for name, lat, lon, city in cfg["stations"]:
            rec = existing.get(name)
            if rec and rec.get("city") and rec["city"] != city:
                if lat is None:
                    raise SystemExit("跨城重名且需复用坐标：%s" % name)
                fixed.append(("%s (%s)" % (name, city), lat, lon, city))
            else:
                fixed.append((name, lat, lon, city))
        cfg["stations"] = fixed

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

    by_name = {s["name"]: s for s in data["stations"]}
    coord = {}
    for cfg in LINES.values():
        for name, lat, lon, city in cfg["stations"]:
            if lat is None:
                rec = by_name.get(name)
                assert rec, "%s 需复用坐标但站点表没有" % name
                coord[name] = (rec["lat"], rec["lon"])
            else:
                coord[name] = (lat, lon)

    for lid in ORDER:
        cfg = LINES[lid]
        sts = cfg["stations"]
        nxt = scaled_next([coord[s[0]] for s in sts], cfg["length"])

        def build(rev):
            idx = list(range(len(sts)))
            if rev:
                idx.reverse()
            body = []
            for pos, i in enumerate(idx):
                n = None if pos == len(idx) - 1 else (nxt[i - 1] if rev else nxt[i])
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
            "link": ["https://jtw.beijing.gov.cn/sjtl/"],
            "resource_links": [],
            "direction": [build(False), build(True)],
        }
        data["history"]["canon"][lid] = "%s_0" % lid
        if not cfg["future"]:
            data["history"]["ops"].append({
                "date": cfg["open"], "op": "open", "line": lid,
                "from": sts[0][0], "to": sts[-1][0]})
            st, en = cfg["hours"]
            hw = cfg["headway"]
            data["open_times"].append({"line_id": lid, "start_time": st, "end_time": en})
            data["headway_rules"].append({"id": lid, "periods": [
                {"from": st, "to": en, "seconds": hw,
                 "days": ["mon", "tue", "wed", "thu", "fri"]},
                {"from": st, "to": en, "seconds": hw, "days": ["sat", "sun"]},
            ]})

    for lid in ORDER:
        cfg = LINES[lid]
        for name, lat, lon, city in cfg["stations"]:
            rec = by_name.get(name)
            if rec is None:
                rec = {"name": name, "lon": lon, "lat": lat, "city": city,
                       "otherNames": [], "lines": [], "link": []}
                data["stations"].append(rec)
                by_name[name] = rec
        start, end = cfg["stations"][0][0], cfg["stations"][-1][0]
        for name, _la, _lo, _city in cfg["stations"]:
            rec = by_name[name]
            for a, b in ((start, end), (end, start)):
                if not any(x.get("id") == lid and x.get("start") == a
                           and x.get("end") == b for x in rec["lines"]):
                    rec["lines"].append({"id": lid, "start": a, "end": b})

    if "河北" not in data["other_cities"]:
        data["other_cities"].append("河北")

    for lid in ORDER:
        cfg = LINES[lid]
        ln = data["lines"][lid]
        for dr in ln["direction"]:
            assert dr["station"][-1]["next"] is None
            total = sum(s["next"] for s in dr["station"][:-1])
            if cfg["length"]:
                assert abs(total - cfg["length"]) < 0.06, (lid, total)
        total = sum(s["next"] for s in ln["direction"][0]["station"][:-1])
        print("%-4s %-12s %2d 站 %7.2f km  %s → %s  [%s]"
              % (lid, ln["name"], len(cfg["stations"]), total,
                 ln["direction"][0]["start"], ln["direction"][0]["end"], cfg["status"]))

    data["update_date"] = "2026-12-03"
    with io.open(JSON_PATH, "w", encoding="utf-8", newline="\n") as fp:
        fp.write(json.dumps(data, ensure_ascii=False, indent=2))
    print("\n已写回 %s" % JSON_PATH)
    return 0


if __name__ == "__main__":
    sys.exit(main())
