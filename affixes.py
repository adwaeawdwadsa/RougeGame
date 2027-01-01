# affixes.py
"""词条/词缀系统 — 暗黑式装备随机词条

每件装备可附带1~4个随机词条（按稀有度决定数量），在装备生成时Roll出。
词条分为：基础属性词条、特殊效果词条、装备类型专属词条。
"""
import random

# ========== 词条定义 ==========
# type='stat': 直接加属性  type='effect': 特殊效果
# category: 'universal' 全装备可用, 'weapon' 武器专属, 'armor' 防具专属, 'accessory' 饰品专属
AFFIX_POOL = [
    # --- 基础属性词条（全装备可用）---
    {'id': 'str', 'name': '力量', 'type': 'stat', 'stat': 'attack', 'min': 2, 'max': 8, 'weight': 20, 'category': 'universal'},
    {'id': 'vit', 'name': '体魄', 'type': 'stat', 'stat': 'max_hp', 'min': 15, 'max': 50, 'weight': 18, 'category': 'universal'},
    {'id': 'int', 'name': '智慧', 'type': 'stat', 'stat': 'max_mp', 'min': 10, 'max': 30, 'weight': 15, 'category': 'universal'},
    {'id': 'def', 'name': '坚韧', 'type': 'stat', 'stat': 'defense', 'min': 2, 'max': 7, 'weight': 18, 'category': 'universal'},
    {'id': 'spd', 'name': '迅捷', 'type': 'stat', 'stat': 'speed', 'min': 1, 'max': 5, 'weight': 12, 'category': 'universal'},
    
    # --- 百分比词条 ---
    {'id': 'crit_rate', 'name': '锋锐', 'type': 'stat_pct', 'stat': 'crit_rate', 'min': 3, 'max': 10, 'weight': 8, 'category': 'weapon'},
    {'id': 'crit_dmg', 'name': '致命', 'type': 'stat_pct', 'stat': 'crit_damage', 'min': 10, 'max': 30, 'weight': 6, 'category': 'weapon'},
    {'id': 'lifesteal', 'name': '吸血', 'type': 'stat_pct', 'stat': 'lifesteal', 'min': 2, 'max': 8, 'weight': 5, 'category': 'weapon'},
    {'id': 'dmg_reduction', 'name': '守护', 'type': 'stat_pct', 'stat': 'dmg_reduction', 'min': 3, 'max': 8, 'weight': 6, 'category': 'armor'},
    {'id': 'thorns', 'name': '荆棘', 'type': 'stat_pct', 'stat': 'thorns', 'min': 5, 'max': 15, 'weight': 5, 'category': 'armor'},
    {'id': 'hp_regen', 'name': '再生', 'type': 'stat', 'stat': 'hp_regen', 'min': 2, 'max': 6, 'weight': 4, 'category': 'armor'},
    
    # --- 元素伤害词条（武器专属）---
    {'id': 'fire_dmg', 'name': '炎息', 'type': 'element', 'element': 'fire', 'min': 3, 'max': 12, 'weight': 8, 'category': 'weapon'},
    {'id': 'ice_dmg', 'name': '霜寒', 'type': 'element', 'element': 'ice', 'min': 3, 'max': 12, 'weight': 8, 'category': 'weapon'},
    {'id': 'lightning_dmg', 'name': '雷鸣', 'type': 'element', 'element': 'lightning', 'min': 3, 'max': 12, 'weight': 8, 'category': 'weapon'},
    {'id': 'poison_dmg', 'name': '剧毒', 'type': 'element', 'element': 'poison', 'min': 3, 'max': 12, 'weight': 8, 'category': 'weapon'},
    {'id': 'shadow_dmg', 'name': '暗影', 'type': 'element', 'element': 'shadow', 'min': 3, 'max': 12, 'weight': 8, 'category': 'weapon'},
    
    # --- 经济/功能类词条（饰品专属）---
    {'id': 'gold_bonus', 'name': '贪欲', 'type': 'stat_pct', 'stat': 'gold_bonus', 'min': 8, 'max': 25, 'weight': 6, 'category': 'accessory'},
    {'id': 'exp_bonus', 'name': '感悟', 'type': 'stat_pct', 'stat': 'exp_bonus', 'min': 8, 'max': 25, 'weight': 6, 'category': 'accessory'},
    {'id': 'cooldown_reduction', 'name': '急速', 'type': 'stat_pct', 'stat': 'cooldown_reduction', 'min': 5, 'max': 15, 'weight': 5, 'category': 'accessory'},
    
    # --- 高级词条（按稀有度限制）---
    {'id': 'double_strike', 'name': '连击', 'type': 'stat_pct', 'stat': 'double_strike_chance', 'min': 5, 'max': 15, 'weight': 4, 'category': 'weapon', 'min_rarity': 'rare'},
    {'id': 'execute', 'name': '斩杀', 'type': 'stat_pct', 'stat': 'execute_threshold', 'min': 5, 'max': 15, 'weight': 3, 'category': 'weapon', 'min_rarity': 'epic'},
    {'id': 'shield_per_battle', 'name': '守护', 'type': 'stat', 'stat': 'shield_per_battle', 'min': 20, 'max': 60, 'weight': 3, 'category': 'armor', 'min_rarity': 'rare'},
    {'id': 'element_mastery', 'name': '元素精通', 'type': 'stat_pct', 'stat': 'elem_damage_mult', 'min': 10, 'max': 25, 'weight': 3, 'category': 'weapon', 'min_rarity': 'legendary'},
    {'id': 'damage_reflect', 'name': '反伤', 'type': 'stat_pct', 'stat': 'damage_reflect', 'min': 10, 'max': 25, 'weight': 3, 'category': 'armor', 'min_rarity': 'epic'},
]

