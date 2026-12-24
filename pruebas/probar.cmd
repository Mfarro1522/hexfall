@echo off
chcp 65001 >nul
set "PY=%~dp0..\motor\PFiles64\Freefall\brain\python\python.exe"
set MAL=0
for %%t in ("%~dp0prueba_*.py") do (
  echo == %%~nt
  "%PY%" -I -B "%%t" || set MAL=1
)
if %MAL%==1 (echo HAY FALLOS) else echo TODO BIEN
exit /b %MAL%
