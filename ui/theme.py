# -*- coding: utf-8 -*-
"""UI 设计系统（参照 shadcn/ui 的语义 token + 组合式组件思路适配 pygame）。

提供统一的语义色板、圆角/间距刻度，以及 Card / Button / Badge / Input /
Progress / Dialog / EmptyState 等基础绘制函数，避免各界面各写一套原始颜色。
"""
import pygame

from utils import get_font, get_ui_scale

# ---------- 语义色板（暖色青铜/金，与 Burnblade 界面贴图统一） ----------
BG = (14, 11, 10)
CARD = (33, 27, 24)
CARD_ELEVATED = (44, 36, 31)
CARD_HOVER = (58, 47, 39)
POPOVER = (36, 30, 26)
MUTED = (48, 40, 34)
MUTED_FG = (172, 156, 134)
FOREGROUND = (242, 236, 224)
PRIMARY = (206, 126, 58)
PRIMARY_SOFT = (86, 48, 26)
PRIMARY_FG = (255, 250, 240)
BORDER = (88, 73, 58)
BORDER_STRONG = (142, 116, 86)
INPUT_BG = (24, 19, 16)
RING = (255, 198, 112)
SUCCESS = (150, 196, 96)
SUCCESS_SOFT = (44, 58, 28)
WARNING = (246, 190, 96)
WARNING_SOFT = (74, 52, 26)
DESTRUCTIVE = (224, 92, 76)
DESTRUCTIVE_SOFT = (70, 30, 26)
INFO = (132, 190, 226)
INFO_SOFT = (28, 50, 68)
GOLD = (232, 192, 110)
GOLD_SOFT = (68, 52, 26)
PURPLE = (188, 152, 232)
PURPLE_SOFT = (52, 38, 78)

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
    'CARD': (22, 18, 15),
    'CARD_ELEVATED': (36, 29, 24),
    'CARD_HOVER': (52, 43, 35),
    'POPOVER': (26, 21, 18),
    'MUTED': (58, 49, 41),
    'MUTED_FG': (216, 204, 184),
    'FOREGROUND': (255, 255, 255),
    'BORDER': (150, 128, 100),
    'BORDER_STRONG': (214, 188, 148),
    'INPUT_BG': (8, 7, 6),
    'RING': (255, 214, 140),
    'SUCCESS': (150, 255, 170),
    'WARNING': (255, 214, 120),
    'DESTRUCTIVE': (255, 128, 120),
    'INFO': (160, 224, 255),
    'GOLD': (255, 220, 130),
    'PURPLE': (214, 184, 255),
}


def apply_high_contrast(enabled):
    """切换高对比度主题(立即生效, 影响后续绘制的语义色)。"""
    tokens = _HIGH_CONTRAST_TOKENS if enabled else _DEFAULT_TOKENS
    globals().update(tokens)
    return bool(enabled)


# ---------- 贴图资源注册（Burnblade 界面贴图，缺失时回退纯色绘制） ----------
_TEXTURES = {}
_NINE_PATCH_CACHE = {}
_NINE_PATCH_CACHE_LIMIT = 512


def register_textures(mapping):
    """注册界面贴图。值为 {'image': Surface, 'border': (l, r, t, b)} 或
    {'states': {'normal': Surface, ...}, 'border': (l, r, t, b)}。"""
    _TEXTURES.clear()
    _TEXTURES.update(mapping or {})
    _NINE_PATCH_CACHE.clear()


def clear_textures():
    _TEXTURES.clear()
    _NINE_PATCH_CACHE.clear()


def get_texture(key):
    return _TEXTURES.get(key)


def _tex_image(entry, state='normal'):
    if not entry:
        return None
    states = entry.get('states')
    if states:
        return states.get(state) or states.get('normal')
    return entry.get('image')


def _tex_border(entry):
    return entry.get('border', (0, 0, 0, 0)) if entry else (0, 0, 0, 0)


