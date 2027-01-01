# crafting.py
"""锻造/合成系统 — 消耗多余材料、增加Build深度"""
import random


# ========== 锻造配方 ==========
# 每个配方：{'id', 'name', 'desc', 'cost_gold', 'materials': {item_id: count}, 'result': func(floor)->item_dict}

CRAFTING_RECIPES = [
    # === 消耗品合成 ===
    {
        'id': 'craft_healing_potion',
        'name': '合成治疗药水',
        'desc': '将草药合成强效治疗药水',
        'category': 'consumable',
        'cost_gold': 20,
        'result_type': 'consumable',
        'result_effect': {'heal': 80},
        'result_name': '强效治疗药水',
        'result_icon': '药',
        'result_rarity': 'uncommon',
    },
    {
        'id': 'craft_mana_potion',
        'name': '合成法力药水',
        'desc': '将魔力结晶合成强效法力药水',
        'category': 'consumable',
        'cost_gold': 20,
        'result_type': 'consumable',
        'result_effect': {'mana': 60},
        'result_name': '强效法力药水',
        'result_icon': '魔',
        'result_rarity': 'uncommon',
    },
    {
        'id': 'craft_elixir',
        'name': '合成万灵药',
        'desc': '同时恢复HP和MP的稀有药剂',
        'category': 'consumable',
        'cost_gold': 80,
        'result_type': 'consumable',
        'result_effect': {'heal': 120, 'mana': 80},
        'result_name': '万灵药',
        'result_icon': '灵',
        'result_rarity': 'rare',
    },
    {
        'id': 'craft_exp_book',
        'name': '合成经验之书',
        'desc': '阅读后获得大量经验',
        'category': 'consumable',
        'cost_gold': 100,
        'result_type': 'consumable',
        'result_effect': {'exp': 200},
        'result_name': '经验之书',
        'result_icon': '书',
        'result_rarity': 'rare',
    },
    
    # === 装备强化 ===
    {
        'id': 'enhance_attack',
        'name': '强化攻击附魔',
        'desc': '为一件已装备的装备附加攻击力',
        'category': 'enhance',
        'cost_gold': 50,
        'result_type': 'enhance',
        'enhance_stat': 'attack',
        'enhance_value': 5,
    },
    {
        'id': 'enhance_defense',
        'name': '强化防御附魔',
        'desc': '为一件已装备的装备附加防御力',
        'category': 'enhance',
        'cost_gold': 50,
        'result_type': 'enhance',
        'enhance_stat': 'defense',
        'enhance_value': 5,
    },
    {
        'id': 'enhance_hp',
        'name': '强化生命附魔',
        'desc': '为一件已装备的装备附加最大HP',
        'category': 'enhance',
        'cost_gold': 60,
        'result_type': 'enhance',
        'enhance_stat': 'max_hp',
        'enhance_value': 30,
    },
    {
        'id': 'enhance_speed',
        'name': '强化速度附魔',
        'desc': '为一件已装备的装备附加速度',
        'category': 'enhance',
        'cost_gold': 70,
        'result_type': 'enhance',
        'enhance_stat': 'speed',
        'enhance_value': 3,
    },
    
    # === 装备生成（消耗金币直接打造）===
    {
        'id': 'forge_weapon',
        'name': '锻造随机武器',
        'desc': '消耗金币打造一件随机武器',
        'category': 'forge',
        'cost_gold': 100,
        'result_type': 'forge_equipment',
        'forge_slot': 'weapon',
    },
    {
        'id': 'forge_armor',
        'name': '锻造随机护甲',
        'desc': '消耗金币打造一件随机护甲',
        'category': 'forge',
        'cost_gold': 100,
        'result_type': 'forge_equipment',
        'forge_slot': 'armor',
    },
    {
        'id': 'forge_accessory',
        'name': '锻造随机饰品',
        'desc': '消耗金币打造一件随机戒指或项链',
        'category': 'forge',
        'cost_gold': 120,
        'result_type': 'forge_equipment',
        'forge_slot': 'accessory',
    },
    {
        'id': 'forge_class_equipment',
        'name': '锻造职业专属装备',
        'desc': '消耗金币打造一件本职业专属武器或护甲',
        'category': 'forge',
        'cost_gold': 180,
        'result_type': 'forge_class_equipment',
    },
    # === 首领锻造（消耗BOSS掉落的BOSS精魄打造首领级装备/饰品）===
    {
        'id': 'forge_boss_weapon',
        'name': '首领锻造·武器',
        'desc': '消耗 2 个BOSS精魄与金币，打造一件本职业可用的传说武器',
        'category': 'forge',
        'cost_gold': 800,
        'materials': {'boss_essence': 2},
        'result_type': 'forge_boss_equipment',
        'forge_slot': 'weapon',
    },
    {
        'id': 'forge_boss_armor',
        'name': '首领锻造·防具',
        'desc': '消耗 2 个BOSS精魄与金币，打造一件本职业可用的传说防具',
        'category': 'forge',
        'cost_gold': 800,
        'materials': {'boss_essence': 2},
        'result_type': 'forge_boss_equipment',
        'forge_slot': 'armor',
    },
    {
        'id': 'forge_boss_accessory',
        'name': '首领锻造·饰品',
        'desc': '消耗 2 个BOSS精魄与金币，打造一件传说戒指或项链',
        'category': 'forge',
        'cost_gold': 600,
        'materials': {'boss_essence': 2},
        'result_type': 'forge_boss_equipment',
        'forge_slot': 'accessory',
    },
    {
        'id': 'forge_divine_weapon',
        'name': '打造神品武器',
        'desc': '消耗神品锻造图纸、30神铸精粹与3种地区材料，打造本职业毕业神装武器',
        'category': 'forge',
        'cost_gold': 2000,
        'materials': {'blueprint_divine_weapon': 1, 'forge_essence': 30,
                      'forest_spore': 2, 'highland_shard': 2, 'sky_crystal': 1},
        'result_type': 'forge_divine_weapon',
    },
    {
        'id': 'forge_divine_armor',
        'name': '打造神品护甲',
        'desc': '消耗神品锻造图纸、30神铸精粹与3种地区材料，打造本职业毕业神装防具（优先补齐未拥有部件）',
        'category': 'forge',
        'cost_gold': 2000,
        'materials': {'blueprint_divine_weapon': 1, 'forge_essence': 30,
                      'volcano_core': 2, 'crypt_dust': 2, 'ocean_pearl': 1},
        'result_type': 'forge_divine_armor',
    },
    {
        'id': 'forge_divine_accessory',
        'name': '打造神品饰品',
        'desc': '消耗神品锻造图纸、20神铸精粹与3种地区材料，打造本职业毕业神装饰品（优先补齐未拥有部件）',
        'category': 'forge',
        'cost_gold': 1600,
        'materials': {'blueprint_divine_weapon': 1, 'forge_essence': 20,
                      'tundra_crystal': 2, 'desert_sunorb': 2, 'sky_crystal': 1},
        'result_type': 'forge_divine_accessory',
    },
    # === 材料合成（分解装备获得的精粹可合成神品锻造图纸）===
    {
        'id': 'craft_divine_blueprint',
        'name': '合成神品锻造图纸',
        'desc': '消耗 60 神铸精粹与金币，合成一张神品锻造图纸（6层以上BOSS也会掉落）',
        'category': 'material',
        'cost_gold': 500,
        'materials': {'forge_essence': 60},
        'result_type': 'material',
        'result_item_id': 'blueprint_divine_weapon',
        'result_quantity': 1,
    },
    
    # === 消耗品升级 ===
    {
        'id': 'craft_buff_potion',
        'name': '合成力量药剂',
        'desc': '战斗中使用，攻击力提升20%（3回合）',
        'category': 'consumable',
        'cost_gold': 60,
        'result_type': 'consumable',
        'result_effect': {'buff_atk': 20, 'buff_duration': 3},
        'result_name': '力量药剂',
        'result_icon': '力',
        'result_rarity': 'uncommon',
    },
    {
        'id': 'craft_defense_potion',
        'name': '合成防御药剂',
        'desc': '战斗中使用，防御力提升20%（3回合）',
        'category': 'consumable',
        'cost_gold': 60,
        'result_type': 'consumable',
        'result_effect': {'buff_def': 20, 'buff_duration': 3},
        'result_name': '防御药剂',
        'result_icon': '盾',
        'result_rarity': 'uncommon',
    },
]