# 稀有度决定词条数量
RARITY_AFFIX_COUNT = {
    'common': 0,
    'uncommon': 1,
    'rare': 2,
    'epic': 3,
    'legendary': 4,
    'divine': 5,
}

# 稀有度影响词条数值范围倍率
RARITY_AFFIX_VALUE_MULT = {
    'common': 0.8,
    'uncommon': 1.0,
    'rare': 1.2,
    'epic': 1.4,
    'legendary': 1.6,
    'divine': 1.9,
}


def get_affixes_for_category(category):
    """根据装备类型获取可用词条池
    
    Args:
        category: 装备类型 ('weapon', 'armor', 'accessory')
    
    Returns:
        list: 可用词条列表
    """
    # 实际饰品模板/生成装备的 category 为 ring/necklace, 统一归入饰品专属词条池
    category_map = {
        'weapon': 'weapon',
        'armor': 'armor',
        'accessory': 'accessory',
        'ring': 'accessory',
        'necklace': 'accessory',
    }
    target_category = category_map.get(category, 'universal')
    
    return [
        affix for affix in AFFIX_POOL
        if affix.get('category', 'universal') in ('universal', target_category)
    ]


def roll_affixes(rarity, category=None, preferred_element=None):
    """根据稀有度随机Roll词条，返回 affix 列表
    
    Args:
        rarity: 装备稀有度
        category: 装备类型（用于筛选专属词条）
        preferred_element: 偏好元素(如死灵法师的 'shadow'), 提高对应元素词条权重
    
    Returns:
        list: 词条列表
    """
    count = RARITY_AFFIX_COUNT.get(rarity, 0)
    if count <= 0:
        return []
    
    # 获取可用词条池
    if category:
        pool = get_affixes_for_category(category)
    else:
        pool = list(AFFIX_POOL)
    
    # 根据稀有度筛选高级词条
    filtered_pool = [
        affix for affix in pool
        if affix.get('min_rarity') is None or 
        list(RARITY_AFFIX_COUNT.keys()).index(rarity) >= list(RARITY_AFFIX_COUNT.keys()).index(affix['min_rarity'])
    ]
    
    if not filtered_pool:
        filtered_pool = pool
    
    chosen = []
    for _ in range(count):
        if not filtered_pool:
            break
        weights = [
            a['weight'] * (4 if preferred_element and a.get('type') == 'element'
                           and a.get('element') == preferred_element else 1)
            for a in filtered_pool
        ]
        pick = random.choices(filtered_pool, weights=weights, k=1)[0]
        filtered_pool = [a for a in filtered_pool if a['id'] != pick['id']]
        
        # Roll数值（应用稀有度倍率）
        value_mult = RARITY_AFFIX_VALUE_MULT.get(rarity, 1.0)
        base_val = random.randint(pick['min'], pick['max'])
        val = int(base_val * value_mult)
        
        chosen.append({
            'id': pick['id'],
            'name': pick['name'],
            'type': pick['type'],
            'stat': pick.get('stat'),
            'element': pick.get('element'),
            'value': val,
            'category': pick.get('category', 'universal'),
        })
    return chosen


def apply_affixes_to_item(item_dict, preferred_element=None):
    """给一个物品dict附加随机词条（原地修改并返回）
    
    Args:
        item_dict: 物品字典
        preferred_element: 偏好元素(如死灵法师的 'shadow')
    
    Returns:
        dict: 修改后的物品字典
    """
    if item_dict.get('type') != 'equipment':
        return item_dict
    if item_dict.get('affixes'):
        return item_dict  # 已有词条不重复生成
    
    rarity = item_dict.get('rarity', 'common')
    category = item_dict.get('category')
    
    affixes = roll_affixes(rarity, category, preferred_element=preferred_element)
    if affixes:
        item_dict['affixes'] = affixes
        # 注意: 词条只保存在 affixes 列表中,由装备系统(_apply_item_contribution)
        # 独立结算,不再合并进 stats —— 否则穿戴时 stats 与 affixes 会被重复加成,
        # 且旧版浅拷贝下还会污染全局 ITEMS 模板。
        # 词条也不再追加到 description: UI 会通过 iter_equip_stat_rows 单独展示词条,
        # 旧逻辑会导致详情面板里词条在描述与属性行各显示一遍。

    return item_dict


