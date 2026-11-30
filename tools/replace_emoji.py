#!/usr/bin/env python3
"""Replace emoji icons in Android sources with vector drawables and plain text."""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "app/src/main"

# Longest sequences first so variation selectors are consumed with the base emoji.
EMOJI_ICON = [
    ("🗺️", "ic_map"),
    ("🏙️", "ic_city"),
    ("⏱️", "ic_clock"),
    ("⚖️", "ic_balance"),
    ("✏️", "ic_edit"),
    ("🖼️", "ic_image"),
    ("🖼", "ic_image"),
    ("⚙️", "ic_settings"),
    ("📷", "ic_camera"),
    ("📸", "ic_camera"),
    ("🗑", "ic_trash"),
    ("🚇", "ic_train"),
    ("🚉", "ic_train"),
    ("📍", "ic_pin"),
    ("📌", "ic_pin"),
    ("🔍", "ic_search"),
    ("🔄", "ic_refresh"),
    ("➕", "ic_plus"),
    ("➖", "ic_minus"),
    ("💾", "ic_save"),
    ("👥", "ic_people"),
    ("🎲", "ic_dice"),
    ("📏", "ic_ruler"),
    ("💰", "ic_money"),
    ("📊", "ic_chart"),
    ("💡", "ic_info"),
    ("🧭", "ic_navigation"),
    ("📋", "ic_list"),
    ("📅", "ic_calendar"),
    ("📝", "ic_note"),
    ("🏠", "ic_home"),
    ("🏢", "ic_building"),
    ("📂", "ic_folder"),
    ("📥", "ic_download"),
    ("📤", "ic_upload"),
    ("🕒", "ic_clock"),
    ("🏁", "ic_check"),
    ("✅", "ic_check"),
    ("⚠️", "ic_info"),
    ("⚠", "ic_info"),
    ("🚶", ""),
    ("⏳", "ic_clock"),
    ("❌", "ic_close"),
    ("☰", "ic_menu"),
    ("✍", "ic_edit"),
    ("😂", ""),
    ("✓", ""),
]

ALL_EMOJI = [emoji for emoji, _ in EMOJI_ICON]
TEXT_RE = re.compile(r'\b(android|tools):(text)="([^"]*)"')
TAG_RE = re.compile(r"<[A-Za-z][^>]*>", re.S)


def strip_emoji(value: str) -> str:
    for emoji in ALL_EMOJI:
        value = value.replace(emoji, "")
    value = re.sub(r"\s{2,}", " ", value)
    return value.strip()


def first_icon(value: str) -> str | None:
    for emoji, icon in EMOJI_ICON:
        if emoji in value:
            return icon or None
    return None


def insert_attr(tag: str, attr: str) -> str:
    if attr.split("=", 1)[0] in tag:
        return tag
    idx = tag.rfind(">")
    if idx < 0:
        return tag
    if idx > 0 and tag[idx - 1] == "/":
        idx -= 1
    return tag[:idx].rstrip() + "\n    " + attr + tag[idx:]


def ensure_app_namespace(text: str) -> str:
    first_tag = TAG_RE.search(text)
    if not first_tag:
        return text
    tag = first_tag.group(0)
    if "xmlns:app=" in tag:
        return text
    new_tag = insert_attr(tag, 'xmlns:app="http://schemas.android.com/apk/res-auto"')
    return text[: first_tag.start()] + new_tag + text[first_tag.end() :]


def process_xml(path: Path) -> tuple[int, int]:
    text = path.read_text(encoding="utf-8")
    icon_inserted = False
    changed = False

    def replace_tag(match: re.Match[str]) -> str:
        nonlocal changed, icon_inserted
        tag = match.group(0)
        text_match = TEXT_RE.search(tag)
        if not text_match:
            return tag
        original = text_match.group(3)
        if not any(emoji in original for emoji in ALL_EMOJI):
            return tag
        cleaned = strip_emoji(original)
        new_text = f'{text_match.group(1)}:{text_match.group(2)}="{cleaned}"'
        tag = tag[: text_match.start()] + new_text + tag[text_match.end() :]
        icon = first_icon(original)
        if icon:
            if "MaterialButton" in tag:
                tag = insert_attr(tag, f'app:icon="@drawable/{icon}"')
                tag = insert_attr(tag, 'app:iconTint="@color/metro_accent"')
                tag = insert_attr(tag, 'app:iconPadding="8dp"')
            else:
                tag = insert_attr(tag, f'app:drawableStartCompat="@drawable/{icon}"')
                tag = insert_attr(tag, 'app:drawableTint="@color/metro_accent"')
                tag = insert_attr(tag, 'android:drawablePadding="8dp"')
            if "android:contentDescription=" not in tag and cleaned == "":
                tag = insert_attr(tag, 'android:contentDescription="图标按钮"')
            icon_inserted = True
        changed = True
        return tag

    new_text = TAG_RE.sub(replace_tag, text)
    if icon_inserted:
        new_text = ensure_app_namespace(new_text)
    if changed:
        path.write_text(new_text, encoding="utf-8")
    return (1 if changed else 0, 1 if icon_inserted else 0)


STRING_RE = re.compile(r'"((?:\\.|[^"\\])*)"')


def process_java(path: Path) -> int:
    text = path.read_text(encoding="utf-8")
    changed = False

    def replace_string(match: re.Match[str]) -> str:
        nonlocal changed
        value = match.group(1)
        if not any(emoji in value for emoji in ALL_EMOJI):
            return match.group(0)
        cleaned = strip_emoji(value)
        changed = True
        return f'"{cleaned}"'

    new_text = STRING_RE.sub(replace_string, text)
    if changed:
        path.write_text(new_text, encoding="utf-8")
    return 1 if changed else 0


def main() -> None:
    layout_changed = icon_count = java_changed = 0
    for path in (ROOT / "res/layout").rglob("*.xml"):
        changed, icons = process_xml(path)
        layout_changed += changed
        icon_count += icons
    for path in list((ROOT / "java").rglob("*.java")) + list((ROOT / "java").rglob("*.kt")):
        java_changed += process_java(path)
    print(f"layouts changed: {layout_changed}, icons inserted: {icon_count}, java/kt changed: {java_changed}")


if __name__ == "__main__":
    main()
