# -*- coding: utf-8 -*-
"""天赋系统 - 4系天赋树，每系6~8个天赋，每个天赋5级"""

from data.talents_data import TALENT_TREES

# 百分比类战斗属性的叠加上限(单位:%)。
# 天赋 + 装备词条 + 套装 + 转生等多来源合并后统一 clamp，
# 避免出现"减伤>100%受击回血""反伤>100%""暴击溢出"等数值崩坏。
# 闪避/破甲/韧性/元素抗性的上限直接写在各自结算处(历史既有),不在此重复。
RATE_CAPS = {
    'crit_rate': 95,                # 暴击率: 永远保留5%不暴
    'double_strike_chance': 75,     # 连击率
    'execute_threshold': 75,        # 斩杀线
    'lifesteal': 60,                # 生命汲取
    'dmg_reduction': 80,            # 伤害减免
    'thorns': 75,                   # 荆棘反伤(与 damage_reflect 合并后)
}


def get_reset_cost(dungeon_floor):
    """重置天赋的金币费用(UI显示与实际扣费的唯一数据源)"""
    return 200 + max(0, dungeon_floor) * 50


# 天赋属性显示: 百分比属性集合与中文标签(供天赋界面与提示共用)
TALENT_PCT_STATS = {
    'crit_rate', 'crit_damage', 'double_strike_chance', 'execute_threshold',
    'armor_pierce', 'dmg_reduction', 'thorns', 'status_resist',
    'elem_damage_mult', 'elem_resist', 'skill_power_mult', 'cooldown_reduction',
    'gold_bonus', 'exp_bonus', 'lifesteal', 'dodge_rate',
    'hp_regen_pct', 'mp_regen_pct', 'guard_bonus', 'low_hp_dr',
    'boss_damage', 'elem_penetration',
}

TALENT_STAT_LABELS = {
    'attack': '攻击力', 'defense': '防御力', 'max_hp': '最大生命', 'max_mp': '最大魔力',
    'speed': '速度', 'crit_rate': '暴击率', 'crit_damage': '暴击伤害',
    'double_strike_chance': '连击率', 'execute_threshold': '斩杀线', 'armor_pierce': '破甲',
    'dmg_reduction': '伤害减免', 'hp_regen': '生命回复', 'hp_regen_pct': '生命回复',
    'thorns': '荆棘反伤', 'status_resist': '状态抗性', 'guard_bonus': '守护强化',
    'low_hp_dr': '背水减伤', 'elem_damage_mult': '元素伤害', 'elem_resist': '元素抗性',
    'fire_dmg': '火焰伤害', 'ice_dmg': '冰霜伤害', 'lightning_dmg': '雷电伤害',
    'poison_dmg': '毒素伤害', 'shadow_dmg': '暗影伤害', 'elem_penetration': '元素穿透',
    'skill_power_mult': '技能效果', 'gold_bonus': '金币获取', 'exp_bonus': '经验获取',
    'lifesteal': '生命汲取', 'dodge_rate': '闪避率', 'mp_regen': '魔力回复',
    'mp_regen_pct': '魔力回复', 'boss_damage': '猎杀增伤',
    'cooldown_reduction': '冷却缩减',
}


def format_talent_bonus_text(talent, level):
    """格式化天赋在指定等级的全部加成文本, 如 '速度+10，闪避率+5%'。"""
    if not talent or level <= 0:
        return ''
    bonus = get_talent_bonus_map(talent)
    parts = []
    for stat, per_level in bonus.items():
        val = per_level * level
        if isinstance(val, float) and val.is_integer():
            val = int(val)
        unit = '%' if stat in TALENT_PCT_STATS else ''
        label = TALENT_STAT_LABELS.get(stat, stat)
        parts.append(f"{label}+{val}{unit}")
    return '，'.join(parts)


def get_talent_bonus_map(talent):
    """获取天赋每级提供的全部属性加成 {stat: value}（终极天赋支持多属性）"""
    if not talent:
        return {}
    bonus = talent.get('bonus_stats')
    if bonus:
        return dict(bonus)
    return {talent['stat']: talent['effect_per_level']}


def get_branch_invested_points(learned_talents, branch_key):
    """获取玩家在某系普通天赋上的累计投入点数（不含终极天赋本身）"""
    branch = TALENT_TREES.get(branch_key)
    if not branch or not learned_talents:
        return 0
    return sum(learned_talents.get(t['id'], 0) for t in branch['talents'])


def get_talent_unlock_info(talent, learned_talents):
    """返回终极天赋解锁信息: (是否已解锁, 所需本系投入, 当前本系投入, 本系名称)

    普通天赋始终解锁, 返回 (True, 0, 0, '')。
    """
    if not talent or not talent.get('is_ultimate'):
        return True, 0, 0, ''
    branch_key = talent.get('branch', '')
    branch = TALENT_TREES.get(branch_key, {})
    required = talent.get('required_branch_points', 8)
    invested = get_branch_invested_points(learned_talents, branch_key)
    return invested >= required, required, invested, branch.get('name', '')


def get_all_talents():
    """获取所有天赋的扁平列表（含终极天赋）"""
    result = []
    for branch_key, branch in TALENT_TREES.items():
        for talent in branch['talents']:
            result.append({**talent, 'branch': branch_key, 'branch_name': branch['name'], 'branch_color': branch['color']})
        ultimate = branch.get('ultimate')
        if ultimate:
            result.append({**ultimate, 'branch': branch_key, 'branch_name': branch['name'], 'branch_color': branch['color']})
    return result


def get_talent_by_id(talent_id):
    """根据ID获取天赋定义（含终极天赋）"""
    for branch in TALENT_TREES.values():
        for talent in branch['talents']:
            if talent['id'] == talent_id:
                return talent
        ultimate = branch.get('ultimate')
        if ultimate and ultimate['id'] == talent_id:
            return ultimate
    return None


def get_talent_effect(talent_id, level):
    """获取天赋在指定等级的主效果值"""
    talent = get_talent_by_id(talent_id)
    if not talent or level <= 0:
        return 0
    return talent['effect_per_level'] * level
