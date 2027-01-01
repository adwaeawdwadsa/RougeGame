# -*- coding: utf-8 -*-
"""联机独立存读档回归测试：槽位隔离、全队数据往返、房主权限、战斗中禁止存档、大厅读档与快照同步。"""
import os
import tempfile
import time
import unittest
from types import SimpleNamespace

from tests.helpers import ensure_screen, make_game

import save_manager
from action_dispatch import dispatch_action
from events import EventSystem
from game_state import GameState
from multiplayer_session import connect_client, start_host, start_multiplayer_game
from ui import UIRenderer


def _wait_until(predicate, timeout=5.0, interval=0.02):
    deadline = time.time() + timeout
    while time.time() < deadline:
        if predicate():
            return True
        time.sleep(interval)
    return predicate()


class MultiplayerSaveTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.old_save_dir = save_manager.SAVE_DIR
        self.old_mp_dir = save_manager.MP_SAVE_DIR
        save_manager.SAVE_DIR = self.tmp.name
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
        save_manager.SAVE_DIR = self.old_save_dir
        save_manager.MP_SAVE_DIR = self.old_mp_dir
        self.tmp.cleanup()

    def _host_state(self):
        gs = make_game(0)
        gs.multiplayer_role = 'host'
        gs.mp_server = SimpleNamespace(_running=True)
        gs.local_player_id = 'player'
        gs.state = 'game'
        return gs

    def test_save_and_load_roundtrip_keeps_team_and_shared_progress(self):
        gs = self._host_state()
        gs.add_player('player_2', 'priest', name='队友甲')
        ally = gs.players['player_2']
        ally.gold = 321
        gs.dungeon_floor = 7
        gs.total_kills = 42
        gs.total_gold = 999
        gs.current_region = 'main'
        gs.chat_messages = [
            {'sender': 'player', 'name': gs.player.name, 'text': '准备出发', 'time': 1},
            {'sender': 'player_2', 'name': ally.name, 'text': '收到', 'time': 2},
        ]
        gs.village_quest = {'target_kills': 5, 'kills': 2, 'reward_gold': 275,
                            'reward_shards': 5, 'claimed': False}

        ok, path = save_manager.save_mp_game(gs, 0)
        self.assertTrue(ok, path)
        self.assertTrue(os.path.exists(path))
        self.assertIn(os.path.join('multiplayer', 'mp_save_slot_0.json'), path)
        # 不污染单机槽位
        single_slots, auto_info = save_manager.list_slots()
        self.assertEqual(single_slots, [None, None, None])
        self.assertIsNone(auto_info)

        slots = save_manager.list_mp_slots()
        self.assertEqual(len(slots), 3)
        self.assertIsNone(slots[1])
        self.assertIsNotNone(slots[0])
        self.assertEqual(slots[0]['player_count'], 2)
        self.assertEqual(slots[0]['level'], gs.player.level)
        self.assertEqual(slots[0]['floor'], 7)
        self.assertEqual(slots[0]['kills'], 42)

        target = self._host_state()
        target.dungeon_floor = 1
        target.chat_messages = []
        ok, msg = save_manager.load_mp_game(target, 0)
        self.assertTrue(ok, msg)
        self.assertEqual(target.state, 'game')
        self.assertEqual(target.dungeon_floor, 7)
        self.assertEqual(target.total_kills, 42)
        self.assertEqual(target.total_gold, 999)
        self.assertEqual(set(target.players.keys()), {'player', 'player_2'})
        self.assertEqual(target.local_player_id, 'player')
        self.assertIs(target.player, target.players['player'])
        self.assertEqual(target.players['player_2'].name, '队友甲')
        self.assertEqual(target.players['player_2'].gold, 321)
        self.assertEqual(len(target.chat_messages), 2)
        self.assertEqual(target.chat_messages[0]['text'], '准备出发')
        self.assertEqual(target.village_quest.get('kills'), 2)
        self.assertEqual(target.village_quest.get('reward_gold'), 275)
        self.assertEqual(target.current_region, 'main')

    def test_slots_are_isolated_and_invalid_slot_raises(self):
        gs = self._host_state()
        gs.dungeon_floor = 2
        self.assertTrue(save_manager.save_mp_game(gs, 0)[0])
        gs.dungeon_floor = 5
        self.assertTrue(save_manager.save_mp_game(gs, 2)[0])
        slots = save_manager.list_mp_slots()
        self.assertEqual(slots[0]['floor'], 2)
        self.assertIsNone(slots[1])
        self.assertEqual(slots[2]['floor'], 5)
        with self.assertRaises(ValueError):
            save_manager.save_mp_game(gs, 3)
        with self.assertRaises(ValueError):
            save_manager.load_mp_game(gs, -1)

    def test_only_host_can_save_and_battle_blocks_save(self):
        gs = self._host_state()
        gs.battle_active = True
        dispatch_action('slot_save_0', gs, None, None, None)
        self.assertIsNone(save_manager.list_mp_slots()[0])

        gs.battle_active = False
        gs.multiplayer_role = 'client'
        dispatch_action('slot_save_0', gs, None, None, None)
        self.assertIsNone(save_manager.list_mp_slots()[0])

        gs.multiplayer_role = 'host'
        dispatch_action('slot_save_0', gs, None, None, None)
        self.assertIsNotNone(save_manager.list_mp_slots()[0])

    def test_lobby_load_open_and_load_switches_to_game(self):
        gs = self._host_state()
        gs.dungeon_floor = 6
        self.assertTrue(save_manager.save_mp_game(gs, 1)[0])

        lobby = self._host_state()
        lobby.state = 'multiplayer_lobby'
        lobby.dungeon_floor = 1
        dispatch_action('mp_load_open', lobby, None, None, None)
        self.assertEqual(lobby.active_menu, 'load_slot')
        self.assertEqual(lobby.selected_save_slot, 0)

        dispatch_action('slot_load_1', lobby, None, None, None)
        self.assertEqual(lobby.state, 'game')
        self.assertIsNone(lobby.active_menu)
        self.assertEqual(lobby.dungeon_floor, 6)

    def test_lobby_load_open_rejects_client(self):
        lobby = self._host_state()
        lobby.state = 'multiplayer_lobby'
        lobby.multiplayer_role = 'client'
        dispatch_action('mp_load_open', lobby, None, None, None)
        self.assertIsNone(lobby.active_menu)

    def test_host_load_broadcasts_snapshot_to_client(self):
        gs = make_game(0)
        gs.state = 'game'
        server = start_host(gs, host='127.0.0.1', port=0, max_clients=2)
        self._servers.append(server)
        guest_state = GameState(event_system=EventSystem())
        client = connect_client(guest_state, '127.0.0.1', server.port, server.room_code,
                                name='客机玩家', class_name='priest')
        self._clients.append(client)
        client.set_ready(True)
        self.assertTrue(_wait_until(lambda: all(p.get('ready') for p in server.get_players())))
        self.assertTrue(start_multiplayer_game(gs))
        self.assertTrue(_wait_until(lambda: guest_state.state == 'game'))
        actor_id = client.actor_id

        gs.dungeon_floor = 9
        gs.total_kills = 77
        gs.add_log("联机存档测试标记")
        ok, msg = save_manager.save_mp_game(gs, 0)
        self.assertTrue(ok, msg)

        gs.dungeon_floor = 1
        gs.total_kills = 0
        ok, msg = save_manager.load_mp_game(gs, 0)
        self.assertTrue(ok, msg)
        self.assertIn(actor_id, gs.players)
        server.sync_after_multiplayer_load()

        self.assertTrue(_wait_until(
            lambda: guest_state.dungeon_floor == 9 and guest_state.total_kills == 77))
        self.assertIn(actor_id, guest_state.players)

    def test_ui_renders_mp_save_load_and_lobby_button(self):
        gs = self._host_state()
        gs.add_player('player_2', 'mage', name='队友乙')
        gs.dungeon_floor = 4
        self.assertTrue(save_manager.save_mp_game(gs, 0)[0])
        for size in ((800, 600), (1024, 600), (1280, 720)):
            screen = ensure_screen(size)
            renderer = UIRenderer(screen)
            gs.active_menu = 'load_slot'
            gs.selected_save_slot = 0
            renderer.render(gs, 0.016, 60)
            actions = {b['action']: b['rect'] for b in renderer.buttons}
            self.assertIn('slot_load_0', actions, size)
            self.assertNotIn('close_load_slot', actions, size)
            for rect in actions.values():
                self.assertGreaterEqual(rect.left, 0, (size, rect))
                self.assertGreaterEqual(rect.top, 0, (size, rect))
                self.assertLessEqual(rect.right, size[0], (size, rect))
                self.assertLessEqual(rect.bottom, size[1], (size, rect))

            gs.active_menu = None
            gs.state = 'multiplayer_lobby'
            renderer.render(gs, 0.016, 60)
            actions = {b['action']: b['rect'] for b in renderer.buttons}
            self.assertIn('mp_load_open', actions, size)
            self.assertLessEqual(actions['mp_load_open'].right, size[0], (size, actions['mp_load_open']))
            self.assertFalse(actions['mp_load_open'].colliderect(actions['mp_copy_code']), size)
            if 'mp_password_open' in actions:
                self.assertFalse(actions['mp_load_open'].colliderect(actions['mp_password_open']), size)
            gs.state = 'game'