def get_recipes_by_category(category='all'):
    """按分类获取配方"""
    if category == 'all':
        return CRAFTING_RECIPES
    return [r for r in CRAFTING_RECIPES if r.get('category') == category]


def get_scaled_cost(recipe, floor=1, player=None):
    """锻造成本随层数膨胀，避免后期金币无效化；铁匠支线特权可享神品锻造 8 折。"""
    cost = recipe['cost_gold'] * (1.0 + max(0, floor - 1) * 0.1)
    if player is not None:
        try:
            from village_npcs import get_craft_discount
            cost *= get_craft_discount(player, recipe)
        except Exception:
            pass
    return max(1, int(cost))


def _after_craft_success(recipe, player, game_state, item=None):
    """锻造/强化成功后推进铁匠支线，并为神品装备附加铁匠特权额外词条。"""
    try:
        from village_npcs import record_blacksmith_work, add_extra_affix, get_perk
        record_blacksmith_work(player, game_state)
        if item is not None and get_perk(player, 'blacksmith_extra_affix'):
            if item.get('rarity') == 'divine' and add_extra_affix(item):
                game_state.add_log(f"【铁匠特权】{item.get('name', '神品')} 获得额外词条！", (255, 180, 100))
    except Exception:
        pass


def count_item_in_inventory(player, item_id):
    """统计背包中指定物品的总数量（按 quantity 累加）。"""
    total = 0
    for item in getattr(player, 'inventory', []):
        if item.get('id') == item_id:
            total += int(item.get('quantity', 1))
    return total


