@echo off
chcp 65001 >nul
cd /d "%~dp0"
setlocal

rem ============================================================
rem  build.bat  --  PyInstaller build script for DanOverlay
rem  Zero-install: users only need to download and run the folder/executable.
rem
rem  Usage:
rem    build.bat           - --onefile production build (single .exe)
rem    build.bat --dev     - --onedir debug build (faster compilation)
rem    build.bat --no-audio- compile without ffmpeg (not recommended)
rem ============================================================

set "APP_BASE=DanOverlay"
rem The version lives in src\platform_compat.py: the updater compares it with the release tag.
set "APP_VERSION="
for /f "tokens=2 delims== " %%v in ('findstr /B /C:"APP_VERSION" "%CD%\src\platform_compat.py"') do set "APP_VERSION=%%~v"
if not defined APP_VERSION (
    echo [ERROR] APP_VERSION not found in src\platform_compat.py
    exit /b 1
)
set "BUILD_NAME=%APP_BASE% %APP_VERSION%"
set "ENTRY=%CD%\src\01_overlay_ui\main.py"

rem Build options
set "BUILD_MODE=--onefile"
set "REQUIRE_FFMPEG=1"

:parse_args
if "%~1"=="" goto args_done
if /I "%~1"=="--dev" set "BUILD_MODE=--onedir"
if /I "%~1"=="--no-audio" set "REQUIRE_FFMPEG=0"
shift
goto parse_args
:args_done

echo =====================================================
echo  Build - %BUILD_NAME%
echo  Artifact : %BUILD_NAME%
echo  Mode     : %BUILD_MODE%
if "%REQUIRE_FFMPEG%"=="1" (
    echo  Audio    : ffmpeg required and embedded
) else (
    echo  Audio    : optional (no audio visualizer in build)
)
echo =====================================================
echo.

