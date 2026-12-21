# ============================================================
#  理砚数据工坊 · Liyan Desktop Studio
#  作者：李炎（AdamsLy）  ·  原创作品，保留署名权
#  未经许可禁止以任何形式复制、转载或用于声称原创
# ============================================================
"""主题：配色令牌 + 全局样式表 + 品牌渐变。

为什么把颜色集中成 Palette：夜/日两套主题要能整屏切换，如果颜色散落在
各页面里，切换时必然漏改。集中后只需换一个 Palette 对象，重建一次 QSS。
"""

from __future__ import annotations

from dataclasses import dataclass

from PySide6.QtGui import QLinearGradient

FONT_FAMILY = "Microsoft YaHei UI"


def ensure_fonts() -> None:
    """确保中文字体可用。

    为什么要显式加载：在离屏 / 精简运行环境里，Qt 的字体库可能是空的
    （QFontDatabase.families() 返回 0），此时所有中文都会渲染成方框。
    正常桌面环境字体库非空，本函数直接返回、零开销。
    """
    import os

    from PySide6.QtGui import QFontDatabase

    if QFontDatabase.families():
        return
    candidates = [
        r"C:\Windows\Fonts\msyh.ttc",
        r"C:\Windows\Fonts\msyhbd.ttc",
        r"C:\Windows\Fonts\simhei.ttf",
        r"C:\Windows\Fonts\simsun.ttc",
        "/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc",
    ]
    for path in candidates:
        if os.path.isfile(path):
            QFontDatabase.addApplicationFont(path)


@dataclass(frozen=True)
class Palette:
    """一套主题的全部颜色令牌。"""

    name: str
    bg: str          # 窗口底色
    surface: str     # 卡片
    surface2: str    # 次级面/输入框
    border: str      # 细描边
    text: str        # 主文字
    text_dim: str    # 次要文字
    brand: str       # 品牌主色（起点）
    brand2: str      # 渐变中段
    brand3: str      # 渐变终点
    good: str        # 正向（涨得好）
    bad: str         # 负向（涨得坏）
    warn: str        # 提醒
    nav_sel: str     # 导航选中底色
    hover: str       # hover 底色

    def gradient_stops(self) -> list[str]:
        return [self.brand, self.brand2, self.brand3]


# 夜主题：品牌给出的深底 + 紫粉渐变。
NIGHT = Palette(
    name="night",
    bg="#0B0D12",
    surface="#14171F",
    surface2="#1B1F2A",
    border="#262B38",
    text="#E8EAF0",
    text_dim="#9AA0B4",
    brand="#7C8CFF",
    brand2="#7C5CE0",
    brand3="#C85A94",
    good="#5BD6A0",
    bad="#FF6B81",
    warn="#FFC663",
    nav_sel="#1E2333",
    hover="#1A1E2A",
)

# 日主题：米白 + 品牌蓝。
DAY = Palette(
    name="day",
    bg="#F7F5F2",
    surface="#FFFFFF",
    surface2="#F0EDE8",
    border="#E2DDD5",
    text="#2A2A33",
    text_dim="#7A7A85",
    brand="#4F5FE0",
    brand2="#6A5CE0",
    brand3="#C85A94",
    good="#1FA97A",
    bad="#E0556B",
    warn="#D99A2B",
    nav_sel="#ECE8FF",
    hover="#F1EEEA",
)


def palette_for(name: str) -> Palette:
    return DAY if name == "day" else NIGHT


def brand_gradient(p: Palette) -> QLinearGradient:
    """给自绘控件用的品牌渐变（左上 → 右下）。"""
    g = QLinearGradient(0, 0, 1, 1)
    g.setCoordinateMode(QLinearGradient.ObjectBoundingMode)
    g.setColorAt(0.0, _qcolor(p.brand))
    g.setColorAt(0.5, _qcolor(p.brand2))
    g.setColorAt(1.0, _qcolor(p.brand3))
    return g


def _qcolor(hex_str: str):
    from PySide6.QtGui import QColor
    return QColor(hex_str)


def brand_gradient_css(p: Palette) -> str:
    """给 QSS 用的品牌渐变字符串。"""
    return (
        f"qlineargradient(x1:0, y1:0, x2:1, y2:1, "
        f"stop:0 {p.brand}, stop:0.5 {p.brand2}, stop:1 {p.brand3})"
    )


