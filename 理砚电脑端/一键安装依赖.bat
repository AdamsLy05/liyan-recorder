@echo off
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
