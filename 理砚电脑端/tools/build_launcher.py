# ============================================================
#  理砚数据工坊 · Liyan Desktop Studio
#  作者：李炎（AdamsLy）  ·  原创作品，保留署名权
#  未经许可禁止以任何形式复制、转载或用于声称原创
# ============================================================
"""生成 `启动.bat` 与 `一键安装依赖.bat`（GBK 编码 + CRLF 换行）。

为什么需要这个脚本：Windows 的 cmd 默认按系统 ANSI 代码页（简体中文系统为
GBK/936）解析 .bat 文件。如果 bat 存成 UTF-8 + LF，中文注释会整片乱码，
乱码字节里若含 `|` `&` 等字符会把命令行拆坏，表现就是
「'xxx' 不是内部或外部命令」并最终把 `set` 之类的词当成脚本名传给 python，
导致双击启动直接失败。本脚本以正确编码重新生成启动器。

用法：python tools/build_launcher.py
"""

from __future__ import annotations

from pathlib import Path

BAT_CONTENT = r'''@echo off
rem ============================================================
rem  理砚数据工坊 · Liyan Desktop Studio
rem  作者：李炎（AdamsLy）  ·  原创作品，保留署名权
rem  未经许可禁止以任何形式复制、转载或用于声称原创
rem ============================================================
rem  启动脚本：按优先级选择 Python 解释器
rem    1) 环境变量 LYA_PY（指向 python.exe）
rem    2) 本目录下的虚拟环境 .venv（跑过「一键安装依赖.bat」后自动生成）
rem    3) 用户目录下的托管 Python（%USERPROFILE%\.workbuddy\...）
rem    4) PATH 中的 python
rem  本文件以 GBK 编码 + CRLF 换行保存，便于中文 Windows 的 cmd 正确解析。
setlocal
cd /d "%~dp0"

set "PYEXE="
if defined LYA_PY if exist "%LYA_PY%" set "PYEXE=%LYA_PY%"
if not defined PYEXE if exist "%~dp0.venv\Scripts\python.exe" set "PYEXE=%~dp0.venv\Scripts\python.exe"
if not defined PYEXE if exist "%USERPROFILE%\.workbuddy\binaries\python\envs\default\Scripts\python.exe" set "PYEXE=%USERPROFILE%\.workbuddy\binaries\python\envs\default\Scripts\python.exe"
if not defined PYEXE set "PYEXE=python"

echo [理砚] Python: %PYEXE%
"%PYEXE%" "%~dp0app\main.py"
if errorlevel 1 (
    echo.
    echo [理砚] 程序异常退出。若提示缺少模块，请先双击：
    echo           一键安装依赖.bat
    echo        或手动执行：pip install -r requirements.txt
    pause
)
endlocal
'''

INSTALL_CONTENT = r'''@echo off
chcp 936 >nul
rem ============================================================
rem  理砚数据工坊 · 依赖安装
rem  换到新电脑后，先双击本文件一次，之后双击「启动.bat」即可。
rem  本文件以 GBK 编码 + CRLF 换行保存，请勿用编辑器改存为 UTF-8。
rem ============================================================
setlocal
cd /d "%~dp0"

echo ========================================
echo   理砚数据工坊 · 依赖安装
echo ========================================
echo.

rem ---- 找一个能用的 Python ----
set "PYEXE="
if defined LYA_PY if exist "%LYA_PY%" set "PYEXE=%LYA_PY%"
if not defined PYEXE (
    where python > "%TEMP%\liyan_py.txt" 2>nul
    if exist "%TEMP%\liyan_py.txt" set /p PYEXE= < "%TEMP%\liyan_py.txt"
)
if not defined PYEXE if exist "%USERPROFILE%\.workbuddy\binaries\python\envs\default\Scripts\python.exe" set "PYEXE=%USERPROFILE%\.workbuddy\binaries\python\envs\default\Scripts\python.exe"
if not defined PYEXE (
    echo [错误] 本机没找到 Python。
    echo.
    echo   请先安装 Python 3.10 ~ 3.13（64 位），安装时勾选
    echo   "Add python.exe to PATH"，装完再双击本文件。
    echo   下载地址：https://www.python.org/downloads/
    echo.
    pause
    exit /b 1
)

echo [理砚] 使用 Python：%PYEXE%
"%PYEXE%" -c "import sys;print('       版本：'+sys.version.split()[0])"
if errorlevel 1 (
    echo [错误] 该 Python 无法正常运行。
    pause
    exit /b 1
)

echo.
echo [1/3] 创建本地虚拟环境 .venv ...
if exist ".venv\Scripts\python.exe" (
    echo       已存在，跳过
) else (
    "%PYEXE%" -m venv .venv
    if errorlevel 1 (
        echo [错误] 虚拟环境创建失败。
        pause
        exit /b 1
    )
)

echo.
echo [2/3] 升级 pip（走阿里云镜像）...
".venv\Scripts\python.exe" -m pip install --upgrade pip -i https://mirrors.aliyun.com/pypi/simple/ --disable-pip-version-check

echo.
echo [3/3] 安装依赖 PySide6 + requests ...
".venv\Scripts\python.exe" -m pip install -r requirements.txt -i https://mirrors.aliyun.com/pypi/simple/ --disable-pip-version-check
if errorlevel 1 (
    echo.
    echo [错误] 依赖安装失败，请检查网络后重试。
    echo       若公司网络限制外网，可改用其他镜像源。
    pause
    exit /b 1
)

echo.
echo ========================================
echo   安装完成！
echo   以后双击「启动.bat」即可打开理砚数据工坊。
echo   连手机用的 adb 已随包附带（adb 文件夹），无需另行安装。
echo ========================================
pause
endlocal
'''


def main() -> int:
    here = Path(__file__).resolve().parent.parent

    out = here / "启动.bat"
    out.write_bytes(BAT_CONTENT.replace("\n", "\r\n").encode("gbk"))
    print(f"已生成：{out.name}  {out.stat().st_size} 字节  (GBK/CRLF)")

    out2 = here / "一键安装依赖.bat"
    out2.write_bytes(INSTALL_CONTENT.replace("\n", "\r\n").encode("gbk"))
    print(f"已生成：{out2.name}  {out2.stat().st_size} 字节  (GBK/CRLF)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
