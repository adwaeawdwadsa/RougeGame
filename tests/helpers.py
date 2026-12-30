# -*- coding: utf-8 -*-
"""测试公共初始化: 无头模式、项目路径与 pygame 初始化。"""
import os
import sys
import tempfile

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

os.environ.setdefault('SDL_VIDEODRIVER', 'dummy')
os.environ.setdefault('SDL_AUDIODRIVER', 'dummy')

import pygame  # noqa: E402

pygame.init()
try:
    if pygame.mixer.get_init() is None:
        pygame.mixer.init()
except Exception:
    pass

# 测试期间把成就文件重定向到临时目录, 避免 select_class 重置成就时写坏真实数据
_TEST_TMP_DIR = tempfile.TemporaryDirectory(prefix='pygame_test_')
import achievements  # noqa: E402
achievements.SAVE_PATH = os.path.join(_TEST_TMP_DIR.name, 'achievements.json')


def make_game(class_index=0, rebirth_count=0):
    """创建一个已选职业的 GameState（不写真实存档）"""
    from game_state import GameState
    gs = GameState()
    gs.rebirth_count = rebirth_count
    ok = gs.select_class(class_index)
    assert ok, 'select_class failed'
    return gs


def ensure_screen(size=(1280, 720)):
    screen = pygame.display.get_surface()
    if screen is None or screen.get_size() != size:
        screen = pygame.display.set_mode(size)
    return screen
