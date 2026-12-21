# ============================================================
#  理砚数据工坊 · Liyan Desktop Studio
#  作者：李炎（AdamsLy）  ·  原创作品，保留署名权
#  未经许可禁止以任何形式复制、转载或用于声称原创
# ============================================================
"""自测脚本（headless，不联网、不真调 API）。

覆盖：md 解析（含缺字段）、统计计算、文件分类映射、报告结构校验、
报告风格随机不重复。直接运行：

    python app/selftest.py        # 全部通过退出码 0，否则非 0
"""

from __future__ import annotations

import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parent.parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from app import report_builder  # noqa: E402
from app.grabber import categorize, human_size  # noqa: E402
from app.parser_md import parse_markdown  # noqa: E402
from app.report_builder import (  # noqa: E402
    SECTIONS,
    build_messages,
    decorate_report,
    random_plan,
    validate_report,
)
from app.stats import compute_stats  # noqa: E402

# 一份"字段齐全"的样例记录（严格按 MarkdownExporter 的输出样式）。
FULL_MD = """---
date: 2026-10-12
mood: 7
energy: 6
sleep_hours: 7.5
expense: 32.5
phone_hours: 3.5
tags: [完成, 运动]
---

## 基础状态
- 睡眠：23:30-07:00（7.5 小时），质量 8/10
- 心情：7/10（平静）；精力：6/10，最好 上午，最差 下午
- 身体：良好

## 行为流水
### 时间线
09:00 起床 10:00 工作
- 完成：写完了报告
- 拖延：刷手机 1 小时
- 饮食：三餐规律
- 运动：跑步

## 资源与环境
- 消费：早餐 = 12 元
- 手机：3.5 小时，最多 App：微信
- 客观运动：步数 8000，运动时长 30 分钟
- 睡眠（客观）：23:30 入睡 / 07:00 醒来
- 互动：和同事吃饭
- 重要信息：项目上线
- 天气：晴

## 情绪与反思
- 最强波动：下午有点焦虑
- 重来会改动：早点睡

## 轮换思考题
> 轮换题 · q3：今天最有价值的一件事是什么？
写完了报告。
"""

# 一份"大量缺字段"的样例（front matter 里缺省字段被写成 0/空）。
SPARSE_MD = """---
date: 2026-10-13
mood:
energy:
sleep_hours: 0
expense: 0
phone_hours: 0
tags: []
---

## 基础状态
- 睡眠：—，质量 —/10
- 心情：—/10；精力：—/10
- 身体：—

## 行为流水
### 时间线
—

- 完成：—
- 拖延：—
- 饮食：—
- 运动：—

## 资源与环境
- 消费：—
- 手机：— 小时
- 客观运动：步数 —
- 睡眠（客观）：— 入睡 / — 醒来
- 互动：—
- 重要信息：—

## 情绪与反思
- 最强波动：—
- 重来会改动：—

## 思考题
> 轮换题 · q1：今天怎么样？
—
"""


def test_parse_full() -> None:
    rec = parse_markdown(FULL_MD, "2026-10-12.md")
    assert rec is not None, "应能解析出记录"
    assert rec.date == "2026-10-12"
    assert rec.mood == 7 and rec.energy == 6
    assert abs(rec.sleep_hours - 7.5) < 1e-6
    assert abs(rec.expense - 32.5) < 1e-6
    assert abs(rec.phone_hours - 3.5) < 1e-6
    assert rec.sleep_bed == "23:30" and rec.sleep_wake == "07:00"
    assert rec.sleep_quality == 8
    assert rec.mood_word == "平静"
    assert rec.phone_top == "微信"
    assert rec.steps == 8000 and rec.sport_min == 30
    assert rec.done == "写完了报告"
    assert rec.think_answer == "写完了报告。"
    assert "运动" in rec.tags
    print("[PASS] 解析：字段齐全的记录")


def test_parse_sparse() -> None:
    rec = parse_markdown(SPARSE_MD, "2026-10-13.md")
    assert rec is not None
    assert rec.date == "2026-10-13"
    # 缺字段一律 None，不能用 0 冒充
    assert rec.mood is None
    assert rec.energy is None
    assert rec.sleep_hours is None, "sleep_hours=0 应视作缺失"
    assert rec.phone_hours is None, "phone_hours=0 应视作缺失"
    assert rec.expense == 0.0, "支出 0 元是合理值，应保留"
    assert rec.sleep_bed is None
    assert rec.mood_word is None
    assert rec.done is None, "值为 '—' 应视作缺失"
    assert rec.present("mood") is False
    print("[PASS] 解析：缺字段容错（读不到 != 0）")


