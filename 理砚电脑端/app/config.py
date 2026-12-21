# ============================================================
#  理砚数据工坊 · Liyan Desktop Studio
#  作者：李炎（AdamsLy）  ·  原创作品，保留署名权
#  未经许可禁止以任何形式复制、转载或用于声称原创
# ============================================================
"""配置与路径管理。

为什么单独抽一层：整个程序里"路径从哪来"这件事散落在 grabber、report、
UI 三处，如果各处都用相对路径自己拼，打包换目录就会立刻全线崩。
统一在这里回答"我是谁、文件该放哪"，其余模块只依赖这里的函数。
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict

# ---- 应用元信息（署名与标题集中在此，避免各处硬编码）----
APP_NAME = "理砚数据工坊"
APP_SUBTITLE = "Liyan Desktop Studio"
AUTHOR = "李炎（AdamsLy）"

# 默认配置：API Key 留空，不预填。2026-10-15 清除了原内置 Key
# （该 Key 随备份包外泄，已在控制台作废）。首次启动后在「AI 报告」页填写，
# 之后一律以 config.json 为准。
DEFAULT_API_KEY = ""
DEFAULT_BASE_URL = "https://api.deepseek.com/chat/completions"
# 模型名改为当前正式 ID（原 deepseek-chat 是已退役的别名，仅被路由到新模型）。
# 注意：deepseek-flash 的思考模式默认开启，且思考模式下 temperature 会被静默忽略，
# 故 ds_client._payload 里显式关闭了 thinking，以保持"temperature=0.9 防雷同"的既有行为。
DEFAULT_MODEL = "deepseek-flash"

DEFAULT_CONFIG: Dict[str, Any] = {
    "api_key": DEFAULT_API_KEY,
    "base_url": DEFAULT_BASE_URL,
    "model": DEFAULT_MODEL,
    "theme": "night",            # night / day
    "adb_path": "",              # 为空则自动探测
    "remote_dir": "/sdcard/Documents/理砚/",
    "temperature": 0.9,
}


def app_root() -> Path:
    """应用根目录（含 启动.bat 的那一层）。

    config.py 位于 <root>/app/config.py，所以上溯两级即根目录。
    """
    return Path(__file__).resolve().parent.parent


def config_path() -> Path:
    """用户配置文件 config.json 的绝对路径。"""
    return app_root() / "config.json"


def grab_root() -> Path:
    """抓取结果目录：抓取结果/。"""
    return app_root() / "抓取结果"


def report_dir() -> Path:
    """报告记录目录：报告记录/。"""
    return app_root() / "报告记录"


def preview_dir() -> Path:
    """自测预览图目录：_preview/。"""
    return app_root() / "_preview"


def bundled_adb_dir() -> Path:
    """预留的内置 adb 目录：adb/（用户可自行放入 adb.exe）。"""
    return app_root() / "adb"


class Config:
    """配置对象：带默认值回填的读写封装。

    为什么用深合并而不是直接替换：用户升级版本后 config.json 里往往缺少
    新加的键。如果直接拿文件内容当全部配置，缺失的键就会在读取时报 KeyError。
    深合并保证"文件里有的用文件、没有的用默认"。
    """

    def __init__(self, data: Dict[str, Any] | None = None) -> None:
        self._data: Dict[str, Any] = _deep_merge(DEFAULT_CONFIG, data or {})

    # ---- 读写 ----
    @classmethod
    def load(cls) -> "Config":
        path = config_path()
        if not path.exists():
            return cls()
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
            if not isinstance(raw, dict):
                raw = {}
        except (OSError, ValueError):
            # 配置损坏不该让程序起不来，退回默认值即可。
            raw = {}
        return cls(raw)

    def save(self) -> None:
        try:
            config_path().write_text(
                json.dumps(self._data, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
        except OSError:
            # 写不进去（只读目录等）时静默失败，不阻塞主流程。
            pass

    # ---- 访问 ----
    def get(self, key: str, default: Any = None) -> Any:
        return self._data.get(key, DEFAULT_CONFIG.get(key, default))

    def set(self, key: str, value: Any) -> None:
        self._data[key] = value

    def as_dict(self) -> Dict[str, Any]:
        return dict(self._data)


def _deep_merge(base: Dict[str, Any], override: Dict[str, Any]) -> Dict[str, Any]:
    """深合并：override 覆盖 base，嵌套 dict 递归合并。"""
    out = dict(base)
    for key, value in override.items():
        if isinstance(value, dict) and isinstance(out.get(key), dict):
            out[key] = _deep_merge(out[key], value)
        else:
            out[key] = value
    return out
