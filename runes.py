# runes.py
"""符文系统：6 种符文（对应 CardPocket_1~6 材质），打怪低概率掉落、BOSS 高概率掉落。

符文存放在 player.runes（背包）与 player.equipped_runes（已装备，最多 RUNE_SLOTS 个）。
- 品阶：普通/优秀/稀有/史诗/传说/神品，掉落时按层数与 BOSS/精英加成随机决定。
- 属性结算：复用 items 的扁平属性/修饰符通道，前缀 _rune_，随穿脱对称生效。
- 符文共鸣：装备 2/3 种不同符文时获得套装加成；
  装备 2/4 枚同名符文时获得该符文的独特同名加成（_rune_set_ 修饰符通道）。
- 符文合成：3 枚同名同品阶符文可合成为 1 枚更高品阶符文；
  分解符文可获得符文碎片与符文经验，消耗符文碎片可合成随机品阶的新符文。
- 符文词条：史诗/传说/神品符文拥有未解锁词条槽，强化升级时随机解锁词条并计入属性。
"""
import copy
import random

RUNE_SLOTS = 6

RUNE_QUALITIES = ['common', 'uncommon', 'rare', 'epic', 'legendary', 'divine']
RUNE_QUALITY_MULT = {
    'common': 1.0,
    'uncommon': 1.2,
    'rare': 1.45,
    'epic': 1.75,
    'legendary': 2.15,
    'divine': 2.6,
}

# 6 种符文与 CardPocket_1.png ~ CardPocket_6.png 一一对应
RUNE_TEMPLATES = {
    'flame': {
        'rune_type': 'flame', 'name': '赤焰符文',
        'icon': 'CardPocket_1.png', 'icon_type': 'image',
        'rarity': 'common',
        'description': '烈焰之力灌注己身，强化攻击并附加火焰伤害。',
        'stats': {'attack': 10, 'crit_rate': 5},
        'element_dmg': {'fire': 8},
    },
    'frost': {
        'rune_type': 'frost', 'name': '霜寒符文',
        'icon': 'CardPocket_2.png', 'icon_type': 'image',
        'rarity': 'common',
        'description': '寒霜凝甲，提升防御并削减所受伤害。',
        'stats': {'defense': 8, 'dmg_reduction': 4},
        'element_dmg': {'ice': 8},
    },
    'storm': {
        'rune_type': 'storm', 'name': '疾风符文',
        'icon': 'CardPocket_3.png', 'icon_type': 'image',
        'rarity': 'common',
        'description': '疾风加身，提升速度、闪避与暴击伤害。',
        'stats': {'speed': 4, 'dodge_rate': 4, 'crit_damage': 15},
        'element_dmg': {'lightning': 8},
    },
    'earth': {
        'rune_type': 'earth', 'name': '磐石符文',
        'icon': 'CardPocket_4.png', 'icon_type': 'image',
        'rarity': 'common',
        'description': '大地之固，大幅提升生命上限与防御。',
        'stats': {'max_hp': 80, 'defense': 5, 'hp_regen': 4},
        'element_dmg': {},
    },
    'spirit': {
        'rune_type': 'spirit', 'name': '灵泉符文',
        'icon': 'CardPocket_5.png', 'icon_type': 'image',
        'rarity': 'common',
        'description': '灵泉涌动，提升魔力上限、回复与技能威力。',
        'stats': {'max_mp': 40, 'mp_regen': 4, 'skill_power_mult': 10},
        'element_dmg': {},
    },
    'shadow': {
        'rune_type': 'shadow', 'name': '暗影符文',
        'icon': 'CardPocket_6.png', 'icon_type': 'image',
        'rarity': 'common',
        'description': '暗影侵蚀敌人，提升攻击、吸血并附加暗影伤害。',
        'stats': {'attack': 8, 'lifesteal': 4},
        'element_dmg': {'shadow': 10},
    },
}

# 符文共鸣：装备 N 种不同符文时激活的额外加成
RUNE_SET_BONUSES = {
    2: {'crit_rate': 3, 'dmg_reduction': 3},
    3: {'crit_damage': 15, 'elem_damage_mult': 10, 'skill_power_mult': 10},
}
RUNE_SET_DESCS = {
    2: '暴击率 +3%、伤害减免 +3%',
    3: '暴击伤害 +15%、元素伤害 +10%、技能倍率 +10%',
}

# 同名符文共鸣：每种符文装备 2 枚 / 4 枚时触发专属独特效果
# (4 枚时同时保留 2 枚效果并追加 4 枚进阶效果, 每种符文只结算一次)
RUNE_SAME_BONUSES = {
    'flame': {
        2: {'attack': 12, 'crit_damage': 20},
        4: {'attack': 30, 'crit_rate': 8, 'crit_damage': 30, 'elem_damage_mult': 10},
    },
    'frost': {
        2: {'defense': 12, 'dmg_reduction': 5},
        4: {'defense': 30, 'dmg_reduction': 12, 'shield_per_battle': 30},
    },
    'storm': {
        2: {'speed': 8, 'dodge_rate': 5},
        4: {'speed': 16, 'dodge_rate': 10, 'crit_damage': 30, 'double_strike_chance': 5},
    },
    'earth': {
        2: {'max_hp': 100, 'hp_regen': 6},
        4: {'max_hp': 240, 'hp_regen': 12, 'dmg_reduction': 8},
    },
    'spirit': {
        2: {'max_mp': 60, 'mp_regen': 6, 'skill_power_mult': 6},
        4: {'max_mp': 140, 'mp_regen': 12, 'skill_power_mult': 15, 'elem_damage_mult': 12},
    },
    'shadow': {
        2: {'attack': 10, 'lifesteal': 4, 'crit_rate': 3},
        4: {'attack': 24, 'lifesteal': 10, 'crit_rate': 6, 'execute_threshold': 6},
    },
}