def _nine_patch_compose(image, tw, th, bl, br, bt, bb, alpha):
    """把源图按九宫格切成九块：四角按比例缩小、四边与中心拉伸。"""
    sw, sh = image.get_size()
    bl = max(0, min(bl, sw))
    br = max(0, min(br, sw - bl))
    bt = max(0, min(bt, sh))
    bb = max(0, min(bb, sh - bt))
    k = min(1.0, tw / max(1, bl + br), th / max(1, bt + bb))
    dbl, dbr, dbt, dbb = int(round(bl * k)), int(round(br * k)), int(round(bt * k)), int(round(bb * k))
    if bl > 0:
        dbl = max(1, dbl)
    if br > 0:
        dbr = max(1, dbr)
    if bt > 0:
        dbt = max(1, dbt)
    if bb > 0:
        dbb = max(1, dbb)
    dst = pygame.Surface((tw, th), pygame.SRCALPHA)

    def _part(sx, sy, pw, ph, dx, dy, dw, dh):
        if pw <= 0 or ph <= 0 or dw <= 0 or dh <= 0:
            return
        sub = image.subsurface(pygame.Rect(sx, sy, pw, ph))
        if (dw, dh) != (pw, ph):
            sub = pygame.transform.smoothscale(sub, (dw, dh))
        dst.blit(sub, (dx, dy))

    _part(0, 0, bl, bt, 0, 0, dbl, dbt)
    _part(sw - br, 0, br, bt, tw - dbr, 0, dbr, dbt)
    _part(0, sh - bb, bl, bb, 0, th - dbb, dbl, dbb)
    _part(sw - br, sh - bb, br, bb, tw - dbr, th - dbb, dbr, dbb)
    msw, msh = sw - bl - br, sh - bt - bb
    mdw, mdh = tw - dbl - dbr, th - dbt - dbb
    if msw > 0 and mdw > 0:
        _part(bl, 0, msw, bt, dbl, 0, mdw, dbt)
        _part(bl, sh - bb, msw, bb, dbl, th - dbb, mdw, dbb)
    if msh > 0 and mdh > 0:
        _part(0, bt, bl, msh, 0, dbt, dbl, mdh)
        _part(sw - br, bt, br, msh, tw - dbr, dbt, dbr, mdh)
    if msw > 0 and msh > 0 and mdw > 0 and mdh > 0:
        _part(bl, bt, msw, msh, dbl, dbt, mdw, mdh)
    if alpha < 255:
        dst.set_alpha(max(0, int(alpha)))
    return dst


def draw_nine_patch(surface, rect, image, *, border_left=0, border_right=0, border_top=0,
                    border_bottom=0, alpha=255):
    """九宫格贴图绘制：保持边角比例，拉伸中段以适配任意尺寸（结果按尺寸缓存）。"""
    if image is None or rect.width <= 0 or rect.height <= 0:
        return
    key = (id(image), rect.width, rect.height, border_left, border_right,
           border_top, border_bottom, alpha)
    cached = _NINE_PATCH_CACHE.get(key)
    if cached is not None and cached[0] is not image:
        cached = None
    if cached is None:
        surf = _nine_patch_compose(image, rect.width, rect.height, border_left, border_right,
                                   border_top, border_bottom, alpha)
        if len(_NINE_PATCH_CACHE) >= _NINE_PATCH_CACHE_LIMIT:
            _NINE_PATCH_CACHE.pop(next(iter(_NINE_PATCH_CACHE)))
        _NINE_PATCH_CACHE[key] = (image, surf)
        cached = (image, surf)
    surface.blit(cached[1], rect.topleft)


def _draw_texture(surface, rect, entry, state='normal', alpha=255, border=None):
    """按注册项绘制贴图（支持 normal/hover/press 状态），成功返回 True。

    border 可覆盖注册项默认的九宫格边距 (l, r, t, b)。
    """
    image = _tex_image(entry, state)
    if image is None:
        return False
    bl, br, bt, bb = border if border is not None else _tex_border(entry)
    draw_nine_patch(surface, rect, image, border_left=bl, border_right=br,
                    border_top=bt, border_bottom=bb, alpha=alpha)
    return True


def draw_texture(surface, rect, key, state='normal', alpha=255):
    """按注册 key 绘制贴图（供各界面按需叠加装饰），缺失时返回 False。"""
    return _draw_texture(surface, rect, _TEXTURES.get(key), state=state, alpha=alpha)


