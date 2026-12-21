# ============================================================
#  理砚数据工坊 · Liyan Desktop Studio
#  作者：李炎（AdamsLy）  ·  原创作品，保留署名权
#  未经许可禁止以任何形式复制、转载或用于声称原创
# ============================================================
"""页面基类：统一标题区 + 内容区 + 主题刷新钩子。"""

from __future__ import annotations

from typing import Optional

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QLabel, QScrollArea, QVBoxLayout, QWidget

from app.state import AppState
from app.ui.theme import Palette


class BasePage(QWidget):
    """所有页面的父类，负责页面标题与布局骨架。

    scrollable=True 时内容区放进 QScrollArea：卡片多的页面（如「本地统计」）
    在窗口不够高时如果直接挤进垂直布局，会被压缩到互相重叠。放进滚动区后，
    每张卡保持自然高度，页面整体滚动。
    """

    def __init__(self, state: AppState, palette: Palette, title: str,
                 desc: str = "", scrollable: bool = False,
                 parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.state = state
        self.palette = palette

        self._outer = QVBoxLayout(self)
        self._outer.setContentsMargins(26, 20, 26, 20)
        self._outer.setSpacing(14)

        if title:
            self._title = QLabel(title)
            self._title.setObjectName("pageTitle")
            self._outer.addWidget(self._title)
        if desc:
            self._desc = QLabel(desc)
            self._desc.setObjectName("pageDesc")
            self._desc.setWordWrap(True)
            self._outer.addWidget(self._desc)

        if scrollable:
            scroll = QScrollArea()
            scroll.setWidgetResizable(True)
            scroll.setFrameShape(QScrollArea.Shape.NoFrame)
            scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
            container = QWidget()
            container.setObjectName("bodyHost")
            self._content = QVBoxLayout(container)
            self._content.setContentsMargins(0, 0, 8, 0)
            self._content.setSpacing(12)
            scroll.setWidget(container)
            self._outer.addWidget(scroll, 1)
        else:
            self._content = QVBoxLayout()
            self._content.setSpacing(12)
            self._outer.addLayout(self._content, 1)

    def content(self) -> QVBoxLayout:
        """内容区布局，子类往里加控件。"""
        return self._content

    # ---- 生命周期钩子 ----
    def on_show(self) -> None:
        """页面被切换显示时调用（子类按需覆盖）。"""

    def apply_palette(self, palette: Palette) -> None:
        """主题切换时调用（子类按需覆盖）。"""
        self.palette = palette
