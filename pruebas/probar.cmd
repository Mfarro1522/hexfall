@echo off
chcp 65001 >nul
"%~dp0..\motor\PFiles64\Freefall\brain\python\python.exe" -I -B -X utf8 "%~dp0todas.py"
exit /b %ERRORLEVEL%
