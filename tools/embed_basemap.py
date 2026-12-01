#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
把离线底图清单写进线网 JSON 的 `basemap` 字段。

设计要点：
  * 瓦片本身不进 JSON（几十 MB 的 base64 会让解析直接 OOM），只进一个指向目录的
    清单；JSON 仍然是"自描述"的 —— 读到这份线网就知道去哪找底图。
  * `dir` 一律写成**相对线网 JSON 文件**的路径，这样把
    `xxx.json + basemap/` 整包搬到 assets 下任何一层都不用改字段。

用法：
    # 把 tools/out/offline/beijing_osm 的清单写进测试 JSON
    python tools/embed_basemap.py --json tools/out/offline/beijing_test.json \
        --tiles tools/out/offline/beijing_osm

    # 只预览会写什么（不落盘）
    python tools/embed_basemap.py --json ... --tiles ... --dry-run
"""

from __future__ import annotations

import argparse
import json
import os
import sys


def load(p):
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", required=True, help="线网 JSON")
    ap.add_argument("--tiles", required=True, help="瓦片目录：直接放 <z>/<x>/<y>.* 的那一层")
    ap.add_argument("--manif", help="fetch_tiles.py 写的 basemap.json；默认在 --tiles 或它的上一级找")
    ap.add_argument("--dir-name", default="basemap", help="搬进 assets 后瓦片目录叫什么，默认 basemap")
    ap.add_argument("--attribution", help="覆盖清单里的版权串")
    ap.add_argument("--indent", type=int, help="输出缩进；不给则沿用原文件是否有换行")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    tiles_dir = os.path.abspath(args.tiles)
    if not os.path.isdir(tiles_dir):
        raise SystemExit(f"不是目录：{tiles_dir}")
    manif_path = args.manif
    if not manif_path:
        for cand in (os.path.join(tiles_dir, "basemap.json"),
                     os.path.join(os.path.dirname(tiles_dir), "basemap.json")):
            if os.path.exists(cand):
                manif_path = cand
                break
    manif = load(manif_path) if manif_path and os.path.exists(manif_path) else {}

    # 以磁盘上的真实扩展名为准：清单可能是下载时写的，之后又转过 WebP
    ext = manif.get("ext", "png")
    found = False
    for root, _, files in os.walk(tiles_dir):
        hit = [f for f in files if os.path.splitext(f)[1].lstrip(".").lower() in ("png", "jpg", "jpeg", "webp")]
        if hit:
            ext = os.path.splitext(hit[0])[1].lstrip(".").lower()
            found = True
            break
    if not found:
        raise SystemExit(f"{tiles_dir} 里没有瓦片文件")

    json_path = os.path.abspath(args.json)
    # 目标布局：<json 所在目录>/<dir-name>/<z>/<x>/<y>.png
    rel = args.dir_name.replace(os.sep, "/").rstrip("/")
    block = {
        "dir": rel,
        "zmin": manif.get("zmin", 10),
        "zmax": manif.get("zmax", 14),
        "ext": ext,
        "source": manif.get("source", ""),
        "attribution": args.attribution or manif.get("attribution", ""),
        "bbox": manif.get("bbox"),
        "tile_size": manif.get("tile_size", 256),
        # 手工纠偏（度）：[东移经度, 北移纬度]，0.001° ≈ 100 m。
        # 底图和线网整体差一个固定量时改这里，不用动代码。
        "offset": manif.get("offset", [0, 0]),
    }

    doc = load(json_path)
    doc["basemap"] = block
    # 保持原文件的排版风格：原本是缩进格式的还按 2 空格缩进，别把 40 万字的 JSON
    # 压成一行（git diff 会炸）
    with open(json_path, encoding="utf-8") as f:
        original = f.read()
    pretty = "\n" in original
    if args.indent is not None:
        pretty = args.indent > 0
    if pretty:
        text = json.dumps(doc, ensure_ascii=False, indent=args.indent or 2)
    else:
        text = json.dumps(doc, ensure_ascii=False, separators=(",", ":"))

    print(f"basemap = {json.dumps(block, ensure_ascii=False)}")
    print(f"输出 {json_path}  {len(text) / 1024:.0f} KB")
    print(f"瓦片应放在 {os.path.join(os.path.dirname(json_path), rel)}/<z>/<x>/<y>.{block['ext']}")
    if args.dry_run:
        return 0
    with open(json_path, "w", encoding="utf-8") as f:
        f.write(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
