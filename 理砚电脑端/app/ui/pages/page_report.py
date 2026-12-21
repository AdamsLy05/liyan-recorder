# ============================================================
#  理砚数据工坊 · Liyan Desktop Studio
#  作者：李炎（AdamsLy）  ·  原创作品，保留署名权
#  未经许可禁止以任何形式复制、转载或用于声称原创
# ============================================================
"""页面 4 · AI 分析报告。"""

from __future__ import annotations

import datetime as _dt
from typing import Optional

from PySide6.QtWidgets import (
    QHBoxLayout,
    QLineEdit,
    QTextBrowser,
    QVBoxLayout,
)

from app.config import report_dir
from app.ds_client import DeepSeekClient
from app.report_builder import ReportPlan, decorate_report, random_plan, validate_report
from app.state import AppState
from app.ui import markdown as md
from app.ui.pages.base import BasePage
from app.ui.theme import Palette
from app.ui.widgets import Card, DotPulse, GhostButton, GradientButton, LinkButton, make_label
from app.ui.workers import ReportWorker, TestWorker


class ReportPage(BasePage):
    """AI 报告页：设置 → 生成（流式）→ 导出。"""

    def __init__(self, state: AppState, palette: Palette) -> None:
        super().__init__(
            state, palette,
            title="AI 分析报告",
            desc="基于本地统计与最近逐日数据，调用 DeepSeek 生成结构化分析报告（流式输出）。",
        )
        self._buffer: str = ""
        self._plan: Optional[ReportPlan] = None
        self._final_md: str = ""
        self._worker: Optional[ReportWorker] = None
        self._test_worker: Optional[TestWorker] = None

        # ---- 设置卡 ----
        setcard = Card(padding=14)
        setcard.body().addWidget(make_label("模型设置", "sectionTitle"))
        row1 = QHBoxLayout()
        row1.addWidget(make_label("API Key"))
        self.edit_key = QLineEdit()
        self.edit_key.setEchoMode(QLineEdit.EchoMode.Password)
        self.edit_key.setText(str(self.state.config.get("api_key")))
        self.edit_key.editingFinished.connect(self._save_settings)
        row1.addWidget(self.edit_key, 1)
        self.btn_eye = LinkButton("显示")
        self.btn_eye.clicked.connect(self._toggle_key)
        row1.addWidget(self.btn_eye)
        setcard.body().addLayout(row1)

        row2 = QHBoxLayout()
        row2.addWidget(make_label("模型"))
        self.edit_model = QLineEdit(str(self.state.config.get("model")))
        self.edit_model.editingFinished.connect(self._save_settings)
        row2.addWidget(self.edit_model, 1)
        row2.addWidget(make_label("接口"))
        self.edit_url = QLineEdit(str(self.state.config.get("base_url")))
        self.edit_url.editingFinished.connect(self._save_settings)
        row2.addWidget(self.edit_url, 2)
        setcard.body().addLayout(row2)

        row3 = QHBoxLayout()
        self.btn_test = GhostButton("测试连接")
        self.btn_test.clicked.connect(self.test_connection)
        row3.addWidget(self.btn_test)
        self.lbl_test = make_label("", "hint")
        self.lbl_test.setWordWrap(True)
        row3.addWidget(self.lbl_test, 1)
        setcard.body().addLayout(row3)
        self.content().addWidget(setcard)

        # ---- 生成卡 ----
        gencard = Card(padding=14)
        row4 = QHBoxLayout()
        self.lbl_style = make_label("风格：每次生成随机选择 · 侧重：随机 1~2 个维度", "styleTag")
        self.lbl_style.setWordWrap(True)
        row4.addWidget(self.lbl_style)
        row4.addStretch(1)
        self.dot = DotPulse(palette)
        self.dot.setVisible(False)
        row4.addWidget(self.dot)
        self.btn_generate = GradientButton("生成 AI 分析报告", palette)
        self.btn_generate.clicked.connect(self.generate)
        row4.addWidget(self.btn_generate)
        gencard.body().addLayout(row4)

        row5 = QHBoxLayout()
        self.lbl_status = make_label("准备就绪。", "hint")
        self.lbl_status.setWordWrap(True)
        row5.addWidget(self.lbl_status, 1)
        self.btn_retry = GhostButton("重试")
        self.btn_retry.clicked.connect(self.generate)
        self.btn_retry.setVisible(False)
        row5.addWidget(self.btn_retry)
        self.btn_export = GhostButton("导出报告")
        self.btn_export.clicked.connect(self.export_report)
        self.btn_export.setEnabled(False)
        row5.addWidget(self.btn_export)
        gencard.body().addLayout(row5)
        self.content().addWidget(gencard)

        # ---- 输出区 ----
        self.view = QTextBrowser()
        self.view.setOpenExternalLinks(True)
        self._render_placeholder()
        self.content().addWidget(self.view, 1)

        state.records_changed.connect(self._on_records_changed)

    # ------------------------------------------------------------------
    def on_show(self) -> None:
        if self.state.stats is None:
            self.lbl_status.setText("尚未加载数据。请先到「本地统计」页解析抓取到的记录。")

    def _on_records_changed(self) -> None:
        if self.state.stats is not None and self.state.stats.has_data:
            self.lbl_status.setText("数据已就绪，可以生成报告。")

    # ---- 设置 ----
    def _toggle_key(self) -> None:
        if self.edit_key.echoMode() == QLineEdit.EchoMode.Password:
            self.edit_key.setEchoMode(QLineEdit.EchoMode.Normal)
            self.btn_eye.setText("隐藏")
        else:
            self.edit_key.setEchoMode(QLineEdit.EchoMode.Password)
            self.btn_eye.setText("显示")

    def _save_settings(self) -> None:
        self.state.config.set("api_key", self.edit_key.text().strip())
        self.state.config.set("model", self.edit_model.text().strip() or "deepseek-flash")
        self.state.config.set("base_url", self.edit_url.text().strip())
        self.state.config.save()

    def _client(self) -> DeepSeekClient:
        self._save_settings()
        return DeepSeekClient(
            api_key=str(self.state.config.get("api_key")),
            base_url=str(self.state.config.get("base_url")),
            model=str(self.state.config.get("model")),
        )

    def test_connection(self) -> None:
        self.lbl_test.setText("测试中…")
        self.btn_test.setEnabled(False)
        self._test_worker = TestWorker(self._client())
        self._test_worker.result.connect(self._on_test_result)
        self._test_worker.start()

    def _on_test_result(self, ok: bool, message: str) -> None:
        self.btn_test.setEnabled(True)
        color = self.palette.good if ok else self.palette.bad
        self.lbl_test.setText(message)
        self.lbl_test.setStyleSheet(f"color: {color};")

    # ---- 生成 ----
    def generate(self) -> None:
        if self.state.stats is None or not self.state.stats.has_data:
            self.lbl_status.setText("没有可分析的数据。请先在「本地统计」页解析记录。")
            self.btn_retry.setVisible(False)
            return

        self._save_settings()
        self._plan = random_plan()
        focus_text = "/".join(self._plan.focuses) if self._plan.focuses else "无"
        self.lbl_style.setText(f"风格：{self._plan.style_name} · 侧重：{focus_text}")
        self._buffer = ""
        self._final_md = ""
        self.view.setPlainText("")
        self.btn_generate.setEnabled(False)
        self.btn_export.setEnabled(False)
        self.btn_retry.setVisible(False)
        self.dot.setVisible(True)
        self.lbl_status.setText("正在生成…")
        self.lbl_status.setStyleSheet(f"color: {self.palette.text_dim};")

        temperature = float(self.state.config.get("temperature") or 0.9)
        self._worker = ReportWorker(
            self._client(), self.state.stats, self.state.records, self._plan, temperature
        )
        self._worker.chunk.connect(self._on_chunk)
        self._worker.done.connect(self._on_done)
        self._worker.error.connect(self._on_error)
        self._worker.start()

    def _on_chunk(self, piece: str) -> None:
        self._buffer += piece
        self.view.setPlainText(self._buffer)
        self.view.verticalScrollBar().setValue(self.view.verticalScrollBar().maximum())

    def _on_done(self, full_text: str, plan: object) -> None:
        self.dot.setVisible(False)
        self.btn_generate.setEnabled(True)
        plan_obj: ReportPlan = plan  # type: ignore[assignment]
        self._final_md = decorate_report(plan_obj, full_text)
        ok, missing = validate_report(self._final_md)
        if ok:
            self.lbl_status.setText(f"生成完成（{len(self._final_md)} 字）。")
            self.lbl_status.setStyleSheet(f"color: {self.palette.good};")
        else:
            self.lbl_status.setText("生成完成，但缺少章节：" + "、".join(missing))
            self.lbl_status.setStyleSheet(f"color: {self.palette.warn};")
        self.btn_export.setEnabled(True)
        self._render(self._final_md)

    def _on_error(self, message: str, status: int) -> None:
        self.dot.setVisible(False)
        self.btn_generate.setEnabled(True)
        self.btn_retry.setVisible(True)
        self.lbl_status.setText(message)
        self.lbl_status.setStyleSheet(f"color: {self.palette.bad};")

    # ---- 导出 ----
    def export_report(self) -> None:
        if not self._final_md:
            return
        report_dir().mkdir(parents=True, exist_ok=True)
        ts = _dt.datetime.now().strftime("%Y%m%d-%H%M")
        path = report_dir() / f"报告-{ts}.md"
        try:
            path.write_text(self._final_md, encoding="utf-8")
        except OSError as exc:
            self.lbl_status.setText(f"导出失败：{exc}")
            self.lbl_status.setStyleSheet(f"color: {self.palette.bad};")
            return
        self.state.last_report = path
        self.state.report_ready.emit(path)
        self.lbl_status.setText(f"已导出：{path}")
        self.lbl_status.setStyleSheet(f"color: {self.palette.good};")

    # ---- 渲染 ----
    def _render_placeholder(self) -> None:
        self.view.setPlainText(
            "点击「生成 AI 分析报告」后，报告将在此流式显示。\n\n"
            "报告固定包含七章：数据概览 / 睡眠画像 / 心情与情绪 / 消费画像 / "
            "行为线索 / 本期亮点 / 一条可执行建议。\n"
            "每次生成的风格与侧重会随机变化，避免雷同。"
        )

    def _render(self, markdown_text: str) -> None:
        html = md.to_html(markdown_text)
        doc = md.wrap_document(html, self.palette.text, self.palette.text_dim, self.palette.brand)
        self.view.setHtml(doc)

    def apply_palette(self, palette: Palette) -> None:
        super().apply_palette(palette)
        self.btn_generate.set_palette(palette)
        self.dot.set_palette(palette)
        if self._final_md:
            self._render(self._final_md)
        else:
            self._render_placeholder()
