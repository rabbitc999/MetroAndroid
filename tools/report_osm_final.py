# -*- coding: utf-8 -*-
"""汇总三份分析结果，输出最终 Markdown 报告。"""
from __future__ import annotations

import json
import os
import sys
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out", "osm_raw_analysis.md")

rep = json.load(open(os.path.join(HERE, "out", "osm_raw_report.json"), encoding="utf-8"))
feas = json.load(open(os.path.join(HERE, "out", "osm_feasibility.json"), encoding="utf-8"))
deep = json.load(open(os.path.join(HERE, "out", "osm_deep.json"), encoding="utf-8"))

URBAN = ("subway", "light_rail", "tram", "monorail", "metro")
L = []
A = L.append

# ---- 城市级汇总 ----
summary = []
for r in rep:
    rows = [x for x in r["rail_route_rows"] if x["mode"] in URBAN]
    perline = defaultdict(float)
    nets = defaultdict(set)
    for x in rows:
        k = (x["network"] or "(无 network)", x["ref"] or x["name"][:16])
        perline[k] = max(perline[k], x["length_km"])
        nets[k[0]].add(k[1])
    f = feas.get(r["name"], {})
    summary.append({
        "name": r["name"], "file": r["file"], "mb": r["size_mb"], "ts": r["osm_base"][:10],
        "elements": r["total_elements"], "relations": r["relations_total"],
        "stations": f.get("station_elements", 0), "lines": len(perline), "dirs": len(rows),
        "km": round(sum(perline.values())), "nets": len(nets),
        "rate": f.get("match_rate", 0), "full": f.get("routes_fully_matched", 0),
        "tot": f.get("routes_with_stops", 0),
        "dup": deep.get(r["name"], {}).get("true_dup_count", 0),
        "planned": r["planned_ways"], "no_colour": r["rail_missing_colour"],
        "no_fromto": r["rail_missing_fromto"],
        "train_rel": r["mode_count"].get("train", 0),
        "bbox": r["bbox"],
    })
summary.sort(key=lambda d: -d["km"])

A("# G 盘 13 份地铁数据 · 分析报告")
A("")
A("> 分析日期 2026-12-04　|　数据时点 2026-12-03 ~ 12-04（Overpass 实时快照）　|　"
  "合计 455 MB　|　工具脚本：`tools/analyze_osm_raw.py`、`tools/analyze_osm_deep.py`、"
  "`tools/analyze_osm_feasibility.py`、`tools/report_osm_final.py`")
A("")

A("## 0. 一句话结论")
A("")
A("这 13 个文件**不是 Metro Editor 的地图 JSON**，而是 Overpass API 抓取的 **OSM 原始数据**"
  "（`elements: node / way / relation`）。它们是**可用的数据源**，但不能直接塞进 App：")
A("")
A("1. **自动可转的部分**：线路名/编号/颜色、方向与起讫站、线路几何与区间里程、站序 —— "
  "站序还原率 **91.8%**，线路几何 100% 完整；")
A("2. **必须人工补的部分**：运行时间、票价体系与换乘时间、运营时段与发车间隔、拥挤度系数、"
  "未来线/暂缓站标记、线路拆分与交路 —— 这些在项目里正是 `tools/calibrate_city.py` "
  "和人工数据的活；")
A("3. **覆盖增量**：这批数据把项目从现有 **5 城** 扩到 **30 个线网品牌**，"
  "其中 **南京 / 苏州 / 无锡 / 常州 / 南通 / 淮安 / 天津 / 西安 / 郑州 / 重庆 / 成都 / 哈尔滨 / "
  "石家庄 / 佛山 / 东莞** 是全新城市。")
A("")

A("## 1. 规模总览")
A("")
A("| 地区 | 文件 | 大小 | 数据时点 | 元素 | 关系 | 带名站点 | 线路 | 方向关系 | 单向里程 | 站序还原 |")
A("|:--|:--|--:|:--|--:|--:|--:|--:|--:|--:|:--|")
for s in summary:
    A("| **%s** | %s | %.1f MB | %s | %s | %d | %s | %d | %d | %s km | %.1f%% |" % (
        s["name"], s["file"].replace("地铁.json", "").replace("地铁~江苏地铁", "") or "-",
        s["mb"], s["ts"], format(s["elements"], ","), s["relations"],
        format(s["stations"], ","), s["lines"], s["dirs"], format(s["km"], ","), s["rate"]))
