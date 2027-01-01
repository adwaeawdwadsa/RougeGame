import random
import os
import copy
import relics

ITEM_TYPES = {
    'consumable': '消耗品',
    'equipment': '装备',
    'material': '材料',
}

ITEM_RARITY = {
    'common': {'name': '普通', 'color': (255, 255, 255), 'drop_rate': 0.6},
    'uncommon': {'name': '优秀', 'color': (100, 255, 100), 'drop_rate': 0.25},
    'rare': {'name': '稀有', 'color': (100, 150, 255), 'drop_rate': 0.1},
    'epic': {'name': '史诗', 'color': (160, 100, 255), 'drop_rate': 0.04},
    'legendary': {'name': '传说', 'color': (255, 200, 100), 'drop_rate': 0.01},
    'divine': {'name': '神品', 'color': (255, 60, 60), 'drop_rate': 0.0},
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

def _finalize_item_instance(inst, preferred_element=None):
    """物品实例统一收尾：词条Roll、套装分配、图标适配、神品被动补齐。

    create_item_instance / instantiate_item_dict 共用，避免两套生成路径
    逻辑漂移（旧版任一路径漏改都会导致词条/套装/图标表现不一致）。
    """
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
    adapt_equipment_icon(inst)
    ensure_divine_passive(inst)
    return inst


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
    return _finalize_item_instance(inst, preferred_element=preferred_element)

# 非神品装备分解为神铸精粹的基础数量(随稀有度提升, 另加楼层加成)
DISMANTLE_ESSENCE_BY_RARITY = {
    'common': 1,
    'uncommon': 2,
    'rare': 4,
    'epic': 8,
    'legendary': 16,
}


def get_dismantle_essence(item):
    """返回装备分解可得的神铸精粹数量; 神品/非装备返回 0。"""
    if not isinstance(item, dict) or item.get('type') != 'equipment':
        return 0
    rarity = item.get('rarity', 'common')
    if rarity == 'divine':
        return 0
    base = DISMANTLE_ESSENCE_BY_RARITY.get(rarity, 1)
    floor = int(item.get('floor', 0) or item.get('drop_floor', 0) or 0)
    if floor <= 0:
        price = int(item.get('buy_price', 0) or 0)
        floor = min(30, max(1, price // 250))
    bonus = min(4, max(0, floor // 8))
    return base + bonus


def add_item_instance_to_inventory(player, item):
    """把已创建的物品实例放入背包。

    非装备类(材料/消耗品/图纸等)按 id 与背包中同类条目合并数量, 实现同类堆叠;
    装备保留独立实例(词条/强化不同), 始终新增条目。
    """
    if player is None or not isinstance(item, dict):
        return None
    inv = getattr(player, 'inventory', None)
    if inv is None:
        inv = []
        player.inventory = inv
    item_id = item.get('id')
    qty = int(item.get('quantity', 1) or 1)
    if item.get('type') != 'equipment' and item_id:
        for existing in inv:
            if (existing.get('type') != 'equipment'
                    and existing.get('id') == item_id):
                existing['quantity'] = int(existing.get('quantity', 1) or 1) + qty
                return existing
    inv.append(item)
    return item


def merge_inventory_stacks(player):
    """合并背包中重复的可堆叠物品(旧存档/历史掉落产生的同名材料多堆)。

    返回被合并掉的重复条目数。
    """
    inv = getattr(player, 'inventory', None)
    if not inv:
        return 0
    seen = {}
    kept = []
    removed = 0
    for it in inv:
        if isinstance(it, dict) and it.get('type') != 'equipment' and it.get('id'):
            first = seen.get(it['id'])
            if first is not None:
                first['quantity'] = int(first.get('quantity', 1) or 1) + int(it.get('quantity', 1) or 1)
                removed += 1
                continue
            seen[it['id']] = it
        kept.append(it)
    if removed:
        inv[:] = kept
    return removed


def add_item_to_inventory(player, item_id, quantity=1):
    """向背包添加物品; 可堆叠物品自动合并到已有条目。"""
    if quantity <= 0:
        return None
    inst = create_item_instance(item_id, quantity=quantity)
    if inst:
        return add_item_instance_to_inventory(player, inst)
    return None


def dismantle_item(player, item):
    """分解背包中的非神品装备为神铸精粹, 返回 (success, essence, message)。"""
    if not isinstance(item, dict) or item.get('type') != 'equipment':
        return False, 0, "只能分解装备"
    essence = get_dismantle_essence(item)
    if essence <= 0:
        return False, 0, "神品装备无法分解"
    if item not in getattr(player, 'inventory', []):
        return False, 0, "只能分解背包中的装备"
    player.inventory.remove(item)
    add_item_to_inventory(player, 'forge_essence', essence)
    return True, essence, f"分解了 {item.get('name', '装备')}，获得 神铸精粹 x{essence}"


def instantiate_item_dict(item_dict, preferred_element=None):
    """把动态生成的完整物品字典转为独立实例(不注册进全局 ITEMS)。

    动态物品(BOSS装备/法典/合成品)此前会注册进全局 ITEMS,导致:
    全局表只增不减、4位随机ID可能覆盖碰撞、BOSS物品泄漏进普通掉落池。
    现统一返回深拷贝实例,ITEMS 始终只含静态模板。
    preferred_element: 职业偏好元素(如死灵法师 'shadow'), 提高对应元素词条权重。
    """
    inst = copy.deepcopy(item_dict)
    inst.setdefault('quantity', 1)
    return _finalize_item_instance(inst, preferred_element=preferred_element)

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


def roll_rarity(bonus=0.0):
    """根据掉落率随机选择稀有度；bonus 为正向稀有度偏移(地区/特殊加成)。"""
    roll = min(0.999999, random.random() + max(0.0, bonus))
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
    items_by_rarity = [item_id for item_id, item_data in ITEMS.items()
                       if item_data['rarity'] == rarity and item_data.get('type') != 'material']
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
        # 锻造材料不进入商店/随机物品池, 仅通过分解装备获得
        if not item_type and item_data.get('type') == 'material':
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
        return ['potion', 'food', 'book', 'crystal', 'scroll', 'relic', 'chest']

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
        adapt_equipment_icon(item)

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
        'icon': icon, 'icon_type': icon_type, 'icon_locked': True,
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


def drop_random_item(floor=1, player_class=None, is_elite=False,
                     drop_mult=1.0, element_bias=None, rarity_bonus=0.0):
    """战斗后随机掉落物品（小怪/精英掉落）

    player_class 传入时:
    - 更高概率掉落该职业专属装备;
    - 普通掉落优先偏向当前职业可穿戴的装备(护甲/饰品通用, 武器限本职业);
    - 非法师系职业不再掉落无法使用的法典;
    - 最终结果保证为当前职业可用物品(兜底替换不可用装备)。

    is_elite=True 时(精英怪掉落): 提高掉率与职业专属装备概率。
    drop_mult/element_bias/rarity_bonus: 地区效果(掉率倍率/元素偏好/稀有度偏移)。
    """
    # 放缓掉率成长：延长资源紧张期，避免中期掉落饱和
    drop_chance = 0.25 + floor * 0.03
    if is_elite:
        drop_chance += 0.35
    drop_chance *= max(0.1, float(drop_mult or 1.0))
    drop_chance = min(1.0 if is_elite else 0.85, drop_chance)

    if random.random() > drop_chance:
        return None

    preferred = element_bias or CLASS_ELEMENT_PREFERENCE.get(player_class)

    # 职业专属装备掉落(随层数小幅提升, 普通上限 32%; 精英额外 +12%, 上限 45%)
    if player_class:
        class_chance = min(0.32, 0.12 + floor * 0.008)
        if is_elite:
            class_chance = min(0.45, class_chance + 0.12)
        if random.random() < class_chance:
            class_item = generate_class_equipment(player_class, floor, preferred_element=preferred)
            if class_item:
                return class_item

    # 法典仅施法职业掉落, 避免战士/弓箭手/刺客等拿到无法装备的法典
    if not player_class or player_class in TOME_ALLOWED_CLASSES:
        tome_chance = min(0.16, 0.06 + floor * 0.01)
        if random.random() < tome_chance:
            tome_item = generate_tome_item(floor)
            if tome_item:
                return tome_item

    rarity = roll_rarity(rarity_bonus)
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
        'shadow': 'itembig_1001305013.png',
    },
    'necklace': {
        'fire': 'itembig_1010300002.png',
        'ice': '冰属性项链.png',
        'lightning': '雷属性项链.png',
        'poison': '毒属性项链.png',
        'shadow': 'itembig_1010300002.png',
    },
}

# ============== 仙侠素材饰品/靴子图标池（80/120px 透明底 PNG，来自 items 目录同名文件） ==============
# 戒指/项链按配色分组供元素与稀有度选图；靴子按稀有度取图
_RING_ICON_FAMILY_RED = ['10570-1.png', '10576-1.png', '10592-1.png', '10578-1.png', '10582-1.png', '10598-1.png',
                         '10616-1.png', '10636-1.png', '10650-1.png', '10594-1.png', '10680-1.png', '10682-1.png',
                         '10684-1.png', '10686-1.png']
_RING_ICON_FAMILY_BLUE = ['10564-1.png', '10566-1.png', '10568-1.png', '10580-1.png', '10596-1.png',
                          '10606-1.png', '10640-1.png', '10698-1.png']
_RING_ICON_FAMILY_PURPLE = ['10610-1.png', '10652-1.png', '10590-1.png', '10660-1.png', '10670-1.png',
                            '10644-1.png', '10646-1.png', '10600-1.png', '10636-1.png', '10650-1.png']
_NECKLACE_ICON_FAMILY_RED = ['10574-1.png', '7252-1.png', '7254-1.png', '10664-1.png']
_NECKLACE_ICON_FAMILY_BLUE = ['10658-1.png', '10666-1.png', '10608-1.png', '10612-1.png',
                              '10602-1.png', '10648-1.png', '10654-1.png', '10656-1.png']
_NECKLACE_ICON_FAMILY_PURPLE = ['10668-1.png']
# 靴子图标池：10572 棕色皮靴 + 两双金甲战靴；10704/10706/10709/10711 为圣诞礼盒与圣诞袜，不适用
_BOOTS_ICON_POOL = ['10572-1.png', 'equip_106106.png', 'equip_110106.png']

# ============== 饰品素材类型权威分类：确保戒指/项链图标与装备槽位一致 ==============
RING_ICON_ASSETS = frozenset(
    [f'itembig_1001301{i:03d}.png' for i in range(1, 14)] +
    [f'itembig_1001303{i:03d}.png' for i in range(1, 14)] +
    [f'itembig_1001305{i:03d}.png' for i in range(1, 14)] +
    [f'itembig_101213{i:04d}.png' for i in range(1, 5)] +
    [f'itembig_101221{i:04d}.png' for i in range(1, 5)] +
    ['itembig_1010021004.png', '10576-1.png',
     '寒冰戒指.png', '毒戒指.png', '火焰戒指.png', '雷霆戒指.png',
     'equip_289003.png', 'equip_289007.png', 'equip_289008.png',
     'equip_289011.png', 'equip_289012.png'] +
    # 仙侠素材戒指（_ICON_FAMILIES['ring'] 三配色）
    _RING_ICON_FAMILY_RED + _RING_ICON_FAMILY_BLUE + _RING_ICON_FAMILY_PURPLE
)
NECKLACE_ICON_ASSETS = frozenset(
    [f'itembig_1001101{i:03d}.png' for i in range(1, 14)] +
    [f'itembig_1001103{i:03d}.png' for i in range(1, 14)] +
    [f'itembig_1001105{i:03d}.png' for i in range(1, 14)] +
    ['itembig_1010300001.png', 'itembig_1010300002.png', 'itembig_1010300003.png',
     '10666-1.png', '冰属性项链.png', '毒属性项链.png', '雷属性项链.png',
     'equip_189006.png', 'equip_189106.png', 'equip_189110.png', 'equip_289002.png'] +
    # 仙侠素材项链（_ICON_FAMILIES['necklace'] 三配色）
    _NECKLACE_ICON_FAMILY_RED + _NECKLACE_ICON_FAMILY_BLUE + _NECKLACE_ICON_FAMILY_PURPLE
)


def get_accessory_icon_kind(icon):
    """返回饰品素材图标对应的真实类型：'ring' / 'necklace' / None。"""
    if not icon:
        return None
    if icon in RING_ICON_ASSETS:
        return 'ring'
    if icon in NECKLACE_ICON_ASSETS:
        return 'necklace'
    return None


def resolve_equipment_slot(item):
    """解析装备实际槽位；兼容旧数据中笼统的 slot='accessory'。

    对 slot='accessory' 的旧装备，按 accessory_subtype -> 名称语义 -> 图标素材类型推断，
    避免项链素材被错误装备到戒指槽。
    """
    if not isinstance(item, dict):
        return None
    slot = item.get('slot')
    if slot and slot != 'accessory':
        return slot
    sub = item.get('accessory_subtype')
    if sub in ('ring', 'necklace'):
        return sub
    name = str(item.get('name', ''))
    if any(k in name for k in ('项链', '吊坠', '之链', '圣符')):
        return 'necklace'
    if any(k in name for k in ('戒指', '指环', '之心')):
        return 'ring'
    kind = get_accessory_icon_kind(item.get('icon'))
    if kind:
        return kind
    return 'ring'


def normalize_equipment_slot(item):
    """规范化装备槽位与饰品子类型字段（修正旧数据/历史生成中的 accessory 笼统槽位）。"""
    if not isinstance(item, dict) or item.get('type') != 'equipment':
        return item
    slot = item.get('slot')
    if slot == 'accessory' or (not slot and item.get('category') == 'accessory'):
        actual = resolve_equipment_slot(item)
        item['slot'] = actual
        item['category'] = actual
        slot = actual
    if slot in ('ring', 'necklace'):
        item['accessory_subtype'] = slot
        item['accessory_subtype_name'] = '戒指' if slot == 'ring' else '项链'
    return item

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
        'id': item_id, 'name': name, 'type': 'equipment', 'category': slot,
        'rarity': rarity, 'slot': slot,
        'accessory_subtype': slot, 'accessory_subtype_name': '戒指' if slot == 'ring' else '项链',
        'description': f"{ELEMENT_ACCESSORY_SETS[elem_type]}饰品。主元素伤害极高，可与套装其他部件共鸣。",
        'stats': base_stats, 'element_dmg': elem_dmg, 'element_desc': "、".join(elem_desc_parts),
        'icon': icon, 'icon_type': icon_type, 'icon_locked': True,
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
        'icon': icon, 'icon_type': icon_type, 'icon_locked': True,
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
BOSS_FOOD_ICON = 'food_dishes/food_dish_007.png'
DEFAULT_FOOD_ICON = 'food_pool/food_pool_1006181.png'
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
    'axe': '星锤',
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

        item = {
            'id': item_id, 'name': name, 'type': 'equipment', 'category': equip_type,
            'rarity': rarity, 'slot': slot,
            'description': f"BOSS专属装备。附带{'、'.join(elem_desc_parts)}元素伤害。",
            'stats': stats, 'element_dmg': elem_dmg, 'element_desc': "、".join(elem_desc_parts),
            'icon': icon, 'icon_type': icon_type, 'icon_locked': True,
        }
        _apply_buy_sell_price(item, buy_price)

        if slot == 'weapon' and subtype:
            item['weapon_subtype'] = subtype
            item['weapon_subtype_name'] = _SUBTYPE_NAME_MAP.get(subtype, subtype)
            if subtype == 'dagger':
                item['icon'] = get_dagger_icon(item)
        if slot in ('ring', 'necklace'):
            item['category'] = slot
            item['accessory_subtype'] = slot
            item['accessory_subtype_name'] = '戒指' if slot == 'ring' else '项链'
        if slot in SLOT_RARITY_ICONS:
            item['icon'] = get_slot_rarity_icon(slot, rarity)

        if equip_type == 'tome':
            item['is_tome'] = True
            item['icon'] = get_tome_icon(name, item['icon'])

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

    # BOSS精魄：每次击败BOSS必掉，用于在锻造工坊打造首领级装备与饰品
    essence_qty = 1 + (1 if floor >= 10 else 0) + (1 if floor >= 20 else 0)
    drops.append(create_item_instance('boss_essence', quantity=essence_qty))

    # 神品锻造图纸：仅中高层BOSS低概率掉落(6层起), 适当提高神品获取难度
    blueprint_chance = get_divine_blueprint_drop_chance(floor)
    if blueprint_chance > 0 and random.random() < blueprint_chance:
        drops.append(generate_divine_blueprint())

    return drops


def get_divine_blueprint_drop_chance(floor=1):
    """神品锻造图纸的BOSS掉落概率: 6层前不掉落, 之后缓慢提升, 上限30%。

    神品图纸现在也可通过神铸精粹合成，因此BOSS掉落概率相比旧版略微下调，
    且始终低于BOSS精魄的掉落概率。
    """
    try:
        floor = int(floor or 1)
    except (TypeError, ValueError):
        floor = 1
    if floor < 6:
        return 0.0
    return min(0.30, 0.07 + (floor - 6) * 0.007)


def get_boss_essence_drop_chance(floor=1):
    """BOSS精魄的BOSS掉落概率（必掉，100%），保证高于神品锻造图纸。"""
    return 1.0


def generate_divine_blueprint():
    """生成一张神品锻造图纸（BOSS掉落材料）。"""
    return create_item_instance('blueprint_divine_weapon')


def generate_region_equipment(floor=1, region_id=None, rarity=None, player_class=None):
    """生成地区专属套装装备：强制绑定地区元素与套装，并带地区专属标记。"""
    if not region_id or region_id == 'main':
        return None
    try:
        from world_map import get_region
        region = get_region(region_id)
    except Exception:
        return None
    if not region or region.get('id') == 'main':
        return None
    rarity = rarity or random.choice(['rare', 'epic'])
    element = region.get('element_bias')
    set_id = region.get('set_id')
    item_id = None
    if player_class:
        item_id = _get_class_usable_equipment_id(rarity, player_class)
    if not item_id:
        item_id = get_random_item_by_rarity(rarity, player_class=player_class)
    if not item_id:
        item_id = get_random_item_id(item_type='equipment', rarities=[rarity],
                                     player_class=player_class)
    if not item_id:
        return None
    item = create_item_instance(item_id, preferred_element=element)
    if not item or item.get('type') != 'equipment':
        return None
    # 强制归属地区主题套装(确认该套装允许此装备槽)
    if set_id:
        try:
            from set_effects import EQUIPMENT_SETS
            mapped_slot = EQUIP_SLOT_MAP.get(item.get('slot', ''), item.get('slot', ''))
            if mapped_slot in EQUIPMENT_SETS.get(set_id, {}).get('slots', []):
                item['set_id'] = set_id
        except Exception:
            pass
    # 确保附带地区主题元素伤害
    if element:
        stats = item.get('stats', {}) or {}
        base_val = max(4, int(max(stats.get('attack', 0) or 0,
                                  stats.get('defense', 0) or 0,
                                  int((stats.get('max_hp', 0) or 0) / 4))))
        elem_val = max(4, int(base_val * random.uniform(0.8, 1.2)))
        elem = item.setdefault('element_dmg', {})
        elem[element] = max(int(elem.get(element, 0) or 0), elem_val)
        item['element_desc'] = "、".join(
            f"{_ELEMENT_NAMES_MAP.get(k, k)}+{v}" for k, v in elem.items())
    item['region_exclusive'] = region_id
    item['name'] = f"{region.get('name', '地区')}·{item.get('name', '装备')}"
    item['description'] = f"【{region.get('name', '地区')}专属】" + str(item.get('description', ''))
    buy_price = int(item.get('buy_price', 0) or 0)
    if buy_price > 0:
        _apply_buy_sell_price(item, int(buy_price * 1.2))
    return item


def generate_boss_forged_equipment(floor=1, player_class=None, slot_kind='weapon'):
    """用BOSS精魄打造一件首领级传说装备/饰品，返回独立实例。"""
    preferred = CLASS_ELEMENT_PREFERENCE.get(player_class)
    floor = max(1, int(floor or 1))
    item = None
    if slot_kind in ('weapon', 'armor'):
        if player_class and player_class in CLASS_EQUIPMENT_CONFIG:
            item = generate_class_equipment(player_class, floor, rarity='legendary',
                                            slot=slot_kind, preferred_element=preferred)
        if item is None:
            cats = ['weapon'] if slot_kind == 'weapon' else ['armor', 'helmet', 'legs', 'boots']
            item_id = get_random_item_id(item_type='equipment', categories=cats,
                                         rarities=['legendary'], player_class=player_class)
            if not item_id:
                item_id = _get_class_usable_equipment_id('legendary', player_class) \
                    if player_class else None
            if item_id:
                item = create_item_instance(item_id, preferred_element=preferred)
    elif slot_kind == 'accessory':
        item_id = get_random_item_id(item_type='equipment', categories=['ring', 'necklace'],
                                     rarities=['legendary'], player_class=player_class)
        if not item_id:
            item_id = random.choice(['acc_ring_4', 'acc_necklace_4', 'ring_dragon'])
        item = create_item_instance(item_id, preferred_element=preferred)
    if item is None:
        return None
    # 饰品基础模板为固定数值，按楼层做适度成长，使首领锻造在高楼层仍有价值
    if slot_kind == 'accessory':
        stats = item.setdefault('stats', {})
        scale = 1.0 + min(1.5, (floor - 1) * 0.04)
        for stat_key, stat_val in list(stats.items()):
            if isinstance(stat_val, (int, float)) and stat_val > 0:
                stats[stat_key] = max(1, int(round(stat_val * scale)))
    item['boss_forged'] = True
    item['description'] = '【BOSS锻造】' + str(item.get('description', ''))
    return item

def use_item(player, item):
    """使用物品。以物品实例自身数据为准(实例可能带有合成/BUFF等动态效果)"""
    if item.get('type') != 'consumable':
        return False, "该物品不可使用"
    if item.get('category') == 'blueprint':
        return False, "锻造图纸需在锻造系统中使用"
    if item.get('category') == 'chest':
        try:
            import sounds
            sounds.play('chest')
        except Exception:
            pass

    effect = item.get('effect', {})
    name = item.get('name', '物品')
    parts = []

    potion_mod = 0
    if hasattr(player, 'get_talent_stat'):
        potion_mod = relics.get_relic_mod(player, 'potion_power_pct')
    potion_mult = max(0.1, 1.0 + potion_mod / 100.0) if potion_mod else 1.0

    if 'heal' in effect:
        heal_val = max(1, int(effect['heal'] * potion_mult)) if potion_mod else effect['heal']
        actual = player.heal(heal_val)
        parts.append(f"恢复了 {actual} HP")
        if hasattr(player, 'get_talent_stat'):
            mp_pct = relics.get_relic_mod(player, 'potion_mp_pct')
            if mp_pct > 0:
                extra_mp = max(1, int(player.max_mp * mp_pct / 100.0))
                mp_before = player.mp
                player.restore_mp(extra_mp)
                gained = player.mp - mp_before
                if gained > 0:
                    parts.append(f"额外恢复了 {gained} MP")

    # 回蓝: 静态药水用 restore_mp,BOSS药水/合成药用 mana,两者都支持
    mana_amount = effect.get('restore_mp', effect.get('mana', 0))
    if mana_amount:
        if potion_mod:
            mana_amount = max(1, int(mana_amount * potion_mult))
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
    try:
        import sounds
        sounds.play('potion')
    except Exception:
        pass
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
    'common': 1.0, 'uncommon': 1.5, 'rare': 2.5, 'epic': 4.0, 'legendary': 7.0, 'divine': 15.0,
}
# 消耗品稀有度效果倍率（唯一权威来源）
CONSUMABLE_RARITY_EFFECT_MULT = {
    'common': 1, 'uncommon': 2, 'rare': 5, 'epic': 10, 'legendary': 20, 'divine': 30,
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
    'elem_penetration': '元素穿透',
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


# ===== 神品装备专属被动 =====
# 每个槽位一个独特被动：stats 走装备修饰符通道随穿脱对称生效；
# effects 由 Player 在战斗关键节点读取触发（见 character.py）。
DIVINE_PASSIVE_BY_SLOT = {
    'weapon': {
        'id': 'divine_wrath', 'name': '神罚',
        'desc': '暴击时降下神罚，额外造成 35% 伤害并恢复 4% 最大生命。',
        'effects': {'crit_bonus_pct': 35, 'crit_heal_pct': 4},
    },
    'armor': {
        'id': 'divine_bulwark', 'name': '神圣壁垒',
        'desc': '战斗开始时展开神圣壁垒，获得相当于 20% 最大生命的护盾。',
        'effects': {'start_shield_pct': 20},
    },
    'helmet': {
        'id': 'divine_insight', 'name': '神启',
        'desc': '技能伤害 +20%，每回合恢复 4% 最大魔力。',
        'stats': {'skill_power_mult': 20},
        'effects': {'mp_regen_pct': 4},
    },
    'legs': {
        'id': 'divine_undying', 'name': '不朽意志',
        'desc': '每场战斗首次受到致命伤害时免于死亡，并恢复 25% 最大生命。',
        'effects': {'cheat_death_pct': 25},
    },
    'boots': {
        'id': 'divine_stride', 'name': '神行',
        'desc': '闪避率 +10%，闪避成功时恢复 6% 最大生命并回复 8 点魔力。',
        'stats': {'dodge_rate': 10},
        'effects': {'dodge_heal_pct': 6, 'dodge_mp': 8},
    },
    'ring': {
        'id': 'divine_resonance', 'name': '元素共鸣',
        'desc': '元素伤害 +25%，暴击时追加最高元素伤害 40% 的共鸣伤害。',
        'stats': {'elem_damage_mult': 25},
        'effects': {'crit_elem_burst_pct': 40},
    },
    'necklace': {
        'id': 'divine_grace', 'name': '神恩',
        'desc': '金币与经验获取 +20%，生命低于 50% 时每回合恢复 5% 最大生命。',
        'stats': {'gold_bonus': 20, 'exp_bonus': 20},
        'effects': {'low_hp_regen_pct': 5},
    },
}


def _divine_passive_slot(item):
    slot = resolve_equipment_slot(item)
    if slot in ('tome', 'legendary_tome'):
        return 'weapon'
    return slot if slot in DIVINE_PASSIVE_BY_SLOT else None


def ensure_divine_passive(item):
    """为神品装备补齐专属被动（幂等，兼容旧存档）。"""
    if not isinstance(item, dict) or item.get('type') != 'equipment':
        return item
    if item.get('rarity') != 'divine':
        return item
    slot = _divine_passive_slot(item)
    if not slot:
        return item
    if not item.get('divine_passive'):
        item['divine_passive'] = copy.deepcopy(DIVINE_PASSIVE_BY_SLOT[slot])
    passive = item['divine_passive']
    prefix = f"【神品被动·{passive.get('name', '')}】"
    desc = item.get('description', '')
    if prefix not in desc:
        item['description'] = f"{prefix}{passive.get('desc', '')} {desc}".strip()
    return item


def _apply_item_contribution(player, item, sign):
    """把一件装备实例的全部属性以 sign(+1穿戴/-1卸下) 对称结算。

    覆盖: 神品被动、stats 五维、stats 百分比修饰符、element_dmg、
    affixes(stat/stat_pct/element, 含 hp_regen、shield_per_battle)。
    装备与卸下必须共用本函数，避免任一路径漏回滚导致属性永久残留。
    """
    # 0) 神品装备专属被动
    ensure_divine_passive(item)
    for stat, value in ((item.get('divine_passive') or {}).get('stats') or {}).items():
        if not isinstance(value, (int, float)):
            continue
        delta = value * sign
        if stat in _EQUIP_MODIFIER_STATS:
            _apply_modifier(player, '_equip', stat, delta)
        elif stat in _FLAT_STATS:
            _apply_flat_stat(player, stat, delta)
        elif hasattr(player, stat):
            setattr(player, stat, getattr(player, stat) + delta)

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
    'priest': ('mace', 'staff', 'elemental_staff', 'holy_sword'),
    'necromancer': ('dagger', 'staff', 'elemental_staff'),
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


def _refresh_set_bonuses(player):
    """装备槽变化后重算套装加成差值并应用（equip/unequip 共用）。"""
    try:
        from set_effects import get_active_set_bonuses
        old_bonuses = getattr(player, '_active_set_bonuses', {})
        new_bonuses = get_active_set_bonuses(player)
        player._active_set_bonuses = new_bonuses
        _apply_set_bonus_delta(player, old_bonuses, new_bonuses)
    except Exception:
        pass


# 装备综合评分权重（用于一键最优装备/对比，按属性收益折算）
EQUIP_SCORE_WEIGHTS = {
    'attack': 2.2, 'defense': 1.6, 'max_hp': 0.25, 'max_mp': 0.15, 'speed': 1.2,
    'crit_rate': 3.0, 'crit_damage': 1.0, 'lifesteal': 2.0, 'dodge_rate': 2.5,
    'dmg_reduction': 2.5, 'thorns': 0.8, 'hp_regen': 1.2, 'mp_regen': 1.0,
    'double_strike_chance': 2.0, 'execute_threshold': 1.5, 'shield_per_battle': 0.8,
    'cooldown_reduction': 1.5, 'elem_damage_mult': 1.5, 'damage_reflect': 0.8,
    'armor_pierce': 1.0, 'status_resist': 0.5, 'elem_resist': 0.5,
    'skill_power_mult': 1.5, 'gold_bonus': 0.5, 'exp_bonus': 0.5,
}
_ELEMENT_SCORE_WEIGHT = 1.5
_RARITY_SCORE_BONUS = {
    'common': 0.0, 'uncommon': 1.0, 'rare': 2.5,
    'epic': 5.0, 'legendary': 10.0, 'divine': 18.0,
}


def get_equipment_score(item, player_class=None):
    """估算一件装备的综合战力评分；不可穿戴时返回 -1。"""
    if not isinstance(item, dict) or item.get('type') != 'equipment':
        return -1
    if player_class:
        allowed = get_equip_allowed_classes(item)
        if allowed and player_class not in allowed:
            return -1
    score = _RARITY_SCORE_BONUS.get(item.get('rarity', 'common'), 0.0)
    stats = dict(item.get('stats') or {})
    for stat, value in ((item.get('divine_passive') or {}).get('stats') or {}).items():
        stats[stat] = stats.get(stat, 0) + (value if isinstance(value, (int, float)) else 0)
    for stat, value in stats.items():
        if isinstance(value, (int, float)):
            score += value * EQUIP_SCORE_WEIGHTS.get(stat, 1.0)
    for elem, value in (item.get('element_dmg') or {}).items():
        if isinstance(value, (int, float)):
            score += value * _ELEMENT_SCORE_WEIGHT
    for affix in (item.get('affixes') or []):
        stat = affix.get('stat')
        value = affix.get('value', 0)
        if not isinstance(value, (int, float)):
            continue
        atype = affix.get('type')
        if atype == 'element':
            score += value * _ELEMENT_SCORE_WEIGHT
        elif stat:
            score += value * EQUIP_SCORE_WEIGHTS.get(stat, 1.0)
    return score


def auto_equip_best(player):
    """一键为当前玩家穿戴背包中评分更高的可用装备。

    返回换装记录列表 [(slot, item_name, message), ...]；旧装备自动回到背包。
    """
    if not hasattr(player, 'inventory'):
        return []
    changes = []
    for _ in range(12):
        equipped = getattr(player, 'equipped_items', None) or {}
        best = None  # (slot, item, gain)
        for item in list(player.inventory):
            if not isinstance(item, dict) or item.get('type') != 'equipment':
                continue
            ok, _ = can_equip_by_class(player, item)
            if not ok:
                continue
            slot = resolve_equipment_slot(item)
            target_slot = _EQUIP_SLOT_MAP.get(slot, slot)
            if target_slot not in equipped:
                continue
            score = get_equipment_score(item)
            if score < 0:
                continue
            current = equipped.get(target_slot)
            current_score = get_equipment_score(current) if current else -1
            if score > current_score and (best is None or score - current_score > best[2]):
                best = (target_slot, item, score - current_score)
        if not best:
            break
        target_slot, item, _gain = best
        ok, msg = equip_item(player, item)
        if not ok:
            break
        if item in player.inventory:
            player.inventory.remove(item)
        changes.append((target_slot, item.get('name', '装备'), msg))
    return changes


def equip_item(player, item):
    """装备物品(以物品实例为唯一事实源)"""
    if item.get('type') != 'equipment':
        return False, "该物品不是装备"

    # 职业专属装备: 仅允许对应职业穿戴
    class_ok, class_msg = can_equip_by_class(player, item)
    if not class_ok:
        return False, class_msg

    normalize_equipment_slot(item)
    ensure_divine_passive(item)
    if item.get('slot') in ('ring', 'necklace') and item.get('icon'):
        kind = get_accessory_icon_kind(item['icon'])
        if kind and kind != item.get('slot'):
            adapt_equipment_icon(item)
    slot = resolve_equipment_slot(item)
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
    _refresh_set_bonuses(player)

    # 发送装备事件（成就系统）
    try:
        from events import EventType
        bus = getattr(player, 'event_bus', None)
        if bus is None:
            from events import EventSystem
            bus = EventSystem.get()
        bus.trigger_event(EventType.ITEM_EQUIPPED, {
            'item_id': item.get('id'),
            'name': item.get('name'),
            'rarity': item.get('rarity', 'common'),
            'slot': slot,
            'stats': item.get('stats', {}),
        }, player)
    except Exception:
        pass

    try:
        import sounds
        sounds.play('equip')
    except Exception:
        pass
    if old_name:
        return True, f"装备了 {item.get('name', '装备')}，卸下了 {old_name}"
    return True, f"装备了 {item.get('name', '装备')}"


EQUIPMENT_PRESET_COUNT = 2


def _ensure_equipment_presets(player):
    presets = getattr(player, 'equipment_presets', None)
    if not isinstance(presets, list) or len(presets) < EQUIPMENT_PRESET_COUNT:
        presets = list(presets or [])
        while len(presets) < EQUIPMENT_PRESET_COUNT:
            presets.append(None)
        player.equipment_presets = presets[:EQUIPMENT_PRESET_COUNT]
    return player.equipment_presets


def save_equipment_preset(player, preset_index):
    """把当前已穿戴装备快照保存到指定预设。"""
    import copy
    presets = _ensure_equipment_presets(player)
    if not (0 <= preset_index < len(presets)):
        return False, "预设编号无效"
    equipped = getattr(player, 'equipped_items', None) or {}
    if not any(equipped.values()):
        return False, "当前没有穿戴任何装备"
    presets[preset_index] = {
        slot: (copy.deepcopy(it) if it else None) for slot, it in equipped.items()
    }
    return True, f"已保存装备预设 {preset_index + 1}"


def _freeze_value(value):
    """把物品字典转为可哈希签名，用于预设切换时识别同一件装备。"""
    if isinstance(value, dict):
        return tuple(sorted((k, _freeze_value(v)) for k, v in value.items()))
    if isinstance(value, (list, tuple)):
        return tuple(_freeze_value(v) for v in value)
    return value


def load_equipment_preset(player, preset_index):
    """切换装备预设：穿戴预设快照并保持预设不变。"""
    presets = _ensure_equipment_presets(player)
    if not (0 <= preset_index < len(presets)):
        return False, "预设编号无效"
    preset = presets[preset_index]
    if not isinstance(preset, dict) or not any(preset.values()):
        return False, f"装备预设 {preset_index + 1} 为空，请先保存"
    ok, msg = apply_equipment_snapshot(player, preset)
    if not ok:
        return False, msg
    return True, f"已切换装备预设 {preset_index + 1}"


def apply_equipment_snapshot(player, preset):
    """应用装备快照（配装预设与装备预设共用）。

    为防复制物品：若预设中的装备原件仍在背包/仓库，会先消耗对应原件；
    切换前的旧装备放回背包（与新装备完全相同的直接替换，不重复入包）。
    """
    import copy
    if not isinstance(preset, dict):
        return False, "装备预设数据无效"
    current = getattr(player, 'equipped_items', None) or {}
    inventory = getattr(player, 'inventory', None)
    if inventory is None:
        inventory = []
        player.inventory = inventory
    storage = getattr(player, 'storage', None) or []

    new_items = {}
    for slot, it in preset.items():
        if it:
            new_items[slot] = copy.deepcopy(it)
    new_sigs = [_freeze_value(it) for it in new_items.values()]

    # 当前已穿戴的装备可原位替换: 相同签名的新装备无需再消耗背包原件
    old_equipped = [it for it in current.values() if it]
    matched_old = []
    consume_sigs = []
    for sig in new_sigs:
        matched = None
        for idx, old_it in enumerate(old_equipped):
            if idx not in matched_old and _freeze_value(old_it) == sig:
                matched = idx
                break
        if matched is not None:
            matched_old.append(matched)
        else:
            consume_sigs.append(sig)

    # 消耗背包/仓库中与新装备对应的原件，避免读预设复制物品
    for sig in consume_sigs:
        consumed = False
        for container in (inventory, storage):
            for idx, owned in enumerate(container):
                if _freeze_value(owned) == sig:
                    container.pop(idx)
                    consumed = True
                    break
            if consumed:
                break

    all_slots = set(current.keys()) | set(DEFAULT_EQUIPPED_SLOTS.keys()) | set(new_items.keys())
    for slot in all_slots:
        old_item = current.get(slot)
        if old_item:
            _apply_item_contribution(player, old_item, -1)

    # 旧装备放回背包；与新装备相同的旧件已被替换, 不再重复入包
    for old_it in old_equipped:
        if _freeze_value(old_it) not in new_sigs:
            inventory.append(old_it)

    new_equipped = {}
    for slot in all_slots:
        new_item = new_items.get(slot)
        if new_item:
            ensure_divine_passive(new_item)
            _apply_item_contribution(player, new_item, +1)
            new_equipped[slot] = new_item
        else:
            new_equipped[slot] = None
    player.equipped_items = new_equipped
    _refresh_set_bonuses(player)
    return True, "已切换装备"


def unequip_item(player, slot_name):
    """卸下装备(与 equip_item 共用同一套对称结算)"""
    if not hasattr(player, 'equipped_items'):
        return False, "没有装备"

    item = player.equipped_items.get(slot_name)
    if not item:
        return False, "该槽位没有装备"

    # 卸下同样保持事务性: 撤销属性中途异常则回滚, 避免装备已空但属性残留
    try:
        _apply_item_contribution(player, item, -1)
    except Exception:
        try:
            _apply_item_contribution(player, item, +1)
        except Exception:
            pass
        raise
    player.equipped_items[slot_name] = None

    # 套装效果：卸下后重算
    _refresh_set_bonuses(player)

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
    'divine': {
        'sword': ['神罚的', '创世的', '不朽的', '神域的'],
        'dagger': ['神罚的', '不朽的', '创世的'],
        'axe': ['神罚的', '不朽的', '创世的'],
        'hammer': ['神罚的', '不朽的', '创世的'],
        'staff': ['神谕的', '创世的', '不朽的'],
        'bow': ['神罚的', '不朽的', '创世的'],
        'default': ['神罚的', '不朽的', '创世的', '神域的'],
    },
}
ARMOR_ADJECTIVES = {
    'common': ['朴素的', '简陋的', '厚重的', '坚固的'],
    'uncommon': ['精良的', '坚固的', '厚重的', '做工优良的'],
    'rare': ['铁壁的', '神圣的', '古老的', '光辉的'],
    'epic': ['龙魂的', '深渊的', '圣光的', '泰坦的'],
    'legendary': ['永恒的', '灭世的', '神罚的', '不朽的'],
    'divine': ['神域的', '不朽的', '创世的', '神罚的'],
}
ACCESSORY_ADJECTIVES = {
    'common': ['朴素的', '简陋的', '暗淡的'],
    'uncommon': ['神秘的', '古老的', '闪耀的', '翠影的', '灵风的'],
    'rare': ['神圣的', '符文的', '星耀的', '炽焰的', '星月的'],
    'epic': ['幽魂的', '圣光的', '龙魂的', '圣辉的', '珠光的', '翠玉的', '流光的'],
    'legendary': ['永恒的', '天启的', '神明的', '龙炎的'],
    'divine': ['神域的', '不朽的', '创世的', '神明的'],
}
HELMET_ADJECTIVES = {
    'common': ['简陋的', '朴素的', '沉重的'],
    'uncommon': ['坚固的', '精良的', '做工优良的', '寒星的'],
    'rare': ['神秘的', '神圣的', '铁壁的', '赤炎的', '霜蓝的', '幽影的'],
    'epic': ['龙魂的', '深渊的', '圣光的', '赤金的', '苍羽的', '紫金的'],
    'legendary': ['永恒的', '神罚的', '天命的', '烈阳的'],
    'divine': ['神域的', '不朽的', '创世的', '神罚的'],
}
BOOTS_ADJECTIVES = {
    'common': ['轻便的', '简陋的', '普通的'],
    'uncommon': ['灵巧的', '轻便的', '做工优良的'],
    'rare': ['疾风的', '神秘的', '迅捷的'],
    'epic': ['风行的', '虚空的', '疾风的'],
    'legendary': ['飞天的', '虚空的', '瞬息的'],
    'divine': ['神域的', '不朽的', '创世的', '飞升的'],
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
    'scroll': '卷轴',
    'relic': '遗物',
    'blueprint': '锻造图纸',
    'material': '锻造材料',
}

# 商店分类筛选组
SHOP_CATEGORY_GROUPS = {
    'all': {'label': '全部', 'categories': None},
    'weapon': {'label': '武器', 'categories': ['weapon']},
    'armor': {'label': '防具', 'categories': ['armor', 'helmet', 'boots', 'legs']},
    'accessory': {'label': '饰品', 'categories': ['ring', 'necklace']},
    'tome': {'label': '法典', 'categories': ['tome']},
    'consumable': {'label': '消耗品', 'categories': ['potion', 'food', 'book', 'crystal', 'scroll', 'relic', 'chest', 'gold', 'coins']},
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
        # 沿用原斧类数值与职业限制，但图标为星形锤头长柄武器，名称改贴图避免误导
        'names': ['星锤', '金锤', '星芒锤', '碎星锤', '日轮锤'],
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
    'elemental_staff': {
        'names': ['元素法杖', '奥术法杖', '星界法杖', '灵能法杖', '秘源法杖'],
        'atk_mult': 0.65,
        'mp_mult': 0.6,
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
        'names': ['烤肉', '肉料理', '肉排', '炖肉', '烤串', '熏肉'],
        'heal_mult': 1.2,
        'mp_mult': 0.0,
        'desc': '一份肉香十足的料理，能恢复大量生命。',
    },
    'fish': {
        'names': ['烤鱼', '鱼料理', '鲜鱼', '蒸鱼', '鱼排', '鱼干'],
        'heal_mult': 1.0,
        'mp_mult': 0.3,
        'desc': '一条新鲜的鱼，恢复少量生命和魔力。',
    },
    'seafood': {
        'names': ['海鲜', '海鲜料理', '虾蟹料理', '烤海鲜', '海鲜拼盘', '水产料理'],
        'heal_mult': 1.1,
        'mp_mult': 0.3,
        'desc': '一份鲜美的海鲜料理，滋补又解馋。',
    },
    'bread': {
        'names': ['面包', '烤面包', '小面包', '面饼', '干粮', '麦饼'],
        'heal_mult': 0.8,
        'mp_mult': 0.0,
        'desc': '一块松软的面食，能缓解饥饿。',
    },
    'fruit': {
        'names': ['水果', '鲜果', '水果拼盘', '时令水果', '甜水果', '野果'],
        'heal_mult': 0.7,
        'mp_mult': 0.5,
        'desc': '一份新鲜的水果，清甜可口。',
    },
    'mushroom': {
        'names': ['蘑菇', '菌菇', '烤蘑菇', '菌类料理', '香菇', '蘑菇料理'],
        'heal_mult': 0.5,
        'mp_mult': 1.0,
        'desc': '一份蘑菇料理，蕴含魔力。',
    },
    'soup': {
        'names': ['热汤', '炖汤', '浓汤', '肉汤', '蔬菜汤', '汤料理'],
        'heal_mult': 0.9,
        'mp_mult': 0.4,
        'desc': '一碗热腾腾的汤，温润滋补。',
    },
    'drink': {
        'names': ['饮料', '果汁', '清茶', '美酒', '蜜酒', '甘露'],
        'heal_mult': 0.6,
        'mp_mult': 0.8,
        'desc': '一杯饮品，清香怡人。',
    },
    'rice': {
        'names': ['米饭', '饭料理', '饭团', '便当', '米食', '饭食'],
        'heal_mult': 0.9,
        'mp_mult': 0.2,
        'desc': '一份扎实的主食，能填饱肚子。',
    },
    'egg': {
        'names': ['蛋料理', '蛋类料理', '煎蛋', '蒸蛋', '蛋羹', '鸡蛋料理'],
        'heal_mult': 0.8,
        'mp_mult': 0.3,
        'desc': '一份蛋香浓郁的料理，温和易入口。',
    },
    'vegetable': {
        'names': ['蔬菜', '时蔬', '蔬菜料理', '蔬菜沙拉', '凉拌菜', '野菜'],
        'heal_mult': 0.7,
        'mp_mult': 0.5,
        'desc': '一份清爽的蔬菜料理，解腻又健康。',
    },
    'dessert': {
        'names': ['甜点', '点心', '糕点', '甜品', '团子', '小食'],
        'heal_mult': 0.6,
        'mp_mult': 0.6,
        'desc': '一份香甜的点心，让人心情愉悦。',
    },
}


# 匕首素材：按稀有度使用不同外观，含毒属性的匕首统一使用剧毒匕首图标
DAGGER_RARITY_ICONS = {
    'common': '11983-1.png',
    'uncommon': '11996-1.png',
    'rare': '12005-1.png',
    'epic': '12009-1.png',
    'legendary': '12013-1.png',
    'divine': '12013-1.png',
}
POISON_DAGGER_ICON = '11914-1.png'
LEGACY_DAGGER_ICON = '兵器 (1).png'

# 护甲/头盔/护腿素材：按稀有度使用仙侠装备图标
ARMOR_RARITY_ICONS = {
    'common': '7486-1.png',
    'uncommon': '7488-1.png',
    'rare': '13057-1.png',
    'epic': '7619-1.png',
    'legendary': '7645-1.png',
    'divine': '7310-1.png',
}
# 头盔统一使用角盔系列素材（itembig_1001501/03/05 为红/蓝/紫三套真正的头盔图）
HELMET_RARITY_ICONS = {
    'common': 'itembig_1001501001.png',
    'uncommon': 'itembig_1001503001.png',
    'rare': 'itembig_1001505001.png',
    'epic': 'itembig_1001501011.png',
    'legendary': 'itembig_1001503013.png',
    'divine': 'itembig_1001505013.png',
}
LEGS_RARITY_ICONS = {
    'common': '10823-1.png',
    'uncommon': '10833-1.png',
    # 10809-1 实为胸甲素材（肩甲/胸甲造型），改回真正的护腿/裤甲图标
    'rare': '10837-1.png',
    'epic': '10911-1.png',
    'legendary': '11133-1.png',
    'divine': '11152-1.png',
}
SLOT_RARITY_ICONS = {
    'armor': ARMOR_RARITY_ICONS,
    'helmet': HELMET_RARITY_ICONS,
    'legs': LEGS_RARITY_ICONS,
}
# 旧版防具图标（用于识别并迁移旧存档与静态模板）
# 上一版图标（10001-1 等 / 6954-1 等 / 10881-1 等）重新启用，不再视为旧图标迁移
LEGACY_ARMOR_ICONS = {
    'itembig_280201.png', '7826-1.png',
    'itembig_1001200001.png', 'itembig_1001200002.png', 'itembig_1001200003.png',
}
# 曾被误用为头盔的非头盔素材（红巾/金饰/胸甲），读档时迁移为真正的头盔图
LEGACY_HELMET_ICONS = {'6954-1.png', '7040-1.png', '7440-1.png'}
# 曾被误用为护腿的胸甲素材，读档时迁移为真正的护腿图
LEGACY_LEGS_ICONS = {'10809-1.png'}
# 独特装备保留自身专属图标，不参与旧防具素材迁移
PROTECTED_UNIQUE_GEAR_ICONS = {'7826-1.png', '7144-1.png', 'itembig_1009600002.png'}

# 固定素材映射：特定装备类型使用固定图标文件，确保同类装备视觉一致
FIXED_EQUIPMENT_ICONS = {
    'weapon': {
        'sword': 'itembig_1000105003.png',
        'dagger': DAGGER_RARITY_ICONS['common'],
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
        'helmet': HELMET_RARITY_ICONS['common'],
        'boots': 'itembig_1001601001.png',
        'armor': ARMOR_RARITY_ICONS['common'],
        'legs': LEGS_RARITY_ICONS['common'],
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
        'food': DEFAULT_FOOD_ICON,
        'book': 'itembig_1011600003.png',
    },
}

# 法典素材：按法典名称匹配不同书册图标，避免圣光/深渊等法典共用同一张紫色书
TOME_NAME_ICONS = {
    '圣光法典': 'WhiteKnightBook.png',
    '深渊法典': 'itembig_1011600003.png',
}


def get_tome_icon(name, default=None):
    """按法典名称返回匹配的书册图标，未收录的名称回退默认法典图标。"""
    return TOME_NAME_ICONS.get(name) or default or FIXED_EQUIPMENT_ICONS['slot']['tome']

# 元素戒指图标映射：戒指附带元素伤害时，根据元素类型替换图标
ELEMENT_RING_ICONS = {
    'fire': '火焰戒指.png',
    'ice': '寒冰戒指.png',
    'lightning': '雷霆戒指.png',
    'poison': '毒戒指.png',
    'shadow': 'itembig_1001305013.png',
}


# 每个武器图标对应的子类型
WEAPON_ICON_SUBTYPES = {v: k for k, v in FIXED_EQUIPMENT_ICONS['weapon'].items()}
for _dagger_icon in set(DAGGER_RARITY_ICONS.values()) | {POISON_DAGGER_ICON}:
    WEAPON_ICON_SUBTYPES[_dagger_icon] = 'dagger'

# ============== 装备素材适配：按稀有度/元素从素材库多档位图标中选择 ==============
# 13 档位家族素材（001~013 由朴素到华丽），按稀有度区间映射到对应档位
_RARITY_ICON_BANDS = {
    'common': (0.0, 0.22),
    'uncommon': (0.18, 0.40),
    'rare': (0.35, 0.62),
    'epic': (0.55, 0.85),
    'legendary': (0.78, 1.0),
    'divine': (0.9, 1.0),
}

# 元素 -> 配色家族：红金=火，蓝银=冰/雷，紫银=毒/暗影
_ELEMENT_ICON_FAMILY = {
    'fire': 'red',
    'lightning': 'blue',
    'ice': 'blue',
    'poison': 'purple',
    'shadow': 'purple',
}

_ICON_FAMILIES = {
    'necklace': {
        'red': list(_NECKLACE_ICON_FAMILY_RED),
        'blue': list(_NECKLACE_ICON_FAMILY_BLUE),
        'purple': list(_NECKLACE_ICON_FAMILY_PURPLE),
    },
    'ring': {
        'red': list(_RING_ICON_FAMILY_RED),
        'blue': list(_RING_ICON_FAMILY_BLUE),
        'purple': list(_RING_ICON_FAMILY_PURPLE),
    },
    'helmet': {
        'red': [f'itembig_1001501{i:03d}.png' for i in range(1, 14)],
        'blue': [f'itembig_1001503{i:03d}.png' for i in range(1, 14)],
        'purple': [f'itembig_1001505{i:03d}.png' for i in range(1, 14)],
    },
}
_ARMOR_ICON_FAMILIES = {
    'heavy': ['itembig_280201.png', '7826-1.png'],
    'arcane': ['itembig_1001200001.png', 'itembig_1001200002.png', 'itembig_1001200003.png'],
}
_STAFF_ICON_POOL = [f'itembig_10001030{i:02d}.png' for i in range(1, 14)]
_STAFF_ELEMENT_ICON = {
    'fire': 'itembig_1000103012.png',
    'ice': 'itembig_1000103004.png',
    'lightning': 'itembig_1000103010.png',
    'poison': 'itembig_1000103007.png',
    'shadow': 'itembig_1000103013.png',
}
_SWORD_ICON_POOL = ['itembig_1000105003.png', 'itembig_1000101001.png']


def _stable_icon_index(seed, length):
    """用稳定哈希在候选图标中选一个，避免不同进程结果漂移。"""
    import zlib
    if length <= 1:
        return 0
    return zlib.crc32(str(seed).encode('utf-8')) % length


def _rarity_band_pool(pool, rarity, seed):
    """按稀有度区间从家族素材池中选一张图标。"""
    if not pool:
        return None
    start_ratio, end_ratio = _RARITY_ICON_BANDS.get(rarity, (0.0, 1.0))
    n = len(pool)
    start = int(start_ratio * n)
    end = max(start + 1, int(end_ratio * n))
    if end > n:
        end = n
    if start >= n:
        start = n - 1
    band = pool[start:end] or [pool[-1]]
    return band[_stable_icon_index(seed, len(band))]


def _primary_item_element(item):
    elem_dmg = item.get('element_dmg') or {}
    if not elem_dmg:
        return None
    return max(elem_dmg.items(), key=lambda kv: kv[1])[0]


def is_dagger_item(item):
    """判断物品是否为匕首类武器。"""
    if not isinstance(item, dict) or item.get('type') != 'equipment':
        return False
    slot = item.get('slot')
    if slot not in (None, '', 'weapon'):
        return False
    subtype = item.get('weapon_subtype') or item.get('subtype')
    return subtype == 'dagger'


def item_has_poison_element(item):
    """判断装备是否带有毒属性（元素伤害、毒词条或毒伤属性）。"""
    if not isinstance(item, dict):
        return False
    elem_dmg = item.get('element_dmg') or {}
    try:
        if float(elem_dmg.get('poison', 0) or 0) > 0:
            return True
    except (TypeError, ValueError):
        pass
    for affix in (item.get('affixes') or []):
        if not isinstance(affix, dict):
            continue
        if affix.get('element') == 'poison' and affix.get('value', 0):
            return True
        if affix.get('id') == 'poison_dmg' and affix.get('value', 0):
            return True
    stats = item.get('stats') or {}
    for key in ('poison_dmg', 'poison_damage'):
        try:
            if float(stats.get(key, 0) or 0) > 0:
                return True
        except (TypeError, ValueError):
            pass
    return False


def get_dagger_icon(item):
    """按毒属性与稀有度返回匕首图标文件名。"""
    if item_has_poison_element(item):
        return POISON_DAGGER_ICON
    rarity = item.get('rarity', 'common') if isinstance(item, dict) else 'common'
    return DAGGER_RARITY_ICONS.get(rarity, DAGGER_RARITY_ICONS['common'])


def migrate_legacy_dagger_icons(obj):
    """递归迁移旧存档匕首图标（停用 兵器 (1).png），返回修改数量。"""
    changed = 0
    if isinstance(obj, dict):
        if is_dagger_item(obj):
            desired = get_dagger_icon(obj)
            current = obj.get('icon')
            need_update = (current == LEGACY_DAGGER_ICON or
                           (item_has_poison_element(obj) and current != POISON_DAGGER_ICON))
            if need_update and current != desired:
                obj['icon'] = desired
                obj['icon_type'] = 'image'
                changed += 1
        for value in list(obj.values()):
            if isinstance(value, (dict, list)):
                changed += migrate_legacy_dagger_icons(value)
    elif isinstance(obj, list):
        for value in obj:
            changed += migrate_legacy_dagger_icons(value)
    return changed


def get_slot_rarity_icon(slot, rarity):
    """返回护甲/头盔/护腿按稀有度映射的新素材图标。"""
    table = SLOT_RARITY_ICONS.get(slot)
    if not table:
        return None
    return table.get(rarity, table['common'])


def is_legacy_gear_icon(slot, icon):
    """判断图标是否属于旧版护甲/头盔/护腿素材。"""
    if not icon:
        return False
    if slot == 'armor':
        return icon in LEGACY_ARMOR_ICONS
    if slot == 'legs':
        return icon in LEGACY_LEGS_ICONS or str(icon).startswith('itembig_1001901')
    if slot == 'helmet':
        # itembig_1001501/03/05 角盔系列是现行正式素材，只有被误用的非头盔素材视为旧图标
        return icon in LEGACY_HELMET_ICONS
    return False


def should_replace_legacy_gear_icon(item):
    """判断装备是否需要从旧版防具图标迁移到新素材。"""
    if not isinstance(item, dict) or item.get('type') != 'equipment':
        return False
    slot = item.get('slot')
    icon = item.get('icon')
    if slot not in SLOT_RARITY_ICONS or not is_legacy_gear_icon(slot, icon):
        return False
    if item.get('icon_locked') and icon in PROTECTED_UNIQUE_GEAR_ICONS:
        return False
    return True


def migrate_legacy_gear_icons(obj):
    """递归迁移旧存档防具图标（护甲/头盔/护腿），返回修改数量。"""
    changed = 0
    if isinstance(obj, dict):
        if should_replace_legacy_gear_icon(obj):
            desired = get_slot_rarity_icon(obj.get('slot'), obj.get('rarity', 'common'))
            if desired and obj.get('icon') != desired:
                obj['icon'] = desired
                obj['icon_type'] = 'image'
                changed += 1
        for value in list(obj.values()):
            if isinstance(value, (dict, list)):
                changed += migrate_legacy_gear_icons(value)
    elif isinstance(obj, list):
        for value in obj:
            changed += migrate_legacy_gear_icons(value)
    return changed


def _pick_family_icon(slot, rarity, element, seed):
    families = _ICON_FAMILIES.get(slot)
    if not families:
        return None
    family = _ELEMENT_ICON_FAMILY.get(element)
    if family not in families:
        keys = list(families.keys())
        family = keys[_stable_icon_index(seed, len(keys))]
    return _rarity_band_pool(families[family], rarity, seed)


def _pick_weapon_icon(subtype, rarity, element, seed):
    high_rarity = ('epic', 'legendary', 'divine')
    if subtype == 'dagger':
        if element == 'poison':
            return POISON_DAGGER_ICON
        return DAGGER_RARITY_ICONS.get(rarity, DAGGER_RARITY_ICONS['common'])
    if subtype == 'staff':
        if element in _STAFF_ELEMENT_ICON and rarity in ('rare', 'epic', 'legendary', 'divine'):
            return _STAFF_ELEMENT_ICON[element]
        return _rarity_band_pool(_STAFF_ICON_POOL, rarity, seed)
    if subtype == 'sword':
        if rarity in high_rarity:
            if element == 'ice':
                return '12322-1.png'
            if element in ('fire', 'lightning'):
                return '12671-1.png'
            return '12671-1.png' if _stable_icon_index(seed, 2) == 0 else '12322-1.png'
        if rarity == 'rare':
            if element in ('ice', 'lightning'):
                return '12322-1.png'
            return _SWORD_ICON_POOL[_stable_icon_index(seed, len(_SWORD_ICON_POOL))]
        return _SWORD_ICON_POOL[_stable_icon_index(seed, len(_SWORD_ICON_POOL))]
    if subtype == 'bow':
        if rarity in high_rarity or element == 'poison':
            return '12348-1.png'
        return 'WeaponBow05 (2).png'
    if subtype == 'mace':
        if rarity in high_rarity or element == 'fire':
            return '12316-1.png'
        return 'WeaponWand04 (2).png'
    return FIXED_EQUIPMENT_ICONS['weapon'].get(subtype)


def _pick_armor_icon(rarity, element, seed):
    return get_slot_rarity_icon('armor', rarity)


def _safe_accessory_icon(slot, item):
    """为指定饰品槽位返回类型必然正确的素材图标。"""
    rarity = item.get('rarity', 'common')
    element = _primary_item_element(item)
    seed = f"{item.get('id', '')}|{rarity}"
    if slot == 'ring':
        if element and element in ELEMENT_RING_ICONS:
            return ELEMENT_RING_ICONS[element]
    elif slot == 'necklace':
        necklace_icons = ELEMENT_ACCESSORY_ICONS.get('necklace', {})
        if element and element in necklace_icons:
            return necklace_icons[element]
    icon = _pick_family_icon(slot, rarity, element, seed)
    if icon and get_accessory_icon_kind(icon) == slot:
        return icon
    return FIXED_EQUIPMENT_ICONS['slot'].get(slot)


def adapt_equipment_icon(item, force=False):
    """根据素材库为通用装备选择图标（按稀有度/元素/子类型适配）。

    带有 icon_locked 标记的特殊装备（BOSS专属、元素饰品、法典、新增独特物品）
    保持其固定图标不变；但若饰品图标素材类型与槽位不符，会强制修正为正确类型。
    旧存档中的装备不会被重新适配。
    """
    if not isinstance(item, dict) or item.get('type') != 'equipment':
        return item
    normalize_equipment_slot(item)
    slot = item.get('slot')

    # 类型一致性修正：戒指槽绝不使用项链素材，项链槽绝不使用戒指素材
    if slot in ('ring', 'necklace') and item.get('icon'):
        kind = get_accessory_icon_kind(item['icon'])
        if kind and kind != slot:
            safe_icon = _safe_accessory_icon(slot, item)
            if safe_icon:
                item['icon'] = safe_icon
                item['icon_type'] = 'image'

    # 匕首素材规则：停用旧图标；含毒属性统一使用剧毒匕首；普通匕首按稀有度取图标
    if is_dagger_item(item):
        if (item.get('icon') == LEGACY_DAGGER_ICON
                or not item.get('icon_locked')
                or item_has_poison_element(item)):
            item['icon'] = get_dagger_icon(item)
            item['icon_type'] = 'image'
    # 旧版防具图标迁移：停用旧护甲/头盔/护腿素材，独特装备保留专属图标
    if should_replace_legacy_gear_icon(item):
        item['icon'] = get_slot_rarity_icon(slot, item.get('rarity', 'common'))
        item['icon_type'] = 'image'
    if item.get('icon_locked') and not force:
        return item
    if item.get('is_tome') or item.get('category') in ('tome', 'legendary_tome'):
        return item
    rarity = item.get('rarity', 'common')
    seed = f"{item.get('id', '')}|{rarity}"
    element = _primary_item_element(item)
    subtype = item.get('weapon_subtype') or item.get('subtype')
    icon = None
    if slot == 'weapon':
        if subtype in ('elemental_staff', 'stellar_sword', 'holy_sword', '__tome__', '__legendary_tome__'):
            return item
        if subtype == 'dagger':
            icon = get_dagger_icon(item)
        else:
            icon = _pick_weapon_icon(subtype, rarity, element, seed)
    elif slot == 'ring':
        if element and element in ELEMENT_RING_ICONS:
            icon = ELEMENT_RING_ICONS[element]
        else:
            icon = _pick_family_icon('ring', rarity, element, seed)
    elif slot == 'necklace':
        necklace_icons = ELEMENT_ACCESSORY_ICONS.get('necklace', {})
        if element and element in necklace_icons:
            icon = necklace_icons[element]
        else:
            icon = _pick_family_icon('necklace', rarity, element, seed)
    elif slot == 'helmet':
        icon = get_slot_rarity_icon('helmet', rarity)
    elif slot == 'boots':
        icon = _rarity_band_pool(_BOOTS_ICON_POOL, rarity, seed)
    elif slot == 'armor':
        icon = get_slot_rarity_icon('armor', rarity)
    elif slot == 'legs':
        icon = get_slot_rarity_icon('legs', rarity)
    if icon:
        if slot in ('ring', 'necklace'):
            kind = get_accessory_icon_kind(icon)
            if kind and kind != slot:
                icon = _safe_accessory_icon(slot, item)
        item['icon'] = icon
        item['icon_type'] = 'image'
    return item

# 非装备类物品蓝图：(item_id后缀, item_type, category, icon, subtype)
CONSUMABLE_BLUEPRINTS = [
    ('health_potion', 'consumable', 'potion', 'itembig_1002300001.png', 'health_potion'),
    ('mana_potion', 'consumable', 'potion', 'itembig_1002300002.png', 'mana_potion'),
    ('other_potion', 'consumable', 'potion', 'itembig_1003100001.png', 'other_potion'),
    ('gold', 'consumable', 'gold', 'itembig_1003000011.png', None),
    ('coins', 'consumable', 'coins', 'Money (2).png', None),
    ('food', 'consumable', 'food', DEFAULT_FOOD_ICON, None),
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
        'icon': '10644-1.png', 'base_price': 300,
        'stats': {'attack': 16, 'defense': 10, 'crit_rate': 4, 'lifesteal': 3},
        'element_dmg': {'poison': 10},
        'description': '镶嵌翠玉的银环，兼具攻击、防御与毒素附魔。',
    },
    # ===== 新头盔素材 =====
    {
        'id': 'helmet_ember', 'name': '赤炎的头盔', 'type': 'equipment',
        'category': 'helmet', 'slot': 'helmet', 'rarity': 'rare',
        'icon': '7178-1.png', 'base_price': 300,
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
        'icon': '6958-1.png', 'base_price': 300,
        'stats': {'defense': 30, 'max_hp': 80, 'max_mp': 35, 'elem_resist': 8},
        'element_dmg': {'ice': 10},
        'description': '霜蓝寒铁打造的头盔，提升冰霜伤害与元素抗性。',
    },
    {
        'id': 'helmet_plume', 'name': '苍羽的头盔', 'type': 'equipment',
        'category': 'helmet', 'slot': 'helmet', 'rarity': 'epic',
        'icon': '6938-1.png', 'base_price': 650,
        'stats': {'defense': 50, 'max_hp': 120, 'speed': 8, 'dodge_rate': 4},
        'element_dmg': {'lightning': 14},
        'description': '饰有苍羽的头盔，轻盈迅捷并强化雷电伤害。',
    },
    {
        'id': 'helmet_star', 'name': '寒星的头盔', 'type': 'equipment',
        'category': 'helmet', 'slot': 'helmet', 'rarity': 'uncommon',
        'icon': 'itembig_1001503011.png', 'base_price': 120,
        'stats': {'defense': 18, 'max_hp': 45, 'max_mp': 20, 'elem_resist': 4},
        'element_dmg': {'ice': 6},
        'description': '寒星点缀的头盔，适合前期提升生存与冰霜伤害。',
    },
    {
        'id': 'helmet_shadow', 'name': '幽影的头盔', 'type': 'equipment',
        'category': 'helmet', 'slot': 'helmet', 'rarity': 'rare',
        'icon': '7144-1.png', 'base_price': 300,
        'stats': {'defense': 26, 'max_hp': 60, 'lifesteal': 4, 'dodge_rate': 3},
        'element_dmg': {'shadow': 10},
        'description': '紫黑幽影笼罩的头盔，附带暗影伤害与吸血。',
    },
    {
        'id': 'helmet_amethyst', 'name': '紫金的头盔', 'type': 'equipment',
        'category': 'helmet', 'slot': 'helmet', 'rarity': 'epic',
        'icon': '7142-1.png', 'base_price': 650,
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
    # ===== 特殊武器素材（独立独特物品） =====
    {
        'id': 'weapon_crystal_sword', 'name': '霜晶长剑', 'type': 'equipment',
        'category': 'weapon', 'slot': 'weapon', 'subtype': 'sword', 'rarity': 'rare',
        'icon': '12322-1.png', 'base_price': 320,
        'stats': {'attack': 36, 'speed': 4, 'crit_rate': 4},
        'element_dmg': {'ice': 14},
        'description': '以寒冰水晶铸成的长剑，剑身流转着凛冽寒气。',
    },
    {
        'id': 'weapon_flame_sword', 'name': '炎魔长剑', 'type': 'equipment',
        'category': 'weapon', 'slot': 'weapon', 'subtype': 'sword', 'rarity': 'epic',
        'icon': '12671-1.png', 'base_price': 680,
        'stats': {'attack': 64, 'crit_rate': 5, 'crit_damage': 12},
        'element_dmg': {'fire': 20, 'lightning': 8},
        'description': '缠绕炎魔之力的魔剑，挥砍时带起灼热雷火。',
    },
    {
        'id': 'weapon_gold_staff', 'name': '炽金法杖', 'type': 'equipment',
        'category': 'weapon', 'slot': 'weapon', 'subtype': 'staff', 'rarity': 'epic',
        'icon': '12316-1.png', 'base_price': 680,
        'stats': {'attack': 40, 'max_mp': 65, 'skill_power_mult': 6},
        'element_dmg': {'fire': 18},
        'description': '黄金与赤焰锻造的法杖，能放大火焰法术的威力。',
    },
    {
        'id': 'weapon_thorn_bow', 'name': '荆棘长弓', 'type': 'equipment',
        'category': 'weapon', 'slot': 'weapon', 'subtype': 'bow', 'rarity': 'rare',
        'icon': '12348-1.png', 'base_price': 320,
        'stats': {'attack': 32, 'speed': 7, 'crit_rate': 3},
        'element_dmg': {'poison': 14},
        'description': '由剧毒荆棘弯成的长弓，箭矢附带麻痹毒素。',
    },
    # ===== 特殊防具与饰品素材（独立独特物品） =====
    {
        'id': 'armor_dragon', 'name': '龙鳞重甲', 'type': 'equipment',
        'category': 'armor', 'slot': 'armor', 'rarity': 'legendary',
        'icon': '7826-1.png', 'base_price': 1400,
        'stats': {'defense': 90, 'max_hp': 230, 'hp_regen': 3},
        'description': '以龙鳞与黄金打造的重甲，坚不可摧并持续恢复生命。',
    },
    {
        'id': 'helmet_phantom', 'name': '幽紫头盔', 'type': 'equipment',
        'category': 'helmet', 'slot': 'helmet', 'rarity': 'epic',
        'icon': '7456-1.png', 'base_price': 650,
        'stats': {'defense': 50, 'max_hp': 110, 'max_mp': 45, 'elem_resist': 8},
        'element_dmg': {'shadow': 12},
        'description': '紫金与幽影凝成的头盔，提升暗影伤害与元素抗性。',
    },
    {
        'id': 'boots_traveler', 'name': '旅者皮靴', 'type': 'equipment',
        'category': 'boots', 'slot': 'boots', 'rarity': 'uncommon',
        'icon': '10572-1.png', 'base_price': 120,
        'stats': {'defense': 16, 'speed': 5, 'dodge_rate': 3},
        'description': '结实耐用的旅行皮靴，提升速度与闪避能力。',
    },
    {
        'id': 'ring_dragon', 'name': '龙炎的戒指', 'type': 'equipment',
        'category': 'ring', 'slot': 'ring', 'rarity': 'legendary',
        'icon': '10576-1.png', 'base_price': 1500,
        'stats': {'attack': 35, 'defense': 20, 'crit_rate': 6, 'crit_damage': 15},
        'element_dmg': {'fire': 25},
        'description': '盘踞着赤龙之魂的传说戒指，蕴含狂暴的龙炎之力。',
    },
    {
        'id': 'necklace_glow', 'name': '流光的项链', 'type': 'equipment',
        'category': 'necklace', 'slot': 'necklace', 'rarity': 'epic',
        'icon': '10666-1.png', 'base_price': 650,
        'stats': {'max_hp': 100, 'max_mp': 55, 'speed': 6, 'skill_power_mult': 6},
        'element_dmg': {'lightning': 12},
        'description': '金色流光环绕的项链，提升技能效果与雷电伤害。',
    },
    # ===== 特殊消耗品与宝珠素材 =====
    {
        'id': 'potion_arcane', 'name': '秘法药水', 'type': 'consumable',
        'category': 'potion', 'rarity': 'rare', 'base_price': 130,
        'icon': 'itembig_1002300004.png',
        'effect': {'restore_mp': 60, 'buff_atk': 15, 'buff_duration': 3},
        'description': '恢复 60 点魔力，并在 3 回合内提升 15% 攻击力。',
    },
    {
        'id': 'potion_blood', 'name': '生命灵药', 'type': 'consumable',
        'category': 'potion', 'rarity': 'rare', 'base_price': 130,
        'icon': 'itembig_1003100003.png',
        'effect': {'heal': 140},
        'description': '浓稠鲜红的生命灵药，使用后恢复 140 点生命值。',
    },
    {
        'id': 'scroll_insight', 'name': '启示卷轴', 'type': 'consumable',
        'category': 'scroll', 'rarity': 'rare', 'base_price': 140,
        'icon': 'itembig_1012300401.png',
        'effect': {'exp': 150},
        'description': '铭刻古老启示的卷轴，研读后获得 150 点经验值。',
    },
    {
        'id': 'totem_dragon', 'name': '青龙徽记', 'type': 'consumable',
        'category': 'relic', 'rarity': 'epic', 'base_price': 200,
        'icon': 'itembig_310001.png',
        'effect': {'buff_atk': 15, 'buff_def': 15, 'buff_duration': 3},
        'description': '激发龙魂之力，3 回合内攻击力与防御力提升 15%。',
    },
    {
        'id': 'orb_mana', 'name': '碧海宝珠', 'type': 'consumable',
        'category': 'crystal', 'rarity': 'rare', 'base_price': 160,
        'icon': 'itembig_1012300413.png',
        'effect': {'restore_mp': 80},
        'description': '澄澈如海的宝珠，使用后恢复 80 点魔力值。',
    },
    {
        'id': 'orb_guard', 'name': '翠灵宝珠', 'type': 'consumable',
        'category': 'crystal', 'rarity': 'rare', 'base_price': 160,
        'icon': 'itembig_1012300423.png',
        'effect': {'buff_def': 25, 'buff_duration': 3},
        'description': '翠绿灵光流转的宝珠，使用后防御力提升 25%（3 回合）。',
    },
    {
        'id': 'orb_power', 'name': '赤焰宝珠', 'type': 'consumable',
        'category': 'crystal', 'rarity': 'rare', 'base_price': 160,
        'icon': 'itembig_1012300433.png',
        'effect': {'buff_atk': 25, 'buff_duration': 3},
        'description': '赤红焰光沸腾的宝珠，使用后攻击力提升 25%（3 回合）。',
    },
    {
        'id': 'orb_shadow', 'name': '紫幽宝珠', 'type': 'consumable',
        'category': 'crystal', 'rarity': 'epic', 'base_price': 220,
        'icon': 'itembig_1012300503.png',
        'effect': {'exp': 180},
        'description': '蕴含幽暗魔力的宝珠，研读后获得 180 点经验值。',
    },
    {
        'id': 'blood_essence', 'name': '龙血精华', 'type': 'consumable',
        'category': 'crystal', 'rarity': 'epic', 'base_price': 240,
        'icon': 'itembig_1012300601.png',
        'effect': {'heal': 220, 'buff_atk': 20, 'buff_duration': 3},
        'description': '凝聚龙血的精华，恢复 220 点生命并在 3 回合内提升 20% 攻击力。',
    },
    # ===== 神品锻造图纸（BOSS掉落，锻造神品武器材料） =====
    {
        'id': 'blueprint_divine_weapon', 'name': '神品锻造图纸', 'type': 'consumable',
        'category': 'blueprint', 'rarity': 'divine', 'base_price': 500,
        'buy_price': 500, 'sell_price': 100,
        'icon': 'itembig_1003000031.png',
        'effect': {},
        'description': '蕴含神品锻造秘法的图纸，可在锻造工坊中配合神铸精粹打造神品装备。',
    },
    # ===== 神铸精粹（分解非神品装备获得，神品锻造材料） =====
    {
        'id': 'forge_essence', 'name': '神铸精粹', 'type': 'material',
        'category': 'material', 'rarity': 'legendary', 'base_price': 120,
        'buy_price': 120, 'sell_price': 30,
        'icon': 'Dragonshard (2).png',
        'effect': {},
        'description': '由非神品装备分解而成的锻造精华，可在锻造工坊中作为打造神品装备的核心材料。',
    },
    # ===== BOSS精魄（BOSS掉落，打造首领级装备与饰品的特殊锻造材料） =====
    {
        'id': 'boss_essence', 'name': 'BOSS精魄', 'type': 'material',
        'category': 'material', 'rarity': 'legendary', 'base_price': 200,
        'buy_price': 200, 'sell_price': 50,
        'icon': 'itembig_1012300502.png',
        'effect': {},
        'description': 'BOSS陨落时凝结的特殊锻造核心，可在锻造工坊中打造首领级装备与饰品。',
    },
    # ===== 地区专属材料（地区刷怪/地区首领/地区事件产出，用于地区兑换） =====
    {
        'id': 'forest_spore', 'name': '幽林毒囊', 'type': 'material',
        'category': 'material', 'rarity': 'rare', 'base_price': 60,
        'buy_price': 60, 'sell_price': 15,
        'icon': 'gem_cluster_green.png', 'effect': {},
        'description': '幽暗森林中采集的剧毒囊，可在幽暗森林声望兑换中使用。',
    },
    {
        'id': 'volcano_core', 'name': '熔火余烬', 'type': 'material',
        'category': 'material', 'rarity': 'rare', 'base_price': 60,
        'buy_price': 60, 'sell_price': 15,
        'icon': 'itembig_1012300431.png', 'effect': {},
        'description': '熔火深渊中残留的炽热核心，可在熔火深渊声望兑换中使用。',
    },
    {
        'id': 'tundra_crystal', 'name': '霜寂冰晶', 'type': 'material',
        'category': 'material', 'rarity': 'rare', 'base_price': 60,
        'buy_price': 60, 'sell_price': 15,
        'icon': 'itembig_1012300101.png', 'effect': {},
        'description': '霜寂雪原凝结的寒冰晶体，可在霜寂雪原声望兑换中使用。',
    },
    {
        'id': 'highland_shard', 'name': '雷鸣碎晶', 'type': 'material',
        'category': 'material', 'rarity': 'rare', 'base_price': 60,
        'buy_price': 60, 'sell_price': 15,
        'icon': 'gem_shard_gold.png', 'effect': {},
        'description': '雷鸣高地雷击后留下的碎晶，可在雷鸣高地声望兑换中使用。',
    },
    {
        'id': 'crypt_dust', 'name': '墓园暗尘', 'type': 'material',
        'category': 'material', 'rarity': 'rare', 'base_price': 60,
        'buy_price': 60, 'sell_price': 15,
        'icon': 'itembig_1012300501.png', 'effect': {},
        'description': '暗影墓园中飘散的暗影尘埃，可在暗影墓园声望兑换中使用。',
    },
    {
        'id': 'desert_sunorb', 'name': '王陵日珠', 'type': 'material',
        'category': 'material', 'rarity': 'rare', 'base_price': 80,
        'buy_price': 80, 'sell_price': 20,
        'icon': 'gem_octa_gold.png', 'effect': {},
        'description': '炙沙王陵中凝聚日光的宝珠，可在炙沙王陵声望兑换中使用。',
    },
    {
        'id': 'ocean_pearl', 'name': '深海灵珠', 'type': 'material',
        'category': 'material', 'rarity': 'rare', 'base_price': 80,
        'buy_price': 80, 'sell_price': 20,
        'icon': 'gem_diamond_blue.png', 'effect': {},
        'description': '沉没深海中孕育的灵珠，可在沉没深海声望兑换中使用。',
    },
    {
        'id': 'sky_crystal', 'name': '苍穹雷晶', 'type': 'material',
        'category': 'material', 'rarity': 'rare', 'base_price': 80,
        'buy_price': 80, 'sell_price': 20,
        'icon': 'gem_spire_gold.png', 'effect': {},
        'description': '苍穹天阙雷云中凝结的晶石，可在苍穹天阙声望兑换中使用。',
    },
    # ===== 新下载装备素材（equip_*.png，每个图标对应一件独特装备） =====
    # --- 武器 ---
    {
        'id': 'weapon_flame_blade', 'name': '炎牙短刃', 'type': 'equipment',
        'category': 'weapon', 'slot': 'weapon', 'subtype': 'sword', 'rarity': 'rare',
        'icon': 'equip_101107.png', 'base_price': 320,
        'stats': {'attack': 34, 'speed': 6, 'crit_rate': 4},
        'element_dmg': {'fire': 14},
        'description': '刃身缠绕赤炎的短刃，轻巧锋利，适合近身突袭。',
    },
    {
        'id': 'weapon_frost_bow', 'name': '霜月长弓', 'type': 'equipment',
        'category': 'weapon', 'slot': 'weapon', 'subtype': 'bow', 'rarity': 'rare',
        'icon': 'equip_104007.png', 'base_price': 320,
        'stats': {'attack': 30, 'speed': 7, 'crit_rate': 3},
        'element_dmg': {'ice': 14},
        'description': '弓身如霜月般清冷的银弓，箭矢附带刺骨寒意。',
    },
    {
        'id': 'weapon_flame_bow', 'name': '焰羽长弓', 'type': 'equipment',
        'category': 'weapon', 'slot': 'weapon', 'subtype': 'bow', 'rarity': 'epic',
        'icon': 'equip_104107.png', 'base_price': 680,
        'stats': {'attack': 54, 'speed': 5, 'crit_rate': 5, 'crit_damage': 10},
        'element_dmg': {'fire': 20},
        'description': '形似展翼火鸟的长弓，拉弦时烈焰随箭矢迸发。',
    },
    {
        'id': 'weapon_blaze_bow', 'name': '炽羽长弓', 'type': 'equipment',
        'category': 'weapon', 'slot': 'weapon', 'subtype': 'bow', 'rarity': 'rare',
        'icon': 'equip_104107_2.png', 'base_price': 340,
        'stats': {'attack': 36, 'speed': 6, 'crit_rate': 4},
        'element_dmg': {'fire': 14},
        'description': '炽热羽翼装饰的长弓，射出的箭矢带着灼人热浪。',
    },
    {
        'id': 'weapon_moon_staff', 'name': '星月法杖', 'type': 'equipment',
        'category': 'weapon', 'slot': 'weapon', 'subtype': 'staff', 'rarity': 'epic',
        'icon': 'equip_106008.png', 'base_price': 680,
        'stats': {'attack': 42, 'max_mp': 70, 'skill_power_mult': 6},
        'element_dmg': {'ice': 18, 'lightning': 8},
        'description': '杖首凝着星月清辉的法杖，能显著放大元素法术的威力。',
    },
    {
        'id': 'weapon_flame_spear', 'name': '龙焰长枪', 'type': 'equipment',
        'category': 'weapon', 'slot': 'weapon', 'subtype': 'dao', 'rarity': 'epic',
        'icon': 'equip_106107.png', 'base_price': 700,
        'stats': {'attack': 62, 'crit_rate': 4, 'crit_damage': 10},
        'element_dmg': {'fire': 20},
        'description': '枪尖燃着龙焰的长枪，突刺时带起炽烈火光。',
    },
    {
        'id': 'weapon_hellfire_sword', 'name': '炎狱巨剑', 'type': 'equipment',
        'category': 'weapon', 'slot': 'weapon', 'subtype': 'sword', 'rarity': 'epic',
        'icon': 'equip_110107.png', 'base_price': 720,
        'stats': {'attack': 68, 'crit_rate': 5, 'crit_damage': 12},
        'element_dmg': {'fire': 22},
        'description': '剑刃如熔岩般赤红的巨剑，挥砍时留下灼烧的轨迹。',
    },
    {
        'id': 'weapon_amethyst_sword', 'name': '紫晶魔剑', 'type': 'equipment',
        'category': 'weapon', 'slot': 'weapon', 'subtype': 'sword', 'rarity': 'rare',
        'icon': 'equip_113007.png', 'base_price': 340,
        'stats': {'attack': 38, 'max_mp': 30, 'crit_rate': 5},
        'element_dmg': {'lightning': 12, 'shadow': 8},
        'description': '紫晶锻造的魔剑，剑身流转着雷光与暗影。',
    },
    {
        'id': 'weapon_holy_sword', 'name': '圣辉长剑', 'type': 'equipment',
        'category': 'weapon', 'slot': 'weapon', 'subtype': 'sword', 'rarity': 'legendary',
        'icon': 'equip_117007.png', 'base_price': 1450,
        'stats': {'attack': 96, 'crit_rate': 7, 'crit_damage': 16},
        'element_dmg': {'lightning': 24},
        'description': '圣光凝成的传说长剑，剑锋所指雷光破晓。',
    },
    {
        'id': 'weapon_crimson_sword', 'name': '赤渊魔剑', 'type': 'equipment',
        'category': 'weapon', 'slot': 'weapon', 'subtype': 'sword', 'rarity': 'epic',
        'icon': 'equip_118008.png', 'base_price': 700,
        'stats': {'attack': 66, 'crit_rate': 5, 'lifesteal': 3},
        'element_dmg': {'fire': 20, 'shadow': 10},
        'description': '自赤渊深处苏醒的魔剑，灼热剑芒中透着噬魂之力。',
    },
    {
        'id': 'weapon_bloodthorn_sword', 'name': '血棘魔剑', 'type': 'equipment',
        'category': 'weapon', 'slot': 'weapon', 'subtype': 'sword', 'rarity': 'epic',
        'icon': 'equip_120007.png', 'base_price': 690,
        'stats': {'attack': 64, 'crit_rate': 5, 'crit_damage': 12},
        'element_dmg': {'shadow': 18, 'poison': 8},
        'description': '布满血色尖棘的魔剑，剑锋带着暗影与毒素。',
    },
    # --- 护甲 ---
    {
        'id': 'armor_holy_robe', 'name': '圣纹法袍', 'type': 'equipment',
        'category': 'armor', 'slot': 'armor', 'rarity': 'rare',
        'icon': 'equip_106103.png', 'base_price': 300,
        'stats': {'defense': 28, 'max_hp': 70, 'max_mp': 40, 'elem_resist': 6},
        'element_dmg': {'fire': 8},
        'description': '织有圣纹的白金法袍，兼顾防护与魔力。',
    },
    {
        'id': 'armor_frost_plate', 'name': '霜蓝胸甲', 'type': 'equipment',
        'category': 'armor', 'slot': 'armor', 'rarity': 'rare',
        'icon': 'equip_110005.png', 'base_price': 320,
        'stats': {'defense': 34, 'max_hp': 90, 'elem_resist': 6},
        'element_dmg': {'ice': 10},
        'description': '寒铁打造的蓝银胸甲，触手冰凉且坚固耐用。',
    },
    {
        'id': 'armor_lion', 'name': '狮王胸甲', 'type': 'equipment',
        'category': 'armor', 'slot': 'armor', 'rarity': 'epic',
        'icon': 'equip_110103.png', 'base_price': 650,
        'stats': {'defense': 55, 'max_hp': 150, 'attack': 10},
        'description': '以黄金狮首装饰的重甲，威严肃穆，提供强大防护。',
    },
    {
        'id': 'armor_purple_gold', 'name': '紫金重甲', 'type': 'equipment',
        'category': 'armor', 'slot': 'armor', 'rarity': 'epic',
        'icon': 'equip_110105.png', 'base_price': 680,
        'stats': {'defense': 58, 'max_hp': 160, 'elem_resist': 8},
        'element_dmg': {'shadow': 10},
        'description': '紫金锻造的厚重铠甲，能抵御暗影侵蚀。',
    },
    {
        'id': 'armor_crimson_cloak', 'name': '赤影披风', 'type': 'equipment',
        'category': 'armor', 'slot': 'armor', 'rarity': 'rare',
        'icon': 'equip_120001.png', 'base_price': 300,
        'stats': {'defense': 20, 'max_hp': 55, 'speed': 6, 'dodge_rate': 4},
        'element_dmg': {'shadow': 8},
        'description': '赤黑相间的轻便披风，行动间如影随形。',
    },
    {
        'id': 'armor_shadow_robe', 'name': '幽紫法袍', 'type': 'equipment',
        'category': 'armor', 'slot': 'armor', 'rarity': 'epic',
        'icon': 'equip_289005.png', 'base_price': 650,
        'stats': {'defense': 42, 'max_hp': 110, 'max_mp': 60, 'skill_power_mult': 6},
        'element_dmg': {'shadow': 12},
        'description': '幽紫布料缝制的法袍，能增幅暗影法术。',
    },
    {
        'id': 'armor_starry_robe', 'name': '星夜法袍', 'type': 'equipment',
        'category': 'armor', 'slot': 'armor', 'rarity': 'rare',
        'icon': 'equip_289009.png', 'base_price': 320,
        'stats': {'defense': 30, 'max_hp': 80, 'max_mp': 45, 'elem_resist': 5},
        'element_dmg': {'lightning': 10},
        'description': '缀有星夜纹样的法袍，提升魔力与雷电伤害。',
    },
    # --- 头盔 ---
    {
        'id': 'helmet_flame_crown', 'name': '炎晶王冠', 'type': 'equipment',
        'category': 'helmet', 'slot': 'helmet', 'rarity': 'epic',
        'icon': 'equip_106101.png', 'base_price': 650,
        'stats': {'defense': 42, 'max_hp': 100, 'attack': 12, 'crit_rate': 4},
        'element_dmg': {'fire': 12},
        'description': '镶嵌炎晶的黄金王冠，攻防兼备并强化火焰伤害。',
    },
    {
        'id': 'helmet_lion', 'name': '狮王头盔', 'type': 'equipment',
        'category': 'helmet', 'slot': 'helmet', 'rarity': 'rare',
        'icon': 'equip_110101.png', 'base_price': 300,
        'stats': {'defense': 30, 'max_hp': 80, 'attack': 8},
        'description': '黄金狮首造型的头盔，威武坚固。',
    },
    {
        'id': 'helmet_moon_crown', 'name': '紫月头冠', 'type': 'equipment',
        'category': 'helmet', 'slot': 'helmet', 'rarity': 'rare',
        'icon': 'equip_114001.png', 'base_price': 300,
        'stats': {'defense': 26, 'max_hp': 70, 'max_mp': 35, 'elem_resist': 5},
        'element_dmg': {'shadow': 10},
        'description': '紫月造型的秘银头冠，提升魔力与暗影抗性。',
    },
    # --- 护腿 ---
    {
        'id': 'legs_platinum', 'name': '白金护腿', 'type': 'equipment',
        'category': 'legs', 'slot': 'legs', 'rarity': 'rare',
        'icon': '11091-1.png', 'base_price': 300,
        'stats': {'defense': 30, 'max_hp': 80, 'speed': 4},
        'description': '白金锻造的轻甲护腿，防护与灵活兼顾。',
    },
    {
        'id': 'legs_purple_gold', 'name': '紫金护腿', 'type': 'equipment',
        'category': 'legs', 'slot': 'legs', 'rarity': 'epic',
        'icon': '10873-1.png', 'base_price': 650,
        'stats': {'defense': 50, 'max_hp': 130, 'elem_resist': 7},
        'description': '紫金打造的厚重护腿，提供可靠的防护。',
    },
    # --- 靴子 ---
    {
        'id': 'boots_platinum', 'name': '白金战靴', 'type': 'equipment',
        'category': 'boots', 'slot': 'boots', 'rarity': 'rare',
        'icon': 'equip_106106.png', 'base_price': 300,
        'stats': {'defense': 22, 'max_hp': 60, 'speed': 6, 'dodge_rate': 3},
        'description': '白金锻造的厚底战靴，兼顾防护与机动。',
    },
    {
        'id': 'boots_purple_gold', 'name': '紫金战靴', 'type': 'equipment',
        'category': 'boots', 'slot': 'boots', 'rarity': 'epic',
        'icon': 'equip_110106.png', 'base_price': 650,
        'stats': {'defense': 32, 'max_hp': 100, 'speed': 8, 'dodge_rate': 4},
        'description': '紫金镶饰的重装战靴，稳步生风。',
    },
    # --- 项链 ---
    {
        'id': 'necklace_rune', 'name': '符文的项链', 'type': 'equipment',
        'category': 'necklace', 'slot': 'necklace', 'rarity': 'rare',
        'icon': '10602-1.png', 'base_price': 300,
        'stats': {'attack': 12, 'max_hp': 55, 'crit_rate': 3},
        'element_dmg': {'fire': 10},
        'description': '嵌有赤红符石的吊坠，能激发火焰之力。',
    },
    {
        'id': 'necklace_starlight', 'name': '星耀的项链', 'type': 'equipment',
        'category': 'necklace', 'slot': 'necklace', 'rarity': 'epic',
        'icon': '10648-1.png', 'base_price': 650,
        'stats': {'max_hp': 50, 'max_mp': 65, 'elem_damage_mult': 8},
        'element_dmg': {'lightning': 12},
        'description': '星辉流转的宝珠吊坠，提升魔力与元素伤害。',
    },
    {
        'id': 'necklace_dragon_soul', 'name': '龙魂的项链', 'type': 'equipment',
        'category': 'necklace', 'slot': 'necklace', 'rarity': 'epic',
        'icon': '10656-1.png', 'base_price': 680,
        'stats': {'defense': 16, 'max_hp': 110, 'max_mp': 50},
        'element_dmg': {'ice': 12},
        'description': '封存龙魂的蓝银吊坠，提供防护与寒冰之力。',
    },
    {
        'id': 'necklace_ghost', 'name': '幽魂的项链', 'type': 'equipment',
        'category': 'necklace', 'slot': 'necklace', 'rarity': 'epic',
        'icon': 'equip_189006.png', 'base_price': 650,
        'stats': {'attack': 18, 'max_hp': 60, 'lifesteal': 4},
        'element_dmg': {'shadow': 12},
        'description': '幽紫晶石镶嵌的吊坠，附带暗影伤害与吸血。',
    },
    {
        'id': 'necklace_mystic', 'name': '神秘的项链', 'type': 'equipment',
        'category': 'necklace', 'slot': 'necklace', 'rarity': 'uncommon',
        'icon': 'equip_189106.png', 'base_price': 120,
        'stats': {'max_hp': 45, 'max_mp': 28, 'speed': 4},
        'element_dmg': {'lightning': 6},
        'description': '紫金雕纹的古老吊坠，蕴含微弱雷光。',
    },
    {
        'id': 'necklace_apocalypse', 'name': '天启的项链', 'type': 'equipment',
        'category': 'necklace', 'slot': 'necklace', 'rarity': 'legendary',
        'icon': 'equip_189110.png', 'base_price': 1450,
        'stats': {'attack': 28, 'max_hp': 140, 'max_mp': 70, 'crit_rate': 6,
                  'elem_damage_mult': 12},
        'element_dmg': {'lightning': 18},
        'description': '蓝金晶石凝成的传说项链，带来天启般的雷霆之力。',
    },
    {
        'id': 'necklace_divine', 'name': '神明的项链', 'type': 'equipment',
        'category': 'necklace', 'slot': 'necklace', 'rarity': 'legendary',
        'icon': 'equip_289002.png', 'base_price': 1500,
        'stats': {'attack': 32, 'defense': 20, 'max_hp': 150, 'hp_regen': 4},
        'element_dmg': {'fire': 18},
        'description': '赤红神石镶嵌的传说项链，攻防与回复兼备。',
    },
    # --- 戒指 ---
    {
        'id': 'ring_divine', 'name': '神明的戒指', 'type': 'equipment',
        'category': 'ring', 'slot': 'ring', 'rarity': 'legendary',
        'icon': 'equip_289003.png', 'base_price': 1450,
        'stats': {'attack': 32, 'defense': 18, 'crit_rate': 6, 'crit_damage': 14},
        'element_dmg': {'fire': 20},
        'description': '赤金神石铸成的传说戒指，蕴含炽烈的神力。',
    },
    {
        'id': 'ring_emerald_shadow', 'name': '翠影的戒指', 'type': 'equipment',
        'category': 'ring', 'slot': 'ring', 'rarity': 'rare',
        'icon': 'equip_289007.png', 'base_price': 300,
        'stats': {'attack': 14, 'defense': 10, 'lifesteal': 3},
        'element_dmg': {'poison': 10},
        'description': '翠绿宝石戒指，附带毒素伤害与少量吸血。',
    },
    {
        'id': 'ring_radiant', 'name': '闪耀的戒指', 'type': 'equipment',
        'category': 'ring', 'slot': 'ring', 'rarity': 'uncommon',
        'icon': 'equip_289008.png', 'base_price': 120,
        'stats': {'attack': 10, 'speed': 3, 'crit_rate': 3},
        'element_dmg': {'lightning': 5},
        'description': '流转微光的金绿戒指，提升速度与暴击。',
    },
    {
        'id': 'ring_starlight', 'name': '星耀的戒指', 'type': 'equipment',
        'category': 'ring', 'slot': 'ring', 'rarity': 'rare',
        'icon': 'equip_289011.png', 'base_price': 320,
        'stats': {'attack': 16, 'max_mp': 30, 'crit_rate': 4},
        'element_dmg': {'ice': 10},
        'description': '蓝银星纹戒指，提升攻击、魔力与冰霜伤害。',
    },
    {
        'id': 'ring_holy', 'name': '圣光的戒指', 'type': 'equipment',
        'category': 'ring', 'slot': 'ring', 'rarity': 'epic',
        'icon': 'equip_289012.png', 'base_price': 650,
        'stats': {'attack': 22, 'defense': 12, 'max_hp': 70},
        'element_dmg': {'lightning': 14},
        'description': '蓝宝石圣环，攻防兼备并附带雷电之力。',
    },
]

# 食物子类型名称池（由 FOOD_SUBTYPE_INFO 派生，用于随机选名）
_FOOD_NAMES = {key: list(info.get('names', [])) for key, info in FOOD_SUBTYPE_INFO.items()}

# ============== 食物素材：55 道料理独立物品 + 245 张通用食物图标池 ==============
FOOD_DISH_ICON_DIR = 'food_dishes'
FOOD_POOL_ICON_DIR = 'food_pool'

# (名称, 稀有度, 效果, 基础买价, 描述)，顺序与 food_dishes/food_dish_XXX.png 一一对应
FOOD_DISH_DEFINITIONS = [
    ('一口肉', 'common', {'heal': 12}, 10, '一小口烤肉，刚好垫垫肚子。'),
    ('丸丸肉', 'common', {'heal': 15}, 12, '圆滚滚的肉丸，弹牙又多汁。'),
    ('保存用晒干肉', 'common', {'heal': 18}, 14, '风干保存的肉块，耐嚼且顶饱。'),
    ('冷掉的烤猪排', 'common', {'heal': 18}, 15, '放凉的烤猪排，油脂凝住但依然香。'),
    ('加入生鸡蛋的饮料水', 'uncommon', {'heal': 20, 'restore_mp': 15}, 35, '生鸡蛋兑入饮料，入口顺滑，提神醒脑。'),
    ('半熟的荷包蛋', 'common', {'heal': 15}, 12, '蛋白半熟、蛋黄流心，简单却暖胃。'),
    ('大块的肉', 'rare', {'heal': 55, 'buff_atk': 10, 'buff_duration': 3}, 110, '分量十足的大块肉，吃完浑身是劲。'),
    ('小点心肉', 'common', {'heal': 14}, 11, '切成小块的点心肉，一口一个。'),
    ('小的肉', 'common', {'heal': 12}, 10, '小小一块肉，聊胜于无。'),
    ('小面包', 'common', {'heal': 12, 'restore_mp': 5}, 12, '松软的小面包，配水更易下咽。'),
    ('干过头的鱼干', 'common', {'heal': 10}, 8, '晒得太干的鱼干，硬得有些费牙。'),
    ('年糕', 'common', {'heal': 18}, 14, '软糯的年糕，慢慢咀嚼有回甘。'),
    ('明太子黄瓜', 'uncommon', {'heal': 20, 'restore_mp': 12}, 32, '清脆黄瓜配咸鲜明太子，爽口开胃。'),
    ('晒过的保存用肉干', 'uncommon', {'heal': 28}, 30, '晒得恰到好处的肉干，越嚼越香。'),
    ('普通的纳豆', 'uncommon', {'heal': 22, 'restore_mp': 8}, 28, '拉丝的纳豆，味道普通但营养尚可。'),
    ('柔软手卷', 'uncommon', {'heal': 30, 'restore_mp': 10}, 38, '海苔裹着软糯米饭，入口即化。'),
    ('柔软的面包', 'uncommon', {'heal': 28}, 32, '刚出炉般柔软的面包，麦香扑鼻。'),
    ('柔软饭团', 'uncommon', {'heal': 32}, 36, '捏得松软的饭团，温润好入口。'),
    ('水煮肉跟青菜', 'uncommon', {'heal': 30, 'restore_mp': 8}, 40, '清淡的水煮肉配青菜，营养均衡。'),
    ('海星火焰', 'rare', {'heal': 45, 'buff_atk': 15, 'buff_duration': 3}, 120, '火辣辣的海星料理，吃下后斗志燃烧。'),
    ('海星饭', 'rare', {'heal': 60, 'restore_mp': 15}, 100, '海星与米饭同蒸，鲜味渗入每一粒米。'),
    ('温泉蛋', 'uncommon', {'heal': 26, 'restore_mp': 10}, 34, '温泉中煮出的溏心蛋，入口即化。'),
    ('烤焦的年糕', 'common', {'heal': 8}, 6, '外皮烤得焦黑，里面还剩一点软糯。'),
    ('烤鱼料理', 'rare', {'heal': 50, 'restore_mp': 20}, 105, '外酥里嫩的烤鱼，鲜香四溢。'),
    ('烧焦的烤猪排', 'common', {'heal': 10}, 8, '烤得过火的猪排，带着焦苦味。'),
    ('热腾腾的饭', 'uncommon', {'heal': 35, 'restore_mp': 10}, 42, '刚盛出的热饭，暖胃又暖心。'),
    ('煮过变色的鸡蛋', 'common', {'heal': 14}, 10, '煮得变了色的鸡蛋，味道还算正常。'),
    ('爱情御饭团', 'epic', {'heal': 90, 'restore_mp': 20, 'buff_atk': 12, 'buff_duration': 3}, 260, '倾注心意捏成的御饭团，吃下后勇气倍增。'),
    ('特制海星', 'epic', {'heal': 85, 'buff_atk': 20, 'buff_duration': 3}, 240, '精心调制的海星料理，鲜辣够劲。'),
    ('现有的蔬菜', 'common', {'heal': 15, 'restore_mp': 8}, 14, '手边现成的蔬菜，清爽解腻。'),
    ('生螃蟹球', 'uncommon', {'heal': 22, 'restore_mp': 10}, 32, '生腌的螃蟹球，鲜美中带点冒险。'),
    ('盐渍海星', 'uncommon', {'heal': 28, 'restore_mp': 12}, 32, '盐渍入味的海星，咸鲜耐存。'),
    ('破了的荷包蛋', 'common', {'heal': 8}, 6, '蛋黄已经破开，卖相不佳但还能吃。'),
    ('硬掉的荷包蛋', 'common', {'heal': 10}, 8, '放硬了的荷包蛋，口感有些干。'),
    ('硬的保存肉', 'common', {'heal': 15}, 12, '质地偏硬的保存肉，需要用力咀嚼。'),
    ('硬的面包', 'common', {'heal': 12}, 10, '放久了变硬的面包，勉强充饥。'),
    ('硬的饭', 'common', {'heal': 14}, 10, '冷硬的白饭，嚼起来格外费劲。'),
    ('稍甜的烫青菜', 'common', {'heal': 18, 'restore_mp': 8}, 16, '微甜的烫青菜，清淡中带一丝回甘。'),
    ('简单的肉饭', 'uncommon', {'heal': 32, 'restore_mp': 8}, 40, '肉片盖在热饭上，简单却满足。'),
    ('粘糊糊的饭', 'common', {'heal': 16}, 12, '煮得有些粘糊的饭，入口绵软。'),
    ('精心炖煮过的肉丸', 'rare', {'heal': 65, 'buff_def': 12, 'buff_duration': 3}, 120, '慢火炖煮的肉丸，扎实又暖身。'),
    ('细烤年糕', 'uncommon', {'heal': 26}, 30, '细火慢烤的年糕，外脆内软。'),
    ('美食汤', 'rare', {'heal': 70, 'restore_mp': 20, 'buff_def': 10, 'buff_duration': 3}, 140, '多种食材熬成的浓汤，一碗下肚浑身舒畅。'),
    ('胡椒海星', 'rare', {'heal': 50, 'buff_atk': 12, 'buff_duration': 3}, 115, '撒满胡椒的海星，辛香扑鼻。'),
    ('腐烂的纳豆', 'common', {'heal': 5}, 3, '气味刺鼻的纳豆，最好闭气吞下。'),
    ('花枝脚', 'uncommon', {'heal': 30, 'restore_mp': 12}, 38, '弹牙的花枝脚，鲜味十足。'),
    ('荷包蛋', 'common', {'heal': 16}, 12, '煎得金黄的荷包蛋，家常美味。'),
    ('蛋壳蒸', 'uncommon', {'heal': 32, 'restore_mp': 10}, 40, '以蛋壳为盅蒸出的蛋羹，细嫩滑口。'),
    ('蛋密汁', 'uncommon', {'heal': 30, 'restore_mp': 15}, 42, '淋上蜜汁的蛋料理，甜润滋补。'),
    ('蛋特选', 'rare', {'heal': 70, 'restore_mp': 25}, 130, '精选蛋料理，火候与调味都恰到好处。'),
    ('诡异的牛肉炖煮', 'rare', {'heal': 60, 'buff_atk': 15, 'buff_def': 10, 'buff_duration': 3}, 135, '色泽诡异的炖牛肉，却意外地大补。'),
    ('酸海苔', 'common', {'heal': 12, 'restore_mp': 8}, 12, '带着酸味的海苔，开胃提神。'),
    ('青蛙手卷', 'uncommon', {'heal': 28, 'restore_mp': 12}, 36, '包着青蛙肉的手卷，口感奇特。'),
    ('香喷喷的面包', 'uncommon', {'heal': 30}, 34, '香气扑鼻的面包，松软可口。'),
    ('黄金饭', 'legendary', {'heal': 200, 'restore_mp': 60, 'buff_atk': 20, 'buff_def': 15, 'buff_duration': 3}, 520, '金光闪闪的黄金饭，据说吃下后能获得一整天的好运与力量。'),
]

FOOD_DISH_TEMPLATES = []
for _dish_index, (_dish_name, _dish_rarity, _dish_effect, _dish_price, _dish_desc) in enumerate(FOOD_DISH_DEFINITIONS, 1):
    FOOD_DISH_TEMPLATES.append({
        'id': f'food_dish_{_dish_index:03d}',
        'name': _dish_name,
        'type': 'consumable',
        'category': 'food',
        'rarity': _dish_rarity,
        'icon': f'{FOOD_DISH_ICON_DIR}/food_dish_{_dish_index:03d}.png',
        'base_price': _dish_price,
        'effect': dict(_dish_effect),
        'description': _dish_desc,
    })


def _discover_food_icon_pool():
    """扫描通用食物图标池目录，返回相对 items 目录的图标路径列表。"""
    from settings import PATHS
    pool_dir = os.path.join(PATHS['ITEMS'], FOOD_POOL_ICON_DIR)
    if not os.path.isdir(pool_dir):
        return []
    return [
        f'{FOOD_POOL_ICON_DIR}/{filename}'
        for filename in sorted(os.listdir(pool_dir))
        if filename.lower().endswith('.png')
    ]


FOOD_ICON_POOL = _discover_food_icon_pool()

# 245 张通用食物图池按画面内容分类，名称从对应子类型名称池中选取，避免图标与名称错配。
# 键为子类型，值为源素材编号区间（含首尾）。
_FOOD_POOL_SUBTYPE_RANGES = {
    'meat': ['1006181', '1006565', '1006573-1006574', '1006577-1006578',
             '1006606', '1006617-1006619', '1006621-1006626', '1006628-1006641',
             '1006649', '1006652-1006665', '1006675', '1006687-1006688',
             '1006690-1006692', '1006699', '1006702', '1006918-1006962'],
    'seafood': ['1006568-1006572', '1006642-1006648', '1006650-1006651'],
    'fish': ['1006566', '1006682', '1006741-1006744'],
    'vegetable': ['1006536-1006537', '1006560-1006564', '1006575', '1006683',
                  '1006693-1006696', '1006698', '1006700', '1006746',
                  '1006748-1006750', '1006757-1006760'],
    'fruit': ['1006538-1006539', '1006697', '1006703-1006704',
              '1006737-1006740', '1006745', '1006751-1006756'],
    'mushroom': ['1006540', '1006747', '1006761-1006762'],
    'drink': ['1006557-1006559', '1006711-1006713', '1006989-1006995', '1007000'],
    'rice': ['1006567', '1006666-1006674', '1006709-1006710'],
    'dessert': ['1006576', '1006627'],
    'bread': ['1006579', '1006689', '1006701', '1006705-1006708'],
    'soup': ['1006580-1006605', '1006607-1006611', '1006620',
             '1006676-1006681', '1007001-1007003'],
    'egg': ['1006612-1006616', '1006684-1006686'],
}


def _expand_food_pool_ids(ranges):
    """把编号区间展开为相对 items 目录的图池路径。"""
    for item in ranges:
        if '-' in item:
            start, end = item.split('-', 1)
            for num in range(int(start), int(end) + 1):
                yield f'{FOOD_POOL_ICON_DIR}/food_pool_{num}.png'
        else:
            yield f'{FOOD_POOL_ICON_DIR}/food_pool_{item}.png'


_pool_icon_set = set(FOOD_ICON_POOL)
FOOD_POOL_SUBTYPE_ICONS = {}
FOOD_ICON_SUBTYPE = {}
for _food_subtype, _food_ranges in _FOOD_POOL_SUBTYPE_RANGES.items():
    _subtype_icons = [p for p in _expand_food_pool_ids(_food_ranges) if p in _pool_icon_set]
    FOOD_POOL_SUBTYPE_ICONS[_food_subtype] = _subtype_icons
    for _food_icon in _subtype_icons:
        FOOD_ICON_SUBTYPE[_food_icon] = _food_subtype

NEW_ITEM_TEMPLATES.extend(FOOD_DISH_TEMPLATES)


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


def generate_class_equipment(class_key, floor=1, rarity=None, slot=None, preferred_element=None):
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
    return instantiate_item_dict(item, preferred_element=preferred_element or CLASS_ELEMENT_PREFERENCE.get(class_key))


# 神品锻造武器子类型权重（仅列出需要随机化的职业，其余职业沿用职业专属武器）。
# 施法职业(死灵法师/牧师/法师)上调法杖与法器产出概率：
# 法器以法典(tome)与元素法杖(elemental_staff)实现，法杖为 staff。
DIVINE_WEAPON_SUBTYPE_WEIGHTS = {
    'necromancer': [('dagger', 30), ('staff', 45), ('tome', 15), ('elemental_staff', 10)],
    'priest': [('mace', 30), ('staff', 45), ('tome', 15), ('elemental_staff', 10)],
    'mage': [('staff', 40), ('elemental_staff', 25), ('tome', 35)],
}


def _pick_divine_weapon_subtype(class_key):
    """按职业权重挑选神品锻造武器的子类型；未配置职业沿用其专属武器子类型。"""
    weights = DIVINE_WEAPON_SUBTYPE_WEIGHTS.get(class_key)
    if weights:
        subtypes = [s for s, _ in weights]
        values = [w for _, w in weights]
        return random.choices(subtypes, weights=values, k=1)[0]
    config = CLASS_EQUIPMENT_CONFIG.get(class_key) or CLASS_EQUIPMENT_CONFIG.get('warrior', {})
    weapon_cfg = config.get('weapon') or {}
    return weapon_cfg.get('subtype', 'sword')


# ===== 各职业毕业神装（神品套装，仅通过神品锻造获得）=====
# 每职业 7 件：weapon/armor/helmet/legs/boots/ring/necklace。
# 件名职业专属，属性按神品基础值(150)倍率计算：扁平属性(攻/防/速/生命/魔力)为倍率，
# 其余百分比/特殊属性为直接数值；套装归属 divine_<class>，不参与随机掉落与商店。
CLASS_DIVINE_SETS = {
    'warrior': {
        'name': '铁血战神',
        'weapon_subtype': 'sword',
        'pieces': {
            'weapon': ('战神·不灭巨刃', {'attack': 1.45, 'defense': 0.40, 'max_hp': 2.2}),
            'armor': ('战神·龙鳞重铠', {'defense': 1.30, 'max_hp': 4.0, 'attack': 0.30}),
            'helmet': ('战神·铁血头盔', {'defense': 0.90, 'max_hp': 2.6, 'attack': 0.25}),
            'legs': ('战神·不屈护腿', {'defense': 1.05, 'max_hp': 3.0, 'attack': 0.25}),
            'boots': ('战神·踏阵战靴', {'defense': 0.65, 'max_hp': 2.0, 'speed': 0.35}),
            'ring': ('战神·战魂之戒', {'attack': 0.95, 'max_hp': 1.6, 'crit_rate': 5}),
            'necklace': ('战神·荣耀吊坠', {'attack': 0.75, 'max_hp': 2.8, 'dmg_reduction': 6}),
        },
    },
    'mage': {
        'name': '星界奥法',
        'weapon_subtype': 'staff',
        'pieces': {
            'weapon': ('奥法·星界法杖', {'attack': 0.95, 'max_mp': 3.4, 'defense': 0.25}),
            'armor': ('奥法·星纱法袍', {'defense': 0.85, 'max_hp': 2.4, 'max_mp': 2.2}),
            'helmet': ('奥法·星辉头冠', {'defense': 0.60, 'max_mp': 1.8, 'max_hp': 1.6}),
            'legs': ('奥法·星纹护腿', {'defense': 0.70, 'max_mp': 1.8, 'max_hp': 1.8}),
            'boots': ('奥法·星步长靴', {'defense': 0.45, 'max_mp': 1.2, 'speed': 0.25}),
            'ring': ('奥法·星核之戒', {'attack': 0.85, 'max_mp': 1.6, 'crit_rate': 4}),
            'necklace': ('奥法·星界吊坠', {'attack': 0.65, 'max_mp': 2.2, 'cooldown_reduction': 6}),
        },
    },
    'archer': {
        'name': '苍穹猎手',
        'weapon_subtype': 'bow',
        'pieces': {
            'weapon': ('猎手·苍穹长弓', {'attack': 1.35, 'speed': 0.45, 'crit_rate': 4}),
            'armor': ('猎手·风羽轻甲', {'defense': 0.95, 'max_hp': 2.6, 'speed': 0.20}),
            'helmet': ('猎手·鹰目头饰', {'defense': 0.65, 'max_hp': 1.8, 'crit_rate': 3}),
            'legs': ('猎手·追风护腿', {'defense': 0.75, 'max_hp': 2.0, 'speed': 0.20}),
            'boots': ('猎手·逐风战靴', {'defense': 0.50, 'max_hp': 1.6, 'speed': 0.35}),
            'ring': ('猎手·猎杀之戒', {'attack': 0.90, 'crit_rate': 6, 'crit_damage': 12}),
            'necklace': ('猎手·鹰眼吊坠', {'attack': 0.70, 'speed': 0.30, 'crit_damage': 15}),
        },
    },
    'priest': {
        'name': '圣辉天使',
        'weapon_subtype': 'mace',
        'pieces': {
            'weapon': ('圣辉·天使权杖', {'attack': 1.0, 'max_mp': 3.2, 'defense': 0.25}),
            'armor': ('圣辉·天使圣袍', {'defense': 0.95, 'max_hp': 3.0, 'max_mp': 1.6}),
            'helmet': ('圣辉·圣洁头冠', {'defense': 0.65, 'max_hp': 2.0, 'max_mp': 1.4}),
            'legs': ('圣辉·圣纹护腿', {'defense': 0.80, 'max_hp': 2.2, 'max_mp': 1.4}),
            'boots': ('圣辉·圣行战靴', {'defense': 0.50, 'max_hp': 1.6, 'max_mp': 1.0, 'speed': 0.20}),
            'ring': ('圣辉·祈祷之戒', {'attack': 0.80, 'max_mp': 1.4, 'hp_regen': 15}),
            'necklace': ('圣辉·庇佑吊坠', {'attack': 0.65, 'max_hp': 2.4, 'dmg_reduction': 5}),
        },
    },
    'necromancer': {
        'name': '冥河死君',
        'weapon_subtype': 'dagger',
        'pieces': {
            'weapon': ('死君·冥河之刃', {'attack': 1.25, 'max_mp': 2.2, 'lifesteal': 4}),
            'armor': ('死君·冥息法袍', {'defense': 0.85, 'max_hp': 2.4, 'max_mp': 2.0}),
            'helmet': ('死君·冥骨兜帽', {'defense': 0.60, 'max_mp': 1.6, 'max_hp': 1.6}),
            'legs': ('死君·冥纹护腿', {'defense': 0.70, 'max_hp': 1.8, 'max_mp': 1.6}),
            'boots': ('死君·冥行战靴', {'defense': 0.45, 'max_mp': 1.2, 'speed': 0.20}),
            'ring': ('死君·亡魂之戒', {'attack': 0.85, 'max_mp': 1.4, 'crit_damage': 15}),
            'necklace': ('死君·冥河吊坠', {'attack': 0.65, 'max_hp': 2.2, 'lifesteal': 4}),
        },
    },
    'assassin': {
        'name': '影舞夜枭',
        'weapon_subtype': 'dagger',
        'pieces': {
            'weapon': ('夜枭·影舞双刃', {'attack': 1.40, 'speed': 0.50, 'crit_rate': 5}),
            'armor': ('夜枭·夜行皮甲', {'defense': 0.85, 'max_hp': 2.2, 'dodge_rate': 4}),
            'helmet': ('夜枭·夜枭面罩', {'defense': 0.60, 'max_hp': 1.6, 'crit_rate': 3}),
            'legs': ('夜枭·影步护腿', {'defense': 0.70, 'max_hp': 1.8, 'speed': 0.20}),
            'boots': ('夜枭·无声战靴', {'defense': 0.45, 'max_hp': 1.4, 'speed': 0.40, 'dodge_rate': 3}),
            'ring': ('夜枭·暗杀之戒', {'attack': 0.90, 'crit_rate': 6, 'crit_damage': 12}),
            'necklace': ('夜枭·影舞吊坠', {'attack': 0.70, 'speed': 0.30, 'armor_pierce': 8}),
        },
    },
}
CLASS_DIVINE_SLOTS = ('weapon', 'armor', 'helmet', 'legs', 'boots', 'ring', 'necklace')
_DIVINE_FLAT_STATS = ('attack', 'defense', 'speed', 'max_hp', 'max_mp')
_DIVINE_SLOT_KIND_NAMES = {
    'weapon': '武器', 'armor': '护甲', 'helmet': '头盔', 'legs': '护腿',
    'boots': '战靴', 'ring': '戒指', 'necklace': '项链',
}


def get_class_divine_set_id(class_key):
    """返回职业毕业神装套装 id; 非配置职业返回 None。"""
    return f'divine_{class_key}' if class_key in CLASS_DIVINE_SETS else None


def _pick_class_divine_slot(class_key, slots, player=None):
    """在给定槽位集合内选择部件: 优先补齐玩家尚未拥有的本职业神装部件。"""
    owned = set()
    if player is not None:
        sid = get_class_divine_set_id(class_key)
        pools = list(getattr(player, 'inventory', None) or [])
        equipped = getattr(player, 'equipped_items', None) or {}
        pools.extend(v for v in equipped.values() if v)
        for it in pools:
            if isinstance(it, dict) and it.get('set_id') == sid and it.get('slot') in slots:
                owned.add(it.get('slot'))
    missing = [s for s in slots if s not in owned]
    return random.choice(missing) if missing else random.choice(list(slots))


def generate_class_divine_equipment(class_key, slot=None, floor=1, player=None):
    """生成指定职业的毕业神装部件（神品品质 + 职业专属套装）。

    slot 为 None 时随机选择；防具/饰品大类优先补齐玩家尚未拥有的部件。
    非配置职业返回 None。
    """
    conf = CLASS_DIVINE_SETS.get(class_key)
    if not conf:
        return None
    pieces = conf['pieces']
    if slot is None:
        slot = random.choice(CLASS_DIVINE_SLOTS)
    if slot not in pieces:
        return None
    piece_name, weights = pieces[slot]
    floor = max(1, int(floor or 1))
    scale = 1.0 + min(floor, 30) * 0.02  # 每层 +2%，最高 +60%
    base = 150 * 1.3
    stats = {}
    for stat, weight in weights.items():
        if stat in _DIVINE_FLAT_STATS:
            stats[stat] = max(1, int(base * weight * scale))
        else:
            stats[stat] = weight
    item_id = f"divine_{class_key}_{slot}_{floor}_{random.randint(1000, 9999)}"
    if slot == 'weapon':
        subtype = conf.get('weapon_subtype', 'sword')
        icon_file = FIXED_EQUIPMENT_ICONS['weapon'].get(subtype, FIXED_EQUIPMENT_ICONS['weapon']['sword'])
        item = {
            'id': item_id, 'name': piece_name, 'type': 'equipment', 'category': 'weapon',
            'rarity': 'divine', 'slot': 'weapon', 'stats': stats,
            'icon': icon_file, 'icon_type': 'image',
            'weapon_subtype': subtype,
            'weapon_subtype_name': _SUBTYPE_NAME_MAP.get(subtype, '武器'),
        }
    elif slot in ('armor', 'helmet', 'legs', 'boots'):
        icon_file = FIXED_EQUIPMENT_ICONS['slot'].get(slot, FIXED_EQUIPMENT_ICONS['slot']['armor'])
        item = {
            'id': item_id, 'name': piece_name, 'type': 'equipment', 'category': slot,
            'rarity': 'divine', 'slot': slot, 'stats': stats,
            'icon': icon_file, 'icon_type': 'image',
        }
    else:  # ring / necklace
        icon_file = FIXED_EQUIPMENT_ICONS['slot'].get(slot, FIXED_EQUIPMENT_ICONS['slot']['ring'])
        item = {
            'id': item_id, 'name': piece_name, 'type': 'equipment', 'category': slot,
            'rarity': 'divine', 'slot': slot, 'stats': stats,
            'icon': icon_file, 'icon_type': 'image',
            'accessory_subtype': slot,
            'accessory_subtype_name': {'ring': '戒指', 'necklace': '项链'}.get(slot, '饰品'),
        }
    # 元素伤害: 固定3种, 职业偏好元素必含且数值更高
    preferred = CLASS_ELEMENT_PREFERENCE.get(class_key)
    elems = list(_ELEMENT_NAMES_MAP.keys())
    others = [e for e in elems if e != preferred]
    if preferred in elems:
        chosen = [preferred] + random.sample(others, 2)
    else:
        chosen = random.sample(elems, 3)
    elem_dmg = {}
    for et in chosen:
        mult = 0.55 if et == preferred else random.uniform(0.30, 0.45)
        elem_dmg[et] = max(3, int(base * mult * scale))
    item['element_dmg'] = elem_dmg
    item['element_desc'] = "、".join(
        f"{_ELEMENT_NAMES_MAP.get(k, k)}+{v}" for k, v in elem_dmg.items())
    from data.classes import CLASSES
    class_name = CLASSES.get(class_key, {}).get('name', class_key)
    item['required_class'] = class_key
    item['set_id'] = get_class_divine_set_id(class_key)
    kind_name = _DIVINE_SLOT_KIND_NAMES.get(slot, '部件')
    item['description'] = (
        f"【神品·{class_name}毕业神装】{conf.get('name', '')}套装的{kind_name}，"
        f"仅可以神品锻造图纸与各地区材料打造。 附带{item['element_desc']}元素伤害。")
    _apply_buy_sell_price(item, int(2600 * scale))
    return item


def generate_divine_weapon(class_key, floor=1, player=None):
    """使用神品锻造图纸打造本职业毕业神装武器（神品品质，未知职业回退通用神品武器）。"""
    class_item = generate_class_divine_equipment(class_key, slot='weapon', floor=floor, player=player)
    if class_item is not None:
        return instantiate_item_dict(class_item, preferred_element=CLASS_ELEMENT_PREFERENCE.get(class_key))
    subtype = _pick_divine_weapon_subtype(class_key)
    item_id = f"divine_{class_key or 'unknown'}_{floor}_{random.randint(1000, 9999)}"
    if subtype == 'tome':
        # 法器：法典占武器槽，仅施法职业可用
        item = _generate_equipment(
            item_id, 'tome', FIXED_EQUIPMENT_ICONS['slot']['tome'], rarity='divine')
        item['weapon_subtype'] = '__tome__'
        item['weapon_subtype_name'] = _SUBTYPE_NAME_MAP['__tome__']
        item['icon_locked'] = True
    else:
        icon_file = FIXED_EQUIPMENT_ICONS['weapon'].get(
            subtype, FIXED_EQUIPMENT_ICONS['weapon']['sword'])
        item = _generate_equipment(item_id, 'weapon', icon_file, subtype=subtype, rarity='divine')

    floor = max(1, int(floor or 1))
    scale = 1.0 + min(floor, 30) * 0.02  # 每层 +2%，最高 +60%
    for stat in ('attack', 'defense', 'max_hp', 'max_mp', 'speed'):
        if stat in item.get('stats', {}):
            item['stats'][stat] = max(1, int(item['stats'][stat] * scale))
    elem_dmg = item.get('element_dmg') or {}
    if elem_dmg:
        for elem in list(elem_dmg):
            elem_dmg[elem] = max(1, int(elem_dmg[elem] * scale))
        item['element_desc'] = "、".join(
            f"{_ELEMENT_NAMES_MAP.get(k, k)}+{v}" for k, v in elem_dmg.items())
    desc = "【神品武器】以神品锻造图纸打造的神兵，蕴含无上威能。"
    if elem_dmg:
        desc += f" 附带{item['element_desc']}元素伤害。"
    item['description'] = desc
    _apply_buy_sell_price(item, int(item.get('buy_price', 1000) * scale))
    return instantiate_item_dict(item)


DIVINE_ARMOR_SLOTS = ('armor', 'helmet', 'legs', 'boots')
DIVINE_ACCESSORY_SLOTS = ('ring', 'necklace')


def _scale_divine_equipment(item, floor, desc):
    """神品防具/饰品的楼层缩放与描述写入（每层 +2%，最高 +60%）。"""
    floor = max(1, int(floor or 1))
    scale = 1.0 + min(floor, 30) * 0.02
    for stat in ('attack', 'defense', 'max_hp', 'max_mp', 'speed'):
        if stat in item.get('stats', {}):
            item['stats'][stat] = max(1, int(item['stats'][stat] * scale))
    elem_dmg = item.get('element_dmg') or {}
    if elem_dmg:
        for elem in list(elem_dmg):
            elem_dmg[elem] = max(1, int(elem_dmg[elem] * scale))
        item['element_desc'] = "、".join(
            f"{_ELEMENT_NAMES_MAP.get(k, k)}+{v}" for k, v in elem_dmg.items())
    text = desc
    if elem_dmg:
        text += f" 附带{item['element_desc']}元素伤害。"
    item['description'] = text
    _apply_buy_sell_price(item, int(item.get('buy_price', 1000) * scale))
    return item


def _add_divine_armor_elements(item, class_key=None):
    """神品护甲附带3种元素伤害，施法职业偏好元素优先。"""
    elems = list(_ELEMENT_NAMES_MAP.keys())
    preferred = CLASS_ELEMENT_PREFERENCE.get(class_key)
    if preferred in elems and random.random() < 0.6:
        chosen = [preferred] + random.sample([e for e in elems if e != preferred], 2)
    else:
        chosen = random.sample(elems, 3)
    base = item.get('stats', {}).get('defense', 150)
    item['element_dmg'] = {
        et: max(3, int(base * random.uniform(0.25, 0.45))) for et in chosen
    }


def generate_divine_armor(floor=1, slot=None, class_key=None, player=None):
    """使用神品锻造图纸打造一件本职业毕业神装防具（护甲/头盔/护腿/靴子）。

    未指定 slot 时优先补齐玩家尚未拥有的部件；非配置职业回退通用神品防具。
    """
    if class_key in CLASS_DIVINE_SETS:
        if slot not in DIVINE_ARMOR_SLOTS:
            slot = _pick_class_divine_slot(class_key, DIVINE_ARMOR_SLOTS, player)
        class_item = generate_class_divine_equipment(class_key, slot=slot, floor=floor, player=player)
        if class_item is not None:
            return instantiate_item_dict(class_item, preferred_element=CLASS_ELEMENT_PREFERENCE.get(class_key))
    if slot not in DIVINE_ARMOR_SLOTS:
        slot = random.choice(DIVINE_ARMOR_SLOTS)
    icon_file = FIXED_EQUIPMENT_ICONS['slot'].get(slot, FIXED_EQUIPMENT_ICONS['slot']['armor'])
    item_id = f"divine_armor_{slot}_{floor}_{random.randint(1000, 9999)}"
    item = _generate_equipment(item_id, slot, icon_file, rarity='divine')
    _add_divine_armor_elements(item, class_key)
    _scale_divine_equipment(item, floor, "【神品护甲】以神品锻造图纸打造的神甲，坚不可摧。")
    return instantiate_item_dict(item, preferred_element=CLASS_ELEMENT_PREFERENCE.get(class_key))


def generate_divine_accessory(floor=1, slot=None, class_key=None, player=None):
    """使用神品锻造图纸打造一件本职业毕业神装饰品（戒指/项链）。

    未指定 slot 时优先补齐玩家尚未拥有的部件；非配置职业回退通用神品饰品。
    """
    if class_key in CLASS_DIVINE_SETS:
        if slot not in DIVINE_ACCESSORY_SLOTS:
            slot = _pick_class_divine_slot(class_key, DIVINE_ACCESSORY_SLOTS, player)
        class_item = generate_class_divine_equipment(class_key, slot=slot, floor=floor, player=player)
        if class_item is not None:
            return instantiate_item_dict(class_item, preferred_element=CLASS_ELEMENT_PREFERENCE.get(class_key))
    if slot not in DIVINE_ACCESSORY_SLOTS:
        slot = random.choice(DIVINE_ACCESSORY_SLOTS)
    icon_file = FIXED_EQUIPMENT_ICONS['slot'].get(slot, FIXED_EQUIPMENT_ICONS['slot']['ring'])
    item_id = f"divine_accessory_{slot}_{floor}_{random.randint(1000, 9999)}"
    item = _generate_equipment(item_id, 'accessory', icon_file, subtype=slot, rarity='divine')
    _scale_divine_equipment(item, floor, "【神品饰品】以神品锻造图纸打造的神饰，蕴含无上灵韵。")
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
        if slot == 'weapon' and item.get('weapon_subtype') == 'dagger':
            item['icon'] = get_dagger_icon(item)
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


def _generate_equipment(item_id, slot, icon_name, subtype=None, rarity=None):
    """生成装备类物品。slot: weapon/armor/helmet/boots/ring/necklace。subtype: 武器或饰品子类型。"""
    if rarity is None:
        rarity = roll_rarity()
    base_stat = {'common': 5, 'uncommon': 12, 'rare': 25, 'epic': 50, 'legendary': 100, 'divine': 150}[rarity]
    stat_multiplier = {'common': 0.8, 'uncommon': 0.9, 'rare': 1.0, 'epic': 1.1, 'legendary': 1.2, 'divine': 1.3}.get(rarity, 1.0)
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
        elif subtype == 'elemental_staff':
            desc = f"一根{ITEM_RARITY[rarity]['name']}的元素法杖，流转着元素之力。"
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
    rarity_elem_chance = {'common': 0.15, 'uncommon': 0.25, 'rare': 0.40, 'epic': 0.60, 'legendary': 0.85, 'divine': 1.0}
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
        result['icon'] = get_tome_icon(result.get('name'), result.get('icon'))
    elif slot in ('weapon', 'ring', 'necklace') and random.random() < rarity_elem_chance.get(rarity, 0.15):
        elem_types = list(_ELEMENT_NAMES_MAP.keys())
        if rarity == 'divine':
            elem_count = 3
        else:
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
    adapt_equipment_icon(result)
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
        if subtype in FOOD_POOL_SUBTYPE_ICONS and FOOD_POOL_SUBTYPE_ICONS[subtype]:
            food_sub = subtype
            display_icon = random.choice(FOOD_POOL_SUBTYPE_ICONS[food_sub])
        elif FOOD_ICON_POOL:
            display_icon = random.choice(FOOD_ICON_POOL)
            food_sub = FOOD_ICON_SUBTYPE.get(display_icon, 'meat')
        else:
            display_icon = FIXED_EQUIPMENT_ICONS['consumable'].get('food', icon_name)
            food_sub = subtype or 'meat'
        names = FOOD_SUBTYPE_INFO.get(food_sub, {}).get('names') or _FOOD_NAMES.get(food_sub, ['食物'])
        prefix = random.choice(["新鲜的", "优质的", "美味的", "可口的"])
        name = f"{prefix}{random.choice(names)}"
        effect['heal'] = int(10 * rarity_mult)
        desc = f"食用后恢复 {effect['heal']} 点生命值。"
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
    # 通用装备每个槽位/子类型按固定顺序覆盖全部 5 档稀有度，避免随机漏掉传说模板
    _GENERIC_EQUIPMENT_RARITIES = ('common', 'uncommon', 'rare', 'epic', 'legendary')
    # 武器：每个子类型对应一个固定图标
    _BOSS_WEAPON_SUBTYPES = {'elemental_staff', 'stellar_sword', 'holy_sword'}
    for subtype, icon_file in FIXED_EQUIPMENT_ICONS['weapon'].items():
        if subtype in _BOSS_WEAPON_SUBTYPES:
            continue  # BOSS专属武器，不在通用物品池中生成
        if os.path.exists(os.path.join(items_dir, icon_file)):
            for v, rarity in enumerate(_GENERIC_EQUIPMENT_RARITIES):
                item_id = f"weapon_{subtype}" if v == 0 else f"weapon_{subtype}_{v}"
                if item_id not in ITEMS:
                    ITEMS[item_id] = _generate_equipment(item_id, 'weapon', icon_file, subtype=subtype, rarity=rarity)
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
            variant_count = 5 if slot == 'legs' else 6
            for v in range(variant_count):  # 前5个变体固定覆盖普通→传说，额外变体补充史诗档
                rarity = _GENERIC_EQUIPMENT_RARITIES[v] if v < len(_GENERIC_EQUIPMENT_RARITIES) else 'epic'
                item_id = f"{slot}_{v}"
                if item_id not in ITEMS:
                    ITEMS[item_id] = _generate_equipment(item_id, slot, icon_file, rarity=rarity)
                    new_count += 1

    # 饰品：每个子类型生成5个变体，固定覆盖普通→传说全部稀有度
    for acc_subtype, acc_info in ACCESSORY_SUBTYPE_INFO.items():
        actual_slot = acc_info.get('slot', 'ring')
        icon_file = FIXED_EQUIPMENT_ICONS['slot'].get(actual_slot, '')
        if icon_file and os.path.exists(os.path.join(items_dir, icon_file)):
            for v, rarity in enumerate(_GENERIC_EQUIPMENT_RARITIES):
                item_id = f"acc_{acc_subtype}" if v == 0 else f"acc_{acc_subtype}_{v}"
                if item_id not in ITEMS:
                    ITEMS[item_id] = _generate_equipment(item_id, 'accessory', icon_file, subtype=acc_subtype, rarity=rarity)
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
        is_image_icon = bool(icon_file) and '.' in str(icon_file)
        if is_image_icon and not os.path.exists(os.path.join(items_dir, icon_file)):
            continue
        item = copy.deepcopy(tpl)
        base_price = item.pop('base_price', 100)
        item['icon_type'] = 'image' if is_image_icon else 'text'
        if item.get('type') == 'equipment':
            elem_dmg = item.get('element_dmg') or {}
            if elem_dmg:
                item['element_desc'] = "、".join(
                    f"{_ELEMENT_NAMES_MAP.get(k, k)}+{v}" for k, v in elem_dmg.items())
            slot = item.get('slot')
            if slot in ('ring', 'necklace'):
                item['accessory_subtype'] = slot
                item['accessory_subtype_name'] = '戒指' if slot == 'ring' else '项链'
            if slot == 'weapon':
                wsub = item.get('subtype') or item.get('weapon_subtype')
                if wsub:
                    item['weapon_subtype'] = wsub
                    item['weapon_subtype_name'] = _SUBTYPE_NAME_MAP.get(wsub, '武器')
            item['icon_locked'] = True  # 新增素材专属装备保留其独特图标
            # 旧版护甲/头盔/护腿素材模板迁移到新图标，独特装备保留原图标
            adapt_equipment_icon(item)
        _apply_buy_sell_price(item, base_price)
        ITEMS[item_id] = item
        new_count += 1

# 启动时执行自动生成
discover_items()

