@echo off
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
