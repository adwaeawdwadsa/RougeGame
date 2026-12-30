# -*- coding: utf-8 -*-
"""联机大厅会话管理：主菜单/大厅 UI 与网络层之间的胶水。"""
import threading
import time

from net.client import GameClient
from net.server import GameServer

RECONNECT_TIMEOUT = 60.0


def start_reconnect(game_state, client, timeout=RECONNECT_TIMEOUT):
    """客户端断线后进入自动重连状态（保留重连令牌与当前界面）。"""
    game_state.mp_reconnecting = True
    game_state.mp_reconnect_deadline = time.time() + max(5.0, float(timeout))
    game_state.mp_reconnect_remaining = max(5.0, float(timeout))
    game_state.mp_reconnect_attempt = 0
    game_state.mp_reconnect_next_attempt = time.time() + 0.6
    game_state.mp_reconnect_thread_running = False
    game_state.mp_reconnect_result = None
    game_state.mp_client = client
    game_state.mp_notice_text = "连接已断开，正在尝试重新连接…"
    game_state.mp_notice_color = (255, 200, 120)


def cancel_reconnect(game_state):
    """取消自动重连并清理本地重连状态。"""
    game_state.mp_reconnecting = False
    game_state.mp_reconnect_remaining = 0.0
    game_state.mp_reconnect_deadline = 0.0
    game_state.mp_reconnect_attempt = 0
    game_state.mp_reconnect_next_attempt = 0.0
    game_state.mp_reconnect_thread_running = False
    game_state.mp_reconnect_result = None


def _finish_reconnect_failed(game_state, message):
    client = getattr(game_state, 'mp_client', None)
    if client is not None:
        try:
            client.close()
        except Exception:
            pass
    game_state.mp_client = None
    cancel_reconnect(game_state)
    if getattr(game_state, 'state', None) in ('multiplayer_lobby', 'game'):
        game_state.state = 'multiplayer_menu'
        game_state.active_menu = None
    try:
        import mp_servers
        mp_servers.refresh_saved_servers(game_state)
    except Exception:
        pass
    game_state.mp_notice_text = message
    game_state.mp_notice_color = (255, 120, 120)


def tick_multiplayer_reconnect(game_state):
    """主循环每帧调用：倒计时并在后台线程尝试重连。"""
    if not getattr(game_state, 'mp_reconnecting', False):
        return
    now = time.time()
    deadline = float(getattr(game_state, 'mp_reconnect_deadline', 0.0) or 0.0)
    game_state.mp_reconnect_remaining = max(0.0, deadline - now)

    # 处理后台重连结果
    result = getattr(game_state, 'mp_reconnect_result', None)
    if result is not None:
        game_state.mp_reconnect_result = None
        game_state.mp_reconnect_thread_running = False
        ok, err, _attempt = result
        if ok:
            client = getattr(game_state, 'mp_client', None)
            if client is not None:
                game_state.local_player_id = getattr(client, 'actor_id', 'player') or 'player'
                welcome = getattr(client, 'welcome_message', None) or {}
                game_state.mp_is_room_owner = bool(welcome.get('is_owner'))
                game_state.mp_dedicated = bool(welcome.get('dedicated'))
            cancel_reconnect(game_state)
            game_state.mp_notice_text = "已重新连接服务器"
            game_state.mp_notice_color = (130, 230, 180)
            try:
                if getattr(game_state, 'state', None) == 'game' and getattr(game_state, 'battle_active', False):
                    game_state.add_log("已重新连接服务器，继续战斗", (130, 230, 180))
                refresh_lobby_players(game_state)
            except Exception:
                pass
            return
        game_state.mp_notice_text = f"重连失败，正在重试…（第 {_attempt} 次）"
        game_state.mp_notice_color = (255, 200, 120)
        game_state.mp_reconnect_next_attempt = now + min(4.0, 1.0 + 0.4 * _attempt)
        if err:
            game_state.mp_reconnect_last_error = str(err)

    if game_state.mp_reconnect_remaining <= 0:
        _finish_reconnect_failed(game_state, "重连超时，已返回联机菜单")
        return

    client = getattr(game_state, 'mp_client', None)
    if client is None or not getattr(client, 'reconnect_token', ''):
        _finish_reconnect_failed(game_state, "重连令牌已失效，已返回联机菜单")
        return

    if getattr(game_state, 'mp_reconnect_thread_running', False):
        return
    if now < float(getattr(game_state, 'mp_reconnect_next_attempt', 0.0) or 0.0):
        return

    game_state.mp_reconnect_thread_running = True
    game_state.mp_reconnect_attempt = int(getattr(game_state, 'mp_reconnect_attempt', 0) or 0) + 1
    attempt = game_state.mp_reconnect_attempt

    def _worker():
        ok = False
        err = ''
        try:
            client.reconnect(attempts=1, delay=0.0)
            ok = True
        except Exception as exc:
            err = str(exc)
        game_state.mp_reconnect_result = (ok, err, attempt)

    threading.Thread(target=_worker, name='mp-reconnect', daemon=True).start()


