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
            {
                'id': 'cooldown_mastery', 'name': '战技精通', 'max_level': 5,
                'effect_per_level': 4, 'stat': 'cooldown_reduction',
                'desc': '每级减少4%技能冷却时间',
            },
            {
                'id': 'hunter_instinct', 'name': '猎杀本能', 'max_level': 5,
                'effect_per_level': 6, 'stat': 'boss_damage',
                'desc': '每级对精英与BOSS造成的伤害+6%',
            },
        ],
        'ultimate': {
            'id': 'ult_war_god', 'name': '战神之怒', 'max_level': 1,
            'branch': 'attack', 'is_ultimate': True, 'required_branch_points': 8,
            'stat': 'crit_rate', 'effect_per_level': 10,
            'bonus_stats': {'crit_rate': 10, 'crit_damage': 40},
            'desc': '暴击率+10%，暴击伤害+40%',
        },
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
                'effect_per_level': 1, 'stat': 'hp_regen_pct',
                'desc': '每回合回复1%最大生命值(每级)',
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
            {
                'id': 'guard_mastery', 'name': '守护专精', 'max_level': 5,
                'effect_per_level': 4, 'stat': 'guard_bonus',
                'desc': '防御姿态的守护减伤与反击伤害各+4%(每级)',
            },
            {
                'id': 'last_stand', 'name': '背水一战', 'max_level': 5,
                'effect_per_level': 3, 'stat': 'low_hp_dr',
                'desc': '生命低于50%时额外减伤3%(每级)',
            },
        ],
        'ultimate': {
            'id': 'ult_immovable', 'name': '不动如山', 'max_level': 1,
            'branch': 'defense', 'is_ultimate': True, 'required_branch_points': 8,
            'stat': 'dmg_reduction', 'effect_per_level': 10,
            'bonus_stats': {'dmg_reduction': 10, 'thorns': 15, 'hp_regen': 4},
            'desc': '伤害减免+10%，荆棘反伤+15%，每回合回复4HP',
        },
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
            {
                'id': 'elem_penetration', 'name': '元素穿透', 'max_level': 5,
                'effect_per_level': 6, 'stat': 'elem_penetration',
                'desc': '每级无视敌人6%元素抗性',
            },
        ],
        'ultimate': {
            'id': 'ult_elem_lord', 'name': '元素主宰', 'max_level': 1,
            'branch': 'elemental', 'is_ultimate': True, 'required_branch_points': 8,
            'stat': 'elem_damage_mult', 'effect_per_level': 25,
            'bonus_stats': {
                'elem_damage_mult': 25, 'elem_resist': 10,
                'fire_dmg': 5, 'ice_dmg': 5, 'lightning_dmg': 5,
                'poison_dmg': 5, 'shadow_dmg': 5,
            },
            'desc': '元素伤害+25%，全元素+5，元素抗性+10%',
        },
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
                'bonus_stats': {'speed': 2, 'dodge_rate': 1},
                'desc': '每级增加2点速度与1%闪避率(提升身法减伤与逃跑率)',
            },
            {
                'id': 'mp_regen', 'name': '魔力回复', 'max_level': 5,
                'effect_per_level': 1, 'stat': 'mp_regen_pct',
                'desc': '每回合回复1%最大魔力值(每级)',
            },
        ],
        'ultimate': {
            'id': 'ult_omniscient', 'name': '全能大师', 'max_level': 1,
            'branch': 'utility', 'is_ultimate': True, 'required_branch_points': 8,
            'stat': 'skill_power_mult', 'effect_per_level': 15,
            'bonus_stats': {'skill_power_mult': 15, 'cooldown_reduction': 10,
                            'lifesteal': 8, 'gold_bonus': 20, 'exp_bonus': 20},
            'desc': '技能效果+15%，冷却缩减+10%，吸血+8%，金币与经验获取+20%',
        },
    },
}
