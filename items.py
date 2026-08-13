import random
import os

ITEM_TYPES = {
    'consumable': '消耗品',
    'equipment': '装备',
}

ITEM_RARITY = {
    'common': {'name': '普通', 'color': (255, 255, 255), 'drop_rate': 0.6},
    'uncommon': {'name': '优秀', 'color': (100, 255, 100), 'drop_rate': 0.25},
    'rare': {'name': '稀有', 'color': (100, 150, 255), 'drop_rate': 0.1},
    'epic': {'name': '史诗', 'color': (160, 100, 255), 'drop_rate': 0.04},
    'legendary': {'name': '传说', 'color': (255, 200, 100), 'drop_rate': 0.01},
}

EQUIPMENT_SLOTS = {
    'weapon': '武器',
    'armor': '护甲',
    'helmet': '头盔',
    'boots': '靴子',
    'legs': '护腿',
    'ring': '戒指',
    'necklace': '项链',
    'accessory': '饰品',
}

ITEMS = {}

def get_item(item_id):
    """获取物品数据"""
    return ITEMS.get(item_id)

def find_item_by(item_type=None, slot=None, effect_key=None):
    """按条件搜索 ITEMS 中的第一个匹配项。

    item_type: 'equipment' / 'consumable'
    slot: 'weapon' / 'armor' / 'ring' / ...
    effect_key: 'heal' / 'restore_mp' / 'gold' / ...
    """
    for item in ITEMS.values():
        if item_type and item.get('type') != item_type:
            continue
        if slot and item.get('slot') != slot:
            continue
        if effect_key and effect_key not in item.get('effect', {}):
            continue
        return item
    return None

def create_item_instance(item_id, quantity=1):
    """创建物品实例"""
    item_data = ITEMS.get(item_id)
    if not item_data:
        return None
    inst = {
        'id': item_id,
        'name': item_data['name'],
        'type': item_data['type'],
        'rarity': item_data['rarity'],
        'icon': item_data['icon'],
        'quantity': quantity,
        **item_data,
    }
    # 装备附带词条
    if inst.get('type') == 'equipment' and not inst.get('affixes'):
        try:
            from affixes import apply_affixes_to_item
            apply_affixes_to_item(inst)
        except Exception:
            pass
    # 装备分配套装
    if inst.get('type') == 'equipment' and not inst.get('set_id'):
        try:
            from set_effects import assign_set_to_item
            assign_set_to_item(inst)
        except Exception:
            pass
    return inst

def roll_rarity():
    """根据掉落率随机选择稀有度"""
    roll = random.random()
    cumulative = 0
    for rarity, data in ITEM_RARITY.items():
        cumulative += data['drop_rate']
        if roll < cumulative:
            return rarity
    return 'common'

def get_random_item_by_rarity(rarity):
    """根据稀有度获取随机物品"""
    items_by_rarity = [item_id for item_id, item_data in ITEMS.items() if item_data['rarity'] == rarity]
    if not items_by_rarity:
        return None
    return random.choice(items_by_rarity)

def get_random_item_id(item_type=None, categories=None, rarities=None):
    candidates = []
    for item_id, item_data in ITEMS.items():
        if item_type and item_data.get('type') != item_type:
            continue
        if categories and item_data.get('category') not in categories:
            continue
        if rarities and item_data.get('rarity') not in rarities:
            continue
        candidates.append(item_id)
    if not candidates:
        return None
    return random.choice(candidates)

def generate_shop_inventory(floor=1, count=24, category_filter='all'):
    """生成商店库存，支持按分类筛选。

    Args:
        floor: 当前层数，影响稀有度和价格
        count: 商品数量
        category_filter: 筛选类别，对应 SHOP_CATEGORY_GROUPS 的键
    """
    shop_items = []
    group = SHOP_CATEGORY_GROUPS.get(category_filter, SHOP_CATEGORY_GROUPS['all'])
    filter_cats = group.get('categories')  # None 表示不筛选

    # 提高高品质刷新率：层数越高，高品质概率越大
    # 商店专用稀有度权重（比普通掉落更慷慨）
    def _roll_shop_rarity(floor):
        roll = random.random()
        # 基础概率 + 层数加成
        floor_bonus = min(0.15, floor * 0.015)
        if roll < 0.35 - floor_bonus * 0.5:       # common
            return 'common'
        elif roll < 0.60 - floor_bonus * 0.3:      # uncommon
            return 'uncommon'
        elif roll < 0.80 + floor_bonus:            # rare
            return 'rare'
        elif roll < 0.93 + floor_bonus * 0.5:      # epic
            return 'epic'
        else:                                       # legendary
            return 'legendary'

    # 商店专用：确保装备附带套装
    def _ensure_shop_set(item, floor):
        """商店装备必定附带套装或提高套装几率"""
        if item.get('type') != 'equipment':
            return
        if item.get('set_id'):
            return  # 已有套装
        # 层数越高，套装几率越大
        set_chance = 0.5 + min(0.4, floor * 0.05)  # 50% ~ 90%
        if random.random() < set_chance:
            from set_effects import assign_set_to_item
            # 强制分配套装：先尝试自动匹配，若失败则随机分配
            old_set = item.get('set_id')
            assign_set_to_item(item)
            if not item.get('set_id'):
                # 自动匹配失败，随机选一个套装
                from set_effects import EQUIPMENT_SETS
                possible_sets = [sid for sid in EQUIPMENT_SETS 
                                  if item.get('slot', '') in EQUIPMENT_SETS[sid]['slots']]
                if possible_sets:
                    chosen_set = random.choice(possible_sets)
                    assign_set_to_item(item, set_id=chosen_set)

    # 商店专用：过滤金币/金币袋（降低出现几率）
    def _get_shop_consumable_categories():
        """获取商店消耗品分类（排除金币和金币袋）"""
        # 只有极低概率出现金币/金币袋
        if random.random() < 0.08:  # 8% 概率出现金币
            return ['gold', 'coins']
        return ['potion', 'food', 'book']

    # 根据筛选类别决定商品比例
    if filter_cats:
        # 有筛选：全部商品来自该类别
        for _ in range(count):
            item_id = None
            actual_cats = [c for c in filter_cats if c not in ('gold', 'coins')]
            if not actual_cats:
                actual_cats = filter_cats
            # 尝试多次获取符合类别的物品
            for _attempt in range(5):
                rarity = _roll_shop_rarity(floor)
                item_id = get_random_item_id(categories=actual_cats, rarities=[rarity])
                if item_id:
                    break
            # 如果还是找不到，放宽稀有度限制
            if not item_id:
                item_id = get_random_item_id(categories=actual_cats)
            # 最后兜底：如果真找不到就跳过（不允许跨类别回退）
            if not item_id:
                continue
            item = create_item_instance(item_id) if item_id else None
            if item:
                _ensure_shop_element(item, floor)
                _ensure_shop_set(item, floor)
                price_scale = 1.0 + max(0, floor - 1) * 0.08
                item['buy_price'] = max(1, int(item.get('buy_price', 10) * price_scale))
                shop_items.append(item)
    else:
        # 无筛选：按类别均衡分配
        # 武器 28%, 防具 32%, 饰品 20%, 消耗品 20%
        category_slots = [
            (['weapon'], 0.28),
            (['armor', 'shield', 'helmet', 'boots'], 0.32),
            (['accessory'], 0.20),
            (_get_shop_consumable_categories(), 0.20),
        ]
        for cats, ratio in category_slots:
            slot_count = max(1, int(count * ratio))
            for _ in range(slot_count):
                rarity = _roll_shop_rarity(floor)
                item_id = get_random_item_id(categories=cats, rarities=[rarity])
                if not item_id:
                    item_id = get_random_item_by_rarity(rarity)
                item = create_item_instance(item_id) if item_id else None
                if item:
                    _ensure_shop_element(item, floor)
                    _ensure_shop_set(item, floor)
                    price_scale = 1.0 + max(0, floor - 1) * 0.08
                    item['buy_price'] = max(1, int(item.get('buy_price', 10) * price_scale))
                    shop_items.append(item)
        # 补齐到 count
        while len(shop_items) < count:
            rarity = _roll_shop_rarity(floor)
            item_id = get_random_item_by_rarity(rarity)
            item = create_item_instance(item_id) if item_id else None
            if item:
                _ensure_shop_element(item, floor)
                _ensure_shop_set(item, floor)
                price_scale = 1.0 + max(0, floor - 1) * 0.08
                item['buy_price'] = max(1, int(item.get('buy_price', 10) * price_scale))
                shop_items.append(item)
        shop_items = shop_items[:count]

    return shop_items