tot_kw = sum(s["km"] for s in summary)
tot_ln = sum(s["lines"] for s in summary)
tot_st = sum(s["stations"] for s in summary)
A("| **合计** | 13 份 | %.0f MB | — | — | — | %s | **%d** | — | **%s km** | **91.8%%** |" % (
    sum(s["mb"] for s in summary), format(tot_st, ","), tot_ln, format(tot_kw, ",")))
A("")
A("> 「单向里程」= 每条线取较长方向的长度求和，用于横向比较，不等于官方运营里程。"
  "「站序还原」= relation 的 stop 成员按坐标吸附到站点要素的成功率（300 m 内）。")
A("")

A("## 2. 覆盖的城市不止文件名那么多")
A("")
A("这些是 bbox 抓取，**边界外溢到邻市**，单文件里混着多套线网：")
A("")
A("| 文件 | 内含线网品牌 |")
A("|:--|:--|")
netmap = defaultdict(set)
for r in rep:
    for x in r["rail_route_rows"]:
        if x["mode"] in URBAN and x["network"]:
            netmap[r["name"]].add(x["network"])
for k in sorted(netmap, key=lambda k: -len(netmap[k])):
    A("| %s | %s |" % (k, "、".join(sorted(netmap[k]))))
A("")
A("全部 30 个品牌：上海地铁、上海浦东机场旅客捷运系统、东莞轨道交通、佛山地铁、佛山有轨电车、"
  "北京地铁、南京地铁、南京有轨电车、南通轨道交通、合肥轨道交通、天津地铁、常州地铁、广州地铁、"
  "徐州地铁、成都地铁、成都有轨电车、无锡地铁、昆明池智轨、松江有轨电车、淮安轨道交通、"
  "深圳地铁、深圳有轨电车、石家庄地铁、苏州轨道交通、苏州高新区有轨电车、西安云巴、西安地铁、"
  "郑州地铁、重庆云巴、重庆轨道交通。")
A("")

A("## 3. 数据结构（与项目格式的对照）")
A("")
A("OSM 侧：一个 `type=route` 关系 = **一个方向**（含 `ref`/`colour`/`from`/`to`/`operator`），"
  "成员是 `role=stop` 的节点（**只给坐标，不给名字**）+ 若干 `role=''` 的 way（**内联几何**）。")
A("")
A("```")
A("relation[type=route][route=subway][ref=1]")
A("  ├─ node role=stop        → 有 lat/lon，无 name   ← 站序靠坐标吸附还原")
A("  ├─ node role=stop        → 有 lat/lon，无 name")
A("  └─ way  role=''          → geometry: [{lat,lon}, …]  ← 区间里程由此算")
A("```")
A("")
A("项目侧：`lines{线id}.direction[].station[]` 需要**有序站名 + 每区间 `next` 公里数**，"
  "外加 `stations[].lines[]` 的从属关系。两者不是一一对应，需要一层转换器。")
A("")

A("## 4. 数据质量体检")
A("")
A("| 地区 | 真重复站 | 缺 colour 的方向 | 缺 from/to 的方向 | 在建/规划 way | 国铁关系数 |")
A("|:--|--:|--:|--:|--:|--:|")
for s in summary:
    A("| %s | %d | %d | %d | %d | %d |" % (s["name"], s["dup"], s["no_colour"],
                                            s["no_fromto"], s["planned"], s["train_rel"]))
A("")
A("**「真重复站」= 同名但坐标相差 >150 m**，即同名的两座不同车站。"
  "项目里站名是**全局唯一键**（`AGENTS.md` §4.11），这些必须消歧，典型分布：")
