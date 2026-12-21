# ============================================================
#  理砚数据工坊 · Liyan Desktop Studio
#  作者：李炎（AdamsLy）  ·  原创作品，保留署名权
#  未经许可禁止以任何形式复制、转载或用于声称原创
# ============================================================
"""页面 3 · 本地统计（纯本地计算，不联网）。"""

from __future__ import annotations

from typing import Callable, Optional

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QGridLayout, QHBoxLayout, QLabel, QVBoxLayout, QWidget

from app.parser_md import find_daily_dir, load_records_from_dir
from app.state import AppState
from app.stats import HIGHER_IS_BETTER, Stats, fmt_num
from app.ui.pages.base import BasePage
from app.ui.theme import Palette
from app.ui.widgets import AnimatedNumber, Card, GhostButton, SmoothProgressBar, default_formatter, make_label


class StatCard(Card):
    """一张统计卡：大数字 + 单位 + 标签。"""

    def __init__(self, label: str, unit: str = "",
                 formatter: Optional[Callable[[float], str]] = None) -> None:
        super().__init__(padding=14)
        self.num = AnimatedNumber(formatter or default_formatter)
        row = QHBoxLayout()
        row.setSpacing(4)
        row.addWidget(self.num)
        if unit:
            unit_label = make_label(unit, "statUnit")
            row.addWidget(unit_label, 0, Qt.AlignmentFlag.AlignBottom)
        row.addStretch(1)
        self.body().addLayout(row)
        self.body().addWidget(make_label(label, "statLabel"))


