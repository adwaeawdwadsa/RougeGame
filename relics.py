# -*- coding: utf-8 -*-
"""局内遗物 / 深渊契约系统。

遗物只在当前这一局生效（随存档保存、新开一局/转生后清空），
每局最多携带 MAX_RELICS 件；效果以改变规则为主，而不仅是纯数值加成。
"""
import os
import random

from settings import PATHS

MAX_RELICS = 5
RELIC_ICON_DIR = os.path.join(PATHS['IMAGES'], 'relics')

# kind: relic=遗物, contract=深渊契约
# rarity: common/rare/epic/cursed（仅用于日志与界面配色）
RELICS = {
    'abyss_combo': {
        'id': 'abyss_combo', 'name': '无尽连击', 'kind': 'contract', 'rarity': 'epic',
        'desc': '连击上限 +3，但每回合结束损失 3% 最大生命。',
        'mods': {'combo_cap_add': 3, 'turn_hp_drain_pct': 3.0},
        'flags': [],
    },
    'abyss_undying': {
        'id': 'abyss_undying', 'name': '不朽契约', 'kind': 'contract', 'rarity': 'cursed',
        'desc': '每场战斗首次受到致命伤害时免疫死亡并保留 1 点生命。',
        'mods': {}, 'flags': ['cheat_death'],
    },
    'abyss_echo': {
        'id': 'abyss_echo', 'name': '元素回响', 'kind': 'relic', 'rarity': 'epic',
        'desc': '元素反应伤害 +40%，但受到的元素伤害 +15%。',
        'mods': {'elemental_reaction_pct': 40, 'elemental_taken_pct': 15},
        'flags': [],
    },
    'abyss_potion': {
        'id': 'abyss_potion', 'name': '药剂大师', 'kind': 'relic', 'rarity': 'rare',
        'desc': '药水效果 +50%，使用治疗药水时额外恢复 8% 最大魔力。',
        'mods': {'potion_power_pct': 50, 'potion_mp_pct': 8},
        'flags': [],
    },
    'abyss_auto_potion': {
        'id': 'abyss_auto_potion', 'name': '应急药剂', 'kind': 'relic', 'rarity': 'rare',
        'desc': '战斗中生命首次低于 30% 时自动使用一瓶治疗药水（每场 1 次，不消耗回合）。',
        'mods': {}, 'flags': ['auto_potion'],
    },
    'abyss_merchant': {
        'id': 'abyss_merchant', 'name': '黑市契约', 'kind': 'contract', 'rarity': 'cursed',
        'desc': '商店购买价格 -30%，但战斗中无法逃跑。',
        'mods': {'shop_buy_pct': -30}, 'flags': ['no_flee'],
    },
    'abyss_glass': {
        'id': 'abyss_glass', 'name': '玻璃大炮', 'kind': 'contract', 'rarity': 'cursed',
        'desc': '造成伤害 +25%，但受到伤害 +25%。',
        'mods': {'dmg_dealt_pct': 25, 'dmg_taken_pct': 25},
        'flags': [],
    },
    'abyss_vampire': {
        'id': 'abyss_vampire', 'name': '血族契约', 'kind': 'contract', 'rarity': 'epic',
        'desc': '生命汲取 +15%，但受到的治疗效果 -30%。',
        'mods': {'lifesteal_pct': 15, 'heal_pct': -30},
        'flags': [],
    },
    'abyss_thorns': {
        'id': 'abyss_thorns', 'name': '荆棘之拥', 'kind': 'relic', 'rarity': 'rare',
        'desc': '荆棘反伤 +20%，但闪避率 -8%。',
        'mods': {'thorns_pct': 20, 'dodge_pct': -8},
        'flags': [],
    },
    'abyss_crit': {
        'id': 'abyss_crit', 'name': '赌徒之眼', 'kind': 'relic', 'rarity': 'rare',
        'desc': '暴击率 +15%，但闪避率 -10%。',
        'mods': {'crit_rate_pct': 15, 'dodge_pct': -10},
        'flags': [],
    },
    'abyss_execute': {
        'id': 'abyss_execute', 'name': '处决者', 'kind': 'relic', 'rarity': 'rare',
        'desc': '斩杀线 +10%，但防御力 -15%。',
        'mods': {'execute_pct': 10, 'defense_pct': -15},
        'flags': [],
    },
    'abyss_mana': {
        'id': 'abyss_mana', 'name': '奥术虹吸', 'kind': 'relic', 'rarity': 'rare',
        'desc': '技能 MP 消耗 -25%，但普通攻击伤害 -15%。',
        'mods': {'mp_cost_pct': -25, 'basic_dmg_pct': -15},
        'flags': [],
    },
    'abyss_spell': {
        'id': 'abyss_spell', 'name': '法术狂热', 'kind': 'relic', 'rarity': 'rare',
        'desc': '技能伤害 +20%，但普通攻击伤害 -15%。',
        'mods': {'skill_dmg_pct': 20, 'basic_dmg_pct': -15},
        'flags': [],
    },
    'abyss_combo_fury': {
        'id': 'abyss_combo_fury', 'name': '连击狂热', 'kind': 'contract', 'rarity': 'cursed',
        'desc': '连击增伤 +20%，但受到伤害 +10%。',
        'mods': {'combo_dmg_pct': 20, 'dmg_taken_pct': 10},
        'flags': [],
    },
    'abyss_elemental': {
        'id': 'abyss_elemental', 'name': '元素大师', 'kind': 'relic', 'rarity': 'epic',
        'desc': '全部元素附伤 +20%，但物理伤害 -10%。',
        'mods': {'elem_all_pct': 20, 'physical_dmg_pct': -10},
        'flags': [],
    },
    'abyss_poison': {
        'id': 'abyss_poison', 'name': '剧毒契约', 'kind': 'contract', 'rarity': 'epic',
        'desc': '中毒与毒伤技能 +50%，但自身受到的中毒伤害 +25%。',
        'mods': {'poison_dmg_pct': 50, 'poison_taken_pct': 25},
        'flags': [],
    },
    'abyss_frost': {
        'id': 'abyss_frost', 'name': '霜雷增幅', 'kind': 'relic', 'rarity': 'rare',
        'desc': '冰/雷元素伤害 +25%，但火/毒/暗影元素伤害 -10%。',
        'mods': {'elem_ice_pct': 25, 'elem_lightning_pct': 25,
                 'elem_fire_pct': -10, 'elem_poison_pct': -10, 'elem_shadow_pct': -10},
        'flags': [],
    },
    'abyss_fire': {
        'id': 'abyss_fire', 'name': '烈焰之心', 'kind': 'relic', 'rarity': 'rare',
        'desc': '火元素伤害 +30%，但受到的治疗效果 -20%。',
        'mods': {'elem_fire_pct': 30, 'heal_pct': -20},
        'flags': [],
    },
    'abyss_shadow': {
        'id': 'abyss_shadow', 'name': '暗影契约', 'kind': 'contract', 'rarity': 'cursed',
        'desc': '暗影元素伤害 +30%，但闪避率 -10%。',
        'mods': {'elem_shadow_pct': 30, 'dodge_pct': -10},
        'flags': [],
    },
    'abyss_venom_elem': {
        'id': 'abyss_venom_elem', 'name': '毒潮涌动', 'kind': 'relic', 'rarity': 'rare',
        'desc': '毒元素伤害 +30%，但防御力 -15%。',
        'mods': {'elem_poison_pct': 30, 'defense_pct': -15},
        'flags': [],
    },
    'abyss_boss': {
        'id': 'abyss_boss', 'name': '屠龙者', 'kind': 'relic', 'rarity': 'epic',
        'desc': '对 BOSS 伤害 +25%，但对普通怪物伤害 -10%。',
        'mods': {'boss_dmg_pct': 25, 'normal_dmg_pct': -10},
        'flags': [],
    },
    'abyss_elite': {
        'id': 'abyss_elite', 'name': '精英猎人', 'kind': 'relic', 'rarity': 'rare',
        'desc': '对精英伤害 +25%，但金币获取 -20%。',
        'mods': {'elite_dmg_pct': 25, 'gold_gain_pct': -20},
        'flags': [],
    },
    'abyss_greed': {
        'id': 'abyss_greed', 'name': '贪婪之心', 'kind': 'contract', 'rarity': 'cursed',
        'desc': '金币获取与掉落率 +25%，但受到伤害 +10%。',
        'mods': {'gold_gain_pct': 25, 'drop_rate_pct': 25, 'dmg_taken_pct': 10},
        'flags': [],
    },
    'abyss_lucky': {
        'id': 'abyss_lucky', 'name': '幸运儿', 'kind': 'relic', 'rarity': 'rare',
        'desc': '符文掉率 +20%，但经验获取 -15%。',
        'mods': {'rune_rate_pct': 20, 'exp_gain_pct': -15},
        'flags': [],
    },
    'abyss_scholar': {
        'id': 'abyss_scholar', 'name': '学者之魂', 'kind': 'relic', 'rarity': 'rare',
        'desc': '经验获取 +25%，但攻击力 -10%。',
        'mods': {'exp_gain_pct': 25, 'attack_pct': -10},
        'flags': [],
    },
    'abyss_guard': {
        'id': 'abyss_guard', 'name': '铁壁契约', 'kind': 'contract', 'rarity': 'rare',
        'desc': '防御力 +25%，但攻击力 -10%。',
        'mods': {'defense_pct': 25, 'attack_pct': -10},
        'flags': [],
    },
    'abyss_berserk': {
        'id': 'abyss_berserk', 'name': '狂战士', 'kind': 'contract', 'rarity': 'rare',
        'desc': '攻击力 +20%，但防御力 -20%。',
        'mods': {'attack_pct': 20, 'defense_pct': -20},
        'flags': [],
    },
    'abyss_tower': {
        'id': 'abyss_tower', 'name': '主塔誓约', 'kind': 'contract', 'rarity': 'rare',
        'desc': '在主塔中造成伤害 +20%，但在地区中造成伤害 -10%。',
        'mods': {'tower_dmg_pct': 20, 'region_dmg_pct': -10},
        'flags': [],
    },
    'abyss_region': {
        'id': 'abyss_region', 'name': '地区行者', 'kind': 'relic', 'rarity': 'rare',
        'desc': '在地区中造成伤害 +20%，但在主塔中造成伤害 -10%。',
        'mods': {'region_dmg_pct': 20, 'tower_dmg_pct': -10},
        'flags': [],
    },
    'abyss_resolve': {
        'id': 'abyss_resolve', 'name': '不屈意志', 'kind': 'relic', 'rarity': 'rare',
        'desc': '每场战斗胜利后恢复 8% 最大生命，但药水效果 -30%。',
        'mods': {'post_battle_heal_pct': 8, 'potion_power_pct': -30},
        'flags': [],
    },
}

