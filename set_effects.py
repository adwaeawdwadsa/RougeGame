# set_effects.py
"""装备套装效果系统 — 穿戴同套装部件解锁额外加成

数据约定:
- bonuses 只写数值(扁平属性/百分比修饰符/元素伤害),档位描述由
  describe_set_bonus() 依据 items 共享显示名表自动生成,避免改了数值忘改文案。
- 扁平属性: attack/defense/speed/max_hp/max_mp,直接作用于玩家实体;
- 其余百分比/特殊属性走 Player 修饰符通道(_set_*),经 get_talent_stat 汇总;
- element_dmg: {'fire'/'ice'/'lightning'/'poison'/'shadow': 值}。
"""

# ========== 套装定义 ==========
# 每个套装定义包含：名称、颜色、可出现的slot列表、2件/4件(及以上)效果
EQUIPMENT_SETS = {
    'flame': {
        'name': '烈焰',
        'color': (255, 100, 50),
        'slots': ['weapon', 'armor', 'helmet', 'boots', 'legs', 'ring', 'necklace'],
        'bonuses': {
            2: {'attack': 8, 'element_dmg': {'fire': 10}},
            4: {'attack': 15, 'element_dmg': {'fire': 25}, 'max_hp': 50, 'crit_rate': 10},
        },
    },
    'frost': {
        'name': '霜冰',
        'color': (100, 180, 255),
        'slots': ['weapon', 'armor', 'helmet', 'boots', 'legs', 'ring', 'necklace'],
        'bonuses': {
            2: {'defense': 8, 'element_dmg': {'ice': 10}},
            4: {'defense': 15, 'element_dmg': {'ice': 25}, 'max_hp': 50, 'dmg_reduction': 8},
        },
    },
    'thunder': {
        'name': '雷霆',
        'color': (255, 220, 50),
        'slots': ['weapon', 'armor', 'helmet', 'boots', 'legs', 'ring', 'necklace'],
        'bonuses': {
            2: {'speed': 5, 'element_dmg': {'lightning': 10}},
            4: {'speed': 10, 'element_dmg': {'lightning': 25}, 'attack': 10, 'crit_damage': 30},
        },
    },
    'venom': {
        'name': '剧毒',
        'color': (100, 255, 100),
        'slots': ['weapon', 'armor', 'helmet', 'boots', 'legs', 'ring', 'necklace'],
        'bonuses': {
            2: {'element_dmg': {'poison': 15}, 'lifesteal': 3},
            4: {'element_dmg': {'poison': 30}, 'lifesteal': 8, 'attack': 12},
        },
    },
    'shadow': {
        'name': '暗影',
        'color': (150, 80, 220),
        'slots': ['weapon', 'armor', 'helmet', 'boots', 'legs', 'ring', 'necklace'],
        'bonuses': {
            2: {'element_dmg': {'shadow': 12}, 'crit_rate': 5, 'dodge_rate': 5},
            4: {'element_dmg': {'shadow': 28}, 'crit_rate': 10, 'dodge_rate': 5, 'crit_damage': 20, 'speed': 5},
        },
    },
    'guardian': {
        'name': '守护者',
        'color': (200, 200, 200),
        'slots': ['armor', 'helmet', 'boots', 'legs', 'ring'],
        'bonuses': {
            2: {'defense': 12, 'max_hp': 60},
            4: {'defense': 25, 'max_hp': 150, 'dmg_reduction': 12, 'thorns': 15},
        },
    },
    'berserker': {
        'name': '狂战士',
        'color': (255, 80, 80),
        'slots': ['weapon', 'armor', 'ring', 'necklace'],
        'bonuses': {
            2: {'attack': 12, 'crit_rate': 8},
            4: {'attack': 25, 'crit_rate': 15, 'crit_damage': 40, 'lifesteal': 5},
        },
    },
    'sage': {
        'name': '贤者',
        'color': (180, 100, 255),
        'slots': ['weapon', 'helmet', 'ring', 'necklace'],
        'bonuses': {
            2: {'max_mp': 40, 'exp_bonus': 15},
            4: {'max_mp': 80, 'exp_bonus': 30, 'gold_bonus': 20, 'attack': 8},
        },
    },
}

# 走玩家实体的扁平属性(其余键一律视为百分比修饰符)
FLAT_SET_STATS = {'attack', 'defense', 'speed', 'max_hp', 'max_mp'}


