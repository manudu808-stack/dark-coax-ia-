@echo off
cd /d "%~dp0"
py -3.12 dark-coax.py
if errorlevel 1 (
    echo.
    echo Impossible de lancer DARK COAX.
    echo Verifie que Python 3.12 ou plus est installe.
    pause
