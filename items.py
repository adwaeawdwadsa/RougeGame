import random
import os
import copy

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
    'tome': '法典',
    'legendary_tome': '传说法典',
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

def create_item_instance(item_id, quantity=1, preferred_element=None):
    """创建物品实例

    对模板做深拷贝，实例的 stats/element_dmg/affixes 等嵌套结构与全局
    ITEMS 模板完全隔离，词条Roll、商店附魔、锻造强化等实例级修改不会
    污染模板（旧版浅拷贝曾导致同名装备越掉越强、属性双算）。
    preferred_element: 职业偏好元素(如死灵法师 'shadow'), 提高对应元素词条权重。
    """
    item_data = ITEMS.get(item_id)
    if not item_data:
        return None
    inst = copy.deepcopy(item_data)
    inst['quantity'] = quantity
    # 装备附带词条
    if inst.get('type') == 'equipment' and not inst.get('affixes'):
        try:
            from affixes import apply_affixes_to_item
            apply_affixes_to_item(inst, preferred_element=preferred_element)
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

def instantiate_item_dict(item_dict, preferred_element=None):
    """把动态生成的完整物品字典转为独立实例(不注册进全局 ITEMS)。

    动态物品(BOSS装备/法典/合成品)此前会注册进全局 ITEMS,导致:
    全局表只增不减、4位随机ID可能覆盖碰撞、BOSS物品泄漏进普通掉落池。
    现统一返回深拷贝实例,ITEMS 始终只含静态模板。
    preferred_element: 职业偏好元素(如死灵法师 'shadow'), 提高对应元素词条权重。
    """
    inst = copy.deepcopy(item_dict)
    inst.setdefault('quantity', 1)
    if inst.get('type') == 'equipment' and not inst.get('affixes'):
        try:
            from affixes import apply_affixes_to_item
            apply_affixes_to_item(inst, preferred_element=preferred_element)
        except Exception:
            pass
    if inst.get('type') == 'equipment' and not inst.get('set_id'):
        try:
            from set_effects import assign_set_to_item
            assign_set_to_item(inst)
        except Exception:
            pass
    return inst

def item_text_label(item, fallback='物品'):
    """文本场景(日志/提示)下的物品标签。

    图片图标物品(装备等)只返回名称, 避免把图片文件名当文字显示;
    文字图标物品(合成品等)返回 "图标 名称"。
    """
    if not item:
        return fallback
    name = item.get('name', fallback)
    if item.get('icon_type') == 'image':
        return name
    icon = item.get('icon') or ''
    if icon and icon != '◆':
        return f"{icon} {name}"
    return name


def roll_rarity():
    """根据掉落率随机选择稀有度"""
    roll = random.random()
    cumulative = 0
    for rarity, data in ITEM_RARITY.items():
        cumulative += data['drop_rate']
        if roll < cumulative:
            return rarity
    return 'common'

def get_random_item_by_rarity(rarity, player_class=None, class_bias=0.0):
    """根据稀有度获取随机物品。

    传入 player_class 时严格过滤当前职业无法穿戴的装备(其他职业武器、
    非法师职业的法典等), 并提高当前职业可用武器/装备的权重;
    若该稀有度没有可用装备则回退到当前职业可用装备池(可放宽稀有度),
    避免怪物/房间掉落无法使用的装备。
    """
    items_by_rarity = [item_id for item_id, item_data in ITEMS.items() if item_data['rarity'] == rarity]
    if not items_by_rarity:
        # 静态物品池缺少该稀有度(如传说装备)时, 按职业回退到可用装备池而不是直接空掉落
        if player_class:
            return _get_class_usable_equipment_id(rarity, player_class)
        return None
    if not player_class:
        return random.choice(items_by_rarity)
    effective_bias = class_bias if class_bias > 0 else 2.0
    candidates = []
    weights = []
    for item_id in items_by_rarity:
        data = ITEMS[item_id]
        if data.get('type') == 'equipment':
            if not is_weapon_usable_by_class(data, player_class):
                continue
            weight = 1.5 + effective_bias
            if data.get('category') == 'weapon' or data.get('slot') == 'weapon':
                weight += 1.5
            candidates.append(item_id)
            weights.append(weight)
        else:
            candidates.append(item_id)
            weights.append(0.4)
    if not candidates:
        return _get_class_usable_equipment_id(rarity, player_class)
    return random.choices(candidates, weights=weights, k=1)[0]

def get_random_item_id(item_type=None, categories=None, rarities=None, player_class=None):
    candidates = []
    for item_id, item_data in ITEMS.items():
        if item_type and item_data.get('type') != item_type:
            continue
        if categories and item_data.get('category') not in categories:
            continue
        if rarities and item_data.get('rarity') not in rarities:
            continue
        if (player_class and item_data.get('type') == 'equipment'
                and not is_weapon_usable_by_class(item_data, player_class)):
            continue
        candidates.append(item_id)
    if not candidates:
        return None
    return random.choice(candidates)

def ensure_shop_set(item, floor):
    """商店装备按概率附带套装(层数越高几率越大,50%~90%)。

    先按物品属性自动匹配,匹配失败时从该装备槽可归属的套装中随机指定。
    """
    if item.get('type') != 'equipment':
        return
    if item.get('set_id'):
        return  # 已有套装
    set_chance = 0.5 + min(0.4, floor * 0.05)
    if random.random() >= set_chance:
        return
    from set_effects import assign_set_to_item, sets_for_slot
    # 强制分配套装：先尝试自动匹配，若失败则随机分配
    assign_set_to_item(item)
    if not item.get('set_id'):
        # 自动匹配失败，从"该装备槽确实可归属"的套装里随机
        # (必须经 EQUIP_SLOT_MAP 映射, accessory/tome 等原始槽才能匹配)
        possible_sets = sets_for_slot(item.get('slot', ''))
        if possible_sets:
            assign_set_to_item(item, set_id=random.choice(possible_sets))


