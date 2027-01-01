# world_map.py
"""世界地图 / 地区刷怪系统。

到达第 15 层后解锁世界地图，玩家可从探索界面按 [G] 打开地图，
前往不同地区刷怪。不同地区拥有独立的敌人/奖励/掉落效果；
在地区中战斗不会推进主塔层数，可随时返回主塔继续攀登。
"""
import random

MAP_UNLOCK_FLOOR = 15
# 地区击杀里程碑：每 5 击杀发放金币+符文经验，每 10 击杀额外必掉一枚符文
REGION_MILESTONE_STEP = 5
REGION_MILESTONE_RUNE_STEP = 10
# 地区击杀达到该倍数时，下一次探索将挑战地区首领
REGION_BOSS_KILL_STEP = 10
# 地区探索触发地区专属事件的概率
REGION_EVENT_CHANCE = 0.30
# 地区声望等级门槛
REGION_REP_RANKS = (
    (0, '陌生'), (20, '友善'), (50, '尊敬'), (100, '崇敬'), (200, '传奇'),
)

# 地区赐福：刷地区可直接提升战力(本局永久生效)
# 累计声望每达到一档 +1 层(友善/尊敬/崇敬/传奇共4层)，首次击败地区首领额外 +1 层(征服)，上限 5 层。
# 每层提供该地区主题的属性加成，汇总写入 player._region_<stat> 并参与战斗结算。
REGION_BLESSINGS = {
    'forest':  {'name': '幽林生机', 'stats': {'hp_regen_pct': 2, 'lifesteal': 1}},
    'volcano': {'name': '熔火之心', 'stats': {'crit_damage': 6, 'elem_damage_mult': 1}},
    'tundra':  {'name': '霜甲护佑', 'stats': {'dmg_reduction': 1, 'guard_bonus': 2}},
    'highland': {'name': '雷霆掌控', 'stats': {'skill_power_mult': 2, 'cooldown_reduction': 1}},
    'crypt':   {'name': '亡者低语', 'stats': {'elem_penetration': 2, 'boss_damage': 3}},
    'desert':  {'name': '烈日余晖', 'stats': {'crit_rate': 1, 'crit_damage': 4}},
    'ocean':   {'name': '潮汐庇护', 'stats': {'dmg_reduction': 1, 'mp_regen_pct': 3}},
    'sky':     {'name': '星穹加护', 'stats': {'elem_damage_mult': 2, 'skill_power_mult': 2}},
}
REGION_BLESSING_MAX_LEVEL = len(REGION_REP_RANKS) - 1 + 1  # 4 层声望 + 1 层征服 = 5 层

