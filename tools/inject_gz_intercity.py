# -*- coding: utf-8 -*-
"""广州地铁.json 注入城际铁路（运营 + 在建）。

加入的线路：
  DH    广州东环城际（2025-09-29 开通，花都/广州北站—番禺/广州南站，77.7 km）
  SSGZ  穗深城际广州段（2019-12-15 开通，广州东站—新塘南；东莞—深圳段在深圳文件）
  GQ    广清城际（2020-11-30 开通，广州北站—清远，38.2 km）
  GFZ   广佛肇城际（2016-03-30 开通，广州火车站—三水北）
  FD    佛莞城际（2025 年开通，广州南站—东莞西站）
  GH    广花城际（在建，广州东站—花城街）
  FB    芳白城际（在建，芳村—机场北(T2)）
  GFXH  广佛西环城际（在建，狮山东—神山北，47 km）

站名口径（同 metro-lang v2）：城际站与地铁站同名即合并成同一站，自动产生换乘边。
所以这里刻意把城际站名写成**地铁侧的名字**：
  花都→广州北站、白云机场北→机场北(T2)、白云机场南→机场南(T1)、
  白云机场东→机场东(T3)、大石东→大石、番禺→广州南站、白云站→广州白云站、
  广州站→广州火车站。
「北滘」「龙江」「狮山东」等城际独有站新建，坐标按站位近似给出。

幂等：按线 id 先删后建；只清自己建的、没有 lines 记录的站。
"""

import io
import json
import math
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
JSON_PATH = os.path.join(ROOT, "app", "src", "main", "assets", "map", "广州地铁.json")

# (站名, 纬度, 经度, 城市)；纬度 None = 复用站点表同名站坐标
DH = [   # 广州东环城际
    ("广州北站",     None,       None,       "广州"),
    ("花城街",       None,       None,       "广州"),
    ("花山镇",       23.440000, 113.280000, "广州"),
    ("机场北(T2)",   None,       None,       "广州"),
    ("机场南(T1)",   None,       None,       "广州"),
    ("机场东(T3)",   None,       None,       "广州"),
    ("竹料",         None,       None,       "广州"),
    ("帽峰山",       23.320000, 113.420000, "广州"),
    ("大源",         None,       None,       "广州"),
    ("龙洞",         None,       None,       "广州"),
    ("岑村",         23.155000, 113.375000, "广州"),
    ("科韵路",       None,       None,       "广州"),
    ("琶洲",         None,       None,       "广州"),
    ("广州大学城",   23.048000, 113.395000, "广州"),
    ("大石",         None,       None,       "广州"),
    ("广州南站",     None,       None,       "广州"),
]
SSGZ = [  # 穗深城际广州段
    ("广州东站",     None,       None,       "广州"),
    ("石牌",         23.135000, 113.335000, "广州"),
    ("天河东",       23.150000, 113.390000, "广州"),
    ("奥体中心",     23.140000, 113.405000, "广州"),
    ("新塘南",       23.130000, 113.600000, "广州"),
]
GQ = [   # 广清城际
    ("广州北站",     None,       None,       "广州"),
    ("乐同",         23.420000, 113.220000, "广州"),
    ("狮岭",         23.480000, 113.150000, "广州"),
    ("银盏",         23.550000, 113.100000, "清远"),
    ("龙塘",         23.600000, 113.070000, "清远"),
    ("清远",         23.680000, 113.050000, "清远"),
]
GFZ = [  # 广佛肇城际（广州视角取到三水北）
    ("广州火车站",   None,       None,       "广州"),
    ("佛山西站",     23.080000, 113.020000, "佛山"),
    ("狮山北",       None,       None,       "佛山"),
    ("三水北",       23.200000, 112.900000, "佛山"),
]
FD = [   # 佛莞城际
    ("广州南站",     None,       None,       "广州"),
    ("陈村",         None,       None,       "广州"),
    ("北滘",         22.930000, 113.220000, "佛山"),
    ("伦教",         None,       None,       "广州"),
    ("龙江",         22.870000, 113.090000, "佛山"),
    ("东莞西站",     23.012457, 113.622502, "东莞"),
]
GH = [   # 广花城际（在建）
    ("广州东站",     None,       None,       "广州"),
    ("京溪路",       None,       None,       "广州"),
    ("白云东平",     None,       None,       "广州"),
    ("白云城市中心", None,       None,       "广州"),
    ("方石",         None,       None,       "广州"),
    ("凤凰南路",     None,       None,       "广州"),
    ("马鞍山公园",   None,       None,       "广州"),
    ("花城街",       None,       None,       "广州"),
]
FB = [   # 芳白城际（在建）
    ("芳村",         None,       None,       "广州"),
    ("彩虹桥",       None,       None,       "广州"),
    ("广州火车站",   None,       None,       "广州"),
    ("广州白云站",   None,       None,       "广州"),
    ("夏茅",         None,       None,       "广州"),
    ("白云城市中心", None,       None,       "广州"),
    ("方石",         None,       None,       "广州"),
    ("人和",         None,       None,       "广州"),
    ("机场东(T3)",   None,       None,       "广州"),
    ("机场南(T1)",   None,       None,       "广州"),
    ("机场北(T2)",   None,       None,       "广州"),
]
GFXH = [  # 广佛西环城际（在建）
    ("狮山东",       23.130000, 113.000000, "佛山"),
    ("大榄",         23.350000, 113.020000, "佛山"),
    ("官窑南",       23.380000, 113.050000, "佛山"),
    ("和桂",         23.300000, 113.100000, "佛山"),
    ("炭步",         23.350000, 113.150000, "广州"),
    ("花都港",       23.380000, 113.200000, "广州"),
    ("神山北",       23.300000, 113.220000, "广州"),
]

