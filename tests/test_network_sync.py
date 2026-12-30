# -*- coding: utf-8 -*-
"""网络同步层回归测试：协议帧、快照往返与本地 TCP 主从同步。"""
import json
import struct
import time
import unittest

from tests.helpers import make_game

from events import EventSystem
from game_commands import CommandResult
from game_state import GameState
from items import ITEMS, create_item_instance, equip_item, is_weapon_usable_by_class
from net import (MAX_FRAME_SIZE, PROTOCOL_VERSION, GameClient, GameServer,
                 NetworkError, ProtocolError, deserialize_game_state,
                 pack_message, serialize_game_state, unpack_messages)


class ProtocolTests(unittest.TestCase):
    def test_pack_and_unpack_multiple_frames_with_partial_buffer(self):
        m1 = {'type': 'ping', 'server_time': 1.5}
        m2 = {'type': 'command', 'request_id': 7, 'command': {'type': 'explore'}}
        stream = pack_message(m1) + pack_message(m2)
        # 模拟拆包：只先给半个帧
        messages, rest = unpack_messages(stream[:5])
        self.assertEqual(messages, [])
        self.assertEqual(rest, stream[:5])

        messages, rest = unpack_messages(stream)
        self.assertEqual(messages, [m1, m2])
        self.assertEqual(rest, b'')

        messages, rest = unpack_messages(stream + pack_message(m1))
        self.assertEqual(len(messages), 3)
        self.assertEqual(rest, b'')

    def test_protocol_rejects_bad_frames(self):
        with self.assertRaises(ProtocolError):
            pack_message({'no_type': 1})
        with self.assertRaises(ProtocolError):
            unpack_messages(struct.pack('>I', 0))
        with self.assertRaises(ProtocolError):
            unpack_messages(struct.pack('>I', MAX_FRAME_SIZE + 1))
        bad_json = struct.pack('>I', 3) + b'xxx'
        with self.assertRaises(ProtocolError):
            unpack_messages(bad_json)
        with self.assertRaises(ProtocolError):
            pack_message({'type': 'x', 'data': 'a' * (MAX_FRAME_SIZE + 1)})


