# -*- coding: utf-8 -*-
"""纯逻辑命令层（不依赖 pygame / UI）。

设计目的：
- UI（action_dispatch）只负责把按钮/按键转换为命令，并播放表现；
- 所有玩法结算统一走 apply_command(game_state, command, actor_id)；
- 后续联机时，客户端发送同样结构的命令字典，由服务器权威校验并执行。
"""
from dataclasses import dataclass, field

from data.classes import ALLY_TARGET_SKILL_TYPES


@dataclass
class CommandResult:
    ok: bool = True
    code: str = 'ok'
    message: str = ''
    color: tuple = (255, 255, 255)
    data: dict = field(default_factory=dict)

    def to_dict(self):
        return {
            'ok': self.ok,
            'code': self.code,
            'message': self.message,
            'color': list(self.color) if isinstance(self.color, (tuple, list)) else self.color,
            'data': self.data,
        }


_COMMANDS = {}


def register_command(name):
    def _decorator(fn):
        _COMMANDS[name] = fn
        return fn
    return _decorator


def get_command_names():
    return sorted(_COMMANDS.keys())


def _actor(game_state, actor_id='player'):
    """解析命令发起者：单机默认 'player'，联机可扩展为 game_state.players[actor_id]。"""
    if actor_id in (None, 'player', 'local'):
        return getattr(game_state, 'player', None)
    players = getattr(game_state, 'players', None)
    if isinstance(players, dict):
        return players.get(actor_id)
    return None


def _is_multiplayer(game_state):
    if getattr(game_state, 'multiplayer_role', None):
        return True
    # 无头专用服务端与联机会话：服务端 state 始终为 game，背包/商店等界面状态只存在于客户端本地
    if getattr(game_state, 'mp_dedicated', False):
        return True
    if getattr(game_state, 'mp_server', None) is not None or getattr(game_state, 'mp_client', None) is not None:
        return True
    return len(getattr(game_state, 'players', {}) or {}) > 1


def _resolve_result_code(result):
    if isinstance(result, str):
        return result
    return 'continue'


def apply_command(game_state, command, actor_id='player'):
    """执行一条逻辑命令并返回 CommandResult。"""
    if game_state is None:
        return CommandResult(False, 'no_game_state', '缺少游戏状态')
    if isinstance(command, str):
        command = {'type': command}
    if not isinstance(command, dict):
        return CommandResult(False, 'invalid_command', '命令格式错误')
    cmd_type = command.get('type') or command.get('command')
    if not cmd_type:
        return CommandResult(False, 'missing_command_type', '缺少命令类型')
    handler = _COMMANDS.get(cmd_type)
    if handler is None:
        return CommandResult(False, 'unknown_command', f'未知命令: {cmd_type}')
    # 多玩家：临时把 game_state.player 切换为命令发起者，兼容既有单玩家逻辑
    actor_player = _actor(game_state, actor_id)
    original_player = getattr(game_state, 'player', None)
    swapped = actor_player is not None and actor_player is not original_player
    if swapped:
        game_state.player = actor_player
    try:
        return handler(game_state, command, actor_id)
    except Exception as exc:
        return CommandResult(False, 'command_error', f'命令执行异常: {exc}')
    finally:
        if swapped:
            game_state.player = original_player


# ============================================================
# 探索 / 房间 / 事件 / 战斗
# ============================================================

@register_command('explore')
def _cmd_explore(game_state, cmd, actor_id):
    if game_state.battle_active or game_state.state != 'game':
        return CommandResult(False, 'invalid_state', '当前无法开始探索')
    game_state.start_battle()
    return CommandResult(True, 'battle_started', data={'battle_active': game_state.battle_active})


@register_command('explore_step')
def _cmd_explore_step(game_state, cmd, actor_id):
    """探索(空格): 按随机事件规则触发事件或直接开战，由权威端统一掷骰避免各端刷出不同怪物。"""
    if game_state.battle_active or game_state.state != 'game':
        return CommandResult(False, 'invalid_state', '当前无法开始探索')
    # 试炼塔：每次探索直接迎战下一位守关者，不触发随机事件
    if getattr(game_state, 'game_mode', 'normal') == 'boss_rush':
        game_state.start_battle()
        return CommandResult(True, 'battle_started', data={'battle_active': game_state.battle_active})
    in_region = False
    try:
        from world_map import get_active_region_id
        in_region = get_active_region_id(game_state) != 'main'
    except Exception:
        in_region = False
    from random_events import should_trigger_event
    if (not in_region) and should_trigger_event(
        game_state.dungeon_floor,
        game_state.enemies_defeated_floor,
        game_state.enemies_per_floor,
        event_already_triggered=game_state.event_choices_made > 0,
    ):
        game_state.trigger_random_event()
        return CommandResult(True, 'random_event_triggered',
                             data={'battle_active': game_state.battle_active})
    if in_region:
        from random_events import should_trigger_region_event
        if should_trigger_region_event(game_state):
            game_state.trigger_random_event()
            return CommandResult(True, 'random_event_triggered',
                                 data={'battle_active': game_state.battle_active})
    game_state.start_battle()
    return CommandResult(True, 'battle_started', data={'battle_active': game_state.battle_active})


@register_command('region_again')
def _cmd_region_again(game_state, cmd, actor_id):
    """地区刷怪连续挑战: 直接开启下一场地区战斗。"""
    if game_state.battle_active or game_state.state != 'game':
        return CommandResult(False, 'invalid_state', '当前无法开始探索')
    try:
        from world_map import get_active_region_id
        in_region = get_active_region_id(game_state) != 'main'
    except Exception:
        in_region = False
    if not in_region:
        return CommandResult(False, 'not_in_region', '当前不在地区中，无法连续挑战')
    game_state.start_battle()
    return CommandResult(True, 'battle_started', data={'battle_active': game_state.battle_active})


@register_command('select_room')
def _cmd_select_room(game_state, cmd, actor_id):
    try:
        idx = int(cmd.get('index', cmd.get('room_index', -1)))
    except (TypeError, ValueError):
        return CommandResult(False, 'invalid_room', '房间序号无效')
    choices = getattr(game_state, 'room_choices', None) or []
    if idx < 0 or idx >= len(choices):
        return CommandResult(False, 'invalid_room', '房间序号无效')
    game_state.select_room(idx)
    return CommandResult(True, 'room_selected', data={'battle_active': game_state.battle_active})


@register_command('event_choice')
def _cmd_event_choice(game_state, cmd, actor_id):
    try:
        idx = int(cmd.get('index', cmd.get('choice_index', 0)))
    except (TypeError, ValueError):
        return CommandResult(False, 'invalid_choice', '事件选项无效')
    game_state.resolve_random_event(idx)
    game_state.selected_room_index = 0
    return CommandResult(True, 'event_resolved')


@register_command('event_result_close')
def _cmd_event_result_close(game_state, cmd, actor_id):
    game_state.close_event_result()
    return CommandResult(True, 'event_closed')


@register_command('combat_action')
def _cmd_combat_action(game_state, cmd, actor_id):
    if not game_state.battle_active:
        return CommandResult(False, 'not_in_battle', '当前不在战斗中')
    actor = _actor(game_state, actor_id)
    if actor is None:
        return CommandResult(False, 'unknown_actor', '无法识别行动者')
    if getattr(actor, 'is_dead', lambda: False)():
        return CommandResult(False, 'actor_dead', f"{getattr(actor, 'name', '角色')} 已倒下，无法行动", (200, 200, 200))
    # 当前行动者若已倒下（例如上一轮敌方回合击杀），先推进到存活玩家，避免全队无法行动
    if hasattr(game_state, 'ensure_alive_current_actor'):
        game_state.ensure_alive_current_actor()
    if hasattr(game_state, 'can_actor_act') and not game_state.can_actor_act(actor_id):
        current = game_state.get_player(getattr(game_state, 'current_actor_id', None))
        current_name = getattr(current, 'name', '队友')
        return CommandResult(False, 'not_your_turn', f"当前是 {current_name} 的回合", (255, 200, 100))
    action_type = cmd.get('action_type') or cmd.get('action') or 'attack'
    if action_type not in ('attack', 'defend', 'escape', 'skill'):
        return CommandResult(False, 'invalid_action', f'无效战斗行动: {action_type}')
    try:
        skill_index = int(cmd.get('skill_index', 0) or 0)
    except (TypeError, ValueError):
        skill_index = 0
    target_actor_id = cmd.get('target_actor_id') or cmd.get('target_actor')
    target_enemy_index = cmd.get('target_enemy_index')
    if target_enemy_index is not None:
        try:
            target_enemy_index = int(target_enemy_index)
        except (TypeError, ValueError):
            target_enemy_index = None
    if action_type == 'skill' and target_enemy_index is not None:
        enemies = game_state.get_enemies() if hasattr(game_state, 'get_enemies') else []
        if (target_enemy_index < 0 or target_enemy_index >= len(enemies)
                or enemies[target_enemy_index] is None
                or not getattr(enemies[target_enemy_index], 'is_alive', False)
                or getattr(enemies[target_enemy_index], 'hp', 0) <= 0):
            return CommandResult(False, 'invalid_target', '目标敌人不存在或已倒下', (255, 120, 120))
    if action_type == 'skill' and target_actor_id:
        skills = getattr(actor, 'skills', None) or []
        skill = skills[skill_index] if 0 <= skill_index < len(skills) else None
        if skill is not None and skill.get('type') in ALLY_TARGET_SKILL_TYPES:
            target_player = game_state.get_player(target_actor_id) \
                if hasattr(game_state, 'get_player') else None
            if target_player is None:
                return CommandResult(False, 'invalid_target', '治疗目标不存在', (255, 120, 120))
            if target_player.is_dead() or getattr(target_player, 'hp', 1) <= 0:
                return CommandResult(
                    False, 'invalid_target',
                    f"{getattr(target_player, 'name', '目标')} 已倒下，无法作为治疗目标",
                    (255, 120, 120))
    from combat import CombatSystem
    result = CombatSystem.perform_turn(game_state, action_type, skill_index,
                                       target_actor_id=target_actor_id,
                                       target_enemy_index=target_enemy_index)
    code = _resolve_result_code(result)
    return CommandResult(True, code, data={'raw': result})