def texture_pad(rect, key):
    """返回指定贴图在目标尺寸下九宫格边框的缩放厚度（四边最大值，像素）；贴图缺失返回 0。

    界面在贴图面板内排布文字/控件时，可用它计算内边距，避免内容压在雕花边框上。
    """
    entry = _TEXTURES.get(key)
    if not entry or rect.width <= 0 or rect.height <= 0:
        return 0
    bl, br, bt, bb = _tex_border(entry)
    k = min(1.0, rect.width / max(1, bl + br), rect.height / max(1, bt + bb))
    return int(round(max(bl, br, bt, bb) * k))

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
    """shadcn Card 风格容器：圆角、细边框、悬浮/选中聚焦环；注册贴图后使用青铜面板贴图。"""
    if scale is None:
        scale = get_ui_scale()
    rad = radius(radius_px, scale)
    if shadow:
        draw_shadow(surface, rect, rad)
    panel = _TEXTURES.get('panel') if fill is None else None
    if panel:
        _draw_texture(surface, rect, panel, alpha=215 if muted else 255)
        if selected:
            pygame.draw.rect(surface, accent or RING, rect.inflate(4, 4), 2, border_radius=rad)
        elif hover:
            pygame.draw.rect(surface, accent or (226, 190, 124), rect.inflate(2, 2), 2,
                             border_radius=rad)
        if accent is not None:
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
    """shadcn Button 风格按钮：default / secondary / outline / ghost / destructive / gold / success。

    注册了按钮贴图时，除 ghost 外统一使用青铜/余烬按钮贴图（normal/hover/press 三态，
    悬停按下时切换按压态）；窄按钮自动收窄九宫格边距避免端帽挤占文字，极小按钮回退纯色。
    """
    if scale is None:
        scale = get_ui_scale()
    rad = radius(radius_px, scale)
    tex_key = {'default': 'btn_orange', 'gold': 'btn_orange', 'success': 'btn_green',
               'destructive': 'btn_red', 'outline': 'btn_gray',
               'secondary': 'btn_gray'}.get(variant)
    tex = _TEXTURES.get(tex_key) if tex_key else None
    border = None
    cap_w = 0
    if tex:
        bl, br, bt, bb = _tex_border(tex)
        compact = tex.get('border_compact')
        if compact and rect.height < int(68 * scale):
            # 矮按钮: 上下端帽会挤掉中段填充区导致贴图变成细条, 改为垂直整图缩放
            if rect.width >= int(160 * scale):
                border = (bl, br, 0, 0)   # 水平保留端帽, 垂直整体缩放
            else:
                border = (0, 0, 0, 0)     # 窄且矮: 整图缩放
        elif compact and rect.width < int(132 * scale):
            border = compact
        ebl, ebr, ebt, ebb = border if border is not None else (bl, br, bt, bb)
        k = min(1.0, rect.width / max(1, ebl + ebr), rect.height / max(1, ebt + ebb))
        cap_w = int(round(ebl * k)) + int(round(ebr * k))
        icon_reserve = int((font.get_height() + 8) * scale) if icon is not None else 0
        text_max_w = rect.width - cap_w - int(8 * scale) - icon_reserve
        full_w = font.size(text)[0] if text else 0
        # 贴图端帽会挤压/截断原本能完整显示的按钮文字时，回退纯色样式保证可读
        if rect.width - cap_w < int(24 * scale) or (text and full_w > text_max_w
                                                    and full_w <= rect.width - int(16 * scale)):
            tex = None
    if tex:
        if shadow:
            draw_shadow(surface, rect, rad, alpha=70)
        pressed = hover and enabled and pygame.mouse.get_pressed()[0]
        state = 'press' if pressed else ('hover' if (hover or selected) and enabled else 'normal')
        _draw_texture(surface, rect, tex, state=state, alpha=255 if enabled else 105, border=border)
        if selected and enabled:
            ring_rect = rect.inflate(int(8 * scale), int(8 * scale))
            ring_surf = pygame.Surface(ring_rect.size, pygame.SRCALPHA)
            pygame.draw.rect(ring_surf, _with_alpha(accent or RING, 150), ring_surf.get_rect(),
                             max(2, int(2 * scale)), border_radius=rad + int(3 * scale))
            surface.blit(ring_surf, ring_rect.topleft)
        if not enabled:
            fg = (150, 138, 126)
        elif variant == 'destructive':
            fg = (255, 228, 216)
        elif selected:
            fg = (255, 238, 168)
        elif variant == 'gold':
            fg = (255, 240, 200)
        else:
            fg = (255, 246, 230)
        icon_w = 0
        if icon is not None:
            box = max(12, min(rect.height - int(8 * scale), int(font.get_height() * 1.2)))
            iw, ih = icon.get_size()
            k = min(box / max(iw, 1), box / max(ih, 1))
            icon_surf = pygame.transform.smoothscale(icon, (max(1, int(iw * k)), max(1, int(ih * k))))
            if not enabled:
                icon_surf = icon_surf.copy()
                icon_surf.set_alpha(110)
            surface.blit(icon_surf, icon_surf.get_rect(midleft=(rect.x + int(12 * scale), rect.centery)))
            icon_w = icon_surf.get_width() + int(8 * scale)
        shown = truncate_text(text, font, max(8, rect.width - cap_w - int(8 * scale) - icon_w))
        surf = font.render(shown, True, fg)
        surface.blit(surf, surf.get_rect(center=rect.center))
        return rect
    if not enabled:
        bg, bd, fg = (34, 28, 23), (74, 61, 49), (126, 114, 100)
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
    elif variant == 'success':
        bg = (44, 70, 34) if (hover or selected) else SUCCESS_SOFT
        bd = SUCCESS
        fg = (232, 255, 222)
    elif variant == 'outline':
        bg = CARD_HOVER if hover else CARD
        bd = accent or (RING if selected else BORDER_STRONG)
        fg = FOREGROUND
    elif variant == 'ghost':
        bg = MUTED if hover else None
        bd = accent if (selected or hover) else None
        fg = FOREGROUND
    else:  # secondary
        bg = (72, 56, 42) if hover else (48, 39, 31)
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

    images 若带 'border': (l, r, t, b) 则走九宫格（四角按比例缩放），否则沿用横向九宫格拉伸。
    icon 为可选左侧图标（按按钮高度等比缩放、靠左居中绘制）。
    """
    if not images:
        return False
    pressed = hover and pygame.mouse.get_pressed()[0]
    state = 'press' if pressed else ('hover' if (hover or selected) else 'normal')
    image = images.get(state) or images.get('hover' if (hover or selected) else 'normal') or images.get('normal')
    if image is None:
        return False
    if scale is None:
        scale = get_ui_scale()
    border = images.get('border')
    text_max_w = rect.width - int(24 * scale)
    if border:
        k = min(1.0, rect.width / max(1, border[0] + border[1]),
                rect.height / max(1, border[2] + border[3]))
        cap_w = int(round(border[0] * k)) + int(round(border[1] * k))
        text_max_w = max(8, rect.width - cap_w - int(10 * scale))
        draw_nine_patch(surface, rect, image, border_left=border[0], border_right=border[1],
                        border_top=border[2], border_bottom=border[3])
    else:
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
    shown = truncate_text(text, font, text_max_w)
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
    """shadcn Input 风格输入框：深色填充 + 聚焦描边；注册贴图后使用青铜输入框贴图。"""
    if scale is None:
        scale = get_ui_scale()
    rad = radius(RADIUS_MD, scale)
    tex = _TEXTURES.get('input')
    if tex and _draw_texture(surface, rect, tex):
        if active:
            pygame.draw.rect(surface, RING, rect.inflate(4, 4), max(2, int(2 * scale)),
                             border_radius=rad)
        shown = str(value) if value not in (None, '') else placeholder
        color = FOREGROUND if value not in (None, '') else (182, 164, 142)
        surf = font.render(truncate_text(shown, font, rect.width - int(24 * scale)), True, color)
        surface.blit(surf, surf.get_rect(midleft=(rect.x + int(12 * scale), rect.centery)))
        return rect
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


def draw_progress(surface, rect, ratio, *, color=SUCCESS, track=(34, 27, 23), scale=None):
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
    """模态对话框容器：投影 + 卡片 + 强调边框；注册贴图后使用雕花窗体贴图。"""
    if scale is None:
        scale = get_ui_scale()
    rad = radius(RADIUS_XL, scale)
    if shadow:
        draw_shadow(surface, rect, rad, alpha=140)
    dialog = _TEXTURES.get('dialog')
    if dialog and _draw_texture(surface, rect, dialog):
        pygame.draw.rect(surface, accent, rect.inflate(4, 4), 2, border_radius=rad)
        strip_h = max(2, int(3 * scale))
        strip = pygame.Rect(rect.x + rad // 2, rect.y, max(0, rect.width - rad), strip_h)
        if strip.width > 0:
            pygame.draw.rect(surface, accent, strip, border_top_left_radius=rad,
                             border_top_right_radius=rad)
        return rect
    pygame.draw.rect(surface, POPOVER, rect, border_radius=rad)
    pygame.draw.rect(surface, accent, rect, 2, border_radius=rad)
    strip_h = max(2, int(3 * scale))
    strip = pygame.Rect(rect.x + rad // 2, rect.y, max(0, rect.width - rad), strip_h)
    if strip.width > 0:
        pygame.draw.rect(surface, accent, strip, border_top_left_radius=rad,
                         border_top_right_radius=rad)
    return rect


_RARITY_SLOT_KEYS = {
    'common': 'slot_border_gray',
    'uncommon': 'slot_border_green',
    'rare': 'slot_border_blue',
    'epic': 'slot_border_purple',
    'legendary': 'slot_border_purple',
    'divine': 'slot_border_purple',
}


def draw_slot(surface, rect, *, rarity=None, selected=False, hover=False, radius_px=RADIUS_SM,
              scale=None):
    """物品/装备格子：注册贴图后使用青铜槽位贴图 + 品质色边框，缺失时回退主题卡片。

    若已注册稀有度分级物品框(slot_frame_*)，则按物品稀有度直接整图缩放绘制该框
    (框体自带底图与彩色边框)，空槽位/无稀有度时仍使用默认槽位贴图。
    """
    if scale is None:
        scale = get_ui_scale()
    rad = radius(radius_px, scale)
    frame_tex = _TEXTURES.get(f'slot_frame_{rarity}') if rarity else None
    if frame_tex and _draw_texture(surface, rect, frame_tex):
        if selected:
            pygame.draw.rect(surface, RING, rect, 2, border_radius=rad)
        elif hover:
            pygame.draw.rect(surface, GOLD, rect, 2, border_radius=rad)
        return rect
    slot = _TEXTURES.get('slot')
    if not slot or not _draw_texture(surface, rect, slot):
        return draw_card(surface, rect, selected=selected, hover=hover, accent=None,
                         fill=CARD_ELEVATED if (hover or selected) else INPUT_BG,
                         border=GOLD if hover else BORDER, radius_px=radius_px, shadow=False,
                         scale=scale)
    border_key = _RARITY_SLOT_KEYS.get(rarity) if rarity else None
    border_tex = _TEXTURES.get(border_key) if border_key else None
    if border_tex is None:
        border_tex = _TEXTURES.get('slot_border_gray')
    if border_tex:
        _draw_texture(surface, rect, border_tex)
    if selected:
        pygame.draw.rect(surface, RING, rect, 2, border_radius=rad)
    elif hover:
        pygame.draw.rect(surface, GOLD, rect, 2, border_radius=rad)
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
    if _TEXTURES.get('slot'):
        draw_slot(surface, icon_rect, radius_px=RADIUS_LG, scale=scale)
    else:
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


_backdrop_glow_cache = {}


def _get_backdrop_glow(width, height, glow, glow_alpha):
    """生成顶部柔光贴图：低分辨率椭圆经降采样柔化后放大，避免出现硬边椭圆。"""
    key = (width, height, tuple(glow), glow_alpha)
    cached = _backdrop_glow_cache.get(key)
    if cached is not None:
        return cached
    gh = max(80, int(height * 0.42))
    lw = 96
    lh = max(12, int(round(gh * lw / max(1, width))))
    base = pygame.Surface((lw, lh), pygame.SRCALPHA)
    # 椭圆中心在屏幕顶部中央，上半部分超出画布被裁掉
    rect = pygame.Rect(int(lw * 0.10), int(-lh * 0.62), int(lw * 0.80), int(lh * 1.32))
    pygame.draw.ellipse(base, _with_alpha(glow, glow_alpha), rect)
    # 缩小再放大做双线性模糊，让光晕边缘自然衰减
    blurred = pygame.transform.smoothscale(base, (max(6, lw // 8), max(2, lh // 8)))
    soft = pygame.transform.smoothscale(blurred, (width, gh))
    _backdrop_glow_cache[key] = soft
    return soft


def draw_page_backdrop(screen, overlay, width, height, *, tint=(24, 18, 13), alpha=210,
                       glow=(255, 176, 96), glow_alpha=36):
    """全屏页面背景：统一深色遮罩 + 顶部柔光，替代各页面各写一种底色。"""
    if glow is not None and glow[2] > glow[0] + 40:
        # 冷色柔光统一替换为琥珀暖光，与青铜/金界面贴图保持同一色调
        glow = (255, 176, 96)
    overlay.set_alpha(alpha)
    overlay.fill(tint)
    screen.blit(overlay, (0, 0))
    if glow is not None:
        screen.blit(_get_backdrop_glow(width, height, glow, glow_alpha), (0, 0))
