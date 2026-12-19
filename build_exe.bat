@echo off
chcp 65001 >nul
cd /d e:\pygame
python -m PyInstaller 肉鸽RPG.spec --clean --noconfirm
pause