rem -- Preflight: validar archivos criticos --
echo [INFO] Checking required files...
if not exist "%ENTRY%" (
    echo [ERROR] Missing entry point: %ENTRY%
    exit /b 1
)
if not exist "src\01_overlay_ui\web\index.html" (
    echo [ERROR] Missing web\index.html
    exit /b 1
)
if not exist "src\01_overlay_ui\web\ui-2\index.html" (
    echo [ERROR] Missing web\ui-2\index.html
    exit /b 1
)
if not exist "src\01_overlay_ui\web\ui-3\index.html" (
    echo [ERROR] Missing web\ui-3\index.html
    exit /b 1
)
if not exist "src\01_overlay_ui\web\ui-4\index.html" (
    echo [ERROR] Missing web\ui-4\index.html
    exit /b 1
)
if not exist "src\01_overlay_ui\web\ui-5\index.html" (
    echo [ERROR] Missing web\ui-5\index.html
    exit /b 1
)
if not exist "src\01_overlay_ui\web\ui-6\index.html" (
    echo [ERROR] Missing web\ui-6\index.html
    exit /b 1
)
if not exist "src\01_overlay_ui\web\ui-7\index.html" (
    echo [ERROR] Missing web\ui-7\index.html
    exit /b 1
)
if not exist "src\01_overlay_ui\web\ui-8\index.html" (
    echo [ERROR] Missing web\ui-8\index.html
    exit /b 1
)
if not exist "src\01_overlay_ui\web\ui-9\index.html" (
    echo [ERROR] Missing web\ui-9\index.html
    exit /b 1
)
if not exist "src\01_overlay_ui\web\ui-10\index.html" (
    echo [ERROR] Missing web\ui-10\index.html
    exit /b 1
)
if not exist "src\01_overlay_ui\web\ui-11\index.html" (
    echo [ERROR] Missing web\ui-11\index.html
    exit /b 1
)
if not exist "src\01_overlay_ui\web\ui-12\index.html" (
    echo [ERROR] Missing web\ui-12\index.html
    exit /b 1
)
if not exist "src\01_overlay_ui\web\ui-13\index.html" (
    echo [ERROR] Missing web\ui-13\index.html
    exit /b 1
)
if not exist "src\01_overlay_ui\web\ui-14\index.html" (
    echo [ERROR] Missing web\ui-14\index.html
    exit /b 1
)
if not exist "src\01_overlay_ui\web\ui-15\index.html" (
    echo [ERROR] Missing web\ui-15\index.html
    exit /b 1
)
if not exist "src\01_overlay_ui\web_compat\shim.js" (
    echo [ERROR] Missing src\01_overlay_ui\web_compat\shim.js
    exit /b 1
)
if not exist "src\01_overlay_ui\web\logo.ico" (
    echo [ERROR] Missing logo.ico
    exit /b 1
)
if not exist "config\role_scales.json" (
    echo [ERROR] Missing config\role_scales.json
    exit /b 1
)
if not exist "config\sr_means.json" (
    echo [ERROR] Missing config\sr_means.json
    exit /b 1
)
if not exist "config\sr_means_7k.json" (
    echo [ERROR] Missing config\sr_means_7k.json
    exit /b 1
)
if not exist "config\celestial_profiles.json" (
    echo [ERROR] Missing config\celestial_profiles.json
    exit /b 1
)
if not exist "config\signicial_profiles.json" (
    echo [ERROR] Missing config\signicial_profiles.json
    exit /b 1
)
if not exist "config\shoegazer_profiles.json" (
    echo [ERROR] Missing config\shoegazer_profiles.json
    exit /b 1
)
if not exist "config\ln_course_profiles.json" (
    echo [ERROR] Missing config\ln_course_profiles.json
    exit /b 1
)
if not exist "config\celestial_ruler.json" (
    echo [ERROR] Missing config\celestial_ruler.json
    exit /b 1
)
if not exist "config\signicial_ruler.json" (
    echo [ERROR] Missing config\signicial_ruler.json
    exit /b 1
)
if not exist "config\skin_dimensions.json" (
    echo [ERROR] Missing config\skin_dimensions.json
    exit /b 1
)
if not exist "config\classifier_model.json" (
    echo [ERROR] Missing config\classifier_model.json
    exit /b 1
)
if not exist "config\isor_rewrite_model.json" (
    echo [ERROR] Missing config\isor_rewrite_model.json
    exit /b 1
)
if not exist "src\08_isor_engine\isor_engine.py" (
    echo [ERROR] Missing src\08_isor_engine\isor_engine.py
    exit /b 1
)
if not exist "src\08_isor_engine\isor_core\engine.py" (
    echo [ERROR] Missing src\08_isor_engine\isor_core\engine.py
    exit /b 1
)
if not exist "src\08_isor_engine\isor_core\isor_v4_core.dll" (
    echo [ERROR] Missing src\08_isor_engine\isor_core\isor_v4_core.dll
    exit /b 1
)
if not exist "config\isor_7k_model.json" (
    echo [ERROR] Missing config\isor_7k_model.json
    exit /b 1
)
if not exist "config\isor_7k_scales.json" (
    echo [ERROR] Missing config\isor_7k_scales.json
    exit /b 1
)
if not exist "src\09_isor_7k_engine\isor_7k_engine.py" (
    echo [ERROR] Missing src\09_isor_7k_engine\isor_7k_engine.py
    exit /b 1
)
if not exist "src\09_isor_7k_engine\isor_7k_core\engine.py" (
    echo [ERROR] Missing src\09_isor_7k_engine\isor_7k_core\engine.py
    exit /b 1
)
if not exist "config\chart_type_model.json" (
    echo [ERROR] Missing config\chart_type_model.json
    exit /b 1
)
if not exist "src\10_chart_type\chart_type.py" (
    echo [ERROR] Missing src\10_chart_type\chart_type.py
    exit /b 1
)
if not exist "src\02_runtime_bridge\etterna\etterna_source.py" (
    echo [ERROR] Missing src\02_runtime_bridge\etterna\etterna_source.py
    exit /b 1
)
if not exist "src\02_runtime_bridge\etterna\etterna_installer.py" (
    echo [ERROR] Missing src\02_runtime_bridge\etterna\etterna_installer.py
    exit /b 1
)
if not exist "src\02_runtime_bridge\etterna\sm_parser.py" (
    echo [ERROR] Missing src\02_runtime_bridge\etterna\sm_parser.py
    exit /b 1
)
if not exist "src\02_runtime_bridge\etterna\bridges\dan_overlay_bridge.lua" (
    echo [ERROR] Missing src\02_runtime_bridge\etterna\bridges\dan_overlay_bridge.lua
    exit /b 1
)
if not exist "src\02_runtime_bridge\etterna\bridges\dan_overlay_gameplay.lua" (
    echo [ERROR] Missing src\02_runtime_bridge\etterna\bridges\dan_overlay_gameplay.lua
    exit /b 1
)
if not exist "src\02_runtime_bridge\etterna\bridges\dan_overlay_eval.lua" (
    echo [ERROR] Missing src\02_runtime_bridge\etterna\bridges\dan_overlay_eval.lua
    exit /b 1
)
if not exist "tools\bin\msd.exe" (
    echo [ERROR] Missing tools\bin\msd.exe
    exit /b 1
)

