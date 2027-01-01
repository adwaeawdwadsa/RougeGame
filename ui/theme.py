# -*- coding: utf-8 -*-
"""UI 设计系统（参照 shadcn/ui 的语义 token + 组合式组件思路适配 pygame）。

提供统一的语义色板、圆角/间距刻度，以及 Card / Button / Badge / Input /
Progress / Dialog / EmptyState 等基础绘制函数，避免各界面各写一套原始颜色。
"""
import pygame

from utils import get_font, get_ui_scale

# ---------- 语义色板 ----------
BG = (10, 12, 22)
CARD = (22, 24, 40)
CARD_ELEVATED = (28, 31, 50)
CARD_HOVER = (34, 38, 60)
POPOVER = (24, 26, 44)
MUTED = (34, 37, 58)
MUTED_FG = (148, 154, 182)
FOREGROUND = (236, 239, 248)
PRIMARY = (126, 112, 255)
PRIMARY_SOFT = (52, 46, 106)
PRIMARY_FG = (255, 255, 255)
BORDER = (56, 60, 90)
BORDER_STRONG = (96, 102, 142)
INPUT_BG = (15, 17, 30)
RING = (146, 174, 255)
SUCCESS = (112, 222, 168)
SUCCESS_SOFT = (30, 62, 50)
WARNING = (246, 190, 96)
WARNING_SOFT = (72, 54, 26)
DESTRUCTIVE = (236, 104, 104)
DESTRUCTIVE_SOFT = (72, 30, 36)
INFO = (128, 202, 255)
INFO_SOFT = (28, 54, 82)
GOLD = (230, 194, 112)
GOLD_SOFT = (66, 54, 26)
PURPLE = (190, 152, 255)
PURPLE_SOFT = (52, 38, 86)

# 高对比度模式：提高文字/边框/卡片明暗差，保持语义色相不变
_DEFAULT_TOKENS = {
    'BG': BG, 'CARD': CARD, 'CARD_ELEVATED': CARD_ELEVATED, 'CARD_HOVER': CARD_HOVER,
    'POPOVER': POPOVER, 'MUTED': MUTED, 'MUTED_FG': MUTED_FG, 'FOREGROUND': FOREGROUND,
    'BORDER': BORDER, 'BORDER_STRONG': BORDER_STRONG, 'INPUT_BG': INPUT_BG, 'RING': RING,
    'SUCCESS': SUCCESS, 'WARNING': WARNING, 'DESTRUCTIVE': DESTRUCTIVE, 'INFO': INFO,
    'GOLD': GOLD, 'PURPLE': PURPLE,
}
_HIGH_CONTRAST_TOKENS = {
    'BG': (0, 0, 0),
    'CARD': (16, 18, 28),
    'CARD_ELEVATED': (26, 30, 46),
    'CARD_HOVER': (38, 44, 66),
    'POPOVER': (18, 20, 32),
    'MUTED': (44, 48, 72),
    'MUTED_FG': (206, 214, 236),
    'FOREGROUND': (255, 255, 255),
    'BORDER': (130, 140, 180),
    'BORDER_STRONG': (196, 206, 240),
    'INPUT_BG': (6, 8, 14),
    'RING': (190, 214, 255),
    'SUCCESS': (140, 255, 196),
    'WARNING': (255, 214, 120),
    'DESTRUCTIVE': (255, 128, 128),
    'INFO': (160, 224, 255),
    'GOLD': (255, 220, 130),
    'PURPLE': (214, 184, 255),
}


def apply_high_contrast(enabled):
    """切换高对比度主题(立即生效, 影响后续绘制的语义色)。"""
    tokens = _HIGH_CONTRAST_TOKENS if enabled else _DEFAULT_TOKENS
    globals().update(tokens)
    return bool(enabled)

# 圆角刻度（px @720p，按 UI 缩放）
RADIUS_SM = 6
RADIUS_MD = 10
RADIUS_LG = 14
RADIUS_XL = 18


