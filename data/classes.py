# data/classes.py - 职业定义数据
# Phase 3: 数据层重构

CLASSES = {
    'warrior': {
        'name': '战士',
        'icon': '战',
        'description': '攻守兼备的近战职业，拥有高血量和强大的物理攻击',
        'stats': {'max_hp': 150, 'max_mp': 30, 'attack': 15, 'defense': 8, 'speed': 8},
        'skills': [
            {'name': '普通攻击', 'cost': 0, 'damage_mult': 1.0, 'type': 'physical'},
            {'name': '重击', 'cost': 8, 'damage_mult': 2.0, 'type': 'physical'},
            {'name': '旋风斩', 'cost': 15, 'damage_mult': 2.5, 'type': 'physical'},
            {'name': '治愈光环', 'cost': 12, 'heal_amount': 25, 'type': 'heal'},
            {'name': '盾墙', 'cost': 10, 'shield': 30, 'duration': 3, 'type': 'shield', 'desc': '获得护盾并提升防御'},
            {'name': '战吼', 'cost': 14, 'buff': 'atk_up', 'value': 40, 'duration': 3, 'type': 'buff', 'desc': '提升自身攻击力'},
            {'name': '破甲斩', 'cost': 12, 'damage_mult': 1.5, 'debuff': 'def_down', 'value': 40, 'duration': 3, 'type': 'debuff_damage', 'desc': '伤害并降低敌人防御'},
            {'name': '狂暴连击', 'cost': 20, 'damage_mult': 3.3, 'type': 'physical', 'combo_finisher': True, 'desc': '连击终结技，消耗连击造成巨额伤害'},
            {'name': '钢铁意志', 'cost': 16, 'heal_amount': 15, 'shield': 25, 'type': 'shield_heal', 'desc': '同时回血和获得护盾'},
            {'name': '反击风暴', 'cost': 14, 'hits': 4, 'damage_mult': 0.75, 'type': 'multi_hit', 'desc': '4次快速打击'},
        ]
    },
    'mage': {
        'name': '法师',
        'icon': '法',
        'description': '精通元素魔法的远程职业，拥有高伤害但防御较弱',
        'stats': {'max_hp': 80, 'max_mp': 100, 'attack': 20, 'defense': 3, 'speed': 10},
        'skills': [
            {'name': '普通攻击', 'cost': 0, 'damage_mult': 1.0, 'type': 'physical'},
            {'name': '火球术', 'cost': 10, 'damage_mult': 2.0, 'type': 'fire'},
            {'name': '冰霜新星', 'cost': 18, 'damage_mult': 2.9, 'type': 'ice'},
            {'name': '治疗术', 'cost': 15, 'heal_amount': 40, 'type': 'heal'},
            {'name': '雷电术', 'cost': 16, 'damage_mult': 2.6, 'type': 'lightning'},
            {'name': '剧毒云', 'cost': 14, 'poison': 12, 'duration': 3, 'type': 'poison', 'desc': '使敌人中毒持续掉血'},
            {'name': '奥术爆发', 'cost': 25, 'hits': 3, 'damage_mult': 1.1, 'type': 'multi_hit', 'desc': '连续攻击3次'},
            {'name': '元素风暴', 'cost': 30, 'damage_mult': 3.8, 'type': 'fire', 'combo_finisher': True, 'desc': '连击终结技，元素爆发'},
            {'name': '时空冻结', 'cost': 20, 'damage_mult': 0.5, 'debuff': 'atk_down', 'value': 50, 'duration': 4, 'type': 'debuff_damage', 'desc': '大幅降低敌人攻击并造成少量伤害'},
            {'name': '魔力护盾', 'cost': 18, 'shield': 50, 'duration': 4, 'type': 'shield', 'desc': '大量护盾保护'},
        ]
    },
    'archer': {
        'name': '弓箭手',
        'icon': '弓',
        'description': '身手敏捷的远程职业，拥有高速度和暴击能力',
        'stats': {'max_hp': 100, 'max_mp': 40, 'attack': 16, 'defense': 4, 'speed': 15},
        'skills': [
            {'name': '普通攻击', 'cost': 0, 'damage_mult': 1.0, 'type': 'physical'},
            {'name': '穿透箭', 'cost': 6, 'damage_mult': 1.8, 'type': 'physical'},
            {'name': '多重射击', 'cost': 12, 'hits': 2, 'damage_mult': 1.3, 'type': 'multi_hit', 'desc': '射出2支箭'},
            {'name': '闪避', 'cost': 8, 'buff': 'def_up', 'value': 50, 'duration': 2, 'type': 'buff', 'desc': '提升防御闪避'},
            {'name': '毒箭', 'cost': 10, 'damage_mult': 1.0, 'poison': 8, 'duration': 3, 'type': 'poison_damage', 'desc': '伤害并使敌人中毒'},
            {'name': '致盲射击', 'cost': 12, 'damage_mult': 1.2, 'debuff': 'atk_down', 'value': 35, 'duration': 3, 'type': 'debuff_damage', 'desc': '降低敌人攻击力'},
            {'name': '吸血箭', 'cost': 14, 'damage_mult': 2.0, 'drain': 0.5, 'type': 'drain', 'desc': '伤害并吸取50%为HP'},
            {'name': '流星箭雨', 'cost': 22, 'hits': 5, 'damage_mult': 1.3, 'type': 'multi_hit', 'combo_finisher': True, 'desc': '连击终结技，5箭齐发'},
            {'name': '致命一击', 'cost': 18, 'damage_mult': 3.0, 'type': 'physical', 'desc': '高伤害单体攻击'},
            {'name': '自然之力', 'cost': 15, 'heal_amount': 30, 'type': 'heal', 'desc': '恢复HP'},
        ]
    },
    'priest': {
        'name': '牧师',
        'icon': '牧',
        'description': '神圣的治疗者，拥有强大的恢复能力和辅助技能',
        'stats': {'max_hp': 90, 'max_mp': 120, 'attack': 12, 'defense': 5, 'speed': 7},
        'skills': [
            {'name': '普通攻击', 'cost': 0, 'damage_mult': 1.0, 'type': 'physical'},
            {'name': '圣光击', 'cost': 10, 'damage_mult': 1.6, 'type': 'lightning', 'desc': '召来圣光雷霆打击敌人'},
            {'name': '神圣之光', 'cost': 20, 'damage_mult': 2.2, 'type': 'fire', 'desc': '圣光化作炽焰灼烧敌人'},
            {'name': '治愈术', 'cost': 12, 'heal_amount': 50, 'type': 'heal'},
            {'name': '神圣护盾', 'cost': 15, 'shield': 40, 'duration': 3, 'type': 'shield', 'desc': '获得护盾'},
            {'name': '祝福', 'cost': 18, 'buff': 'atk_up', 'value': 30, 'duration': 4, 'type': 'buff', 'desc': '提升攻击力'},
            {'name': '净化', 'cost': 10, 'heal_amount': 30, 'cleanse': True, 'type': 'cleanse', 'desc': '治疗并清除负面状态'},
            {'name': '神圣审判', 'cost': 25, 'damage_mult': 3.3, 'type': 'lightning', 'combo_finisher': True, 'desc': '连击终结技，圣光雷霆裁决'},
            {'name': '冰霜圣歌', 'cost': 16, 'damage_mult': 1.6, 'type': 'ice', 'desc': '吟唱寒霜圣歌，伤害并削弱敌人'},
            {'name': '圣辉庇护', 'cost': 20, 'shield': 35, 'heal_amount': 20, 'type': 'shield_heal', 'desc': '护盾与治疗并存'},
        ]
    },
    'necromancer': {
        'name': '死灵法师',
        'icon': '灵',
        'description': '操纵暗影与亡灵的施法者，擅长暗影伤害、持续腐蚀和吸血',
        'stats': {'max_hp': 85, 'max_mp': 90, 'attack': 18, 'defense': 4, 'speed': 9},
        'skills': [
            {'name': '普通攻击', 'cost': 0, 'damage_mult': 1.0, 'type': 'physical', 'element': 'shadow', 'desc': '蕴含暗影之力的普通攻击'},
            {'name': '暗影箭', 'cost': 8, 'damage_mult': 2.0, 'type': 'shadow', 'desc': '凝聚暗影能量射向敌人'},
            {'name': '腐蚀诅咒', 'cost': 14, 'damage_mult': 1.4, 'poison': 15, 'duration': 4, 'type': 'poison_damage', 'element': 'shadow', 'desc': '暗影腐蚀敌人并使其中毒'},
            {'name': '吸血虹吸', 'cost': 12, 'damage_mult': 1.8, 'drain': 0.4, 'type': 'drain', 'element': 'shadow', 'desc': '以暗影吸取敌人生命值'},
            {'name': '灵魂爆裂', 'cost': 20, 'damage_mult': 2.8, 'type': 'shadow', 'desc': '引爆暗影灵魂造成重创'},
            {'name': '亡灵护盾', 'cost': 14, 'shield': 35, 'duration': 3, 'type': 'shield', 'desc': '黑暗护盾'},
            {'name': '虚弱诅咒', 'cost': 10, 'damage_mult': 0.8, 'debuff': 'atk_down', 'value': 40, 'duration': 3, 'type': 'debuff_damage', 'element': 'shadow', 'desc': '暗影诅咒大幅削弱敌人攻击'},
            {'name': '死亡凋零', 'cost': 28, 'damage_mult': 3.2, 'poison': 10, 'duration': 3, 'type': 'poison_damage', 'element': 'shadow', 'combo_finisher': True, 'desc': '连击终结技，暗影凋零'},
            {'name': '生命汲取', 'cost': 16, 'heal_amount': 25, 'type': 'heal', 'desc': '吸取生命恢复HP'},
            {'name': '骨之屏障', 'cost': 18, 'shield': 25, 'buff': 'def_up', 'value': 30, 'duration': 3, 'type': 'shield', 'desc': '骨头护盾提升防御'},
        ]
    },
    # 刺客: 2次转生解锁, 高暴击/高速度/高闪避
    'assassin': {
        'name': '刺客',
        'icon': '刺',
        'description': '来去如影的暗杀者，拥有极高的暴击、速度与闪避能力（2次转生解锁）',
        'stats': {'max_hp': 90, 'max_mp': 50, 'attack': 19, 'defense': 4, 'speed': 20},
        # 职业被动: 通过 _class_ 修饰符通道计入 get_talent_stat
        'passive': {'crit_rate': 15, 'crit_damage': 30, 'dodge_rate': 8},
        'skills': [
            {'name': '普通攻击', 'cost': 0, 'damage_mult': 1.0, 'type': 'physical'},
            {'name': '影袭', 'cost': 6, 'damage_mult': 1.9, 'type': 'physical', 'desc': '如影随形般突刺敌人'},
            {'name': '毒刃', 'cost': 10, 'damage_mult': 1.0, 'poison': 9, 'duration': 3, 'type': 'poison_damage', 'desc': '造成伤害并使敌人中毒'},
            {'name': '疾风连刺', 'cost': 12, 'hits': 3, 'damage_mult': 1.0, 'type': 'multi_hit', 'desc': '连续突刺3次'},
            {'name': '暗影步', 'cost': 8, 'buff': 'def_up', 'value': 45, 'duration': 2, 'type': 'buff', 'desc': '隐入暗影，大幅提升防御'},
            {'name': '割裂', 'cost': 12, 'damage_mult': 1.3, 'debuff': 'def_down', 'value': 35, 'duration': 3, 'type': 'debuff_damage', 'desc': '伤害并降低敌人防御'},
            {'name': '嗜血之刃', 'cost': 14, 'damage_mult': 2.0, 'drain': 0.5, 'type': 'drain', 'desc': '伤害并吸取50%伤害为HP'},
            {'name': '致命背刺', 'cost': 20, 'damage_mult': 3.2, 'type': 'physical', 'combo_finisher': True, 'desc': '连击终结技，致命一击'},
            {'name': '千影乱舞', 'cost': 24, 'hits': 5, 'damage_mult': 1.0, 'type': 'multi_hit', 'desc': '化身千影连续斩击5次'},
            {'name': '隐匿', 'cost': 16, 'heal_amount': 20, 'shield': 30, 'type': 'shield_heal', 'desc': '恢复HP并获得护盾'},
        ]
    },
}