RELIC_ORDER = list(RELICS.keys())

# 稀有度权重：普通/稀有/史诗/诅咒。实际抽取时按可用遗物的稀有度加权，
# 不同来源有不同偏向，避免高价值遗物与诅咒契约等概率出现。
DEFAULT_RELIC_RARITY_WEIGHTS = {'common': 40, 'rare': 50, 'epic': 35, 'cursed': 15}
RELIC_SOURCE_RARITY_WEIGHTS = {
    'boss': {'common': 15, 'rare': 30, 'epic': 50, 'cursed': 20},
    'elite': {'common': 25, 'rare': 55, 'epic': 30, 'cursed': 15},
    'event': {'common': 30, 'rare': 50, 'epic': 35, 'cursed': 15},
}

# 遗物共鸣：同时携带指定系列/类型达到件数时触发的额外规则加成
RELIC_RESONANCES = [
    {
        'id': 'elemental', 'name': '元素共鸣', 'need': 3,
        'desc': '同时携带 3 件元素系遗物/契约：元素伤害 +10%，元素反应伤害 +10%。',
        'mods': {'elem_all_pct': 10, 'elemental_reaction_pct': 10}, 'flags': [],
        'members': ['abyss_echo', 'abyss_elemental', 'abyss_frost', 'abyss_fire',
                    'abyss_shadow', 'abyss_venom_elem', 'abyss_poison'],
    },
    {
        'id': 'abyss_pact', 'name': '深渊誓约', 'need': 2,
        'desc': '同时携带 2 件深渊契约：造成伤害 +6%，受到伤害 -4%。',
        'mods': {'dmg_dealt_pct': 6, 'dmg_taken_pct': -4}, 'flags': [],
        'kinds': ['contract'],
    },
    {
        'id': 'slayer', 'name': '猎杀共鸣', 'need': 3,
        'desc': '同时携带 3 件猎杀系遗物/契约：暴击率 +5%，斩杀线 +5%。',
        'mods': {'crit_rate_pct': 5, 'execute_pct': 5}, 'flags': [],
        'members': ['abyss_boss', 'abyss_elite', 'abyss_execute', 'abyss_berserk',
                    'abyss_combo_fury', 'abyss_combo', 'abyss_glass', 'abyss_crit'],
    },
]