class DedicatedServerSaveTests(unittest.TestCase):
    """无头专用服务端：房主客户端通过权威命令保存/读取服务器磁盘上的联机存档。"""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.old_save_dir = save_manager.SAVE_DIR
        self.old_mp_dir = save_manager.MP_SAVE_DIR
        save_manager.SAVE_DIR = self.tmp.name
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
        save_manager.SAVE_DIR = self.old_save_dir
        save_manager.MP_SAVE_DIR = self.old_mp_dir
        self.tmp.cleanup()

    def _start_dedicated(self, room_code='SAV001'):
        from net.server import GameServer
        server_state = make_game(0)
        # 与 dedicated_server.create_headless_state 保持一致：服务端初始没有默认角色
        server_state.players = {}
        server_state.player = None
        server_state.local_player_id = 'player'
        server_state.state = 'multiplayer_lobby'
        server_state.mp_dedicated = True
        server = GameServer(server_state, host='127.0.0.1', port=0, room_code=room_code,
                            max_clients=4, dedicated=True, auto_start=False, password='')
        server.start()
        self._servers.append(server)
        return server, server_state

    def test_dedicated_owner_save_load_roundtrip(self):
        server, server_state = self._start_dedicated()
        owner_state = GameState(event_system=EventSystem())
        client = connect_client(owner_state, '127.0.0.1', server.port, server.room_code,
                                name='房主', class_name='warrior')
        self._clients.append(client)
        self.assertTrue(owner_state.mp_is_room_owner)
        self.assertTrue(owner_state.mp_dedicated)

        # 大厅阶段无法存档
        dispatch_action('slot_save_0', owner_state, None, None, None)
        self.assertIsNone(save_manager.list_mp_slots()[0])

        # 开始游戏后可存档
        dispatch_action('mp_start', owner_state, None, None, None)
        self.assertTrue(_wait_until(lambda: server_state.state == 'game'))
        self.assertTrue(_wait_until(lambda: owner_state.state == 'game'))
        server_state.dungeon_floor = 6
        server_state.total_kills = 33
        server_state.total_gold = 777
        dispatch_action('slot_save_0', owner_state, None, None, None)
        slots = save_manager.list_mp_slots()
        self.assertIsNotNone(slots[0])
        self.assertEqual(slots[0]['floor'], 6)
        self.assertEqual(slots[0]['kills'], 33)

        # 战斗中禁止存档
        server_state.battle_active = True
        dispatch_action('slot_save_1', owner_state, None, None, None)
        self.assertIsNone(save_manager.list_mp_slots()[1])
        server_state.battle_active = False

        # 修改状态后读档恢复并同步到客户端
        server_state.dungeon_floor = 1
        server_state.total_kills = 0
        dispatch_action('slot_load_0', owner_state, None, None, None)
        self.assertTrue(_wait_until(lambda: owner_state.dungeon_floor == 6))
        self.assertEqual(server_state.total_kills, 33)
        self.assertEqual(owner_state.total_gold, 777)
        self.assertIsNone(owner_state.active_menu)

        # 大厅可打开读档界面，且槽位信息来自服务端快照
        owner_state.state = 'multiplayer_lobby'
        dispatch_action('mp_load_open', owner_state, None, None, None)
        self.assertEqual(owner_state.active_menu, 'load_slot')
        self.assertEqual(len(owner_state.mp_save_slots), 3)
        self.assertIsNotNone(owner_state.mp_save_slots[0])

    def test_dedicated_non_owner_cannot_save_or_load(self):
        server, server_state = self._start_dedicated('SAV002')
        owner_state = GameState(event_system=EventSystem())
        owner_client = connect_client(owner_state, '127.0.0.1', server.port, server.room_code,
                                      name='房主', class_name='warrior')
        self._clients.append(owner_client)
        guest_state = GameState(event_system=EventSystem())
        guest_client = connect_client(guest_state, '127.0.0.1', server.port, server.room_code,
                                      name='队友', class_name='priest')
        self._clients.append(guest_client)
        self.assertFalse(guest_state.mp_is_room_owner)

        guest_client.set_ready(True)
        self.assertTrue(_wait_until(
            lambda: all(p.get('ready') or p.get('host') for p in server.get_players())))
        dispatch_action('mp_start', owner_state, None, None, None)
        self.assertTrue(_wait_until(lambda: guest_state.state == 'game'))
        dispatch_action('slot_save_0', guest_state, None, None, None)
        self.assertIsNone(save_manager.list_mp_slots()[0])

        # 房主保存后，客机尝试读档被拒绝
        server_state.dungeon_floor = 4
        dispatch_action('slot_save_0', owner_state, None, None, None)
        self.assertIsNotNone(save_manager.list_mp_slots()[0])
        server_state.dungeon_floor = 9
        dispatch_action('slot_load_0', guest_state, None, None, None)
        time.sleep(0.2)
        self.assertEqual(server_state.dungeon_floor, 9)

        guest_state.state = 'multiplayer_lobby'
        dispatch_action('mp_load_open', guest_state, None, None, None)
        self.assertIsNone(guest_state.active_menu)

    def test_dedicated_load_rebinds_saved_character_after_rejoin(self):
        server, server_state = self._start_dedicated('SAV003')
        first_state = GameState(event_system=EventSystem())
        first_client = connect_client(first_state, '127.0.0.1', server.port, server.room_code,
                                      name='冒险者', class_name='necromancer')
        self._clients.append(first_client)
        dispatch_action('mp_start', first_state, None, None, None)
        self.assertTrue(_wait_until(lambda: first_state.state == 'game'))
        old_actor = server.get_players()[0]['actor_id']
        server_player = server_state.get_player(old_actor)
        server_player.gold = 45
        tome = {
            'id': 'saved_tome_1', 'name': '圣光法典', 'type': 'equipment', 'category': 'tome',
            'slot': 'weapon', 'rarity': 'legendary', 'stats': {'attack': 30, 'max_mp': 40},
            'icon': 'WhiteKnightBook.png', 'icon_type': 'image', 'is_tome': True,
            'weapon_subtype': '__tome__',
        }
        server_player.inventory.append(tome)
        server.broadcast_state()
        dispatch_action('slot_save_0', first_state, None, None, None)
        self.assertIsNotNone(save_manager.list_mp_slots()[0])

        # 离开后房间重置，重新加入的会话 actor_id 与存档中的不同
        dispatch_action('mp_leave', first_state, None, None, None)
        self.assertTrue(_wait_until(lambda: server_state.state == 'multiplayer_lobby'))
        second_state = GameState(event_system=EventSystem())
        second_client = connect_client(second_state, '127.0.0.1', server.port, server.room_code,
                                       name='冒险者', class_name='necromancer')
        self._clients.append(second_client)
        new_actor = server.get_players()[0]['actor_id']
        self.assertNotEqual(new_actor, old_actor)

        # 大厅读档：应复用存档角色（金币 45 + 法典），而不是新建空白角色
        second_state.state = 'multiplayer_lobby'
        dispatch_action('mp_load_open', second_state, None, None, None)
        dispatch_action('slot_load_0', second_state, None, None, None)
        self.assertTrue(_wait_until(lambda: second_state.state == 'game'))
        self.assertTrue(_wait_until(lambda: second_state.player.gold == 45))
        self.assertTrue(any(it.get('id') == 'saved_tome_1' for it in second_state.player.inventory))
        self.assertEqual(len(server_state.players), 1)
        self.assertEqual(server_state.local_player_id, new_actor)
        self.assertIs(server_state.get_player(new_actor), server_state.players[new_actor])


if __name__ == '__main__':
    unittest.main()
