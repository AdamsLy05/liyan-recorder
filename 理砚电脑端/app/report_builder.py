# ============================================================
#  理砚数据工坊 · Liyan Desktop Studio
#  作者：李炎（AdamsLy）  ·  原创作品，保留署名权
#  未经许可禁止以任何形式复制、转载或用于声称原创
# ============================================================
"""报告构建：素材组装 + 提示词 + 防雷同机制 + 结构校验。

【防雷同的设计】章节与字段是**硬约束**（七章固定，永不变），
变化只发生在"怎么讲"：
  - 风格池随机选 1 种（观察者 / 教练 / 书信 / 播报）
  - 侧重维度随机挑 1~2 个（睡眠 / 消费 / 精力 / 手机）
  - 开头、结尾各从模板句池里挑一段
  - temperature 固定 0.9
这样每次生成的骨架一致、血肉不同，避免了"读起来像同一篇"。
"""

from __future__ import annotations

import random
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

from app.parser_md import DailyRecord
from app.stats import Stats, daily_brief, fmt_num, recent_records

# 固定章节（顺序即报告顺序，校验时按此匹配）。
SECTIONS: List[str] = [
    "一、数据概览",
    "二、睡眠画像",
    "三、心情与情绪",
    "四、消费画像",
    "五、行为线索",
    "六、本期亮点",
    "七、一条可执行建议",
]

# 风格池：每种给一个名字 + 给模型的写作指令。
STYLE_POOL: List[Dict[str, str]] = [
    {
        "key": "observer",
        "name": "观察者笔记·冷静克制",
        "instruction": "以旁观者的口吻叙述，冷静克制，多用陈述句；不下判断、不喊口号，",
    },
    {
        "key": "coach",
        "name": "教练式·直接给动作",
        "instruction": "像一位务实的私人教练：先点问题，再给动作；句子短，语气直接但不刻薄，",
    },
    {
        "key": "letter",
        "name": "书信体·温和叙述",
        "instruction": "以写给本人的书信口吻，用第二人称「你」，温和、有温度，允许一点文学性，",
    },
    {
        "key": "broadcast",
        "name": "数据播报·表格优先",
        "instruction": "像数据播报：先用数字和表格说话，再补一句简短解读；克制情绪词，",
    },
]

# 侧重维度池：随机挑 1~2 个，让详略不同。
FOCUS_POOL: List[str] = ["睡眠", "消费", "精力", "手机"]

# 开头句池（3~5 句的随机开篇模板）。
OPENER_POOL: List[str] = [
    "先不急着下结论，把这几天摊开来看。数据不会替你生活，但会诚实地说出一些你可能忽略了的事。下面这份解读，想做的就是这件事。",
    "这是一段关于你的近况的观察。它不夸你，也不吓你，只把数字翻译成人话。看完或许你会想立刻做一件很小的事。",
    "每一个数字背后都是一个具体的日子。把日子连起来看，会浮出一些平时意识不到的规律。我们从一个整体印象开始。",
    "这几天你留下了一些记录。它们单看平平无奇，放一起却能看出一点趋势。接着往下读，重点不在结论，而在你有没有被说中。",
]

# 结尾句池。
CLOSER_POOL: List[str] = [
    "以上只是从数据里能看到的部分，它解释不了你的疲惫，也测不出你今天的心情为什么好。把它当一面镜子，而不是判决书。",
    "数据能指路，走路的还是你自己。别急着一次改很多，先挑上面那一条试试看。",
    "如果你觉得哪里被说中了，就把那条建议留下；如果觉得不对，也请相信你自己——相比数据，你更懂你的日子。",
    "就到这里。下一次记录，会带来新的证据。愿你把这套观察，慢慢变成对自己的了解。",
]


@dataclass
class ReportPlan:
    """一次生成所用的"随机配方"，供头部展示与历史记录。"""

    style_key: str
    style_name: str
    focuses: List[str]
    opener: str
    closer: str

    def header_line(self) -> str:
        parts = [f"风格：{self.style_name}"]
        if self.focuses:
            parts.append("侧重：" + "/".join(self.focuses))
        return " · ".join(parts)


def random_plan(rng: Optional[random.Random] = None) -> ReportPlan:
    """随机生成一次报告配方。"""
    r = rng or random
    style = r.choice(STYLE_POOL)
    focus_n = r.choice([1, 1, 2])  # 略偏向 1 个，避免每次都太散
    focuses = r.sample(FOCUS_POOL, k=focus_n)
    return ReportPlan(
        style_key=style["key"],
        style_name=style["name"],
        focuses=focuses,
        opener=r.choice(OPENER_POOL),
        closer=r.choice(CLOSER_POOL),
    )


