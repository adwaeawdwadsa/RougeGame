# -*- coding: utf-8 -*-
"""存档/读档管理：3 个槽位 + 自动存档"""
import copy
import json
import os
import random
import time

from settings import DATA_DIR
from utils import atomic_write_json

SAVE_DIR = os.path.join(DATA_DIR, 'saves')
SLOT_COUNT = 3
SAVE_VERSION = 2
SUPPORTED_SAVE_VERSIONS = (1, 2)

# 联机独立存档：使用独立目录与槽位，避免与单机存档混用
MP_SAVE_DIR = os.path.join(SAVE_DIR, 'multiplayer')
MP_SLOT_COUNT = 3
MP_SAVE_VERSION = 1
MP_SUPPORTED_SAVE_VERSIONS = (1,)


def _read_save_json(path):
    """读取存档 JSON；主文件损坏时回退到 .bak 备份。

    返回 (data, used_backup, error_message)：
    - 文件不存在: (None, False, '存档不存在')
    - 主文件损坏且无可用备份: (None, False, '存档损坏: ...')
    - 从备份恢复: (data, True, None)
    """
    if not os.path.exists(path):
        return None, False, '存档不存在'
    main_err = None
    try:
        with open(path, 'r', encoding='utf-8') as f:
            return json.load(f), False, None
    except Exception as e:
        main_err = e
    bak_path = path + '.bak'
    if os.path.exists(bak_path):
        try:
            with open(bak_path, 'r', encoding='utf-8') as f:
                return json.load(f), True, None
        except Exception:
            pass
    return None, False, f'存档损坏: {main_err}'


def _ensure_save_dir():
    if not os.path.exists(SAVE_DIR):
        os.makedirs(SAVE_DIR, exist_ok=True)


def _slot_filename(slot_index):
    if isinstance(slot_index, int) and 0 <= slot_index < SLOT_COUNT:
        return os.path.join(SAVE_DIR, f'save_slot_{slot_index}.json')
    if slot_index == 'auto':
        return os.path.join(SAVE_DIR, 'save_auto.json')
    raise ValueError(f'非法存档槽位: {slot_index}')


def list_slots():
    """返回所有槽位信息（包括自动存档），每个槽位是字典或None"""
    _ensure_save_dir()
    slots = []
    for i in range(SLOT_COUNT):
        path = _slot_filename(i)
        slots.append(_read_slot_info(path, i))
    # 自动存档作为额外槽位返回（key='auto'）
    auto_path = _slot_filename('auto')
    auto_info = _read_slot_info(auto_path, 'auto')
    return slots, auto_info


def _read_slot_info(path, slot):
    data, used_backup, _err = _read_save_json(path)
    if data is None or not isinstance(data, dict):
        return None
    try:
        player = data.get('player', {}) or {}
        return {
            'slot': slot,
            'path': path,
            'timestamp': data.get('timestamp', 0),
            'saved_at': data.get('saved_at', ''),
            'class_name': player.get('class_name', ''),
            'class_display_name': player.get('class_display_name') or player.get('class_name', ''),
            'class_advanced': bool(player.get('class_advanced', False)),
            'level': player.get('level', 1),
            'floor': data.get('dungeon_floor', 1),
            'gold': player.get('gold', 0),
            'kills': data.get('total_kills', 0),
            'game_mode': data.get('game_mode', 'normal'),
            'recovered_from_backup': bool(used_backup),
        }
    except Exception:
        return None


def save_game(game_state, slot_index):
    """将游戏状态保存到指定槽位（0,1,2）或 'auto' 自动档"""
    _ensure_save_dir()
    path = _slot_filename(slot_index)
    now = time.time()
    data = {
        'version': SAVE_VERSION,
        'timestamp': int(now),
        'saved_at': time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(now)),
        'difficulty': game_state.settings.get('difficulty', 'normal'),
        'state': game_state.state,
        'dungeon_floor': game_state.dungeon_floor,
        'enemies_defeated_floor': game_state.enemies_defeated_floor,
        'enemies_per_floor': game_state.enemies_per_floor,
        'boss_floor_interval': getattr(game_state, 'boss_floor_interval', 3),
        'total_kills': game_state.total_kills,
        'boss_kills': getattr(game_state, 'boss_kills', 0),
        'total_gold': game_state.total_gold,
        'in_village': getattr(game_state, 'in_village', False),
        'village_quest': getattr(game_state, 'village_quest', None),
        'story_seen': list(getattr(game_state, 'story_seen', None) or []),
        'pending_story_id': getattr(game_state, 'pending_story_id', None),
        'game_mode': getattr(game_state, 'game_mode', 'normal'),
        'daily_seed': getattr(game_state, 'daily_seed', 0),
        'weekly_seed': getattr(game_state, 'weekly_seed', 0),
        'weekly_affix_id': (getattr(game_state, 'weekly_affix', None) or {}).get('id', ''),
        'boss_rush_wave': int(getattr(game_state, 'boss_rush_wave', 0) or 0),
        'boss_rush_clears': int(getattr(game_state, 'boss_rush_clears', 0) or 0),
        'boss_rush_damage_taken': int(getattr(game_state, 'boss_rush_damage_taken', 0) or 0),
        'boss_rush_start_time': float(getattr(game_state, 'boss_rush_start_time', 0) or 0),
        'boss_rush_finished': bool(getattr(game_state, '_boss_rush_finished', False)),
        'boss_rush_score': int(getattr(game_state, '_boss_rush_score', 0) or 0),
        'abyss_boss_defeated': bool(getattr(game_state, 'abyss_boss_defeated', False)),
        'abyss_ending_shown': bool(getattr(game_state, '_abyss_ending_shown', False)),
        'current_region': getattr(game_state, 'current_region', 'main'),
        'region_kills': getattr(game_state, 'region_kills', 0),
        'region_boss_pending': bool(getattr(game_state, 'region_boss_pending', False)),
        'map_unlocked': bool(getattr(game_state, 'map_unlocked', False)),
        'ending_shown': bool(getattr(game_state, '_ending_shown', False)),
        'rebirth_count': getattr(game_state, 'rebirth_count', 0),
        'rebirth_points': getattr(game_state, 'rebirth_points', 0),
        'rebirth_perks': getattr(game_state, 'rebirth_perks', {}),
        'player': _player_to_dict(game_state.player) if game_state.player else None,
    }
    # 每日/每周挑战保存随机数状态, 保证读档后仍与同种子对局保持一致
    if data.get('game_mode') in ('daily', 'weekly'):
        try:
            rng_state = random.getstate()
            data['rng_state'] = [rng_state[0], list(rng_state[1]), rng_state[2]]
        except Exception:
            pass
    # 原子写入并在覆盖前保留 .bak 备份
    atomic_write_json(path, data)
    return True, path