# 地区定义：main 为主塔推进线，其余为可前往的刷怪地区
REGIONS = {
    'main': {
        'id': 'main', 'name': '试炼主塔', 'icon': '塔', 'color': (230, 220, 190),
        'desc': '继续向上攀登主塔，推进层数并挑战每3层一次的BOSS。',
        'unlock_floor': 1, 'farming': False,
        'effects': ['推进主塔层数', '每层选择房间', '每3层BOSS战'],
        'enemy_stat': 1.0, 'enemy_speed': 1.0,
        'exp_mult': 1.0, 'gold_mult': 1.0,
        'drop_mult': 1.0, 'rune_drop_bonus': 0.0,
        'elite_chance': 0.0, 'rarity_bonus': 0.0,
        'element_bias': None, 'enemy_resist': {},
        'rune_exp_per_kill': 0,
        'background': 'region_main.png',
        'elements': [], 'elite_elements': [],
        'enemy_pool': [], 'mini_boss': None,
        'material_id': None, 'set_id': None, 'rune_type': None,
    },
    'forest': {
        'id': 'forest', 'name': '幽暗森林', 'icon': '林', 'color': (100, 230, 140),
        'desc': '密林怪物密集，适合刷取经验与战利品',
        'unlock_floor': 15, 'farming': True,
        'effects': ['敌人生命 -10%', '经验获取 +25%', '掉落率 +15%', '毒系装备掉率提升'],
        'enemy_stat': 1.0, 'enemy_hp': 0.90, 'enemy_speed': 1.0,
        'exp_mult': 1.25, 'gold_mult': 0.90,
        'drop_mult': 1.15, 'rune_drop_bonus': 0.02,
        'elite_chance': 0.06, 'rarity_bonus': 0.0,
        'element_bias': 'poison', 'enemy_resist': {'poison': 15},
        'rune_exp_per_kill': 0,
        'background': 'region_forest.png',
        # 地区专属内容
        'elements': ['poison'], 'elite_elements': ['poison', 'shadow'],
        'enemy_pool': ['greenGoblin', 'mossfungus', 'trent', 'gloomwidow', 'swampy'],
        'mini_boss': {'name': '腐沼树妖', 'image': 'trent',
                      'desc': '盘踞幽暗森林深处的腐化树妖，毒雾弥漫。'},
        'material_id': 'forest_spore', 'set_id': 'venom', 'rune_type': 'earth',
        'flavor': {'place': '幽暗密林', 'item': '毒腺', 'shrine': '藤蔓祭坛',
                   'enemy': '剧毒蛛群', 'npc': '采药人', 'relic': '腐木遗物'},
    },
    'volcano': {
        'id': 'volcano', 'name': '熔火深渊', 'icon': '焰', 'color': (255, 110, 60),
        'desc': '岩浆翻涌的深渊，敌人攻势凶猛，但金币与火系装备丰厚。',
        'unlock_floor': 15, 'farming': True,
        'effects': ['敌人攻击 +20%', '金币获取 +40%', '火系装备掉率提升', '敌人火抗 +20'],
        'enemy_stat': 1.0, 'enemy_attack': 1.20, 'enemy_speed': 1.0,
        'exp_mult': 1.05, 'gold_mult': 1.40,
        'drop_mult': 1.20, 'rune_drop_bonus': 0.03,
        'elite_chance': 0.05, 'rarity_bonus': 0.02,
        'element_bias': 'fire', 'enemy_resist': {'fire': 20},
        'rune_exp_per_kill': 0,
        'background': 'region_volcano.png',
        'elements': ['fire'], 'elite_elements': ['fire', 'lightning'],
        'enemy_pool': ['redImp', 'blackflame', 'yburn', 'adamngolem', 'flare'],
        'mini_boss': {'name': '熔岩巨像', 'image': 'adamngolem',
                      'desc': '由熔火深渊的岩浆与岩石凝成的巨像，每一击都带着灼热。'},
        'material_id': 'volcano_core', 'set_id': 'flame', 'rune_type': 'flame',
        'flavor': {'place': '熔岩裂谷', 'item': '余烬', 'shrine': '烈焰祭坛',
                   'enemy': '火岩兽群', 'npc': '熔炉工匠', 'relic': '熔火残骸'},
    },
    'tundra': {
        'id': 'tundra', 'name': '霜寂雪原', 'icon': '雪', 'color': (120, 200, 255),
        'desc': '冰封雪原，敌人行动迟缓但防御厚重，符文掉落提升。',
        'unlock_floor': 15, 'farming': True,
        'effects': ['敌人速度 -15%', '敌人防御 +15%', '符文掉率 +10%', '冰系装备掉率提升'],
        'enemy_stat': 1.0, 'enemy_defense': 1.15, 'enemy_speed': 0.85,
        'exp_mult': 1.10, 'gold_mult': 1.05,
        'drop_mult': 1.05, 'rune_drop_bonus': 0.10,
        'elite_chance': 0.04, 'rarity_bonus': 0.0,
        'element_bias': 'ice', 'enemy_resist': {'ice': 20},
        'rune_exp_per_kill': 1,
        'background': 'region_tundra.png',
        'elements': ['ice'], 'elite_elements': ['ice', 'lightning'],
        'enemy_pool': ['freeziabat', 'iceZombie', 'crystelle', 'blizzard', 'cooldust'],
        'mini_boss': {'name': '霜寂冰龙', 'image': 'crystaldragon',
                      'desc': '沉眠于雪原冰层下的晶龙，吐息可冻结整片山谷。'},
        'material_id': 'tundra_crystal', 'set_id': 'frost', 'rune_type': 'frost',
        'flavor': {'place': '冰封雪谷', 'item': '冰晶', 'shrine': '寒霜祭坛',
                   'enemy': '雪原兽群', 'npc': '雪原猎手', 'relic': '冰封遗物'},
    },
    'highland': {
        'id': 'highland', 'name': '雷鸣高地', 'icon': '雷', 'color': (255, 225, 90),
        'desc': '雷云笼罩的高地，精英怪物频出，经验奖励极高。',
        'unlock_floor': 20, 'farming': True,
        'effects': ['精英出现率 +20%', '敌人速度 +10%', '经验获取 +40%', '雷系装备掉率提升'],
        'enemy_stat': 1.05, 'enemy_speed': 1.10,
        'exp_mult': 1.40, 'gold_mult': 1.15,
        'drop_mult': 1.15, 'rune_drop_bonus': 0.04,
        'elite_chance': 0.20, 'rarity_bonus': 0.02,
        'element_bias': 'lightning', 'enemy_resist': {'lightning': 15},
        'rune_exp_per_kill': 2,
        'background': 'region_highland.png',
        'elements': ['lightning'], 'elite_elements': ['lightning', 'fire'],
        'enemy_pool': ['harpy', 'orcShaman', 'fanwizard', 'mindflare', 'dualknight'],
        'mini_boss': {'name': '雷鸣巨鸟', 'image': 'giantbird',
                      'desc': '乘雷云而行的巨鸟，羽翼间不断迸发高压电弧。'},
        'material_id': 'highland_shard', 'set_id': 'thunder', 'rune_type': 'storm',
        'flavor': {'place': '雷云高地', 'item': '雷晶', 'shrine': '雷鸣祭坛',
                   'enemy': '高地兽群', 'npc': '避雷学者', 'relic': '雷击遗物'},
    },
    'crypt': {
        'id': 'crypt', 'name': '暗影墓园', 'icon': '墓', 'color': (170, 110, 245),
        'desc': '亡者游荡的墓园，敌人更加强大，但稀有掉落与符文经验丰厚。',
        'unlock_floor': 25, 'farming': True,
        'effects': ['敌人全属性 +15%', '稀有掉落提升', '符文掉率 +15%', '击杀额外获得符文经验'],
        'enemy_stat': 1.15, 'enemy_speed': 1.0,
        'exp_mult': 1.20, 'gold_mult': 1.20,
        'drop_mult': 1.25, 'rune_drop_bonus': 0.15,
        'elite_chance': 0.10, 'rarity_bonus': 0.06,
        'element_bias': 'shadow', 'enemy_resist': {'shadow': 20},
        'rune_exp_per_kill': 5,
        'background': 'region_crypt.png',
        'elements': ['shadow'], 'elite_elements': ['shadow', 'poison'],
        'enemy_pool': ['skeleton', 'zombie', 'mummy', 'shadedancer', 'grandmummy'],
        'mini_boss': {'name': '墓园死灵领主', 'image': 'darkNecromancer',
                      'desc': '统御亡者墓园的古老死灵领主，暗影魔力深不可测。'},
        'material_id': 'crypt_dust', 'set_id': 'shadow', 'rune_type': 'shadow',
        'flavor': {'place': '幽暗墓园', 'item': '暗尘', 'shrine': '亡魂祭坛',
                   'enemy': '亡者群', 'npc': '守墓人', 'relic': '古老棺椁'},
    },
    'desert': {
        'id': 'desert', 'name': '炙沙王陵', 'icon': '陵', 'color': (255, 190, 90),
        'desc': '黄沙掩埋的古王陵寝，敌人攻势凶猛，金币与稀有掉落丰厚。',
        'unlock_floor': 30, 'farming': True,
        'effects': ['敌人攻击 +25%', '金币获取 +50%', '稀有掉落提升', '火系装备掉率提升'],
        'enemy_stat': 1.20, 'enemy_attack': 1.25, 'enemy_speed': 1.05,
        'exp_mult': 1.15, 'gold_mult': 1.50,
        'drop_mult': 1.30, 'rune_drop_bonus': 0.08,
        'elite_chance': 0.12, 'rarity_bonus': 0.05,
        'element_bias': 'fire', 'enemy_resist': {'fire': 25},
        'rune_exp_per_kill': 3,
        'background': 'region_desert.png',
        'elements': ['fire'], 'elite_elements': ['fire', 'shadow'],
        'enemy_pool': ['sandbear', 'sandcrawler', 'sphinx2[1]', 'serpentina', 'redskull[1]'],
        'mini_boss': {'name': '无面法老', 'image': 'sphinx-faceless[1]',
                      'desc': '沉睡于王陵深处的无面法老，以烈焰守护陪葬的黄金。'},
        'material_id': 'desert_sunorb', 'set_id': 'solar', 'rune_type': 'flame',
        'flavor': {'place': '黄沙王陵', 'item': '日珠', 'shrine': '太阳祭坛',
                   'enemy': '王陵守卫', 'npc': '盗墓向导', 'relic': '法老金棺'},
    },
    'ocean': {
        'id': 'ocean', 'name': '沉没深海', 'icon': '海', 'color': (90, 180, 255),
        'desc': '沉入海底的远古遗迹，敌人防御厚重，但符文与材料掉落丰厚。',
        'unlock_floor': 35, 'farming': True,
        'effects': ['敌人防御 +20%', '敌人速度 -10%', '符文掉率 +20%', '冰系装备掉率提升'],
        'enemy_stat': 1.25, 'enemy_defense': 1.20, 'enemy_speed': 0.90,
        'exp_mult': 1.25, 'gold_mult': 1.15,
        'drop_mult': 1.20, 'rune_drop_bonus': 0.20,
        'elite_chance': 0.10, 'rarity_bonus': 0.05,
        'element_bias': 'ice', 'enemy_resist': {'ice': 25},
        'rune_exp_per_kill': 4,
        'background': 'region_ocean.png',
        'elements': ['ice'], 'elite_elements': ['ice', 'lightning'],
        'enemy_pool': ['seadevil', 'shark01[1]', 'deep-one-re03[1]', 'waterscorp', 'nessi2[1]'],
        'mini_boss': {'name': '深渊巨妖', 'image': 'cthluh-squid[1]',
                      'desc': '盘踞海底遗迹的深渊巨妖，触须缠绕着沉船的残骸。'},
        'material_id': 'ocean_pearl', 'set_id': 'tide', 'rune_type': 'spirit',
        'flavor': {'place': '海底遗迹', 'item': '灵珠', 'shrine': '海神祭坛',
                   'enemy': '深海兽群', 'npc': '采珠人', 'relic': '沉船遗宝'},
    },
    'sky': {
        'id': 'sky', 'name': '苍穹天阙', 'icon': '穹', 'color': (200, 170, 255),
        'desc': '悬浮云海之上的天阙遗迹，精英辈出，但经验与稀有掉落极高。',
        'unlock_floor': 40, 'farming': True,
        'effects': ['敌人全属性 +25%', '精英出现率 +25%', '经验获取 +50%', '稀有掉落大幅提升'],
        'enemy_stat': 1.30, 'enemy_speed': 1.10,
        'exp_mult': 1.50, 'gold_mult': 1.30,
        'drop_mult': 1.35, 'rune_drop_bonus': 0.15,
        'elite_chance': 0.25, 'rarity_bonus': 0.10,
        'element_bias': 'lightning', 'enemy_resist': {'lightning': 25},
        'rune_exp_per_kill': 6,
        'background': 'region_sky.png',
        'elements': ['lightning'], 'elite_elements': ['lightning', 'fire'],
        'enemy_pool': ['avisdragon', 'bluedragon', 'mothman[1]', 'star-vampre[1]', 'reflectknight'],
        'mini_boss': {'name': '苍穹圣兽', 'image': 'auspices',
                      'desc': '镇守天阙的圣兽，周身环绕不灭的星雷。'},
        'material_id': 'sky_crystal', 'set_id': 'celestial', 'rune_type': 'storm',
        'flavor': {'place': '云海天阙', 'item': '雷晶', 'shrine': '星辉祭坛',
                   'enemy': '天阙守卫', 'npc': '观星者', 'relic': '星穹遗物'},
    },
}

