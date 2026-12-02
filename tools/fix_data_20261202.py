# -*- coding: utf-8 -*-
"""一次性数据修正：机场线在建站/高架比例/历史断开、上海4号线共线段对齐、广州2/8历史建模。

用法: python tools/fix_data_20261202.py
"""
import json
import collections


def load(p):
    return json.load(open(p, encoding='utf-8'), object_pairs_hook=collections.OrderedDict)


def save(p, d):
    json.dump(d, open(p, 'w', encoding='utf-8', newline='\n'), ensure_ascii=False, indent=2)


def lines_iter(d):
    ls = d['lines']
    return ls.values() if isinstance(ls, dict) else ls


# ============ 北京：机场线（望京南在建 + 高架比例端点 + 历史断开修复） ============
p = 'app/src/main/assets/map/北京地铁.json'
d = load(p)
sd = next(l for l in lines_iter(d) if '机场' in str(l.get('name', '')))

NEW_SD = [
    {"from": "3号航站楼", "to": "望京南", "type": "elevated"},
    # 三元桥站是地下岛式，进站前一小段入地
    {"from": "望京南", "to": "三元桥", "type": "elevated", "r1": 0.95},
    # 仅 T3 端进站前高架；通往 T2 的线路是地下隧道
    {"from": "2号航站楼", "to": "3号航站楼", "type": "elevated", "r0": 0.75},
]
for dr in sd['direction']:
    for s in dr['station']:
        if s['name'] == '望京南':
            s['status'] = 'pending'   # 在建：列车过站不停
    dr['segment_types'] = [dict(x) for x in NEW_SD]

# 历史口径：canon 排除在建的望京南，2008 档不再断成两截
h = d.get('history') or {}
h.setdefault('lines', collections.OrderedDict())
h['lines']['SD'] = {"stations": ["北新桥", "东直门", "三元桥", "3号航站楼", "2号航站楼"]}
d['history'] = h

# 8号线北段：朱辛庄站高架、出站后入地（比例估计，后续可按实调）
b8 = next(l for l in lines_iter(d) if l.get('name') == '8号线')
for dr in b8['direction']:
    segs = dr.get('segment_types') or []
    if not any(s.get('from') == '朱辛庄' for s in segs):
        segs.insert(0, {"from": "朱辛庄", "to": "育知路", "type": "elevated", "r1": 0.35})
        dr['segment_types'] = segs

save(p, d)
print('北京 done')

# ============ 上海：4号线共线段高架标记对齐 3 号线（宝山路起） ============
p = 'app/src/main/assets/map/上海地铁.json'
d = load(p)
s4 = next(l for l in lines_iter(d) if l.get('name') == '4号线')
for dr in s4['direction']:
    names = [s['name'] for s in dr['station']]
    segs = dr.get('segment_types') or []
    have = set()
    for s in segs:
        have.add((s['from'], s['to']))
        have.add((s['to'], s['from']))
    for a, b in [("宝山路", "上海火车站"), ("上海火车站", "中潭路")]:
        if (a, b) not in have and a in names and b in names:
            segs.append({"from": a, "to": b, "type": "elevated"})
    dr['segment_types'] = segs
    print(dr['id'], json.dumps(segs, ensure_ascii=False)[:220])
save(p, d)
print('上海 done')

# ============ 广州：旧 2 号线建模为临时历史线 H_L2，2010 拆分 merge 进 8 号线 ============
# 参考北京 1 号线 H_YQ（一期工程）的拆解先例。
p = 'app/src/main/assets/map/广州地铁.json'
d = load(p)
g2 = d['lines'].get('G2') if isinstance(d['lines'], dict) else None
assert g2 is not None, 'G2 not found'
h = d.get('history') or {}
ops = h.get('ops', [])

gz2_color = g2.get('color') or '#00613E'
# 旧 2 号线 2002-2010 年的线性走向（晓港—万胜围 段 2010-09-25 划入 8 号线）
H_L2_STATIONS = ["万胜围", "琶洲", "新港东", "磨碟沙", "赤岗", "客村", "鹭江", "中大",
                 "晓港", "江南西", "市二宫", "海珠广场", "公园前", "纪念堂", "越秀公园",
                 "广州火车站", "三元里"]
h.setdefault('lines', collections.OrderedDict())
h['lines']['H_L2'] = collections.OrderedDict([
    ("name", "2号线"),
    ("color", gz2_color),
    ("stations", H_L2_STATIONS),
])

# 删掉旧建模：G8 的 2002/2003/2005 ops 与 2010 rename（G8 应 2010 才出现）
drop = []
for o in ops:
    if o.get('line') == 'G8' and o.get('date') in ('2002-12-29', '2003-06-28', '2005-12-26'):
        drop.append(o)
    if o.get('line') == 'G8' and o.get('op') == 'rename' and o.get('date') == '2010-09-25':
        drop.append(o)
    if o.get('line') == 'G2' and o.get('op') == 'create' and o.get('date') == '2002-12-29':
        drop.append(o)
for o in drop:
    ops.remove(o)
print('removed old ops:', len(drop))

# 新建模 ops（按日期插入到对应位置，保持数组时间序）
def insert_op(op):
    for i, o in enumerate(ops):
        if o['date'] > op['date']:
            ops.insert(i, op)
            return
    ops.append(op)

insert_op({"date": "2002-12-29", "op": "create", "line": "H_L2", "from": "三元里", "to": "晓港",
           "src": "wiki:广州地铁2号线（首通段 三元里—晓港）"})
insert_op({"date": "2003-06-28", "op": "open", "line": "H_L2", "from": "晓港", "to": "琶洲",
           "src": "wiki:广州地铁2号线（二期 晓港—琶洲）"})
insert_op({"date": "2005-12-26", "op": "open", "line": "H_L2", "from": "万胜围", "to": "万胜围",
           "src": "wiki:广州地铁2号线（琶洲—万胜围）"})
# 2010-09-25 拆分：江南西以北保留（并入 G2 口径后关闭），晓港—万胜围 merge 进 G8
insert_op({"date": "2010-09-25", "op": "close", "line": "H_L2", "from": "三元里", "to": "江南西",
           "note": "2/8号线拆分：三元里—江南西 保留为新 2 号线路段",
           "src": "wiki:广州地铁2号线"})
insert_op({"date": "2010-09-25", "op": "merge", "line": "H_L2", "into": "G8",
           "note": "晓港—万胜围 划入 8 号线", "src": "wiki:广州地铁2/8号线拆分"})

h['ops'] = ops
d['history'] = h
save(p, d)
print('广州 done')
