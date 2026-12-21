# ============================================================
#  理砚数据工坊 · Liyan Desktop Studio
#  作者：李炎（AdamsLy）  ·  原创作品，保留署名权
#  未经许可禁止以任何形式复制、转载或用于声称原创
# ============================================================
"""离屏预览生成：把各页面渲染成 PNG 存到 _preview/。

用法（无头运行，不需要真机、不联网）：
    QT_QPA_PLATFORM=offscreen python app/preview.py

统计页用假数据（在 _preview/_fakedata 下生成一批符合导出格式的 md），
这样即使手机上没有数据也能看到完整视觉效果。
"""

from __future__ import annotations

import datetime as _dt
import os
import sys
from pathlib import Path
from typing import List

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

_ROOT = Path(__file__).resolve().parent.parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from PySide6.QtCore import QEventLoop, QTimer  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from app.adb_client import Device, RemoteFile  # noqa: E402
from app.config import preview_dir, report_dir  # noqa: E402
from app.grabber import RemoteEntry, categorize  # noqa: E402
from app.report_builder import SECTIONS, random_plan, decorate_report  # noqa: E402
from app.state import AppState  # noqa: E402
from app.ui.main_window import MainWindow  # noqa: E402
from app.ui.theme import ensure_fonts  # noqa: E402


def _fake_md(date: str, mood: int, energy: int, sleep: float, expense: float,
             phone: float, mood_word: str, bed: str = "23:30", wake: str = "07:00") -> str:
    return f"""---
date: {date}
mood: {mood}
energy: {energy}
sleep_hours: {sleep}
expense: {expense}
phone_hours: {phone}
tags: [完成, 运动]
---

## 基础状态
- 睡眠：{bed}-{wake}（{sleep} 小时），质量 8/10
- 心情：{mood}/10（{mood_word}）；精力：{energy}/10，最好 上午，最差 下午
- 身体：良好

## 行为流水
### 时间线
08:30 起床，09:30 工作，21:00 阅读
- 完成：完成当日计划
- 拖延：刷手机
- 饮食：三餐规律
- 运动：快走

## 资源与环境
- 消费：日常开销 = {expense} 元
- 手机：{phone} 小时，最多 App：微信
- 客观运动：步数 8000，运动时长 30 分钟
- 睡眠（客观）：{bed} 入睡 / {wake} 醒来
- 互动：与朋友聊天
- 重要信息：—
- 天气：晴

## 情绪与反思
- 最强波动：下午略焦虑
- 重来会改动：早点睡

## 轮换思考题
> 轮换题 · q3：今天最有价值的一件事是什么？
完成了当日计划。
"""


def _make_fake_session(root: Path) -> Path:
    """在 root/_fakedata/记录文档/daily 下生成一批假记录。"""
    session = root / "_fakedata"
    daily = session / "记录文档" / "daily"
    daily.mkdir(parents=True, exist_ok=True)
    words = ["平静", "充实", "疲惫", "愉快", "焦虑", "满足", "紧张", "放松"]
    today = _dt.date.today()
    for i in range(20):
        d = today - _dt.timedelta(days=19 - i)
        mood = 5 + (i % 5)
        energy = 4 + ((i * 2) % 6)
        sleep = round(6.0 + (i % 4) * 0.7, 1)
        expense = round(15 + (i * 7.3) % 120, 1)
        phone = round(2.0 + (i % 5) * 1.1, 1)
        bed = f"{22 + (i % 3)}:{(i * 7) % 60:02d}"
        (daily / f"{d.isoformat()}.md").write_text(
            _fake_md(d.isoformat(), mood, energy, sleep, expense, phone,
                     words[i % len(words)], bed=bed),
            encoding="utf-8",
        )
    return session


def _fake_entries() -> List[RemoteEntry]:
    """构造一批假的抓取条目，供抓取页预览。"""
    names = [
        ("daily/2026-10-12.md", 4096, 1791815667),
        ("daily/2026-10-13.md", 3820, 1791902067),
        ("理砚-backup-2026-10-13.zip", 3_400_000, 1791966764),
        ("summary.csv", 2048, 1791966764),
        ("理砚-feedback.md", 2408, 1791966764),
        ("README.txt", 880, 1791966764),
        ("photos/IMG_0001.jpg", 1_200_000, 1791815667),
        ("photos/IMG_0002.png", 960_000, 1791902067),
    ]
    entries = []
    for rel, size, mtime in names:
        entries.append(RemoteEntry(
            file=RemoteFile(remote_path="/sdcard/Documents/理砚/" + rel,
                            rel_path=rel, size=size, mtime=mtime),
            category=categorize(rel),
        ))
    return entries