def radius(px, scale=None):
    if scale is None:
        scale = get_ui_scale()
    return max(2, int(px * scale))


def _with_alpha(color, alpha):
    return (color[0], color[1], color[2], alpha)


def draw_shadow(surface, rect, rad, *, offset_y=None, alpha=90):
    """为卡片/按钮绘制柔和投影（一次 SRCALPHA 贴图，开销很小）。"""
    scale = get_ui_scale()
    if offset_y is None:
        offset_y = max(2, int(4 * scale))
    pad = max(4, int(8 * scale))
    shadow = pygame.Surface((rect.width + pad * 2, rect.height + pad * 2 + offset_y), pygame.SRCALPHA)
    pygame.draw.rect(shadow, (0, 0, 0, alpha), (pad, pad + offset_y, rect.width, rect.height),
                     border_radius=rad)
    surface.blit(shadow, (rect.x - pad, rect.y - pad))


def draw_card(surface, rect, *, selected=False, hover=False, accent=None, radius_px=RADIUS_LG,
              fill=None, border=None, shadow=True, accent_bar=False, muted=False, scale=None):
    """shadcn Card 风格容器：圆角、细边框、悬浮/选中聚焦环。"""
    if scale is None:
        scale = get_ui_scale()
    rad = radius(radius_px, scale)
    if shadow:
        draw_shadow(surface, rect, rad)
    bg = fill
    if bg is None:
        if muted:
            bg = MUTED
        elif selected:
            bg = CARD_ELEVATED
        elif hover:
            bg = CARD_HOVER
        else:
            bg = CARD
    pygame.draw.rect(surface, bg, rect, border_radius=rad)
    if selected:
        bd, bw = (accent or RING), 2
    elif hover:
        bd, bw = (accent or BORDER_STRONG), 2
    else:
        bd, bw = (border or BORDER), 1
    pygame.draw.rect(surface, bd, rect, bw, border_radius=rad)
    if accent is not None:
        # 顶部 3px 主题色装饰条，增强卡片层次
        strip_h = max(2, int(3 * scale))
        strip_rect = pygame.Rect(rect.x + rad // 2, rect.y, max(0, rect.width - rad), strip_h)
        if strip_rect.width > 0:
            pygame.draw.rect(surface, accent, strip_rect, border_top_left_radius=rad,
                             border_top_right_radius=rad)
    if accent_bar:
        bar_w = max(3, int(4 * scale))
        bar_rect = pygame.Rect(rect.x + int(6 * scale), rect.y + int(10 * scale),
                               bar_w, max(0, rect.height - int(20 * scale)))
        pygame.draw.rect(surface, accent or RING, bar_rect, border_radius=bar_w // 2)
    return rect


def draw_badge(surface, pos, text, *, variant='secondary', font=None, anchor='left', padding=None):
    """胶囊标签（Badge）。variant: default/secondary/outline/success/warning/destructive/info/gold/purple"""
    if font is None:
        font = get_font('TINY')
    scale = get_ui_scale()
    palette = {
        'default': (PRIMARY_SOFT, (214, 206, 255), PRIMARY),
        'secondary': (MUTED, MUTED_FG, BORDER),
        'outline': (CARD, FOREGROUND, BORDER_STRONG),
        'success': (SUCCESS_SOFT, SUCCESS, (52, 120, 92)),
        'warning': (WARNING_SOFT, WARNING, (128, 96, 42)),
        'destructive': (DESTRUCTIVE_SOFT, (255, 176, 176), (136, 56, 64)),
        'info': (INFO_SOFT, INFO, (56, 108, 152)),
        'gold': (GOLD_SOFT, GOLD, (132, 104, 48)),
        'purple': (PURPLE_SOFT, PURPLE, (112, 82, 168)),
    }
    bg, fg, bd = palette.get(variant, palette['secondary'])
    surf = font.render(text, True, fg)
    pad_x = int((padding if padding is not None else 9) * scale)
    pad_y = max(2, int(3 * scale))
    w = surf.get_width() + pad_x * 2
    h = surf.get_height() + pad_y * 2
    if anchor == 'center':
        rect = pygame.Rect(0, 0, w, h)
        rect.center = pos
    elif anchor == 'right':
        rect = pygame.Rect(pos[0] - w, pos[1], w, h)
    elif anchor == 'midright':
        rect = pygame.Rect(pos[0] - w, pos[1] - h // 2, w, h)
    elif anchor == 'midleft':
        rect = pygame.Rect(pos[0], pos[1] - h // 2, w, h)
    else:
        rect = pygame.Rect(pos[0], pos[1], w, h)
    pygame.draw.rect(surface, bg, rect, border_radius=h // 2)
    pygame.draw.rect(surface, bd, rect, 1, border_radius=h // 2)
    surface.blit(surf, surf.get_rect(center=rect.center))
    return rect


def truncate_text(text, font, max_w):
    if max_w <= 0:
        return ''
    if font.size(text)[0] <= max_w:
        return text
    short = text
    while short and font.size(short + '…')[0] > max_w:
        short = short[:-1]
    return (short + '…') if short else '…'


def draw_button(surface, rect, text, font, *, variant='secondary', selected=False, hover=False,
                enabled=True, accent=None, radius_px=RADIUS_MD, scale=None, shadow=False, icon=None):
    """shadcn Button 风格按钮：default / secondary / outline / ghost / destructive / gold。"""
    if scale is None:
        scale = get_ui_scale()
    rad = radius(radius_px, scale)
    if not enabled:
        bg, bd, fg = (26, 28, 42), (60, 62, 82), (108, 112, 132)
    elif variant == 'default':
        bg = PRIMARY if (hover or selected) else PRIMARY_SOFT
        bd = PRIMARY
        fg = PRIMARY_FG
    elif variant == 'destructive':
        bg = (96, 38, 44) if hover else DESTRUCTIVE_SOFT
        bd = DESTRUCTIVE
        fg = (255, 206, 206)
    elif variant == 'gold':
        bg = (92, 72, 32) if (hover or selected) else GOLD_SOFT
        bd = GOLD
        fg = (255, 240, 200)
    elif variant == 'outline':
        bg = CARD_HOVER if hover else CARD
        bd = accent or (RING if selected else BORDER_STRONG)
        fg = FOREGROUND
    elif variant == 'ghost':
        bg = MUTED if hover else None
        bd = accent if (selected or hover) else None
        fg = FOREGROUND
    else:  # secondary
        bg = (52, 56, 86) if hover else (36, 40, 62)
        bd = accent or (RING if selected else BORDER)
        fg = FOREGROUND
    if shadow:
        draw_shadow(surface, rect, rad, alpha=70)
    if bg is not None:
        pygame.draw.rect(surface, bg, rect, border_radius=rad)
    if selected:
        # 选中聚焦环（外扩 2px 的半透明环）
        ring_rect = rect.inflate(int(6 * scale), int(6 * scale))
        ring_surf = pygame.Surface(ring_rect.size, pygame.SRCALPHA)
        pygame.draw.rect(ring_surf, _with_alpha(accent or RING, 70), ring_surf.get_rect(),
                         max(2, int(2 * scale)), border_radius=rad + int(3 * scale))
        surface.blit(ring_surf, ring_rect.topleft)
    if bd is not None:
        pygame.draw.rect(surface, bd, rect, 2 if (selected or variant == 'default') else 1,
                         border_radius=rad)
    icon_w = 0
    if icon is not None:
        box = max(12, min(rect.height - int(8 * scale), int(font.get_height() * 1.2)))
        iw, ih = icon.get_size()
        k = min(box / max(iw, 1), box / max(ih, 1))
        icon_surf = pygame.transform.smoothscale(icon, (max(1, int(iw * k)), max(1, int(ih * k))))
        surface.blit(icon_surf, icon_surf.get_rect(midleft=(rect.x + int(12 * scale), rect.centery)))
        icon_w = icon_surf.get_width() + int(8 * scale)
    shown = truncate_text(text, font, rect.width - int(16 * scale) - icon_w)
    surf = font.render(shown, True, fg)
    surface.blit(surf, surf.get_rect(center=rect.center))
    return rect


def draw_nine_slice(surface, rect, image, *, border_left, border_right, alpha=255):
    """九宫格横向拉伸贴图：左右端盖保持原宽，中段横向拉伸，整体按目标高度纵向缩放。"""
    src_w, src_h = image.get_size()
    dst_w, dst_h = rect.width, rect.height
    if dst_w <= 0 or dst_h <= 0 or src_w <= 0 or src_h <= 0:
        return
    bl = max(0, min(border_left, src_w // 2))
    br = max(0, min(border_right, src_w // 2))
    if dst_w <= bl + br:
        scaled = pygame.transform.smoothscale(image, (dst_w, dst_h))
        if alpha < 255:
            scaled.set_alpha(alpha)
        surface.blit(scaled, rect.topleft)
        return
    scaled = pygame.transform.smoothscale(image, (src_w, dst_h)) if dst_h != src_h else image
    if alpha < 255:
        scaled = scaled.copy()
        scaled.set_alpha(alpha)
    surface.blit(scaled, rect.topleft, pygame.Rect(0, 0, bl, dst_h))
    mid_src = pygame.Rect(bl, 0, src_w - bl - br, dst_h)
    mid_dst = pygame.Rect(rect.x + bl, rect.y, dst_w - bl - br, dst_h)
    surface.blit(pygame.transform.smoothscale(scaled.subsurface(mid_src), mid_dst.size), mid_dst.topleft)
    surface.blit(scaled, (rect.right - br, rect.y), pygame.Rect(src_w - br, 0, br, dst_h))


def draw_textured_button(surface, rect, text, font, images, *, selected=False, hover=False,
                         text_color=None, icon=None, border_left=6, border_right=6, scale=None):
    """贴图按钮：images 为 {'normal'/'hover'/'press': Surface}，缺失时返回 False 由调用方回退。

    icon 为可选左侧图标（按按钮高度等比缩放、靠左居中绘制）。
    """
    if not images:
        return False
    image = images.get('hover' if (hover or selected) else 'normal') or images.get('normal')
    if image is None:
        return False
    if scale is None:
        scale = get_ui_scale()
    draw_nine_slice(surface, rect, image, border_left=border_left, border_right=border_right)
    if selected:
        glow_rect = rect.inflate(int(10 * scale), int(10 * scale))
        glow_surf = pygame.Surface(glow_rect.size, pygame.SRCALPHA)
        pygame.draw.rect(glow_surf, (*GOLD, 110), glow_surf.get_rect(), max(2, int(2 * scale)),
                         border_radius=radius(RADIUS_MD, scale))
        surface.blit(glow_surf, glow_rect.topleft)
    if icon is not None:
        box = max(8, rect.height - int(8 * scale))
        iw, ih = icon.get_size()
        k = min(box / max(iw, 1), box / max(ih, 1))
        icon_surf = pygame.transform.smoothscale(icon, (max(1, int(iw * k)), max(1, int(ih * k))))
        surface.blit(icon_surf, icon_surf.get_rect(midleft=(rect.x + int(8 * scale), rect.centery)))
    if text_color is None:
        text_color = GOLD if selected else (255, 236, 196)
    shown = truncate_text(text, font, rect.width - int(24 * scale))
    surf = font.render(shown, True, text_color)
    surface.blit(surf, surf.get_rect(center=rect.center))
    return True


def draw_title(surface, text_surf, center, icon=None, *, scale=None):
    """绘制居中标题；icon 非空时在文字左侧画圆形图标，图标+文字整体居中。返回文字 rect。"""
    if icon is None:
        rect = text_surf.get_rect(center=center)
        surface.blit(text_surf, rect)
        return rect
    if scale is None:
        scale = get_ui_scale()
    box = max(16, int(text_surf.get_height() * 0.9))
    iw, ih = icon.get_size()
    k = min(box / max(iw, 1), box / max(ih, 1))
    icon_surf = pygame.transform.smoothscale(icon, (max(1, int(iw * k)), max(1, int(ih * k))))
    gap = max(6, int(12 * scale))
    total_w = icon_surf.get_width() + gap + text_surf.get_width()
    left = center[0] - total_w // 2
    surface.blit(icon_surf, icon_surf.get_rect(midleft=(left, center[1])))
    rect = text_surf.get_rect(midleft=(left + icon_surf.get_width() + gap, center[1]))
    surface.blit(text_surf, rect)
    return rect


def draw_input(surface, rect, value, font, *, active=False, placeholder='', scale=None):
    """shadcn Input 风格输入框：深色填充 + 聚焦描边。"""
    if scale is None:
        scale = get_ui_scale()
    rad = radius(RADIUS_MD, scale)
    pygame.draw.rect(surface, INPUT_BG, rect, border_radius=rad)
    if active:
        ring_rect = rect.inflate(int(6 * scale), int(6 * scale))
        ring_surf = pygame.Surface(ring_rect.size, pygame.SRCALPHA)
        pygame.draw.rect(ring_surf, _with_alpha(RING, 60), ring_surf.get_rect(),
                         max(2, int(2 * scale)), border_radius=rad + int(3 * scale))
        surface.blit(ring_surf, ring_rect.topleft)
    pygame.draw.rect(surface, RING if active else BORDER, rect, 2 if active else 1, border_radius=rad)
    shown = str(value) if value not in (None, '') else placeholder
    color = FOREGROUND if value not in (None, '') else MUTED_FG
    surf = font.render(truncate_text(shown, font, rect.width - int(16 * scale)), True, color)
    surface.blit(surf, surf.get_rect(midleft=(rect.x + int(10 * scale), rect.centery)))
    return rect


def draw_progress(surface, rect, ratio, *, color=SUCCESS, track=(36, 40, 62), scale=None):
    if scale is None:
        scale = get_ui_scale()
    rad = max(2, rect.height // 2)
    pygame.draw.rect(surface, track, rect, border_radius=rad)
    ratio = max(0.0, min(1.0, float(ratio)))
    if ratio > 0:
        fill = pygame.Rect(rect.x, rect.y, max(rect.height, int(rect.width * ratio)), rect.height)
        pygame.draw.rect(surface, color, fill, border_radius=rad)
    pygame.draw.rect(surface, BORDER, rect, 1, border_radius=rad)


def draw_icon_badge(surface, rect, glyph, *, bg=PRIMARY_SOFT, fg=FOREGROUND, font=None,
                    radius_px=RADIUS_MD, scale=None):
    """圆角图标底座（Avatar / IconBadge 风格）。"""
    if font is None:
        font = get_font('MEDIUM')
    if scale is None:
        scale = get_ui_scale()
    rad = radius(radius_px, scale)
    pygame.draw.rect(surface, bg, rect, border_radius=rad)
    pygame.draw.rect(surface, BORDER_STRONG, rect, 1, border_radius=rad)
    surf = font.render(str(glyph), True, fg)
    surface.blit(surf, surf.get_rect(center=rect.center))
    return rect


def draw_dialog(surface, rect, *, accent=PRIMARY, scale=None, shadow=True):
    """模态对话框容器：投影 + 卡片 + 强调边框。"""
    if scale is None:
        scale = get_ui_scale()
    rad = radius(RADIUS_XL, scale)
    if shadow:
        draw_shadow(surface, rect, rad, alpha=140)
    pygame.draw.rect(surface, POPOVER, rect, border_radius=rad)
    pygame.draw.rect(surface, accent, rect, 2, border_radius=rad)
    strip_h = max(2, int(3 * scale))
    strip = pygame.Rect(rect.x + rad // 2, rect.y, max(0, rect.width - rad), strip_h)
    if strip.width > 0:
        pygame.draw.rect(surface, accent, strip, border_top_left_radius=rad,
                         border_top_right_radius=rad)
    return rect


def draw_section_header(surface, x, y, title, font, *, accent=GOLD, subtitle=None,
                        small_font=None, divider_width=0, divider_color=BORDER):
    """区块标题：左侧强调竖条 + 标题 + 可选副标题/分隔线。"""
    scale = get_ui_scale()
    bar_w = max(3, int(4 * scale))
    title_surf = font.render(title, True, accent)
    pygame.draw.rect(surface, accent, (x, y + 2, bar_w, max(10, title_surf.get_height() - 4)),
                     border_radius=bar_w // 2)
    surface.blit(title_surf, (x + bar_w + int(8 * scale), y))
    bottom = y + title_surf.get_height()
    if subtitle and small_font is not None:
        sub_surf = small_font.render(subtitle, True, MUTED_FG)
        surface.blit(sub_surf, (x + bar_w + int(8 * scale), bottom + int(2 * scale)))
        bottom += sub_surf.get_height() + int(2 * scale)
    if divider_width > 0:
        line_y = bottom + int(6 * scale)
        pygame.draw.line(surface, divider_color, (x, line_y), (x + divider_width, line_y), 1)
        bottom = line_y
    return bottom


def draw_empty_state(surface, rect, title, desc, font, small_font, *, glyph='◇', accent=MUTED_FG):
    """空状态（Empty 风格）：居中图标 + 标题 + 说明。"""
    scale = get_ui_scale()
    icon_size = max(int(34 * scale), int(min(rect.width, rect.height) * 0.18))
    icon_rect = pygame.Rect(0, 0, icon_size, icon_size)
    icon_rect.center = (rect.centerx, rect.centery - int(24 * scale))
    pygame.draw.rect(surface, MUTED, icon_rect, border_radius=radius(RADIUS_LG, scale))
    pygame.draw.rect(surface, BORDER, icon_rect, 1, border_radius=radius(RADIUS_LG, scale))
    glyph_surf = font.render(glyph, True, accent)
    surface.blit(glyph_surf, glyph_surf.get_rect(center=icon_rect.center))
    title_surf = small_font.render(title, True, FOREGROUND)
    title_rect = title_surf.get_rect(center=(rect.centerx, icon_rect.bottom + int(12 * scale)))
    surface.blit(title_surf, title_rect)
    if desc:
        desc_surf = small_font.render(truncate_text(desc, small_font, rect.width - int(20 * scale)),
                                      True, MUTED_FG)
        surface.blit(desc_surf, desc_surf.get_rect(
            center=(rect.centerx, title_rect.bottom + int(8 * scale) + desc_surf.get_height() // 2)))


def draw_page_backdrop(screen, overlay, width, height, *, tint=(11, 13, 24), alpha=210,
                       glow=(96, 78, 190), glow_alpha=36):
    """全屏页面背景：统一深色遮罩 + 顶部柔光，替代各页面各写一种底色。"""
    overlay.set_alpha(alpha)
    overlay.fill(tint)
    screen.blit(overlay, (0, 0))
    if glow is not None:
        glow_surf = pygame.Surface((width, max(80, int(height * 0.42))), pygame.SRCALPHA)
        for i in range(4):
            layer = pygame.Surface(glow_surf.get_size(), pygame.SRCALPHA)
            h = glow_surf.get_height()
            pygame.draw.ellipse(layer, _with_alpha(glow, max(4, glow_alpha - i * 8)),
                                (int(width * 0.12), int(-h * 0.65), int(width * 0.76), int(h * 1.3)))
            glow_surf.blit(layer, (0, 0))
        screen.blit(glow_surf, (0, 0))
