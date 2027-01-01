# action_dispatch.py - 统一动作分发与集中化设置定义
# Phase 1: 统一 action 分发机制 + 集中化 settings 定义

import pygame
import sys
import os
import character
from game_commands import CommandResult, apply_command


def _cmd(game_state, cmd_type, **payload):
    """UI 层统一命令入口：单机本地执行，联机时走权威主机/服务器。"""
    payload['type'] = cmd_type
    server = getattr(game_state, 'mp_server', None)
    if server is not None and getattr(server, '_running', False):
        return server.apply_local_command(payload, actor_id=getattr(game_state, 'local_player_id', 'player'))
    client = getattr(game_state, 'mp_client', None)
    if client is not None and getattr(client, 'connected', False):
        try:
            return client.send_command(payload, timeout=5.0)
        except Exception as exc:
            return CommandResult(False, 'network_error', f'网络错误: {exc}', (255, 120, 120))
    return apply_command(game_state, payload)


def _notify_battle_item_result(game_state, result):
    """战斗内使用物品/换装后通知战斗循环（表现层胶水，不属于逻辑结算）。"""
    data = getattr(result, 'data', None) or {}
    if not data.get('battle_item_action'):
        return
    loop = getattr(game_state, '_combat_loop', None)
    if loop is not None:
        loop._on_turn_result(data.get('turn_result'))
    elif game_state.battle_active and not game_state.game_over:
        game_state.active_menu = 'action'

# ============================================================
# 集中化设置项定义（从 main.py 中提取，避免重复定义）
# ============================================================

SETTINGS_ITEMS = [
    {'key': 'sound_volume', 'name': '音效音量', 'type': 'slider'},
    {'key': 'music_source', 'name': '音乐来源', 'type': 'choice'},
    {'key': 'music_volume', 'name': '音乐音量', 'type': 'slider'},
    {'key': 'music_folder', 'name': '音乐文件夹', 'type': 'music_folder'},
    {'key': 'music_controls', 'name': '播放控制', 'type': 'music_controls'},
    {'key': 'text_speed', 'name': '文字速度', 'type': 'choice'},
    {'key': 'difficulty', 'name': '难度', 'type': 'choice'},
    {'key': 'screen_size', 'name': '界面大小', 'type': 'screen_size'},
    {'key': 'show_fps', 'name': '显示帧率', 'type': 'toggle'},
    {'key': 'battle_animation', 'name': '战斗动画', 'type': 'toggle'},
    {'key': 'battle_speed', 'name': '战斗速度', 'type': 'choice'},
    {'key': 'reduce_flash', 'name': '减少闪烁', 'type': 'toggle'},
    {'key': 'high_contrast', 'name': '高对比度', 'type': 'toggle'},
    {'key': 'auto_save', 'name': '自动保存', 'type': 'toggle'},
    {'key': 'show_tips', 'name': '显示提示', 'type': 'toggle'},
]

PAUSE_MENU_OPTIONS = ['continue', 'save', 'load', 'achievement', 'status', 'player_list', 'settings', 'main_menu', 'quit']
MAIN_MENU_OPTIONS = ['start', 'endless', 'daily', 'chaos', 'tutorial', 'settings', 'quit']


# ============================================================
# 工具函数
# ============================================================

def get_settings_item(idx):
    if 0 <= idx < len(SETTINGS_ITEMS):
        return SETTINGS_ITEMS[idx]
    return None


def get_settings_count():
    return len(SETTINGS_ITEMS)


def adjust_setting(game_state, item_idx):
    """调整指定索引的设置项值"""
    item = get_settings_item(item_idx)
    if not item:
        return
    key = item['key']
    value = game_state.settings.get(key)

    if item['type'] == 'toggle':
        game_state.settings[key] = not value if value is not None else True
        if key == 'high_contrast':
            try:
                from ui import theme
                theme.apply_high_contrast(bool(game_state.settings[key]))
            except Exception:
                pass
    elif item['type'] == 'slider':
        try:
            current = int(value) if value is not None else 50
        except (ValueError, TypeError):
            current = 50
        # 鼠标点击循环调节: 0→10→...→100→0, 便于降回低音量
        game_state.settings[key] = 0 if current >= 100 else min(100, max(0, current + 10))
    elif item['type'] == 'choice':
        if key == 'text_speed':
            options = ['slow', 'normal', 'fast']
        elif key == 'battle_speed':
            options = [1, 2, 3]
        elif key == 'music_source':
            from music_manager import MUSIC_SOURCE_ORDER
            options = MUSIC_SOURCE_ORDER
        else:
            # 困难难度需1次转生解锁, 未解锁时不进入可选项
            from rebirth import get_available_difficulties
            options = get_available_difficulties(game_state)
            if value not in options:
                value = 'normal'
        current_idx = options.index(value) if value in options else 0
        game_state.settings[key] = options[(current_idx + 1) % len(options)]
    elif item['type'] == 'screen_size':
        from settings import SCREEN_SIZES
        try:
            current = int(value) if value is not None else 0
        except (ValueError, TypeError):
            current = 0
        current = max(0, min(len(SCREEN_SIZES) - 1, current))
        game_state.settings[key] = (current + 1) % len(SCREEN_SIZES)
    elif item['type'] == 'music_folder':
        if game_state.settings.get('music_source') == 'netease':
            from music_manager import get_music_manager
            get_music_manager().start_netease_login()
        else:
            from music_manager import choose_music_folder
            folder = choose_music_folder(game_state.settings.get('music_folder', ''))
            if folder:
                game_state.settings[key] = folder
    elif item['type'] == 'music_controls':
        from music_manager import get_music_manager
        get_music_manager().toggle_play()


def is_in_multiplayer(game_state):
    """当前是否处于联机会话（本地为房主或已连接客户端）。"""
    if getattr(game_state, 'mp_client', None) is not None:
        return True
    server = getattr(game_state, 'mp_server', None)
    return server is not None and getattr(server, '_running', False)


def _is_dedicated_owner(game_state):
    """无头专用服务端模式下，当前客户端是否为房间房主。"""
    return (getattr(game_state, 'multiplayer_role', None) == 'client'
            and bool(getattr(game_state, 'mp_dedicated', False))
            and bool(getattr(game_state, 'mp_is_room_owner', False)))


def get_multiplayer_menu_options(game_state):
    """联机大厅菜单选项（存在已保存服务器时追加快速加入入口）。"""
    options = [
        ('创建房间（主机）', 'mp_host', 'default'),
        ('加入房间（客户端）', 'mp_join', 'outline'),
    ]
    if getattr(game_state, 'mp_saved_servers', None):
        options.append(('快速加入（上次服务器）', 'mp_quick_join', 'default'))
    options.append(('返回主菜单', 'mp_back', 'secondary'))
    return options


# ============================================================
# 统一动作分发
# ============================================================

def dispatch_action(action, game_state, ui, screen=None, button_click_sound=None):
    """
    统一动作分发函数。

    参数:
        action: 按钮的 action 字符串
        game_state: GameState 实例
        ui: UIRenderer 实例
        screen: pygame.Surface 实例
        button_click_sound: pygame.mixer.Sound 实例

    返回:
        bool - 是否已处理该 action
    """
    if not action:
        return False

    handler = _ACTION_REGISTRY.get(action)
    if handler:
        return handler(game_state, ui, screen, button_click_sound)

    # 前缀匹配的 action
    for prefix, handler in _PREFIX_HANDLERS.items():
        if action.startswith(prefix):
            return handler(action, game_state, ui, screen, button_click_sound)

    return False


# ============================================================
# 具体处理器
# ============================================================

def _h_main_menu_start(game_state, ui, screen, sound):
    game_state.game_mode = 'normal'
    game_state.state = 'class_select'
    game_state.selected_class = 0
    return True


def _h_main_menu_endless(game_state, ui, screen, sound):
    game_state.game_mode = 'endless'
    game_state.state = 'class_select'
    game_state.selected_class = 0
    return True


def _h_main_menu_daily(game_state, ui, screen, sound):
    game_state.game_mode = 'daily'
    game_state.state = 'class_select'
    game_state.selected_class = 0
    return True


def _h_main_menu_weekly(game_state, ui, screen, sound):
    game_state.game_mode = 'weekly'
    game_state.state = 'class_select'
    game_state.selected_class = 0
    return True


def _h_main_menu_boss_rush(game_state, ui, screen, sound):
    # 试炼塔入口仅在 3 次转生解锁后显示, 未解锁时忽略
    from rebirth import is_unlocked
    if not is_unlocked(game_state, 'unlock_ending'):
        return True
    game_state.game_mode = 'boss_rush'
    game_state.state = 'class_select'
    game_state.selected_class = 0
    return True


def _h_main_menu_chaos(game_state, ui, screen, sound):
    # 混沌模式入口仅在5次转生解锁后显示, 未解锁时忽略
    from rebirth import is_unlocked
    if not is_unlocked(game_state, 'unlock_chaos'):
        return True
    game_state.game_mode = 'chaos'
    game_state.state = 'class_select'
    game_state.selected_class = 0
    return True


def _h_main_menu_settings(game_state, ui, screen, sound):
    game_state.normalize_settings_difficulty()
    game_state.state = 'settings'
    game_state.settings_selection = 0
    game_state.original_settings = game_state.settings.copy()
    return True


def _h_main_menu_quit(game_state, ui, screen, sound):
    game_state.record_mode_result()
    game_state.running = False
    return True


def _h_main_menu_multiplayer(game_state, ui, screen, sound):
    game_state.state = 'multiplayer_menu'
    game_state.multiplayer_menu_selection = 0
    game_state.mp_notice_text = ''
    try:
        import mp_servers
        mp_servers.refresh_saved_servers(game_state)
    except Exception:
        pass
    return True


def _h_mp_host(game_state, ui, screen, sound):
    game_state.multiplayer_pending_role = 'host'
    game_state.game_mode = 'normal'
    game_state.state = 'class_select'
    game_state.selected_class = 0
    return True


def _h_mp_join(game_state, ui, screen, sound):
    game_state.multiplayer_pending_role = 'client'
    game_state.game_mode = 'normal'
    game_state.state = 'class_select'
    game_state.selected_class = 0
    return True


def _h_mp_back(game_state, ui, screen, sound):
    from multiplayer_session import stop_session
    if game_state.state in ('multiplayer_lobby', 'multiplayer_join'):
        stop_session(game_state)
    else:
        game_state.multiplayer_pending_role = None
        game_state.multiplayer_role = None
    try:
        from utils import stop_ime_input
        stop_ime_input()
    except Exception:
        pass
    game_state.chat_input_active = False
    game_state.chat_input_text = ''
    game_state.chat_ime_text = ''
    game_state.chat_ime_active = False
    game_state.state = 'main_menu'
    game_state.active_menu = None
    return True


def _h_mp_field(action, game_state, ui, screen, sound):
    try:
        idx = int(action.rsplit('_', 1)[-1])
    except (ValueError, AttributeError):
        return False
    game_state.mp_join_field = max(0, min(4, idx))
    return True


def _h_mp_cycle_class(game_state, ui, screen, sound):
    import character
    from rebirth import is_class_unlocked
    keys = [k for k in character.CLASSES.keys() if is_class_unlocked(game_state, k)]
    if not keys:
        keys = list(character.CLASSES.keys())
    current = getattr(game_state, 'mp_client_class', 'warrior')
    try:
        idx = keys.index(current)
    except ValueError:
        idx = -1
    game_state.mp_client_class = keys[(idx + 1) % len(keys)]
    return True


def _h_mp_save_server(game_state, ui, screen, sound):
    """保存当前加入表单里的服务器信息到本地配置。"""
    import mp_servers
    host = (getattr(game_state, 'mp_host_address', '') or '').strip()
    if not host:
        game_state.mp_notice_text = '主机地址不能为空'
        game_state.mp_notice_color = (255, 120, 120)
        return True
    port = str(getattr(game_state, 'mp_port', '7777') or '7777').strip()
    try:
        int(port)
    except ValueError:
        game_state.mp_notice_text = '端口必须是数字'
        game_state.mp_notice_color = (255, 120, 120)
        return True
    ok, result = mp_servers.save_server(
        host, port,
        room_code=getattr(game_state, 'mp_room_input', ''),
        password=getattr(game_state, 'mp_room_password_input', ''),
        player_name=getattr(game_state, 'mp_player_name', '冒险者'),
        class_name=getattr(game_state, 'mp_client_class', 'warrior'),
    )
    if ok:
        mp_servers.refresh_saved_servers(game_state)
        game_state.mp_notice_text = f"已保存服务器 {result['host']}:{result['port']}"
        game_state.mp_notice_color = (130, 230, 180)
    else:
        game_state.mp_notice_text = str(result)
        game_state.mp_notice_color = (255, 120, 120)
    return True


def _h_mp_quick_join(game_state, ui, screen, sound):
    """使用最近保存的服务器信息直接重连。"""
    import mp_servers
    saved = mp_servers.get_last_server()
    if not saved:
        game_state.mp_notice_text = '还没有保存过服务器，请先加入房间并点击保存服务器'
        game_state.mp_notice_color = (255, 180, 80)
        return True
    mp_servers.apply_server_to_state(game_state, saved)
    game_state.multiplayer_role = 'client'
    game_state.multiplayer_pending_role = None
    game_state.game_mode = 'normal'
    return _h_mp_connect(game_state, ui, screen, sound)


