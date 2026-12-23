@echo off
cd /d "%~dp0"
py -3.12 COAX_IA.py
if errorlevel 1 (
    echo.
    echo Impossible de lancer COAX IA.
    echo Verifie que Python 3.12 est installe et que Ollama est demarre.
    pause
)
