#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""解析 dexdump 输出，构建 源文件 → {行号: [按字节码顺序的字符串常量]} 映射。

注意：dexdump 的 source_file_idx 在类块**末尾**才出现，而方法在它前面。
所以按"方法→类"两级缓冲，读到 source 行时把整个类缓冲归属到该源文件。
"""
import json
import re
import pathlib

DUMP = pathlib.Path(r"C:\Users\DongYD\AppData\Local\Temp\dexwork2\dump3.txt")
OUT = pathlib.Path(r"C:\Users\DongYD\AppData\Local\Temp\dexwork2\dexmap.json")

RE_CLASS = re.compile(r"  Class descriptor  : 'L([^;]+);'")
RE_SOURCE = re.compile(r"  source_file_idx\s*: \d+ \((.+?)\)")
RE_INSTR = re.compile(r"^\s*[0-9a-f]+:.*?\|([0-9a-f]+): (?:const-string(?:/jumbo)? v\d+, )(.*)$")
RE_POS = re.compile(r"^        0x([0-9a-f]+) line=(\d+)$")


def parse_str(rest: str) -> str | None:
    rest = rest.strip()
    if not rest.startswith('"'):
        return None
    out = []
    i = 1
    while i < len(rest):
        c = rest[i]
        if c == "\\" and i + 1 < len(rest):
            nxt = rest[i + 1]
            if nxt == "n":
                out.append("\n")
            elif nxt == "t":
                out.append("\t")
            elif nxt == "r":
                out.append("\r")
            elif nxt == '"':
                out.append('"')
            elif nxt == "\\":
                out.append("\\")
            elif nxt == "u":
                out.append(chr(int(rest[i + 2 : i + 6], 16)))
                i += 4
            else:
                out.append(nxt)
            i += 2
            continue
        if c == '"':
            break
        out.append(c)
        i += 1
    return "".join(out)


def main() -> None:
    result: dict[str, dict[str, list[str]]] = {}
    # 类级缓冲：(行号, [该行字符串...]) 列表
    pending: list[tuple[int, list[str]]] = []
    cls_source: str | None = None
    # 方法级缓冲
    cur_instrs: list[tuple[int, str]] = []
    cur_pos: list[tuple[int, int]] = []
    in_positions = False

    def flush_method():
        nonlocal cur_instrs, cur_pos, in_positions, pending
        if cur_instrs and cur_pos:
            tbl = sorted(cur_pos)
            lines: dict[int, list[str]] = {}
            for addr, s in cur_instrs:
                ln = None
                for pa, l in tbl:
                    if pa <= addr:
                        ln = l
                    else:
                        break
                if ln is None:
                    continue
                lines.setdefault(ln, []).append(s)
            for ln, ss in lines.items():
                pending.append((ln, ss))
        cur_instrs = []
        cur_pos = []
        in_positions = False

    def flush_class():
        nonlocal pending, cls_source
        if cls_source and pending:
            fm = result.setdefault(cls_source, {})
            for ln, ss in pending:
                fm.setdefault(str(ln), []).extend(ss)
        pending = []
        cls_source = None

    n_const = 0
    with open(DUMP, encoding="utf-8", errors="replace") as f:
        for raw in f:
            line = raw.rstrip("\n")
            m = RE_CLASS.match(line)
            if m:
                flush_method()
                flush_class()
                continue
            m = RE_SOURCE.match(line)
            if m:
                flush_method()
                cls_source = m.group(1)
                flush_class()
                continue
            if line.startswith("      positions"):
                in_positions = True
                continue
            if line.startswith("      locals") or line.startswith("      catches"):
                if in_positions:
                    flush_method()
                continue
            m = RE_POS.match(line)
            if m and in_positions:
                cur_pos.append((int(m.group(1), 16), int(m.group(2))))
                continue
            m = RE_INSTR.match(line)
            if m:
                s = parse_str(m.group(2))
                if s is not None:
                    cur_instrs.append((int(m.group(1), 16), s))
                    n_const += 1
    flush_method()
    flush_class()

    keep = {k: v for k, v in result.items() if k.endswith(".kt")}
    OUT.write_text(json.dumps(keep, ensure_ascii=False), encoding="utf-8")
    total = sum(sum(len(x) for x in v.values()) for v in keep.values())
    print(f"const-string 总数 {n_const}；.kt 源文件 {len(keep)} 个，行条目 {total} → {OUT}")
    for k in sorted(keep):
        print(f"  {k}: {sum(len(x) for x in keep[k].values())} 条")


if __name__ == "__main__":
    main()
