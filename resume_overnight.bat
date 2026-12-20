@echo off
rem Starts the overnight run, or resumes it after a crash or restart. Safe to double-click twice.
cd /d "%~dp0"
start "" ".venv\Scripts\pythonw.exe" experiments\overnight.py %*
echo Started in the background. You can close this window.
echo Progress: data\runs\main\status.txt
timeout /t 8 >nul
