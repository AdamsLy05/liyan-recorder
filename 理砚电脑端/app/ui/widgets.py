# ============================================================
#  理砚数据工坊 · Liyan Desktop Studio
#  作者：李炎（AdamsLy）  ·  原创作品，保留署名权
#  未经许可禁止以任何形式复制、转载或用于声称原创
# ============================================================
"""可复用控件：卡片 / 渐变按钮 / 数字滚动 / 呼吸状态灯 / 跳动三点 / 导航栏。

全部动画只用 Qt 自带的 QPropertyAnimation + QEasingCurve，不引入动画库。
"""

from __future__ import annotations

import math
from typing import Callable, List, Optional

from PySide6.QtCore import (
    Property,
    QEasingCurve,
    QParallelAnimationGroup,
    QPoint,
    QPropertyAnimation,
    QRect,
    QSize,
    Qt,
    Signal,
)
from PySide6.QtGui import QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import (
    QButtonGroup,
    QFrame,
    QGraphicsDropShadowEffect,
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from app.ui.theme import Palette, brand_gradient


# ----------------------------------------------------------------------
# 基础容器
# ----------------------------------------------------------------------
class Card(QFrame):
    """圆角 16px、细描边的卡片；hover 时描边转为品牌色（样式由 QSS 的 #card:hover 提供）。"""

    def __init__(self, parent: Optional[QWidget] = None, padding: int = 16) -> None:
        super().__init__(parent)
        self.setObjectName("card")
        self._layout = QVBoxLayout(self)
        self._layout.setContentsMargins(padding, padding, padding, padding)
        self._layout.setSpacing(8)
        self._base_y: Optional[int] = None

    def body(self) -> QVBoxLayout:
        return self._layout

    def add(self, widget: QWidget) -> None:
        self._layout.addWidget(widget)


def add_shadow(widget: QWidget, color: str = "#000000", blur: int = 26,
               alpha: int = 60, dy: int = 6) -> None:
    """给控件加一层柔和阴影（Qt 自带效果）。"""
    effect = QGraphicsDropShadowEffect(widget)
    c = QColor(color)
    c.setAlpha(alpha)
    effect.setColor(c)
    effect.setBlurRadius(blur)
    effect.setOffset(0, dy)
    widget.setGraphicsEffect(effect)


def make_label(text: str, object_name: str = "", bold: bool = False,
               size: Optional[int] = None) -> QLabel:
    """快速造一个 QLabel。"""
    label = QLabel(text)
    if object_name:
        label.setObjectName(object_name)
    if size:
        f = label.font()
        f.setPointSize(size)
        label.setFont(f)
    if bold:
        f = label.font()
        f.setBold(True)
        label.setFont(f)
    return label


# ----------------------------------------------------------------------
# 按钮
# ----------------------------------------------------------------------
class GradientButton(QPushButton):
    """品牌渐变按钮，按压缩放至 0.97。

    为什么要自绘：QSS 的渐变无法配合"按压缩放"这种变换动画，
    必须自己画背景才能让整块按钮一起缩放。
    """

    def __init__(self, text: str, palette: Palette, parent: Optional[QWidget] = None,
                 height: int = 40) -> None:
        super().__init__(text, parent)
        self._palette = palette
        self._scale = 1.0
        self._pressed = False
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setMinimumHeight(height)
        self.setFlat(True)
        font = self.font()
        font.setBold(True)
        font.setPointSize(10)
        self.setFont(font)

        self._anim = QPropertyAnimation(self, b"scale", self)
        self._anim.setDuration(110)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)

    # -- scale 属性 --
    def _get_scale(self) -> float:
        return self._scale

    def _set_scale(self, value: float) -> None:
        self._scale = value
        self.update()

    scale = Property(float, _get_scale, _set_scale)

    def set_palette(self, palette: Palette) -> None:
        self._palette = palette
        self.update()

    def _animate_scale(self, target: float) -> None:
        self._anim.stop()
        self._anim.setStartValue(self._scale)
        self._anim.setEndValue(target)
        self._anim.start()

    def mousePressEvent(self, event) -> None:  # noqa: N802
        if self.isEnabled():
            self._pressed = True
            self._animate_scale(0.97)
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802
        self._pressed = False
        self._animate_scale(1.0)
        super().mouseReleaseEvent(event)

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        # 以中心为原点做缩放
        cx, cy = self.width() / 2.0, self.height() / 2.0
        painter.translate(cx, cy)
        painter.scale(self._scale, self._scale)
        painter.translate(-cx, -cy)

        rect = QRect(1, 1, self.width() - 2, self.height() - 2)
        radius = 11.2

        if not self.isEnabled():
            painter.setBrush(QColor(self._palette.surface2))
            painter.setPen(QPen(QColor(self._palette.border), 1))
            painter.drawRoundedRect(rect, radius, radius)
            painter.setPen(QColor(self._palette.text_dim))
        else:
            grad = brand_gradient(self._palette)
            grad.setStart(0, 0)
            grad.setFinalStop(self.width(), self.height())
            painter.setBrush(grad)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawRoundedRect(rect, radius, radius)
            painter.setPen(QColor("#FFFFFF"))

        painter.setFont(self.font())
        painter.drawText(rect, Qt.AlignmentFlag.AlignCenter, self.text())
        painter.end()


