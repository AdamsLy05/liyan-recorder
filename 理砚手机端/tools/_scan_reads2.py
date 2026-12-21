#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""正确扫描 transcript：Read 调用的 file_path 在 arguments（JSON 字符串）里，
结果文本才是文件内容。列出抽取运行前、对 ui/*.kt 的完整读取。"""
import json
import pathlib

PATH = pathlib.Path(r"C:\Users\DongYD\.workbuddy\projects\c-Users-DongYD-Desktop-理砚开发\79b525f5-916d-45d1-88ff-9807b27ebb2b.jsonl")
T_RUN1 = 1792511210387

reads = {}  # callId -> (line_no, file_path)
results = {}  # parentId/callId -> text

with open(PATH, encoding="utf-8") as f:
    for n, line in enumerate(f):
        try:
            d = json.loads(line)
        except Exception:
            continue
        if d.get("type") == "function_call" and d.get("name") == "Read":
            try:
                a = json.loads(d.get("arguments") or "{}")
            except Exception:
                continue
            fp = a.get("file_path", "")
            if "/ui/" in fp.replace("\\", "/") and fp.endswith(".kt"):
                reads[d.get("callId")] = (n, d.get("timestamp", 0), fp)
        elif d.get("type") == "function_call_result":
            out = d.get("output")
            txt = out.get("text", "") if isinstance(out, dict) else ""
            cid = d.get("callId")
            if cid in reads:
                results[cid] = (d.get("timestamp", 0), txt)

best = {}
for cid, (n, ts, fp) in reads.items():
    if ts >= T_RUN1:
        continue
    ts_r, txt = results.get(cid, (0, ""))
    key = fp.replace("\\", "/")
    if len(txt) > 2000 and (key not in best or best[key][0] < ts_r):
        best[key] = (ts_r, n, len(txt), cid)

for k, v in sorted(best.items()):
    print(f"{k}  result_ts={v[0]}  jsonl_line={v[1]}  len={v[2]}  callId={v[3]}")