# 同名共鸣描述（用于界面展示, 与 RUNE_SAME_BONUSES 数值保持一致）
RUNE_SAME_DESCS = {
    'flame': {2: '攻击+12 暴伤+20%', 4: '攻击+30 暴击+8% 暴伤+30% 元素增伤+10%'},
    'frost': {2: '防御+12 减伤+5%', 4: '防御+30 减伤+12% 每战护盾+30'},
    'storm': {2: '速度+8 闪避+5%', 4: '速度+16 闪避+10% 暴伤+30% 连击+5%'},
    'earth': {2: '生命+100 生命恢复+6', 4: '生命+240 生命恢复+12 减伤+8%'},
    'spirit': {2: '魔力+60 魔力恢复+6 技能倍率+6%', 4: '魔力+140 魔力恢复+12 技能倍率+15% 元素增伤+12%'},
    'shadow': {2: '攻击+10 吸血+4% 暴击+3%', 4: '攻击+24 吸血+10% 暴击+6% 斩杀+6%'},
}

# 符文强化等级上限与成长系数
RUNE_MAX_LEVEL = 10
RUNE_LEVEL_SCALE = 0.08

# ===== 符文碎片与符文合成 =====
# 分解符文可获得符文碎片(同时保留原有符文经验), 碎片可消耗用于合成新符文
RUNE_SYNTHESIS_COST = 30
RUNE_SALVAGE_SHARDS_BY_RARITY = {
    'common': 2,
    'uncommon': 4,
    'rare': 8,
    'epic': 14,
    'legendary': 24,
    'divine': 40,
}

# ===== 史诗及以上符文的词条系统 =====
# 史诗/传说/神品分别拥有 2/3/4 个未解锁词条槽, 强化到指定等级时随机解锁一个词条
RUNE_AFFIX_COUNTS = {'epic': 2, 'legendary': 3, 'divine': 4}
RUNE_AFFIX_UNLOCK_LEVELS = [3, 5, 7, 9]
RUNE_AFFIX_POOL = [
    {'stat': 'crit_rate', 'name': '暴击', 'min': 2, 'max': 5, 'pct': True},
    {'stat': 'crit_damage', 'name': '暴击伤害', 'min': 8, 'max': 18, 'pct': True},
    {'stat': 'attack', 'name': '攻击', 'min': 6, 'max': 14, 'pct': False},
    {'stat': 'defense', 'name': '防御', 'min': 5, 'max': 12, 'pct': False},
    {'stat': 'max_hp', 'name': '生命', 'min': 40, 'max': 90, 'pct': False},
    {'stat': 'max_mp', 'name': '魔力', 'min': 20, 'max': 45, 'pct': False},
    {'stat': 'speed', 'name': '速度', 'min': 2, 'max': 5, 'pct': False},
    {'stat': 'lifesteal', 'name': '吸血', 'min': 1, 'max': 3, 'pct': True},
    {'stat': 'dmg_reduction', 'name': '伤害减免', 'min': 1, 'max': 3, 'pct': True},
    {'stat': 'dodge_rate', 'name': '闪避', 'min': 1, 'max': 3, 'pct': True},
    {'stat': 'hp_regen', 'name': '生命恢复', 'min': 2, 'max': 6, 'pct': False},
    {'stat': 'mp_regen', 'name': '魔力恢复', 'min': 1, 'max': 4, 'pct': False},
    {'stat': 'elem_damage_mult', 'name': '元素增伤', 'min': 2, 'max': 5, 'pct': True},
    {'stat': 'skill_power_mult', 'name': '技能倍率', 'min': 2, 'max': 5, 'pct': True},
    {'stat': 'double_strike_chance', 'name': '连击', 'min': 1, 'max': 3, 'pct': True},
    {'stat': 'execute_threshold', 'name': '斩杀', 'min': 1, 'max': 3, 'pct': True},
    {'stat': 'shield_per_battle', 'name': '每战护盾', 'min': 10, 'max': 25, 'pct': False},
]

# 随层数成长的扁平属性/元素伤害键（百分比类属性只随品阶/等级成长）
_FLAT_SCALE_KEYS = {'attack', 'defense', 'max_hp', 'max_mp', 'speed'}


def get_rune_types():
    """返回全部符文类型 key 列表（顺序固定，对应 1~6 号材质）。"""
    return list(RUNE_TEMPLATES.keys())


def get_rune_template(rune_type):
    return RUNE_TEMPLATES.get(rune_type)


def get_rune_quality_rank(rarity):
    try:
        return RUNE_QUALITIES.index(rarity)
    except (ValueError, TypeError):
        return 0


def get_next_quality(rarity):
    """返回下一品阶；已是最高品阶(神品)或非法值返回 None/最低阶。"""
    if rarity not in RUNE_QUALITIES:
        return RUNE_QUALITIES[1]
    idx = RUNE_QUALITIES.index(rarity)
    if idx + 1 < len(RUNE_QUALITIES):
        return RUNE_QUALITIES[idx + 1]
    return None


