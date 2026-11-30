#!/usr/bin/env python3
"""Apply the shared Material 3 color/typography tokens to all layout XML files."""

from __future__ import annotations

import re
from pathlib import Path

BASE_RES = Path(__file__).resolve().parents[1] / "app/src/main/res"
ROOT = BASE_RES / "layout"
STYLE_FILE = BASE_RES / "values/styles.xml"

PRIMARY_COLORS = {
    "#5A73E8", "#1A73E8", "#1565C0", "#2196F3", "#0B3B5C", "#0b3b5c",
    "#7B68EE", "#6750A4",
}
SURFACE_COLORS = {
    "#F5F7FA", "#F0F2F5", "#F0F4F8", "#FAFAFA", "#F5F5F5",
}
ON_SURFACE_COLORS = {"#333333", "#333", "#555555", "#555", "#666666", "#666"}
MUTED_COLORS = {"#999999", "#999", "#CCCCCC", "#ccc", "#DDDDDD", "#DDD"}
ERROR_COLORS = {"#FF0000", "#F00", "#C62828", "#c62828"}

ATTR_RE = re.compile(
    r'(android:(?:textColor|background|backgroundTint)|app:(?:cardBackgroundColor|iconTint|drawableTint|strokeColor))="(#[0-9A-Fa-f]{3,8})"'
)
SHADOW_RE = re.compile(r'\s*android:shadow(?:Color|Dx|Dy|Radius)="[^"]*"')
ITEM_RE = re.compile(
    r'(<item name="(android:textColor|android:backgroundTint|android:background)">)([^<]+)(</item>)'
)
ITEM_SHADOW_RE = re.compile(
    r'\s*<item name="android:shadow(?:Color|Dx|Dy|Radius)">[^<]*</item>'
)


def map_color(attr: str, color: str) -> str:
    upper = color.upper()
    if attr in {"android:textColor", "app:iconTint", "app:drawableTint"}:
        if upper in PRIMARY_COLORS or upper in {"#6750A4"}:
            return "?attr/colorPrimary"
        if upper in ON_SURFACE_COLORS:
            return "?attr/colorOnSurface"
        if upper in MUTED_COLORS:
            return "?attr/colorOnSurfaceVariant"
        if upper in ERROR_COLORS:
            return "?attr/colorError"
    if attr in {"android:background", "android:backgroundTint", "app:cardBackgroundColor"}:
        if upper in SURFACE_COLORS or upper in {"#FFFFFF"}:
            return "?attr/colorSurface"
        if upper in PRIMARY_COLORS:
            return "?attr/colorPrimary"
        if upper in MUTED_COLORS:
            return "?attr/colorSurfaceVariant"
    if attr == "app:strokeColor" and upper in MUTED_COLORS:
        return "?attr/colorSurfaceVariant"
    return color


def unify(text: str) -> str:
    text = ATTR_RE.sub(lambda m: f'{m.group(1)}="{map_color(m.group(1), m.group(2))}"', text)
    text = re.sub(r'app:cardCornerRadius="[^"]+"', 'app:cardCornerRadius="12dp"', text)
    text = re.sub(r'app:cardElevation="[^"]+"', 'app:cardElevation="2dp"', text)
    text = re.sub(r'android:textSize="26sp"', 'android:textSize="24sp"', text)
    text = re.sub(r'android:textSize="32sp"', 'android:textSize="24sp"', text)
    text = SHADOW_RE.sub("", text)

    def replace_item(match: re.Match[str]) -> str:
        attr, value = match.group(2), match.group(3).strip()
        if not value.startswith("#"):
            return match.group(0)
        return f"{match.group(1)}{map_color(attr, value)}{match.group(4)}"

    text = ITEM_RE.sub(replace_item, text)
    text = ITEM_SHADOW_RE.sub("", text)
    return text


def main() -> None:
    changed = 0
    paths = list(ROOT.rglob("*.xml"))
    if STYLE_FILE.exists():
        paths.append(STYLE_FILE)
    for path in paths:
        original = path.read_text(encoding="utf-8")
        updated = unify(original)
        if updated != original:
            path.write_text(updated, encoding="utf-8")
            changed += 1
    print(f"resources unified: {changed}")


if __name__ == "__main__":
    main()
