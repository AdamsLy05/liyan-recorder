#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把 manual_map.json 里的原文按 ref 站点顺序写回源码。

映射是「每文件一个有序列表」——因为 v1 与栈式两轮抽取的 key 有编号碰撞，
key 不能当身份用；但站点在文件里的顺序是稳定的，列表按序消费即可。
${expr} 模板直接写进 Kotlin 字面量（表达式与 ref 参数一致）。
"""
import json
import re
import pathlib
import shutil

ROOT = pathlib.Path(r"C:\Users\DongYD\Desktop\理砚开发\理砚手机端")
UI = ROOT / "app/src/main/java/com/myai/daily/ui"
MAP = ROOT / "_i18n_restore" / "manual_map.json"
BACKUP = ROOT / "_i18n_restore" / "pre_manual"

REF = re.compile(r"R\.string\.(u_[a-z0-9_]+_\d+)")
TMPL = re.compile(r"\$\{([^}]+)\}")

mapping = json.loads(MAP.read_text(encoding="utf-8"))


def find_call_span(text: str, ref_start: int) -> tuple[int, int]:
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


def main() -> None:
    problems: list[str] = []
    done = 0
    BACKUP.mkdir(parents=True, exist_ok=True)

    for fname, texts in mapping.items():
        p = UI / fname
        if not p.exists():
            # 可能在子目录
            cands = list(UI.glob(f"**/{fname}"))
            if not cands:
                problems.append(f"{fname}: 文件不存在")
                continue
            p = cands[0]
        text = p.read_text(encoding="utf-8")
        sites = []
        for m in REF.finditer(text):
            cs, ce = find_call_span(text, m.start())
            if cs < 0:
                continue
            inner = text[m.start() + len("stringResource") + 1 : ce - 1]
            # 参数个数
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
            if "".join(cur).strip():
                parts.append("".join(cur).strip())
            args = parts[1:] if len(parts) > 1 else []
            sites.append((cs, ce, m.group(1), args))
        if len(sites) != len(texts):
            problems.append(f"{fname}: 站点 {len(sites)} ≠ 文本 {len(texts)}，本文件跳过")
            continue
        # 校验 ${} 数量 = 参数数量
        for (cs, ce, key, args), t in zip(sites, texts):
            n_tmpl = len(TMPL.findall(t))
            if n_tmpl != len(args):
                problems.append(f"{fname}:{key}: 模板 {n_tmpl} ≠ 参数 {len(args)}：{t[:50]}")
        bad = [x for x in problems if x.startswith(fname + ":")]
        if bad:
            continue
        # 替换（从右往左）
        bak = BACKUP / fname
        if not bak.exists():
            shutil.copy2(p, bak)
        new_text = text
        for (cs, ce, key, args), t in sorted(zip(sites, texts), key=lambda z: -z[0][0]):
            # 转义 \ 和 "，${} 保留
            lit = t.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n")
            new_text = new_text[:cs] + '"' + lit + '"' + new_text[ce:]
            done += 1
        p.write_text(new_text, encoding="utf-8")
        print(f"{fname}: 写回 {len(sites)} 处")

    print(f"\n共写回 {done} 处；问题 {len(problems)}：")
    for x in problems:
        print("  -", x)


if __name__ == "__main__":
    main()
