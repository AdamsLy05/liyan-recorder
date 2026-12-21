@echo off
chcp 936 >nul
setlocal
title 理砚 · 手机投屏

set "SCRCPY=%LOCALAPPDATA%\Microsoft\WinGet\Links\scrcpy.exe"
if not exist "%SCRCPY%" (
  echo [x] 没找到 scrcpy。先执行一次：
  echo     winget install --id Genymobile.scrcpy -e
  pause
  exit /b 1
)

set "ADB=E:\AndroidDev\SDK\platform-tools\adb.exe"
if not exist "%ADB%" set "ADB=%~dp0..\..\理砚电脑端\adb\adb.exe"
if not exist "%ADB%" set "ADB=adb"

echo 当前连接的设备：
"%ADB%" devices
echo.
echo 用法：不带参数 = 对唯一/第一台手机投屏；也可以指定序列号：
echo    投屏.bat 27aabe76
echo.
echo 窗口里可以直接用鼠标点手机、用电脑键盘打字。关掉窗口即结束投屏。
echo.

"%SCRCPY%" %1 --max-size 1200
endlocal