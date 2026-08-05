@echo off
cd /d "%~dp0"
title The Hobbit Sealed Optimizer

py -c "import streamlit" >nul 2>&1
if errorlevel 1 (
    echo ============================================================
    echo STREAMLIT IS NOT INSTALLED YET
    echo ============================================================
    echo.
    echo Double-click setup_app.bat first. You only need to complete
    echo that setup once for this folder.
    echo.
    pause
    exit /b 1
)

py cache_card_images.py --check-only >nul 2>&1
if errorlevel 1 (
    echo ============================================================
    echo CARD PREVIEW CACHE IS INCOMPLETE
    echo ============================================================
    echo.
    echo The optimizer can still run, but some hover previews will be missing.
    echo For full offline previews, close this window and run setup_app.bat
    echo while connected to the internet.
    echo.
    pause
)

echo Starting The Hobbit Sealed Optimizer...
echo Your browser should open automatically in a few seconds.
echo Keep this window open while you use the app.
echo Close this window when you are finished.
echo.

py -m streamlit run app.py --server.headless false --browser.gatherUsageStats false

echo.
echo The Hobbit Sealed Optimizer has stopped.
pause