class SnapshotTests(unittest.TestCase):
    def _prepare_state(self):
        gs = make_game(0)
        gs.state = 'game'
        gs.dungeon_floor = 7
        gs.total_gold = 321
        gs.current_region = 'forest'
        gs.room_choices = [{'type': 'battle', 'name': '战斗'}, {'type': 'shop', 'name': '商店'}]
        gs.player.gold = 777
        gs.player.hp = max(1, gs.player.max_hp - 13)

        weapon_id = None
        for item_id, data in ITEMS.items():
            if data.get('type') == 'equipment' and data.get('slot') == 'weapon':
                if is_weapon_usable_by_class(data, 'warrior'):
                    weapon_id = item_id
                    break
        self.assertIsNotNone(weapon_id)
        weapon = create_item_instance(weapon_id)
        ok, _msg = equip_item(gs.player, weapon)
        self.assertTrue(ok)
        gs.player.inventory.append(create_item_instance(weapon_id))
        gs.start_battle()
        gs.current_enemy.hp = max(1, gs.current_enemy.max_hp - 5)
        gs.add_log('同步测试日志', (120, 200, 255))
        return gs

    def test_snapshot_roundtrip_json_safe(self):
        source = self._prepare_state()
        snapshot = serialize_game_state(source)
        # 快照必须可直接 JSON 序列化
        json.dumps(snapshot, ensure_ascii=False)

        target = GameState(event_system=EventSystem())
        deserialize_game_state(target, snapshot)

        self.assertEqual(target.state, 'game')
        self.assertEqual(target.dungeon_floor, 7)
        self.assertEqual(target.total_gold, 321)
        self.assertEqual(target.current_region, 'forest')
        self.assertEqual(len(target.room_choices), 2)
        self.assertEqual(target.log_messages[-1][0], '同步测试日志')
        self.assertEqual(target.player.gold, 777)
        self.assertEqual(target.player.hp, source.player.hp)
        self.assertEqual(target.player.get_class_display_name(),
                         source.player.get_class_display_name())
        self.assertIsNotNone(target.player.equipped_items.get('weapon'))
        self.assertEqual(len(target.player.inventory), len(source.player.inventory))
        self.assertIs(target.player.game_state, target)
        self.assertIs(target.player.event_bus, target.event_system)
        self.assertTrue(target.battle_active)
        self.assertIsNotNone(target.current_enemy)
        self.assertEqual(target.current_enemy.name, source.current_enemy.name)
        self.assertEqual(target.current_enemy.hp, source.current_enemy.hp)
        self.assertIs(target.current_enemy.game_state, target)

    def test_snapshot_roundtrip_room_and_event_objects(self):
        from room_system import Room, generate_room_choices
        from random_events import RandomEvent
        from tests.helpers import ensure_screen
        from ui import UIRenderer

        source = make_game(0)
        source.state = 'game'
        source.room_choices = generate_room_choices(1, count=3, game_state=source)
        source.active_menu = 'room_select'
        source.pending_random_event = RandomEvent(
            'ev_test', '神秘祭坛', '一座古老祭坛',
            [{'text': '献祭金币', 'effect': lambda p, g: ''}, {'text': '离开', 'effect': None}])

        snapshot = serialize_game_state(source)
        json.dumps(snapshot, ensure_ascii=False)
        self.assertTrue(all(isinstance(r, dict) for r in snapshot['room_choices']))
        self.assertIsInstance(snapshot['pending_random_event'], dict)

        target = GameState(event_system=EventSystem())
        deserialize_game_state(target, snapshot)
        self.assertEqual(len(target.room_choices), 3)
        for room in target.room_choices:
            self.assertIsInstance(room, Room)
            self.assertIsInstance(room.color, tuple)
            self.assertTrue(room.name)
            self.assertTrue(room.desc)
        event = target.pending_random_event
        self.assertIsInstance(event, RandomEvent)
        self.assertEqual(event.title, '神秘祭坛')
        self.assertEqual(event.desc, '一座古老祭坛')
        self.assertEqual([c['text'] for c in event.choices], ['献祭金币', '离开'])

        # 客户端渲染房间选择与随机事件界面不再因 str 对象崩溃
        screen = ensure_screen((1280, 720))
        renderer = UIRenderer(screen)
        self.assertEqual(target.active_menu, 'room_select')
        renderer.render(target, 0.016, 60)
        target.active_menu = 'random_event'
        renderer.render(target, 0.016, 60)

    def test_snapshot_rejects_invalid_version(self):
        target = GameState(event_system=EventSystem())
        with self.assertRaises(ValueError):
            deserialize_game_state(target, {'snapshot_version': 999})


