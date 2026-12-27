@echo off
cd /d "%~dp0"
"C:\Program Files\Python310\python.exe" app.py
if errorlevel 1 pause