def generate_shop_inventory(floor=1, count=24, category_filter='all', player_class=None):
    """生成商店库存，支持按分类筛选。

    Args:
        floor: 当前层数，影响稀有度和价格
        count: 商品数量
        category_filter: 筛选类别，对应 SHOP_CATEGORY_GROUPS 的键
        player_class: 玩家职业 key，传入时按职业上架 1 件专属装备
    """
    shop_items = []
    group = SHOP_CATEGORY_GROUPS.get(category_filter, SHOP_CATEGORY_GROUPS['all'])
    filter_cats = group.get('categories')  # None 表示不筛选

    # 提高高品质刷新率：层数越高，高品质概率越大
    # 商店专用稀有度权重（比普通掉落更慷慨）
    def _roll_shop_rarity(floor):
        roll = random.random()
        # 基础概率 + 层数加成（层数越高，高品质概率越大；史诗阈值随层数下调，
        # 确保传说概率窗口始终存在且随层数扩大：1层约7%，10层以上约10%）
        floor_bonus = min(0.15, floor * 0.015)
        if roll < 0.35 - floor_bonus * 0.5:       # common: 35% → 27.5%
            return 'common'
        elif roll < 0.60 - floor_bonus * 0.3:      # uncommon: 25% → 28%
            return 'uncommon'
        elif roll < 0.80:                          # rare: 20% → 24.5%
            return 'rare'
        elif roll < 0.93 - floor_bonus * 0.2:      # epic: 13% → 10%（阈值封顶0.93，永不超1.0）
            return 'epic'
        else:                                       # legendary: 7% → 10%
            return 'legendary'

    # 商店专用：过滤金币/金币袋（降低出现几率）
    def _get_shop_consumable_categories():
        """获取商店消耗品分类（排除金币和金币袋）"""
        # 只有极低概率出现金币/金币袋
        if random.random() < 0.08:  # 8% 概率出现金币
            return ['gold', 'coins']
        return ['potion', 'food', 'book', 'crystal', 'chest']

    # 根据筛选类别决定商品比例
    if filter_cats:
        # 有筛选：全部商品来自该类别
        for _ in range(count):
            item_id = None
            actual_cats = [c for c in filter_cats if c not in ('gold', 'coins')]
            if not actual_cats:
                actual_cats = filter_cats
            # 法典需要专门生成; 非法师系职业不上架无法装备的法典
            if actual_cats == ['tome'] or (len(actual_cats) == 1 and actual_cats[0] == 'tome'):
                if player_class and player_class not in TOME_ALLOWED_CLASSES:
                    continue
                rarity = _roll_shop_rarity(floor)
                tome_item = generate_tome_item(floor, rarity=rarity)
                if tome_item:
                    ensure_shop_set(tome_item, floor)
                    price_scale = get_shop_price_scale(floor)
                    tome_item['buy_price'] = max(1, int(tome_item.get('buy_price', 10) * price_scale))
                    shop_items.append(tome_item)
                continue
            # 尝试多次获取符合类别的物品
            for _attempt in range(5):
                rarity = _roll_shop_rarity(floor)
                item_id = get_random_item_id(categories=actual_cats, rarities=[rarity], player_class=player_class)
                if item_id:
                    break
            # 如果还是找不到，放宽稀有度限制
            if not item_id:
                item_id = get_random_item_id(categories=actual_cats, player_class=player_class)
            # 最后兜底：如果真找不到就跳过（不允许跨类别回退）
            if not item_id:
                continue
            item = create_item_instance(item_id, preferred_element=CLASS_ELEMENT_PREFERENCE.get(player_class)) if item_id else None
            if item:
                _ensure_shop_element(item, floor, player_class)
                ensure_shop_set(item, floor)
                price_scale = get_shop_price_scale(floor)
                item['buy_price'] = max(1, int(item.get('buy_price', 10) * price_scale))
                shop_items.append(item)
    else:
        # 无筛选：按类别均衡分配
        # 武器 26%, 防具 30%, 饰品 18%, 法典 8%, 消耗品 18%
        category_slots = [
            (['weapon'], 0.26),
            (['armor', 'helmet', 'boots', 'legs'], 0.30),
            (['ring', 'necklace'], 0.18),
            (['tome'], 0.08),
            (_get_shop_consumable_categories(), 0.18),
        ]
        for cats, ratio in category_slots:
            slot_count = max(1, int(count * ratio))
            for _ in range(slot_count):
                if cats == ['tome']:
                    if player_class and player_class not in TOME_ALLOWED_CLASSES:
                        continue
                    rarity = _roll_shop_rarity(floor)
                    tome_item = generate_tome_item(floor, rarity=rarity)
                    if tome_item:
                        ensure_shop_set(tome_item, floor)
                        price_scale = get_shop_price_scale(floor)
                        tome_item['buy_price'] = max(1, int(tome_item.get('buy_price', 10) * price_scale))
                        shop_items.append(tome_item)
                    continue
                rarity = _roll_shop_rarity(floor)
                item_id = get_random_item_id(categories=cats, rarities=[rarity], player_class=player_class)
                if not item_id:
                    # 稀有度无对应商品时先放宽稀有度, 但仍限定在目标分类内
                    item_id = get_random_item_id(categories=cats, player_class=player_class)
                item = create_item_instance(item_id, preferred_element=CLASS_ELEMENT_PREFERENCE.get(player_class)) if item_id else None
                if item:
                    _ensure_shop_element(item, floor, player_class)
                    ensure_shop_set(item, floor)
                    price_scale = 1.0 + max(0, floor - 1) * 0.08
                    item['buy_price'] = max(1, int(item.get('buy_price', 10) * price_scale))
                    shop_items.append(item)
        # 补齐到 count
        while len(shop_items) < count:
            rarity = _roll_shop_rarity(floor)
            item_id = get_random_item_by_rarity(rarity, player_class=player_class, class_bias=2.0)
            item = create_item_instance(item_id, preferred_element=CLASS_ELEMENT_PREFERENCE.get(player_class)) if item_id else None
            if item:
                _ensure_shop_element(item, floor, player_class)
                ensure_shop_set(item, floor)
                price_scale = get_shop_price_scale(floor)
                item['buy_price'] = max(1, int(item.get('buy_price', 10) * price_scale))
                shop_items.append(item)

    # 职业专属装备：传入玩家职业时固定上架 1 件本职业专属装备(按筛选分类匹配槽位)
    if player_class:
        filter_key = category_filter if category_filter in SHOP_CATEGORY_GROUPS else 'all'
        if filter_key in ('all', 'weapon', 'armor'):
            class_slot = filter_key if filter_key in ('weapon', 'armor') else random.choice(['weapon', 'armor'])
            class_item = generate_class_equipment(player_class, floor, rarity=_roll_class_rarity(floor), slot=class_slot)
            if class_item:
                price_scale = get_shop_price_scale(floor)
                class_item['buy_price'] = max(1, int(class_item.get('buy_price', 10) * price_scale))
                class_item['sell_price'] = max(1, class_item['buy_price'] // 2)
                insert_at = random.randrange(len(shop_items) + 1) if shop_items else 0
                shop_items.insert(insert_at, class_item)

    shop_items = shop_items[:count]

    return shop_items


def _ensure_shop_element(item, floor, player_class=None):
    """确保商店武器/饰品附带元素加成（若尚未有）；死灵法师偏向暗影元素"""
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
        elem_types = list(_ELEMENT_NAMES_MAP.keys())
        elem_count = random.randint(1, 2)
        chosen = random.sample(elem_types, min(elem_count, len(elem_types)))
        preferred = CLASS_ELEMENT_PREFERENCE.get(player_class)
        if preferred and preferred not in chosen and random.random() < 0.6:
            chosen[0] = preferred
        elem_dmg = {}
        elem_names = _ELEMENT_NAMES_MAP
        elem_desc_parts = []
        stats_now = item.get('stats', {})
        # 项链主属性为 max_hp 时用 max_hp/4 折算基数, 避免元素附魔数值过低
        base_val = max(2, stats_now.get('attack', 0), stats_now.get('defense', 0),
                       int(stats_now.get('max_hp', 0) / 4))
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

def generate_tome_item(floor=1, rarity=None):
    """生成法典装备（小怪或BOSS掉落均可调用）"""
    if rarity is None:
        roll = random.random()
        floor_bonus = min(0.15, floor * 0.01)
        if roll < 0.40 - floor_bonus * 0.5:
            rarity = 'common'
        elif roll < 0.70 - floor_bonus * 0.3:
            rarity = 'uncommon'
        elif roll < 0.90 + floor_bonus:
            rarity = 'rare'
        elif roll < 0.98:
            rarity = 'epic'
        else:
            rarity = 'legendary'

    tome_name = random.choice(BOSS_TOME_NAMES)
    config = _EQUIP_TYPE_CONFIG['tome']
    slot = config['slot']
    stats = {
        'attack': int((12 if rarity in ('common', 'uncommon') else 18) + floor * 3 * random.uniform(0.8, 1.2)),
        'max_mp': int((20 if rarity in ('common', 'uncommon') else 30) + floor * 3.5),
        'max_hp': int((15 if rarity in ('common', 'uncommon') else 20) + floor * 2),
        'defense': int((4 if rarity in ('common', 'uncommon') else 6) + floor * 0.8),
    }

    chosen_elem = list(_ELEMENT_NAMES_MAP.keys())
    elem_dmg = {}
    elem_desc_parts = []
    base_val = stats.get('attack', 10)
    for et in chosen_elem:
        val = max(3, int(base_val * random.uniform(0.5, 0.8)))
        elem_dmg[et] = val
        elem_desc_parts.append(f"{_ELEMENT_NAMES_MAP[et]}+{val}")

    item_id = f"tome_drop_{floor}_{rarity}_{random.randint(1000, 9999)}"
    icon, icon_type = _get_equip_icon(slot, category='tome')
    tome_base = 40 + floor * 18
    buy_price = int(tome_base * EQUIP_RARITY_PRICE_MULT.get(rarity, 1.0))

    item = {
        'id': item_id, 'name': tome_name, 'type': 'equipment', 'category': 'tome',
        'rarity': rarity, 'slot': slot,
        'description': f"法典装备。附带{'、'.join(elem_desc_parts)}元素伤害。",
        'stats': stats, 'element_dmg': elem_dmg, 'element_desc': "、".join(elem_desc_parts),
        'icon': icon, 'icon_type': icon_type,
    }
    _apply_buy_sell_price(item, buy_price)
    item['is_tome'] = True

    return instantiate_item_dict(item)


def _get_class_usable_equipment_id(rarity, player_class):
    """从指定稀有度中挑选当前职业可穿戴的装备模板 id(优先本职业武器)。"""
    candidates = []
    for item_id, item_data in ITEMS.items():
        if item_data.get('type') != 'equipment' or item_data.get('rarity') != rarity:
            continue
        if is_weapon_usable_by_class(item_data, player_class):
            candidates.append(item_id)
    if not candidates:
        # 该稀有度没有可用装备时放宽稀有度, 仍限定为当前职业可用装备
        for item_id, item_data in ITEMS.items():
            if item_data.get('type') == 'equipment' and is_weapon_usable_by_class(item_data, player_class):
                candidates.append(item_id)
    if not candidates:
        return None
    weights = []
    for item_id in candidates:
        data = ITEMS[item_id]
        weights.append(2.5 if data.get('category') == 'weapon' else 1.0)
    return random.choices(candidates, weights=weights, k=1)[0]


def drop_random_item(floor=1, player_class=None, is_elite=False):
    """战斗后随机掉落物品（小怪/精英掉落）

    player_class 传入时:
    - 更高概率掉落该职业专属装备;
    - 普通掉落优先偏向当前职业可穿戴的装备(护甲/饰品通用, 武器限本职业);
    - 非法师系职业不再掉落无法使用的法典;
    - 最终结果保证为当前职业可用物品(兜底替换不可用装备)。

    is_elite=True 时(精英怪掉落): 提高掉率与职业专属装备概率。
    """
    # 放缓掉率成长：延长资源紧张期，避免中期掉落饱和
    drop_chance = 0.25 + floor * 0.03
    if is_elite:
        drop_chance += 0.35
        drop_chance = min(1.0, drop_chance)
    else:
        drop_chance = min(0.7, drop_chance)
    
    if random.random() > drop_chance:
        return None

    # 职业专属装备掉落(随层数小幅提升, 普通上限 32%; 精英额外 +12%, 上限 45%)
    if player_class:
        class_chance = min(0.32, 0.12 + floor * 0.008)
        if is_elite:
            class_chance = min(0.45, class_chance + 0.12)
        if random.random() < class_chance:
            class_item = generate_class_equipment(player_class, floor)
            if class_item:
                return class_item

    # 法典仅施法职业掉落, 避免战士/弓箭手/刺客等拿到无法装备的法典
    if not player_class or player_class in TOME_ALLOWED_CLASSES:
        tome_chance = min(0.16, 0.06 + floor * 0.01)
        if random.random() < tome_chance:
            tome_item = generate_tome_item(floor)
            if tome_item:
                return tome_item
    
    rarity = roll_rarity()
    item_id = None
    if player_class:
        # 约 75% 概率直接从本职业可用装备池中抽取(精英 85%), 更容易出当前职业装备
        direct_chance = 0.85 if is_elite else 0.75
        if random.random() < direct_chance:
            item_id = _get_class_usable_equipment_id(rarity, player_class)
    if not item_id:
        item_id = get_random_item_by_rarity(
            rarity, player_class=player_class,
            class_bias=3.0 if player_class else 0.0,
        )
    
    if not item_id:
        return None
    
    preferred = CLASS_ELEMENT_PREFERENCE.get(player_class)
    item = create_item_instance(item_id, preferred_element=preferred)
    # 最终保险: 若仍生成了当前职业不可穿戴的装备, 替换为本职业可用装备
    if item and player_class and not is_item_usable_by_class(item, player_class):
        fallback_id = _get_class_usable_equipment_id(rarity, player_class)
        item = create_item_instance(fallback_id, preferred_element=preferred) if fallback_id else None
    return item


# ===== BOSS专属掉落物 =====

# BOSS掉落武器子类型池
BOSS_WEAPON_NAMES = {
    'sword': ['屠龙者', '灭世之刃', '深渊裁决', '永恒之剑', '帝王之怒', '星辰之剑', '圣光裁决'],
    'dao': ['裂天战刀', '灭世魔刀', '血饮狂刀', '泰坦战刃'],
    'staff': ['虚空权杖', '天启法杖', '灾厄之杖', '秘法根源', '元素法杖'],
    'bow': ['弑神之弓', '风暴使者', '幽冥猎弓', '星辰之矢'],
    'dagger': ['末日匕锋', '碎星短刃', '雷霆匕刃', '影袭匕首'],
}

# BOSS武器按职业可用的子类型/名称池(None 表示该子类型全部名称)。
# 名称池已排除会变成其他职业专属特殊武器(星辰之剑/圣光裁决/元素法杖)的名称。
BOSS_CLASS_WEAPON_CHOICES = {
    'warrior': {
        'sword': ['屠龙者', '灭世之刃', '深渊裁决', '永恒之剑', '帝王之怒', '星辰之剑'],
        'dao': None,
    },
    'mage': {'staff': None},
    'archer': {'bow': None},
    'priest': {
        'staff': ['虚空权杖', '天启法杖', '灾厄之杖', '秘法根源'],
        'sword': ['圣光裁决'],
    },
    'necromancer': {
        'dagger': None,
        'staff': ['虚空权杖', '天启法杖', '灾厄之杖', '秘法根源'],
    },
    'assassin': {
        'dagger': None,
        'sword': ['屠龙者', '灭世之刃', '深渊裁决', '永恒之剑', '帝王之怒'],
    },
}


def _pick_boss_weapon_for_class(player_class):
    """为指定职业挑选可用的BOSS武器, 返回 (子类型, 名称)。"""
    options = BOSS_CLASS_WEAPON_CHOICES.get(player_class)
    if not options:
        subtype = random.choice(list(BOSS_WEAPON_NAMES.keys()))
        return subtype, random.choice(BOSS_WEAPON_NAMES[subtype])
    subtype, names = random.choice(list(options.items()))
    pool = names if names else BOSS_WEAPON_NAMES.get(subtype, [])
    if not pool:
        subtype, pool = 'sword', BOSS_WEAPON_NAMES['sword']
    return subtype, random.choice(pool)


def _pick_boss_equip_type(player_class=None, prefer_weapon=False):
    """挑选BOSS掉落装备类型; 传入职业时偏向该职业可用装备, 非法师系排除法典。"""
    if not player_class:
        return random.choice(list(_EQUIP_TYPE_CONFIG.keys()))
    if prefer_weapon:
        return 'weapon'
    equip_types = []
    weights = []
    for et in _EQUIP_TYPE_CONFIG.keys():
        if et == 'weapon':
            w = 0.38
        elif et == 'armor':
            w = 0.22
        elif et in ('helmet', 'boots'):
            w = 0.15
        elif et == 'accessory':
            w = 0.16
        elif et == 'tome':
            w = 0.14 if player_class in TOME_ALLOWED_CLASSES else 0.0
        else:
            w = 0.1
        if w <= 0:
            continue
        equip_types.append(et)
        weights.append(w)
    return random.choices(equip_types, weights=weights, k=1)[0]

BOSS_ARMOR_NAMES = ['龙鳞战甲', '深渊护甲', '永恒之盾', '泰坦壁垒', '神盾艾吉斯']
BOSS_HELMET_NAMES = ['龙皇冠', '深渊之盔', '智慧之冠', '战神头盔']
BOSS_BOOTS_NAMES = ['风神之靴', '虚空行者', '疾风战靴', '深渊踏靴']
BOSS_ACCESSORY_NAMES = ['龙之指环', '深渊之心', '永恒吊坠', '命运之链', '虚空圣符', '星辰项链', '圣光项链', '深渊项链']
BOSS_TOME_NAMES = ['元素法典', '深渊法典', '永恒法典', '星空法典', '圣光法典']
BOSS_LEGENDARY_TOME_NAMES = ['白骑士法典', '创世之书', '虚空圣经', '星海圣典', '诸神遗产']

LEGENDARY_TOME_PREFIXES = ['白骑士', '远古', '不灭', '虚空', '星辰', '圣光', '深渊', '永恒', '创世', '诸神', '鸿蒙', '混沌', '太古']
LEGENDARY_TOME_BASE = ['法典', '圣书', '宝典', '秘典', '圣经', '典籍', '经卷']
LEGENDARY_TOME_SUFFIXES = ['之章', '之遗', '之源', '之心', '之翼', '之钥', '之光', '之魂']

def _generate_legendary_tome_name():
    """从词缀池生成传说法典的唯一名称"""
    pattern = random.random()
    prefix = random.choice(LEGENDARY_TOME_PREFIXES)
    base = random.choice(LEGENDARY_TOME_BASE)
    suffix = random.choice(LEGENDARY_TOME_SUFFIXES)
    if pattern < 0.5:
        return f"{prefix}{base}"
    elif pattern < 0.8:
        return f"{prefix}{base}{suffix}"
    else:
        return f"{base}{suffix}"

BOSS_ACCESSORY_SLOT_MAP = {
    '龙之指环': 'ring',
    '深渊之心': 'ring',
    '永恒吊坠': 'necklace',
    '命运之链': 'necklace',
    '虚空圣符': 'necklace',
    '星辰项链': 'necklace',
    '圣光项链': 'necklace',
    '深渊项链': 'necklace',
}

BOSS_ACCESSORY_SPECIAL_MAP = {
    '星辰项链': 'stellar_necklace',
    '圣光项链': 'holy_necklace',
    '深渊项链': 'abyss_necklace',
}

_ELEMENT_CN_NAMES = {'fire': '火属性', 'ice': '冰属性', 'lightning': '雷属性', 'poison': '毒属性', 'shadow': '暗影属性'}

ELEMENT_ACCESSORY_ICONS = {
    'ring': {
        'fire': '火焰戒指.png',
        'ice': '寒冰戒指.png',
        'lightning': '雷霆戒指.png',
        'poison': '毒戒指.png',
        'shadow': 'itembig_1010300003.png',
    },
    'necklace': {
        'fire': 'itembig_1010300002.png',
        'ice': '冰属性项链.png',
        'lightning': '雷属性项链.png',
        'poison': '毒属性项链.png',
        'shadow': 'itembig_1010300002.png',
    },
}

ELEMENT_ACCESSORY_SETS = {
    'fire': '火焰套装',
    'ice': '寒冰套装',
    'lightning': '雷霆套装',
    'poison': '剧毒套装',
    'shadow': '暗影套装',
}

def _generate_element_accessory(floor, rarity, preferred_element=None):
    slot = random.choice(['ring', 'necklace'])
    elem_type = random.choice(list(_ELEMENT_CN_NAMES.keys()))
    if preferred_element and random.random() < 0.6:
        elem_type = preferred_element
    elem_cn = _ELEMENT_CN_NAMES[elem_type]
    name = f"{elem_cn}{'戒指' if slot == 'ring' else '项链'}"

    base_stats = {'attack': int(8 + floor * 1.5), 'max_hp': int(15 + floor * 2)}
    if slot == 'necklace':
        base_stats['max_mp'] = int(10 + floor * 1.5)
    else:
        base_stats['defense'] = int(5 + floor * 0.8)

    elem_count = 2 if rarity == 'epic' else random.randint(2, 3)
    chosen_elem = [elem_type]
    if elem_count > 1:
        other_elems = [e for e in _ELEMENT_CN_NAMES.keys() if e != elem_type]
        chosen_elem += random.sample(other_elems, min(elem_count - 1, len(other_elems)))

    elem_dmg = {}
    elem_desc_parts = []
    base_val = base_stats.get('attack', 10)
    for et in chosen_elem:
        if et == elem_type:
            val = max(5, int(base_val * random.uniform(2.5, 4.0)))
        else:
            val = max(2, int(base_val * random.uniform(0.3, 0.5)))
        elem_dmg[et] = val
        elem_desc_parts.append(f"{_ELEMENT_NAMES_MAP[et]}+{val}")

    icon = ELEMENT_ACCESSORY_ICONS[slot][elem_type]
    icon_type = 'image'

    item_id = f"boss_drop_{floor}_{random.randint(1000, 9999)}"
    buy_price = int((15 + floor * 3) * 10 * (1.5 if rarity == 'legendary' else 1.2))

    # 元素饰品直接归属对应元素套装(套装槽位已含 ring/necklace),
    # 描述中的"套装"因此真实生效, 不再是无效文案
    elem_set_id = {'fire': 'flame', 'ice': 'frost', 'lightning': 'thunder', 'poison': 'venom', 'shadow': 'shadow'}[elem_type]

    item = {
        'id': item_id, 'name': name, 'type': 'equipment', 'category': 'accessory',
        'rarity': rarity, 'slot': slot,
        'description': f"{ELEMENT_ACCESSORY_SETS[elem_type]}饰品。主元素伤害极高，可与套装其他部件共鸣。",
        'stats': base_stats, 'element_dmg': elem_dmg, 'element_desc': "、".join(elem_desc_parts),
        'icon': icon, 'icon_type': icon_type,
        'set_id': elem_set_id,
    }
    _apply_buy_sell_price(item, buy_price)
    return instantiate_item_dict(item)

def _generate_legendary_boss_tome(floor):
    """生成BOSS专属传说法典（极稀有掉落，属性远超普通法典）"""
    if random.random() < 0.8:
        name = _generate_legendary_tome_name()
    else:
        name = random.choice(BOSS_LEGENDARY_TOME_NAMES)
    slot = 'weapon'

    base_atk = int(35 + floor * 5 * random.uniform(0.9, 1.3))
    base_mp = int(50 + floor * 6)
    base_hp = int(40 + floor * 5)
    base_def = int(12 + floor * 2)

    stats = {
        'attack': base_atk,
        'max_mp': base_mp,
        'max_hp': base_hp,
        'defense': base_def,
        'crit_rate': int(8 + floor * 0.6),
        'elem_damage_mult': int(20 + floor * 1.5),
    }

    chosen_elem = list(_ELEMENT_NAMES_MAP.keys())
    elem_dmg = {}
    elem_desc_parts = []
    for et in chosen_elem:
        val = max(15, int(base_atk * random.uniform(1.2, 1.8)))
        elem_dmg[et] = val
        elem_desc_parts.append(f"{_ELEMENT_NAMES_MAP[et]}+{val}")

    icon, icon_type = _get_equip_icon(slot, category='legendary_tome')

    item_id = f"boss_ltome_{floor}_{random.randint(1000, 9999)}"
    buy_price = int((80 + floor * 15) * 10)

    item = {
        'id': item_id, 'name': name, 'type': 'equipment', 'category': 'tome',
        'rarity': 'legendary', 'slot': slot,
        'description': f"【传说】BOSS专属法典。附带{'、'.join(elem_desc_parts)}元素伤害。暴击率和元素伤害倍率大幅提升。",
        'stats': stats, 'element_dmg': elem_dmg, 'element_desc': "、".join(elem_desc_parts),
        'icon': icon, 'icon_type': icon_type,
        'is_tome': True,
        'is_legendary_tome': True,
        'weapon_subtype': '__legendary_tome__',
        'weapon_subtype_name': '传说法典',
    }
    _apply_buy_sell_price(item, buy_price)
    return instantiate_item_dict(item)

BOSS_CONSUMABLE_NAMES = {
    'potion': ['龙血药剂', '虚空精华', '永恒灵药', 'BOSS之息'],
    'food': ['龙心盛宴', '深渊佳肴', '永恒之宴'],
    'book': ['龙之秘典', '深渊法典', '永恒之书', '战神图鉴'],
}

BOSS_CONSUMABLE_ICONS = 'itembig_1012300503.png'
BOSS_POTION_ICON = 'itembig_1002300004.png'
BOSS_FOOD_ICON = 'itembig_1002300701.png'
BOSS_BOOK_ICON = 'itembig_1011600003.png'

def _boss_weapon_stats(floor, subtype):
    if subtype == 'stellar_sword':
        return {
            'attack': int(25 + floor * 5 * random.uniform(0.9, 1.3)),
            'defense': int(10 + floor * 1.5),
            'max_mp': int(20 + floor * 2),
        }
    elif subtype == 'holy_sword':
        return {
            'attack': int(30 + floor * 6 * random.uniform(0.9, 1.3)),
            'max_hp': int(30 + floor * 4),
            'crit_rate': int(5 + floor * 0.5),
        }
    elif subtype == 'elemental_staff':
        return {
            'attack': int(20 + floor * 4 * random.uniform(0.8, 1.2)),
            'max_mp': int(25 + floor * 3),
        }
    else:
        stats = {'attack': int(15 + floor * 3 * random.uniform(0.8, 1.2))}
        if subtype == 'staff':
            stats['max_mp'] = int(10 + floor * 1.5)
        elif subtype in ('dao', 'dagger'):
            stats['defense'] = int(5 + floor * 0.5)
        return stats

def _boss_accessory_stats(floor, name):
    if name == '星辰项链':
        return {
            'attack': int(12 + floor * 2.5),
            'max_mp': int(25 + floor * 3),
            'crit_rate': int(3 + floor * 0.3),
        }
    elif name == '圣光项链':
        return {
            'attack': int(15 + floor * 3),
            'max_hp': int(25 + floor * 4),
            'defense': int(8 + floor * 1.2),
        }
    elif name == '深渊项链':
        return {
            'attack': int(10 + floor * 2),
            'speed': int(5 + floor * 0.6),
            'dodge_rate': int(3 + floor * 0.3),
        }
    else:
        return {'attack': int(8 + floor * 1.5), 'max_hp': int(15 + floor * 2)}

_EQUIP_TYPE_CONFIG = {
    'weapon': {
        'name_pool': BOSS_WEAPON_NAMES,
        'slot': 'weapon',
        'stats_fn': _boss_weapon_stats,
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
        'slot_fn': lambda name: BOSS_ACCESSORY_SLOT_MAP.get(name, 'ring'),
        'stats_fn': _boss_accessory_stats,
    },
    'tome': {
        'name_pool': BOSS_TOME_NAMES,
        'slot': 'weapon',
        'stats_fn': lambda f, st: {
            'attack': int(18 + f * 3.5 * random.uniform(0.8, 1.2)),
            'max_mp': int(30 + f * 4),
            'max_hp': int(20 + f * 2.5),
            'defense': int(6 + f * 1),
        },
        'is_tome': True,
    },
}

_ELEMENT_NAMES_MAP = {'fire': '火焰', 'ice': '冰霜', 'lightning': '雷电', 'poison': '剧毒', 'shadow': '暗影'}
ELEMENT_DISPLAY_NAMES = _ELEMENT_NAMES_MAP  # 公开别名, UI 共享元素中文名
# 职业元素偏好: 死灵法师的装备/商店/掉落偏向暗影元素
CLASS_ELEMENT_PREFERENCE = {'necromancer': 'shadow'}
_SUBTYPE_NAME_MAP = {
    'sword': '剑',
    'dao': '刀',
    'dagger': '匕首',
    'axe': '斧',
    'hammer': '锤',
    'staff': '法杖',
    'mace': '权杖',
    'bow': '弓',
    'elemental_staff': '元素法杖',
    'stellar_sword': '星辰之剑',
    'holy_sword': '圣光裁决',
    '__tome__': '法典',
    '__legendary_tome__': '传说法典',
}
_CONS_TYPE_EFFECTS = {
    'potion': lambda f: {'heal': 100 + f * 20, 'mana': 50 + f * 10},
    'food': lambda f: {'heal': 80 + f * 15, 'buff_atk': 20, 'buff_duration': 3},
    'book': lambda f: {'exp': 200 + f * 50},
}

def _get_equip_icon(slot, subtype=None, category=None):
    if category == 'legendary_tome' or (slot == 'weapon' and subtype == '__legendary_tome__'):
        return FIXED_EQUIPMENT_ICONS['slot']['legendary_tome'], 'image'
    if category == 'tome' or (slot == 'weapon' and subtype == '__tome__'):
        return FIXED_EQUIPMENT_ICONS['slot']['tome'], 'image'
    if slot == 'weapon' and subtype:
        return FIXED_EQUIPMENT_ICONS['weapon'].get(subtype, '装'), 'image'
    elif slot == 'ring':
        return FIXED_EQUIPMENT_ICONS['slot']['ring'], 'image'
    elif slot == 'necklace':
        if subtype and subtype in FIXED_EQUIPMENT_ICONS['slot']:
            return FIXED_EQUIPMENT_ICONS['slot'][subtype], 'image'
        return FIXED_EQUIPMENT_ICONS['slot']['necklace'], 'image'
    elif slot == 'armor':
        return FIXED_EQUIPMENT_ICONS['slot']['armor'], 'image'
    elif slot == 'helmet':
        return FIXED_EQUIPMENT_ICONS['slot']['helmet'], 'image'
    elif slot == 'boots':
        return FIXED_EQUIPMENT_ICONS['slot']['boots'], 'image'
    return '装', 'text'

def generate_boss_drop(floor=1, player_class=None):
    """生成BOSS专属掉落物（必定掉落1-3件高品质装备+消耗品）

    player_class 传入时:
    - 高概率追加一件该职业的专属装备;
    - 掉落装备类型与武器子类型偏向当前职业可用装备;
    - 非法师系职业不再掉落无法装备的法典/传说法典。
    """
    drops = []
    preferred = CLASS_ELEMENT_PREFERENCE.get(player_class)

    # 传说法典：极低概率掉落（每层基础5%，每2层+1%，上限15%），仅施法职业可掉落
    if not player_class or player_class in TOME_ALLOWED_CLASSES:
        legendary_tome_chance = min(0.15, 0.05 + floor * 0.008)
        if random.random() < legendary_tome_chance:
            ltome = _generate_legendary_boss_tome(floor)
            if ltome:
                drops.append(ltome)

    # 职业专属装备：高概率掉落本职业专属装备(史诗/传说品质)
    if player_class and random.random() < 0.80:
        class_rarity = 'legendary' if random.random() < 0.35 else 'epic'
        class_item = generate_class_equipment(player_class, floor, rarity=class_rarity)
        if class_item and is_item_usable_by_class(class_item, player_class):
            drops.append(class_item)

    drop_count = random.randint(2, 3)
    for i in range(drop_count):
        rarity = 'legendary' if random.random() < 0.3 else 'epic'
        # 第一件随机装备有较大概率直接给本职业武器, 其余按职业偏好权重抽取
        equip_type = _pick_boss_equip_type(
            player_class,
            prefer_weapon=bool(player_class) and i == 0 and random.random() < 0.65,
        )

        if equip_type == 'accessory' and random.random() < 0.4:
            elem_acc = _generate_element_accessory(floor, rarity, preferred)
            if elem_acc:
                drops.append(elem_acc)
            continue

        config = _EQUIP_TYPE_CONFIG[equip_type]

        subtype = None
        if config.get('subtype_fn'):
            if player_class and equip_type == 'weapon':
                # 按当前职业选择可用武器子类型与名称
                subtype, name = _pick_boss_weapon_for_class(player_class)
            else:
                subtype = config['subtype_fn']()
                name = random.choice(config['name_pool'][subtype])
        else:
            name = random.choice(config['name_pool'])

        if name == '元素法杖':
            subtype = 'elemental_staff'
        elif name == '星辰之剑':
            subtype = 'stellar_sword'
        elif name == '圣光裁决':
            subtype = 'holy_sword'
        elif equip_type == 'accessory' and name in BOSS_ACCESSORY_SPECIAL_MAP:
            subtype = BOSS_ACCESSORY_SPECIAL_MAP[name]

        slot_fn = config.get('slot_fn')
        if slot_fn:
            slot = slot_fn(name)
        else:
            slot = config['slot']

        if equip_type == 'accessory':
            stats = config['stats_fn'](floor, name)
        else:
            stats = config['stats_fn'](floor, subtype or '')

        elem_count = 2 if rarity == 'epic' else random.randint(2, 3)

        if equip_type == 'tome' or config.get('is_tome'):
            chosen_elem = list(_ELEMENT_NAMES_MAP.keys())
        else:
            chosen_elem = random.sample(list(_ELEMENT_NAMES_MAP.keys()), min(elem_count, len(_ELEMENT_NAMES_MAP)))
            if preferred and preferred not in chosen_elem and random.random() < 0.6:
                chosen_elem[0] = preferred
        elem_dmg = {}
        elem_desc_parts = []
        base_val = stats.get('attack', 10)
        for et in chosen_elem:
            if equip_type == 'tome' or config.get('is_tome'):
                val = max(5, int(base_val * random.uniform(0.6, 0.9)))
            else:
                val = max(3, int(base_val * random.uniform(0.4, 0.7)))
            elem_dmg[et] = val
            elem_desc_parts.append(f"{_ELEMENT_NAMES_MAP[et]}+{val}")

        item_id = f"boss_drop_{floor}_{len(drops)}_{random.randint(1000, 9999)}"
        buy_price = int((15 + floor * 3) * 10 * (1.5 if rarity == 'legendary' else 1.2))
        icon, icon_type = _get_equip_icon(slot, subtype, category=equip_type)

        # BOSS专属头盔使用独立材质
        if slot == 'helmet':
            icon = 'itembig_1001501012.png'

        item = {
            'id': item_id, 'name': name, 'type': 'equipment', 'category': equip_type,
            'rarity': rarity, 'slot': slot,
            'description': f"BOSS专属装备。附带{'、'.join(elem_desc_parts)}元素伤害。",
            'stats': stats, 'element_dmg': elem_dmg, 'element_desc': "、".join(elem_desc_parts),
            'icon': icon, 'icon_type': icon_type,
        }
        _apply_buy_sell_price(item, buy_price)

        if slot == 'weapon' and subtype:
            item['weapon_subtype'] = subtype
            item['weapon_subtype_name'] = _SUBTYPE_NAME_MAP.get(subtype, subtype)

        if equip_type == 'tome':
            item['is_tome'] = True

        # 适配职业限制: 丢弃任何当前职业无法穿戴的装备(防御性校验)
        if player_class and not is_item_usable_by_class(item, player_class):
            continue
        drops.append(instantiate_item_dict(item, preferred_element=preferred))

    cons_type = random.choice(['potion', 'food', 'book'])
    cons_name = random.choice(BOSS_CONSUMABLE_NAMES[cons_type])
    cons_id = f"boss_cons_{floor}_{random.randint(1000, 9999)}"
    effect = _CONS_TYPE_EFFECTS[cons_type](floor)
    if cons_type == 'book':
        cons_icon = BOSS_BOOK_ICON
        cons_desc = f"研读后获得 {effect['exp']} 点经验值。"
    elif cons_type == 'potion':
        cons_icon = BOSS_POTION_ICON
        cons_desc = f"使用后恢复 {effect['heal']} 点生命值和 {effect['mana']} 点魔力。"
    elif cons_type == 'food':
        cons_icon = BOSS_FOOD_ICON
        cons_desc = (f"食用后恢复 {effect['heal']} 点生命值，"
                     f"攻击力提升 {effect['buff_atk']}%（{effect['buff_duration']} 回合）。")
    else:
        cons_icon = BOSS_CONSUMABLE_ICONS
        cons_desc = "BOSS专属消耗品。"

    cons_item = {
        'id': cons_id, 'name': cons_name, 'type': 'consumable', 'category': cons_type,
        'rarity': 'epic', 'description': cons_desc,
        'effect': effect,
        'icon': cons_icon, 'icon_type': 'image',
    }
    _apply_buy_sell_price(cons_item, 50 + floor * 10)
    drops.append(instantiate_item_dict(cons_item))

    return drops

def use_item(player, item):
    """使用物品。以物品实例自身数据为准(实例可能带有合成/BUFF等动态效果)"""
    if item.get('type') != 'consumable':
        return False, "该物品不可使用"

    effect = item.get('effect', {})
    name = item.get('name', '物品')
    parts = []

    if 'heal' in effect:
        actual = player.heal(effect['heal'])
        parts.append(f"恢复了 {actual} HP")

    # 回蓝: 静态药水用 restore_mp,BOSS药水/合成药用 mana,两者都支持
    mana_amount = effect.get('restore_mp', effect.get('mana', 0))
    if mana_amount:
        player.restore_mp(mana_amount)
        parts.append(f"恢复了 {mana_amount} MP")

    # 攻击BUFF(BOSS食物/合成力量药剂): buff_atk + buff_duration
    if 'buff_atk' in effect:
        duration = effect.get('buff_duration', 3)
        player.add_status('atk_up', effect['buff_atk'], duration, name)
        parts.append(f"攻击力提升 {effect['buff_atk']}%（{duration}回合）")

    # 防御BUFF(合成防御药剂)
    if 'buff_def' in effect:
        duration = effect.get('buff_duration', 3)
        player.add_status('def_up', effect['buff_def'], duration, name)
        parts.append(f"防御力提升 {effect['buff_def']}%（{duration}回合）")

    if 'gold' in effect:
        min_gold, max_gold = effect['gold']
        amount = random.randint(min_gold, max_gold)
        player.gold += amount
        parts.append(f"获得了 {amount} 金币")

    if 'exp' in effect:
        amount = effect['exp']
        if hasattr(player, 'gain_exp'):
            player.gain_exp(amount)
        elif hasattr(player, 'exp'):
            player.exp += amount
        parts.append(f"获得了 {amount} 点经验")

    if not parts:
        return False, "物品效果未知"
    return True, f"使用了 {name}，{'，'.join(parts)}"

def _apply_set_bonus_delta(player, old_bonuses, new_bonuses, adding=True):
    """计算新旧套装加成差值并应用到玩家。

    扁平属性(attack/defense/speed/max_hp/max_mp)走 _apply_flat_stat,
    与装备本体结算同一套语义(含上限/残血钳制);
    其余百分比/特殊属性走 _set_ 修饰符通道;元素伤害单独结算。
    """
    from set_effects import (get_set_bonus_stat, get_set_bonus_elements,
                             FLAT_SET_STATS)

    # 获取所有出现过的属性键
    all_stats = set()
    for info in list(old_bonuses.values()) + list(new_bonuses.values()):
        for b in info['bonuses'].values():
            all_stats.update(k for k in b if k != 'desc' and k != 'element_dmg')

    old_vals = {s: get_set_bonus_stat(old_bonuses, s) for s in all_stats}
    new_vals = {s: get_set_bonus_stat(new_bonuses, s) for s in all_stats}

    for stat in all_stats:
        delta = new_vals[stat] - old_vals[stat]
        if delta == 0:
            continue
        if stat in FLAT_SET_STATS:
            # 与装备本体完全相同的扁平结算,避免 hasattr 误伤玩家实体上的同名属性
            _apply_flat_stat(player, stat, delta)

    # 元素伤害差值
    old_elem = get_set_bonus_elements(old_bonuses)
    new_elem = get_set_bonus_elements(new_bonuses)
    all_elems = set(list(old_elem.keys()) + list(new_elem.keys()))
    if hasattr(player, 'element_dmg'):
        for elem in all_elems:
            delta = new_elem.get(elem, 0) - old_elem.get(elem, 0)
            if delta != 0:
                player.element_dmg[elem] = max(0, player.element_dmg.get(elem, 0) + delta)

    # 百分比/特殊属性统一走修饰符通道(_set_前缀, 与装备词条同机制),
    # 键集合复用 _EQUIP_MODIFIER_STATS, 避免硬编码遗漏(如闪避/冷却缩减/每战护盾)
    for stat in all_stats:
        if stat not in _EQUIP_MODIFIER_STATS:
            continue
        delta = new_vals[stat] - old_vals[stat]
        if delta:
            _apply_modifier(player, '_set', stat, delta)


# ===== 装备属性统一结算 =====
# 直接作用于 Player 实体的五维属性
_FLAT_STATS = {'attack', 'defense', 'speed', 'max_hp', 'max_mp'}

# 走 Player.get_talent_stat() 修饰符通道(_equip_*)的百分比/特殊属性。
# Player 没有这些实体属性，旧版装备上的 crit_rate/dodge_rate 等会被
# hasattr 静默丢弃；统一汇入修饰符通道后才能正确生效。
_EQUIP_MODIFIER_STATS = {
    'crit_rate', 'crit_damage', 'lifesteal', 'thorns', 'dmg_reduction',
    'gold_bonus', 'exp_bonus', 'double_strike_chance', 'execute_threshold',
    'cooldown_reduction', 'elem_damage_mult', 'dodge_rate', 'armor_pierce',
    'status_resist', 'elem_resist', 'skill_power_mult', 'damage_reflect',
    'hp_regen', 'mp_regen', 'shield_per_battle',
}

# 装备槽位 -> 玩家实际装备格的映射(唯一权威来源, 其他模块一律引用此表)
_EQUIP_SLOT_MAP = {
    'weapon': 'weapon',
    'armor': 'armor',
    'accessory': 'ring',
    'necklace': 'necklace',
    'tome': 'weapon',
    'legendary_tome': 'weapon',
    'legs': 'legs',
    'helmet': 'helmet',
    'boots': 'boots',
    'ring': 'ring',
}
EQUIP_SLOT_MAP = _EQUIP_SLOT_MAP  # 公开别名, 供 set_effects 等模块复用

# 装备格/槽位 -> 中文显示名(UI 多处共用)
SLOT_DISPLAY_NAMES = {
    'helmet': '头盔', 'armor': '护甲', 'legs': '护腿', 'boots': '靴子',
    'weapon': '武器', 'necklace': '项链', 'ring': '戒指',
    'accessory': '饰品', 'tome': '法典', 'legendary_tome': '传说法典',
}

# 默认七个装备格(全空)—— 玩家初始化/装备兜底共用;使用处必须 dict() 拷贝
DEFAULT_EQUIPPED_SLOTS = {
    'helmet': None, 'armor': None, 'legs': None, 'boots': None,
    'weapon': None, 'necklace': None, 'ring': None,
}

# 装备稀有度价格倍率（唯一权威来源）
EQUIP_RARITY_PRICE_MULT = {
    'common': 1.0, 'uncommon': 1.5, 'rare': 2.5, 'epic': 4.0, 'legendary': 7.0,
}
# 消耗品稀有度效果倍率（唯一权威来源）
CONSUMABLE_RARITY_EFFECT_MULT = {
    'common': 1, 'uncommon': 2, 'rare': 5, 'epic': 10, 'legendary': 20,
}


def get_shop_price_scale(floor):
    """商店价格随楼层上涨系数(唯一公式): 每多一层 +8%"""
    return 1.0 + max(0, floor - 1) * 0.08


def _apply_buy_sell_price(item, base_price):
    """统一设置 buy_price / sell_price（卖价为买价一半）。"""
    bp = max(1, int(base_price))
    item['buy_price'] = bp
    item['sell_price'] = max(1, bp // 2)
    return item


# 装备属性键 -> 中文名(唯一权威来源, 各 UI 一律引用, 禁止本地复制)
EQUIP_STAT_DISPLAY_NAMES = {
    'attack': '攻击力',
    'defense': '防御力',
    'max_hp': '最大生命',
    'max_mp': '最大魔力',
    'speed': '速度',
    'hp_regen': '生命恢复',
    'mp_regen': '魔力恢复',
    'crit_rate': '暴击率',
    'crit_damage': '暴击伤害',
    'lifesteal': '吸血',
    'dodge_rate': '闪避率',
    'dmg_reduction': '伤害减免',
    'thorns': '荆棘反伤',
    'gold_bonus': '金币加成',
    'exp_bonus': '经验加成',
    'double_strike_chance': '连击概率',
    'execute_threshold': '斩杀线',
    'shield_per_battle': '每战护盾',
    'cooldown_reduction': '冷却缩减',
    'elem_damage_mult': '元素伤害倍率',
    'damage_reflect': '伤害反弹',
    'armor_pierce': '破甲',
    'status_resist': '状态抗性',
    'elem_resist': '元素抗性',
    'skill_power_mult': '技能倍率',
    'fire_dmg': '火焰伤害',
    'ice_dmg': '冰霜伤害',
    'lightning_dmg': '雷电伤害',
    'poison_dmg': '剧毒伤害',
    'shadow_dmg': '暗影伤害',
}

# 以百分比显示的属性键(与 _EQUIP_MODIFIER_STATS 中的百分比通道保持一致)
PCT_STAT_KEYS = {
    'crit_rate', 'crit_damage', 'lifesteal', 'dodge_rate',
    'dmg_reduction', 'thorns', 'gold_bonus', 'exp_bonus',
    'double_strike_chance', 'execute_threshold',
    'cooldown_reduction', 'elem_damage_mult', 'damage_reflect',
    'armor_pierce', 'status_resist', 'elem_resist', 'skill_power_mult',
}


def _apply_flat_stat(player, stat, delta):
    """应用五维实体属性增量,max_hp/max_mp 联动当前值并保证下限"""
    if stat == 'max_hp':
        was_alive = player.hp > 0
        player.max_hp = max(1, player.max_hp + delta)
        # 当前生命随上限对称增减，防止反复穿脱免费回血；活着时卸下至少保留1HP
        player.hp = min(player.max_hp, player.hp + delta)
        if was_alive:
            player.hp = max(1, player.hp)
        else:
            player.hp = max(0, player.hp)
    elif stat == 'max_mp':
        player.max_mp = max(0, player.max_mp + delta)
        player.mp = min(player.max_mp, max(0, player.mp + delta))
    elif stat in ('attack', 'defense', 'speed'):
        setattr(player, stat, max(1, getattr(player, stat) + delta))
    elif hasattr(player, stat):
        setattr(player, stat, getattr(player, stat) + delta)


def _apply_modifier(player, prefix, key, delta):
    """应用 _affix_/_equip_ 修饰符增量(不为负)"""
    attr = f'{prefix}_{key}'
    setattr(player, attr, max(0, getattr(player, attr, 0) + delta))


def _apply_item_contribution(player, item, sign):
    """把一件装备实例的全部属性以 sign(+1穿戴/-1卸下) 对称结算。

    覆盖: stats 五维、stats 百分比修饰符、element_dmg、
    affixes(stat/stat_pct/element, 含 hp_regen、shield_per_battle)。
    装备与卸下必须共用本函数，避免任一路径漏回滚导致属性永久残留。
    """
    # 1) 基础 stats
    for stat, value in item.get('stats', {}).items():
        if not isinstance(value, (int, float)):
            continue
        delta = value * sign
        if stat in _EQUIP_MODIFIER_STATS:
            _apply_modifier(player, '_equip', stat, delta)
        elif stat in _FLAT_STATS:
            _apply_flat_stat(player, stat, delta)
        elif hasattr(player, stat):
            setattr(player, stat, getattr(player, stat) + delta)
        # 其余未知键(如旧存档残留的 fire_dmg 文本键)忽略

    # 2) 元素伤害
    if hasattr(player, 'element_dmg'):
        for elem, value in item.get('element_dmg', {}).items():
            if isinstance(value, (int, float)):
                player.element_dmg[elem] = max(0, player.element_dmg.get(elem, 0) + value * sign)

    # 3) 随机词条
    for a in item.get('affixes', []):
        atype = a.get('type')
        stat = a.get('stat')
        value = a.get('value', 0)
        if atype == 'stat' and stat:
            delta = value * sign
            if stat in _EQUIP_MODIFIER_STATS:
                _apply_modifier(player, '_affix', stat, delta)
            elif stat in _FLAT_STATS:
                _apply_flat_stat(player, stat, delta)
            elif hasattr(player, stat):
                setattr(player, stat, getattr(player, stat) + delta)
        elif atype == 'stat_pct' and stat:
            _apply_modifier(player, '_affix', stat, value * sign)
        elif atype == 'element':
            elem = a.get('element')
            if elem and hasattr(player, 'element_dmg'):
                player.element_dmg[elem] = max(0, player.element_dmg.get(elem, 0) + value * sign)


def get_item_display_description(item):
    """装备展示用描述: 兼容旧存档, 去掉词条摘要 [词条+值] 后缀(词条已在属性行单独展示)。"""
    desc = item.get('description', '')
    affixes = item.get('affixes') or []
    if desc and affixes:
        suffix = " [" + ', '.join(f"{a.get('name', '')}+{a.get('value', 0)}" for a in affixes) + "]"
        if desc.endswith(suffix):
            desc = desc[:-len(suffix)]
    return desc


# ===== 职业专属装备校验 =====
# ===== 职业武器限制 =====
# 玩家只能装备当前职业可用的武器; 护甲/头盔/靴子/护腿/饰品不限职业。
CLASS_WEAPON_SUBTYPES = {
    'warrior': ('sword', 'axe', 'hammer', 'dao', 'stellar_sword'),
    'mage': ('staff', 'elemental_staff'),
    'archer': ('bow',),
    'priest': ('mace', 'staff', 'holy_sword'),
    'necromancer': ('dagger', 'staff'),
    'assassin': ('dagger', 'sword'),
}
# 法典占用武器槽, 仅限施法职业使用
TOME_ALLOWED_CLASSES = ('mage', 'priest', 'necromancer')
# 不限职业的装备槽/分类(护甲与饰品)
UNRESTRICTED_EQUIP_SLOTS = ('armor', 'helmet', 'boots', 'legs', 'ring', 'necklace', 'accessory')
UNRESTRICTED_EQUIP_CATEGORIES = ('armor', 'helmet', 'boots', 'legs', 'ring', 'necklace', 'accessory')

# 武器子类型 -> 可装备职业(反查表)
WEAPON_SUBTYPE_CLASSES = {}
for _cls_key, _subtypes in CLASS_WEAPON_SUBTYPES.items():
    for _sub in _subtypes:
        WEAPON_SUBTYPE_CLASSES.setdefault(_sub, []).append(_cls_key)


def get_equip_allowed_classes(item):
    """返回装备允许穿戴的职业 key 列表; 空列表表示不限职业。

    优先级: 显式 required_class/class_req > 法典限制 > 武器子类型限制;
    护甲/头盔/靴子/护腿/戒指/项链等防具与饰品不限职业。
    """
    if not isinstance(item, dict):
        return []
    explicit = item.get('required_class') or item.get('class_req')
    if explicit:
        return [explicit] if isinstance(explicit, str) else list(explicit)
    category = item.get('category')
    slot = item.get('slot')
    # 护甲与饰品不限职业
    if slot in UNRESTRICTED_EQUIP_SLOTS or category in UNRESTRICTED_EQUIP_CATEGORIES:
        return []
    # 法典(占武器槽)仅限施法职业
    if category in ('tome', 'legendary_tome') or item.get('is_tome') or slot in ('tome', 'legendary_tome'):
        return list(TOME_ALLOWED_CLASSES)
    # 武器按子类型限制职业(旧存档缺少子类型时不限制, 保持兼容)
    if slot == 'weapon' or category == 'weapon':
        subtype = item.get('weapon_subtype')
        if subtype in WEAPON_SUBTYPE_CLASSES:
            return list(WEAPON_SUBTYPE_CLASSES[subtype])
    return []


def is_weapon_usable_by_class(item, class_key):
    """判断装备是否可被指定职业穿戴(无限制或职业在允许列表内)。"""
    allowed = get_equip_allowed_classes(item)
    return (not allowed) or (class_key in allowed)


def is_item_usable_by_class(item, class_key):
    """判断物品是否可被指定职业使用(非装备恒为 True, 装备按职业限制校验)。"""
    if not class_key or not isinstance(item, dict):
        return True
    if item.get('type') != 'equipment':
        return True
    return is_weapon_usable_by_class(item, class_key)


def get_required_classes(item):
    """返回装备允许穿戴的职业 key 列表; 无职业限制返回空列表。"""
    return get_equip_allowed_classes(item)


def get_class_display_names(classes):
    """职业 key 列表 -> 中文名列表(未知 key 原样返回)。"""
    from data.classes import CLASSES
    return [CLASSES.get(c, {}).get('name', c) for c in classes]


def format_class_requirement(item):
    """装备职业限制的显示文本; 无限制返回空串。"""
    req = get_required_classes(item)
    if not req:
        return ''
    return '、'.join(get_class_display_names(req))


def can_equip_by_class(player, item):
    """校验玩家职业是否满足装备的职业限制, 返回 (是否可装备, 失败原因)。"""
    req = get_required_classes(item)
    if not req:
        return True, ''
    if getattr(player, 'char_class', None) in req:
        return True, ''
    return False, f"该装备仅限{format_class_requirement(item)}使用"


def equip_item(player, item):
    """装备物品(以物品实例为唯一事实源)"""
    if item.get('type') != 'equipment':
        return False, "该物品不是装备"

    # 职业专属装备: 仅允许对应职业穿戴
    class_ok, class_msg = can_equip_by_class(player, item)
    if not class_ok:
        return False, class_msg

    slot = item.get('slot')
    if not slot:
        return False, "装备槽位未知"

    if not hasattr(player, 'equipped_items'):
        player.equipped_items = dict(DEFAULT_EQUIPPED_SLOTS)

    target_slot = _EQUIP_SLOT_MAP.get(slot, slot)
    # 槽位合法性校验：防止写入 equipped_items 不存在的键
    if target_slot not in player.equipped_items:
        return False, f"无法装备到槽位: {slot}"

    old_item = player.equipped_items.get(target_slot)
    if old_item is item:
        return False, "该装备已经穿戴"
    old_name = old_item.get('name', '装备') if old_item else None

    # 事务性换装: 先撤销旧装备贡献,成功应用新装备后才把旧装备放回背包;
    # 中途异常则回滚到换装前状态,避免出现"属性已扣、装备已丢"的中间态
    if old_item:
        _apply_item_contribution(player, old_item, -1)
    player.equipped_items[target_slot] = item
    try:
        _apply_item_contribution(player, item, +1)
    except Exception:
        # 新装备可能已应用部分stats/词条，先尽力对称撤销再恢复旧装备
        try:
            _apply_item_contribution(player, item, -1)
        except Exception:
            pass
        player.equipped_items[target_slot] = old_item
        if old_item:
            _apply_item_contribution(player, old_item, +1)
        raise
    if old_item and hasattr(player, 'inventory'):
        player.inventory.append(old_item)

    # 套装效果：在装备槽更新后一次性重算差值
    try:
        from set_effects import get_active_set_bonuses
        old_bonuses = getattr(player, '_active_set_bonuses', {})
        new_bonuses = get_active_set_bonuses(player)
        player._active_set_bonuses = new_bonuses
        _apply_set_bonus_delta(player, old_bonuses, new_bonuses)
    except Exception:
        pass

    # 发送装备事件（成就系统）
    try:
        from events import EventType, EventSystem
        EventSystem.get().trigger_event(EventType.ITEM_EQUIPPED, {
            'item_id': item.get('id'),
            'name': item.get('name'),
            'rarity': item.get('rarity', 'common'),
            'slot': slot,
            'stats': item.get('stats', {}),
        }, player)
    except Exception:
        pass

    if old_name:
        return True, f"装备了 {item.get('name', '装备')}，卸下了 {old_name}"
    return True, f"装备了 {item.get('name', '装备')}"


def unequip_item(player, slot_name):
    """卸下装备(与 equip_item 共用同一套对称结算)"""
    if not hasattr(player, 'equipped_items'):
        return False, "没有装备"

    item = player.equipped_items.get(slot_name)
    if not item:
        return False, "该槽位没有装备"

    _apply_item_contribution(player, item, -1)
    player.equipped_items[slot_name] = None

    # 套装效果：卸下后重算
    try:
        from set_effects import get_active_set_bonuses
        old_bonuses = getattr(player, '_active_set_bonuses', {})
        new_bonuses = get_active_set_bonuses(player)
        player._active_set_bonuses = new_bonuses
        _apply_set_bonus_delta(player, old_bonuses, new_bonuses)
    except Exception:
        pass

    if hasattr(player, 'inventory'):
        player.inventory.append(item)

    return True, f"卸下了 {item.get('name', '装备')}"

# ----------------- 自动生成物品逻辑 -----------------
# 按装备部位区分的形容词池：确保前缀与装备类型匹配
WEAPON_ADJECTIVES = {
    'common': {
        'sword': ['锋利的', '朴素的', '陈旧的'],
        'dagger': ['锋利的', '简陋的', '生锈的'],
        'axe': ['沉重的', '粗陋的', '笨重的'],
        'hammer': ['沉重的', '简陋的', '粗糙的'],
        'staff': ['质朴的', '简陋的', '木制的'],
        'bow': ['简陋的', '普通的', '粗制的'],
        'default': ['朴素的', '普通的', '陈旧的', '简陋的'],
    },
    'uncommon': {
        'sword': ['光辉的', '精致的', '流畅的'],
        'dagger': ['敏捷的', '精巧的', '锋利的'],
        'axe': ['强力的', '厚重的', '稳固的'],
        'hammer': ['坚固的', '厚重的', '有力的'],
        'staff': ['神秘的', '古老的', '附魔的'],
        'bow': ['精准的', '灵巧的', '光辉的'],
        'default': ['光辉的', '精致的', '稳固的', '灵巧的'],
    },
    'rare': {
        'sword': ['神圣的', '寒光的', '月华的'],
        'dagger': ['暗影的', '淬毒的', '迅疾的'],
        'axe': ['雷霆的', '裂地的', '破山的'],
        'hammer': ['雷霆的', '碎星的', '破城的'],
        'staff': ['符文的', '秘法的', '星辰的'],
        'bow': ['精灵的', '月光的', '风行的'],
        'default': ['神圣的', '寒光的', '符文的', '精灵的'],
    },
    'epic': {
        'sword': ['史诗的', '龙鳞的', '星辰的', '圣光的'],
        'dagger': ['幽魂的', '影袭的', '千刃的'],
        'axe': ['泰坦的', '巨龙的', '深渊的'],
        'hammer': ['圣光的', '泰坦的', '深渊的'],
        'staff': ['星辰的', '圣光的', '元素的'],
        'bow': ['幽冥的', '星辰的', '风暴的'],
        'default': ['史诗的', '幽魂的', '泰坦的', '幽冥的'],
    },
    'legendary': {
        'sword': ['永恒的', '灭世的', '帝王的', '弑神的'],
        'dagger': ['末日的', '灭世的', '幽冥的'],
        'axe': ['灭世的', '泰坦的', '末日的'],
        'hammer': ['灭世的', '神罚的', '末日的'],
        'staff': ['永恒的', '天启的', '神明的'],
        'bow': ['弑神的', '幽冥的', '永恒的'],
        'default': ['永恒的', '灭世的', '弑神的', '天启的'],
    },
}
ARMOR_ADJECTIVES = {
    'common': ['朴素的', '简陋的', '厚重的', '坚固的'],
    'uncommon': ['精良的', '坚固的', '厚重的', '做工优良的'],
    'rare': ['铁壁的', '神圣的', '古老的', '光辉的'],
    'epic': ['龙魂的', '深渊的', '圣光的', '泰坦的'],
    'legendary': ['永恒的', '灭世的', '神罚的', '不朽的'],
}
ACCESSORY_ADJECTIVES = {
    'common': ['朴素的', '简陋的', '暗淡的'],
    'uncommon': ['神秘的', '古老的', '闪耀的', '翠影的', '灵风的'],
    'rare': ['神圣的', '符文的', '星耀的', '炽焰的', '星月的'],
    'epic': ['幽魂的', '圣光的', '龙魂的', '圣辉的', '珠光的', '翠玉的'],
    'legendary': ['永恒的', '天启的', '神明的'],
}
HELMET_ADJECTIVES = {
    'common': ['简陋的', '朴素的', '沉重的'],
    'uncommon': ['坚固的', '精良的', '做工优良的', '寒星的'],
    'rare': ['神秘的', '神圣的', '铁壁的', '赤炎的', '霜蓝的', '幽影的'],
    'epic': ['龙魂的', '深渊的', '圣光的', '赤金的', '苍羽的', '紫金的'],
    'legendary': ['永恒的', '神罚的', '天命的', '烈阳的'],
}
BOOTS_ADJECTIVES = {
    'common': ['轻便的', '简陋的', '普通的'],
    'uncommon': ['灵巧的', '轻便的', '做工优良的'],
    'rare': ['疾风的', '神秘的', '迅捷的'],
    'epic': ['风行的', '虚空的', '疾风的'],
    'legendary': ['飞天的', '虚空的', '瞬息的'],
}

# 类别中文名映射
CATEGORY_NAMES = {
    'weapon': '武器',
    'armor': '护甲',
    'helmet': '头盔',
    'boots': '靴子',
    'legs': '护腿',
    'ring': '戒指',
    'necklace': '项链',
    'tome': '法典',
    'legendary_tome': '传说法典',
    'potion': '药水',
    'food': '食物',
    'gold': '金币袋',
    'coins': '金币',
    'book': '书籍',
    'chest': '宝箱',
    'crystal': '结晶',
}

# 商店分类筛选组
SHOP_CATEGORY_GROUPS = {
    'all': {'label': '全部', 'categories': None},
    'weapon': {'label': '武器', 'categories': ['weapon']},
    'armor': {'label': '防具', 'categories': ['armor', 'helmet', 'boots', 'legs']},
    'accessory': {'label': '饰品', 'categories': ['ring', 'necklace']},
    'tome': {'label': '法典', 'categories': ['tome']},
    'consumable': {'label': '消耗品', 'categories': ['potion', 'food', 'book', 'crystal', 'chest', 'gold', 'coins']},
}


def _get_adjective(slot, weapon_subtype=None, rarity='common'):
    """根据装备部位与稀有度选取匹配的形容词。"""
    if slot == 'weapon':
        rarity_pools = WEAPON_ADJECTIVES.get(rarity, WEAPON_ADJECTIVES['common'])
        pool = rarity_pools.get(weapon_subtype, rarity_pools.get('default', ['普通的']))
    elif slot in ('armor', 'legs'):
        pool = ARMOR_ADJECTIVES.get(rarity, ARMOR_ADJECTIVES['common'])
    elif slot in ('accessory', 'ring', 'necklace'):
        pool = ACCESSORY_ADJECTIVES.get(rarity, ACCESSORY_ADJECTIVES['common'])
    elif slot == 'helmet':
        pool = HELMET_ADJECTIVES.get(rarity, HELMET_ADJECTIVES['common'])
    elif slot == 'boots':
        pool = BOOTS_ADJECTIVES.get(rarity, BOOTS_ADJECTIVES['common'])
    else:
        rarity_pools = WEAPON_ADJECTIVES.get(rarity, WEAPON_ADJECTIVES['common'])
        pool = rarity_pools.get('default', ['普通的'])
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
    'dao': {
        'names': ['长刀', '战刀', '斩马刀', '裂空刀', '魔刀'],
        'atk_mult': 1.1,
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
        'elemental_staff': 'itembig_150004.png',
        'stellar_sword': 'itembig_150005.png',
        'holy_sword': 'itembig_1010800001.png',
        'bow': 'WeaponBow05 (2).png',
        'axe': 'WeaponAxe06 (2).png',
        'dao': '11849-1.png',
        'hammer': 'WeaponWand02 (2).png',
        'mace': 'WeaponWand04 (2).png',
    },
    'slot': {
        'helmet': 'itembig_1001501011.png',
        'boots': 'itembig_1001601001.png',
        'armor': 'itembig_280201.png',
        'legs': 'itembig_1001901013.png',
        'ring': 'itembig_1001305008.png',
        'necklace': 'itembig_1001101007.png',
        'stellar_necklace': 'itembig_1010300003.png',
        'holy_necklace': 'itembig_1010300001.png',
        'abyss_necklace': 'itembig_1010300002.png',
        'tome': 'itembig_1011600001.png',
        'legendary_tome': 'WhiteKnightBook.png',
    },
    'consumable': {
        'gold': 'itembig_1003000011.png',
        'coins': 'Money (2).png',
        'health_potion': 'itembig_1002300001.png',
        'mana_potion': 'itembig_1002300002.png',
        'other_potion': 'itembig_1003100001.png',
        'food': 'itembig_1002300701.png',
        'book': 'itembig_1011600003.png',
    },
}

# 元素戒指图标映射：戒指附带元素伤害时，根据元素类型替换图标
ELEMENT_RING_ICONS = {
    'fire': '火焰戒指.png',
    'ice': '寒冰戒指.png',
    'lightning': '雷霆戒指.png',
    'poison': '毒戒指.png',
    'shadow': 'itembig_1010300003.png',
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
    ('food', 'consumable', 'food', 'itembig_1002300701.png', None),
    ('book', 'consumable', 'book', 'itembig_1011600003.png', None),
]

# 新增素材专属物品：每个新素材图标对应一件独特物品，直接注册为静态模板。
# 装备类会经 create_item_instance 正常追加词条/套装，并参与商店与掉落池抽取。
NEW_ITEM_TEMPLATES = [
    # ===== 新项链素材 =====
    {
        'id': 'necklace_flame', 'name': '炽焰的项链', 'type': 'equipment',
        'category': 'necklace', 'slot': 'necklace', 'rarity': 'rare',
        'icon': 'itembig_1001101003.png', 'base_price': 300,
        'stats': {'attack': 14, 'max_hp': 60, 'crit_rate': 4},
        'element_dmg': {'fire': 12},
        'description': '炽焰气息流转的项链，能显著增强火焰伤害。',
    },
    {
        'id': 'necklace_moon', 'name': '星月的项链', 'type': 'equipment',
        'category': 'necklace', 'slot': 'necklace', 'rarity': 'rare',
        'icon': 'itembig_1001101004.png', 'base_price': 300,
        'stats': {'max_mp': 45, 'max_hp': 55, 'elem_damage_mult': 8},
        'element_dmg': {'ice': 10},
        'description': '凝聚星月清辉的项链，提升魔力与元素伤害。',
    },
    {
        'id': 'necklace_venom', 'name': '翠影的项链', 'type': 'equipment',
        'category': 'necklace', 'slot': 'necklace', 'rarity': 'uncommon',
        'icon': 'itembig_1001101005.png', 'base_price': 120,
        'stats': {'attack': 8, 'max_hp': 40, 'lifesteal': 3},
        'element_dmg': {'poison': 6},
        'description': '翠绿幽影缠绕的项链，附带毒素伤害与少量吸血。',
    },
    {
        'id': 'necklace_holy', 'name': '圣辉的项链', 'type': 'equipment',
        'category': 'necklace', 'slot': 'necklace', 'rarity': 'epic',
        'icon': 'itembig_1001101006.png', 'base_price': 650,
        'stats': {'max_hp': 120, 'defense': 20, 'hp_regen': 4},
        'element_dmg': {'fire': 12, 'lightning': 10},
        'description': '圣光与雷火交织的项链，提供坚实防护与持续回复。',
    },
    {
        'id': 'necklace_wind', 'name': '灵风的项链', 'type': 'equipment',
        'category': 'necklace', 'slot': 'necklace', 'rarity': 'uncommon',
        'icon': 'itembig_1001101008.png', 'base_price': 120,
        'stats': {'max_mp': 30, 'speed': 4, 'dodge_rate': 3},
        'element_dmg': {'lightning': 6},
        'description': '轻盈如风的项链，提升速度、闪避与雷电伤害。',
    },
    {
        'id': 'necklace_pearl', 'name': '珠光的项链', 'type': 'equipment',
        'category': 'necklace', 'slot': 'necklace', 'rarity': 'epic',
        'icon': 'itembig_1001101009.png', 'base_price': 650,
        'stats': {'max_hp': 110, 'max_mp': 60, 'shield_per_battle': 25},
        'element_dmg': {'ice': 12},
        'description': '温润珠光流转的项链，开战时提供护盾并提升冰霜伤害。',
    },
    # ===== 新戒指素材 =====
    {
        'id': 'ring_jade', 'name': '翠玉的戒指', 'type': 'equipment',
        'category': 'ring', 'slot': 'ring', 'rarity': 'rare',
        'icon': 'itembig_1010021004.png', 'base_price': 300,
        'stats': {'attack': 16, 'defense': 10, 'crit_rate': 4, 'lifesteal': 3},
        'element_dmg': {'poison': 10},
        'description': '镶嵌翠玉的银环，兼具攻击、防御与毒素附魔。',
    },
    # ===== 新头盔素材 =====
    {
        'id': 'helmet_ember', 'name': '赤炎的头盔', 'type': 'equipment',
        'category': 'helmet', 'slot': 'helmet', 'rarity': 'rare',
        'icon': 'itembig_1001501006.png', 'base_price': 300,
        'stats': {'defense': 28, 'max_hp': 70, 'attack': 8, 'crit_rate': 3},
        'element_dmg': {'fire': 10},
        'description': '赤红烈焰纹饰的头盔，攻防兼备并附带火焰伤害。',
    },
    {
        'id': 'helmet_crimson', 'name': '赤金的头盔', 'type': 'equipment',
        'category': 'helmet', 'slot': 'helmet', 'rarity': 'epic',
        'icon': 'itembig_1001501013.png', 'base_price': 650,
        'stats': {'defense': 55, 'max_hp': 140, 'attack': 15, 'crit_rate': 5},
        'element_dmg': {'fire': 16},
        'description': '赤金重铸的骑士头盔，提供高额防御与火焰增伤。',
    },
    {
        'id': 'helmet_frost', 'name': '霜蓝的头盔', 'type': 'equipment',
        'category': 'helmet', 'slot': 'helmet', 'rarity': 'rare',
        'icon': 'itembig_1001503007.png', 'base_price': 300,
        'stats': {'defense': 30, 'max_hp': 80, 'max_mp': 35, 'elem_resist': 8},
        'element_dmg': {'ice': 10},
        'description': '霜蓝寒铁打造的头盔，提升冰霜伤害与元素抗性。',
    },
    {
        'id': 'helmet_plume', 'name': '苍羽的头盔', 'type': 'equipment',
        'category': 'helmet', 'slot': 'helmet', 'rarity': 'epic',
        'icon': 'itembig_1001503011.png', 'base_price': 650,
        'stats': {'defense': 50, 'max_hp': 120, 'speed': 8, 'dodge_rate': 4},
        'element_dmg': {'lightning': 14},
        'description': '饰有苍羽的头盔，轻盈迅捷并强化雷电伤害。',
    },
    {
        'id': 'helmet_star', 'name': '寒星的头盔', 'type': 'equipment',
        'category': 'helmet', 'slot': 'helmet', 'rarity': 'uncommon',
        'icon': 'itembig_1001503013.png', 'base_price': 120,
        'stats': {'defense': 18, 'max_hp': 45, 'max_mp': 20, 'elem_resist': 4},
        'element_dmg': {'ice': 6},
        'description': '寒星点缀的头盔，适合前期提升生存与冰霜伤害。',
    },
    {
        'id': 'helmet_shadow', 'name': '幽影的头盔', 'type': 'equipment',
        'category': 'helmet', 'slot': 'helmet', 'rarity': 'rare',
        'icon': 'itembig_1001505007.png', 'base_price': 300,
        'stats': {'defense': 26, 'max_hp': 60, 'lifesteal': 4, 'dodge_rate': 3},
        'element_dmg': {'shadow': 10},
        'description': '紫黑幽影笼罩的头盔，附带暗影伤害与吸血。',
    },
    {
        'id': 'helmet_amethyst', 'name': '紫金的头盔', 'type': 'equipment',
        'category': 'helmet', 'slot': 'helmet', 'rarity': 'epic',
        'icon': 'itembig_1001505013.png', 'base_price': 650,
        'stats': {'defense': 52, 'max_hp': 130, 'max_mp': 50, 'skill_power_mult': 8},
        'element_dmg': {'shadow': 12, 'poison': 10},
        'description': '紫金雕琢的秘法头盔，强化技能效果与暗影、毒素伤害。',
    },
    {
        'id': 'helmet_sun', 'name': '烈阳的头盔', 'type': 'equipment',
        'category': 'helmet', 'slot': 'helmet', 'rarity': 'legendary',
        'icon': 'itembig_1009600002.png', 'base_price': 1500,
        'stats': {'defense': 95, 'max_hp': 260, 'attack': 30, 'crit_rate': 8, 'crit_damage': 20},
        'element_dmg': {'fire': 25, 'lightning': 15},
        'description': '烈阳铸就的传说头盔，攻防与暴击全面大幅提升。',
    },
    # ===== 新宝箱素材 =====
    {
        'id': 'chest_dragon', 'name': '龙纹宝箱', 'type': 'consumable',
        'category': 'chest', 'rarity': 'rare', 'base_price': 150,
        'icon': 'itembig_1003000014.png',
        'effect': {'gold': (200, 500), 'exp': 40},
        'description': '雕刻龙纹的宝箱，打开后获得 200~500 金币和 40 点经验。',
    },
    # ===== 新结晶素材 =====
    {
        'id': 'crystal_exp', 'name': '紫晶结晶', 'type': 'consumable',
        'category': 'crystal', 'rarity': 'uncommon', 'base_price': 80,
        'icon': 'itembig_1012300010.png',
        'effect': {'exp': 80},
        'description': '蕴含纯粹魔力的紫色结晶，研读后获得 80 点经验值。',
    },
    {
        'id': 'crystal_mana', 'name': '魔力结晶', 'type': 'consumable',
        'category': 'crystal', 'rarity': 'uncommon', 'base_price': 80,
        'icon': 'itembig_1012300103.png',
        'effect': {'restore_mp': 40},
        'description': '清澈湛蓝的魔力结晶，使用后恢复 40 点魔力值。',
    },
    {
        'id': 'crystal_power', 'name': '力量结晶', 'type': 'consumable',
        'category': 'crystal', 'rarity': 'rare', 'base_price': 150,
        'icon': 'itembig_1012300203.png',
        'effect': {'buff_atk': 20, 'buff_duration': 3},
        'description': '炽热橙红的力量结晶，使用后攻击力提升 20%（3 回合）。',
    },
    {
        'id': 'crystal_guard', 'name': '守护结晶', 'type': 'consumable',
        'category': 'crystal', 'rarity': 'rare', 'base_price': 150,
        'icon': 'itembig_1012300303.png',
        'effect': {'buff_def': 20, 'buff_duration': 3},
        'description': '铭刻符文的冰蓝结晶，使用后防御力提升 20%（3 回合）。',
    },
]

# 食物子类型名称池（用于随机选名）
_FOOD_NAMES = {
    'meat': ['烤肉', '肉干', '熏肉', '腊肉', '兽肉'],
    'bread': ['面包', '干粮', '面饼', '馒头', '麦饼'],
    'fruit': ['苹果', '浆果', '蜜桃', '葡萄', '柑橘'],
}


# ===== 职业专属装备配置 =====
# 每个职业一件专属武器 + 一件专属护甲, required_class 限制仅本职业可穿戴。
# stats 为 lambda(基数 b, 层数 f) -> dict, 随稀有度与层数动态缩放。
CLASS_EQUIPMENT_CONFIG = {
    'warrior': {
        'desc': '厚重坚固, 以攻代守。',
        'weapon': {
            'names': ['战神之刃', '铁壁巨剑', '破军重剑'],
            'slot': 'weapon', 'subtype': 'sword', 'category': 'weapon',
            'stats': lambda b, f: {
                'attack': b * 1.1 + f * 2.5,
                'defense': b * 0.35 + f,
                'max_hp': b * 2.2 + f * 5,
            },
            'elem': {'fire': 0.35},
        },
        'armor': {
            'names': ['不屈战甲', '龙鳞重铠', '铁血护甲'],
            'slot': 'armor', 'category': 'armor',
            'stats': lambda b, f: {
                'defense': b * 0.9 + f * 2,
                'max_hp': b * 3.5 + f * 7,
                'attack': b * 0.25 + f * 0.5,
                'thorns': 5 + f * 0.5,
            },
        },
    },
    'mage': {
        'desc': '汇聚魔力, 强化法术。',
        'weapon': {
            'names': ['奥术之杖', '星辉法杖', '虚空权杖'],
            'slot': 'weapon', 'subtype': 'staff', 'category': 'weapon',
            'stats': lambda b, f: {
                'attack': b * 0.85 + f * 2,
                'max_mp': b * 1.8 + f * 4,
                'skill_power_mult': 10 + f * 1.2,
                'elem_damage_mult': 10 + f * 1.0,
            },
            'elem': {'fire': 0.5, 'ice': 0.5, 'lightning': 0.5, 'poison': 0.5},
        },
        'armor': {
            'names': ['星辉法袍', '秘法长袍', '奥术法衣'],
            'slot': 'armor', 'category': 'armor',
            'stats': lambda b, f: {
                'defense': b * 0.5 + f,
                'max_hp': b * 1.8 + f * 3,
                'max_mp': b * 2.0 + f * 4,
                'skill_power_mult': 8 + f * 0.8,
            },
        },
    },
    'archer': {
        'desc': '轻盈迅捷, 致命精准。',
        'weapon': {
            'names': ['逐风长弓', '流星猎弓', '苍穹之弓'],
            'slot': 'weapon', 'subtype': 'bow', 'category': 'weapon',
            'stats': lambda b, f: {
                'attack': b * 0.95 + f * 2.2,
                'speed': 3 + f * 0.4,
                'crit_rate': 8 + f * 0.8,
                'crit_damage': 15 + f * 1.2,
            },
            'elem': {'lightning': 0.3},
        },
        'armor': {
            'names': ['疾风皮甲', '夜影轻甲', '游侠战衣'],
            'slot': 'armor', 'category': 'armor',
            'stats': lambda b, f: {
                'defense': b * 0.55 + f,
                'max_hp': b * 1.8 + f * 3,
                'speed': 3 + f * 0.5,
                'dodge_rate': 4 + f * 0.4,
            },
        },
    },
    'priest': {
        'desc': '圣光庇护, 回复与防护兼备。',
        'weapon': {
            'names': ['圣光权杖', '晨星法杖', '祈愿神杖'],
            'slot': 'weapon', 'subtype': 'mace', 'category': 'weapon',
            'stats': lambda b, f: {
                'attack': b * 0.8 + f * 1.8,
                'max_mp': b * 1.6 + f * 3.5,
                'max_hp': b * 1.4 + f * 3,
                'hp_regen': 3 + f * 0.4,
            },
            'elem': {},
        },
        'armor': {
            'names': ['圣洁祭袍', '恩典长袍', '守护圣衣'],
            'slot': 'armor', 'category': 'armor',
            'stats': lambda b, f: {
                'defense': b * 0.6 + f * 1.2,
                'max_hp': b * 2.4 + f * 4,
                'max_mp': b * 1.6 + f * 3,
                'shield_per_battle': 20 + f * 4,
            },
        },
    },
    'necromancer': {
        'desc': '操纵暗影, 汲取生命并腐蚀敌人。',
        'weapon': {
            'names': ['噬魂匕首', '亡语短刃', '冥河之刺'],
            'slot': 'weapon', 'subtype': 'dagger', 'category': 'weapon',
            'stats': lambda b, f: {
                'attack': b * 0.95 + f * 2.2,
                'lifesteal': 6 + f * 0.5,
                'crit_rate': 5 + f * 0.5,
                'max_mp': b * 1.0 + f * 2,
            },
            'elem': {'shadow': 0.5},
        },
        'armor': {
            'names': ['亡魂法袍', '幽冥长袍', '腐朽祭衣'],
            'slot': 'armor', 'category': 'armor',
            'stats': lambda b, f: {
                'defense': b * 0.55 + f,
                'max_hp': b * 2.0 + f * 3.5,
                'max_mp': b * 1.4 + f * 2.5,
                'lifesteal': 4 + f * 0.35,
            },
            'elem': {'shadow': 0.2},
        },
    },
    'assassin': {
        'desc': '迅捷致命, 暴击与闪避兼备。',
        'weapon': {
            'names': ['影袭之刃', '无声短刃', '夜枭刺刃'],
            'slot': 'weapon', 'subtype': 'dagger', 'category': 'weapon',
            'stats': lambda b, f: {
                'attack': b * 0.95 + f * 2.2,
                'speed': 3 + f * 0.4,
                'crit_rate': 8 + f * 0.8,
                'crit_damage': 12 + f * 1.0,
            },
            'elem': {'poison': 0.35},
        },
        'armor': {
            'names': ['夜行轻甲', '影舞皮甲', '暗影战衣'],
            'slot': 'armor', 'category': 'armor',
            'stats': lambda b, f: {
                'defense': b * 0.55 + f,
                'max_hp': b * 1.9 + f * 3,
                'speed': 3 + f * 0.5,
                'dodge_rate': 5 + f * 0.5,
            },
        },
    },
}


def _roll_class_rarity(floor):
    """职业专属装备稀有度: 略偏向高品质, 随层数提升。"""
    roll = random.random()
    floor_bonus = min(0.15, floor * 0.01)
    if roll < 0.30 - floor_bonus * 0.5:
        return 'common'
    if roll < 0.60 - floor_bonus * 0.3:
        return 'uncommon'
    if roll < 0.85:
        return 'rare'
    if roll < 0.97:
        return 'epic'
    return 'legendary'


def generate_class_equipment(class_key, floor=1, rarity=None, slot=None):
    """生成指定职业的专属装备(武器/护甲), 返回独立物品实例; 未知职业返回 None。"""
    config = CLASS_EQUIPMENT_CONFIG.get(class_key)
    if not config:
        return None
    if slot not in ('weapon', 'armor'):
        slot = random.choice(['weapon', 'armor'])
    if rarity is None:
        rarity = _roll_class_rarity(floor)
    kind = config[slot]
    base = {'common': 8, 'uncommon': 15, 'rare': 26, 'epic': 44, 'legendary': 70}.get(rarity, 8)
    stats = {k: max(1, int(v)) for k, v in kind['stats'](base, floor).items()}
    name = random.choice(kind['names'])
    class_name = get_class_display_names([class_key])[0]

    if slot == 'weapon':
        subtype = kind.get('subtype')
        icon = FIXED_EQUIPMENT_ICONS['weapon'].get(subtype, FIXED_EQUIPMENT_ICONS['weapon']['sword'])
    else:
        subtype = None
        icon = FIXED_EQUIPMENT_ICONS['slot']['armor']

    elem_dmg = {}
    elem_desc_parts = []
    for elem, ratio in (kind.get('elem') or {}).items():
        val = max(2, int((base + floor * 2) * ratio))
        elem_dmg[elem] = val
        elem_desc_parts.append(f"{_ELEMENT_NAMES_MAP.get(elem, elem)}+{val}")

    desc = f"【{class_name}专属】{config['desc']}"
    if elem_desc_parts:
        desc += f" 附带{'、'.join(elem_desc_parts)}元素伤害。"

    item = {
        'id': f"class_{class_key}_{slot}_{floor}_{random.randint(1000, 9999)}",
        'name': name, 'type': 'equipment', 'category': kind.get('category', slot),
        'rarity': rarity, 'slot': kind.get('slot', slot),
        'required_class': class_key,
        'description': desc, 'stats': stats,
        'icon': icon, 'icon_type': 'image',
    }
    if elem_dmg:
        item['element_dmg'] = elem_dmg
        item['element_desc'] = "、".join(elem_desc_parts)
    if subtype:
        item['weapon_subtype'] = subtype
        item['weapon_subtype_name'] = _SUBTYPE_NAME_MAP.get(subtype, '武器')
    buy_price = int((30 + floor * 12) * EQUIP_RARITY_PRICE_MULT.get(rarity, 1.0) * 1.4)
    _apply_buy_sell_price(item, buy_price)
    return instantiate_item_dict(item, preferred_element=CLASS_ELEMENT_PREFERENCE.get(class_key))


# ===== 初始装备配置 =====
# 开局按职业发放固定属性、普通品质的初始武器与护甲, 不再从随机物品池抽取。
STARTER_EQUIPMENT_CONFIG = {
    'warrior': {
        'weapon': {'name': '新兵长剑', 'subtype': 'sword', 'stats': {'attack': 6, 'defense': 2},
                   'desc': '战士的入门长剑，坚实可靠。'},
        'armor': {'name': '新兵皮甲', 'stats': {'defense': 4, 'max_hp': 15},
                  'desc': '战士的入门护甲，提供基础的防护。'},
    },
    'mage': {
        'weapon': {'name': '学徒法杖', 'subtype': 'staff', 'stats': {'attack': 4, 'max_mp': 15},
                   'desc': '法师的入门法杖，引导微弱的魔力。'},
        'armor': {'name': '学徒法袍', 'stats': {'defense': 2, 'max_mp': 12, 'max_hp': 8},
                  'desc': '法师的入门法袍，轻便且蕴含微弱魔力。'},
    },
    'archer': {
        'weapon': {'name': '猎人长弓', 'subtype': 'bow', 'stats': {'attack': 5, 'speed': 2},
                   'desc': '弓箭手的入门长弓，轻巧顺手。'},
        'armor': {'name': '轻便皮甲', 'stats': {'defense': 3, 'speed': 1},
                  'desc': '弓箭手的入门皮甲，轻便灵活。'},
    },
    'priest': {
        'weapon': {'name': '见习权杖', 'subtype': 'mace', 'stats': {'attack': 3, 'max_mp': 12, 'defense': 1},
                   'desc': '牧师的入门权杖，蕴含微弱的圣光。'},
        'armor': {'name': '见习祭袍', 'stats': {'defense': 3, 'max_hp': 12, 'max_mp': 8},
                  'desc': '牧师的入门祭袍，给予温和的庇护。'},
    },
    'necromancer': {
        'weapon': {'name': '亡语匕首', 'subtype': 'dagger', 'stats': {'attack': 5, 'lifesteal': 2},
                   'element_dmg': {'shadow': 2},
                   'desc': '死灵法师的入门匕首，缠绕着微弱的暗影之力。'},
        'armor': {'name': '暗纹法袍', 'stats': {'defense': 2, 'max_hp': 10, 'max_mp': 8},
                  'desc': '死灵法师的入门法袍，织有暗淡的纹路。'},
    },
    'assassin': {
        'weapon': {'name': '影刃', 'subtype': 'dagger', 'stats': {'attack': 6, 'speed': 2, 'crit_rate': 3},
                   'desc': '刺客的入门短刃，轻巧而致命。'},
        'armor': {'name': '夜行皮甲', 'stats': {'defense': 3, 'speed': 1, 'dodge_rate': 2},
                  'desc': '刺客的入门皮甲，便于隐匿身形。'},
    },
}


def generate_starter_equipment(class_key):
    """生成指定职业的初始装备(固定普通品质的武器与护甲), 未知职业回退战士。"""
    config = STARTER_EQUIPMENT_CONFIG.get(class_key) or STARTER_EQUIPMENT_CONFIG['warrior']
    result = []
    for slot in ('weapon', 'armor'):
        cfg = config.get(slot)
        if not cfg:
            continue
        stats = {k: int(v) for k, v in cfg.get('stats', {}).items() if v}
        if slot == 'weapon':
            subtype = cfg.get('subtype', 'sword')
            icon = FIXED_EQUIPMENT_ICONS['weapon'].get(subtype, FIXED_EQUIPMENT_ICONS['weapon']['sword'])
            item = {
                'id': f'starter_{class_key}_weapon',
                'name': cfg['name'], 'type': 'equipment', 'category': 'weapon',
                'rarity': 'common', 'slot': 'weapon',
                'description': cfg.get('desc', ''), 'stats': stats,
                'icon': icon, 'icon_type': 'image',
                'weapon_subtype': subtype,
                'weapon_subtype_name': _SUBTYPE_NAME_MAP.get(subtype, '武器'),
                'affixes': [],
            }
        else:
            item = {
                'id': f'starter_{class_key}_armor',
                'name': cfg['name'], 'type': 'equipment', 'category': 'armor',
                'rarity': 'common', 'slot': 'armor',
                'description': cfg.get('desc', ''), 'stats': stats,
                'icon': FIXED_EQUIPMENT_ICONS['slot']['armor'], 'icon_type': 'image',
                'affixes': [],
            }
        # 初始装备可附带固定元素伤害(如死灵法师初始武器附带暗影伤害)
        elem_dmg = cfg.get('element_dmg')
        if elem_dmg:
            item['element_dmg'] = dict(elem_dmg)
            item['element_desc'] = "、".join(
                f"{_ELEMENT_NAMES_MAP.get(k, k)}+{v}" for k, v in elem_dmg.items())
        item['quantity'] = 1
        _apply_buy_sell_price(item, 30)
        result.append(copy.deepcopy(item))
    return result


def generate_starter_consumables():
    """开局固定发放的普通品质药水: 治疗药水x3、魔力药水x2(避免随机稀有度)。"""
    hp = {
        'id': 'starter_health_potion', 'name': '治疗药水', 'type': 'consumable', 'category': 'potion',
        'rarity': 'common', 'description': '使用后恢复 20 点生命值。',
        'effect': {'heal': 20},
        'icon': FIXED_EQUIPMENT_ICONS['consumable']['health_potion'], 'icon_type': 'image',
        'quantity': 3, 'affixes': [],
    }
    mp = {
        'id': 'starter_mana_potion', 'name': '魔力药水', 'type': 'consumable', 'category': 'potion',
        'rarity': 'common', 'description': '使用后恢复 15 点魔法值。',
        'effect': {'restore_mp': 15},
        'icon': FIXED_EQUIPMENT_ICONS['consumable']['mana_potion'], 'icon_type': 'image',
        'quantity': 2, 'affixes': [],
    }
    _apply_buy_sell_price(hp, 25)
    _apply_buy_sell_price(mp, 25)
    return hp, mp


def _generate_equipment(item_id, slot, icon_name, subtype=None):
    """生成装备类物品。slot: weapon/armor/helmet/boots/ring/necklace。subtype: 武器或饰品子类型。"""
    rarity = roll_rarity()
    base_stat = {'common': 5, 'uncommon': 12, 'rare': 25, 'epic': 50, 'legendary': 100}[rarity]
    stat_multiplier = {'common': 0.8, 'uncommon': 0.9, 'rare': 1.0, 'epic': 1.1, 'legendary': 1.2}.get(rarity, 1.0)
    stats = {}

    if slot == 'weapon':
        weapon_info = WEAPON_SUBTYPE_INFO.get(subtype, {})
        adj = _get_adjective('weapon', subtype, rarity=rarity)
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
        if subtype == 'staff' or subtype == 'mace':
            desc = f"一根{ITEM_RARITY[rarity]['name']}的法杖，蕴含着魔力。"
        elif subtype == 'bow':
            desc = f"一把{ITEM_RARITY[rarity]['name']}的长弓，弦如满月。"
        elif subtype == 'dagger':
            desc = f"一把{ITEM_RARITY[rarity]['name']}的匕首，轻巧锋利。"
        elif subtype in ('axe', 'hammer'):
            desc = f"一柄{ITEM_RARITY[rarity]['name']}的重武器，势大力沉。"
        elif subtype == 'dao':
            desc = f"一把{ITEM_RARITY[rarity]['name']}的长刀，寒光凛冽。"
        else:
            desc = f"一把{ITEM_RARITY[rarity]['name']}的武器，寒光凛凛。"
        display_icon = fixed_icon
        category = 'weapon'
        weapon_subtype_name = _SUBTYPE_NAME_MAP.get(subtype, '武器')

    elif slot in ('armor', 'helmet', 'boots', 'legs'):
        actual_slot = subtype if subtype in ('armor', 'helmet', 'boots', 'legs') else slot
        slot = actual_slot
        adj = _get_adjective(slot, rarity=rarity)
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
        adj = _get_adjective(slot, rarity=rarity)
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
    elif slot == 'tome':
        tome_pool = BOSS_TOME_NAMES
        name = random.choice(tome_pool)
        stats['attack'] = max(5, int(base_stat * 0.6 * stat_multiplier))
        stats['max_mp'] = max(5, int(base_stat * 1.2 * stat_multiplier))
        stats['max_hp'] = max(5, int(base_stat * 0.8 * stat_multiplier))
        stats['defense'] = max(2, int(base_stat * 0.3 * stat_multiplier))
        display_icon = FIXED_EQUIPMENT_ICONS['slot'].get('tome', icon_name)
        category = 'tome'
        slot = 'weapon'
        desc = f"法典装备。蕴含着元素的力量。"
    else:
        adj = _get_adjective(slot, rarity=rarity)
        name = f"{adj}装备"
        stats['defense'] = int(base_stat * stat_multiplier)
        display_icon = icon_name
        category = slot
        desc = f"一件装备。"

    buy_price = int(base_stat * 10 * stat_multiplier)
    result = {
        'id': item_id, 'name': name, 'type': 'equipment', 'category': category,
        'rarity': rarity, 'slot': slot, 'description': desc, 'stats': stats,
        'icon': display_icon, 'icon_type': 'image',
    }
    _apply_buy_sell_price(result, buy_price)
    # 武器和饰品有概率附带元素伤害；法典必定附带全元素伤害
    rarity_elem_chance = {'common': 0.15, 'uncommon': 0.25, 'rare': 0.40, 'epic': 0.60, 'legendary': 0.85}
    if category == 'tome':
        elem_types = list(_ELEMENT_NAMES_MAP.keys())
        elem_dmg = {}
        elem_desc_parts = []
        elem_base = max(3, int(base_stat * stat_multiplier * 0.4))
        for et in elem_types:
            val = max(2, int(elem_base * random.uniform(0.8, 1.1)))
            elem_dmg[et] = val
            elem_desc_parts.append(f"{_ELEMENT_NAMES_MAP[et]}+{val}")
        result['element_dmg'] = elem_dmg
        result['element_desc'] = "、".join(elem_desc_parts)
        desc = f"法典装备。附带{'、'.join(elem_desc_parts)}元素伤害。"
        result['description'] = desc
        buy_price = int(buy_price * 1.8)
        _apply_buy_sell_price(result, buy_price)
        result['is_tome'] = True
    elif slot in ('weapon', 'ring', 'necklace') and random.random() < rarity_elem_chance.get(rarity, 0.15):
        elem_types = list(_ELEMENT_NAMES_MAP.keys())
        elem_count = 1 if rarity in ('common', 'uncommon') else (2 if rarity == 'rare' else random.randint(2, 3))
        chosen = random.sample(elem_types, min(elem_count, len(elem_types)))
        elem_dmg = {}
        elem_names = _ELEMENT_NAMES_MAP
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
        _apply_buy_sell_price(result, buy_price)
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
        result['accessory_subtype_name'] = {'ring': '戒指', 'necklace': '项链'}.get(subtype, '饰品')
    return result


def _generate_consumable(item_id, category, icon_name, subtype=None):
    """生成消耗品。category: potion/gold/food/book。"""
    rarity = roll_rarity()
    rarity_mult = CONSUMABLE_RARITY_EFFECT_MULT[rarity]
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
        display_icon = FIXED_EQUIPMENT_ICONS['consumable'].get('food', icon_name)
    elif category == 'book':
        name = random.choice(["技能书", "古卷", "魔法书", "秘典"])
        effect['exp'] = int(50 * rarity_mult)
        desc = f"研读后获得 {effect['exp']} 点经验值。"
        display_icon = FIXED_EQUIPMENT_ICONS['consumable'].get('book', icon_name)
    else:
        name = "未知物品"
        display_icon = icon_name
        desc = "效果未知。"

    base_price = 50
    if category == 'food':
        base_price = 20
    elif category == 'book':
        base_price = 80
    elif category == 'potion':
        base_price = 30
    item = {
        'id': item_id, 'name': name, 'type': 'consumable', 'category': category,
        'rarity': rarity, 'description': desc, 'effect': effect,
        'icon': display_icon, 'icon_type': 'image',
    }
    _apply_buy_sell_price(item, base_price)
    return item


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
    _BOSS_WEAPON_SUBTYPES = {'elemental_staff', 'stellar_sword', 'holy_sword'}
    for subtype, icon_file in FIXED_EQUIPMENT_ICONS['weapon'].items():
        if subtype in _BOSS_WEAPON_SUBTYPES:
            continue  # BOSS专属武器，不在通用物品池中生成
        if os.path.exists(os.path.join(items_dir, icon_file)):
            item_id = f"weapon_{subtype}"
            if item_id not in ITEMS:
                ITEMS[item_id] = _generate_equipment(item_id, 'weapon', icon_file, subtype=subtype)
                new_count += 1

    # 防具槽位：每个槽位对应一个固定图标，生成多个变体
    # 特殊子类型（BOSS专属或独立生成器生成）跳过，不在通用池中生成
    _SPECIAL_SLOTS = {'stellar_necklace', 'holy_necklace', 'abyss_necklace', 'legendary_tome'}  # BOSS专属/独立生成器生成，不在通用池中
    for slot, icon_file in FIXED_EQUIPMENT_ICONS['slot'].items():
        if slot in ('ring', 'necklace'):
            continue  # 饰品单独处理
        if slot in _SPECIAL_SLOTS:
            continue  # BOSS专属/独立生成器生成，不在通用物品池中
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

    # 3. 新增素材专属物品：按静态模板注册（每件使用独立新图标）
    for tpl in NEW_ITEM_TEMPLATES:
        item_id = tpl['id']
        if item_id in ITEMS:
            continue
        icon_file = tpl.get('icon')
        if icon_file and not os.path.exists(os.path.join(items_dir, icon_file)):
            continue
        item = copy.deepcopy(tpl)
        base_price = item.pop('base_price', 100)
        item['icon_type'] = 'image'
        if item.get('type') == 'equipment':
            elem_dmg = item.get('element_dmg') or {}
            if elem_dmg:
                item['element_desc'] = "、".join(
                    f"{_ELEMENT_NAMES_MAP.get(k, k)}+{v}" for k, v in elem_dmg.items())
            slot = item.get('slot')
            if slot in ('ring', 'necklace'):
                item['accessory_subtype'] = slot
                item['accessory_subtype_name'] = '戒指' if slot == 'ring' else '项链'
        _apply_buy_sell_price(item, base_price)
        ITEMS[item_id] = item
        new_count += 1

    if new_count > 0:
        print(f"[物品系统] 自动发现 {new_count} 个物品")

# 启动时执行自动生成
discover_items()

