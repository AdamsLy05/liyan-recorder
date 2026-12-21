#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
理砚· 署名头注入工具
作者：李炎（AdamsLy）

用途：为 Android 工程内全部 .kt 文件幂等注入版权署名头。
- 幂等：头部已含标记 'AdamsLy' 的文件自动跳过，可反复运行。
- 只加注释，不改任何代码逻辑；注入后文件仍能被 Kotlin 正常编译。

用法：
    python tools/add_signature_headers.py            # 注入
    python tools/add_signature_headers.py --check    # 只统计现状
    python tools/add_signature_headers.py --revert   # 移除本工具注入的头
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

# ---------------------------------------------------------------- 常量
MARK = "AdamsLy"                       # 幂等判定标记
BEGIN = "/* ===== 理砚·SIGN-BEGIN ====="
END = "===== 理砚·SIGN-END ===== */"

HEADER_TMPL = """\
{begin}
 * 理砚· 每日自我记录
 * 作者：李炎（AdamsLy）  ·  原创作品，保留署名权
 * 未经许可禁止以任何形式复制、转载或用于声称原创。
 * 文件：{name}
{end}
"""

SRC_ROOT = Path(__file__).resolve().parent.parent / "app" / "src" / "main" / "java"


def build_header(path: Path) -> str:
    return HEADER_TMPL.format(begin=BEGIN, end=END, name=path.name)


def has_mark(text: str) -> bool:
    """只看文件头部 40 行，避免把代码里偶然出现的字符串误判为已署名。"""
    return MARK in "\n".join(text.splitlines()[:40])


def inject(path: Path) -> str:
    text = path.read_text(encoding="utf-8")
    if has_mark(text) or BEGIN in text:
        return "skip"
    # 处理 BOM
    bom = ""
    if text.startswith("\ufeff"):
        bom, text = "\ufeff", text[1:]
    path.write_text(bom + build_header(path) + text, encoding="utf-8", newline="")
    return "inject"


def revert(path: Path) -> str:
    text = path.read_text(encoding="utf-8")
    if BEGIN not in text:
        return "skip"
    start = text.index(BEGIN)
    end = text.index(END) + len(END)
    tail = text[end:]
    if tail.startswith("\n"):
        tail = tail[1:]
    path.write_text(text[:start] + tail, encoding="utf-8", newline="")
    return "revert"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true", help="只统计，不修改")
    ap.add_argument("--revert", action="store_true", help="移除已注入的署名头")
    args = ap.parse_args()

    if not SRC_ROOT.exists():
        print(f"[ERR] 源码目录不存在：{SRC_ROOT}")
        return 2

    files = sorted(SRC_ROOT.rglob("*.kt"))
    stat = {"inject": 0, "skip": 0, "revert": 0, "done": 0}

    for f in files:
        if args.check:
            stat["done" if has_mark(f.read_text(encoding="utf-8")) else "skip"] += 1
        elif args.revert:
            stat[revert(f)] += 1
        else:
            stat[inject(f)] += 1

    total = len(files)
    if args.check:
        print(f"共 {total} 个 .kt，已署名 {stat['done']}，未署名 {stat['skip']}")
    elif args.revert:
        print(f"共 {total} 个 .kt，移除 {stat['revert']}，跳过 {stat['skip']}")
    else:
        print(f"共 {total} 个 .kt，新署名 {stat['inject']}，已存在跳过 {stat['skip']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
