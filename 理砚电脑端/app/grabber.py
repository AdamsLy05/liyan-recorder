# ============================================================
#  理砚数据工坊 · Liyan Desktop Studio
#  作者：李炎（AdamsLy）  ·  原创作品，保留署名权
#  未经许可禁止以任何形式复制、转载或用于声称原创
# ============================================================
"""抓取中心：扫描手机目录 + 按类型分类落盘。

为什么保留原始相对路径：下游的「本地统计」要解析 `记录文档/daily/*.md`，
报告素材也依赖 daily 子目录结构。如果抓取时把文件拍平，分类目录就丢了层级，
统计页再也找不到记录。所以落盘时保留 rel_path。
"""

from __future__ import annotations

import datetime as _dt
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Dict, List, Optional

from app.adb_client import AdbClient, RemoteFile

# 类型分类规则：扩展名 → 分类目录名。顺序无关，靠后缀精确匹配。
CATEGORY_BY_EXT: Dict[str, str] = {
    ".md": "记录文档",
    ".zip": "备份包",
    ".csv": "数据文件",
    ".json": "数据文件",
    ".txt": "日志",
    ".log": "日志",
    ".png": "图片",
    ".jpg": "图片",
    ".jpeg": "图片",
    ".webp": "图片",
}

# 分类目录的固定展示顺序（供界面排序使用）。
CATEGORY_ORDER = ["记录文档", "备份包", "数据文件", "日志", "图片", "其他"]

# 类型徽标：分类 → 界面短标签。
CATEGORY_BADGE = {
    "记录文档": "MD",
    "备份包": "ZIP",
    "数据文件": "CSV/JSON",
    "日志": "LOG",
    "图片": "IMG",
    "其他": "FILE",
}


def categorize(rel_path: str) -> str:
    """根据文件扩展名返回分类目录名；未命中归入「其他」。"""
    ext = Path(rel_path).suffix.lower()
    return CATEGORY_BY_EXT.get(ext, "其他")


@dataclass
class RemoteEntry:
    """界面列表用的一行：远程文件 + 分类。"""

    file: RemoteFile
    category: str

    @property
    def name(self) -> str:
        return self.file.name

    @property
    def rel_path(self) -> str:
        return self.file.rel_path


@dataclass
class GrabResult:
    """单个文件的抓取结果。"""

    entry: RemoteEntry
    local_path: Path
    ok: bool
    message: str = ""


def scan(adb: AdbClient, serial: str, remote_dir: str) -> List[RemoteEntry]:
    """扫描远端目录，返回带分类的条目列表。"""
    files = adb.list_files(serial, remote_dir)
    return [RemoteEntry(file=f, category=categorize(f.rel_path)) for f in files]


def make_session_dir(root: Path) -> Path:
    """创建一次抓取的会话目录：<root>/<yyyyMMdd-HHmmss>/。

    同一秒内连续抓两次会撞名，这里向后追加序号避免覆盖上一次的结果。
    """
    ts = _dt.datetime.now().strftime("%Y%m%d-%H%M%S")
    dest = root / ts
    seq = 2
    while dest.exists():
        dest = root / f"{ts}-{seq}"
        seq += 1
    dest.mkdir(parents=True, exist_ok=True)
    return dest


ProgressCb = Callable[[int, int, str], None]


def grab(
    adb: AdbClient,
    serial: str,
    entries: List[RemoteEntry],
    session_dir: Path,
    on_progress: Optional[ProgressCb] = None,
) -> List[GrabResult]:
    """按分类抓取给定条目到 session_dir。

    落点：session_dir/<分类>/<原始相对路径>，例如
      session_dir/记录文档/daily/2026-10-12.md
    """
    results: List[GrabResult] = []
    total = len(entries)
    for idx, entry in enumerate(entries, start=1):
        local = session_dir / entry.category / entry.rel_path
        ok = True
        msg = ""
        try:
            adb.pull(serial, entry.file.remote_path, local)
        except Exception as exc:  # noqa: BLE001 - 单个失败不该中断整体
            ok = False
            msg = str(exc)
        results.append(GrabResult(entry=entry, local_path=local, ok=ok, message=msg))
        if on_progress is not None:
            on_progress(idx, total, entry.rel_path)
    return results


def human_size(num_bytes: int) -> str:
    """把字节数格式化成人类可读的字符串。"""
    size = float(num_bytes)
    for unit in ("B", "KB", "MB", "GB"):
        if size < 1024.0 or unit == "GB":
            if unit == "B":
                return f"{int(size)} {unit}"
            return f"{size:.1f} {unit}"
        size /= 1024.0
    return f"{size:.1f} GB"


def human_time(epoch_sec: int) -> str:
    """epoch 秒 → 'YYYY-MM-DD HH:MM'；非法值返回 '—'。"""
    if not epoch_sec:
        return "—"
    try:
        return _dt.datetime.fromtimestamp(epoch_sec).strftime("%Y-%m-%d %H:%M")
    except (OverflowError, OSError, ValueError):
        return "—"