rem -- Display-only binaries (MinaCalc v527 and Quaver Skill Rating). --
rem -- Missing files degrade the overlay to the engine MSD; they never --
rem -- break the build. --
if not exist "tools\bin\msd527.exe" (
    echo [WARN] tools\bin\msd527.exe missing: the overlay will show the engine MSD
)
if not exist "tools\bin\qsr\qsr.exe" (
    echo [WARN] tools\bin\qsr missing: QSR will be unavailable
)

rem -- Locate ffmpeg.exe (required for the audio visualizer) --
rem Check in src\01_overlay_ui\ffmpeg\ first, then local ffmpeg\, then PATH.
set "FFMPEG_BIN="
if exist "%~dp0src\01_overlay_ui\ffmpeg\ffmpeg.exe" (
    set "FFMPEG_BIN=%~dp0src\01_overlay_ui\ffmpeg\ffmpeg.exe"
    echo [INFO] ffmpeg.exe found in src\01_overlay_ui\ffmpeg\ -- will be embedded.
) else if exist "%~dp0ffmpeg\ffmpeg.exe" (
    set "FFMPEG_BIN=%~dp0ffmpeg\ffmpeg.exe"
    echo [INFO] ffmpeg.exe found in ffmpeg\ -- will be embedded.
) else (
    for /f "delims=" %%i in ('where ffmpeg 2^>nul') do (
        if not defined FFMPEG_BIN (
            set "FFMPEG_BIN=%%i"
            echo [INFO] ffmpeg.exe found in PATH -- will be embedded.
        )
    )
)
if "%FFMPEG_BIN%"=="" (
    if "%REQUIRE_FFMPEG%"=="1" (
        echo [ERROR] ffmpeg.exe NOT found in src\01_overlay_ui\ffmpeg\, ffmpeg\, or PATH.
        echo         This build mode requires ffmpeg for a complete bundle.
        echo         Place ffmpeg.exe in src\01_overlay_ui\ffmpeg\ and try again.
        exit /b 1
    ) else (
        echo [WARN] ffmpeg.exe NOT found in src\01_overlay_ui\ffmpeg\, ffmpeg\, or PATH.
        echo        Building without audio visualizer due to --no-audio.
        echo.
    )
)

rem -- Select Python Environment --
if exist ".venv\Scripts\python.exe" (
    set "PY=.venv\Scripts\python.exe"
    set "PIP=.venv\Scripts\pip.exe"
) else (
    set "PY=python"
    set "PIP=pip"
    echo [WARN] .venv not found - using system Python.
)

rem -- Verify / install dependencies --
rem pandas and tzdata are intentionally absent: nothing in the app imports them,
rem and they used to add tens of megabytes to the bundle and to the runtime
rem footprint for nothing.
set "REQUIRED_PY_PKGS=pyinstaller pywebview certifi pillow numpy websocket-client pythonnet clr-loader"
for %%P in (%REQUIRED_PY_PKGS%) do (
    %PY% -m pip show %%P >nul 2>&1
    if errorlevel 1 (
        echo [INFO] Installing %%P...
        %PIP% install %%P --quiet
        if errorlevel 1 (
            echo [ERROR] Could not install %%P.
            exit /b 1
        )
    )
)

rem -- Clean previous builds --
if exist "dist\%BUILD_NAME%"      rmdir /s /q "dist\%BUILD_NAME%"
if exist "dist\%BUILD_NAME%.exe"  del /f /q "dist\%BUILD_NAME%.exe"
if exist "build"                  rmdir /s /q "build"
if exist "%APP_BASE%.spec"        del /q "%APP_BASE%.spec"
if exist "%BUILD_NAME%.spec"      del /q "%BUILD_NAME%.spec"

