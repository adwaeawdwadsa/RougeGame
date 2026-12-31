# -*- coding: utf-8 -*-
"""权威状态快照的序列化与客户端应用（网络同步层）。"""
import base64
import copy
import json
import zlib

from save_manager import deserialize_player, serialize_player

SNAPSHOT_VERSION = 1
MAX_SNAPSHOT_LOGS = 30
_DELTA_PATCH_KEY = '__delta_patch__'
_DELTA_REMOVE_KEY = '__delta_remove__'
_NO_CHANGE = object()


def compute_snapshot_delta(prev, curr):
    """计算快照差异；无变化返回 None，否则返回可 JSON 序列化的差异补丁。"""
    delta = _diff_value(prev, curr)
    return None if delta is _NO_CHANGE else delta


def _diff_value(old, new):
    if isinstance(old, dict) and isinstance(new, dict):
        patch = {}
        removed = []
        for key, value in new.items():
            if key not in old:
                patch[key] = value
            else:
                child = _diff_value(old[key], value)
                if child is not _NO_CHANGE:
                    patch[key] = child
        for key in old:
            if key not in new:
                removed.append(key)
        if not patch and not removed:
            return _NO_CHANGE
        return {_DELTA_PATCH_KEY: patch, _DELTA_REMOVE_KEY: removed}
    if old != new:
        return new
    return _NO_CHANGE


def apply_snapshot_delta(base, delta):
    """把差异补丁应用到基础快照，返回新的完整快照。"""
    if isinstance(delta, dict) and _DELTA_PATCH_KEY in delta:
        result = copy.deepcopy(base) if isinstance(base, dict) else {}
        for key in delta.get(_DELTA_REMOVE_KEY) or []:
            result.pop(key, None)
        for key, value in (delta.get(_DELTA_PATCH_KEY) or {}).items():
            if key in result:
                result[key] = apply_snapshot_delta(result[key], value)
            else:
                result[key] = copy.deepcopy(value)
        return result
    return copy.deepcopy(delta)


def encode_snapshot_payload(body):
    """zlib 压缩并 base64 编码快照负载，显著降低 JSON 文本传输体积。"""
    raw = json.dumps(body, ensure_ascii=False, separators=(',', ':')).encode('utf-8')
    return base64.b64encode(zlib.compress(raw, 6)).decode('ascii')


def decode_snapshot_payload(message):
    """解码压缩快照消息，返回包含 snapshot/delta/unchanged 的负载。"""
    if isinstance(message, dict) and message.get('encoding') == 'zlib+base64' \
            and message.get('payload'):
        raw = zlib.decompress(base64.b64decode(message['payload']))
        return json.loads(raw.decode('utf-8'))
    return message

_STATE_FIELDS = (
    'state', 'dungeon_floor', 'enemies_defeated_floor', 'enemies_per_floor',
    'boss_floor_interval', 'total_kills', 'boss_kills', 'total_gold',
    'game_mode', 'daily_seed', 'current_region', 'region_kills', 'region_boss_pending', 'map_unlocked',
    'rebirth_count', 'rebirth_points', 'rebirth_perks',
    'in_village', 'village_quest', 'story_seen', 'pending_story_id',
    'battle_active', 'in_battle', 'player_turn', 'turn_count',
    'current_combo', 'combo_timer', 'active_menu', 'selected_action',
    'selected_room_index', 'game_over', 'ending_type',
    'event_result_text', 'event_result_title',
    'shop_tab', 'shop_category_filter', 'shop_page',
    'selected_shop_index', 'selected_auction_index', 'selected_bm_index',
    'chat_messages',
    'mp_turn_time_limit', 'mp_turn_deadline', 'mp_turn_actor_id',
    'mp_save_slots',
)