def build_qss(p: Palette) -> str:
    """按调色板生成全局样式表。

    注意：**不使用**裸 `QPushButton` 选择器 —— 自绘的 GradientButton 需要
    完全掌控自己的绘制，若被全局规则命中会出现双重背景。所有按钮样式都带
    objectName 限定。
    """
    return f"""
* {{
    font-family: "{FONT_FAMILY}";
    font-size: 13px;
    color: {p.text};
}}
QMainWindow, QWidget#root, QWidget#bodyHost {{
    background: {p.bg};
}}
QWidget#topbar {{
    background: {p.bg};
    border-bottom: 1px solid {p.border};
}}
QLabel#appTitle {{
    font-size: 18px;
    font-weight: 700;
    color: {p.text};
}}
QLabel#appSub {{
    font-size: 12px;
    color: {p.text_dim};
}}
QLabel#sectionTitle {{
    font-size: 15px;
    font-weight: 700;
}}
QLabel#hint {{
    color: {p.text_dim};
    font-size: 12px;
}}
QLabel#pageTitle {{
    font-size: 22px;
    font-weight: 700;
}}
QLabel#pageDesc {{
    color: {p.text_dim};
    font-size: 13px;
}}
QFrame#card {{
    background: {p.surface};
    border: 1px solid {p.border};
    border-radius: 16px;
}}
QFrame#card:hover {{
    border: 1px solid {p.brand};
}}
QLabel#statValue {{
    font-size: 30px;
    font-weight: 700;
    color: {p.text};
}}
QLabel#statLabel {{
    font-size: 12px;
    color: {p.text_dim};
}}
QLabel#statUnit {{
    font-size: 13px;
    color: {p.text_dim};
}}
QLabel#badge {{
    background: {p.surface2};
    border: 1px solid {p.border};
    border-radius: 7px;
    padding: 1px 7px;
    font-size: 11px;
    color: {p.text_dim};
}}
QLabel#styleTag {{
    background: {p.nav_sel};
    border-radius: 8px;
    padding: 3px 10px;
    color: {p.brand};
    font-size: 12px;
}}
QLineEdit, QComboBox, QPlainTextEdit, QTextEdit {{
    background: {p.surface2};
    border: 1px solid {p.border};
    border-radius: 9px;
    padding: 7px 10px;
    selection-background-color: {p.brand};
}}
QLineEdit:focus, QComboBox:focus, QPlainTextEdit:focus {{
    border: 1px solid {p.brand};
}}
QComboBox::drop-down {{ border: none; width: 22px; }}
QComboBox QAbstractItemView {{
    background: {p.surface};
    border: 1px solid {p.border};
    selection-background-color: {p.nav_sel};
    selection-color: {p.text};
    outline: none;
}}
QPushButton#ghost {{
    background: {p.surface2};
    border: 1px solid {p.border};
    border-radius: 9px;
    padding: 7px 14px;
}}
QPushButton#ghost:hover {{ background: {p.hover}; border-color: {p.brand}; }}
QPushButton#ghost:pressed {{ background: {p.nav_sel}; }}
QPushButton#ghost:disabled {{ color: {p.text_dim}; }}
QPushButton#link {{
    background: transparent;
    border: none;
    color: {p.brand};
    padding: 4px 6px;
}}
QPushButton#link:hover {{ color: {p.brand3}; }}
QPushButton#navItem {{
    background: transparent;
    border: none;
    text-align: left;
    padding: 11px 16px;
    border-radius: 11px;
    color: {p.text_dim};
    font-size: 14px;
}}
QPushButton#navItem:hover {{ color: {p.text}; }}
QPushButton#navItem:checked {{ color: {p.text}; font-weight: 700; }}
QListWidget {{
    background: {p.surface};
    border: 1px solid {p.border};
    border-radius: 12px;
    outline: none;
    padding: 4px;
}}
QListWidget::item {{
    padding: 7px 6px;
    border-radius: 8px;
    color: {p.text};
}}
QListWidget::item:selected {{
    background: {p.nav_sel};
    color: {p.text};
}}
QListWidget::item:hover {{ background: {p.hover}; }}
QTableWidget {{
    background: {p.surface};
    border: 1px solid {p.border};
    border-radius: 12px;
    gridline-color: {p.border};
    outline: none;
}}
QTableWidget::item {{
    padding: 6px 4px;
    color: {p.text};
    border: none;
}}
QTableWidget::item:selected {{
    background: {p.nav_sel};
    color: {p.text};
}}
QTableWidget::item:hover {{ background: {p.hover}; }}
QTableWidget::indicator {{
    width: 15px; height: 15px;
    border: 1px solid {p.border};
    border-radius: 5px;
    background: {p.surface2};
}}
QTableWidget::indicator:checked {{
    background: {p.brand};
    border: 1px solid {p.brand};
}}
QHeaderView::section {{
    background: {p.surface2};
    color: {p.text_dim};
    border: none;
    border-bottom: 1px solid {p.border};
    padding: 8px 6px;
}}
QTableCornerButton::section {{
    background: {p.surface2};
    border: none;
}}
QTextBrowser {{
    background: {p.surface};
    border: 1px solid {p.border};
    border-radius: 12px;
    padding: 6px;
}}
QCheckBox {{ color: {p.text}; spacing: 7px; }}
QCheckBox::indicator {{
    width: 16px; height: 16px;
    border: 1px solid {p.border};
    border-radius: 5px;
    background: {p.surface2};
}}
QCheckBox::indicator:checked {{
    background: {p.brand};
    border: 1px solid {p.brand};
}}
QScrollBar:vertical {{
    background: transparent; width: 9px; margin: 2px;
}}
QScrollBar::handle:vertical {{
    background: {p.border}; border-radius: 4px; min-height: 26px;
}}
QScrollBar::handle:vertical:hover {{ background: {p.brand}; }}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
QScrollBar:horizontal {{ background: transparent; height: 9px; margin: 2px; }}
QScrollBar::handle:horizontal {{ background: {p.border}; border-radius: 4px; min-width: 26px; }}
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{ width: 0; }}
QScrollArea {{ background: transparent; border: none; }}
QProgressBar {{
    background: {p.surface2};
    border: none;
    border-radius: 6px;
    height: 12px;
    text-align: center;
    color: {p.text_dim};
    font-size: 11px;
}}
QProgressBar::chunk {{
    border-radius: 6px;
    background: {brand_gradient_css(p)};
}}
QToolTip {{
    background: {p.surface};
    color: {p.text};
    border: 1px solid {p.border};
    border-radius: 6px;
    padding: 5px 8px;
}}
QMenu {{
    background: {p.surface};
    border: 1px solid {p.border};
    border-radius: 10px;
    padding: 5px;
}}
QMenu::item {{ padding: 6px 18px; border-radius: 7px; }}
QMenu::item:selected {{ background: {p.nav_sel}; }}
"""
