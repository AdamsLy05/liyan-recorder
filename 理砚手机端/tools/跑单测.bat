@echo off
setlocal

REM ============================================================
REM  理砚 单元测试一键运行
REM  用途：跑 app/src/test 下的 JVM 单测（不装手机、不生成 APK）
REM  说明：本文件为 GBK 编码 + CRLF，中文 cmd 才能正确解析；
REM        改它请用支持 GBK 的编辑器，不要存成 UTF-8。
REM ============================================================

set "JAVA_HOME=E:\AndroidDev\jdk17"
set "ANDROID_HOME=E:\AndroidDev\SDK"
set "GRADLE_USER_HOME=E:\AndroidDev\gradle-home"
set "PATH=%JAVA_HOME%\bin;%PATH%"

REM 工程真实目录（%~dp0 结尾带反斜杠，加个 . 再用 %%~fi 归一化掉）
for %%i in ("%~dp0..") do set "PROJDIR=%%~fi"

echo.
echo ========================================
echo   理砚 单元测试
echo ========================================
echo   工程目录：%PROJDIR%
echo.

if not exist "%JAVA_HOME%\bin\java.exe" (
    echo   [错误] 找不到 JDK: %JAVA_HOME%
    pause
    exit /b 1
)

REM ------------------------------------------------------------
REM  【为什么必须先映射一个盘符，这是本机最容易踩的坑】
REM
REM  工程目录在「桌面\理砚-完整备份-2026-10-14\_unpacked\理砚手机端」，
REM  路径里含中文。Gradle 的测试 worker 在 Windows 上拿到含中文的类路径时
REM  会把路径解成乱码，结果是：
REM      · **全部**测试以 ClassNotFoundException 失败（连测试类都加载不到），
REM        不是某一条用例挂了 —— 极容易被误判成"测试代码写坏了"；
REM      · 而 assembleRelease 编译完全正常，进一步加深误判。
REM  （已实测：同一份代码在 ASCII 路径下 100% 通过。）
REM
REM  映射一个纯 ASCII 盘符后，传给 worker 的路径变成 R:\... ，问题消失。
REM  这比"把工程挪到英文目录"省事，也不动现有的目录结构。
REM ------------------------------------------------------------
set "ASCDRIVE=R:"
subst %ASCDRIVE% /d >nul 2>&1
subst %ASCDRIVE% "%PROJDIR%" >nul 2>&1
if errorlevel 1 (
    echo   [错误] 无法映射盘符 %ASCDRIVE% ，它可能已被别的程序占用。
    echo   先执行  subst R: /d  再重试，或把下面的 ASCDRIVE 换成别的空闲盘符。
    pause
    exit /b 1
)
echo   已把 %PROJDIR%
echo   映射为 %ASCDRIVE% （绕开中文路径）
echo.

pushd %ASCDRIVE%\
call gradlew.bat :app:testDebugUnitTest --no-daemon
set "RC=%ERRORLEVEL%"
popd

subst %ASCDRIVE% /d >nul 2>&1

echo.
if "%RC%"=="0" (
    echo ========================================
    echo   全部测试通过
    echo ========================================
) else (
    echo ========================================
    echo   有测试失败，请看上面红色的用例名
    echo ========================================
)
echo   报告：%PROJDIR%\app\build\reports\tests\testDebugUnitTest\index.html
echo.
pause
exit /b %RC%
