# ============================================================
#  理砚数据工坊 · Liyan Desktop Studio
#  作者：李炎（AdamsLy）  ·  原创作品，保留署名权
#  未经许可禁止以任何形式复制、转载或用于声称原创
# ============================================================
"""adb 封装层。

设计取舍：
- 所有 adb 调用经同一把锁串行化。adb server 本身支持并发，但同一台设备的
  shell 会话交叉输出会让结果无法归属，串行最省心且足够快。
- 每次调用都带超时。真机偶尔会进入"半死不活"状态（命令发出去不回包），
  没有超时的话 UI 线程/工作线程会被永久占住。
- 把 `device offline` / `unauthorized` 这类英文错误翻译成中文，用户看得懂。
"""

from __future__ import annotations

import os
import shutil
import subprocess
import threading
from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Optional

from app.config import bundled_adb_dir

# adb 已知安装位置（按优先级探测）。
KNOWN_ADB_PATHS = [
    r"E:/AndroidDev/SDK/platform-tools/adb.exe",
    r"C:/Android/SDK/platform-tools/adb.exe",
    r"C:/platform-tools/adb.exe",
]

# Windows 下隐藏子进程黑框。
_CREATE_NO_WINDOW = 0x08000000


class AdbError(Exception):
    """adb 调用相关的统一异常。"""


class AdbNotFoundError(AdbError):
    """找不到 adb 可执行文件。"""


@dataclass
class Device:
    """一台已连接设备。"""

    serial: str
    state: str                      # device / offline / unauthorized
    model: str = ""

    @property
    def label(self) -> str:
        """给界面用的展示名：型号（序列号）。"""
        name = self.model or "未知机型"
        return f"{name}（{self.serial}）"

    @property
    def state_cn(self) -> str:
        return _STATE_CN.get(self.state, self.state)


_STATE_CN = {
    "device": "在线",
    "offline": "离线",
    "unauthorized": "未授权",
    "no permissions": "无权限",
    "unknown": "未知",
}


@dataclass
class RemoteFile:
    """手机端的一个文件条目。"""

    remote_path: str                # /sdcard/Documents/理砚/daily/xxx.md
    rel_path: str                   # daily/xxx.md（相对 remote_dir）
    size: int = 0
    mtime: int = 0                  # epoch 秒

    @property
    def name(self) -> str:
        return os.path.basename(self.rel_path)

    @property
    def ext(self) -> str:
        return Path(self.rel_path).suffix.lower()


