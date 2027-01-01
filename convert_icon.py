# -*- coding: utf-8 -*-
"""将 icon.png 转换为 icon.ico (多尺寸)"""
import sys
from pathlib import Path

try:
    from PIL import Image
except ImportError:
    print("请先安装 Pillow: pip install Pillow")
    sys.exit(1)

project_dir = Path(__file__).parent
icon_png = project_dir / "assets" / "images" / "ui" / "icons" / "icon.png"
icon_ico = project_dir / "assets" / "images" / "ui" / "icons" / "icon.ico"

if not icon_png.exists():
    print(f"找不到图标: {icon_png}")
    sys.exit(1)

img = Image.open(icon_png)
sizes = [(16, 16), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)]
icon_images = [img.resize(size, Image.LANCZOS) for size in sizes]

icon_images[0].save(
    icon_ico,
    format='ICO',
    sizes=[(s.width, s.height) for s in icon_images],
    append_images=icon_images[1:]
)
print(f"ICO 图标生成成功: {icon_ico}")
print(f"包含尺寸: {[str(s[0])+'x'+str(s[1]) for s in sizes]}")
