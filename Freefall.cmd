@echo off
chcp 65001 >nul
title Freefall
"%~dp0motor\PFiles64\Freefall\brain\python\python.exe" -I -B "%~dp0lanzador.py" %*
if errorlevel 2 pause