def _h_mp_connect(game_state, ui, screen, sound):
    from multiplayer_session import connect_client
    host = (getattr(game_state, 'mp_host_address', '') or '127.0.0.1').strip()
    try:
        port = int(str(getattr(game_state, 'mp_port', '7777')).strip())
    except ValueError:
        game_state.mp_notice_text = '端口必须是数字'
        game_state.mp_notice_color = (255, 120, 120)
        return True
    room_code = (getattr(game_state, 'mp_room_input', '') or '').strip().upper()
    name = (getattr(game_state, 'mp_player_name', '') or '冒险者').strip() or '冒险者'
    class_name = getattr(game_state, 'mp_client_class', 'warrior') or 'warrior'
    password = (getattr(game_state, 'mp_room_password_input', '') or '').strip()
    try:
        connect_client(game_state, host, port, room_code, name=name, class_name=class_name,
                       password=password)
    except Exception as exc:
        game_state.mp_notice_text = f"连接失败: {exc}"
        game_state.mp_notice_color = (255, 120, 120)
        return True
    try:
        from utils import stop_ime_input
        stop_ime_input()
    except Exception:
        pass
    game_state.mp_join_ime_text = ''
    # 若服务端快照显示对局已开始，保留快照同步下来的 game 状态，避免客户端停留在大厅
    if getattr(game_state, 'state', None) not in ('game', 'multiplayer_lobby'):
        game_state.state = 'multiplayer_lobby'
    game_state.active_menu = None
    return True


def _h_mp_ready(game_state, ui, screen, sound):
    from multiplayer_session import set_guest_ready
    if getattr(game_state, 'multiplayer_role', None) == 'client':
        set_guest_ready(game_state)
    return True


def _h_mp_start(game_state, ui, screen, sound):
    from multiplayer_session import start_multiplayer_game
    role = getattr(game_state, 'multiplayer_role', None)
    if role == 'client' and getattr(game_state, 'mp_is_room_owner', False):
        result = _cmd(game_state, 'mp_start')
        if result is not None and not getattr(result, 'ok', True):
            game_state.mp_notice_text = getattr(result, 'message', '') or '无法开始游戏'
            game_state.mp_notice_color = (255, 120, 120)
        return True
    if role != 'host':
        return True
    if getattr(game_state, 'mp_server', None) is None:
        game_state.mp_notice_text = '房间尚未创建'
        game_state.mp_notice_color = (255, 120, 120)
        return True
    start_multiplayer_game(game_state)
    return True


def _h_mp_leave(game_state, ui, screen, sound):
    from multiplayer_session import stop_session
    stop_session(game_state)
    game_state.state = 'main_menu'
    game_state.active_menu = None
    return True


def _h_mp_kick(action, game_state, ui, screen, sound):
    role = getattr(game_state, 'multiplayer_role', None)
    player_id = action.replace('mp_kick_', '', 1)
    if role == 'client' and getattr(game_state, 'mp_is_room_owner', False):
        result = _cmd(game_state, 'mp_kick', player_id=player_id)
        if result is not None and not getattr(result, 'ok', True):
            game_state.mp_notice_text = getattr(result, 'message', '') or '无法移出玩家'
            game_state.mp_notice_color = (255, 120, 120)
        else:
            game_state.mp_notice_text = "已移出玩家"
            game_state.mp_notice_color = (255, 200, 120)
        return True
    if role != 'host':
        return True
    server = getattr(game_state, 'mp_server', None)
    if server is None:
        return True
    target_name = ''
    for info in list(getattr(game_state, 'mp_players', None) or []):
        if info.get('player_id') == player_id:
            target_name = info.get('name') or player_id
            break
    if server.kick_player(player_id):
        from multiplayer_session import refresh_lobby_players
        refresh_lobby_players(game_state)
        game_state.mp_notice_text = f"已移出玩家 {target_name or player_id}"
        game_state.mp_notice_color = (255, 200, 120)
    return True


def _h_mp_copy_code(game_state, ui, screen, sound):
    code = getattr(game_state, 'mp_room_code', '') or ''
    copied = False
    if code:
        try:
            import pygame
            if not pygame.scrap.get_init():
                pygame.scrap.init()
            pygame.scrap.put(pygame.SCRAP_TEXT, code.encode('utf-8'))
            copied = True
        except Exception:
            copied = False
    if copied:
        game_state.mp_notice_text = f"房间码 {code} 已复制到剪贴板"
        game_state.mp_notice_color = (130, 230, 180)
    else:
        game_state.mp_notice_text = f"房间码：{code}（请手动复制）"
        game_state.mp_notice_color = (255, 200, 120)
    return True


def _h_mp_password_open(game_state, ui, screen, sound):
    role = getattr(game_state, 'multiplayer_role', None)
    is_owner_client = role == 'client' and getattr(game_state, 'mp_is_room_owner', False)
    if role != 'host' and not is_owner_client:
        return True
    game_state.mp_password_modal_active = True
    game_state.mp_password_input = ''
    game_state.mp_password_ime_text = ''
    game_state.mp_password_last_textinput_ts = 0
    try:
        from utils import start_ime_input
        start_ime_input()
    except Exception:
        pass
    return True


def _h_mp_password_confirm(game_state, ui, screen, sound):
    role = getattr(game_state, 'multiplayer_role', None)
    is_owner_client = role == 'client' and getattr(game_state, 'mp_is_room_owner', False)
    new_password = (getattr(game_state, 'mp_password_input', '') or '').strip()[:16]
    if is_owner_client:
        result = _cmd(game_state, 'mp_set_password', password=new_password)
        if result is not None and not getattr(result, 'ok', True):
            game_state.mp_notice_text = getattr(result, 'message', '') or '设置密码失败'
            game_state.mp_notice_color = (255, 120, 120)
            game_state.mp_password_modal_active = False
            return True
        game_state.mp_room_has_password = bool(new_password)
    else:
        if role != 'host':
            game_state.mp_password_modal_active = False
            return True
        server = getattr(game_state, 'mp_server', None)
        if server is None:
            game_state.mp_password_modal_active = False
            return True
        server.set_password(new_password)
    game_state.mp_room_password = new_password
    game_state.mp_room_has_password = bool(new_password)
    game_state.mp_password_modal_active = False
    game_state.mp_password_input = ''
    game_state.mp_password_ime_text = ''
    game_state.mp_password_last_textinput_ts = 0
    try:
        from utils import stop_ime_input
        stop_ime_input()
    except Exception:
        pass
    if new_password:
        game_state.mp_notice_text = "房间密码已设置"
        game_state.mp_notice_color = (130, 230, 180)
    else:
        game_state.mp_notice_text = "房间密码已清除"
        game_state.mp_notice_color = (200, 200, 200)
    return True


def _h_mp_password_cancel(game_state, ui, screen, sound):
    game_state.mp_password_modal_active = False
    game_state.mp_password_input = ''
    game_state.mp_password_ime_text = ''
    game_state.mp_password_last_textinput_ts = 0
    try:
        from utils import stop_ime_input
        stop_ime_input()
    except Exception:
        pass
    return True


LOBBY_QUICK_PHRASES = ('大家好', '我准备好了', '开始吧', '小心一点', '我来治疗')


def _h_mp_quick_chat(action, game_state, ui, screen, sound):
    try:
        idx = int(action.replace('mp_quick_chat_', '', 1))
    except (TypeError, ValueError):
        return True
    if not (0 <= idx < len(LOBBY_QUICK_PHRASES)):
        return True
    if len(getattr(game_state, 'players', {}) or {}) <= 1:
        game_state.mp_notice_text = "等待其他玩家加入后可聊天"
        game_state.mp_notice_color = (255, 200, 120)
        return True
    result = _cmd(game_state, 'chat_send', text=LOBBY_QUICK_PHRASES[idx])
    if result is not None and not getattr(result, 'ok', True):
        game_state.mp_notice_text = getattr(result, 'message', '') or '发送失败'
        game_state.mp_notice_color = (255, 120, 120)
    game_state.chat_input_text = ''
    game_state.chat_input_active = False
    game_state.chat_ime_text = ''
    game_state.chat_ime_active = False
    try:
        from utils import stop_ime_input
        stop_ime_input()
    except Exception:
        pass
    return True


def _h_main_menu_tutorial(game_state, ui, screen, sound):
    game_state.tutorial_step = 0
    game_state.tutorial_from_state = 'main_menu'
    game_state.state = 'tutorial'
    return True


def _h_tutorial_skip(game_state, ui, screen, sound):
    from tutorial import mark_tutorial_completed
    mark_tutorial_completed()
    from_state = game_state.tutorial_from_state or 'main_menu'
    game_state.state = from_state
    return True


def _h_tutorial_prev(game_state, ui, screen, sound):
    if game_state.tutorial_step > 0:
        game_state.tutorial_step -= 1
    return True


def _h_tutorial_next(game_state, ui, screen, sound):
    from tutorial import get_total_steps, mark_tutorial_completed
    if game_state.tutorial_step >= get_total_steps() - 1:
        mark_tutorial_completed()
        from_state = game_state.tutorial_from_state or 'main_menu'
        game_state.state = from_state
    else:
        game_state.tutorial_step += 1
    return True


def _h_help_back(game_state, ui, screen, sound):
    prev = getattr(game_state, 'help_prev_state', 'main_menu')
    game_state.state = prev
    return True


def _h_help_section(action, game_state, ui, screen, sound):
    key = action.replace('help_section_', '')
    game_state.help_section = key
    return True


def _h_explore_explore(game_state, ui, screen, sound):
    if not game_state.battle_active and game_state.state == 'game':
        _cmd(game_state, 'explore')
    return True


def _h_explore_step(game_state, ui, screen, sound):
    if not game_state.battle_active and game_state.state == 'game':
        _cmd(game_state, 'explore_step')
    return True


def _h_explore_again(game_state, ui, screen, sound):
    """地区刷怪胜利后一键再来一场(不经过随机事件判定)。"""
    if not game_state.battle_active and game_state.state == 'game':
        _cmd(game_state, 'region_again')
    return True


def _h_explore_inventory(game_state, ui, screen, sound):
    if not game_state.battle_active and game_state.state == 'game':
        game_state.state = 'inventory'
        game_state.selected_item_index = 0
        game_state.inventory_page = 0
        game_state.inventory_bulk_confirm = None
    return True


def _h_explore_shop(game_state, ui, screen, sound):
    if not game_state.battle_active and game_state.state == 'game':
        _cmd(game_state, 'shop_open')
        game_state.state = 'shop'
        game_state.selected_shop_index = 0
        game_state.shop_page = 0
    return True


def _h_explore_equipment(game_state, ui, screen, sound):
    if not game_state.battle_active and game_state.state == 'game':
        game_state.active_menu = 'equipment'
        game_state.equip_notice_text = ''
    return True


def _h_explore_talent(game_state, ui, screen, sound):
    if not game_state.battle_active and game_state.state == 'game':
        game_state.active_menu = 'talent'
        game_state.talent_branch_index = 0
        game_state.talent_reset_confirm = False
    return True


def _h_explore_status(game_state, ui, screen, sound):
    if not game_state.battle_active and game_state.state == 'game':
        game_state.active_menu = 'player_status'
        game_state.relic_overview_open = False
        game_state.status_equip_scroll = 0
    return True


def _h_explore_save(game_state, ui, screen, sound):
    if not game_state.battle_active and game_state.state == 'game':
        game_state.active_menu = 'save_slot'
        game_state.selected_save_slot = 0
    return True


def _h_explore_load(game_state, ui, screen, sound):
    if not game_state.battle_active and game_state.state == 'game':
        game_state.active_menu = 'load_slot'
        game_state.selected_save_slot = 0
    return True


def _h_explore_achievement(game_state, ui, screen, sound):
    if game_state.state in ('game', 'pause_menu'):
        game_state.active_menu = 'achievement'
        game_state.achievement_scroll = 0
        game_state.ach_cat_tab = 0
        game_state.ach_rarity_tab = 0
        game_state.achievement_index = 0
    return True


def _h_explore_crafting(game_state, ui, screen, sound):
    if not game_state.battle_active and game_state.state == 'game':
        game_state.active_menu = 'crafting'
        game_state.crafting_category = 'all'
        game_state.selected_craft_index = 0
        game_state.crafting_scroll = 0
    return True


def _h_explore_bestiary(game_state, ui, screen, sound):
    if game_state.state == 'game':
        game_state.active_menu = 'bestiary'
        game_state.bestiary_tab = 'enemy'
        game_state.bestiary_scroll = 0
        game_state.bestiary_filter = 'recorded'
    return True


def _h_explore_rebirth(game_state, ui, screen, sound):
    if game_state.state == 'game':
        game_state.active_menu = 'rebirth'
    return True


def _h_explore_help(game_state, ui, screen, sound):
    if game_state.state == 'game':
        game_state.help_prev_state = game_state.state
        game_state.state = 'help'
    return True


def _h_explore_runes(game_state, ui, screen, sound):
    if not game_state.battle_active and game_state.state == 'game':
        game_state.active_menu = 'runes'
        game_state.rune_page = 0
        game_state.rune_notice_text = ''
    return True


def _h_close_runes(game_state, ui, screen, sound):
    game_state.active_menu = None
    return True


def _h_explore_map(game_state, ui, screen, sound):
    if not game_state.battle_active and game_state.state == 'game':
        from world_map import is_map_unlocked, MAP_UNLOCK_FLOOR
        if is_map_unlocked(game_state):
            game_state.active_menu = 'world_map'
            game_state.map_notice_text = ''
        else:
            game_state.add_log(f"到达第 {MAP_UNLOCK_FLOOR} 层后解锁世界地图", (255, 180, 80))
    return True


def _h_close_map(game_state, ui, screen, sound):
    game_state.active_menu = None
    return True


def _h_map_travel(action, game_state, ui, screen, sound):
    if game_state.active_menu != 'world_map':
        return False
    region_id = action[len('map_travel_'):]
    result = _cmd(game_state, 'map_travel', region_id=region_id)
    game_state.map_notice_text = result.message
    game_state.map_notice_color = result.color
    if result.ok:
        game_state.active_menu = None
    return True