REGION_ORDER = ['main', 'forest', 'volcano', 'tundra', 'highland', 'crypt', 'desert', 'ocean', 'sky']
TRAVEL_REGION_ORDER = ['forest', 'volcano', 'tundra', 'highland', 'crypt', 'desert', 'ocean', 'sky']
# 真结局条件只要求击败核心五地区首领, 新增的高层地区为可选终局内容
TRUE_ENDING_REGION_IDS = ['forest', 'volcano', 'tundra', 'highland', 'crypt']
VILLAGE_BACKGROUND = 'region_village.png'
DEFAULT_BACKGROUND = 'region_main.png'


def get_region(region_id):
    return REGIONS.get(region_id, REGIONS['main'])


def get_region_background(region_id):
    """返回地区对应的主题背景文件名（位于 assets/images/backgrounds/）。"""
    region = REGIONS.get(region_id) or REGIONS['main']
    return region.get('background', DEFAULT_BACKGROUND)


def is_map_unlocked(game_state):
    """世界地图是否已解锁：到达第15层(或已标记解锁)。"""
    if game_state is None:
        return False
    if getattr(game_state, 'map_unlocked', False):
        return True
    try:
        floor = int(getattr(game_state, 'dungeon_floor', 1) or 1)
    except (TypeError, ValueError):
        floor = 1
    return floor >= MAP_UNLOCK_FLOOR


