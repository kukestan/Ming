@echo off
chcp 65001 >nul
cd /d "%~dp0\.."
py -3 -m ming_official.main
if errorlevel 1 pause
