# set_effects.py
"""装备套装效果系统 — 穿戴同套装部件解锁额外加成"""

# ========== 套装定义 ==========
# 每个套装定义包含：名称、需要的slot列表、2件/4件效果
EQUIPMENT_SETS = {
    'flame': {
        'name': '烈焰',
        'color': (255, 100, 50),
        'slots': ['weapon', 'armor', 'helmet', 'boots'],
        'bonuses': {
            2: {'attack': 8, 'element_dmg': {'fire': 10}, 'desc': '攻击+8, 火焰伤害+10'},
            4: {'attack': 15, 'element_dmg': {'fire': 25}, 'max_hp': 50, 'crit_rate': 10, 'desc': '攻击+15, 火焰伤害+25, HP+50, 暴击率+10%'},
        },
    },
    'frost': {
        'name': '霜冰',
        'color': (100, 180, 255),
        'slots': ['weapon', 'armor', 'helmet', 'boots'],
        'bonuses': {
            2: {'defense': 8, 'element_dmg': {'ice': 10}, 'desc': '防御+8, 冰霜伤害+10'},
            4: {'defense': 15, 'element_dmg': {'ice': 25}, 'max_hp': 50, 'dmg_reduction': 8, 'desc': '防御+15, 冰霜伤害+25, HP+50, 减伤8%'},
        },
    },
    'thunder': {
        'name': '雷霆',
        'color': (255, 220, 50),
        'slots': ['weapon', 'armor', 'helmet', 'boots'],
        'bonuses': {
            2: {'speed': 5, 'element_dmg': {'lightning': 10}, 'desc': '速度+5, 雷电伤害+10'},
            4: {'speed': 10, 'element_dmg': {'lightning': 25}, 'attack': 10, 'crit_damage': 30, 'desc': '速度+10, 雷电伤害+25, 攻击+10, 暴击伤害+30%'},
        },
    },
    'venom': {
        'name': '剧毒',
        'color': (100, 255, 100),
        'slots': ['weapon', 'armor', 'helmet', 'boots'],
        'bonuses': {
            2: {'element_dmg': {'poison': 15}, 'lifesteal': 3, 'desc': '毒伤害+15, 吸血3%'},
            4: {'element_dmg': {'poison': 30}, 'lifesteal': 8, 'attack': 12, 'desc': '毒伤害+30, 吸血8%, 攻击+12'},
        },
    },
    'guardian': {
        'name': '守护者',
        'color': (200, 200, 200),
        'slots': ['armor', 'helmet', 'boots', 'ring'],
        'bonuses': {
            2: {'defense': 12, 'max_hp': 60, 'desc': '防御+12, HP+60'},
            4: {'defense': 25, 'max_hp': 150, 'dmg_reduction': 12, 'thorns': 15, 'desc': '防御+25, HP+150, 减伤12%, 反伤15%'},
        },
    },
    'berserker': {
        'name': '狂战士',
        'color': (255, 80, 80),
        'slots': ['weapon', 'armor', 'ring', 'necklace'],
        'bonuses': {
            2: {'attack': 12, 'crit_rate': 8, 'desc': '攻击+12, 暴击率+8%'},
            4: {'attack': 25, 'crit_rate': 15, 'crit_damage': 40, 'lifesteal': 5, 'desc': '攻击+25, 暴击率+15%, 暴击伤害+40%, 吸血5%'},
        },
    },
    'sage': {
        'name': '贤者',
        'color': (180, 100, 255),
        'slots': ['weapon', 'helmet', 'ring', 'necklace'],
        'bonuses': {
            2: {'max_mp': 40, 'exp_bonus': 15, 'desc': 'MP+40, 经验加成+15%'},
            4: {'max_mp': 80, 'exp_bonus': 30, 'gold_bonus': 20, 'attack': 8, 'desc': 'MP+80, 经验+30%, 金币+20%, 攻击+8'},
        },
    },
}


def assign_set_to_item(item_dict, set_id=None):
    """给物品分配套装归属"""
    if item_dict.get('type') != 'equipment':
        return item_dict
    if set_id is None:
        # 根据物品属性自动匹配套装
        stats = item_dict.get('stats', {})
        elem_dmg = item_dict.get('element_dmg', {})
        slot = item_dict.get('slot', '')
        
        if 'fire' in elem_dmg:
            set_id = 'flame'
        elif 'ice' in elem_dmg:
            set_id = 'frost'
        elif 'lightning' in elem_dmg:
            set_id = 'thunder'
        elif 'poison' in elem_dmg:
            set_id = 'venom'
        elif stats.get('defense', 0) > stats.get('attack', 0):
            set_id = 'guardian'
        elif stats.get('attack', 0) > 10:
            set_id = 'berserker'
        else:
            set_id = 'sage'
    
    # 检查该套装是否包含此slot
    set_def = EQUIPMENT_SETS.get(set_id)
    if set_def:
        slot = item_dict.get('slot', '')
        # 映射slot
        slot_map = {'accessory': 'ring'}
        mapped_slot = slot_map.get(slot, slot)
        if mapped_slot in set_def['slots']:
            item_dict['set_id'] = set_id
    return item_dict


def get_active_set_bonuses(player):
    """检查玩家当前装备的套装激活情况，返回 {set_id: {'count': n, 'bonuses': {...}}}"""
    if not hasattr(player, 'equipped_items'):
        return {}
    
    set_counts = {}
    for slot, item in player.equipped_items.items():
        if item and item.get('set_id'):
            sid = item['set_id']
            set_counts[sid] = set_counts.get(sid, 0) + 1
    
    result = {}
    for sid, count in set_counts.items():
        set_def = EQUIPMENT_SETS.get(sid)
        if not set_def:
            continue
        active_bonuses = {}
        for threshold, bonus in sorted(set_def['bonuses'].items()):
            if count >= threshold:
                active_bonuses[threshold] = bonus
        if active_bonuses:
            result[sid] = {
                'name': set_def['name'],
                'color': set_def['color'],
                'count': count,
                'total_slots': len(set_def['slots']),
                'bonuses': active_bonuses,
            }
    return result


def get_set_bonus_stat(bonuses, stat_name):
    """从激活的套装加成中获取指定属性总值"""
    total = 0
    for sid, info in bonuses.items():
        for threshold, bonus in info['bonuses'].items():
            if stat_name in bonus:
                total += bonus[stat_name]
    return total


def get_set_bonus_elements(bonuses):
    """获取套装提供的元素伤害加成"""
    result = {}
    for sid, info in bonuses.items():
        for threshold, bonus in info['bonuses'].items():
            elem = bonus.get('element_dmg', {})
            for k, v in elem.items():
                result[k] = result.get(k, 0) + v
    return result


def format_set_info(item):
    """格式化物品的套装信息为显示文本"""
    sid = item.get('set_id')
    if not sid:
        return ''
    set_def = EQUIPMENT_SETS.get(sid)
    if not set_def:
        return ''
    return f"[{set_def['name']}套装]"
