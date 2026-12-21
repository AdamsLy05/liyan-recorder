# ============================================================
#  理砚数据工坊 · Liyan Desktop Studio
#  作者：李炎（AdamsLy）  ·  原创作品，保留署名权
#  未经许可禁止以任何形式复制、转载或用于声称原创
# ============================================================
"""页面 2 · 抓取中心。"""

from __future__ import annotations

import os
import subprocess
from pathlib import Path
from typing import List

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QAbstractItemView,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
)

from app.config import grab_root
from app.grabber import CATEGORY_BADGE, GrabResult, RemoteEntry, human_size, human_time, make_session_dir
from app.state import AppState
from app.ui.pages.base import BasePage
from app.ui.theme import Palette
from app.ui.widgets import Card, GhostButton, GradientButton, SmoothProgressBar, make_label
from app.ui.workers import GrabWorker, ScanWorker


class GrabPage(BasePage):
    """抓取中心：扫描 → 勾选 → 抓取。"""

    def __init__(self, state: AppState, palette: Palette) -> None:
        super().__init__(
            state, palette,
            title="抓取中心",
            desc="扫描手机 /sdcard/Documents/理砚/ 下的全部文件，按类型分类保存到本地。",
        )
        self._entries: List[RemoteEntry] = []
        self._scan_worker: ScanWorker | None = None
        self._grab_worker: GrabWorker | None = None
        self._session: Path | None = None

        # ---- 提示条 ----
        hint = QLabel(
            "建议先在手机 App 里点一次「打包为 zip」，可拿到含图的最新备份"
            "（zip 里包含 backup.json、每日 md、图片与汇总表）。"
        )
        hint.setObjectName("hint")
        hint.setWordWrap(True)
        self.content().addWidget(hint)

        # ---- 工具条 ----
        card = Card(padding=14)
        bar = QHBoxLayout()
        self.btn_scan = GradientButton("扫描", palette, height=36)
        self.btn_scan.clicked.connect(self.scan)
        bar.addWidget(self.btn_scan)
        self.lbl_count = make_label("尚未扫描。", "hint")
        bar.addWidget(self.lbl_count, 1)
        self.btn_all = GhostButton("全选")
        self.btn_all.clicked.connect(lambda: self._set_all(True))
        self.btn_invert = GhostButton("反选")
        self.btn_invert.clicked.connect(self._invert)
        bar.addWidget(self.btn_all)
        bar.addWidget(self.btn_invert)
        card.body().addLayout(bar)
        self.content().addWidget(card)

        # ---- 文件表 ----
        self.table = QTableWidget(0, 5)
        self.table.setHorizontalHeaderLabels(["选择", "文件名", "类型", "大小", "修改时间"])
        self.table.verticalHeader().setVisible(False)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setAlternatingRowColors(False)
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Fixed)
        header.resizeSection(0, 56)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        for col in (2, 3, 4):
            header.setSectionResizeMode(col, QHeaderView.ResizeMode.ResizeToContents)
        self.table.setMinimumHeight(240)
        self.content().addWidget(self.table, 1)

        # ---- 进度区 ----
        prog = Card(padding=14)
        self.progress = SmoothProgressBar()
        prog.body().addWidget(self.progress)
        row = QHBoxLayout()
        self.lbl_current = make_label("—", "hint")
        self.lbl_current.setWordWrap(True)
        row.addWidget(self.lbl_current, 1)
        self.lbl_counter = make_label("0 / 0", "hint")
        row.addWidget(self.lbl_counter)
        prog.body().addLayout(row)
        self.content().addWidget(prog)

        # ---- 主操作 ----
        actions = QHBoxLayout()
        self.btn_grab_all = GradientButton("一键全部抓取", palette)
        self.btn_grab_all.clicked.connect(lambda: self.start_grab(all_files=True))
        actions.addWidget(self.btn_grab_all)
        self.btn_grab_sel = GradientButton("抓取选中", palette)
        self.btn_grab_sel.clicked.connect(lambda: self.start_grab(all_files=False))
        actions.addWidget(self.btn_grab_sel)
        actions.addStretch(1)
        self.btn_open = GhostButton("打开文件夹")
        self.btn_open.clicked.connect(self.open_folder)
        self.btn_open.setEnabled(False)
        actions.addWidget(self.btn_open)
        self.content().addLayout(actions)

        self._update_buttons()

    # ------------------------------------------------------------------
    def on_show(self) -> None:
        self._update_buttons()

    def _update_buttons(self) -> None:
        connected = self.state.device is not None
        has_data = len(self._entries) > 0
        self.btn_scan.setEnabled(connected and self._grab_worker is None)
        self.btn_grab_all.setEnabled(connected and has_data and self._grab_worker is None)
        self.btn_grab_sel.setEnabled(connected and has_data and self._grab_worker is None)

    def _set_busy(self, busy: bool) -> None:
        self.btn_scan.setEnabled(not busy and self.state.device is not None)
        self.btn_all.setEnabled(not busy)
        self.btn_invert.setEnabled(not busy)
        if busy:
            self.btn_grab_all.setEnabled(False)
            self.btn_grab_sel.setEnabled(False)
        else:
            self._update_buttons()

    # ------------------------------------------------------------------
    def scan(self) -> None:
        if self.state.device is None:
            self.lbl_count.setText("请先在「连接设备」页连接手机。")
            return
        self.lbl_count.setText("正在扫描…")
        self._set_busy(True)
        self._scan_worker = ScanWorker(
            self.state.ensure_adb(), self.state.device.serial, self.state.remote_dir()
        )
        self._scan_worker.done.connect(self._on_scan_done)
        self._scan_worker.error.connect(self._on_scan_error)
        self._scan_worker.start()

    def _on_scan_done(self, entries: object) -> None:
        self._set_busy(False)
        self._entries = list(entries)  # type: ignore[arg-type]
        self.state.entries = self._entries
        self._fill_table()
        self.state.scan_changed.emit()

    def _on_scan_error(self, message: str) -> None:
        self._set_busy(False)
        self.lbl_count.setText(f"扫描失败：{message}")

    def _fill_table(self) -> None:
        self.table.setRowCount(0)
        for entry in self._entries:
            row = self.table.rowCount()
            self.table.insertRow(row)
            chk = QTableWidgetItem()
            chk.setFlags(Qt.ItemFlag.ItemIsUserCheckable | Qt.ItemFlag.ItemIsEnabled)
            chk.setCheckState(Qt.CheckState.Unchecked)
            self.table.setItem(row, 0, chk)

            name = QTableWidgetItem(entry.name)
            name.setToolTip(entry.rel_path)
            self.table.setItem(row, 1, name)

            badge = QTableWidgetItem(CATEGORY_BADGE.get(entry.category, entry.category))
            badge.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.table.setItem(row, 2, badge)

            size = QTableWidgetItem(human_size(entry.file.size))
            size.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            self.table.setItem(row, 3, size)

            self.table.setItem(row, 4, QTableWidgetItem(human_time(entry.file.mtime)))

        total = len(self._entries)
        self.lbl_count.setText(f"共 {total} 个文件。" if total else "目录为空（可能手机 App 里还没有导出数据）。")

    def _set_all(self, checked: bool) -> None:
        state = Qt.CheckState.Checked if checked else Qt.CheckState.Unchecked
        for row in range(self.table.rowCount()):
            self.table.item(row, 0).setCheckState(state)

    def _invert(self) -> None:
        for row in range(self.table.rowCount()):
            item = self.table.item(row, 0)
            item.setCheckState(
                Qt.CheckState.Unchecked if item.checkState() == Qt.CheckState.Checked
                else Qt.CheckState.Checked
            )

    def _selected_entries(self) -> List[RemoteEntry]:
        picked: List[RemoteEntry] = []
        for row in range(self.table.rowCount()):
            if self.table.item(row, 0).checkState() == Qt.CheckState.Checked:
                if row < len(self._entries):
                    picked.append(self._entries[row])
        return picked

    # ------------------------------------------------------------------
    def start_grab(self, all_files: bool) -> None:
        if self.state.device is None:
            self.lbl_current.setText("请先连接手机。")
            return
        targets = self._entries if all_files else self._selected_entries()
        if not targets:
            self.lbl_current.setText("没有可抓取的文件。")
            return

        self._session = make_session_dir(grab_root())
        self.progress.setValue(0)
        self.progress.setFormat("0%")
        self.lbl_current.setText("开始抓取…")
        self.lbl_counter.setText(f"0 / {len(targets)}")
        self.btn_open.setEnabled(False)
        self._set_busy(True)

        self._grab_worker = GrabWorker(
            self.state.ensure_adb(), self.state.device.serial, targets, self._session
        )
        self._grab_worker.progress.connect(self._on_grab_progress)
        self._grab_worker.done.connect(self._on_grab_done)
        self._grab_worker.error.connect(self._on_grab_error)
        self._grab_worker.start()

    def _on_grab_progress(self, done: int, total: int, name: str) -> None:
        pct = int(done / total * 100) if total else 0
        self.progress.set_smooth(pct)
        self.progress.setFormat(f"{pct}%")
        self.lbl_current.setText(f"当前：{name}")
        self.lbl_counter.setText(f"{done} / {total}")

    def _on_grab_done(self, results: object, session: object) -> None:
        self._set_busy(False)
        self.progress.set_smooth(100)
        self.progress.setFormat("100%")
        res_list: List[GrabResult] = list(results)  # type: ignore[arg-type]
        ok = sum(1 for r in res_list if r.ok)
        fail = len(res_list) - ok
        self._session = Path(session)  # type: ignore[arg-type]
        self.state.session_dir = self._session
        self.lbl_current.setText(
            f"完成：成功 {ok} 个" + (f"，失败 {fail} 个" if fail else "") + f"  →  {self._session}"
        )
        self.lbl_counter.setText(f"{len(res_list)} / {len(res_list)}")
        self.btn_open.setEnabled(True)
        self.state.grab_completed.emit(self._session)

    def _on_grab_error(self, message: str) -> None:
        self._set_busy(False)
        self.lbl_current.setText(f"抓取失败：{message}")

    # ------------------------------------------------------------------
    def open_folder(self) -> None:
        target = self._session or grab_root()
        if not target.exists():
            return
        try:
            if os.name == "nt":
                os.startfile(str(target))  # type: ignore[attr-defined]
            else:
                subprocess.Popen(["xdg-open", str(target)])
        except Exception:  # noqa: BLE001
            pass

    def apply_palette(self, palette: Palette) -> None:
        super().apply_palette(palette)
        self.btn_scan.set_palette(palette)
        self.btn_grab_all.set_palette(palette)
        self.btn_grab_sel.set_palette(palette)
