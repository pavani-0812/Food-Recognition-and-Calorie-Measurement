@echo off
title NutriVision Launcher
set "PY_EXE=python"
if exist "%~dp0backend\.venv\Scripts\python.exe" (
    set "PY_EXE=%~dp0backend\.venv\Scripts\python.exe"
) else if exist "C:\Program Files\Python310\python.exe" (
    set "PY_EXE=C:\Program Files\Python310\python.exe"
)

echo Starting NutriVision Backend (Flask on port 5055) using %PY_EXE%...
start "NutriVision Backend" cmd /k "cd /d "%~dp0backend" && "%PY_EXE%" run.py"

echo Starting NutriVision Frontend (Vite on port 5175)...
start "NutriVision Frontend" cmd /k "cd /d "%~dp0frontend" && npm run dev"

timeout /t 4 /nobreak > nul
start "" "http://127.0.0.1:5175"
echo NutriVision is launching at http://127.0.0.1:5175
