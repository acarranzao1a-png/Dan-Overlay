@echo off
cd /d "%~dp0"

if exist ".venv\Scripts\python.exe" (
    ".venv\Scripts\python.exe" "src\01_overlay_ui\main.py" %*
) else (
    python "src\01_overlay_ui\main.py" %*
)

if errorlevel 1 (
    echo.
    echo [ERROR] DanOverlay exited with code %ERRORLEVEL%.
    pause
)