# 仅属于本地界面的状态/菜单: 主机打开背包、商店、天赋等界面时不应把客机也拉进同一界面
LOCAL_UI_STATES = {
    'inventory', 'shop', 'equipment', 'talent', 'skill_manage',
    'class_advance', 'npc_dialogue', 'village', 'village_storage',
    'crafting', 'runes', 'world_map', 'region_exchange', 'pause_menu', 'settings',
    'player_status', 'player_list', 'achievement', 'rebirth',
    'bestiary', 'save_slot', 'load_slot', 'help',
}

LOCAL_UI_MENUS = {
    'equipment', 'talent', 'skill_manage', 'class_advance', 'npc_dialogue',
    'village', 'village_storage', 'crafting', 'runes', 'world_map', 'region_exchange',
    'player_status', 'player_list', 'achievement', 'rebirth', 'bestiary',
    'save_slot', 'load_slot', 'help', 'gift_target', 'story', 'ending_gallery',
    'enemy_target',
}


def _json_safe(value):
    """递归转换为可 JSON 序列化的基础类型。"""
    if value is None or isinstance(value, (bool, int, float, str)):
        return value
    if isinstance(value, (list, tuple)):
        return [_json_safe(v) for v in value]
    if isinstance(value, set):
        return sorted(_json_safe(v) for v in value)
    if isinstance(value, dict):
        result = {}
        for k, v in value.items():
            if isinstance(k, (str, int, float, bool)) or k is None:
                result[str(k)] = _json_safe(v)
            else:
                result[str(k)] = _json_safe(v)
        return result
    return str(value)


def _serialize_achievements():
    """同步主机侧成就进度，供客机成就界面与解锁提示保持一致。"""
    try:
        from achievements import AchievementManager
        mgr = AchievementManager.get()
        return {
            'progress': dict(getattr(mgr, 'progress', {}) or {}),
            'unlocked': dict(getattr(mgr, 'unlocked', {}) or {}),
        }
    except Exception:
        return None


def _serialize_bestiary():
    """同步主机侧图鉴记录。"""
    try:
        from bestiary import BestiaryManager
        mgr = BestiaryManager.get()
        return {
            'enemies': copy.deepcopy(getattr(mgr, 'enemies_encountered', {}) or {}),
            'items': copy.deepcopy(getattr(mgr, 'items_obtained', {}) or {}),
            'bosses': copy.deepcopy(getattr(mgr, 'bosses_defeated', {}) or {}),
            'rewards_claimed': list(getattr(mgr, 'rewards_claimed', []) or []),
        }
    except Exception:
        return None


def _serialize_room(room):
    """房间对象转为可 JSON 序列化的字典（_json_safe 会把未知对象转成 str）。"""
    if isinstance(room, dict):
        return _json_safe(room)
    return {
        'room_type': str(getattr(room, 'room_type', '')),
        'name': str(getattr(room, 'name', '房间')),
        'desc': str(getattr(room, 'desc', '')),
        'icon': str(getattr(room, 'icon', '?')),
        'color': _json_safe(getattr(room, 'color', (255, 255, 255))),
        'hidden': bool(getattr(room, 'hidden', False)),
    }


def _serialize_room_choices(rooms):
    result = []
    for room in rooms or []:
        if room is not None:
            result.append(_serialize_room(room))
    return result


def _deserialize_room_choices(data):
    """把快照中的房间字典还原为 Room 对象，供客户端界面正常渲染。"""
    from room_system import Room
    rooms = []
    for item in data or []:
        if isinstance(item, dict):
            color = item.get('color', (255, 255, 255))
            if isinstance(color, (list, tuple)):
                color = tuple(color)
            rooms.append(Room(
                item.get('room_type', 'battle'),
                item.get('name', '房间'),
                item.get('desc', ''),
                item.get('icon', '?'),
                color,
                bool(item.get('hidden', False)),
            ))
        elif item is not None:
            rooms.append(item)
    return rooms