def test_parse_no_front_matter_date_from_name() -> None:
    text = "# 无 front matter\n- 心情：8/10\n"
    rec = parse_markdown(text, "2026-01-02.md")
    assert rec is not None and rec.date == "2026-01-02"
    print("[PASS] 解析：无 front matter 时从文件名取日期")


def test_stats() -> None:
    recs = [
        parse_markdown(FULL_MD.replace("2026-10-12", f"2026-10-{10+i:02d}"), f"{i}.md")
        for i in range(3)
    ]
    recs = [r for r in recs if r is not None]
    stats = compute_stats(recs)
    assert stats.total_days == 3
    assert stats.current_streak == 3, f"连续天数应为 3，实际 {stats.current_streak}"
    assert stats.avg_mood is not None and abs(stats.avg_mood - 7.0) < 1e-6
    assert stats.total_expense is not None and abs(stats.total_expense - 97.5) < 1e-6
    assert abs(stats.daily_avg_expense - 32.5) < 1e-6
    assert stats.mood_words_top5 and stats.mood_words_top5[0][0] == "平静"
    assert stats.expense_top3 and len(stats.expense_top3) == 3
    assert stats.completeness, "完整度不应为空"
    print("[PASS] 统计：天数/连续/均值/支出/TOP 计算正确")


def test_stats_streak_gap() -> None:
    dates = ["2026-10-01", "2026-10-02", "2026-10-04", "2026-10-05"]
    recs = [parse_markdown(f"---\ndate: {d}\n---\n", f"{d}.md") for d in dates]
    recs = [r for r in recs if r is not None]
    stats = compute_stats(recs)
    assert stats.current_streak == 2, f"有断档，连续应为 2，实际 {stats.current_streak}"
    print("[PASS] 统计：断档后连续天数正确")


def test_categorize() -> None:
    mapping = {
        "daily/2026-10-12.md": "记录文档",
        "理砚-backup-2026-10-13.zip": "备份包",
        "summary.csv": "数据文件",
        "backup.json": "数据文件",
        "README.txt": "日志",
        "app.log": "日志",
        "photos/a.jpg": "图片",
        "photos/b.PNG": "图片",
        "foo.bin": "其他",
        "noext": "其他",
    }
    for name, expected in mapping.items():
        got = categorize(name)
        assert got == expected, f"{name} 应归为 {expected}，实际 {got}"
    print("[PASS] 分类：扩展名 → 分类目录映射正确")


def test_human_size() -> None:
    assert human_size(0) == "0 B"
    assert human_size(2048) == "2.0 KB"
    assert human_size(3 * 1024 * 1024) == "3.0 MB"
    print("[PASS] 工具：大小格式化")


def test_report_structure() -> None:
    good = "# 报告\n" + "\n".join(f"## {s}\n内容\n" for s in SECTIONS)
    ok, missing = validate_report(good)
    assert ok and not missing, f"七章齐全应通过，缺失 {missing}"

    bad = good.replace(f"## {SECTIONS[3]}\n内容\n", "")
    ok2, missing2 = validate_report(bad)
    assert not ok2 and SECTIONS[3] in missing2, "缺一章应判失败"
    print("[PASS] 报告：七章结构校验")


def test_report_randomness() -> None:
    styles = set()
    focus_ok = True
    openers = set()
    for _ in range(200):
        plan = random_plan()
        styles.add(plan.style_key)
        openers.add(plan.opener)
        if not (1 <= len(plan.focuses) <= 2):
            focus_ok = False
        for f in plan.focuses:
            if f not in report_builder.FOCUS_POOL:
                focus_ok = False
    assert len(styles) >= 3, f"风格应有多样性，实际只有 {styles}"
    assert len(openers) >= 2, "开篇句池应有变化"
    assert focus_ok, "侧重维度数量应为 1~2 且来自池内"
    print(f"[PASS] 报告：风格随机不重复（{len(styles)} 种风格 / {len(openers)} 种开篇）")


