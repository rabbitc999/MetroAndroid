#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""恢复四城 history（unify_maps 曾剥掉该字段），并重新拼入有轨电车 history。

步骤:
  1. git show HEAD:<map> 提取旧 history（axis/canon/ops/lines）
  2. 追加 inject_trams.TRAMS 里各电车的 canon + ops
  3. 写回当前 JSON
"""
import json
import os
import subprocess
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, _HERE)
from inject_trams import TRAMS, MAP_DIR  # noqa: E402

CITIES = list(TRAMS.keys())


def main():
    for city in CITIES:
        path = os.path.join(MAP_DIR, f"{city}地铁.json")
        data = json.load(open(path, encoding="utf-8"))
        if data.get("history"):
            print(f"{city}: history 已存在，跳过")
            continue
        head = subprocess.run(
            ["git", "show", f"HEAD:app/src/main/assets/map/{city}地铁.json"],
            capture_output=True, check=True)
        head_data = json.loads(head.stdout.decode("utf-8"))
        hist = head_data.get("history")
        if not hist:
            raise SystemExit(f"{city}: HEAD 无 history")
        n_ops = len(hist.get("ops", []))
        for line in TRAMS[city]:
            hist["canon"][line["key"]] = f"{line['key']}_0"
            hist["ops"].extend(line["history"])
        data["history"] = hist
        json.dump(data, open(path, "w", encoding="utf-8", newline="\n"),
                  ensure_ascii=False, indent=1)
        print(f"{city}: 恢复 {n_ops} ops + 电车 "
              f"{sum(len(l['history']) for l in TRAMS[city])} ops, "
              f"canon {len(hist['canon'])} 条")


if __name__ == "__main__":
    main()