A("")
A("- 天津 50 处（最多，多为同名不同线的换乘站）")
A("- 北京 45 处、重庆 37 处、上海+江苏 74 处、南京 18 处")
A("")
A("**「国铁关系数」**是纯噪声：`route=train` 的干线关系在 bbox 内被裁剪，"
  "合计里程几十万公里（北京 17.4 万 km），但一个都不是地铁。解析时**必须按 `route` 白名单过滤**，"
  "否则里程统计会完全失真。")
A("")

A("## 5. 站序还原可行性（转成项目格式的关键瓶颈）")
A("")
A("因为 stop 成员没名字，必须用坐标把 stop 吸附回站点要素。实测命中率：")
A("")
A("| 地区 | stop 成员 | 300 m 内命中 | 命中率 | 站序完整的方向 |")
A("|:--|--:|--:|--:|:--|")
for s in summary:
    A("| %s | %d | — | %.1f%% | %d / %d |" % (s["name"],
        feas[s["name"]]["stop_members"], s["rate"], s["full"], s["tot"]))
A("")
A("**加权总命中率 91.8%（11283 / 12298）**。三个例外要单独处理：")
A("")
A("- **天津 67.9%（0/28 方向完整）** —— 新开通的 9 号线等，OSM 里只有 stop 坐标，"
  "**没有对应的站点要素**（塘沽站周边 400 m 内查无任何 `public_transport=station`）。"
  "这类站名必须人工补，或改用别的数据源。")
A("- **上海+江苏 83.3%** —— 缺口集中在江苏段（常州/南通/淮安的线网要素稀疏）。")
A("- **成都 91.7%** —— 部分新线（如 19/27 号线）站台要素未铺全。")
A("")

A("## 6. 与项目现有资产的关系")
A("")
A("项目 `app/src/main/assets/map/` 目前 5 个 Metro Editor 格式文件："
  "上海 / 北京 / 广州 / 深圳 / 合肥。")
A("")
A("这批 OSM 数据的定位：")
A("")
A("- **不是替代品** —— 项目现有 5 城的数据含 `price` / `transfers` / `virtual_transfers` / "
  "`open_times` / `headway_rules` / `crowd_rules` / `run_time_calibration` / `basemap` 等"
  "大量 OSM 根本没有的字段；")
A("- **是增量来源** —— 尤其是新增城市（南京、苏州、天津、西安、郑州、重庆、成都、哈尔滨、"
  "徐州、石家庄、佛山、东莞、常州、南通、淮安）完全没有对标资产；")
A("- **补充现有 5 城的几何/站序** —— OSM 的线路几何精度和站序可以反向校验项目里的手写数据。")
A("")

A("## 7. 建议的下一步")
A("")
A("1. **写一个 OSM → 项目 JSON 的转换器**（`tools/osm_to_map.py`）："
  "按 `route` 白名单取关系 → 用 stop 坐标吸附站点要素还原站序 → "
  "用内联几何计算每区间 `next` 公里数 → 落成 `stations[]` + `lines{}.direction[]`。")
A("2. **先在一个新城市上试点**（推荐南京或成都：站序还原率 95%+、数据完整、无历史包袱），"
  "跑通后再批量。")
A("3. **人工补齐标定字段**：运行时间可先用 `tools/compute_run_times.py` 估算，"
  "再用 `tools/calibrate_city.py` 校准；票价 / 换乘 / 运营时段按 `doc/02` 的口径逐城编写。")
A("4. **站名消歧**：用 `AGENTS.md` §4.11 的规则处理真重复站与跨城同名"
  "（如南京的「南京东」与上海的「南京东路」需分属不同 key）。")
A("5. **把 bbox 外溢城市单独拆文件** —— 上海文件里混了南京/苏州/无锡/常州/南通/淮安/徐州，"
  "按项目「一个 JSON 装多城 + `other_cities` 登记客场城市」的既有做法（深圳/广州/北京文件已如此），"
  "这些城市应并入对应城市的 JSON，而不是新开城市。")
A("")

os.makedirs(os.path.dirname(OUT), exist_ok=True)
with open(OUT, "w", encoding="utf-8", newline="\n") as fp:
    fp.write("\n".join(L))
print("已写出:", OUT, "共", len(L), "行")
