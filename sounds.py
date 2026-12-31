# sounds.py — 合成音效的加载与播放(受击/技能/升级), 音频设备不可用时静默降级
import os
try:
    import pygame
except ImportError:  # 无头/服务端环境静默跳过音效
    pygame = None
from settings import PATHS

SFX_FILES = {
    'hit': 'battle_hit.wav',
    'skill': 'skill_cast.wav',
    'levelup': 'level_up.wav',
    'crit': 'crit.wav',
    'potion': 'potion.wav',
    'equip': 'equip.wav',
    'coin': 'coin.wav',
    'victory': 'victory.wav',
    'defeat': 'defeat.wav',
    # 成就/重铸/预设/商店/分解音效
    'achievement': 'achievement.wav',
    'reforge': 'reforge.wav',
    'preset': 'preset.wav',
    'buy': 'buy.wav',
    'salvage': 'salvage.wav',
    # 元素施法差异化音效
    'skill_fire': 'skill_fire.wav',
    'skill_ice': 'skill_ice.wav',
    'skill_lightning': 'skill_lightning.wav',
    'skill_poison': 'skill_poison.wav',
    'skill_shadow': 'skill_shadow.wav',
    # BOSS 登场 / 宝箱 / 探索发现 / UI 反馈
    'boss_intro': 'boss_intro.wav',
    'chest': 'chest.wav',
    'discovery': 'discovery.wav',
    'ui_hover': 'ui_hover.wav',
    'ui_click': 'ui_click.wav',
}

_sounds = {}
_volume = 1.0


def init_volume(volume):
    """设置所有音效音量(0-1), 随设置界面 sound_volume 联动。"""
    global _volume
    _volume = max(0.0, min(1.0, volume))
    for snd in _sounds.values():
        if snd:
            try:
                snd.set_volume(_volume)
            except Exception:
                pass


def play(name):
    """播放指定音效; 音频未初始化或文件缺失时静默跳过。"""
    if pygame is None or not pygame.mixer.get_init():
        return
    snd = _sounds.get(name)
    if snd is None:
        filename = SFX_FILES.get(name)
        if not filename:
            return
        path = os.path.join(PATHS['EFFECTS'], filename)
        if not os.path.exists(path):
            _sounds[name] = False
            return
        try:
            snd = pygame.mixer.Sound(path)
            snd.set_volume(_volume)
            _sounds[name] = snd
        except Exception:
            _sounds[name] = False
            return
    if snd:
        try:
            # 播放前同步当前音量, 确保设置界面调整后立即生效
            snd.set_volume(_volume)
            snd.play()
        except Exception:
            pass