def _host_lobby_players(game_state):
    result = []
    host = game_state.get_player('player') or game_state.player
    result.append({
        'player_id': 'player',
        'name': getattr(host, 'name', '房主'),
        'actor_id': 'player',
        'ready': True,
        'host': True,
        'class_name': getattr(host, 'char_class', 'warrior'),
        'level': getattr(host, 'level', 1),
    })
    server = getattr(game_state, 'mp_server', None)
    if server is not None:
        for info in server.get_players():
            item = dict(info)
            item['host'] = False
            result.append(item)
    return result


def _guest_lobby_players(game_state):
    client = getattr(game_state, 'mp_client', None)
    # 无头专用服务端：所有玩家都是客户端会话，没有本地房主，成员列表完全以服务端为准
    if bool(getattr(game_state, 'mp_dedicated', False)):
        result = []
        local_pid = getattr(client, 'player_id', None) if client is not None else None
        for info in list(client.players or []) if client is not None else []:
            item = dict(info)
            item['host'] = bool(item.get('is_owner') or item.get('host'))
            if item.get('player_id') == local_pid:
                item['local'] = True
            result.append(item)
        return result
    host_player = game_state.get_player('player')
    result = [{
        'player_id': 'player',
        'name': getattr(host_player, 'name', '房主'),
        'actor_id': 'player',
        'ready': True,
        'host': True,
        'class_name': getattr(host_player, 'char_class', 'warrior'),
        'level': getattr(host_player, 'level', 1),
    }]
    if client is not None:
        for info in list(client.players or []):
            item = dict(info)
            item['host'] = False
            if item.get('player_id') == getattr(client, 'player_id', None):
                item['local'] = True
            result.append(item)
    return result


def refresh_lobby_players(game_state):
    if getattr(game_state, 'multiplayer_role', None) == 'host':
        game_state.mp_players = _host_lobby_players(game_state)
    elif getattr(game_state, 'multiplayer_role', None) == 'client':
        game_state.mp_players = _guest_lobby_players(game_state)
    return game_state.mp_players


def start_host(game_state, host='0.0.0.0', port=7777, room_code=None, max_clients=3, password=''):
    """创建主机房间并开始监听（房主本地玩家即 game_state.player）。"""
    stop_session(game_state)
    game_state.multiplayer_role = 'host'
    game_state.local_player_id = 'player'
    if game_state.player is not None:
        game_state._bind_player(game_state.player, actor_id='player', make_local=True)
    game_state.mp_port = str(port)

    def _on_client_event(event, info):
        refresh_lobby_players(game_state)
        if event == 'joined':
            name = info.get('name', info.get('player_id', ''))
            if info.get('reconnected'):
                game_state.mp_notice_text = f"玩家 {name} 已重新连接"
            else:
                game_state.mp_notice_text = f"玩家 {name} 加入了房间"
            game_state.mp_notice_color = (130, 230, 180)
        elif event == 'left':
            game_state.mp_notice_text = "有玩家离开了房间"
            game_state.mp_notice_color = (255, 200, 120)
        elif event == 'ready':
            name = info.get('name', info.get('player_id', ''))
            if info.get('ready'):
                game_state.mp_notice_text = f"玩家 {name} 已准备"
                game_state.mp_notice_color = (130, 230, 180)
            else:
                game_state.mp_notice_text = f"玩家 {name} 取消了准备"
                game_state.mp_notice_color = (200, 200, 200)

    server = GameServer(
        game_state, host=host, port=port, room_code=room_code,
        max_clients=max_clients, password=password,
        on_client_event=_on_client_event,
    )
    server.start()
    game_state.mp_server = server
    game_state.mp_client = None
    game_state.mp_room_code = server.room_code
    game_state.mp_room_password = server.password
    game_state.mp_room_has_password = bool(server.password)
    game_state.state = 'multiplayer_lobby'
    game_state.active_menu = None
    game_state.mp_notice_text = f"房间已创建，房间码：{server.room_code}"
    game_state.mp_notice_color = (130, 230, 180)
    refresh_lobby_players(game_state)
    return server


