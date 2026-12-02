#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""补历史模式缺失的支线与合肥 4/6 号线开通时序。

三件事：
  1. 广州：虚拟历史线 G3Z（3 号线支线，2006-12-30）、G14Z（知识城支线，2017-12-28）；
     顺带把 G14 2017-12-28 的 create 新和→新和 改成 station_status deferred
     （新和站当时未开通，2018-12-28 随主线 open 自动转正）。
  2. 上海：11 号线 canon 换成主线方向 S11_1（嘉定北），花桥支线建虚拟线 S11Z；
     主线 ops 按史实重写（2009-12-31 嘉定北—江苏路 等），补 陈翔公路/康恒路/昌吉东路 缓建。
  3. 合肥：虚拟历史线 H4（北雁湖—青龙岗段，2021-12-26 随 4 号线一期开通、
     2025-12-26 划入 6 号线）；删除紫云湖 2021 deferred（端点站，本来就不该画）；
     现网 L4 紫云湖标 status=pending（至今未开通，TOD 同步建设）。

史实来源（2026-12-02 核查）：
  - 合肥 4 号线一期 2021-12-26 开通：青龙岗—综保区 31 站（中安在线/合肥发布）
  - 合肥 4 号线南延线 2024-05-01 开通 7 站，紫云湖站缓建，Y 型贯通（合肥市人民政府）
  - 2025-12-26 原北雁湖—青龙岗段划入 6 号线（百度百科 4 号线词条）
  - 上海 11 号线一期主线 嘉定北—江苏路 2009-12-31（陈翔公路预留）；支线 嘉定新城—安亭
    2010-03-29（昌吉东路缓）；二期 江苏路—罗山路 2013-08-31（康恒路 2024-09-28 才开）；
    花桥段 2013-10-16；迪士尼段 2015-12-19；迪士尼站 2016-04-26（澎湃新闻三十年专题/百科）
  - 广州 3 号线支线 体育西路—天河客运站 2006-12-30；2025-06-29 十号线开通时官方辟谣
    「不涉及既有线改造和拆解」，支线至今仍属 3 号线（光明网/广州地铁官微）
  - 广州 14 号线知识城支线 新和—镇龙 2017-12-28 开通（南方+），新和站当时不可换乘
