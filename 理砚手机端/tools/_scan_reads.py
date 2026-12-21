#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""扫描 transcript：找 i18n 抽取首次运行(T_RUN1)之前、对 ui/*.kt 的完整 Read 结果。
输出每个文件最后一次完整读取的（时间, 行号, 长度），供原文恢复判断覆盖面。"""
import json
import re
import pathlib

PATH = pathlib.Path(r"C:\Users\DongYD\.workbuddy\projects\c-Users-DongYD-Desktop-理砚开发\79b525f5-916d-45d1-88ff-9807b27ebb2b.jsonl")
T_RUN1 = 1792511210387
PAT = re.compile(r"ui[/\\](?:pages[/\\])?([A-Za-z]+\.kt)")

found = {}
with open(PATH, encoding="utf-8") as f:
    for n, line in enumerate(f):
        try:
            d = json.loads(line)
        except Exception:
            continue
        if d.get("timestamp", 0) >= T_RUN1:
            continue
        if d.get("name") != "Read":
            continue
        out = d.get("output")
        txt = out.get("text", "") if isinstance(out, dict) else ""
        if len(txt) < 3000:
            continue
        m = PAT.search(txt[:300])
        if m:
            fn = m.group(0).replace("\\", "/")
            ts = d.get("timestamp")
            if fn not in found or found[fn][0] < ts:
                found[fn] = (ts, n, len(txt))

for k, v in sorted(found.items()):
    print(f"{k}  ts={v[0]}  jsonl_line={v[1]}  len={v[2]}")
