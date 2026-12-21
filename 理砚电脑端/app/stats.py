# ============================================================
#  理砚数据工坊 · Liyan Desktop Studio
#  作者：李炎（AdamsLy）  ·  原创作品，保留署名权
#  未经许可禁止以任何形式复制、转载或用于声称原创
# ============================================================
"""本地统计（纯计算，无 AI、无网络）。

设计原则与 App 内的 StatsMath 保持一致：
- "算不出来"与"等于 0"是两件事。缺字段一律用 None 传播，不用 0 代替。
- 近 7 天 / 前 7 天必须按**日历天**切分，而不是 takeLast(7)——
  否则漏记几天就会把窗口悄悄拉长，界面上却完全看不出来。
"""

from __future__ import annotations

import datetime as _dt
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

from app.parser_md import DailyRecord, FIELD_LABELS

# "越大越好"的语义映射，供界面着色与报告判断。
HIGHER_IS_BETTER = {
    "mood": True,
    "energy": True,
    "sleep": True,
    "phone": False,     # 手机时长涨 = 坏
    "expense": False,   # 支出涨 = 坏
}


@dataclass
class WindowStat:
    """一段日历窗口（近 7 天 / 前 7 天）的汇总。"""

    days: int = 0                        # 窗口内有记录的天数
    mood: Optional[float] = None
    energy: Optional[float] = None
    sleep: Optional[float] = None
    phone: Optional[float] = None
    expense: Optional[float] = None      # 窗口内支出合计

    def value_of(self, key: str) -> Optional[float]:
        return getattr(self, key, None)


@dataclass
class Stats:
    """一次统计的完整结果。"""

    records: List[DailyRecord] = field(default_factory=list)

    total_days: int = 0
    current_streak: int = 0
    first_date: str = ""
    last_date: str = ""

    avg_mood: Optional[float] = None
    avg_energy: Optional[float] = None
    avg_sleep: Optional[float] = None
    total_expense: Optional[float] = None
    daily_avg_expense: Optional[float] = None

    recent: WindowStat = field(default_factory=WindowStat)
    previous: WindowStat = field(default_factory=WindowStat)

    mood_words_top5: List[Tuple[str, int]] = field(default_factory=list)
    expense_top3: List[Tuple[str, float]] = field(default_factory=list)
    completeness: List[Tuple[str, str, int, int]] = field(default_factory=list)

    @property
    def has_data(self) -> bool:
        return self.total_days > 0

    def complete_ratio(self) -> float:
        """整体字段完整度（0~1）。"""
        if not self.completeness:
            return 0.0
        present = sum(c[2] for c in self.completeness)
        total = sum(c[3] for c in self.completeness)
        return (present / total) if total else 0.0


def _mean(values: List[float]) -> Optional[float]:
    vals = [v for v in values if v is not None]
    if not vals:
        return None
    return sum(vals) / len(vals)


def _parse_date(s: str) -> Optional[_dt.date]:
    try:
        return _dt.date.fromisoformat(s)
    except ValueError:
        return None


def compute_stats(records: List[DailyRecord]) -> Stats:
    """根据记录列表计算全部统计指标。"""
    stats = Stats(records=list(records))
    if not records:
        return stats

    dates = sorted({r.date for r in records})
    stats.first_date = dates[0]
    stats.last_date = dates[-1]
    stats.total_days = len(records)
    stats.current_streak = _current_streak(dates)

    stats.avg_mood = _mean([r.mood for r in records if r.mood is not None])
    stats.avg_energy = _mean([r.energy for r in records if r.energy is not None])
    stats.avg_sleep = _mean([r.sleep_hours for r in records if r.sleep_hours is not None])

    expenses = [r.expense for r in records if r.expense is not None]
    if expenses:
        stats.total_expense = sum(expenses)
        stats.daily_avg_expense = stats.total_expense / len(expenses)

    # 近 7 天 / 前 7 天：以最大记录日期为锚点。
    anchor = _parse_date(stats.last_date)
    if anchor is not None:
        stats.recent = _window(records, anchor - _dt.timedelta(days=6), anchor)
        stats.previous = _window(records, anchor - _dt.timedelta(days=13), anchor - _dt.timedelta(days=7))

    # 心情词 TOP5
    word_count: Dict[str, int] = {}
    for r in records:
        if r.mood_word:
            word_count[r.mood_word] = word_count.get(r.mood_word, 0) + 1
    stats.mood_words_top5 = sorted(word_count.items(), key=lambda kv: (-kv[1], kv[0]))[:5]

    # 消费 TOP3 天
    spent = [(r.date, r.expense) for r in records if r.expense and r.expense > 0]
    stats.expense_top3 = sorted(spent, key=lambda kv: -kv[1])[:3]

    # 字段完整度
    total = len(records)
    stats.completeness = [
        (key, FIELD_LABELS.get(key, key), sum(1 for r in records if r.present(key)), total)
        for key in _completeness_keys()
    ]
    return stats