@register_command('combat_item_action')
def _cmd_combat_item_action(game_state, cmd, actor_id):
    if not game_state.battle_active:
        return CommandResult(False, 'not_in_battle', '当前不在战斗中')
    actor = _actor(game_state, actor_id)
    if actor is None:
        return CommandResult(False, 'unknown_actor', '无法识别行动者')
    if getattr(actor, 'is_dead', lambda: False)():
        return CommandResult(False, 'actor_dead', f"{getattr(actor, 'name', '角色')} 已倒下，无法行动", (200, 200, 200))
    if hasattr(game_state, 'ensure_alive_current_actor'):
        game_state.ensure_alive_current_actor()
    if hasattr(game_state, 'can_actor_act') and not game_state.can_actor_act(actor_id):
        current = game_state.get_player(getattr(game_state, 'current_actor_id', None))
        current_name = getattr(current, 'name', '队友')
        return CommandResult(False, 'not_your_turn', f"当前是 {current_name} 的回合", (255, 200, 100))
    from combat import CombatSystem
    result = CombatSystem.perform_item_action(game_state)
    return CommandResult(True, _resolve_result_code(result), data={'raw': result})


# ============================================================
# 背包 / 装备
# ============================================================

def _selected_inventory_item(game_state, cmd):
    try:
        idx = int(cmd.get('index', getattr(game_state, 'selected_item_index', -1)))
    except (TypeError, ValueError):
        return None, None, -1
    # 客机可能使用与主机不同的背包筛选/排序: 以指令携带的筛选条件为准计算显示列表
    original_filter = getattr(game_state, 'inventory_filter', 'all')
    original_sort = getattr(game_state, 'inventory_sort', 'default')
    changed = False
    cmd_filter = cmd.get('filter')
    cmd_sort = cmd.get('sort')
    if cmd_filter in ('all', 'consumable', 'equipment', 'material'):
        game_state.inventory_filter = cmd_filter
        changed = True
    if cmd_sort in ('default', 'rarity', 'type', 'price'):
        game_state.inventory_sort = cmd_sort
        changed = True
    try:
        filtered = game_state.get_display_inventory()
    finally:
        if changed:
            game_state.inventory_filter = original_filter
            game_state.inventory_sort = original_sort
    if idx < 0 or idx >= len(filtered):
        return None, filtered, idx
    return filtered[idx], filtered, idx


def _after_inventory_remove(game_state, filtered, idx):
    game_state.selected_item_index = max(0, min(idx, len(filtered) - 2))


def _finish_battle_item_command(game_state, result_data):
    """战斗内使用物品/换装后推进敌方回合并返回回合结果。"""
    from combat import CombatSystem
    game_state.state = 'game'
    game_state.active_menu = 'action'
    game_state.selected_item_index = -1
    turn_result = CombatSystem.perform_item_action(game_state)
    result_data['battle_item_action'] = True
    result_data['turn_result'] = turn_result
    return turn_result


@register_command('inventory_use')
def _cmd_inventory_use(game_state, cmd, actor_id):
    if game_state.state != 'inventory' and not _is_multiplayer(game_state):
        return CommandResult(False, 'invalid_state', '当前不在背包界面')
    player = _actor(game_state, actor_id)
    if player is None:
        return CommandResult(False, 'unknown_actor', '无法识别行动者')
    item, filtered, idx = _selected_inventory_item(game_state, cmd)
    if item is None:
        return CommandResult(False, 'invalid_item', '未选择有效物品')
    if item.get('type') != 'consumable':
        return CommandResult(False, 'not_consumable', '该物品不是消耗品', (255, 150, 100))
    from items import use_item
    success, message = use_item(player, item)
    if not success:
        return CommandResult(False, 'use_failed', message, (255, 120, 120))
    game_state.add_log(message, (100, 255, 100))
    if item.get('quantity', 1) > 1:
        item['quantity'] -= 1
    else:
        player.inventory.remove(item)
    _after_inventory_remove(game_state, filtered, idx)
    data = {'battle_item_action': False}
    if game_state.battle_active:
        _finish_battle_item_command(game_state, data)
    return CommandResult(True, 'used', message, (100, 255, 100), data)


@register_command('inventory_equip')
def _cmd_inventory_equip(game_state, cmd, actor_id):
    if game_state.state != 'inventory' and not _is_multiplayer(game_state):
        return CommandResult(False, 'invalid_state', '当前不在背包界面')
    player = _actor(game_state, actor_id)
    if player is None:
        return CommandResult(False, 'unknown_actor', '无法识别行动者')
    item, filtered, idx = _selected_inventory_item(game_state, cmd)
    if item is None:
        return CommandResult(False, 'invalid_item', '请先选择一件装备', (255, 200, 100))
    if item.get('type') != 'equipment':
        msg = f"该物品不是装备: {item.get('type')}"
        game_state.add_log(msg, (255, 150, 100))
        return CommandResult(False, 'not_equipment', msg, (255, 150, 100))
    from items import equip_item
    success, message = equip_item(player, item)
    if not success:
        msg = f"装备失败: {message}"
        game_state.add_log(msg, (255, 120, 120))
        return CommandResult(False, 'equip_failed', msg, (255, 120, 120))
    game_state.add_log(message, (100, 200, 255))
    if item in player.inventory:
        player.inventory.remove(item)
    _after_inventory_remove(game_state, filtered, idx)
    data = {'battle_item_action': False}
    if game_state.battle_active:
        _finish_battle_item_command(game_state, data)
    return CommandResult(True, 'equipped', message, (100, 200, 255), data)


@register_command('inventory_discard')
def _cmd_inventory_discard(game_state, cmd, actor_id):
    if game_state.state != 'inventory' and not _is_multiplayer(game_state):
        return CommandResult(False, 'invalid_state', '当前不在背包界面')
    player = _actor(game_state, actor_id)
    item, filtered, idx = _selected_inventory_item(game_state, cmd)
    if player is None or item is None:
        return CommandResult(False, 'invalid_item', '未选择有效物品')
    from items import item_text_label
    msg = f"丢弃了 {item_text_label(item)}"
    game_state.add_log(msg, (255, 150, 100))
    if item in player.inventory:
        player.inventory.remove(item)
    _after_inventory_remove(game_state, filtered, idx)
    return CommandResult(True, 'discarded', msg, (255, 150, 100))


