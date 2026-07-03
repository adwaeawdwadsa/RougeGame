# utils.py
import pygame
import random
import json
import os
from settings import COLORS, FONT_SIZES, GAME_SETTINGS, SETTINGS_FILE

def get_font(size_key='MEDIUM'):
    """获取指定大小的字体（支持中文）"""
    from settings import FONT_SIZES
    size = FONT_SIZES.get(size_key, 22)
    
    import os
    fonts_path = "C:/Windows/Fonts/"
    
    font_files = [
        "simhei.ttf",      
        "msyh.ttc",        
        "simsun.ttc",      
        "kaiu.ttf",        
        "stheititc.ttc",   
        "stsong.ttc",      
    ]
    
    for font_file in font_files:
        font_path = os.path.join(fonts_path, font_file)
        if os.path.exists(font_path):
            try:
                font = pygame.font.Font(font_path, size)
                return font
            except Exception:
                continue
    
    return pygame.font.Font(None, size)

def wrap_text(text, font, max_width):
    """文本换行"""
    words = text.split(' ')
    lines = []
    current_line = []
    current_width = 0
    
    for word in words:
        word_surface = font.render(word + ' ', True, COLORS['WHITE'])
        word_width = word_surface.get_width()
        if current_width + word_width <= max_width:
            current_line.append(word)
            current_width += word_width
        else:
            if current_line:
                lines.append(' '.join(current_line))
            current_line = [word]
            current_width = word_width
    if current_line:
        lines.append(' '.join(current_line))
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
                return settings
        except Exception as e:
            print(f"加载设置失败: {e}")
    
    return GAME_SETTINGS.copy()

def reset_settings():
    """重置为默认设置"""
    return GAME_SETTINGS.copy()