def get_missing_materials(recipe, player):
    """返回配方缺少的材料 {item_id: 缺少数量}。"""
    missing = {}
    for item_id, need in (recipe.get('materials') or {}).items():
        have = count_item_in_inventory(player, item_id)
        if have < need:
            missing[item_id] = need - have
    return missing


def consume_materials(player, recipe):
    """消耗配方所需材料，成功返回 True。"""
    for item_id, need in (recipe.get('materials') or {}).items():
        remaining = need
        for item in list(player.inventory):
            if remaining <= 0:
                break
            if item.get('id') != item_id:
                continue
            qty = int(item.get('quantity', 1))
            if qty > remaining:
                item['quantity'] = qty - remaining
                remaining = 0
            else:
                remaining -= qty
                player.inventory.remove(item)
        if remaining > 0:
            return False
    return True


def refund_materials(player, recipe):
    """锻造失败时退还已消耗的材料。"""
    from items import create_item_instance, add_item_instance_to_inventory
    for item_id, need in (recipe.get('materials') or {}).items():
        inst = create_item_instance(item_id, quantity=need)
        if inst:
            add_item_instance_to_inventory(player, inst)


def can_craft(recipe, player, floor=1):
    """检查玩家是否满足锻造条件（金币 + 材料）"""
    cost = get_scaled_cost(recipe, floor, player)
    if player.gold < cost:
        return False, "金币不足"
    materials = recipe.get('materials') or {}
    if materials:
        from items import get_item
        for item_id, need in materials.items():
            have = count_item_in_inventory(player, item_id)
            if have < need:
                item_name = (get_item(item_id) or {}).get('name', item_id)
                return False, f"缺少材料：{item_name} x{need - have}"
    return True, "可以锻造"


