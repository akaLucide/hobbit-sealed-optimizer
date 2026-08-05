@echo off
cd /d "%~dp0"
title The Hobbit Sealed Optimizer - Setup

echo ============================================================
echo THE HOBBIT SEALED OPTIMIZER - SETUP
echo ============================================================
echo.
echo This setup does two things:
echo   1. Installs/updates the Streamlit interface package.
echo   2. Downloads and caches all 193 Hobbit card previews locally.
echo.
echo Keep your internet connection on while this runs.
echo You only need to complete this setup once for this folder.
echo.

py --version >nul 2>&1
if errorlevel 1 (
    echo ERROR: Python was not found.
    echo Please install Python first, then run this file again.
    pause
    exit /b 1
)

echo Installing Streamlit...
py -m pip install -r requirements.txt
if errorlevel 1 (
    echo.
    echo ERROR: Streamlit installation failed.
    echo Copy the error message above and send it to ChatGPT for help.
    pause
    exit /b 1
)

echo.
echo Caching all 193 card previews for offline use...
echo This may take a minute or two on the first run.
echo.
py cache_card_images.py
if errorlevel 1 (
    echo.
    echo ============================================================
    echo SETUP INCOMPLETE - CARD PREVIEWS ARE NOT FULLY CACHED
    echo ============================================================
    echo.
    echo Make sure you are connected to the internet and run
    echo setup_app.bat again. Existing images will not be re-downloaded.
    echo.
    echo You can copy the error above and send it to ChatGPT for help.
    pause
    exit /b 1
)

echo.
echo ============================================================
echo SETUP COMPLETE
echo ============================================================
echo Streamlit is ready and all 193 card previews are cached locally.
echo You can now close this window and double-click run_app.bat.
echo.
pause
