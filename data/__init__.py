# data/__init__.py - 游戏数据定义包
# Phase 3: 数据层重构

# 职业定义数据
from .classes import CLASSES, ADVANCED_CLASSES, get_advanced_class_info

# 天赋树数据
from .talents_data import TALENT_TREES

# 敌人数据
from .enemies import ENEMY_NAME_MAP

__all__ = [
    'CLASSES',
    'ADVANCED_CLASSES',
    'get_advanced_class_info',
    'TALENT_TREES',
    'ENEMY_NAME_MAP',
]
