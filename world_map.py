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
    },
}

REGION_ORDER = ['main', 'forest', 'volcano', 'tundra', 'highland', 'crypt']
TRAVEL_REGION_ORDER = ['forest', 'volcano', 'tundra', 'highland', 'crypt']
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
    result = {
        'region': rid, 'region_name': region.get('name', '地区'),
        'kills': kills, 'tier': tier, 'gold': gold,
        'rune_exp': rune_exp, 'rune_drop': rune_drop,
    }
    msg = f"【地区里程碑】在{result['region_name']}累计击杀 {kills} 只：获得 {gold} 金币、{rune_exp} 符文经验"
    if rune_drop:
        msg += "，并触发符文奖励！"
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
    return enemy