rem -- Data Files to Bundle --
set "DATA="
set "DATA=%DATA% --add-data "%CD%\src\01_overlay_ui\web;web""
rem Browser/OBS/tosu mode: script injected into the skins + transparency CSS
set "DATA=%DATA% --add-data "%CD%\src\01_overlay_ui\web_compat;web_compat""
rem tosu loader overlay, installed into tosu from the setup page
set "DATA=%DATA% --add-data "%CD%\tosu_overlay\DanOverlay;tosu_overlay\DanOverlay""
set "DATA=%DATA% --add-data "%CD%\config;config""
set "DATA=%DATA% --add-data "%CD%\src\02_runtime_bridge\etterna\bridges;bridges""
set "DATA=%DATA% --add-data "%CD%\src\02_runtime_bridge\etterna\bridges;src\02_runtime_bridge\etterna\bridges""
set "DATA=%DATA% --add-binary "%CD%\tools\bin\msd.exe;.""
set "DATA=%DATA% --add-binary "%CD%\src\08_isor_engine\isor_core\isor_v4_core.dll;isor_core""
if exist "tools\bin\msd527.exe" set "DATA=%DATA% --add-binary "%CD%\tools\bin\msd527.exe;.""
if exist "tools\bin\qsr" set "DATA=%DATA% --add-data "%CD%\tools\bin\qsr;qsr""
if not "%FFMPEG_BIN%"=="" set "DATA=%DATA% --add-binary "%FFMPEG_BIN%;.""

rem -- Module Search Paths --
set "PATHS="
set "PATHS=%PATHS% --paths "%CD%\src""
set "PATHS=%PATHS% --paths "%CD%\src\01_overlay_ui""
set "PATHS=%PATHS% --paths "%CD%\src\02_runtime_bridge""
set "PATHS=%PATHS% --paths "%CD%\src\02_runtime_bridge\etterna""
set "PATHS=%PATHS% --paths "%CD%\src\03_engine_reference""
set "PATHS=%PATHS% --paths "%CD%\src\07_model""
set "PATHS=%PATHS% --paths "%CD%\src\08_isor_engine""
set "PATHS=%PATHS% --paths "%CD%\src\09_isor_7k_engine""
set "PATHS=%PATHS% --paths "%CD%\src\10_chart_type""