LINES = {
    "DH": dict(name="广州东环城际", stations=DH, length=77.7, color="#F0A202",
               maxspeed=160, formation=["8CRH6"], future=False, status="运营",
               open="2025-09-29", hours=("06:00", "23:30"), headway=1800),
    "SSGZ": dict(name="穗深城际", stations=SSGZ, length=30.0, color="#6E4B9E",
                 maxspeed=200, formation=["8CRH6"], future=False, status="运营",
                 open="2019-12-15", hours=("06:00", "23:00"), headway=1800),
    "GQ": dict(name="广清城际", stations=GQ, length=38.2, color="#2E86AB",
               maxspeed=200, formation=["8CRH6"], future=False, status="运营",
               open="2020-11-30", hours=("06:00", "23:00"), headway=1800),
    "GFZ": dict(name="广佛肇城际", stations=GFZ, length=None, color="#4C956C",
                maxspeed=200, formation=["8CRH6"], future=False, status="运营",
                open="2016-03-30", hours=("06:00", "23:00"), headway=1800),
    "FD": dict(name="佛莞城际", stations=FD, length=36.7, color="#D1495B",
               maxspeed=200, formation=["8CRH6"], future=False, status="运营",
               open="2025-01-10", hours=("06:00", "23:00"), headway=1800),
    "GH": dict(name="广花城际", stations=GH, length=39.6, color="#EDAE49",
               maxspeed=160, formation=["8CRH6"], future=True, status="在建",
               open="2027-12-28", hours=("06:00", "23:00"), headway=1800),
    "FB": dict(name="芳白城际", stations=FB, length=41.4, color="#9B5DE5",
               maxspeed=160, formation=["8CRH6"], future=True, status="在建",
               open="2028-12-28", hours=("06:00", "23:00"), headway=1800),
    "GFXH": dict(name="广佛西环城际", stations=GFXH, length=47.0, color="#118AB2",
                 maxspeed=160, formation=["8CRH6"], future=True, status="在建",
                 open="2026-12-28", hours=("06:00", "23:00"), headway=1800),
}
ORDER = ["DH", "SSGZ", "GQ", "GFZ", "FD", "GH", "FB", "GFXH"]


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

    # 0) 跨城重名消歧 `站名 (城市)`；同城同名留给后面合并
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

    # 1) 幂等清理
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

    # 2) 坐标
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

    # 3) 建线与方向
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
            hw = cfg["headway"]
            data["open_times"].append({"line_id": lid, "start_time": st, "end_time": en})
            data["headway_rules"].append({"id": lid, "periods": [
                {"from": st, "to": en, "seconds": hw,
                 "days": ["mon", "tue", "wed", "thu", "fri"]},
                {"from": st, "to": en, "seconds": hw, "days": ["sat", "sun"]},
            ]})

    # 4) 站点表 & lines 登记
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

    for c in ("佛山", "清远", "东莞"):
        if c not in data["other_cities"]:
            data["other_cities"].append(c)

    # 5) 校验
    for lid in ORDER:
        cfg = LINES[lid]
        ln = data["lines"][lid]
        for dr in ln["direction"]:
            assert dr["station"][-1]["next"] is None, (lid, dr["id"])
            total = sum(s["next"] for s in dr["station"][:-1])
            if cfg["length"]:
                assert abs(total - cfg["length"]) < 0.06, (lid, total)
        total = sum(s["next"] for s in ln["direction"][0]["station"][:-1])
        print("%-5s %-12s %2d 站 %7.2f km  %s → %s  [%s]"
              % (lid, ln["name"], len(cfg["stations"]), total,
                 ln["direction"][0]["start"], ln["direction"][0]["end"], cfg["status"]))

    data["update_date"] = "2026-12-03"
    with io.open(JSON_PATH, "w", encoding="utf-8", newline="\n") as fp:
        fp.write(json.dumps(data, ensure_ascii=False, indent=2))
    print("\n已写回 %s" % JSON_PATH)
    return 0


if __name__ == "__main__":
    sys.exit(main())
