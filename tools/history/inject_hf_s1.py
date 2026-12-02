# -*- coding: utf-8 -*-
"""合肥 S1 线（新桥机场市域线）注入。

官方口径（2026-11-19 开通新闻 + 维基/百科）：
  - 全线 47.5 km / 14 站，寿县炎刘 → 五里墩，最高 120 km/h，市域 B 型 4 编组
  - 2026-11-19 开通合肥段：省中医院西区 → 新桥2号航站楼（10 站）
  - 未开通：寿县炎刘、寿县经开区、新桥1号航站楼（预计 2028）、五里墩（预计 2027）
  - 标志色「明茶褐」（官方未发布色号，取传统色近似 #9E8368）
  - 票价按现行里程计价（走全网 price 规则，无需 specialLines）
  - 换乘：合肥西站 ↔ 3 号线（既有）、五里墩 ↔ 2 号线（既有，同名站）

未开通站表达（北京福寿岭模式 + L6 市博物馆模式各取一半）：
  - stations[].lines[] 标 {id:"S1", start, end, status:"pending"}：
    Java 侧 isClosed 现在模式禁行起终点、未来模式放行，isFutureStation 排出活动站列表，
    buildDirectionDisplay 的「开往 X」胶囊自动回退到最后一个非暂缓站
  - history 加 station_status deferred op：历史时间轴画空心圆（车过不停桥接），
    check_cities 终态校验（每站 open 或 deferred）通过

顺带修复：L6「市博物馆」此前只靠 history deferred，stations[].lines 为空导致
现在模式仍可被规划到，同样补 pending 条目。
"""
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
MAP = os.path.join(ROOT, "app", "src", "main", "assets", "map", "合肥地铁.json")

FULL = ["寿县炎刘", "寿县经开区", "新桥1号航站楼", "新桥2号航站楼", "迎宾大道",
        "未来湖", "长兴湖", "未来大科学城", "岗集", "大杨", "庐州公园",
        "合肥西站", "省中医院西区", "五里墩"]
# 2026-11-19 开通区间（含两端）
LIVE_FROM, LIVE_TO = "省中医院西区", "新桥2号航站楼"
FUTURE = ["寿县炎刘", "寿县经开区", "新桥1号航站楼", "五里墩"]

# 新增站坐标（高德 POI；寿县两站为未开通站，取镇区/产业园锚点）
COORDS = {
    "寿县炎刘": (116.882744, 32.063300),      # 炎刘镇人民政府（炎刘镇区）
    "寿县经开区": (116.894283, 32.025242),    # 寿县蜀山现代产业园（原名蜀山产业园站）
    "新桥1号航站楼": (116.968032, 31.985495),
    "新桥2号航站楼": (116.973350, 31.979004),
    "迎宾大道": (116.981907, 31.970623),
    "未来湖": (117.014898, 31.982127),
    "长兴湖": (117.034953, 31.980711),
    "未来大科学城": (117.155688, 31.972971),
    "岗集": (117.189918, 31.944096),
    "大杨": (117.212862, 31.919712),
    "庐州公园": (117.223095, 31.890072),
    "省中医院西区": (117.241672, 31.863660),
}
EXISTING = {"合肥西站", "五里墩"}
OPEN_DATE = "2026-11-19"


def hav_km(a, b):
    """球面直线距离 km（简化平面近似即可，合肥纬度误差可忽略）。"""
    lon1, lat1 = a
    lon2, lat2 = b
    ml = 111.32 * math.cos(math.radians((lat1 + lat2) / 2))
    return math.sqrt(((lon1 - lon2) * ml) ** 2 + ((lat1 - lat2) * 110.57) ** 2)


