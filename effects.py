# effects.py
"""战斗特效动画：加载 assets/images/effects/<key>/frame_*.png 并管理播放。

特效素材来自 BaronCyrus/PixelEffects (MIT)，已按 .asset 帧顺序切帧并统一对齐。
"""
import os
import pygame

from settings import PATHS
from game_clock import now_ms

# origin 为特效锚点在归一化画布中的像素坐标(左上原点)，scale 为 720p 下的显示倍率
EFFECT_DEFS = {
    'fire':      {'name': '火焰', 'fps': 22, 'scale': 0.85, 'origin': (92, 232),  'loop': False},
    'ice':       {'name': '冰霜', 'fps': 30, 'scale': 1.0,  'origin': (144, 150), 'loop': False},
    'lightning': {'name': '雷电', 'fps': 30, 'scale': 1.0,  'origin': (120, 228), 'loop': False},
    'poison':    {'name': '剧毒', 'fps': 24, 'scale': 1.0,  'origin': (128, 86),  'loop': False},
    'crit':      {'name': '暴击', 'fps': 30, 'scale': 1.0,  'origin': (84, 106),  'loop': False},
    'heal':      {'name': '治疗', 'fps': 30, 'scale': 1.25, 'origin': (62, 108),  'loop': False},
    'hit':       {'name': '命中', 'fps': 30, 'scale': 1.4,  'origin': (44, 64),   'loop': False},
    'shadow':    {'name': '暗影', 'fps': 24, 'scale': 1.3,  'origin': (56, 108),  'loop': False},
}

EFFECT_IMAGE_ROOT = PATHS.get('EFFECT_IMAGES', os.path.join(PATHS.get('IMAGES', ''), 'effects'))

_frames_cache = {}
_scaled_cache = {}


def get_effect_def(name):
    cfg = EFFECT_DEFS.get(name)
    return dict(cfg) if cfg else None


def clear_effect_cache():
    """清理帧缓存（窗口/资源重新加载或测试使用）。"""
    _frames_cache.clear()
    _scaled_cache.clear()


def get_effect_frames(name):
    """加载并缓存指定特效的全部帧 Surface；不存在时返回空列表。"""
    if name in _frames_cache:
        return _frames_cache[name]
    folder = os.path.join(EFFECT_IMAGE_ROOT, name)
    frames = []
    if os.path.isdir(folder):
        filenames = sorted(f for f in os.listdir(folder) if f.startswith('frame_') and f.endswith('.png'))
        has_display = pygame.display.get_surface() is not None
        for fn in filenames:
            try:
                surf = pygame.image.load(os.path.join(folder, fn))
                if has_display:
                    surf = surf.convert_alpha()
                frames.append(surf)
            except Exception:
                continue
    _frames_cache[name] = frames
    return frames


def get_effect_duration_ms(name):
    """返回特效单次播放时长(毫秒)；素材缺失时为 0。"""
    cfg = EFFECT_DEFS.get(name)
    frames = get_effect_frames(name)
    if not cfg or not frames:
        return 0
    return int(len(frames) * 1000.0 / max(1, cfg.get('fps', 30)))


def get_scaled_effect_frame(name, frame_index, scale):
    """按目标缩放倍率返回缓存后的帧 Surface（最近邻缩放保持像素感）。"""
    frames = get_effect_frames(name)
    if not frames:
        return None
    idx = max(0, min(len(frames) - 1, int(frame_index)))
    base = frames[idx]
    scale = max(0.1, float(scale))
    size = (max(1, int(round(base.get_width() * scale))),
            max(1, int(round(base.get_height() * scale))))
    key = (name, idx, size)
    cached = _scaled_cache.get(key)
    if cached is not None:
        return cached
    if size == base.get_size():
        scaled = base
    else:
        scaled = pygame.transform.scale(base, size)
    if len(_scaled_cache) > 600:
        _scaled_cache.clear()
    _scaled_cache[key] = scaled
    return scaled


def spawn_battle_effect(game_state, name, x, y):
    """在战斗画面的归一化坐标 (x, y) 处生成一次特效播放。"""
    if game_state is None or name not in EFFECT_DEFS:
        return None
    settings = getattr(game_state, 'settings', None) or {}
    if not settings.get('battle_animation', True):
        return None
    if not isinstance(getattr(game_state, 'battle_effects', None), list):
        game_state.battle_effects = []
    entry = {
        'name': name,
        'x': max(0.02, min(0.98, float(x))),
        'y': max(0.16, min(0.70, float(y))),
        'start_time': now_ms(),
    }
    game_state.battle_effects.append(entry)
    if len(game_state.battle_effects) > 24:
        del game_state.battle_effects[:-24]
    return entry
