@echo off
setlocal
cd /d "%~dp0"
where py >nul 2>nul
if not errorlevel 1 (
  py -3 editcheck_gui.py
) else (
  python editcheck_gui.py
)
if errorlevel 1 (
  echo.
  echo Could not start EditCheck. Install Python 3 with Tkinter, and FFmpeg with PATH configured.
  pause
)