class StatsPage(BasePage):
    """本地统计页。"""

    def __init__(self, state: AppState, palette: Palette) -> None:
        super().__init__(
            state, palette,
            title="本地统计",
            desc="解析抓取到的每日记录（记录文档/daily/*.md），全程本地计算，不联网。",
            scrollable=True,
        )
        self._last_source = ""

        # 工具条
        bar = Card(padding=14)
        row = QHBoxLayout()
        self.btn_reload = GhostButton("重新统计")
        self.btn_reload.clicked.connect(self.recompute)
        row.addWidget(self.btn_reload)
        self.lbl_source = make_label("尚未抓取数据。", "hint")
        self.lbl_source.setWordWrap(True)
        row.addWidget(self.lbl_source, 1)
        bar.body().addLayout(row)
        self.content().addWidget(bar)

        # 指标卡
        grid_card = Card(padding=16)
        grid = QGridLayout()
        grid.setSpacing(12)
        self.card_days = StatCard("总记录天数", "天")
        self.card_streak = StatCard("当前连续天数", "天")
        self.card_mood = StatCard("平均心情", "/10")
        self.card_energy = StatCard("平均精力", "/10")
        self.card_sleep = StatCard("平均睡眠", "小时")
        self.card_total = StatCard("总支出", "元")
        self.card_daily = StatCard("日均支出", "元")
        self.card_complete = StatCard("字段完整度", "%",
                                      formatter=lambda v: f"{v*100:.0f}")
        cards = [self.card_days, self.card_streak, self.card_mood, self.card_energy,
                 self.card_sleep, self.card_total, self.card_daily, self.card_complete]
        for i, c in enumerate(cards):
            grid.addWidget(c, i // 4, i % 4)
        grid_card.body().addLayout(grid)
        self.content().addWidget(grid_card)

        # 近7天 vs 前7天
        cmp_card = Card(padding=16)
        cmp_card.body().addWidget(make_label("近 7 天 vs 前 7 天", "sectionTitle"))
        self.cmp_rows: dict[str, QLabel] = {}
        cmp_grid = QGridLayout()
        cmp_grid.setHorizontalSpacing(24)
        cmp_grid.setVerticalSpacing(6)
        headers = ["指标", "近 7 天", "前 7 天", "变化"]
        for col, text in enumerate(headers):
            cmp_grid.addWidget(make_label(text, "hint"), 0, col)
        self._cmp_metrics = [("sleep", "睡眠"), ("mood", "心情"), ("energy", "精力"),
                             ("phone", "手机"), ("expense", "支出")]
        self._cmp_cells: dict[str, tuple[QLabel, QLabel, QLabel]] = {}
        for r, (key, label) in enumerate(self._cmp_metrics, start=1):
            cmp_grid.addWidget(make_label(label), r, 0)
            cur = make_label("—")
            prev = make_label("—")
            delta = make_label("—")
            cmp_grid.addWidget(cur, r, 1)
            cmp_grid.addWidget(prev, r, 2)
            cmp_grid.addWidget(delta, r, 3)
            self._cmp_cells[key] = (cur, prev, delta)
        cmp_grid.setColumnStretch(4, 1)
        cmp_card.body().addLayout(cmp_grid)
        self.content().addWidget(cmp_card)

        # 心情词 + 消费 TOP
        two = QHBoxLayout()
        word_card = Card(padding=16)
        word_card.body().addWidget(make_label("心情词 TOP5", "sectionTitle"))
        self.words_box = QVBoxLayout()
        word_card.body().addLayout(self.words_box)
        word_card.body().addStretch(1)
        two.addWidget(word_card, 1)

        exp_card = Card(padding=16)
        exp_card.body().addWidget(make_label("消费 TOP3 天", "sectionTitle"))
        self.exp_box = QVBoxLayout()
        exp_card.body().addLayout(self.exp_box)
        exp_card.body().addStretch(1)
        two.addWidget(exp_card, 1)
        self.content().addLayout(two)

        # 字段完整度明细
        self.full_card = Card(padding=16)
        self.full_card.body().addWidget(make_label("字段完整度明细", "sectionTitle"))
        self.full_box = QVBoxLayout()
        self.full_card.body().addLayout(self.full_box)
        self.content().addWidget(self.full_card)
        self.content().addStretch(1)

        self._clear_top_lists()

        state.grab_completed.connect(self._on_grab_completed)

    # ------------------------------------------------------------------
    def on_show(self) -> None:
        if self.state.stats is None and self.state.session_dir is not None:
            self.recompute()

    def _on_grab_completed(self, session: object) -> None:
        self.recompute(session=session)  # type: ignore[arg-type]

    def recompute(self, session: object = None) -> None:
        """从会话目录重新解析并刷新统计。"""
        from pathlib import Path

        target: Optional[Path] = None
        if session is not None:
            target = Path(session)
        elif self.state.session_dir is not None:
            target = self.state.session_dir

        if target is None:
            self.lbl_source.setText("尚未抓取数据。请先到「抓取中心」抓取后再看统计。")
            return

        daily = find_daily_dir(target)
        if daily is None:
            self.lbl_source.setText(
                f"未在 {target} 中找到每日记录（记录文档/daily/*.md）。"
                "请确认抓取时包含了「记录文档」。"
            )
            return

        records = load_records_from_dir(daily)
        self.state.records = records
        from app.stats import compute_stats

        stats = compute_stats(records)
        self.state.stats = stats
        self._last_source = str(daily)
        self.state.records_changed.emit()

        if not records:
            self.lbl_source.setText(f"目录 {daily} 里没有可解析的记录（.md）。")
            self._reset_numbers()
            self._clear_top_lists()
            return

        self.lbl_source.setText(
            f"数据来源：{daily}  ·  解析到 {len(records)} 条记录"
            f"（{stats.first_date} ~ {stats.last_date}）"
        )
        self._update_numbers(stats)

    # ------------------------------------------------------------------
    def _reset_numbers(self) -> None:
        for card in (self.card_days, self.card_streak, self.card_mood, self.card_energy,
                     self.card_sleep, self.card_total, self.card_daily, self.card_complete):
            card.num.set_static("—")

    def _update_numbers(self, stats: Stats) -> None:
        self.card_days.num.animate_to(stats.total_days)
        self.card_streak.num.animate_to(stats.current_streak)
        self.card_mood.num.animate_to(stats.avg_mood)
        self.card_energy.num.animate_to(stats.avg_energy)
        self.card_sleep.num.animate_to(stats.avg_sleep)
        self.card_total.num.animate_to(stats.total_expense)
        self.card_daily.num.animate_to(stats.daily_avg_expense)
        if stats.completeness:
            self.card_complete.num.animate_to(stats.complete_ratio())
        else:
            self.card_complete.num.set_static("—")
        self._update_comparison(stats)
        self._update_top_lists(stats)
        self._update_completeness(stats)

    def _update_comparison(self, stats: Stats) -> None:
        for key, _label in self._cmp_metrics:
            cur_lbl, prev_lbl, delta_lbl = self._cmp_cells[key]
            cur = stats.recent.value_of(key)
            prev = stats.previous.value_of(key)
            cur_lbl.setText(self._fmt_metric(key, cur))
            prev_lbl.setText(self._fmt_metric(key, prev))
            self._set_delta(delta_lbl, key, cur, prev)

    def _fmt_metric(self, key: str, value: Optional[float]) -> str:
        if value is None:
            return "—"
        if key == "expense":
            return fmt_num(value, 1) + " 元"
        if key == "sleep":
            return fmt_num(value, 1) + "h"
        if key == "phone":
            return fmt_num(value, 1) + "h"
        return fmt_num(value, 1)

    def _set_delta(self, label: QLabel, key: str, cur: Optional[float],
                   prev: Optional[float]) -> None:
        if cur is None or prev is None:
            label.setText("—")
            label.setStyleSheet(f"color: {self.palette.text_dim};")
            return
        diff = cur - prev
        if abs(diff) < 0.05:
            label.setText(f"→ {fmt_num(0)}")
            label.setStyleSheet(f"color: {self.palette.text_dim};")
            return
        arrow = "↑" if diff > 0 else "↓"
        higher_better = HIGHER_IS_BETTER.get(key, True)
        is_good = (diff > 0) == higher_better
        color = self.palette.good if is_good else self.palette.bad
        sign = "+" if diff > 0 else "−"
        label.setText(f"{arrow} {sign}{fmt_num(abs(diff), 1)}")
        label.setStyleSheet(f"color: {color}; font-weight: 700;")

    # ------------------------------------------------------------------
    @staticmethod
    def _clear_box(box: QVBoxLayout) -> None:
        while box.count():
            item = box.takeAt(0)
            w = item.widget()
            if w is not None:
                w.deleteLater()

    def _clear_top_lists(self) -> None:
        self._clear_box(self.words_box)
        self._clear_box(self.exp_box)
        self._clear_box(self.full_box)

    def _update_top_lists(self, stats: Stats) -> None:
        self._clear_box(self.words_box)
        self._clear_box(self.exp_box)
        if stats.mood_words_top5:
            for word, count in stats.mood_words_top5:
                self.words_box.addWidget(make_label(f"{word}   ×{count}"))
        else:
            self.words_box.addWidget(make_label("（没有填写心情词）", "hint"))

        if stats.expense_top3:
            for date, amount in stats.expense_top3:
                self.exp_box.addWidget(make_label(f"{date}   {fmt_num(amount, 1)} 元"))
        else:
            self.exp_box.addWidget(make_label("（没有支出记录）", "hint"))

    def _update_completeness(self, stats: Stats) -> None:
        self._clear_box(self.full_box)
        if not stats.completeness:
            self.full_box.addWidget(make_label("—", "hint"))
            return
        for _key, label, present, total in stats.completeness:
            row = QWidget()
            h = QHBoxLayout(row)
            h.setContentsMargins(0, 0, 0, 0)
            name = make_label(label)
            name.setFixedWidth(90)
            h.addWidget(name)
            bar = SmoothProgressBar()
            bar.setTextVisible(False)
            bar.setFixedHeight(10)
            pct = int(present / total * 100) if total else 0
            bar.setValue(pct)
            h.addWidget(bar, 1)
            cnt = make_label(f"{present}/{total}", "hint")
            cnt.setFixedWidth(58)
            cnt.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            h.addWidget(cnt)
            self.full_box.addWidget(row)