def _sample_report() -> str:
    plan = random_plan()
    body = "\n\n".join([
        "## 一、数据概览\n"
        "| 指标 | 数值 |\n| --- | --- |\n| 记录天数 | 20 |\n| 连续天数 | 20 |\n"
        "| 平均心情 | 7.0 |\n| 平均精力 | 6.5 |\n| 平均睡眠 | 7.1 小时 |\n| 总支出 | 1350 元 |",
        "## 二、睡眠画像\n入睡集中在 22:40 前后，时长稳定在 6.5~8 小时。"
        "近 7 天平均 7.2 小时，比前 7 天略增。**结论**：作息稳中有升，可保持。",
        "## 三、心情与情绪\n均值 7.0，波动不大；心情词以「平静」「充实」为主。"
        "**结论**：整体情绪平稳，无明显低谷。",
        "## 四、消费画像\n总额 1350 元，日均 67.5 元；TOP3 消费日集中在周末。"
        "**结论**：支出节奏规律，周末略高属正常。",
        "## 五、行为线索\n- 手机：平均 3.4 小时，与精力负相关。\n"
        "- 运动：有记录的 12 天精力普遍偏高。\n- 拖延：多出现在手机时长 > 4 小时的日子。",
        "## 六、本期亮点\n1. 10-14 睡眠 7.5 小时、心情 8 分，为区间高点。\n"
        "2. 连续 20 天记录，坚持度很高。\n3. 运动日的平均精力 7.2，高于整体 6.5。",
        "## 七、一条可执行建议\n今天把睡前 30 分钟的手机放到客厅充电，看看入睡时间能否再提前 15 分钟。",
    ])
    return decorate_report(plan, body)


def main() -> int:
    """生成全部预览图。"""
    app = QApplication(sys.argv)
    ensure_fonts()
    out = preview_dir()
    out.mkdir(parents=True, exist_ok=True)

    state = AppState()
    state.auto_probe = False          # 预览不触发真实 adb 探测
    state.session_dir = _make_fake_session(out)

    win = MainWindow(state)
    win.resize(1180, 760)
    win.show()
    for _ in range(6):
        app.processEvents()

    def wait(ms: int) -> None:
        """真实等待：让动画（数字滚动、呼吸灯）真正走完。"""
        loop = QEventLoop()
        QTimer.singleShot(ms, loop.quit)
        loop.exec()

    def shot(idx: int, filename: str) -> None:
        win.nav.set_current(idx, animate=False)
        win.host.set_current(idx, animate=False)
        win.pages[idx].on_show()
        app.processEvents()
        wait(850)  # 覆盖 600ms 数字滚动 + 余量
        path = out / filename
        win.grab().save(str(path))
        print(f"  预览已保存：{path}")

    # 1) 连接页：注入一台假设备，展示"已连接"状态
    connect = win.pages[0]
    connect._devices = [Device(serial="10CG910FYQ0030Y", state="device", model="iQOO V2551A")]
    connect.list.clear()
    from PySide6.QtWidgets import QListWidgetItem
    from PySide6.QtCore import Qt
    item = QListWidgetItem("iQOO V2551A（10CG910FYQ0030Y）   ·   在线")
    item.setData(Qt.ItemDataRole.UserRole, "10CG910FYQ0030Y")
    connect.list.addItem(item)
    connect.list.setCurrentRow(0)
    connect.lbl_adb.setText("E:/AndroidDev/SDK/platform-tools/adb.exe")
    connect.btn_connect.setEnabled(True)
    connect.light.set_state(connect.palette.good, breathing=False)
    connect._set_status("已连接：iQOO V2551A（10CG910FYQ0030Y）", connect.palette.good)
    shot(0, "01-连接页.png")

    # 2) 抓取页：注入假条目并填表
    grab = win.pages[1]
    grab._entries = _fake_entries()
    grab._fill_table()
    grab.table.item(0, 0).setCheckState(Qt.CheckState.Checked)
    grab.table.item(1, 0).setCheckState(Qt.CheckState.Checked)
    grab.progress.set_smooth(62)
    grab.lbl_current.setText("当前：photos/IMG_0001.jpg")
    grab.lbl_counter.setText("5 / 8")
    shot(1, "02-抓取页.png")

    # 3) 统计页：解析假数据
    stats_page = win.pages[2]
    stats_page.recompute()
    shot(2, "03-统计页.png")

    # 4) 报告页：注入示例报告
    report = win.pages[3]
    report._final_md = _sample_report()
    report._render(report._final_md)
    report.lbl_style.setText("风格：观察者笔记·冷静克制 · 侧重：睡眠/精力")
    report.lbl_status.setText("生成完成（示例）。")
    report.btn_export.setEnabled(True)
    shot(3, "04-报告页.png")

    # 5) 历史页：临时写两份示例报告，抓完即删
    folder = report_dir()
    folder.mkdir(parents=True, exist_ok=True)
    created = []
    try:
        for tag in ("样例A", "样例B"):
            p = folder / f"报告-20261014-{1000 + len(created)}.md"
            p.write_text(_sample_report(), encoding="utf-8")
            created.append(p)
        shot(4, "05-历史页.png")
    finally:
        for p in created:
            try:
                p.unlink()
            except OSError:
                pass

    print(f"全部预览已生成到：{out}")

    # 附：切到日主题再抓一张，验证主题切换
    win.state.config.set("theme", "day")
    win.apply_theme()
    win.nav.set_current(2, animate=False)
    win.host.set_current(2, animate=False)
    app.processEvents()
    wait(700)
    day_path = out / "06-日主题-统计页.png"
    win.grab().save(str(day_path))
    print(f"  预览已保存：{day_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