rem -- Hidden imports --
set "HIDDEN="
set "HIDDEN=%HIDDEN% --hidden-import sr_core"
set "HIDDEN=%HIDDEN% --hidden-import sr_core.algorithm"
set "HIDDEN=%HIDDEN% --hidden-import sr_core.osu_file_parser"
set "HIDDEN=%HIDDEN% --hidden-import numpy"
set "HIDDEN=%HIDDEN% --hidden-import bisect"
set "HIDDEN=%HIDDEN% --hidden-import heapq"
rem Runtime modules
set "HIDDEN=%HIDDEN% --hidden-import events"
set "HIDDEN=%HIDDEN% --hidden-import contracts"
set "HIDDEN=%HIDDEN% --hidden-import tosu_source"
set "HIDDEN=%HIDDEN% --hidden-import osu_clients"
set "HIDDEN=%HIDDEN% --hidden-import analysis_coordinator"
set "HIDDEN=%HIDDEN% --hidden-import extra_scores"
set "HIDDEN=%HIDDEN% --hidden-import map_pace"
set "HIDDEN=%HIDDEN% --hidden-import map_format"
set "HIDDEN=%HIDDEN% --hidden-import bridge"
set "HIDDEN=%HIDDEN% --hidden-import audio_service"
set "HIDDEN=%HIDDEN% --hidden-import audio_visualizer"
set "HIDDEN=%HIDDEN% --hidden-import course_data"
set "HIDDEN=%HIDDEN% --hidden-import live_levels"
set "HIDDEN=%HIDDEN% --hidden-import chart_export"
set "HIDDEN=%HIDDEN% --hidden-import overlay_host"
rem Local web server (OBS / tosu / browser) and no-window mode
set "HIDDEN=%HIDDEN% --hidden-import web_server"
set "HIDDEN=%HIDDEN% --hidden-import headless_host"
set "HIDDEN=%HIDDEN% --hidden-import live_session"
set "HIDDEN=%HIDDEN% --hidden-import memory_saver"
set "HIDDEN=%HIDDEN% --hidden-import cover_watch"
set "HIDDEN=%HIDDEN% --hidden-import window_doctor"
set "HIDDEN=%HIDDEN% --hidden-import app_window"
set "HIDDEN=%HIDDEN% --hidden-import platform_compat"
set "HIDDEN=%HIDDEN% --hidden-import error_report"
set "HIDDEN=%HIDDEN% --hidden-import updater"
set "HIDDEN=%HIDDEN% --hidden-import shortcuts"
set "HIDDEN=%HIDDEN% --hidden-import stage_marks"
set "HIDDEN=%HIDDEN% --hidden-import webview"
set "HIDDEN=%HIDDEN% --hidden-import certifi"
set "HIDDEN=%HIDDEN% --hidden-import websocket"
set "HIDDEN=%HIDDEN% --hidden-import pythonnet"
set "HIDDEN=%HIDDEN% --hidden-import clr_loader"
set "HIDDEN=%HIDDEN% --hidden-import bottle"
set "HIDDEN=%HIDDEN% --hidden-import proxy_tools"
set "HIDDEN=%HIDDEN% --hidden-import PIL"
set "HIDDEN=%HIDDEN% --hidden-import PIL.Image"
rem Pipeline modules
set "HIDDEN=%HIDDEN% --hidden-import parser"
set "HIDDEN=%HIDDEN% --hidden-import validator"
set "HIDDEN=%HIDDEN% --hidden-import feature_extractor"
set "HIDDEN=%HIDDEN% --hidden-import primary_sr_bridge"
set "HIDDEN=%HIDDEN% --hidden-import classifier"
set "HIDDEN=%HIDDEN% --hidden-import rhythm_profile"
set "HIDDEN=%HIDDEN% --hidden-import rank_engine"
set "HIDDEN=%HIDDEN% --hidden-import minacalc_estimator"
set "HIDDEN=%HIDDEN% --hidden-import minacalc_bridge"
set "HIDDEN=%HIDDEN% --hidden-import celestial_estimator"
set "HIDDEN=%HIDDEN% --hidden-import signicial_estimator"
set "HIDDEN=%HIDDEN% --hidden-import shoegazer_estimator"
set "HIDDEN=%HIDDEN% --hidden-import ln_course_estimator"
set "HIDDEN=%HIDDEN% --hidden-import display_scores"
rem resource_path
set "HIDDEN=%HIDDEN% --hidden-import resource_path"
rem ISOR Rewrite engine
set "HIDDEN=%HIDDEN% --hidden-import isor_engine"
set "HIDDEN=%HIDDEN% --hidden-import isor_core"
set "HIDDEN=%HIDDEN% --hidden-import isor_core.engine"
set "HIDDEN=%HIDDEN% --hidden-import isor_core.chart_parser"
set "HIDDEN=%HIDDEN% --hidden-import isor_core.motor_physics"
set "HIDDEN=%HIDDEN% --hidden-import isor_core.residual_encoder"
set "HIDDEN=%HIDDEN% --hidden-import isor_core.power_duration"
set "HIDDEN=%HIDDEN% --hidden-import isor_core.native_bridge"
rem ISOR 7K Regular engine (pure NumPy)
set "HIDDEN=%HIDDEN% --hidden-import isor_7k_engine"
set "HIDDEN=%HIDDEN% --hidden-import isor_7k_core"
set "HIDDEN=%HIDDEN% --hidden-import isor_7k_core.engine"
set "HIDDEN=%HIDDEN% --hidden-import isor_7k_core.chart_parser"
set "HIDDEN=%HIDDEN% --hidden-import isor_7k_core.motor_physics"
set "HIDDEN=%HIDDEN% --hidden-import isor_7k_core.native_bridge"
rem Chart type (pure NumPy)
set "HIDDEN=%HIDDEN% --hidden-import chart_type"
set "HIDDEN=%HIDDEN% --hidden-import chart_patterns"
rem Etterna bridge
set "HIDDEN=%HIDDEN% --hidden-import etterna"
set "HIDDEN=%HIDDEN% --hidden-import etterna.sm_parser"
set "HIDDEN=%HIDDEN% --hidden-import etterna.etterna_source"
set "HIDDEN=%HIDDEN% --hidden-import etterna.etterna_installer"