def _h_map_open_exchange(game_state, ui, screen, sound):
    if game_state.active_menu != 'world_map':
        return False
    try:
        from world_map import get_active_region_id
        if get_active_region_id(game_state) == 'main':
            game_state.map_notice_text = '主塔没有地区兑换，请先前往地区'
            game_state.map_notice_color = (255, 180, 80)
            return True
    except Exception:
        pass
    game_state.active_menu = 'region_exchange'
    game_state.map_notice_text = ''
    return True


def _h_close_region_exchange(game_state, ui, screen, sound):
    if game_state.active_menu != 'region_exchange':
        return False
    game_state.active_menu = 'world_map'
    return True


def _h_region_exchange_offer(action, game_state, ui, screen, sound):
    if game_state.active_menu != 'region_exchange':
        return False
    try:
        idx = int(action.rsplit('_', 1)[-1])
    except (ValueError, IndexError, AttributeError):
        return False
    try:
        from world_map import get_active_region_id, get_region_exchange_offers
        rid = get_active_region_id(game_state)
        offers = get_region_exchange_offers(rid)
    except Exception:
        return False
    if idx < 0 or idx >= len(offers):
        return False
    result = _cmd(game_state, 'region_exchange', region_id=rid, offer_id=offers[idx]['id'])
    game_state.map_notice_text = result.message
    game_state.map_notice_color = result.color
    return True


def _set_rune_notice(game_state, result):
    game_state.rune_notice_text = result.message
    game_state.rune_notice_color = result.color
    if result.data.get('sound'):
        try:
            import sounds
            sounds.play(result.data['sound'])
        except Exception:
            pass


def _h_rune_equip(action, game_state, ui, screen, sound):
    if game_state.active_menu != 'runes':
        return False
    try:
        idx = int(action.rsplit('_', 1)[-1])
    except (ValueError, IndexError, AttributeError):
        return False
    _set_rune_notice(game_state, _cmd(game_state, 'rune_equip', index=idx))
    return True


def _h_rune_unequip(action, game_state, ui, screen, sound):
    if game_state.active_menu != 'runes':
        return False
    try:
        idx = int(action.rsplit('_', 1)[-1])
    except (ValueError, IndexError, AttributeError):
        return False
    _set_rune_notice(game_state, _cmd(game_state, 'rune_unequip', index=idx))
    return True


def _h_rune_reroll(action, game_state, ui, screen, sound):
    """重铸符文已解锁词条: rune_reroll_eq_{i} / rune_reroll_bag_{i}。"""
    if game_state.active_menu != 'runes':
        return False
    body = action[len('rune_reroll_'):] if action.startswith('rune_reroll_') else ''
    if body.startswith('eq_'):
        list_name = 'equipped_runes'
        idx_raw = body[len('eq_'):]
    elif body.startswith('bag_'):
        list_name = 'runes'
        idx_raw = body[len('bag_'):]
    else:
        return False
    try:
        idx = int(idx_raw)
    except ValueError:
        return False
    runes_list = getattr(game_state.player, list_name, None) or []
    if not (0 <= idx < len(runes_list)):
        return False
    result = _cmd(game_state, 'rune_reroll', list_name=list_name, index=idx)
    game_state.rune_notice_text = result.message
    game_state.rune_notice_color = result.color
    if result.data.get('sound'):
        try:
            import sounds
            sounds.play(result.data['sound'])
        except Exception:
            pass
    return True


def _h_rune_preset(action, game_state, ui, screen, sound):
    """符文预设保存/读取: rune_preset_save_0 / rune_preset_load_0 等。"""
    if game_state.active_menu != 'runes':
        return False
    parts = action.rsplit('_', 2)
    if len(parts) != 3:
        return False
    mode, idx_raw = parts[1], parts[2]
    try:
        idx = int(idx_raw)
    except ValueError:
        return False
    if mode not in ('save', 'load'):
        return False
    result = _cmd(game_state, 'rune_preset', mode=mode, index=idx)
    game_state.rune_notice_text = result.message
    game_state.rune_notice_color = result.color
    if result.data.get('sound'):
        try:
            import sounds
            sounds.play(result.data['sound'])
        except Exception:
            pass
    return True


def _h_rune_page(action, game_state, ui, screen, sound):
    direction = action.replace('rune_page_', '')
    page = getattr(game_state, 'rune_page', 0)
    if direction == 'prev':
        game_state.rune_page = max(0, page - 1)
    elif direction == 'next':
        game_state.rune_page = page + 1
    return True


def _h_rune_upgrade_bag(action, game_state, ui, screen, sound):
    if game_state.active_menu != 'runes':
        return False
    try:
        idx = int(action.rsplit('_', 1)[-1])
    except (ValueError, IndexError, AttributeError):
        return False
    _set_rune_notice(game_state, _cmd(game_state, 'rune_upgrade', index=idx, equipped=False))
    return True


def _h_rune_upgrade_eq(action, game_state, ui, screen, sound):
    if game_state.active_menu != 'runes':
        return False
    try:
        idx = int(action.rsplit('_', 1)[-1])
    except (ValueError, IndexError, AttributeError):
        return False
    _set_rune_notice(game_state, _cmd(game_state, 'rune_upgrade', index=idx, equipped=True))
    return True


def _h_rune_gift_open(action, game_state, ui, screen, sound):
    """符文背包卡片上的赠送按钮: rune_gift_bag_{idx}。"""
    if game_state.active_menu != 'runes':
        return False
    try:
        idx = int(action.rsplit('_', 1)[-1])
    except (ValueError, IndexError, AttributeError):
        return False
    if len(getattr(game_state, 'players', {}) or {}) <= 1:
        game_state.rune_notice_text = "单人游戏无需赠送符文"
        game_state.rune_notice_color = (255, 180, 80)
        return True
    runes_list = getattr(game_state.player, 'runes', None) or []
    if not (0 <= idx < len(runes_list)):
        return False
    targets = game_state.get_gift_targets()
    if not targets:
        game_state.rune_notice_text = "没有可赠送的队友"
        game_state.rune_notice_color = (255, 200, 100)
        return True
    game_state.rune_gift_pending_index = idx
    game_state.rune_gift_target_index = 0
    return True


def _h_rune_gift_select(action, game_state, ui, screen, sound):
    if game_state.active_menu != 'runes' or getattr(game_state, 'rune_gift_pending_index', -1) < 0:
        return False
    try:
        idx = int(action.rsplit('_', 1)[-1])
    except (ValueError, IndexError, AttributeError):
        return False
    targets = game_state.get_gift_targets()
    if 0 <= idx < len(targets):
        game_state.rune_gift_target_index = idx
    return True


def _h_rune_gift_confirm(game_state, ui, screen, sound):
    if game_state.active_menu != 'runes':
        return False
    pending = getattr(game_state, 'rune_gift_pending_index', -1)
    if pending < 0:
        return False
    targets = game_state.get_gift_targets()
    if not targets:
        game_state.rune_gift_pending_index = -1
        return True
    sel = max(0, min(int(getattr(game_state, 'rune_gift_target_index', 0) or 0), len(targets) - 1))
    target_id, _target = targets[sel]
    result = _cmd(game_state, 'gift_rune', index=pending, target_actor_id=target_id)
    _set_rune_notice(game_state, result)
    game_state.rune_gift_pending_index = -1
    return True


def _h_rune_gift_cancel(game_state, ui, screen, sound):
    if getattr(game_state, 'rune_gift_pending_index', -1) >= 0:
        game_state.rune_gift_pending_index = -1
    return True


def _h_rune_salvage(action, game_state, ui, screen, sound):
    if game_state.active_menu != 'runes':
        return False
    try:
        idx = int(action.rsplit('_', 1)[-1])
    except (ValueError, IndexError, AttributeError):
        return False
    _set_rune_notice(game_state, _cmd(game_state, 'rune_salvage', index=idx))
    return True


def _h_rune_synthesize(game_state, ui, screen, sound):
    if game_state.active_menu != 'runes':
        return False
    _set_rune_notice(game_state, _cmd(game_state, 'rune_synthesize'))
    return True


def _h_rune_merge_all(game_state, ui, screen, sound):
    if game_state.active_menu != 'runes':
        return False
    _set_rune_notice(game_state, _cmd(game_state, 'rune_merge_all'))
    return True


def _h_room_select(action, game_state, ui, screen, sound):
    idx = int(action.replace('room_select_', ''))
    _cmd(game_state, 'select_room', index=idx)
    return True


def _h_event_choice(action, game_state, ui, screen, sound):
    choice_idx = int(action.replace('event_choice_', ''))
    _cmd(game_state, 'event_choice', index=choice_idx)
    return True


def _h_event_result_close(game_state, ui, screen, sound):
    _cmd(game_state, 'event_result_close')
    return True


def _h_ach_cat(action, game_state, ui, screen, sound):
    try:
        ti = int(action.replace('ach_cat_', ''))
        game_state.ach_cat_tab = ti
        game_state.achievement_scroll = 0
        game_state.achievement_index = 0
    except Exception:
        pass
    return True


def _h_ach_rarity(action, game_state, ui, screen, sound):
    try:
        ti = int(action.replace('ach_rarity_', ''))
        game_state.ach_rarity_tab = ti
        game_state.achievement_scroll = 0
        game_state.achievement_index = 0
    except Exception:
        pass
    return True


def _h_ach_card(action, game_state, ui, screen, sound):
    try:
        ci = int(action.replace('ach_card_', ''))
        game_state.achievement_index = ci
        # 滚动定位
        from ui import ACH_CARD_H_FRAC, ACH_CARD_SEP_Y, ACH_COLS
        screen_h = screen.get_height()
        ch = int(screen_h * ACH_CARD_H_FRAC)
        row = ci // ACH_COLS
        target_top = row * (ch + ACH_CARD_SEP_Y)
        target_bottom = (row + 1) * (ch + ACH_CARD_SEP_Y)
        view_h = 3 * ch + 2 * ACH_CARD_SEP_Y
        if target_top < game_state.achievement_scroll:
            game_state.achievement_scroll = target_top
        elif target_bottom > game_state.achievement_scroll + view_h:
            game_state.achievement_scroll = max(0, target_bottom - view_h)
    except Exception:
        pass
    return True


def _h_craft_select(action, game_state, ui, screen, sound):
    craft_idx = int(action.replace('craft_select_', ''))
    game_state.selected_craft_index = craft_idx
    return True


def _h_craft_execute(game_state, ui, screen, sound):
    if game_state.active_menu != 'crafting':
        return False
    # 联机时服务端不知道客户端本地的分类/选中配方，必须随指令一起下发
    try:
        idx = int(getattr(game_state, 'selected_craft_index', 0) or 0)
    except (TypeError, ValueError):
        idx = 0
    _cmd(game_state, 'craft_execute',
         category=getattr(game_state, 'crafting_category', 'all') or 'all',
         index=idx)
    return True


def _h_craft_cat(action, game_state, ui, screen, sound):
    cat = action.replace('craft_cat_', '')
    game_state.crafting_category = cat
    game_state.selected_craft_index = 0
    return True


def _h_bestiary_tab(action, game_state, ui, screen, sound):
    tab = action.replace('bestiary_tab_', '')
    game_state.bestiary_tab = tab
    game_state.bestiary_scroll = 0
    return True


def _h_bestiary_filter_cycle(game_state, ui, screen, sound):
    """循环切换图鉴筛选: 已记录 -> 全部 -> 未记录。"""
    from bestiary import BESTIARY_FILTER_MODES
    cur = getattr(game_state, 'bestiary_filter', 'recorded')
    try:
        idx = BESTIARY_FILTER_MODES.index(cur)
    except ValueError:
        idx = 0
    game_state.bestiary_filter = BESTIARY_FILTER_MODES[(idx + 1) % len(BESTIARY_FILTER_MODES)]
    game_state.bestiary_scroll = 0
    return True


def _h_bestiary_region_cycle(game_state, ui, screen, sound):
    """循环切换图鉴地区筛选。"""
    from bestiary import BESTIARY_REGION_ORDER
    cur = getattr(game_state, 'bestiary_region', 'all')
    try:
        idx = BESTIARY_REGION_ORDER.index(cur)
    except ValueError:
        idx = 0
    game_state.bestiary_region = BESTIARY_REGION_ORDER[(idx + 1) % len(BESTIARY_REGION_ORDER)]
    game_state.bestiary_scroll = 0
    return True


def _h_close_crafting(game_state, ui, screen, sound):
    game_state.active_menu = None
    return True


def _h_close_bestiary(game_state, ui, screen, sound):
    game_state.active_menu = None
    return True


def _h_close_room_select(game_state, ui, screen, sound):
    game_state.active_menu = None
    return True


def _h_close_talent(game_state, ui, screen, sound):
    game_state.active_menu = None
    return True


# ===== 技能管理界面 =====

def _h_explore_skills(game_state, ui, screen, sound):
    if not game_state.battle_active and game_state.state == 'game':
        game_state.active_menu = 'skill_manage'
        game_state.skill_notice_text = ''
        game_state.skill_reset_confirm = False
    return True


# ===== 职业进阶界面 =====

def _h_explore_class_advance(game_state, ui, screen, sound):
    if not game_state.battle_active and game_state.state == 'game':
        game_state.active_menu = 'class_advance'
        game_state.class_notice_text = ''
        game_state.class_advance_confirm = False
    return True


def _h_close_class_advance(game_state, ui, screen, sound):
    game_state.active_menu = None
    game_state.class_advance_confirm = False
    return True


