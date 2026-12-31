# -*- coding: utf-8 -*-
"""终局内容：梦魇/折磨难度词缀、深渊回廊（16-30 层）、试炼塔（BOSS Rush）、每周挑战。"""
import hashlib
import random
from datetime import date

# ===== 难度 =====

DIFFICULTY_LABELS = {
    'easy': '简单',
    'normal': '普通',
    'hard': '困难',
    'nightmare': '梦魇',
    'torment': '折磨',
}

# 高难度附加词缀数量
DIFFICULTY_AFFIX_COUNTS = {
    'nightmare': 1,
    'torment': 2,
}
DIFFICULTY_AFFIX_PREFIX = {
    'nightmare': '梦魇',
    'torment': '折磨',
}

# ===== 深渊回廊 =====

ABYSS_START_FLOOR = 16
ABYSS_FINAL_FLOOR = 30
ABYSS_FINAL_BOSS_IMAGE = 'nyarlathotep-face-vx[1]'
ABYSS_FINAL_BOSS_NAME = '深渊主宰·奈落'

# ===== 试炼塔 / BOSS Rush =====

BOSS_RUSH_FLOORS = [3, 6, 9, 12, 15, 18, 21, 24, 27, 30]
BOSS_RUSH_TOTAL = len(BOSS_RUSH_FLOORS)
BOSS_RUSH_CLEAR_BONUS = 3000

# ===== 每周挑战 =====

WEEKLY_AFFIXES = [
    {
        'id': 'frenzy', 'name': '狂潮', 'desc': '敌人攻击 +20%，金币获取 +30%',
        'enemy_attack': 1.20, 'gold_mult': 1.30,
    },
    {
        'id': 'treasure', 'name': '秘藏', 'desc': '敌人生命 +25%，经验获取 +40%',
        'enemy_hp': 1.25, 'exp_mult': 1.40,
    },
    {
        'id': 'swift', 'name': '疾风', 'desc': '敌人速度 +25%，金币获取 +25%',
        'enemy_speed': 1.25, 'gold_mult': 1.25,
    },
    {
        'id': 'arcane', 'name': '奥术', 'desc': '敌人防御 +25%，经验获取 +30%',
        'enemy_defense': 1.25, 'exp_mult': 1.30,
    },
]


def get_week_key(day=None):
    """返回 ISO 周标识，如 2027-W01。"""
    day = day or date.today()
    iso = day.isocalendar()
    return f"{iso[0]}-W{iso[1]:02d}"


def get_weekly_seed(week_key=None):
    """根据周标识生成固定种子（同一天内所有玩家一致）。"""
    week_key = week_key or get_week_key()
    return int(hashlib.md5(week_key.encode()).hexdigest()[:8], 16)


def get_weekly_affix(seed=None):
    """按周种子确定本周词缀。"""
    if seed is None:
        seed = get_weekly_seed()
    return WEEKLY_AFFIXES[int(seed) % len(WEEKLY_AFFIXES)]


def apply_weekly_affix_to_enemy(game_state, enemy):
    """把每周挑战词缀应用到敌人身上；非每周挑战或敌人为空时不做处理。"""
    if game_state is None or enemy is None:
        return enemy
    if getattr(game_state, 'game_mode', 'normal') != 'weekly':
        return enemy
    affix = getattr(game_state, 'weekly_affix', None) or get_weekly_affix(
        getattr(game_state, 'weekly_seed', 0) or None)
    if not isinstance(affix, dict):
        return enemy
    hp_mult = float(affix.get('enemy_hp', 1.0) or 1.0)
    atk_mult = float(affix.get('enemy_attack', 1.0) or 1.0)
    def_mult = float(affix.get('enemy_defense', 1.0) or 1.0)
    spd_mult = float(affix.get('enemy_speed', 1.0) or 1.0)
    if hp_mult != 1.0:
        enemy.max_hp = max(1, int(enemy.max_hp * hp_mult))
        enemy.hp = enemy.max_hp
    if atk_mult != 1.0:
        enemy.attack = max(1, int(enemy.attack * atk_mult))
    if def_mult != 1.0:
        enemy.defense = max(0, int(enemy.defense * def_mult))
    if spd_mult != 1.0:
        enemy.speed = max(1, int(enemy.speed * spd_mult))
    return enemy


def get_weekly_reward_mults(game_state):
    """返回每周挑战词缀对应的 (经验倍率, 金币倍率)。"""
    if game_state is None or getattr(game_state, 'game_mode', 'normal') != 'weekly':
        return 1.0, 1.0
    affix = getattr(game_state, 'weekly_affix', None)
    if not isinstance(affix, dict):
        return 1.0, 1.0
    return (float(affix.get('exp_mult', 1.0) or 1.0),
            float(affix.get('gold_mult', 1.0) or 1.0))


# ===== 深渊回廊 =====


def is_abyss_floor(floor):
    try:
        floor = int(floor or 1)
    except (TypeError, ValueError):
        floor = 1
    return ABYSS_START_FLOOR <= floor <= ABYSS_FINAL_FLOOR


