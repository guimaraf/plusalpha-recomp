@echo off
rem Abre o Model View 2 (lutadores do Street Fighter EX2 Plus).
setlocal
set "PY=%~dp0..\..\tools\python\python.exe"
if not exist "%PY%" set "PY=python"
"%PY%" "%~dp0model_view2\model_view2.py" %*
if errorlevel 1 pause
