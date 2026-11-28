@echo off
chcp 65001 >nul
cd /d "%~dp0\.."
py -3 -m unittest discover -s ming_official/tests -v
pause
