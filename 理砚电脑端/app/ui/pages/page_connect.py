# ============================================================
#  理砚数据工坊 · Liyan Desktop Studio
#  作者：李炎（AdamsLy）  ·  原创作品，保留署名权
#  未经许可禁止以任何形式复制、转载或用于声称原创
# ============================================================
"""页面 1 · 连接设备。"""

from __future__ import annotations

from typing import List, Optional

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QVBoxLayout,
)

from app.adb_client import AdbError, AdbNotFoundError, Device
from app.state import AppState
from app.ui.pages.base import BasePage
from app.ui.theme import Palette
from app.ui.widgets import Card, GhostButton, GradientButton, StatusLight, make_label
from app.ui.workers import DeviceProbeWorker


class ConnectPage(BasePage):
    """连接设备页：探测 adb → 列出设备 → 连接。"""

    def __init__(self, state: AppState, palette: Palette) -> None:
        super().__init__(
            state, palette,
            title="连接设备",
            desc="通过数据线连接手机，开启「USB 调试」后即可读取 理砚 导出的数据。",
        )
        self._devices: List[Device] = []
        self._probe: Optional[DeviceProbeWorker] = None
        # 预览/自动化场景可置 False，避免真实探测覆盖演示数据。
        self.auto_probe = getattr(state, "auto_probe", True)

        card = Card()
        # --- adb 信息行 ---
        top = QHBoxLayout()
        top.addWidget(make_label("adb 位置", "hint"))
        self.lbl_adb = make_label("探测中…")
        self.lbl_adb.setWordWrap(True)
        top.addWidget(self.lbl_adb, 1)
        self.btn_refresh = GhostButton("刷新设备")
        self.btn_refresh.clicked.connect(self.refresh)
        top.addWidget(self.btn_refresh)
        card.body().addLayout(top)

        # --- 设备列表 ---
        self.list = QListWidget()
        self.list.setMinimumHeight(150)
        self.list.itemSelectionChanged.connect(self._on_select)
        self.list.itemDoubleClicked.connect(lambda _: self.connect_device())
        card.body().addWidget(self.list)

        # --- 状态行 ---
        status = QHBoxLayout()
        self.light = StatusLight(palette)
        status.addWidget(self.light)
        self.lbl_status = make_label("尚未连接设备。", "hint")
        self.lbl_status.setWordWrap(True)
        status.addWidget(self.lbl_status, 1)
        self.btn_connect = GradientButton("连接", palette)
        self.btn_connect.clicked.connect(self.connect_device)
        self.btn_connect.setEnabled(False)
        status.addWidget(self.btn_connect)
        card.body().addLayout(status)

        self.content().addWidget(card)

        # --- 引导文案 ---
        self.lbl_guide = QLabel(
            "提示：\n"
            "1. 首次连接请在手机上确认「允许 USB 调试」。\n"
            "2. 连接后建议先在手机 App 里点一次「打包为 zip」，"
            "这样能拿到包含图片的最新备份。\n"
            "3. 若列表为空，请尝试重新插拔数据线或点击「刷新设备」。"
        )
        self.lbl_guide.setObjectName("hint")
        self.lbl_guide.setWordWrap(True)
        self.content().addWidget(self.lbl_guide)
        self.content().addStretch(1)

        # 初始化状态灯（未连接：暗色、不呼吸）
        self.light.set_state(palette.text_dim, breathing=False)

    # ------------------------------------------------------------------
    def on_show(self) -> None:
        # 首次进入自动探测一次（异步线程，不阻塞界面）。
        if self.auto_probe and not self._devices and self.list.count() == 0:
            self.refresh()

    def refresh(self) -> None:
        """后台探测 adb 与设备列表。"""
        if self._probe is not None and self._probe.isRunning():
            return
        self.list.clear()
        self._devices = []
        self.btn_connect.setEnabled(False)
        self.btn_refresh.setEnabled(False)
        self.lbl_adb.setText("探测中…")
        self._set_status("正在探测 adb 与设备…", self.palette.text_dim)
        explicit = str(self.state.config.get("adb_path") or "")
        self._probe = DeviceProbeWorker(explicit)
        self._probe.done.connect(self._on_probe_done)
        self._probe.start()

    def _on_probe_done(self, devices_obj: object, adb_path: str, error: str) -> None:
        """探测线程回调（运行在 UI 线程）。"""
        self.btn_refresh.setEnabled(True)
        if error and not adb_path:
            self.lbl_adb.setText("未找到")
            self._set_status(error, self.palette.bad)
            self.light.set_state(self.palette.text_dim, breathing=False)
            return

        self.lbl_adb.setText(adb_path or "未找到")
        # 缓存 AdbClient，后续扫描 / 抓取直接复用，避免重复探测路径。
        try:
            self.state.ensure_adb()
        except AdbNotFoundError:
            pass

        if error:
            self._set_status(error, self.palette.bad)
            self.light.set_state(self.palette.text_dim, breathing=False)
            return

        devices = [d for d in devices_obj if isinstance(d, Device)]  # type: ignore[union-attr]
        self._devices = devices
        if not devices:
            self._set_status(
                "没有检测到设备。请用数据线连接手机并开启 USB 调试。",
                self.palette.warn,
            )
            self.light.set_state(self.palette.text_dim, breathing=False)
            return

        for dev in devices:
            text = f"{dev.label}   ·   {dev.state_cn}"
            item = QListWidgetItem(text)
            item.setData(Qt.ItemDataRole.UserRole, dev.serial)
            self.list.addItem(item)
        self.list.setCurrentRow(0)
        self._set_status(f"检测到 {len(devices)} 台设备，选择后点击「连接」。", self.palette.text_dim)
        self.light.set_state(self.palette.text_dim, breathing=False)

    def _on_select(self) -> None:
        row = self.list.currentRow()
        if 0 <= row < len(self._devices):
            self.btn_connect.setEnabled(self._devices[row].state == "device")

    def connect_device(self) -> None:
        """连接选中的设备。"""
        row = self.list.currentRow()
        if not (0 <= row < len(self._devices)):
            return
        dev = self._devices[row]
        if dev.state == "unauthorized":
            self._set_status("设备未授权：请在手机上点击「允许 USB 调试」后重试。", self.palette.bad)
            return
        if dev.state != "device":
            self._set_status(f"设备当前状态为「{dev.state_cn}」，无法连接。", self.palette.bad)
            return

        # 补全型号（部分机型在 devices 里读不到 model）。
        if not dev.model:
            try:
                dev.model = self.state.ensure_adb().device_model(dev.serial)
            except AdbError:
                dev.model = ""
            self.list.item(row).setText(f"{dev.label}   ·   {dev.state_cn}")

        self.state.device = dev
        self.light.set_state(self.palette.good, breathing=True)
        self._set_status(f"已连接：{dev.label}", self.palette.good)
        self.state.device_changed.emit()
        # 连接成功后自动前往抓取中心。
        self.state.request_navigate.emit(1)

    # ------------------------------------------------------------------
    def _set_status(self, text: str, color: str) -> None:
        self.lbl_status.setText(text)
        self.lbl_status.setStyleSheet(f"color: {color};")

    def apply_palette(self, palette: Palette) -> None:
        super().apply_palette(palette)
        self.btn_connect.set_palette(palette)
        self.light.set_palette(palette)