rem -- Collect Binaries and Data --
set "COLLECT="
set "COLLECT=%COLLECT% --collect-binaries numpy"
set "COLLECT=%COLLECT% --collect-all webview"
set "COLLECT=%COLLECT% --collect-all clr_loader"
set "COLLECT=%COLLECT% --collect-all pythonnet"
rem Keep analysis libraries that are installed in the dev environment but never
rem used at runtime out of the bundle.
set "EXCLUDE="
set "EXCLUDE=%EXCLUDE% --exclude-module pandas"
set "EXCLUDE=%EXCLUDE% --exclude-module tzdata"
set "EXCLUDE=%EXCLUDE% --exclude-module scipy"
set "EXCLUDE=%EXCLUDE% --exclude-module sklearn"
set "EXCLUDE=%EXCLUDE% --exclude-module matplotlib"
set "EXCLUDE=%EXCLUDE% --exclude-module IPython"
set "EXCLUDE=%EXCLUDE% --exclude-module pytest"
set "EXCLUDE=%EXCLUDE% --exclude-module tkinter"
rem Pieces of the libraries that come along and nothing calls: installers, tests,
rem debuggers, and what Pillow and numpy only need for things that are not done here.
for %%M in (
    setuptools _distutils_hack pkg_resources PyInstaller altgraph pefile
    ordlookup win32ctypes jinja2 markupsafe pydoc pydoc_data
    doctest pdb unittest _pyrepl curses asyncio
    multiprocessing psutil threadpoolctl charset_normalizer PIL.AvifImagePlugin PIL._avif
    PIL.ImageCms PIL._imagingcms PIL.ImageFont PIL._imagingft PIL.ImageTk PIL._imagingtk
    PIL.ImageDraw numpy.f2py numpy.testing numpy.random
) do call set "EXCLUDE=%%EXCLUDE%% --exclude-module %%M"

rem -- Compile --
echo [INFO] Compiling...
if not "%FFMPEG_BIN%"=="" (
    echo [INFO] ffmpeg embedded: %FFMPEG_BIN%
) else (
    echo [WARN] Compiling WITHOUT ffmpeg -- audio visualizer will be disabled.
)
%PY% -m PyInstaller ^
    --noconfirm ^
    --clean ^
    %BUILD_MODE% ^
    --noconsole ^
    --name "%BUILD_NAME%" ^
    --specpath "%CD%\build\spec" ^
    --workpath "%CD%\build" ^
    --distpath "%CD%\dist" ^
    --icon "%CD%\src\01_overlay_ui\web\logo.ico" ^
    --noupx ^
    --optimize 1 ^
    %DATA% ^
    %PATHS% ^
    %HIDDEN% ^
    %COLLECT% ^
    %EXCLUDE% ^
    "%ENTRY%"

if errorlevel 1 (
    echo.
    echo [ERROR] Build failed. Check the messages above.
    exit /b 1
)

if "%BUILD_MODE%"=="--onefile" (
    if not exist "dist\%BUILD_NAME%.exe" (
        echo [ERROR] Build finished but executable is missing in dist.
        exit /b 1
    )
) else (
    if not exist "dist\%BUILD_NAME%" (
        echo [ERROR] Build finished but output folder is missing in dist.
        exit /b 1
    )
)

rem -- tosu loader overlay, shipped next to the executable --
if exist "tosu_overlay\DanOverlay\index.html" (
    if not exist "dist\tosu_overlay\DanOverlay" mkdir "dist\tosu_overlay\DanOverlay"
    copy /y "tosu_overlay\DanOverlay\*.*" "dist\tosu_overlay\DanOverlay\" >nul
)

rem -- Prepare Distribution (onedir files) --
if "%BUILD_MODE%"=="--onedir" (
    if exist "src\04_packaging_and_launch\run.bat" copy /y "src\04_packaging_and_launch\run.bat" "dist\%BUILD_NAME%\run.bat" >nul
)

echo.
echo [OK] Build complete.
if "%BUILD_MODE%"=="--onefile" (
    echo      - dist\%BUILD_NAME%.exe
) else (
    echo      - dist\%BUILD_NAME%\
)
echo.
if "%BUILD_MODE%"=="--onefile" (
    echo      To distribute: share only the single executable above.
) else (
    echo      To distribute: share the dist\%BUILD_NAME%\ folder.
    echo      Users only need to open run.bat ^(or launch the .exe directly^).
)
echo      No Python installation or dependencies are required.
echo.
endlocal
