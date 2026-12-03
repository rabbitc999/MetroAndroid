# -*- coding: utf-8 -*-
"""深圳 20 号线：把「机场北之后」那段从"已开通"改回"未来方向"。

现状：`SZ20` 只有两个方向，会展城 → 白石洲（16 站），`is_future = false`，
于是现在模式会把机场东、狮子山公园……白石洲当成正在运营的站，能查到路线。

实际：20 号线一期 2021-12-28 只开到机场北（`history.ops` 里记的就是
`create SZ20 会展城 → 机场北`），机场北往南是规划段。

改法与数据里其它线一致（参考广州 10 号线 G10_0 开通段 + G10_7 未来全线）：

  SZ20_0  会展城 → 机场北   已开通
  SZ20_1  机场北 → 会展城   已开通（反向）
  SZ20_2  会展城 → 白石洲   未来（整条规划线，含已开通段）
  SZ20_3  白石洲 → 会展城   未来（反向）

`history.canon` 仍指 SZ20_0，历史时间轴按「只有 5 站开通」重建，与 ops 对得上。

用法：python tools/fix_sz20_open_status.py [--check]
"""

import copy
import json
import sys

PATH = "app/src/main/assets/map/深圳地铁.json"
OPEN_DIRS = ("SZ20_0", "SZ20_1")
FUTURE_DIRS = ("SZ20_2", "SZ20_3")
OPEN_END = "机场北"
NEW_UPDATE_DATE = "2026-12-03"


def load():
    with open(PATH, encoding="utf-8") as fp:
        return json.load(fp)


def dump(data):
    # 与仓库现有格式完全一致：indent=2、不转义中文、行尾 \n，改完 diff 只落在改动行上
    with open(PATH, "w", encoding="utf-8", newline="\n") as fp:
        fp.write(json.dumps(data, ensure_ascii=False, indent=2))


def validate(line):
    """每个方向：首尾站名要等于 start/end，末站 next 必须为 null，其余 next 为正数。"""
    for dr in line["direction"]:
        st = dr["station"]
        assert st[0]["name"] == dr["start"], (dr["id"], dr["start"], st[0]["name"])
        assert st[-1]["name"] == dr["end"], (dr["id"], dr["end"], st[-1]["name"])
        assert st[-1].get("next") is None, (dr["id"], "末站 next 应为 null")
        for s in st[:-1]:
            assert isinstance(s.get("next"), (int, float)) and s["next"] > 0, (dr["id"], s["name"])


def main():
    data = load()
    line = data["lines"]["SZ20"]
    dirs = line["direction"]

    if any(dr["id"] in FUTURE_DIRS for dr in dirs):
        print("已经拆过（存在 %s），跳过" % ", ".join(FUTURE_DIRS))
        validate(line)
        return 0

    full_fwd, full_rev = dirs[0], dirs[1]
    assert full_fwd["start"] == "会展城" and full_fwd["end"] == "白石洲", full_fwd["id"]
    assert full_rev["station"][-1]["name"] == "会展城", full_rev["id"]

    # 未来方向 = 现在的整条规划线，原样搬过去（`start` 顺手修正成首站名）
    future_fwd = copy.deepcopy(full_fwd)
    future_fwd.update(id=FUTURE_DIRS[0], is_future=True)
    future_rev = copy.deepcopy(full_rev)
    future_rev.update(id=FUTURE_DIRS[1], is_future=True, start="白石洲")

    # 开通方向 = 截到机场北。反向直接取原反向数组里从机场北开始的那一段，
    # 这样每站的 next 天然就是"到下一站的距离"，不用自己反推。
    open_fwd = copy.deepcopy(full_fwd)
    open_fwd.update(id=OPEN_DIRS[0], end=OPEN_END)
    cut = next(i for i, s in enumerate(open_fwd["station"]) if s["name"] == OPEN_END)
    open_fwd["station"] = open_fwd["station"][:cut + 1]
    open_fwd["station"][-1]["next"] = None

    open_rev = copy.deepcopy(full_rev)
    start_at = next(i for i, s in enumerate(open_rev["station"]) if s["name"] == OPEN_END)
    open_rev.update(id=OPEN_DIRS[1], start=OPEN_END, end="会展城")
    open_rev["station"] = open_rev["station"][start_at:]

    line["direction"] = [open_fwd, open_rev, future_fwd, future_rev]
    data["update_date"] = NEW_UPDATE_DATE

    validate(line)

    if "--check" in sys.argv:
        print("（--check 模式不写盘）")
    else:
        dump(data)

    for dr in line["direction"]:
        print("%-8s future=%-5s %-2d 站  %s → %s" % (
            dr["id"], dr["is_future"], len(dr["station"]), dr["start"], dr["end"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