def check_map_unlock(game_state):
    """到达15层时解锁世界地图并提示一次；返回是否刚刚解锁。"""
    if game_state is None:
        return False
    if is_map_unlocked(game_state) and getattr(game_state, 'map_unlocked', False):
        return False
    try:
        floor = int(getattr(game_state, 'dungeon_floor', 1) or 1)
    except (TypeError, ValueError):
        floor = 1
    if floor >= MAP_UNLOCK_FLOOR and not getattr(game_state, 'map_unlocked', False):
        game_state.map_unlocked = True
        if hasattr(game_state, 'add_log'):
            game_state.add_log("★ 世界地图已解锁！探索时按 [G] 可前往其他地区刷怪", (255, 215, 100))
        return True
    return False


def get_active_region_id(game_state):
    """返回当前实际生效的地区 id；未解锁/非法时回退 main。"""
    if game_state is None:
        return 'main'
    rid = getattr(game_state, 'current_region', 'main') or 'main'
    if rid not in REGIONS:
        return 'main'
    if not is_map_unlocked(game_state):
        return 'main'
    try:
        floor = int(getattr(game_state, 'dungeon_floor', 1) or 1)
    except (TypeError, ValueError):
        floor = 1
    if rid != 'main' and REGIONS[rid]['unlock_floor'] > floor:
        return 'main'
    return rid


def get_active_region(game_state):
    return get_region(get_active_region_id(game_state))


def get_available_regions(game_state):
    """返回当前层数已解锁的可前往地区 id 列表。"""
    try:
        floor = int(getattr(game_state, 'dungeon_floor', 1) or 1)
    except (TypeError, ValueError):
        floor = 1
    return [rid for rid in TRAVEL_REGION_ORDER if REGIONS[rid]['unlock_floor'] <= floor]


def get_region_effects_lines(region):
    return list(region.get('effects') or [])


