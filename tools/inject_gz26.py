# -*- coding: utf-8 -*-
"""注入广州地铁 26 号线（规划线，全线 is_future）。

线路口径：
  · 太和 → 马岗，70.8 km（广州 59.5 + 佛山 11.3），据《广州市轨道交通线网规划
    (2018-2035)》与《佛山市城市轨道交通线网规划修编(2024)》。
  · 与 3 号线大致平行，承担广州大道走廊分流，设计时速 160。
  · 目前仍是规划阶段（尚未进四期批复），所以整条线 is_future=True，
    「现在模式」完全不出现，「未来模式」才参与规划。

坐标口径（重要）：
  · 与既有线换乘的站（太和/同和/京溪路/沙河/杨箕东/五羊邨/客村/上涌/钟村/
    市广路/德胜西路）**直接复用 stations[] 里的真实坐标**，名字相同即自动生成换乘边，
    不需要写 transfers —— 这是 metro-lang v2 规范里「同城同名即同站」的口径。
  · 其余站是规划暂定站位，OSM 上没有实体，按走廊（大源北路→沙太路→广州大道→
    105 国道→西环路）锚点插值给出近似坐标，误差百米级；对规划线足够，
    真要精确站位得等开工后的施工图。
  · 站间里程按直线距离等比缩放到官方 70.8 km，`next` 之和 = 官方全长。

幂等：先删掉 G26 与它独占的站点再重建。
"""

import io
import json
import math
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
JSON_PATH = os.path.join(ROOT, "app", "src", "main", "assets", "map", "广州地铁.json")

LID = "G26"
NAME = "26号线"
CITY = "广州"
LENGTH = 70.8          # 官方全长（含佛山段 11.3）
OPEN_YEAR = 2031
COLOR = "#7B4E9E"

# (站名, 纬度, 经度, 城市)。坐标为 None 表示复用 stations[] 里已有的真实坐标。
STATIONS = [
    ("太和",         None,          None,          "广州"),
    ("太和南",       23.288500, 113.339500, "广州"),
    ("上南村",       23.272000, 113.336000, "广州"),
    ("大源",         23.250000, 113.333000, "广州"),
    ("南湖",         23.223000, 113.330000, "广州"),
    ("同和",         None,          None,          "广州"),
    ("京溪路",       None,          None,          "广州"),
    ("沙太南路",     23.164000, 113.314000, "广州"),
    ("沙河",         None,          None,          "广州"),
    ("杨箕东",       None,          None,          "广州"),
    ("五羊邨",       None,          None,          "广州"),
    ("广州大桥北",   23.109500, 113.313500, "广州"),
    ("广州大桥南",   23.102500, 113.316000, "广州"),
    ("客村",         None,          None,          "广州"),
    ("海珠区政府",   23.080000, 113.315500, "广州"),
    ("上涌",         None,          None,          "广州"),
    ("振海路",       23.064000, 113.313000, "广州"),
    ("环岛路",       23.043000, 113.305000, "广州"),
    ("如意路",       23.021000, 113.298000, "广州"),
    ("上漖",         23.006000, 113.291000, "广州"),
    ("北联",         22.996000, 113.298000, "广州"),
    ("群贤路",       22.985000, 113.303000, "广州"),
    ("野生动物世界", 22.992500, 113.319500, "广州"),
    ("钟村",         None,          None,          "广州"),
    ("市广路",       None,          None,          "广州"),
    ("福龙路",       22.956000, 113.330000, "广州"),
    ("沙湾镇",       22.913000, 113.330000, "广州"),
    ("榄核",         22.840000, 113.312000, "广州"),
    ("顺德学院",     22.818000, 113.282000, "佛山"),   # 换佛山3号线/广珠城际
    ("德胜新城",     22.800000, 113.262000, "佛山"),
    ("德胜西路",     None,          None,          "佛山"),   # 换佛山11号线
    ("马岗",         22.775000, 113.254000, "佛山"),   # 换佛山17号线
]


def dist_km(a, b):
    dx = (a[1] - b[1]) * 111320.0 * math.cos(math.radians((a[0] + b[0]) / 2))
    dy = (a[0] - b[0]) * 110574.0
    return math.hypot(dx, dy) / 1000.0


