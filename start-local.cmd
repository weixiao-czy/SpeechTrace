@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Create the project environment first. See README.md.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" ui_entry.py
if errorlevel 1 pause