def load_game(game_state, slot_index):
    """从指定槽位读档；成功返回True，失败返回(False, 原因)"""
    path = _slot_filename(slot_index)
    data, used_backup, err_msg = _read_save_json(path)
    if data is None:
        return False, err_msg or '存档损坏'
    if not isinstance(data, dict):
        return False, '存档损坏: 根节点格式错误'

    version = data.get('version', 0)
    if version not in SUPPORTED_SAVE_VERSIONS:
        return False, f'不兼容的存档版本: {version}'

    if not data.get('player'):
        return False, '存档缺少玩家数据'

    # 恢复 settings.difficulty
    if 'difficulty' in data:
        game_state.settings['difficulty'] = data['difficulty']

    # 恢复 game_state 字段
    game_state.state = data.get('state', 'game')
    game_state.dungeon_floor = data.get('dungeon_floor', 1)
    game_state.enemies_defeated_floor = data.get('enemies_defeated_floor', 0)
    game_state.enemies_per_floor = data.get('enemies_per_floor', 5)
    game_state.boss_floor_interval = data.get('boss_floor_interval', 3)
    game_state.total_kills = data.get('total_kills', 0)
    game_state.boss_kills = int(data.get('boss_kills', 0) or 0)
    game_state.total_gold = data.get('total_gold', 0)
    # 读档后回到探索状态, 不处于村庄界面
    game_state.in_village = False
    raw_quest = data.get('village_quest')
    game_state.village_quest = raw_quest if isinstance(raw_quest, dict) else None
    game_state.ensure_village_quest()
    raw_seen = data.get('story_seen')
    game_state.story_seen = [str(x) for x in raw_seen] if isinstance(raw_seen, list) else []
    game_state.pending_story_id = data.get('pending_story_id')
    game_state.story_chapter = None
    game_state.game_mode = data.get('game_mode', 'normal')
    game_state.daily_seed = int(data.get('daily_seed', 0) or 0)
    # 每日挑战: 恢复种子与随机数状态, 保证读档后对局可复现
    if game_state.game_mode == 'daily':
        if not game_state.daily_seed:
            try:
                from game_modes import GameRecordManager
                game_state.daily_seed = GameRecordManager.get().get_daily_seed()
            except Exception:
                game_state.daily_seed = 0
    # 每周挑战: 恢复固定种子与本周词缀
    game_state.weekly_seed = int(data.get('weekly_seed', 0) or 0)
    game_state.weekly_affix = None
    if game_state.game_mode == 'weekly':
        try:
            from game_modes import GameRecordManager
            from endgame import get_weekly_affix
            if not game_state.weekly_seed:
                game_state.weekly_seed = GameRecordManager.get().get_weekly_seed()
            game_state.weekly_affix = get_weekly_affix(game_state.weekly_seed)
        except Exception:
            game_state.weekly_affix = None
    # 试炼塔 / 深渊回廊进度
    game_state.boss_rush_wave = int(data.get('boss_rush_wave', 0) or 0)
    game_state.boss_rush_clears = int(data.get('boss_rush_clears', 0) or 0)
    game_state.boss_rush_damage_taken = int(data.get('boss_rush_damage_taken', 0) or 0)
    game_state.boss_rush_start_time = float(data.get('boss_rush_start_time', 0) or 0)
    game_state._boss_rush_finished = bool(data.get('boss_rush_finished', False))
    game_state._boss_rush_score = int(data.get('boss_rush_score', 0) or 0)
    game_state.abyss_boss_defeated = bool(data.get('abyss_boss_defeated', False))
    game_state._abyss_ending_shown = bool(data.get('abyss_ending_shown', False))
    # 世界地图/地区刷怪状态(旧存档无字段时按层数推断)
    game_state.current_region = data.get('current_region', 'main') or 'main'
    game_state.region_kills = int(data.get('region_kills', 0) or 0)
    game_state.region_boss_pending = bool(data.get('region_boss_pending', False))
    game_state.map_unlocked = bool(data.get('map_unlocked', game_state.dungeon_floor >= 15))
    try:
        from world_map import get_active_region_id
        if get_active_region_id(game_state) == 'main':
            game_state.current_region = 'main'
    except Exception:
        game_state.current_region = 'main'
    game_state.rebirth_count = data.get('rebirth_count', 0)
    game_state.rebirth_points = data.get('rebirth_points', 0)
    game_state.rebirth_perks = data.get('rebirth_perks', {})
    # 恢复通关结局触发标记; 结局界面不存档, 读档回到探索状态
    game_state._ending_shown = bool(data.get('ending_shown', False))
    game_state.ending_type = None
    if game_state.state == 'ending':
        game_state.state = 'game'
    # 未解锁困难难度时回退普通难度(旧存档可能保存了困难)
    game_state.normalize_settings_difficulty()

    # 恢复玩家
    ok, player_or_msg = _player_from_dict(data['player'])
    if not ok:
        return False, player_or_msg
    if hasattr(game_state, 'players'):
        game_state.players = {}
        game_state.local_player_id = 'player'
        game_state.turn_order = []
        game_state.current_actor_id = 'player'
    if hasattr(game_state, '_bind_player'):
        game_state._bind_player(player_or_msg, actor_id='player', make_local=True)
    else:
        game_state.player = player_or_msg
    # 旧存档中同名材料/消耗品可能存在多个未堆叠条目, 读档时合并为同类堆叠
    try:
        from items import merge_inventory_stacks
        merge_inventory_stacks(game_state.player)
    except Exception:
        pass

    # 战斗状态重置
    game_state.battle_active = False
    game_state.in_battle = False
    game_state.active_menu = None
    game_state.current_enemy = None
    game_state.enemies = []
    game_state.player_turn = True
    game_state.turn_count = 0
    game_state.game_over = False
    game_state._run_recorded = False
    # 清理未序列化的事件状态，避免读档后残留旧事件或混沌楼层流程
    game_state.pending_random_event = None
    game_state.event_result_text = None
    game_state.event_result_title = None
    game_state._chaos_floor_event_pending = False
    # 清理 NPC 对话/占卜临时界面状态
    game_state.npc_dialogue_stage = 'greeting'
    game_state.npc_notice_text = ''
    game_state.npc_pending_blessing = None
    game_state.npc_divination_cards = []

    # 刷新商店以便与当前层数匹配
    try:
        game_state.refresh_shop()
    except Exception:
        pass

    # 重新计算套装效果
    try:
        from set_effects import get_active_set_bonuses
        player = game_state.player
        if player and hasattr(player, 'equipped_items'):
            player._active_set_bonuses = get_active_set_bonuses(player)
    except Exception:
        pass

    # 仅恢复未序列化的转生百分比修饰符，扁平属性/金币已在存档中，不能重复叠加
    try:
        from rebirth import restore_rebirth_modifiers
        restore_rebirth_modifiers(game_state)
    except Exception:
        pass

    # 每日/每周挑战: 在所有读档后处理(如刷新商店)完成后再恢复随机数状态,
    # 否则后续随机消耗会推进序列, 导致读档后与保存时不一致
    if game_state.game_mode in ('daily', 'weekly'):
        rng_restored = False
        rng_state = data.get('rng_state')
        if isinstance(rng_state, list) and len(rng_state) == 3:
            try:
                random.setstate((rng_state[0], tuple(rng_state[1]), rng_state[2]))
                rng_restored = True
            except Exception:
                rng_restored = False
        seed_value = (game_state.daily_seed if game_state.game_mode == 'daily'
                      else game_state.weekly_seed)
        if not rng_restored and seed_value:
            random.seed(seed_value)

    if used_backup:
        try:
            game_state.add_log("[存档] 主存档损坏，已从备份存档恢复", (255, 200, 100))
        except Exception:
            pass
        return True, '读档成功（已从备份恢复）'
    return True, '读档成功'


