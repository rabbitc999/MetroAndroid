# -*- coding: utf-8 -*-
"""上海地铁.json 注入金山铁路（市域铁路，用户口径「特殊的金山铁路」）。

金山铁路（原金山支线改造）：
  · 上海南站 → 金山卫，56.4 km，9 站，2012-09-28 开通，设计 160 km/h
  · 上海第一条市域铁路，公交化运营（刷交通卡、不对号），但走**独立票价**：
    起步 3 元，全程 10 元，跟地铁的里程阶梯不是一套
  · 所以这里既写 `specialLines`（票价按市域铁路费率分段），
    也让它在现在模式就出现（真实运营线路，不是规划）

站名口径：上海南站 / 莘庄 与地铁同名 → 合并成同一站，自动生成换乘；
其余 7 站新建（坐标按既有铁路站位给近似值）。

幂等：先删后建；只清自己建的、没有 lines 记录的站。
"""

import io
import json
import math
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
JSON_PATH = os.path.join(ROOT, "app", "src", "main", "assets", "map", "上海地铁.json")

LID = "JSR"
NAME = "金山铁路"
LENGTH = 56.4

# (站名, 纬度, 经度)；纬度 None = 复用站点表同名站
STATIONS = [
    ("上海南站", None,       None),
    ("莘庄",     None,       None),
    ("春申",     31.095000, 121.372000),
    ("新桥",     31.055000, 121.292000),
    ("车墩",     31.012000, 121.288000),
    ("叶榭",     30.942000, 121.312000),
    ("亭林",     30.882000, 121.322000),
    ("金山园区", 30.790000, 121.342000),
    ("金山卫",   30.735000, 121.338000),
]

# 独立票价（市域铁路费率，不是上海地铁的里程阶梯）
FARE_SEGMENTS = [
    {"rangeStart": 0.0, "rangeEnd": 10.0, "fare": 3},
    {"rangeStart": 10.0, "rangeEnd": 20.0, "fare": 5},
    {"rangeStart": 20.0, "rangeEnd": 30.0, "fare": 6},
    {"rangeStart": 30.0, "rangeEnd": 40.0, "fare": 8},
    {"rangeStart": 40.0, "rangeEnd": 60.0, "fare": 10},
]


def dist_km(a, b):
    dx = (a[1] - b[1]) * 111320.0 * math.cos(math.radians((a[0] + b[0]) / 2))
    dy = (a[0] - b[0]) * 110574.0
    return math.hypot(dx, dy) / 1000.0