def _h_class_advance_confirm(game_state, ui, screen, sound):
    """职业进阶按钮：首次点击进入确认态，再次点击执行进阶。"""
    if game_state.active_menu != 'class_advance':
        return False
    if getattr(game_state, 'player', None) is None:
        return True
    result = _cmd(game_state, 'class_advance')
    game_state.class_notice_text = result.message
    game_state.class_notice_color = result.color
    if result.data.get('sound'):
        try:
            import sounds
            sounds.play(result.data['sound'])
        except Exception:
            pass
    return True


def _h_close_skill_manage(game_state, ui, screen, sound):
    game_state.active_menu = None
    game_state.skill_reset_confirm = False
    return True


def _h_skill_upgrade(action, game_state, ui, screen, sound):
    """技能管理界面点击升级: skill_manage_upgrade_{技能序号}"""
    if game_state.active_menu != 'skill_manage':
        return False
    game_state.skill_reset_confirm = False
    try:
        idx = int(action.rsplit('_', 1)[-1])
    except (ValueError, AttributeError):
        return False
    result = _cmd(game_state, 'skill_upgrade', skill_index=idx)
    game_state.skill_notice_text = result.message
    game_state.skill_notice_color = result.color
    return True


def _h_skill_awaken(action, game_state, ui, screen, sound):
    """技能觉醒选择: skill_awaken_{技能序号}_{power|swift}"""
    if game_state.active_menu != 'skill_manage':
        return False
    game_state.skill_reset_confirm = False
    try:
        parts = action.split('_')
        idx = int(parts[2])
        choice = parts[3]
    except (ValueError, IndexError, AttributeError):
        return False
    result = _cmd(game_state, 'skill_awaken', skill_index=idx, choice=choice)
    game_state.skill_notice_text = result.message
    game_state.skill_notice_color = result.color
    return True


# ===== 村庄/据点系统 =====

def _h_explore_village(game_state, ui, screen, sound):
    if not game_state.battle_active and game_state.state == 'game':
        game_state.active_menu = 'village'
        game_state.in_village = True
        game_state.village_notice_text = ''
        game_state.village_inv_page = 0
        game_state.village_storage_page = 0
        game_state.ensure_village_quest()
    return True


def _h_close_village(game_state, ui, screen, sound):
    game_state.active_menu = None
    game_state.in_village = False
    game_state.village_notice_text = ''
    return True


def _h_village_rest(game_state, ui, screen, sound):
    if game_state.active_menu != 'village':
        return False
    if game_state.player is None:
        return True
    result = _cmd(game_state, 'village_rest')
    game_state.village_notice_text = result.message
    game_state.village_notice_color = result.color
    return True


def _h_village_claim_quest(game_state, ui, screen, sound):
    if game_state.active_menu != 'village':
        return False
    result = _cmd(game_state, 'village_claim_quest')
    game_state.village_notice_text = result.message
    game_state.village_notice_color = result.color
    return True


def _h_village_open_storage(game_state, ui, screen, sound):
    if game_state.active_menu != 'village':
        return False
    game_state.active_menu = 'village_storage'
    game_state.in_village = True
    game_state.village_notice_text = ''
    game_state.village_inv_page = 0
    game_state.village_storage_page = 0
    return True


def _h_close_village_storage(game_state, ui, screen, sound):
    if game_state.active_menu != 'village_storage':
        return False
    game_state.active_menu = 'village'
    game_state.in_village = True
    game_state.village_notice_text = ''
    return True


def _h_village_store(action, game_state, ui, screen, sound):
    """背包物品存入仓库: village_store_{背包索引}"""
    if game_state.active_menu != 'village_storage':
        return False
    try:
        idx = int(action.rsplit('_', 1)[-1])
    except (ValueError, AttributeError):
        return False
    result = _cmd(game_state, 'village_store_item', index=idx)
    if result.code == 'invalid_index':
        return False
    game_state.village_notice_text = result.message
    game_state.village_notice_color = result.color
    return True


def _h_village_take(action, game_state, ui, screen, sound):
    """仓库物品取出到背包: village_take_{仓库索引}"""
    if game_state.active_menu != 'village_storage':
        return False
    try:
        idx = int(action.rsplit('_', 1)[-1])
    except (ValueError, AttributeError):
        return False
    result = _cmd(game_state, 'village_take_item', index=idx)
    if result.code == 'invalid_index':
        return False
    game_state.village_notice_text = result.message
    game_state.village_notice_color = result.color
    return True


def _h_village_page(action, game_state, ui, screen, sound):
    """仓库翻页: village_inv_page_prev/next, village_storage_page_prev/next"""
    if game_state.active_menu != 'village_storage':
        return False
    if action.startswith('village_inv_page_'):
        attr = 'village_inv_page'
        direction = -1 if action.endswith('prev') else 1
    elif action.startswith('village_storage_page_'):
        attr = 'village_storage_page'
        direction = -1 if action.endswith('prev') else 1
    else:
        return False
    page = int(getattr(game_state, attr, 0) or 0) + direction
    setattr(game_state, attr, max(0, page))
    return True


def _h_village_goto_shop(game_state, ui, screen, sound):
    if game_state.active_menu != 'village':
        return False
    game_state.in_village = False
    game_state.active_menu = None
    _cmd(game_state, 'shop_open')
    game_state.state = 'shop'
    game_state.selected_shop_index = 0
    game_state.shop_page = 0
    return True


def _h_village_goto_crafting(game_state, ui, screen, sound):
    if game_state.active_menu != 'village':
        return False
    game_state.in_village = False
    game_state.active_menu = 'crafting'
    game_state.crafting_category = 'all'
    game_state.selected_craft_index = 0
    game_state.crafting_scroll = 0
    return True


# ===== 星轨先知 NPC 对话 / 星辉占卜 =====

def _h_npc_open_dialogue(game_state, ui, screen, sound):
    if not game_state.battle_active and game_state.state == 'game':
        game_state.npc_dialogue_target = 'astral_seer'
        game_state.active_menu = 'npc_dialogue'
        game_state.in_village = True
        _cmd(game_state, 'npc_reset_dialogue')
    return True


def _h_npc_open_dialogue_target(action, game_state, ui, screen, sound):
    """打开指定 NPC 对话: npc_open_dialogue_{npc_id}"""
    from village_npcs import NPC_DATA
    target = action[len('npc_open_dialogue_'):]
    if target not in NPC_DATA:
        return False
    if not game_state.battle_active and game_state.state == 'game':
        game_state.npc_dialogue_target = target
        game_state.active_menu = 'npc_dialogue'
        game_state.in_village = True
        _cmd(game_state, 'npc_reset_dialogue')
    return True


def _h_npc_service(action, game_state, ui, screen, sound):
    """炼金师/酒馆/支线奖励服务按钮。"""
    if game_state.active_menu != 'npc_dialogue':
        return False
    result = _cmd(game_state, action)
    if result.data.get('sound'):
        try:
            import sounds
            sounds.play(result.data['sound'])
        except Exception:
            pass
    return True


def _h_npc_goto_crafting(game_state, ui, screen, sound):
    if game_state.active_menu != 'npc_dialogue':
        return False
    game_state.in_village = False
    game_state.active_menu = 'crafting'
    game_state.crafting_category = 'all'
    game_state.selected_craft_index = 0
    game_state.crafting_scroll = 0
    return True


def _h_story_continue(game_state, ui, screen, sound):
    if game_state.active_menu != 'story':
        return False
    try:
        _cmd(game_state, 'story_continue')
    except Exception:
        pass
    # 联机客机: 剧情弹窗属于本地界面, 权威端不会替本地关闭;
    # 若命令执行后弹窗仍在(客机/网络异常/权威端拒绝), 兜底在本地关闭, 避免卡死在剧情界面
    if getattr(game_state, 'active_menu', None) == 'story':
        game_state.finish_story()
    return True


def _h_open_ending_gallery(game_state, ui, screen, sound):
    if game_state.battle_active or game_state.state != 'game':
        return False
    game_state.active_menu = 'ending_gallery'
    game_state.in_village = True
    return True


def _h_close_ending_gallery(game_state, ui, screen, sound):
    if game_state.active_menu != 'ending_gallery':
        return False
    game_state.active_menu = 'village'
    game_state.in_village = True
    return True


def _h_close_npc_dialogue(game_state, ui, screen, sound):
    game_state.active_menu = 'village'
    game_state.in_village = True
    _cmd(game_state, 'npc_reset_dialogue')
    return True


def _h_npc_talk_prophecy(game_state, ui, screen, sound):
    if game_state.active_menu != 'npc_dialogue':
        return False
    _cmd(game_state, 'npc_talk_prophecy')
    return True


def _h_npc_open_divination(game_state, ui, screen, sound):
    if game_state.active_menu != 'npc_dialogue':
        return False
    if game_state.player is None:
        return True
    _cmd(game_state, 'npc_open_divination')
    return True


def _h_npc_pick_card(action, game_state, ui, screen, sound):
    """选择一张星牌: npc_pick_{0..2}"""
    if game_state.active_menu != 'npc_dialogue':
        return False
    if getattr(game_state, 'npc_dialogue_stage', '') != 'divination':
        return False
    try:
        idx = int(action.rsplit('_', 1)[-1])
    except (ValueError, AttributeError):
        return False
    cards = list(getattr(game_state, 'npc_divination_cards', None) or [])
    if idx < 0 or idx >= len(cards):
        return True
    result = _cmd(game_state, 'npc_pick_card', index=idx)
    if result.data.get('sound'):
        try:
            import sounds
            sounds.play(result.data['sound'])
        except Exception:
            pass
    return True


def _h_npc_back_greeting(game_state, ui, screen, sound):
    if game_state.active_menu != 'npc_dialogue':
        return False
    _cmd(game_state, 'npc_back_greeting')
    return True


def _h_village_goto_runes(game_state, ui, screen, sound):
    if game_state.active_menu != 'village':
        return False
    game_state.in_village = False
    game_state.active_menu = 'runes'
    game_state.rune_page = 0
    game_state.rune_notice_text = ''
    return True


def _h_skill_reset(game_state, ui, screen, sound):
    """技能洗点(二次确认, 金币费用与界面一致)"""
    if game_state.active_menu != 'skill_manage':
        return False
    result = _cmd(game_state, 'skill_reset')
    game_state.skill_notice_text = result.message
    game_state.skill_notice_color = result.color
    return True


def _h_talent_learn(action, game_state, ui, screen, sound):
    """鼠标点击天赋卡学习: talent_learn_{系序号}_{天赋序号}"""
    try:
        parts = action.split('_')
        bi, ti = int(parts[2]), int(parts[3])
    except (ValueError, IndexError, AttributeError):
        return False
    if game_state.active_menu != 'talent':
        return False
    result = _cmd(game_state, 'talent_learn', branch_index=bi, talent_index=ti)
    if result.code in ('invalid_branch', 'invalid_talent'):
        return False
    return True


def _h_talent_branch(action, game_state, ui, screen, sound):
    """鼠标点击系标题切换天赋系: talent_branch_{系序号}"""
    try:
        bi = int(action.rsplit('_', 1)[-1])
    except ValueError:
        return False
    from talents import TALENT_TREES
    if 0 <= bi < len(TALENT_TREES):
        game_state.talent_branch_index = bi
    return True


def _h_talent_reset(game_state, ui, screen, sound):
    """鼠标点击重置天赋（与键盘 R 同规则、同费用）"""
    if game_state.active_menu != 'talent':
        return False
    _cmd(game_state, 'talent_reset')
    return True


def _h_close_rebirth(game_state, ui, screen, sound):
    game_state.active_menu = None
    return True


def _h_slot_select(action, game_state, ui, screen, sound):
    slot_raw = action.replace('slot_select_', '')
    game_state.selected_save_slot = int(slot_raw)
    return True


def _sync_multiplayer_after_load(game_state):
    """房主读取联机存档后同步服务端与客户端快照。"""
    server = getattr(game_state, 'mp_server', None)
    if server is None:
        return
    try:
        if hasattr(server, 'sync_after_multiplayer_load'):
            server.sync_after_multiplayer_load()
        elif hasattr(server, 'broadcast_state'):
            server.broadcast_state()
    except Exception:
        pass


def _h_slot_save(action, game_state, ui, screen, sound):
    if game_state.state not in ('game', 'pause_menu'):
        return False
    slot_raw = action.replace('slot_save_', '')
    if is_in_multiplayer(game_state):
        if _is_dedicated_owner(game_state):
            if slot_raw == 'auto':
                game_state.add_log("[联机存档] 联机模式仅支持手动槽位存档", (255, 180, 80))
                return True
            try:
                slot_idx = int(slot_raw)
            except (TypeError, ValueError):
                return True
            if not (0 <= slot_idx < 3):
                return True
            result = _cmd(game_state, 'mp_save', slot=slot_idx)
            ok = result is not None and getattr(result, 'ok', False)
            msg = getattr(result, 'message', '') if result is not None else ''
            if ok:
                game_state.add_save_notification("联机存档成功", (100, 255, 150))
                game_state.add_log(f"[联机存档] 已保存全队进度到联机槽位{slot_idx+1}", (100, 255, 150))
            else:
                game_state.add_save_notification("联机存档失败", (255, 120, 120))
                game_state.add_log(f"[联机存档] {msg or '保存失败'}", (255, 120, 120))
            return True
        if getattr(game_state, 'multiplayer_role', None) != 'host':
            game_state.add_save_notification("仅房主可存档", (255, 180, 80))
            game_state.add_log("[联机存档] 仅房主可以保存联机存档", (255, 180, 80))
            return True
        if getattr(game_state, 'battle_active', False):
            game_state.add_save_notification("战斗中无法存档", (255, 180, 80))
            game_state.add_log("[联机存档] 战斗中无法保存联机存档，请先结束战斗", (255, 180, 80))
            return True
        if slot_raw == 'auto':
            game_state.add_log("[联机存档] 联机模式仅支持手动槽位存档", (255, 180, 80))
            return True
        try:
            slot_idx = int(slot_raw)
        except (TypeError, ValueError):
            return True
        if not (0 <= slot_idx < 3):
            return True
        try:
            import save_manager
            ok, msg = save_manager.save_mp_game(game_state, slot_idx)
            if ok:
                game_state.add_save_notification("联机存档成功", (100, 255, 150))
                game_state.add_log(f"[联机存档] 已保存全队进度到联机槽位{slot_idx+1}", (100, 255, 150))
            else:
                game_state.add_save_notification("联机存档失败", (255, 120, 120))
                game_state.add_log(f"[联机存档] 保存失败: {msg}", (255, 120, 120))
        except Exception as e:
            game_state.add_log(f"[联机存档] 保存错误: {e}", (255, 120, 120))
        return True
    slot_idx = 'auto' if slot_raw == 'auto' else int(slot_raw)
    try:
        import save_manager
        ok, msg = save_manager.save_game(game_state, slot_idx)
        if ok:
            game_state.add_save_notification("保存成功", (100, 255, 150))
            game_state.add_log(f"[存档] 已保存到 {'自动存档' if slot_idx == 'auto' else f'槽位{slot_idx+1}'}", (100, 255, 150))
        else:
            game_state.add_save_notification("保存失败", (255, 120, 120))
            game_state.add_log(f"[存档] 保存失败: {msg}", (255, 120, 120))
    except Exception as e:
        game_state.add_log(f"存档错误: {e}", (255, 120, 120))
    return True


