# settings.py
import pygame
import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# 窗口设置
SCREEN_WIDTH = 1280
SCREEN_HEIGHT = 720
FPS = 60

# 预设界面大小
SCREEN_SIZES = [
    {'name': '720p', 'width': 1280, 'height': 720},
    {'name': '1080p', 'width': 1920, 'height': 1080},
    {'name': '2K', 'width': 2560, 'height': 1440},
    {'name': '800x600', 'width': 800, 'height': 600},
    {'name': '全屏', 'width': 0, 'height': 0},  # 0表示全屏
]

# 颜色
COLORS = {
    'WHITE': (255, 255, 255),
    'BLACK': (0, 0, 0),
    'RED': (200, 50, 50),
    'GREEN': (50, 200, 50),
    'BLUE': (50, 50, 200),
    'DARK_BLUE': (30, 30, 120),
    'GOLD': (200, 170, 50),
    'GRAY': (100, 100, 100),
    'LIGHT_GRAY': (180, 180, 180),
    'DARK_GRAY': (60, 60, 60),
    'BG_COLOR': (20, 20, 40),
    'PANEL_BG': (40, 40, 60, 200),
    'HP_RED': (220, 40, 40),
    'HP_GREEN': (40, 220, 40),
    'MP_BLUE': (40, 120, 220),
}

# UI布局比例 (基于窗口尺寸动态计算)
UI_RATIOS = {
    'TOP_BAR_HEIGHT': 0.12,      # 顶部状态栏
    'BATTLE_AREA_TOP': 0.12,     # 战斗区域起始
    'BATTLE_AREA_BOTTOM': 0.72,  # 战斗区域结束
    'LOG_AREA_HEIGHT': 0.18,     # 日志区域高度
    'ACTION_BAR_HEIGHT': 0.10,   # 操作栏高度
}

# 字体
FONT_SIZES = {
    'SMALL': 16,
    'MEDIUM': 22,
    'LARGE': 28,
    'TITLE': 36,
}

# 中文字体列表（按优先级排序）
CHINESE_FONT_NAMES = [
    'SimHei',       # 黑体
    'Microsoft YaHei',  # 微软雅黑
    'SimSun',       # 宋体
    'KaiTi',        # 楷体
    'STHeiti',      # 华文黑体
    'STSong',       # 华文宋体
    'WenQuanYi Micro Hei',  # 文泉驿微米黑
    'Noto Sans CJK SC',     # Noto Sans CJK SC
]

# 战斗相关
MAX_LOG_MESSAGES = 50

# 窗口模式选项
WINDOW_MODES = [
    {'name': '窗口模式', 'flag': pygame.RESIZABLE},
]

# 游戏设置（默认值）
GAME_SETTINGS = {
    'music_volume': 80,      # 音乐音量 (0-100)
    'sound_volume': 100,     # 音效音量 (0-100)
    'text_speed': 'normal',  # 文字速度: slow, normal, fast
    'auto_save': True,       # 自动保存
    'show_tips': True,       # 显示提示
    'difficulty': 'normal',  # 难度: easy, normal, hard
    'screen_size': 1,        # 界面大小索引: 0-小, 1-标准, 2-大, 3-全屏
    'window_mode': 0,        # 窗口模式索引: 0-窗口, 1-全屏窗口, 2-全屏
    'show_fps': False,       # 显示帧率
    'battle_animation': True, # 战斗动画
}

# 设置配置文件路径
SETTINGS_FILE = os.path.join(BASE_DIR, 'config', 'settings.json')

# 资源路径
ASSETS_DIR = os.path.join(BASE_DIR, 'assets')

PATHS = {
    'IMAGES': os.path.join(ASSETS_DIR, 'images'),
    'SOUNDS': os.path.join(ASSETS_DIR, 'sounds'),
    'FONTS': os.path.join(ASSETS_DIR, 'fonts'),
    'CHARACTERS': os.path.join(ASSETS_DIR, 'images', 'characters'),
    'ENEMIES': os.path.join(ASSETS_DIR, 'images', 'enemies'),
    'ITEMS': os.path.join(ASSETS_DIR, 'images', 'items'),
    'BACKGROUNDS': os.path.join(ASSETS_DIR, 'images', 'backgrounds'),
    'UI': os.path.join(ASSETS_DIR, 'images', 'ui'),
    'MUSIC': os.path.join(ASSETS_DIR, 'sounds', 'music'),
    'EFFECTS': os.path.join(ASSETS_DIR, 'sounds', 'effects'),
}