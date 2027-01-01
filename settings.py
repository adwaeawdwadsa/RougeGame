# settings.py
try:
    import pygame
except ImportError:  # 无头/服务端环境允许导入配置常量
    pygame = None
import os
import sys

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# PyInstaller 打包后路径适配
# BASE_DIR  → 只读资源目录（图片、音效、字体），打包后指向 _MEIPASS
# DATA_DIR  → 可写数据目录（存档、配置），打包后指向 exe 所在目录
if getattr(sys, 'frozen', False):
    BASE_DIR = sys._MEIPASS
    DATA_DIR = os.path.dirname(sys.executable)
else:
    DATA_DIR = BASE_DIR

# 游戏版本号（语义化版本：主版本.次版本.修订号）
GAME_VERSION = "1.10.0"

# 窗口设置
SCREEN_WIDTH = 1280
SCREEN_HEIGHT = 720
FPS = 60

# 最小窗口尺寸（低于此值成就/装备等界面布局会错乱）
MIN_WINDOW_WIDTH = 960
MIN_WINDOW_HEIGHT = 600

# 预设界面大小（首项为游戏启动时的默认窗口大小）
SCREEN_SIZES = [
    {'name': '启动默认', 'width': SCREEN_WIDTH, 'height': SCREEN_HEIGHT},
    {'name': '1080p', 'width': 1920, 'height': 1080},
    {'name': '2K', 'width': 2560, 'height': 1440},
    {'name': '960x600', 'width': 960, 'height': 600},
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
    'BG_COLOR': (16, 13, 11),
    'PANEL_BG': (38, 31, 26, 200),
    'HP_RED': (220, 40, 40),
    'HP_GREEN': (40, 220, 40),
    'MP_BLUE': (40, 120, 220),
    'ORANGE': (230, 140, 40),
    'CYAN': (80, 200, 220),
    'YELLOW': (230, 210, 80),
    'PURPLE': (180, 100, 220),
    # Panel / background tokens（暖色青铜底，与界面贴图统一）
    'OVERLAY': (10, 8, 6),
    'PANEL_DARK': (24, 19, 16),
    'PANEL_MID': (38, 31, 26),
    'SLOT_BG': (44, 36, 30),
    'SLOT_BG_ALT': (46, 38, 31),
    'PANEL_LIGHT': (58, 47, 39),
    'SELECTED_BG': (78, 56, 36),
    'SELECTED_BG_ALT': (84, 60, 38),
    'HIGHLIGHT_BORDER': (150, 122, 88),
    # Status effect colors
    'POISON_GREEN': (100, 200, 50),
    'ATK_UP': (255, 200, 100),
    'ATK_DOWN': (200, 100, 100),
    'DEF_UP': (100, 200, 255),
    'DEF_DOWN': (200, 100, 200),
    'STUN_YELLOW': (255, 255, 100),
    'SHIELD_BLUE': (180, 220, 255),
    # Skill type colors
    'SKILL_PHYSICAL': (200, 150, 80),
    'SKILL_FIRE': (255, 100, 50),
    'SKILL_ICE': (100, 180, 255),
    'SKILL_LIGHTNING': (255, 230, 80),
    'SKILL_HEAL': (100, 255, 100),
    'SKILL_BUFF': (255, 200, 100),
    'SKILL_POISON': (150, 220, 50),
    'SKILL_SHADOW': (170, 90, 255),
    'SKILL_DEBUFF': (200, 100, 200),
    'SKILL_MULTI': (255, 180, 80),
    'SKILL_DRAIN': (200, 80, 200),
    'SKILL_CLEANSE': (150, 255, 200),
    # Utility colors
    'EXP_BAR': (100, 100, 200),
    'ENEMY_NAME': (255, 200, 150),
    'FLOOR_GRAY': (200, 200, 200),
    'ERROR_RED': (255, 100, 100),
    'ERROR_RED_ALT': (220, 80, 80),
}

# UI布局比例 (基于窗口尺寸动态计算)
UI_RATIOS = {
    'TOP_BAR_HEIGHT': 0.145,     # 顶部状态栏（容纳名字/HP/MP/EXP 分层）
    'BATTLE_AREA_TOP': 0.145,    # 战斗区域起始
    'BATTLE_AREA_BOTTOM': 0.72,  # 战斗区域结束
    'LOG_AREA_HEIGHT': 0.18,     # 日志区域高度
    'ACTION_BAR_HEIGHT': 0.10,   # 操作栏高度
}

# 字体
FONT_SIZES = {
    'TINY': 14,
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
    {'name': '窗口模式', 'flag': pygame.RESIZABLE if pygame is not None else 0},
]

# 游戏设置（默认值）
GAME_SETTINGS = {
    'sound_volume': 100,     # 音效音量 (0-100)
    'music_source': 'bgm',   # 音乐来源: bgm / off / local / external
    'music_volume': 60,      # 音乐音量 (0-100)
    'music_folder': '',      # 本地音乐文件夹路径
    'text_speed': 'normal',  # 文字速度: slow, normal, fast
    'auto_save': True,       # 自动保存
    'show_tips': True,       # 显示提示
    'difficulty': 'normal',  # 难度: easy, normal, hard
    'screen_size': 0,        # 界面大小索引: 0-启动默认, 1-1080p, 2-2K, 3-960x600, 4-全屏
    'window_mode': 0,        # 窗口模式索引: 0-窗口, 1-全屏窗口, 2-全屏
    'show_fps': False,       # 显示帧率
    'battle_animation': True, # 战斗动画
    'battle_speed': 1,       # 战斗速度倍率: 1 / 2 / 3
    'reduce_flash': False,   # 减少闪烁与淡入过渡
    'high_contrast': False,  # 高对比度界面
}

# 设置配置文件路径（可写，使用 DATA_DIR）
SETTINGS_FILE = os.path.join(DATA_DIR, 'config', 'settings.json')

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
    'EFFECT_IMAGES': os.path.join(ASSETS_DIR, 'images', 'effects'),
    'UI': os.path.join(ASSETS_DIR, 'images', 'ui'),
    'MUSIC': os.path.join(ASSETS_DIR, 'sounds', 'music'),
    'EFFECTS': os.path.join(ASSETS_DIR, 'sounds', 'effects'),
}