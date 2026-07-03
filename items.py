import random
import json
import os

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
}

EQUIPMENT_SLOTS = {
    'weapon': '武器',
    'armor': '护甲',
    'accessory': '饰品',
}

ITEMS = {
    'small_health_potion': {
        'id': 'small_health_potion',
        'name': '小型治疗药水',
        'type': 'consumable',
        'rarity': 'common',
        'description': '恢复30点HP',
        'effect': {'heal': 30},
        'icon': '00176.BMP',
        'icon_type': 'image',
        'buy_price': 20,
        'sell_price': 10,
    },
    'medium_health_potion': {
        'id': 'medium_health_potion',
        'name': '中型治疗药水',
        'type': 'consumable',
        'rarity': 'uncommon',
        'description': '恢复60点HP',
        'effect': {'heal': 60},
        'icon': '00177.BMP',
        'icon_type': 'image',
        'buy_price': 40,
        'sell_price': 20,
    },
    'large_health_potion': {
        'id': 'large_health_potion',
        'name': '大型治疗药水',
        'type': 'consumable',
        'rarity': 'rare',
        'description': '恢复100点HP',
        'effect': {'heal': 100},
        'icon': '00178.BMP',
        'icon_type': 'image',
        'buy_price': 80,
        'sell_price': 40,
    },
    'small_mp_potion': {
        'id': 'small_mp_potion',
        'name': '小型魔力药水',
        'type': 'consumable',
        'rarity': 'common',
        'description': '恢复20点MP',
        'effect': {'restore_mp': 20},
        'icon': '00180.BMP',
        'icon_type': 'image',
        'buy_price': 15,
        'sell_price': 8,
    },
    'medium_mp_potion': {
        'id': 'medium_mp_potion',
        'name': '中型魔力药水',
        'type': 'consumable',
        'rarity': 'uncommon',
        'description': '恢复40点MP',
        'effect': {'restore_mp': 40},
        'icon': '00181.BMP',
        'icon_type': 'image',
        'buy_price': 30,
        'sell_price': 15,
    },
    'large_mp_potion': {
        'id': 'large_mp_potion',
        'name': '大型魔力药水',
        'type': 'consumable',
        'rarity': 'rare',
        'description': '恢复80点MP',
        'effect': {'restore_mp': 80},
        'icon': '00182.BMP',
        'icon_type': 'image',
        'buy_price': 60,
        'sell_price': 30,
    },
    'iron_sword': {
        'id': 'iron_sword',
        'name': '铁剑',
        'type': 'equipment',
        'rarity': 'common',
        'slot': 'weapon',
        'description': '普通的铁制长剑',
        'stats': {'attack': 5},
        'icon': '00064.BMP',
        'icon_type': 'image',
        'buy_price': 50,
        'sell_price': 25,
    },
    'steel_sword': {
        'id': 'steel_sword',
        'name': '钢剑',
        'type': 'equipment',
        'rarity': 'uncommon',
        'slot': 'weapon',
        'description': '精良的钢制长剑',
        'stats': {'attack': 10},
        'icon': '00065.BMP',
        'icon_type': 'image',
        'buy_price': 120,
        'sell_price': 60,
    },
    'flame_sword': {
        'id': 'flame_sword',
        'name': '烈焰之剑',
        'type': 'equipment',
        'rarity': 'rare',
        'slot': 'weapon',
        'description': '燃烧着火焰的魔法剑',
        'stats': {'attack': 18},
        'icon': '00072.BMP',
        'icon_type': 'image',
        'buy_price': 300,
        'sell_price': 150,
    },
    'leather_armor': {
        'id': 'leather_armor',
        'name': '皮甲',
        'type': 'equipment',
        'rarity': 'common',
        'slot': 'armor',
        'description': '轻便的皮革护甲',
        'stats': {'defense': 3},
        'icon': '00115.BMP',
        'icon_type': 'image',
        'buy_price': 40,
        'sell_price': 20,
    },
    'chain_armor': {
        'id': 'chain_armor',
        'name': '锁子甲',
        'type': 'equipment',
        'rarity': 'uncommon',
        'slot': 'armor',
        'description': '由金属环编织的护甲',
        'stats': {'defense': 7},
        'icon': '00116.BMP',
        'icon_type': 'image',
        'buy_price': 100,
        'sell_price': 50,
    },
    'plate_armor': {
        'id': 'plate_armor',
        'name': '板甲',
        'type': 'equipment',
        'rarity': 'rare',
        'slot': 'armor',
        'description': '厚重的金属板甲',
        'stats': {'defense': 12},
        'icon': '00117.BMP',
        'icon_type': 'image',
        'buy_price': 250,
        'sell_price': 125,
    },
    'health_ring': {
        'id': 'health_ring',
        'name': '生命戒指',
        'type': 'equipment',
        'rarity': 'uncommon',
        'slot': 'ring',
        'description': '增加最大HP的戒指',
        'stats': {'max_hp': 20},
        'icon': '00130.BMP',
        'icon_type': 'image',
        'buy_price': 80,
        'sell_price': 40,
    },
    'power_amulet': {
        'id': 'power_amulet',
        'name': '力量护符',
        'type': 'equipment',
        'rarity': 'rare',
        'slot': 'necklace',
        'description': '增强攻击力的护符',
        'stats': {'attack': 5},
        'icon': '00140.BMP',
        'icon_type': 'image',
        'buy_price': 150,
        'sell_price': 75,
    },
    'gold_coin': {
        'id': 'gold_coin',
        'name': '金币袋',
        'type': 'consumable',
        'rarity': 'common',
        'description': '包含10-30金币',
        'effect': {'gold': (10, 30)},
        'icon': 'gold.png',
        'icon_type': 'image',
        'buy_price': 0,
        'sell_price': 0,
    },
    'crystal_shard': {
        'id': 'crystal_shard',
        'name': '水晶碎片',
        'type': 'material',
        'rarity': 'uncommon',
        'description': '蕴含魔力的水晶碎片',
        'icon': '00260.BMP',
        'icon_type': 'image',
        'buy_price': 30,
        'sell_price': 15,
    },
    'dragon_scale': {
        'id': 'dragon_scale',
        'name': '龙鳞',
        'type': 'material',
        'rarity': 'epic',
        'description': '珍贵的龙鳞',
        'icon': '00282.BMP',
        'icon_type': 'image',
        'buy_price': 200,
        'sell_price': 100,
    },
}

