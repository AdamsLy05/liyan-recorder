#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# ============================================================
#  理砚 · i18n 抽取器
#  作者：李炎（AdamsLy）  ·  原创作品，保留署名权
# ============================================================
"""把 ui/ 里的中文字符串字面量搬到 strings.xml。

为什么需要一个脚本而不是手改：
  还剩约 777 处。手改不可能一次做完；而"做一半"的代价是
  界面里一半中文一半英文 —— 比不做更难看。脚本保证两件事：
  ① 每一处替换都是同一个规则（`"..."` → `stringResource(R.string.xxx)`），
     不会因手工疲劳出错；
  ② 没处理完的地方会出现在 `i18n_todo.md` 里，而不是悄悄留在代码里。

它只动「纯字面量」和「能安全提取的插值」；遇到判断不了的
（注释里的、注释掉的代码里的、出现在非 composable 槽位的）
一律跳过并记进报告 —— 宁可漏，不能改坏。
"""

from __future__ import annotations

import re
import sys
import pathlib
from dataclasses import dataclass, field

ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC = ROOT / "app/src/main/java/com/myai/daily"
RES = ROOT / "app/src/main/res"

# 中文判定
CN = re.compile(r"[\u4e00-\u9fff]")
# 插值：${...} 或 $foo（$ 后面不能是数字/符号，排除 ¥0.001 这种）
INTERP = re.compile(r"\$\{([^}]+)\}|\$([a-zA-Z_][a-zA-Z0-9_]*)")


@dataclass
class Hit:
    key: str
    zh: str
    code_line: str
    args: list[str] = field(default_factory=list)


def strip_comments(line: str, in_block: bool) -> tuple[str, bool]:
    """剥掉行内注释，返回（剩余代码, 是否仍在块注释中）。"""
    out = []
    i = 0
    while i < len(line):
        if in_block:
            j = line.find("*/", i)
            if j < 0:
                return "".join(out), True
            in_block = False
            i = j + 2
            continue
        if line.startswith("//", i):
            break
        if line.startswith("/*", i):
            in_block = True
            i += 2
            continue
        out.append(line[i])
        i += 1
    return "".join(out), False


def find_literals(code: str, in_block: bool):
    """在一行**原始**代码里找字符串字面量，跳过注释里的。
    返回 (起, 终, 内容, 新块注释状态)。偏移量是**原行**的。"""
    out = []
    i = 0
    n = len(code)
    while i < n:
        c = code[i]
        if in_block:
            j = code.find("*/", i)
            if j < 0:
                return out, True
            in_block = False
            i = j + 2
            continue
        if code.startswith("//", i):
            break
        if code.startswith("/*", i):
            in_block = True
            i += 2
            continue
        if c == '"':
            j = i + 1
            while j < n:
                if code[j] == "\\":
                    j += 2
                    continue
                if code[j] == '"':
                    break
                j += 1
            if j >= n:
                break
            out.append((i, j + 1, code[i + 1 : j]))
            i = j + 1
            continue
        i += 1
    return out, False


def key_of(path: pathlib.Path, seq: int) -> str:
    slug = path.stem.lower()
    return f"u_{slug}_{seq:03d}"


# 只在"一看就知道是 composable 参数"的位置替换，其它一律跳过。
# 比如 Text("...")、title = "..."、contentDescription = "..."。
# 凡是出现在 remember{}、枚举构造器、顶层 val 里的，一律不动 ——
# stringResource 是 composable 函数，在那些地方调用会直接编译不过。
SAFE_PREFIX = re.compile(
    r"(?:"
    r"Text\s*\(\s*|"
    r"(?:title|subtitle|contentDescription|label|body|text|desc|hint|placeholder|"
    r"confirmText|dismissText|actionText|action|name|caption|primaryText|secondaryText|"
    r"question|prompt|message)\s*=\s*"
    r")$"
)