def get_rune_display_name(rune):
    """带品阶前缀的符文显示名（普通品阶不带前缀）。"""
    if not isinstance(rune, dict):
        return '符文'
    name = rune.get('name', '符文')
    rarity = rune.get('rarity', 'common')
    if rarity in ('common', '', None):
        return name
    from items import ITEM_RARITY
    quality_name = ITEM_RARITY.get(rarity, {}).get('name', '')
    return f"{quality_name}·{name}" if quality_name else name


def roll_rune_quality(floor=1, is_boss=False, is_elite=False):
    """按层数/BOSS/精英加成随机符文品阶。"""
    roll = random.random()
    try:
        floor = max(1, int(floor or 1))
    except (TypeError, ValueError):
        floor = 1
    boost = min(0.40, (floor - 1) * 0.012)
    if is_boss:
        boost = min(0.80, boost + 0.45)
    elif is_elite:
        boost = min(0.55, boost + 0.15)
    # 基础分布: common 45%, uncommon 30%, rare 17%, epic 6%, legendary 1.8%, divine 0.2%
    thresholds = [
        ('common', max(0.10, 0.45 - boost * 0.70)),
        ('uncommon', max(0.22, 0.75 - boost * 0.35)),
        ('rare', min(0.88, 0.92 - boost * 0.15)),
        ('epic', min(0.97, 0.98 - boost * 0.05)),
        ('legendary', 0.998),
    ]
    for rarity, threshold in thresholds:
        if roll < threshold:
            return rarity
    return 'divine'


def get_rune_level(rune):
    """读取符文强化等级（缺省为 1，兼容旧存档）。"""
    if not isinstance(rune, dict):
        return 1
    try:
        return max(1, int(rune.get('level', 1) or 1))
    except (TypeError, ValueError):
        return 1


def get_rune_upgrade_cost(rune):
    """强化到下一级所需符文经验：随当前等级与品阶提升。"""
    level = get_rune_level(rune)
    qrank = get_rune_quality_rank(rune.get('rarity', 'common')) if isinstance(rune, dict) else 0
    return int(round(15 * (1 + qrank * 0.3) * (1.3 ** (level - 1))))


def get_rune_salvage_exp(rune):
    """分解符文可获得的符文经验：随品阶、层数与强化等级提升。"""
    if not isinstance(rune, dict):
        return 0
    qrank = get_rune_quality_rank(rune.get('rarity', 'common'))
    level = get_rune_level(rune)
    try:
        floor = max(1, int(rune.get('floor', 1) or 1))
    except (TypeError, ValueError):
        floor = 1
    base = 10 + qrank * 8 + floor * 2
    return max(1, int(round(base * (1 + (level - 1) * 0.4))))


