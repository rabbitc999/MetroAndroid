#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
把真实底图瓦片预先下载到本地，供离线使用。

产物结构：
    <outdir>/basemap.json          清单（源、层级范围、bbox、版权）
    <outdir>/tiles/<z>/<x>/<y>.png

清单可以直接内嵌进线网 JSON 的 `basemap` 字段，做到"一份 JSON 带全部信息"。

用法：
    # 只看要下多少（不下盘）
    python tools/fetch_tiles.py --input "G:/北京 .json" --zmin 10 --zmax 13 --dry-run

    # 真下
    python tools/fetch_tiles.py --input "G:/北京 .json" --zmin 10 --zmax 13 \
        --out app/src/main/assets/netmap/beijing --source osm

    # 也可以直接给 bbox：--bbox 116.15,39.70,116.60,40.05
"""

from __future__ import annotations

import argparse
import json
import math
import os
import random
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

import urllib.request

try:
    from PIL import Image
except ImportError:      # 只有做去线/转码时才需要
    Image = None

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

SOURCES = {
    "osm": {
        "url": "https://tile.openstreetmap.org/{z}/{x}/{y}.png",
        "attribution": "© OpenStreetMap contributors",
        "ext": "png",
        "max_z": 19,
        # OSM 官方瓦片政策：必须自报 UA，禁止高并发抓取
        "headers": {"User-Agent": "MetroAndroidLinkTool/1.0 (offline basemap cache; contact: local)"},
        "min_interval": 0.25,
    },
    "amap": {
        # 高德路网图；自带地铁线与站点，叠线网前建议灰度化
        "url": "https://webrd0{sub}.is.autonavi.com/appmaptile?lang=zh_cn&size=1&scale=1&style=8&x={x}&y={y}&z={z}",
        "attribution": "© 高德地图",
        "ext": "png",
        "max_z": 18,
        "headers": {"User-Agent": "Mozilla/5.0", "Referer": "https://www.amap.com/"},
        "min_interval": 0.1,
    },
    "gray": {
        # Esri 浅灰底图：无地铁、无注记，最适合当线网底纹
        "url": "https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Light_Gray_Base/MapServer/tile/{z}/{y}/{x}",
        "attribution": "© Esri · HERE · Garmin · OpenStreetMap contributors",
        "ext": "png",
        "max_z": 16,
        "headers": {"User-Agent": "Mozilla/5.0"},
        "min_interval": 0.1,
    },
}


# ---------------------------------------------------------------- 几何
def lonlat_to_tile(lon: float, lat: float, z: int) -> tuple[float, float]:
    """经纬度 → 瓦片浮点索引（slippy map）"""
    n = 2 ** z
    x = (lon + 180.0) / 360.0 * n
    lat = max(min(lat, 85.05112878), -85.05112878)
    s = math.sin(math.radians(lat))
    y = (0.5 - math.log((1 + s) / (1 - s)) / (4 * math.pi)) * n
    return x, y


def tile_range(bbox, z):
    """bbox = (lng1, lat1, lng2, lat2) → (x0, x1, y0, y1)，闭区间"""
    lng1, lat1, lng2, lat2 = bbox
    x0f, y0f = lonlat_to_tile(lng1, lat2, z)   # 左上
    x1f, y1f = lonlat_to_tile(lng2, lat1, z)   # 右下
    n = 2 ** z
    return (
        max(0, int(math.floor(x0f))),
        min(n - 1, int(math.floor(x1f))),
        max(0, int(math.floor(y0f))),
        min(n - 1, int(math.floor(y1f))),
    )


def station_coords(path):
    """
    读出所有站点的经纬度，两种格式都认：
      * 路由 JSON（app/src/main/assets/map/*.json）：doc["stations"][].lon/lat
      * 手绘 JSON（Metro Editor 导出）：data.children.global_station_g.children[*].points[*].latLng
    """
    doc = json.load(open(path, encoding="utf-8"))
    out = []
    for s in doc.get("stations") or []:
        if s.get("lon") is not None and s.get("lat") is not None:
            out.append((float(s["lon"]), float(s["lat"])))
    if out:
        return out
    groups = doc.get("data", {}).get("children", {}).get("global_station_g", {}).get("children", {})
    for s in groups.values():
        for p in s.get("points", []):
            g = p.get("latLng")
            if g and g.get("lng") is not None:
                out.append((float(g["lng"]), float(g["lat"])))
    if not out:
        raise SystemExit(f"{path} 里没找到站点经纬度，改用 --bbox")
    return out


def bbox_of_drawing(path):
    """站点经纬度包围盒"""
    pts = station_coords(path)
    lngs = [p[0] for p in pts]
    lats = [p[1] for p in pts]
    return min(lngs), min(lats), max(lngs), max(lats)


def station_tiles(path, z):
    """站点坐标落在哪些 z 层瓦片里，用来给最深层做「只在有站的区域铺」的掩码"""
    out = set()
    for lng, lat in station_coords(path):
        x, y = lonlat_to_tile(lng, lat, z)
        out.add((int(math.floor(x)), int(math.floor(y))))
    return out


# ---------------------------------------------------------------- 下载
def tile_path(outdir, z, x, y, ext):
    return os.path.join(outdir, "tiles", str(z), str(x), f"{y}.{ext}")


def strip_metro(outdir, sat=0.30, vmax=0.95, keep=0.0, lighten=0.06, quality=0):
    """
    把瓦片里"高饱和度"的像素压成灰，其余颜色保留。

    为什么这么干：高德的栅格瓦片把地铁线/站点/“x号线”注记烤在图里，官方没有任何
    样式开关能关掉（实测 style=7 和 style=8 都带）。而它的路网填充是高明度黄橙、
    水系是低饱和浅青、绿地是低饱和浅绿，只有地铁图层是"中明度 + 高饱和"的成串彩色。
    所以按 HSV 卡一刀（s 高 且 v 中）就能把地铁压成浅灰，路网和水绿基本不动。

    keep 是保留的残余饱和度比例，0 = 纯灰；lighten 是整体混白比例，让底图退到线网后面。
    quality>0 时直接输出**不透明** WebP：瓦片自带 alpha（空白处透明），而画布本来就是
    白的，压平到白底既省掉逐像素混合、又比 RGBA PNG 小三成。
    """
    import numpy as np

    files = []
    for root, _, fs in os.walk(os.path.join(outdir, "tiles")):
        for f in fs:
            if f.lower().endswith((".png", ".webp")):
                files.append(os.path.join(root, f))
    if not files:
        print("  strip_metro：没有瓦片可处理")
        return 0
    hit_total = px_total = 0
    for p in files:
        with Image.open(p) as im:
            a = np.asarray(im.convert("RGBA")).astype(np.float32)
        al = a[..., 3:4] / 255.0
        rgb = a[..., :3] * al + 255.0 * (1.0 - al)      # 压平到白底
        rgb /= 255.0
        mx = rgb.max(axis=2)
        mn = rgb.min(axis=2)
        s = np.where(mx > 1e-6, (mx - mn) / np.maximum(mx, 1e-6), 0.0)
        # 目标：饱和度高、明度不太高（高明度是路网填充）
        m = (s > sat) & (mx < vmax) & (mx > 0.06)
        grey = rgb.mean(axis=2, keepdims=True)
        rgb2 = np.where(m[..., None], grey + (rgb - grey) * keep, rgb)
        if lighten:
            rgb2 = rgb2 + (1.0 - rgb2) * lighten
        out = np.clip(rgb2 * 255.0, 0, 255).astype(np.uint8)
        if quality:
            # 只有 PNG 需要改名成 .webp；已经是 .webp 的必须**就地覆盖**，
            # 否则会生成 "xxx.webp.webp" 这种垃圾（2026-12 踩过，244 个文件）。
            dst = p[:-4] + ".webp" if p.lower().endswith(".png") else p
            Image.fromarray(out, "RGB").save(dst, "WEBP", quality=quality, method=4)
            if dst != p:
                os.remove(p)
        else:
            Image.fromarray(out, "RGB").save(p)
        hit_total += int(m.sum())
        px_total += m.size
    print(f"  strip_metro：{len(files)} 块，压灰像素 {hit_total / max(1, px_total) * 100:.1f}%")
    return len(files)


def pack_webp(outdir, quality=80, remove_png=True):
    """PNG → WebP。地图瓦片转 WebP 一般掉到 30~40% 体积，WebView 原生支持解码。"""
    from PIL import Image

    total_before = total_after = 0
    for root, _, files in os.walk(os.path.join(outdir, "tiles")):
        for f in files:
            if not f.endswith(".png"):
                continue
            src = os.path.join(root, f)
            dst = src[:-4] + ".webp"
            before = os.path.getsize(src)
            total_before += before
            try:
                with Image.open(src) as im:
                    im.save(dst, "WEBP", quality=quality, method=4)
                total_after += os.path.getsize(dst)
                if remove_png:
                    os.remove(src)
            except Exception as e:      # 坏图就留着原 PNG
                print(f"  跳过 {src}: {e}")
                total_after += before
    print(f"WebP 转换：{total_before / 1048576:.1f} MB → {total_after / 1048576:.1f} MB "
          f"({total_after / max(1, total_before) * 100:.0f}%)")
    return "webp"


def fetch_one(task, src, outdir, retries=3):
    z, x, y = task
    path = tile_path(outdir, z, x, y, src["ext"])
    if os.path.exists(path) and os.path.getsize(path) > 0:
        return ("skip", 0)
    url = src["url"].format(z=z, x=x, y=y, sub=random.randint(1, 4))
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers=src["headers"])
            with urllib.request.urlopen(req, timeout=20) as r:
                data = r.read()
            if not data:
                raise ValueError("空响应")
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "wb") as f:
                f.write(data)
            return ("ok", len(data))
        except Exception as e:
            if attempt == retries - 1:
                return ("fail", str(e))
            time.sleep(0.8 * (attempt + 1))
    return ("fail", "unknown")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", help="线网 JSON，用来取 bbox")
    ap.add_argument("--bbox", help="lng1,lat1,lng2,lat2；给了就不用 --input")
    ap.add_argument("--zmin", type=int, default=10)
    ap.add_argument("--zmax", type=int, default=13)
    ap.add_argument("--source", default="gray", choices=sorted(SOURCES))
    ap.add_argument("--out", help="输出目录，默认 tools/out/offline_tiles")
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--pad", type=float, default=0.01, help="bbox 外扩度数")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--name", help="写进清单的名字，默认取输入文件名")
    ap.add_argument("--webp", type=int, nargs="?", const=80, default=0,
                    help="下载完转成 WebP（可带质量，默认 80）；不写就不转")
    ap.add_argument("--strip-metro", action="store_true",
                    help="下载完把高德瓦片里烤进去的地铁线压成灰色（仅 amap 需要）")
    ap.add_argument("--near-stations", action="store_true",
                    help="最深层只下「有站点经过」的瓦片，其余交给上一层放大（大幅省体积）")
    ap.add_argument("--near-margin", type=int, default=1, help="掩码外扩瓦片数，默认 1")
    args = ap.parse_args()

    if args.bbox:
        bbox = tuple(float(v) for v in args.bbox.split(","))
    elif args.input:
        bbox = bbox_of_drawing(args.input)
    else:
        raise SystemExit("要么 --input，要么 --bbox")

    bbox = (bbox[0] - args.pad, bbox[1] - args.pad, bbox[2] + args.pad, bbox[3] + args.pad)
    src = SOURCES[args.source]
    zmax = min(args.zmax, src["max_z"])
    outdir = args.out or os.path.join(ROOT, "tools", "out", "offline_tiles")

    # --- 规划 ---
    plan = []
    print(f"bbox = {bbox[0]:.4f},{bbox[1]:.4f},{bbox[2]:.4f},{bbox[3]:.4f}")
    print(f"source = {args.source}   zoom = {args.zmin}..{zmax}")
    # 最深层只在"有站点的地方"铺：郊区/山区根本没线网，多铺的瓦片纯浪费体积，
    # 缺的瓦片由 viewer 自动用上一层的祖先瓦片放大顶上（viewer 的 pickTile 金字塔回退）
    mask = None
    if args.near_stations and args.input:
        mask = station_tiles(args.input, zmax)
        print(f"深层掩码：z{zmax} 站点落在 {len(mask)} 块瓦片里，外扩 {args.near_margin} 块")
    total_tiles = 0
    for z in range(args.zmin, zmax + 1):
        x0, x1, y0, y1 = tile_range(bbox, z)
        nx, ny = x1 - x0 + 1, y1 - y0 + 1
        cnt = 0
        for x in range(x0, x1 + 1):
            for y in range(y0, y1 + 1):
                if mask is not None and z == zmax:
                    m = args.near_margin
                    if not any((x + dx, y + dy) in mask
                               for dx in range(-m, m + 1) for dy in range(-m, m + 1)):
                        continue
                plan.append((z, x, y))
                cnt += 1
        total_tiles += cnt
        extra = f"（原 {nx * ny} 块，掩码后）" if mask is not None and z == zmax and cnt != nx * ny else ""
        print(f"  z{z:<2} {nx:>3} x {ny:<3} = {cnt:>5} 块{extra}")

    if args.dry_run:
        # 用 z=zmin 那一层的平均体积粗估（没有样本时按 18 KB/块）
        print(f"\n合计 {total_tiles} 块，粗估 {total_tiles * 18 / 1024:.1f} MB（按 18 KB/块）")
        return 0

    # --- 下载 ---
    os.makedirs(outdir, exist_ok=True)
    ok = skip = fail = 0
    bytes_new = 0
    t0 = time.time()
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        futures = []
        for t in plan:
            futures.append(pool.submit(fetch_one, t, src, outdir))
            time.sleep(src["min_interval"] / max(1, args.workers))
        for i, fut in enumerate(as_completed(futures), 1):
            status, info = fut.result()
            if status == "ok":
                ok += 1
                bytes_new += info
            elif status == "skip":
                skip += 1
            else:
                fail += 1
                if fail <= 5:
                    print(f"  失败 {info}")
            if i % 100 == 0 or i == len(futures):
                print(f"  进度 {i}/{len(futures)}  新增 {ok}  已存在 {skip}  失败 {fail}", flush=True)

    # 统计落盘总量（含之前下的）
    disk = 0
    for root, _, files in os.walk(os.path.join(outdir, "tiles")):
        for f in files:
            disk += os.path.getsize(os.path.join(root, f))

    ext = src["ext"]
    if args.strip_metro:
        if Image is None:
            raise SystemExit("--strip-metro 需要 Pillow")
        # 两个开关一起给时，去线直接写成 WebP，省掉一次 RGBA PNG 落盘
        strip_metro(outdir, quality=args.webp or 0)
        if args.webp:
            ext = "webp"
    if args.webp and ext != "webp":
        if Image is None:
            raise SystemExit("--webp 需要 Pillow")
        ext = pack_webp(outdir, quality=args.webp)
    if ext != src["ext"]:
        disk = 0
        for root, _, files in os.walk(os.path.join(outdir, "tiles")):
            for f in files:
                disk += os.path.getsize(os.path.join(root, f))

    # --- 清单 ---
    manifest = {
        "source": args.source,
        "attribution": src["attribution"],
        "tile_size": 256,
        "ext": ext,
        "zmin": args.zmin,
        "zmax": zmax,
        "bbox": [round(v, 6) for v in bbox],
        "dir": "tiles",
        "url": src["url"],
        "note": "预下载瓦片，仅本地使用；分发前请确认瓦片方的授权条款",
    }
    name = args.name or (os.path.splitext(os.path.basename(args.input))[0].strip() if args.input else "basemap")
    manifest["name"] = name
    mpath = os.path.join(outdir, "basemap.json")
    with open(mpath, "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)

    print(f"\n完成：新增 {ok}，复用 {skip}，失败 {fail}，耗时 {time.time() - t0:.0f}s")
    print(f"落盘 {disk / 1024 / 1024:.1f} MB（{total_tiles} 块规划）")
    print(f"清单 {mpath}")
    return 0 if fail == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
