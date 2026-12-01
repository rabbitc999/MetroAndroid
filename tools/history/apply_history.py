#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把 tools/history/北京.events.csv 校验、排序、写进 北京地铁.json 的 history 节点。

只写差量：history.ops（CRUD 事件流）+ history.lines（已消失的线）+ history.canon（规范站序）。
快照不落盘，运行时由 map.js 的 derive(date) 推导。

用法：
  python tools/history/apply_history.py           # 校验 + 写入
  python tools/history/apply_history.py --check    # 只校验，不写
"""
import csv
import json
import os
import re
import sys
from datetime import date as _date

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
MAP = os.path.join(ROOT, "app", "src", "main", "assets", "map", "北京地铁.json")
EVENTS = os.path.join(ROOT, "tools", "history", "北京.events.csv")
LINES = os.path.join(ROOT, "tools", "history", "北京.lines.json")

# 规范站序：多向线路里取哪一条 direction 当作物理顺序
CANON = {
    "B1": "B1_0", "B2": "B2_0", "B3": "B3_0", "B4": "B4_0", "B5": "B5_0",
    "B6": "B6_0", "B7": "B7_0", "B8": "B8_0", "B9": "B9_0", "B10": "B10_0",
    "B11": "B11_0", "B12": "B12_0", "B13": "B13_0", "B14": "B14_0",
    "B15": "B15_0", "B16": "B16_0", "B17": "B17_0", "B18": "B18_0",
    "B19": "B19_2", "B22": "B22_1", "FS": "FS_0", "SD": "SD_0", "CP": "CP_0",
    "YZ": "YZ_0", "YF": "YF_0", "DXJ": "DXJ_1", "S1": "S1_2",
}

OPS = {"create", "open", "close", "station_status", "rename", "service", "merge"}
STATUS = {"deferred", "closed", "operating"}
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


class Fail(Exception):
    pass


def fail(msg):
    raise Fail(msg)


def canonical_names(map_json, hist_lines):
    """lineKey -> 规范站序（今名列表）"""
    out = {}
    for k, v in map_json["lines"].items():
        dirs = {d["id"]: d for d in v["direction"]}
        ds = dirs.get(CANON.get(k)) or max(v["direction"], key=lambda x: len(x["station"]))
        out[k] = [s["name"] for s in ds["station"]]
    for k, v in hist_lines.items():
        if k.startswith("_"):
            continue
        out[k] = list(v["stations"])
    return out


def load_rows():
    rows = []
    with open(EVENTS, encoding="utf-8") as f:
        for i, r in enumerate(csv.DictReader(f), start=2):
            rows.append((i, r))
    return rows


def build(map_json, hist_lines):
    canon = canonical_names(map_json, hist_lines)
    seen_create = {}
    seen_status = set()
    ops = []
    for ln, r in load_rows():
        d, op, key = r["date"].strip(), r["op"].strip(), r["line"].strip()
        if not DATE_RE.match(d):
            fail("第 %d 行：日期格式必须是 YYYY-MM-DD，实际 %r" % (ln, d))
        try:
            _date.fromisoformat(d)
        except ValueError:
            fail("第 %d 行：%s 不是合法日期" % (ln, d))
        if op not in OPS:
            fail("第 %d 行：未知 op %r" % (ln, op))
        if key not in canon:
            fail("第 %d 行：未知 line %r（不在 lines{} 也不在 北京.lines.json）" % (ln, key))
        names = canon[key]
        o = {"date": d, "op": op, "line": key}

        if op in ("open", "close"):
            a, b = r["from"].strip(), r["to"].strip()
            for nm in (a, b):
                if not nm:
                    fail("第 %d 行：%s 必须给 from/to" % (ln, op))
                if nm not in names:
                    fail("第 %d 行：%s 不在 %s 的规范站序里（%s）" % (ln, nm, key, "、".join(names[:6]) + "…"))
            i0, i1 = names.index(a), names.index(b)
            if i0 > i1:
                a, b = b, a
            o.update({"from": a, "to": b})

        elif op == "create":
            if key in seen_create:
                fail("第 %d 行：%s 在 %s 已经 create 过了" % (ln, key, seen_create[key]))
            seen_create[key] = d
            a, b = r["from"].strip(), r["to"].strip()
            if not (a and b):
                fail("第 %d 行：create 必须给 from/to" % ln)
            for nm in (a, b):
                if nm not in names:
                    fail("第 %d 行：%s 不在 %s 的规范站序里" % (ln, nm, key))
            if names.index(a) > names.index(b):
                a, b = b, a
            o.update({"from": a, "to": b})
            if r["name"].strip():
                o["name"] = r["name"].strip()

        elif op == "station_status":
            st = r["station"].strip()
            if not st:
                fail("第 %d 行：station_status 必须给 station" % ln)
            if st not in names:
                fail("第 %d 行：%s 不在 %s 的规范站序里" % (ln, st, key))
            status = r.get("status", "").strip() or "operating"
            if status not in STATUS:
                fail("第 %d 行：status 必须是 %s 之一，实际 %r" % (ln, "/".join(sorted(STATUS)), status))
            if (key, st, d) in seen_status:
                fail("第 %d 行：%s 在 %s 同一天有两条 station_status" % (ln, st, d))
            seen_status.add((key, st, d))
            o.update({"station": st, "status": status})

        elif op == "rename":
            nm = r["name"].strip()
            if not nm:
                fail("第 %d 行：rename 必须给 name" % ln)
            o["name"] = nm

        elif op == "merge":
            into = r["to"].strip()
            if into and into not in canon:
                fail("第 %d 行：merge 的 into=%r 不存在" % (ln, into))
            if into:
                o["into"] = into
            if r["name"].strip():
                o["name"] = r["name"].strip()

        if r["note"].strip():
            o["note"] = r["note"].strip()
        if r["source"].strip():
            o["src"] = r["source"].strip()
        ops.append(o)

    for k, nm in CANON.items():
        if k in canon and k not in seen_create and k not in ("B18", "B22"):
            pass  # 允许缺 create（该线尚未开通，如 22 号线）
    ops.sort(key=lambda o: o["date"])
    return ops, canon


def main():
    check_only = "--check" in sys.argv
    raw = open(MAP, encoding="utf-8").read()
    map_json = json.loads(raw)
    hist_lines = json.load(open(LINES, encoding="utf-8"))
    try:
        ops, canon = build(map_json, hist_lines)
    except Fail as e:
        print("✗ 校验失败：" + str(e), file=sys.stderr)
        return 1

    map_json["history"] = {
        "axis": "service",
        "canon": {k: CANON[k] for k in CANON if k in map_json["lines"]},
        "ops": ops,
        "lines": {k: v for k, v in hist_lines.items() if not k.startswith("_")},
    }
    out = json.dumps(map_json, ensure_ascii=False, indent=2)
    if check_only:
        print("✓ 校验通过：%d 条 op，%d 条历史线" % (len(ops), len(map_json["history"]["lines"])))
        return 0
    open(MAP, "w", encoding="utf-8", newline="\n").write(out)
    n_open = sum(1 for o in ops if o["op"] == "open")
    n_def = sum(1 for o in ops if o.get("status") == "deferred")
    print("✓ 写入 history：%d 条 op（open %d / 暂缓 %d），%d 条历史线，%d 字节" % (
        len(ops), n_open, n_def, len(map_json["history"]["lines"]),
        len(json.dumps(map_json["history"], ensure_ascii=False))))
    return 0


if __name__ == "__main__":
    sys.exit(main())
