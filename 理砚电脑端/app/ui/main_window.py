# ============================================================
#  理砚数据工坊 · Liyan Desktop Studio
#  作者：李炎（AdamsLy）  ·  原创作品，保留署名权
#  未经许可禁止以任何形式复制、转载或用于声称原创
# ============================================================
"""主窗口：顶栏 + 左侧导航 + 页面容器（slide + fade 切换）。"""

from __future__ import annotations

from typing import List, Optional

from PySide6.QtCore import QEasingCurve, QParallelAnimationGroup, QPropertyAnimation, Qt
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import (
    QGraphicsOpacityEffect,
    QHBoxLayout,
    QMainWindow,
    QVBoxLayout,
    QWidget,
)

from app.config import APP_NAME, APP_SUBTITLE, AUTHOR
from app.state import AppState
from app.ui.pages.page_connect import ConnectPage
from app.ui.pages.page_grab import GrabPage
from app.ui.pages.page_history import HistoryPage
from app.ui.pages.page_report import ReportPage
from app.ui.pages.page_stats import StatsPage
from app.ui.theme import Palette, build_qss, palette_for
from app.ui.widgets import GhostButton, NavRail, make_label

NAV_ITEMS = ["连接设备", "抓取中心", "本地统计", "AI 报告", "历史报告"]


class PageHost(QWidget):
    """页面宿主：手动管理子页面几何，实现 slide + fade 切换。

    为什么不用 QStackedWidget：堆叠容器把页面交给布局管理，无法对单个页面
    做位移+透明度的组合动画。这里让页面直接作为子控件、手工 setGeometry，
    才能同时做"横向滑入"和"淡入淡出"。
    """

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setObjectName("bodyHost")
        self._pages: List[QWidget] = []
        self._current = -1
        self._anims: List[QParallelAnimationGroup] = []

    def add_page(self, widget: QWidget) -> None:
        widget.setParent(self)
        widget.hide()
        self._pages.append(widget)

    def _current_widget(self) -> Optional[QWidget]:
        if 0 <= self._current < len(self._pages):
            return self._pages[self._current]
        return None

    def count(self) -> int:
        return len(self._pages)

    def set_current(self, idx: int, animate: bool = True) -> None:
        if idx < 0 or idx >= len(self._pages):
            return
        if idx == self._current:
            page = self._pages[idx]
            page.show()
            page.setGeometry(self.rect())
            return

        old = self._current_widget()
        new = self._pages[idx]
        self._current = idx
        new.setGeometry(self.rect())
        new.show()
        new.raise_()

        if old is not None and old is not new:
            if animate:
                self._slide_fade(old, out=True)
            else:
                old.hide()
        if animate:
            self._slide_fade(new, out=False)
        else:
            new.setGraphicsEffect(None)
            new.setGeometry(self.rect())

    def _slide_fade(self, widget: QWidget, out: bool) -> None:
        offset = 40
        effect = QGraphicsOpacityEffect(widget)
        effect.setOpacity(1.0 if out else 0.0)
        widget.setGraphicsEffect(effect)

        group = QParallelAnimationGroup(self)
        opacity = QPropertyAnimation(effect, b"opacity")
        opacity.setDuration(260)
        opacity.setEasingCurve(QEasingCurve.Type.OutCubic)
        opacity.setStartValue(1.0 if out else 0.0)
        opacity.setEndValue(0.0 if out else 1.0)
        group.addAnimation(opacity)

        geom = QPropertyAnimation(widget, b"geometry")
        geom.setDuration(260)
        geom.setEasingCurve(QEasingCurve.Type.OutCubic)
        rect = self.rect()
        if out:
            geom.setStartValue(rect)
            geom.setEndValue(rect.translated(-offset, 0))
        else:
            geom.setStartValue(rect.translated(offset, 0))
            geom.setEndValue(rect)
        group.addAnimation(geom)

        def _cleanup() -> None:
            if out:
                widget.hide()
            else:
                widget.setGraphicsEffect(None)
            if group in self._anims:
                self._anims.remove(group)

        group.finished.connect(_cleanup)
        self._anims.append(group)
        group.start()

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        current = self._current_widget()
        if current is not None:
            current.setGeometry(self.rect())


class MainWindow(QMainWindow):
    """应用主窗口。"""

    def __init__(self, state: Optional[AppState] = None) -> None:
        super().__init__()
        self.state = state or AppState()
        self.palette: Palette = palette_for(str(self.state.config.get("theme")))

        self.setWindowTitle(f"{APP_NAME} · {APP_SUBTITLE}")
        self.resize(1180, 760)
        self.setMinimumSize(1000, 660)

        root = QWidget()
        root.setObjectName("root")
        self.setCentralWidget(root)
        outer = QVBoxLayout(root)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        outer.addWidget(self._build_topbar())

        body = QHBoxLayout()
        body.setContentsMargins(0, 0, 0, 0)
        body.setSpacing(0)

        self.nav = NavRail(NAV_ITEMS, self.palette)
        body.addWidget(self.nav)

        self.host = PageHost()
        body.addWidget(self.host, 1)
        outer.addLayout(body, 1)

        # ---- 页面 ----
        self.pages = [
            ConnectPage(self.state, self.palette),
            GrabPage(self.state, self.palette),
            StatsPage(self.state, self.palette),
            ReportPage(self.state, self.palette),
            HistoryPage(self.state, self.palette),
        ]
        for page in self.pages:
            self.host.add_page(page)

        self.nav.changed.connect(self.show_page)
        self.state.request_navigate.connect(self.goto)

        self.host.set_current(0, animate=False)
        self.nav.set_current(0, animate=False)
        self.pages[0].on_show()
        self.apply_theme()

    # ------------------------------------------------------------------
    def _build_topbar(self) -> QWidget:
        top = QWidget()
        top.setObjectName("topbar")
        top.setFixedHeight(66)
        row = QHBoxLayout(top)
        row.setContentsMargins(24, 0, 24, 0)
        row.setSpacing(12)

        title_box = QVBoxLayout()
        title_box.setSpacing(0)
        title_box.addWidget(make_label(APP_NAME, "appTitle"))
        title_box.addWidget(make_label(APP_SUBTITLE, "appSub"))
        row.addLayout(title_box)
        row.addStretch(1)

        row.addWidget(make_label(f"作者：{AUTHOR}", "hint"))
        self.btn_theme = GhostButton("切换到日主题")
        self.btn_theme.clicked.connect(self.toggle_theme)
        row.addWidget(self.btn_theme)
        return top

    # ------------------------------------------------------------------
    def show_page(self, idx: int) -> None:
        """切换到第 idx 页。"""
        if idx < 0 or idx >= len(self.pages):
            return
        self.nav.set_current(idx)
        self.host.set_current(idx)
        self.pages[idx].on_show()

    def goto(self, idx: int) -> None:
        """外部请求切页（例如连接成功后跳到抓取中心）。"""
        self.show_page(idx)

    # ------------------------------------------------------------------
    def toggle_theme(self) -> None:
        current = str(self.state.config.get("theme"))
        self.state.config.set("theme", "day" if current == "night" else "night")
        self.state.config.save()
        self.apply_theme()

    def apply_theme(self) -> None:
        self.palette = palette_for(str(self.state.config.get("theme")))
        self.setStyleSheet(build_qss(self.palette))
        self.nav.set_palette(self.palette)
        for page in self.pages:
            page.apply_palette(self.palette)
        is_night = self.palette.name == "night"
        self.btn_theme.setText("切换到日主题" if is_night else "切换到夜主题")