def get_item(item_id):
    """获取物品数据"""
    return ITEMS.get(item_id)

def create_item_instance(item_id, quantity=1):
    """创建物品实例"""
    item_data = ITEMS.get(item_id)
    if not item_data:
        return None
    return {
        'id': item_id,
        'name': item_data['name'],
        'type': item_data['type'],
        'rarity': item_data['rarity'],
        'icon': item_data['icon'],
        'quantity': quantity,
        **item_data,
    }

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

def get_random_item_id(item_type=None, ai_categories=None, rarities=None):
    candidates = []
    for item_id, item_data in ITEMS.items():
        if item_type and item_data.get('type') != item_type:
            continue
        if ai_categories and item_data.get('ai_category') not in ai_categories:
            continue
        if rarities and item_data.get('rarity') not in rarities:
            continue
        candidates.append(item_id)
    if not candidates:
        return None
    return random.choice(candidates)

def generate_shop_inventory(floor=1, count=24):
    shop_items = []
    equipment_categories = ('weapon', 'armor', 'shield', 'helmet', 'boots', 'accessory')
    consumable_categories = ('potion', 'food')
    max_rare_index = min(len(ITEM_RARITY) - 1, floor // 2 + 1)
    available_rarities = list(ITEM_RARITY.keys())[:max_rare_index + 1]
    for _ in range(count):
        if random.random() < 0.75:
            item_id = get_random_item_id('equipment', equipment_categories, available_rarities)
        else:
            item_id = get_random_item_id('consumable', consumable_categories, available_rarities)
        if not item_id:
            item_id = get_random_item_by_rarity(random.choice(available_rarities))
        item = create_item_instance(item_id) if item_id else None
        if item:
            price_scale = 1.0 + max(0, floor - 1) * 0.08
            item['buy_price'] = max(1, int(item.get('buy_price', 10) * price_scale))
            shop_items.append(item)
    return shop_items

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
    
    return False, "物品效果未知"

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
    
    player.equipped_items[target_slot] = item
    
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
    
    player.equipped_items[slot_name] = None
    
    if hasattr(player, 'inventory'):
        player.inventory.append(item)
    
    return True, f"卸下了 {item_data['name']}"

# ----------------- 自动生成物品逻辑 -----------------
# 自动生成物品所用的词库
ADJECTIVES = ["古老的", "闪耀的", "锋利的", "坚固的", "神秘的", "被遗忘的", "神圣的", "邪恶的", "破旧的", "精致的", "附魔的", "诅咒的", "光辉的", "暗影的", "史诗的", "陨星", "幽魂", "龙骨"]
WEAPON_NOUNS = ["长剑", "巨斧", "战锤", "匕首", "法杖", "长弓", "巨剑", "魔杖", "战矛", "刺剑"]
ARMOR_NOUNS = ["胸甲", "战甲", "长袍", "法衣", "皮甲", "锁甲", "板甲", "风衣"]
ACCESSORY_NOUNS = ["戒指", "项链", "护符", "挂坠", "手环", "徽章"]
HELMET_NOUNS = ["头盔", "头带", "战盔", "法冠", "面具", "兜帽"]
BOOTS_NOUNS = ["战靴", "皮靴", "法靴", "铁靴", "轻鞋"]
LEGS_NOUNS = ["护腿", "战裙", "长裤", "腿甲", "胫甲"]

CONFIG_DIR = os.path.join(os.path.dirname(__file__), 'config')
AI_ITEMS_DB_FILE = os.path.join(CONFIG_DIR, 'ai_items_db.json')
LEGACY_AI_ITEMS_DB_FILE = os.path.join(os.path.dirname(__file__), 'ai_items_db.json')
_AI_ITEMS_DB = None

def load_ai_items_db():
    global _AI_ITEMS_DB
    if _AI_ITEMS_DB is not None:
        return _AI_ITEMS_DB
    db_path = AI_ITEMS_DB_FILE
    if not os.path.exists(db_path) and os.path.exists(LEGACY_AI_ITEMS_DB_FILE):
        db_path = LEGACY_AI_ITEMS_DB_FILE
    if not os.path.exists(db_path):
        _AI_ITEMS_DB = {}
        return _AI_ITEMS_DB
    try:
        with open(db_path, 'r', encoding='utf-8') as f:
            _AI_ITEMS_DB = json.load(f)
    except (OSError, json.JSONDecodeError):
        _AI_ITEMS_DB = {}
    return _AI_ITEMS_DB

def get_ai_item_info(icon_name):
    return load_ai_items_db().get(icon_name)

def classify_icon_by_ai(icon_name):
    info = get_ai_item_info(icon_name)
    if not info:
        return None
    category = info.get('ai_category')
    if category == 'weapon':
        return 'equipment', 'weapon', random.choice(WEAPON_NOUNS)
    if category == 'armor':
        return 'equipment', 'armor', random.choice(ARMOR_NOUNS)
    if category == 'shield':
        return 'equipment', 'shield', random.choice(ARMOR_NOUNS)
    if category == 'helmet':
        return 'equipment', 'helmet', random.choice(HELMET_NOUNS)
    if category == 'boots':
        return 'equipment', 'boots', random.choice(BOOTS_NOUNS)
    if category == 'accessory':
        return 'equipment', 'accessory', random.choice(ACCESSORY_NOUNS)
    if category in ('potion', 'food', 'gold', 'book'):
        return 'consumable', category, category
    if category == 'material':
        return 'material', 'material', category
    return None

def add_ai_metadata(item_data, icon_name):
    info = get_ai_item_info(icon_name)
    if info:
        item_data['ai_category'] = info.get('ai_category')
        item_data['ai_confidence'] = info.get('confidence')
    return item_data

def classify_icon(icon_name):
    ai_classification = classify_icon_by_ai(icon_name)
    if ai_classification:
        return ai_classification
    import re
    if 'gold' in icon_name.lower():
        return 'consumable', 'gold', '金币'
    match = re.search(r'\d+', icon_name)
    if not match:
        return 'material', 'misc', '未知材料'
    num = int(match.group())
    
    if 1 <= num <= 63:
        return 'material', 'gem', random.choice(["灵石", "魔石", "水晶"])
    elif 64 <= num <= 73:
        return 'equipment', 'weapon', random.choice(["长剑", "巨剑", "刺剑"])
    elif 74 <= num <= 83:
        return 'equipment', 'weapon', random.choice(["巨斧", "战锤"])
    elif 84 <= num <= 88:
        return 'equipment', 'weapon', random.choice(["战矛", "长枪"])
    elif 89 <= num <= 94:
        return 'equipment', 'weapon', random.choice(["长弓", "短弓"])
    elif 95 <= num <= 100:
        return 'equipment', 'weapon', random.choice(["法杖", "魔杖"])
    elif 101 <= num <= 106:
        return 'equipment', 'armor', '盾牌'
    elif 107 <= num <= 114:
        return 'equipment', 'helmet', random.choice(["头盔", "战盔", "法冠", "兜帽"])
    elif 115 <= num <= 124:
        return 'equipment', 'armor', random.choice(["胸甲", "战甲", "长袍", "皮甲", "锁甲"])
    elif 125 <= num <= 129:
        return 'equipment', 'accessory', random.choice(["护符", "徽章", "手环"])
    elif 130 <= num <= 134:
        return 'equipment', 'ring', random.choice(["戒指", "指环"])
    elif 135 <= num <= 140:
        return 'equipment', 'necklace', random.choice(["项链", "挂坠"])
    elif 141 <= num <= 145:
        return 'equipment', 'boots', random.choice(["战靴", "皮靴", "法靴"])
    elif 146 <= num <= 175:
        return 'equipment', 'accessory', '饰品'
    elif 176 <= num <= 195:
        return 'consumable', 'potion', random.choice(["药水", "灵药", "合剂"])
    elif 196 <= num <= 210:
        return 'consumable', 'food', random.choice(["食物", "干粮"])
    elif 211 <= num <= 230:
        return 'consumable', 'book', random.choice(["技能书", "古卷"])
    elif 231 <= num <= 255:
        return 'material', 'gem', random.choice(["宝石", "珍珠"])
    elif 256 <= num <= 280:
        return 'material', 'ore', random.choice(["矿石", "锭"])
    elif 281 <= num <= 300:
        return 'material', 'monster_part', random.choice(["骨骸", "利齿", "兽皮"])
    else:
        slot_map = [
            ('equipment', 'weapon', '神秘武器'),
            ('equipment', 'armor', '神秘护甲'),
            ('equipment', 'accessory', '神秘饰品'),
            ('consumable', 'potion', '神秘药剂'),
            ('material', 'material', '神秘材料')
        ]
        return slot_map[num % len(slot_map)]

def generate_random_item_data(item_id, icon_name):
    item_type, slot_or_subtype, noun = classify_icon(icon_name)
    rarity = roll_rarity()
    
    if item_type == 'equipment':
        slot = slot_or_subtype
        if slot == 'shield': slot = 'armor' # 盾牌算作护甲
            
        adj = random.choice(ADJECTIVES)
        name = f"{adj}{noun}"
        
        # 基础属性基数
        base_stat = {
            'common': 5,
            'uncommon': 12,
            'rare': 25,
            'epic': 50,
            'legendary': 100
        }[rarity]
        
        stats = {}
        if slot == 'weapon':
            stats['attack'] = base_stat + random.randint(0, base_stat // 2)
        elif slot in ['armor', 'helmet', 'boots', 'legs']:
            stats['defense'] = base_stat + random.randint(0, base_stat // 2)
            if random.random() < 0.3:
                stats['max_hp'] = base_stat * 5
        else: # accessory, ring, necklace
            stat_types = ['attack', 'defense', 'speed', 'max_hp', 'max_mp']
            chosen_stat = random.choice(stat_types)
            if chosen_stat in ['max_hp', 'max_mp']:
                stats[chosen_stat] = base_stat * 4
            else:
                stats[chosen_stat] = base_stat
                
        desc = f"一件{ITEM_RARITY[rarity]['name']}的{noun}，散发着特殊的气息。"
        buy_price = base_stat * 10
        sell_price = buy_price // 2
        
        return add_ai_metadata({
            'id': item_id,
            'name': name,
            'type': 'equipment',
            'rarity': rarity,
            'slot': slot,
            'description': desc,
            'stats': stats,
            'icon': icon_name,
            'icon_type': 'image',
            'buy_price': buy_price,
            'sell_price': sell_price,
        }, icon_name)
    elif item_type == 'consumable':
        adj = random.choice(["神秘", "恢复", "魔力", "强化", "奇效"])
        name = f"{adj}{noun}"
        
        effect = {}
        if slot_or_subtype == 'gold':
            name = "金币袋"
            effect['gold'] = (100, 500)
            desc = "打开可以获得一些金币。"
        elif slot_or_subtype == 'food':
            effect['heal'] = 10 * {'common':1, 'uncommon':2, 'rare':5, 'epic':10, 'legendary':20}[rarity]
            desc = f"食用后恢复 {effect['heal']} 点生命值。"
        else:
            effect_roll = random.random()
            if effect_roll < 0.5:
                effect['heal'] = 20 * {'common':1, 'uncommon':2, 'rare':5, 'epic':10, 'legendary':20}[rarity]
                desc = f"使用后恢复 {effect['heal']} 点生命值。"
            else:
                effect['restore_mp'] = 15 * {'common':1, 'uncommon':2, 'rare':5, 'epic':10, 'legendary':20}[rarity]
                desc = f"使用后恢复 {effect['restore_mp']} 点魔法值。"
            
        return add_ai_metadata({
            'id': item_id,
            'name': name,
            'type': 'consumable',
            'rarity': rarity,
            'description': desc,
            'effect': effect,
            'icon': icon_name,
            'icon_type': 'image',
            'buy_price': 50,
            'sell_price': 25,
        }, icon_name)
    else:
        adj = random.choice(["奇异", "发光", "黯淡", "珍贵"])
        name = f"{adj}{noun}"
        return add_ai_metadata({
            'id': item_id,
            'name': name,
            'type': 'material',
            'rarity': rarity,
            'description': f"一种{ITEM_RARITY[rarity]['name']}的制作材料。",
            'icon': icon_name,
            'icon_type': 'image',
            'buy_price': 100,
            'sell_price': 50,
        }, icon_name)

def discover_items():
    from settings import PATHS
    import os
    items_dir = PATHS['ITEMS']
    if not os.path.exists(items_dir):
        return
        
    for filename in os.listdir(items_dir):
        if filename.lower().endswith('.bmp') or filename.lower().endswith('.png'):
            icon_name = filename
            item_id = f"item_{filename.split('.')[0]}"
            if item_id not in ITEMS:
                ITEMS[item_id] = generate_random_item_data(item_id, icon_name)

# 启动时执行自动生成
discover_items()
