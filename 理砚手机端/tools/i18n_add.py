#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""把一批中英词条追加进 strings_generated.xml（values 与 values-en 末尾）。

用法：
    python tools/i18n_add.py batch_b1.json

数据文件格式（JSON 数组）：
    [{"key": "u_notifytexts_041_t", "zh": "今天还没记", "en": "Nothing logged today"}, ...]

校验项（任一不过就直接报错退出）：
  1. key 在两份现有资源里都不重复；
  2. 追加后 values / values-en 的 key 集合完全相等；
  3. 同一 key 的 zh/en 占位符（%1$s 之类）种类与数量一致；
  4. XML 转义：' & < > 一律转义；首尾空格整值加双引号；换行写成 \\n。
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ZH = ROOT / "app/src/main/res/values/strings_generated.xml"
EN = ROOT / "app/src/main/res/values-en/strings_generated.xml"

NAME_RE = re.compile(r'<string name="([^"]+)"')
PH_RE = re.compile(r"%(?:\d+\$)?[sd]")


def escape(value: str) -> str:
    """按 Android 资源约定转义。注意顺序：& 必须最先。"""
    v = value.replace("&", "&amp;")
    v = v.replace("<", "&lt;").replace(">", "&gt;")
    v = v.replace("\n", "\\n")
    v = v.replace("'", "\\'")
    v = v.replace('"', '\\"')
    if v != v.strip():
        v = '"' + v + '"'
    return v


def existing_keys(path: Path) -> set[str]:
    return set(NAME_RE.findall(path.read_text(encoding="utf-8")))


def append_entries(path: Path, entries: list[tuple[str, str]]) -> None:
    text = path.read_text(encoding="utf-8")
    marker = "</resources>"
    idx = text.rfind(marker)
    if idx < 0:
        raise RuntimeError(f"没找到 {marker}：{path}")
    head, tail = text[:idx], text[idx:]
    if not head.endswith("\n"):
        head += "\n"
    body = "".join(
        f'    <string name="{key}">{escape(val)}</string>\n'
        for key, val in entries
    )
    path.write_text(head + body + tail, encoding="utf-8")


def main(data_file: str) -> int:
    data = json.loads(Path(data_file).read_text(encoding="utf-8"))
    seen: dict[str, int] = {}
    for item in data:
        key = item["key"]
        if key in seen:
            raise RuntimeError(f"数据文件里 key 重复：{key}")
        seen[key] = 1

    zh_exist, en_exist = existing_keys(ZH), existing_keys(EN)
    dup_zh = [k for k in seen if k in zh_exist]
    dup_en = [k for k in seen if k in en_exist]
    if dup_zh or dup_en:
        raise RuntimeError(f"key 已存在：zh={dup_zh[:5]} en={dup_en[:5]}")

    for item in data:
        zh_ph = sorted(PH_RE.findall(item["zh"]))
        en_ph = sorted(PH_RE.findall(item["en"]))
        if zh_ph != en_ph:
            raise RuntimeError(
                f"{item['key']} 占位符不一致 zh={zh_ph} en={en_ph}"
            )

    append_entries(ZH, [(i["key"], i["zh"]) for i in data])
    append_entries(EN, [(i["key"], i["en"]) for i in data])

    zh_new, en_new = existing_keys(ZH), existing_keys(EN)
    print(f"追加 {len(data)} 条。values={len(zh_new)} values-en={len(en_new)}")
    print("zh-only:", sorted(zh_new - en_new)[:5])
    print("en-only:", sorted(en_new - zh_new)[:5])
    if zh_new != en_new:
        raise RuntimeError("中英 key 集合不一致")
    return 0


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(1)
    raise SystemExit(main(sys.argv[1]))
