# -*- coding: utf-8 -*-
"""
Roguelike RPG - Build & Installer Script

Usage:
  python build_installer.py

This script:
  1. Auto-installs missing dependencies (PyInstaller, Pillow)
  2. Converts icon PNG to ICO
  3. Packages exe with PyInstaller
  4. Compiles installer with Inno Setup
"""

import os
import sys
import subprocess
from pathlib import Path

PROJECT_DIR = Path(__file__).parent
ICON_PNG = PROJECT_DIR / "assets" / "images" / "ui" / "icons" / "icon.png"
ICON_ICO = PROJECT_DIR / "assets" / "images" / "ui" / "icons" / "icon.ico"
SPEC_FILE = PROJECT_DIR / "肉鸽RPG.spec"
DIST_DIR = PROJECT_DIR / "dist" / "肉鸽RPG"
SETUP_ISS = PROJECT_DIR / "setup.iss"
INSTALLER_OUTPUT = PROJECT_DIR / "installer_output"


def pip_install(package):
    """Install a Python package via pip"""
    print(f"  Installing {package}...")
    result = subprocess.run(
        [sys.executable, "-m", "pip", "install", package],
        capture_output=True, text=True
    )
    if result.returncode == 0:
        print(f"  [OK] {package} installed.")
        return True
    else:
        print(f"  [FAIL] Failed to install {package}: {result.stderr}")
        return False


def ensure_dependency(module_name, pip_name=None):
    """Ensure a dependency is installed"""
    if pip_name is None:
        pip_name = module_name
    try:
        __import__(module_name.replace("-", "_"))
        return True
    except ImportError:
        return pip_install(pip_name)


def convert_icon():
    """Convert PNG icon to ICO format"""
    print("[Step 1] Converting icon...")
    try:
        from PIL import Image
    except ImportError:
        if not ensure_dependency("PIL", "Pillow"):
            return False
        from PIL import Image

    if not ICON_PNG.exists():
        print(f"  [WARN] Icon file not found: {ICON_PNG}")
        return False

    img = Image.open(ICON_PNG)
    sizes = [(16, 16), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)]
    icon_images = [img.resize(size, Image.LANCZOS) for size in sizes]
    icon_images[0].save(
        ICON_ICO,
        format='ICO',
        sizes=[(s.width, s.height) for s in icon_images],
        append_images=icon_images[1:]
    )
    print(f"  [OK] Icon saved: {ICON_ICO}")
    return True


def build_exe():
    """Build exe with PyInstaller"""
    print("[Step 2] Building exe with PyInstaller...")

    if DIST_DIR.exists() and (DIST_DIR / "肉鸽RPG.exe").exists():
        print("  exe already exists, skipping PyInstaller.")
        return True

    if not SPEC_FILE.exists():
        print(f"  [ERROR] Spec file not found: {SPEC_FILE}")
        return False

    if not ensure_dependency("PyInstaller", "pyinstaller"):
        return False

    result = subprocess.run(
        [sys.executable, "-m", "PyInstaller", str(SPEC_FILE), "--clean", "--noconfirm"],
        cwd=PROJECT_DIR,
        timeout=600
    )
    if result.returncode == 0:
        print("  [OK] PyInstaller build successful!")
        return True
    else:
        print("  [ERROR] PyInstaller build failed!")
        return False


def find_iscc():
    """Find Inno Setup compiler"""
    search_paths = [
        r"D:\Inno Setup 6\ISCC.exe",
        r"C:\Program Files (x86)\Inno Setup 6\ISCC.exe",
        r"C:\Program Files\Inno Setup 6\ISCC.exe",
        r"C:\Program Files (x86)\Inno Setup 5\ISCC.exe",
        r"D:\Inno Setup 5\ISCC.exe",
        r"E:\Inno Setup 6\ISCC.exe",
        r"E:\Inno Setup 5\ISCC.exe",
    ]
    for p in search_paths:
        if os.path.exists(p):
            return p
    for drive in ["C:/", "D:/", "E:/"]:
        for pattern in ["Program Files*Inno*Setup*/ISCC.exe", "Inno Setup*/ISCC.exe"]:
            paths = list(Path(drive).glob(pattern))
            if paths:
                return str(paths[0])
    return None


def build_installer():
    """Compile installer with Inno Setup"""
    print("[Step 3] Compiling installer...")

    iscc = find_iscc()
    if not iscc:
        print("  [SKIP] Inno Setup not found.")
        print("         Install from: https://jrsoftware.org/isinfo.php")
        print("         Or compile setup.iss manually with ISCC.exe")
        return None

    print(f"  Using: {iscc}")

    if not DIST_DIR.exists():
        print(f"  [ERROR] dist/ folder not found. Build exe first.")
        return None

    INSTALLER_OUTPUT.mkdir(exist_ok=True)

    result = subprocess.run(
        [iscc, str(SETUP_ISS)],
        cwd=PROJECT_DIR,
        timeout=120
    )
    if result.returncode == 0:
        print("  [OK] Installer compiled successfully!")
        return True
    else:
        print("  [ERROR] Installer compilation failed!")
        return False


def main():
    print()
    print("=" * 55)
    print("  Roguelike RPG - Build & Installer Tool")
    print("=" * 55)
    print()

    # Step 1: Icon
    convert_icon()

    # Step 2: Exe
    exe_ok = build_exe()
    if not exe_ok:
        print()
        print("[WARN] exe build failed, will try to continue...")

    # Step 3: Installer
    inst_ok = build_installer()

    print()
    print("=" * 55)
    if inst_ok:
        print("  DONE! Installer is in installer_output/ folder.")
    else:
        print("  Some steps not completed. Check messages above.")
    print("=" * 55)
    print()


if __name__ == "__main__":
    main()