class GhostButton(QPushButton):
    """次级按钮（描边样式）。"""

    def __init__(self, text: str, parent: Optional[QWidget] = None) -> None:
        super().__init__(text, parent)
        self.setObjectName("ghost")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setMinimumHeight(36)


class LinkButton(QPushButton):
    """文字链接按钮。"""

    def __init__(self, text: str, parent: Optional[QWidget] = None) -> None:
        super().__init__(text, parent)
        self.setObjectName("link")
        self.setCursor(Qt.CursorShape.PointingHandCursor)


# ----------------------------------------------------------------------
# 数字滚动
# ----------------------------------------------------------------------
def default_formatter(value: float) -> str:
    """整数不带小数点，否则保留一位。"""
    rounded = round(value, 1)
    if abs(rounded - round(rounded)) < 1e-9:
        return str(int(round(rounded)))
    return f"{rounded:.1f}"


class AnimatedNumber(QLabel):
    """数字从当前值滚动到目标值（600ms ease-out）。"""

    def __init__(self, formatter: Optional[Callable[[float], str]] = None,
                 parent: Optional[QWidget] = None) -> None:
        super().__init__("0", parent)
        self.setObjectName("statValue")
        self._value = 0.0
        self._formatter: Callable[[float], str] = formatter or default_formatter
        self.setText(self._formatter(self._value))
        self._anim = QPropertyAnimation(self, b"value", self)
        self._anim.setDuration(600)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)

    def _get_value(self) -> float:
        return self._value

    def _set_value(self, value: float) -> None:
        self._value = value
        self.setText(self._formatter(value))

    value = Property(float, _get_value, _set_value)

    def set_formatter(self, formatter: Callable[[float], str]) -> None:
        self._formatter = formatter
        self.setText(self._formatter(self._value))

    def set_static(self, text: str) -> None:
        """不需要动画时直接设文本（例如显示 '—'）。"""
        self._anim.stop()
        self.setText(text)

    def animate_to(self, target: Optional[float], text_if_none: str = "—") -> None:
        if target is None:
            self.set_static(text_if_none)
            return
        self._anim.stop()
        self._anim.setStartValue(self._value)
        self._anim.setEndValue(float(target))
        self._anim.start()


# ----------------------------------------------------------------------
# 呼吸状态灯
# ----------------------------------------------------------------------
class StatusLight(QWidget):
    """带呼吸动画的状态灯。"""

    def __init__(self, palette: Palette, parent: Optional[QWidget] = None,
                 size: int = 14) -> None:
        super().__init__(parent)
        self._palette = palette
        self._color = QColor(palette.text_dim)
        self._size = size
        self.setFixedSize(QSize(size + 12, size + 12))
        self._phase = 0.0
        self._anim = QPropertyAnimation(self, b"phase", self)
        self._anim.setDuration(1600)
        self._anim.setStartValue(0.0)
        self._anim.setEndValue(1.0)
        self._anim.setLoopCount(-1)
        self._anim.start()

    def _get_phase(self) -> float:
        return self._phase

    def _set_phase(self, value: float) -> None:
        self._phase = value
        self.update()

    phase = Property(float, _get_phase, _set_phase)

    def set_state(self, color: str, breathing: bool = True) -> None:
        self._color = QColor(color)
        if breathing:
            if self._anim.state() != QPropertyAnimation.State.Running:
                self._anim.start()
        else:
            self._anim.stop()
            self._phase = 0.5
        self.update()

    def set_palette(self, palette: Palette) -> None:
        self._palette = palette

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        cx, cy = self.width() / 2.0, self.height() / 2.0
        wave = (math.sin(self._phase * 2 * math.pi) + 1) / 2.0  # 0..1

        glow = QColor(self._color)
        glow.setAlpha(int(30 + 70 * wave))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(glow)
        r_glow = self._size / 2.0 + 3 + 2 * wave
        painter.drawEllipse(QPoint(int(cx), int(cy)), int(r_glow), int(r_glow))

        painter.setBrush(self._color)
        r = self._size / 2.0
        painter.drawEllipse(QPoint(int(cx), int(cy)), int(r), int(r))
        painter.end()


