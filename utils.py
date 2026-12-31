# utils.py
try:
    import pygame
except ImportError:  # 无头/服务端环境允许仅使用核心工具函数
    pygame = None
import random
import json
import os
from settings import COLORS, FONT_SIZES, GAME_SETTINGS, SETTINGS_FILE, PATHS, SCREEN_SIZES

_font_cache = {}
_font_path_cache = None
_pixel_font_cache = {}
_pixel_font_path_cache = None

# 标题与战斗数字使用的内置中文像素字体（fusion-pixel-font, MIT/OFL）
PIXEL_FONT_FILENAME = 'fusion-pixel-12px-proportional-zh_hans.ttf'
PIXEL_FONT_BASE_PX = 12


def get_settings_scroll_metrics(height, item_count):
    """返回设置界面列表的统一布局与滚动参数，供绘制、滚轮和键盘共用。"""
    item_height = int(height * 0.06)
    item_spacing = int(height * 0.02)
    start_y = int(height * 0.18)
    visible_bottom = height - int(height * 0.25)
    visible_height = max(1, visible_bottom - start_y)
    content_height = item_count * (item_height + item_spacing)
    max_scroll = max(0, content_height - visible_height)
    return {
        'item_height': item_height,
        'item_spacing': item_spacing,
        'start_y': start_y,
        'visible_bottom': visible_bottom,
        'visible_height': visible_height,
        'content_height': content_height,
        'max_scroll': max_scroll,
    }