def main():
    with open(MAP, encoding="utf-8") as f:
        data = json.load(f)

    stations = data["stations"]
    by_name = {s["name"]: s for s in stations}

    # ---- 前置校验 ----
    missing = [n for n in FULL if n not in by_name and n not in COORDS]
    if missing:
        sys.exit("缺坐标定义: %s" % missing)
    for n in EXISTING:
        if n not in by_name:
            sys.exit("既有站缺失: %s" % n)
    dup = [n for n in COORDS if n in by_name]
    if dup:
        sys.exit("新站与既有站重名: %s" % dup)
    if "S1" in data["lines"]:
        sys.exit("S1 已存在，勿重复注入")
    if "S1" in data["history"]["canon"]:
        sys.exit("canon 已有 S1")

    # ---- 距离（直线即官方里程口径，全程应 ≈ 47.5 km）----
    dist = {}
    total = 0.0
    coords_full = {}
    for n in FULL:
        if n in COORDS:
            coords_full[n] = COORDS[n]
        else:
            coords_full[n] = (by_name[n]["lon"], by_name[n]["lat"])
    for a, b in zip(FULL, FULL[1:]):
        d = hav_km(coords_full[a], coords_full[b])
        dist[(a, b)] = round(d, 6)
        dist[(b, a)] = round(d, 6)  # 反向方向取同一距离
        total += d
    print("区间距离:")
    for (a, b), d in dist.items():
        print("  %s → %s  %.2f km" % (a, b, d))
    print("全程 %.2f km（官方 47.5）" % total)
    if abs(total - 47.5) > 3.0:
        sys.exit("全程偏差过大，中止")

    # ---- 新增 stations ----
    for n in FULL:
        if n in EXISTING:
            continue
        lon, lat = COORDS[n]
        st = {"name": n, "lon": lon, "lat": lat, "city": "合肥",
              "otherNames": [], "lines": []}
        if n in FUTURE:
            st["lines"] = [
                {"id": "S1", "start": "寿县炎刘", "end": "五里墩", "status": "pending"},
                {"id": "S1", "start": "五里墩", "end": "寿县炎刘", "status": "pending"},
            ]
        stations.append(st)
    # 既有站补 pending：五里墩（S1 未开通端点）
    wl = by_name["五里墩"]
    wl.setdefault("lines", []).extend([
        {"id": "S1", "start": "寿县炎刘", "end": "五里墩", "status": "pending"},
        {"id": "S1", "start": "五里墩", "end": "寿县炎刘", "status": "pending"},
    ])
    # 修复：L6 市博物馆（此前只靠 history deferred，现在模式可被规划到）
    bwg = by_name.get("市博物馆")
    if bwg is not None and not any(
            e.get("id") == "L6" and e.get("status") == "pending" for e in bwg.get("lines", [])):
        bwg.setdefault("lines", []).extend([
            {"id": "L6", "start": "龙塘", "end": "青龙岗", "status": "pending"},
            {"id": "L6", "start": "青龙岗", "end": "龙塘", "status": "pending"},
        ])
        print("已补 市博物馆(L6) pending 条目")

    def mk_station(names):
        out = []
        for i, n in enumerate(names):
            nxt = dist[(names[i], names[i + 1])] if i < len(names) - 1 else None
            out.append({"name": n, "city": "合肥", "next": nxt, "dwell_time": None})
        return out

    dir0 = {"id": "S1_0", "start": "寿县炎刘", "end": "五里墩", "is_loop": False,
            "is_future": False, "direction_type": "",
            "station": mk_station(FULL), "routings": []}
    rev = list(reversed(FULL))
    dir1 = {"id": "S1_1", "start": "五里墩", "end": "寿县炎刘", "is_loop": False,
            "is_future": False, "direction_type": "",
            "station": mk_station(rev), "routings": []}

    data["lines"]["S1"] = {
        "name": "S1线",
        "color": "#9E8368",
        "city": "",
        "formation": ["4B"],
        "maxspeed": 120,
        "open_year": 2026,
        "power_kw": 0,
        "brake": 0,
        "link": ["https://baike.baidu.com/item/%E5%90%88%E8%82%A5%E8%BD%A8%E9%81%93%E4%BA%A4%E9%80%9AS1%E5%8F%B7%E7%BA%BF"],
        "image": "",
        "disabled": False,
        "special": False,
        "pending": [],
        "direction": [dir0, dir1],
    }

    # ---- 运营公司 ----
    for op in data["operator_companies"]:
        if op.get("Id") == "合肥_METRO" and "S1" not in op["Lines"]:
            op["Lines"].append("S1")

    # ---- history：canon + ops（按日期追加尾部，2026-11-19 晚于现有末档）----
    data["history"]["canon"]["S1"] = "S1_0"
    ops = data["history"]["ops"]
    ops.append({"date": OPEN_DATE, "op": "create", "line": "S1",
                "from": LIVE_FROM, "to": LIVE_TO})
    for n in FUTURE:  # 同日保持 create → station_status 顺序
        ops.append({"date": OPEN_DATE, "op": "station_status", "line": "S1",
                    "station": n, "status": "deferred"})
    dates = [o["date"] for o in ops]
    if dates != sorted(dates):
        sys.exit("ops 日期乱序")

    data["update_date"] = "2026-12-02"

    # ---- 写盘（保持紧凑单行风格）----
    out = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    with open(MAP, "w", encoding="utf-8", newline="\n") as f:
        f.write(out)
    print("写盘完成: %d 站, %d 线, ops %d 条"
          % (len(stations), len(data["lines"]), len(ops)))


if __name__ == "__main__":
    main()
