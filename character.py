# character.py
import random
from utils import random_range, clamp

class Character:
    """角色基类"""
    def __init__(self, name, max_hp, max_mp, attack, defense, speed):
        self.name = name
        self.max_hp = max_hp
        self.hp = max_hp
        self.max_mp = max_mp
        self.mp = max_mp
        self.attack = attack
        self.defense = defense
        self.speed = speed
        self.level = 1
        self.exp = 0
        self.exp_to_next = 100
        self.is_alive = True
        self.buffs = []  # 状态效果
        
    def take_damage(self, damage):
        """受到伤害"""
        actual_damage = max(1, damage - self.defense // 2)
        self.hp -= actual_damage
        if self.hp <= 0:
            self.hp = 0
            self.is_alive = False
        return actual_damage
    
    def heal(self, amount):
        """治疗"""
        self.hp = min(self.max_hp, self.hp + amount)
        return amount
    
    def use_mp(self, amount):
        """消耗MP"""
        if self.mp >= amount:
            self.mp -= amount
            return True
        return False
    
    def restore_mp(self, amount):
        """恢复MP"""
        self.mp = min(self.max_mp, self.mp + amount)
        return amount
    
    def get_attack_power(self):
        """获取攻击力（含buff计算）"""
        base = self.attack + random_range(-2, 3)
        # 可以在这里添加buff加成
        return max(1, base)
    
    def get_defense(self):
        """获取防御力（含buff计算）"""
        return self.defense
    
    def is_dead(self):
        """是否死亡"""
        return not self.is_alive
    
    def gain_exp(self, amount):
        """获得经验值"""
        self.exp += amount
        while self.exp >= self.exp_to_next:
            self.level_up()
    
    def level_up(self):
        """升级"""
        self.exp -= self.exp_to_next
        self.level += 1
        self.exp_to_next = int(self.exp_to_next * 1.5)
        self.max_hp += random_range(8, 15)
        self.hp = self.max_hp
        self.max_mp += random_range(3, 8)
        self.mp = self.max_mp
        self.attack += random_range(1, 3)
        self.defense += random_range(1, 2)
        return True
    
    def to_dict(self):
        """序列化"""
        return {
            'name': self.name,
            'max_hp': self.max_hp,
            'hp': self.hp,
            'max_mp': self.max_mp,
            'mp': self.mp,
            'attack': self.attack,
            'defense': self.defense,
            'speed': self.speed,
            'level': self.level,
            'exp': self.exp,
            'exp_to_next': self.exp_to_next,
            'is_alive': self.is_alive
        }


CLASSES = {
    'warrior': {
        'name': '战士',
        'icon': '⚔',
        'description': '攻守兼备的近战职业，拥有高血量和强大的物理攻击',
        'stats': {'max_hp': 150, 'max_mp': 30, 'attack': 15, 'defense': 8, 'speed': 8},
        'skills': [
            {'name': '普通攻击', 'cost': 0, 'damage_mult': 1.0, 'type': 'physical'},
            {'name': '重击', 'cost': 8, 'damage_mult': 2.0, 'type': 'physical'},
            {'name': '旋风斩', 'cost': 15, 'damage_mult': 2.5, 'type': 'physical'},
            {'name': '治愈光环', 'cost': 12, 'heal_amount': 25, 'type': 'heal'},
        ]
    },
    'mage': {
        'name': '法师',
        'icon': '🧙',
        'description': '精通元素魔法的远程职业，拥有高伤害但防御较弱',
        'stats': {'max_hp': 80, 'max_mp': 100, 'attack': 20, 'defense': 3, 'speed': 10},
        'skills': [
            {'name': '普通攻击', 'cost': 0, 'damage_mult': 1.0, 'type': 'physical'},
            {'name': '火球术', 'cost': 10, 'damage_mult': 2.0, 'type': 'fire'},
            {'name': '冰霜新星', 'cost': 18, 'damage_mult': 2.8, 'type': 'ice'},
            {'name': '治疗术', 'cost': 15, 'heal_amount': 40, 'type': 'heal'},
        ]
    },
    'archer': {
        'name': '弓箭手',
        'icon': '🏹',
        'description': '身手敏捷的远程职业，拥有高速度和暴击能力',
        'stats': {'max_hp': 100, 'max_mp': 40, 'attack': 16, 'defense': 4, 'speed': 15},
        'skills': [
            {'name': '普通攻击', 'cost': 0, 'damage_mult': 1.0, 'type': 'physical'},
            {'name': '穿透箭', 'cost': 6, 'damage_mult': 1.8, 'type': 'physical'},
            {'name': '多重射击', 'cost': 12, 'damage_mult': 2.2, 'type': 'physical'},
            {'name': '闪避', 'cost': 8, 'damage_mult': 0.5, 'type': 'heal'},
        ]
    },
    'priest': {
        'name': '牧师',
        'icon': '✝',
        'description': '神圣的治疗者，拥有强大的恢复能力和辅助技能',
        'stats': {'max_hp': 90, 'max_mp': 120, 'attack': 10, 'defense': 5, 'speed': 7},
        'skills': [
            {'name': '普通攻击', 'cost': 0, 'damage_mult': 1.0, 'type': 'physical'},
            {'name': '圣光击', 'cost': 10, 'damage_mult': 1.5, 'type': 'physical'},
            {'name': '神圣之光', 'cost': 20, 'damage_mult': 2.0, 'type': 'physical'},
            {'name': '治愈术', 'cost': 12, 'heal_amount': 50, 'type': 'heal'},
        ]
    },
}

class Player(Character):
    """玩家类"""
    def __init__(self, name="勇者", char_class='warrior'):
        class_data = CLASSES.get(char_class, CLASSES['warrior'])
        stats = class_data['stats']
        super().__init__(name, max_hp=stats['max_hp'], max_mp=stats['max_mp'], 
                        attack=stats['attack'], defense=stats['defense'], speed=stats['speed'])
        self.gold = 0
        self.inventory = []
        self.skills = class_data['skills']
        self.selected_skill_index = 0
        self.char_class = char_class
        self.equipped_items = {
            'helmet': None,
            'armor': None,
            'legs': None,
            'boots': None,
            'weapon': None,
            'necklace': None,
            'ring': None,
        }
        
    def use_skill(self, skill_index, target):
        """使用技能"""
        if skill_index >= len(self.skills):
            return None, "技能不存在"
        
        skill = self.skills[skill_index]
        
        # 检查MP
        if skill.get('cost', 0) > 0:
            if not self.use_mp(skill['cost']):
                return None, f"MP不足！需要 {skill['cost']} MP"
        
        # 执行技能效果
        if skill['type'] == 'heal':
            heal_amount = skill.get('heal_amount', 20)
            actual = self.heal(heal_amount)
            return {'type': 'heal', 'amount': actual}, f"{self.name} 使用了 {skill['name']}，恢复了 {actual} HP"
        
        elif skill['type'] in ['physical', 'fire', 'ice', 'lightning']:
            # 计算伤害
            base_damage = self.get_attack_power()
            multiplier = skill.get('damage_mult', 1.0)
            damage = int(base_damage * multiplier)
            # 元素加成（简化）
            if skill['type'] == 'fire':
                damage = int(damage * 1.2)
            actual_damage = target.take_damage(damage)
            return {'type': 'damage', 'damage': actual_damage, 'skill_name': skill['name']}, \
                   f"{self.name} 使用 {skill['name']} 对 {target.name} 造成 {actual_damage} 点伤害"
        
        return None, "技能效果未知"


class Enemy(Character):
    """敌人类"""
    def __init__(self, name, max_hp, attack, defense, speed, exp_reward, gold_reward, image_name=None, floor_min=1, floor_max=20):
        super().__init__(name, max_hp, max_mp=20, attack=attack, defense=defense, speed=speed)
        self.exp_reward = exp_reward
        self.gold_reward = gold_reward
        self.ai_behavior = 'aggressive'
        self.image_name = image_name
        self.floor_min = floor_min
        self.floor_max = floor_max
        
    def ai_action(self, player):
        """AI决策，返回 (action_type, data, message)"""
        import random
        from utils import random_range
        
        # 随机选择行为
        actions = []
        
        # 攻击（基础概率）
        if self.hp > self.max_hp * 0.3:
            actions.append(('attack', None, f"{self.name} 发动攻击"))
        else:
            # 血量低时可能逃跑或防御
            if random.random() < 0.4:
                actions.append(('attack', None, f"{self.name} 垂死挣扎"))
            else:
                actions.append(('defend', None, f"{self.name} 进入防御姿态"))
        
        # 偶尔使用特殊技能（如果有）
        if hasattr(self, 'special_skill') and random.random() < 0.2:
            actions.append(('special', None, f"{self.name} 使用特殊技能"))
        
        # 选一个动作
        chosen = random.choice(actions) if actions else ('attack', None, f"{self.name} 攻击")
        
        if chosen[0] == 'attack':
            damage = self.get_attack_power()
            actual_damage = player.take_damage(damage)
            return 'attack', {'damage': actual_damage}, f"{self.name} 攻击了 {player.name}，造成 {actual_damage} 点伤害"
        
        elif chosen[0] == 'defend':
            # 防御：恢复少量HP或增加防御
            heal_amt = random_range(3, 8)
            self.heal(heal_amt)
            return 'defend', {'heal': heal_amt}, f"{self.name} 防御并恢复了 {heal_amt} HP"
        
        return 'attack', {}, f"{self.name} 攻击了 {player.name}"


import os

ENEMY_NAME_MAP = {
    'slime': '史莱姆', 'bat': '蝙蝠', 'goblin': '哥布林', 'skeleton': '骷髅',
    'ghost': '幽灵', 'zombie': '僵尸', 'wolf': '狼人', 'vampire': '吸血鬼',
    'gargoyle': '石像鬼', 'assassin': '刺客', 'hellhound': '地狱犬', 'death': '死神',
    'demon': '恶魔', 'spider': '蜘蛛', 'mage': '法师', 'dragon': '龙',
    'spirit': '精灵', 'giant': '巨人', 'knight': '骑士', 'lord': '领主',
    'elemental': '元素', 'fire': '火焰', 'ice': '冰霜', 'dark': '暗黑',
    'shadow': '暗影', 'king': '王', 'god': '神', 'angel': '天使',
    'snake': '蛇', 'pig': '猪妖', 'alchemic': '炼金魔', 'skyura': '天空女神',
    'necromancer': '死灵法师', 'bigdemon': '大恶魔', 'odragon': '远古龙',
    'pigdemon': '猪妖', 'brandung': '布兰德', 'purpledragon': '紫龙',
    'iron': '铁甲', 'steel': '钢甲', 'gold': '金甲', 'silver': '银甲',
    'bone': '骨', 'crystal': '水晶', 'night': '暗夜', 'storm': '风暴',
    'abyss': '深渊', 'undead': '亡灵', 'warrior': '战士', 'ninja': '忍者',
    'captain': '队长', 'leader': '首领', 'emperor': '皇帝', 'queen': '女皇',
    'destroyer': '毁灭', 'devil': '恶魔', 'fallen': '堕落',
    'ancient': '远古', 'elder': '古老', 'legendary': '传说', 'mythical': '神话',
    'acrophis': '巨蟒', 'adamngolem': '红土石魔', 'archeosaurus': '古蜥龙',
    'auspices': '神兽', 'avisdragon': '飞鸟龙', 'baldmonkey': '秃猴',
    'baretta': '巴雷塔', 'behemotking': '巨兽王', 'belfagel': '贝尔法格',
    'berserker': '狂战士', 'bewitchin': '魅惑魔女', 'bighorn': '大角羊',
    'biosoldier': '生化士兵', 'blackflame': '黑焰', 'blackwarlock': '黑巫师',
    'blindwolf': '盲狼', 'blizzard': '暴风雪', 'bloodslime': '血史莱姆',
    'bluedragon': '蓝龙', 'centipeeler': '蜈蚣精', 'cockataur': '鸡头兽',
    'cooldust': '寒尘', 'corvette': '护卫舰', 'crystaldragon': '水晶龙',
    'crystelle': '冰晶', 'cycloskull': '独眼骷髅', 'deserttorpedo': '沙漠鱼雷',
    'diablo': '暗黑破坏神', 'doublelizard': '双尾蜥蜴', 'dragonzombie': '僵尸龙',
    'drippy': '水滴怪', 'druid': '德鲁伊', 'dualknight': '双重骑士',
    'fallguard': '堕落守卫', 'fanwizard': '扇法师', 'fins': '鳍怪',
    'fishite': '鱼人', 'flare': '闪光', 'formunknown': '未知形态',
    'freeziabat': '冰冻蝙蝠', 'ghilacat': '吉拉猫', 'giantbird': '巨鸟',
    'gigas': '巨人', 'gloomwidow': '暗黑寡妇', 'grandmummy': '大木乃伊',
    'greatdragon': '巨龙', 'grenade': '榴弹怪', 'grimalkin': '黑猫',
    'harpy': '鹰身女妖', 'hyudra': '九头蛇', 'icesoldier': '冰霜士兵',
    'imp': '小鬼', 'irondress': '铁甲礼服', 'irongiant': '钢铁巨人',
    'killerbee': '杀人蜂', 'kuzer': '库泽', 'lamage': '拉玛吉',
    'lamia': '拉米亚', 'lilchariot': '小战车', 'lumberbeast': '伐木兽',
    'magicdragon': '魔法龙', 'mamon': '玛蒙', 'mechahead': '机械头',
    'metamorpha': '变形怪', 'mindflare': '心灵闪光', 'mithrildragon': '秘银龙',
    'mogeater': '噬魔者', 'mossfungus': '苔藓真菌', 'motordrive': '马达驱动',
    'mottletrap': '斑点陷阱', 'mummy': '木乃伊', 'neogarula': '新加拉',
    'neogigas': '新巨人', 'nile': '尼罗河', 'octofist': '八爪拳',
    'page': '书页', 'pantera': '黑豹', 'reddragon': '红龙',
    'reflectknight': '反射骑士', 'reflectmage': '反射法师', 'ricardmage': '里卡德法师',
    'rockstatue': '岩石雕像', 'ronkaknight': '龙骑士', 'sandbear': '沙熊',
    'sandcrawler': '沙爬虫', 'seadevil': '海魔', 'serpentina': '蛇女',
    'shadedancer': '暗影舞者', 'shellbear': '贝壳熊', 'shielddragon': '盾龙',
    'skelesaur': '骷髅龙', 'steelbat': '钢铁蝙蝠', 'stone': '石头',
    'stonegolem': '石头魔像', 'stonemask': '石面具', 'straycat': '流浪猫',
    'succor': '援助', 'succubus': '魅魔', 'sworddancer': '剑舞者',
    'sybaritic': '奢侈魔', 'tarantula': '狼蛛', 'toteavis': '托特鸟',
    'traveler': '旅者', 'trent': '树人', 'waterscorp': '水蝎',
    'yburn': '燃烧',
}

TYPE_KEYWORDS = {
    'dragon': {'category': 'dragon', 'modifiers': {'max_hp': 1.8, 'attack': 1.5, 'defense': 1.3, 'exp_reward': 2, 'gold_reward': 2}, 'floor_min': 10},
    'demon': {'category': 'demon', 'modifiers': {'max_hp': 1.4, 'attack': 1.4}, 'floor_min': 5},
    'mage': {'category': 'mage', 'modifiers': {'attack': 1.5, 'defense': 0.6}},
    'knight': {'category': 'knight', 'modifiers': {'defense': 1.6, 'speed': 0.7}},
    'giant': {'category': 'giant', 'modifiers': {'max_hp': 1.6, 'defense': 1.4, 'speed': 0.6}, 'floor_min': 8},
    'spirit': {'category': 'spirit', 'modifiers': {'speed': 1.6, 'defense': 0.7}},
    'king': {'category': 'king', 'modifiers': {'max_hp': 2, 'attack': 2, 'defense': 1.8, 'exp_reward': 2.5, 'gold_reward': 2.5}, 'floor_min': 15},
    'lord': {'category': 'lord', 'modifiers': {'max_hp': 2, 'attack': 2, 'defense': 1.8, 'exp_reward': 2.5, 'gold_reward': 2.5}, 'floor_min': 15},
    'god': {'category': 'god', 'modifiers': {'max_hp': 2.5, 'attack': 2.5, 'defense': 2, 'exp_reward': 3, 'gold_reward': 3}, 'floor_min': 18},
    'skeleton': {'category': 'skeleton', 'modifiers': {'max_hp': 0.8, 'attack': 1.1}},
    'zombie': {'category': 'zombie', 'modifiers': {'max_hp': 1.3, 'speed': 0.7}},
    'ghost': {'category': 'ghost', 'modifiers': {'max_hp': 0.7, 'speed': 1.3}},
    'wolf': {'category': 'wolf', 'modifiers': {'speed': 1.4, 'attack': 1.2}},
    'spider': {'category': 'spider', 'modifiers': {'speed': 1.2, 'attack': 1.3}},
    'snake': {'category': 'snake', 'modifiers': {'speed': 1.3, 'attack': 1.2}},
    'bat': {'category': 'bat', 'modifiers': {'speed': 1.5, 'defense': 0.8}},
    'slime': {'category': 'slime', 'modifiers': {'max_hp': 1.2, 'defense': 0.8}},
    'goblin': {'category': 'goblin', 'modifiers': {'speed': 1.2, 'attack': 0.9}},
    'necromancer': {'category': 'necromancer', 'modifiers': {'attack': 1.6, 'defense': 0.5}},
    'warrior': {'category': 'warrior', 'modifiers': {'attack': 1.3, 'defense': 1.2}},
    'ninja': {'category': 'ninja', 'modifiers': {'speed': 1.6, 'attack': 1.2, 'defense': 0.8}},
    'assassin': {'category': 'assassin', 'modifiers': {'speed': 1.5, 'attack': 1.4, 'defense': 0.7}},
    'elemental': {'category': 'elemental', 'modifiers': {'attack': 1.4, 'defense': 0.6}},
    'titan': {'category': 'titan', 'modifiers': {'max_hp': 2, 'attack': 1.8, 'defense': 1.6}, 'floor_min': 12},
}

def generate_enemy_name(base_name):
    """根据文件名生成敌人名称"""
    base_name_lower = base_name.lower()
    
    exact_matches = [k for k in ENEMY_NAME_MAP.keys() if k == base_name_lower]
    if exact_matches:
        return ENEMY_NAME_MAP[exact_matches[0]]
    
    longest_match = None
    max_length = 0
    for keyword in ENEMY_NAME_MAP.keys():
        if keyword in base_name_lower and len(keyword) > max_length:
            max_length = len(keyword)
            longest_match = keyword
    
    if longest_match:
        prefix = base_name_lower.replace(longest_match, '')
        
        prefix_map = {
            'blue': '蓝', 'red': '红', 'green': '绿', 'black': '黑', 'white': '白',
            'gold': '金', 'silver': '银', 'crystal': '水晶', 'magic': '魔法',
            'mithril': '秘银', 'shadow': '暗影', 'dark': '暗黑', 'great': '巨',
            'grand': '大', 'ancient': '远古', 'fire': '火', 'ice': '冰',
            'storm': '风暴', 'blood': '血', 'freezia': '冰冻', 'steel': '钢铁',
            'iron': '铁', 'stone': '石', 'rock': '岩石', 'sky': '天空',
            'sea': '海', 'sand': '沙', 'desert': '沙漠', 'water': '水',
            'night': '夜', 'blind': '盲', 'double': '双', 'dual': '双',
            'neog': '新', 'mega': '巨型', 'giant': '巨型', 'king': '王',
            'lord': '领主', 'emperor': '皇帝', 'queen': '女皇', 'god': '神',
        }
        
        for p_key, p_value in prefix_map.items():
            if prefix == p_key or (prefix and p_key in prefix):
                return p_value + ENEMY_NAME_MAP[longest_match]
        
        words = []
        current_word = ''
        for c in base_name:
            if c.isupper() and current_word:
                words.append(current_word.lower())
                current_word = c.lower()
            else:
                current_word += c.lower()
        if current_word:
            words.append(current_word)
        
        name_parts = []
        for word in words:
            if word in prefix_map:
                name_parts.append(prefix_map[word])
            elif word == longest_match:
                name_parts.append(ENEMY_NAME_MAP[word])
        
        if name_parts:
            return ''.join(name_parts)
    
    words = []
    current_word = ''
    for c in base_name:
        if c.isupper() and current_word:
            words.append(current_word.lower())
            current_word = c.lower()
        else:
            current_word += c.lower()
    if current_word:
        words.append(current_word)
    
    name_parts = []
    for word in words:
        if word in ENEMY_NAME_MAP:
            name_parts.append(ENEMY_NAME_MAP[word])
    
    return ''.join(name_parts) if name_parts else base_name

def calculate_enemy_stats(base_name):
    """根据文件名计算敌人属性"""
    base_name_lower = base_name.lower()
    
    difficulty = 1.0
    words = []
    current_word = ''
    for c in base_name:
        if c.isupper() and current_word:
            words.append(current_word.lower())
            current_word = c.lower()
        else:
            current_word += c.lower()
    if current_word:
        words.append(current_word)
    
    if 'dragon' in words:
        difficulty = 3.0
    elif 'king' in words or 'lord' in words:
        difficulty = 2.5
    elif 'giant' in words or 'gigas' in words:
        difficulty = 2.0
    elif 'demon' in words or 'devil' in words:
        difficulty = 1.8
    elif 'mage' in words or 'necromancer' in words or 'wizard' in words:
        difficulty = 1.5
    elif 'knight' in words or 'warrior' in words or 'berserker' in words:
        difficulty = 1.3
    elif 'wolf' in words or 'bear' in words or 'pantera' in words:
        difficulty = 1.1
    elif 'slime' in words or 'bat' in words or 'spider' in words or 'goblin' in words:
        difficulty = 0.7
    elif 'skeleton' in words or 'zombie' in words or 'ghost' in words or 'mummy' in words:
        difficulty = 0.9
    
    if 'great' in words or 'grand' in words or 'mega' in words:
        difficulty *= 1.3
    if 'dark' in words or 'black' in words or 'shadow' in words:
        difficulty *= 1.2
    if 'crystal' in words or 'magic' in words or 'mithril' in words:
        difficulty *= 1.4
    if 'ancient' in words or 'archeo' in words:
        difficulty *= 1.5
    
    max_hp = int(30 + difficulty * 50)
    attack = int(5 + difficulty * 10)
    defense = int(2 + difficulty * 5)
    speed = int(5 + difficulty * 3)
    
    exp_reward = int(15 + difficulty * 25)
    gold_reward = int(5 + difficulty * 15)
    
    floor_min = max(1, int(difficulty))
    floor_max = min(20, floor_min + 5)
    
    for keyword, type_info in TYPE_KEYWORDS.items():
        if keyword in base_name_lower:
            modifiers = type_info['modifiers']
            for stat, multiplier in modifiers.items():
                if stat in ['max_hp', 'attack', 'defense', 'speed']:
                    exec(f"{stat} = int({stat} * multiplier)")
                else:
                    exec(f"{stat} = int({stat} * multiplier)")
            if 'floor_min' in type_info:
                floor_min = max(floor_min, type_info['floor_min'])
    
    floor_max = max(floor_min + 3, min(20, floor_min + 5))
    
    return {
        'max_hp': max(10, max_hp),
        'attack': max(2, attack),
        'defense': max(1, defense),
        'speed': max(2, speed),
        'exp_reward': max(5, exp_reward),
        'gold_reward': max(2, gold_reward),
        'floor_min': floor_min,
        'floor_max': floor_max,
    }

def discover_enemies():
    """自动扫描enemies文件夹并生成敌人配置"""
    from settings import PATHS
    
    enemy_dir = PATHS['ENEMIES']
    config = {}
    
    if not os.path.exists(enemy_dir):
        return config
    
    for filename in os.listdir(enemy_dir):
        if filename.lower().endswith('.bmp'):
            image_name = filename.replace('.bmp', '')
        elif filename.lower().endswith('.png'):
            image_name = filename.replace('.png', '')
        else:
            continue
        
        name = generate_enemy_name(image_name)
        stats = calculate_enemy_stats(image_name)
        
        config[image_name] = {
            'name': name,
            **stats,
        }
    
    return config

ENEMY_CONFIG = discover_enemies()

def create_enemy_by_config(image_name):
    """根据配置创建敌人"""
    config = ENEMY_CONFIG.get(image_name)
    if not config:
        return None
    enemy = Enemy(
        name=config['name'],
        max_hp=config['max_hp'],
        attack=config['attack'],
        defense=config['defense'],
        speed=config['speed'],
        exp_reward=config['exp_reward'],
        gold_reward=config['gold_reward'],
        image_name=image_name,
        floor_min=config['floor_min'],
        floor_max=config['floor_max']
    )
    if config['exp_reward'] >= 200:
        enemy.special_skill = True
    return enemy

def get_random_enemy(floor=1):
    """根据层数随机生成敌人"""
    import random
    available_enemies = [
        img_name for img_name, config in ENEMY_CONFIG.items()
        if config['floor_min'] <= floor <= config['floor_max']
    ]
    if not available_enemies:
        available_enemies = list(ENEMY_CONFIG.keys())
    
    image_name = random.choice(available_enemies)
    return create_enemy_by_config(image_name)