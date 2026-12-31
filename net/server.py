# -*- coding: utf-8 -*-
"""主机权威 TCP 服务器（网络同步层）。

职责：
- 接受客户端连接与房间校验；
- 通过 apply_command 在权威 GameState 上执行客户端命令；
- 把命令结果与完整状态快照广播给所有客户端；
- 心跳检测与断线清理。
"""
import secrets
import socket
import threading
import time

from game_commands import CommandResult, apply_command
from net.protocol import (PROTOCOL_VERSION, ProtocolError, make_error,
                          make_ping, make_pong, pack_message,
                          unpack_messages)
from net.sync import (compute_snapshot_delta, encode_snapshot_payload,
                      serialize_game_state)


class ClientSession:
    """单个客户端连接会话。"""

    def __init__(self, sock, address, server):
        self.sock = sock
        self.address = address
        self.server = server
        self.player_id = None
        self.name = ''
        self.class_name = 'warrior'
        self.level = 1
        self.actor_id = server.remote_actor_id
        self.ready = False
        self.registered = False
        self.alive = True
        self.reconnect_token = ''
        self.superseded = False
        self.is_owner = False
        self.last_seen = time.time()
        self.last_snapshot = None
        self.last_snapshot_seq = 0
        self._send_lock = threading.Lock()

    def send(self, message):
        if not self.alive:
            return False
        try:
            data = pack_message(message)
        except ProtocolError:
            self.alive = False
            return False
        return self.send_raw(data)

    def send_raw(self, data):
        if not self.alive:
            return False
        try:
            with self._send_lock:
                self.sock.sendall(data)
            return True
        except OSError:
            self.alive = False
            return False

    def close(self):
        self.alive = False
        try:
            self.sock.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass
        try:
            self.sock.close()
        except OSError:
            pass

    def to_info(self):
        return {
            'player_id': self.player_id,
            'name': self.name,
            'actor_id': self.actor_id,
            'ready': self.ready,
            'class_name': self.class_name,
            'level': self.level,
            'is_owner': bool(self.is_owner),
            'host': bool(self.is_owner and getattr(self.server, 'dedicated', False)),
        }