def main():
    with io.open(JSON_PATH, encoding="utf-8") as fp:
        data = json.load(fp)

    # 1) 幂等清理：只清上一次自己建的站（按旧 G26 方向里的站名），别碰既有站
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
    if old_names:
        data["stations"] = [s for s in data["stations"]
                            if not (s["name"] in old_names and not s.get("lines"))]

    # 2) 站名 → 坐标（同城同名优先复用既有站）
    by_key = {(s.get("city"), s["name"]): s for s in data["stations"]}
    by_name = {}
    for s in data["stations"]:
        by_name.setdefault(s["name"], s)

    coords = []
    for name, lat, lon, city in STATIONS:
        if lat is None:
            rec = by_key.get((city, name)) or by_name.get(name)
            assert rec is not None, "缺失坐标且站表里没有：%s" % name
            coords.append((rec["lat"], rec["lon"]))
            if (city, name) not in by_key:
                # 复用到的站属于别的城市（如德胜西路在佛山），跟着它的城市走
                pass
        else:
            coords.append((lat, lon))

    # 3) 站间里程：直线距离等比缩放到官方全长
    raw = [dist_km(coords[i], coords[i + 1]) for i in range(len(coords) - 1)]
    k = LENGTH / sum(raw)
    nxt = [round(d * k, 3) for d in raw]
    nxt[-1] = round(nxt[-1] + (LENGTH - sum(nxt)), 3)

    # 4) 方向（正向 + 反向），全线 future
    def build(rev):
        idx = list(range(len(STATIONS)))
        if rev:
            idx.reverse()
        body = []
        for pos, i in enumerate(idx):
            name, _lat, _lon, city = STATIONS[i]
            body.append({
                "name": name,
                "next": None if pos == len(idx) - 1 else (nxt[i] if not rev else nxt[i - 1]),
                "dwell_time": None,
                "city": city,
            })
        return {
            "id": "%s_%d" % (LID, 1 if rev else 0),
            "start": STATIONS[idx[0]][0], "end": STATIONS[idx[-1]][0],
            "is_loop": False, "is_fast": False, "direction_type": "",
            "station": body,
            "routings": [], "express_stops": [],
            "is_future": True, "is_future_removed": False,
            "connect_station": None, "via_directions": [],
        }

    data["lines"][LID] = {
        "name": NAME, "english_name": None, "city": "", "color": COLOR,
        "open_year": OPEN_YEAR, "maxspeed": 160, "formation": ["8D"],
        "power_kw": 0, "brake": 0, "special": False, "disabled": False,
        "pending": [], "image": "",
        "link": ["https://baike.baidu.com/item/%E5%B9%BF%E5%B7%9E%E5%9C%B0%E9%93%8126%E5%8F%B7%E7%BA%BF"],
        "resource_links": [],
        "direction": [build(False), build(True)],
    }
    data["history"]["canon"][LID] = "%s_0" % LID

    # 5) 站点表：补坐标（规划线也要点位，否则地图画不出来）
    for i, (name, lat, lon, city) in enumerate(STATIONS):
        if lat is None:
            continue
        rec = by_key.get((city, name))
        if rec is None:
            rec = {"name": name, "lon": lon, "lat": lat, "city": city,
                   "otherNames": [], "lines": [], "link": []}
            data["stations"].append(rec)
            by_key[(city, name)] = rec

    if "佛山" not in data["other_cities"]:
        data["other_cities"].append("佛山")

    # 6) 校验
    dr = data["lines"][LID]["direction"][0]
    assert len(dr["station"]) == len(STATIONS)
    total = sum(s["next"] for s in dr["station"][:-1])
    assert abs(total - LENGTH) < 0.05, total
    names = {s["name"] for s in data["stations"]}
    missing = [s[0] for s in STATIONS if s[0] not in names]
    assert not missing, "站点表缺：%s" % missing
    print("%s %s  %d 站  %.2f km（官方 %.1f）  %s → %s"
          % (LID, NAME, len(STATIONS), total, LENGTH, dr["start"], dr["end"]))
    reused = [s[0] for s in STATIONS if s[1] is None]
    print("复用既有站坐标 %d 个：%s" % (len(reused), "、".join(reused)))
    print("近似插值站 %d 个" % (len(STATIONS) - len(reused)))

    data["update_date"] = "2026-12-03"
    with io.open(JSON_PATH, "w", encoding="utf-8", newline="\n") as fp:
        fp.write(json.dumps(data, ensure_ascii=False, indent=2))
    print("\n已写回 %s" % JSON_PATH)
    return 0


if __name__ == "__main__":
    sys.exit(main())
