# utils.py
import pygame
import random
import json
import os
from settings import COLORS, FONT_SIZES, GAME_SETTINGS, SETTINGS_FILE, PATHS

_font_cache = {}
_font_path_cache = None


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

def get_font(size_key='MEDIUM'):
    """获取指定大小的字体（支持中文，按窗口高度自动缩放）"""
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

def save_settings(settings):
    """保存设置到文件"""
    config_dir = os.path.dirname(SETTINGS_FILE)
    os.makedirs(config_dir, exist_ok=True)
    
    try:
        with open(SETTINGS_FILE, 'w', encoding='utf-8') as f:
            json.dump(settings, f, ensure_ascii=False, indent=2)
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
        'music_volume': (0, 100),
        'sound_volume': (0, 100),
    }
    for key, (lo, hi) in sanitize_map.items():
        val = settings.get(key)
        try:
            settings[key] = max(lo, min(hi, int(val)))
        except (ValueError, TypeError):
            settings[key] = GAME_SETTINGS.get(key, (lo + hi) // 2)
    
    text_speed_values = ['slow', 'normal', 'fast']
    if settings.get('text_speed') not in text_speed_values:
        settings['text_speed'] = 'normal'
    
    difficulty_values = ['easy', 'normal', 'hard']
    if settings.get('difficulty') not in difficulty_values:
        settings['difficulty'] = 'normal'
    
    try:
        sz = int(settings.get('screen_size', 1))
        settings['screen_size'] = max(0, min(3, sz))
    except (ValueError, TypeError):
        settings['screen_size'] = 1
    
    for key in ('show_fps', 'battle_animation', 'auto_save', 'show_tips'):
        if not isinstance(settings.get(key), bool):
            settings[key] = GAME_SETTINGS.get(key, False)

def reset_settings():
    """重置为默认设置"""
    return GAME_SETTINGS.copy()