def get_region_milestone_info(game_state):
    """返回 (当前击杀, 距下一里程碑还需击杀, 下一里程碑击杀数)。"""
    kills = max(0, int(getattr(game_state, 'region_kills', 0) or 0))
    next_kills = ((kills // REGION_MILESTONE_STEP) + 1) * REGION_MILESTONE_STEP
    return kills, next_kills - kills, next_kills


def get_region_boss_progress(game_state):
    """返回 (当前地区击杀, 距下一次地区首领还需击杀)；首领已现身时剩余为0。"""
    kills = max(0, int(getattr(game_state, 'region_kills', 0) or 0))
    if getattr(game_state, 'region_boss_pending', False):
        return kills, 0
    remainder = kills % REGION_BOSS_KILL_STEP
    remain = REGION_BOSS_KILL_STEP if remainder == 0 else REGION_BOSS_KILL_STEP - remainder
    return kills, remain


def grant_region_milestone(game_state, region_id=None):
    """地区击杀达到 5 的倍数时发放里程碑奖励。

    每 5 击杀：金币 + 符文经验；每 10 击杀：额外标记 rune_drop=True 由战斗结算必掉符文。
    返回奖励信息字典；未达里程碑返回 None。
    """
    if game_state is None:
        return None
    kills = max(0, int(getattr(game_state, 'region_kills', 0) or 0))
    if kills <= 0 or kills % REGION_MILESTONE_STEP != 0:
        return None
    rid = region_id or get_active_region_id(game_state)
    if rid == 'main':
        return None
    region = get_region(rid)
    try:
        floor = max(1, int(getattr(game_state, 'dungeon_floor', 1) or 1))
    except (TypeError, ValueError):
        floor = 1
    tier = kills // REGION_MILESTONE_STEP
    scale = 1 + 0.1 * max(0, tier - 1)
    gold = max(1, int((20 + floor * 4) * float(region.get('gold_mult', 1.0) or 1.0) * scale))
    rune_exp = max(1, int((4 + floor * 0.4) * (1 + int(region.get('rune_exp_per_kill', 0) or 0) * 0.5) * scale))

    player = getattr(game_state, 'player', None)
    if player is not None:
        player.gold = getattr(player, 'gold', 0) + gold
        game_state.total_gold = getattr(game_state, 'total_gold', 0) + gold
        player.rune_exp = int(getattr(player, 'rune_exp', 0) or 0) + rune_exp

    rune_drop = (kills % REGION_MILESTONE_RUNE_STEP == 0)
    boss_ready = (kills % REGION_BOSS_KILL_STEP == 0)
    if boss_ready:
        game_state.region_boss_pending = True
    result = {
        'region': rid, 'region_name': region.get('name', '地区'),
        'kills': kills, 'tier': tier, 'gold': gold,
        'rune_exp': rune_exp, 'rune_drop': rune_drop,
        'boss_ready': boss_ready,
    }
    msg = f"【地区里程碑】在{result['region_name']}累计击杀 {kills} 只：获得 {gold} 金币、{rune_exp} 符文经验"
    if rune_drop:
        msg += "，并触发符文奖励！"
    if boss_ready:
        boss_name = (region.get('mini_boss') or {}).get('name', '地区首领')
        msg += f" 地区首领【{boss_name}】已经现身，下次探索将迎战！"
    if hasattr(game_state, 'add_log'):
        game_state.add_log(msg, (255, 215, 100))
    if hasattr(game_state, 'trigger_event'):
        try:
            from events import EventType
            game_state.trigger_event(EventType.REGION_MILESTONE, result)
        except Exception:
            pass
    return result


def travel_to_region(game_state, region_id):
    """前往指定地区（或返回主塔）。返回 (ok, message)。"""
    if game_state is None:
        return False, "无效的游戏状态"
    if getattr(game_state, 'battle_active', False):
        return False, "战斗中无法前往其他地区"
    if region_id not in REGIONS:
        return False, "未知地区"
    if not is_map_unlocked(game_state):
        return False, f"到达第 {MAP_UNLOCK_FLOOR} 层后解锁世界地图"
    region = REGIONS[region_id]
    try:
        floor = int(getattr(game_state, 'dungeon_floor', 1) or 1)
    except (TypeError, ValueError):
        floor = 1
    if region_id != 'main' and region['unlock_floor'] > floor:
        return False, f"【{region['name']}】需要到达第 {region['unlock_floor']} 层解锁"
    current = get_active_region_id(game_state)
    if region_id == current:
        return False, f"你已经在【{region['name']}】"

    game_state.current_region = region_id
    game_state.region_kills = 0
    game_state.region_boss_pending = False
    if region_id == 'main':
        msg = f"返回【{region['name']}】，继续推进主塔层数。"
        color = region.get('color', (230, 220, 190))
    else:
        effects = '、'.join(region.get('effects') or [])
        msg = f"前往【{region['name']}】：{effects}（按空格开始刷怪）"
        color = region.get('color', (255, 215, 100))
    if hasattr(game_state, 'add_log'):
        game_state.add_log(msg, color)
    if region_id != 'main' and hasattr(game_state, 'trigger_event'):
        try:
            from events import EventType
            game_state.trigger_event(EventType.REGION_TRAVEL, {
                'region': region_id, 'name': region.get('name', '地区'),
            })
        except Exception:
            pass
    return True, msg


def apply_region_to_enemy(enemy, region_id, floor=1):
    """把地区效果应用到生成的敌人实例上。"""
    if enemy is None:
        return enemy
    region = get_region(region_id)
    if region_id == 'main' or not region:
        return enemy
    stat_mult = float(region.get('enemy_stat', 1.0) or 1.0)
    hp_mult = stat_mult * float(region.get('enemy_hp', 1.0) or 1.0)
    atk_mult = stat_mult * float(region.get('enemy_attack', 1.0) or 1.0)
    def_mult = stat_mult * float(region.get('enemy_defense', 1.0) or 1.0)
    speed_mult = float(region.get('enemy_speed', 1.0) or 1.0)
    if hp_mult != 1.0:
        enemy.max_hp = max(1, int(enemy.max_hp * hp_mult))
        enemy.hp = enemy.max_hp
    if atk_mult != 1.0:
        enemy.attack = max(1, int(enemy.attack * atk_mult))
    if def_mult != 1.0:
        enemy.defense = max(0, int(enemy.defense * def_mult))
    if speed_mult != 1.0:
        enemy.speed = max(1, int(enemy.speed * speed_mult))
    resist = region.get('enemy_resist') or {}
    if resist:
        if getattr(enemy, 'element_resist', None) is None:
            enemy.element_resist = {}
        for elem, val in resist.items():
            enemy.element_resist[elem] = min(75, enemy.element_resist.get(elem, 0) + int(val))
    apply_region_elements_to_enemy(enemy, region_id)
    return enemy


def get_region_enemy_pool(region_id):
    """返回地区专属普通敌人图像名列表(主塔或未知地区返回空列表)。"""
    region = REGIONS.get(region_id)
    if not region or region_id == 'main':
        return []
    return [img for img in (region.get('enemy_pool') or []) if img]


def apply_region_elements_to_enemy(enemy, region_id):
    """把地区主题元素绑定到敌人：普通怪为地区主元素，精英/地区首领为地区双元素。"""
    if enemy is None:
        return enemy
    region = REGIONS.get(region_id)
    if not region or region_id == 'main':
        return enemy
    primary = list(region.get('elements') or [])
    if not primary:
        return enemy
    elite_elems = list(region.get('elite_elements') or primary)
    is_elite = bool(getattr(enemy, 'is_elite', False) or getattr(enemy, 'is_boss', False)
                    or getattr(enemy, 'is_region_boss', False))
    enemy.elements = elite_elems[:2] if is_elite else primary[:1]
    return enemy


def create_region_boss_enemy(region_id, floor=15, difficulty='normal', player=None,
                             consecutive_defeats=0, party=None):
    """创建地区专属小BOSS(复用BOSS强度模板并绑定地区元素/名称/地区效果)。"""
    region = REGIONS.get(region_id)
    if not region or region_id == 'main':
        return None
    meta = region.get('mini_boss') or {}
    image_name = meta.get('image')
    if not image_name:
        pool = get_region_enemy_pool(region_id)
        image_name = pool[0] if pool else None
    if not image_name:
        return None
    from character import get_boss_enemy
    boss = get_boss_enemy(floor, difficulty, player, consecutive_defeats,
                          party=party, image_name=image_name)
    if boss is None:
        return None
    boss.name = f"地区首领·{meta.get('name', boss.name)}"
    boss.is_region_boss = True
    boss.region_id = region_id
    apply_region_to_enemy(boss, region_id, floor)
    apply_region_elements_to_enemy(boss, region_id)
    return boss


# ========== 地区声望 / 兑换 / 收集 ==========

def ensure_region_progress(player):
    """确保玩家身上存在地区声望、累计声望与地区首领记录(兼容旧存档)。"""
    if player is None:
        return None
    if not isinstance(getattr(player, 'region_reputation', None), dict):
        player.region_reputation = {}
    if not isinstance(getattr(player, 'region_boss_defeated', None), dict):
        player.region_boss_defeated = {}
    if not isinstance(getattr(player, 'region_rep_total', None), dict):
        # 旧存档没有累计声望记录时用当前声望兜底
        player.region_rep_total = dict(player.region_reputation)
    return player


def get_region_reputation(player, region_id):
    if player is None:
        return 0
    rep = getattr(player, 'region_reputation', None) or {}
    return max(0, int(rep.get(region_id, 0) or 0))


def add_region_reputation(player, region_id, amount):
    """增加玩家在指定地区的声望，返回增加后的总声望。"""
    if player is None or not region_id or region_id == 'main' or amount == 0:
        return get_region_reputation(player, region_id)
    ensure_region_progress(player)
    new_val = max(0, int(player.region_reputation.get(region_id, 0) or 0) + int(amount))
    player.region_reputation[region_id] = new_val
    if amount > 0:
        total = max(0, int(player.region_rep_total.get(region_id, 0) or 0) + int(amount))
        player.region_rep_total[region_id] = max(total, new_val)
        # 累计声望可能提升赐福层数, 立即刷新玩家身上的赐福加成
        apply_region_blessings(player)
    return new_val


# ========== 地区赐福（刷地区直接提升战力） ==========

def get_region_rep_total(player, region_id):
    """返回玩家在该地区的累计声望(只增不减, 兑换消耗不影响)。"""
    if player is None or not region_id:
        return 0
    total = (getattr(player, 'region_rep_total', None) or {}).get(region_id, 0)
    try:
        total = max(0, int(total or 0))
    except (TypeError, ValueError):
        total = 0
    return max(total, get_region_reputation(player, region_id))


def get_region_blessing_level(player, region_id):
    """地区赐福层数 = 累计声望达到的档位数 + 首次征服地区首领(+1)。"""
    if player is None or region_id not in REGION_BLESSINGS:
        return 0
    total = get_region_rep_total(player, region_id)
    level = sum(1 for threshold, _name in REGION_REP_RANKS if threshold > 0 and total >= threshold)
    defeated = int((getattr(player, 'region_boss_defeated', None) or {}).get(region_id, 0) or 0)
    if defeated > 0:
        level += 1
    return min(REGION_BLESSING_MAX_LEVEL, level)


def get_region_blessing_bonus(player, region_id):
    """返回该地区当前赐福提供的属性加成 {stat: value}。"""
    level = get_region_blessing_level(player, region_id)
    if level <= 0:
        return {}
    stats = (REGION_BLESSINGS.get(region_id) or {}).get('stats') or {}
    return {stat: val * level for stat, val in stats.items()}


def get_total_region_blessings(player):
    """汇总所有地区赐福的属性加成 {stat: value}。"""
    totals = {}
    for rid in REGION_BLESSINGS:
        for stat, val in get_region_blessing_bonus(player, rid).items():
            totals[stat] = totals.get(stat, 0) + val
    return totals


def format_region_blessing_bonus(bonus):
    """把赐福加成字典格式化为文本, 如 '暴击率+2%，暴击伤害+12%'。"""
    try:
        from talents import TALENT_PCT_STATS, TALENT_STAT_LABELS
    except Exception:
        TALENT_PCT_STATS, TALENT_STAT_LABELS = set(), {}
    parts = []
    for stat, val in (bonus or {}).items():
        if isinstance(val, float) and val.is_integer():
            val = int(val)
        unit = '%' if stat in TALENT_PCT_STATS else ''
        parts.append(f"{TALENT_STAT_LABELS.get(stat, stat)}+{val}{unit}")
    return '，'.join(parts)


def get_region_blessing_progress_text(player, region_id):
    """返回地区赐福的进度说明文本(供地图/兑换界面展示)。"""
    if region_id not in REGION_BLESSINGS:
        return ''
    total = get_region_rep_total(player, region_id)
    next_threshold = None
    for threshold, _name in REGION_REP_RANKS:
        if threshold > total:
            next_threshold = threshold
            break
    defeated = int((getattr(player, 'region_boss_defeated', None) or {}).get(region_id, 0) or 0)
    parts = []
    if next_threshold is not None:
        parts.append(f"累计声望 {total}，距下一层还需 {next_threshold - total}")
    else:
        parts.append(f"累计声望 {total}（声望已满层）")
    if defeated <= 0:
        parts.append("首次击败地区首领可再 +1 层")
    return ' · '.join(parts)


def apply_region_blessings(player):
    """把所有地区赐福汇总写入 player._region_<stat>（幂等，可重复调用）。"""
    if player is None:
        return {}
    all_stats = set()
    for conf in REGION_BLESSINGS.values():
        all_stats.update((conf.get('stats') or {}).keys())
    totals = get_total_region_blessings(player)
    for stat in all_stats:
        setattr(player, f'_region_{stat}', totals.get(stat, 0))
    return totals


def get_region_rank(rep):
    """根据声望返回 (等级名, 当前门槛, 下一门槛)；已满级时下一门槛为 None。"""
    rep = max(0, int(rep or 0))
    current_name, current_threshold = REGION_REP_RANKS[0][1], REGION_REP_RANKS[0][0]
    next_threshold = None
    for threshold, name in REGION_REP_RANKS:
        if rep >= threshold:
            current_name, current_threshold = name, threshold
        else:
            next_threshold = threshold
            break
    return current_name, current_threshold, next_threshold


def get_region_material_count(player, item_id):
    """统计背包中某地区材料的数量。"""
    if player is None or not item_id:
        return 0
    total = 0
    for it in (getattr(player, 'inventory', None) or []):
        if it.get('id') == item_id:
            total += int(it.get('quantity', 1) or 1)
    return total


def consume_region_material(player, item_id, quantity):
    """消耗背包中的地区材料，数量不足返回 False。"""
    if player is None or quantity <= 0:
        return quantity <= 0
    if get_region_material_count(player, item_id) < quantity:
        return False
    remaining = quantity
    inv = player.inventory or []
    for it in list(inv):
        if remaining <= 0:
            break
        if it.get('id') != item_id:
            continue
        qty = int(it.get('quantity', 1) or 1)
        if qty <= remaining:
            remaining -= qty
            inv.remove(it)
        else:
            it['quantity'] = qty - remaining
            remaining = 0
    return remaining <= 0


def get_region_exchange_offers(region_id):
    """返回地区兑换列表(装备/符文/补给)。"""
    region = REGIONS.get(region_id)
    if not region or region_id == 'main':
        return []
    material_id = region.get('material_id')
    material_name = material_id
    try:
        from items import ITEMS
        material_name = ITEMS.get(material_id, {}).get('name', material_id)
    except Exception:
        pass
    set_id = region.get('set_id')
    set_name = set_id
    try:
        from set_effects import EQUIPMENT_SETS
        set_name = EQUIPMENT_SETS.get(set_id, {}).get('name', set_id)
    except Exception:
        pass
    rune_type = region.get('rune_type')
    rune_name = rune_type
    try:
        from runes import RUNE_TEMPLATES
        rune_name = RUNE_TEMPLATES.get(rune_type, {}).get('name', rune_type)
    except Exception:
        pass
    return [
        {
            'id': 'equipment', 'kind': 'equipment',
            'name': f'{set_name}套装装备',
            'desc': f'随机获得一件地区专属{set_name}套装部件（稀有~史诗）',
            'cost_rep': 30, 'cost_material': 4,
            'material_id': material_id, 'material_name': material_name,
        },
        {
            'id': 'rune', 'kind': 'rune',
            'name': f'{rune_name}',
            'desc': f'获得一枚地区专属符文（稀有品质，主题：{rune_name}）',
            'cost_rep': 50, 'cost_material': 8,
            'material_id': material_id, 'material_name': material_name,
        },
        {
            'id': 'supply', 'kind': 'supply',
            'name': '地区补给',
            'desc': f'获得 {material_name} ×2 与地区补给金币',
            'cost_rep': 20, 'cost_material': 0,
            'material_id': material_id, 'material_name': material_name,
        },
    ]


def exchange_region_offer(game_state, player, region_id, offer_id):
    """执行地区声望/材料兑换，返回 (ok, message, color)。"""
    if game_state is None or player is None:
        return False, '无法执行兑换', (255, 120, 120)
    region = REGIONS.get(region_id)
    if not region or region_id == 'main':
        return False, '主塔没有地区兑换', (255, 120, 120)
    if not is_map_unlocked(game_state):
        return False, f'到达第 {MAP_UNLOCK_FLOOR} 层后解锁世界地图', (255, 120, 120)
    try:
        floor = max(1, int(getattr(game_state, 'dungeon_floor', 1) or 1))
    except (TypeError, ValueError):
        floor = 1
    if region.get('unlock_floor', 1) > floor:
        return False, f"【{region['name']}】需要到达第 {region.get('unlock_floor', 1)} 层解锁", (255, 120, 120)
    offers = get_region_exchange_offers(region_id)
    offer = next((o for o in offers if o['id'] == offer_id), None)
    if offer is None:
        return False, '未知的兑换项目', (255, 120, 120)
    ensure_region_progress(player)
    rep = get_region_reputation(player, region_id)
    cost_rep = int(offer.get('cost_rep', 0) or 0)
    cost_material = int(offer.get('cost_material', 0) or 0)
    material_id = offer.get('material_id')
    if rep < cost_rep:
        return False, f"地区声望不足（需要 {cost_rep}，当前 {rep}）", (255, 120, 120)
    if cost_material > 0 and get_region_material_count(player, material_id) < cost_material:
        return False, f"{offer.get('material_name', '材料')}不足（需要 {cost_material}）", (255, 120, 120)
    # 扣除声望与材料
    player.region_reputation[region_id] = rep - cost_rep
    if cost_material > 0:
        consume_region_material(player, material_id, cost_material)

    kind = offer.get('kind')
    if kind == 'equipment':
        from items import generate_region_equipment, item_text_label, add_item_instance_to_inventory
        rarity = random.choice(['rare', 'epic'])
        item = generate_region_equipment(
            floor, region_id=region_id, rarity=rarity,
            player_class=getattr(player, 'char_class', None))
        if item is None:
            # 回退退还资源
            player.region_reputation[region_id] = rep
            if cost_material > 0:
                from items import create_item_instance
                add_item_instance_to_inventory(player, create_item_instance(material_id, quantity=cost_material))
            return False, '地区装备生成失败，已退还兑换消耗', (255, 120, 120)
        add_item_instance_to_inventory(player, item)
        msg = f"兑换成功：获得 {item_text_label(item)}"
        color = (150, 255, 150)
    elif kind == 'rune':
        from runes import create_rune_instance, get_rune_display_name, merge_duplicate_runes
        rune = create_rune_instance(region.get('rune_type'), floor=floor, rarity='rare')
        if not hasattr(player, 'runes') or player.runes is None:
            player.runes = []
        player.runes.append(rune)
        try:
            for line in merge_duplicate_runes(player):
                if game_state is not None and hasattr(game_state, 'add_log'):
                    game_state.add_log(f"[符文合成] {line}", (190, 140, 255))
        except Exception:
            pass
        msg = f"兑换成功：获得 {get_rune_display_name(rune)}"
        color = (190, 140, 255)
    else:
        from items import create_item_instance, ITEMS, add_item_instance_to_inventory
        mat_item = create_item_instance(material_id, quantity=2)
        add_item_instance_to_inventory(player, mat_item)
        gold_gain = 40 + floor * 3
        player.gold = int(getattr(player, 'gold', 0) or 0) + gold_gain
        if game_state is not None:
            game_state.total_gold = int(getattr(game_state, 'total_gold', 0) or 0) + gold_gain
        mat_name = ITEMS.get(material_id, {}).get('name', material_id)
        msg = f"兑换成功：获得 {mat_name} ×2、{gold_gain} 金币"
        color = (150, 255, 150)
    if game_state is not None and hasattr(game_state, 'add_log'):
        game_state.add_log(f"【{region['name']}兑换】{msg}", color)
    return True, msg, color
