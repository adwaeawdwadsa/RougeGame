# data/talents_data.py - 天赋树数据
# Phase 3: 数据层重构

TALENT_TREES = {
    'attack': {
        'name': '攻击',
        'icon': '攻',
        'color': (255, 100, 80),
        'talents': [
            {
                'id': 'atk_pwr', 'name': '力量强化', 'max_level': 5,
                'effect_per_level': 3, 'stat': 'attack',
                'desc': '每级增加3点攻击力',
            },
            {
                'id': 'crit_rate', 'name': '致命一击', 'max_level': 5,
                'effect_per_level': 5, 'stat': 'crit_rate',
                'desc': '每级增加5%暴击率',
            },
            {
                'id': 'crit_dmg', 'name': '暴击伤害', 'max_level': 5,
                'effect_per_level': 20, 'stat': 'crit_damage',
                'desc': '每级增加20%暴击伤害',
            },
            {
                'id': 'double_strike', 'name': '连击精通', 'max_level': 5,
                'effect_per_level': 4, 'stat': 'double_strike_chance',
                'desc': '每级增加4%连击概率(普攻追加一次攻击)',
            },
            {
                'id': 'execute', 'name': '斩杀', 'max_level': 5,
                'effect_per_level': 10, 'stat': 'execute_threshold',
                'desc': '每级提升10%斩杀线(敌人HP低于阈值时伤害翻倍)',
            },
            {
                'id': 'armor_pierce', 'name': '破甲', 'max_level': 5,
                'effect_per_level': 6, 'stat': 'armor_pierce',
                'desc': '攻击无视敌人6%防御(每级)',
            },
        ],
    },
    'defense': {
        'name': '防御',
        'icon': '盾',
        'color': (100, 180, 255),
        'talents': [
            {
                'id': 'def_up', 'name': '坚固体魄', 'max_level': 5,
                'effect_per_level': 3, 'stat': 'defense',
                'desc': '每级增加3点防御力',
            },
            {
                'id': 'hp_up', 'name': '生命强化', 'max_level': 5,
                'effect_per_level': 20, 'stat': 'max_hp',
                'desc': '每级增加20点最大生命值',
            },
            {
                'id': 'dmg_reduce', 'name': '伤害减免', 'max_level': 5,
                'effect_per_level': 3, 'stat': 'dmg_reduction',
                'desc': '每级减少3%受到的伤害',
            },
            {
                'id': 'regen', 'name': '生命回复', 'max_level': 5,
                'effect_per_level': 2, 'stat': 'hp_regen',
                'desc': '每回合回复2点HP(每级)',
            },
            {
                'id': 'thorns', 'name': '荆棘反伤', 'max_level': 5,
                'effect_per_level': 10, 'stat': 'thorns',
                'desc': '每级反弹10%受到的伤害',
            },
            {
                'id': 'tenacity', 'name': '韧性', 'max_level': 5,
                'effect_per_level': 10, 'stat': 'status_resist',
                'desc': '每级10%概率抵抗负面状态(毒/眩晕/诅咒)',
            },
        ],
    },
    'elemental': {
        'name': '元素',
        'icon': '火',
        'color': (255, 180, 50),
        'talents': [
            {
                'id': 'elem_pwr', 'name': '元素亲和', 'max_level': 5,
                'effect_per_level': 10, 'stat': 'elem_damage_mult',
                'desc': '每级增加10%元素伤害',
            },
            {
                'id': 'elem_resist', 'name': '元素抗性', 'max_level': 5,
                'effect_per_level': 8, 'stat': 'elem_resist',
                'desc': '每级减少8%受到的元素伤害',
            },
            {
                'id': 'fire_mastery', 'name': '火焰精通', 'max_level': 5,
                'effect_per_level': 5, 'stat': 'fire_dmg',
                'desc': '每级增加5点火焰伤害',
            },
            {
                'id': 'ice_mastery', 'name': '冰霜精通', 'max_level': 5,
                'effect_per_level': 5, 'stat': 'ice_dmg',
                'desc': '每级增加5点冰霜伤害(附带减速)',
            },
            {
                'id': 'lightning_mastery', 'name': '雷电精通', 'max_level': 5,
                'effect_per_level': 5, 'stat': 'lightning_dmg',
                'desc': '每级增加5点雷电伤害(附带眩晕)',
            },
            {
                'id': 'poison_mastery', 'name': '毒素精通', 'max_level': 5,
                'effect_per_level': 5, 'stat': 'poison_dmg',
                'desc': '每级增加5点毒素伤害',
            },
            {
                'id': 'shadow_mastery', 'name': '暗影精通', 'max_level': 5,
                'effect_per_level': 5, 'stat': 'shadow_dmg',
                'desc': '每级增加5点暗影伤害',
            },
        ],
    },
    'utility': {
        'name': '辅助',
        'icon': '辅',
        'color': (180, 255, 100),
        'talents': [
            {
                'id': 'mp_up', 'name': '魔力充沛', 'max_level': 5,
                'effect_per_level': 15, 'stat': 'max_mp',
                'desc': '每级增加15点最大魔力值',
            },
            {
                'id': 'skill_pwr', 'name': '技能强化', 'max_level': 5,
                'effect_per_level': 8, 'stat': 'skill_power_mult',
                'desc': '每级增加8%技能效果',
            },
            {
                'id': 'gold_find', 'name': '财富嗅觉', 'max_level': 5,
                'effect_per_level': 15, 'stat': 'gold_bonus',
                'desc': '每级增加15%金币获取',
            },
            {
                'id': 'exp_bonus', 'name': '经验加成', 'max_level': 5,
                'effect_per_level': 10, 'stat': 'exp_bonus',
                'desc': '每级增加10%经验获取',
            },
            {
                'id': 'lifesteal', 'name': '生命汲取', 'max_level': 5,
                'effect_per_level': 3, 'stat': 'lifesteal',
                'desc': '每级攻击吸取3%伤害为HP',
            },
            {
                'id': 'dodge', 'name': '闪避术', 'max_level': 5,
                'effect_per_level': 3, 'stat': 'dodge_rate',
                'desc': '每级增加3%闪避率(完全躲开攻击)',
            },
            {
                'id': 'swift', 'name': '迅捷之风', 'max_level': 5,
                'effect_per_level': 2, 'stat': 'speed',
                'desc': '每级增加2点速度(提升闪避与逃跑率)',
            },
            {
                'id': 'mp_regen', 'name': '魔力回复', 'max_level': 5,
                'effect_per_level': 2, 'stat': 'mp_regen',
                'desc': '每回合回复2点MP(每级)',
            },
        ],
    },
}
