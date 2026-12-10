@echo off
rem Windows launcher: double-click to update the minimap (extra arguments are passed on).
setlocal
cd /d "%~dp0"
where py >nul 2>nul
if %errorlevel%==0 (
    py -3 update_minimap.py %*
) else (
    python update_minimap.py %*
)
echo.
pause
