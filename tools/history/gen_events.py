#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""从维基史料引导生成 tools/history/北京.events.csv（一次性引导，之后 CSV 即真相）。

数据来源：
  tools/out/wiki/station_dates.csv   维基百科各线「车站列表」逐站开通日期（crawled）
  app/src/main/assets/map/北京地铁.json  规范站序（只用来定顺序，不用来定日期）

跑完之后请人工复核 CSV，后续维护只改 CSV。

用法：python tools/history/gen_events.py
"""
import collections
import csv
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from apply_history import CANON  # noqa: E402  规范站序只有一份，别复制

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
JSON_MAP = os.path.join(ROOT, "app", "src", "main", "assets", "map", "北京地铁.json")
DATES = os.path.join(ROOT, "tools", "out", "wiki", "station_dates.csv")
OUT = os.path.join(ROOT, "tools", "history", "北京.events.csv")

WIKI_SRC = {
    "B1": "北京地铁1号线", "B2": "北京地铁2号线", "B3": "北京地铁3号线",
    "B4": "北京地铁4号线", "B5": "北京地铁5号线", "B6": "北京地铁6号线",
    "B7": "北京地铁7号线", "B8": "北京地铁8号线", "B9": "北京地铁9号线",
    "B10": "北京地铁10号线", "B11": "北京地铁11号线", "B12": "北京地铁12号线",
    "B13": "北京地铁13号线", "B14": "北京地铁14号线", "B15": "北京地铁15号线",
    "B16": "北京地铁16号线", "B17": "北京地铁17号线", "B18": "北京地铁18号线",
    "B19": "北京地铁19号线", "B22": "北京地铁22号线", "FS": "北京地铁房山线",
    "SD": "北京地铁首都机场线", "CP": "北京地铁昌平线", "YZ": "北京地铁亦庄线",
    "YF": "北京地铁燕房线", "DXJ": "北京地铁大兴机场线", "S1": "北京地铁S1线",
}
EXTRA_SRC = {"B4": "北京地铁大兴线", "B1": "北京地铁八通线"}

ALIAS = {
    "北京站": "北京站站", "北京南站": "北京南站站", "北京西站": "北京西站站",
    "丰台站": "丰台站站", "黄村火车站": "黄村火车站站", "北京通州站": "北京通州站站",
    "清河站": "清河站站", "亦庄火车站": "亦庄火车站站",
}

# 逐站人工修正：维基的「开通日期」是站台启用日，个别不等于「该线服务该站之日」，
# 或者被页面里第二张表（扩能/延伸方案表）串改。
OVERRIDE = {
    ("B13", "西二旗"): "2002-09-28",   # 现状西二旗站 2010-12-25 才启用，旧站 2002-09-28
    ("B4", "北京南站"): "2009-09-28",
    ("B16", "丰台站"): "2022-12-31",
    ("B9", "北京西站"): "2011-12-31",
    ("B7", "北京西站"): "2014-12-28",
    ("B10", "丰台站"): "2013-05-05",
    # 通运门站：维基条目只记旧名，2026-06-30 以「北京通州站」补开
    ("B6", "北京通州站"): "2026-06-30",
}
# 13 号线东段（霍营—东直门）2003-01-28 才通车，页面第二张表把全线写成 2002-09-28
for _n in ("立水桥", "北苑", "望京西", "芍药居", "光熙门", "柳芳", "东直门"):
    OVERRIDE[("B13", _n)] = "2003-01-28"

# 有轨电车（2026-12-02 新增）：无维基逐站日期表，按注入 ops 的开通区间补对账日期
for _n in ("巴沟", "颐和园西门", "茶棚", "万安", "国家植物园", "香山"):
    OVERRIDE[("XJ", _n)] = "2017-12-30"
for _n in ("屈庄", "融兴街", "瑞合庄", "太和桥北", "四海庄", "九号村", "泰河路",
           "鹿圈东", "亦庄同仁", "荣昌东街", "亦创会展中心", "经海一路",
           "定海园西", "定海园"):
    OVERRIDE[("YT1", _n)] = "2020-12-31"

# 新增车站（当年不是「暂缓」，是后来才建的），不按中间补洞处理
NEW_STATION = {("B13", "清河站"), ("CP", "清河站")}

# 至今未启用的暂缓站：轨道通、车过、不停
DEFERRED = [
    ("2014-12-28", "B14", "高家园", "deferred", "14号线东段开通时暂缓，至今未定"),
    ("2015-12-26", "B14", "红庙", "deferred", "预留站，待 22 号线开通一并启用"),
    ("2024-12-15", "B12", "高家园", "deferred", "12号线开通时暂缓"),
    ("2025-12-27", "B17", "广渠门外", "deferred", "17号线中段开通时暂缓"),
]

# 中途补洞规则漏掉的两个（一侧邻居比它更晚，规则认不出）
EXTRA_DEFERRED = [
    ("2020-12-31", "B16", "玉渊潭东门", "deferred", "16号线中段开通时暂缓"),
    ("2013-12-28", "B8", "中国美术馆", "deferred", "8号线二期开通时暂缓"),
]

# 手工维护的线（1号线/2号线/一期/复八线/八通线），不由逐站日期推
HAND_LINES = {"B1", "B2"}


def hand_rows():
    """1969-2021 的 1/2 号线脉络，逐条带出处。列序见 main() 的表头。"""
    S = "doc/09-历史时间轴方案.md §0"
    rows = [
        # 一期 / 一线（1969-1987 是一条线，走北京站—复兴门—古城路）
        ["1969-10-01", "create", "H_YQ", "北京站", "古城", "", "一期工程", "", "通车，仅接待参观，不售票", S],
        ["1971-01-15", "service", "H_YQ", "", "", "", "", "", "开始售票试运营（一角）", S],
        ["1973-04-23", "open", "H_YQ", "古城", "苹果园", "", "", "", "延至苹果园，全长 23.6 km", S],
        ["1987-12-28", "merge", "H_YQ", "", "", "", "", "", "一期工程以南礼士路为界拆解", S],
        # 一线（1987-）
        ["1987-12-28", "create", "B1", "苹果园", "复兴门", "", "一线", "", "环线成环，一线缩至苹果园—复兴门", S],
        ["1992-12-12", "open", "B1", "复兴门", "西单", "", "", "", "西单站开通", S],
        ["2000-06-28", "merge", "H_FB", "", "B1", "", "", "", "复八线剩余段（西单—天安门西）同日贯通并入一线", S],
        ["2002-07-24", "rename", "B1", "", "", "", "1号线", "", "一线更名 1 号线", S],
        ["2021-08-29", "merge", "H_BT", "", "B1", "", "1号线/八通线", "", "与八通线贯通运营", S],
        # 环线 / 2 号线
        ["1984-09-20", "create", "B2", "复兴门", "车公庄", "", "环线", "", "二期北半环开通", S],
        ["1984-09-20", "open", "B2", "西直门", "建国门", "", "", "", "", S],
        ["1987-12-28", "open", "B2", "北京站", "长椿街", "", "", "", "南半环并入，环线成环", S],
        ["1987-12-28", "rename", "B2", "", "", "", "环线", "", "", S],
        ["2002-07-24", "rename", "B2", "", "", "", "2号线", "", "环线更名 2 号线", S],
        # 复八线（1999-2000）
        ["1999-09-28", "create", "H_FB", "天安门西", "四惠东", "", "复八线", "", "与一线分段运营，西单—天安门西未通", S],
        ["2000-02-16", "station_status", "B1", "", "", "西单", "", "closed", "西单站停运施工", S],
        ["2000-04-26", "station_status", "B1", "", "", "西单", "", "operating", "西单站恢复运营", S],
        # 八通线（2003-2021）
        ["2003-12-27", "create", "H_BT", "四惠", "土桥", "", "八通线", "", "八通线开通，四惠换乘", S],
        ["2019-12-28", "open", "H_BT", "土桥", "花庄", "", "", "", "南延一站", S],
        ["2021-08-26", "open", "H_BT", "花庄", "环球度假区", "", "", "", "环球度假区站开通", S],
    ]
    return rows


def load_dates():
    by = collections.defaultdict(dict)
    for r in csv.DictReader(open(DATES, encoding="utf-8")):
        by[r["line"]][r["station"]] = r["date"]
    return by


def lookup(mp, name):
    for cand in (name, ALIAS.get(name), name + "站"):
        if cand and cand in mp:
            return mp[cand]
    return None


def blocks(idx):
    """把下标集合切成连续块。"""
    out = []
    for i in sorted(idx):
        if out and i == out[-1][-1] + 1:
            out[-1].append(i)
        else:
            out.append([i])
    return out


def generate():
    d = json.load(open(JSON_MAP, encoding="utf-8"))
    by = load_dates()
    rows = []
    for key, line in d["lines"].items():
        if key in HAND_LINES:
            continue
        ds = next(x for x in line["direction"] if x["id"] == CANON[key])
        names = [s["name"] for s in ds["station"]]
        mp = dict(by.get(WIKI_SRC[key], {}))
        if key in EXTRA_SRC:
            mp.update(by.get(EXTRA_SRC[key], {}))
        dates = {}
        for n in names:
            dt = OVERRIDE.get((key, n)) or lookup(mp, n)
            if dt:
                dates[n] = dt
        # 把连续同日的站并成一个「节点」
        nodes = []
        for i, n in enumerate(names):
            if n not in dates:
                continue
            dt = dates[n]
            if nodes and nodes[-1]["date"] == dt and nodes[-1]["end"] + 1 == i:
                nodes[-1]["end"] = i
                nodes[-1]["names"].append(n)
            else:
                nodes.append({"start": i, "end": i, "date": dt, "names": [n]})
        src = "wiki:" + WIKI_SRC[key]
        # 邻接关系按站序位置算，和按日期发 op 的顺序无关
        for j, nd in enumerate(nodes):
            nd["prev"] = nodes[j - 1]["date"] if j > 0 else None
            nd["next"] = nodes[j + 1]["date"] if j < len(nodes) - 1 else None
        created = False
        for dt in sorted({nd["date"] for nd in nodes}):
            for nd in (x for x in nodes if x["date"] == dt):
                op = "create" if not created else "open"
                created = True
                rows.append([dt, op, key, names[nd["start"]], names[nd["end"]],
                             "", "", "", "", src])
                # 中间补洞 = 两侧都更早 → 当年是暂缓开通。
                # 只认 1~3 站的小洞：整段新线（如 14 号线中段一次补 5 站）是新通车，不是暂缓
                if (nd["prev"] and nd["next"] and nd["end"] - nd["start"] <= 2
                        and nd["prev"] < dt and nd["next"] < dt):
                    for n in nd["names"]:
                        if (key, n) in NEW_STATION:
                            continue
                        rows.append([max(nd["prev"], nd["next"]), "station_status", key,
                                     "", "", n, "", "deferred", "暂缓开通，后补开", src])
    rows.extend(hand_rows())
    for dt, key, st, status, note in DEFERRED + EXTRA_DEFERRED:
        rows.append([dt, "station_status", key, "", "", st, "", status, note,
                     "wiki:" + WIKI_SRC[key]])
    order = {k: i for i, k in enumerate(list(d["lines"].keys()) + ["H_YQ", "H_FB", "H_BT"])}
    rows.sort(key=lambda r: (r[0], order.get(r[2], 99), r[1]))
    return rows


def main():
    rows = generate()
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["date", "op", "line", "from", "to", "station", "name", "status",
                    "note", "source"])
        for r in rows:
            w.writerow(r)
    print("ops", len(rows), "->", OUT)
    c = collections.Counter(r[2] for r in rows)
    print(" ".join("%s=%d" % (k, v) for k, v in c.items()))


if __name__ == "__main__":
    main()
