# -*- coding: utf-8 -*-
"""TCP 客户端（网络同步层）。

客户端职责：
- 连接主机并完成 hello / welcome 握手；
- 发送命令并等待权威结果；
- 接收权威快照并应用到本地 GameState；
- 处理事件回调、心跳与断线通知。
"""
import socket
import threading
import time

from game_commands import CommandResult
from net.protocol import (PROTOCOL_VERSION, ProtocolError, make_ping,
                          recv_message, send_message, unpack_messages)
from net.sync import (apply_snapshot_delta, decode_snapshot_payload,
                      deserialize_game_state)


class NetworkError(Exception):
    """网络层通用错误。"""


class GameClient:
    def __init__(self, host, port, name='玩家', room_code=None, actor_id=None,
                 local_state=None, class_name='warrior', connect_timeout=5.0,
                 on_snapshot=None, on_event=None, on_disconnect=None,
                 on_error=None, password=''):
        self.host = host
        self.port = int(port)
        self.name = name
        self.room_code = room_code
        self.class_name = class_name or 'warrior'
        self.password = str(password or '')[:16]
        self.requested_actor_id = actor_id
        self.local_state = local_state
        self.connect_timeout = float(connect_timeout)
        self.on_snapshot = on_snapshot
        self.on_event = on_event
        self.on_disconnect = on_disconnect
        self.on_error = on_error

        self.sock = None
        self.connected = False
        self.player_id = None
        self.actor_id = None
        self.reconnect_token = ''
        self.server_room_code = None
        self.players = []
        self.seq = 0
        self.last_snapshot = None
        self.last_snapshot_seq = 0
        self.last_error = None
        self._reader_thread = None
        self._running = False
        self._send_lock = threading.Lock()
        self._state_lock = threading.RLock()
        self._pending_lock = threading.Lock()
        self._pending = {}
        self._next_request_id = 1
        self._snapshot_cond = threading.Condition()
        self._closed_event = threading.Event()

    # ===== 连接与断开 =====

    def connect(self):
        if self.connected:
            return self.welcome_message
        self._closed_event.clear()
        sock = socket.create_connection((self.host, self.port), timeout=self.connect_timeout)
        sock.settimeout(self.connect_timeout)
        self.sock = sock
        request_id = self._allocate_request_id()
        hello = {
            'type': 'hello',
            'protocol': PROTOCOL_VERSION,
            'name': self.name,
            'room_code': self.room_code,
            'class_name': self.class_name,
            'request_id': request_id,
        }
        try:
            player = getattr(self.local_state, 'player', None)
            hello['level'] = max(1, int(getattr(player, 'level', 1) or 1)) if player is not None else 1
        except Exception:
            hello['level'] = 1
        if self.password:
            hello['password'] = self.password
        if self.requested_actor_id:
            hello['actor_id'] = self.requested_actor_id
        if self.reconnect_token:
            hello['reconnect_token'] = self.reconnect_token
        try:
            send_message(sock, hello, self._send_lock)
            welcome = self._await_welcome(sock)
        except Exception:
            self._close_socket()
            raise
        self.welcome_message = welcome
        self.player_id = welcome.get('player_id')
        self.actor_id = welcome.get('actor_id')
        self.reconnect_token = welcome.get('reconnect_token') or self.reconnect_token
        self.server_room_code = welcome.get('room_code')
        self.players = list(welcome.get('players') or [])
        self.seq = int(welcome.get('seq', 0) or 0)
        snapshot = welcome.get('snapshot')
        if snapshot:
            if self.local_state is not None:
                self.local_state.local_player_id = self.player_id
            self._apply_snapshot(snapshot, self.seq, welcome.get('server_time'))
        sock.settimeout(0.5)
        self.connected = True
        self._running = True
        self._reader_thread = threading.Thread(
            target=self._reader_loop, name='game-client-reader', daemon=True)
        self._reader_thread.start()
        return welcome

    def _await_welcome(self, sock):
        deadline = time.time() + self.connect_timeout
        while time.time() < deadline:
            try:
                message = recv_message(sock)
            except socket.timeout:
                continue
            msg_type = message.get('type')
            if msg_type == 'welcome':
                return message
            if msg_type == 'error':
                self.last_error = message
                raise NetworkError(message.get('message') or message.get('code') or '连接被拒绝')
        raise NetworkError('等待 welcome 超时')

    def close(self, keep_reconnect=False):
        self._running = False
        self.connected = False
        sock = self.sock
        if sock is not None:
            try:
                send_message(sock, {'type': 'leave'}, self._send_lock)
            except Exception:
                pass
        self._close_socket()
        self._closed_event.set()
        self._fail_pending(NetworkError('连接已关闭'))
        if not keep_reconnect:
            self.reconnect_token = ''
        if self._reader_thread is not None and self._reader_thread.is_alive() and \
                self._reader_thread is not threading.current_thread():
            self._reader_thread.join(timeout=1.0)

    def reconnect(self, attempts=3, delay=0.5):
        """携带重连令牌重新握手，恢复原玩家身份并获取最新快照。"""
        self.close(keep_reconnect=True)
        last_exc = None
        for _ in range(max(1, int(attempts))):
            try:
                return self.connect()
            except Exception as exc:
                last_exc = exc
                time.sleep(max(0.0, float(delay)))
        raise NetworkError(f'重连失败: {last_exc}')

    def _close_socket(self):
        sock = self.sock
        self.sock = None
        if sock is not None:
            try:
                sock.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
            try:
                sock.close()
            except OSError:
                pass

    # ===== 发送与请求 =====

    def _allocate_request_id(self):
        with self._pending_lock:
            request_id = self._next_request_id
            self._next_request_id += 1
            return request_id

    def _send(self, message):
        sock = self.sock
        if not self.connected or sock is None:
            raise NetworkError('尚未连接服务器')
        try:
            send_message(sock, message, self._send_lock)
        except OSError as exc:
            raise NetworkError(f'发送失败: {exc}') from exc

    def send_command(self, command, wait=True, timeout=5.0):
        """发送玩法命令；wait=True 时等待权威 command_result 并返回 CommandResult。"""
        request_id = self._allocate_request_id()
        if isinstance(command, str):
            command = {'type': command}
        event = None
        if wait:
            event = threading.Event()
            with self._pending_lock:
                self._pending[request_id] = {'event': event, 'result': None, 'error': None}
        self._send({
            'type': 'command',
            'request_id': request_id,
            'command': command,
        })
        if not wait:
            return request_id
        if not event.wait(timeout):
            with self._pending_lock:
                self._pending.pop(request_id, None)
            raise TimeoutError('等待命令结果超时')
        with self._pending_lock:
            pending = self._pending.pop(request_id, None) or {}
        if pending.get('error'):
            raise NetworkError(pending['error'])
        result = pending.get('result') or {}
        color = result.get('color', [255, 255, 255])
        if isinstance(color, list):
            color = tuple(color)
        return CommandResult(
            ok=bool(result.get('ok', False)),
            code=result.get('code', ''),
            message=result.get('message', ''),
            color=color,
            data=result.get('data') or {},
        )

    def request_snapshot(self, timeout=5.0):
        before = self.seq
        self._send({'type': 'snapshot_request'})
        self.wait_for_snapshot(min_seq=before + 1, timeout=timeout)
        return self.last_snapshot

    def wait_for_snapshot(self, min_seq=None, timeout=5.0):
        """等待收到满足序号条件的新快照；返回最新快照。"""
        deadline = time.time() + timeout
        with self._snapshot_cond:
            while True:
                if self.last_snapshot is not None and (min_seq is None or self.seq >= min_seq):
                    return self.last_snapshot
                remaining = deadline - time.time()
                if remaining <= 0:
                    raise TimeoutError('等待快照超时')
                self._snapshot_cond.wait(remaining)

    def ping(self, timeout=3.0):
        request_id = self._allocate_request_id()
        event = threading.Event()
        with self._pending_lock:
            self._pending[request_id] = {'event': event, 'result': None, 'error': None}
        self._send(make_ping(time.time(), request_id))
        if not event.wait(timeout):
            with self._pending_lock:
                self._pending.pop(request_id, None)
            raise TimeoutError('心跳超时')
        with self._pending_lock:
            pending = self._pending.pop(request_id, None) or {}
        return pending.get('result')

    def set_ready(self, ready=True):
        self._send({'type': 'ready', 'ready': bool(ready)})

    # ===== 接收循环 =====

    def _reader_loop(self):
        buffer = b''
        try:
            while self._running and self.sock is not None:
                try:
                    chunk = self.sock.recv(4096)
                except socket.timeout:
                    continue
                except OSError:
                    break
                if not chunk:
                    break
                buffer += chunk
                try:
                    messages, buffer = unpack_messages(buffer)
                except ProtocolError as exc:
                    self._handle_error({'type': 'error', 'code': 'protocol_error',
                                        'message': str(exc)})
                    break
                for message in messages:
                    self._handle_message(message)
        finally:
            self._handle_disconnect()

    def _handle_message(self, message):
        msg_type = message.get('type')
        if msg_type == 'snapshot':
            seq = int(message.get('seq', 0) or 0)
            with self._state_lock:
                if self.last_snapshot is not None and seq < self.seq:
                    return
            payload = decode_snapshot_payload(message)
            if payload.get('unchanged'):
                with self._state_lock:
                    if seq >= self.seq:
                        self.seq = seq
                    self.last_snapshot_seq = max(self.last_snapshot_seq, seq)
                with self._snapshot_cond:
                    self._snapshot_cond.notify_all()
                return
            snapshot = payload.get('snapshot')
            if snapshot:
                self._apply_snapshot(snapshot, seq, payload.get('server_time', message.get('server_time')))
                return
            delta = payload.get('delta')
            if delta is not None:
                base_seq = int(payload.get('base_seq', message.get('base_seq', 0)) or 0)
                with self._state_lock:
                    base = self.last_snapshot
                    have_seq = self.last_snapshot_seq
                if base is None or base_seq != have_seq:
                    # 本地基础快照与服务端不一致，请求一次完整快照
                    try:
                        self._send({'type': 'snapshot_request'})
                    except NetworkError:
                        pass
                    return
                try:
                    full_snapshot = apply_snapshot_delta(base, delta)
                except Exception:
                    try:
                        self._send({'type': 'snapshot_request'})
                    except NetworkError:
                        pass
                    return
                self._apply_snapshot(full_snapshot, seq, payload.get('server_time', message.get('server_time')))
        elif msg_type == 'command_result':
            request_id = message.get('request_id')
            with self._pending_lock:
                pending = self._pending.get(request_id)
                if pending is not None:
                    pending['result'] = message.get('result') or {}
                    pending['event'].set()
        elif msg_type == 'game_event':
            self._emit(self.on_event, message)
        elif msg_type == 'players':
            self.players = list(message.get('players') or [])
            self._emit(self.on_event, message)
        elif msg_type == 'player_joined':
            self.players = list(message.get('players') or self.players)
            self._emit(self.on_event, message)
        elif msg_type == 'player_left':
            self.players = list(message.get('players') or [])
            self._emit(self.on_event, message)
        elif msg_type == 'ping':
            try:
                self._send({'type': 'pong', 'server_time': message.get('server_time'),
                            'request_id': message.get('request_id')})
            except NetworkError:
                pass
        elif msg_type == 'pong':
            request_id = message.get('request_id')
            with self._pending_lock:
                pending = self._pending.get(request_id)
                if pending is not None:
                    pending['result'] = message
                    pending['event'].set()
        elif msg_type == 'error':
            self._handle_error(message)

    def _apply_snapshot(self, snapshot, seq, server_time=None):
        with self._state_lock:
            if self.local_state is not None:
                local_snapshot = dict(snapshot)
                if self.player_id and self.player_id in (snapshot.get('players') or {}):
                    local_snapshot['local_player_id'] = self.player_id
                deserialize_game_state(self.local_state, local_snapshot)
                try:
                    if server_time is not None:
                        self.local_state.mp_server_time_offset = float(server_time) - time.time()
                except (TypeError, ValueError):
                    pass
            self.last_snapshot = snapshot
            self.last_snapshot_seq = seq
            if seq >= self.seq:
                self.seq = seq
        with self._snapshot_cond:
            self._snapshot_cond.notify_all()
        self._emit(self.on_snapshot, snapshot)

    def _handle_error(self, message):
        self.last_error = message
        request_id = message.get('request_id')
        if request_id is not None:
            with self._pending_lock:
                pending = self._pending.get(request_id)
                if pending is not None:
                    pending['error'] = message.get('message') or message.get('code') or '服务器错误'
                    pending['event'].set()
        self._emit(self.on_error, message)

    def _handle_disconnect(self):
        was_connected = self.connected
        self.connected = False
        self._running = False
        self._close_socket()
        self._closed_event.set()
        self._fail_pending(NetworkError('与服务器断开连接'))
        if was_connected:
            self._emit(self.on_disconnect, None)

    def _fail_pending(self, error):
        with self._pending_lock:
            pending_items = list(self._pending.values())
            self._pending.clear()
        for pending in pending_items:
            pending['error'] = str(error)
            pending['event'].set()

    @staticmethod
    def _emit(callback, *args):
        if callable(callback):
            try:
                callback(*args)
            except Exception:
                pass
