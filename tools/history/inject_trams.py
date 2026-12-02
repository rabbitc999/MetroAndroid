#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""向北上广深四城注入有轨电车线路 + 补齐虚拟换乘（2026-12）。

数据来源（2026-12 调研，wiki/百科/官方公告）:
- 北京: 西郊线（wikiwand 逐站里程）、亦庄T1线（百度百科/轨道交通Wiki）
- 上海: 松江有轨电车 T1/T2（wiki 逐站里程，T2 环线）
- 广州: 海珠 THZ1（wiki 逐站里程 + 缩线史）、黄埔 THP1/THP2（百度百科+黄埔区政府）
- 深圳: 龙华有轨电车（维基/深圳商报，Y 形主线+支线）
- 虚拟换乘: 上海官方 5 站（shmetro 2026-11 公告）、北京（虚拟换乘词条）、
  深圳（深圳交通百科「出站换乘」）、广州（琶洲/五羊邨已在数据中）

坐标: 高德 place/text（tools/geo_amap.py，缓存 tools/out/geo_cache.json）。
未命中 POI 的站按相邻站线性插值/外推，距离按直线 x1.25 估算。

用法: python tools/history/inject_trams.py [--dry-run]
"""
import json
import math
import os
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(_HERE, ".."))
from geo_amap import geocode  # noqa: E402

ROOT = os.path.abspath(os.path.join(_HERE, "..", ".."))
MAP_DIR = os.path.join(ROOT, "app", "src", "main", "assets", "map")

DRY_RUN = "--dry-run" in sys.argv


# ---------------------------------------------------------------------------
# 线路定义
# ---------------------------------------------------------------------------
# stations: [站名, 到下一站距离km]；普通线末站 None；环线末站的距离 = 闭合缺口
# geo_kw:   高德查询关键词覆盖（默认用站名）
# reuse:    复用现有站坐标（共站）
TRAMS = {
    "北京": [
        {
            "key": "XJ", "name": "西郊线", "color": "#C23A30", "open_year": 2017,
            "formation": ["C型5节"], "fare_all": 3, "fare_auto_km": 6.0, "fare_auto_fare": 4,
            "link": ["https://baike.baidu.com/item/%E5%8C%97%E4%BA%AC%E7%8E%B0%E4%BB%A3%E6%9C%89%E8%BD%A8%E7%94%B5%E8%BD%A6%E8%A5%BF%E9%83%8A%E7%BA%BF"],
            "note": "2017-12-30 开通；巴沟与10号线出站换乘、单独计价",
            "stations": [["巴沟", 2.922], ["颐和园西门", 1.505], ["茶棚", 1.55], ["万安", 1.733],
                         ["国家植物园", 0.983], ["香山", None]],
            "history": [
                {"date": "2017-12-30", "op": "create", "line": "XJ", "from": "巴沟", "to": "香山",
                 "name": "西郊线", "note": "开通试运营"},
                {"date": "2017-12-30", "op": "open", "line": "XJ", "from": "巴沟", "to": "香山"},
            ],
        },
        {
            "key": "YT1", "name": "亦庄T1线", "color": "#00A78C", "open_year": 2020,
            "formation": ["5模块"], "fare_all": 3, "fare_auto_km": 6.0, "fare_auto_fare": 4,
            "link": ["https://baike.baidu.com/item/%E4%BA%A6%E5%BA%84%E6%96%B0%E5%9F%8E%E7%8E%B0%E4%BB%A3%E6%9C%89%E8%BD%A8%E7%94%B5%E8%BD%A6T1%E7%BA%BF"],
            "note": "2020-12-31 屈庄—定海园开通；老观里暂缓；荣昌东街与亦庄线出站换乘",
            "stations": [["老观里", None], ["屈庄", None], ["融兴街", None], ["瑞合庄", None],
                         ["太和桥北", None], ["四海庄", None], ["九号村", None], ["泰河路", None],
                         ["鹿圈东", None], ["亦庄同仁", None], ["荣昌东街", None],
                         ["亦创会展中心", None], ["经海一路", None], ["定海园西", None],
                         ["定海园", None]],
            "pending": ["老观里"],
            "history": [
                {"date": "2020-12-31", "op": "create", "line": "YT1", "from": "屈庄", "to": "定海园",
                 "name": "亦庄T1线", "note": "屈庄—定海园开通试运营（老观里暂缓）"},
                {"date": "2020-12-31", "op": "open", "line": "YT1", "from": "屈庄", "to": "定海园"},
            ],
        },
    ],
    "上海": [
        {
            "key": "SJT1", "name": "松江有轨电车1号线", "color": "#F0B01F", "open_year": 2018,
            "formation": ["5模块"], "fare_all": 2,
            "link": ["https://baike.baidu.com/item/%E6%9D%BE%E6%B1%9F%E6%9C%89%E8%BD%A8%E7%94%B5%E8%BD%A6T1%E7%BA%BF"],
            "note": "2018-12-26 仓华路—三新北路（与T2共线段），2019-08-10 三新北路—新庙三路，2019-12-30 全线",
            "geo_kw": {"新桥火车站": "新桥站"},
            "reuse": ["松江体育中心"],
            "stations": [["仓华路", 0.499], ["三新北路", 0.635], ["仓汇路", 0.567], ["玉树路", 0.978],
                         ["荣乐路西林北路", 0.606], ["人民北路", 0.345], ["松江体育中心", 0.56],
                         ["谷阳北路", 0.388], ["荣乐路通波塘", 0.752], ["方塔北路", 0.88],
                         ["松东路", 0.58], ["松卫公路", 0.79], ["宝胜路", 0.571], ["东兴路", 0.712],
                         ["联阳路", 0.686], ["锦昔路", 0.59], ["曹农路", 0.896], ["新庙三路", 0.688],
                         ["漕河路", 0.696], ["新车公路", 0.696], ["新镇街", 0.597],
                         ["新站路", 0.96], ["新桥火车站", None]],
            "history": [
                {"date": "2018-12-26", "op": "create", "line": "SJT1", "from": "仓华路", "to": "三新北路",
                 "name": "松江有轨电车", "note": "示范线一期开通（T1/T2共线段）"},
                {"date": "2018-12-26", "op": "open", "line": "SJT1", "from": "仓华路", "to": "三新北路"},
                {"date": "2019-08-10", "op": "open", "line": "SJT1", "from": "三新北路", "to": "新庙三路"},
                {"date": "2019-12-30", "op": "open", "line": "SJT1", "from": "新庙三路", "to": "新桥火车站",
                 "note": "东延伸段开通，全线运营，与金山铁路换乘"},
            ],
        },
        {
            "key": "SJT2", "name": "松江有轨电车2号线", "color": "#2C6FBA", "open_year": 2018,
            "formation": ["5模块"], "fare_all": 2, "loop": True,
            "link": ["https://baike.baidu.com/item/%E6%9D%BE%E6%B1%9F%E6%9C%89%E8%BD%A8%E7%94%B5%E8%BD%A6T2%E7%BA%BF"],
            "note": "2018-12-26 一期，2019-08-10 环线闭合（不再途经仓华路）",
            "geo_kw": {},
            "reuse": ["松江大学城"],
            "stations": [["松江大学城", 0.575], ["广富林路谷阳北路", 0.71], ["光星路", 0.653],
                         ["茸宁路", 0.717], ["茸惠路", 1.44], ["中辰路", 0.886], ["徐塘路", 0.316],
                         ["明南路", 1.003], ["江田东路", 0.29], ["锦昔路", 0.686], ["联阳路", 0.712],
                         ["东兴路", 0.571], ["宝胜路", 0.79], ["松卫公路", 0.58], ["松东路", 0.88],
                         ["方塔北路", 0.752], ["荣乐路通波塘", 0.388], ["谷阳北路", 0.56],
                         ["松江体育中心", 0.345], ["人民北路", 0.606], ["荣乐路西林北路", 0.978],
                         ["玉树路", 0.567], ["仓汇路", 0.635], ["三新北路", 0.858], ["思贤路", 0.487],
                         ["文诚路", 0.846], ["泰晤士小镇西", 0.404], ["泰晤士小镇北", 0.97],
                         ["龙源路", 1.078], ["江学路", 0.501], ["新松江路西林北路", 0.407],
                         ["人民北路新松江路", 1.163], ["文汇路", 0.488], ["梅家浜路", 0.497],
                         ["广富林路", 0.619], ["龙马路", 0.875]],
            "history": [
                {"date": "2018-12-26", "op": "create", "line": "SJT2", "from": "松江大学城", "to": "中辰路",
                 "name": "松江有轨电车", "note": "示范线一期开通（大学城东段）"},
                {"date": "2018-12-26", "op": "create", "line": "SJT2", "from": "三新北路", "to": "龙马路",
                 "note": "一期含大学城支线（经新松江路）"},
                {"date": "2018-12-26", "op": "open", "line": "SJT2", "from": "松江大学城", "to": "中辰路"},
                {"date": "2018-12-26", "op": "open", "line": "SJT2", "from": "三新北路", "to": "龙马路"},
                {"date": "2019-08-10", "op": "open", "line": "SJT2", "from": "中辰路", "to": "三新北路",
                 "note": "环线闭合，T2 全线成环"},
            ],
        },
    ],
    "广州": [
        {
            "key": "THZ1", "name": "海珠有轨电车1号线", "color": "#00A651", "open_year": 2014,
            "formation": ["4节编组"], "fare_all": 2,
            "link": ["https://baike.baidu.com/item/%E6%B5%B7%E7%8F%A0%E6%9C%89%E8%BD%A8%E7%94%B5%E8%BD%A61%E5%8F%B7%E7%BA%BF"],
            "note": "2014-12-31 开通（琶醍 2015-10-21）；2024-11 缩线撤销旧广州塔站，2025-07-01 广州塔东站更名广州塔站；会展西 2025-05 起飞站（过江隧道施工，预计 2026-07 恢复）",
            "stations": [["广州塔", 0.9], ["猎德大桥南", 0.44], ["琶醍", 0.96], ["南风", 0.78],
                         ["会展西", 0.65], ["会展中", 0.74], ["会展东", 0.58], ["琶洲大桥南", 0.7],
                         ["琶洲塔", 1.19], ["万胜围", None]],
            "history": [
                {"date": "2014-12-31", "op": "create", "line": "THZ1", "from": "广州塔", "to": "猎德大桥南",
                 "name": "海珠有轨电车试验段", "note": "广州塔东站段开通（现广州塔站，2025 更名）"},
                {"date": "2014-12-31", "op": "create", "line": "THZ1", "from": "南风", "to": "万胜围"},
                {"date": "2014-12-31", "op": "open", "line": "THZ1", "from": "广州塔", "to": "猎德大桥南"},
                {"date": "2014-12-31", "op": "open", "line": "THZ1", "from": "南风", "to": "万胜围"},
                {"date": "2015-10-21", "op": "open", "line": "THZ1", "from": "琶醍", "to": "琶醍",
                 "note": "琶醍站投入使用"},
                {"date": "2025-05-17", "op": "close", "line": "THZ1", "from": "会展西", "to": "会展西",
                 "note": "会展西路过江隧道施工，飞站运行"},
                {"date": "2026-07-18", "op": "open", "line": "THZ1", "from": "会展西", "to": "会展西",
                 "note": "预计恢复停靠（施工约14个月）"},
            ],
        },
        {
            "key": "THP1", "name": "黄埔有轨电车1号线", "color": "#0068B7", "open_year": 2020,
            "formation": ["4模块"], "fare_all": 2,
            "link": ["https://baike.baidu.com/item/%E9%BB%84%E5%9F%94%E6%9C%89%E8%BD%A8%E7%94%B5%E8%BD%A61%E5%8F%B7%E7%BA%BF"],
            "note": "2020-07-01 地铁长平—新丰路，2020-12-28 全线",
            "geo_kw": {"地铁香雪": "香雪", "地铁水西": "水西", "地铁长平": "长平",
                       "区少年宫(萝岗)": "区少年宫(萝岗)"},
            "stations": [["地铁香雪", None], ["区少年宫(萝岗)", None], ["线坑", None], ["市民广场", None],
                         ["会议中心", None], ["地铁水西", None], ["峻泰路", None], ["水西(有轨)", None],
                         ["北师大实验学校", None], ["地铁长平", None], ["羌洞", None],
                         ["长岭居小学", None], ["岭头", None], ["干部健康中心", None], ["岭头东", None],
                         ["贤江西", None], ["贤江公园", None], ["贤江", None], ["新丰路", None]],
            "history": [
                {"date": "2020-07-01", "op": "create", "line": "THP1", "from": "地铁长平", "to": "新丰路",
                 "name": "黄埔有轨电车1号线", "note": "地铁长平—新丰路开通"},
                {"date": "2020-07-01", "op": "open", "line": "THP1", "from": "地铁长平", "to": "新丰路"},
                {"date": "2020-12-28", "op": "open", "line": "THP1", "from": "地铁香雪", "to": "地铁长平",
                 "note": "北段开通，全线运营"},
            ],
        },
        {
            "key": "THP2", "name": "黄埔有轨电车2号线", "color": "#F398BC", "open_year": 2025,
            "formation": ["4模块"], "fare_all": 2,
            "link": ["https://baike.baidu.com/item/%E9%BB%84%E5%9F%94%E6%9C%89%E8%BD%A8%E7%94%B5%E8%BD%A6"],
            "note": "2025-06-20 北段（地铁香雪—开源大道东）开通；南段在建",
            "geo_kw": {"地铁香雪": "香雪", "香雪大道东": "香雪大道东(有轨电车站)"},
            "stations": [["地铁香雪", None], ["黄埔图书馆", None], ["下中路", None], ["萝峰", None],
                         ["香雪大道东", None], ["香雪公园", None], ["玉岩路", None],
                         ["开源大道东", None]],
            "history": [
                {"date": "2025-06-20", "op": "create", "line": "THP2", "from": "地铁香雪", "to": "开源大道东",
                 "name": "黄埔有轨电车2号线", "note": "北段开通初期运营"},
                {"date": "2025-06-20", "op": "open", "line": "THP2", "from": "地铁香雪", "to": "开源大道东"},
            ],
        },
    ],
    "深圳": [
        {
            "key": "LH", "name": "龙华有轨电车", "color": "#8FC31F", "open_year": 2017,
            "formation": ["现代有轨电车"], "fare_all": 2, "branch": True,
            "link": ["https://baike.baidu.com/item/%E6%B7%B1%E5%9C%B3%E6%9C%89%E8%BD%A8%E7%94%B5%E8%BD%A6"],
            "note": "2017-10-28 开通，Y 形：主线清湖—新澜 + 支线大和—下围；清湖与4号线换乘",
            "reuse": ["清湖"],
            "stations": [["清湖", None], ["清龙", None], ["清湖学校", None], ["梅龙北", None],
                         ["碧澜", None], ["文澜", None], ["大和", None], ["世纪广场", None],
                         ["锦鲤", None], ["河西", None], ["观城", None], ["大布头", None],
                         ["河东", None], ["石角头", None], ["新澜", None]],
            "branch_stations": [["大和", None], ["东庵", None], ["高新区西", None], ["高新区", None],
                                ["高新区东", None], ["下围", None]],
            "history": [
                {"date": "2017-10-28", "op": "create", "line": "LH", "from": "清湖", "to": "新澜",
                 "name": "龙华有轨电车", "note": "主线开通"},
                {"date": "2017-10-28", "op": "open", "line": "LH", "from": "清湖", "to": "新澜"},
                {"date": "2017-10-28", "op": "create", "line": "LH", "from": "大和", "to": "下围",
                 "note": "支线开通"},
                {"date": "2017-10-28", "op": "open", "line": "LH", "from": "大和", "to": "下围"},
            ],
        },
    ],
}

# 虚拟换乘（异名站对）: (station_a, station_b, time_minutes, security_check)
VIRTUAL_ADDS = {
    "北京": [
        ("复兴门", "太平桥", 8, True),   # 1/2 ↔ 19
        ("广安门内", "牛街", 8, True),   # 7 ↔ 19
    ],
    "深圳": [
        ("岗厦", "岗厦北", 8, False),    # 深圳之眼南区通道
        ("红树湾", "红树湾南", 6, True),  # 睿印商场通道
        ("蛇口港", "太子湾", 5, True),    # 市政道路
        ("民乐", "梅林关", 4, True),      # 市政道路
        ("新澜", "观澜", 5, True),        # 龙华有轨电车 ↔ 4号线
    ],
    "广州": [
        ("地铁香雪", "香雪", 4, False),   # 黄埔有轨电车 ↔ 6号线
        ("市民广场", "萝岗", 4, False),   # 黄埔有轨电车1号线 ↔ 7号线
        ("地铁水西", "水西", 4, False),   # 黄埔有轨电车1号线 ↔ 21号线
        ("地铁长平", "长平", 4, False),   # 黄埔有轨电车1号线 ↔ 21号线
    ],
}

# 同名站出站换乘（transfers[].type=OUT）: (station, from, to, time_seconds)
OUT_ADDS = {
    "北京": [
        ("巴沟", "B10", "XJ", 300),
        ("荣昌东街", "YZ", "YT1", 300),
    ],
    "上海": [
        ("曹杨路", "S3", "S11", 600),   # 官方虚拟换乘站（2026-12 全网连续计费）
        ("曹杨路", "S3", "S14", 600),
        ("曹杨路", "S4", "S11", 600),
        ("曹杨路", "S4", "S14", 600),
        ("松江体育中心", "S9", "SJT1", 300),
        ("松江体育中心", "S9", "SJT2", 300),
    ],
    "广州": [
        ("广州塔", "G3", "THZ1", 360),
        ("广州塔", "APM", "THZ1", 360),
        ("万胜围", "G4", "THZ1", 240),
        ("万胜围", "G8", "THZ1", 240),
    ],
    "深圳": [
        ("湖贝", "SZ2_8", "SZ5", 600),     # 非付费区联络通道
        ("福田口岸", "SZ4", "SZ10", 600),  # 市政道路
        ("红岭南", "SZ9", "SZ11", 600),    # 市政道路（换乘通道未建）
        ("清湖", "SZ4", "LH", 300),
    ],
}


# ---------------------------------------------------------------------------
def haversine_km(lon1, lat1, lon2, lat2):
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = p2 - p1
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def _lerp(a, b, t):
    return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)


def resolve_coords(line, city, existing):
    """返回 {站名: (lon, lat)}；缺失/可疑的用相邻已解析站插值/外推。"""
    names = [s[0] for s in line["stations"]]
    for s in (line.get("branch_stations") or [])[1:]:
        if s[0] not in names:
            names.append(s[0])
    coords, misses = {}, []
    geo_kw = line.get("geo_kw", {})
    geocoded = set()
    for name in names:
        if name in existing:
            coords[name] = (existing[name]["lon"], existing[name]["lat"])
            continue
        kw = geo_kw.get(name, name)
        r = geocode(city, kw)
        if r:
            coords[name] = (r[0], r[1])
            geocoded.add(name)
            print(f"  geo   {name} -> {r[2]} ({r[0]:.5f},{r[1]:.5f})")
        else:
            misses.append(name)
    # 距离自检：相邻直线距离 >3km 的电车站坐标视为错配 POI，剔除改插值。
    # （有轨电车站间距普遍 0.3~2.5km，唯 THP1 长岭居段约 2.6km，阈值 3.0 安全）
    changed = True
    while changed:
        changed = False
        for i in range(len(names) - 1):
            a, b = names[i], names[i + 1]
            if a in coords and b in coords:
                d = haversine_km(*coords[a], *coords[b])
                if d > 3.0:
                    cand = b if b in geocoded else (a if a in geocoded else None)
                    if cand is not None:
                        geocoded.discard(cand)
                        del coords[cand]
                        misses.append(cand)
                        print(f"  reject {cand} (距邻站直线 {d:.1f}km，疑似错配 POI)")
                        changed = True
                        break
    for name in misses:
        idx = names.index(name)
        j = next((i for i in range(idx - 1, -1, -1) if names[i] in coords), None)
        k = next((i for i in range(idx + 1, len(names)) if names[i] in coords), None)
        if j is not None and k is not None:
            coords[name] = _lerp(coords[names[j]], coords[names[k]], (idx - j) / (k - j))
            print(f"  interp {name} ({names[j]}..{names[k]})")
        elif j is not None:
            j2 = next((i for i in range(j - 1, -1, -1) if names[i] in coords), None)
            if j2 is not None:
                span = j - j2
                step = ((coords[names[j]][0] - coords[names[j2]][0]) / span,
                        (coords[names[j]][1] - coords[names[j2]][1]) / span)
                coords[name] = (coords[names[j]][0] + step[0] * (idx - j),
                                coords[names[j]][1] + step[1] * (idx - j))
            else:
                coords[name] = (coords[names[j]][0] + 0.008, coords[names[j]][1] + 0.004)
            print(f"  extrap {name} (after {names[j]})")
        elif k is not None:
            k2 = next((i for i in range(k + 1, len(names)) if names[i] in coords), None)
            if k2 is not None:
                span = k2 - k
                step = ((coords[names[k]][0] - coords[names[k2]][0]) / span,
                        (coords[names[k]][1] - coords[names[k2]][1]) / span)
                coords[name] = (coords[names[k]][0] - step[0] * (k - idx),
                                coords[names[k]][1] - step[1] * (k - idx))
            else:
                coords[name] = (coords[names[k]][0] - 0.008, coords[names[k]][1] - 0.004)
            print(f"  extrap {name} (before {names[k]})")
        else:
            raise RuntimeError(f"{city} {line['key']}: 无法定位 {name}")
    return coords


def fill_distances(line, coords, report):
    """把 None 距离用 直线x1.25 估算。"""
    for seq in (line["stations"], line.get("branch_stations") or []):
        for i, st in enumerate(seq):
            if st[1] is None and i < len(seq) - 1:
                a, b = coords[seq[i][0]], coords[seq[i + 1][0]]
                d = max(0.15, round(haversine_km(a[0], a[1], b[0], b[1]) * 1.05, 3))
                st[1] = d
                report.append(f"{line['key']}\t{seq[i][0]} -> {seq[i+1][0]}\t≈{d}km(估算)")


def _mk_dir(key, idx, seq, start, end, is_loop, city):
    st = []
    n = len(seq)
    for i, (name, d) in enumerate(seq):
        nxt = d if (i < n - 1 or is_loop) else None
        st.append({"name": name, "next": nxt, "dwell_time": None, "city": city})
    return {"id": f"{key}_{idx}", "start": start, "end": end, "is_loop": is_loop,
            "is_fast": False, "direction_type": "", "station": st, "routings": [],
            "express_stops": [], "is_future": False, "is_future_removed": False,
            "connect_station": None, "via_directions": []}


def build_directions(line, city):
    """生成方向数组：普通线正/反 2 个；环线 2 个（B2 模式）；支线再补 2 个。"""
    key = line["key"]
    dirs = []
    seq = line["stations"]
    if line.get("loop"):
        # dir0 顺环: S0..S(n-1)，末站 next = 闭合缺口
        dirs.append(_mk_dir(key, len(dirs), seq, seq[0][0], seq[-1][0], True, city))
        # dir1 逆环: S0, S(n-1), ..., S1；nexts = [闭合缺口, d[n-2], ..., d[0]]
        rev = [[seq[0][0], seq[-1][1]]]
        for i in range(len(seq) - 1, 0, -1):
            rev.append([seq[i][0], seq[i - 1][1]])
        dirs.append(_mk_dir(key, len(dirs), rev, seq[0][0], rev[-1][0], True, city))
    else:
        dirs.append(_mk_dir(key, len(dirs), seq, seq[0][0], seq[-1][0], False, city))
        rev = [[seq[-1][0], None]]
        for i in range(len(seq) - 1, 0, -1):
            rev.append([seq[i - 1][0], seq[i][1] if i - 1 >= 0 else None])
        # rev[i] 的 next = seq 中对应正向区间距离
        rev = [[seq[-1 - j][0], (seq[len(seq) - 2 - j][1] if j < len(seq) - 1 else None)]
               for j in range(len(seq))]
        dirs.append(_mk_dir(key, len(dirs), rev, rev[0][0], rev[-1][0], False, city))
    for bseq in [line.get("branch_stations")] if line.get("branch_stations") else []:
        dirs.append(_mk_dir(key, len(dirs), bseq, bseq[0][0], bseq[-1][0], False, city))
        brev = [[bseq[-1 - j][0], (bseq[len(bseq) - 2 - j][1] if j < len(bseq) - 1 else None)]
                for j in range(len(bseq))]
        dirs.append(_mk_dir(key, len(dirs), brev, brev[0][0], brev[-1][0], False, city))
    return dirs


def auto_fare_segments(line):
    """XJ/YT1: 里程>=fare_auto_km 的站对补分段票价（双向）。"""
    lim = line.get("fare_auto_km")
    if not lim:
        return []
    seq = line["stations"]
    cum = [0.0]
    for _, d in seq[:-1]:
        cum.append(cum[-1] + d)
    rules = []
    for i in range(len(seq)):
        for j in range(i + 1, len(seq)):
            if cum[j] - cum[i] >= lim:
                for f, t in ((seq[i][0], seq[j][0]), (seq[j][0], seq[i][0])):
                    rules.append({"line": line["key"], "all": False,
                                  "fare": line["fare_auto_fare"],
                                  "segment": {"from": f, "to": t}})
    return rules


def main():
    report = []
    total_new_stations = 0
    for city, lines in TRAMS.items():
        path = os.path.join(MAP_DIR, f"{city}地铁.json")
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        existing = {s["name"]: s for s in data["stations"]}
        for line in lines:
            print(f"== {city} {line['key']} {line['name']} ==")
            if line["key"] in data["lines"]:
                raise SystemExit(f"{line['key']} 已存在，拒绝重复注入")
            coords = resolve_coords(line, city, existing)
            fill_distances(line, coords, report)
            dirs = build_directions(line, city)
            lobj = {
                "name": line["name"], "english_name": None, "city": "", "color": line["color"],
                "open_year": line["open_year"], "maxspeed": 70,
                "formation": line["formation"], "power_kw": 0, "brake": 0, "special": True,
                "disabled": False, "pending": [], "image": "", "link": line["link"],
                "resource_links": [], "direction": dirs,
            }
            data["lines"][line["key"]] = lobj
            # 新站点
            pending = set(line.get("pending", []))
            all_seq = line["stations"] + [s for s in (line.get("branch_stations") or [])[1:]]
            for name, _ in all_seq:
                if name not in existing:
                    lon, lat = coords[name]
                    existing[name] = {"name": name, "lon": round(lon, 6), "lat": round(lat, 6),
                                      "city": city, "otherNames": [], "lines": [], "link": []}
                    data["stations"].append(existing[name])
                    total_new_stations += 1
                    print(f"  new   {name} ({lon:.5f},{lat:.5f})")
            # 维护 stations[].lines（深圳全程、pending 站各城）
            for d in dirs:
                for st in d["station"]:
                    s = existing[st["name"]]
                    if city == "深圳" and st["name"] not in pending:
                        if not any(e.get("id") == line["key"] and e.get("start") == d["start"]
                                   for e in s["lines"]):
                            s["lines"].append({"id": line["key"], "start": d["start"],
                                               "end": d["end"]})
                    if st["name"] in pending:
                        plines = s.get("lines") or []
                        if not any(e.get("id") == line["key"] and e.get("start") == d["start"]
                                   for e in plines):
                            plines.append({"id": line["key"], "start": d["start"],
                                           "end": d["end"], "status": "pending"})
                        s["lines"] = plines
            # history
            data["history"]["canon"][line["key"]] = f"{line['key']}_0"
            data["history"]["ops"].extend(line["history"])
            # 价格
            price = data.setdefault("price", {})
            sl = price.setdefault("specialLines", [])
            sl.append({"line": line["key"], "all": True, "fare": line["fare_all"]})
            sl.extend(auto_fare_segments(line))
        # 虚拟换乘 / OUT
        for a, b, t, sc in VIRTUAL_ADDS.get(city, []):
            data["virtual_transfers"].append({"station_a": a, "station_b": b, "time_minutes": t,
                                              "security_check": sc, "via_directions": None})
        for st, f, t, sec in OUT_ADDS.get(city, []):
            data["transfers"].append({"station": st, "from": f, "to": t, "type": "OUT",
                                      "time": sec})
        data["update_date"] = "2026-12-02"
        if not DRY_RUN:
            with open(path, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=1)
            print(f"saved {path}")
        else:
            print(f"[dry-run] {path}")
        print()

    print("---- 估算距离明细 ----")
    for r in report:
        print(r)
    n_lines = sum(len(v) for v in TRAMS.values())
    print(f"\n共注入 {n_lines} 条有轨电车线路，新增 {total_new_stations} 个站点")
    if DRY_RUN:
        print("(dry-run 未写盘)")


if __name__ == "__main__":
    main()
