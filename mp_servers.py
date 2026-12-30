# -*- coding: utf-8 -*-
"""联机服务器信息本地保存：记住连接过的服务器，断线后无需重新输入。"""
import json
import os
import time

from settings import DATA_DIR
from utils import atomic_write_json

MP_SERVERS_FILE = os.path.join(DATA_DIR, 'config', 'mp_servers.json')
MAX_SAVED_SERVERS = 5


def _normalize_entry(item):
    if not isinstance(item, dict):
        return None
    host = str(item.get('host') or '').strip()
    if not host:
        return None
    return {
        'host': host[:64],
        'port': str(item.get('port') or '7777').strip()[:5] or '7777',
        'room_code': str(item.get('room_code') or '').strip().upper()[:12],
        'password': str(item.get('password') or '')[:16],
        'player_name': (str(item.get('player_name') or '').strip() or '冒险者')[:16],
        'class_name': str(item.get('class_name') or 'warrior')[:32],
        'saved_at': int(item.get('saved_at') or 0),
    }


def list_saved_servers():
    """读取已保存的服务器列表（最近保存的在最前）。"""
    try:
        with open(MP_SERVERS_FILE, 'r', encoding='utf-8') as f:
            data = json.load(f)
    except Exception:
        return []
    servers = data.get('servers') if isinstance(data, dict) else data
    if not isinstance(servers, list):
        return []
    result = []
    for item in servers:
        entry = _normalize_entry(item)
        if entry is not None:
            result.append(entry)
    return result[:MAX_SAVED_SERVERS]


def get_last_server():
    servers = list_saved_servers()
    return servers[0] if servers else None


def save_server(host, port='7777', room_code='', password='',
                player_name='冒险者', class_name='warrior'):
    """保存或更新服务器信息；相同 host/port/room_code 视为同一服务器并移到最前。"""
    host = str(host or '').strip()
    if not host:
        return False, '主机地址不能为空'
    port = str(port or '7777').strip() or '7777'
    entry = _normalize_entry({
        'host': host,
        'port': port,
        'room_code': room_code,
        'password': password,
        'player_name': player_name,
        'class_name': class_name,
        'saved_at': int(time.time()),
    })
    servers = [
        s for s in list_saved_servers()
        if not (s['host'] == entry['host'] and s['port'] == entry['port']
                and s['room_code'] == entry['room_code'])
    ]
    servers.insert(0, entry)
    servers = servers[:MAX_SAVED_SERVERS]
    try:
        atomic_write_json(MP_SERVERS_FILE, {'version': 1, 'servers': servers})
    except Exception as exc:
        return False, f'保存失败: {exc}'
    return True, entry


def apply_server_to_state(game_state, server):
    """把保存的服务器信息填入加入房间表单。"""
    if not server:
        return False
    game_state.mp_host_address = server.get('host', '127.0.0.1')
    game_state.mp_port = str(server.get('port', '7777'))
    game_state.mp_room_input = server.get('room_code', '')
    game_state.mp_room_password_input = server.get('password', '')
    if server.get('player_name'):
        game_state.mp_player_name = server.get('player_name')
    if server.get('class_name'):
        game_state.mp_client_class = server.get('class_name')
    return True


def refresh_saved_servers(game_state):
    """刷新 GameState 上缓存的已保存服务器列表（供菜单/界面展示）。"""
    servers = list_saved_servers()
    game_state.mp_saved_servers = servers
    return servers