def _ensure_shop_element(item, floor):
    """确保商店武器/饰品附带元素加成（若尚未有）"""
    if item.get('type') != 'equipment':
        return
    slot = item.get('slot', '')
    if slot not in ('weapon', 'ring', 'necklace'):
        return
    if item.get('element_dmg'):
        return  # 已有元素属性
    # 商店物品元素概率更高
    elem_chance = 0.35 + min(0.3, floor * 0.03)
    if random.random() < elem_chance:
        elem_types = ['fire', 'ice', 'lightning', 'poison']
        elem_count = random.randint(1, 2)
        chosen = random.sample(elem_types, min(elem_count, len(elem_types)))
        elem_dmg = {}
        elem_names = {'fire': '火焰', 'ice': '冰霜', 'lightning': '雷电', 'poison': '剧毒'}
        elem_desc_parts = []
        base_val = max(2, item.get('stats', {}).get('attack', 5))
        for et in chosen:
            val = max(1, int(base_val * random.uniform(0.3, 0.6)))
            elem_dmg[et] = val
            elem_desc_parts.append(f"{elem_names[et]}+{val}")
        item['element_dmg'] = elem_dmg
        item['element_desc'] = "、".join(elem_desc_parts)
        old_desc = item.get('description', '')
        item['description'] = old_desc + f" 附带{'、'.join(elem_desc_parts)}伤害。"
        item['buy_price'] = max(1, int(item.get('buy_price', 10) * 1.3))
        item['sell_price'] = max(1, item['buy_price'] // 2)

def drop_random_item(floor=1):
    """战斗后随机掉落物品"""
    drop_chance = 0.3 + floor * 0.05
    drop_chance = min(0.8, drop_chance)
    
    if random.random() > drop_chance:
        return None
    
    rarity = roll_rarity()
    item_id = get_random_item_by_rarity(rarity)
    
    if not item_id:
        return None
    
    return create_item_instance(item_id)


# ===== BOSS专属掉落物 =====

# BOSS掉落武器子类型池
BOSS_WEAPON_NAMES = {
    'sword': ['屠龙者', '灭世之刃', '深渊裁决', '永恒之剑', '帝王之怒'],
    'dao': ['裂天战刀', '灭世魔刀', '血饮狂刀', '泰坦战刃'],
    'staff': ['虚空权杖', '天启法杖', '灾厄之杖', '秘法根源'],
    'bow': ['弑神之弓', '风暴使者', '幽冥猎弓', '星辰之矢'],
    'dagger': ['末日匕锋', '碎星短刃', '雷霆匕刃', '影袭匕首'],
}

BOSS_ARMOR_NAMES = ['龙鳞战甲', '深渊护甲', '永恒之盾', '泰坦壁垒', '神盾艾吉斯']
BOSS_HELMET_NAMES = ['龙皇冠', '深渊之盔', '智慧之冠', '战神头盔']
BOSS_BOOTS_NAMES = ['风神之靴', '虚空行者', '疾风战靴', '深渊踏靴']
BOSS_ACCESSORY_NAMES = ['龙之指环', '深渊之心', '永恒吊坠', '命运之链', '虚空圣符']

BOSS_CONSUMABLE_NAMES = {
    'potion': ['龙血药剂', '虚空精华', '永恒灵药', 'BOSS之息'],
    'food': ['龙心盛宴', '深渊佳肴', '永恒之宴'],
    'book': ['龙之秘典', '深渊法典', '永恒之书', '战神图鉴'],
}

BOSS_CONSUMABLE_ICONS = 'itembig_1012300503.png'

_EQUIP_TYPE_CONFIG = {
    'weapon': {
        'name_pool': BOSS_WEAPON_NAMES,
        'slot': 'weapon',
        'stats_fn': lambda f, st: {'attack': int(15 + f * 3 * random.uniform(0.8, 1.2))} | ({'max_mp': int(10 + f * 1.5)} if st == 'staff' else {'defense': int(5 + f * 0.5)} if st in ('dao', 'dagger') else {}),
        'subtype_fn': lambda: random.choice(list(BOSS_WEAPON_NAMES.keys())),
    },
    'armor': {
        'name_pool': BOSS_ARMOR_NAMES,
        'slot': 'armor',
        'stats_fn': lambda f, st: {'defense': int(12 + f * 2.5), 'max_hp': int(20 + f * 3)},
    },
    'helmet': {
        'name_pool': BOSS_HELMET_NAMES,
        'slot': 'helmet',
        'stats_fn': lambda f, st: {'defense': int(8 + f * 2), 'max_mp': int(10 + f * 1)},
    },
    'boots': {
        'name_pool': BOSS_BOOTS_NAMES,
        'slot': 'boots',
        'stats_fn': lambda f, st: {'speed': int(3 + f * 0.5), 'defense': int(5 + f * 1.5)},
    },
    'accessory': {
        'name_pool': BOSS_ACCESSORY_NAMES,
        'slot_fn': lambda: random.choice(['ring', 'necklace']),
        'stats_fn': lambda f, st: {'attack': int(8 + f * 1.5), 'max_hp': int(15 + f * 2)},
    },
}

_ELEMENT_NAMES_MAP = {'fire': '火焰', 'ice': '冰霜', 'lightning': '雷电', 'poison': '剧毒'}
_SUBTYPE_NAME_MAP = {'sword': '剑', 'dao': '刀', 'staff': '法杖', 'bow': '弓', 'dagger': '匕首'}
_CONS_TYPE_EFFECTS = {
    'potion': lambda f: {'heal': 100 + f * 20, 'mana': 50 + f * 10},
    'food': lambda f: {'heal': 80 + f * 15, 'buff_atk': 20, 'buff_duration': 3},
    'book': lambda f: {'exp': 200 + f * 50},
}

def _get_equip_icon(slot, subtype=None):
    if slot == 'weapon' and subtype:
        return FIXED_EQUIPMENT_ICONS['weapon'].get(subtype, '装'), 'image'
    elif slot == 'ring':
        return FIXED_EQUIPMENT_ICONS['slot']['ring'], 'image'
    elif slot == 'necklace':
        return FIXED_EQUIPMENT_ICONS['slot']['necklace'], 'image'
    elif slot == 'armor':
        return FIXED_EQUIPMENT_ICONS['slot']['armor'], 'image'
    elif slot == 'helmet':
        return FIXED_EQUIPMENT_ICONS['slot']['helmet'], 'image'
    elif slot == 'boots':
        return FIXED_EQUIPMENT_ICONS['slot']['boots'], 'image'
    return '装', 'text'

def generate_boss_drop(floor=1):
    """生成BOSS专属掉落物（必定掉落1-3件高品质装备+消耗品）"""
    drops = []

    for _ in range(random.randint(2, 3)):
        rarity = 'legendary' if random.random() < 0.3 else 'epic'
        equip_type = random.choice(list(_EQUIP_TYPE_CONFIG.keys()))
        config = _EQUIP_TYPE_CONFIG[equip_type]

        subtype = None
        if config.get('subtype_fn'):
            subtype = config['subtype_fn']()
            name = random.choice(config['name_pool'][subtype])
        else:
            name = random.choice(config['name_pool'])

        slot = config.get('slot_fn', lambda: config['slot'])()
        stats = config['stats_fn'](floor, subtype or '')

        elem_count = 2 if rarity == 'epic' else random.randint(2, 3)
        chosen_elem = random.sample(list(_ELEMENT_NAMES_MAP.keys()), min(elem_count, len(_ELEMENT_NAMES_MAP)))
        elem_dmg = {}
        elem_desc_parts = []
        base_val = stats.get('attack', 10)
        for et in chosen_elem:
            val = max(3, int(base_val * random.uniform(0.4, 0.7)))
            elem_dmg[et] = val
            elem_desc_parts.append(f"{_ELEMENT_NAMES_MAP[et]}+{val}")

        item_id = f"boss_drop_{floor}_{len(drops)}_{random.randint(1000, 9999)}"
        buy_price = int((15 + floor * 3) * 10 * (1.5 if rarity == 'legendary' else 1.2))
        icon, icon_type = _get_equip_icon(slot, subtype)

        item = {
            'id': item_id, 'name': name, 'type': 'equipment', 'category': equip_type,
            'rarity': rarity, 'slot': slot,
            'description': f"BOSS专属装备。附带{'、'.join(elem_desc_parts)}元素伤害。",
            'stats': stats, 'element_dmg': elem_dmg, 'element_desc': "、".join(elem_desc_parts),
            'icon': icon, 'icon_type': icon_type,
            'buy_price': max(1, buy_price), 'sell_price': max(1, buy_price // 2),
        }

        if slot == 'weapon' and subtype:
            item['weapon_subtype'] = subtype
            item['weapon_subtype_name'] = _SUBTYPE_NAME_MAP.get(subtype, subtype)

        ITEMS[item_id] = dict(item)
        item_instance = create_item_instance(item_id)
        if item_instance:
            drops.append(item_instance)

    cons_type = random.choice(['potion', 'food', 'book'])
    cons_name = random.choice(BOSS_CONSUMABLE_NAMES[cons_type])
    cons_id = f"boss_cons_{floor}_{random.randint(1000, 9999)}"
    effect = _CONS_TYPE_EFFECTS[cons_type](floor)

    cons_item = {
        'id': cons_id, 'name': cons_name, 'type': 'consumable', 'category': cons_type,
        'rarity': 'epic', 'description': 'BOSS专属消耗品，效果强大。',
        'effect': effect,
        'icon': BOSS_CONSUMABLE_ICONS, 'icon_type': 'image',
        'buy_price': max(1, (50 + floor * 10)), 'sell_price': max(1, (50 + floor * 10) // 2),
    }
    ITEMS[cons_id] = dict(cons_item)
    cons_instance = create_item_instance(cons_id)
    if cons_instance:
        drops.append(cons_instance)

    return drops

def use_item(player, item):
    """使用物品"""
    item_data = ITEMS.get(item['id'])
    if not item_data:
        return False, "物品不存在"
    
    if item_data['type'] != 'consumable':
        return False, "该物品不可使用"
    
    effect = item_data.get('effect', {})
    
    if 'heal' in effect:
        amount = effect['heal']
        actual = player.heal(amount)
        return True, f"使用了 {item_data['name']}，恢复了 {actual} HP"
    
    if 'restore_mp' in effect:
        amount = effect['restore_mp']
        actual = player.restore_mp(amount)
        return True, f"使用了 {item_data['name']}，恢复了 {actual} MP"
    
    if 'gold' in effect:
        min_gold, max_gold = effect['gold']
        amount = random.randint(min_gold, max_gold)
        player.gold += amount
        return True, f"打开了 {item_data['name']}，获得了 {amount} 金币"
    
    if 'exp' in effect:
        amount = effect['exp']
        if hasattr(player, 'gain_exp'):
            player.gain_exp(amount)
        elif hasattr(player, 'exp'):
            player.exp += amount
        return True, f"研读了 {item_data['name']}，获得了 {amount} 点经验"
    
    return False, "物品效果未知"

def _apply_set_bonus_delta(player, old_bonuses, new_bonuses, adding=True):
    """计算新旧套装加成差值并应用到玩家"""
    from set_effects import get_set_bonus_stat, get_set_bonus_elements
    
    # 获取所有出现过的属性键
    all_stats = set()
    for info in old_bonuses.values():
        for b in info['bonuses'].values():
            all_stats.update(k for k in b if k != 'desc' and k != 'element_dmg')
    for info in new_bonuses.values():
        for b in info['bonuses'].values():
            all_stats.update(k for k in b if k != 'desc' and k != 'element_dmg')
    
    old_vals = {s: get_set_bonus_stat(old_bonuses, s) for s in all_stats}
    new_vals = {s: get_set_bonus_stat(new_bonuses, s) for s in all_stats}
    
    for stat in all_stats:
        delta = new_vals[stat] - old_vals[stat]
        if delta == 0:
            continue
        if stat == 'max_hp':
            player.max_hp += delta
            if delta > 0:
                player.hp += delta
            else:
                player.hp = min(player.hp, player.max_hp)
        elif stat == 'max_mp':
            player.max_mp += delta
            if delta > 0:
                player.mp += delta
            else:
                player.mp = min(player.mp, player.max_mp)
        elif hasattr(player, stat):
            setattr(player, stat, max(1, getattr(player, stat) + delta))
    
    # 元素伤害差值
    old_elem = get_set_bonus_elements(old_bonuses)
    new_elem = get_set_bonus_elements(new_bonuses)
    all_elems = set(list(old_elem.keys()) + list(new_elem.keys()))
    if hasattr(player, 'element_dmg'):
        for elem in all_elems:
            delta = new_elem.get(elem, 0) - old_elem.get(elem, 0)
            if delta != 0:
                player.element_dmg[elem] = max(0, player.element_dmg.get(elem, 0) + delta)
    
    # 百分比属性（crit_rate, lifesteal等）存到临时属性
    pct_stats = {'crit_rate', 'crit_damage', 'lifesteal', 'thorns', 'dmg_reduction', 'gold_bonus', 'exp_bonus'}
    for stat in pct_stats:
        old_v = get_set_bonus_stat(old_bonuses, stat)
        new_v = get_set_bonus_stat(new_bonuses, stat)
        delta = new_v - old_v
        if delta != 0:
            key = f'_set_{stat}'
            if not hasattr(player, key):
                setattr(player, key, 0)
            setattr(player, key, getattr(player, key) + delta)


def equip_item(player, item):
    """装备物品"""
    item_data = ITEMS.get(item['id'])
    if not item_data:
        return False, "物品不存在"
    
    if item_data['type'] != 'equipment':
        return False, "该物品不是装备"
    
    slot = item_data.get('slot')
    if not slot:
        return False, "装备槽位未知"
    
    if not hasattr(player, 'equipped_items'):
        player.equipped_items = {
            'helmet': None,
            'armor': None,
            'legs': None,
            'boots': None,
            'weapon': None,
            'necklace': None,
            'ring': None,
        }
    
    slot_map = {
        'weapon': 'weapon',
        'armor': 'armor',
        'accessory': 'ring',
        'necklace': 'necklace',
    }
    target_slot = slot_map.get(slot, slot)
    
    old_item = player.equipped_items.get(target_slot)
    
    for stat_name, stat_value in item_data.get('stats', {}).items():
        if stat_name == 'max_hp':
            player.max_hp += stat_value
            player.hp += stat_value
        elif stat_name == 'max_mp':
            player.max_mp += stat_value
            player.mp += stat_value
        elif hasattr(player, stat_name):
            setattr(player, stat_name, getattr(player, stat_name) + stat_value)
    
    # 元素伤害属性
    elem_dmg = item_data.get('element_dmg', {})
    if elem_dmg and hasattr(player, 'element_dmg'):
        for elem, val in elem_dmg.items():
            player.element_dmg[elem] = player.element_dmg.get(elem, 0) + val
    
    # 词条属性加成（使用item实例上的affixes，而非item_data）
    affixes = item.get('affixes', [])
    for a in affixes:
        atype = a.get('type')
        stat = a.get('stat')
        val = a.get('value', 0)
        if atype == 'stat':
            if stat == 'max_hp':
                player.max_hp += val
                player.hp += val
            elif stat == 'max_mp':
                player.max_mp += val
                player.mp += val
            elif stat == 'hp_regen':
                if not hasattr(player, '_affix_hp_regen'):
                    player._affix_hp_regen = 0
                player._affix_hp_regen += val
            elif hasattr(player, stat):
                setattr(player, stat, getattr(player, stat) + val)
        elif atype == 'stat_pct':
            # 百分比词条存到临时属性，由get_talent_stat计算时合并
            key = f'_affix_{stat}'
            if not hasattr(player, key):
                setattr(player, key, 0)
            setattr(player, key, getattr(player, key) + val)
        elif atype == 'element':
            elem = a.get('element')
            if elem and hasattr(player, 'element_dmg'):
                player.element_dmg[elem] = player.element_dmg.get(elem, 0) + val
    
    # 套装效果：重新计算（在装备槽更新后）
    player.equipped_items[target_slot] = item
    
    # 应用套装加成
    try:
        from set_effects import get_active_set_bonuses, get_set_bonus_stat, get_set_bonus_elements
        # 先清除旧套装加成（简化：直接重算差值）
        old_bonuses = getattr(player, '_active_set_bonuses', {})
        new_bonuses = get_active_set_bonuses(player)
        player._active_set_bonuses = new_bonuses
        _apply_set_bonus_delta(player, old_bonuses, new_bonuses, adding=True)
    except Exception:
        pass

    # 发送装备事件（成就系统）
    try:
        from events import EventType, EventSystem
        EventSystem.get().trigger_event(EventType.ITEM_EQUIPPED, {
            'item_id': item_data.get('id'),
            'name': item_data.get('name'),
            'rarity': item_data.get('rarity', 'common'),
            'slot': slot,
            'stats': item_data.get('stats', {}),
        }, player)
    except Exception:
        pass
    
    if old_item:
        old_data = ITEMS.get(old_item['id'])
        if old_data:
            for stat_name, stat_value in old_data.get('stats', {}).items():
                if stat_name == 'max_hp':
                    player.max_hp -= stat_value
                    player.hp = min(player.hp, player.max_hp)
                elif stat_name == 'max_mp':
                    player.max_mp -= stat_value
                    player.mp = min(player.mp, player.max_mp)
                elif hasattr(player, stat_name):
                    setattr(player, stat_name, max(1, getattr(player, stat_name) - stat_value))
            # 移除旧装备元素伤害
            old_elem = old_data.get('element_dmg', {})
            if old_elem and hasattr(player, 'element_dmg'):
                for elem, val in old_elem.items():
                    player.element_dmg[elem] = max(0, player.element_dmg.get(elem, 0) - val)
        # 移除旧装备词条属性
        old_affixes = old_item.get('affixes', [])
        for a in old_affixes:
            atype = a.get('type')
            stat = a.get('stat')
            val = a.get('value', 0)
            if atype == 'stat':
                if stat == 'max_hp':
                    player.max_hp -= val
                    player.hp = min(player.hp, player.max_hp)
                elif stat == 'max_mp':
                    player.max_mp -= val
                    player.mp = min(player.mp, player.max_mp)
                elif stat == 'hp_regen':
                    if hasattr(player, '_affix_hp_regen'):
                        player._affix_hp_regen = max(0, player._affix_hp_regen - val)
                elif hasattr(player, stat):
                    setattr(player, stat, max(1, getattr(player, stat) - val))
            elif atype == 'stat_pct':
                key = f'_affix_{stat}'
                if hasattr(player, key):
                    setattr(player, key, max(0, getattr(player, key) - val))
            elif atype == 'element':
                elem = a.get('element')
                if elem and hasattr(player, 'element_dmg'):
                    player.element_dmg[elem] = max(0, player.element_dmg.get(elem, 0) - val)
        if hasattr(player, 'inventory'):
            player.inventory.append(old_item)
        return True, f"装备了 {item_data['name']}，卸下了 {old_data['name']}"
    
    return True, f"装备了 {item_data['name']}"


def unequip_item(player, slot_name):
    """卸下装备"""
    if not hasattr(player, 'equipped_items'):
        return False, "没有装备"
    
    item = player.equipped_items.get(slot_name)
    if not item:
        return False, "该槽位没有装备"
    
    item_data = ITEMS.get(item['id'])
    if item_data:
        for stat_name, stat_value in item_data.get('stats', {}).items():
            if stat_name == 'max_hp':
                player.max_hp -= stat_value
                player.hp = min(player.hp, player.max_hp)
            elif stat_name == 'max_mp':
                player.max_mp -= stat_value
                player.mp = min(player.mp, player.max_mp)
            elif hasattr(player, stat_name):
                setattr(player, stat_name, max(1, getattr(player, stat_name) - stat_value))
        # 移除元素伤害
        elem_dmg = item_data.get('element_dmg', {})
        if elem_dmg and hasattr(player, 'element_dmg'):
            for elem, val in elem_dmg.items():
                player.element_dmg[elem] = max(0, player.element_dmg.get(elem, 0) - val)
    
    player.equipped_items[slot_name] = None
    
    if hasattr(player, 'inventory'):
        player.inventory.append(item)
    
    return True, f"卸下了 {item_data['name']}"

# ----------------- 自动生成物品逻辑 -----------------
# 按装备部位区分的形容词池：确保前缀与装备类型匹配
WEAPON_ADJECTIVES = {
    'sword': ['锋利的', '闪耀的', '古老的', '神圣的', '光辉的', '精致的', '陨星', '龙骨'],
    'dagger': ['锋利的', '暗影的', '精致的', '淬毒的', '灵巧的', '幽魂', '诅咒的', '隐密的'],
    'axe': ['沉重的', '粗犷的', '碎裂的', '强力的', '雷霆的', '裂地的', '野蛮的', '龙骨'],
    'hammer': ['沉重的', '坚固的', '雷霆的', '碎裂的', '神圣的', '碎骨的', '铁壁的', '龙骨'],
    'staff': ['神秘的', '附魔的', '古老的', '奥秘的', '符文的', '秘法的', '幽魂', '被遗忘的'],
    'bow': ['精致的', '灵巧的', '古老的', '闪耀的', '精灵的', '暗影的', '光辉的', '鹰眼的'],
    'default': ['古老的', '闪耀的', '被遗忘的', '神圣的', '邪恶的', '附魔的', '诅咒的', '史诗的'],
}
ARMOR_ADJECTIVES = ['坚固的', '厚重的', '精良的', '铁壁的', '古老的', '神圣的', '精致的', '附魔的']
ACCESSORY_ADJECTIVES = ['神秘的', '古老的', '闪耀的', '精致的', '附魔的', '神圣的', '幽魂', '符文的']
HELMET_ADJECTIVES = ['坚固的', '古老的', '神秘的', '精良的', '铁壁的', '神圣的', '附魔的', '精致的']
BOOTS_ADJECTIVES = ['灵巧的', '轻便的', '坚固的', '古老的', '精致的', '神秘的', '疾风的', '附魔的']

# 类别中文名映射
CATEGORY_NAMES = {
    'weapon': '武器',
    'armor': '护甲',
    'helmet': '头盔',
    'boots': '靴子',
    'ring': '戒指',
    'necklace': '项链',
    'potion': '药水',
    'food': '食物',
    'gold': '金币袋',
    'coins': '金币',
    'book': '书籍',
}

# 商店分类筛选组
SHOP_CATEGORY_GROUPS = {
    'all': {'label': '全部', 'categories': None},
    'weapon': {'label': '武器', 'categories': ['weapon']},
    'armor': {'label': '防具', 'categories': ['armor', 'helmet', 'boots']},
    'accessory': {'label': '饰品', 'categories': ['ring', 'necklace']},
    'consumable': {'label': '消耗品', 'categories': ['potion', 'food', 'book', 'gold', 'coins']},
}


def _get_adjective(slot, weapon_subtype=None):
    """根据装备部位选取与类型匹配的形容词。"""
    if slot == 'weapon':
        pool = WEAPON_ADJECTIVES.get(weapon_subtype, WEAPON_ADJECTIVES['default'])
    elif slot in ('armor', 'legs'):
        pool = ARMOR_ADJECTIVES
    elif slot in ('accessory', 'ring', 'necklace'):
        pool = ACCESSORY_ADJECTIVES
    elif slot == 'helmet':
        pool = HELMET_ADJECTIVES
    elif slot == 'boots':
        pool = BOOTS_ADJECTIVES
    else:
        pool = WEAPON_ADJECTIVES['default']
    return random.choice(pool)

WEAPON_SUBTYPE_INFO = {
    'sword': {
        'names': ['长剑', '宝剑', '利剑', '短剑', '巨剑', '弯刀'],
        'atk_mult': 1.0,
        'spd_mult': 0.1,
    },
    'dagger': {
        'names': ['匕首', '飞刀', '短刃', '刺剑', '影刃'],
        'atk_mult': 0.7,
        'spd_mult': 0.3,
    },
    'axe': {
        'names': ['战斧', '巨斧', '双刃斧', '裂地斧', '雷霆斧'],
        'atk_mult': 1.2,
        'spd_mult': -0.15,
    },
    'hammer': {
        'names': ['战锤', '巨锤', '雷霆锤', '碎骨锤', '圣光锤'],
        'atk_mult': 1.3,
        'spd_mult': -0.2,
    },
    'staff': {
        'names': ['法杖', '魔杖', '权杖', '灵杖', '秘法杖'],
        'atk_mult': 0.6,
        'mp_mult': 0.5,
        'spd_mult': 0.05,
    },
    'bow': {
        'names': ['长弓', '猎弓', '战弓', '精灵弓', '狙击弓'],
        'atk_mult': 0.9,
        'spd_mult': 0.15,
    },
    'mace': {
        'names': ['权杖', '节杖', '神杖', '审判杖'],
        'atk_mult': 0.9,
        'mp_mult': 0.3,
        'spd_mult': 0.0,
    },
}


# ============== 饰品子类型属性表 ==============
# slot 决定装备槽位：ring → ring 槽；necklace → necklace 槽
# stat_focus 表示该子类倾向主属性：attack/defense/max_hp/max_mp/speed
ACCESSORY_SUBTYPE_INFO = {
    'ring': {
        'names': ['戒指'],
        'slot': 'ring',
        'stat_focus': 'attack',
        'stat_mult': 1.0,
    },
    'necklace': {
        'names': ['项链'],
        'slot': 'necklace',
        'stat_focus': 'max_hp',
        'stat_mult': 1.2,
    },
}


# ============== 食物子类型属性表 ==============
# heal_mult: 生命恢复倍率；mp_mult: 额外魔力恢复倍率（基于稀有度基础值）
FOOD_SUBTYPE_INFO = {
    'meat': {
        'names': ['烤肉', '肉干', '熏肉', '腊肉', '兽肉', '烤腿肉'],
        'heal_mult': 1.2,
        'mp_mult': 0.0,
        'desc': '一块美味的肉，能恢复大量生命。',
    },
    'fish': {
        'names': ['烤鱼', '鱼干', '咸鱼', '鲜鱼', '腌鱼', '蒸鱼'],
        'heal_mult': 1.0,
        'mp_mult': 0.3,
        'desc': '一条新鲜的鱼，恢复少量生命和魔力。',
    },
    'bread': {
        'names': ['面包', '干粮', '面饼', '馒头', '麦饼', '饼干'],
        'heal_mult': 0.8,
        'mp_mult': 0.0,
        'desc': '一块干粮，能缓解饥饿。',
    },
    'fruit': {
        'names': ['苹果', '浆果', '蜜桃', '葡萄', '柑橘', '奇异果'],
        'heal_mult': 0.7,
        'mp_mult': 0.5,
        'desc': '一颗新鲜的水果，清甜可口。',
    },
    'mushroom': {
        'names': ['蘑菇', '菌菇', '灵芝', '魔菇', '灵菇', '仙菌'],
        'heal_mult': 0.5,
        'mp_mult': 1.0,
        'desc': '一朵神秘的蘑菇，蕴含魔力。',
    },
    'soup': {
        'names': ['热汤', '炖汤', '肉汤', '蘑菇汤', '鱼汤', '杂烩汤'],
        'heal_mult': 0.9,
        'mp_mult': 0.4,
        'desc': '一碗热腾腾的汤，温润滋补。',
    },
    'drink': {
        'names': ['美酒', '果汁', '蜜酒', '清茶', '甘露', '灵液'],
        'heal_mult': 0.6,
        'mp_mult': 0.8,
        'desc': '一杯饮品，清香怡人。',
    },
}


# 固定素材映射：特定装备类型使用固定图标文件，确保同类装备视觉一致
FIXED_EQUIPMENT_ICONS = {
    'weapon': {
        'sword': 'itembig_1000105003.png',
        'dagger': '兵器 (1).png',
        'staff': 'itembig_1000103003.png',
        'bow': 'WeaponBow05 (2).png',
        'axe': 'WeaponAxe06 (2).png',
        'dao': '11849-1.png',
    },
    'slot': {
        'helmet': 'itembig_1001501011.png',
        'boots': 'itembig_1001601001.png',
        'armor': 'itembig_280201.png',
        'legs': 'itembig_1001901013.png',
        'ring': 'itembig_1001305008.png',
        'necklace': 'itembig_1001101007.png',
    },
    'consumable': {
        'gold': 'itembig_1003000011.png',
        'coins': 'Money (2).png',
        'health_potion': 'itembig_1002300001.png',
        'mana_potion': 'itembig_1002300002.png',
        'other_potion': 'itembig_1003100001.png',
    },
}

# 元素戒指图标映射：戒指附带元素伤害时，根据元素类型替换图标
ELEMENT_RING_ICONS = {
    'fire': '火焰戒指.png',
    'ice': '寒冰戒指.png',
    'lightning': '雷霆戒指.png',
    'poison': '毒戒指.png',
}


# 每个武器图标对应的子类型
WEAPON_ICON_SUBTYPES = {v: k for k, v in FIXED_EQUIPMENT_ICONS['weapon'].items()}

# 非装备类物品蓝图：(item_id后缀, item_type, category, icon, subtype)
CONSUMABLE_BLUEPRINTS = [
    ('health_potion', 'consumable', 'potion', 'itembig_1002300001.png', 'health_potion'),
    ('mana_potion', 'consumable', 'potion', 'itembig_1002300002.png', 'mana_potion'),
    ('other_potion', 'consumable', 'potion', 'itembig_1003100001.png', 'other_potion'),
    ('gold', 'consumable', 'gold', 'itembig_1003000011.png', None),
    ('coins', 'consumable', 'coins', 'Money (2).png', None),
]

# 食物子类型名称池（用于随机选名）
_FOOD_NAMES = {
    'meat': ['烤肉', '肉干', '熏肉', '腊肉', '兽肉'],
    'bread': ['面包', '干粮', '面饼', '馒头', '麦饼'],
    'fruit': ['苹果', '浆果', '蜜桃', '葡萄', '柑橘'],
}


def _generate_equipment(item_id, slot, icon_name, subtype=None):
    """生成装备类物品。slot: weapon/armor/helmet/boots/ring/necklace。subtype: 武器或饰品子类型。"""
    rarity = roll_rarity()
    base_stat = {'common': 5, 'uncommon': 12, 'rare': 25, 'epic': 50, 'legendary': 100}[rarity]
    stat_multiplier = {'common': 0.8, 'uncommon': 0.9, 'rare': 1.0, 'epic': 1.1, 'legendary': 1.2}.get(rarity, 1.0)
    stats = {}

    if slot == 'weapon':
        weapon_info = WEAPON_SUBTYPE_INFO.get(subtype, {})
        adj = _get_adjective('weapon', subtype)
        weapon_names = weapon_info.get('names', ['武器'])
        name = f"{adj}{random.choice(weapon_names)}"
        base_atk = int((base_stat + random.randint(0, base_stat // 2)) * stat_multiplier)
        atk_mult = weapon_info.get('atk_mult', 1.0)
        stats['attack'] = max(1, int(base_atk * atk_mult))
        spd_mult = weapon_info.get('spd_mult', 0)
        if spd_mult != 0:
            spd_val = int(base_stat * 0.3 * spd_mult * stat_multiplier)
            if spd_val != 0:
                stats['speed'] = spd_val
        mp_mult = weapon_info.get('mp_mult', 0)
        if mp_mult > 0:
            stats['max_mp'] = int(base_stat * 3 * mp_mult * stat_multiplier)
        fixed_icon = FIXED_EQUIPMENT_ICONS['weapon'].get(subtype, icon_name)
        # 描述
        if subtype == 'staff':
            desc = f"一根{ITEM_RARITY[rarity]['name']}的法杖，蕴含着魔力。"
        elif subtype == 'bow':
            desc = f"一把{ITEM_RARITY[rarity]['name']}的长弓，弦如满月。"
        elif subtype == 'dagger':
            desc = f"一把{ITEM_RARITY[rarity]['name']}的匕首，轻巧锋利。"
        elif subtype in ('axe', 'hammer'):
            desc = f"一柄{ITEM_RARITY[rarity]['name']}的重武器，势大力沉。"
        else:
            desc = f"一把{ITEM_RARITY[rarity]['name']}的利刃，寒光凛凛。"
        display_icon = fixed_icon
        category = 'weapon'
        weapon_subtype_name = {'sword': '剑', 'dagger': '匕首', 'axe': '刀', 'hammer': '锤', 'bow': '弓', 'staff': '法杖'}.get(subtype, subtype)

    elif slot in ('armor', 'helmet', 'boots', 'legs'):
        actual_slot = subtype if subtype in ('armor', 'helmet', 'boots', 'legs') else slot
        slot = actual_slot
        adj = _get_adjective(slot)
        slot_nouns = {'armor': '护甲', 'helmet': '头盔', 'boots': '靴子', 'legs': '护腿'}
        noun = slot_nouns.get(slot, '装备')
        name = f"{adj}{noun}"
        stats['defense'] = int((base_stat + random.randint(0, base_stat // 2)) * stat_multiplier)
        if random.random() < 0.3:
            stats['max_hp'] = int(base_stat * 5 * stat_multiplier)
        fixed_icon = FIXED_EQUIPMENT_ICONS['slot'].get(slot, icon_name)
        display_icon = fixed_icon
        category = slot
        desc = f"一件{ITEM_RARITY[rarity]['name']}的{noun}，做工精良。"

    elif slot in ('accessory', 'ring', 'necklace'):
        acc_info = ACCESSORY_SUBTYPE_INFO.get(subtype, {})
        actual_slot = acc_info.get('slot', slot)
        slot = actual_slot
        adj = _get_adjective(slot)
        acc_names = acc_info.get('names', ['饰品'])
        name = f"{adj}{random.choice(acc_names)}"
        stat_focus = acc_info.get('stat_focus', 'attack')
        stat_mult = acc_info.get('stat_mult', 1.0)
        base_val = int(base_stat * stat_mult * stat_multiplier)
        if stat_focus == 'max_hp':
            stats['max_hp'] = max(1, int(base_val * 4))
        elif stat_focus == 'max_mp':
            stats['max_mp'] = max(1, int(base_val * 3))
        else:
            stats[stat_focus] = max(1, base_val)
        if random.random() < 0.3:
            secondary_pool = [s for s in ['attack', 'defense', 'speed', 'max_hp', 'max_mp'] if s != stat_focus]
            sec = random.choice(secondary_pool)
            if sec in ['max_hp', 'max_mp']:
                stats[sec] = int(base_val * 2 * 0.5)
            else:
                stats[sec] = max(1, int(base_val * 0.5))
        fixed_icon = FIXED_EQUIPMENT_ICONS['slot'].get(slot, icon_name)
        display_icon = fixed_icon
        category = slot
        subtype_name = acc_names[0] if acc_names else '饰品'
        desc_map = {'ring': '雕工精致', 'necklace': '熠熠生辉'}
        desc = f"一枚{ITEM_RARITY[rarity]['name']}的{subtype_name}，{desc_map.get(subtype, '做工精良')}。"
    else:
        adj = _get_adjective(slot)
        name = f"{adj}神秘装备"
        stats['defense'] = int(base_stat * stat_multiplier)
        display_icon = icon_name
        category = slot
        desc = f"一件神秘的装备。"

    buy_price = int(base_stat * 10 * stat_multiplier)
    result = {
        'id': item_id, 'name': name, 'type': 'equipment', 'category': category,
        'rarity': rarity, 'slot': slot, 'description': desc, 'stats': stats,
        'icon': display_icon, 'icon_type': 'image',
        'buy_price': max(1, buy_price), 'sell_price': max(1, buy_price // 2),
    }
    # 武器和饰品有概率附带元素伤害
    rarity_elem_chance = {'common': 0.15, 'uncommon': 0.25, 'rare': 0.40, 'epic': 0.60, 'legendary': 0.85}
    if slot in ('weapon', 'ring', 'necklace') and random.random() < rarity_elem_chance.get(rarity, 0.15):
        elem_types = ['fire', 'ice', 'lightning', 'poison']
        elem_count = 1 if rarity in ('common', 'uncommon') else (2 if rarity == 'rare' else random.randint(2, 3))
        chosen = random.sample(elem_types, min(elem_count, len(elem_types)))
        elem_dmg = {}
        elem_names = {'fire': '火焰', 'ice': '冰霜', 'lightning': '雷电', 'poison': '剧毒'}
        elem_desc_parts = []
        for et in chosen:
            val = max(1, int(base_stat * stat_multiplier * random.uniform(0.3, 0.6)))
            elem_dmg[et] = val
            elem_desc_parts.append(f"{elem_names[et]}+{val}")
        result['element_dmg'] = elem_dmg
        result['element_desc'] = "、".join(elem_desc_parts)
        desc += f" 附带{'、'.join(elem_desc_parts)}伤害。"
        result['description'] = desc
        buy_price = int(buy_price * 1.3)
        result['buy_price'] = max(1, buy_price)
        result['sell_price'] = max(1, buy_price // 2)
        # 根据元素类型替换戒指图标
        if slot == 'ring' and elem_dmg:
            primary_elem = chosen[0]
            if primary_elem in ELEMENT_RING_ICONS:
                result['icon'] = ELEMENT_RING_ICONS[primary_elem]
    if slot == 'weapon' and subtype:
        result['weapon_subtype'] = subtype
        result['weapon_subtype_name'] = weapon_subtype_name
    elif slot in ('ring', 'necklace') and subtype:
        result['accessory_subtype'] = subtype
        result['accessory_subtype_name'] = subtype
    return result


def _generate_consumable(item_id, category, icon_name, subtype=None):
    """生成消耗品。category: potion/gold/food/book。"""
    rarity = roll_rarity()
    rarity_mult = {'common': 1, 'uncommon': 2, 'rare': 5, 'epic': 10, 'legendary': 20}[rarity]
    effect = {}

    if category == 'gold':
        name = "金币袋"
        effect['gold'] = (100 * rarity_mult // 5, 500 * rarity_mult // 5)
        desc = "打开可以获得一些金币。"
        display_icon = FIXED_EQUIPMENT_ICONS['consumable'].get('gold', icon_name)
    elif category == 'coins':
        name = "金币"
        effect['gold'] = (50 * rarity_mult // 5, 200 * rarity_mult // 5)
        desc = "一些闪闪发光的金币。"
        display_icon = FIXED_EQUIPMENT_ICONS['consumable'].get('coins', icon_name)
    elif category == 'potion':
        if subtype == 'health_potion':
            name = random.choice(["优质治疗药水", "强效治疗药水", "治疗药水", "特效治疗药水"])
            effect['heal'] = int(20 * rarity_mult)
            desc = f"使用后恢复 {effect['heal']} 点生命值。"
            display_icon = FIXED_EQUIPMENT_ICONS['consumable'].get('health_potion', icon_name)
        elif subtype == 'mana_potion':
            name = random.choice(["优质魔力药水", "强效魔力药水", "魔力药水", "特效魔力药水"])
            effect['restore_mp'] = int(15 * rarity_mult)
            desc = f"使用后恢复 {effect['restore_mp']} 点魔法值。"
            display_icon = FIXED_EQUIPMENT_ICONS['consumable'].get('mana_potion', icon_name)
        else:
            name = random.choice(["神秘药水", "奇异药剂", "未知药水"])
            effect['heal'] = int(15 * rarity_mult)
            desc = f"使用后恢复 {effect['heal']} 点生命值。"
            display_icon = FIXED_EQUIPMENT_ICONS['consumable'].get('other_potion', icon_name)
    elif category == 'food':
        food_sub = subtype or random.choice(list(_FOOD_NAMES.keys()))
        names = _FOOD_NAMES.get(food_sub, ['食物'])
        prefix = random.choice(["新鲜的", "优质的", "美味的", "热气腾腾的"])
        name = f"{prefix}{random.choice(names)}"
        effect['heal'] = int(10 * rarity_mult)
        desc = f"食用后恢复 {effect['heal']} 点生命值。"
        display_icon = icon_name
    elif category == 'book':
        name = random.choice(["技能书", "古卷", "魔法书", "秘典"])
        effect['exp'] = int(50 * rarity_mult)
        desc = f"研读后获得 {effect['exp']} 点经验值。"
        display_icon = icon_name
    else:
        name = "未知物品"
        display_icon = icon_name
        desc = "效果未知。"

    base_price = 50
    return {
        'id': item_id, 'name': name, 'type': 'consumable', 'category': category,
        'rarity': rarity, 'description': desc, 'effect': effect,
        'icon': display_icon, 'icon_type': 'image',
        'buy_price': base_price, 'sell_price': base_price // 2,
    }


def discover_items():
    """扫描图标目录，根据固定映射表自动生成所有物品。"""
    from settings import PATHS
    import os
    items_dir = PATHS['ITEMS']
    if not os.path.exists(items_dir):
        return

    new_count = 0

    # 1. 装备：遍历固定素材映射，为每个武器子类型生成变体
    # 武器：每个子类型对应一个固定图标
    for subtype, icon_file in FIXED_EQUIPMENT_ICONS['weapon'].items():
        if os.path.exists(os.path.join(items_dir, icon_file)):
            item_id = f"weapon_{subtype}"
            if item_id not in ITEMS:
                ITEMS[item_id] = _generate_equipment(item_id, 'weapon', icon_file, subtype=subtype)
                new_count += 1

    # 防具槽位：每个槽位对应一个固定图标，生成多个变体
    armor_variants = {
        'armor': ['armor'],
        'helmet': ['helmet'],
        'boots': ['boots'],
        'legs': ['legs'],
    }
    for slot, icon_file in FIXED_EQUIPMENT_ICONS['slot'].items():
        if slot in ('ring', 'necklace'):
            continue  # 饰品单独处理
        if os.path.exists(os.path.join(items_dir, icon_file)):
            for v in range(3):  # 每个防具槽位生成3个变体
                item_id = f"{slot}_{v}"
                if item_id not in ITEMS:
                    ITEMS[item_id] = _generate_equipment(item_id, slot, icon_file)
                    new_count += 1

    # 饰品：每个子类型一个变体
    for acc_subtype, acc_info in ACCESSORY_SUBTYPE_INFO.items():
        actual_slot = acc_info.get('slot', 'ring')
        icon_file = FIXED_EQUIPMENT_ICONS['slot'].get(actual_slot, '')
        if icon_file and os.path.exists(os.path.join(items_dir, icon_file)):
            item_id = f"acc_{acc_subtype}"
            if item_id not in ITEMS:
                ITEMS[item_id] = _generate_equipment(item_id, 'accessory', icon_file, subtype=acc_subtype)
                new_count += 1

    # 2. 消耗品：根据蓝图生成
    for bp in CONSUMABLE_BLUEPRINTS:
        suffix, item_type, category, icon_file, subtype = bp
        if os.path.exists(os.path.join(items_dir, icon_file)):
            for v in range(3):  # 每种消耗品生成3个变体
                item_id = f"{suffix}_{v}"
                if item_id not in ITEMS:
                    ITEMS[item_id] = _generate_consumable(item_id, category, icon_file, subtype=subtype)
                    new_count += 1

    if new_count > 0:
        print(f"[物品系统] 自动发现 {new_count} 个物品")

# 启动时执行自动生成
discover_items()
