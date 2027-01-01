# data/classes.py - 职业定义数据
# Phase 3: 数据层重构

CLASSES = {
    'warrior': {
        'name': '战士',
        'icon': '战',
        'description': '攻守兼备的近战职业，拥有高血量和强大的物理攻击；被动：伤害减免+8%、防御姿态强化+10%',
        'stats': {'max_hp': 150, 'max_mp': 30, 'attack': 15, 'defense': 8, 'speed': 8},
        'passive': {'dmg_reduction': 8, 'guard_bonus': 10},
        'skills': [
            {'name': '普通攻击', 'cost': 0, 'damage_mult': 1.0, 'type': 'physical'},
            {'name': '重击', 'cost': 8, 'damage_mult': 2.0, 'type': 'physical'},
            {'name': '旋风斩', 'cost': 15, 'damage_mult': 2.8, 'type': 'physical', 'aoe': True, 'desc': '群体攻击：横扫所有敌人'},
            {'name': '治愈光环', 'cost': 12, 'heal_amount': 25, 'type': 'heal'},
            {'name': '盾墙', 'cost': 10, 'shield': 30, 'duration': 3, 'type': 'shield', 'desc': '获得护盾并提升防御'},
            {'name': '战吼', 'cost': 14, 'buff': 'atk_up', 'value': 40, 'duration': 3, 'type': 'buff', 'desc': '提升自身攻击力'},
            {'name': '破甲斩', 'cost': 12, 'damage_mult': 1.5, 'debuff': 'def_down', 'value': 40, 'duration': 3, 'type': 'debuff_damage', 'desc': '伤害并降低敌人防御'},
            {'name': '狂暴连击', 'cost': 20, 'damage_mult': 3.3, 'type': 'physical', 'combo_finisher': True, 'desc': '连击终结技，消耗连击造成巨额伤害'},
            {'name': '钢铁意志', 'cost': 16, 'heal_amount': 15, 'shield': 25, 'type': 'shield_heal', 'desc': '同时回血和获得护盾'},
            {'name': '反击风暴', 'cost': 14, 'hits': 4, 'damage_mult': 0.65, 'type': 'multi_hit', 'aoe': True, 'desc': '4次快速打击，横扫所有敌人'},
        ]
    },
    'mage': {
        'name': '法师',
        'icon': '法',
        'description': '精通元素魔法的远程职业，拥有高伤害但防御较弱；被动：元素伤害+15%、元素穿透+10%',
        'stats': {'max_hp': 80, 'max_mp': 100, 'attack': 20, 'defense': 3, 'speed': 10},
        'passive': {'elem_damage_mult': 15, 'elem_penetration': 10},
        'skills': [
            {'name': '普通攻击', 'cost': 0, 'damage_mult': 1.0, 'type': 'physical'},
            {'name': '火球术', 'cost': 10, 'damage_mult': 2.0, 'type': 'fire'},
            {'name': '冰霜新星', 'cost': 18, 'damage_mult': 2.9, 'type': 'ice', 'aoe': True, 'desc': '群体攻击：寒霜席卷所有敌人'},
            {'name': '治疗术', 'cost': 15, 'heal_amount': 40, 'type': 'heal'},
            {'name': '雷电术', 'cost': 16, 'damage_mult': 2.6, 'type': 'lightning'},
            {'name': '剧毒云', 'cost': 14, 'poison': 12, 'duration': 3, 'type': 'poison', 'aoe': True, 'desc': '释放剧毒云雾，使所有敌人中毒持续掉血'},
            {'name': '奥术爆发', 'cost': 25, 'hits': 3, 'damage_mult': 0.9, 'type': 'multi_hit', 'desc': '连续攻击3次'},
            {'name': '元素风暴', 'cost': 30, 'damage_mult': 3.8, 'type': 'fire', 'combo_finisher': True, 'aoe': True, 'desc': '连击终结技，元素风暴席卷所有敌人'},
            {'name': '时空冻结', 'cost': 20, 'damage_mult': 0.5, 'debuff': 'atk_down', 'value': 50, 'duration': 4, 'type': 'debuff_damage', 'desc': '大幅降低敌人攻击并造成少量伤害'},
            {'name': '魔力护盾', 'cost': 18, 'shield': 50, 'duration': 4, 'type': 'shield', 'desc': '大量护盾保护'},
        ]
    },
    'archer': {
        'name': '弓箭手',
        'icon': '弓',
        'description': '身手敏捷的远程职业，拥有高速度和暴击能力；被动：暴击率+10%、连击率+8%',
        'stats': {'max_hp': 100, 'max_mp': 40, 'attack': 16, 'defense': 4, 'speed': 15},
        'passive': {'crit_rate': 10, 'double_strike_chance': 8},
        'skills': [
            {'name': '普通攻击', 'cost': 0, 'damage_mult': 1.0, 'type': 'physical'},
            {'name': '穿透箭', 'cost': 6, 'damage_mult': 1.8, 'type': 'physical', 'aoe': True, 'desc': '射出穿透箭矢，贯穿所有敌人'},
            {'name': '多重射击', 'cost': 12, 'hits': 2, 'damage_mult': 0.9, 'type': 'multi_hit', 'aoe': True, 'desc': '射出2支箭，覆盖多个敌人'},
            {'name': '闪避', 'cost': 8, 'buff': 'def_up', 'value': 50, 'duration': 2, 'type': 'buff', 'desc': '提升防御闪避'},
            {'name': '毒箭', 'cost': 10, 'damage_mult': 1.0, 'poison': 8, 'duration': 3, 'type': 'poison_damage', 'desc': '伤害并使敌人中毒'},
            {'name': '致盲射击', 'cost': 12, 'damage_mult': 1.2, 'debuff': 'atk_down', 'value': 35, 'duration': 3, 'type': 'debuff_damage', 'desc': '降低敌人攻击力'},
            {'name': '吸血箭', 'cost': 14, 'damage_mult': 2.0, 'drain': 0.5, 'type': 'drain', 'desc': '伤害并吸取50%为HP'},
            {'name': '流星箭雨', 'cost': 22, 'hits': 5, 'damage_mult': 0.75, 'type': 'multi_hit', 'combo_finisher': True, 'aoe': True, 'desc': '连击终结技，5箭齐发并覆盖所有敌人'},
            {'name': '致命一击', 'cost': 18, 'damage_mult': 3.0, 'type': 'physical', 'desc': '高伤害单体攻击'},
            {'name': '自然之力', 'cost': 15, 'heal_amount': 30, 'type': 'heal', 'desc': '恢复HP'},
        ]
    },
    'priest': {
        'name': '牧师',
        'icon': '牧',
        'description': '神圣的治疗者，拥有强大的恢复能力和辅助技能；被动：技能效果+15%、每回合回复1%最大生命',
        'stats': {'max_hp': 90, 'max_mp': 120, 'attack': 14, 'defense': 5, 'speed': 7},
        'passive': {'skill_power_mult': 15, 'hp_regen_pct': 1},
        'skills': [
            {'name': '普通攻击', 'cost': 0, 'damage_mult': 1.0, 'type': 'physical'},
            {'name': '圣光击', 'cost': 10, 'damage_mult': 1.8, 'type': 'lightning', 'desc': '召来圣光雷霆打击敌人'},
            {'name': '神圣之光', 'cost': 20, 'damage_mult': 2.5, 'type': 'fire', 'desc': '圣光化作炽焰灼烧敌人'},
            {'name': '治愈术', 'cost': 12, 'heal_amount': 50, 'type': 'heal'},
            {'name': '神圣护盾', 'cost': 15, 'shield': 40, 'duration': 3, 'type': 'shield', 'desc': '获得护盾'},
            {'name': '祝福', 'cost': 18, 'buff': 'atk_up', 'value': 30, 'duration': 4, 'type': 'buff', 'desc': '提升攻击力'},
            {'name': '净化', 'cost': 10, 'heal_amount': 30, 'cleanse': True, 'type': 'cleanse', 'desc': '治疗并清除负面状态'},
            {'name': '神圣审判', 'cost': 25, 'damage_mult': 3.5, 'type': 'lightning', 'combo_finisher': True, 'aoe': True, 'desc': '连击终结技，圣光雷霆裁决所有敌人'},
            {'name': '冰霜圣歌', 'cost': 16, 'damage_mult': 1.8, 'type': 'ice', 'aoe': True, 'desc': '吟唱寒霜圣歌，群体伤害并削弱敌人'},
            {'name': '圣辉庇护', 'cost': 20, 'shield': 35, 'heal_amount': 20, 'type': 'shield_heal', 'desc': '护盾与治疗并存'},
        ]
    },
    'necromancer': {
        'name': '死灵法师',
        'icon': '灵',
        'description': '操纵暗影与亡灵的施法者，擅长暗影伤害、持续腐蚀和吸血；被动：生命汲取+8%、元素伤害+10%',
        'stats': {'max_hp': 85, 'max_mp': 90, 'attack': 18, 'defense': 4, 'speed': 9},
        'passive': {'lifesteal': 8, 'elem_damage_mult': 10},
        'skills': [
            {'name': '普通攻击', 'cost': 0, 'damage_mult': 1.0, 'type': 'physical', 'element': 'shadow', 'desc': '蕴含暗影之力的普通攻击'},
            {'name': '暗影箭', 'cost': 8, 'damage_mult': 2.0, 'type': 'shadow', 'desc': '凝聚暗影能量射向敌人'},
            {'name': '腐蚀诅咒', 'cost': 14, 'damage_mult': 1.4, 'poison': 15, 'duration': 4, 'type': 'poison_damage', 'element': 'shadow', 'aoe': True, 'desc': '暗影腐蚀所有敌人并使其中毒'},
            {'name': '吸血虹吸', 'cost': 12, 'damage_mult': 1.8, 'drain': 0.4, 'type': 'drain', 'element': 'shadow', 'desc': '以暗影吸取敌人生命值'},
            {'name': '灵魂爆裂', 'cost': 20, 'damage_mult': 2.8, 'type': 'shadow', 'desc': '引爆暗影灵魂造成重创'},
            {'name': '亡灵护盾', 'cost': 14, 'shield': 35, 'duration': 3, 'type': 'shield', 'desc': '黑暗护盾'},
            {'name': '虚弱诅咒', 'cost': 10, 'damage_mult': 0.8, 'debuff': 'atk_down', 'value': 40, 'duration': 3, 'type': 'debuff_damage', 'element': 'shadow', 'aoe': True, 'desc': '暗影诅咒大幅削弱所有敌人的攻击'},
            {'name': '死亡凋零', 'cost': 28, 'damage_mult': 3.2, 'poison': 10, 'duration': 3, 'type': 'poison_damage', 'element': 'shadow', 'combo_finisher': True, 'aoe': True, 'desc': '连击终结技，暗影凋零覆盖所有敌人'},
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
            {'name': '疾风连刺', 'cost': 12, 'hits': 3, 'damage_mult': 0.8, 'type': 'multi_hit', 'aoe': True, 'desc': '连续突刺3次，覆盖多个敌人'},
            {'name': '暗影步', 'cost': 8, 'buff': 'def_up', 'value': 45, 'duration': 2, 'type': 'buff', 'desc': '隐入暗影，大幅提升防御'},
            {'name': '割裂', 'cost': 12, 'damage_mult': 1.3, 'debuff': 'def_down', 'value': 35, 'duration': 3, 'type': 'debuff_damage', 'desc': '伤害并降低敌人防御'},
            {'name': '嗜血之刃', 'cost': 14, 'damage_mult': 2.0, 'drain': 0.5, 'type': 'drain', 'desc': '伤害并吸取50%伤害为HP'},
            {'name': '致命背刺', 'cost': 20, 'damage_mult': 3.2, 'type': 'physical', 'combo_finisher': True, 'desc': '连击终结技，致命一击'},
            {'name': '千影乱舞', 'cost': 24, 'hits': 5, 'damage_mult': 0.7, 'type': 'multi_hit', 'aoe': True, 'desc': '化身千影连续斩击5次，覆盖所有敌人'},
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

# 治疗类技能: 多人联机下可选择友方生效目标（默认自身）
HEAL_SKILL_TYPES = ('heal', 'shield_heal', 'cleanse')
# 友方辅助类技能(治疗/护盾/增益): 多人联机下均可选择生效目标
ALLY_TARGET_SKILL_TYPES = HEAL_SKILL_TYPES + ('shield', 'buff')
# 伤害/控制类技能: 多敌人编队时由玩家选择释放目标(群体技能 aoe 除外)
ENEMY_TARGET_SKILL_TYPES = ('physical', 'fire', 'ice', 'lightning', 'shadow',
                            'poison', 'poison_damage', 'debuff_damage', 'multi_hit', 'drain')

# 技能解锁等级: 初始仅解锁前4个技能(普通攻击+3个基础技能), 其余技能随角色升级自动解锁
INITIAL_UNLOCKED_SKILL_COUNT = 4
SKILL_UNLOCK_LEVELS = [1, 1, 1, 1, 2, 4, 6, 8, 10, 12]

# 技能图标映射: 职业 -> 按技能顺序对应 assets/images/ui/skills/{id}.png
# h6_* 为《英雄无敌6》技能图标素材(已按技能题材逐一匹配)
SKILL_ICON_IDS = {
    'warrior':     ['h6_A26', 'h6_C137', 'h6_B108', 'h6_B122', 'h6_A56',
                    'h6_C51', 'h6_A22', 'h6_C125', 'h6_B177', 'h6_B109'],
    'mage':        ['h6_A84', 'h6_C1', 'h6_A25', 'h6_A34', 'h6_A87',
                    'h6_B163', 'h6_C5', 'h6_A46', 'h6_B80', 'h6_A69'],
    'archer':      ['h6_C138', 'h6_A49', 'h6_A50', 'h6_B79', 'h6_C74',
                    'h6_B126', 'h6_C107', 'h6_C159', 'h6_C13', 'h6_A38'],
    'priest':      ['h6_B77', 'h6_A12', 'h6_B137', 'h6_C8', 'h6_A57',
                    'h6_B208', 'h6_A93', 'h6_B149', 'h6_B20', 'h6_B40'],
    'necromancer': ['h6_B70', 'h6_B154', 'h6_A44', 'h6_B142', 'h6_B117',
                    'h6_A58', 'h6_B161', 'h6_B192', 'h6_A54', 'h6_B200'],
    'assassin':    ['h6_C156', 'h6_B160', 'h6_B23', 'h6_C126', 'h6_B207',
                    'h6_C72', 'h6_C157', 'h6_C109', 'h6_C160', 'h6_C83'],
}

# =========================================================
# 职业进阶系统
# =========================================================
# 玩家达到等级与楼层条件后，可将基础职业进阶为专属高阶职业，
# 获得一次性的五维属性加成、强化职业被动、技能点/天赋点奖励，
# 进阶后每次升级额外获得成长加成，且技能等级上限由 5 级提升至 7 级。
CLASS_ADVANCEMENT_MIN_LEVEL = 10
CLASS_ADVANCEMENT_MIN_FLOOR = 10
BASE_SKILL_LEVEL_CAP = 5
ADVANCED_SKILL_LEVEL_CAP = 7

ADVANCED_CLASSES = {
    'warrior': {
        'name': '剑圣',
        'description': '将守御与斩击磨炼至极致的剑道宗师，攻防一体、越战越勇。',
        'requirements': {'level': CLASS_ADVANCEMENT_MIN_LEVEL, 'floor': CLASS_ADVANCEMENT_MIN_FLOOR},
        'stat_bonus': {'max_hp': 150, 'max_mp': 30, 'attack': 18, 'defense': 15, 'speed': 3},
        'passive_bonus': {'dmg_reduction': 12, 'guard_bonus': 25, 'skill_power_mult': 18},
        'growth_bonus': {'max_hp': 8, 'max_mp': 3, 'attack': 2, 'defense': 2, 'speed': 1},
        'reward': {'skill_points': 3, 'talent_points': 2},
    },
    'mage': {
        'name': '大魔导师',
        'description': '通晓多系元素的施法者，法术威力、穿透与冷却全面升华。',
        'requirements': {'level': CLASS_ADVANCEMENT_MIN_LEVEL, 'floor': CLASS_ADVANCEMENT_MIN_FLOOR},
        'stat_bonus': {'max_hp': 50, 'max_mp': 80, 'attack': 24, 'defense': 8, 'speed': 5},
        'passive_bonus': {'elem_damage_mult': 25, 'elem_penetration': 15, 'cooldown_reduction': 15},
        'growth_bonus': {'max_hp': 5, 'max_mp': 8, 'attack': 3, 'defense': 1, 'speed': 1},
        'reward': {'skill_points': 3, 'talent_points': 2},
    },
    'archer': {
        'name': '神射手',
        'description': '箭无虚发的狩猎大师，拥有更致命的暴击与更密集的连射。',
        'requirements': {'level': CLASS_ADVANCEMENT_MIN_LEVEL, 'floor': CLASS_ADVANCEMENT_MIN_FLOOR},
        'stat_bonus': {'max_hp': 60, 'max_mp': 40, 'attack': 21, 'defense': 7, 'speed': 12},
        'passive_bonus': {'crit_rate': 15, 'crit_damage': 35, 'double_strike_chance': 15},
        'growth_bonus': {'max_hp': 6, 'max_mp': 4, 'attack': 2, 'defense': 1, 'speed': 2},
        'reward': {'skill_points': 3, 'talent_points': 2},
    },
    'priest': {
        'name': '圣光主教',
        'description': '被圣光完全接纳的牧者，治疗、护盾与元素圣术都得到强化。',
        'requirements': {'level': CLASS_ADVANCEMENT_MIN_LEVEL, 'floor': CLASS_ADVANCEMENT_MIN_FLOOR},
        'stat_bonus': {'max_hp': 70, 'max_mp': 90, 'attack': 15, 'defense': 9, 'speed': 3},
        'passive_bonus': {'skill_power_mult': 25, 'hp_regen_pct': 2, 'elem_damage_mult': 18},
        'growth_bonus': {'max_hp': 8, 'max_mp': 8, 'attack': 2, 'defense': 1, 'speed': 1},
        'reward': {'skill_points': 3, 'talent_points': 2},
    },
    'necromancer': {
        'name': '亡灵君主',
        'description': '执掌暗影与死亡的君主，汲取生命与暗影侵蚀能力大幅增强。',
        'requirements': {'level': CLASS_ADVANCEMENT_MIN_LEVEL, 'floor': CLASS_ADVANCEMENT_MIN_FLOOR},
        'stat_bonus': {'max_hp': 60, 'max_mp': 70, 'attack': 21, 'defense': 7, 'speed': 5},
        'passive_bonus': {'lifesteal': 12, 'elem_damage_mult': 25, 'cooldown_reduction': 15},
        'growth_bonus': {'max_hp': 6, 'max_mp': 6, 'attack': 3, 'defense': 1, 'speed': 1},
        'reward': {'skill_points': 3, 'talent_points': 2},
    },
    'assassin': {
        'name': '影之君王',
        'description': '潜行于暗影中的刺客之王，暴击、暴伤与闪避达到巅峰。',
        'requirements': {'level': CLASS_ADVANCEMENT_MIN_LEVEL, 'floor': CLASS_ADVANCEMENT_MIN_FLOOR},
        'stat_bonus': {'max_hp': 45, 'max_mp': 40, 'attack': 21, 'defense': 5, 'speed': 14},
        'passive_bonus': {'crit_rate': 15, 'crit_damage': 40, 'dodge_rate': 10},
        'growth_bonus': {'max_hp': 5, 'max_mp': 4, 'attack': 3, 'defense': 1, 'speed': 2},
        'reward': {'skill_points': 3, 'talent_points': 2},
    },
}

ADVANCED_STAT_LABELS = {
    'max_hp': '生命', 'max_mp': '魔力', 'attack': '攻击', 'defense': '防御', 'speed': '速度',
    'dmg_reduction': '伤害减免', 'guard_bonus': '守护强化', 'skill_power_mult': '技能倍率',
    'elem_damage_mult': '元素伤害', 'elem_penetration': '元素穿透',
    'cooldown_reduction': '冷却缩减', 'crit_rate': '暴击率', 'crit_damage': '暴击伤害',
    'double_strike_chance': '连击概率', 'hp_regen_pct': '生命回复',
    'lifesteal': '吸血', 'dodge_rate': '闪避率',
}

ADVANCED_PCT_STATS = {
    'dmg_reduction', 'guard_bonus', 'skill_power_mult', 'elem_damage_mult',
    'elem_penetration', 'cooldown_reduction', 'crit_rate', 'crit_damage',
    'double_strike_chance', 'hp_regen_pct', 'lifesteal', 'dodge_rate',
}


def get_advanced_class_info(class_key):
    """返回基础职业对应的高阶职业配置，未知职业返回 None。"""
    return ADVANCED_CLASSES.get(class_key)