def get_rune_salvage_shards(rune):
    """分解符文可获得的符文碎片：随品阶、层数与强化等级提升。"""
    if not isinstance(rune, dict):
        return 0
    rarity = rune.get('rarity', 'common')
    base = RUNE_SALVAGE_SHARDS_BY_RARITY.get(rarity, 2)
    level = get_rune_level(rune)
    try:
        floor = max(1, int(rune.get('floor', 1) or 1))
    except (TypeError, ValueError):
        floor = 1
    floor_bonus = min(12, floor // 3)
    return max(1, int(round((base + floor_bonus) * (1 + (level - 1) * 0.15))))


# ===== 符文词条（史诗及以上） =====

def get_rune_affix_slot_count(rarity):
    return int(RUNE_AFFIX_COUNTS.get(rarity, 0) or 0)


def get_affix_template(stat):
    for tpl in RUNE_AFFIX_POOL:
        if tpl.get('stat') == stat:
            return tpl
    return None


def format_rune_affix(affix):
    """格式化单条已解锁词条, 例如 '暴击 +5%'。"""
    if not isinstance(affix, dict) or not affix.get('stat'):
        return ''
    from items import PCT_STAT_KEYS
    stat = affix.get('stat')
    value = int(affix.get('value', 0) or 0)
    tpl = get_affix_template(stat)
    name = tpl.get('name') if tpl else _RUNE_STAT_SHORT_NAMES.get(stat, stat)
    suffix = '%' if (tpl.get('pct') if tpl else stat in PCT_STAT_KEYS) else ''
    return f"{name} +{value}{suffix}"


def _roll_rune_affix(rune):
    """随机生成一条词条(优先不重复已有词条属性)。"""
    used = {a.get('stat') for a in (rune.get('affixes') or [])
            if isinstance(a, dict) and a.get('unlocked') and a.get('stat')}
    pool = [tpl for tpl in RUNE_AFFIX_POOL if tpl['stat'] not in used] or RUNE_AFFIX_POOL
    tpl = random.choice(pool)
    qrank = get_rune_quality_rank(rune.get('rarity', 'common'))
    mult = 1.0 + max(0, qrank - 3) * 0.25  # 史诗1.0 / 传说1.25 / 神品1.5
    value = random.randint(tpl['min'], tpl['max'])
    value = max(1, int(round(value * mult)))
    return tpl['stat'], value


def ensure_rune_affixes(rune, migrate=False):
    """确保符文拥有词条槽结构, 并按当前等级解锁已达到解锁等级的词条。

    migrate=True 时返回本次新解锁词条带来的属性加成字典(用于旧存档迁移补算);
    新创建的符文由 create_rune_instance 调用, 返回值忽略。
    """
    if not isinstance(rune, dict):
        return {}
    rarity = rune.get('rarity', 'common')
    slot_count = get_rune_affix_slot_count(rarity)
    affixes = rune.get('affixes')
    if not isinstance(affixes, list):
        affixes = []
    if slot_count <= 0:
        rune['affixes'] = []
        return {}
    unlock_levels = RUNE_AFFIX_UNLOCK_LEVELS[:slot_count]
    changed = False
    if len(affixes) < len(unlock_levels):
        existing_levels = {a.get('unlock_level') for a in affixes if isinstance(a, dict)}
        for lvl in unlock_levels:
            if lvl not in existing_levels:
                affixes.append({'unlock_level': lvl, 'unlocked': False, 'stat': None, 'value': 0})
        changed = True
    if len(affixes) > len(unlock_levels):
        affixes = affixes[:len(unlock_levels)]
        changed = True
    rune['affixes'] = affixes

    level = get_rune_level(rune)
    added = {}
    for slot in affixes:
        if not isinstance(slot, dict):
            continue
        if not slot.get('unlocked') and level >= int(slot.get('unlock_level', 99) or 99):
            stat, value = _roll_rune_affix(rune)
            slot['unlocked'] = True
            slot['stat'] = stat
            slot['value'] = value
            added[stat] = added.get(stat, 0) + value
            changed = True
    if migrate and changed:
        return added
    return added if migrate else {}


def unlock_rune_affix_for_level(rune, new_level):
    """强化升级时随机解锁一个达到等级要求的未解锁词条, 返回解锁的词条或 None。"""
    if not isinstance(rune, dict):
        return None
    candidates = [slot for slot in (rune.get('affixes') or [])
                  if isinstance(slot, dict) and not slot.get('unlocked')
                  and new_level >= int(slot.get('unlock_level', 99) or 99)]
    if not candidates:
        return None
    slot = random.choice(candidates)
    stat, value = _roll_rune_affix(rune)
    slot['unlocked'] = True
    slot['stat'] = stat
    slot['value'] = value
    return slot


def get_rune_affix_stats(rune):
    """汇总符文已解锁词条提供的属性加成。"""
    stats = {}
    if not isinstance(rune, dict):
        return stats
    for affix in (rune.get('affixes') or []):
        if not isinstance(affix, dict) or not affix.get('unlocked'):
            continue
        stat = affix.get('stat')
        value = affix.get('value', 0)
        if stat and isinstance(value, (int, float)):
            stats[stat] = stats.get(stat, 0) + value
    return stats


def get_rune_total_stats(rune):
    """符文总属性 = 基础属性 + 已解锁词条属性。"""
    stats = {}
    if not isinstance(rune, dict):
        return stats
    for stat, value in (rune.get('stats') or {}).items():
        if isinstance(value, (int, float)):
            stats[stat] = stats.get(stat, 0) + value
    for stat, value in get_rune_affix_stats(rune).items():
        stats[stat] = stats.get(stat, 0) + value
    return stats


def _scaled_rune_stats(rune_type, floor=1, rarity='common', level=1):
    """按模板 + 层数 + 品阶 + 强化等级计算符文属性与元素伤害。"""
    tpl = RUNE_TEMPLATES.get(rune_type)
    if not tpl:
        return {}, {}
    try:
        floor = max(1, int(floor or 1))
    except (TypeError, ValueError):
        floor = 1
    level = max(1, int(level or 1))
    if rarity not in RUNE_QUALITY_MULT:
        rarity = 'common'
    floor_scale = 1.0 + (floor - 1) * 0.08
    qmult = RUNE_QUALITY_MULT[rarity]
    lmult = 1.0 + (level - 1) * RUNE_LEVEL_SCALE
    stats = {}
    for key, value in (tpl.get('stats') or {}).items():
        if not isinstance(value, (int, float)):
            stats[key] = value
            continue
        if key in _FLAT_SCALE_KEYS:
            scaled = value * floor_scale * qmult * lmult
        else:
            scaled = value * qmult * lmult
        stats[key] = max(1, int(round(scaled))) if scaled > 0 else 0
    elem = {}
    for key, value in (tpl.get('element_dmg') or {}).items():
        if isinstance(value, (int, float)):
            elem[key] = max(1, int(round(value * floor_scale * qmult * lmult)))
    return stats, elem


def create_rune_instance(rune_type, floor=1, rarity='common', level=1):
    """创建一枚符文实例；层数/品阶/强化等级共同提升属性。"""
    tpl = RUNE_TEMPLATES.get(rune_type)
    if not tpl:
        return None
    if rarity not in RUNE_QUALITY_MULT:
        rarity = 'common'
    try:
        floor = max(1, int(floor or 1))
    except (TypeError, ValueError):
        floor = 1
    level = max(1, int(level or 1))
    rune = copy.deepcopy(tpl)
    stats, elem = _scaled_rune_stats(rune_type, floor, rarity, level)
    rune['stats'] = stats
    rune['element_dmg'] = elem
    rune['rarity'] = rarity
    rune['floor'] = floor
    rune['level'] = level
    rune['affixes'] = []
    ensure_rune_affixes(rune)
    return rune


def get_rune_drop_chance(floor=1, is_boss=False, is_elite=False):
    """返回符文掉落概率：普通怪低概率，精英较高，BOSS 高概率。"""
    try:
        floor = max(1, int(floor or 1))
    except (TypeError, ValueError):
        floor = 1
    if is_boss:
        return min(0.95, 0.80 + (floor - 1) * 0.005)
    chance = 0.12 + (floor - 1) * 0.004
    if is_elite:
        chance += 0.15
    return min(0.45, chance)


def roll_rune_drop(floor=1, is_boss=False, is_elite=False, rune_type=None, bonus_chance=0.0):
    """按概率掉落一枚符文；未命中返回 None。bonus_chance 为地区等额外掉率加成。"""
    chance = get_rune_drop_chance(floor, is_boss=is_boss, is_elite=is_elite)
    chance = min(1.0, chance + max(0.0, float(bonus_chance or 0.0)))
    if random.random() >= chance:
        return None
    if rune_type not in RUNE_TEMPLATES:
        rune_type = random.choice(get_rune_types())
    rarity = roll_rune_quality(floor, is_boss=is_boss, is_elite=is_elite)
    return create_rune_instance(rune_type, floor=floor, rarity=rarity)


# ===== 符文共鸣 =====

def get_equipped_distinct_types(equipped_runes):
    return {r.get('rune_type') for r in (equipped_runes or []) if isinstance(r, dict)}


def get_equipped_type_counts(equipped_runes):
    """统计已装备符文各类型的数量。"""
    counts = {}
    for r in (equipped_runes or []):
        if not isinstance(r, dict):
            continue
        rtype = r.get('rune_type')
        if rtype:
            counts[rtype] = counts.get(rtype, 0) + 1
    return counts


def get_rune_distinct_bonus(equipped_runes):
    """根据已装备的不同符文种类数计算异名共鸣加成字典。"""
    distinct = len(get_equipped_distinct_types(equipped_runes))
    bonus = {}
    for count in sorted(RUNE_SET_BONUSES):
        if distinct >= count:
            for stat, value in RUNE_SET_BONUSES[count].items():
                bonus[stat] = bonus.get(stat, 0) + value
    return bonus


def get_rune_same_bonus(equipped_runes):
    """根据同名符文数量计算同名独特加成: 2枚激活2件效果, 4枚同时激活2件+4件效果。"""
    counts = get_equipped_type_counts(equipped_runes)
    bonus = {}
    for rtype, count in counts.items():
        tiers = RUNE_SAME_BONUSES.get(rtype)
        if not tiers:
            continue
        if count >= 4:
            active_tiers = (tiers.get(2, {}), tiers.get(4, {}))
        elif count >= 2:
            active_tiers = (tiers.get(2, {}),)
        else:
            active_tiers = ()
        for tier_bonus in active_tiers:
            for stat, value in tier_bonus.items():
                bonus[stat] = bonus.get(stat, 0) + value
    return bonus


def get_rune_set_bonus(equipped_runes):
    """符文共鸣总加成 = 异名套装共鸣 + 同名独特共鸣。"""
    bonus = get_rune_distinct_bonus(equipped_runes)
    for stat, value in get_rune_same_bonus(equipped_runes).items():
        bonus[stat] = bonus.get(stat, 0) + value
    return bonus


def get_active_same_rune_entries(equipped_runes):
    """返回当前激活的同名共鸣条目: [{rune_type, count, tiers:[2,4]}, ...]。"""
    counts = get_equipped_type_counts(equipped_runes)
    entries = []
    for rtype in RUNE_TEMPLATES:
        count = counts.get(rtype, 0)
        if count >= 2:
            tiers = [2] + ([4] if count >= 4 else [])
            entries.append({'rune_type': rtype, 'count': count, 'tiers': tiers})
    return entries


def _apply_rune_set_delta(player, old_bonus, new_bonus):
    from items import _apply_modifier, _apply_flat_stat, _FLAT_STATS
    for stat in set(old_bonus) | set(new_bonus):
        delta = new_bonus.get(stat, 0) - old_bonus.get(stat, 0)
        if not delta:
            continue
        if stat in _FLAT_STATS:
            _apply_flat_stat(player, stat, delta)
        else:
            _apply_modifier(player, '_rune_set', stat, delta)


# ===== 属性结算 =====

def apply_rune_contribution(player, rune, sign):
    """把一枚符文的属性以 sign(+1装备/-1卸下) 对称结算到玩家。"""
    if not rune:
        return
    from items import _apply_flat_stat, _apply_modifier, _FLAT_STATS, _EQUIP_MODIFIER_STATS
    for stat, value in get_rune_total_stats(rune).items():
        if not isinstance(value, (int, float)):
            continue
        delta = value * sign
        if stat in _EQUIP_MODIFIER_STATS:
            _apply_modifier(player, '_rune', stat, delta)
        elif stat in _FLAT_STATS:
            _apply_flat_stat(player, stat, delta)
    if hasattr(player, 'element_dmg'):
        for elem, value in (rune.get('element_dmg') or {}).items():
            if isinstance(value, (int, float)):
                player.element_dmg[elem] = max(0, player.element_dmg.get(elem, 0) + value * sign)


def restore_rune_modifiers(player):
    """读档时重建 _rune_ 修饰符与 _rune_set_ 共鸣修饰符
    （扁平属性与元素伤害已固化在存档数值中）。"""
    from items import _apply_modifier, _EQUIP_MODIFIER_STATS
    equipped = getattr(player, 'equipped_runes', None) or []
    for rune in equipped:
        for stat, value in get_rune_total_stats(rune).items():
            if stat in _EQUIP_MODIFIER_STATS and isinstance(value, (int, float)):
                _apply_modifier(player, '_rune', stat, value)
    for stat, value in get_rune_set_bonus(equipped).items():
        if stat in _EQUIP_MODIFIER_STATS and isinstance(value, (int, float)):
            _apply_modifier(player, '_rune_set', stat, value)


# ===== 装备 / 卸下 =====

def equip_rune(player, index):
    """将符文背包中指定索引的符文装备到符文槽。"""
    if not hasattr(player, 'runes') or player.runes is None:
        player.runes = []
    if not hasattr(player, 'equipped_runes') or player.equipped_runes is None:
        player.equipped_runes = []
    if not (0 <= index < len(player.runes)):
        return False, "符文不存在"
    if len(player.equipped_runes) >= RUNE_SLOTS:
        return False, f"符文槽已满（最多 {RUNE_SLOTS} 个），请先卸下一个符文"
    old_bonus = get_rune_set_bonus(player.equipped_runes)
    rune = player.runes.pop(index)
    try:
        apply_rune_contribution(player, rune, +1)
    except Exception:
        player.runes.insert(index, rune)
        raise
    player.equipped_runes.append(rune)
    new_bonus = get_rune_set_bonus(player.equipped_runes)
    _apply_rune_set_delta(player, old_bonus, new_bonus)
    return True, f"装备了 {get_rune_display_name(rune)}"


def unequip_rune(player, index):
    """卸下已装备的指定索引符文，放回符文背包。"""
    if not hasattr(player, 'equipped_runes') or player.equipped_runes is None:
        return False, "没有已装备的符文"
    if not (0 <= index < len(player.equipped_runes)):
        return False, "该符文槽没有符文"
    old_bonus = get_rune_set_bonus(player.equipped_runes)
    rune = player.equipped_runes.pop(index)
    apply_rune_contribution(player, rune, -1)
    if not hasattr(player, 'runes') or player.runes is None:
        player.runes = []
    player.runes.append(rune)
    new_bonus = get_rune_set_bonus(player.equipped_runes)
    _apply_rune_set_delta(player, old_bonus, new_bonus)
    return True, f"卸下了 {get_rune_display_name(rune)}"


# ===== 符文分解与强化 =====

def salvage_rune(player, index):
    """分解背包中的多余符文，转化为符文碎片与符文经验。

    返回 (ok, msg, gained_exp, gained_shards)。
    """
    rune_list = getattr(player, 'runes', None) or []
    if not (0 <= index < len(rune_list)):
        return False, "符文不存在", 0, 0
    rune = rune_list.pop(index)
    gained_exp = get_rune_salvage_exp(rune)
    gained_shards = get_rune_salvage_shards(rune)
    player.rune_exp = int(getattr(player, 'rune_exp', 0) or 0) + gained_exp
    player.rune_shards = int(getattr(player, 'rune_shards', 0) or 0) + gained_shards
    return (True,
            f"分解了 {get_rune_display_name(rune)}，获得 {gained_shards} 符文碎片、{gained_exp} 符文经验",
            gained_exp, gained_shards)


def synthesize_rune(player, floor=1, rune_type=None):
    """消耗符文碎片合成一枚随机品阶的新符文。返回 (ok, msg, rune)。"""
    cost = RUNE_SYNTHESIS_COST
    shards = int(getattr(player, 'rune_shards', 0) or 0)
    if shards < cost:
        return False, f"符文碎片不足（需要 {cost}，当前 {shards}）", None
    if rune_type not in RUNE_TEMPLATES:
        rune_type = random.choice(get_rune_types())
    rarity = roll_rune_quality(floor)
    rune = create_rune_instance(rune_type, floor=floor, rarity=rarity)
    player.rune_shards = shards - cost
    if not hasattr(player, 'runes') or player.runes is None:
        player.runes = []
    player.runes.append(rune)
    return (True,
            f"消耗 {cost} 符文碎片，合成获得 {get_rune_display_name(rune)}",
            rune)


RUNE_REROLL_BASE = {
    'common': 0,
    'uncommon': 0,
    'rare': 0,
    'epic': 120,
    'legendary': 180,
    'divine': 260,
}
RUNE_PRESET_COUNT = 2


def get_rune_affix_reroll_cost(rune):
    """符文已解锁词条重铸费用(没有已解锁词条返回0)。"""
    if not isinstance(rune, dict):
        return 0
    unlocked = [a for a in (rune.get('affixes') or [])
                if isinstance(a, dict) and a.get('unlocked')]
    if not unlocked:
        return 0
    base = RUNE_REROLL_BASE.get(rune.get('rarity', 'common'), 0)
    if base <= 0:
        return 0
    return int(base + get_rune_level(rune) * 15)


def reroll_rune_affixes(player, rune):
    """重铸符文已解锁词条(保留槽位与解锁等级)，已装备时对称更新属性。

    返回 (成功, 消息, 花费金币)。
    """
    if not isinstance(rune, dict):
        return False, "符文不存在", 0
    unlocked = [a for a in (rune.get('affixes') or [])
                if isinstance(a, dict) and a.get('unlocked')]
    if not unlocked:
        return False, "该符文没有已解锁词条，强化到 Lv.3 后再重铸", 0
    cost = get_rune_affix_reroll_cost(rune)
    gold = int(getattr(player, 'gold', 0) or 0)
    if gold < cost:
        return False, f"金币不足，重铸词条需要 {cost} 金币", cost
    equipped = any(r is rune for r in (getattr(player, 'equipped_runes', None) or []))
    if equipped:
        apply_rune_contribution(player, rune, -1)
    for slot in unlocked:
        slot['stat'] = None
        slot['value'] = 0
    for slot in unlocked:
        stat, value = _roll_rune_affix(rune)
        slot['stat'] = stat
        slot['value'] = value
    if equipped:
        apply_rune_contribution(player, rune, +1)
    player.gold = gold - cost
    return True, f"{get_rune_display_name(rune)} 词条重铸完成（花费 {cost} 金币）", cost


def _ensure_rune_presets(player):
    presets = getattr(player, 'rune_presets', None)
    if not isinstance(presets, list) or len(presets) < RUNE_PRESET_COUNT:
        presets = list(presets or [])
        while len(presets) < RUNE_PRESET_COUNT:
            presets.append(None)
        player.rune_presets = presets[:RUNE_PRESET_COUNT]
    return player.rune_presets


def save_rune_preset(player, preset_index):
    """保存当前已装备符文为预设。"""
    import copy
    presets = _ensure_rune_presets(player)
    if not (0 <= preset_index < len(presets)):
        return False, "预设编号无效"
    equipped = getattr(player, 'equipped_runes', None) or []
    if not equipped:
        return False, "当前没有装备任何符文"
    presets[preset_index] = [copy.deepcopy(r) for r in equipped[:RUNE_SLOTS]]
    return True, f"已保存符文预设 {preset_index + 1}"


def load_rune_preset(player, preset_index):
    """切换符文预设：穿戴预设符文并保持预设不变。"""
    presets = _ensure_rune_presets(player)
    if not (0 <= preset_index < len(presets)):
        return False, "预设编号无效"
    preset = presets[preset_index]
    if not isinstance(preset, list) or not preset:
        return False, f"符文预设 {preset_index + 1} 为空，请先保存"
    ok, msg = apply_rune_snapshot(player, preset)
    if not ok:
        return False, msg
    return True, f"已切换符文预设 {preset_index + 1}"


def apply_rune_snapshot(player, preset):
    """应用符文快照（配装预设与符文预设共用；空列表表示卸下全部符文）。

    为防复制符文：若预设中的符文原件仍在背包，会先消耗对应原件；
    切换前的旧符文放回背包（与预设完全相同的直接替换，不重复入包）。
    """
    import copy
    from items import _freeze_value
    if not isinstance(preset, list):
        return False, "符文预设数据无效"
    equipped = list(getattr(player, 'equipped_runes', None) or [])
    rune_bag = getattr(player, 'runes', None)
    if rune_bag is None:
        rune_bag = []
        player.runes = rune_bag

    new_equipped = [copy.deepcopy(r) for r in preset[:RUNE_SLOTS]]
    new_sigs = [_freeze_value(r) for r in new_equipped]
    old_sigs = [_freeze_value(r) for r in equipped]
    matched_old = []
    consume_sigs = []
    for sig in new_sigs:
        matched = None
        for idx, old_sig in enumerate(old_sigs):
            if idx not in matched_old and old_sig == sig:
                matched = idx
                break
        if matched is not None:
            matched_old.append(matched)
        else:
            consume_sigs.append(sig)

    for sig in consume_sigs:
        for idx, owned in enumerate(rune_bag):
            if _freeze_value(owned) == sig:
                rune_bag.pop(idx)
                break

    old_bonus = get_rune_set_bonus(equipped)
    for rune in equipped:
        apply_rune_contribution(player, rune, -1)
    for old_rune in equipped:
        if _freeze_value(old_rune) not in new_sigs:
            rune_bag.append(old_rune)
    for rune in new_equipped:
        apply_rune_contribution(player, rune, +1)
    player.equipped_runes = new_equipped
    new_bonus = get_rune_set_bonus(new_equipped)
    _apply_rune_set_delta(player, old_bonus, new_bonus)
    return True, "已切换符文"


def upgrade_rune(player, index, equipped=False):
    """消耗符文经验强化符文等级。equipped=True 时作用于已装备符文。"""
    list_name = 'equipped_runes' if equipped else 'runes'
    rune_list = getattr(player, list_name, None) or []
    if not (0 <= index < len(rune_list)):
        return False, "符文不存在"
    rune = rune_list[index]
    level = get_rune_level(rune)
    if level >= RUNE_MAX_LEVEL:
        return False, f"{get_rune_display_name(rune)} 已达最高等级 Lv.{RUNE_MAX_LEVEL}"
    cost = get_rune_upgrade_cost(rune)
    current_exp = int(getattr(player, 'rune_exp', 0) or 0)
    if current_exp < cost:
        return False, f"符文经验不足（需要 {cost}，当前 {current_exp}）"

    old_total = get_rune_total_stats(rune)
    old_elem = dict(rune.get('element_dmg') or {})
    new_level = level + 1
    new_stats, new_elem = _scaled_rune_stats(
        rune.get('rune_type'), rune.get('floor', 1), rune.get('rarity', 'common'), new_level)

    player.rune_exp = current_exp - cost
    rune['level'] = new_level
    rune['stats'] = new_stats
    rune['element_dmg'] = new_elem
    unlocked = unlock_rune_affix_for_level(rune, new_level)
    if equipped:
        # 已装备符文需对称替换属性贡献（含已解锁词条）
        apply_rune_contribution(player, {'stats': old_total, 'element_dmg': old_elem}, -1)
        apply_rune_contribution(player, rune, +1)
    msg = f"{get_rune_display_name(rune)} 强化至 Lv.{new_level}（消耗 {cost} 符文经验）"
    if unlocked:
        msg += f"，解锁词条：{format_rune_affix(unlocked)}"
    return True, msg


# ===== 符文合成 =====

def merge_duplicate_runes(player):
    """将 3 枚同名同品阶符文合成为 1 枚更高品阶符文（循环直至无法合成）。

    优先消耗背包中的符文；若需消耗已装备符文，合成的成品会补回装备槽。
    返回本次合成的日志文本列表。
    """
    if not hasattr(player, 'runes') or player.runes is None:
        player.runes = []
    if not hasattr(player, 'equipped_runes') or player.equipped_runes is None:
        player.equipped_runes = []
    logs = []
    for _ in range(200):
        counts = {}
        for rune in list(player.runes) + list(player.equipped_runes):
            if not isinstance(rune, dict):
                continue
            key = (rune.get('rune_type'), rune.get('rarity', 'common'))
            counts[key] = counts.get(key, 0) + 1
        target_key = None
        for key in sorted(counts.keys(), key=lambda k: (str(k[0]), get_rune_quality_rank(k[1]))):
            if counts[key] >= 3 and get_next_quality(key[1]):
                target_key = key
                break
        if not target_key:
            break

        rune_type, rarity = target_key
        next_rarity = get_next_quality(rarity)
        old_bonus = get_rune_set_bonus(player.equipped_runes)

        consumed = []
        new_backpack = []
        for rune in player.runes:
            if (len(consumed) < 3 and isinstance(rune, dict)
                    and rune.get('rune_type') == rune_type
                    and rune.get('rarity', 'common') == rarity):
                consumed.append(rune)
            else:
                new_backpack.append(rune)
        player.runes = new_backpack

        removed_equipped = []
        if len(consumed) < 3:
            new_equipped = []
            for rune in player.equipped_runes:
                if (len(consumed) < 3 and isinstance(rune, dict)
                        and rune.get('rune_type') == rune_type
                        and rune.get('rarity', 'common') == rarity):
                    consumed.append(rune)
                    removed_equipped.append(rune)
                else:
                    new_equipped.append(rune)
            player.equipped_runes = new_equipped

        for rune in removed_equipped:
            apply_rune_contribution(player, rune, -1)

        max_floor = max((int(r.get('floor', 1) or 1) for r in consumed), default=1)
        max_level = max((get_rune_level(r) for r in consumed), default=1)
        merged = create_rune_instance(rune_type, floor=max_floor, rarity=next_rarity, level=max_level)
        if removed_equipped and len(player.equipped_runes) < RUNE_SLOTS:
            player.equipped_runes.append(merged)
            apply_rune_contribution(player, merged, +1)
        else:
            player.runes.append(merged)

        new_bonus = get_rune_set_bonus(player.equipped_runes)
        _apply_rune_set_delta(player, old_bonus, new_bonus)

        from_name = get_rune_display_name({'name': RUNE_TEMPLATES.get(rune_type, {}).get('name', '符文'),
                                           'rarity': rarity})
        logs.append(f"3枚{from_name} → {get_rune_display_name(merged)}")
    return logs


# 符文界面紧凑属性名（避免 6 槽窄卡片中长属性名溢出）
_RUNE_STAT_SHORT_NAMES = {
    'attack': '攻击', 'defense': '防御', 'speed': '速度',
    'max_hp': '生命', 'max_mp': '魔力', 'hp_regen': '生命恢复', 'mp_regen': '魔力恢复',
    'crit_rate': '暴击', 'crit_damage': '暴伤', 'lifesteal': '吸血',
    'dodge_rate': '闪避', 'dmg_reduction': '减伤', 'elem_damage_mult': '元素增伤',
    'skill_power_mult': '技能倍率', 'shield_per_battle': '每战护盾',
    'double_strike_chance': '连击', 'execute_threshold': '斩杀',
}


def format_rune_bonus_short(bonus):
    """将共鸣加成字典格式化为紧凑文本, 供符文界面共鸣栏展示。"""
    from items import PCT_STAT_KEYS, EQUIP_STAT_DISPLAY_NAMES
    parts = []
    for stat, value in (bonus or {}).items():
        if not isinstance(value, (int, float)):
            continue
        name = _RUNE_STAT_SHORT_NAMES.get(stat, EQUIP_STAT_DISPLAY_NAMES.get(stat, stat))
        suffix = '%' if stat in PCT_STAT_KEYS else ''
        parts.append(f"{name}+{value}{suffix}")
    return ' '.join(parts)


def format_rune_effects(rune):
    """返回符文效果文本行列表，供符文界面展示。"""
    from items import PCT_STAT_KEYS, ELEMENT_DISPLAY_NAMES
    lines = []
    for stat, value in (rune.get('stats') or {}).items():
        if not isinstance(value, (int, float)):
            continue
        name = _RUNE_STAT_SHORT_NAMES.get(stat, stat)
        suffix = '%' if stat in PCT_STAT_KEYS else ''
        lines.append(f"{name} +{value}{suffix}")
    for elem, value in (rune.get('element_dmg') or {}).items():
        if not isinstance(value, (int, float)):
            continue
        name = ELEMENT_DISPLAY_NAMES.get(elem, elem)
        lines.append(f"{name}伤害 +{value}")
    affixes = rune.get('affixes') or []
    if isinstance(affixes, list):
        next_locked = None
        for affix in affixes:
            if not isinstance(affix, dict):
                continue
            if affix.get('unlocked'):
                text = format_rune_affix(affix)
                if text:
                    lines.append(f"词条·{text}")
            elif next_locked is None:
                next_locked = int(affix.get('unlock_level', 0) or 0)
        if next_locked:
            lines.append(f"未解锁词条(Lv.{next_locked})")
    return lines
