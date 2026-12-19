@echo off
cd /d e:\pygame
set "PYTHON=C:\Users\wdsja\AppData\Local\Python\bin\python.exe"
echo ============================================================
echo   Roguelike RPG Build Script
echo ============================================================
echo.
"%PYTHON%" build_installer.py
echo.
pause