class ServerClientSyncTests(unittest.TestCase):
    def setUp(self):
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

    def _make_server(self, max_clients=2, **kwargs):
        state = make_game(0)
        state.state = 'game'
        server = GameServer(
            state, host='127.0.0.1', port=0, max_clients=max_clients,
            heartbeat_interval=0.2, client_timeout=5.0, **kwargs)
        server.start()
        self._servers.append(server)
        return server, state

    def _make_client(self, server, local_state=None, **kwargs):
        client = GameClient(
            '127.0.0.1', server.port, name='测试玩家',
            room_code=server.room_code, local_state=local_state,
            connect_timeout=3.0, **kwargs)
        self._clients.append(client)
        return client

    def test_client_connect_command_and_snapshot_sync(self):
        server, server_state = self._make_server()
        local_state = GameState(event_system=EventSystem())
        client = self._make_client(server, local_state=local_state)
        welcome = client.connect()

        self.assertEqual(welcome['type'], 'welcome')
        self.assertEqual(welcome['protocol'], PROTOCOL_VERSION)
        self.assertEqual(client.server_room_code, server.room_code)
        self.assertEqual(client.actor_id, client.player_id)
        self.assertNotEqual(client.actor_id, 'player')
        self.assertEqual(local_state.state, 'game')
        self.assertIsNotNone(local_state.player)
        self.assertEqual(local_state.player.actor_id, client.actor_id)
        self.assertIn('player', server_state.players)
        self.assertIn(client.actor_id, server_state.players)

        result = client.send_command({'type': 'explore'}, timeout=5.0)
        self.assertIsInstance(result, CommandResult)
        self.assertTrue(result.ok, result.message)
        self.assertEqual(result.code, 'battle_started')
        self.assertTrue(server_state.battle_active)

        client.wait_for_snapshot(min_seq=1, timeout=5.0)
        self.assertTrue(local_state.battle_active)
        self.assertIsNotNone(local_state.current_enemy)
        self.assertEqual(local_state.current_enemy.name, server_state.current_enemy.name)

        bad = client.send_command({'type': 'not_exists'}, timeout=5.0)
        self.assertFalse(bad.ok)
        self.assertEqual(bad.code, 'unknown_command')

        pong = client.ping(timeout=3.0)
        self.assertIsNotNone(pong)
        self.assertEqual(pong.get('type'), 'pong')

        # 房主本地命令同样权威结算并广播给客户端
        seq_before = client.seq
        host_result = server.apply_local_command({'type': 'event_result_close'})
        self.assertTrue(host_result.ok)
        client.wait_for_snapshot(min_seq=seq_before + 1, timeout=5.0)

        client.close()
        self.assertFalse(client.connected)
        deadline = time.time() + 2.0
        while server.get_players() and time.time() < deadline:
            time.sleep(0.05)
        self.assertEqual(server.get_players(), [])

    def test_room_code_and_capacity_validation(self):
        server, _state = self._make_server(max_clients=1)
        wrong = GameClient('127.0.0.1', server.port, name='错误房间',
                           room_code='WRONG', connect_timeout=2.0)
        self._clients.append(wrong)
        with self.assertRaises(NetworkError):
            wrong.connect()

        first = self._make_client(server)
        first.connect()
        second = self._make_client(server)
        with self.assertRaises(NetworkError):
            second.connect()

    def test_reconnect_receives_fresh_snapshot(self):
        server, server_state = self._make_server()
        local_state = GameState(event_system=EventSystem())
        client = self._make_client(server, local_state=local_state)
        client.connect()
        old_player_id = client.player_id
        old_actor_id = client.actor_id
        old_token = client.reconnect_token
        self.assertTrue(old_token)
        guest = server_state.players[old_actor_id]
        guest.gold = 432
        guest.hp = max(1, guest.max_hp - 11)
        expected_hp = guest.hp
        server_state.dungeon_floor = 12
        server.apply_local_command({'type': 'event_result_close'})

        client.reconnect(attempts=2, delay=0.05)
        self.assertTrue(client.connected)
        self.assertEqual(local_state.dungeon_floor, 12)
        self.assertEqual(client.server_room_code, server.room_code)
        # 重连必须恢复原玩家身份与角色状态
        self.assertEqual(client.player_id, old_player_id)
        self.assertEqual(client.actor_id, old_actor_id)
        self.assertNotEqual(client.reconnect_token, old_token)
        self.assertIn(old_actor_id, server_state.players)
        self.assertEqual(server_state.players[old_actor_id].gold, 432)
        self.assertEqual(server_state.players[old_actor_id].hp, expected_hp)
        self.assertEqual(local_state.player.actor_id, old_actor_id)
        self.assertEqual(local_state.player.gold, 432)
        self.assertEqual(local_state.player.hp, expected_hp)


if __name__ == '__main__':
    unittest.main()