def delete_slot(slot_index):
    path = _slot_filename(slot_index)
    removed = True
    for target in (path, path + '.bak', path + '.tmp'):
        if os.path.exists(target):
            try:
                os.remove(target)
            except Exception:
                removed = False
    return removed


# ===== 联机独立存档 =====

def _ensure_mp_save_dir():
    if not os.path.exists(MP_SAVE_DIR):
        os.makedirs(MP_SAVE_DIR, exist_ok=True)


def _mp_slot_filename(slot_index):
    if isinstance(slot_index, int) and 0 <= slot_index < MP_SLOT_COUNT:
        return os.path.join(MP_SAVE_DIR, f'mp_save_slot_{slot_index}.json')
    raise ValueError(f'非法联机存档槽位: {slot_index}')


def list_mp_slots():
    """返回联机独立存档的 3 个槽位信息（与单机槽位完全隔离）。"""
    _ensure_mp_save_dir()
    return [_read_mp_slot_info(_mp_slot_filename(i), i) for i in range(MP_SLOT_COUNT)]


def _read_mp_slot_info(path, slot):
    data, used_backup, _err = _read_save_json(path)
    if data is None or not isinstance(data, dict):
        return None
    try:
        players = data.get('players') or {}
        if not isinstance(players, dict) or not players:
            return None
        local_id = data.get('local_player_id') or next(iter(players.keys()))
        host_data = players.get(local_id) or next(iter(players.values()))
        return {
            'slot': slot,
            'path': path,
            'timestamp': data.get('timestamp', 0),
            'saved_at': data.get('saved_at', ''),
            'host_name': host_data.get('name', '冒险者'),
            'class_name': host_data.get('class_name', 'warrior'),
            'class_display_name': host_data.get('class_display_name') or host_data.get('class_name', 'warrior'),
            'level': host_data.get('level', 1),
            'gold': host_data.get('gold', 0),
            'floor': data.get('dungeon_floor', 1),
            'kills': data.get('total_kills', 0),
            'player_count': len(players),
            'difficulty': data.get('difficulty', 'normal'),
            'game_mode': data.get('game_mode', 'normal'),
            'recovered_from_backup': bool(used_backup),
        }
    except Exception:
        return None


