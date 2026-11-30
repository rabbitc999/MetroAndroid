#!/usr/bin/env python3
"""Small helper for closed-loop Android UI debugging over adb."""

from __future__ import annotations

import argparse
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

REMOTE_XML = "/sdcard/ui_debug_window.xml"


def run_adb(args: list[str], *, binary: bool = False) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["adb", *args],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=True,
    )


def dump_tree():
    run_adb(["shell", "uiautomator", "dump", REMOTE_XML])
    local = Path("ui_debug_window.xml")
    run_adb(["pull", REMOTE_XML, str(local)])
    raw = local.read_text(encoding="utf-8", errors="replace")
    end = raw.find("</hierarchy>")
    if end >= 0:
        raw = raw[: end + len("</hierarchy>")]
    local.unlink(missing_ok=True)
    return ET.fromstring(raw)


def node_label(node) -> str:
    return node.get("text") or node.get("content-desc") or ""


def parse_bounds(value: str) -> tuple[int, int, int, int]:
    left, top, right, bottom = value.replace("][", ",").strip("[]").split(",")
    return int(left), int(top), int(right), int(bottom)


def tap_text(text: str, *, exact: bool = False) -> None:
    root = dump_tree()
    matches = []
    for node in root.iter("node"):
        label = node_label(node)
        if not label or not node.get("bounds"):
            continue
        if (label == text if exact else text in label):
            matches.append(node)
    if not matches:
        raise SystemExit(f"no UI node matching: {text!r}")
    node = matches[0]
    left, top, right, bottom = parse_bounds(node.get("bounds"))
    x, y = (left + right) // 2, (top + bottom) // 2
    print(f"tap {node_label(node)!r} at ({x}, {y})")
    run_adb(["shell", "input", "tap", str(x), str(y)])


def screenshot(path: str) -> None:
    out = Path(path)
    out.parent.mkdir(parents=True, exist_ok=True)
    result = run_adb(["exec-out", "screencap", "-p"])
    out.write_bytes(result.stdout)
    print(f"saved {out}")


def main() -> None:
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("dump")
    tap = sub.add_parser("tap")
    tap.add_argument("text")
    tap.add_argument("--exact", action="store_true")

    shot = sub.add_parser("shot")
    shot.add_argument("path")

    sub.add_parser("back")

    args = parser.parse_args()

    if args.command == "dump":
        root = dump_tree()
        for node in root.iter("node"):
            label = node_label(node)
            if label and node.get("bounds"):
                print(f"{label} | {node.get('bounds')}")
    elif args.command == "tap":
        tap_text(args.text, exact=args.exact)
    elif args.command == "shot":
        screenshot(args.path)
    elif args.command == "back":
        run_adb(["shell", "input", "keyevent", "4"])


if __name__ == "__main__":
    try:
        main()
    except subprocess.CalledProcessError as exc:
        sys.stderr.write(exc.stderr.decode("utf-8", errors="replace"))
        raise
