@echo off
cd /d "%~dp0"
.venv\Scripts\python daily.py
if errorlevel 1 pause
