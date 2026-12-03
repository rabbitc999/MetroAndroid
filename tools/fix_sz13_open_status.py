# -*- coding: utf-8 -*-
"""深圳 13 号线：二期南延（深圳湾口岸 → 东角头）还没开通，从"已开通"里摘出来。

现状：`SZ13` 只有两个方向，李松蓢 → 东角头（30 站），`is_future = false`，
现在模式把潮汐公园、歌剧院、东角头当成在营站。站点表的 `lines` 里这三站其实
一直标着 `status: "pending"`，只是方向层没跟上。

实际进度（2026-12 查证）：
  2024-12-28  一期南段  深圳湾口岸 → 高新中
  2025-12-28  一期北段  高新北 → 上屋（西丽高铁站越站通过）
  2026-06-28  二期北延  上屋 → 李松蓢
  在建        二期南延  深圳湾口岸 → 潮汐公园 → 歌剧院 → 东角头（4.1 km，3 站）

改法与 SZ20 / 广州 G10 一致：未来方向保留整条规划线，开通方向截到深圳湾口岸。

  SZ13_0  李松蓢 → 深圳湾口岸   已开通 27 站（西丽高铁站 status=pending）
  SZ13_1  深圳湾口岸 → 李松蓢   已开通（反向）
  SZ13_2  李松蓢 → 东角头       未来 30 站
  SZ13_3  东角头 → 李松蓢       未来（反向）

西丽高铁站标 `pending` 是数据里既有的写法（北京首都机场线望京南站同理）：
列车过站不停，建图时两侧距离并成跨站区间，既不能上车也不能当起终点。

用法：python tools/fix_sz13_open_status.py [--check]
"""

import copy
import json
import sys

PATH = "app/src/main/assets/map/深圳地铁.json"
OPEN_DIRS = ("SZ13_0", "SZ13_1")
FUTURE_DIRS = ("SZ13_2", "SZ13_3")
OPEN_SOUTH_END = "深圳湾口岸"
SKIP_STOP = "西丽高铁站"
NEW_UPDATE_DATE = "2026-12-03"


def load():
    with open(PATH, encoding="utf-8") as fp:
        return json.load(fp)


def dump(data):
    with open(PATH, "w", encoding="utf-8", newline="\n") as fp:
        fp.write(json.dumps(data, ensure_ascii=False, indent=2))


def validate(line):
    for dr in line["direction"]:
        st = dr["station"]
        assert st[0]["name"] == dr["start"], (dr["id"], dr["start"], st[0]["name"])
        assert st[-1]["name"] == dr["end"], (dr["id"], dr["end"], st[-1]["name"])
        assert st[-1].get("next") is None, (dr["id"], "末站 next 应为 null")
        for s in st[:-1]:
            assert isinstance(s.get("next"), (int, float)) and s["next"] > 0, (dr["id"], s["name"])


def mark_skip_stop(direction):
    for s in direction["station"]:
        if s["name"] == SKIP_STOP:
            s["status"] = "pending"
            return True
    return False


def main():
    data = load()
    line = data["lines"]["SZ13"]
    dirs = line["direction"]

    if any(dr["id"] in FUTURE_DIRS for dr in dirs):
        print("已经拆过（存在 %s），跳过" % ", ".join(FUTURE_DIRS))
        validate(line)
        return 0

    full_fwd, full_rev = dirs[0], dirs[1]
    assert full_fwd["start"] == "李松蓢" and full_fwd["end"] == "东角头", full_fwd["id"]

    # 未来方向 = 现在的整条线（含在建的南延三站），原样搬过去
    future_fwd = copy.deepcopy(full_fwd)
    future_fwd.update(id=FUTURE_DIRS[0], is_future=True)
    future_rev = copy.deepcopy(full_rev)
    future_rev.update(id=FUTURE_DIRS[1], is_future=True)

    # 开通方向 = 截到深圳湾口岸
    open_fwd = copy.deepcopy(full_fwd)
    open_fwd.update(id=OPEN_DIRS[0], end=OPEN_SOUTH_END)
    cut = next(i for i, s in enumerate(open_fwd["station"]) if s["name"] == OPEN_SOUTH_END)
    open_fwd["station"] = open_fwd["station"][:cut + 1]
    open_fwd["station"][-1]["next"] = None

    open_rev = copy.deepcopy(full_rev)
    start_at = next(i for i, s in enumerate(open_rev["station"]) if s["name"] == OPEN_SOUTH_END)
    open_rev.update(id=OPEN_DIRS[1], start=OPEN_SOUTH_END, end="李松蓢")
    open_rev["station"] = open_rev["station"][start_at:]

    for dr in (open_fwd, open_rev):
        assert mark_skip_stop(dr), "开通方向里没找到 %s" % SKIP_STOP

    line["direction"] = [open_fwd, open_rev, future_fwd, future_rev]
    data["update_date"] = NEW_UPDATE_DATE
    validate(line)

    if "--check" in sys.argv:
        print("（--check 模式不写盘）")
    else:
        dump(data)

    for dr in line["direction"]:
        pending = [s["name"] for s in dr["station"] if s.get("status") == "pending"]
        print("%-8s future=%-5s %-2d 站  %s → %s%s" % (
            dr["id"], dr["is_future"], len(dr["station"]), dr["start"], dr["end"],
            "  待建站: " + ",".join(pending) if pending else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
