# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller 打包配置 — 肉鸽RPG
用法: python -m PyInstaller 肉鸽RPG.spec
"""
import os

PROJECT_DIR = os.path.abspath('.')

a = Analysis(
    ['main.py'],
    pathex=[PROJECT_DIR],
    binaries=[],
    datas=[
        # 只读资源：图片、音效、字体（打包到 _internal/assets/）
        (os.path.join(PROJECT_DIR, 'assets'), 'assets'),
    ],
    hiddenimports=[
        'pygame._sdl2',
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        # 大型 ML 依赖（运行时不需要）
        'torch', 'transformers', 'numpy', 'PIL', 'Pillow',
        'matplotlib', 'tkinter', 'pytest', 'sphinx',
        'jinja2', 'docutils', 'Pygments', 'rich', 'click',
        'huggingface_hub', 'safetensors', 'sympy', 'mpmath',
        'networkx', 'fsspec', 'tokenizers', 'tqdm',
    ],
    noarchive=False,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='肉鸽RPG',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    icon=os.path.join(PROJECT_DIR, 'assets', 'images', 'ui', 'icon.ico'),
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    name='肉鸽RPG',
)