def _serialize_pending_event(event):
    """随机事件对象只同步展示字段（效果函数仅由权威端执行）。"""
    if event is None:
        return None
    if isinstance(event, dict):
        return _json_safe(event)
    choices = []
    for choice in getattr(event, 'choices', None) or []:
        if isinstance(choice, dict):
            choices.append({'text': str(choice.get('text', ''))})
        else:
            choices.append({'text': str(choice)})
    return {
        'id': str(getattr(event, 'id', '')),
        'title': str(getattr(event, 'title', '')),
        'desc': str(getattr(event, 'desc', '')),
        'choices': choices,
    }


def _deserialize_pending_event(data):
    if not data:
        return None
    if isinstance(data, dict):
        from random_events import RandomEvent
        choices = []
        for choice in data.get('choices') or []:
            text = choice.get('text', '') if isinstance(choice, dict) else str(choice)
            choices.append({'text': text, 'effect': None})
        return RandomEvent(
            data.get('id', ''), data.get('title', '随机事件'),
            data.get('desc', ''), choices,
        )
    return data


def _serialize_enemy(enemy):
    if enemy is None:
        return None
    data = {}
    for key, value in getattr(enemy, '__dict__', {}).items():
        if key in ('game_state', 'event_bus'):
            continue
        data[key] = _json_safe(value)
    return data


def _deserialize_enemy(data, game_state):
    if not data:
        return None
    from character import Enemy
    enemy = Enemy(
        name=data.get('name', '敌人'),
        max_hp=int(data.get('max_hp', 1) or 1),
        attack=int(data.get('attack', 0) or 0),
        defense=int(data.get('defense', 0) or 0),
        speed=int(data.get('speed', 0) or 0),
        exp_reward=int(data.get('exp_reward', 0) or 0),
        gold_reward=int(data.get('gold_reward', 0) or 0),
        image_name=data.get('image_name'),
        floor_min=int(data.get('floor_min', 1) or 1),
        floor_max=int(data.get('floor_max', 20) or 20),
        is_boss=bool(data.get('is_boss', False)),
    )
    for key, value in data.items():
        if key in ('game_state', 'event_bus'):
            continue
        try:
            setattr(enemy, key, copy.deepcopy(value))
        except Exception:
            pass
    enemy.game_state = game_state
    return enemy


def serialize_game_state(game_state, include_logs=True):
    """把权威 GameState 转为可发送的 JSON 快照。"""
    if game_state is None:
        raise ValueError('game_state 不能为空')
    state = {}
    for field in _STATE_FIELDS:
        state[field] = _json_safe(getattr(game_state, field, None))
    state['difficulty'] = _json_safe(
        (getattr(game_state, 'settings', None) or {}).get('difficulty', 'normal'))
    state['ending_shown'] = bool(getattr(game_state, '_ending_shown', False))
    enemy_snapshot = _serialize_enemy(getattr(game_state, 'current_enemy', None))
    if hasattr(game_state, 'get_enemies'):
        enemies_list = game_state.get_enemies()
    else:
        cur = getattr(game_state, 'current_enemy', None)
        enemies_list = [cur] if cur is not None else []
    enemies_snapshot = [_serialize_enemy(e) for e in enemies_list if e is not None]

    logs = []
    if include_logs:
        raw_logs = list(getattr(game_state, 'log_messages', None) or [])[-MAX_SNAPSHOT_LOGS:]
        for entry in raw_logs:
            if isinstance(entry, (list, tuple)) and len(entry) >= 2:
                logs.append([str(entry[0]), _json_safe(entry[1])])
            else:
                logs.append([str(entry), [255, 255, 255]])

    player = getattr(game_state, 'player', None)
    players = {}
    for actor_id, p in (getattr(game_state, 'players', None) or {}).items():
        if p is not None:
            players[str(actor_id)] = serialize_player(p)
    if not players and player is not None:
        players[str(getattr(game_state, 'local_player_id', 'player'))] = serialize_player(player)
    # 本地界面不随快照下发: 主机打开背包/商店时客机保持自己的画面
    if state.get('state') in LOCAL_UI_STATES:
        state['state'] = 'game'
    if state.get('active_menu') in LOCAL_UI_MENUS:
        state['active_menu'] = None
    return _json_safe({
        'snapshot_version': SNAPSHOT_VERSION,
        'state': state,
        'player': serialize_player(player) if player is not None else None,
        'players': players,
        'local_player_id': getattr(game_state, 'local_player_id', 'player'),
        'turn_order': list(getattr(game_state, 'turn_order', []) or []),
        'current_actor_id': getattr(game_state, 'current_actor_id', 'player'),
        'current_enemy': enemy_snapshot,
        'enemies': enemies_snapshot,
        'selected_enemy_index': int(getattr(game_state, 'selected_enemy_index', 0) or 0),
        'room_choices': _serialize_room_choices(getattr(game_state, 'room_choices', None)),
        'pending_random_event': _serialize_pending_event(
            getattr(game_state, 'pending_random_event', None)),
        'shop_inventory': getattr(game_state, 'shop_inventory', None) or [],
        'auction_items': getattr(game_state, 'auction_items', None) or [],
        'npc_dialogue_stage': getattr(game_state, 'npc_dialogue_stage', None),
        'npc_divination_cards': getattr(game_state, 'npc_divination_cards', None) or [],
        'npc_pending_blessing': getattr(game_state, 'npc_pending_blessing', None),
        'npc_notice_text': getattr(game_state, 'npc_notice_text', ''),
        'npc_notice_color': getattr(game_state, 'npc_notice_color', (255, 255, 255)),
        'achievements': _serialize_achievements(),
        'bestiary': _serialize_bestiary(),
        'log_messages': logs,
    })


