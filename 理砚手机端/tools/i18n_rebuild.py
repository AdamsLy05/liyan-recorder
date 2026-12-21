#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""从 dexmap 恢复 ui/*.kt 的原始中文字面量（把 stringResource(R.string.u_*) 换回原文）。

对齐规则（实证）：
  · dex 行号 = 原始文件行号（Compose 分组串 "(RingPage.kt:272)" 自证）。
  · 调用参数里的 const-string 行号 = **调用起始行**。
  · 抽取器只替换、不加行（除顶部 import +0~2 行）→ 每文件试 S ∈ {0,1,2} 打分。

一个"语句"（从语句起始行到 ref 行）内：
  · dex 组（中文字符串）− 仍然留在代码里的中文字面量 = 被抽走的原文段；
  · 每个 ref 若有 k 个参数，原文是 k+1 段的字符串模板；
  · 段总数严格对上才动手，按源顺序切分重组 "${arg}"；对不上进人工清单。
"""
import json
import re
import pathlib
import shutil

ROOT = pathlib.Path(r"C:\Users\DongYD\Desktop\理砚开发\理砚手机端")
UI = ROOT / "app/src/main/java/com/myai/daily/ui"
DEXMAP = pathlib.Path(r"C:\Users\DongYD\AppData\Local\Temp\dexwork2\dexmap.json")
BACKUP = ROOT / "_i18n_restore" / "pre_rebuild"

CN = re.compile(r"[\u4e00-\u9fff]")
REF = re.compile(r"R\.string\.(u_[a-z0-9_]+_\d+)")
LIT = re.compile(r'"((?:[^"\\]|\\.)*)"')

dexmap = json.load(open(DEXMAP, encoding="utf-8"))


def unescape_kt(s: str) -> str:
    out = []
    i = 0
    while i < len(s):
        c = s[i]
        if c == "\\" and i + 1 < len(s):
            n = s[i + 1]
            mapping = {"n": "\n", "t": "\t", "r": "\r", '"': '"', "\\": "\\", "'": "'", "$": "$"}
            if n in mapping:
                out.append(mapping[n])
                i += 2
                continue
            if n == "u":
                out.append(chr(int(s[i + 2 : i + 6], 16)))
                i += 6
                continue
        out.append(c)
        i += 1
    return "".join(out)


def kt_escape(s: str) -> str:
    return (
        s.replace("\\", "\\\\")
        .replace('"', '\\"')
        .replace("\n", "\\n")
        .replace("\t", "\\t")
        .replace("$", "\\$")
    )


def find_call_span(text: str, ref_start: int) -> tuple[int, int]:
    """ref_start 指向 R.string.u_xxx 的 R。返回 (call_start, call_end_excl)。"""
    call = text.rfind("stringResource", max(0, ref_start - 40), ref_start)
    if call < 0:
        return -1, -1
    i = text.find("(", call)
    if i < 0 or i > ref_start:
        return -1, -1
    depth = 0
    j = i
    while j < len(text):
        if text[j] == "(":
            depth += 1
        elif text[j] == ")":
            depth -= 1
            if depth == 0:
                return call, j + 1
        j += 1
    return -1, -1


def parse_args(inner: str) -> list[str]:
    depth = 0
    parts = []
    cur = []
    for ch in inner:
        if ch in "([{":
            depth += 1
        elif ch in ")]}":
            depth -= 1
        if ch == "," and depth == 0:
            parts.append("".join(cur).strip())
            cur = []
        else:
            cur.append(ch)
    tail = "".join(cur).strip()
    if tail:
        parts.append(tail)
    return parts[1:] if len(parts) > 1 else []


def find_stmt_start(lines: list[str], idx: int) -> int:
    j = idx
    while j >= 0:
        stripped = re.sub(r"//.*$", "", lines[j]).rstrip()
        if re.search(r"[A-Za-z_]\w*\s*\($", stripped):
            return j
        if j < idx and stripped:
            if not re.search(r"[,()={\s]$", stripped):
                return j
        j -= 1
    return 0


def main() -> None:
    files = sorted(UI.glob("**/*.kt"))
    manual: list[str] = []
    total_restored = 0
    total_refs = 0
    BACKUP.mkdir(parents=True, exist_ok=True)

    for p in files:
        text = p.read_text(encoding="utf-8")
        if "R.string.u_" not in text:
            continue
        refs_all = list(REF.finditer(text))
        total_refs += len(refs_all)
        dm = dexmap.get(f"{p.stem}.kt")
        if dm is None:
            manual.append(f"{p.name}: dexmap 无此文件，{len(refs_all)} 个 ref 全部待人工")
            continue

        lines = text.split("\n")
        line_starts = [0]
        for ln in lines:
            line_starts.append(line_starts[-1] + len(ln) + 1)

        ref_sites = []  # (abs_start, abs_end, line_no, args)
        for m in REF.finditer(text):
            cs, ce = find_call_span(text, m.start())
            if cs < 0:
                continue
            line_no = sum(1 for ls in line_starts if ls <= m.start()) - 1
            inner = text[m.start() + len("stringResource") + 1 : ce - 1]
            ref_sites.append((cs, ce, line_no, parse_args(inner)))

        stmt_of: dict[int, int] = {}
        for site in ref_sites:
            ln = site[2]
            if ln not in stmt_of:
                stmt_of[ln] = find_stmt_start(lines, ln)

        best_s, best_score = 0, -1.0
        for s in (0, 1, 2):
            score = 0
            for st in stmt_of.values():
                for dd in (st - s, st - s - 1, st - s + 1):
                    grp = dm.get(str(dd))
                    if grp and any(CN.search(x) for x in grp):
                        score += 1
                        break
            if stmt_of and score / len(stmt_of) > best_score:
                best_score, best_s = score / len(stmt_of), s
        S = best_s

        stmt_groups: dict[int, list] = {}
        for site in ref_sites:
            stmt_groups.setdefault(stmt_of[site[2]], []).append(site)

        repl: list[tuple[int, int, str]] = []
        file_restored = 0

        for st, sites in sorted(stmt_groups.items()):
            lo, hi = st, max(x[2] for x in sites)
            need = sum(len(x[3]) + 1 for x in sites)

            def cn_of(key: str) -> list[str]:
                return [x for x in dm.get(key, []) if CN.search(x)]

            remain: list[str] = []
            for i in range(lo, hi + 1):
                code = re.sub(r"//.*$", "", lines[i])
                for m in LIT.finditer(code):
                    lit = unescape_kt(m.group(1))
                    if CN.search(lit):
                        remain.append(lit)

            def count_ok(pl: list[str]) -> bool:
                pl2 = list(pl)
                for r in remain:
                    if r in pl2:
                        pl2.remove(r)
                return len(pl2) == need

            pool = list(cn_of(str(st - S)))
            if not count_ok(pool):
                union: list[str] = []
                for dd in range(st - S - 3, hi - S + 4):
                    union.extend(cn_of(str(dd)))
                pool = union if count_ok(union) else None
            if pool is None:
                for x in sites:
                    manual.append(f"{p.name}:{x[2] + 1} 无可用 dex 组 需{need} ctx={lines[x[2]].strip()[:70]}")
                continue
            for r in remain:
                if r in pool:
                    pool.remove(r)
            if len(pool) != need:
                for x in sites:
                    manual.append(
                        f"{p.name}:{x[2] + 1} 段数不符 需{need} 有{len(pool)} refs={x[3]} ctx={lines[x[2]].strip()[:70]}"
                    )
                continue
            pos = 0
            for (cs, ce, ln, args) in sites:
                k = len(args)
                parts = pool[pos : pos + k + 1]
                pos += k + 1
                seg = '"'
                for idx, part in enumerate(parts):
                    seg += kt_escape(part)
                    if idx < k:
                        seg += "${" + args[idx] + "}"
                seg += '"'
                repl.append((cs, ce, seg))
                file_restored += 1

        if repl:
            bak = BACKUP / (p.relative_to(UI).as_posix().replace("/", "__"))
            bak.parent.mkdir(parents=True, exist_ok=True)
            if not bak.exists():
                shutil.copy2(p, bak)
            new_text = text
            for cs, ce, seg in sorted(repl, key=lambda t: -t[0]):
                new_text = new_text[:cs] + seg + new_text[ce:]
            p.write_text(new_text, encoding="utf-8")
        total_restored += file_restored
        left = len(refs_all) - file_restored
        print(f"{p.name}: S={S} 恢复 {file_restored}/{len(refs_all)}" + (f"  ←{left} 待人工" if left else ""))

    print(f"\n引用总数 {total_refs}，恢复 {total_restored}，人工 {len(manual)}：")
    for x in manual[:60]:
        print("  -", x)


if __name__ == "__main__":
    main()