def save_mp_game(game_state, slot_index):
    """保存联机权威状态到联机独立槽位，包含队伍全员与共享进度。"""
    _ensure_mp_save_dir()
    path = _mp_slot_filename(slot_index)
    players = dict(getattr(game_state, 'players', None) or {})
    if not players and getattr(game_state, 'player', None) is not None:
        players['player'] = game_state.player
    players_data = {}
    for actor_id, player in players.items():
        if player is None:
            continue
        players_data[str(actor_id)] = _player_to_dict(player)
    if not players_data:
        return False, '队伍中没有可保存的玩家'
    local_id = str(getattr(game_state, 'local_player_id', 'player') or 'player')
    if local_id not in players_data:
        local_id = next(iter(players_data.keys()))
    player_order = [local_id] + [aid for aid in players_data.keys() if aid != local_id]

    now = time.time()
    data = {
        'version': MP_SAVE_VERSION,
        'timestamp': int(now),
        'saved_at': time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(now)),
        'difficulty': (getattr(game_state, 'settings', None) or {}).get('difficulty', 'normal'),
        'state': 'game',
        'dungeon_floor': game_state.dungeon_floor,
        'enemies_defeated_floor': game_state.enemies_defeated_floor,
        'enemies_per_floor': game_state.enemies_per_floor,
        'boss_floor_interval': getattr(game_state, 'boss_floor_interval', 3),
        'total_kills': game_state.total_kills,
        'boss_kills': getattr(game_state, 'boss_kills', 0),
        'total_gold': game_state.total_gold,
        'village_quest': getattr(game_state, 'village_quest', None),
        'story_seen': list(getattr(game_state, 'story_seen', None) or []),
        'pending_story_id': getattr(game_state, 'pending_story_id', None),
        'game_mode': getattr(game_state, 'game_mode', 'normal'),
        'daily_seed': getattr(game_state, 'daily_seed', 0),
        'current_region': getattr(game_state, 'current_region', 'main'),
        'region_kills': getattr(game_state, 'region_kills', 0),
        'region_boss_pending': bool(getattr(game_state, 'region_boss_pending', False)),
        'map_unlocked': bool(getattr(game_state, 'map_unlocked', False)),
        'ending_shown': bool(getattr(game_state, '_ending_shown', False)),
        'rebirth_count': getattr(game_state, 'rebirth_count', 0),
        'rebirth_points': getattr(game_state, 'rebirth_points', 0),
        'rebirth_perks': getattr(game_state, 'rebirth_perks', {}),
        'local_player_id': local_id,
        'player_order': player_order,
        'players': players_data,
        'chat_messages': copy.deepcopy(list(getattr(game_state, 'chat_messages', None) or [])[-50:]),
        'room_code': getattr(game_state, 'mp_room_code', ''),
    }
    try:
        rng_state = random.getstate()
        data['rng_state'] = [rng_state[0], list(rng_state[1]), rng_state[2]]
    except Exception:
        pass
    atomic_write_json(path, data)
    return True, path