def is_abyss_final_floor(floor):
    try:
        return int(floor or 1) == ABYSS_FINAL_FLOOR
    except (TypeError, ValueError):
        return False


def get_floor_label(floor):
    """返回楼层显示名：1-15 试炼主塔，16-30 深渊回廊。"""
    try:
        floor = int(floor or 1)
    except (TypeError, ValueError):
        floor = 1
    if floor >= ABYSS_START_FLOOR:
        return '深渊回廊'
    return '试炼主塔'


def apply_abyss_to_enemy(enemy, floor):
    """深渊回廊层数强化：随深度提升敌人属性，并令普通敌人拥有双元素。"""
    if enemy is None or not is_abyss_floor(floor):
        return enemy
    depth = max(1, int(floor) - ABYSS_START_FLOOR + 1)
    scale = 1.0 + 0.03 * depth
    enemy.max_hp = max(1, int(enemy.max_hp * scale))
    enemy.hp = enemy.max_hp
    enemy.attack = max(1, int(enemy.attack * (1.0 + 0.02 * depth)))
    enemy.defense = max(0, int(enemy.defense * (1.0 + 0.02 * depth)))
    enemy.is_abyss = True
    if not getattr(enemy, 'is_boss', False) and not getattr(enemy, 'is_region_boss', False):
        try:
            from character import assign_enemy_elements
            assign_enemy_elements(enemy, 'elite')
        except Exception:
            pass
    return enemy


def create_abyss_final_boss(floor=ABYSS_FINAL_FLOOR, difficulty='normal', player=None,
                            consecutive_defeats=0, party=None):
    """创建第 30 层深渊最终 BOSS【深渊主宰·奈落】。"""
    from character import get_boss_enemy
    boss = get_boss_enemy(floor, difficulty, player, consecutive_defeats,
                          party=party, image_name=ABYSS_FINAL_BOSS_IMAGE)
    if boss is None:
        return None
    boss.name = ABYSS_FINAL_BOSS_NAME
    boss.is_boss = True
    boss.is_abyss_boss = True
    boss.max_hp = max(1, int(boss.max_hp * 1.35))
    boss.hp = boss.max_hp
    boss.attack = max(1, int(boss.attack * 1.25))
    boss.defense = max(0, int(boss.defense * 1.20))
    boss.exp_reward = int(boss.exp_reward * 2.0)
    boss.gold_reward = int(boss.gold_reward * 2.0)
    boss.elements = ['shadow', 'fire']
    resist = dict(getattr(boss, 'element_resist', {}) or {})
    for elem in ('shadow', 'fire', 'ice', 'lightning', 'poison'):
        resist[elem] = min(65, int(resist.get(elem, 0)) + 12)
    boss.element_resist = resist
    return boss


# ===== 试炼塔 / BOSS Rush =====


def create_boss_rush_enemy(game_state):
    """按试炼塔进度创建下一位 BOSS；全部击败后返回 None。"""
    if game_state is None:
        return None
    wave = int(getattr(game_state, 'boss_rush_wave', 0) or 0)
    if wave < 0 or wave >= BOSS_RUSH_TOTAL:
        return None
    floor = BOSS_RUSH_FLOORS[wave]
    from character import get_boss_enemy
    boss = get_boss_enemy(
        floor,
        game_state.get_difficulty() if hasattr(game_state, 'get_difficulty') else 'normal',
        getattr(game_state, 'player', None),
        getattr(game_state, 'consecutive_defeats', 0),
        party=getattr(game_state, 'players', None),
    )
    if boss is None:
        return None
    boss.is_boss_rush = True
    boss.boss_rush_wave = wave
    boss.boss_rush_floor = floor
    boss.name = f"试炼守关者 {wave + 1}/{BOSS_RUSH_TOTAL} · {boss.name}"
    return boss


def calculate_boss_rush_score(clears, elapsed_seconds, damage_taken):
    """试炼塔评分：每击败一位 BOSS +1000，全通额外 +3000，按用时与承伤扣分。"""
    try:
        clears = max(0, int(clears or 0))
        elapsed = max(0.0, float(elapsed_seconds or 0))
        damage = max(0, int(damage_taken or 0))
    except (TypeError, ValueError):
        clears, elapsed, damage = 0, 0.0, 0
    score = clears * 1000 - int(elapsed * 2) - int(damage // 4)
    if clears >= BOSS_RUSH_TOTAL:
        score += BOSS_RUSH_CLEAR_BONUS
    return max(0, score)


def format_boss_rush_time(seconds):
    try:
        total = max(0, int(seconds or 0))
    except (TypeError, ValueError):
        total = 0
    return f"{total // 60:02d}:{total % 60:02d}"


def get_boss_rush_elapsed(game_state):
    """返回试炼塔已用时（秒）。"""
    if game_state is None:
        return 0.0
    start = float(getattr(game_state, 'boss_rush_start_time', 0) or 0)
    if start <= 0:
        return 0.0
    import time
    return max(0.0, time.time() - start)
