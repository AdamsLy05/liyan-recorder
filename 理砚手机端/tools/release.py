#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# ============================================================
#  理砚 · 发布流水线
#  作者：李炎（AdamsLy）  ·  原创作品，保留署名权
#  未经许可禁止以任何形式复制、转载或用于声称原创
# ============================================================
"""把《理砚开发文档》里写的"发布纪律"落成一条命令。

开发文档原文：
    改版本号 → 构建 → `aapt2 dump badging` 校验 → 归档到 `安装包/` → 记 MD5。
    判断是否真重建看 MD5 不看字节数（本项目多次字节数相同但内容已变）。

用法（在工程根 `理砚手机端/` 下执行）：
    python tools/release.py                # 全流程：构建 → 校验 → 归档 → 记哈希
    python tools/release.py --check        # 只校验：解析版本 + 验现有归档 APK（不构建、不写盘）
    python tools/release.py --no-build     # 跳过构建，用 build/ 里现成产物做校验与归档
    python tools/release.py --out-dir D:\\某处   # 覆盖归档目录（默认 ../../安装包）

为什么需要它：手工执行这五步时，最容易犯的错是"忘了改版本号"和
"只看字节数就以为重建成功"。本脚本把这两件事都变成硬校验 ——
版本号不一致直接报错退出，MD5 与上次归档相同会明确提示"疑似未真重建"。
"""

from __future__ import annotations

import argparse
import hashlib
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

# ---------------------------------------------------------------- 输出
# 中文 Windows 的 cmd 默认 GBK。这里统一转成 UTF-8 并容错，
# 避免打印非 GBK 字符（如箭头、方框符号）时抛 UnicodeEncodeError 把脚本打断。
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:  # noqa: BLE001
    pass

OK, WARN, ERR = "[ OK ]", "[WARN]", "[FAIL]"


def say(tag: str, msg: str) -> None:
    print(f"{tag} {msg}")


def die(msg: str, code: int = 1) -> "NoReturn":  # type: ignore[name-defined]
    say(ERR, msg)
    raise SystemExit(code)


# ---------------------------------------------------------------- 路径
def phone_root() -> Path:
    """工程根 = 本文件的上两级（tools/release.py -> 理砚手机端/）。"""
    return Path(__file__).resolve().parent.parent


def archive_dir(override: str | None, root: Path) -> Path:
    """归档目录：默认取工程根的上一级的「安装包」。"""
    if override:
        return Path(override).expanduser().resolve()
    return root.parent / "安装包"


def find_aapt2() -> Path:
    """在 SDK 的 build-tools 下取版本号最高的 aapt2。"""
    sdk = os.environ.get("ANDROID_HOME") or os.environ.get("ANDROID_SDK_ROOT")
    candidates = []
    for base in filter(None, [sdk, r"E:\AndroidDev\SDK", r"C:\Android\SDK"]):
        bt = Path(base) / "build-tools"
        if bt.is_dir():
            candidates.extend(sorted(bt.glob("*/aapt2.exe"), key=lambda p: p.parent.name))
    if not candidates:
        die("找不到 aapt2.exe。请设置 ANDROID_HOME，或确认 SDK/build-tools 存在。")
    return candidates[-1]


# ---------------------------------------------------------------- 读版本号
GRADLE_APP = Path("app") / "build.gradle.kts"


def read_gradle_version(root: Path) -> tuple[str, int, str]:
    """从 app/build.gradle.kts 解析 versionName / versionCode / applicationId。"""
    f = root / GRADLE_APP
    if not f.is_file():
        die(f"找不到 {f}")
    text = f.read_text(encoding="utf-8", errors="replace")

    def grab(key: str) -> str:
        # versionName / applicationId 带引号，versionCode 是纯整数不带引号，
        # 故引号必须是可选的。
        m = re.search(rf"\b{key}\s*=\s*[\"']?([^\"'\s]+)", text)
        return m.group(1) if m else ""

    name = grab("versionName")
    code_s = grab("versionCode")
    app_id = grab("applicationId")
    if not name or not code_s:
        die("解析 versionName / versionCode 失败，请检查 app/build.gradle.kts 的写法。")
    if not code_s.isdigit():
        die(f"versionCode 不是纯数字：{code_s!r}")
    return name, int(code_s), app_id


# ---------------------------------------------------------------- 哈希
def digests(path: Path) -> tuple[str, str]:
    sha, md5 = hashlib.sha256(), hashlib.md5()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            sha.update(chunk)
            md5.update(chunk)
    return sha.hexdigest(), md5.hexdigest()


# ---------------------------------------------------------------- aapt2
def badging(aapt2: Path, apk: Path) -> dict:
    """跑 aapt2 dump badging，取回 package / versionCode / versionName。"""
    try:
        out = subprocess.run(
            [str(aapt2), "dump", "badging", str(apk)],
            capture_output=True, text=True, encoding="utf-8", errors="replace",
            timeout=180,
        )
    except subprocess.TimeoutExpired:
        die("aapt2 dump badging 超时。")
    if out.returncode != 0:
        die(f"aapt2 校验失败：{(out.stderr or out.stdout or '').strip()[:300]}")
    line = next((l for l in out.stdout.splitlines() if l.startswith("package:")), "")
    if not line:
        die("aapt2 输出里找不到 package: 行。")
    res = {"raw": line}
    for key in ("name", "versionCode", "versionName"):
        m = re.search(rf"{key}='([^']*)'", line)
        res[key] = m.group(1) if m else ""
    return res