def load_mp_game(game_state, slot_index):
    """读取联机独立存档并恢复队伍全员与共享进度，返回 (ok, message)。"""
    path = _mp_slot_filename(slot_index)
    data, used_backup, err_msg = _read_save_json(path)
    if data is None:
        return False, err_msg or '联机存档损坏'
    if not isinstance(data, dict):
        return False, '联机存档损坏: 根节点格式错误'
    version = data.get('version', 0)
    if version not in MP_SUPPORTED_SAVE_VERSIONS:
        return False, f'不兼容的联机存档版本: {version}'
    players_data = data.get('players')
    if not isinstance(players_data, dict) or not players_data:
        return False, '联机存档缺少队伍数据'

    if 'difficulty' in data:
        game_state.settings['difficulty'] = data['difficulty']
    game_state.state = 'game'
    game_state.dungeon_floor = data.get('dungeon_floor', 1)
    game_state.enemies_defeated_floor = data.get('enemies_defeated_floor', 0)
    game_state.enemies_per_floor = data.get('enemies_per_floor', 5)
    game_state.boss_floor_interval = data.get('boss_floor_interval', 3)
    game_state.total_kills = data.get('total_kills', 0)
    game_state.boss_kills = int(data.get('boss_kills', 0) or 0)
    game_state.total_gold = data.get('total_gold', 0)
    game_state.in_village = False
    raw_quest = data.get('village_quest')
    game_state.village_quest = raw_quest if isinstance(raw_quest, dict) else None
    game_state.ensure_village_quest()
    raw_seen = data.get('story_seen')
    game_state.story_seen = [str(x) for x in raw_seen] if isinstance(raw_seen, list) else []
    game_state.pending_story_id = data.get('pending_story_id')
    game_state.story_chapter = None
    game_state.game_mode = data.get('game_mode', 'normal')
    game_state.daily_seed = int(data.get('daily_seed', 0) or 0)
    game_state.current_region = data.get('current_region', 'main') or 'main'
    game_state.region_kills = int(data.get('region_kills', 0) or 0)
    game_state.region_boss_pending = bool(data.get('region_boss_pending', False))
    game_state.map_unlocked = bool(data.get('map_unlocked', game_state.dungeon_floor >= 15))
    try:
        from world_map import get_active_region_id
        if get_active_region_id(game_state) == 'main':
            game_state.current_region = 'main'
    except Exception:
        game_state.current_region = 'main'
    game_state.rebirth_count = data.get('rebirth_count', 0)
    game_state.rebirth_points = data.get('rebirth_points', 0)
    game_state.rebirth_perks = data.get('rebirth_perks', {})
    game_state._ending_shown = bool(data.get('ending_shown', False))
    game_state.ending_type = None
    game_state.normalize_settings_difficulty()

    # 重建队伍：保留原 actor_id 绑定，房主为本地玩家
    local_id = str(data.get('local_player_id') or 'player')
    if local_id not in players_data:
        local_id = next(iter(players_data.keys()))
    raw_order = data.get('player_order') or list(players_data.keys())
    order = [local_id]
    for aid in raw_order:
        aid = str(aid)
        if aid != local_id and aid in players_data and aid not in order:
            order.append(aid)
    for aid in players_data.keys():
        if aid != local_id and aid not in order:
            order.append(aid)

    rebuilt = []
    for aid in order:
        ok, player_or_msg = _player_from_dict(players_data[aid])
        if not ok:
            return False, player_or_msg
        rebuilt.append((aid, player_or_msg))

    game_state.players = {}
    game_state.player = None
    game_state.local_player_id = local_id
    game_state.turn_order = []
    game_state.current_actor_id = local_id
    for aid, player in rebuilt:
        game_state._bind_player(player, actor_id=aid, make_local=(aid == local_id))
    if game_state.players.get(local_id) is not None:
        game_state.player = game_state.players[local_id]
    # 旧存档中同名材料/消耗品可能存在多个未堆叠条目, 读档时合并为同类堆叠
    try:
        from items import merge_inventory_stacks
        for _aid, _p in rebuilt:
            merge_inventory_stacks(_p)
    except Exception:
        pass

    # 战斗/弹层状态重置，读档后回到探索状态
    game_state.battle_active = False
    game_state.in_battle = False
    game_state.active_menu = None
    game_state.current_enemy = None
    game_state.enemies = []
    game_state.player_turn = True
    game_state.turn_count = 0
    game_state.game_over = False
    game_state._run_recorded = False
    game_state.pending_random_event = None
    game_state.event_result_text = None
    game_state.event_result_title = None
    game_state._chaos_floor_event_pending = False
    game_state.npc_dialogue_stage = 'greeting'
    game_state.npc_notice_text = ''
    game_state.npc_pending_blessing = None
    game_state.npc_divination_cards = []
    game_state.chat_input_active = False
    game_state.chat_input_text = ''
    game_state.chat_ime_text = ''
    game_state.chat_ime_active = False
    raw_chat = data.get('chat_messages')
    if isinstance(raw_chat, list):
        game_state.chat_messages = [dict(m) for m in raw_chat if isinstance(m, dict)][-50:]

    try:
        game_state.refresh_shop()
    except Exception:
        pass
    try:
        from set_effects import get_active_set_bonuses
        for p in (game_state.players or {}).values():
            if p and hasattr(p, 'equipped_items'):
                p._active_set_bonuses = get_active_set_bonuses(p)
    except Exception:
        pass
    try:
        from rebirth import restore_rebirth_modifiers
        restore_rebirth_modifiers(game_state)
    except Exception:
        pass
    rng_state = data.get('rng_state')
    if isinstance(rng_state, list) and len(rng_state) == 3:
        try:
            random.setstate((rng_state[0], tuple(rng_state[1]), rng_state[2]))
        except Exception:
            pass

    if used_backup:
        try:
            game_state.add_log("[联机存档] 主存档损坏，已从备份存档恢复", (255, 200, 100))
        except Exception:
            pass
        return True, '联机读档成功（已从备份恢复）'
    return True, '联机读档成功'


# ===== Player 序列化 =====