def connect_client(game_state, host, port, room_code, name='冒险者', class_name='warrior', password=''):
    """作为客户端加入房间，返回 GameClient；失败时抛出 NetworkError。"""
    stop_session(game_state)
    game_state.multiplayer_role = 'client'
    game_state.mp_notice_text = ''
    game_state.mp_host_address = host
    game_state.mp_port = str(port)

    def _on_event(message):
        msg_type = message.get('type')
        if msg_type in ('player_joined', 'player_left', 'players'):
            if 'has_password' in message:
                game_state.mp_room_has_password = bool(message.get('has_password'))
            refresh_lobby_players(game_state)
            if msg_type == 'player_joined':
                p = message.get('player') or {}
                game_state.mp_notice_text = f"玩家 {p.get('name', '')} 加入了房间"
                game_state.mp_notice_color = (130, 230, 180)
            elif msg_type == 'player_left':
                game_state.mp_notice_text = "有玩家离开了房间"
                game_state.mp_notice_color = (255, 200, 120)

    def _on_error(message):
        game_state.mp_notice_text = message.get('message') or message.get('code') or '网络错误'
        game_state.mp_notice_color = (255, 120, 120)

    def _on_disconnect(_payload):
        if getattr(game_state, 'mp_client', None) is client and \
                getattr(game_state, 'multiplayer_role', None) == 'client':
            last_err = getattr(client, 'last_error', None) or {}
            if last_err.get('code') == 'kicked':
                game_state.mp_notice_text = last_err.get('message') or '你已被房主移出房间'
                game_state.mp_notice_color = (255, 120, 120)
                game_state.mp_client = None
                if game_state.state in ('multiplayer_lobby', 'game'):
                    game_state.state = 'multiplayer_menu'
                    game_state.active_menu = None
                try:
                    import mp_servers
                    mp_servers.refresh_saved_servers(game_state)
                except Exception:
                    pass
            elif getattr(client, 'reconnect_token', '') and \
                    game_state.state in ('multiplayer_lobby', 'game'):
                start_reconnect(game_state, client)
            else:
                game_state.mp_notice_text = "与主机断开连接"
                game_state.mp_notice_color = (255, 120, 120)
                game_state.mp_client = None
                if game_state.state in ('multiplayer_lobby', 'game'):
                    game_state.state = 'multiplayer_menu'
                    game_state.active_menu = None
                try:
                    import mp_servers
                    mp_servers.refresh_saved_servers(game_state)
                except Exception:
                    pass

    client = GameClient(
        host, int(port), name=name or '冒险者', room_code=room_code or None,
        local_state=game_state, class_name=class_name or 'warrior',
        on_event=_on_event, on_error=_on_error, on_disconnect=_on_disconnect,
        password=password or '',
    )
    try:
        welcome = client.connect()
    except Exception:
        game_state.multiplayer_role = None
        raise
    game_state.mp_client = client
    game_state.mp_server = None
    game_state.local_player_id = client.actor_id
    game_state.mp_room_code = welcome.get('room_code', '')
    game_state.mp_room_has_password = bool(welcome.get('has_password'))
    game_state.mp_is_room_owner = bool(welcome.get('is_owner'))
    game_state.mp_dedicated = bool(welcome.get('dedicated'))
    game_state.mp_room_password = ''
    # 记录一次连接延迟，供大厅显示
    latency = None
    try:
        import time as _time
        t0 = _time.perf_counter()
        client.ping(timeout=1.0)
        latency = max(1, int(round((_time.perf_counter() - t0) * 1000)))
    except Exception:
        latency = None
    game_state.mp_latency_ms = latency
    game_state.mp_notice_text = f"已加入房间 {game_state.mp_room_code}"
    game_state.mp_notice_color = (130, 230, 180)
    refresh_lobby_players(game_state)
    return client


def start_multiplayer_game(game_state, require_ready=True):
    """房主开始冒险：校验全员准备后把权威状态切到 game 并广播给所有客户端。"""
    server = getattr(game_state, 'mp_server', None)
    if server is None:
        return False
    refresh_lobby_players(game_state)
    if require_ready:
        players = server.get_players()
        unready = [p for p in players if not p.get('ready')]
        if unready:
            names = '、'.join(str(p.get('name') or p.get('player_id') or '玩家') for p in unready)
            game_state.mp_notice_text = f"还有玩家未准备：{names}"
            game_state.mp_notice_color = (255, 200, 120)
            return False
    game_state.state = 'game'
    game_state.active_menu = None
    game_state.in_village = False
    game_state.chat_messages = []
    server.broadcast_state()
    return True


def set_guest_ready(game_state, ready=None):
    client = getattr(game_state, 'mp_client', None)
    if client is None or not client.connected:
        return False
    if ready is None:
        ready = not getattr(game_state, 'mp_local_ready', False)
    client.set_ready(ready)
    game_state.mp_local_ready = ready
    game_state.mp_notice_text = "已准备" if ready else "取消准备"
    game_state.mp_notice_color = (130, 230, 180) if ready else (200, 200, 200)
    return ready


