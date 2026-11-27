@echo off
cd /d "%~dp0"
py -m pip install -r requirements.txt
if errorlevel 1 (
  echo Could not install dependencies. Make sure Python and pip are installed.
  pause
  exit /b 1
)
py main.py
if errorlevel 1 pause
