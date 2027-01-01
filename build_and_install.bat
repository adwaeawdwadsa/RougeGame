@echo off
chcp 65001 >nul
title 肉鸽RPG 一键打包工具
cd /d %~dp0

echo ============================================================
echo   肉鸽RPG 一键打包工具
echo   本脚本将完成: 图标转换 -> PyInstaller打包 -> Inno Setup编译
echo ============================================================
echo.

REM ------ 检查 Python ------
where python >nul 2>nul
if %errorlevel% neq 0 (
    echo [错误] 未找到 Python, 请先安装 Python 3.8+
    pause
    exit /b 1
)

REM ------ Step 0: 检查依赖 ------
echo [0/4] 检查依赖...
python -c "import PIL" 2>nul
if %errorlevel% neq 0 (
    echo   安装 Pillow...
    pip install Pillow -q
)
python -c "import PyInstaller" 2>nul
if %errorlevel% neq 0 (
    echo   安装 PyInstaller...
    pip install pyinstaller -q
)
echo   依赖检查完成.

REM ------ Step 1: 转换图标 ------
echo [1/4] 转换图标 (PNG -^> ICO)...
python convert_icon.py
if exist "assets\images\ui\icons\icon.ico" (
    echo   图标转换成功.
) else (
    echo   [警告] 图标转换失败, 将使用默认图标.
)

REM ------ Step 2: PyInstaller 打包 ------
echo [2/4] 打包 exe (PyInstaller)...
if exist "dist\肉鸽RPG\肉鸽RPG.exe" (
    echo   已存在 exe, 跳过打包.
    echo   (如需重新打包, 请手动删除 dist\ 目录)
) else (
    python -m PyInstaller 肉鸽RPG.spec --clean --noconfirm
    if %errorlevel% equ 0 (
        echo   PyInstaller 打包成功!
    ) else (
        echo   [错误] PyInstaller 打包失败, 请检查错误信息.
        pause
        exit /b 1
    )
)

REM ------ Step 3: 编译安装程序 ------
echo [3/4] 查找 Inno Setup...
set "ISCC="
if exist "C:\Program Files (x86)\Inno Setup 6\ISCC.exe" (
    set "ISCC=C:\Program Files (x86)\Inno Setup 6\ISCC.exe"
) else if exist "C:\Program Files\Inno Setup 6\ISCC.exe" (
    set "ISCC=C:\Program Files\Inno Setup 6\ISCC.exe"
) else if exist "C:\Program Files (x86)\Inno Setup 5\ISCC.exe" (
    set "ISCC=C:\Program Files (x86)\Inno Setup 5\ISCC.exe"
)

if defined ISCC (
    echo   找到 Inno Setup: %ISCC%
    echo [4/4] 编译安装程序...
    "%ISCC%" setup.iss
    if %errorlevel% equ 0 (
        echo.
        echo   ========================================================
        echo   安装包编译成功!
        echo   位于: installer_output\ 目录
        echo   ========================================================
    ) else (
        echo   [错误] 安装包编译失败.
        pause
        exit /b 1
    )
) else (
    echo [提示] 未找到 Inno Setup.
    echo   请从 https://jrsoftware.org/isinfo.php 下载安装 Inno Setup 6
    echo   安装后重新运行此脚本, 或手动编译 setup.iss
    echo.
    echo   当前 exe 已打包完成, 位于: dist\肉鸽RPG\
)

echo.
pause