def _mapped_slot(slot):
    """物品原始slot -> 玩家装备格(与 items.EQUIP_SLOT_MAP 同源,延迟导入避免循环依赖)"""
    from items import EQUIP_SLOT_MAP
    return EQUIP_SLOT_MAP.get(slot, slot)


def assign_set_to_item(item_dict, set_id=None):
    """给物品分配套装归属(仅当该套装包含此装备槽时才写入 set_id)"""
    if item_dict.get('type') != 'equipment':
        return item_dict

    raw_slot = item_dict.get('slot', '')
    mapped_slot = _mapped_slot(raw_slot)

    if set_id is None:
        # 根据物品属性自动匹配套装
        stats = item_dict.get('stats', {})
        elem_dmg = item_dict.get('element_dmg', {})
        if 'shadow' in elem_dmg:
            set_id = 'shadow'
        elif 'fire' in elem_dmg:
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

    set_def = EQUIPMENT_SETS.get(set_id)
    if set_def and mapped_slot in set_def['slots']:
        item_dict['set_id'] = set_id
    return item_dict


def sets_for_slot(raw_slot):
    """返回某装备槽(原始slot)可以归属的全部套装id,供掉落/商店随机分配使用"""
    mapped = _mapped_slot(raw_slot)
    return [sid for sid, sd in EQUIPMENT_SETS.items() if mapped in sd['slots']]


def get_set_piece_counts(player):
    """统计玩家每个套装当前穿戴件数(仅统计槽位确实属于该套装的部件)。

    返回 {set_id: count},包含件数为1(尚未激活任何档位)的套装。
    """
    counts = {}
    if not hasattr(player, 'equipped_items'):
        return counts
    for slot, item in player.equipped_items.items():
        if not item:
            continue
        sid = item.get('set_id')
        set_def = EQUIPMENT_SETS.get(sid)
        if not set_def:
            continue
        # 防御性校验:槽位映射后必须属于该套装,否则视为脏数据不计入
        if _mapped_slot(slot) not in set_def['slots']:
            continue
        counts[sid] = counts.get(sid, 0) + 1
    return counts


def get_active_set_bonuses(player):
    """检查玩家当前装备的套装激活情况。

    返回 {set_id: {'name','color','count','total_slots','bonuses':{阈值:效果}}}
    仅包含至少激活一个档位的套装;件数为1的套装请用 get_set_piece_counts。
    """
    set_counts = get_set_piece_counts(player)
    result = {}
    for sid, count in set_counts.items():
        set_def = EQUIPMENT_SETS[sid]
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
    """从激活的套装加成中获取指定扁平/百分比属性总值"""
    total = 0
    for info in bonuses.values():
        for bonus in info['bonuses'].values():
            if stat_name in bonus:
                total += bonus[stat_name]
    return total


def get_set_bonus_elements(bonuses):
    """获取套装提供的元素伤害加成合计"""
    result = {}
    for info in bonuses.values():
        for bonus in info['bonuses'].values():
            for k, v in bonus.get('element_dmg', {}).items():
                result[k] = result.get(k, 0) + v
    return result


def describe_set_bonus(bonus):
    """根据档位效果数值自动生成中文描述(显示名/百分比规则与物品系统共享同一表)"""
    from items import EQUIP_STAT_DISPLAY_NAMES, PCT_STAT_KEYS, ELEMENT_DISPLAY_NAMES
    parts = []
    for key, val in bonus.items():
        if key in ('desc', 'element_dmg'):
            continue
        display = EQUIP_STAT_DISPLAY_NAMES.get(key, key)
        suffix = '%' if key in PCT_STAT_KEYS else ''
        parts.append(f"{display}+{val}{suffix}")
    for elem, val in (bonus.get('element_dmg') or {}).items():
        parts.append(f"{ELEMENT_DISPLAY_NAMES.get(elem, elem)}伤害+{val}")
    return '，'.join(parts)


def get_next_threshold(set_id, count):
    """返回下一个未激活的档位阈值;已全部激活返回None"""
    set_def = EQUIPMENT_SETS.get(set_id)
    if not set_def:
        return None
    for threshold in sorted(set_def['bonuses']):
        if count < threshold:
            return threshold
    return None


def format_set_info(item):
    """格式化物品的套装信息为显示文本"""
    sid = item.get('set_id')
    if not sid:
        return ''
    set_def = EQUIPMENT_SETS.get(sid)
    if not set_def:
        return ''
    return f"[{set_def['name']}套装]"
