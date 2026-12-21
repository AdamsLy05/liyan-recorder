# ============================================================
#  理砚数据工坊 · Liyan Desktop Studio
#  作者：李炎（AdamsLy）  ·  原创作品，保留署名权
#  未经许可禁止以任何形式复制、转载或用于声称原创
# ============================================================
"""页面 5 · 历史报告。"""

from __future__ import annotations

import re
from pathlib import Path
from typing import List, Optional

from PySide6.QtWidgets import QHBoxLayout, QListWidget, QListWidgetItem, QTextBrowser, QVBoxLayout

from app.config import report_dir
from app.state import AppState
from app.ui import markdown as md
from app.ui.pages.base import BasePage
from app.ui.theme import Palette
from app.ui.widgets import Card, GhostButton, make_label

_DAYS_RE = re.compile(r"记录天数[^\d]*(\d+)")
_STYLE_RE = re.compile(r"风格：([^·\*]+)")


class HistoryPage(BasePage):
    """历史报告页：列出报告记录/ 下的报告，点击回看。"""

    def __init__(self, state: AppState, palette: Palette) -> None:
        super().__init__(
            state, palette,
            title="历史报告",
            desc="查看「报告记录」目录下已生成的分析报告。",
        )
        self._files: List[Path] = []

        bar = Card(padding=14)
        row = QHBoxLayout()
        self.btn_refresh = GhostButton("刷新")
        self.btn_refresh.clicked.connect(self.refresh)
        row.addWidget(self.btn_refresh)
        self.lbl_count = make_label("—", "hint")
        row.addWidget(self.lbl_count, 1)
        bar.body().addLayout(row)
        self.content().addWidget(bar)

        body = QHBoxLayout()
        self.list = QListWidget()
        self.list.setFixedWidth(320)
        self.list.currentRowChanged.connect(self._on_select)
        body.addWidget(self.list)

        self.viewer = QTextBrowser()
        body.addWidget(self.viewer, 1)
        self.content().addLayout(body, 1)

        state.report_ready.connect(lambda _p: self.refresh())

    # ------------------------------------------------------------------
    def on_show(self) -> None:
        self.refresh()

    def refresh(self) -> None:
        self.list.clear()
        self._files = []
        folder = report_dir()
        if folder.is_dir():
            self._files = sorted(folder.glob("*.md"), key=lambda p: p.name, reverse=True)
        if not self._files:
            self.lbl_count.setText("暂无历史报告。生成并「导出报告」后会出现在这里。")
            self.viewer.setPlainText("")
            return
        for path in self._files:
            item = QListWidgetItem(self._item_text(path))
            self.list.addItem(item)
        self.lbl_count.setText(f"共 {len(self._files)} 份报告。")
        self.list.setCurrentRow(0)

    def _item_text(self, path: Path) -> str:
        style = ""
        days = ""
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
            m = _STYLE_RE.search(text)
            if m:
                style = m.group(1).strip()
            d = _DAYS_RE.search(text)
            if d:
                days = d.group(1)
        except OSError:
            pass
        parts = [path.stem]
        if style:
            parts.append(style)
        if days:
            parts.append(f"{days} 天")
        return "  ·  ".join(parts)

    def _on_select(self, row: int) -> None:
        if not (0 <= row < len(self._files)):
            return
        path = self._files[row]
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError as exc:
            self.viewer.setPlainText(f"读取失败：{exc}")
            return
        html = md.to_html(text)
        doc = md.wrap_document(html, self.palette.text, self.palette.text_dim, self.palette.brand)
        self.viewer.setHtml(doc)

    def apply_palette(self, palette: Palette) -> None:
        super().apply_palette(palette)
        row = self.list.currentRow()
        if 0 <= row < len(self._files):
            self._on_select(row)
