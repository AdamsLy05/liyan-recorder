# ============================================================
#  理砚数据工坊 · Liyan Desktop Studio
#  作者：李炎（AdamsLy）  ·  原创作品，保留署名权
#  未经许可禁止以任何形式复制、转载或用于声称原创
# ============================================================
"""后台工作线程。

为什么要用线程：adb 抓取和 AI 流式生成都是秒级～分钟级的阻塞操作。
放在 UI 线程里会让呼吸动画、进度条全部卡死，界面像"未响应"。
统一用 QThread + 信号回主线程更新。
"""

from __future__ import annotations

from pathlib import Path
from typing import List

from PySide6.QtCore import QThread, Signal

from app.adb_client import AdbClient
from app.ds_client import DeepSeekClient, DeepSeekError
from app.grabber import GrabResult, RemoteEntry, grab, scan
from app.report_builder import ReportPlan, build_messages


class DeviceProbeWorker(QThread):
    """后台探测 adb 与设备列表。

    为什么要线程化：`adb devices` 在 adb server 尚未启动时会先拉起 server，
    真机上常耗时 1~5 秒；若放在 UI 线程里同步执行，启动瞬间整窗无响应。
    """

    done = Signal(object, str, str)   # List[Device], adb_path, error_text

    def __init__(self, explicit_path: str = "") -> None:
        super().__init__()
        self._explicit = explicit_path or None

    def run(self) -> None:  # noqa: D102
        from app.adb_client import AdbClient, AdbError, AdbNotFoundError

        try:
            adb = AdbClient(explicit_path=self._explicit)
        except AdbNotFoundError as exc:
            self.done.emit([], "", str(exc))
            return
        except Exception as exc:  # noqa: BLE001
            self.done.emit([], "", f"初始化 adb 失败：{exc}")
            return
        try:
            devices = adb.devices()
        except AdbError as exc:
            self.done.emit([], adb.adb_path, str(exc))
            return
        except Exception as exc:  # noqa: BLE001
            self.done.emit([], adb.adb_path, f"探测设备失败：{exc}")
            return
        self.done.emit(devices, adb.adb_path, "")


class ScanWorker(QThread):
    """扫描远端目录。"""

    done = Signal(object)   # List[RemoteEntry]
    error = Signal(str)

    def __init__(self, adb: AdbClient, serial: str, remote_dir: str) -> None:
        super().__init__()
        self._adb = adb
        self._serial = serial
        self._remote_dir = remote_dir

    def run(self) -> None:  # noqa: D102
        try:
            entries = scan(self._adb, self._serial, self._remote_dir)
            self.done.emit(entries)
        except Exception as exc:  # noqa: BLE001
            self.error.emit(str(exc))


class GrabWorker(QThread):
    """抓取文件到会话目录。"""

    progress = Signal(int, int, str)   # done, total, current
    done = Signal(object, object)      # List[GrabResult], session_dir(Path)
    error = Signal(str)

    def __init__(self, adb: AdbClient, serial: str, entries: List[RemoteEntry],
                 session_dir: Path) -> None:
        super().__init__()
        self._adb = adb
        self._serial = serial
        self._entries = entries
        self._session_dir = session_dir

    def run(self) -> None:  # noqa: D102
        try:
            results = grab(
                self._adb, self._serial, self._entries, self._session_dir,
                on_progress=lambda i, n, name: self.progress.emit(i, n, name),
            )
            self.done.emit(results, self._session_dir)
        except Exception as exc:  # noqa: BLE001
            self.error.emit(str(exc))


class TestWorker(QThread):
    """测试 DeepSeek 连接（非流式，极小代价）。"""

    result = Signal(bool, str)   # ok, message

    def __init__(self, client: DeepSeekClient) -> None:
        super().__init__()
        self._client = client

    def run(self) -> None:  # noqa: D102
        ok, message = self._client.test_connection()
        self.result.emit(ok, message)


class ReportWorker(QThread):
    """调用 DeepSeek 流式生成报告。"""

    chunk = Signal(str)
    done = Signal(str, object)   # full_text, plan(ReportPlan)
    error = Signal(str, int)     # message, http_status(or 0)

    def __init__(self, client: DeepSeekClient, stats, records, plan: ReportPlan,
                 temperature: float) -> None:
        super().__init__()
        self._client = client
        self._stats = stats
        self._records = records
        self._plan = plan
        self._temperature = temperature
        self._cancelled = False

    def cancel(self) -> None:
        self._cancelled = True

    def run(self) -> None:  # noqa: D102
        try:
            messages = build_messages(self._stats, self._records, self._plan)
            buf: List[str] = []
            for piece in self._client.stream(messages, temperature=self._temperature):
                if self._cancelled:
                    return
                buf.append(piece)
                self.chunk.emit(piece)
            self.done.emit("".join(buf), self._plan)
        except DeepSeekError as exc:
            self.error.emit(str(exc), exc.status or 0)
        except Exception as exc:  # noqa: BLE001
            self.error.emit(f"生成失败：{exc}", 0)
