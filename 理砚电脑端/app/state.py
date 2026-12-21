# ============================================================
#  理砚数据工坊 · Liyan Desktop Studio
#  作者：李炎（AdamsLy）  ·  原创作品，保留署名权
#  未经许可禁止以任何形式复制、转载或用于声称原创
# ============================================================
"""共享应用状态。

为什么单独成文件而不是塞进 MainWindow：页面要读状态、也要通知别的页面
状态变了。如果页面直接 import MainWindow 就会造成循环导入（窗口又要 import
页面）。把状态抽成一个不依赖 UI 的 QObject，页面只依赖它，方向就是单向的。
"""

from __future__ import annotations

from pathlib import Path
from typing import List, Optional

from PySide6.QtCore import QObject, Signal

from app.adb_client import AdbClient, Device
from app.config import Config
from app.grabber import RemoteEntry
from app.parser_md import DailyRecord
from app.stats import Stats


class AppState(QObject):
    """全局可变状态 + 变更通知。"""

    device_changed = Signal()        # 连接/断开设备
    scan_changed = Signal()          # 扫描结果更新
    grab_completed = Signal(object)  # 抓取完成（Path: 会话目录）
    records_changed = Signal()       # 本地记录重新解析
    report_ready = Signal(object)    # 报告已生成/保存（Path）
    request_navigate = Signal(int)   # 请求切换到某页

    def __init__(self) -> None:
        super().__init__()
        self.config: Config = Config.load()
        self.adb: Optional[AdbClient] = None
        # 预览 / 自动化场景置 False，可关闭真实的 adb 探测（避免干扰演示数据）。
        self.auto_probe: bool = True
        self.device: Optional[Device] = None
        self.entries: List[RemoteEntry] = []
        self.session_dir: Optional[Path] = None
        self.records: List[DailyRecord] = []
        self.stats: Optional[Stats] = None
        self.last_report: Optional[Path] = None

    # ---- 便捷方法 ----
    def remote_dir(self) -> str:
        return str(self.config.get("remote_dir"))

    def ensure_adb(self) -> AdbClient:
        """惰性创建 AdbClient（可能抛 AdbNotFoundError，交由调用方处理）。"""
        if self.adb is None:
            explicit = str(self.config.get("adb_path") or "") or None
            self.adb = AdbClient(explicit_path=explicit)
        return self.adb