# 30 件遗物/契约与 DCSS RLTiles 候选图标的对应关系
_RELIC_ICON_FILES = {
    'abyss_combo': 'relic_golden_staff.png',
    'abyss_undying': 'relic_aegis_brooch.png',
    'abyss_echo': 'relic_elemental_rift.png',
    'abyss_potion': 'relic_astral_orb.png',
    'abyss_auto_potion': 'relic_vitality_gem.png',
    'abyss_merchant': 'relic_golden_ziggurat.png',
    'abyss_glass': 'relic_phantom_mirror.png',
    'abyss_vampire': 'relic_bloodlust.png',
    'abyss_thorns': 'relic_lightning_rod.png',
    'abyss_crit': 'relic_true_sight.png',
    'abyss_execute': 'relic_death_whisper.png',
    'abyss_mana': 'relic_star_mage_ring.png',
    'abyss_spell': 'relic_star_staff.png',
    'abyss_combo_fury': 'relic_octa_flame_ring.png',
    'abyss_elemental': 'relic_dream_prism.png',
    'abyss_poison': 'relic_medusa_eye.png',
    'abyss_frost': 'relic_storm_heart.png',
    'abyss_fire': 'relic_dragon_soul.png',
    'abyss_shadow': 'relic_book_of_dead.png',
    'abyss_venom_elem': 'relic_veil_crystal.png',
    'abyss_boss': 'relic_abyss_orb.png',
    'abyss_elite': 'relic_skull_lantern.png',
    'abyss_greed': 'relic_scarab_sigil.png',
    'abyss_lucky': 'relic_fate_feather.png',
    'abyss_scholar': 'relic_hermit_star.png',
    'abyss_guard': 'relic_tortoise_ring.png',
    'abyss_berserk': 'relic_beast_box.png',
    'abyss_tower': 'relic_rune_stone.png',
    'abyss_region': 'relic_hare_ring.png',
    'abyss_resolve': 'relic_fortress_core.png',
}
for _rid, _icon in _RELIC_ICON_FILES.items():
    if _rid in RELICS:
        RELICS[_rid]['icon'] = _icon

