@echo off
setlocal EnableExtensions
cd /d "%~dp0"
title Zhirnoos Builder
color 0A
echo.
echo  =====================================================
echo     ZHIRNOOS BUILDER  -  makes the Zhirnoos folder
echo     (Zhirnoos.exe for After Effects + desktop app)
echo  =====================================================
echo.

rem ---------- 0. Not inside Program Files ----------
echo "%CD%" | find /i "Program Files" >nul
if not errorlevel 1 goto :err_progfiles

rem ---------- 1. Find a working Python ----------
set "PY="
python -c "import sys" >nul 2>nul && set "PY=python"
if defined PY goto :py_ok
py -3 -c "import sys" >nul 2>nul && set "PY=py -3"
:py_ok
if not defined PY goto :err_python
for /f "delims=" %%V in ('%PY% -c "import sys;print(sys.version.split()[0])"') do set "PYVER=%%V"
echo  [OK] Python %PYVER%

rem ---------- 2. Check files ----------
if not exist "Zhirnoos.pyw" goto :err_pyw
echo  [OK] Zhirnoos.pyw

if not exist "ffmpeg.exe" for /f "delims=" %%F in ('where ffmpeg 2^>nul') do if not exist "ffmpeg.exe" copy /y "%%F" "ffmpeg.exe" >nul
if not exist "ffmpeg.exe" if exist "C:\ffmpeg\bin\ffmpeg.exe" copy /y "C:\ffmpeg\bin\ffmpeg.exe" "ffmpeg.exe" >nul
if not exist "ffmpeg.exe" goto :err_ffmpeg
echo  [OK] ffmpeg.exe

set "ICON="
if exist "Zhirnoos.ico" set ICON=--icon "Zhirnoos.ico" --add-data "Zhirnoos.ico;."
if exist "Zhirnoos.ico" echo  [OK] Zhirnoos.ico
if not exist "Zhirnoos.ico" echo  [!]  Zhirnoos.ico not found - building without icon

rem ---------- 3. Build type ----------
echo.
echo  Build type:
echo    L = Light  (recommended - all languages, about 400 MB)
echo    F = Full   (adds Kurdish SORANI speech - several GB, much slower)
choice /c LF /n /m "  Press L or F: "
set "FULL="
if errorlevel 2 set "FULL=1"

set "LOG=%CD%\build_log.txt"
echo Zhirnoos build %DATE% %TIME% > "%LOG%"

rem ---------- 4. Clean build environment (only what Zhirnoos needs) ----------
set "ENV=%CD%\zbuild_env"
set "VPY=%ENV%\Scripts\python.exe"
echo.
echo  [1/4] Creating a clean build environment...
if not exist "%VPY%" %PY% -m venv "%ENV%" >> "%LOG%" 2>&1
if not exist "%VPY%" goto :fail

echo  [2/4] Installing packages into it (5-10 minutes, needs internet)...
"%VPY%" -m pip install -U pip >> "%LOG%" 2>&1
"%VPY%" -m pip install -U pyinstaller faster-whisper numpy PyQt6 deep-translator >> "%LOG%" 2>&1
if errorlevel 1 goto :fail
if not defined FULL goto :build
"%VPY%" -m pip install -U transformers torch >> "%LOG%" 2>&1
if errorlevel 1 goto :fail

rem ---------- 5. Build (high recursion limit + big stack) ----------
:build
echo  [3/4] Building Zhirnoos.exe (5-20 minutes, please wait)...
if exist "build" rmdir /s /q "build"
if exist "dist\Zhirnoos" rmdir /s /q "dist\Zhirnoos"

set RUNPI="%VPY%" -c "import sys,threading;sys.setrecursionlimit(50000);threading.stack_size(200*1024*1024);import PyInstaller.__main__ as m;t=threading.Thread(target=m.run,args=(sys.argv[1:],));t.start();t.join()"
set COMMON=--noconfirm --clean --onedir --noconsole --name Zhirnoos %ICON% --add-binary "ffmpeg.exe;." --collect-all faster_whisper --collect-all ctranslate2 --collect-all onnxruntime --exclude-module whisper --exclude-module tensorflow --exclude-module matplotlib --exclude-module IPython

if defined FULL goto :build_full
%RUNPI% %COMMON% --exclude-module torch --exclude-module transformers Zhirnoos.pyw >> "%LOG%" 2>&1
goto :check

:build_full
%RUNPI% %COMMON% --collect-all transformers --copy-metadata torch --copy-metadata tokenizers --copy-metadata huggingface-hub --copy-metadata safetensors --copy-metadata tqdm --copy-metadata regex --copy-metadata requests --copy-metadata packaging --copy-metadata filelock --copy-metadata numpy --copy-metadata pyyaml Zhirnoos.pyw >> "%LOG%" 2>&1

:check
if not exist "dist\Zhirnoos\Zhirnoos.exe" goto :fail

rem ---------- 6. Done ----------
echo  [4/4] Done!
echo.
echo  =====================================================
echo   SUCCESS - your engine folder is here:
echo   %CD%\dist\Zhirnoos
echo.
echo   Copy that whole "Zhirnoos" folder next to Zhirnoos.jsx
echo   in After Effects' ScriptUI Panels folder.
echo  =====================================================
explorer "%CD%\dist"
pause
exit /b 0

:err_progfiles
echo  [X] Please do NOT run this inside Program Files.
echo      Make a folder like C:\Zhirnoos_build and run it there.
goto :fail_nolog

:err_python
echo  [X] Python was not found.
echo      Install Python from python.org and tick "Add python.exe to PATH".
goto :fail_nolog

:err_pyw
echo  [X] Zhirnoos.pyw is not in this folder:
echo      %CD%
goto :fail_nolog

:err_ffmpeg
echo  [X] ffmpeg.exe was not found. Put ffmpeg.exe in this folder:
echo      %CD%
goto :fail_nolog

:fail
echo.
echo  [X] Build failed. Opening build_log.txt -
echo      send the LAST part of it to Claude.
start "" notepad "%LOG%"
pause
exit /b 1

:fail_nolog
echo.
pause
exit /b 1
