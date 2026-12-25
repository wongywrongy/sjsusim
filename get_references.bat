@echo off
cd /d "%~dp0"
where py >nul 2>nul && (py -3 tools\fetch_refs.py & goto end)
where python >nul 2>nul && (python tools\fetch_refs.py & goto end)
echo Python was not found. Install it from python.org, then run this again.
:end
echo.
pause
