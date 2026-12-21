@echo off
chcp 65001 >nul
setlocal

REM ============================================================
REM  理砚 一键编译脚本
REM  用途：自动编译出 APK，无需手动操作 Android Studio
REM ============================================================

echo.
echo ========================================
echo   理砚 APK 一键编译
echo ========================================
echo.

REM --- 路径配置 ---
set "JAVA_HOME=E:\AndroidDev\jdk17"
set "ANDROID_HOME=E:\AndroidDev\SDK"
set "GRADLE_USER_HOME=E:\AndroidDev\gradle-home"
set "PROJECT_DIR=%~dp0"
set "PATH=%JAVA_HOME%\bin;%PATH%"

echo [1/4] 检查环境...
if not exist "%JAVA_HOME%\bin\java.exe" (
    echo   [错误] 找不到 JDK: %JAVA_HOME%
    echo   请确认 E:\AndroidDev\jdk17 存在
    pause
    exit /b 1
)
if not exist "%ANDROID_HOME%\platforms\android-35" (
    echo   [错误] 找不到 Android SDK Platform 35
    echo   请确认 E:\AndroidDev\SDK 已安装完整
    pause
    exit /b 1
)
echo   JDK:      %JAVA_HOME%
echo   SDK:      %ANDROID_HOME%
echo   Gradle:   %GRADLE_USER_HOME%
echo   项目:     %PROJECT_DIR%
echo.

REM --- 写入 local.properties 告诉构建系统 SDK 在哪 ---
echo [2/4] 配置 SDK 路径...
> "%PROJECT_DIR%local.properties" echo sdk.dir=E\:\\AndroidDev\\SDK
echo   已写入 local.properties
echo.

REM --- 开始编译 ---
echo [3/4] 开始编译（首次约 3 分钟，之后改代码再编译通常 30 秒内）...
echo.
cd /d "%PROJECT_DIR%"

call gradlew.bat assembleRelease --no-daemon
if errorlevel 1 (
    echo.
    echo   [失败] 编译出错，请看上方红色错误信息
    echo.
    echo   常见排查：
    echo     1. 确认网络通畅（依赖走阿里云镜像，一般没问题）
    echo     2. 确认 E:\AndroidDev 下的 JDK 和 SDK 没被移动
    echo     3. 把上面的错误信息截图发我
    echo.
    pause
    exit /b 1
)

echo.
echo [4/4] 编译成功！
echo.

REM --- 拷贝 APK 到显眼位置 ---
set "APK_SRC=%PROJECT_DIR%app\build\outputs\apk\release\app-release.apk"
set "APK_DEST=%PROJECT_DIR%理砚.apk"

if exist "%APK_SRC%" (
    copy /y "%APK_SRC%" "%APK_DEST%" >nul
    echo ========================================
    echo   APK 已生成！
    echo ========================================
    echo.
    echo   位置：%APK_DEST%
    echo.
    echo   接下来：
    echo   1. 把这个 理砚.apk 文件发到手机上（微信/QQ/数据线都行）
    echo   2. 在手机上点开安装
    echo   3. 首次安装需要在手机上允许「安装未知来源应用」
    echo.
    echo   正在打开文件所在文件夹...
    explorer /select,"%APK_DEST%"
) else (
    echo   [警告] 编译完成但没找到 APK，请检查：
    echo   %APK_SRC%
)

echo.
pause
