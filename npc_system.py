# -*- coding: utf-8 -*-
"""NPC 与特殊互动系统：星轨先知·奥瑞恩与星辉占卜。"""
import random

NPC_ID = 'astral_seer'
NPC_NAME = '星轨先知 · 奥瑞恩'
NPC_TITLE = '命运与星轨的低语者'
NPC_PORTRAIT = '063_card_0.png'

DIVINATION_BATTLES = 3

# 占卜可获得的星辉祝福（效果走 Player 的 _blessing_ 百分比通道）
STAR_BLESSINGS = [
    {
        'id': 'flame', 'name': '烈焰星辉',
        'desc': '星辰之火注入攻势：技能倍率与暴击伤害提升。',
        'bonuses': {'skill_power_mult': 15, 'crit_damage': 20},
        'color': (255, 140, 90),
    },
    {
        'id': 'fortress', 'name': '磐石星辉',
        'desc': '星轨如城墙般守护你：减伤、守护与背水减伤提升。',
        'bonuses': {'dmg_reduction': 8, 'guard_bonus': 15, 'low_hp_dr': 8},
        'color': (150, 190, 255),
    },
    {
        'id': 'gale', 'name': '疾风星辉',
        'desc': '流星化作疾风：暴击、连击与闪避概率提升。',
        'bonuses': {'crit_rate': 8, 'double_strike_chance': 10, 'dodge_rate': 6},
        'color': (130, 240, 200),
    },
    {
        'id': 'arcane', 'name': '奥术星辉',
        'desc': '群星低语元素真名：元素伤害与元素穿透提升。',
        'bonuses': {'elem_damage_mult': 20, 'elem_penetration': 10},
        'color': (200, 150, 255),
    },
    {
        'id': 'fortune', 'name': '财富星辉',
        'desc': '幸运之星眷顾旅途：金币与经验获取提升。',
        'bonuses': {'gold_bonus': 25, 'exp_bonus': 15},
        'color': (255, 220, 120),
    },
    {
        'id': 'life', 'name': '生命星辉',
        'desc': '生命之泉在星辉中流淌：吸血、回复与背水减伤提升。',
        'bonuses': {'lifesteal': 8, 'hp_regen_pct': 1, 'low_hp_dr': 10},
        'color': (255, 150, 180),
    },
]

BLESSING_STAT_LABELS = {
    'skill_power_mult': '技能倍率',
    'crit_damage': '暴击伤害',
    'crit_rate': '暴击率',
    'double_strike_chance': '连击概率',
    'dodge_rate': '闪避率',
    'dmg_reduction': '伤害减免',
    'guard_bonus': '守护强化',
    'low_hp_dr': '背水减伤',
    'elem_damage_mult': '元素伤害',
    'elem_penetration': '元素穿透',
    'gold_bonus': '金币获取',
    'exp_bonus': '经验获取',
    'lifesteal': '生命汲取',
    'hp_regen_pct': '生命回复',
}


def get_blessing_by_id(blessing_id):
    for blessing in STAR_BLESSINGS:
        if blessing.get('id') == blessing_id:
            return blessing
    return None


def get_divination_cost(game_state_or_floor):
    """星轨占卜费用随楼层递增。"""
    if isinstance(game_state_or_floor, (int, float)):
        floor = int(game_state_or_floor)
    else:
        floor = int(getattr(game_state_or_floor, 'dungeon_floor', 1) or 1)
    return 60 + max(1, floor) * 10


def roll_divination_cards(rng=None):
    """抽取 3 张不重复的星牌供玩家选择。"""
    rng = rng or random
    return [dict(b) for b in rng.sample(STAR_BLESSINGS, 3)]


def format_blessing_bonus_lines(blessing):
    """把祝福加成格式化为文本片段列表，如 ['暴击率+8%', ...]。"""
    parts = []
    for stat, value in (blessing.get('bonuses') or {}).items():
        label = BLESSING_STAT_LABELS.get(stat, stat)
        parts.append(f"{label}+{int(value)}%")
    return parts


def get_greeting_text(game_state):
    player = getattr(game_state, 'player', None)
    blessing = getattr(player, 'npc_blessing', None) if player is not None else None
    if isinstance(blessing, dict):
        left = int(blessing.get('battles_left', 0) or 0)
        return (f"旅者，星轨的涟漪仍在你的命途上回响。{blessing.get('name', '星辉')}"
                f"还剩 {left} 场战斗的庇佑。")
    return "旅者，我在星轨的缝隙里看见了你。要聆听星辰的低语，还是让我为你占卜一卦？"


def get_prophecy(game_state):
    """根据玩家当前状态生成动态星轨预言。"""
    player = getattr(game_state, 'player', None)
    if player is None:
        return "星轨一片混沌……我暂时看不清你的命运。"
    floor = int(getattr(game_state, 'dungeon_floor', 1) or 1)
    lines = []

    if getattr(player, 'class_advanced', False):
        lines.append("星轨显示你已跨越凡俗，高阶职业的力量正在你体内回响。")
    else:
        try:
            status = player.get_class_advancement_status(game_state)
        except Exception:
            status = {}
        if status.get('can_advance'):
            lines.append("你的星位已经亮起——等级与楼层试炼皆已达成，职业进阶之门正为你敞开。")
        elif floor >= 8:
            lines.append("你已接近命运的分岔口，继续攀登，星轨将在第 10 层为你揭示新的职阶。")

    hp_ratio = player.hp / max(1, player.max_hp)
    if hp_ratio < 0.4:
        lines.append("你的生命之火在风中摇曳，别忘了先去旅店休整。")
    elif getattr(player, 'npc_blessing', None):
        blessing = player.npc_blessing
        left = int(blessing.get('battles_left', 0) or 0)
        lines.append(f"你身上的{blessing.get('name', '星辉')}尚未散去，还可庇佑 {left} 场战斗。")

    if len(lines) < 2:
        if floor % 4 == 1:
            lines.append("群星指向东方——新的邂逅与机遇正在前路等待。")
        elif floor % 4 == 2:
            lines.append("星盘边缘泛起暗红，接下来的敌人可能比往常更加凶险。")
        elif floor % 4 == 3:
            lines.append("一颗主星正攀升至中天，这是积累资源、稳步变强的好时机。")
        else:
            lines.append("星轨平稳流淌，保持节奏，你会比预想中走得更远。")

    return " ".join(lines[:2])