def _player_to_dict(p):
    # 装备/背包物品直接整份序列化(实例自带全部数据)。
    # 动态物品不再注册进全局 ITEMS,旧的 embedded_items 机制已移除。
    equipped_saved = {slot: (dict(it) if it else None)
                      for slot, it in (p.equipped_items or {}).items()}
    inv_saved = [dict(it) for it in (p.inventory or [])]

    # 计算基础属性: 临时剥离装备与套装贡献后快照,再原样恢复。
    # 读档时以基础属性为准并用当前逻辑重施,存档不固化"总属性"
    hp_saved, mp_saved = p.hp, p.mp
    equipped_vals = [it for it in equipped_saved.values() if it]
    # 套装贡献也必须从基础属性快照中剥离,否则读档重施会重复计算;
    # 百分比 _set_ 修饰符本就不入库,读档后按装备重算
    from items import _apply_item_contribution, _apply_set_bonus_delta
    cached_sets = getattr(p, '_active_set_bonuses', {})
    for it in equipped_vals:
        _apply_item_contribution(p, it, -1)
    _apply_set_bonus_delta(p, cached_sets, {})
    base_stats = {'max_hp': p.max_hp, 'max_mp': p.max_mp,
                  'attack': p.attack, 'defense': p.defense, 'speed': p.speed}
    # 先恢复装备,使序列化的 element_dmg = 基础 + 装备(不含套装);
    # 读档时装备会被剥离再重施,套装元素伤害随后单独重施
    for it in equipped_vals:
        _apply_item_contribution(p, it, +1)
    element_saved = dict(p.element_dmg)
    # 最后恢复套装贡献,玩家回到存档前的完整状态
    _apply_set_bonus_delta(p, {}, cached_sets)
    p.hp = min(hp_saved, p.max_hp)
    p.mp = min(mp_saved, p.max_mp)

    return {
        'name': p.name,
        'class_name': getattr(p, 'char_class', 'warrior'),
        'class_advanced': bool(getattr(p, 'class_advanced', False)),
        'npc_blessing': copy.deepcopy(getattr(p, 'npc_blessing', None)),
        'npc_sidequests': copy.deepcopy(getattr(p, 'npc_sidequests', None) or {}),
        'npc_perks': copy.deepcopy(getattr(p, 'npc_perks', None) or {}),
        'service_buffs': copy.deepcopy(getattr(p, 'service_buffs', None) or {}),
        'class_display_name': p.get_class_display_name() if hasattr(p, 'get_class_display_name') else getattr(p, 'char_class', 'warrior'),
        'level': p.level,
        'exp': p.exp,
        'exp_to_next': p.exp_to_next,
        'hp': p.hp,
        'max_hp': p.max_hp,
        'mp': p.mp,
        'max_mp': p.max_mp,
        'attack': p.attack,
        'defense': p.defense,
        'speed': p.speed,
        'shield': getattr(p, 'shield', 0),
        'gold': getattr(p, 'gold', 0),
        'alive': p.is_alive,
        'skill_levels': list(p.skill_levels),
        'skill_points': p.skill_points,
        'skill_awakenings': list(getattr(p, 'skill_awakenings', []) or []),
        'skill_cooldowns': list(getattr(p, 'skill_cooldowns', []) or []),
        'unlocked_skills': sorted(getattr(p, 'unlocked_skills', set())),
        'talent_points': p.talent_points,
        'learned_talents': dict(p.learned_talents),
        'element_dmg': element_saved,
        'element_resist': dict(p.element_resist),
        'buffs': [dict(b) for b in (getattr(p, 'buffs', None) or [])],
        'base_stats': base_stats,
        'inventory': inv_saved,
        'storage': [dict(it) for it in (getattr(p, 'storage', None) or [])],
        'equipped_items': equipped_saved,
        'runes': [dict(r) for r in (getattr(p, 'runes', None) or [])],
        'equipped_runes': [dict(r) for r in (getattr(p, 'equipped_runes', None) or [])],
        'rune_exp': int(getattr(p, 'rune_exp', 0) or 0),
        'rune_shards': int(getattr(p, 'rune_shards', 0) or 0),
        'equipment_presets': _presets_to_list(getattr(p, 'equipment_presets', None)),
        'rune_presets': _presets_to_list(getattr(p, 'rune_presets', None)),
        'loadout_presets': _presets_to_list(getattr(p, 'loadout_presets', None)),
        'region_reputation': {str(k): int(v) for k, v in (getattr(p, 'region_reputation', {}) or {}).items()},
        'region_rep_total': {str(k): int(v) for k, v in (getattr(p, 'region_rep_total', {}) or {}).items()},
        'region_boss_defeated': {str(k): int(v) for k, v in (getattr(p, 'region_boss_defeated', {}) or {}).items()},
        'relics': list(getattr(p, 'relics', []) or []),
    }


def serialize_player(player):
    """公开的玩家状态序列化入口（存档与网络快照共用）。"""
    return _player_to_dict(player)


def deserialize_player(data):
    """公开的玩家状态反序列化入口；返回 (ok, Player|错误信息)。"""
    return _player_from_dict(data)


def _presets_to_list(presets):
    """把装备/符文预设序列化为固定 2 槽列表(空预设为 None)。"""
    result = []
    raw = list(presets) if isinstance(presets, list) else []
    for i in range(2):
        preset = raw[i] if i < len(raw) else None
        result.append(copy.deepcopy(preset) if preset else None)
    return result