# ---------------------------------------------------------------- 构建
def build(root: Path) -> None:
    gradlew = root / "gradlew.bat"
    if not gradlew.is_file():
        gradlew = root / "gradlew"
    if not gradlew.is_file():
        die("找不到 gradlew / gradlew.bat。")

    env = dict(os.environ)
    env.setdefault("JAVA_HOME", r"E:\AndroidDev\jdk17")
    env.setdefault("ANDROID_HOME", r"E:\AndroidDev\SDK")
    env.setdefault("GRADLE_USER_HOME", r"E:\AndroidDev\gradle-home")
    if not Path(env["JAVA_HOME"]).is_dir():
        die(f"JAVA_HOME 不存在：{env['JAVA_HOME']}（可用环境变量覆盖）")

    say(OK, f"构建中（JAVA_HOME={env['JAVA_HOME']}），约需 2~3 分钟…")
    proc = subprocess.run(
        f'"{gradlew}" :app:assembleRelease --no-daemon',
        shell=True, cwd=str(root), env=env,
    )
    if proc.returncode != 0:
        die(f"构建失败（gradle 退出码 {proc.returncode}）。")


def locate_apk(root: Path) -> Path:
    """取 release 产物；同时接受 AGP 改名后的 app-release.apk / app-release-unsigned.apk。"""
    out = root / "app" / "build" / "outputs" / "apk" / "release"
    if not out.is_dir():
        die(f"找不到产物目录 {out}（构建是否成功？）")
    apks = [p for p in sorted(out.glob("*.apk")) if "unsigned" not in p.name]
    if not apks:
        die(f"{out} 下没有可用的 release APK。")
    return apks[0]


# ---------------------------------------------------------------- 主流程
def main() -> int:
    ap = argparse.ArgumentParser(description="理砚发布流水线")
    ap.add_argument("--check", action="store_true", help="只校验现有归档 APK，不构建、不写盘")
    ap.add_argument("--no-build", action="store_true", help="跳过构建，直接用 build/ 现成产物")
    ap.add_argument("--out-dir", default=None, help="归档目录（默认 ../../安装包）")
    args = ap.parse_args()

    root = phone_root()
    arch = archive_dir(args.out_dir, root)
    name, code, app_id = read_gradle_version(root)

    print("=" * 62)
    print(f" 理砚 发布流水线")
    print(f" 工程根   : {root}")
    print(f" 归档目录 : {arch}")
    print(f" 目标版本 : versionName={name}  versionCode={code}")
    print("=" * 62)

    target = arch / f"理砚-v{name}.apk"

    # ---- --check：只验归档里的 APK ----
    if args.check:
        if not target.is_file():
            die(f"归档里没有 {target.name}，无法校验。")
        aapt2 = find_aapt2()
        info = badging(aapt2, target)
        sha, md5 = digests(target)
        print(f" 文件     : {target}")
        print(f" 大小     : {target.stat().st_size:,} 字节")
        print(f" aapt2    : package={info['name']} versionCode={info['versionCode']} "
              f"versionName={info['versionName']}")
        print(f" SHA-256  : {sha}")
        print(f" MD5      : {md5}")
        problems = []
        if info["name"] != app_id:
            problems.append(f"包名不符：APK={info['name']} gradle={app_id}")
        if info["versionName"] != name:
            problems.append(f"版本名不符：APK={info['versionName']} gradle={name}")
        if info["versionCode"] != str(code):
            problems.append(f"版本号不符：APK={info['versionCode']} gradle={code}")
        if problems:
            for p in problems:
                say(ERR, p)
            return 1
        say(OK, "归档 APK 与 gradle 声明的版本完全一致。")
        return 0

    # ---- 构建 ----
    if not args.no_build:
        build(root)

    apk = locate_apk(root)
    size = apk.stat().st_size
    sha, md5 = digests(apk)
    aapt2 = find_aapt2()
    info = badging(aapt2, apk)

    print()
    say(OK, f"产物：{apk.name}（{size:,} 字节）")
    print(f"       aapt2: package={info['name']} versionCode={info['versionCode']} "
          f"versionName={info['versionName']}")
    print(f"       SHA-256: {sha}")
    print(f"       MD5    : {md5}")

    # ---- 硬校验：产物版本必须与 gradle 声明一致 ----
    if info["name"] != app_id:
        die(f"包名不一致：APK={info['name']}，gradle={app_id}")
    if info["versionName"] != name or info["versionCode"] != str(code):
        die(f"版本不一致：APK={info['versionName']}({info['versionCode']})，"
            f"gradle={name}({code}) —— 多半是改了 build.gradle.kts 没重建。")

    # ---- 与上次归档比对：判断是否真重建 ----
    if target.is_file():
        old_sha, _ = digests(target)
        if old_sha == sha:
            say(WARN, f"{target.name} 内容与本次产物完全相同 —— 疑似未真重建（无改动或缓存命中）。")
        else:
            say(OK, "与上次归档的 SHA-256 不同 → 确认为真重建。")
        print(f"       上次 SHA-256: {old_sha}")

    # ---- 归档 ----
    arch.mkdir(parents=True, exist_ok=True)
    shutil.copy2(apk, target)
    say(OK, f"已归档：{target}")
    print()
    print("  请把上面的 MD5 一并记入《文档/理砚开发文档.md》的总览表。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
