@echo off
cd /d "%~dp0"
python -I -B integrations.py enable claude
if errorlevel 1 pause
