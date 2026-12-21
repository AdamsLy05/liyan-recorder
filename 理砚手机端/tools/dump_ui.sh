#!/bin/bash
# dump_ui.sh —— 一次性抓取真机 UI 层级并解析
#
# 为什么要有这个脚本：uiautomator dump 写到设备，再 exec-out 拉回来，
# 很容易漏掉「拉到本地」这一步，导致后续分析看的是上一次的旧文件
# （2026-10-13 真机验证时反复踩）。统一入口，保证「抓取 + 保存 + 解析」三步原子完成。
#
# 用法：bash tools/dump_ui.sh [输出文件] [--all]
#   默认只打印：有文字的节点 + 可点击节点（含长按）
#   --all 打印全部节点（调试用）
OUT="${1:-C:/Users/DongYD/Desktop/LiYan/截图/verify1013/ui.xml}"
MODE="${2:-}"

cd E:/AndroidDev/SDK/platform-tools || exit 1
MSYS_NO_PATHCONV=1 ./adb.exe shell uiautomator dump /sdcard/ui.xml >/dev/null
MSYS_NO_PATHCONV=1 ./adb.exe exec-out cat /sdcard/ui.xml > "$OUT"

C:/Users/DongYD/.workbuddy/binaries/python/envs/default/Scripts/python.exe - "$OUT" "$MODE" <<'PYEOF'
import sys, re

path = sys.argv[1]
mode = sys.argv[2] if len(sys.argv) > 2 else ''
xml = open(path, encoding='utf-8').read()

rows = []
for m in re.finditer(r'<node[^>]*>', xml):
    s = m.group(0)
    b = re.search(r'bounds="\[(-?\d+),(-?\d+)\]\[(-?\d+),(-?\d+)\]"', s)
    if not b:
        continue
    x1, y1, x2, y2 = (int(b.group(i)) for i in range(1, 5))
    t = re.search(r'text="([^"]*)"', s)
    ck = re.search(r'clickable="(\w+)"', s)
    lc = re.search(r'long-clickable="(\w+)"', s)
    pk = re.search(r'package="([^"]*)"', s)
    text = t.group(1) if t else ''
    click = ck.group(1) == 'true' if ck else False
    longc = lc.group(1) == 'true' if lc else False
    pkg = pk.group(1) if pk else ''
    if mode != '--all' and not (text.strip() or click):
        continue
    tag = 'C' if click else ' '
    tag += 'L' if longc else ' '
    print(f'[{x1:>4},{y1:>4}][{x2:>4},{y2:>4}] {tag} {pkg:<18} {text!r}')
PYEOF