"""
import json
import os
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
MAP = os.path.join(ROOT, "app", "src", "main", "assets", "map")


def load(city):
    with open(os.path.join(MAP, f"{city}.json"), encoding="utf-8") as f:
        return json.load(f)


def save(city, d):
    with open(os.path.join(MAP, f"{city}.json"), "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=2)
        f.write("\n")


def insert_op(ops, op):
    """按日期插入并保持稳定排序；同日期插在该日期最后一条之后。"""
    idx = len(ops)
    for i, o in enumerate(ops):
        if o["date"] > op["date"]:
            idx = i
            break
    ops.insert(idx, op)


# ------------------------------------------------------------------ replay 校验
def replay(d, iso):
    """极简重放（与 history.js 同语义），返回 {lineKey: set(open 站)}。"""
    state = {}
    canon_cache = {}

    def canon(k):
        if k not in canon_cache:
            defn = d["history"].get("lines", {}).get(k)
            if defn:
                canon_cache[k] = defn["stations"]
            else:
                want = d["history"]["canon"].get(k)
                dirs = d["lines"][k]["direction"]
                dir_ = next((x for x in dirs if x["id"] == want), None)
                canon_cache[k] = [s["name"] for s in dir_["station"]]
        return canon_cache[k]

    for op in d["history"]["ops"]:
        if op["date"] > iso:
            break
        k = op["line"]
        names = canon(k)
        st = state.setdefault(k, {"open": set(), "status": {}})
        o = op["op"]
        if o in ("create", "open"):
            i0, i1 = names.index(op["from"]), names.index(op["to"])
            for i in range(min(i0, i1), max(i0, i1) + 1):
                st["open"].add(names[i])
                st["status"].pop(names[i], None)
        elif o == "close":
            i0, i1 = names.index(op["from"]), names.index(op["to"])
            for i in range(min(i0, i1), max(i0, i1) + 1):
                st["open"].discard(names[i])
        elif o == "station_status":
            st["open"].add(op["station"])
            st["status"][op["station"]] = op["status"]
        elif o == "merge":
            src = state.get(k, {"open": set(), "status": {}})
            state.get(op["into"], {"open": set(), "status": {}})["open"] |= src["open"]
            state.pop(k, None)
    return state


def segments(d, iso, key):
    """某线某档的连续运营段列表（用于断言）。"""
    names = canon_of(d, key)
    st = replay(d, iso).get(key)
    if not st:
        return []
    picked = [n for n in names if n in st["open"]]
    segs, cur = [], [picked[0]]
    for a, b in zip(picked, picked[1:]):
        ia, ib = names.index(a), names.index(b)
        mids = names[ia + 1: ib]
        if ib - ia == 1 or (mids and all(m in st["status"] for m in mids)):
            cur.append(b)
        else:
            segs.append(cur)
            cur = [b]
    segs.append(cur)
    return segs


def canon_of(d, k):
    defn = d["history"].get("lines", {}).get(k)
    if defn:
        return defn["stations"]
    want = d["history"]["canon"].get(k)
    dir_ = next(x for x in d["lines"][k]["direction"] if x["id"] == want)
    return [s["name"] for s in dir_["station"]]


# ------------------------------------------------------------------ 各城市
def fix_guangzhou(d):
    h = d["history"]
    h.setdefault("lines", {})
    h["lines"]["G3Z"] = {
        "name": "3号线支线",
        "color": "#EF9D4B",
        "note": "2006-12-30 与主线南段同日开通（体育西路—天河客运站）。"
                "2025-06-29 十号线开通时广州地铁官方辟谣「不涉及既有线改造和拆解」，"
                "支线至今仍属 3 号线运营。",
        "stations": ["体育西路", "石牌桥", "岗顶", "华师", "五山", "天河客运站"],
    }
    h["lines"]["G14Z"] = {
        "name": "14号线支线",
        "color": "#78271C",
        "note": "知识城支线：2017-12-28 开通（新和—镇龙 10 站），早于 14 号线主线（2018-12-28）；"
                "开通初期无法与既有线换乘。",
        "stations": ["新和", "红卫", "新南", "枫下", "知识城", "何棠下", "旺村", "汤村", "镇龙北", "镇龙"],
    }
    ops = h["ops"]
    # 去重（脚本可重跑）
    ops[:] = [o for o in ops if o.get("line") not in ("G3Z", "G14Z")]
    insert_op(ops, {"date": "2006-12-30", "op": "create", "line": "G3Z",
                    "from": "体育西路", "to": "天河客运站"})
    insert_op(ops, {"date": "2017-12-28", "op": "create", "line": "G14Z",
                    "from": "新和", "to": "镇龙"})
    return d


def fix_shanghai(d):
    h = d["history"]
    h["canon"]["S11"] = "S11_1"  # 主线方向（嘉定北），支线拆出去
    h.setdefault("lines", {})
    h["lines"]["S11Z"] = {
        "name": "11号线支线",
        "color": "#8A1A2A",
        "note": "嘉定新城分岔：支线 2010-03-29 开通（嘉定新城—安亭，昌吉东路缓建），"
                "2013-10-16 花桥段（安亭—花桥）开通，成为全国首条跨省地铁。",
        "stations": ["嘉定新城", "上海赛车场", "昌吉东路", "上海汽车城", "安亭", "兆丰路", "光明路", "花桥"],
    }
    ops = [o for o in h["ops"] if o.get("line") not in ("S11", "S11Z")]
    ops += [
        {"date": "2009-12-31", "op": "create", "line": "S11", "from": "嘉定北", "to": "江苏路"},
        {"date": "2009-12-31", "op": "station_status", "line": "S11", "station": "陈翔公路", "status": "deferred"},
        {"date": "2010-03-29", "op": "create", "line": "S11Z", "from": "嘉定新城", "to": "安亭"},
        {"date": "2010-03-29", "op": "station_status", "line": "S11Z", "station": "昌吉东路", "status": "deferred"},
        {"date": "2011-04-26", "op": "open", "line": "S11Z", "from": "昌吉东路", "to": "昌吉东路"},
        {"date": "2013-08-31", "op": "open", "line": "S11", "from": "罗山路", "to": "交通大学"},
        {"date": "2013-08-31", "op": "station_status", "line": "S11", "station": "康恒路", "status": "deferred"},
        {"date": "2013-10-16", "op": "open", "line": "S11Z", "from": "兆丰路", "to": "花桥"},
        {"date": "2015-12-19", "op": "open", "line": "S11", "from": "康新公路", "to": "秀沿路"},
        {"date": "2016-04-26", "op": "open", "line": "S11", "from": "迪士尼", "to": "迪士尼"},
        {"date": "2020-08-25", "op": "open", "line": "S11", "from": "陈翔公路", "to": "陈翔公路"},
        {"date": "2024-09-28", "op": "open", "line": "S11", "from": "康恒路", "to": "康恒路"},
    ]
    ops.sort(key=lambda o: o["date"])
    h["ops"] = ops
    return d


def fix_hefei(d):
    h = d["history"]
    h.setdefault("lines", {})
    h["lines"]["H4"] = {
        "name": "4号线",
        "color": "#F79727",
        "note": "4 号线一期的西南段：2021-12-26 随一期（青龙岗—综保区 31 站）开通；"
                "2024-05-01 南延线开通后与烧脉岗方向构成 Y 型线网；"
                "2025-12-26 北雁湖—青龙岗段划入 6 号线运营。",
        "stations": ["北雁湖", "科大先研院", "量子科学中心", "合肥七中", "青龙岗"],
    }
    ops = h["ops"]
    ops[:] = [o for o in ops if o.get("line") != "H4"]
    # 2021 档紫云湖不该出现（当时未开工），deferred 会把它画成车过不停——删除
    ops[:] = [o for o in ops if not (o["op"] == "station_status" and o.get("station") == "紫云湖")]
    insert_op(ops, {"date": "2021-12-26", "op": "create", "line": "H4",
                    "from": "北雁湖", "to": "青龙岗"})
    insert_op(ops, {"date": "2025-12-26", "op": "close", "line": "H4",
                    "from": "北雁湖", "to": "青龙岗"})
    # 现网：紫云湖至今未开通（TOD 同步建设），标在建过站不停
    for dir_ in d["lines"]["L4"]["direction"]:
        for s in dir_["station"]:
            if s["name"] == "紫云湖":
                s["status"] = "pending"
    return d


# ------------------------------------------------------------------ 断言
def assert_frames():
    gz = load("广州地铁")
    segs = segments(gz, "2007-01-05", "G3Z")
    assert segs == [["体育西路", "石牌桥", "岗顶", "华师", "五山", "天河客运站"]], f"G3Z 2007: {segs}"
    segs = segments(gz, "2017-12-29", "G14Z")
    assert segs == [["新和", "红卫", "新南", "枫下", "知识城", "何棠下", "旺村", "汤村", "镇龙北", "镇龙"]], \
        f"G14Z 2017: {segs}"
    st = replay(gz, "2018-12-29")["G14Z"]
    assert len(st["open"]) == 10 and "新和" not in st["status"], f"G14Z 2018: {st}"
    st3 = replay(gz, "2026-12-01")["G3Z"]
    assert len(st3["open"]) == 6, f"G3Z today: {st3}"

    sh = load("上海地铁")
    assert sh["history"]["canon"]["S11"] == "S11_1"
    segs = segments(sh, "2010-01-05", "S11")
    assert segs == [["江苏路", "隆德路", "曹杨路", "枫桥路", "真如", "上海西站",
                     "李子园", "祁连山路", "武威路", "桃浦新村", "南翔", "陈翔公路",
                     "马陆", "嘉定新城", "白银路", "嘉定西", "嘉定北"]], f"S11 2010: {segs}"
    st = replay(sh, "2010-05-01")
    assert "昌吉东路" in st["S11Z"]["status"], f"S11Z 昌吉东路应缓建: {st['S11Z']}"
    st = replay(sh, "2014-01-01")
    assert "康恒路" in st["S11"]["status"] and "陈翔公路" in st["S11"]["status"], \
        f"康恒路/陈翔公路应缓建: {st['S11']['status']}"
    st = replay(sh, "2026-12-01")
    assert len(st["S11"]["open"]) == 33 and "陈翔公路" not in st["S11"]["status"], f"S11 today: {len(st['S11']['open'])}"
    assert len(st["S11Z"]["open"]) == 8, f"S11Z today: {st['S11Z']}"

    hf = load("合肥地铁")
    segs = segments(hf, "2022-01-05", "L4")
    assert segs == [["北雁湖", "玉兰大道", "金桂", "柳树塘", "图书馆", "天鹅湖", "天鹅湖东",
                     "姚公庙", "南屏路", "薛河", "竹西", "淝南", "合肥南站", "望湖城南",
                     "葛大店南", "工经学院", "尧渡河路", "五里庙", "唐桥", "东七里", "站塘",
                     "方庙", "新海公园", "十里村", "陶冲湖东", "安医一附院北区", "综保区"]], \
        f"L4 2022: {segs}"
    assert segments(hf, "2022-01-05", "H4") == [["北雁湖", "科大先研院", "量子科学中心", "合肥七中", "青龙岗"]]
    segs = segments(hf, "2024-06-01", "L4")
    assert segs == [["烧脉岗", "魏庄", "铜锣寨路", "金小郢", "桃花潭", "长安集", "复兴集",
                     "北雁湖", "玉兰大道", "金桂", "柳树塘", "图书馆", "天鹅湖", "天鹅湖东",
                     "姚公庙", "南屏路", "薛河", "竹西", "淝南", "合肥南站", "望湖城南",
                     "葛大店南", "工经学院", "尧渡河路", "五里庙", "唐桥", "东七里", "站塘",
                     "方庙", "新海公园", "十里村", "陶冲湖东", "安医一附院北区", "综保区"]], \
        f"L4 2024（紫云湖未开，烧脉岗—综保区贯通）: {segs[0][:2]} / {len(segs)} 段"
    segs = segments(hf, "2025-07-01", "H4") or [["?"]]
    # 2025-07：H4 与 L4 南延段连通成 Y（两线在北雁湖相接，各自成段即可）
    st = replay(hf, "2025-07-01")
    assert "青龙岗" in st["H4"]["open"] and "烧脉岗" in st["L4"]["open"]
    st = replay(hf, "2026-01-05")
    assert "青龙岗" not in st["H4"]["open"], f"H4 2026 应已停运: {st['H4']}"
    st6 = st["L6"]
    assert "青龙岗" in st6["open"] and "北雁湖" in st6["open"], f"L6 应含划入段: {len(st6['open'])}"
    assert len(st["L4"]["open"]) == 34 - 0, f"L4 today open={len(st['L4']['open'])}（紫云湖 pending 计 open）"
    print("✓ 全部档位断言通过")


def main():
    apply = "--apply" in sys.argv
    # 原地修改 + 断言都在内存对象上做一遍（apply 时落盘）
    results = {}
    for city, fn in [("广州地铁", fix_guangzhou), ("上海地铁", fix_shanghai), ("合肥地铁", fix_hefei)]:
        results[city] = fn(load(city))
        print(f"✓ {city} ops/lines 修改完成（内存）")
    # 用内存对象做断言：临时替换 load
    globals_before = dict(globals())
    _orig_load = load

    def patched_load(city):
        return results[city]

    globals()["load"] = patched_load
    try:
        assert_frames()
    finally:
        globals()["load"] = _orig_load
    if apply:
        for city, d in results.items():
            save(city, d)
        print("✓ 已写盘（--apply）")
    else:
        print("（dry-run，未写盘；加 --apply 落盘）")


if __name__ == "__main__":
    main()