RELIC_RARITY_COLORS = {
    'common': (200, 220, 230),
    'rare': (100, 200, 255),
    'epic': (200, 140, 255),
    'cursed': (255, 140, 100),
}

RELIC_RARITY_LABELS = {
    'common': '普通',
    'rare': '稀有',
    'epic': '史诗',
    'cursed': '诅咒',
}

RELIC_KIND_LABELS = {
    'relic': '遗物',
    'contract': '深渊契约',
}


def ensure_relics(player):
    """确保玩家存在遗物列表(兼容旧存档/旧快照)。"""
    if player is None:
        return []
    if not isinstance(getattr(player, 'relics', None), list):
        player.relics = []
    return player.relics


def get_relic_def(relic_id):
    return RELICS.get(relic_id)


def get_relic_icon_path(relic_or_id):
    """返回遗物图标绝对路径；定义无效或文件缺失时返回 None。"""
    relic = RELICS.get(relic_or_id) if isinstance(relic_or_id, str) else relic_or_id
    if not isinstance(relic, dict):
        return None
    icon = relic.get('icon')
    if not icon:
        return None
    path = os.path.join(RELIC_ICON_DIR, icon)
    return path if os.path.isfile(path) else None


def get_relic_slots(player):
    """返回长度固定为 MAX_RELICS 的遗物栏位列表(空栏位为 None)，供图标界面渲染。"""
    ids = ensure_relics(player)
    slots = []
    for idx in range(MAX_RELICS):
        rid = ids[idx] if idx < len(ids) else None
        relic = RELICS.get(rid) if rid else None
        if relic is None:
            slots.append(None)
            continue
        rarity = relic.get('rarity', 'common')
        kind = relic.get('kind', 'relic')
        slots.append({
            'id': rid,
            'name': relic.get('name', rid),
            'kind': kind,
            'kind_label': RELIC_KIND_LABELS.get(kind, '遗物'),
            'rarity': rarity,
            'rarity_label': RELIC_RARITY_LABELS.get(rarity, '普通'),
            'rarity_color': RELIC_RARITY_COLORS.get(rarity, (255, 220, 150)),
            'desc': relic.get('desc', ''),
            'icon': relic.get('icon', ''),
            'icon_path': get_relic_icon_path(relic),
        })
    return slots


