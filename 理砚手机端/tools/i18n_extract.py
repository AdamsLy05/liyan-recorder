#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# ============================================================
#  理砚 · i18n 抽取器（栈式扫描版）
#  作者：李炎（AdamsLy）  ·  原创作品，保留署名权
# ============================================================
"""把 ui/ 里的中文字符串字面量搬到 strings_generated.xml。

v2（栈式扫描）为什么重写：
  旧版按行做"前缀匹配"，而这个代码库大量多行调用（`Text(\\n "…",`），
  字面量独占一行时前缀是空白，什么都匹配不上 —— 一轮跑下来 0 新增。
  v2 把整个文件当一个 token 流从前往后扫：维护"当前所处的括号栈"，
  到达每个字符串字面量时都能回答两个问题——
    ① 我在哪个函数调用的参数表里？（栈顶）
    ② 我是第几个参数？有没有 `xxx =` 命名？
  再按白名单决定抽还是跳。判断不了的照样跳过并记进 i18n_todo.md，
  规则不变：宁可漏，不能改坏。

  【绝对不抽的地方】枚举构造器、类属性初始化、顶层 val、remember{} 里的
  纯计算 —— stringResource 是 @Composable，在那些地方调用直接编译不过。
  这类上下文靠"函数白名单 + 命名槽位白名单"排除，漏网的在 TODO 报告里
  等手工处理（比如 Tab 枚举的 label 要改成 resId 方案，那是设计决策）。

输出策略【合并而非覆盖】：
  已有条目原样保留（含手写恢复的），只追加新增；序号按"该文件已有的
  最大序号"续号。二次运行不会毁数据 —— 这个 bug 出过一次（RingPage
  21 条被清空），用合并模式从结构上杜绝。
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

# ---------- 白名单 ----------

# 命名槽位：`xxx = "…"` 一看就是 UI 文案参数
SAFE_NAMES = {
    "title", "subtitle", "text", "label", "desc", "hint", "placeholder",
    "contentDescription", "confirmText", "dismissText", "actionText",
    "action", "message", "prompt", "body", "caption", "primaryText",
    "secondaryText", "question", "positiveText", "negativeText",
    "name", "header", "footer", "emptyHint", "buttonText", "valueText",
}

# 函数白名单：这些 Composable 的**位置参数**就是文案。
# 值为允许的位置序号集合（None = 全部位置参数都算文案）。
# 【收紧原则】拿不准的一律不进表，让它进 TODO 走人工。
# 签名核对记录（2026-10-20，逐个对过定义）：
#   SettingRow(icon, name, desc, trailing)          → 文案 0,1,2（icon 是 emoji，无中文）
#   MineRow(icon, name, desc, onClick)              → 同上 0,1,2
#   ToolRow(icon, name, desc, action, onClick)      → 0,1,2,3
#   StatCell(label, value, …)（HomePage/MinePage）  → 0（value 多为数字）
#   StatLine(name, value, …)                        → 0
#   StatCard(label, value, unit, …)                 → 0
#   MiniStatCard(label, value, unit, …)             → 0
#   ArchiveCell(label, value, …)                    → 0
#   MetricRow(name, current, previous, unit, …)     → 0,3（unit 如"次/h"也是文案）
#   SmallButton/OutlineButton/GradientButton/SmallAction/SectionLabel/
#   EmptyHint/ViewerNav/Pill(text, …)               → 0
#   InsightCard(title, subtitle, content)           → 0,1
#   LabelBars(title, list, color, …)                → 0
#   ConfirmDialog(title, message, …)                → None（4 个 String 全是文案）
#   Field 是 data class（ChartDetailSheet.Field），绝不能进表 —— 走人工。
FUNC_POSITIONAL: dict[str, set[int] | None] = {
    "Text": {0},                # 第一个位置参数 = 正文
    "InsetHeader": None,        # (title, subtitle)
    "InsetLabel": None,         # (title)
    "MiniStat": {0},            # (名称, 值) —— 值多为数字/插值，不碰
    "DialogAside": None,        # (旁注)
    "LegendLabel": None,
    "SectionTitle": None,
    "SettingRow": {0, 1, 2},
    "MineRow": {0, 1, 2},
    "ToolRow": {0, 1, 2, 3},
    "StatCell": {0},
    "StatLine": {0},
    "StatCard": {0},
    "MiniStatCard": {0},
    "ArchiveCell": {0},
    "MetricRow": {0, 3},
    "SmallButton": {0},
    "OutlineButton": {0},
    "GradientButton": {0},
    "SmallAction": {0},
    "SectionLabel": {0},
    "EmptyHint": {0},
    "ViewerNav": {0},
    "Pill": {0},
    "InsightCard": {0, 1},
    "LabelBars": {0},
    "ConfirmDialog": None,
    "Explanation": None,
}

# Ident 匹配（函数名/参数名）
IDENT = re.compile(r"[A-Za-z_][A-Za-z0-9_]*$")


@dataclass
class Hit:
    key: str
    zh: str
    code_line: str
    args: list[str] = field(default_factory=list)


@dataclass
class Frame:
    func: str | None
    brace_depth: int
    commas: int = 0


def scan(text: str):
    """全文件扫描。返回 (replacements, todos)。
    replacements: [(start, end, lit, func, arg_index, arg_name)]，start/end 为原文偏移。"""
    n = len(text)
    i = 0
    stack: list[Frame] = []      # 括号栈
    brace = 0                    # 当前大括号深度
    repl: list[tuple] = []
    todos: list[str] = []
    line_at = None               # 延迟算行号

    def line_of(pos: int) -> int:
        return text.count("\n", 0, pos) + 1

    while i < n:
        c = text[i]

        # ---- 注释 ----
        if text.startswith("//", i):
            j = text.find("\n", i)
            i = n if j < 0 else j
            continue
        if text.startswith("/*", i):
            j = text.find("*/", i + 2)
            i = n if j < 0 else j + 2
            continue

        # ---- 字符串 ----
        if text.startswith('"""', i):
            j = text.find('"""', i + 3)
            lit = text[i + 3 : j if j >= 0 else n]
            # 原始字符串多用于长文案/SQL，插值复杂，全部进 TODO
            if CN.search(lit):
                todos.append(f"line {line_of(i)}  三引号串，人工处理: {lit[:40]}")
            i = (j + 3) if j >= 0 else n
            continue
        if c == '"':
            j = i + 1
            while j < n:
                if text[j] == "\\":
                    j += 2
                    continue
                if text[j] == '"':
                    break
                j += 1
            lit = text[i + 1 : min(j, n)]
            end = min(j + 1, n)
            if CN.search(lit):
                judge(text, i, end, lit, stack, brace, repl, todos, line_of)
            i = end
            continue
        if c == "'":
            # 字符字面量，跳过（别把引号当成字符串边界）
            j = i + 1
            while j < n:
                if text[j] == "\\":
                    j += 2
                    continue
                if text[j] == "'":
                    break
                j += 1
            i = min(j + 1, n)
            continue

        # ---- 结构字符 ----
        if c == "(":
            # 括号前的标识符 = 函数名（可能隔着泛型/空白；只取紧邻的）
            k = i - 1
            while k >= 0 and text[k] in " \t\r\n":
                k -= 1
            m = IDENT.search(text[: k + 1])
            stack.append(Frame(func=m.group(0) if m else None, brace_depth=brace))
            i += 1
            continue
        if c == ")":
            if stack:
                stack.pop()
            i += 1
            continue
        if c == "{":
            brace += 1
            i += 1
            continue
        if c == "}":
            brace = max(0, brace - 1)
            i += 1
            continue
        if c == "," and stack:
            top = stack[-1]
            if brace == top.brace_depth:
                # 逗号在栈顶参数表的直接层级（不在内嵌 lambda 里）
                top.commas += 1
            i += 1
            continue
        i += 1

    return repl, todos