def _h_slot_load(action, game_state, ui, screen, sound):
    if game_state.state not in ('game', 'pause_menu', 'multiplayer_lobby'):
        return False
    slot_raw = action.replace('slot_load_', '')
    if is_in_multiplayer(game_state):
        if _is_dedicated_owner(game_state):
            if slot_raw == 'auto':
                game_state.add_log("[联机读档] 联机模式仅支持手动槽位读档", (255, 180, 80))
                return True
            try:
                slot_idx = int(slot_raw)
            except (TypeError, ValueError):
                return True
            if not (0 <= slot_idx < 3):
                return True
            result = _cmd(game_state, 'mp_load', slot=slot_idx)
            ok = result is not None and getattr(result, 'ok', False)
            msg = getattr(result, 'message', '') if result is not None else ''
            if ok:
                game_state.active_menu = None
                game_state.previous_state = None
                # 快照可能先于命令结果到达并因本地读档界面而保留旧状态，这里主动切回游戏
                if getattr(game_state, 'state', None) in ('multiplayer_lobby', 'pause_menu', 'load_slot'):
                    game_state.state = 'game'
                game_state.add_save_notification("联机读取成功", (100, 200, 255))
                game_state.add_log(f"[联机读档] {msg or f'已读取联机槽位{slot_idx+1}'}", (100, 200, 255))
            else:
                game_state.add_save_notification("联机读取失败", (255, 120, 120))
                game_state.add_log(f"[联机读档] {msg or '读取失败'}", (255, 120, 120))
            return True
        if getattr(game_state, 'multiplayer_role', None) != 'host':
            game_state.add_save_notification("仅房主可读档", (255, 180, 80))
            game_state.add_log("[联机读档] 仅房主可以读取联机存档", (255, 180, 80))
            return True
        if slot_raw == 'auto':
            game_state.add_log("[联机读档] 联机模式仅支持手动槽位读档", (255, 180, 80))
            return True
        try:
            slot_idx = int(slot_raw)
        except (TypeError, ValueError):
            return True
        if not (0 <= slot_idx < 3):
            return True
        try:
            import save_manager
            ok, msg = save_manager.load_mp_game(game_state, slot_idx)
            if ok:
                game_state.active_menu = None
                game_state.previous_state = None
                _sync_multiplayer_after_load(game_state)
                game_state.add_save_notification("联机读取成功", (100, 200, 255))
                game_state.add_log(f"[联机读档] 已读取联机槽位{slot_idx+1}并同步全队", (100, 200, 255))
            else:
                game_state.add_save_notification("联机读取失败", (255, 120, 120))
                game_state.add_log(f"[联机读档] 读取失败: {msg}", (255, 120, 120))
        except Exception as e:
            game_state.add_log(f"[联机读档] 读取错误: {e}", (255, 120, 120))
        return True
    slot_idx = 'auto' if slot_raw == 'auto' else int(slot_raw)
    try:
        import save_manager
        ok, msg = save_manager.load_game(game_state, slot_idx)
        if ok:
            game_state.add_save_notification("读取成功", (100, 200, 255))
            game_state.add_log(f"[读档] 已读取 {'自动存档' if slot_idx == 'auto' else f'槽位{slot_idx+1}'}", (100, 200, 255))
        else:
            game_state.add_save_notification("读取失败", (255, 120, 120))
            game_state.add_log(f"[读档] 读取失败: {msg}", (255, 120, 120))
    except Exception as e:
        game_state.add_log(f"读档错误: {e}", (255, 120, 120))
    return True


def _h_mp_load_open(game_state, ui, screen, sound):
    """联机大厅房主打开联机读档界面。"""
    if game_state.state != 'multiplayer_lobby':
        return False
    if getattr(game_state, 'multiplayer_role', None) != 'host' and not _is_dedicated_owner(game_state):
        game_state.mp_notice_text = "仅房主可以读取联机存档"
        game_state.mp_notice_color = (255, 180, 80)
        return True
    game_state.active_menu = 'load_slot'
    game_state.selected_save_slot = 0
    return True


def _h_close_save_slot(game_state, ui, screen, sound):
    game_state.active_menu = None
    if game_state.state == 'multiplayer_lobby':
        return True
    if getattr(game_state, 'previous_state', None) == 'pause_menu':
        game_state.state = 'pause_menu'
        game_state.previous_state = None
    return True


def _h_close_load_slot(game_state, ui, screen, sound):
    game_state.active_menu = None
    if game_state.state == 'multiplayer_lobby':
        return True
    if getattr(game_state, 'previous_state', None) == 'pause_menu':
        game_state.state = 'pause_menu'
        game_state.previous_state = None
    return True


def _h_close_achievement(game_state, ui, screen, sound):
    game_state.active_menu = None
    if getattr(game_state, 'previous_state', None) == 'pause_menu':
        game_state.state = 'pause_menu'
        game_state.previous_state = None
    return True


def _h_close_player_status(game_state, ui, screen, sound):
    game_state.relic_overview_open = False
    game_state.active_menu = None
    if getattr(game_state, 'previous_state', None) == 'pause_menu':
        game_state.state = 'pause_menu'
        game_state.previous_state = None
    return True


def _h_open_relic_overview(game_state, ui, screen, sound):
    if game_state.active_menu == 'player_status':
        game_state.relic_overview_open = True
    return True


def _h_close_relic_overview(game_state, ui, screen, sound):
    game_state.relic_overview_open = False
    return True


def _h_toggle_relic_overview(game_state, ui, screen, sound):
    if game_state.active_menu == 'player_status':
        game_state.relic_overview_open = not getattr(game_state, 'relic_overview_open', False)
    return True


def _h_close_player_list(game_state, ui, screen, sound):
    game_state.active_menu = None
    if getattr(game_state, 'previous_state', None) == 'pause_menu':
        game_state.state = 'pause_menu'
        game_state.previous_state = None
    return True


def _h_toggle_status_detail(game_state, ui, screen, sound):
    game_state.status_detail_view = not getattr(game_state, 'status_detail_view', False)
    return True


def _h_close_equipment(game_state, ui, screen, sound):
    game_state.active_menu = None
    return True


def _h_equip_auto_best(game_state, ui, screen, sound):
    if game_state.active_menu != 'equipment':
        return False
    result = _cmd(game_state, 'equip_auto_best')
    game_state.equip_notice_text = result.message
    game_state.equip_notice_color = result.color
    return True


def _h_equip_reforge(game_state, ui, screen, sound):
    """重铸装备确认框内装备的全部词条(已装备时对称更新属性)。"""
    if game_state.active_menu != 'equipment':
        return False
    slot = getattr(game_state, 'equip_confirm_dialog', None)
    if not slot:
        return False
    if not game_state.player.equipped_items.get(slot):
        return False
    result = _cmd(game_state, 'equip_reforge', slot=slot)
    game_state.equip_notice_text = result.message
    game_state.equip_notice_color = result.color
    if result.data.get('sound'):
        try:
            import sounds
            sounds.play(result.data['sound'])
        except Exception:
            pass
    return True


def _h_equip_preset(action, game_state, ui, screen, sound):
    """装备预设保存/读取: equip_preset_save_0 / equip_preset_load_0 等。"""
    if game_state.active_menu != 'equipment':
        return False
    parts = action.rsplit('_', 2)
    if len(parts) != 3:
        return False
    mode, idx_raw = parts[1], parts[2]
    try:
        idx = int(idx_raw)
    except ValueError:
        return False
    if mode not in ('save', 'load'):
        return False
    result = _cmd(game_state, 'equip_preset', mode=mode, index=idx)
    game_state.equip_notice_text = result.message
    game_state.equip_notice_color = result.color
    if result.data.get('sound'):
        try:
            import sounds
            sounds.play(result.data['sound'])
        except Exception:
            pass
    return True


def _h_loadout_preset(action, game_state, ui, screen, sound):
    """整套配装预设保存/读取: loadout_preset_save_0 / loadout_preset_load_0 等。"""
    if game_state.active_menu != 'equipment':
        return False
    parts = action.rsplit('_', 2)
    if len(parts) != 3:
        return False
    mode, idx_raw = parts[1], parts[2]
    try:
        idx = int(idx_raw)
    except ValueError:
        return False
    if mode not in ('save', 'load'):
        return False
    result = _cmd(game_state, 'loadout_preset', mode=mode, index=idx)
    game_state.equip_notice_text = result.message
    game_state.equip_notice_color = result.color
    if result.data.get('sound'):
        try:
            import sounds
            sounds.play(result.data['sound'])
        except Exception:
            pass
    return True


def _h_equip_unequip(action, game_state, ui, screen, sound):
    slot_name = action.replace('equip_unequip_', '')
    game_state.equip_confirm_dialog = slot_name
    return True


def _h_equip_select(action, game_state, ui, screen, sound):
    slot_name = action.replace('equip_select_', '')
    game_state.selected_equip_slot = slot_name
    return True


def _h_confirm_unequip(game_state, ui, screen, sound):
    if game_state.equip_confirm_dialog:
        _cmd(game_state, 'inventory_unequip', slot=game_state.equip_confirm_dialog)
        game_state.equip_confirm_dialog = None
    return True


def _h_cancel_unequip(game_state, ui, screen, sound):
    game_state.equip_confirm_dialog = None
    return True


def _h_class_select(action, game_state, ui, screen, sound):
    char_class = action.replace('class_select_', '')
    game_state.selected_class = list(character.CLASSES.keys()).index(char_class)
    game_state.select_class(game_state.selected_class)
    from multiplayer_session import handle_class_selected
    handle_class_selected(game_state, char_class)
    return True


def finish_battle_inventory_action(game_state):
    """战斗内使用物品/更换装备后返回战斗并消耗一个回合。"""
    from combat import CombatSystem
    game_state.state = 'game'
    game_state.active_menu = 'action'
    game_state.selected_item_index = -1
    result = CombatSystem.perform_item_action(game_state)
    loop = getattr(game_state, '_combat_loop', None)
    if loop is not None:
        loop._on_turn_result(result)
    elif game_state.battle_active and not game_state.game_over:
        game_state.active_menu = 'action'
    return result


def _inv_sel_kwargs(game_state, **extra):
    """背包指令携带当前筛选/排序条件，保证客机与主机索引一致。"""
    kwargs = {
        'index': getattr(game_state, 'selected_item_index', -1),
        'filter': getattr(game_state, 'inventory_filter', 'all'),
        'sort': getattr(game_state, 'inventory_sort', 'default'),
    }
    kwargs.update(extra)
    return kwargs


def _h_inventory_use(game_state, ui, screen, sound):
    if game_state.state != 'inventory':
        return False
    result = _cmd(game_state, 'inventory_use', **_inv_sel_kwargs(game_state))
    _notify_battle_item_result(game_state, result)
    return True


def _h_inventory_equip(game_state, ui, screen, sound):
    if game_state.state != 'inventory':
        return False
    result = _cmd(game_state, 'inventory_equip', **_inv_sel_kwargs(game_state))
    # 背包界面不显示战斗日志，把装备结果/失败原因直接提示在界面上
    message = getattr(result, 'message', '') or ''
    if getattr(result, 'ok', False):
        game_state.equip_notice_text = message or '装备成功'
        game_state.equip_notice_color = (100, 220, 255)
    else:
        game_state.equip_notice_text = message or '装备失败'
        game_state.equip_notice_color = (255, 120, 120)
    _notify_battle_item_result(game_state, result)
    return True


def dismantle_inventory_selection(game_state):
    """分解背包中选中的非神品装备为神铸精粹。"""
    if game_state.state != 'inventory':
        return False
    result = _cmd(game_state, 'inventory_dismantle', **_inv_sel_kwargs(game_state))
    if result.data.get('sound'):
        try:
            import sounds
            sounds.play(result.data['sound'])
        except Exception:
            pass
    return True


def _h_inventory_dismantle(game_state, ui, screen, sound):
    return dismantle_inventory_selection(game_state)


def _h_inventory_discard(game_state, ui, screen, sound):
    if game_state.state != 'inventory':
        return False
    _cmd(game_state, 'inventory_discard', **_inv_sel_kwargs(game_state))
    return True


