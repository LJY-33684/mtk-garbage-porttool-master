@echo off
chcp 65001 >nul
cd /d %~dp0

set "CONSOLE_MODE=0"
if /I "%~1"=="--console" set "CONSOLE_MODE=1"
if "%MTK_PORTTOOL_CONSOLE%"=="1" set "CONSOLE_MODE=1"

rem 1) Windows 发行包优先使用内置 Python 3.15（免安装 Python 运行）
set "BUNDLED_PY=%~dp0bin\win\python315\python.exe"
set "BUNDLED_PYW=%~dp0bin\win\python315\pythonw.exe"
if exist "%BUNDLED_PY%" goto run_bundled

rem 2) 未内置运行时时回退系统 Python：实际执行一次 --version，可同时识破 PATH 缺失与 WindowsApps 空存根
python --version >nul 2>nul
if errorlevel 1 (
    echo [错误] 未检测到可用的 Python 环境，且工具目录缺少内置 Python。
    echo        请确认 bin\win\python315\python.exe 存在；或安装 Python 3.10 或更高版本并勾选 "Add python.exe to PATH"。
    echo        若已安装仍报错，请检查 PATH，或改用 py -3 启动。
    pause
    exit /b 1
)

rem 3) 版本门槛：低于 3.10 直接给出可读提示
python -c "import sys;sys.exit(0 if sys.version_info>=(3,10) else 1)" >nul 2>nul
if errorlevel 1 (
    echo [错误] 当前 Python 版本低于 3.10，本工具需要 Python 3.10+。
    python --version
    pause
    exit /b 1
)

if "%CONSOLE_MODE%"=="1" goto run_system_console
for /f "delims=" %%I in ('python -c "import os,sys;print(os.path.join(os.path.dirname(sys.executable),'pythonw.exe'))"') do set "SYSTEM_PYW=%%I"
if defined SYSTEM_PYW (
    if exist "%SYSTEM_PYW%" (
        start "" "%SYSTEM_PYW%" main.py
        exit /b 0
    )
)
goto run_system_console

:run_system_console
python main.py
set "RC=%errorlevel%"
if not "%RC%"=="0" pause
exit /b %RC%

:run_bundled
if "%CONSOLE_MODE%"=="1" goto run_bundled_console
if exist "%BUNDLED_PYW%" (
    start "" "%BUNDLED_PYW%" main.py
    exit /b 0
)
:run_bundled_console
"%BUNDLED_PY%" main.py
set "RC=%errorlevel%"
if not "%RC%"=="0" pause
exit /b %RC%