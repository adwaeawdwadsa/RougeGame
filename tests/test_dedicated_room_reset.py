# -*- coding: utf-8 -*-
"""无头专用服务端房间重置测试：玩家离开后房间回到大厅，重新加入可再次开始游戏。"""
import os
import tempfile
import time
import unittest

from tests.helpers import make_game

import save_manager
from action_dispatch import dispatch_action
from events import EventSystem
from game_state import GameState
from multiplayer_session import connect_client
from net.server import GameServer


def _wait_until(predicate, timeout=5.0, interval=0.02):
    deadline = time.time() + timeout
    while time.time() < deadline:
        if predicate():
            return True
        time.sleep(interval)
    return predicate()


class DedicatedRoomResetTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.old_mp_dir = save_manager.MP_SAVE_DIR
        save_manager.MP_SAVE_DIR = os.path.join(self.tmp.name, 'multiplayer')
        self._servers = []
        self._clients = []

    def tearDown(self):
        for client in self._clients:
            try:
                client.close()
            except Exception:
                pass
        for server in self._servers:
            try:
                server.stop()
            except Exception:
                pass
        save_manager.MP_SAVE_DIR = self.old_mp_dir
        self.tmp.cleanup()

    def _start(self, room_code='RST001'):
        server_state = make_game(0)
        server_state.state = 'multiplayer_lobby'
        server_state.mp_dedicated = True
        server = GameServer(server_state, host='127.0.0.1', port=0, room_code=room_code,
                            max_clients=4, dedicated=True, auto_start=False, password='')
        server.start()
        self._servers.append(server)
        return server, server_state

    def test_room_resets_when_last_player_leaves_and_can_start_again(self):
        server, server_state = self._start()
        owner_state = GameState(event_system=EventSystem())
        owner_client = connect_client(owner_state, '127.0.0.1', server.port, server.room_code,
                                      name='玩家A', class_name='warrior')
        self._clients.append(owner_client)
        dispatch_action('mp_start', owner_state, None, None, None)
        self.assertTrue(_wait_until(lambda: server_state.state == 'game'))
        server_state.dungeon_floor = 8

        # 最后一名玩家离开房间：服务端应重置为干净大厅
        dispatch_action('mp_leave', owner_state, None, None, None)
        self.assertTrue(_wait_until(lambda: server_state.state == 'multiplayer_lobby'))
        self.assertEqual(server_state.dungeon_floor, 1)
        self.assertFalse(server_state.players)

        # 重新加入的玩家成为房主，可直接开始游戏
        new_state = GameState(event_system=EventSystem())
        new_client = connect_client(new_state, '127.0.0.1', server.port, server.room_code,
                                    name='玩家B', class_name='priest')
        self._clients.append(new_client)
        self.assertTrue(new_state.mp_is_room_owner)
        self.assertEqual(new_state.state, 'multiplayer_lobby')
        dispatch_action('mp_start', new_state, None, None, None)
        self.assertTrue(_wait_until(lambda: new_state.state == 'game'))
        self.assertEqual(server_state.state, 'game')

    def test_rejoin_mid_game_enters_game_state(self):
        server, server_state = self._start('RST002')
        owner_state = GameState(event_system=EventSystem())
        owner_client = connect_client(owner_state, '127.0.0.1', server.port, server.room_code,
                                      name='房主', class_name='warrior')
        self._clients.append(owner_client)
        dispatch_action('mp_start', owner_state, None, None, None)
        self.assertTrue(_wait_until(lambda: server_state.state == 'game'))

        guest_state = GameState(event_system=EventSystem())
        guest_client = connect_client(guest_state, '127.0.0.1', server.port, server.room_code,
                                      name='队友', class_name='priest')
        self._clients.append(guest_client)
        guest_client.close()
        self.assertTrue(_wait_until(
            lambda: len([p for p in server.get_players() if p.get('name') == '队友']) == 0))
        # 房主仍在房间，对局状态不应被重置
        self.assertEqual(server_state.state, 'game')

        # 通过加入房间表单重新连接，应直接进入 game 状态而不是停留在大厅
        join_state = GameState(event_system=EventSystem())
        join_state.state = 'multiplayer_join'
        join_state.mp_host_address = '127.0.0.1'
        join_state.mp_port = str(server.port)
        join_state.mp_room_input = server.room_code
        join_state.mp_player_name = '回归玩家'
        join_state.mp_client_class = 'priest'
        dispatch_action('mp_connect', join_state, None, None, None)
        self.assertIsNotNone(join_state.mp_client)
        self._clients.append(join_state.mp_client)
        self.assertEqual(join_state.state, 'game')


if __name__ == '__main__':
    unittest.main()
