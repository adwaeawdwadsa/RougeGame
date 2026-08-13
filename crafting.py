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
        'result_icon': '🧪',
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
        'result_icon': '🔵',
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
        'result_icon': '✨',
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
        'result_icon': '📖',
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
        'result_icon': '💪',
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
        'result_icon': '🛡',
        'result_rarity': 'uncommon',
    },
]


def get_recipes_by_category(category='all'):
    """按分类获取配方"""
    if category == 'all':
        return CRAFTING_RECIPES
    return [r for r in CRAFTING_RECIPES if r.get('category') == category]


def can_craft(recipe, player):
    """检查玩家是否满足锻造条件"""
    if player.gold < recipe['cost_gold']:
        return False, "金币不足"
    return True, "可以锻造"


def execute_craft(recipe, player, game_state):
    """执行锻造/合成，返回 (success, message, color)
    
    会消耗金币，并给予产出物品或属性强化。
    """
    ok, msg = can_craft(recipe, player)
    if not ok:
        return False, msg, (255, 120, 120)
    
    player.gold -= recipe['cost_gold']
    result_type = recipe.get('result_type', 'consumable')
    
    if result_type == 'consumable':
        # 合成消耗品
        item = {
            'id': f"crafted_{recipe['id']}_{random.randint(1000, 9999)}",
            'name': recipe['result_name'],
            'type': 'consumable',
            'category': 'potion',
            'rarity': recipe.get('result_rarity', 'common'),
            'icon': recipe.get('result_icon', '🧪'),
            'description': recipe.get('desc', ''),
            'effect': recipe.get('result_effect', {}),
            'buy_price': max(1, recipe['cost_gold'] // 2),
            'sell_price': max(1, recipe['cost_gold'] // 4),
            'quantity': 1,
        }
        player.inventory.append(item)
        from items import ITEMS
        ITEMS[item['id']] = dict(item)
        return True, f"成功合成 {item['icon']} {item['name']}！", (100, 255, 100)
    
    elif result_type == 'enhance':
        # 装备强化：随机选一件已装备的装备
        equipped = [(slot, item) for slot, item in player.equipped_items.items() if item]
        if not equipped:
            # 退还金币
            player.gold += recipe['cost_gold']
            return False, "你没有装备任何物品，无法强化！", (255, 120, 120)
        
        slot, item = random.choice(equipped)
        stat = recipe['enhance_stat']
        val = recipe['enhance_value']
        stats = item.get('stats', {})
        stats[stat] = stats.get(stat, 0) + val
        item['stats'] = stats
        
        stat_names = {'attack': '攻击力', 'defense': '防御力', 'max_hp': '最大HP', 'max_mp': '最大MP', 'speed': '速度'}
        return True, f"强化成功！{item.get('name', '装备')} 的{stat_names.get(stat, stat)} +{val}！", (255, 215, 0)
    
    elif result_type == 'forge_equipment':
        # 锻造装备
        from items import get_random_item_id, create_item_instance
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
        
        item_id = get_random_item_id(item_type='equipment', categories=categories, rarities=rarities)
        if item_id:
            item = create_item_instance(item_id)
            if item:
                player.inventory.append(item)
                return True, f"锻造出 {item['icon']} {item['name']}！", (255, 215, 0)
        
        # 兜底：生成一件随机装备
        from items import drop_random_item
        item = drop_random_item(floor)
        if item:
            player.inventory.append(item)
            return True, f"锻造出 {item['icon']} {item['name']}！", (255, 215, 0)
        
        player.gold += recipe['cost_gold']  # 退还
        return False, "锻造失败，材料不够...", (255, 120, 120)
    
    return False, "未知配方", (255, 120, 120)