# 元素设计原则: 纯伤害=1.0基准; 元素伤害附加效果=伤害系数下调
# 火=纯爆发、冰=削攻、雷=打断、暗影=侵蚀防御
ELEMENT_CONFIG = {
    'physical':  {'mult': 1.00, 'proc': None},
    'fire':      {'mult': 1.15, 'proc': None},
    'ice':       {'mult': 1.05, 'proc': {'status': 'atk_down', 'value': 20, 'duration': 2, 'chance': 0.30, 'name': '冰冻'}},
    'lightning': {'mult': 1.05, 'proc': {'status': 'stun', 'value': 0, 'duration': 1, 'chance': 0.20, 'name': '麻痹'}},
    'shadow':    {'mult': 1.10, 'proc': {'status': 'def_down', 'value': 20, 'duration': 2, 'chance': 0.30, 'name': '暗蚀'}},
}

# 技能解锁等级: 初始仅解锁前4个技能(普通攻击+3个基础技能), 其余技能随角色升级自动解锁
INITIAL_UNLOCKED_SKILL_COUNT = 4
SKILL_UNLOCK_LEVELS = [1, 1, 1, 1, 2, 4, 6, 8, 10, 12]

# 技能图标映射: 职业 -> 按技能顺序对应 assets/images/ui/skills/{id}.png
SKILL_ICON_IDS = {
    'warrior':     [28, 41, 62, 2, 19, 18, 83, 52, 43, 46],
    'mage':        [92, 12, 11, 2, 45, 5, 4, 51, 63, 19],
    'archer':      [10, 96, 9, 3, 97, 70, 91, 95, 6, 57],
    'priest':      [94, 2, 93, 57, 19, 7, 54, 35, 11, 43],
    'necromancer': [20, 85, 64, 13, 100, 19, 40, 5, 72, 1],
    'assassin':    [34, 38, 49, 23, 30, 75, 77, 82, 86, 90],
}
