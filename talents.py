# -*- coding: utf-8 -*-
"""天赋系统 - 4系天赋树，每系5个天赋，每个天赋5级"""

from data.talents_data import TALENT_TREES


def get_all_talents():
    """获取所有天赋的扁平列表"""
    result = []
    for branch_key, branch in TALENT_TREES.items():
        for talent in branch['talents']:
            result.append({**talent, 'branch': branch_key, 'branch_name': branch['name'], 'branch_color': branch['color']})
    return result


def get_talent_by_id(talent_id):
    """根据ID获取天赋定义"""
    for branch in TALENT_TREES.values():
        for talent in branch['talents']:
            if talent['id'] == talent_id:
                return talent
    return None


def get_talent_effect(talent_id, level):
    """获取天赋在指定等级的效果值"""
    talent = get_talent_by_id(talent_id)
    if not talent or level <= 0:
        return 0
    return talent['effect_per_level'] * level