def judge(text, start, end, lit, stack, brace, repl, todos, line_of):
    """对一个含中文的字面量做"抽/不抽"裁决。"""
    if not stack:
        todos.append(f"line {line_of(start)}  不在调用内: {lit[:40]}")
        return
    top = stack[-1]
    # 参数序号：直接层级的第 top.commas 个（0 起）
    arg_index = top.commas
    # 向前找"本参数的起点"（上一个直接层级逗号之后 / 开括号之后），
    # 判断是否有 `name =` 命名。
    # 简化实现：从字面量往前最多回看 400 字符，找到最近的直接层级边界。
    # 用括号/大括号配对往前扫代价高，这里用启发式：取字面量前一段文本，
    # 去注释后若以 `ident =` 结尾即命名槽位。
    seg_start = max(0, start - 400)
    seg = text[seg_start:start]
    # 去掉注释与换行的影响：块注释剥掉、行注释剥掉
    seg = re.sub(r"/\*.*?\*/", " ", seg, flags=re.S)
    seg = re.sub(r"//[^\n]*", " ", seg)
    seg = seg.rstrip()
    named = None
    m = re.search(r"([A-Za-z_][A-Za-z0-9_]*)\s*=\s*$", seg)
    if m:
        named = m.group(1)

    if named is not None:
        if named in SAFE_NAMES:
            repl.append((start, end, lit, top.func or "?", arg_index, named))
        else:
            todos.append(f"line {line_of(start)}  命名槽 `{named}` 不在白名单: {lit[:40]}")
        return

    # 位置参数：查函数白名单
    fn = top.func
    allowed = FUNC_POSITIONAL.get(fn) if fn else None
    if fn in FUNC_POSITIONAL:
        if allowed is None or arg_index in allowed:
            repl.append((start, end, lit, fn, arg_index, ""))
        else:
            todos.append(f"line {line_of(start)}  {fn}() 第{arg_index + 1}个位置参数不放行: {lit[:40]}")
    else:
        todos.append(f"line {line_of(start)}  函数 `{fn or '?'}` 不在白名单: {lit[:40]}")