# ----------------------------------------------------------------------
# 跳动三点（AI 生成中）
# ----------------------------------------------------------------------
class DotPulse(QWidget):
    """三个跳动的点，用于「AI 生成中」指示。"""

    def __init__(self, palette: Palette, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._palette = palette
        self.setFixedHeight(20)
        self.setMinimumWidth(46)
        self._phase = 0.0
        self._anim = QPropertyAnimation(self, b"phase", self)
        self._anim.setDuration(1200)
        self._anim.setStartValue(0.0)
        self._anim.setEndValue(1.0)
        self._anim.setLoopCount(-1)
        self._anim.start()

    def _get_phase(self) -> float:
        return self._phase

    def _set_phase(self, value: float) -> None:
        self._phase = value
        self.update()

    phase = Property(float, _get_phase, _set_phase)

    def set_palette(self, palette: Palette) -> None:
        self._palette = palette

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(Qt.PenStyle.NoPen)
        base = QColor(self._palette.brand)
        cy = self.height() / 2.0
        for i in range(3):
            shift = (self._phase + i * 0.18) % 1.0
            wave = (math.sin(shift * 2 * math.pi) + 1) / 2.0
            alpha = int(90 + 165 * wave)
            c = QColor(base)
            c.setAlpha(alpha)
            painter.setBrush(c)
            r = 3 + 2 * wave
            cx = 10 + i * 13
            painter.drawEllipse(QPoint(int(cx), int(cy)), int(r), int(r))
        painter.end()


# ----------------------------------------------------------------------
# 平滑进度条
# ----------------------------------------------------------------------
class SmoothProgressBar(QProgressBar):
    """值变化时平滑过渡的进度条。"""

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setTextVisible(True)
        self.setRange(0, 100)
        self.setValue(0)
        self._anim = QPropertyAnimation(self, b"value", self)
        self._anim.setDuration(220)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)

    def set_smooth(self, value: int) -> None:
        value = max(self.minimum(), min(self.maximum(), int(value)))
        if value == self.value():
            return
        self._anim.stop()
        self._anim.setStartValue(self.value())
        self._anim.setEndValue(value)
        self._anim.start()


# ----------------------------------------------------------------------
# 导航栏
# ----------------------------------------------------------------------
class NavRail(QWidget):
    """左侧竖排导航，选中项有滑动指示条。"""

    changed = Signal(int)

    def __init__(self, items: List[str], palette: Palette, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._palette = palette
        self.setFixedWidth(190)
        self._layout = QVBoxLayout(self)
        self._layout.setContentsMargins(12, 8, 12, 12)
        self._layout.setSpacing(6)

        # 指示条放在最底层（先 add 并 lower），按钮为透明背景，露出其颜色。
        self._indicator = QFrame(self)
        self._indicator.setObjectName("navIndicator")
        self._indicator.setStyleSheet(
            f"background: {palette.nav_sel}; border-radius: 11px;"
        )
        self._indicator.lower()

        self._group = QButtonGroup(self)
        self._group.setExclusive(True)
        self._buttons: List[QPushButton] = []
        for idx, text in enumerate(items):
            btn = QPushButton(text)
            btn.setObjectName("navItem")
            btn.setCheckable(True)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            self._group.addButton(btn, idx)
            self._layout.addWidget(btn)
            self._buttons.append(btn)
        self._layout.addStretch(1)

        self._group.idClicked.connect(self._on_clicked)
        self._indicator_anim = QPropertyAnimation(self._indicator, b"geometry", self)
        self._indicator_anim.setDuration(220)
        self._indicator_anim.setEasingCurve(QEasingCurve.Type.OutCubic)

    def _on_clicked(self, idx: int) -> None:
        self.set_current(idx)
        self.changed.emit(idx)

    def set_current(self, idx: int, animate: bool = True) -> None:
        if 0 <= idx < len(self._buttons):
            self._buttons[idx].setChecked(True)
        self._move_indicator(animate)

    def current(self) -> int:
        return self._group.checkedId()

    def set_palette(self, palette: Palette) -> None:
        self._palette = palette
        self._indicator.setStyleSheet(
            f"background: {palette.nav_sel}; border-radius: 11px;"
        )

    def _move_indicator(self, animate: bool) -> None:
        idx = self.current()
        if idx < 0 or idx >= len(self._buttons):
            return
        btn = self._buttons[idx]
        geo = btn.geometry()
        target = QRect(geo.x() + 4, geo.y(), geo.width() - 8, geo.height())
        if animate and self._indicator.width() > 0:
            self._indicator_anim.stop()
            self._indicator_anim.setStartValue(self._indicator.geometry())
            self._indicator_anim.setEndValue(target)
            self._indicator_anim.start()
        else:
            self._indicator.setGeometry(target)
        self._indicator.show()

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        self._move_indicator(animate=False)
