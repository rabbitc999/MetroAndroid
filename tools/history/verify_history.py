#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""往返校验：用 ops 推导出来的快照，必须和「独立史料」对得上。

三道检查：
  1. 独立日期对账：derive(今天) 的每一站，都要能在维基逐站开通日期里找到且日期 <= 今天；
     反过来，日期 <= 今天的站必须也都在 derive(今天) 里。—— 抓 ops 漏写
  2. 硬断言：1969 / 1973 / 1984 / 1987 / 1999 / 2000 六档的站数、端点、断口
  3. 结构合法：所有站都在规范站序里，区间不越界，create 只有一次

用法：python tools/history/verify_history.py
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from apply_history import CANON, canonical_names  # noqa: E402
from gen_events import DEFERRED, EXTRA_DEFERRED, OVERRIDE, load_dates, lookup, WIKI_SRC, EXTRA_SRC  # noqa: E402

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
MAP = os.path.join(ROOT, "app", "src", "main", "assets", "map", "北京地铁.json")
TODAY = "2026-12-01"

_fail = []


def check(cond, msg):
    if not cond:
        _fail.append(msg)
    return cond


# ---------------------------------------------------------------- derive
def derive(hist, canon_names, date, default_name=None):
    """ops 重放 -> {lineKey: {name, stations:[{name,status}], } }"""
    state = {}
    for op in hist["ops"]:
        if op["date"] > date:
            break
        k = op["line"]
        kind = op["op"]
        if kind == "create":
            st = state.setdefault(k, {"name": op.get("name") or k, "open": set(), "status": {}})
            if op.get("name"):
                st["name"] = op["name"]
            names = canon_names[k]
            i0, i1 = names.index(op["from"]), names.index(op["to"])
            rng = names[min(i0, i1):max(i0, i1) + 1]
            st["open"].update(rng)
            for n in rng:
                st["status"].pop(n, None)
        elif kind == "open":
            st = state[k]
            names = canon_names[k]
            i0, i1 = names.index(op["from"]), names.index(op["to"])
            rng = names[min(i0, i1):max(i0, i1) + 1]
            st["open"].update(rng)
            for n in rng:
                st["status"].pop(n, None)
        elif kind == "close":
            st = state[k]
            names = canon_names[k]
            i0, i1 = names.index(op["from"]), names.index(op["to"])
            st["open"].difference_update(names[min(i0, i1):max(i0, i1) + 1])
        elif kind == "station_status":
            st = state[k]
            st["open"].add(op["station"])
            if op["status"] == "operating":
                st["status"].pop(op["station"], None)
            else:
                st["status"][op["station"]] = op["status"]
        elif kind == "rename":
            state[k]["name"] = op["name"]
        elif kind == "merge":
            src = state.pop(k)
            into = op.get("into")
            if into:
                dst = state.setdefault(into, {"name": into, "open": set(), "status": {}})
                dst["open"] |= src["open"]
                dst["status"].update(src["status"])
                if op.get("name"):
                    dst["name"] = op["name"]
        # service: 只改文案，不动几何
    out = {}
    for k, st in state.items():
        names = canon_names[k]
        sts = [n for n in names if n in st["open"]]
        if not sts:
            continue
        out[k] = {
            "name": st["name"] if st["name"] != k else (default_name or {}).get(k, k),
            "stations": [dict(name=n, **({"status": st["status"][n]} if n in st["status"] else {}))
                         for n in sts],
        }
    return out


def segments(names, canon_names, loop=False):
    """把快照里的站按规范站序切成「运营区段」。

    隔 1 个未开通站（如 6 号线北京通州站）不断开 —— 车照过，只是不停；
    隔 2 站及以上才断（14 号线东段/西段分段运营）。环线首尾相接算一段。
    """
    if not names:
        return []
    idx = [canon_names.index(n) for n in names]
    segs, cur = [], [names[0]]
    for a, b, na in zip(idx, idx[1:], names[1:]):
        if 0 < b - a <= 2:
            cur.append(na)
        else:
            segs.append(cur)
            cur = [na]
    segs.append(cur)
    if loop and len(segs) > 1 and idx[0] == 0 and idx[-1] == len(canon_names) - 1:
        segs[0] = segs[-1] + segs[0]
        segs.pop()
    return segs