def deserialize_game_state(game_state, snapshot):
    """把权威快照应用到本地 GameState（客户端状态同步）。"""
    if game_state is None:
        raise ValueError('game_state 不能为空')
    if not isinstance(snapshot, dict):
        raise ValueError('快照格式错误')
    version = snapshot.get('snapshot_version', 0)
    if version != SNAPSHOT_VERSION:
        raise ValueError(f'不支持的快照版本: {version}')

    state = snapshot.get('state') or {}
    # 兼容旧主机: 即使快照携带了本地界面状态/菜单, 客机也不被拉进他人打开的界面
    incoming_state = state.get('state')
    if incoming_state in LOCAL_UI_STATES:
        state = dict(state)
        state['state'] = 'game'
    incoming_menu = state.get('active_menu')
    if incoming_menu in LOCAL_UI_MENUS:
        state = dict(state)
        state['active_menu'] = None
    # 客户端本地界面状态（背包/商店/天赋等）不被其他玩家的快照广播覆盖
    local_ui_states = LOCAL_UI_STATES
    local_menu = getattr(game_state, 'active_menu', None)
    preserve_ui = (getattr(game_state, 'state', None) in local_ui_states
                   or local_menu in LOCAL_UI_MENUS)
    for field in _STATE_FIELDS:
        if field not in state:
            continue
        if preserve_ui and field in ('state', 'active_menu', 'selected_action'):
            continue
        setattr(game_state, field, copy.deepcopy(state[field]))
    if preserve_ui:
        game_state.active_menu = local_menu
    if 'difficulty' in state:
        game_state.settings['difficulty'] = state['difficulty']
    game_state._ending_shown = bool(state.get('ending_shown', False))

    players_data = snapshot.get('players') or {}
    local_id = snapshot.get('local_player_id') or 'player'
    if players_data:
        game_state.players = {}
        game_state.local_player_id = local_id
        # 先绑定本地玩家，再绑定队友，确保 game_state.player 指向本地角色
        ordered = sorted(players_data.items(), key=lambda kv: 0 if kv[0] == local_id else 1)
        for actor_id, pdata in ordered:
            ok, player_or_msg = deserialize_player(pdata)
            if not ok:
                raise ValueError(f'玩家快照解析失败({actor_id}): {player_or_msg}')
            if hasattr(game_state, '_bind_player'):
                game_state._bind_player(player_or_msg, actor_id=actor_id, make_local=(actor_id == local_id))
            else:
                game_state.players[actor_id] = player_or_msg
                if actor_id == local_id:
                    game_state.player = player_or_msg
    else:
        player_data = snapshot.get('player')
        if player_data:
            ok, player_or_msg = deserialize_player(player_data)
            if not ok:
                raise ValueError(f'玩家快照解析失败: {player_or_msg}')
            if hasattr(game_state, '_bind_player'):
                game_state._bind_player(player_or_msg, actor_id=local_id, make_local=True)
            else:
                game_state.player = player_or_msg

    game_state.turn_order = list(snapshot.get('turn_order') or [])
    game_state.current_actor_id = snapshot.get('current_actor_id') or local_id

    enemy_data = snapshot.get('current_enemy')
    enemies_data = snapshot.get('enemies')
    restored_enemies = []
    if isinstance(enemies_data, list):
        for item in enemies_data:
            unit = _deserialize_enemy(item, game_state)
            if unit is not None:
                restored_enemies.append(unit)
    if restored_enemies:
        game_state.enemies = restored_enemies
        sel_idx = int(snapshot.get('selected_enemy_index', 0) or 0)
        sel_idx = max(0, min(sel_idx, len(restored_enemies) - 1))
        game_state.selected_enemy_index = sel_idx
        game_state.current_enemy = restored_enemies[sel_idx]
        total = len(restored_enemies)
        for idx, unit in enumerate(restored_enemies):
            unit.slot_index = idx
            unit.battle_x = game_state.enemy_slot_x(idx, total) if hasattr(game_state, 'enemy_slot_x') else 0.85
    else:
        game_state.enemies = []
        game_state.current_enemy = _deserialize_enemy(enemy_data, game_state) if enemy_data else None
        if game_state.current_enemy is not None:
            game_state.current_enemy.battle_x = 0.85

    game_state.room_choices = _deserialize_room_choices(snapshot.get('room_choices'))
    game_state.pending_random_event = _deserialize_pending_event(snapshot.get('pending_random_event'))
    game_state.shop_inventory = copy.deepcopy(snapshot.get('shop_inventory') or [])
    game_state.auction_items = copy.deepcopy(snapshot.get('auction_items') or [])
    for field in ('npc_dialogue_stage', 'npc_divination_cards', 'npc_pending_blessing',
                  'npc_notice_text'):
        if field in snapshot:
            setattr(game_state, field, copy.deepcopy(snapshot.get(field)))
    if 'npc_notice_color' in snapshot:
        color = snapshot.get('npc_notice_color')
        if isinstance(color, list):
            color = tuple(color)
        game_state.npc_notice_color = color
    ach = snapshot.get('achievements')
    if isinstance(ach, dict):
        try:
            from achievements import AchievementManager
            mgr = AchievementManager.get()
            mgr.progress = dict(ach.get('progress') or {})
            mgr.unlocked = dict(ach.get('unlocked') or {})
        except Exception:
            pass
    bestiary = snapshot.get('bestiary')
    if isinstance(bestiary, dict):
        try:
            from bestiary import BestiaryManager
            mgr = BestiaryManager.get()
            mgr.enemies_encountered = copy.deepcopy(bestiary.get('enemies') or {})
            mgr.items_obtained = copy.deepcopy(bestiary.get('items') or {})
            mgr.bosses_defeated = copy.deepcopy(bestiary.get('bosses') or {})
            mgr.rewards_claimed = [str(x) for x in (bestiary.get('rewards_claimed') or [])]
        except Exception:
            pass

    logs = []
    for entry in snapshot.get('log_messages') or []:
        if isinstance(entry, (list, tuple)) and len(entry) >= 2:
            color = entry[1]
            if isinstance(color, list):
                color = tuple(color)
            logs.append((str(entry[0]), color))
        else:
            logs.append((str(entry), (255, 255, 255)))
    game_state.log_messages = logs
    return game_state