def _h_inventory_sell(game_state, ui, screen, sound):
    if game_state.state != 'inventory':
        return False
    result = _cmd(game_state, 'inventory_sell', **_inv_sel_kwargs(game_state))
    if result.data.get('sound'):
        try:
            import sounds
            sounds.play(result.data['sound'])
        except Exception:
            pass
    return True


def _h_chat_open(game_state, ui, screen, sound):
    """打开联机聊天输入框（游戏内探索/战斗操作栏，或联机大厅）。"""
    if game_state.state == 'multiplayer_lobby':
        role = getattr(game_state, 'multiplayer_role', None)
        if role not in ('host', 'client'):
            return False
        if len(getattr(game_state, 'players', {}) or {}) <= 1:
            game_state.mp_notice_text = "等待其他玩家加入后可聊天"
            game_state.mp_notice_color = (255, 200, 120)
            return True
        game_state.mp_password_modal_active = False
        game_state.chat_input_active = True
        game_state.chat_input_text = ''
        game_state.chat_ime_text = ''
        game_state.chat_ime_active = False
        game_state.chat_last_textinput_ts = 0
        try:
            from utils import start_ime_input
            start_ime_input()
        except Exception:
            pass
        return True
    if len(getattr(game_state, 'players', {}) or {}) <= 1:
        game_state.add_log("单人游戏无需聊天", (255, 180, 80))
        return True
    if game_state.state != 'game':
        return False
    if getattr(game_state, 'active_menu', None) not in (None, 'action'):
        return False
    game_state.chat_input_active = True
    game_state.chat_input_text = ''
    game_state.chat_ime_text = ''
    game_state.chat_ime_active = False
    game_state.chat_last_textinput_ts = 0
    try:
        from utils import start_ime_input
        start_ime_input()
    except Exception:
        pass
    return True


def _h_chat_send(game_state, ui, screen, sound):
    if not getattr(game_state, 'chat_input_active', False):
        return False
    text = (getattr(game_state, 'chat_input_text', '') or '').strip()
    if text:
        _cmd(game_state, 'chat_send', text=text)
    game_state.chat_input_text = ''
    game_state.chat_input_active = False
    game_state.chat_ime_text = ''
    game_state.chat_ime_active = False
    try:
        from utils import stop_ime_input
        stop_ime_input()
    except Exception:
        pass
    return True


def _h_chat_cancel(game_state, ui, screen, sound):
    if not getattr(game_state, 'chat_input_active', False):
        return False
    game_state.chat_input_text = ''
    game_state.chat_input_active = False
    game_state.chat_ime_text = ''
    game_state.chat_ime_active = False
    try:
        from utils import stop_ime_input
        stop_ime_input()
    except Exception:
        pass
    return True


def _h_inventory_gift_open(game_state, ui, screen, sound):
    """打开装备赠送目标选择框（仅联机且选中装备时可用）。"""
    if game_state.state != 'inventory':
        return False
    if len(getattr(game_state, 'players', {}) or {}) <= 1:
        game_state.add_log("单人游戏无需赠送装备", (255, 180, 80))
        return True
    display = game_state.get_display_inventory()
    idx = getattr(game_state, 'selected_item_index', -1)
    if idx < 0 or idx >= len(display) or display[idx].get('type') != 'equipment':
        game_state.add_log("请先选择一件装备", (255, 200, 100))
        return True
    targets = game_state.get_gift_targets()
    if not targets:
        game_state.add_log("没有可赠送的队友", (255, 200, 100))
        return True
    game_state.gift_pending_index = idx
    game_state.gift_target_index = 0
    game_state.active_menu = 'gift_target'
    return True


def _h_gift_target_select(action, game_state, ui, screen, sound):
    if game_state.state != 'inventory' or game_state.active_menu != 'gift_target':
        return False
    try:
        idx = int(action.rsplit('_', 1)[-1])
    except (ValueError, IndexError, AttributeError):
        return False
    targets = game_state.get_gift_targets()
    if 0 <= idx < len(targets):
        game_state.gift_target_index = idx
    return True


def _h_gift_target_confirm(game_state, ui, screen, sound):
    if game_state.state != 'inventory' or game_state.active_menu != 'gift_target':
        return False
    targets = game_state.get_gift_targets()
    if not targets:
        game_state.active_menu = None
        game_state.gift_pending_index = -1
        return True
    idx = max(0, min(int(getattr(game_state, 'gift_target_index', 0) or 0), len(targets) - 1))
    target_id, _target = targets[idx]
    result = _cmd(game_state, 'gift_item',
                  index=game_state.gift_pending_index,
                  filter=getattr(game_state, 'inventory_filter', 'all'),
                  sort=getattr(game_state, 'inventory_sort', 'default'),
                  target_actor_id=target_id)
    if result.data.get('sound'):
        try:
            import sounds
            sounds.play(result.data['sound'])
        except Exception:
            pass
    game_state.active_menu = None
    game_state.gift_pending_index = -1
    if result.ok:
        game_state.selected_item_index = -1
    return True


def _h_gift_target_cancel(game_state, ui, screen, sound):
    if game_state.state == 'inventory' and game_state.active_menu == 'gift_target':
        game_state.active_menu = None
        game_state.gift_pending_index = -1
    return True


def _h_player_list_select(action, game_state, ui, screen, sound):
    """玩家列表: 点击队友行设为赠送金币目标。"""
    if game_state.active_menu != 'player_list':
        return False
    target_id = action.replace('player_list_select_', '')
    game_state.gift_target_actor_id = target_id
    return True


def _h_gift_target_pick(action, game_state, ui, screen, sound):
    """玩家列表: 数字键选择赠送金币目标。"""
    if game_state.active_menu != 'player_list':
        return False
    try:
        idx = int(action.rsplit('_', 1)[-1])
    except (ValueError, IndexError, AttributeError):
        return False
    targets = game_state.get_gift_targets()
    if 0 <= idx < len(targets):
        game_state.gift_target_actor_id = targets[idx][0]
    return True


def _h_gift_gold_dec(game_state, ui, screen, sound):
    if game_state.active_menu != 'player_list':
        return False
    gold = int(getattr(game_state.player, 'gold', 0) or 0)
    cur = int(getattr(game_state, 'gift_gold_amount', 100) or 100)
    max_amt = max(100, gold)
    game_state.gift_gold_amount = max(100, min(cur, max_amt) - 100)
    return True


def _h_gift_gold_inc(game_state, ui, screen, sound):
    if game_state.active_menu != 'player_list':
        return False
    gold = int(getattr(game_state.player, 'gold', 0) or 0)
    cur = int(getattr(game_state, 'gift_gold_amount', 100) or 100)
    max_amt = max(100, gold)
    game_state.gift_gold_amount = min(max_amt, cur + 100)
    return True


def _h_gift_gold_confirm(game_state, ui, screen, sound):
    if game_state.active_menu != 'player_list':
        return False
    if len(getattr(game_state, 'players', {}) or {}) <= 1:
        game_state.add_log("单人游戏无需赠送金币", (255, 180, 80))
        return True
    targets = game_state.get_gift_targets()
    if not targets:
        game_state.add_log("没有可赠送的队友", (255, 200, 100))
        return True
    valid_ids = [aid for aid, _ in targets]
    target_id = getattr(game_state, 'gift_target_actor_id', None)
    if target_id not in valid_ids:
        target_id = valid_ids[0]
        game_state.gift_target_actor_id = target_id
    amount = int(getattr(game_state, 'gift_gold_amount', 100) or 100)
    result = _cmd(game_state, 'gift_gold', target_actor_id=target_id, amount=amount)
    if result.data.get('sound'):
        try:
            import sounds
            sounds.play(result.data['sound'])
        except Exception:
            pass
    return True


def _h_inventory_bulk_sell(game_state, ui, screen, sound):
    """请求批量出售当前筛选下所有普通/精良装备(弹出二次确认)。"""
    if game_state.state != 'inventory':
        return False
    targets = game_state.get_bulk_equipment_targets()
    if not targets:
        game_state.add_log("当前没有可批量出售的普通/精良装备", (255, 200, 100))
        game_state.inventory_bulk_confirm = None
        return True
    game_state.inventory_bulk_confirm = 'sell'
    return True


def _h_inventory_bulk_dismantle(game_state, ui, screen, sound):
    """请求批量分解当前筛选下所有普通/精良装备(弹出二次确认)。"""
    if game_state.state != 'inventory':
        return False
    targets = game_state.get_bulk_equipment_targets()
    if not targets:
        game_state.add_log("当前没有可批量分解的普通/精良装备", (255, 200, 100))
        game_state.inventory_bulk_confirm = None
        return True
    game_state.inventory_bulk_confirm = 'dismantle'
    return True


def _h_inventory_bulk_confirm_cancel(game_state, ui, screen, sound):
    game_state.inventory_bulk_confirm = None
    return True


def _h_inventory_bulk_confirm_yes(game_state, ui, screen, sound):
    mode = getattr(game_state, 'inventory_bulk_confirm', None)
    game_state.inventory_bulk_confirm = None
    if game_state.state != 'inventory' or mode not in ('sell', 'dismantle'):
        return False
    result = _cmd(game_state, 'inventory_bulk', mode=mode,
                  filter=getattr(game_state, 'inventory_filter', 'all'))
    if result.data.get('sound'):
        try:
            import sounds
            sounds.play(result.data['sound'])
        except Exception:
            pass
    game_state.selected_item_index = -1
    return True


def _h_inventory_sort_cycle(game_state, ui, screen, sound):
    """循环切换背包排序方式"""
    if game_state.state != 'inventory':
        return False
    modes = ['default', 'rarity', 'type', 'price']
    cur = getattr(game_state, 'inventory_sort', 'default')
    game_state.inventory_sort = modes[(modes.index(cur) + 1) % len(modes)]
    game_state.inventory_page = 0
    game_state.selected_item_index = -1
    return True


def _h_inventory_select(action, game_state, ui, screen, sound):
    selected_idx = int(action.replace('inventory_select_', ''))
    game_state.selected_item_index = selected_idx
    return True


def _h_inventory_filter(action, game_state, ui, screen, sound):
    """切换背包筛选，保持与键盘 F 相同的状态重置规则。"""
    if game_state.state != 'inventory':
        return False
    filter_key = action.replace('inventory_filter_', '')
    if filter_key not in ('all', 'consumable', 'equipment', 'material'):
        return False
    game_state.inventory_filter = filter_key
    game_state.selected_item_index = 0
    game_state.inventory_page = 0
    return True