def center_window(target_width=None, target_height=None):
    """将当前游戏窗口移动到主屏幕中央（Windows 平台，全屏时跳过）。

    切换分辨率后窗口可能尚未完成尺寸更新，因此优先按目标分辨率 + 窗口边框
    尺寸计算居中位置，避免按旧窗口尺寸居中导致窗口偏右下角。
    """
    if pygame is None or os.name != 'nt':
        return
    try:
        surface = pygame.display.get_surface()
        if surface is None:
            return
        if surface.get_flags() & pygame.FULLSCREEN:
            return
        hwnd = (pygame.display.get_wm_info() or {}).get('window')
        if not hwnd:
            return
        import ctypes
        from ctypes import wintypes
        user32 = ctypes.windll.user32
        # 显式声明参数类型，避免 64 位下句柄/坐标被截断导致移动窗口失败
        user32.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
        user32.GetWindowRect.restype = wintypes.BOOL
        user32.GetClientRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
        user32.GetClientRect.restype = wintypes.BOOL
        user32.GetSystemMetrics.argtypes = [ctypes.c_int]
        user32.GetSystemMetrics.restype = ctypes.c_int
        user32.SetWindowPos.argtypes = [wintypes.HWND, wintypes.HWND, ctypes.c_int, ctypes.c_int,
                                        ctypes.c_int, ctypes.c_int, ctypes.c_uint]
        user32.SetWindowPos.restype = wintypes.BOOL
        rect = wintypes.RECT()
        if not user32.GetWindowRect(hwnd, ctypes.byref(rect)):
            return
        client_rect = wintypes.RECT()
        if not user32.GetClientRect(hwnd, ctypes.byref(client_rect)):
            return
        outer_w = rect.right - rect.left
        outer_h = rect.bottom - rect.top
        client_w = client_rect.right - client_rect.left
        client_h = client_rect.bottom - client_rect.top
        if target_width is None or target_height is None:
            target_width, target_height = surface.get_size()
        if target_width <= 0 or target_height <= 0:
            target_width, target_height = client_w, client_h
        border_w = max(0, outer_w - client_w)
        border_h = max(0, outer_h - client_h)
        win_w = target_width + border_w
        win_h = target_height + border_h
        screen_w = user32.GetSystemMetrics(0)
        screen_h = user32.GetSystemMetrics(1)
        if win_w <= 0 or win_h <= 0 or screen_w <= 0 or screen_h <= 0:
            return
        x = max(0, (screen_w - win_w) // 2)
        y = max(0, (screen_h - win_h) // 2)
        swp_no_size = 0x0001
        swp_no_zorder = 0x0004
        swp_no_activate = 0x0010
        moved = user32.SetWindowPos(hwnd, None, x, y, 0, 0,
                                    swp_no_size | swp_no_zorder | swp_no_activate)
        if not moved:
            try:
                from pygame._sdl2.video import Window
                sdl_window = Window.from_display_module()
                sdl_window.position = (x + (outer_w - client_w) // 2, y + (outer_h - client_h))
            except Exception:
                pass
    except Exception:
        pass


def get_ui_scale():
    """按当前窗口高度计算 UI 缩放系数（720p=1.0，范围 0.9–1.8）。"""
    surface = pygame.display.get_surface()
    if surface is None:
        return 1.0
    try:
        height = surface.get_height()
    except Exception:
        return 1.0
    if height <= 0:
        return 1.0
    return max(0.9, min(1.8, height / 720.0))


def _resolve_font_path():
    """优先使用项目内置中文字体，其次回退到系统字体。"""
    global _font_path_cache
    if _font_path_cache is not None:
        return _font_path_cache
    bundled = PATHS.get('FONTS', '')
    candidates = [
        os.path.join(bundled, 'SourceHanSansCN-Normal.ttf'),
        os.path.join(bundled, 'NotoSansSC-Regular.ttf'),
        os.path.join(bundled, 'NotoSansSC-VF.ttf'),
        os.path.join(bundled, 'simhei.ttf'),
    ]
    system_fonts = "C:/Windows/Fonts/"
    for name in ("SourceHanSansCN-Normal.ttf", "simhei.ttf", "msyh.ttc",
                 "simsun.ttc", "kaiu.ttf", "stheititc.ttc", "stsong.ttc"):
        candidates.append(os.path.join(system_fonts, name))
    for path in candidates:
        if path and os.path.exists(path):
            _font_path_cache = path
            return path
    _font_path_cache = ''
    return ''

def wrap_text(text, font, max_width):
    """将文本按最大宽度换行，返回行文本列表。支持中文按字符换行。"""
    if not text:
        return ['']
    lines = []
    current = ''
    for ch in text:
        test = current + ch
        if font.size(test)[0] > max_width:
            if current:
                lines.append(current)
            current = ch
        else:
            current = test
    if current:
        lines.append(current)
    return lines

def _resolve_pixel_font_path():
    """优先使用内置 fusion-pixel-font 中文像素字体，缺失时回退到正文字体。"""
    global _pixel_font_path_cache
    if _pixel_font_path_cache is not None:
        return _pixel_font_path_cache
    bundled = PATHS.get('FONTS', '')
    pixel_path = os.path.join(bundled, PIXEL_FONT_FILENAME)
    if os.path.exists(pixel_path):
        _pixel_font_path_cache = pixel_path
    else:
        _pixel_font_path_cache = _resolve_font_path()
    return _pixel_font_path_cache


def get_pixel_font(size_key='MEDIUM', base_size=None):
    """获取像素字体（标题/战斗数字），字号按窗口高度缩放并对齐到 12px 整数倍。"""
    if base_size is None:
        base_size = FONT_SIZES.get(size_key, 22)
    scale = get_ui_scale()
    raw_size = max(PIXEL_FONT_BASE_PX, float(base_size) * scale)
    size = max(PIXEL_FONT_BASE_PX,
               int(round(raw_size / PIXEL_FONT_BASE_PX)) * PIXEL_FONT_BASE_PX)

    cache_key = (size_key, base_size, size)
    cached = _pixel_font_cache.get(cache_key)
    if cached is not None:
        return cached

    font_path = _resolve_pixel_font_path()
    font = None
    if font_path:
        try:
            font = pygame.font.Font(font_path, size)
        except Exception:
            font = None
    if font is None:
        font = pygame.font.Font(None, size)
    _pixel_font_cache[cache_key] = font
    return font


def get_font(size_key='MEDIUM'):
    """获取指定大小的字体（支持中文，按窗口高度自动缩放）。

    标题(TITLE)使用内置中文像素字体，其余正文继续使用思源黑体。
    """
    if size_key == 'TITLE':
        return get_pixel_font('TITLE')

    base_size = FONT_SIZES.get(size_key, 22)
    scale = get_ui_scale()
    size = max(10, int(round(base_size * scale)))

    cache_key = (size_key, size)
    cached = _font_cache.get(cache_key)
    if cached is not None:
        return cached

    font_path = _resolve_font_path()
    font = None
    if font_path:
        try:
            font = pygame.font.Font(font_path, size)
        except Exception:
            font = None
    if font is None:
        font = pygame.font.Font(None, size)
    _font_cache[cache_key] = font
    return font

def wrap_text(text, font, max_width):
    """文本换行（支持中文逐字分词 + 英文空格分词）"""
    if not text:
        return []
    
    # 预处理：把中文/标点每字符拆成 token，英文保留空格分词
    tokens = []
    buf = []  # 英文字符缓冲
    for ch in text:
        if ord(ch) < 128 and ch not in ' \n\t\r':
            buf.append(ch)
        else:
            # 先flush英文缓冲
            if buf:
                tokens.append(''.join(buf))
                buf = []
            if ch == ' ':
                tokens.append(' ')
            elif ch in '\n\r\t':
                tokens.append('\n')  # 强制换行
            else:
                # 中文或非ASCII单字符
                tokens.append(ch)
    if buf:
        tokens.append(''.join(buf))
    
    lines = []
    current_tokens = []
    current_width = 0
    
    def _current_line():
        return ''.join(current_tokens)
    
    for tok in tokens:
        if tok == '\n':
            lines.append(_current_line())
            current_tokens = []
            current_width = 0
            continue
        tw = font.size(tok)[0]
        # 空格单独处理，不计入前面的token
        if tok == ' ':
            if current_width + tw <= max_width:
                current_tokens.append(tok)
                current_width += tw
            # 行首空格可忽略
            continue
        if current_width + tw <= max_width:
            current_tokens.append(tok)
            current_width += tw
        else:
            # 需要换行
            if current_tokens:
                lines.append(_current_line())
            # 新行
            current_tokens = [tok]
            current_width = tw
    if current_tokens:
        lines.append(_current_line())
    if not lines:
        lines.append('')
    return lines

def draw_health_bar(surface, x, y, width, height, current, maximum, 
                    color_good, color_bad, bg_color=(60, 60, 60)):
    """绘制血条/蓝条"""
    # 背景
    pygame.draw.rect(surface, bg_color, (x, y, width, height))
    pygame.draw.rect(surface, COLORS['DARK_GRAY'], (x, y, width, height), 1)
    
    # 填充
    if maximum > 0:
        ratio = max(0, min(1, current / maximum))
        fill_width = int(width * ratio)
        # 颜色渐变
        if ratio > 0.5:
            color = color_good
        elif ratio > 0.25:
            color = COLORS['GOLD']
        else:
            color = color_bad
        pygame.draw.rect(surface, color, (x + 2, y + 2, fill_width - 4, height - 4))
    
    # 文字
    font = get_font('SMALL')
    text = font.render(f'{current}/{maximum}', True, COLORS['WHITE'])
    text_rect = text.get_rect(center=(x + width // 2, y + height // 2))
    surface.blit(text, text_rect)

def random_range(min_val, max_val):
    """随机整数"""
    return random.randint(min_val, max_val)

def clamp(value, min_val, max_val):
    """限制数值范围"""
    return max(min_val, min(value, max_val))

def atomic_write_json(path, data, backup=True, indent=2):
    """原子写入 JSON：先写临时文件再替换，覆盖前可选保留 .bak 备份。

    写入中途崩溃或磁盘异常时，原文件不会被截断；临时文件写完后
    使用 os.replace 原子替换，避免读档读到半截 JSON。
    """
    directory = os.path.dirname(path)
    if directory:
        os.makedirs(directory, exist_ok=True)
    tmp_path = path + '.tmp'
    with open(tmp_path, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=indent)
        f.flush()
        try:
            os.fsync(f.fileno())
        except Exception:
            pass
    if backup and os.path.exists(path):
        try:
            import shutil
            shutil.copy2(path, path + '.bak')
        except Exception:
            pass
    os.replace(tmp_path, path)


def save_settings(settings):
    """保存设置到文件"""
    config_dir = os.path.dirname(SETTINGS_FILE)
    os.makedirs(config_dir, exist_ok=True)
    
    try:
        atomic_write_json(SETTINGS_FILE, settings)
        return True
    except Exception as e:
        print(f"保存设置失败: {e}")
        return False

def load_settings():
    """从文件加载设置"""
    if os.path.exists(SETTINGS_FILE):
        try:
            with open(SETTINGS_FILE, 'r', encoding='utf-8') as f:
                saved_settings = json.load(f)
                # 合并设置，保留默认值
                settings = GAME_SETTINGS.copy()
                settings.update(saved_settings)
                # 清理非法值
                _sanitize_settings(settings)
                return settings
        except Exception as e:
            print(f"加载设置失败: {e}")
    
    return GAME_SETTINGS.copy()

def _sanitize_settings(settings):
    """确保设置值的类型和范围正确"""
    sanitize_map = {
        'sound_volume': (0, 100),
        'music_volume': (0, 100),
    }
    for key, (lo, hi) in sanitize_map.items():
        val = settings.get(key)
        try:
            settings[key] = max(lo, min(hi, int(val)))
        except (ValueError, TypeError):
            settings[key] = GAME_SETTINGS.get(key, (lo + hi) // 2)

    if settings.get('music_source') not in ('bgm', 'off', 'local', 'external'):
        settings['music_source'] = GAME_SETTINGS.get('music_source', 'bgm')
    if not isinstance(settings.get('music_folder'), str):
        settings['music_folder'] = ''

    text_speed_values = ['slow', 'normal', 'fast']
    if settings.get('text_speed') not in text_speed_values:
        settings['text_speed'] = 'normal'
    
    difficulty_values = ['easy', 'normal', 'hard', 'nightmare', 'torment']
    if settings.get('difficulty') not in difficulty_values:
        settings['difficulty'] = 'normal'
    
    try:
        sz = int(settings.get('screen_size', 0))
        settings['screen_size'] = max(0, min(len(SCREEN_SIZES) - 1, sz))
    except (ValueError, TypeError):
        settings['screen_size'] = 0
    
    for key in ('show_fps', 'battle_animation', 'auto_save', 'show_tips',
                'reduce_flash', 'high_contrast'):
        if not isinstance(settings.get(key), bool):
            settings[key] = GAME_SETTINGS.get(key, False)

    try:
        speed = int(settings.get('battle_speed', 1))
    except (ValueError, TypeError):
        speed = 1
    settings['battle_speed'] = speed if speed in (1, 2, 3) else 1

def reset_settings():
    """重置为默认设置"""
    return GAME_SETTINGS.copy()


def get_battle_speed(settings):
    """读取战斗速度倍率(1/2/3), 非法值回退为 1。"""
    try:
        speed = int((settings or {}).get('battle_speed', 1))
    except (ValueError, TypeError):
        return 1
    return speed if speed in (1, 2, 3) else 1


def cycle_battle_speed(settings):
    """按 1x -> 2x -> 3x -> 1x 循环切换战斗速度, 返回新倍率。"""
    if not isinstance(settings, dict):
        return 1
    speed = get_battle_speed(settings)
    nxt = speed + 1 if speed < 3 else 1
    settings['battle_speed'] = nxt
    return nxt


def start_ime_input(rect=None):
    """开启 SDL 文本输入并设置输入法候选框位置，支持中文输入法组合输入。"""
    if pygame is None:
        return
    try:
        # 确保显示系统输入法候选栏
        os.environ.setdefault('SDL_IME_SHOW_UI', '1')
        pygame.key.start_text_input()
        if rect is not None:
            pygame.key.set_text_input_rect(rect)
    except Exception:
        pass


def set_ime_input_rect(rect):
    """更新输入法候选框位置（不重复开启文本输入）。"""
    if pygame is None or rect is None:
        return
    try:
        pygame.key.set_text_input_rect(rect)
    except Exception:
        pass


def stop_ime_input():
    """关闭 SDL 文本输入。"""
    if pygame is None:
        return
    try:
        pygame.key.stop_text_input()
    except Exception:
        pass