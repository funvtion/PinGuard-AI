@echo off
cd /d "%~dp0"
python qwen_start.py
if errorlevel 1 pause