def extract_file(path: pathlib.Path, seq_start: int):
    """抽取一个文件。返回 (新文本, hits, todos)。"""
    lines = path.read_text(encoding="utf-8").splitlines(keepends=True)
    hits: list[Hit] = []
    todos: list[str] = []
    seq = seq_start
    in_block = False

    for idx, raw in enumerate(lines):
        # 找字面量（直接在原始行上找，跳过注释里的；偏移量是原始偏移）
        lits, in_block = find_literals(raw, in_block)
        if not lits:
            continue
        # 从行尾往行首替换，保持偏移量
        line_new = raw
        for (s, e, lit) in reversed(lits):
            if not CN.search(lit):
                continue
            before = raw[max(0, s - 24) : s]
            if "stringResource" in before or "R.string" in before:
                continue
            # 【安全闸】只在"参数槽位"上替换；其它位置跳过并记录
            if not SAFE_PREFIX.search(before):
                todos.append(f"{path.name}:{idx + 1}  非槽位，跳过: {lit[:50]}")
                continue

            seq += 1
            key = key_of(path, seq)

            args: list[str] = []
            xml_zh = lit
            argn = 0

            def sub_interp(m: re.Match) -> str:
                nonlocal argn
                argn += 1
                expr = (m.group(1) or m.group(2)).strip()
                args.append(expr)
                return f"%{argn}$s"

            xml_zh = INTERP.sub(sub_interp, lit)
            xml_zh = (
                xml_zh.replace("&", "&amp;")
                .replace("<", "&lt;")
                .replace(">", "&gt;")
                .replace("'", "\\'")
            )

            call = f"stringResource(R.string.{key}"
            if args:
                call += ", " + ", ".join(args)
            call += ")"

            line_new = line_new[:s] + call + line_new[e:]
            hits.append(Hit(key=key, zh=xml_zh, code_line=lit, args=args))
        lines[idx] = line_new

        # 报告"这行还有没抽走的中文"（只报代码里的，注释不算）
        remain_code, _ = find_literals(lines[idx], False)
        for (s2, e2, lit2) in remain_code:
            if CN.search(lit2) and "stringResource" not in lines[idx][max(0, s2 - 24) : s2]:
                todos.append(f"{path.name}:{idx + 1}  未处理: {lit2[:50]}")

    new_text = "".join(lines)
    if hits:
        # 补 import
        if "import androidx.compose.ui.res.stringResource" not in new_text:
            # 插在第一个 androidx.compose.ui.Modifier 前面
            if "import androidx.compose.ui.Modifier" in new_text:
                new_text = new_text.replace(
                    "import androidx.compose.ui.Modifier",
                    "import androidx.compose.ui.res.stringResource\nimport androidx.compose.ui.Modifier",
                    1,
                )
            else:
                new_text = "import androidx.compose.ui.res.stringResource\n" + new_text
        if "import com.myai.daily.R" not in new_text:
            # 找 package 行之后第一个 import
            m = re.search(r"(?m)^import ", new_text)
            if m:
                new_text = new_text[: m.start()] + "import com.myai.daily.R\n" + new_text[m.start():]
            else:
                new_text = "import com.myai.daily.R\n" + new_text
    return new_text, hits, todos


def main() -> None:
    files = sys.argv[1:] or [str(p) for p in SRC.glob("ui/**/*.kt")]
    all_hits: list[Hit] = []
    all_todos: list[str] = []
    seq_base = 0
    for fp in files:
        p = pathlib.Path(fp)
        if not p.is_file():
            continue
        new_text, hits, todos = extract_file(p, seq_base)
        seq_base += len(hits)
        if hits:
            p.write_text(new_text, encoding="utf-8")
        all_hits.extend(hits)
        all_todos.extend(todos)

    # 生成 zh strings.xml 追加片段
    zh_lines = []
    en_lines = []
    for h in all_hits:
        zh_lines.append(f'    <string name="{h.key}">{h.zh}</string>')
        en_lines.append(f'    <!-- {h.zh.replace("--", "—")} -->')
        en_lines.append(f'    <string name="{h.key}">TODO</string>')

    out_zh = RES / "values" / "strings_generated.xml"
    out_en = RES / "values-en" / "strings_generated.xml"
    out_zh.write_text(
        '<?xml version="1.0" encoding="utf-8"?>\n<resources>\n' + "\n".join(zh_lines) + "\n</resources>\n",
        encoding="utf-8",
    )
    out_en.write_text(
        '<?xml version="1.0" encoding="utf-8"?>\n<resources>\n' + "\n".join(en_lines) + "\n</resources>\n",
        encoding="utf-8",
    )

    print(f"抽取 {len(all_hits)} 处 → {out_zh.name} / {out_en.name}")
    if all_todos:
        print(f"未处理 {len(all_todos)} 处（见 i18n_todo.md）")
        todo_path = ROOT.parent / "文档" / "i18n_todo.md"
        todo_path.write_text(
            "# i18n 未处理清单（自动报告）\n\n" + "\n".join(f"- {t}" for t in all_todos) + "\n",
            encoding="utf-8",
        )


if __name__ == "__main__":
    main()
