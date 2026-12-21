#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""为剩余 R.string.u_* ref 生成带上下文的恢复报告，供人工填写原文映射。"""
import re
import pathlib
import json

ROOT = pathlib.Path(r"C:\Users\DongYD\Desktop\理砚开发\理砚手机端")
UI = ROOT / "app/src/main/java/com/myai/daily/ui"
OUT = ROOT / "_i18n_restore" / "manual_report.md"
KNOWN = ROOT / "_i18n_restore" / "manual_map.json"

REF = re.compile(r"R\.string\.(u_[a-z0-9_]+_\d+)")
CN = re.compile(r"[\u4e00-\u9fff]")

known = {}
if KNOWN.exists():
    known = json.loads(KNOWN.read_text(encoding="utf-8"))

out = []
todo = 0
for p in sorted(UI.glob("**/*.kt")):
    text = p.read_text(encoding="utf-8")
    if "R.string.u_" not in text:
        continue
    lines = text.split("\n")
    file_sites = []
    for i, ln in enumerate(lines):
        for m in REF.finditer(ln):
            k = m.group(1)
            if k in known:
                continue
            file_sites.append((i, k, m))
    if not file_sites:
        continue
    out.append(f"\n## {p.name}\n")
    for i, k, m in file_sites:
        todo += 1
        lo, hi = max(0, i - 2), min(len(lines), i + 3)
        out.append(f"### {k}  ({p.name}:{i + 1})")
        out.append("```kotlin")
        for j in range(lo, hi):
            mark = ">>" if j == i else "  "
            out.append(f"{mark} {j + 1:4d}| {lines[j]}")
        out.append("```")

OUT.write_text(
    "# i18n 剩余 ref 恢复报告\n\n对每个 key，在 manual_map.json 里填 {key: 原文中文字面量}。\n"
    + "\n".join(out),
    encoding="utf-8",
)
print(f"待人工 {todo} 处 → {OUT}")
