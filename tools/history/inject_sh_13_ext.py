# -*- coding: utf-8 -*-
"""上海 13 号线西延伸（5 站）+ 东延伸（2 站）注入（S1/福寿岭 pending 模式）。

官方口径：西延伸 金运路→诸光路（纪翟路、芳乐路、季乐路、运乐路、诸光路，
终点换乘 17 号线国家会展中心站）；东延伸 张江路→丹桂路（高科中路、丹桂路）。
两段均未开通：方向写全序站（dirKey 起终点更新为诸光路/丹桂路），
stations[].lines 标 pending（现在模式禁行起终点、「开往 X」自动回退到
金运路/张江路），history 加 station_status deferred（历史地图空心圆 +
check_cities 终态通过）。距离按直线 ×1.05、保留 2 位小数（S13 既有口径）。
"""
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
MAP = os.path.join(ROOT, "app", "src", "main", "assets", "map", "上海地铁.json")
FACTOR = 1.05
DEFERRED_DATE = "2026-06-30"

# 新站坐标（纪翟路/季乐路/高科中路/丹桂路/运乐路 = 高德 POI；
# 芳乐路 = 闵行芳乐路道路锚点；诸光路 = 诸光路(青浦)道路锚点，NECC 旁）
COORDS = {
    "诸光路": (121.293238, 31.194334),
    "纪翟路": (121.278196, 31.229840),
    "芳乐路": (121.265849, 31.217772),
    "季乐路": (121.277968, 31.211110),
    "运乐路": (121.283138, 31.204527),
    "高科中路": (121.634318, 31.203909),
    "丹桂路": (121.632282, 31.222713),
}
WEST = ["诸光路", "运乐路", "季乐路", "芳乐路", "纪翟路"]  # 诸光路端→金运路方向
EAST = ["高科中路", "丹桂路"]                              # 张江路→丹桂路方向


def hav_km(a, b):
    lon1, lat1 = a
    lon2, lat2 = b
    ml = 111.32 * math.cos(math.radians((lat1 + lat2) / 2))
    return math.sqrt(((lon1 - lon2) * ml) ** 2 + ((lat1 - lat2) * 110.57) ** 2)


def main():
    with open(MAP, encoding="utf-8") as f:
        data = json.load(f)
    stations = data["stations"]
    by = {s["name"]: s for s in stations}
    l13 = data["lines"]["S13"]
    dirs = {d["id"]: d for d in l13["direction"]}
    d0, d1 = dirs["S13_0"], dirs["S13_1"]

    if d0["start"] != "金运路" or d0["end"] != "张江路":
        sys.exit("S13 现状与预期不符（应为金运路→张江路）")
    for n in COORDS:
        if n in by:
            sys.exit("新站与既有站重名: %s" % n)

    coords = {n: (by[n]["lon"], by[n]["lat"]) for n in ("金运路", "张江路")}
    coords.update(COORDS)

    def dk(a, b):
        return round(hav_km(coords[a], coords[b]) * FACTOR, 2)

    # 区间距离（新段）
    seg = {}
    for a, b in [("诸光路", "运乐路"), ("运乐路", "季乐路"), ("季乐路", "芳乐路"),
                 ("芳乐路", "纪翟路"), ("纪翟路", "金运路"),
                 ("张江路", "高科中路"), ("高科中路", "丹桂路")]:
        seg[(a, b)] = seg[(b, a)] = dk(a, b)
    total = sum(seg[(a, b)] for a, b in
                [("诸光路", "运乐路"), ("运乐路", "季乐路"), ("季乐路", "芳乐路"),
                 ("芳乐路", "纪翟路"), ("纪翟路", "金运路")])
    total_e = seg[("张江路", "高科中路")] + seg[("高科中路", "丹桂路")]
    print("西延伸 %.2f km / 东延伸 %.2f km" % (total, total_e))
    if not (6.0 < total < 14.0):
        sys.exit("西延伸里程超出合理区间: %.2f" % total)
    if not (1.5 < total_e < 6.0):
        sys.exit("东延伸里程超出合理区间: %.2f" % total_e)

    def mk(name, nxt):
        return {"name": name, "next": nxt, "dwell_time": None, "city": "上海"}

    # dir0: 诸光路→…→金运路→…→张江路→高科中路→丹桂路
    st0 = d0["station"]
    assert st0[0]["name"] == "金运路" and st0[-1]["name"] == "张江路"
    new_head = [mk(WEST[i], seg[(WEST[i], WEST[i + 1])])
                for i in range(len(WEST) - 1)]
    new_head.append(mk(WEST[-1], seg[(WEST[-1], "金运路")]))
    # 上面已含最后一段到金运路；金运路自身 next 不变
    st0 = new_head + st0
    st0[-1]["next"] = seg[("张江路", "高科中路")]
    st0.append(mk("高科中路", seg[("高科中路", "丹桂路")]))
    st0.append(mk("丹桂路", None))
    d0["station"] = st0
    d0["start"], d0["end"] = "诸光路", "丹桂路"

    # dir1: 丹桂路→高科中路→张江路→…→金运路→纪翟路→…→诸光路
    st1 = d1["station"]
    assert st1[0]["name"] == "张江路" and st1[-1]["name"] == "金运路"
    st1[0]["next"] = seg[("张江路", "高科中路")]
    east_rev = [mk("高科中路", seg[("张江路", "高科中路")]),
                mk("丹桂路", seg[("高科中路", "丹桂路")])]
    st1 = east_rev + st1
    tail = [mk("纪翟路", seg[("金运路", "纪翟路")])]
    for i in range(len(WEST) - 2, -1, -1):  # 纪翟路→芳乐路→季乐路→运乐路→诸光路
        tail.append(mk(WEST[i], seg[(WEST[i + 1], WEST[i])]))
    tail[-1]["next"] = None
    st1 = st1 + tail
    d1["station"] = st1
    d1["start"], d1["end"] = "丹桂路", "诸光路"

    # 新站入 stations + pending 条目（双向，仿北京福寿岭）
    for n, (lon, lat) in COORDS.items():
        stations.append({"name": n, "lon": lon, "lat": lat, "city": "上海",
                         "otherNames": [],
                         "lines": [
                             {"id": "S13", "start": "诸光路", "end": "丹桂路",
                              "status": "pending"},
                             {"id": "S13", "start": "丹桂路", "end": "诸光路",
                              "status": "pending"},
                         ]})

    # history deferred（日期 2026-06-30，晚于现有末档 2025-12-27）
    ops = data["history"]["ops"]
    for n in COORDS:
        ops.append({"date": DEFERRED_DATE, "op": "station_status", "line": "S13",
                    "station": n, "status": "deferred"})
    dates = [o["date"] for o in ops]
    if dates != sorted(dates):
        sys.exit("ops 日期乱序")

    data["update_date"] = "2026-12-02"
    out = json.dumps(data, ensure_ascii=False, indent=2)
    with open(MAP, "w", encoding="utf-8", newline="\n") as f:
        f.write(out)
    print("写盘完成: %d 站, ops %d 条" % (len(stations), len(ops)))


if __name__ == "__main__":
    main()