def _change_inventory_page(game_state, delta):
    filtered = game_state.get_display_inventory()
    total_pages = max(1, (len(filtered) + game_state.items_per_page - 1) // game_state.items_per_page)
    game_state.inventory_page = max(0, min(total_pages - 1, game_state.inventory_page + delta))


def _h_inventory_page_prev(game_state, ui, screen, sound):
    if game_state.state != 'inventory':
        return False
    _change_inventory_page(game_state, -1)
    return True


def _h_inventory_page_next(game_state, ui, screen, sound):
    if game_state.state != 'inventory':
        return False
    _change_inventory_page(game_state, 1)
    return True


def _h_shop_select(action, game_state, ui, screen, sound):
    if game_state.state == 'shop':
        game_state.selected_shop_index = int(action.replace('shop_select_', ''))
    return True


def _h_shop_buy(game_state, ui, screen, sound):
    if game_state.state != 'shop':
        return False
    _cmd(game_state, 'shop_buy', index=game_state.selected_shop_index)
    return True


def _h_shop_filter(action, game_state, ui, screen, sound):
    if game_state.state == 'shop':
        filter_key = action.replace('shop_filter_', '')
        _cmd(game_state, 'shop_filter', filter=filter_key)
    return True


def _h_shop_refresh(game_state, ui, screen, sound):
    if game_state.state == 'shop':
        _cmd(game_state, 'shop_refresh', cost=500)
    return True


def _h_shop_tab(action, game_state, ui, screen, sound):
    if game_state.state == 'shop':
        tab_key = action.replace('shop_tab_', '')
        if tab_key in ('normal', 'auction', 'blackmarket'):
            game_state.shop_tab = tab_key
            game_state.selected_shop_index = 0
            game_state.selected_auction_index = 0
            game_state.selected_bm_index = 0
    return True


def _h_auction_select(action, game_state, ui, screen, sound):
    if game_state.state == 'shop' and getattr(game_state, 'shop_tab', 'normal') == 'auction':
        idx = int(action.replace('auction_select_', ''))
        if 0 <= idx < len(game_state.auction_items):
            game_state.selected_auction_index = idx
    return True


def _h_auction_buy(game_state, ui, screen, sound):
    if game_state.state == 'shop' and getattr(game_state, 'shop_tab', 'normal') == 'auction':
        if game_state.auction_items:
            _cmd(game_state, 'auction_buy', index=game_state.selected_auction_index)
    return True


def _h_bm_select(action, game_state, ui, screen, sound):
    if game_state.state == 'shop' and getattr(game_state, 'shop_tab', 'normal') == 'blackmarket':
        from auction import get_black_market_items
        idx = int(action.replace('bm_select_', ''))
        if 0 <= idx < len(get_black_market_items()):
            game_state.selected_bm_index = idx
    return True


def _h_bm_trade(game_state, ui, screen, sound):
    if game_state.state == 'shop' and getattr(game_state, 'shop_tab', 'normal') == 'blackmarket':
        _cmd(game_state, 'black_market_trade', index=game_state.selected_bm_index)
    return True


def _h_pause_menu(action, game_state, ui, screen, sound):
    if game_state.state != 'pause_menu':
        return False
    option_key = action.replace('pause_menu_', '')
    if option_key not in PAUSE_MENU_OPTIONS:
        return False
    game_state.pause_menu_selection = PAUSE_MENU_OPTIONS.index(option_key)

    if option_key == 'continue':
        game_state.state = 'game'
        if game_state.battle_active and not game_state.active_menu:
            game_state.active_menu = 'action'
    elif option_key == 'save':
        if is_in_multiplayer(game_state) and getattr(game_state, 'multiplayer_role', None) != 'host' \
                and not _is_dedicated_owner(game_state):
            game_state.add_log("[联机存档] 仅房主可以保存联机存档", (255, 180, 80))
            return True
        game_state.previous_state = 'pause_menu'
        game_state.state = 'game'
        game_state.active_menu = 'save_slot'
        game_state.selected_save_slot = 0
    elif option_key == 'load':
        if is_in_multiplayer(game_state) and getattr(game_state, 'multiplayer_role', None) != 'host' \
                and not _is_dedicated_owner(game_state):
            game_state.add_log("[联机读档] 仅房主可以读取联机存档", (255, 180, 80))
            return True
        game_state.previous_state = 'pause_menu'
        game_state.state = 'game'
        game_state.active_menu = 'load_slot'
        game_state.selected_save_slot = 0
    elif option_key == 'achievement':
        game_state.previous_state = 'pause_menu'
        game_state.state = 'game'
        game_state.active_menu = 'achievement'
        game_state.achievement_scroll = 0
    elif option_key == 'status':
        game_state.previous_state = 'pause_menu'
        game_state.state = 'game'
        game_state.active_menu = 'player_status'
        game_state.relic_overview_open = False
        game_state.status_equip_scroll = 0
    elif option_key == 'player_list':
        game_state.previous_state = 'pause_menu'
        game_state.state = 'game'
        game_state.active_menu = 'player_list'
    elif option_key == 'settings':
        game_state.normalize_settings_difficulty()
        game_state.previous_state = 'pause_menu'
        game_state.state = 'settings'
        game_state.settings_selection = 0
        game_state.original_settings = game_state.settings.copy()
    elif option_key == 'main_menu':
        game_state.reset_to_main_menu()
    elif option_key == 'quit':
        game_state.record_mode_result()
        pygame.quit()
        sys.exit()
    return True


def _apply_volume_only(game_state, sound=None):
    """立即将音效音量设置同步到混音通道、合成音效与按钮点击音效。"""
    sound_vol = max(0.0, min(1.0, game_state.settings.get('sound_volume', 100) / 100.0))
    try:
        for channel in range(pygame.mixer.get_num_channels()):
            pygame.mixer.Channel(channel).set_volume(sound_vol)
    except Exception:
        pass
    try:
        import sounds
        sounds.init_volume(sound_vol)
    except Exception:
        pass
    if sound:
        try:
            sound.set_volume(sound_vol)
        except Exception:
            pass
    try:
        from music_manager import get_music_manager
        get_music_manager().configure(game_state.settings)
    except Exception:
        pass


def _h_settings_item(action, game_state, ui, screen, sound):
    if game_state.state != 'settings':
        return False
    item_idx = int(action.replace('settings_item_', ''))
    game_state.settings_selection = item_idx
    adjust_setting(game_state, item_idx)
    # 音效/音乐设置调整后立即生效, 方便实时试听
    if 0 <= item_idx < len(SETTINGS_ITEMS) and SETTINGS_ITEMS[item_idx].get('key') in (
            'sound_volume', 'music_volume', 'music_source', 'music_folder'):
        _apply_volume_only(game_state, sound)
    return True


def _h_music_prev(game_state, ui, screen, sound):
    from music_manager import get_music_manager
    get_music_manager().prev_track()
    return True


def _h_music_toggle(game_state, ui, screen, sound):
    from music_manager import get_music_manager
    get_music_manager().toggle_play()
    return True


def _h_music_next(game_state, ui, screen, sound):
    from music_manager import get_music_manager
    get_music_manager().next_track()
    return True


def _h_music_login_cancel(game_state, ui, screen, sound):
    from music_manager import get_music_manager
    get_music_manager().cancel_netease_login()
    return True


def _apply_settings_runtime(game_state, ui, screen, sound):
    """应用设置到当前窗口、UI和音频，供鼠标保存路径复用。"""
    from settings import SCREEN_SIZES, WINDOW_MODES
    _apply_volume_only(game_state, sound)

    size_idx = max(0, min(len(SCREEN_SIZES) - 1, int(game_state.settings.get('screen_size', 0))))
    mode_idx = max(0, min(len(WINDOW_MODES) - 1, int(game_state.settings.get('window_mode', 0))))
    size = SCREEN_SIZES[size_idx]
    if size['width'] == 0 and size['height'] == 0:
        new_screen = pygame.display.set_mode((0, 0), pygame.FULLSCREEN)
    else:
        new_screen = pygame.display.set_mode((size['width'], size['height']), WINDOW_MODES[mode_idx]['flag'])
    ui.screen = new_screen
    ui.resize(*new_screen.get_size())
    from utils import center_window
    center_window(*new_screen.get_size())
    return new_screen


def _h_settings_save(game_state, ui, screen, sound):
    if game_state.state != 'settings':
        return False
    from utils import save_settings
    game_state.normalize_settings_difficulty()
    save_settings(game_state.settings)
    _apply_settings_runtime(game_state, ui, screen, sound)
    game_state.show_save_notification = True
    game_state.save_notification_time = pygame.time.get_ticks()
    game_state.original_settings = game_state.settings.copy()
    game_state.state = getattr(game_state, 'previous_state', 'main_menu')
    return True


def _h_settings_reset(game_state, ui, screen, sound):
    if game_state.state != 'settings':
        return False
    game_state.reset_confirm = True
    return True


def _h_settings_back(game_state, ui, screen, sound):
    if game_state.state != 'settings':
        return False
    if hasattr(game_state, 'original_settings') and game_state.settings != game_state.original_settings:
        game_state.unsaved_changes_confirm = True
    else:
        game_state.state = getattr(game_state, 'previous_state', 'main_menu')
    return True


def _h_reset_confirm_yes(game_state, ui, screen, sound):
    if game_state.state != 'settings':
        return False
    from utils import reset_settings
    game_state.settings = reset_settings()
    game_state.settings_selection = 0
    game_state.reset_confirm = False
    _apply_volume_only(game_state, sound)
    try:
        from ui import theme
        theme.apply_high_contrast(False)
    except Exception:
        pass
    return True


def _h_reset_confirm_no(game_state, ui, screen, sound):
    if game_state.state != 'settings':
        return False
    game_state.reset_confirm = False
    return True


def _h_unsaved_confirm_save(game_state, ui, screen, sound):
    if game_state.state != 'settings':
        return False
    from utils import save_settings
    save_settings(game_state.settings)
    # 应用窗口和音量，与键盘保存路径保持一致
    _apply_settings_runtime(game_state, ui, screen, sound)
    game_state.show_save_notification = True
    game_state.save_notification_time = pygame.time.get_ticks()
    game_state.state = 'pause_menu' if getattr(game_state, 'previous_state', None) == 'pause_menu' else 'main_menu'
    game_state.unsaved_changes_confirm = False
    return True


def _h_unsaved_confirm_discard(game_state, ui, screen, sound):
    if game_state.state != 'settings':
        return False
    if hasattr(game_state, 'original_settings'):
        game_state.settings = game_state.original_settings.copy()
    _apply_volume_only(game_state, sound)
    game_state.state = 'pause_menu' if getattr(game_state, 'previous_state', None) == 'pause_menu' else 'main_menu'
    game_state.unsaved_changes_confirm = False
    return True


def _h_unsaved_confirm_cancel(game_state, ui, screen, sound):
    if game_state.state != 'settings':
        return False
    game_state.unsaved_changes_confirm = False
    return True


def _h_class_select_action(action, game_state, ui, screen, sound):
    char_class = action.replace('class_select_', '')
    game_state.selected_class = list(character.CLASSES.keys()).index(char_class)
    game_state.select_class(game_state.selected_class)
    from multiplayer_session import handle_class_selected
    handle_class_selected(game_state, char_class)
    return True


def _h_ending_continue(game_state, ui, screen, sound):
    """结局界面: 继续冒险（走命令通道，联机时由权威端广播）"""
    _cmd(game_state, 'ending_continue')
    return True


def _h_game_restart(game_state, ui, screen, sound):
    """游戏结束后重新开始：与键盘 R 一样回到干净的主菜单。"""
    game_state.reset_to_main_menu()
    return True


# ============================================================
# Action 注册表
# ============================================================

_ACTION_REGISTRY = {
    # 主菜单
    'main_menu_start': _h_main_menu_start,
    'shop_refresh': _h_shop_refresh,
    'rune_gift_confirm': _h_rune_gift_confirm,
    'rune_gift_cancel': _h_rune_gift_cancel,
    'chat_open': _h_chat_open,
    'chat_send': _h_chat_send,
    'chat_cancel': _h_chat_cancel,
    'inventory_gift_open': _h_inventory_gift_open,
    'gift_target_confirm': _h_gift_target_confirm,
    'gift_target_cancel': _h_gift_target_cancel,
    'gift_gold_dec': _h_gift_gold_dec,
    'gift_gold_inc': _h_gift_gold_inc,
    'gift_gold_confirm': _h_gift_gold_confirm,
    'main_menu_endless': _h_main_menu_endless,
    'main_menu_daily': _h_main_menu_daily,
    'main_menu_weekly': _h_main_menu_weekly,
    'main_menu_boss_rush': _h_main_menu_boss_rush,
    'main_menu_chaos': _h_main_menu_chaos,
    'main_menu_multiplayer': _h_main_menu_multiplayer,
    'mp_host': _h_mp_host,
    'mp_join': _h_mp_join,
    'mp_back': _h_mp_back,
    'mp_field_': _h_mp_field,
    'mp_cycle_class': _h_mp_cycle_class,
    'mp_connect': _h_mp_connect,
    'mp_save_server': _h_mp_save_server,
    'mp_quick_join': _h_mp_quick_join,
    'mp_ready': _h_mp_ready,
    'mp_start': _h_mp_start,
    'mp_leave': _h_mp_leave,
    'mp_copy_code': _h_mp_copy_code,
    'mp_load_open': _h_mp_load_open,
    'mp_password_open': _h_mp_password_open,
    'mp_password_confirm': _h_mp_password_confirm,
    'mp_password_cancel': _h_mp_password_cancel,
    'main_menu_settings': _h_main_menu_settings,
    'main_menu_tutorial': _h_main_menu_tutorial,
    'main_menu_quit': _h_main_menu_quit,
    'game_restart': _h_game_restart,
    'ending_continue': _h_ending_continue,

    # 教程
    'tutorial_skip': _h_tutorial_skip,
    'tutorial_prev': _h_tutorial_prev,
    'tutorial_next': _h_tutorial_next,

    # 帮助
    'help_back': _h_help_back,

    # 探索
    'explore_explore': _h_explore_explore,
    'explore_step': _h_explore_step,
    'explore_again': _h_explore_again,
    'explore_inventory': _h_explore_inventory,
    'explore_shop': _h_explore_shop,
    'explore_equipment': _h_explore_equipment,
    'explore_talent': _h_explore_talent,
    'explore_skills': _h_explore_skills,
    'explore_village': _h_explore_village,
    'explore_status': _h_explore_status,
    'explore_save': _h_explore_save,
    'explore_load': _h_explore_load,
    'explore_achievement': _h_explore_achievement,
    'explore_crafting': _h_explore_crafting,
    'explore_bestiary': _h_explore_bestiary,
    'explore_rebirth': _h_explore_rebirth,
    'explore_help': _h_explore_help,
    'explore_runes': _h_explore_runes,
    'explore_map': _h_explore_map,

    # 关闭面板
    'close_crafting': _h_close_crafting,
    'close_bestiary': _h_close_bestiary,
    'bestiary_filter_cycle': _h_bestiary_filter_cycle,
    'bestiary_region_cycle': _h_bestiary_region_cycle,
    'close_room_select': _h_close_room_select,
    'event_result_close': _h_event_result_close,
    'close_save_slot': _h_close_save_slot,
    'close_load_slot': _h_close_load_slot,
    'close_achievement': _h_close_achievement,
    'close_player_status': _h_close_player_status,
    'close_player_list': _h_close_player_list,
    'toggle_status_detail': _h_toggle_status_detail,
    'open_relic_overview': _h_open_relic_overview,
    'close_relic_overview': _h_close_relic_overview,
    'toggle_relic_overview': _h_toggle_relic_overview,
    'close_equipment': _h_close_equipment,
    'close_talent': _h_close_talent,
    'talent_reset': _h_talent_reset,
    'close_skill_manage': _h_close_skill_manage,
    'skill_reset': _h_skill_reset,
    'explore_class_advance': _h_explore_class_advance,
    'close_class_advance': _h_close_class_advance,
    'class_advance_confirm': _h_class_advance_confirm,
    'close_village': _h_close_village,
    'close_village_storage': _h_close_village_storage,
    'npc_open_dialogue': _h_npc_open_dialogue,
    'close_npc_dialogue': _h_close_npc_dialogue,
    'npc_talk_prophecy': _h_npc_talk_prophecy,
    'npc_open_divination': _h_npc_open_divination,
    'npc_back_greeting': _h_npc_back_greeting,
    'npc_alchemist_brew': lambda gs, ui, sc, snd: _h_npc_service('npc_alchemist_brew', gs, ui, sc, snd),
    'npc_alchemist_oil': lambda gs, ui, sc, snd: _h_npc_service('npc_alchemist_oil', gs, ui, sc, snd),
    'npc_alchemist_elixir': lambda gs, ui, sc, snd: _h_npc_service('npc_alchemist_elixir', gs, ui, sc, snd),
    'npc_tavern_recruit': lambda gs, ui, sc, snd: _h_npc_service('npc_tavern_recruit', gs, ui, sc, snd),
    'npc_tavern_refresh': lambda gs, ui, sc, snd: _h_npc_service('npc_tavern_refresh', gs, ui, sc, snd),
    'npc_tavern_rumor': lambda gs, ui, sc, snd: _h_npc_service('npc_tavern_rumor', gs, ui, sc, snd),
    'npc_claim_sidequest': lambda gs, ui, sc, snd: _h_npc_service('npc_claim_sidequest', gs, ui, sc, snd),
    'npc_goto_crafting': _h_npc_goto_crafting,
    'story_continue': _h_story_continue,
    'open_ending_gallery': _h_open_ending_gallery,
    'close_ending_gallery': _h_close_ending_gallery,
    'village_rest': _h_village_rest,
    'village_claim_quest': _h_village_claim_quest,
    'village_open_storage': _h_village_open_storage,
    'village_goto_shop': _h_village_goto_shop,
    'village_goto_crafting': _h_village_goto_crafting,
    'village_goto_runes': _h_village_goto_runes,
    'close_rebirth': _h_close_rebirth,
    'close_runes': _h_close_runes,
    'close_map': _h_close_map,
    'map_open_exchange': _h_map_open_exchange,
    'close_region_exchange': _h_close_region_exchange,
    'rune_merge_all': _h_rune_merge_all,
    'rune_synthesize': _h_rune_synthesize,
    'equip_auto_best': _h_equip_auto_best,
    'equip_reforge': _h_equip_reforge,

    # 装备操作
    'confirm_unequip': _h_confirm_unequip,
    'cancel_unequip': _h_cancel_unequip,

    # 背包操作
    'inventory_use': _h_inventory_use,
    'inventory_equip': _h_inventory_equip,
    'inventory_dismantle': _h_inventory_dismantle,
    'inventory_discard': _h_inventory_discard,
    'inventory_sort_cycle': _h_inventory_sort_cycle,
    'inventory_sell': _h_inventory_sell,
    'inventory_bulk_sell': _h_inventory_bulk_sell,
    'inventory_bulk_dismantle': _h_inventory_bulk_dismantle,
    'inventory_bulk_confirm_yes': _h_inventory_bulk_confirm_yes,
    'inventory_bulk_confirm_cancel': _h_inventory_bulk_confirm_cancel,
    'inventory_page_prev': _h_inventory_page_prev,
    'inventory_page_next': _h_inventory_page_next,

    # 商店
    'shop_buy': _h_shop_buy,
    'auction_buy': _h_auction_buy,
    'bm_trade': _h_bm_trade,

    # 职业选择（探索菜单中）
    'class_select': _h_class_select_action,

    # 暂停菜单（非前缀的情况）
    'pause_menu_continue': lambda gs, ui, sc, snd: _h_pause_menu('pause_menu_continue', gs, ui, sc, snd),
    'pause_menu_save': lambda gs, ui, sc, snd: _h_pause_menu('pause_menu_save', gs, ui, sc, snd),
    'pause_menu_load': lambda gs, ui, sc, snd: _h_pause_menu('pause_menu_load', gs, ui, sc, snd),
    'pause_menu_achievement': lambda gs, ui, sc, snd: _h_pause_menu('pause_menu_achievement', gs, ui, sc, snd),
    'pause_menu_status': lambda gs, ui, sc, snd: _h_pause_menu('pause_menu_status', gs, ui, sc, snd),
    'pause_menu_settings': lambda gs, ui, sc, snd: _h_pause_menu('pause_menu_settings', gs, ui, sc, snd),
    'pause_menu_main_menu': lambda gs, ui, sc, snd: _h_pause_menu('pause_menu_main_menu', gs, ui, sc, snd),
    'pause_menu_quit': lambda gs, ui, sc, snd: _h_pause_menu('pause_menu_quit', gs, ui, sc, snd),

    # 设置
    'settings_save': _h_settings_save,
    'settings_reset': _h_settings_reset,
    'settings_back': _h_settings_back,
    'music_prev': _h_music_prev,
    'music_toggle': _h_music_toggle,
    'music_next': _h_music_next,
    'music_login_cancel': _h_music_login_cancel,
    'reset_confirm_yes': _h_reset_confirm_yes,
    'reset_confirm_no': _h_reset_confirm_no,
    'unsaved_confirm_save': _h_unsaved_confirm_save,
    'unsaved_confirm_discard': _h_unsaved_confirm_discard,
    'unsaved_confirm_cancel': _h_unsaved_confirm_cancel,

    # 锻造
    'craft_execute': _h_craft_execute,
}

# 前缀 -> 处理器
_PREFIX_HANDLERS = {
    'room_select_': _h_room_select,
    'event_choice_': _h_event_choice,
    'talent_learn_': _h_talent_learn,
    'talent_branch_': _h_talent_branch,
    'skill_manage_upgrade_': _h_skill_upgrade,
    'skill_awaken_': _h_skill_awaken,
    'village_store_': _h_village_store,
    'village_take_': _h_village_take,
    'npc_pick_': _h_npc_pick_card,
    'npc_open_dialogue_': _h_npc_open_dialogue_target,
    'village_inv_page_': _h_village_page,
    'village_storage_page_': _h_village_page,
    'ach_cat_': _h_ach_cat,
    'ach_rarity_': _h_ach_rarity,
    'ach_card_': _h_ach_card,
    'craft_select_': _h_craft_select,
    'craft_cat_': _h_craft_cat,
    'bestiary_tab_': _h_bestiary_tab,
    'rune_equip_': _h_rune_equip,
    'rune_unequip_': _h_rune_unequip,
    'rune_upgrade_bag_': _h_rune_upgrade_bag,
    'rune_upgrade_eq_': _h_rune_upgrade_eq,
    'rune_salvage_': _h_rune_salvage,
    'rune_reroll_': _h_rune_reroll,
    'rune_preset_': _h_rune_preset,
    'rune_page_': _h_rune_page,
    'rune_gift_bag_': _h_rune_gift_open,
    'rune_gift_select_': _h_rune_gift_select,
    'map_travel_': _h_map_travel,
    'region_exchange_offer_': _h_region_exchange_offer,
    'slot_save_': _h_slot_save,
    'slot_load_': _h_slot_load,
    'slot_select_': _h_slot_select,
    'equip_unequip_': _h_equip_unequip,
    'equip_select_': _h_equip_select,
    'equip_preset_': _h_equip_preset,
    'loadout_preset_': _h_loadout_preset,
    'class_select_': _h_class_select,
    'mp_field_': _h_mp_field,
    'mp_kick_': _h_mp_kick,
    'mp_quick_chat_': _h_mp_quick_chat,
    'inventory_select_': _h_inventory_select,
    'inventory_filter_': _h_inventory_filter,
    'shop_select_': _h_shop_select,
    'shop_tab_': _h_shop_tab,
    'shop_filter_': _h_shop_filter,
    'gift_target_select_': _h_gift_target_select,
    'player_list_select_': _h_player_list_select,
    'gift_target_pick_': _h_gift_target_pick,
    'auction_select_': _h_auction_select,
    'bm_select_': _h_bm_select,
    'pause_menu_': _h_pause_menu,
    'settings_item_': _h_settings_item,
    'help_section_': _h_help_section,
}


# ============================================================
# 悬停选择辅助
# ============================================================

def update_hover_selection(game_state, ui, mouse_pos):
    """更新鼠标悬停选择状态（替代 main.py 中的 MOUSEMOTION 处理）"""
    if game_state.state == 'pause_menu':
        for button in ui.buttons:
            if button['action'].startswith('pause_menu_') and button['rect'].collidepoint(mouse_pos):
                option_key = button['action'].replace('pause_menu_', '')
                if option_key in PAUSE_MENU_OPTIONS:
                    game_state.pause_menu_selection = PAUSE_MENU_OPTIONS.index(option_key)
                break

    elif game_state.state == 'main_menu':
        from game_modes import get_main_menu_options
        menu_keys = [key for _, key in get_main_menu_options(game_state)]
        for button in ui.buttons:
            if button['action'].startswith('main_menu_') and button['rect'].collidepoint(mouse_pos):
                option_key = button['action'].replace('main_menu_', '')
                if option_key in menu_keys:
                    game_state.main_menu_selection = menu_keys.index(option_key)
                break

    elif game_state.state == 'class_select':
        for button in ui.buttons:
            if button['action'].startswith('class_select_') and button['rect'].collidepoint(mouse_pos):
                class_key = button['action'].replace('class_select_', '')
                game_state.selected_class = list(character.CLASSES.keys()).index(class_key)
                break

    elif game_state.state == 'game' and game_state.battle_active:
        # 战斗菜单: 鼠标悬停同步键盘选中项, 点击即可直接执行
        if game_state.active_menu in ('action', None):
            for idx, rect in getattr(game_state, 'ui_battle_action_rects', None) or []:
                if rect.collidepoint(mouse_pos):
                    game_state.selected_action = idx
                    break
        elif game_state.active_menu == 'skills':
            for idx, rect in getattr(game_state, 'ui_skill_card_rects', None) or []:
                if rect.collidepoint(mouse_pos):
                    if hasattr(game_state.player, 'selected_skill_index'):
                        game_state.player.selected_skill_index = idx
                    break
        elif game_state.active_menu == 'escape_confirm':
            hover_key = None
            for key, rect in (getattr(game_state, 'ui_escape_confirm_rects', None) or {}).items():
                if rect.collidepoint(mouse_pos):
                    hover_key = key
                    break
            game_state.battle_escape_hover = hover_key
        elif game_state.active_menu == 'enemy_info':
            close_rect = getattr(game_state, 'ui_enemy_info_close_rect', None)
            game_state.battle_enemy_close_hover = bool(close_rect and close_rect.collidepoint(mouse_pos))

    elif game_state.state == 'settings':
        for button in ui.buttons:
            if button['action'].startswith('settings_item_') and button['rect'].collidepoint(mouse_pos):
                item_idx = int(button['action'].replace('settings_item_', ''))
                game_state.settings_selection = item_idx
                break
            elif button['action'] == 'settings_save' and button['rect'].collidepoint(mouse_pos):
                game_state.settings_selection = len(SETTINGS_ITEMS)
                break
            elif button['action'] == 'settings_reset' and button['rect'].collidepoint(mouse_pos):
                game_state.settings_selection = len(SETTINGS_ITEMS) + 1
                break


def handle_mouse_wheel(game_state, ui, event):
    """处理鼠标滚轮事件"""
    if game_state.state == 'settings':
        from utils import get_settings_scroll_metrics
        if not hasattr(game_state, 'settings_scroll'):
            game_state.settings_scroll = 0
        metrics = get_settings_scroll_metrics(ui.height, len(SETTINGS_ITEMS))
        scroll_speed = max(40, int(ui.height * 0.08))
        if event.y > 0:
            game_state.settings_scroll -= scroll_speed
        elif event.y < 0:
            game_state.settings_scroll += scroll_speed
        game_state.settings_scroll = max(0, min(metrics['max_scroll'], game_state.settings_scroll))

    elif game_state.state in ('game', 'pause_menu') and game_state.active_menu in ('save_slot', 'load_slot'):
        if event.y > 0:
            game_state.selected_save_slot = max(-1, game_state.selected_save_slot - 1)
        else:
            game_state.selected_save_slot = min(2, game_state.selected_save_slot + 1)

    elif game_state.state in ('game', 'pause_menu') and game_state.active_menu == 'achievement':
        step = 60 if event.y < 0 else -60
        game_state.achievement_scroll = max(0, game_state.achievement_scroll + step)

    elif game_state.state in ('game', 'pause_menu') and game_state.active_menu == 'player_status':
        metrics = getattr(game_state, '_status_equip_metrics', None)
        if metrics and metrics.get('max_scroll', 0) > 0:
            step = max(24, int(metrics.get('step', 40)))
            cur = int(getattr(game_state, 'status_equip_scroll', 0) or 0)
            cur += -step if event.y > 0 else step
            game_state.status_equip_scroll = max(0, min(metrics['max_scroll'], cur))

    elif game_state.state == 'game' and game_state.active_menu == 'crafting':
        from crafting import get_recipes_by_category
        recipes = get_recipes_by_category(game_state.crafting_category)
        if recipes:
            delta = -1 if event.y > 0 else 1
            game_state.selected_craft_index = max(
                0, min(len(recipes) - 1, game_state.selected_craft_index + delta))

    elif game_state.state == 'game' and game_state.active_menu == 'bestiary':
        delta = -1 if event.y > 0 else 1
        game_state.bestiary_scroll = max(0, game_state.bestiary_scroll + delta)

    elif game_state.state == 'inventory':
        delta = -1 if event.y > 0 else 1
        _change_inventory_page(game_state, delta)

    elif game_state.state == 'shop':
        tab = getattr(game_state, 'shop_tab', 'normal')
        delta = -1 if event.y > 0 else 1
        if tab == 'auction':
            items = getattr(game_state, 'auction_items', None) or []
            if items:
                game_state.selected_auction_index = max(
                    0, min(len(items) - 1, game_state.selected_auction_index + delta))
        elif tab == 'blackmarket':
            from auction import get_black_market_items
            bm_items = get_black_market_items()
            if bm_items:
                game_state.selected_bm_index = max(
                    0, min(len(bm_items) - 1, getattr(game_state, 'selected_bm_index', 0) + delta))
        else:
            total_slots = 24
            total_pages = max(1, (len(getattr(game_state, 'shop_inventory', []) or []) + total_slots - 1) // total_slots)
            game_state.shop_page = max(0, min(total_pages - 1, getattr(game_state, 'shop_page', 0) + delta))