def handle_class_selected(game_state, char_class):
    """职业选择完成后的联机分流：主机建房进大厅，客户端进入加入表单。"""
    role = getattr(game_state, 'multiplayer_pending_role', None)
    if not role:
        return False
    game_state.multiplayer_pending_role = None
    if role == 'host':
        game_state.multiplayer_role = 'host'
        try:
            start_host(game_state, host='0.0.0.0', port=7777)
        except Exception as exc:
            stop_session(game_state)
            game_state.state = 'multiplayer_menu'
            game_state.mp_notice_text = f"创建房间失败: {exc}"
            game_state.mp_notice_color = (255, 120, 120)
            return True
        game_state.state = 'multiplayer_lobby'
        game_state.active_menu = None
        return True

    game_state.multiplayer_role = 'client'
    game_state.mp_client_class = char_class or 'warrior'
    game_state.state = 'multiplayer_join'
    game_state.active_menu = None
    game_state.mp_join_field = 0
    game_state.mp_room_input = ''
    game_state.mp_player_name = '冒险者'
    game_state.mp_join_ime_text = ''
    game_state.mp_join_last_textinput_ts = 0
    # 自动填充上次保存的服务器信息，避免重复输入
    saved_filled = False
    try:
        import mp_servers
        saved = mp_servers.get_last_server()
        if saved:
            mp_servers.apply_server_to_state(game_state, saved)
            game_state.mp_client_class = char_class or 'warrior'
            saved_filled = True
    except Exception:
        saved_filled = False
    if saved_filled:
        game_state.mp_notice_text = '已自动填入上次保存的服务器信息，可直接连接'
        game_state.mp_notice_color = (130, 230, 180)
    else:
        game_state.mp_notice_text = '输入主机地址与房间码后连接'
        game_state.mp_notice_color = (200, 200, 200)
    try:
        from utils import start_ime_input
        start_ime_input()
    except Exception:
        pass
    return True


MP_JOIN_FIELD_ATTRS = ('mp_host_address', 'mp_port', 'mp_room_input',
                       'mp_player_name', 'mp_room_password_input')
MP_JOIN_FIELD_LIMITS = (64, 5, 12, 16, 16)


def append_join_field_text(game_state, text):
    """向加入房间表单当前输入框追加文本（供 TEXTINPUT / 中文输入法提交使用）。"""
    try:
        field = int(getattr(game_state, 'mp_join_field', 0) or 0)
    except (TypeError, ValueError):
        field = 0
    field = max(0, min(len(MP_JOIN_FIELD_ATTRS) - 1, field))
    cleaned = str(text or '').replace('\n', '').replace('\r', '').replace('\t', '')
    if not cleaned:
        return False
    attr = MP_JOIN_FIELD_ATTRS[field]
    current = str(getattr(game_state, attr, '') or '')
    limit = MP_JOIN_FIELD_LIMITS[field]
    appended = False
    for ch in cleaned:
        if not ch.isprintable():
            continue
        if field == 1 and not ch.isdigit():
            continue
        if len(current) >= limit:
            break
        current += ch
        appended = True
    if appended:
        setattr(game_state, attr, current)
    return appended


def stop_session(game_state):
    """关闭本地主机或客户端连接并清理大厅状态。"""
    client = getattr(game_state, 'mp_client', None)
    server = getattr(game_state, 'mp_server', None)
    cancel_reconnect(game_state)
    game_state.mp_client = None
    game_state.mp_server = None
    if client is not None:
        try:
            client.close()
        except Exception:
            pass
    if server is not None:
        try:
            server.stop()
        except Exception:
            pass
    game_state.mp_players = []
    game_state.mp_room_code = ''
    game_state.mp_room_password = ''
    game_state.mp_room_has_password = False
    game_state.mp_password_modal_active = False
    game_state.mp_password_input = ''
    game_state.mp_password_ime_text = ''
    game_state.mp_password_last_textinput_ts = 0
    game_state.mp_join_ime_text = ''
    game_state.mp_join_last_textinput_ts = 0
    game_state.chat_ime_text = ''
    game_state.chat_ime_active = False
    game_state.chat_last_textinput_ts = 0
    try:
        from utils import stop_ime_input
        stop_ime_input()
    except Exception:
        pass
    game_state.mp_latency_ms = None
    game_state.mp_notice_text = ''
    game_state.multiplayer_role = None
    game_state.multiplayer_pending_role = None
    game_state.local_player_id = 'player'
    game_state.mp_local_ready = False
    return True
