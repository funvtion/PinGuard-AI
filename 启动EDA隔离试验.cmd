@echo off
cd /d "%~dp0"
python tools/eda_lab.py
if errorlevel 1 pause