def main():
    with io.open(JSON_PATH, encoding="utf-8") as fp:
        data = json.load(fp)

    # 1) 幂等清理
    old = data["lines"].pop(LID, None)
    old_names = set()
    if old:
        for d in old.get("direction") or []:
            old_names |= {s["name"] for s in d.get("station") or []}
    data["history"]["canon"].pop(LID, None)
    data["history"]["ops"] = [o for o in data["history"]["ops"] if o.get("line") != LID]
    data["open_times"] = [x for x in data["open_times"] if x.get("line_id") != LID]
    data["headway_rules"] = [x for x in data["headway_rules"] if x.get("id") != LID]
    data["transfers"] = [t for t in data["transfers"]
                         if LID not in (t.get("from"), t.get("to"))]
    data["price"]["specialLines"] = [r for r in data["price"].get("specialLines") or []
                                     if r.get("line") != LID]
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
    coords = []
    for name, lat, lon in STATIONS:
        if lat is None:
            rec = by_name.get(name)
            assert rec, "%s 需复用坐标但站点表没有" % name
            coords.append((rec["lat"], rec["lon"]))
        else:
            coords.append((lat, lon))

    # 3) 里程：直线距离缩放到官方 56.4 km
    raw = [dist_km(coords[i], coords[i + 1]) for i in range(len(coords) - 1)]
    k = LENGTH / sum(raw)
    nxt = [round(d * k, 2) for d in raw]
    nxt[-1] = round(nxt[-1] + (LENGTH - sum(nxt)), 2)

    def build(rev):
        idx = list(range(len(STATIONS)))
        if rev:
            idx.reverse()
        body = []
        for pos, i in enumerate(idx):
            n = None if pos == len(idx) - 1 else (nxt[i - 1] if rev else nxt[i])
            body.append({"name": STATIONS[i][0], "next": n,
                         "dwell_time": None, "city": "上海"})
        return {
            "id": "%s_%d" % (LID, 1 if rev else 0),
            "start": STATIONS[idx[0]][0], "end": STATIONS[idx[-1]][0],
            "is_loop": False, "is_fast": False, "direction_type": "",
            "station": body, "routings": [], "express_stops": [],
            "is_future": False, "is_future_removed": False,
            "connect_station": None, "via_directions": [],
        }

    data["lines"][LID] = {
        "name": NAME, "english_name": "Jinshan Railway", "city": "",
        "color": "#00843D", "open_year": 2012, "maxspeed": 160,
        "formation": ["8CRH6"], "power_kw": 0, "brake": 0,
        "special": True, "disabled": False, "pending": [], "image": "",
        "link": ["https://baike.baidu.com/item/%E9%87%91%E5%B1%B1%E9%93%81%E8%B7%AF"],
        "resource_links": [],
        "direction": [build(False), build(True)],
    }
    data["history"]["canon"][LID] = "%s_0" % LID
    data["history"]["ops"].append({"date": "2012-09-28", "op": "open", "line": LID,
                                   "from": STATIONS[0][0], "to": STATIONS[-1][0]})
    data["open_times"].append({"line_id": LID, "start_time": "06:00", "end_time": "22:00"})
    data["headway_rules"].append({"id": LID, "periods": [
        {"from": "06:00", "to": "09:00", "seconds": 1800,
         "days": ["mon", "tue", "wed", "thu", "fri"]},
        {"from": "09:00", "to": "17:00", "seconds": 3600,
         "days": ["mon", "tue", "wed", "thu", "fri"]},
        {"from": "17:00", "to": "19:30", "seconds": 1800,
         "days": ["mon", "tue", "wed", "thu", "fri"]},
        {"from": "19:30", "to": "22:00", "seconds": 3600,
         "days": ["mon", "tue", "wed", "thu", "fri"]},
        {"from": "06:00", "to": "22:00", "seconds": 3600, "days": ["sat", "sun"]},
    ]})
    data["price"].setdefault("specialLines", []).append({
        "line": LID, "all": False, "defaultFare": 3, "segments": FARE_SEGMENTS})

    # 4) 站点表 + lines 登记
    start, end = STATIONS[0][0], STATIONS[-1][0]
    for name, lat, lon in STATIONS:
        rec = by_name.get(name)
        if rec is None:
            rec = {"name": name, "lon": lon, "lat": lat, "city": "上海",
                   "otherNames": [], "lines": [], "link": []}
            data["stations"].append(rec)
            by_name[name] = rec
        for a, b in ((start, end), (end, start)):
            if not any(x.get("id") == LID and x.get("start") == a
                       and x.get("end") == b for x in rec["lines"]):
                rec["lines"].append({"id": LID, "start": a, "end": b})

    # 5) 校验
    dr = data["lines"][LID]["direction"][0]
    total = sum(s["next"] for s in dr["station"][:-1])
    assert abs(total - LENGTH) < 0.05, total
    assert dr["station"][-1]["next"] is None
    print("%s %s  %d 站  %.2f km（官方 %.1f）  %s → %s"
          % (LID, NAME, len(STATIONS), total, LENGTH, dr["start"], dr["end"]))
    print("复用既有站：上海南站、莘庄；票价：起步 3 元 / 全程 10 元（独立于地铁阶梯）")

    data["update_date"] = "2026-12-03"
    with io.open(JSON_PATH, "w", encoding="utf-8", newline="\n") as fp:
        fp.write(json.dumps(data, ensure_ascii=False, indent=2))
    print("\n已写回 %s" % JSON_PATH)
    return 0


if __name__ == "__main__":
    sys.exit(main())