@register_command('inventory_sell')
def _cmd_inventory_sell(game_state, cmd, actor_id):
    if game_state.state != 'inventory' and not _is_multiplayer(game_state):
        return CommandResult(False, 'invalid_state', '当前不在背包界面')
    player = _actor(game_state, actor_id)
    item, filtered, idx = _selected_inventory_item(game_state, cmd)
    if player is None or item is None:
        return CommandResult(False, 'invalid_item', '未选择有效物品')
    sell_price = item.get('sell_price', item.get('buy_price', 0) // 2)
    player.gold += sell_price
    from items import item_text_label
    msg = f"出售了 {item_text_label(item)}，获得 {sell_price} 金币"
    game_state.add_log(msg, (255, 200, 100))
    if item in player.inventory:
        player.inventory.remove(item)
    _after_inventory_remove(game_state, filtered, idx)
    return CommandResult(True, 'sold', msg, (255, 200, 100),
                         {'sell_price': sell_price, 'sound': 'coin'})


@register_command('inventory_dismantle')
def _cmd_inventory_dismantle(game_state, cmd, actor_id):
    if game_state.state != 'inventory' and not _is_multiplayer(game_state):
        return CommandResult(False, 'invalid_state', '当前不在背包界面')
    player = _actor(game_state, actor_id)
    item, filtered, idx = _selected_inventory_item(game_state, cmd)
    if player is None or item is None:
        return CommandResult(False, 'invalid_item', '未选择有效物品')
    from items import dismantle_item
    success, essence, message = dismantle_item(player, item)
    if not success:
        game_state.add_log(message, (255, 180, 100))
        return CommandResult(False, 'dismantle_failed', message, (255, 180, 100))
    game_state.add_log(message, (200, 140, 255))
    _after_inventory_remove(game_state, filtered, idx)
    return CommandResult(True, 'dismantled', message, (200, 140, 255),
                         {'essence': essence, 'sound': 'salvage'})


# ============================================================
# 联机互赠（装备 / 金币）
# ============================================================

def _gift_target_player(game_state, actor_id, target_actor_id):
    if len(getattr(game_state, 'players', {}) or {}) <= 1:
        return None, '单人游戏无需赠送'
    if not target_actor_id:
        return None, '请选择赠送对象'
    if target_actor_id == actor_id:
        return None, '不能赠送给自己'
    players = getattr(game_state, 'players', {}) or {}
    target = players.get(target_actor_id)
    if target is None:
        return None, '目标玩家不存在'
    if hasattr(target, 'is_dead') and target.is_dead():
        return None, '目标玩家已倒下，无法接收赠送'
    return target, ''


@register_command('gift_gold')
def _cmd_gift_gold(game_state, cmd, actor_id):
    player = _actor(game_state, actor_id)
    if player is None:
        return CommandResult(False, 'unknown_actor', '无法识别行动者')
    if len(getattr(game_state, 'players', {}) or {}) <= 1:
        return CommandResult(False, 'not_multiplayer', '单人游戏无需赠送', (255, 180, 80))
    target_id = cmd.get('target_actor_id') or cmd.get('target')
    target, err = _gift_target_player(game_state, actor_id, target_id)
    if target is None:
        return CommandResult(False, 'invalid_target', err, (255, 120, 120))
    try:
        amount = int(cmd.get('amount', 0))
    except (TypeError, ValueError):
        amount = 0
    if amount <= 0:
        return CommandResult(False, 'invalid_amount', '赠送金币数量必须大于0', (255, 120, 120))
    gold = int(getattr(player, 'gold', 0) or 0)
    if amount > gold:
        msg = f"金币不足，当前只有 {gold} 金币"
        game_state.add_log(msg, (255, 120, 120))
        return CommandResult(False, 'insufficient_gold', msg, (255, 120, 120))
    player.gold = gold - amount
    target.gold = int(getattr(target, 'gold', 0) or 0) + amount
    msg = f"{getattr(player, 'name', '玩家')} 赠送给 {getattr(target, 'name', '队友')} {amount} 金币"
    game_state.add_log(f"[赠送] {msg}", (255, 215, 0))
    return CommandResult(True, 'gifted_gold', msg, (255, 215, 0),
                         {'amount': amount, 'sound': 'coin'})


@register_command('gift_item')
def _cmd_gift_item(game_state, cmd, actor_id):
    player = _actor(game_state, actor_id)
    if player is None:
        return CommandResult(False, 'unknown_actor', '无法识别行动者')
    if len(getattr(game_state, 'players', {}) or {}) <= 1:
        return CommandResult(False, 'not_multiplayer', '单人游戏无需赠送', (255, 180, 80))
    target_id = cmd.get('target_actor_id') or cmd.get('target')
    target, err = _gift_target_player(game_state, actor_id, target_id)
    if target is None:
        return CommandResult(False, 'invalid_target', err, (255, 120, 120))
    item, filtered, idx = _selected_inventory_item(game_state, cmd)
    if item is None:
        return CommandResult(False, 'invalid_item', '未选择有效装备', (255, 200, 100))
    if item.get('type') != 'equipment':
        msg = '只能赠送装备类物品'
        game_state.add_log(msg, (255, 150, 100))
        return CommandResult(False, 'not_equipment', msg, (255, 150, 100))
    if item not in player.inventory:
        return CommandResult(False, 'invalid_item', '未选择有效装备', (255, 200, 100))
    from items import item_text_label
    player.inventory.remove(item)
    if not hasattr(target, 'inventory') or target.inventory is None:
        target.inventory = []
    target.inventory.append(item)
    _after_inventory_remove(game_state, filtered, idx)
    msg = f"{getattr(player, 'name', '玩家')} 将 {item_text_label(item)} 赠送给 {getattr(target, 'name', '队友')}"
    game_state.add_log(f"[赠送] {msg}", (150, 220, 255))
    return CommandResult(True, 'gifted_item', msg, (150, 220, 255),
                         {'sound': 'equip'})


@register_command('gift_rune')
def _cmd_gift_rune(game_state, cmd, actor_id):
    player = _actor(game_state, actor_id)
    if player is None:
        return CommandResult(False, 'unknown_actor', '无法识别行动者')
    if len(getattr(game_state, 'players', {}) or {}) <= 1:
        return CommandResult(False, 'not_multiplayer', '单人游戏无需赠送', (255, 180, 80))
    target_id = cmd.get('target_actor_id') or cmd.get('target')
    target, err = _gift_target_player(game_state, actor_id, target_id)
    if target is None:
        return CommandResult(False, 'invalid_target', err, (255, 120, 120))
    try:
        idx = int(cmd.get('index', -1))
    except (TypeError, ValueError):
        idx = -1
    runes_list = getattr(player, 'runes', None) or []
    if idx < 0 or idx >= len(runes_list):
        return CommandResult(False, 'invalid_index', '未选择有效符文', (255, 200, 100))
    rune = runes_list.pop(idx)
    if not hasattr(target, 'runes') or target.runes is None:
        target.runes = []
    target.runes.append(rune)
    from runes import get_rune_display_name
    msg = (f"{getattr(player, 'name', '玩家')} 将 {get_rune_display_name(rune)}"
           f" 赠送给 {getattr(target, 'name', '队友')}")
    game_state.add_log(f"[赠送] {msg}", (190, 140, 255))
    return CommandResult(True, 'gifted_rune', msg, (190, 140, 255),
                         {'sound': 'equip'})


# ============================================================
# 联机聊天
# ============================================================

@register_command('chat_send')
def _cmd_chat_send(game_state, cmd, actor_id):
    if len(getattr(game_state, 'players', {}) or {}) <= 1:
        return CommandResult(False, 'not_multiplayer', '单人游戏无需聊天', (255, 180, 80))
    player = _actor(game_state, actor_id)
    if player is None:
        return CommandResult(False, 'unknown_actor', '无法识别行动者')
    text = str(cmd.get('text', '') or '').replace('\n', ' ').replace('\r', ' ').strip()
    if not text:
        return CommandResult(False, 'empty_message', '聊天内容不能为空', (255, 200, 100))
    text = text[:80]
    messages = getattr(game_state, 'chat_messages', None)
    if messages is None:
        messages = []
        game_state.chat_messages = messages
    import time as _time
    messages.append({
        'sender': actor_id,
        'name': getattr(player, 'name', '玩家'),
        'text': text,
        'time': _time.time(),
    })
    if len(messages) > 50:
        del messages[:-50]
    return CommandResult(True, 'chat_sent')


# ============================================================
# 商店 / 拍卖行 / 黑市
# ============================================================

@register_command('inventory_unequip')
def _cmd_inventory_unequip(game_state, cmd, actor_id):
    player = _actor(game_state, actor_id)
    if player is None:
        return CommandResult(False, 'unknown_actor', '无法识别行动者')
    slot = cmd.get('slot')
    if not slot:
        return CommandResult(False, 'invalid_slot', '装备槽位无效')
    from items import unequip_item
    ok, msg = unequip_item(player, slot)
    color = (255, 200, 100) if ok else (255, 120, 120)
    if ok:
        game_state.add_log(msg, color)
    return CommandResult(ok, 'unequipped' if ok else 'unequip_failed', msg, color)


@register_command('equip_auto_best')
def _cmd_equip_auto_best(game_state, cmd, actor_id):
    player = _actor(game_state, actor_id)
    if player is None:
        return CommandResult(False, 'unknown_actor', '无法识别行动者')
    from items import auto_equip_best
    changes = auto_equip_best(player)
    if changes:
        msg = f"已自动更换 {len(changes)} 件更优装备"
        color = (150, 255, 150)
        for _slot, name, _message in changes:
            game_state.add_log(f"[自动装备] {name}", color)
    else:
        msg = "当前已是最优装备（背包无可替换装备）"
        color = (200, 200, 200)
    game_state.add_log(f"[装备] {msg}", color)
    return CommandResult(True, 'auto_equipped', msg, color, {'count': len(changes)})


@register_command('inventory_bulk')
def _cmd_inventory_bulk(game_state, cmd, actor_id):
    """批量出售/分解当前筛选下的普通/精良装备（权威端结算）。"""
    player = _actor(game_state, actor_id)
    if player is None:
        return CommandResult(False, 'unknown_actor', '无法识别行动者')
    mode = cmd.get('mode')
    if mode not in ('sell', 'dismantle'):
        return CommandResult(False, 'invalid_mode', '批量操作模式无效')
    filter_key = cmd.get('filter') or getattr(game_state, 'inventory_filter', 'all')
    original_filter = getattr(game_state, 'inventory_filter', 'all')
    if filter_key in ('all', 'consumable', 'equipment', 'material'):
        game_state.inventory_filter = filter_key
    try:
        targets = game_state.get_bulk_equipment_targets()
    finally:
        game_state.inventory_filter = original_filter
    if not targets:
        msg = "当前没有可批量处理的普通/精良装备"
        color = (255, 200, 100)
        game_state.add_log(msg, color)
        return CommandResult(False, 'no_targets', msg, color)
    inventory = player.inventory
    count = 0
    if mode == 'sell':
        total_gold = 0
        for item in targets:
            if item not in inventory:
                continue
            sell_price = item.get('sell_price', item.get('buy_price', 0) // 2)
            total_gold += sell_price
            inventory.remove(item)
            count += 1
        player.gold = int(getattr(player, 'gold', 0) or 0) + total_gold
        if not count:
            msg = "没有可批量处理的普通/精良装备"
            color = (255, 200, 100)
            game_state.add_log(msg, color)
            return CommandResult(False, 'no_targets', msg, color)
        try:
            from events import EventType
            game_state.trigger_event(EventType.INVENTORY_BULK, {
                'mode': 'sell', 'count': count, 'gain': total_gold,
            })
        except Exception:
            pass
        msg = f"批量出售了 {count} 件普通/精良装备，获得 {total_gold} 金币"
        color = (255, 200, 100)
        game_state.add_log(msg, color)
        return CommandResult(True, 'bulk_sold', msg, color,
                             {'count': count, 'gold': total_gold, 'sound': 'coin'})
    from items import dismantle_item
    total_essence = 0
    for item in targets:
        success, essence, _msg = dismantle_item(player, item)
        if success:
            count += 1
            total_essence += essence
    if not count:
        msg = "没有可批量处理的普通/精良装备"
        color = (255, 200, 100)
        game_state.add_log(msg, color)
        return CommandResult(False, 'no_targets', msg, color)
    try:
        from events import EventType
        game_state.trigger_event(EventType.INVENTORY_BULK, {
            'mode': 'dismantle', 'count': count, 'gain': total_essence,
        })
    except Exception:
        pass
    msg = f"批量分解了 {count} 件普通/精良装备，获得 神铸精粹 x{total_essence}"
    color = (200, 140, 255)
    game_state.add_log(msg, color)
    return CommandResult(True, 'bulk_dismantled', msg, color,
                         {'count': count, 'essence': total_essence, 'sound': 'salvage'})


@register_command('shop_open')
def _cmd_shop_open(game_state, cmd, actor_id):
    """打开商店前确保权威端已有商品库存（空则生成一次）。"""
    if not getattr(game_state, 'shop_inventory', None) and not getattr(game_state, '_shop_base_inventory', None):
        game_state.refresh_shop()
    return CommandResult(True, 'shop_ready', '', (255, 255, 255),
                         {'count': len(getattr(game_state, 'shop_inventory', []) or [])})


@register_command('shop_refresh')
def _cmd_shop_refresh(game_state, cmd, actor_id):
    """刷新商店货物（可带金币费用，由操作者承担）。"""
    player = _actor(game_state, actor_id)
    if player is None:
        return CommandResult(False, 'unknown_actor', '无法识别行动者')
    try:
        cost = int(cmd.get('cost', 500))
    except (TypeError, ValueError):
        cost = 500
    if cost > 0 and int(getattr(player, 'gold', 0) or 0) < cost:
        msg = f"金币不足，刷新需要{cost}金币"
        game_state.add_log(msg, (255, 120, 120))
        return CommandResult(False, 'insufficient_gold', msg, (255, 120, 120))
    if cost > 0:
        player.gold -= cost
    game_state.refresh_shop()
    msg = f"商店货物已刷新（消耗{cost}金币）" if cost > 0 else "商店货物已刷新"
    game_state.add_log(msg, (255, 215, 0))
    return CommandResult(True, 'refreshed', msg, (255, 215, 0))


@register_command('shop_filter')
def _cmd_shop_filter(game_state, cmd, actor_id):
    """切换商店分类筛选（在权威端过滤，保证各端商品索引一致）。"""
    filter_key = cmd.get('filter') or 'all'
    from items import SHOP_CATEGORY_GROUPS
    if filter_key not in SHOP_CATEGORY_GROUPS:
        return CommandResult(False, 'invalid_filter', '无效的商店筛选')
    game_state.set_shop_filter(filter_key)
    return CommandResult(True, 'filtered', '', (255, 255, 255),
                         {'count': len(getattr(game_state, 'shop_inventory', []) or [])})


@register_command('shop_buy')
def _cmd_shop_buy(game_state, cmd, actor_id):
    if game_state.state != 'shop' and not _is_multiplayer(game_state):
        return CommandResult(False, 'invalid_state', '当前不在商店界面')
    try:
        idx = int(cmd.get('index', getattr(game_state, 'selected_shop_index', 0)))
    except (TypeError, ValueError):
        idx = 0
    success, message = game_state.buy_shop_item(idx)
    if not success:
        game_state.add_log(message, (255, 120, 120))
        return CommandResult(False, 'buy_failed', message, (255, 120, 120))
    return CommandResult(True, 'bought', message, (100, 255, 100), {'sound': 'buy'})


@register_command('auction_buy')
def _cmd_auction_buy(game_state, cmd, actor_id):
    if not _is_multiplayer(game_state) and (game_state.state != 'shop' or getattr(game_state, 'shop_tab', 'normal') != 'auction'):
        return CommandResult(False, 'invalid_state', '当前不在拍卖行')
    if not getattr(game_state, 'auction_items', None):
        return CommandResult(False, 'no_items', '拍卖行暂无物品')
    idx = cmd.get('index', getattr(game_state, 'selected_auction_index', 0))
    success, msg = game_state.buy_auction_item(idx)
    color = (100, 255, 100) if success else (255, 120, 120)
    game_state.add_log(msg, color)
    try:
        game_state.selected_auction_index = max(0, min(game_state.selected_auction_index,
                                                       len(game_state.auction_items) - 1))
    except Exception:
        pass
    return CommandResult(success, 'bought' if success else 'buy_failed', msg, color)


@register_command('black_market_trade')
def _cmd_black_market_trade(game_state, cmd, actor_id):
    if not _is_multiplayer(game_state) and (game_state.state != 'shop' or getattr(game_state, 'shop_tab', 'normal') != 'blackmarket'):
        return CommandResult(False, 'invalid_state', '当前不在黑市')
    idx = cmd.get('index', getattr(game_state, 'selected_bm_index', 0))
    success, msg = game_state.execute_black_market_purchase(idx)
    color = (255, 100, 100) if success else (150, 150, 150)
    game_state.add_log(msg, color)
    return CommandResult(success, 'traded' if success else 'trade_failed', msg, color)


# ============================================================
# 天赋 / 技能 / 职业进阶
# ============================================================

@register_command('talent_learn')
def _cmd_talent_learn(game_state, cmd, actor_id):
    try:
        bi = int(cmd.get('branch_index', cmd.get('branch', -1)))
        ti = int(cmd.get('talent_index', cmd.get('talent', -1)))
    except (TypeError, ValueError):
        return CommandResult(False, 'invalid_talent', '天赋参数无效')
    player = _actor(game_state, actor_id)
    if player is None:
        return CommandResult(False, 'unknown_actor', '无法识别行动者')
    game_state.talent_reset_confirm = False
    from talents import TALENT_TREES
    branch_keys = list(TALENT_TREES.keys())
    if not (0 <= bi < len(branch_keys)):
        return CommandResult(False, 'invalid_branch', '天赋系无效')
    branch = TALENT_TREES[branch_keys[bi]]
    talents = branch['talents']
    if 0 <= ti < len(talents):
        talent = talents[ti]
    elif ti == len(talents) and branch.get('ultimate'):
        talent = branch['ultimate']
    else:
        return CommandResult(False, 'invalid_talent', '天赋序号无效')
    success, msg = player.learn_talent(talent['id'])
    color = (255, 215, 0) if success else (255, 100, 100)
    game_state.add_log(f"[天赋] {msg}", color)
    return CommandResult(success, 'learned' if success else 'learn_failed', msg, color)


@register_command('talent_reset')
def _cmd_talent_reset(game_state, cmd, actor_id):
    player = _actor(game_state, actor_id)
    if player is None:
        return CommandResult(False, 'unknown_actor', '无法识别行动者')
    from talents import get_reset_cost
    cost = get_reset_cost(getattr(game_state, 'dungeon_floor', 1))
    if sum((player.learned_talents or {}).values()) == 0:
        msg = "尚未学习任何天赋"
        game_state.add_log(f"[天赋] {msg}", (200, 200, 200))
        return CommandResult(False, 'no_talents', msg, (200, 200, 200))
    if player.gold < cost:
        game_state.talent_reset_confirm = False
        msg = f"金币不足，重置需要 {cost} 金币"
        game_state.add_log(f"[天赋] {msg}", (255, 100, 100))
        return CommandResult(False, 'insufficient_gold', msg, (255, 100, 100))
    if not getattr(game_state, 'talent_reset_confirm', False):
        game_state.talent_reset_confirm = True
        msg = f"再次按 R 或点击确认重置天赋（花费 {cost} 金币）"
        game_state.add_log(f"[天赋] {msg}", (255, 200, 100))
        return CommandResult(True, 'confirm_required', msg, (255, 200, 100))
    game_state.talent_reset_confirm = False
    success, msg, refunded = player.reset_talents()
    if success:
        player.gold -= cost
        msg = f"{msg} (花费 {cost} 金币)"
        game_state.add_log(f"[天赋] {msg}", (255, 180, 80))
        return CommandResult(True, 'reset', msg, (255, 180, 80), {'refunded': refunded, 'cost': cost})
    return CommandResult(False, 'reset_failed', msg, (255, 120, 120))


@register_command('skill_upgrade')
def _cmd_skill_upgrade(game_state, cmd, actor_id):
    player = _actor(game_state, actor_id)
    if player is None:
        return CommandResult(False, 'unknown_actor', '无法识别行动者')
    try:
        idx = int(cmd.get('skill_index', cmd.get('index', -1)))
    except (TypeError, ValueError):
        return CommandResult(False, 'invalid_skill', '技能序号无效')
    game_state.skill_reset_confirm = False
    ok, msg = player.upgrade_skill(idx)
    color = (120, 220, 140) if ok else (255, 120, 120)
    game_state.add_log(f"[技能] {msg}", color)
    return CommandResult(ok, 'upgraded' if ok else 'upgrade_failed', msg, color)


@register_command('skill_awaken')
def _cmd_skill_awaken(game_state, cmd, actor_id):
    player = _actor(game_state, actor_id)
    if player is None:
        return CommandResult(False, 'unknown_actor', '无法识别行动者')
    try:
        idx = int(cmd.get('skill_index', cmd.get('index', -1)))
    except (TypeError, ValueError):
        return CommandResult(False, 'invalid_skill', '技能序号无效')
    choice = cmd.get('choice', '')
    game_state.skill_reset_confirm = False
    ok, msg = player.awaken_skill(idx, choice)
    color = (255, 215, 0) if ok else (255, 120, 120)
    game_state.add_log(f"[技能] {msg}", color)
    return CommandResult(ok, 'awakened' if ok else 'awaken_failed', msg, color)


@register_command('skill_reset')
def _cmd_skill_reset(game_state, cmd, actor_id):
    player = _actor(game_state, actor_id)
    if player is None:
        return CommandResult(False, 'unknown_actor', '无法识别行动者')
    cost = 100 + max(0, int(getattr(game_state, 'dungeon_floor', 1) or 1)) * 30
    spent = sum(max(0, lv - 1) for lv in getattr(player, 'skill_levels', []))
    has_awaken = any(getattr(player, 'skill_awakenings', []) or [])
    if spent <= 0 and not has_awaken:
        game_state.skill_reset_confirm = False
        return CommandResult(True, 'no_skills', "尚未学习任何技能等级", (200, 200, 200))
    if player.gold < cost:
        game_state.skill_reset_confirm = False
        msg = f"金币不足，重置技能需要 {cost} 金币"
        game_state.add_log(f"[技能] {msg}", (255, 100, 100))
        return CommandResult(False, 'insufficient_gold', msg, (255, 100, 100))
    if not getattr(game_state, 'skill_reset_confirm', False):
        game_state.skill_reset_confirm = True
        msg = f"再次点击确认重置技能（花费 {cost} 金币）"
        return CommandResult(True, 'confirm_required', msg, (255, 200, 100))
    game_state.skill_reset_confirm = False
    ok, msg, refunded = player.reset_skills()
    if ok:
        player.gold -= cost
        msg = f"{msg} (花费 {cost} 金币)"
        color = (255, 180, 80)
    else:
        color = (200, 200, 200)
    game_state.add_log(f"[技能] {msg}", color)
    return CommandResult(ok, 'reset' if ok else 'reset_failed', msg, color,
                         {'refunded': refunded, 'cost': cost})


@register_command('class_advance')
def _cmd_class_advance(game_state, cmd, actor_id):
    player = _actor(game_state, actor_id)
    if player is None:
        return CommandResult(False, 'unknown_actor', '无法识别行动者')
    status = player.get_class_advancement_status(game_state)
    if status.get('advanced'):
        game_state.class_advance_confirm = False
        return CommandResult(False, 'already_advanced', "已经完成职业进阶", (200, 200, 200))
    if not status.get('can_advance'):
        game_state.class_advance_confirm = False
        missing = "、".join(status.get('missing') or [])
        msg = f"尚未满足进阶条件：{missing}" if missing else "尚未满足进阶条件"
        return CommandResult(False, 'not_ready', msg, (255, 120, 120))
    if not getattr(game_state, 'class_advance_confirm', False):
        game_state.class_advance_confirm = True
        return CommandResult(True, 'confirm_required', "再次点击确认进阶（进阶不可逆）", (255, 200, 100))
    ok, msg = player.advance_class(game_state)
    game_state.class_advance_confirm = False
    if ok:
        game_state.add_log(f"[职业进阶] {msg}", (255, 215, 0))
        return CommandResult(True, 'advanced', msg, (130, 230, 180), {'sound': 'levelup'})
    game_state.add_log(f"[职业进阶] {msg}", (255, 120, 120))
    return CommandResult(False, 'advance_failed', msg, (255, 120, 120))


# ============================================================
# 村庄 / NPC / 地图
# ============================================================

@register_command('village_rest')
def _cmd_village_rest(game_state, cmd, actor_id):
    player = _actor(game_state, actor_id)
    if player is None:
        return CommandResult(False, 'unknown_actor', '无法识别行动者')
    cost = game_state.get_village_rest_cost()
    neg_types = ('poison', 'atk_down', 'def_down', 'stun')
    has_neg = any(b.get('type') in neg_types for b in (getattr(player, 'buffs', None) or []))
    full = player.hp >= player.max_hp and player.mp >= player.max_mp and not has_neg
    if full:
        return CommandResult(True, 'full', "状态已满，无需休息", (200, 200, 200))
    if player.gold < cost:
        return CommandResult(False, 'insufficient_gold', f"金币不足，休息需要 {cost} 金币", (255, 120, 120))
    player.gold -= cost
    player.hp = player.max_hp
    player.mp = player.max_mp
    if getattr(player, 'buffs', None):
        player.buffs = [b for b in player.buffs if b.get('type') not in neg_types]
    player.stunned = False
    msg = f"在旅店休息：恢复全部 HP/MP 并清除负面状态（花费 {cost} 金币）"
    game_state.add_log(f"[村庄] {msg}", (120, 220, 160))
    return CommandResult(True, 'rested', msg, (120, 220, 160))


@register_command('village_claim_quest')
def _cmd_village_claim_quest(game_state, cmd, actor_id):
    ok, msg, gold, shards = game_state.claim_village_quest()
    color = (255, 215, 0) if ok else (255, 120, 120)
    game_state.add_log(f"[悬赏] {msg}", color)
    return CommandResult(ok, 'claimed' if ok else 'claim_failed', msg, color,
                         {'gold': gold, 'shards': shards})


@register_command('village_store_item')
def _cmd_village_store_item(game_state, cmd, actor_id):
    player = _actor(game_state, actor_id)
    if player is None:
        return CommandResult(False, 'unknown_actor', '无法识别行动者')
    try:
        idx = int(cmd.get('index', -1))
    except (TypeError, ValueError):
        return CommandResult(False, 'invalid_index', '物品序号无效')
    inv = getattr(player, 'inventory', None) or []
    if not (0 <= idx < len(inv)):
        return CommandResult(False, 'invalid_index', '物品序号无效')
    item = inv.pop(idx)
    if not hasattr(player, 'storage') or player.storage is None:
        player.storage = []
    player.storage.append(item)
    msg = f"已存入仓库：{item.get('name', '物品')}"
    return CommandResult(True, 'stored', msg, (150, 220, 160))


@register_command('village_take_item')
def _cmd_village_take_item(game_state, cmd, actor_id):
    player = _actor(game_state, actor_id)
    if player is None:
        return CommandResult(False, 'unknown_actor', '无法识别行动者')
    try:
        idx = int(cmd.get('index', -1))
    except (TypeError, ValueError):
        return CommandResult(False, 'invalid_index', '物品序号无效')
    storage = getattr(player, 'storage', None) or []
    if not (0 <= idx < len(storage)):
        return CommandResult(False, 'invalid_index', '物品序号无效')
    item = storage.pop(idx)
    from items import add_item_instance_to_inventory
    add_item_instance_to_inventory(player, item)
    msg = f"已取出物品：{item.get('name', '物品')}"
    return CommandResult(True, 'taken', msg, (255, 200, 120))


@register_command('npc_open_divination')
def _cmd_npc_open_divination(game_state, cmd, actor_id):
    player = _actor(game_state, actor_id)
    if player is None:
        return CommandResult(False, 'unknown_actor', '无法识别行动者')
    from npc_system import get_divination_cost, roll_divination_cards
    blessing = getattr(player, 'npc_blessing', None)
    if isinstance(blessing, dict):
        left = int(blessing.get('battles_left', 0) or 0)
        msg = f"{blessing.get('name', '星辉')}仍在生效（剩余 {left} 场战斗），无法再次占卜"
        game_state.npc_notice_text = msg
        game_state.npc_notice_color = (255, 200, 100)
        return CommandResult(False, 'blessing_active', msg, (255, 200, 100))
    cost = get_divination_cost(game_state)
    if int(getattr(player, 'gold', 0) or 0) < cost:
        msg = f"金币不足，星轨占卜需要 {cost} 金币"
        game_state.npc_notice_text = msg
        game_state.npc_notice_color = (255, 120, 120)
        return CommandResult(False, 'insufficient_gold', msg, (255, 120, 120))
    game_state.npc_divination_cards = roll_divination_cards()
    game_state.npc_dialogue_stage = 'divination'
    game_state.npc_notice_text = ''
    game_state.npc_pending_blessing = None
    return CommandResult(True, 'divination_started', data={'cost': cost, 'cards': len(game_state.npc_divination_cards)})


@register_command('npc_pick_card')
def _cmd_npc_pick_card(game_state, cmd, actor_id):
    player = _actor(game_state, actor_id)
    if player is None:
        return CommandResult(False, 'unknown_actor', '无法识别行动者')
    if getattr(game_state, 'npc_dialogue_stage', '') != 'divination':
        return CommandResult(False, 'invalid_stage', '当前不在占卜选牌阶段')
    try:
        idx = int(cmd.get('index', cmd.get('card_index', -1)))
    except (TypeError, ValueError):
        return CommandResult(False, 'invalid_card', '星牌序号无效')
    cards = list(getattr(game_state, 'npc_divination_cards', None) or [])
    if idx < 0 or idx >= len(cards):
        return CommandResult(False, 'invalid_card', '星牌序号无效')
    from npc_system import DIVINATION_BATTLES, get_divination_cost
    cost = get_divination_cost(game_state)
    if int(getattr(player, 'gold', 0) or 0) < cost:
        msg = f"金币不足，星轨占卜需要 {cost} 金币"
        game_state.npc_notice_text = msg
        game_state.npc_notice_color = (255, 120, 120)
        return CommandResult(False, 'insufficient_gold', msg, (255, 120, 120))
    blessing = cards[idx]
    player.gold -= cost
    player.apply_npc_blessing(blessing)
    try:
        from village_npcs import advance_sidequest
        if advance_sidequest(player, 'astral_seer'):
            game_state.add_log("[村庄支线] 星轨先知支线【星轨的回应】完成！可前往先知处领取奖励", (210, 180, 255))
    except Exception:
        pass
    game_state.npc_pending_blessing = dict(blessing)
    game_state.npc_dialogue_stage = 'result'
    color = blessing.get('color', (200, 170, 255))
    msg = f"获得 {blessing.get('name', '星辉')}（持续 {DIVINATION_BATTLES} 场战斗）"
    game_state.npc_notice_text = msg
    game_state.npc_notice_color = color
    game_state.add_log(f"[星轨占卜] 花费 {cost} 金币，获得{blessing.get('name', '星辉')}，持续 {DIVINATION_BATTLES} 场战斗",
                       color)
    return CommandResult(True, 'blessing_granted', msg, color,
                         {'blessing_id': blessing.get('id'), 'cost': cost, 'sound': 'achievement'})


@register_command('npc_reset_dialogue')
def _cmd_npc_reset_dialogue(game_state, cmd, actor_id):
    """重置 NPC 对话阶段（打开/关闭对话时由权威端统一清理占卜状态）。"""
    game_state.npc_dialogue_stage = 'greeting'
    game_state.npc_notice_text = ''
    game_state.npc_notice_color = (255, 255, 255)
    game_state.npc_pending_blessing = None
    game_state.npc_divination_cards = []
    return CommandResult(True, 'dialogue_reset')


@register_command('npc_talk_prophecy')
def _cmd_npc_talk_prophecy(game_state, cmd, actor_id):
    game_state.npc_dialogue_stage = 'prophecy'
    game_state.npc_notice_text = ''
    return CommandResult(True, 'prophecy')


@register_command('npc_back_greeting')
def _cmd_npc_back_greeting(game_state, cmd, actor_id):
    game_state.npc_dialogue_stage = 'greeting'
    game_state.npc_notice_text = ''
    game_state.npc_pending_blessing = None
    game_state.npc_divination_cards = []
    return CommandResult(True, 'greeting')


@register_command('npc_alchemist_brew')
def _cmd_npc_alchemist_brew(game_state, cmd, actor_id):
    player = _actor(game_state, actor_id)
    if player is None:
        return CommandResult(False, 'unknown_actor', '无法识别行动者')
    from village_npcs import use_alchemist_brew
    ok, msg = use_alchemist_brew(game_state, player)
    color = (150, 232, 168) if ok else (255, 120, 120)
    game_state.npc_notice_text = msg
    game_state.npc_notice_color = color
    return CommandResult(ok, 'service_ok' if ok else 'service_failed', msg, color,
                         {'sound': 'potion' if ok else ''})


@register_command('npc_alchemist_oil')
def _cmd_npc_alchemist_oil(game_state, cmd, actor_id):
    player = _actor(game_state, actor_id)
    if player is None:
        return CommandResult(False, 'unknown_actor', '无法识别行动者')
    from village_npcs import use_alchemist_oil
    ok, msg = use_alchemist_oil(game_state, player)
    color = (150, 232, 168) if ok else (255, 120, 120)
    game_state.npc_notice_text = msg
    game_state.npc_notice_color = color
    return CommandResult(ok, 'service_ok' if ok else 'service_failed', msg, color,
                         {'sound': 'buy' if ok else ''})


@register_command('npc_alchemist_elixir')
def _cmd_npc_alchemist_elixir(game_state, cmd, actor_id):
    player = _actor(game_state, actor_id)
    if player is None:
        return CommandResult(False, 'unknown_actor', '无法识别行动者')
    from village_npcs import use_alchemist_elixir
    ok, msg = use_alchemist_elixir(game_state, player)
    color = (150, 232, 168) if ok else (255, 120, 120)
    game_state.npc_notice_text = msg
    game_state.npc_notice_color = color
    return CommandResult(ok, 'service_ok' if ok else 'service_failed', msg, color,
                         {'sound': 'buy' if ok else ''})


@register_command('npc_tavern_recruit')
def _cmd_npc_tavern_recruit(game_state, cmd, actor_id):
    player = _actor(game_state, actor_id)
    if player is None:
        return CommandResult(False, 'unknown_actor', '无法识别行动者')
    from village_npcs import use_tavern_recruit
    ok, msg = use_tavern_recruit(game_state, player)
    color = (255, 204, 128) if ok else (255, 120, 120)
    game_state.npc_notice_text = msg
    game_state.npc_notice_color = color
    return CommandResult(ok, 'service_ok' if ok else 'service_failed', msg, color,
                         {'sound': 'buy' if ok else ''})


@register_command('npc_tavern_refresh')
def _cmd_npc_tavern_refresh(game_state, cmd, actor_id):
    player = _actor(game_state, actor_id)
    if player is None:
        return CommandResult(False, 'unknown_actor', '无法识别行动者')
    from village_npcs import use_tavern_refresh
    ok, msg = use_tavern_refresh(game_state, player)
    color = (255, 204, 128) if ok else (255, 120, 120)
    game_state.npc_notice_text = msg
    game_state.npc_notice_color = color
    return CommandResult(ok, 'service_ok' if ok else 'service_failed', msg, color,
                         {'sound': 'preset' if ok else ''})


@register_command('npc_tavern_rumor')
def _cmd_npc_tavern_rumor(game_state, cmd, actor_id):
    player = _actor(game_state, actor_id)
    if player is None:
        return CommandResult(False, 'unknown_actor', '无法识别行动者')
    from village_npcs import use_tavern_rumor
    ok, msg = use_tavern_rumor(game_state, player)
    color = (255, 204, 128) if ok else (255, 120, 120)
    game_state.npc_notice_text = msg
    game_state.npc_notice_color = color
    return CommandResult(ok, 'service_ok' if ok else 'service_failed', msg, color,
                         {'sound': 'coin' if ok else ''})


@register_command('npc_claim_sidequest')
def _cmd_npc_claim_sidequest(game_state, cmd, actor_id):
    player = _actor(game_state, actor_id)
    if player is None:
        return CommandResult(False, 'unknown_actor', '无法识别行动者')
    target = getattr(game_state, 'npc_dialogue_target', 'astral_seer') or 'astral_seer'
    from village_npcs import claim_sidequest_reward
    ok, msg = claim_sidequest_reward(game_state, player, target)
    color = (255, 215, 120) if ok else (255, 120, 120)
    game_state.npc_notice_text = msg
    game_state.npc_notice_color = color
    return CommandResult(ok, 'reward_claimed' if ok else 'reward_failed', msg, color,
                         {'sound': 'achievement' if ok else ''})


@register_command('story_continue')
def _cmd_story_continue(game_state, cmd, actor_id):
    # 本地打开了剧情弹窗, 或联机权威端仅持有待触发剧情(pending_story_id), 都视为可继续
    if game_state.active_menu != 'story' and not getattr(game_state, 'pending_story_id', None):
        return CommandResult(False, 'invalid_state', '当前不在剧情界面')
    game_state.finish_story()
    return CommandResult(True, 'story_closed')


@register_command('map_travel')
def _cmd_map_travel(game_state, cmd, actor_id):
    region_id = cmd.get('region_id') or cmd.get('region')
    if not region_id:
        return CommandResult(False, 'invalid_region', '地区无效')
    from world_map import travel_to_region
    ok, msg = travel_to_region(game_state, region_id)
    color = (150, 255, 150) if ok else (255, 120, 120)
    return CommandResult(ok, 'traveled' if ok else 'travel_failed', msg, color)


@register_command('region_exchange')
def _cmd_region_exchange(game_state, cmd, actor_id):
    """地区声望/材料兑换（地区专属套装、符文、补给）。"""
    player = _actor(game_state, actor_id)
    if player is None:
        return CommandResult(False, 'unknown_actor', '无法识别行动者')
    region_id = cmd.get('region_id') or game_state._get_active_region_id()
    offer_id = cmd.get('offer_id') or cmd.get('offer')
    from world_map import exchange_region_offer
    ok, msg, color = exchange_region_offer(game_state, player, region_id, offer_id)
    return CommandResult(ok, 'exchanged' if ok else 'exchange_failed', msg, color)


# ============================================================
# 锻造 / 装备重铸与预设 / 符文重铸与预设
# ============================================================

@register_command('craft_execute')
def _cmd_craft_execute(game_state, cmd, actor_id):
    player = _actor(game_state, actor_id)
    if player is None:
        return CommandResult(False, 'unknown_actor', '无法识别行动者')
    try:
        from crafting import get_recipes_by_category, execute_craft
        category = cmd.get('category', getattr(game_state, 'crafting_category', 'equipment'))
        idx = cmd.get('index', getattr(game_state, 'selected_craft_index', 0))
        recipes = get_recipes_by_category(category)
        if not (0 <= idx < len(recipes)):
            return CommandResult(False, 'invalid_recipe', '未选择有效配方')
        ok, msg, color = execute_craft(recipes[idx], player, game_state)
        game_state.add_log(f"[锻造] {msg}", color)
        return CommandResult(ok, 'crafted' if ok else 'craft_failed', msg, color)
    except Exception as e:
        msg = f"锻造失败: {e}"
        game_state.add_log(msg, (255, 120, 120))
        return CommandResult(False, 'craft_error', msg, (255, 120, 120))


@register_command('equip_reforge')
def _cmd_equip_reforge(game_state, cmd, actor_id):
    player = _actor(game_state, actor_id)
    if player is None:
        return CommandResult(False, 'unknown_actor', '无法识别行动者')
    slot = cmd.get('slot') or getattr(game_state, 'equip_confirm_dialog', None)
    if not slot:
        return CommandResult(False, 'no_slot', '未选择装备槽位')
    item = player.equipped_items.get(slot)
    if not item:
        return CommandResult(False, 'no_item', '该槽位没有装备')
    from affixes import reroll_item_affixes
    ok, msg, cost = reroll_item_affixes(player, item, floor=getattr(game_state, 'dungeon_floor', 1))
    color = (150, 255, 150) if ok else (255, 120, 120)
    game_state.add_log(f"[装备重铸] {msg}", color)
    if ok:
        try:
            from village_npcs import record_blacksmith_work
            record_blacksmith_work(player, game_state)
        except Exception:
            pass
        try:
            from events import EventType
            game_state.trigger_event(EventType.EQUIPMENT_REFORGED, {
                'rarity': item.get('rarity', 'common'), 'cost': cost,
            })
        except Exception:
            pass
    return CommandResult(ok, 'reforged' if ok else 'reforge_failed', msg, color,
                         {'cost': cost, 'sound': 'reforge' if ok else ''})


@register_command('equip_preset')
def _cmd_equip_preset(game_state, cmd, actor_id):
    player = _actor(game_state, actor_id)
    if player is None:
        return CommandResult(False, 'unknown_actor', '无法识别行动者')
    mode = cmd.get('mode')
    try:
        idx = int(cmd.get('index', -1))
    except (TypeError, ValueError):
        return CommandResult(False, 'invalid_index', '预设序号无效')
    from items import save_equipment_preset, load_equipment_preset
    if mode == 'save':
        ok, msg = save_equipment_preset(player, idx)
    elif mode == 'load':
        ok, msg = load_equipment_preset(player, idx)
    else:
        return CommandResult(False, 'invalid_mode', '预设模式无效')
    color = (150, 255, 150) if ok else (255, 120, 120)
    game_state.add_log(f"[装备预设] {msg}", color)
    if ok:
        try:
            from events import EventType
            game_state.trigger_event(EventType.EQUIPMENT_PRESET, {'mode': mode, 'index': idx})
        except Exception:
            pass
    return CommandResult(ok, 'preset_ok' if ok else 'preset_failed', msg, color,
                         {'sound': 'preset' if ok else ''})


@register_command('rune_reroll')
def _cmd_rune_reroll(game_state, cmd, actor_id):
    player = _actor(game_state, actor_id)
    if player is None:
        return CommandResult(False, 'unknown_actor', '无法识别行动者')
    list_name = cmd.get('list_name', 'runes')
    if list_name not in ('runes', 'equipped_runes'):
        return CommandResult(False, 'invalid_list', '符文列表无效')
    try:
        idx = int(cmd.get('index', -1))
    except (TypeError, ValueError):
        return CommandResult(False, 'invalid_index', '符文序号无效')
    runes_list = getattr(player, list_name, None) or []
    if not (0 <= idx < len(runes_list)):
        return CommandResult(False, 'invalid_index', '符文序号无效')
    from runes import reroll_rune_affixes
    ok, msg, cost = reroll_rune_affixes(player, runes_list[idx])
    color = (150, 255, 150) if ok else (255, 120, 120)
    game_state.add_log(f"[符文] {msg}", color)
    if ok:
        try:
            from events import EventType
            game_state.trigger_event(EventType.RUNE_REFORGED, {
                'rarity': runes_list[idx].get('rarity', 'epic'), 'cost': cost,
            })
        except Exception:
            pass
    return CommandResult(ok, 'reforged' if ok else 'reforge_failed', msg, color,
                         {'cost': cost, 'sound': 'reforge' if ok else ''})


@register_command('loadout_preset')
def _cmd_loadout_preset(game_state, cmd, actor_id):
    """整套配装预设(装备+符文+技能+天赋)保存/读取。"""
    player = _actor(game_state, actor_id)
    if player is None:
        return CommandResult(False, 'unknown_actor', '无法识别行动者')
    mode = cmd.get('mode')
    try:
        idx = int(cmd.get('index', -1))
    except (TypeError, ValueError):
        return CommandResult(False, 'invalid_index', '预设序号无效')
    from loadouts import save_loadout_preset, load_loadout_preset
    if mode == 'save':
        ok, msg = save_loadout_preset(player, idx)
    elif mode == 'load':
        ok, msg = load_loadout_preset(player, idx)
    else:
        return CommandResult(False, 'invalid_mode', '预设模式无效')
    color = (150, 255, 150) if ok else (255, 120, 120)
    game_state.add_log(f"[配装预设] {msg}", color)
    return CommandResult(ok, 'preset_ok' if ok else 'preset_failed', msg, color,
                         {'sound': 'preset' if ok else ''})


@register_command('rune_preset')
def _cmd_rune_preset(game_state, cmd, actor_id):
    player = _actor(game_state, actor_id)
    if player is None:
        return CommandResult(False, 'unknown_actor', '无法识别行动者')
    mode = cmd.get('mode')
    try:
        idx = int(cmd.get('index', -1))
    except (TypeError, ValueError):
        return CommandResult(False, 'invalid_index', '预设序号无效')
    from runes import save_rune_preset, load_rune_preset
    if mode == 'save':
        ok, msg = save_rune_preset(player, idx)
    elif mode == 'load':
        ok, msg = load_rune_preset(player, idx)
    else:
        return CommandResult(False, 'invalid_mode', '预设模式无效')
    color = (150, 255, 150) if ok else (255, 120, 120)
    game_state.add_log(f"[符文预设] {msg}", color)
    if ok:
        try:
            from events import EventType
            game_state.trigger_event(EventType.RUNE_PRESET, {'mode': mode, 'index': idx})
        except Exception:
            pass
    return CommandResult(ok, 'preset_ok' if ok else 'preset_failed', msg, color,
                         {'sound': 'preset' if ok else ''})


# ============================================================
# 符文操作（装备/卸下/升级/分解/合成）— 全部由权威端结算
# ============================================================

@register_command('rune_equip')
def _cmd_rune_equip(game_state, cmd, actor_id):
    player = _actor(game_state, actor_id)
    if player is None:
        return CommandResult(False, 'unknown_actor', '无法识别行动者')
    try:
        idx = int(cmd.get('index', -1))
    except (TypeError, ValueError):
        return CommandResult(False, 'invalid_index', '符文序号无效')
    from runes import equip_rune
    ok, msg = equip_rune(player, idx)
    color = (150, 255, 150) if ok else (255, 120, 120)
    game_state.add_log(f"[符文] {msg}", color)
    if ok:
        try:
            from events import EventType
            equipped = getattr(player, 'equipped_runes', None) or []
            rune = equipped[-1] if equipped else {}
            game_state.trigger_event(EventType.RUNE_EQUIPPED, {
                'rune_type': rune.get('rune_type'), 'rarity': rune.get('rarity', 'common'),
            })
        except Exception:
            pass
    return CommandResult(ok, 'equipped' if ok else 'equip_failed', msg, color)


@register_command('rune_unequip')
def _cmd_rune_unequip(game_state, cmd, actor_id):
    player = _actor(game_state, actor_id)
    if player is None:
        return CommandResult(False, 'unknown_actor', '无法识别行动者')
    try:
        idx = int(cmd.get('index', -1))
    except (TypeError, ValueError):
        return CommandResult(False, 'invalid_index', '符文序号无效')
    from runes import unequip_rune
    ok, msg = unequip_rune(player, idx)
    color = (150, 255, 150) if ok else (255, 120, 120)
    game_state.add_log(f"[符文] {msg}", color)
    return CommandResult(ok, 'unequipped' if ok else 'unequip_failed', msg, color)


@register_command('rune_upgrade')
def _cmd_rune_upgrade(game_state, cmd, actor_id):
    player = _actor(game_state, actor_id)
    if player is None:
        return CommandResult(False, 'unknown_actor', '无法识别行动者')
    try:
        idx = int(cmd.get('index', -1))
    except (TypeError, ValueError):
        return CommandResult(False, 'invalid_index', '符文序号无效')
    equipped = bool(cmd.get('equipped', False))
    from runes import upgrade_rune
    ok, msg = upgrade_rune(player, idx, equipped=equipped)
    color = (150, 255, 150) if ok else (255, 120, 120)
    game_state.add_log(f"[符文] {msg}", color)
    if ok:
        try:
            from events import EventType
            list_name = 'equipped_runes' if equipped else 'runes'
            runes_list = getattr(player, list_name, None) or []
            rune = runes_list[idx] if 0 <= idx < len(runes_list) else {}
            game_state.trigger_event(EventType.RUNE_UPGRADED, {
                'rune_type': rune.get('rune_type'), 'level': rune.get('level', 2),
            })
        except Exception:
            pass
    return CommandResult(ok, 'upgraded' if ok else 'upgrade_failed', msg, color)


@register_command('rune_salvage')
def _cmd_rune_salvage(game_state, cmd, actor_id):
    player = _actor(game_state, actor_id)
    if player is None:
        return CommandResult(False, 'unknown_actor', '无法识别行动者')
    try:
        idx = int(cmd.get('index', -1))
    except (TypeError, ValueError):
        return CommandResult(False, 'invalid_index', '符文序号无效')
    from runes import salvage_rune
    ok, msg, gained_exp, gained_shards = salvage_rune(player, idx)
    color = (190, 140, 255) if ok else (255, 120, 120)
    game_state.add_log(f"[符文] {msg}", color)
    if ok:
        try:
            from events import EventType
            game_state.trigger_event(EventType.RUNE_SALVAGED, {
                'gained': gained_exp, 'shards': gained_shards, 'exp': gained_exp,
            })
        except Exception:
            pass
    return CommandResult(ok, 'salvaged' if ok else 'salvage_failed', msg, color,
                         {'sound': 'salvage' if ok else ''})


@register_command('rune_synthesize')
def _cmd_rune_synthesize(game_state, cmd, actor_id):
    player = _actor(game_state, actor_id)
    if player is None:
        return CommandResult(False, 'unknown_actor', '无法识别行动者')
    from runes import synthesize_rune
    ok, msg, rune = synthesize_rune(
        player, floor=getattr(game_state, 'dungeon_floor', 1))
    color = (190, 140, 255) if ok else (255, 120, 120)
    game_state.add_log(f"[符文] {msg}", color)
    if ok:
        try:
            from events import EventType
            game_state.trigger_event(EventType.RUNE_SYNTHESIZED, {
                'rune_type': rune.get('rune_type') if rune else None,
                'rarity': rune.get('rarity', 'common') if rune else 'common',
            })
        except Exception:
            pass
    return CommandResult(ok, 'synthesized' if ok else 'synthesize_failed', msg, color)


@register_command('rune_merge_all')
def _cmd_rune_merge_all(game_state, cmd, actor_id):
    player = _actor(game_state, actor_id)
    if player is None:
        return CommandResult(False, 'unknown_actor', '无法识别行动者')
    from runes import merge_duplicate_runes
    merged = merge_duplicate_runes(player)
    if merged:
        msg = f"合成成功：{len(merged)} 次升阶"
        color = (190, 140, 255)
        for line in merged:
            game_state.add_log(f"[符文合成] {line}", color)
    else:
        msg = "没有可合成的符文（需3枚同名同品阶）"
        color = (200, 200, 200)
    game_state.add_log(f"[符文] {msg}", color)
    return CommandResult(bool(merged), 'merged' if merged else 'nothing_to_merge', msg, color)


@register_command('ending_continue')
def _cmd_ending_continue(game_state, cmd, actor_id):
    if game_state.state != 'ending':
        return CommandResult(False, 'invalid_state', '当前不在结局界面')
    game_state.close_ending()
    return CommandResult(True, 'ending_closed', '', (255, 255, 255))
