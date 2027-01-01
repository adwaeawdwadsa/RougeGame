@echo off
cd /d e:\pygame

echo ============================================================
echo   Build Script - Meat Pigeon RPG
echo ============================================================
echo.

echo [1/3] Converting icon (PNG to ICO)...
python convert_icon.py
if not exist "assets\images\ui\icons\icon.ico" (
    echo   [WARN] Icon conversion failed, continuing...
)

echo [2/3] Building exe with PyInstaller...
if exist "dist\肉鸽RPG\肉鸽RPG.exe" (
    echo   exe already exists, skipping PyInstaller.
    echo   (Delete dist\ folder to force rebuild)
) else (
    python -m PyInstaller 肉鸽RPG.spec --clean --noconfirm
    if %errorlevel% neq 0 (
        echo   [ERROR] PyInstaller build failed!
        pause
        exit /b 1
    )
    echo   PyInstaller build succeeded!
)

echo [3/3] Looking for Inno Setup...

set "ISCC="
if exist "C:\Program Files (x86)\Inno Setup 6\ISCC.exe" (
    set "ISCC=C:\Program Files (x86)\Inno Setup 6\ISCC.exe"
) else if exist "C:\Program Files\Inno Setup 6\ISCC.exe" (
    set "ISCC=C:\Program Files\Inno Setup 6\ISCC.exe"
) else (
    for /f "delims=" %%i in ('dir /b /s "C:\Program Files*\Inno*\ISCC.exe" 2^>nul') do (
        set "ISCC=%%i"
    )
)

if not defined ISCC (
    echo   [ERROR] Inno Setup compiler not found!
    pause
    exit /b 1
)

echo   Found: %ISCC%

mkdir installer_output 2>nul
"%ISCC%" setup.iss
if %errorlevel% equ 0 (
    echo.
    echo   ========================================================
    echo   SUCCESS! Installer generated.
    echo   Output: installer_output\
    echo   ========================================================
    dir installer_output\*.exe
) else (
    echo   [ERROR] Installer compilation failed!
    pause
    exit /b 1
)

echo.
pause
