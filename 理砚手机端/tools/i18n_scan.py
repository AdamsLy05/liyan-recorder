#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""扫描某个 .kt 文件里的「代码级」中文字面量（自动跳过注释），输出行号 + 原文。

用法：
    python tools/i18n_scan.py app/src/main/java/com/myai/daily/logic/UiElement.kt

说明：
  - 只找双引号字符串里含 CJK 的字面量；
  - 跳过 //、/* */、* 开头的行注释（注释里的中文属于 keep-Chinese 白名单，不抽）；
  - 同一行有多条时，按出现顺序输出。
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

CJK = re.compile(r"[\u4e00-\u9fff]")
STR = re.compile(r'"((?:[^"\\]|\\.)*)"')


def strip_comments(line: str) -> str:
    """去掉行尾 // 注释；块注释由调用方按状态跟踪。"""
    out = []
    i = 0
    n = len(line)
    while i < n:
        c = line[i]
        if c == '"':
            out.append(c)
            i += 1
            while i < n:
                out.append(line[i])
                if line[i] == "\\":
                    if i + 1 < n:
                        out.append(line[i + 1])
                        i += 2
                        continue
                elif line[i] == '"':
                    i += 1
                    break
                i += 1
            continue
        if c == "/" and i + 1 < n and line[i + 1] == "/":
            break
        out.append(c)
        i += 1
    return "".join(out)


def main(path: str) -> int:
    src = Path(path).read_text(encoding="utf-8").splitlines()
    in_block = False
    for no, raw in enumerate(src, start=1):
        line = raw
        if in_block:
            if "*/" in line:
                in_block = False
                line = line.split("*/", 1)[1]
            else:
                continue
        if line.lstrip().startswith("/*") and "*/" not in line:
            in_block = True
            line = line.split("/*", 1)[0]
        line = strip_comments(line)
        hits = [m.group(1) for m in STR.finditer(line) if CJK.search(m.group(1))]
        if hits:
            for h in hits:
                print(f"{no}\t{h}")
    return 0


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(1)
    raise SystemExit(main(sys.argv[1]))