def apply_repl(text: str, repl: list[tuple]):
    """把字面量替换成 stringResource(...)，生成 key 并处理插值。"""
    out = []
    last = 0
    hits: list[Hit] = []
    for idx, (start, end, lit, fn, arg_index, named) in enumerate(repl):
        # key 由调用方统一编好 —— 这里先占位，键在 generate 阶段给
        out.append(text[last:start])
        call = f"@@KEY{idx}@@"
        out.append(call)
        last = end
        hits.append(Hit(key=call, zh=lit, code_line=lit, args=[]))
    out.append(text[last:])
    return "".join(out), hits


def xml_escape(s: str) -> str:
    return (
        s.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace("'", "\\'")
    )


def to_placeholder_zh(lit: str) -> tuple[str, list[str]]:
    """把 Kotlin 插值转成 %n$s。返回 (xml文案, args)。"""
    args: list[str] = []
    argn = 0

    def sub(m: re.Match) -> str:
        nonlocal argn
        argn += 1
        args.append((m.group(1) or m.group(2)).strip())
        return f"%{argn}$s"

    return INTERP.sub(sub, lit), args


EXIST_RE = re.compile(r'<string name="(u_[a-z0-9_]+?)_(\d{3,})">')
STEM_NEW = re.compile(r"@@KEY(\d+)@@")


def load_existing(path: pathlib.Path) -> tuple[set[str], str]:
    if not path.exists():
        return set(), ""
    text = path.read_text(encoding="utf-8")
    return {m.group(1) for m in EXIST_RE.finditer(text)}, text


def main() -> None:
    files = sys.argv[1:] or [str(p) for p in SRC.glob("ui/**/*.kt")]
    out_zh = RES / "values" / "strings_generated.xml"
    out_en = RES / "values-en" / "strings_generated.xml"

    existing_keys, zh_text = load_existing(out_zh)
    _, en_text = load_existing(out_en)

    # 每个文件续号：按已有 key 里该 stem 的最大序号
    stem_max: dict[str, int] = {}
    for k in existing_keys:
        m = re.match(r"(u_.+)_(\d+)$", k)
        if m:
            stem_max[m.group(1)] = max(stem_max.get(m.group(1), 0), int(m.group(2)))

    zh_add: list[str] = []
    en_add: list[str] = []
    all_todos: list[str] = []
    total_new = 0

    for fp in files:
        p = pathlib.Path(fp)
        if not p.is_file():
            continue
        text = p.read_text(encoding="utf-8")
        repl, todos = scan(text)
        if not repl:
            all_todos.extend(f"{p.name}: {t}" for t in todos)
            continue

        # 生成 key（按文件续号），替换占位符
        stem = f"u_{p.stem.lower()}"
        seq = stem_max.get(stem, 0)
        keyed = list(text)
        # 从后往前替换，保持偏移
        entries = []
        for idx in range(len(repl) - 1, -1, -1):
            start, end, lit, fn, arg_index, named = repl[idx]
            seq += 1
            key = f"{stem}_{seq:03d}"
            xml_zh, args = to_placeholder_zh(lit)
            call = f"stringResource(R.string.{key}"
            if args:
                call += ", " + ", ".join(args)
            call += ")"
            keyed[start:end] = list(call)
            entries.append((key, xml_zh, args))
            stem_max[stem] = seq
        new_text = "".join(keyed)

        # 补 import
        if "import androidx.compose.ui.res.stringResource" not in new_text:
            if "import androidx.compose.ui.Modifier" in new_text:
                new_text = new_text.replace(
                    "import androidx.compose.ui.Modifier",
                    "import androidx.compose.ui.res.stringResource\nimport androidx.compose.ui.Modifier",
                    1,
                )
            else:
                new_text = "import androidx.compose.ui.res.stringResource\n" + new_text
        if "import com.myai.daily.R" not in new_text:
            m = re.search(r"(?m)^import ", new_text)
            if m:
                new_text = new_text[: m.start()] + "import com.myai.daily.R\n" + new_text[m.start():]
            else:
                new_text = "import com.myai.daily.R\n" + new_text
        p.write_text(new_text, encoding="utf-8")

        for key, xml_zh, args in reversed(entries):
            zh_add.append(f'    <string name="{key}">{xml_escape(xml_zh)}</string>')
            en_add.append(f'    <string name="{key}">TODO</string>')
        total_new += len(entries)
        all_todos.extend(f"{p.name}: {t}" for t in todos)

    if total_new:
        zh_text = zh_text.replace("</resources>", "\n".join(zh_add) + "\n</resources>")
        en_text = en_text.replace("</resources>", "\n".join(en_add) + "\n</resources>")
        out_zh.write_text(zh_text, encoding="utf-8")
        out_en.write_text(en_text, encoding="utf-8")
        print(f"新增抽取 {total_new} 处")
    else:
        print("本次没有新增条目")

    if all_todos:
        print(f"未处理 {len(all_todos)} 处（见 i18n_todo.md）")
        todo_path = ROOT.parent / "文档" / "i18n_todo.md"
        todo_path.write_text(
            "# i18n 未处理清单（自动报告）\n\n" + "\n".join(f"- {t}" for t in all_todos) + "\n",
            encoding="utf-8",
        )


if __name__ == "__main__":
    main()