def main():
    d = json.load(open(MAP, encoding="utf-8"))
    hist = d["history"]
    canon_names = canonical_names(d, hist["lines"])
    by = load_dates()

    # ---------- 3. 结构合法 ----------
    seen = set()
    for op in hist["ops"]:
        k = op["line"]
        if not check(k in canon_names, "未知线 %s" % k):
            continue
        names = canon_names[k]
        for f in ("from", "to"):
            if f in op:
                check(op[f] in names, "%s %s 的 %s=%s 不在规范站序" % (op["date"], k, f, op[f]))
        if "station" in op:
            check(op["station"] in names, "%s %s %s 不在规范站序" % (op["date"], k, op["station"]))
        if op["op"] == "create":
            check(k not in seen, "%s 重复 create" % k)
            seen.add(k)

    # ---------- 1. 独立日期对账 ----------
    default_name = {k: v["name"] for k, v in d["lines"].items()}
    LOOP = set()
    for k, v in d["lines"].items():
        for dd in v["direction"]:
            if dd["id"] == CANON.get(k) and dd.get("is_loop"):
                LOOP.add(k)
    today_snap = derive(hist, canon_names, TODAY, default_name)
    never_open = {(k, s) for _, k, s, _st, _n in DEFERRED}
    mismatch = 0
    for k, line in d["lines"].items():
        mp = dict(by.get(WIKI_SRC.get(k, ""), {}))
        if k in EXTRA_SRC:
            mp.update(by.get(EXTRA_SRC[k], {}))
        expect = set()
        for n in canon_names[k]:
            dt = OVERRIDE.get((k, n)) or lookup(mp, n)
            if (dt and dt <= TODAY) or (k, n) in never_open:
                expect.add(n)
        got = {s["name"] for s in today_snap.get(k, {"stations": []})["stations"]}
        if expect != got:
            mismatch += 1
            miss, extra = sorted(expect - got), sorted(got - expect)
            _fail.append("B1 %s 对账不一致：缺 %s / 多 %s" % (k, miss[:5], extra[:5]))
    # 历史线：不该出现在今天
    for k in hist["lines"]:
        check(k not in today_snap, "%s 已并入别的线，不该出现在今天" % k)

    # ---------- 2. 硬断言 ----------
    def snap(dt):
        return derive(hist, canon_names, dt, default_name)

    s69 = snap("1969-10-01")
    check(list(s69) == ["H_YQ"], "1969-10-01 应该只有一期工程，实际 %s" % list(s69))
    check(len(s69["H_YQ"]["stations"]) == 17, "1969-10-01 应该 17 站，实际 %d" % len(s69["H_YQ"]["stations"]))
    check(s69["H_YQ"]["stations"][0]["name"] == "北京站", "1969 东端应是北京站")
    check(s69["H_YQ"]["stations"][-1]["name"] == "古城", "1969 西端应是古城")
    check(s69["H_YQ"]["stations"][-1].get("display") is None, "display 由 lines 定义提供，不在 op 里")

    s73 = snap("1973-04-23")
    check(len(s73["H_YQ"]["stations"]) == 18, "1973 应该 18 站，实际 %d" % len(s73["H_YQ"]["stations"]))

    s84 = snap("1984-09-20")
    check(len(s84["H_YQ"]["stations"]) == 18, "1984 一期应该 18 站")
    check(len(s84["B2"]["stations"]) == 12, "1984 环线北半环应该 12 站，实际 %d" % len(s84["B2"]["stations"]))
    check(len(segments([x["name"] for x in s84["B2"]["stations"]], canon_names["B2"], True)) == 1,
          "1984 环线北半环应该是一整段（首尾相接）")

    s87 = snap("1987-12-28")
    check("H_YQ" not in s87, "1987 一期应该已拆解")
    b1 = [x["name"] for x in s87["B1"]["stations"]]
    check(len(b1) == 12, "1987 一线应该 12 站，实际 %d" % len(b1))
    check(b1[0] == "复兴门" and b1[-1] == "苹果园",
          "1987 一线应是复兴门—苹果园（按规范站序），实际 %s—%s" % (b1[0], b1[-1]))
    check("复兴门" in b1 and "苹果园" in b1, "1987 一线应含苹果园与复兴门")
    b2 = [x["name"] for x in s87["B2"]["stations"]]
    check(len(b2) == 18, "1987 环线应该 18 站成环，实际 %d" % len(b2))
    check(s87["B1"]["name"] == "一线", "1987 线名应为一线")

    s99 = snap("1999-09-28")
    b1 = [x["name"] for x in s99["B1"]["stations"]]
    fb = [x["name"] for x in s99["H_FB"]["stations"]]
    check(b1[0] == "西单" and b1[-1] == "苹果园", "1999 一线应是西单—苹果园，实际 %s—%s" % (b1[0], b1[-1]))
    check(fb[0] == "天安门西" and fb[-1] == "四惠东", "1999 复八线应是天安门西—四惠东")
    check(len(fb) == 10, "1999 复八线应该 10 站，实际 %d" % len(fb))
    check("天安门西" not in b1, "1999 断口：一线不该含天安门西")

    s00a = snap("2000-02-16")
    xd = [x for x in s00a["B1"]["stations"] if x["name"] == "西单"]
    check(xd and xd[0].get("status") == "closed", "2000-02-16 西单应为 closed")

    s00b = snap("2000-06-28")
    check("H_FB" not in s00b, "2000-06-28 复八线应已并入一线")
    b1 = [x["name"] for x in s00b["B1"]["stations"]]
    check(len(b1) == 23, "2000-06-28 一线应该 23 站，实际 %d" % len(b1))
    check(len(segments(b1, canon_names["B1"])) == 1, "2000-06-28 一线应贯通为一整段")

    # ---------- 汇总 ----------
    print("ops %d / lines %d / canon %d" % (len(hist["ops"]), len(hist["lines"]), len(hist["canon"])))
    print("derive(%s)：%d 条线 / %d 站" % (
        TODAY, len(today_snap), sum(len(v["stations"]) for v in today_snap.values())))
    defc = sum(1 for v in today_snap.values() for s in v["stations"] if s.get("status") == "deferred")
    print("其中暂缓开通 %d 站" % defc)
    for k, v in today_snap.items():
        segs = segments([x["name"] for x in v["stations"]], canon_names[k], k in LOOP)
        flag = "" if len(segs) == 1 else "  ← %d 段" % len(segs)
        print("  %-4s %-14s %2d 站%s" % (k, v["name"], len(v["stations"]), flag))

    if _fail:
        print("\n✗ %d 项不通过：" % len(_fail))
        for m in _fail:
            print("   -", m)
        return 1
    print("\n✓ 全部通过")
    return 0


if __name__ == "__main__":
    sys.exit(main())