# ----------------------------------------------------------------------
# 素材组装
# ----------------------------------------------------------------------
def build_material(stats: Stats, records: List[DailyRecord], recent_n: int = 14) -> str:
    """把本地统计摘要 + 最近逐日简要拼成喂给模型的文本。"""
    lines: List[str] = []
    lines.append("【统计摘要】")
    lines.append(f"- 记录天数：{stats.total_days}")
    lines.append(f"- 数据区间：{stats.first_date or '—'} ~ {stats.last_date or '—'}")
    lines.append(f"- 当前连续天数：{stats.current_streak}")
    lines.append(f"- 平均心情：{fmt_num(stats.avg_mood)} / 10")
    lines.append(f"- 平均精力：{fmt_num(stats.avg_energy)} / 10")
    lines.append(f"- 平均睡眠：{fmt_num(stats.avg_sleep)} 小时")
    lines.append(f"- 总支出：{fmt_num(stats.total_expense)} 元")
    lines.append(f"- 日均支出：{fmt_num(stats.daily_avg_expense)} 元")

    r, p = stats.recent, stats.previous
    lines.append("")
    lines.append("【近7天 vs 前7天】")
    for key, label in [("sleep", "睡眠"), ("mood", "心情"), ("energy", "精力"),
                       ("phone", "手机"), ("expense", "支出")]:
        rv = fmt_num(r.value_of(key))
        pv = fmt_num(p.value_of(key))
        lines.append(f"- {label}：近7天 {rv} ｜ 前7天 {pv}")
    lines.append(f"- 近7天记录 {r.days} 天 / 前7天记录 {p.days} 天")

    if stats.mood_words_top5:
        words = "、".join(f"{w}×{c}" for w, c in stats.mood_words_top5)
        lines.append("")
        lines.append(f"【心情词 TOP】{words}")

    if stats.expense_top3:
        top = "、".join(f"{d}({fmt_num(v)}元)" for d, v in stats.expense_top3)
        lines.append(f"【消费 TOP3 天】{top}")

    # 字段完整度
    if stats.completeness:
        parts = [f"{label}{present}/{total}" for _k, label, present, total in stats.completeness]
        lines.append("")
        lines.append("【字段完整度】" + "；".join(parts))

    # 最近逐日简要
    recent = recent_records(records, recent_n)
    lines.append("")
    lines.append(f"【最近{len(recent)}天逐日简要】")
    for rec in recent:
        lines.append("- " + daily_brief(rec))

    return "\n".join(lines)


def build_messages(stats: Stats, records: List[DailyRecord], plan: ReportPlan) -> List[Dict[str, str]]:
    """构造发送给 DeepSeek 的 messages。"""
    material = build_material(stats, records)
    system = (
        "你是 理砚的私人数据观察员，擅长把个人日记数据翻译成克制、"
        "具体、不空泛的中文解读。你只依据用户提供的数据说话，不臆造事实；"
        "数据不足时如实说明。"
    )
    focus_text = "、".join(plan.focuses) if plan.focuses else "无特别侧重"
    user = f"""请根据下面的个人数据，生成一份中文分析报告。

【写作风格】{plan.style_name}。要求：{style_instruction(plan.style_key)}

【本期侧重】{focus_text}。这两块可以展开得更细，其余章节相应精简，但**七章都必须出现**。

【开篇语气参考】{plan.opener}
（上面这段会由程序自动放在报告开头，**你不要重复它**，只需让自己的行文语气与之一致）

【收尾语气参考】{plan.closer}
（同理，这段由程序自动放在报告末尾，**你不要重复它**）

【输出格式，硬性要求】
必须严格输出以下七个二级章节，标题文字与顺序都不要改；**不要输出任何开篇语、结束语或寒暄**：
## 一、数据概览
（用表格列出：记录天数 / 连续天数 / 平均心情 / 平均精力 / 平均睡眠 / 总支出）
## 二、睡眠画像
（入睡分布、时长趋势，末尾用一句话结论收尾）
## 三、心情与情绪
（均值、波动、心情词分布，末尾一句话结论）
## 四、消费画像
（总额、日均、TOP3 消费日，末尾一句话结论）
## 五、行为线索
（手机 / 运动 / 拖延 / 精力 各 1~2 条）
## 六、本期亮点
（3 条，必须引用具体日期与数字）
## 七、一条可执行建议
（只给一条，具体、明确、当天就能执行）

规则：只输出 markdown 正文，数字要准确，引用数据请与下面的素材一致。

【数据素材】
{material}
"""
    return [
        {"role": "system", "content": system},
        {"role": "user", "content": user},
    ]


def style_instruction(style_key: str) -> str:
    """取某风格的写作指令文本。"""
    for s in STYLE_POOL:
        if s["key"] == style_key:
            return s["instruction"]
    return STYLE_POOL[0]["instruction"]


def decorate_report(plan: ReportPlan, body: str) -> str:
    """在模型输出前后加上风格头与开篇/结尾（本地拼装，保证一致性）。"""
    header = f"> **{plan.header_line()}**\n\n"
    return header + plan.opener + "\n\n" + body.strip() + "\n\n" + plan.closer + "\n"


# ----------------------------------------------------------------------
# 结构校验
# ----------------------------------------------------------------------
def validate_report(markdown_text: str) -> Tuple[bool, List[str]]:
    """校验报告是否七章齐全。返回 (是否通过, 缺失章节列表)。"""
    missing = [s for s in SECTIONS if s not in markdown_text]
    return (len(missing) == 0), missing