def get_player_relics(player):
    """返回玩家当前携带的遗物定义列表。"""
    ids = ensure_relics(player)
    return [RELICS[rid] for rid in ids if rid in RELICS]


def get_relic_names(player):
    return [r.get('name', r.get('id', '')) for r in get_player_relics(player)]


def get_relic_rarity_weights(source=''):
    """按掉落来源返回稀有度权重：BOSS 偏向史诗、精英偏向稀有、事件均衡。"""
    text = str(source or '')
    lower = text.lower()
    if 'boss' in lower or '首领' in text or 'BOSS' in text:
        return RELIC_SOURCE_RARITY_WEIGHTS['boss']
    if '精英' in text or 'elite' in lower:
        return RELIC_SOURCE_RARITY_WEIGHTS['elite']
    if text:
        return RELIC_SOURCE_RARITY_WEIGHTS['event']
    return DEFAULT_RELIC_RARITY_WEIGHTS


def get_active_resonances(player):
    """返回当前已激活的遗物共鸣列表（含当前计数）。"""
    relics_list = get_player_relics(player)
    owned_ids = {r.get('id') for r in relics_list}
    active = []
    for resonance in RELIC_RESONANCES:
        if resonance.get('members'):
            count = sum(1 for rid in owned_ids if rid in resonance['members'])
        elif resonance.get('kinds'):
            count = sum(1 for r in relics_list if r.get('kind') in resonance['kinds'])
        else:
            count = 0
        if count >= int(resonance.get('need', 1)):
            item = dict(resonance)
            item['count'] = count
            active.append(item)
    return active


def get_relic_mod(player, key, default=0.0):
    """汇总玩家所有遗物与已激活共鸣在某项修正上的数值(百分比类返回百分数)。"""
    total = default
    for relic in get_player_relics(player):
        val = (relic.get('mods') or {}).get(key)
        if isinstance(val, (int, float)):
            total += val
    for resonance in get_active_resonances(player):
        val = (resonance.get('mods') or {}).get(key)
        if isinstance(val, (int, float)):
            total += val
    return total


def has_relic_flag(player, flag):
    for relic in get_player_relics(player):
        if flag in (relic.get('flags') or []):
            return True
    for resonance in get_active_resonances(player):
        if flag in (resonance.get('flags') or []):
            return True
    return False


