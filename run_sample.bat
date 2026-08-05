@echo off
cd /d "%~dp0"
echo Running The Hobbit Sealed Optimizer... please wait.
echo Benchmark-calibrated three-color analysis can take about 15-45 seconds on deeper pools.
echo.
py run_optimizer.py sample_pool.txt
pause