def _completeness_keys() -> List[str]:
    from app.parser_md import TRACKED_FIELDS
    return TRACKED_FIELDS


def _current_streak(sorted_dates: List[str]) -> int:
    """从最近一条记录往前数连续天数。

    为什么以"最近记录日"而非"今天"为终点：本工具分析的是离线抓下来的数据，
    用户可能几天没同步。若以今天为锚点，只要今天没记就恒为 0，失去意义。
    """
    if not sorted_dates:
        return 0
    parsed = [_parse_date(d) for d in sorted_dates]
    parsed = [d for d in parsed if d is not None]
    if not parsed:
        return 0
    parsed.sort()
    streak = 1
    for i in range(len(parsed) - 1, 0, -1):
        if (parsed[i] - parsed[i - 1]).days == 1:
            streak += 1
        else:
            break
    return streak


def _window(records: List[DailyRecord], start: _dt.date, end: _dt.date) -> WindowStat:
    """统计 [start, end] 闭区间内的指标。"""
    win = WindowStat()
    picked: List[DailyRecord] = []
    for r in records:
        d = _parse_date(r.date)
        if d is not None and start <= d <= end:
            picked.append(r)
    win.days = len(picked)
    if not picked:
        return win
    win.mood = _mean([r.mood for r in picked if r.mood is not None])
    win.energy = _mean([r.energy for r in picked if r.energy is not None])
    win.sleep = _mean([r.sleep_hours for r in picked if r.sleep_hours is not None])
    win.phone = _mean([r.phone_hours for r in picked if r.phone_hours is not None])
    expenses = [r.expense for r in picked if r.expense is not None]
    win.expense = sum(expenses) if expenses else None
    return win


def recent_records(records: List[DailyRecord], n: int = 14) -> List[DailyRecord]:
    """取最近 n 条（按日期升序），用于喂给模型的控制 token 素材。"""
    return sorted(records, key=lambda r: r.date)[-n:]


# ----------------------------------------------------------------------
# 展示辅助
# ----------------------------------------------------------------------
def fmt_num(value: Optional[float], digits: int = 1, suffix: str = "") -> str:
    """数字格式化：缺失显示 '—'，整数不带小数点。"""
    if value is None:
        return "—"
    rounded = round(value, digits)
    if abs(rounded - round(rounded)) < 1e-9:
        text = str(int(round(rounded)))
    else:
        text = f"{rounded:.{digits}f}"
    return text + suffix


def daily_brief(record: DailyRecord) -> str:
    """单日简要字段（供报告素材，控制 token）。"""
    parts = [record.date]
    parts.append(f"心情{fmt_num(record.mood, 0)}")
    parts.append(f"精力{fmt_num(record.energy, 0)}")
    parts.append(f"睡眠{fmt_num(record.sleep_hours, 1)}h")
    parts.append(f"手机{fmt_num(record.phone_hours, 1)}h")
    parts.append(f"支出{fmt_num(record.expense, 1)}元")
    if record.mood_word:
        parts.append(f"心情词「{record.mood_word}」")
    return " ".join(parts)