def _player_from_dict(d):
    from character import Player
    from items import ITEMS

    try:
        p = Player(name=d.get('name', '勇者'), char_class=d.get('class_name', 'warrior'))
    except Exception as e:
        return False, f'无法重建玩家对象: {e}'

    # 职业进阶状态（旧存档无字段默认未进阶）；仅补回高阶被动，五维加成已含在存档属性中
    p.class_advanced = bool(d.get('class_advanced', False))
    if p.class_advanced:
        p._apply_advanced_passive()

    # 旧版存档可能带有 embedded_items(动态物品注册机制已移除), 直接忽略;
    # 物品实例本身已整份序列化, 无需再注册回 ITEMS

    p.level = d.get('level', 1)
    p.exp = d.get('exp', 0)
    p.exp_to_next = d.get('exp_to_next') or Player.exp_to_next_for_level(p.level)
    p.max_hp = d.get('max_hp', p.max_hp)
    p.hp = d.get('hp', p.max_hp)
    p.max_mp = d.get('max_mp', p.max_mp)
    p.mp = d.get('mp', p.max_mp)
    p.attack = d.get('attack', p.attack)
    p.defense = d.get('defense', p.defense)
    p.speed = d.get('speed', p.speed)
    p.shield = d.get('shield', 0)
    p.gold = d.get('gold', 0)
    p.is_alive = d.get('alive', True)

    # 技能等级（若存档技能与当前版本技能数量不匹配则裁剪/补齐）
    skill_levels = d.get('skill_levels', [1] * len(p.skills))
    if len(skill_levels) >= len(p.skills):
        p.skill_levels = skill_levels[:len(p.skills)]
    else:
        p.skill_levels = skill_levels + [1] * (len(p.skills) - len(skill_levels))
    p.skill_points = d.get('skill_points', 0)
    # 技能觉醒与剩余冷却(旧存档无字段时补默认值)
    n_skills = len(p.skills)
    raw_awaken = d.get('skill_awakenings') or []
    p.skill_awakenings = [None] * n_skills
    for i in range(min(len(raw_awaken), n_skills)):
        val = raw_awaken[i]
        if val in ('power', 'swift'):
            p.skill_awakenings[i] = val
    raw_cd = d.get('skill_cooldowns') or []
    p.skill_cooldowns = [0] * n_skills
    for i in range(min(len(raw_cd), n_skills)):
        try:
            p.skill_cooldowns[i] = max(0, int(raw_cd[i]))
        except (TypeError, ValueError):
            p.skill_cooldowns[i] = 0
    # 技能解锁状态: 旧存档无此字段时按等级补算(至少解锁初始4个技能)
    raw_unlocked = d.get('unlocked_skills')
    p.unlocked_skills = set()
    if isinstance(raw_unlocked, (list, tuple, set)):
        for idx in raw_unlocked:
            try:
                idx = int(idx)
            except (TypeError, ValueError):
                continue
            if 0 <= idx < len(p.skills):
                p.unlocked_skills.add(idx)
    p.unlock_skills_for_level(notify=False)
    p.talent_points = d.get('talent_points', 0)
    p.learned_talents = dict(d.get('learned_talents', {}))

    p.element_dmg = {'fire': 0, 'ice': 0, 'lightning': 0, 'poison': 0, 'shadow': 0}
    p.element_dmg.update(d.get('element_dmg', {}) or {})
    p.element_resist = {'fire': 0, 'ice': 0, 'lightning': 0, 'poison': 0, 'shadow': 0}
    p.element_resist.update(d.get('element_resist', {}) or {})

    p.buffs = list(d.get('buffs', []) or [])
    p.shield = d.get('shield', 0)

    # 背包与装备
    p.inventory = list(d.get('inventory', []) or [])
    p.storage = [dict(it) for it in (d.get('storage', []) or []) if isinstance(it, dict)]
    equipped = d.get('equipped_items', {}) or {}
    for slot in list(p.equipped_items.keys()):
        p.equipped_items[slot] = equipped.get(slot)

    # 符文: 扁平属性与元素伤害已固化在存档数值中, 仅需重建修饰符通道
    p.runes = list(d.get('runes', []) or [])
    p.equipped_runes = list(d.get('equipped_runes', []) or [])
    p.rune_exp = int(d.get('rune_exp', 0) or 0)
    p.rune_shards = int(d.get('rune_shards', 0) or 0)
    p.region_reputation = {}
    for k, v in (d.get('region_reputation', {}) or {}).items():
        try:
            p.region_reputation[str(k)] = max(0, int(v))
        except (TypeError, ValueError):
            pass
    p.region_rep_total = {}
    for k, v in (d.get('region_rep_total', {}) or {}).items():
        try:
            p.region_rep_total[str(k)] = max(0, int(v))
        except (TypeError, ValueError):
            pass
    # 旧存档无累计声望记录: 用当前声望兜底, 保证累计声望不小于当前余额
    for k, v in p.region_reputation.items():
        if p.region_rep_total.get(k, 0) < v:
            p.region_rep_total[k] = v
    p.region_boss_defeated = {}
    for k, v in (d.get('region_boss_defeated', {}) or {}).items():
        try:
            p.region_boss_defeated[str(k)] = max(0, int(v))
        except (TypeError, ValueError):
            pass
    try:
        from world_map import apply_region_blessings
        apply_region_blessings(p)
    except Exception:
        pass
    try:
        from relics import RELICS, MAX_RELICS
        loaded_relics = []
        for rid in (d.get('relics') or []):
            if rid in RELICS and rid not in loaded_relics:
                loaded_relics.append(rid)
        p.relics = loaded_relics[:MAX_RELICS]
    except Exception:
        p.relics = []
    p._relic_battle_used = {}
    # 旧存档符文没有词条结构: 按当前等级补建/解锁词条, 已装备符文的词条扁平属性需补算
    rune_migrated_flat = {}
    try:
        from runes import (ensure_rune_affixes, restore_rune_modifiers,
                           _FLAT_SCALE_KEYS)
        for r in p.runes:
            ensure_rune_affixes(r, migrate=True)
        for r in p.equipped_runes:
            added = ensure_rune_affixes(r, migrate=True) or {}
            for stat, value in added.items():
                if stat in _FLAT_SCALE_KEYS:
                    rune_migrated_flat[stat] = rune_migrated_flat.get(stat, 0) + value
        restore_rune_modifiers(p)
    except Exception:
        pass

    # 新版存档: 以基础属性为准,用当前装备结算逻辑重施贡献,
    # 词条/元素/百分比通道全部重建(旧逻辑的重复计算/残留一并自愈);
    # 旧版存档无 base_stats, 保持读入的总属性不变(套装也不重施,避免双重计算)
    base_stats = d.get('base_stats')
    if base_stats:
        from items import _apply_item_contribution, _apply_set_bonus_delta
        from set_effects import get_active_set_bonuses
        hp_saved, mp_saved = p.hp, p.mp
        eq_items = [it for it in p.equipped_items.values() if it]
        for it in eq_items:
            _apply_item_contribution(p, it, -1)
        p.max_hp = base_stats.get('max_hp', p.max_hp)
        p.max_mp = base_stats.get('max_mp', p.max_mp)
        p.attack = base_stats.get('attack', p.attack)
        p.defense = base_stats.get('defense', p.defense)
        p.speed = base_stats.get('speed', p.speed)
        for it in eq_items:
            _apply_item_contribution(p, it, +1)
        p.hp = min(hp_saved, p.max_hp)
        p.mp = min(mp_saved, p.max_mp)
        # 套装全部从空状态重施(扁平/元素/百分比三通道一次性重建),
        # 缓存初始化为空,保证后续换装差值结算基准正确
        fresh_sets = get_active_set_bonuses(p)
        p._active_set_bonuses = {}
        _apply_set_bonus_delta(p, {}, fresh_sets)
        p._active_set_bonuses = fresh_sets
        # 套装/装备的生命与魔力上限重建不应改变存档时的当前值
        p.hp = max(0, min(hp_saved, p.max_hp))
        p.mp = max(0, min(mp_saved, p.max_mp))

    # 旧存档迁移补建的词条扁平属性在基础属性重置之后叠加, 避免被 base_stats 覆盖
    if rune_migrated_flat:
        from items import _apply_flat_stat
        for stat, value in rune_migrated_flat.items():
            _apply_flat_stat(p, stat, value)
        p.hp = max(0, min(p.hp, p.max_hp))
        p.mp = max(0, min(p.mp, p.max_mp))

    # NPC 星辉祝福（旧存档无字段默认无祝福）
    raw_blessing = d.get('npc_blessing')
    p.npc_blessing = None
    if isinstance(raw_blessing, dict) and raw_blessing.get('id'):
        bonuses = {}
        for stat, value in (raw_blessing.get('bonuses') or {}).items():
            if isinstance(value, (int, float)):
                bonuses[str(stat)] = int(value)
        p.npc_blessing = {
            'id': str(raw_blessing.get('id')),
            'name': str(raw_blessing.get('name', '星辉')),
            'desc': str(raw_blessing.get('desc', '')),
            'battles_left': max(1, int(raw_blessing.get('battles_left', 3) or 1)),
            'bonuses': bonuses,
        }
    p._sync_npc_blessing_modifiers()
    raw_sidequests = d.get('npc_sidequests')
    p.npc_sidequests = copy.deepcopy(raw_sidequests) if isinstance(raw_sidequests, dict) else {}
    raw_perks = d.get('npc_perks')
    p.npc_perks = {str(k): bool(v) for k, v in raw_perks.items()} if isinstance(raw_perks, dict) else {}
    raw_buffs = d.get('service_buffs')
    p.service_buffs = {}
    if isinstance(raw_buffs, dict):
        for bid, buff in raw_buffs.items():
            if not isinstance(buff, dict):
                continue
            p.service_buffs[str(bid)] = {
                'id': str(buff.get('id', bid)),
                'name': str(buff.get('name', '增益')),
                'desc': str(buff.get('desc', '')),
                'battles_left': max(0, int(buff.get('battles_left', 0) or 0)),
                'bonuses': {str(k): int(v) for k, v in (buff.get('bonuses') or {}).items()},
            }
        p.service_buffs = {k: v for k, v in p.service_buffs.items() if v.get('battles_left', 0) > 0}
    try:
        from village_npcs import ensure_npc_state
        ensure_npc_state(p)
    except Exception:
        pass
    p._sync_service_buff_modifiers()

    # 装备/符文预设(旧存档无字段时保持空预设)
    p.equipment_presets = [None, None]
    raw_eq_presets = d.get('equipment_presets')
    if isinstance(raw_eq_presets, list):
        for i, preset in enumerate(raw_eq_presets[:2]):
            if isinstance(preset, dict) and any(preset.values()):
                p.equipment_presets[i] = {
                    slot: (copy.deepcopy(it) if it else None)
                    for slot, it in preset.items()
                }
    p.rune_presets = [None, None]
    raw_rune_presets = d.get('rune_presets')
    if isinstance(raw_rune_presets, list):
        for i, preset in enumerate(raw_rune_presets[:2]):
            if isinstance(preset, list) and preset:
                p.rune_presets[i] = [copy.deepcopy(r) for r in preset if isinstance(r, dict)]
    p.loadout_presets = [None, None]
    raw_loadout_presets = d.get('loadout_presets')
    if isinstance(raw_loadout_presets, list):
        for i, preset in enumerate(raw_loadout_presets[:2]):
            if isinstance(preset, dict) and any(preset.values()):
                p.loadout_presets[i] = copy.deepcopy(preset)

    # 旧存档装备图标迁移：匕首 + 护甲/头盔/护腿替换为新素材
    try:
        from items import migrate_legacy_dagger_icons, migrate_legacy_gear_icons
        for _container in (p.inventory, p.storage, p.equipped_items,
                           p.equipment_presets, p.loadout_presets):
            migrate_legacy_dagger_icons(_container)
            migrate_legacy_gear_icons(_container)
    except Exception:
        pass

    return True, p