def execute_craft(recipe, player, game_state):
    """执行锻造/合成，返回 (success, message, color)

    会消耗金币与配方材料，并给予产出物品或属性强化。
    """
    floor = getattr(game_state, 'dungeon_floor', 1)
    ok, msg = can_craft(recipe, player, floor)
    if not ok:
        return False, msg, (255, 120, 120)

    cost = get_scaled_cost(recipe, floor, player)
    player.gold -= cost
    if recipe.get('materials') and not consume_materials(player, recipe):
        player.gold += cost
        return False, "材料不足，无法锻造", (255, 120, 120)
    result_type = recipe.get('result_type', 'consumable')
    
    if result_type == 'consumable':
        # 合成消耗品(固定 id, 同名合成品按 id 堆叠)
        item = {
            'id': f"crafted_{recipe['id']}",
            'name': recipe['result_name'],
            'type': 'consumable',
            'category': 'potion',
            'rarity': recipe.get('result_rarity', 'common'),
            'icon': recipe.get('result_icon', '药'),
            'description': recipe.get('desc', ''),
            'effect': recipe.get('result_effect', {}),
            'buy_price': max(1, recipe['cost_gold'] // 2),
            'sell_price': max(1, recipe['cost_gold'] // 4),
            'quantity': 1,
        }
        from items import add_item_instance_to_inventory
        item = add_item_instance_to_inventory(player, item)
        # 动态合成品不再注册进全局 ITEMS(避免表膨胀/ID碰撞/泄漏掉落池)
        from items import item_text_label
        return True, f"成功合成 {item_text_label(item)}！", (100, 255, 100)
    
    elif result_type == 'enhance':
        # 装备强化：随机选一件已装备的装备
        equipped = [(slot, item) for slot, item in player.equipped_items.items() if item]
        if not equipped:
            # 退还金币与材料
            player.gold += cost
            refund_materials(player, recipe)
            return False, "你没有装备任何物品，无法强化！", (255, 120, 120)
        
        slot, item = random.choice(equipped)
        stat = recipe['enhance_stat']
        val = recipe['enhance_value']
        stats = item.setdefault('stats', {})
        stats[stat] = stats.get(stat, 0) + val

        # 装备正穿着: 立即把增量结算到玩家身上(旧版要重穿才生效)。
        # 实例 stats 已与 ITEMS 模板隔离,强化不会污染同名装备;
        # 之后穿/脱统一走 _apply_item_contribution,天然对称。
        from items import _apply_flat_stat, _EQUIP_MODIFIER_STATS, _apply_modifier
        if stat in _EQUIP_MODIFIER_STATS:
            _apply_modifier(player, '_equip', stat, val)
        else:
            _apply_flat_stat(player, stat, val)

        stat_names = {'attack': '攻击力', 'defense': '防御力', 'max_hp': '最大HP', 'max_mp': '最大MP', 'speed': '速度'}
        _after_craft_success(recipe, player, game_state, item)
        return True, f"强化成功！{item.get('name', '装备')} 的{stat_names.get(stat, stat)} +{val}！", (255, 215, 0)
    
    elif result_type == 'forge_equipment':
        # 锻造装备
        from items import get_random_item_id, create_item_instance, item_text_label, CLASS_ELEMENT_PREFERENCE
        slot = recipe.get('forge_slot', 'weapon')
        
        slot_map = {
            'weapon': ['weapon'],
            'armor': ['armor', 'helmet', 'legs', 'boots'],
            'accessory': ['ring', 'necklace'],
        }
        categories = slot_map.get(slot, ['weapon'])
        
        # 根据楼层决定稀有度偏好
        floor = game_state.dungeon_floor
        if floor >= 5:
            rarities = ['uncommon', 'rare', 'epic']
        elif floor >= 3:
            rarities = ['common', 'uncommon', 'rare']
        else:
            rarities = ['common', 'uncommon']
        
        player_class = getattr(player, 'char_class', None)
        item_id = get_random_item_id(
            item_type='equipment', categories=categories, rarities=rarities,
            player_class=player_class)
        if item_id:
            item = create_item_instance(item_id, preferred_element=CLASS_ELEMENT_PREFERENCE.get(player_class))
            if item:
                player.inventory.append(item)
                _after_craft_success(recipe, player, game_state, item)
                return True, f"锻造出 {item_text_label(item)}！", (255, 215, 0)
        
        # 兜底：生成一件随机装备
        from items import drop_random_item
        item = drop_random_item(floor, player_class=getattr(player, 'char_class', None))
        if item:
            player.inventory.append(item)
            _after_craft_success(recipe, player, game_state, item)
            return True, f"锻造出 {item_text_label(item)}！", (255, 215, 0)
        
        player.gold += cost  # 退还
        refund_materials(player, recipe)
        return False, "锻造失败，材料不够...", (255, 120, 120)

    elif result_type == 'forge_class_equipment':
        # 锻造本职业专属装备
        from items import generate_class_equipment, item_text_label
        class_key = getattr(player, 'char_class', None)
        class_item = generate_class_equipment(class_key, floor)
        if class_item:
            player.inventory.append(class_item)
            _after_craft_success(recipe, player, game_state, class_item)
            return True, f"锻造出 {item_text_label(class_item)}！", (255, 215, 0)
        player.gold += cost  # 退还
        refund_materials(player, recipe)
        return False, "无法确定你的职业，锻造失败", (255, 120, 120)

    elif result_type == 'forge_divine_weapon':
        # 使用神品锻造图纸打造本职业神品武器
        from items import generate_divine_weapon, item_text_label
        class_key = getattr(player, 'char_class', None)
        divine_item = generate_divine_weapon(class_key, floor, player=player)
        if divine_item:
            _after_craft_success(recipe, player, game_state, divine_item)
            player.inventory.append(divine_item)
            return True, f"神品出世！锻造出 {item_text_label(divine_item)}！", (255, 80, 80)
        player.gold += cost
        refund_materials(player, recipe)
        return False, "无法确定你的职业，锻造失败", (255, 120, 120)

    elif result_type == 'forge_divine_armor':
        # 使用神品锻造图纸打造神品防具
        from items import generate_divine_armor, item_text_label
        class_key = getattr(player, 'char_class', None)
        divine_item = generate_divine_armor(floor, class_key=class_key, player=player)
        if divine_item:
            _after_craft_success(recipe, player, game_state, divine_item)
            player.inventory.append(divine_item)
            return True, f"神品出世！锻造出 {item_text_label(divine_item)}！", (255, 80, 80)
        player.gold += cost
        refund_materials(player, recipe)
        return False, "神品护甲锻造失败", (255, 120, 120)

    elif result_type == 'forge_divine_accessory':
        # 使用神品锻造图纸打造神品饰品
        from items import generate_divine_accessory, item_text_label
        class_key = getattr(player, 'char_class', None)
        divine_item = generate_divine_accessory(floor, class_key=class_key, player=player)
        if divine_item:
            _after_craft_success(recipe, player, game_state, divine_item)
            player.inventory.append(divine_item)
            return True, f"神品出世！锻造出 {item_text_label(divine_item)}！", (255, 80, 80)
        player.gold += cost
        refund_materials(player, recipe)
        return False, "神品饰品锻造失败", (255, 120, 120)

    elif result_type == 'forge_boss_equipment':
        # 使用BOSS精魄打造首领级传说装备/饰品
        from items import generate_boss_forged_equipment, item_text_label
        slot_kind = recipe.get('forge_slot', 'weapon')
        class_key = getattr(player, 'char_class', None)
        item = generate_boss_forged_equipment(floor, player_class=class_key, slot_kind=slot_kind)
        if item:
            player.inventory.append(item)
            _after_craft_success(recipe, player, game_state, item)
            return True, f"首领装备出世！锻造出 {item_text_label(item)}！", (255, 180, 60)
        player.gold += cost
        refund_materials(player, recipe)
        return False, "首领装备锻造失败", (255, 120, 120)

    elif result_type == 'material':
        # 合成材料/道具（如用神铸精粹合成神品锻造图纸）
        from items import add_item_to_inventory, get_item, item_text_label
        result_item_id = recipe.get('result_item_id')
        quantity = max(1, int(recipe.get('result_quantity', 1) or 1))
        if not result_item_id or not get_item(result_item_id):
            player.gold += cost
            refund_materials(player, recipe)
            return False, "未知的合成产物", (255, 120, 120)
        inst = add_item_to_inventory(player, result_item_id, quantity)
        if inst:
            return True, f"成功合成 {item_text_label(inst)} x{quantity}！", (255, 80, 80)
        player.gold += cost
        refund_materials(player, recipe)
        return False, "合成失败", (255, 120, 120)
    
    player.gold += cost
    refund_materials(player, recipe)
    return False, "未知配方", (255, 120, 120)