RARITY_REFORGE_BASE = {
    'common': 0,
    'uncommon': 120,
    'rare': 220,
    'epic': 380,
    'legendary': 600,
    'divine': 900,
}


def get_item_reforge_cost(item, floor=1):
    """装备词条重铸费用(无词条的普通装备不可重铸, 返回0)。"""
    if not isinstance(item, dict) or item.get('type') != 'equipment':
        return 0
    rarity = item.get('rarity', 'common')
    base = RARITY_REFORGE_BASE.get(rarity, 0)
    if base <= 0 or RARITY_AFFIX_COUNT.get(rarity, 0) <= 0:
        return 0
    try:
        floor = max(1, int(floor or 1))
    except (TypeError, ValueError):
        floor = 1
    return int(base + floor * 20)


def reroll_item_affixes(player, item, floor=1):
    """重铸一件装备的全部词条；若已装备则对称更新属性贡献。

    返回 (成功, 消息, 花费金币)。
    """
    if not isinstance(item, dict) or item.get('type') != 'equipment':
        return False, "该物品不是装备", 0
    rarity = item.get('rarity', 'common')
    if RARITY_AFFIX_COUNT.get(rarity, 0) <= 0:
        return False, "该装备没有可重铸的词条", 0
    cost = get_item_reforge_cost(item, floor)
    gold = int(getattr(player, 'gold', 0) or 0)
    if gold < cost:
        return False, f"金币不足，重铸词条需要 {cost} 金币", cost

    from items import _apply_item_contribution, _refresh_set_bonuses
    equipped = False
    for it in (getattr(player, 'equipped_items', None) or {}).values():
        if it is item:
            equipped = True
            break
    if equipped:
        _apply_item_contribution(player, item, -1)
    item['affixes'] = roll_affixes(rarity, item.get('category'))
    try:
        from items import adapt_equipment_icon
        adapt_equipment_icon(item)
    except Exception:
        pass
    if equipped:
        _apply_item_contribution(player, item, +1)
        _refresh_set_bonuses(player)
    player.gold = gold - cost
    return True, f"{item.get('name', '装备')} 词条重铸完成（花费 {cost} 金币）", cost


def get_affix_stat_bonus(affixes, stat_name):
    """从词条列表中获取指定属性的总加成"""
    total = 0
    for a in affixes:
        if a.get('stat') == stat_name:
            total += a['value']
    return total


def get_affix_element_bonus(affixes):
    """从词条列表中获取元素伤害加成 dict"""
    result = {}
    for a in affixes:
        if a.get('type') == 'element':
            elem = a.get('element')
            if elem:
                result[elem] = result.get(elem, 0) + a['value']
    return result


def format_affixes(affixes):
    """格式化词条为显示文本"""
    if not affixes:
        return ''
    parts = []
    for a in affixes:
        if a.get('type') == 'element':
            elem_names = {'fire': '火', 'ice': '冰', 'lightning': '雷', 'poison': '毒', 'shadow': '影'}
            parts.append(f"{a['name']}({elem_names.get(a['element'], '?')}+{a['value']})")
        elif a.get('type') == 'stat_pct':
            stat_names = {
                'crit_rate': '暴击率',
                'crit_damage': '暴击伤害',
                'lifesteal': '吸血',
                'thorns': '反伤',
                'dmg_reduction': '减伤',
                'gold_bonus': '金币加成',
                'exp_bonus': '经验加成',
                'double_strike_chance': '连击几率',
                'execute_threshold': '斩杀线',
                'cooldown_reduction': '冷却缩减',
                'elem_damage_mult': '元素增伤',
                'damage_reflect': '反伤',
            }
            stat_display = stat_names.get(a['stat'], a['stat'])
            parts.append(f"{a['name']}({stat_display}+{a['value']}%)")
        elif a.get('type') == 'stat':
            stat_names = {
                'attack': '攻击力',
                'defense': '防御力',
                'max_hp': '最大生命',
                'max_mp': '最大魔力',
                'speed': '速度',
                'hp_regen': '生命再生',
                'shield_per_battle': '战斗护盾',
            }
            stat_display = stat_names.get(a['stat'], a['stat'])
            parts.append(f"{a['name']}({stat_display}+{a['value']})")
        else:
            parts.append(f"{a['name']}({a.get('stat', '?')}+{a['value']})")
    return ' | '.join(parts)
