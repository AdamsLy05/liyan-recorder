# ============================================================
#  理砚数据工坊 · Liyan Desktop Studio
#  作者：李炎（AdamsLy）  ·  原创作品，保留署名权
#  未经许可禁止以任何形式复制、转载或用于声称原创
# ============================================================
"""极简 Markdown → HTML 渲染。

为什么不用第三方库：项目约定「不引入其它第三方依赖」，而报告用到的语法
很有限（标题/列表/表格/加粗/引用/分隔线）。自己写一个小转换器足够，
也能保证"章节标题一定渲染成标题"这种我们自己关心的点。
"""

from __future__ import annotations

import html
import re


def _inline(text: str) -> str:
    """行内元素：先转义，再处理 **加粗** / *斜体* / `代码`。"""
    text = html.escape(text, quote=False)
    text = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", text)
    text = re.sub(r"(?<!\*)\*(?!\*)(.+?)(?<!\*)\*(?!\*)", r"<i>\1</i>", text)
    text = re.sub(r"`(.+?)`", r"<code>\1</code>", text)
    return text


def to_html(markdown_text: str) -> str:
    """把一段 markdown 转成 HTML 片段（供 QTextBrowser 显示）。"""
    lines = (markdown_text or "").replace("\r\n", "\n").split("\n")
    out: list[str] = []
    i = 0
    in_ul = False
    in_ol = False
    in_table = False

    def close_lists() -> None:
        nonlocal in_ul, in_ol
        if in_ul:
            out.append("</ul>")
            in_ul = False
        if in_ol:
            out.append("</ol>")
            in_ol = False

    while i < len(lines):
        line = lines[i].rstrip()
        stripped = line.strip()

        # 表格：连续的 |...| 行（宽松判定：以 | 开头即可，末列可省略尾竖线）
        if stripped.startswith("|"):
            close_lists()
            # 收集整张表
            block = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                block.append(lines[i].strip().strip("|"))
                i += 1
            out.append(_render_table(block))
            continue

        if not stripped:
            close_lists()
            if in_table:
                in_table = False
            i += 1
            continue

        # 标题
        m = re.match(r"^(#{1,6})\s+(.*)$", stripped)
        if m:
            close_lists()
            level = len(m.group(1))
            out.append(f"<h{level}>{_inline(m.group(2))}</h{level}>")
            i += 1
            continue

        # 分隔线
        if re.match(r"^-{3,}$", stripped) or re.match(r"^\*{3,}$", stripped):
            close_lists()
            out.append("<hr/>")
            i += 1
            continue

        # 引用
        if stripped.startswith(">"):
            close_lists()
            out.append(f"<blockquote>{_inline(stripped[1:].strip())}</blockquote>")
            i += 1
            continue

        # 有序列表
        m = re.match(r"^\d+[.)]\s+(.*)$", stripped)
        if m:
            if not in_ol:
                close_lists()
                out.append("<ol>")
                in_ol = True
            out.append(f"<li>{_inline(m.group(1))}</li>")
            i += 1
            continue

        # 无序列表
        m = re.match(r"^[-*+]\s+(.*)$", stripped)
        if m:
            if not in_ul:
                close_lists()
                out.append("<ul>")
                in_ul = True
            out.append(f"<li>{_inline(m.group(1))}</li>")
            i += 1
            continue

        # 普通段落
        close_lists()
        out.append(f"<p>{_inline(stripped)}</p>")
        i += 1

    close_lists()
    return "\n".join(out)


def _render_table(block: list[str]) -> str:
    """把 | a | b | 形式的表格块渲染成 <table>（入参为已剥掉首尾竖线的行）。"""
    rows = []
    for raw in block:
        cells = [c.strip() for c in raw.split("|")]
        rows.append(cells)
    if not rows:
        return ""
    # 第二行是 |---|---| 分隔行，跳过
    header = rows[0]
    body = rows[1:]
    if body and all(re.match(r"^:?-{2,}:?$", c or "-") for c in body[0]):
        body = body[1:]

    out = ["<table cellspacing='0' cellpadding='6' border='0' width='100%'>"]
    out.append("<tr>" + "".join(f"<th align='left'>{_inline(c)}</th>" for c in header) + "</tr>")
    for r in body:
        out.append("<tr>" + "".join(f"<td>{_inline(c)}</td>" for c in r) + "</tr>")
    out.append("</table>")
    return "".join(out)


def wrap_document(body_html: str, text_color: str, dim_color: str, brand: str) -> str:
    """包一层基础样式，让 QTextBrowser 里的观感与整体一致。"""
    return f"""
<html><body style="color:{text_color}; font-family:'Microsoft YaHei UI'; font-size:13px;">
<style>
h1 {{ font-size:22px; }}
h2 {{ font-size:17px; color:{brand}; margin-top:14px; }}
h3 {{ font-size:14px; }}
blockquote {{ color:{dim_color}; border-left:3px solid {brand}; margin:8px 0; padding:2px 10px; }}
code {{ background: rgba(127,127,127,0.18); padding:1px 4px; }}
table {{ border-collapse: collapse; }}
th {{ border-bottom:1px solid {dim_color}; }}
td {{ border-bottom:1px solid rgba(127,127,127,0.25); }}
hr {{ border:none; border-top:1px solid {dim_color}; }}
</style>
{body_html}
</body></html>
"""