def test_adb_parsing() -> None:
    """用假的 adb 输出校验 devices / list_files 的解析（无需真机）。"""
    import subprocess

    from app.adb_client import AdbClient

    adb = AdbClient(explicit_path=__file__)  # 任意存在的文件，避免探测失败

    devices_out = (
        "List of devices attached\n"
        "10CG910FYQ0030Y\tdevice product:x model:iQOO_V2551A device:x transport_id:1\n"
        "emulator-5554\toffline\n\n"
    )
    stat_out = (
        "4096|1791815667|/sdcard/Documents/理砚/daily/2026-10-12.md\n"
        "3400000|1791966764|/sdcard/Documents/理砚/理砚-backup-2026-10-13.zip\n"
    )

    def fake_run(args, timeout=25):  # type: ignore[no-untyped-def]
        if args[:1] == ["devices"]:
            return subprocess.CompletedProcess(args, 0, stdout=devices_out, stderr="")
        return subprocess.CompletedProcess(args, 0, stdout=stat_out, stderr="")

    adb._run = fake_run  # type: ignore[assignment]
    devs = adb.devices()
    assert len(devs) == 2, f"应解析出 2 台设备，实际 {len(devs)}"
    assert devs[0].serial == "10CG910FYQ0030Y" and devs[0].state == "device"
    assert devs[0].model == "iQOO V2551A", f"型号解析错误：{devs[0].model!r}"
    assert devs[1].state_cn == "离线"

    files = adb.list_files("10CG910FYQ0030Y", "/sdcard/Documents/理砚/")
    assert len(files) == 2, f"应解析出 2 个文件，实际 {len(files)}"
    by_rel = {f.rel_path: f for f in files}
    assert "daily/2026-10-12.md" in by_rel, f"相对路径解析错误：{list(by_rel)}"
    md = by_rel["daily/2026-10-12.md"]
    assert md.size == 4096 and md.mtime == 1791815667, "大小/时间解析错误"
    print("[PASS] adb：devices / list_files 输出解析")


def test_adb_error_translation() -> None:
    """非零返回 + 英文错误 → 中文异常。"""
    import subprocess

    from app.adb_client import AdbClient, AdbError

    adb = AdbClient(explicit_path=__file__)

    def fake_run(args, timeout=25):  # type: ignore[no-untyped-def]
        return subprocess.CompletedProcess(args, 1, stdout="", stderr="error: device unauthorized.\n")

    adb._run = fake_run  # type: ignore[assignment]
    try:
        adb.devices()
        raise AssertionError("应抛出 AdbError")
    except AdbError as exc:
        assert "未授权" in str(exc), f"错误应被翻译成中文，实际：{exc}"
    print("[PASS] adb：英文错误 → 中文提示")


def test_report_prompt_and_decorate() -> None:
    recs = [parse_markdown(FULL_MD, "a.md")]
    recs = [r for r in recs if r is not None]
    stats = compute_stats(recs)
    plan = random_plan()
    messages = build_messages(stats, recs, plan)
    assert len(messages) == 2 and messages[1]["role"] == "user"
    user = messages[1]["content"]
    for s in SECTIONS:
        assert s in user, f"prompt 应包含章节 {s}"
    assert "记录天数" in user and "统计摘要" in user

    body = "\n".join(f"## {s}\n内容\n" for s in SECTIONS)
    decorated = decorate_report(plan, body)
    assert plan.style_name in decorated
    ok, _ = validate_report(decorated)
    assert ok, "本地拼装后的报告应保持七章齐全"
    print("[PASS] 报告：prompt 组装与本地装饰（含七章）")


ALL_TESTS = [
    test_parse_full,
    test_parse_sparse,
    test_parse_no_front_matter_date_from_name,
    test_stats,
    test_stats_streak_gap,
    test_categorize,
    test_human_size,
    test_report_structure,
    test_report_randomness,
    test_adb_parsing,
    test_adb_error_translation,
    test_report_prompt_and_decorate,
]


def main() -> int:
    """运行全部测试。"""
    print("=" * 56)
    print(" 理砚数据工坊 · 自测")
    print("=" * 56)
    failed = 0
    for test in ALL_TESTS:
        try:
            test()
        except AssertionError as exc:
            failed += 1
            print(f"[FAIL] {test.__name__}: {exc}")
        except Exception as exc:  # noqa: BLE001
            failed += 1
            print(f"[ERROR] {test.__name__}: {exc!r}")
    print("-" * 56)
    if failed:
        print(f"结果：{len(ALL_TESTS) - failed}/{len(ALL_TESTS)} 通过，{failed} 失败")
        return 1
    print(f"结果：全部 {len(ALL_TESTS)} 项通过 ✔")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
