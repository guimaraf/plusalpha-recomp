@echo off
rem Abre o Model View (visualizador 3D e editor de paletas dos lutadores).
setlocal
set "PY=%~dp0..\..\tools\python\python.exe"
if not exist "%PY%" set "PY=python"
"%PY%" "%~dp0model_view\model_view.py" %*
if errorlevel 1 pause