class AdbClient:
    """adb 命令客户端。"""

    def __init__(self, explicit_path: Optional[str] = None) -> None:
        self._lock = threading.Lock()
        self.adb_path: str = self._resolve_adb(explicit_path)

    # ---------------------------------------------------------------
    # 定位 adb
    # ---------------------------------------------------------------
    @staticmethod
    def _resolve_adb(explicit_path: Optional[str]) -> str:
        """按序探测 adb：显式指定 → 已知路径 → PATH → 程序目录 adb/。"""
        candidates: List[str] = []
        if explicit_path:
            candidates.append(explicit_path)
        candidates.extend(KNOWN_ADB_PATHS)

        for cand in candidates:
            if cand and Path(cand).is_file():
                return str(Path(cand))

        # PATH 里找
        found = shutil.which("adb")
        if found:
            return found

        # 程序目录内的 adb/adb.exe
        local = bundled_adb_dir() / "adb.exe"
        if local.is_file():
            return str(local)

        raise AdbNotFoundError(
            "未找到 adb。请确认已安装 Android SDK 平台工具，"
            "或把 adb.exe 放到程序目录下的 adb/ 文件夹里。"
        )

    # ---------------------------------------------------------------
    # 底层执行
    # ---------------------------------------------------------------
    def _run(self, args: List[str], timeout: int = 25) -> subprocess.CompletedProcess:
        """执行一条 adb 命令，返回 CompletedProcess（不抛 CalledProcessError）。"""
        cmd = [self.adb_path, *args]
        kwargs = {
            "capture_output": True,
            "text": True,
            "encoding": "utf-8",
            "errors": "replace",
            "timeout": timeout,
        }
        if os.name == "nt":
            kwargs["creationflags"] = _CREATE_NO_WINDOW
        with self._lock:
            try:
                return subprocess.run(cmd, **kwargs)  # type: ignore[arg-type]
            except subprocess.TimeoutExpired as exc:
                raise AdbError(f"adb 命令超时（{timeout}s）：{' '.join(args)}") from exc

    def _require_ok(self, proc: subprocess.CompletedProcess, action: str) -> str:
        """把非零返回 / 常见错误翻译成中文异常。"""
        out = (proc.stdout or "") + (proc.stderr or "")
        if proc.returncode != 0:
            raise AdbError(_friendly_error(out, action))
        return proc.stdout or ""

    # ---------------------------------------------------------------
    # 业务接口
    # ---------------------------------------------------------------
    def devices(self) -> List[Device]:
        """列出 adb 识别的设备（含未授权/离线）。"""
        proc = self._run(["devices", "-l"])
        self._require_ok(proc, "列出设备")
        result: List[Device] = []
        for raw in (proc.stdout or "").splitlines():
            line = raw.strip()
            if not line or line.startswith("List of devices") or line.startswith("*"):
                continue
            parts = line.split()
            if len(parts) < 2:
                continue
            serial, state = parts[0], parts[1]
            model = ""
            for token in parts[2:]:
                if token.startswith("model:"):
                    model = token[len("model:"):].replace("_", " ")
            # 未授权设备读不到 model，补一次查询（失败就留空）。
            if not model and state == "device":
                model = self.device_model(serial)
            result.append(Device(serial=serial, state=state, model=model))
        return result

    def device_model(self, serial: str) -> str:
        """读取设备型号（ro.product.model）。失败返回空串。"""
        try:
            out = self.shell(serial, "getprop ro.product.model", timeout=10)
            return out.strip().splitlines()[0].strip() if out.strip() else ""
        except AdbError:
            return ""

    def shell(self, serial: str, command: str, timeout: int = 25) -> str:
        """在设备上执行 shell 命令，返回 stdout。"""
        proc = self._run(["-s", serial, "shell", command], timeout=timeout)
        return self._require_ok(proc, "执行 shell 命令")

    def pull(self, serial: str, remote: str, local: Path, timeout: int = 120) -> None:
        """把单个文件从设备拉到本地路径。"""
        local.parent.mkdir(parents=True, exist_ok=True)
        proc = self._run(["-s", serial, "pull", remote, str(local)], timeout=timeout)
        self._require_ok(proc, f"抓取 {remote}")

    def list_files(self, serial: str, remote_dir: str) -> List[RemoteFile]:
        """递归枚举目录下全部文件（含大小、修改时间）。

        用 `find -type f -exec stat -c '%s|%Y|%n' {} +`：一次往返拿到全部元信息，
        比自己 for 循环逐文件 stat 快一个数量级。分隔符用 `|`——
        文件名里几乎不会出现它（出现也只是解析错一格，不会崩）。
        """
        cmd = (
            f"find '{remote_dir.rstrip('/')}' -type f "
            f"-exec stat -c '%s|%Y|%n' {{}} +"
        )
        out = self.shell(serial, cmd, timeout=40)
        base = remote_dir.rstrip("/") + "/"
        files: List[RemoteFile] = []
        for raw in out.splitlines():
            line = raw.strip()
            if not line or "|" not in line:
                continue
            parts = line.split("|", 2)
            if len(parts) != 3:
                continue
            size_s, mtime_s, path = parts
            try:
                size = int(size_s)
                mtime = int(mtime_s)
            except ValueError:
                continue
            rel = path[len(base):] if path.startswith(base) else os.path.basename(path)
            files.append(RemoteFile(remote_path=path, rel_path=rel, size=size, mtime=mtime))
        files.sort(key=lambda f: f.rel_path)
        return files

    def remote_dir_exists(self, serial: str, remote_dir: str) -> bool:
        """判断手机上的目标目录是否存在。"""
        try:
            out = self.shell(serial, f"[ -d '{remote_dir}' ] && echo YES || echo NO", timeout=10)
            return "YES" in out
        except AdbError:
            return False


def _friendly_error(text: str, action: str) -> str:
    """把 adb 的英文报错翻译成中文友好提示。"""
    t = text.lower()
    if "unauthorized" in t:
        return "设备未授权。请在手机上点击「允许 USB 调试」后重试。"
    if "device offline" in t or "offline" in t:
        return "设备处于离线状态。请重新插拔数据线或重启 adb 后重试。"
    if "no such file or directory" in t or "not found" in t:
        return "目标文件或目录不存在。请确认手机 App 里已完成一次「打包为 zip」。"
    if "more than one device" in t:
        return "检测到多台设备，请先选择要连接的设备。"
    if "no devices" in t or "device not found" in t:
        return "没有找到已连接的设备。请用数据线连接手机并开启 USB 调试。"
    if "permission denied" in t:
        return "权限不足，无法访问该路径。"
    if "connection reset" in t or "closed" in t:
        return "与设备的连接中断，请重新插拔数据线后重试。"
    return f"{action}失败：{text.strip() or '未知错误'}"
