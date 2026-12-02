#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""给北京以外的城市生成 history 节点（上海 / 广州 / 深圳 / 合肥）。

和北京那套「人工维护 events.csv」不同，这里的数据源是维基百科各线路条目里的
车站开通日期表，抓一次、解析一次、写进 JSON。人工修正走 <城市>.overrides.csv
（列：line,station,date），重跑脚本时优先生效。

用法：
  python tools/history/build_city_history.py 上海 --crawl    # 抓维基（慢，有重试）
  python tools/history/build_city_history.py 上海 --check    # 解析+校验，不写盘
  python tools/history/build_city_history.py 上海            # 解析+校验+写入
"""
import csv
import json
import os
import re
import subprocess
import sys
import time

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
WIKI = os.path.join(ROOT, "tools", "out", "wiki")

# 维基条目命名前缀（条目名 = 前缀 + 线路名，比如 上海轨道交通8号线）
CITY_PREFIX = {
    "上海": "上海轨道交通",
    "广州": "广州地铁",
    "深圳": "深圳地铁",
    "合肥": "合肥轨道交通",
}

# 特殊线路的条目名（前缀拼不出来的都在这里）。
# 键优先用线路 id（广州地图里佛山线和广州线重名：G2/F2 都叫「2号线」），
# 次选用线路名，兜底两种都查。
TITLE_OVERRIDE = {
    ("上海", "CF"): ["上海磁浮示范运营线"],
    ("广州", "APM"): ["珠江新城旅客自动输送系统"],
    ("广州", "GF"): ["广佛线", "广佛地铁"],
    ("广州", "F2"): ["佛山地铁2号线"],
    ("广州", "F3"): ["佛山地铁3号线"],
    ("广州", "F4"): ["佛山地铁4号线"],
    ("广州", "F11"): ["佛山地铁11号线"],
    ("深圳", "SZ2_8"): ["深圳地铁2号线", "深圳地铁8号线"],
}

DATE_COLS = ("开通日期", "開通日期", "启用日期", "啟用日期", "开通时间", "開通時間",
             "启用时间", "啟用時間", "运营日期", "運營日期", "首段开通日期",
             "开通", "開通", "啟用", "启用")
NAME_COLS = ("站名", "车站名称", "車站名稱", "名称")
ISO = re.compile(r"(\d{4})\s*年\s*(\d{1,2})\s*月\s*(\d{1,2})\s*日")


def fail(msg):
    print("✗ " + msg)
    sys.exit(1)


# ==================== 抓取 ====================

def curl(url, tries=6):
    for i in range(tries):
        try:
            r = subprocess.run(["curl", "-s", "--max-time", "30", url],
                               capture_output=True, timeout=60)
            if r.returncode == 0 and r.stdout:
                return r.stdout.decode("utf-8", "replace")
        except Exception:
            pass
        time.sleep(1.5 * (i + 1))
    return None


def api_url(title):
    from urllib.parse import quote
    return ("https://zh.wikipedia.org/w/api.php?action=parse&prop=text&format=json"
            "&redirects=1&page=" + quote(title))


def crawl_city(city, lines):
    html_dir = os.path.join(WIKI, city, "html")
    os.makedirs(html_dir, exist_ok=True)
    misses = []
    for key, info in lines.items():
        name = info.get("name") or key
        ov = TITLE_OVERRIDE.get((city, key)) or TITLE_OVERRIDE.get((city, name))
        if ov:
            # 覆盖表给的是完整候选清单（贯通线要抓两条条目），逐个抓
            candidates = [(ov[i], i) for i in range(len(ov))]
        else:
            candidates = [(t, 0) for t in
                          (CITY_PREFIX[city] + name, city + name, name)]
        got = []
        for t, idx in candidates:
            dst = os.path.join(html_dir, f"{key}__{idx}.json")
            if os.path.exists(dst):
                got.append(t)
                continue
            raw = curl(api_url(t))
            if not raw:
                continue
            try:
                data = json.loads(raw)
            except Exception:
                continue
            if "error" in data:
                continue
            with open(dst, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False)
            got.append(t)
            time.sleep(0.3)
        print(("  ✓ " if got else "  ✗ ") + key + " " + name
              + ("" if not got else "  <- " + ", ".join(got)))
        if not got:
            misses.append((key, name))
    return misses


# ==================== 解析 ====================

def norm(s):
    s = s.replace("\u00a0", " ")
    s = re.sub(r"\[[^\]]*\]", "", s)
    s = re.sub(r"（[^）]*）|\([^)]*\)", "", s)
    return s.strip()


def build_grid(table):
    from bs4 import BeautifulSoup
    soup = table
    rows = []
    occupied = {}
    for r, tr in enumerate(soup.find_all("tr")):
        cells = tr.find_all(["td", "th"], recursive=False)
        c = 0
        for cell in cells:
            while (r, c) in occupied:
                c += 1
            try:
                rs = min(int(cell.get("rowspan", 1)), 60)
            except ValueError:
                rs = 1
            try:
                cs = min(int(cell.get("colspan", 1)), 12)
            except ValueError:
                cs = 1
            txt = cell.get_text(" ", strip=True)
            for dr in range(rs):
                for dc in range(cs):
                    occupied[(r + dr, c + dc)] = txt
            c += cs
        rows.append(None)
    if not occupied:
        return []
    maxr = max(k[0] for k in occupied)
    maxc = max(k[1] for k in occupied)
    return [[occupied.get((r, c), "") for c in range(maxc + 1)] for r in range(maxr + 1)]


def pick_date(text):
    m = ISO.search(text)
    if not m:
        return None
    y, mo, d = (int(x) for x in m.groups())
    if not (1900 <= y <= 2100 and 1 <= mo <= 12 and 1 <= d <= 31):
        return None
    try:
        import datetime
        datetime.date(y, mo, d)
    except ValueError:
        return None
    return "%04d-%02d-%02d" % (y, mo, d)


def parse_article(path):
    """一个条目 → [(站名, 日期)]，条目里所有含「站名+开通」的表都收。"""
    from bs4 import BeautifulSoup
    data = json.load(open(path, encoding="utf-8"))
    html = data.get("parse", {}).get("text", "")
    if isinstance(html, dict):          # 老版 API 把正文放在 text["*"]
        html = html.get("*", "")
    if not html:
        return []
    soup = BeautifulSoup(html, "lxml")
    out = []
    for table in soup.select("table.wikitable"):
        grid = build_grid(table)
        if not grid:
            continue
        hdr = ni = di = None
        for i in range(min(4, len(grid))):
            row = grid[i]
            n = next((j for j, t in enumerate(row) if any(k in t for k in NAME_COLS)), None)
            d = next((j for j, t in enumerate(row) if any(k in t for k in DATE_COLS)), None)
            if n is not None and d is not None:
                hdr, ni, di = i, n, d
                break
        if hdr is None:
            continue
        for row in grid[hdr + 1:]:
            if max(ni, di) >= len(row):
                continue
            name = norm(row[ni])
            if not name:
                # 站名格被 rowspan 占掉时（深圳的表就是这样），向右找最近的
                # 「像站名」的格子：有汉字、不带年月日
                for j in range(ni + 1, min(ni + 3, di)):
                    c = norm(row[j])
                    if c and re.search(r"[\u4e00-\u9fa5]", c) and not pick_date(c):
                        name = c
                        break
            date = pick_date(row[di])
            if not name or not date:
                continue
            if len(name) > 12 or not re.search(r"[\u4e00-\u9fa5]", name):
                continue
            out.append((name, date))
    return out


# ==================== 生成 ====================

# 历史按「现在时间轴」画：canon 只在非 future 方向里挑（8/18/22 号线的
# 远期规划段不再混进历史）。例外：12 号线现在是两段独立运营
# （浔峰岗—广州体育馆 / 二沙岛—大学城南），单方向 canon 只能表达一段，
# 保留未来贯通方向的大 canon 才能把两段 + 中间暂缓站一起画全。
FUTURE_CANON_LINES = {("广州", "G12")}

# 线名时间轴：首事件挂旧名牌，后续按日期 rename（跨线转移的表达方案）。
# 广州 8 号线的晓港—万胜围段 2010-09-25 拆分前挂在「2 号线」名下。
NAME_TIMELINE = {
    ("广州", "G8"): [("2002-12-29", "2号线"), ("2010-09-25", "8号线")],
}

# 同日事件的处理顺序：先换名，再开关区间，最后打暂缓标记
OP_RANK = {"rename": 0, "create": 1, "open": 1, "close": 1, "station_status": 2}

# 手工 op：生成器只产「开通」语义，停运这类反向事件在这里补
MANUAL_OPS = {
    ("上海", "S13"): [
        # 世博专线（马当路—世博大道）2010-11-01 世博闭幕后停用，
        # 2015-12-19 随一期贯通重启；wiki 逐站表只记 2010 的开通日，
        # 停运/重开要手工 close + open（重开事件必须显式补，trimmed 生成
        # 的 2015 事件只框当日新站，盖不到 2010 就开过的世博段）
        {"date": "2010-11-02", "op": "close", "from": "马当路", "to": "世博大道",
         "note": "世博专线闭幕后停用"},
        {"date": "2015-12-19", "op": "open", "from": "马当路", "to": "世博大道",
         "note": "随一期贯通重启"},
    ],
}


def canon_direction(line_info, allow_future=False):
    """规范方向：非 future 方向里站最多的那条；并列取带 is_loop 的，再取第一个。
    整条线都是 future（纯规划线）返回 None，历史里直接跳过。"""
    dirs = [d for d in line_info.get("direction", [])
            if allow_future or not d.get("is_future")]
    if not dirs:
        return None, None
    best = max(dirs, key=lambda d: (bool(d.get("is_loop")), len(d.get("station", []))))
    return best, best.get("id")


def load_overrides(city):
    """人工修正：line,station,date。返回 {(line, station): date}。
    date 填 BREAK 表示该站两侧都通但服务区间物理断开（车不过行，
    佛山3号线首通段那种两段独立运营），生成时会发 through:false 的暂缓 op。"""
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), f"{city}.overrides.csv")
    out = {}
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            for row in csv.DictReader(f):
                out[(row["line"].strip(), row["station"].strip())] = row["date"].strip()
    return out


SEPARATOR_RE = re.compile(r"[·・•．.。]")   # 站名分隔符写法太多：蟠祥路・… / 蟠祥路·…

def _squash(s):
    """繁体→简体 + 去分隔符。维基表格里繁简混排（會江/蕭崗/潯峰崗）。"""
    try:
        from zhconv import convert
        s = convert(s, "zh-cn")
    except ImportError:
        pass
    return SEPARATOR_RE.sub("", s)


def match_station(name, dates_by_name):
    """维基日期表里找站名；北京那轮的经验：维基有的带「站」，JSON 的不带。"""
    for cand in (name, name + "站"):
        if cand in dates_by_name:
            return dates_by_name[cand]
    if name.endswith("站") and name[:-1] in dates_by_name:
        return dates_by_name[name[:-1]]
    # 去掉分隔符再比（蟠祥路・国家会计学院 vs 蟠祥路·国家会计学院）
    key = _squash(name)
    for k, d in dates_by_name.items():
        if _squash(k) == key:
            return d
    # 兜底：互相包含（同名站的不同写法），取唯一命中
    key = _squash(name)
    hits = [d for k, d in dates_by_name.items()
            if len(k) >= 2 and (_squash(k) in key or key in _squash(k))]
    if len(hits) == 1:
        return hits[0]
    return None


def gen_ops(canon_names, dates, first_date):
    """按日期升序生成 create/open 事件流。dates[i] 是 canon 第 i 站的开通日，
    None 表示未开通（不进事件流，由调用方发 deferred）。"""
    by_date = {}
    for i, d in enumerate(dates):
        if d is None:
            continue
        by_date.setdefault(d, set()).add(i)
    events = []
    dates_sorted = sorted(by_date)
    opened = set()
    for di, d in enumerate(dates_sorted):
        newly = by_date[d]
        opened |= newly
        # 连续段：canon 下标差 1 直接连；差 2 说明中间夹了个没日期的站，
        # 只有它将来会开通（有日期）才算「车过不停」，否则服务区间物理断开
        # （佛山3号线首通段就是两段独立运营，中间的潭州会展不通）
        idxs = sorted(opened)
        runs = []
        cur = [idxs[0]]
        for i in idxs[1:]:
            prev = cur[-1]
            if i - prev == 1 or (i - prev == 2 and dates[(i + prev) // 2] is not None):
                cur.append(i)
            else:
                runs.append(cur)
                cur = [i]
        runs.append(cur)
        for run in runs:
            newly_in_run = sorted(set(run) & newly)
            if not newly_in_run:
                continue  # 这一段之前就开了，不重复发
            # 事件区间只框新开通的站：老站早就 open 过了，全范围 open 会把
            # 「补开一个站」写成「重开半条线」（8 号线的彩虹桥/西村就是这样）
            events.append({
                "date": d,
                "op": "create" if di == 0 else "open",
                "line": None,  # 由调用方填
                "from": canon_names[newly_in_run[0]],
                "to": canon_names[newly_in_run[-1]],
            })
    return events


def replay(names, ops):
    """完整镜像 JS historyDerive 的终态：open 集合 + 暂缓状态表。
    返回 (operating, deferred)。open 区间会清掉暂缓（historyRange 的语义），
    所以同日的 open 必须排在 deferred 前面，后发的 deferred 才能留下。"""
    opened = set()
    status = {}
    for op in ops:
        kind = op["op"]
        if kind in ("create", "open"):
            i0 = names.index(op["from"]) if op["from"] in names else -1
            i1 = names.index(op["to"]) if op["to"] in names else -1
            if i0 < 0 or i1 < 0:
                raise ValueError("op 端点不在 canon 里: %s..%s" % (op["from"], op["to"]))
            for i in range(min(i0, i1), max(i0, i1) + 1):
                opened.add(names[i])
                status.pop(names[i], None)
        elif kind == "station_status":
            opened.add(op["station"])
            if op["status"] == "deferred":
                status[op["station"]] = True
            else:
                status.pop(op["station"], None)
    return opened - set(status), set(status)


def parse_main_line_dates(path):
    """总条目（合肥轨道交通）的线路表：线路 | 區間 | 首段运营时间 ... → 线名 -> 日期。"""
    from bs4 import BeautifulSoup
    data = json.load(open(path, encoding="utf-8"))
    html = data.get("parse", {}).get("text", "")
    if isinstance(html, dict):
        html = html.get("*", "")
    soup = BeautifulSoup(html, "lxml")
    out = {}
    for table in soup.select("table.wikitable"):
        grid = build_grid(table)
        if not grid:
            continue
        hdr = li = di = None
        for i in range(min(4, len(grid))):
            row = grid[i]
            l = next((j for j, t in enumerate(row) if "线路" in t or "路線" in t), None)
            d = next((j for j, t in enumerate(row)
                      if "首段" in t or "运营时间" in t or "運營時間" in t), None)
            if l is not None and d is not None:
                hdr, li, di = i, l, d
                break
        if hdr is None:
            continue
        for row in grid[hdr + 1:]:
            if max(li, di) >= len(row):
                continue
            date = pick_date(row[di])
            if not date:
                continue
            m = re.search(r"[\u4e00-\u9fa5A-Za-z0-9]*\d+號線|[\u4e00-\u9fa5A-Za-z0-9]*\d+号线", row[li])
            if not m:
                continue
            key = m.group(0).replace("號", "号")
            cur = out.get(key)
            if cur is None or date < cur:
                out[key] = date
    return out


def build_city(city, check_only):
    path = os.path.join(ROOT, "app", "src", "main", "assets", "map", f"{city}地铁.json")
    data = json.load(open(path, encoding="utf-8"))
    lines = data["lines"]
    html_dir = os.path.join(WIKI, city, "html")

    overrides = load_overrides(city)
    main_path = os.path.join(html_dir, "MAIN__0.json")
    main_dates = parse_main_line_dates(main_path) if os.path.exists(main_path) else {}

    # 1) 每条线只用「自己条目」里的日期。
    #    之前用全局「站名 -> 最早日期」表，结果 4 号线吃到了 1 号线同名换乘站
    #    （上海体育馆 1995）的日期，整条线的最小日期全被拖到 1993——跨线污染。
    all_ops = []
    canon_map = {}
    stats = []
    total_missing = 0
    for key, info in lines.items():
        best, best_id = canon_direction(
            info, allow_future=(city, key) in FUTURE_CANON_LINES)
        if not best:
            continue
        names = [s["name"] for s in best.get("station", [])]
        if len(names) < 2:
            continue
        canon_map[key] = best_id

        # 这条线的条目（<key>__<idx>.json）里的日期；同名取最早
        line_dates = {}
        if os.path.isdir(html_dir):
            for fn in sorted(os.listdir(html_dir)):
                if not fn.startswith(key + "__") and fn != key + ".json":
                    continue
                for name, d in parse_article(os.path.join(html_dir, fn)):
                    cur = line_dates.get(name)
                    if cur is None or d < cur:
                        line_dates[name] = d

        per = []
        missing = []
        breaks = set()
        for n in names:
            d = overrides.get((key, n)) or overrides.get((info.get("name"), n))
            if d == "BREAK":        # 显式断开标记（ Overrides.csv 里 date 填 BREAK）
                breaks.add(n)
                d = None
            if d is None:
                d = match_station(n, line_dates)
            if d is None:
                missing.append(n)
            per.append(d)
        known = [d for d in per if d]
        if not known:
            # 这条线的条目里没有逐站日期表（合肥就是这样），退而求其次用
            # 总条目的「首段运营时间」给整条线发一个 create。
            line_date = main_dates.get(info.get("name")) or main_dates.get(
                (info.get("name") or "").replace("号线", "號線"))
            if line_date:
                per = [line_date] * len(names)
                known = per
                missing = []    # 整条线都拿到日期了，别把匹配前的空表带进统计
                print("    … %s %s 用线级日期 %s" % (key, info.get("name"), line_date))
            else:
                print("  ✗ %s %s：一个日期都没匹配上，跳过" % (key, info.get("name")))
                continue
        first = min(known)
        # 缺日期的站 = 未开通（维基表里写的是「預計2026年」之类），不伪造开通日，
        # 改发 station_status/deferred。日期必须晚于最后一个覆盖它的 open，
        # 否则 JS 的 historyRange 会把暂缓状态清掉（虚线圆被转成实心）。
        ops = []
        for ev in gen_ops(names, per, first):
            ev["line"] = key
            ops.append(ev)
        undated = [i for i, d in enumerate(per) if not d]
        events = list(ops)      # 快照：循环里往 ops 追加 deferred，别遍历它本身
        for i in undated:
            last_cover = None
            for ev in events:
                a, b = (names.index(ev["from"]), names.index(ev["to"]))
                if a <= i <= b and (last_cover is None or ev["date"] > last_cover):
                    last_cover = ev["date"]
            op = {
                "date": last_cover or first,
                "op": "station_status",
                "line": key,
                "station": names[i],
                "status": "deferred",
            }
            # Overrides.csv 标了 BREAK 的站：两侧都通但车不过行，JS 切分时在这里断口
            if names[i] in breaks:
                op["through"] = False
            ops.append(op)
        # 线名时间轴：首事件挂旧名牌，后面按日期发 rename
        tl = NAME_TIMELINE.get((city, key))
        if tl and ops:
            ops[0]["name"] = tl[0][1]
            for rdate, rname in tl[1:]:
                ops.append({"date": rdate, "op": "rename", "line": key, "name": rname})
        # 手工 op（停运等反向事件）混进本线的事件流，date 排序时归位
        for mop in MANUAL_OPS.get((city, key), []):
            op = dict(mop)
            op.setdefault("line", key)
            ops.append(op)
        # 同日事件里 rename 最先、open 在 deferred 前面（后发的暂缓才不被清掉）
        ops.sort(key=lambda o: (o["date"], OP_RANK[o["op"]]))

        # 校验：开通 ∪ 暂缓 == 全量，且两者不相交（完整镜像 JS 终态）
        try:
            got, deferred = replay(names, ops)
        except ValueError as e:
            fail("%s %s: %s" % (key, info.get("name"), e))
        if got | deferred != set(names):
            fail("%s %s: 重放结果和 canon 不一致（差 %d 站）"
                 % (key, info.get("name"), len(set(names) - (got | deferred))))

        all_ops.extend(ops)
        total_missing += len(missing)
        stats.append((key, info.get("name"), len(names), len(missing),
                      min(known), max(known), missing))

    print("  线路 %d 条，未开通站 %d（标暂缓）" % (len(stats), total_missing))
    for key, name, n, miss, lo, hi, miss_names in sorted(stats, key=lambda s: s[4]):
        extra = ("  缓: " + "、".join(miss_names)) if miss_names else ""
        print("    %-4s %-14s %3d 站  缓 %2d  %s ~ %s%s"
              % (key, name, n, miss, lo, hi, extra))

    if check_only:
        print("  --check：不写盘")
        return

    # 2) 写盘。ops 必须全局按日期升序 —— JS historyDerive 靠「date > iso 就 break」
    #    提前退出，乱序会把后面日期更早的线整个漏掉。
    all_ops.sort(key=lambda o: o["date"])
    data["history"] = {
        "ops": all_ops,
        "canon": canon_map,
    }
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, separators=(",", ":"))
    print("  ✓ 写入 %s（ops %d 条）" % (path, len(all_ops)))

def main():
    args = sys.argv[1:]
    if not args or args[0] not in CITY_PREFIX:
        print(__doc__)
        sys.exit(1)
    city = args[0]
    crawl = "--crawl" in args
    check = "--check" in args
    lines = json.load(open(os.path.join(ROOT, "app", "src", "main", "assets", "map",
                                        f"{city}地铁.json"), encoding="utf-8"))["lines"]
    if crawl:
        print("== 抓取 %s 的 %d 条线路条目" % (city, len(lines)))
        misses = crawl_city(city, lines)
        if misses:
            print("  未抓到:", misses)
    print("== 解析并生成 %s" % city)
    build_city(city, check)


if __name__ == "__main__":
    main()