def add_relic(player, relic_id, game_state=None, silent=False):
    """给玩家添加一件遗物；返回 (ok, message, color)。"""
    relic = RELICS.get(relic_id)
    if player is None or relic is None:
        return False, '未知的遗物', (255, 120, 120)
    ids = ensure_relics(player)
    if relic_id in ids:
        return False, f"已拥有遗物【{relic['name']}】", (255, 200, 120)
    if len(ids) >= MAX_RELICS:
        return False, f"遗物栏已满（{len(ids)}/{MAX_RELICS}），无法携带【{relic['name']}】", (255, 180, 100)
    ids.append(relic_id)
    kind_label = '深渊契约' if relic.get('kind') == 'contract' else '遗物'
    msg = f"获得{kind_label}【{relic['name']}】：{relic['desc']}"
    if game_state is not None and hasattr(game_state, 'add_log') and not silent:
        color = RELIC_RARITY_COLORS.get(relic.get('rarity', 'common'), (255, 220, 150))
        game_state.add_log(f"✦ {msg}", color)
    return True, msg, RELIC_RARITY_COLORS.get(relic.get('rarity', 'common'), (255, 220, 150))


def roll_relic_drop(player, chance=1.0, rarity_weights=None):
    """按概率与稀有度权重抽取一件玩家尚未拥有的遗物；未抽中/已满返回 None。"""
    if player is None:
        return None
    if chance < 1.0 and random.random() >= chance:
        return None
    owned = set(ensure_relics(player))
    available = [rid for rid in RELIC_ORDER if rid not in owned]
    if not available:
        return None
    weights_map = rarity_weights or DEFAULT_RELIC_RARITY_WEIGHTS
    candidates = []
    weights = []
    for rid in available:
        rarity = RELICS[rid].get('rarity', 'common')
        weight = weights_map.get(rarity, 1)
        if weight and weight > 0:
            candidates.append(rid)
            weights.append(weight)
    if not candidates:
        return random.choice(available)
    return random.choices(candidates, weights=weights, k=1)[0]


def grant_random_relic(player, game_state=None, chance=1.0, source=''):
    """概率给玩家发放一件随机遗物；栏位已满时转化为金币(返回结果)。"""
    if player is None:
        return False, '', (200, 200, 200)
    # 先判定掉落概率，避免栏位已满时未命中概率也白送金币
    if chance < 1.0 and random.random() >= chance:
        return False, '', (200, 200, 200)
    if len(ensure_relics(player)) >= MAX_RELICS:
        bonus = 40 + int(getattr(game_state, 'dungeon_floor', 1) or 1) * 5
        player.gold = int(getattr(player, 'gold', 0) or 0) + bonus
        if game_state is not None and hasattr(game_state, 'total_gold'):
            game_state.total_gold = int(getattr(game_state, 'total_gold', 0) or 0) + bonus
        msg = f"遗物栏已满，{source + '遗物' if source else '遗物'}转化为 {bonus} 金币"
        if game_state is not None and hasattr(game_state, 'add_log'):
            game_state.add_log(f"✦ {msg}", (255, 200, 120))
        return False, msg, (255, 200, 120)
    rid = roll_relic_drop(player, chance=1.0,
                          rarity_weights=get_relic_rarity_weights(source))
    if not rid:
        return False, '', (200, 200, 200)
    ok, msg, color = add_relic(player, rid, game_state=game_state)
    if ok and source and game_state is not None and hasattr(game_state, 'add_log'):
        game_state.add_log(f"（来源：{source}）", (200, 200, 220))
    return ok, msg, color


def reset_battle_relic_state(player):
    """每场战斗开始/结束时重置遗物的每场限次标记。"""
    if player is not None:
        player._relic_battle_used = {}


def get_relic_stat_rows(player):
    """给状态/详细属性面板使用的遗物总览行。"""
    relics = get_player_relics(player)
    if not relics:
        return [('尚未获得遗物/契约', f"0/{MAX_RELICS}")]
    rows = []
    for relic in relics:
        kind = '契约' if relic.get('kind') == 'contract' else '遗物'
        rows.append((f"[{kind}] {relic['name']}", relic.get('desc', '')))
    for resonance in get_active_resonances(player):
        rows.append((f"[共鸣] {resonance['name']}", resonance.get('desc', '')))
    rows.append(('遗物栏位', f"{len(relics)}/{MAX_RELICS}"))
    return rows
