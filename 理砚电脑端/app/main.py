# ============================================================
#  理砚数据工坊 · Liyan Desktop Studio
#  作者：李炎（AdamsLy）  ·  原创作品，保留署名权
#  未经许可禁止以任何形式复制、转载或用于声称原创
# ============================================================
"""程序入口。

注意：入口先把应用根目录加入 sys.path，这样无论以 `python app/main.py`
还是 `python -m app.main` 启动，`import app.*` 都能解析到。
"""

from __future__ import annotations

import sys
from pathlib import Path

# 让 `import app.*` 可用（根目录 = app 的上一级）。
_ROOT = Path(__file__).resolve().parent.parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from PySide6.QtWidgets import QApplication  # noqa: E402

from app.config import APP_NAME, APP_SUBTITLE  # noqa: E402
from app.ui.main_window import MainWindow  # noqa: E402
from app.ui.theme import ensure_fonts  # noqa: E402


def main() -> int:
    """启动应用。"""
    app = QApplication(sys.argv)
    ensure_fonts()
    app.setApplicationName(APP_NAME)
    app.setApplicationDisplayName(f"{APP_NAME} · {APP_SUBTITLE}")
    window = MainWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
