#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""从 file-history 备份恢复 ui/*.kt 到 i18n 抽取器首次运行之前的状态。

背景：v1 抽取器（按行版）首轮运行改写了全部 ui 文件（key 全局累计序号），
随后第二轮把 strings_generated.xml 覆盖成 0 条 —— 原文中文字面量从此只存在于
备份里。栈式版给"漏网"字面量按文件续号，与 v1 的 key 混在同一批文件里，
编号内容两套对不上。最干净的修法：**全部 ui 文件回滚到抽取前**，再用修好的
栈式抽取器一次性重做，保证 key 与 XML 同源。

恢复规则：每个 ui/*.kt 取 backupTime < T_run1（v1 首轮运行时刻）的最新备份。
只在 T_run1 之后才有备份的文件（说明 v1 没碰过、只有栈式版碰过），取
backupTime < T_stack（栈式运行时刻）的最新备份。
恢复到 _i18n_restore/ 暂存区，不直接覆盖工程 —— 先人工抽查再落位。
"""

import json
import pathlib
import shutil

PROJ = pathlib.Path(r"C:\Users\DongYD\.workbuddy\projects\c-Users-DongYD-Desktop-理砚开发")
JSONL = PROJ / "79b525f5-916d-45d1-88ff-9807b27ebb2b.jsonl"
HIST = PROJ.parent / "file-history" / "79b525f5-916d-45d1-88ff-9807b27ebb2b"
ROOT = pathlib.Path(r"C:\Users\DongYD\Desktop\理砚开发")
STAGE = ROOT / "理砚手机端" / "_i18n_restore"

lines = JSONL.read_text(encoding="utf-8").splitlines()

# 1) 找两次抽取运行的时刻
t_run1 = t_stack = None
for line in lines:
    d = json.loads(line)
    if d.get("type") == "function_call_result" and d.get("name") == "Bash":
        txt = (d.get("output") or {}).get("text", "")
        if t_run1 is None and "i18n_todo.md" in txt and "FileNotFoundError" in txt:
            t_run1 = d.get("timestamp")
        if t_stack is None and "新增抽取 251" in txt:
            t_stack = d.get("timestamp")
print(f"T_run1={t_run1}  T_stack={t_stack}")

# 2) 汇总每个文件的备份版本列表
per_file: dict[str, list] = {}
for line in lines:
    if "file-history-snapshot" not in line:
        continue
    d = json.loads(line)
    snap = d.get("snapshot") or {}
    for path, info in (snap.get("trackedFileBackups") or {}).items():
        p = path.replace("\\", "/")
        if not p.startswith("理砚手机端/app/src/main/java/com/myai/daily/ui/"):
            continue
        if not p.endswith(".kt"):
            continue
        entry = {
            "v": info.get("version"),
            "t": info.get("backupTime"),
            "f": info.get("backupFileName"),
            "existed": info.get("existedAtTrack"),
        }
        lst = per_file.setdefault(p, [])
        if not any(e["f"] == entry["f"] for e in lst):
            lst.append(entry)

print(f"tracked ui files: {len(per_file)}")

# 3) 选目标版本并复制到暂存区
STAGE.mkdir(parents=True, exist_ok=True)
restored = skipped = 0
for p, versions in sorted(per_file.items()):
    versions.sort(key=lambda e: e["t"] or 0)
    cutoff = t_run1
    # 该文件是否在 T_run1 之前有任何备份
    if not any((e["t"] or 0) < t_run1 for e in versions):
        cutoff = t_stack
    cands = [e for e in versions if (e["t"] or 0) < cutoff]
    if not cands:
        print(f"!! 无可用备份: {p}")
        skipped += 1
        continue
    best = cands[-1]
    src = HIST / best["f"]
    if not src.exists():
        print(f"!! 备份文件缺失: {src}")
        skipped += 1
        continue
    dst = STAGE / p
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dst)
    restored += 1
    print(f"ok v{best['v']} t={best['t']} {p}")

print(f"\n恢复 {restored} 个，跳过 {skipped} 个 → {STAGE}")