class GameServer:
    """单房间主机权威服务器。"""

    def __init__(self, game_state, host='127.0.0.1', port=0, room_code=None,
                 max_clients=4, remote_actor_id=None, password='',
                 heartbeat_interval=10.0, client_timeout=30.0,
                 turn_time_limit=30.0, turn_timer_interval=0.25,
                 dedicated=False, auto_start=False,
                 on_snapshot=None, on_command_result=None, on_client_event=None):
        self.game_state = game_state
        self.host = host
        self.port = port
        self.room_code = room_code or secrets.token_hex(3).upper()
        self.password = str(password or '')[:16]
        self.max_clients = max(1, int(max_clients))
        # None 表示每个客户端使用独立 actor_id（player_2/player_3...）
        self.remote_actor_id = remote_actor_id
        self.heartbeat_interval = max(0.05, float(heartbeat_interval))
        self.client_timeout = max(0.2, float(client_timeout))
        self.turn_time_limit = max(3.0, float(turn_time_limit))
        self.turn_timer_interval = max(0.05, float(turn_timer_interval))
        self.dedicated = bool(dedicated)
        self.auto_start = bool(auto_start)
        # 专用服务端房间清空后重置用的初始配置
        self._initial_floor = max(1, int(getattr(game_state, 'dungeon_floor', 1) or 1))
        self._initial_game_mode = getattr(game_state, 'game_mode', 'normal') or 'normal'
        try:
            game_state.mp_turn_time_limit = self.turn_time_limit
        except Exception:
            pass
        self._turn_timer_thread = None
        self._turn_timer_key = None
        self._turn_timeout_counts = {}
        # 主动状态广播节流合并：短时间内的多次 broadcast_state 合并为最新一次
        self.state_broadcast_delay = 0.02
        self._state_broadcast_lock = threading.Lock()
        self._pending_state_broadcast = None
        self._state_broadcast_timer = None
        self.on_snapshot = on_snapshot
        self.on_command_result = on_command_result
        self.on_client_event = on_client_event

        self._state_lock = threading.RLock()
        self._clients_lock = threading.RLock()
        self._sessions = {}
        self._reconnect_tokens = {}
        self.reconnect_ttl = 120.0
        self._next_player_number = 2
        self._seq = 0
        self._running = False
        self._server_socket = None
        self._accept_thread = None
        self._heartbeat_thread = None
        self._stop_event = threading.Event()
        self._threads = []

    # ===== 生命周期 =====

    def start(self):
        if self._running:
            return self
        server_sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        server_sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        server_sock.bind((self.host, self.port))
        server_sock.listen(max(1, self.max_clients))
        server_sock.settimeout(0.2)
        self._server_socket = server_sock
        self.port = server_sock.getsockname()[1]
        self._running = True
        self._stop_event.clear()
        if self.dedicated:
            self._refresh_mp_save_slots()
        self._accept_thread = threading.Thread(
            target=self._accept_loop, name='game-server-accept', daemon=True)
        self._accept_thread.start()
        self._heartbeat_thread = threading.Thread(
            target=self._heartbeat_loop, name='game-server-heartbeat', daemon=True)
        self._heartbeat_thread.start()
        self._turn_timer_thread = threading.Thread(
            target=self._turn_timer_loop, name='game-server-turn-timer', daemon=True)
        self._turn_timer_thread.start()
        return self

    def stop(self):
        self._running = False
        self._stop_event.set()
        sock = self._server_socket
        self._server_socket = None
        if sock is not None:
            try:
                sock.close()
            except OSError:
                pass
        with self._clients_lock:
            sessions = list(self._sessions.values())
            self._sessions.clear()
            self._reconnect_tokens.clear()
        for session in sessions:
            session.close()
        for thread in [self._accept_thread, self._heartbeat_thread, self._turn_timer_thread] + list(self._threads):
            if thread is not None and thread.is_alive() and thread is not threading.current_thread():
                thread.join(timeout=1.0)

    @property
    def address(self):
        return (self.host, self.port)

    @property
    def seq(self):
        with self._state_lock:
            return self._seq

    # ===== 对外查询 =====

    def get_players(self):
        with self._clients_lock:
            return [s.to_info() for s in self._sessions.values() if s.registered]

    def set_password(self, password):
        """设置/清除房间密码并通知所有客户端刷新房间信息。"""
        self.password = str(password or '')[:16]
        self._broadcast_players()
        return self.password

    def kick_player(self, player_id, reason='你已被房主移出房间'):
        """房主移出指定玩家，并立即失效其重连令牌。"""
        with self._clients_lock:
            session = self._sessions.get(player_id)
            if session is None:
                return False
            session.reconnect_token = ''
            stale_tokens = [t for t, rec in self._reconnect_tokens.items()
                            if rec.get('player_id') == player_id]
            for token in stale_tokens:
                self._reconnect_tokens.pop(token, None)
        try:
            session.send(make_error('kicked', reason))
        except Exception:
            pass
        self._remove_session(session)
        return True

    def build_snapshot(self):
        with self._state_lock:
            self._refresh_turn_timer_locked()
            return serialize_game_state(self.game_state)

    def _make_snapshot_message_locked(self, session, seq, snapshot,
                                      force_full=False, compress=True):
        """为指定会话生成增量+压缩快照消息（无会话时返回完整明文消息）。"""
        message = {'type': 'snapshot', 'seq': seq, 'server_time': time.time()}
        if session is None:
            message['snapshot'] = snapshot
            return message
        prev = getattr(session, 'last_snapshot', None)
        prev_seq = int(getattr(session, 'last_snapshot_seq', 0) or 0)
        if force_full or prev is None:
            body = {'snapshot': snapshot}
        else:
            delta = compute_snapshot_delta(prev, snapshot)
            if delta is None:
                body = {'unchanged': True}
            else:
                body = {'delta': delta, 'base_seq': prev_seq}
        session.last_snapshot = snapshot
        session.last_snapshot_seq = seq
        if body.get('unchanged'):
            message.update(body)
        elif compress:
            message['encoding'] = 'zlib+base64'
            message['payload'] = encode_snapshot_payload(body)
        else:
            message.update(body)
        return message

    def _broadcast_snapshot_locked(self, seq, snapshot, compress=True):
        """按会话计算增量并广播快照；调用方需持有 _state_lock。"""
        with self._clients_lock:
            sessions = list(self._sessions.values())
        for session in sessions:
            if not session.registered or not session.alive:
                continue
            message = self._make_snapshot_message_locked(
                session, seq, snapshot, compress=compress)
            session.send(message)

    def build_snapshot_message(self, session=None):
        with self._state_lock:
            self._refresh_turn_timer_locked()
            snapshot = serialize_game_state(self.game_state)
            seq = self._seq
            if session is not None:
                return self._make_snapshot_message_locked(
                    session, seq, snapshot, force_full=True, compress=True)
            return {
                'type': 'snapshot',
                'seq': seq,
                'server_time': time.time(),
                'snapshot': snapshot,
            }

    def _schedule_state_broadcast(self, seq, snapshot):
        with self._state_broadcast_lock:
            self._pending_state_broadcast = (seq, snapshot)
            if self._state_broadcast_timer is None or not self._state_broadcast_timer.is_alive():
                timer = threading.Timer(self.state_broadcast_delay, self._flush_state_broadcast)
                timer.daemon = True
                self._state_broadcast_timer = timer
                timer.start()

    def _flush_state_broadcast(self):
        with self._state_broadcast_lock:
            pending = self._pending_state_broadcast
            self._pending_state_broadcast = None
            self._state_broadcast_timer = None
        if pending is None or not self._running:
            return
        seq, snapshot = pending
        with self._state_lock:
            # 已有更新的命令快照广播过时，丢弃旧状态避免覆盖新快照
            if seq < self._seq:
                return
            self._broadcast_snapshot_locked(seq, snapshot)

    def broadcast_state(self):
        """主动广播当前权威状态（用于大厅开始游戏、玩家离开等，短时合并节流）。"""
        with self._state_lock:
            self._refresh_turn_timer_locked()
            self._seq += 1
            snapshot = serialize_game_state(self.game_state)
            message = {
                'type': 'snapshot',
                'seq': self._seq,
                'server_time': time.time(),
                'snapshot': snapshot,
            }
            self._schedule_state_broadcast(self._seq, snapshot)
            if callable(self.on_snapshot):
                try:
                    self.on_snapshot(message)
                except Exception:
                    pass
            return message

    def sync_after_multiplayer_load(self):
        """房主读取联机存档后：把存档角色重新绑定到当前在线会话并广播权威快照。"""
        with self._clients_lock:
            sessions = [s for s in self._sessions.values() if s.registered]
        with self._state_lock:
            gs = self.game_state
            players = getattr(gs, 'players', None)
            if not isinstance(players, dict):
                players = {}
                gs.players = players
            # 会话顺序：房主优先，其次按连接顺序，确保房主拿到存档中的主角色
            ordered = [s for _, s in sorted(
                enumerate(sessions),
                key=lambda pair: (0 if getattr(pair[1], 'is_owner', False) else 1, pair[0]))]
            claimed = {s.actor_id for s in ordered if s.actor_id in players}
            saved_order = [aid for aid in (getattr(gs, 'turn_order', None) or [])
                           if aid in players and aid not in claimed]
            for aid in list(players.keys()):
                if aid not in claimed and aid not in saved_order:
                    saved_order.append(aid)
            local_id = str(getattr(gs, 'local_player_id', 'player') or 'player')
            turn_order = list(getattr(gs, 'turn_order', None) or [])
            # 存档角色优先复用：会话 actor_id 与存档不一致时，把存档角色改绑到当前会话
            for session in ordered:
                if session.actor_id in players:
                    continue
                if not saved_order:
                    break
                old_id = saved_order.pop(0)
                if old_id == session.actor_id:
                    continue
                player = players.pop(old_id, None)
                if player is None:
                    continue
                bind_player = getattr(gs, '_bind_player', None)
                if callable(bind_player):
                    bind_player(player, actor_id=session.actor_id, make_local=False)
                else:
                    players[session.actor_id] = player
                    player.actor_id = session.actor_id
                if local_id == old_id:
                    local_id = session.actor_id
                    gs.local_player_id = local_id
                    if getattr(gs, 'player', None) is player:
                        gs.player = player
                turn_order = [session.actor_id if pid == old_id else pid for pid in turn_order]
                if getattr(gs, 'current_actor_id', None) == old_id:
                    gs.current_actor_id = session.actor_id
            if turn_order:
                gs.turn_order = [pid for pid in turn_order if pid in players]
            if getattr(gs, 'current_actor_id', None) not in players:
                gs.current_actor_id = local_id if local_id in players else next(iter(players), 'player')
            # 存档角色少于在线人数时才补建新角色
            for session in ordered:
                if session.actor_id not in players:
                    self._ensure_actor_player(session, {
                        'name': session.name,
                        'class_name': session.class_name,
                    })
            # 清理未被任何在线会话接管的存档角色，避免读档后多出无法操作的幽灵队友
            keep_ids = {s.actor_id for s in ordered}
            if local_id in players:
                keep_ids.add(local_id)
            stale = [aid for aid in list(players.keys()) if aid not in keep_ids]
            for aid in stale:
                players.pop(aid, None)
            if stale:
                gs.turn_order = [pid for pid in (getattr(gs, 'turn_order', None) or []) if pid in players]
            self._seq += 1
            snapshot = serialize_game_state(self.game_state)
            message = {
                'type': 'snapshot',
                'seq': self._seq,
                'server_time': time.time(),
                'snapshot': snapshot,
            }
            self._broadcast_snapshot_locked(self._seq, snapshot)
        if callable(self.on_snapshot):
            try:
                self.on_snapshot(message)
            except Exception:
                pass
        return message

    # ===== 回合倒计时（权威端） =====

    def _is_coop_battle_active(self):
        gs = self.game_state
        if getattr(gs, 'state', None) != 'game':
            return False
        if not getattr(gs, 'battle_active', False):
            return False
        checker = getattr(gs, 'is_coop_battle', None)
        return bool(checker()) if callable(checker) else False

    def _refresh_turn_timer_locked(self, now=None, reset=False):
        """同步权威回合倒计时；返回 True 表示截止时间被重置。"""
        gs = self.game_state
        now = time.time() if now is None else now
        if not self._is_coop_battle_active():
            if getattr(gs, 'mp_turn_deadline', 0) or self._turn_timer_key is not None:
                gs.mp_turn_deadline = 0.0
                gs.mp_turn_actor_id = ''
                self._turn_timer_key = None
                self._turn_timeout_counts.clear()
            return False
        players = getattr(gs, 'players', {}) or {}
        # 若当前行动者已倒下，先把回合推进到存活玩家，避免倒计时卡在阵亡角色身上
        if hasattr(gs, 'ensure_alive_current_actor'):
            gs.ensure_alive_current_actor()
        alive_ids = tuple(sorted(
            pid for pid, p in players.items()
            if p is not None and not p.is_dead()))
        if hasattr(gs, 'get_enemies'):
            enemy_ids = tuple(id(e) for e in gs.get_enemies() if e is not None)
        else:
            enemy = getattr(gs, 'current_enemy', None)
            enemy_ids = (id(enemy),) if enemy is not None else ()
        signature = (
            enemy_ids,
            alive_ids,
            getattr(gs, 'dungeon_floor', 0),
            getattr(gs, 'game_mode', None),
        )
        deadline = float(getattr(gs, 'mp_turn_deadline', 0.0) or 0.0)
        if reset or signature != self._turn_timer_key or deadline <= 0:
            if signature != self._turn_timer_key:
                self._turn_timeout_counts.clear()
            self._turn_timer_key = signature
            limit = max(3.0, float(getattr(gs, 'mp_turn_time_limit', self.turn_time_limit)
                                   or self.turn_time_limit))
            gs.mp_turn_time_limit = limit
            gs.mp_turn_deadline = now + limit
            gs.mp_turn_actor_id = getattr(gs, 'current_actor_id', '')
            return True
        return False

    def _turn_timer_loop(self):
        while self._running:
            if self._stop_event.wait(self.turn_timer_interval):
                break
            try:
                self._check_turn_timeout()
            except Exception:
                pass

    def _check_turn_timeout(self):
        now = time.time()
        actor_id = None
        action_type = 'attack'
        actor_name = ''
        with self._state_lock:
            gs = self.game_state
            self._refresh_turn_timer_locked(now)
            if not self._is_coop_battle_active():
                return
            deadline = float(getattr(gs, 'mp_turn_deadline', 0.0) or 0.0)
            if deadline <= 0 or now < deadline:
                return
            actor_id = getattr(gs, 'current_actor_id', '')
            get_player = getattr(gs, 'get_player', None)
            actor = get_player(actor_id) if callable(get_player) else None
            if actor is None or actor.is_dead():
                gs.mp_turn_deadline = 0.0
                # 当前行动者已倒下：推进到存活玩家并重置倒计时
                if hasattr(gs, 'ensure_alive_current_actor') and gs.ensure_alive_current_actor():
                    self._refresh_turn_timer_locked(reset=True)
                return
            actor_name = getattr(actor, 'name', actor_id)
            action_type = 'defend' if actor.hp < actor.max_hp * 0.35 else 'attack'
            action_label = '防御' if action_type == 'defend' else '普通攻击'
            count = self._turn_timeout_counts.get(actor_id, 0) + 1
            self._turn_timeout_counts[actor_id] = count
            gs.add_log(
                f"⏱ {actor_name} 行动超时，系统自动执行{action_label}（连续超时 {count} 次）",
                (255, 200, 100))
            # 先清空截止时间，避免自动行动结算期间重复触发
            gs.mp_turn_deadline = 0.0
        command = {'type': 'combat_action', 'action_type': action_type, 'skill_index': 0}
        self.apply_local_command(command, actor_id=actor_id)

    # ===== 命令执行（权威端） =====

    def apply_local_command(self, command, actor_id='player'):
        """房主本地命令：与远程命令走同一权威结算与广播路径。"""
        with self._state_lock:
            result = apply_command(self.game_state, command, actor_id)
            command_type = command.get('type') if isinstance(command, dict) else command
            if command_type in ('combat_action', 'combat_item_action') and result.ok:
                self._turn_timeout_counts.pop(actor_id, None)
            self._refresh_turn_timer_locked(
                reset=(command_type in ('combat_action', 'combat_item_action') and result.ok))
            self._seq += 1
            snapshot = serialize_game_state(self.game_state)
            snapshot_message = {
                'type': 'snapshot',
                'seq': self._seq,
                'server_time': time.time(),
                'snapshot': snapshot,
            }
            event_message = {
                'type': 'game_event',
                'seq': self._seq,
                'event': 'command',
                'actor_id': actor_id,
                'command': command.get('type') if isinstance(command, dict) else command,
                'result': result.to_dict(),
            }
            self._broadcast(event_message)
            self._broadcast_snapshot_locked(self._seq, snapshot)
            if callable(self.on_command_result):
                try:
                    self.on_command_result(result)
                except Exception:
                    pass
            if callable(self.on_snapshot):
                try:
                    self.on_snapshot(snapshot_message)
                except Exception:
                    pass
            return result

    def _execute_remote_command(self, session, message):
        command = message.get('command')
        request_id = message.get('request_id')
        if isinstance(command, str):
            command = {'type': command}
        if not isinstance(command, dict):
            session.send(make_error('invalid_command', '命令必须是对象或字符串', request_id))
            return
        if command.get('type') in ('mp_start', 'mp_kick', 'mp_set_password', 'mp_save', 'mp_load'):
            result = self._handle_room_command(session, command)
            session.send({
                'type': 'command_result',
                'request_id': request_id,
                'seq': self._seq,
                'result': result.to_dict(),
            })
            return
        with self._state_lock:
            result = apply_command(self.game_state, command, session.actor_id)
            command_type = command.get('type')
            if command_type in ('combat_action', 'combat_item_action') and result.ok:
                self._turn_timeout_counts.pop(session.actor_id, None)
            self._refresh_turn_timer_locked(
                reset=(command_type in ('combat_action', 'combat_item_action') and result.ok))
            self._seq += 1
            seq = self._seq
            snapshot = serialize_game_state(self.game_state)
            snapshot_message = {
                'type': 'snapshot',
                'seq': seq,
                'server_time': time.time(),
                'snapshot': snapshot,
            }
            event_message = {
                'type': 'game_event',
                'seq': seq,
                'event': 'command',
                'actor_id': session.actor_id,
                'player_id': session.player_id,
                'command': command.get('type'),
                'result': result.to_dict(),
            }
            # 先广播事件与快照，再返回命令结果，确保客户端收到结果时本地状态已更新
            self._broadcast(event_message)
            self._broadcast_snapshot_locked(seq, snapshot)
            session.send({
                'type': 'command_result',
                'request_id': request_id,
                'seq': seq,
                'result': result.to_dict(),
            })
            if callable(self.on_command_result):
                try:
                    self.on_command_result(result)
                except Exception:
                    pass
            if callable(self.on_snapshot):
                try:
                    self.on_snapshot(snapshot_message)
                except Exception:
                    pass

    # ===== 无头专用服务端房间控制 =====

    def _refresh_mp_save_slots(self):
        """刷新服务端磁盘上的联机存档槽位信息，供客户端大厅/存读档界面展示。"""
        if not self.dedicated:
            return
        try:
            from save_manager import list_mp_slots
            self.game_state.mp_save_slots = list_mp_slots()
        except Exception:
            pass

    def _reset_dedicated_room(self):
        """无头专用服务端：最后一名玩家离开后把房间重置为干净大厅，便于下一批玩家重新开始。"""
        if not self.dedicated:
            return False
        with self._clients_lock:
            if any(s.registered for s in self._sessions.values()):
                return False
        with self._state_lock:
            gs = self.game_state
            if getattr(gs, 'state', None) == 'multiplayer_lobby' \
                    and not getattr(gs, 'players', None) \
                    and not getattr(gs, 'battle_active', False):
                return False
            gs.state = 'multiplayer_lobby'
            gs.active_menu = None
            gs.in_village = False
            gs.battle_active = False
            gs.in_battle = False
            gs.player_turn = True
            gs.turn_count = 0
            gs.game_over = False
            gs.ending_type = None
            gs.current_enemy = None
            gs.enemies = []
            gs.room_choices = []
            gs.pending_random_event = None
            gs.event_result_text = None
            gs.event_result_title = None
            gs.players = {}
            gs.player = None
            gs.local_player_id = 'player'
            gs.turn_order = []
            gs.current_actor_id = 'player'
            gs.dungeon_floor = self._initial_floor
            gs.enemies_defeated_floor = 0
            gs.total_kills = 0
            gs.boss_kills = 0
            gs.total_gold = 0
            gs.current_region = 'main'
            gs.region_kills = 0
            gs.map_unlocked = False
            gs.village_quest = None
            gs.chat_messages = []
            gs.log_messages = []
            gs.game_mode = self._initial_game_mode
            gs._ending_shown = False
            gs._run_recorded = False
            gs.mp_turn_deadline = 0.0
            gs.mp_turn_actor_id = ''
            gs.mp_turn_timeout_counts = {}
            self._turn_timer_key = None
            self._turn_timeout_counts.clear()
            try:
                gs.ensure_village_quest()
            except Exception:
                pass
            try:
                gs.refresh_shop()
            except Exception:
                pass
            self._refresh_mp_save_slots()
        return True

    def _start_game_from_server(self, require_ready=True):
        """由服务端/房主命令开始游戏：校验准备状态并广播权威状态。"""
        with self._clients_lock:
            sessions = [s for s in self._sessions.values() if s.registered and s.alive]
        if require_ready:
            # 无头专用服务端的房主没有单独的「准备」操作，视为已准备
            unready = [s for s in sessions
                       if not s.ready and not (self.dedicated and s.is_owner)]
            if unready:
                names = '、'.join(s.name or s.player_id for s in unready)
                return CommandResult(False, 'players_not_ready', f"还有玩家未准备：{names}")
        with self._state_lock:
            gs = self.game_state
            if getattr(gs, 'state', None) == 'game':
                return CommandResult(False, 'already_started', '游戏已经开始')
            gs.state = 'game'
            gs.active_menu = None
            gs.in_village = False
            gs.chat_messages = []
            if hasattr(gs, 'add_log'):
                gs.add_log("联机冒险开始！", (130, 230, 180))
        self.broadcast_state()
        return CommandResult(True, 'game_started', '游戏开始')

    def _handle_room_command(self, session, command):
        if self.dedicated and not getattr(session, 'is_owner', False):
            return CommandResult(False, 'not_owner', '只有房主可以执行该操作')
        cmd_type = command.get('type')
        if cmd_type == 'mp_start':
            return self._start_game_from_server(require_ready=True)
        if cmd_type == 'mp_kick':
            player_id = str(command.get('player_id') or '')
            if not player_id:
                return CommandResult(False, 'invalid_target', '缺少目标玩家')
            if player_id == session.player_id:
                return CommandResult(False, 'invalid_target', '不能移出自己')
            if not self.kick_player(player_id):
                return CommandResult(False, 'target_not_found', '目标玩家不存在')
            return CommandResult(True, 'kicked', '已移出玩家')
        if cmd_type == 'mp_set_password':
            new_password = str(command.get('password') or '').strip()[:16]
            self.set_password(new_password)
            return CommandResult(True, 'password_updated',
                                 '房间密码已更新', data={'has_password': bool(new_password)})
        if cmd_type == 'mp_save':
            return self._handle_save_command(command)
        if cmd_type == 'mp_load':
            return self._handle_load_command(command)
        return CommandResult(False, 'unknown_command', f'未知房间命令: {cmd_type}')

    @staticmethod
    def _parse_save_slot(command):
        try:
            slot = int(command.get('slot'))
        except (TypeError, ValueError):
            return None
        return slot if 0 <= slot < 3 else None

    def _handle_save_command(self, command):
        slot = self._parse_save_slot(command)
        if slot is None:
            return CommandResult(False, 'invalid_slot', '无效的存档槽位')
        from save_manager import save_mp_game
        with self._state_lock:
            gs = self.game_state
            if getattr(gs, 'state', None) != 'game':
                return CommandResult(False, 'not_in_game', '尚未开始游戏，无法存档')
            if getattr(gs, 'battle_active', False):
                return CommandResult(False, 'battle_active', '战斗中无法存档，请先结束战斗')
            try:
                ok, msg = save_mp_game(gs, slot)
            except Exception as exc:
                return CommandResult(False, 'save_failed', f'保存失败: {exc}')
        if not ok:
            return CommandResult(False, 'save_failed', str(msg))
        self._refresh_mp_save_slots()
        self.broadcast_state()
        return CommandResult(True, 'saved', f'已保存全队进度到联机槽位{slot + 1}',
                             data={'slot': slot})

    def _handle_load_command(self, command):
        slot = self._parse_save_slot(command)
        if slot is None:
            return CommandResult(False, 'invalid_slot', '无效的存档槽位')
        from save_manager import load_mp_game
        with self._state_lock:
            gs = self.game_state
            try:
                ok, msg = load_mp_game(gs, slot)
            except Exception as exc:
                return CommandResult(False, 'load_failed', f'读取失败: {exc}')
        if not ok:
            return CommandResult(False, 'load_failed', str(msg))
        self._refresh_mp_save_slots()
        self.sync_after_multiplayer_load()
        return CommandResult(True, 'loaded', f'已读取联机槽位{slot + 1}并同步全队',
                             data={'slot': slot})

    def _maybe_auto_start(self):
        if not (self.dedicated and self.auto_start):
            return False
        with self._clients_lock:
            sessions = [s for s in self._sessions.values() if s.registered and s.alive]
        if not sessions or not all(s.ready or (self.dedicated and s.is_owner) for s in sessions):
            return False
        with self._state_lock:
            if getattr(self.game_state, 'state', None) == 'game':
                return False
        result = self._start_game_from_server(require_ready=True)
        return bool(result.ok)

    # ===== 连接与消息循环 =====

    def _accept_loop(self):
        while self._running:
            sock = self._server_socket
            if sock is None:
                break
            try:
                client_sock, addr = sock.accept()
            except socket.timeout:
                continue
            except OSError:
                break
            client_sock.settimeout(0.5)
            session = ClientSession(client_sock, addr, self)
            thread = threading.Thread(
                target=self._client_reader, args=(session,),
                name=f'game-server-client-{addr}', daemon=True)
            self._threads.append(thread)
            thread.start()

    def _client_reader(self, session):
        buffer = b''
        try:
            while self._running and session.alive:
                try:
                    chunk = session.sock.recv(4096)
                except socket.timeout:
                    if session.registered and time.time() - session.last_seen > self.client_timeout:
                        session.send(make_error('timeout', '心跳超时'))
                        break
                    if not session.registered and time.time() - session.last_seen > self.client_timeout:
                        break
                    continue
                except OSError:
                    break
                if not chunk:
                    break
                session.last_seen = time.time()
                buffer += chunk
                try:
                    messages, buffer = unpack_messages(buffer)
                except ProtocolError as exc:
                    session.send(make_error('protocol_error', str(exc)))
                    break
                keep_going = True
                for message in messages:
                    if not self._handle_message(session, message):
                        keep_going = False
                        break
                if not keep_going:
                    break
        finally:
            self._remove_session(session)

    def _handle_message(self, session, message):
        msg_type = message.get('type')
        if msg_type == 'hello':
            return self._handle_hello(session, message)
        if not session.registered:
            session.send(make_error('not_registered', '请先发送 hello 完成握手'))
            return False
        if msg_type == 'ready':
            session.ready = bool(message.get('ready', True))
            self._broadcast_players()
            if callable(self.on_client_event):
                try:
                    self.on_client_event('ready', session.to_info())
                except Exception:
                    pass
            self._maybe_auto_start()
            return True
        if msg_type == 'command':
            self._execute_remote_command(session, message)
            return True
        if msg_type == 'ping':
            session.send(make_pong(message.get('server_time'), message.get('request_id')))
            return True
        if msg_type == 'pong':
            session.last_seen = time.time()
            return True
        if msg_type == 'snapshot_request':
            session.send(self.build_snapshot_message(session))
            return True
        if msg_type == 'leave':
            return False
        session.send(make_error('unknown_message', f'未知消息类型: {msg_type}',
                                message.get('request_id')))
        return True

    def _handle_hello(self, session, message):
        if session.registered:
            session.send(make_error('already_registered', '已经完成握手'))
            return True
        request_id = message.get('request_id')
        if message.get('protocol') != PROTOCOL_VERSION:
            session.send(make_error(
                'protocol_mismatch',
                f"协议版本不匹配: 服务器 {PROTOCOL_VERSION}, 客户端 {message.get('protocol')}",
                request_id))
            return False
        if message.get('room_code') and message.get('room_code') != self.room_code:
            session.send(make_error('invalid_room', '房间码错误', request_id))
            return False
        if self.password and str(message.get('password') or '') != self.password:
            session.send(make_error('invalid_password', '房间密码错误', request_id))
            return False

        # 尝试用断线重连令牌恢复原玩家身份与角色
        reconnect_token = str(message.get('reconnect_token') or '')
        saved = None
        if reconnect_token:
            with self._clients_lock:
                self._prune_reconnect_tokens_locked()
                saved = self._reconnect_tokens.pop(reconnect_token, None)
                if saved is None:
                    # 旧连接可能尚未处理 leave，直接接管仍活跃的同令牌会话
                    for active in self._sessions.values():
                        if active is not session and active.registered and \
                                active.reconnect_token == reconnect_token:
                            saved = {
                                'player_id': active.player_id,
                                'actor_id': active.actor_id,
                                'name': active.name,
                                'ready': active.ready,
                                'class_name': active.class_name,
                                'level': active.level,
                                'player_state': None,
                            }
                            break
        if saved and not self.dedicated \
                and saved.get('actor_id') == getattr(self.game_state, 'local_player_id', 'player'):
            saved = None

        if saved:
            new_token = secrets.token_urlsafe(18)
            old_session = None
            with self._clients_lock:
                old_session = self._sessions.get(saved['player_id'])
                if old_session is not None and old_session is not session:
                    old_session.superseded = True
                    old_session.reconnect_token = ''
                    self._sessions.pop(saved['player_id'], None)
                session.player_id = saved['player_id']
                session.name = saved.get('name') or session.player_id
                session.actor_id = saved['actor_id']
                session.ready = bool(saved.get('ready', False))
                if self.dedicated and saved.get('is_owner'):
                    for other in self._sessions.values():
                        if other is not session:
                            other.is_owner = False
                    session.is_owner = True
                else:
                    session.is_owner = False
                session.class_name = saved.get('class_name') or message.get('class_name') or 'warrior'
                try:
                    session.level = int(saved.get('level') or message.get('level') or 1)
                except (TypeError, ValueError):
                    session.level = 1
                session.reconnect_token = new_token
                session.registered = True
                self._sessions[session.player_id] = session
                players = [s.to_info() for s in self._sessions.values() if s.registered]
            if old_session is not None and old_session is not session:
                old_session.close()

            with self._state_lock:
                restored = self._restore_detached_player(session, saved.get('player_state'))
                if not restored:
                    self._ensure_actor_player(session, message)
                self._refresh_turn_timer_locked()
                self._refresh_mp_save_slots()
                snapshot = serialize_game_state(self.game_state)
                seq = self._seq
                session.last_snapshot = snapshot
                session.last_snapshot_seq = seq
            session.send({
                'type': 'welcome',
                'protocol': PROTOCOL_VERSION,
                'player_id': session.player_id,
                'name': session.name,
                'actor_id': session.actor_id,
                'room_code': self.room_code,
                'reconnect_token': new_token,
                'has_password': bool(self.password),
                'reconnected': True,
                'is_owner': bool(session.is_owner),
                'dedicated': bool(self.dedicated),
                'seq': seq,
                'server_time': time.time(),
                'players': players,
                'snapshot': snapshot,
            })
            self._broadcast({
                'type': 'player_joined',
                'player': session.to_info(),
                'players': self.get_players(),
            }, exclude=session)
            if callable(self.on_client_event):
                try:
                    info = session.to_info()
                    info['reconnected'] = True
                    self.on_client_event('joined', info)
                except Exception:
                    pass
            return True

        with self._clients_lock:
            if len(self._sessions) >= self.max_clients:
                session.send(make_error('room_full', '房间人数已满', request_id))
                return False
            while f'player_{self._next_player_number}' in self._sessions:
                self._next_player_number += 1
            session.player_id = f'player_{self._next_player_number}'
            self._next_player_number += 1
            session.name = str(message.get('name') or session.player_id)[:24]
            session.class_name = str(message.get('class_name') or 'warrior')[:32]
            try:
                session.level = max(1, int(message.get('level') or 1))
            except (TypeError, ValueError):
                session.level = 1
            # 默认使用独立 actor_id，保证每个客户端拥有独立角色
            session.actor_id = self.remote_actor_id or session.player_id
            session.ready = False
            session.reconnect_token = secrets.token_urlsafe(18)
            session.registered = True
            self._sessions[session.player_id] = session
            if self.dedicated:
                has_owner = any(s.is_owner for s in self._sessions.values() if s is not session)
                session.is_owner = not has_owner
            players = [s.to_info() for s in self._sessions.values() if s.registered]

        with self._state_lock:
            self._ensure_actor_player(session, message)
            self._refresh_turn_timer_locked()
            self._refresh_mp_save_slots()
            snapshot = serialize_game_state(self.game_state)
            seq = self._seq
            session.last_snapshot = snapshot
            session.last_snapshot_seq = seq
        session.send({
            'type': 'welcome',
            'protocol': PROTOCOL_VERSION,
            'player_id': session.player_id,
            'name': session.name,
            'actor_id': session.actor_id,
            'room_code': self.room_code,
            'reconnect_token': session.reconnect_token,
            'has_password': bool(self.password),
            'is_owner': bool(session.is_owner),
            'dedicated': bool(self.dedicated),
            'seq': seq,
            'server_time': time.time(),
            'players': players,
            'snapshot': snapshot,
        })
        self._broadcast({
            'type': 'player_joined',
            'player': session.to_info(),
            'players': self.get_players(),
        }, exclude=session)
        if callable(self.on_client_event):
            try:
                self.on_client_event('joined', session.to_info())
            except Exception:
                pass
        return True

    def _prune_reconnect_tokens_locked(self):
        now = time.time()
        expired = [token for token, record in self._reconnect_tokens.items()
                   if record.get('expires_at', 0) <= now]
        for token in expired:
            self._reconnect_tokens.pop(token, None)

    def _restore_detached_player(self, session, player_state):
        """断线重连时恢复原角色对象并重新绑定到权威 GameState。"""
        if not player_state:
            return False
        try:
            from save_manager import deserialize_player
            ok, player = deserialize_player(player_state)
        except Exception:
            return False
        if not ok or player is None:
            return False
        players = getattr(self.game_state, 'players', None)
        if isinstance(players, dict) and session.actor_id in players:
            return True
        bind_player = getattr(self.game_state, '_bind_player', None)
        if callable(bind_player):
            bind_player(player, actor_id=session.actor_id, make_local=False)
        elif isinstance(players, dict):
            players[session.actor_id] = player
            player.actor_id = session.actor_id
        else:
            return False
        if getattr(self.game_state, 'battle_active', False):
            turn_order = getattr(self.game_state, 'turn_order', None)
            if isinstance(turn_order, list) and session.actor_id not in turn_order \
                    and not player.is_dead():
                turn_order.append(session.actor_id)
        return True

    def _store_reconnect_record(self, session):
        """在会话断开前保存角色快照，供携带重连令牌的客户端恢复。"""
        if not session.registered or not session.reconnect_token:
            return
        if not self.dedicated and session.actor_id == getattr(self.game_state, 'local_player_id', 'player'):
            return
        player = None
        try:
            with self._state_lock:
                get_player = getattr(self.game_state, 'get_player', None)
                if callable(get_player):
                    player = get_player(session.actor_id)
                if player is None:
                    player = (getattr(self.game_state, 'players', None) or {}).get(session.actor_id)
                if player is None:
                    return
                from save_manager import serialize_player
                player_state = serialize_player(player)
        except Exception:
            return
        record = {
            'player_id': session.player_id,
            'actor_id': session.actor_id,
            'name': session.name,
            'ready': session.ready,
            'class_name': session.class_name,
            'level': session.level,
            'is_owner': bool(getattr(session, 'is_owner', False)),
            'player_state': player_state,
            'expires_at': time.time() + max(1.0, float(self.reconnect_ttl)),
        }
        with self._clients_lock:
            self._prune_reconnect_tokens_locked()
            self._reconnect_tokens[session.reconnect_token] = record

    def _ensure_actor_player(self, session, hello_message):
        """为远程客户端创建独立角色（与主机角色互不影响）。"""
        add_player = getattr(self.game_state, 'add_player', None)
        if add_player is None:
            return
        if session.actor_id in (getattr(self.game_state, 'players', None) or {}):
            return
        if not self.dedicated and session.actor_id == getattr(self.game_state, 'local_player_id', 'player'):
            return
        add_player(
            session.actor_id,
            char_class=hello_message.get('class_name') or 'warrior',
            name=session.name,
            make_local=False,
        )

    def _remove_session(self, session):
        if getattr(session, 'superseded', False):
            session.close()
            return
        was_registered = session.registered
        is_current = True
        with self._clients_lock:
            if session.player_id:
                if self._sessions.get(session.player_id) is session:
                    del self._sessions[session.player_id]
                else:
                    is_current = False
        if not is_current:
            session.close()
            return
        if was_registered and self._running:
            self._store_reconnect_record(session)
        promoted = None
        if was_registered and self.dedicated and getattr(session, 'is_owner', False):
            with self._clients_lock:
                remaining = [s for s in self._sessions.values() if s.registered]
                if remaining:
                    remaining[0].is_owner = True
                    promoted = remaining[0]
        session.close()
        if was_registered:
            removed_player = False
            if self._running:
                with self._state_lock:
                    remove_player = getattr(self.game_state, 'remove_player', None)
                    if remove_player is not None:
                        removed_player = remove_player(session.actor_id)
            self._broadcast({
                'type': 'player_left',
                'player_id': session.player_id,
                'players': self.get_players(),
            })
            if removed_player and self._running:
                self.broadcast_state()
            if promoted is not None:
                self._broadcast_players()
            if self._running:
                self._maybe_auto_start()
                self._reset_dedicated_room()
            if callable(self.on_client_event):
                try:
                    self.on_client_event('left', {'player_id': session.player_id})
                except Exception:
                    pass

    def _broadcast(self, message, exclude=None):
        data = pack_message(message)
        with self._clients_lock:
            sessions = list(self._sessions.values())
        for session in sessions:
            if exclude is not None and session is exclude:
                continue
            if not session.alive:
                continue
            if not session.send_raw(data):
                self._remove_session(session)

    def _broadcast_players(self):
        self._broadcast({
            'type': 'players',
            'players': self.get_players(),
            'has_password': bool(self.password),
        })

    def _heartbeat_loop(self):
        while self._running:
            if self._stop_event.wait(self.heartbeat_interval):
                break
            now = time.time()
            with self._clients_lock:
                sessions = list(self._sessions.values())
            stale = []
            for session in sessions:
                if now - session.last_seen > self.client_timeout:
                    stale.append(session)
                else:
                    session.send(make_ping(now))
            for session in stale:
                session.send(make_error('timeout', '心跳超时'))
                self._remove_session(session)
