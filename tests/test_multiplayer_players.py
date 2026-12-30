# -*- coding: utf-8 -*-
"""独立多玩家角色与主菜单联机入口回归测试。"""
import unittest
from unittest.mock import patch

from tests.helpers import ensure_screen, make_game

from action_dispatch import dispatch_action
from events import EventSystem
from game_commands import apply_command
from game_modes import get_main_menu_options
from game_state import GameState
from multiplayer_session import (connect_client, handle_class_selected,
                                 start_host, start_multiplayer_game,
                                 stop_session)
from net import GameClient, GameServer, deserialize_game_state, serialize_game_state
from ui import UIRenderer


class MultiPlayerModelTests(unittest.TestCase):
    def test_add_player_creates_independent_character(self):
        gs = make_game(0)
        host = gs.player
        guest = gs.add_player('player_2', char_class='mage', name='法师队友')
        self.assertIsNot(guest, host)
        self.assertEqual(guest.char_class, 'mage')
        self.assertEqual(guest.name, '法师队友')
        self.assertEqual(guest.actor_id, 'player_2')
        self.assertIs(guest.game_state, gs)
        self.assertIs(guest.event_bus, gs.event_system)
        self.assertEqual(set(gs.players.keys()), {'player', 'player_2'})
        self.assertIs(gs.get_player('player'), host)
        self.assertIs(gs.get_player('player_2'), guest)

        # 修改队友背包/金币不影响主机
        host_gold = host.gold
        guest.gold += 123
        self.assertEqual(host.gold, host_gold)
        host_inv_len = len(host.inventory)
        guest.inventory.append({'id': 'test_item', 'name': '测试物品', 'type': 'misc'})
        self.assertEqual(len(host.inventory), host_inv_len)

    def test_command_actor_swap_affects_only_actor(self):
        gs = make_game(0)
        guest = gs.add_player('player_2', char_class='mage', name='法师队友')
        gs.player.gold = 200
        guest.gold = 200
        gs.player.hp = max(1, gs.player.max_hp - 30)
        guest.hp = max(1, guest.max_hp - 30)
        host_hp = gs.player.hp
        host_gold = gs.player.gold

        # 队友在商店购买/休息只影响队友
        result = apply_command(gs, {'type': 'village_rest'}, actor_id='player_2')
        self.assertTrue(result.ok, result.message)
        self.assertEqual(guest.hp, guest.max_hp)
        self.assertLess(guest.gold, 200)
        self.assertEqual(gs.player.hp, host_hp)
        self.assertEqual(gs.player.gold, host_gold)
        self.assertIs(gs.player, gs.players['player'])

    def test_snapshot_preserves_all_players_and_local_mapping(self):
        source = make_game(0)
        source.add_player('player_2', char_class='archer', name='弓手队友')
        source.local_player_id = 'player'
        snapshot = serialize_game_state(source)
        self.assertIn('player', snapshot['players'])
        self.assertIn('player_2', snapshot['players'])
        self.assertEqual(snapshot['players']['player_2']['class_name'], 'archer')

        # 客户端以 player_2 为本地玩家应用快照
        snapshot['local_player_id'] = 'player_2'
        target = GameState(event_system=EventSystem())
        deserialize_game_state(target, snapshot)
        self.assertEqual(target.local_player_id, 'player_2')
        self.assertEqual(target.player.actor_id, 'player_2')
        self.assertEqual(target.player.char_class, 'archer')
        self.assertIn('player', target.players)
        self.assertEqual(target.players['player'].actor_id, 'player')

    def test_coop_turn_order_and_enemy_target(self):
        gs = make_game(0)
        host = gs.player
        gs.add_player('player_2', char_class='mage', name='法师队友')
        from character import Enemy
        enemy = Enemy('训练木桩', 99999, 0, 0, 1, 0, 0)
        gs.start_battle(enemy=enemy)
        self.assertTrue(gs.is_coop_battle())
        self.assertEqual(gs.turn_order[0], 'player')
        self.assertEqual(gs.current_actor_id, 'player')
        self.assertTrue(gs.can_actor_act('player'))
        self.assertFalse(gs.can_actor_act('player_2'))

        # 队友抢先行动被拒绝（含战斗内使用物品/换装回合推进）
        early = apply_command(gs, {'type': 'combat_action', 'action_type': 'attack'}, actor_id='player_2')
        self.assertFalse(early.ok)
        self.assertEqual(early.code, 'not_your_turn')
        early_item = apply_command(gs, {'type': 'combat_item_action'}, actor_id='player_2')
        self.assertFalse(early_item.ok)
        self.assertEqual(early_item.code, 'not_your_turn')

        # 主机行动后轮到队友
        r1 = apply_command(gs, {'type': 'combat_action', 'action_type': 'attack'}, actor_id='player')
        self.assertTrue(r1.ok, r1.message)
        self.assertEqual(gs.current_actor_id, 'player_2')
        self.assertFalse(gs.can_actor_act('player'))
        self.assertTrue(gs.can_actor_act('player_2'))

        # 队友行动后回合回到主机（敌人已行动）
        r2 = apply_command(gs, {'type': 'combat_action', 'action_type': 'defend'}, actor_id='player_2')
        self.assertTrue(r2.ok, r2.message)
        self.assertEqual(gs.current_actor_id, 'player')
        self.assertTrue(gs.can_actor_act('player'))
        self.assertIs(gs.player, host)

    def test_coop_loot_distributes_rewards_and_alternates_items(self):
        gs = make_game(0)
        gs.enemies_per_floor = 99
        host = gs.player
        guest = gs.add_player('player_2', char_class='mage', name='法师队友')
        from character import Enemy
        enemy = Enemy('战利品傀儡', 50, 0, 0, 1, 0, 0)
        enemy.exp_reward = 120
        enemy.gold_reward = 80
        gs.start_battle(enemy=enemy)
        host_exp, guest_exp = host.exp, guest.exp
        host_gold, guest_gold = host.gold, guest.gold
        host_inv, guest_inv = len(host.inventory), len(guest.inventory)
        host_runes = len(getattr(host, 'runes', []) or [])
        guest_runes = len(getattr(guest, 'runes', []) or [])
        item = {'id': 'loot_test', 'name': '测试战利品', 'type': 'misc',
                'rarity': 'common', 'icon': 'test.png'}
        from runes import create_rune_instance, get_rune_types
        rune = create_rune_instance(get_rune_types()[0], floor=1, rarity='common')
        with patch('items.drop_random_item', return_value=item), \
                patch('runes.roll_rune_drop', return_value=rune):
            gs.end_battle(victory=True)

        # 全队成员都获得经验与金币
        self.assertGreater(host.exp, host_exp)
        self.assertGreater(guest.exp, guest_exp)
        self.assertGreater(host.gold, host_gold)
        self.assertGreater(guest.gold, guest_gold)
        self.assertEqual(guest.exp - guest_exp, host.exp - host_exp)

        # 装备掉落只归一名队员，符文掉落只归一名队员，且轮询分配
        self.assertEqual((len(host.inventory) - host_inv) + (len(guest.inventory) - guest_inv), 1)
        self.assertEqual((len(getattr(host, 'runes', []) or []) - host_runes)
                         + (len(getattr(guest, 'runes', []) or []) - guest_runes), 1)

        # 后续掉落继续轮询，不会总是分给同一个人
        gs._loot_rr_index = 0
        first = gs._next_loot_recipient()
        second = gs._next_loot_recipient()
        third = gs._next_loot_recipient()
        self.assertIsNot(first, second)
        self.assertIs(first, third)
        self.assertEqual({first.actor_id, second.actor_id}, {'player', 'player_2'})

    def test_remove_player_cleans_party(self):
        gs = make_game(0)
        gs.add_player('player_2', char_class='mage')
        self.assertTrue(gs.remove_player('player_2'))
        self.assertNotIn('player_2', gs.players)
        self.assertFalse(gs.remove_player('player'))
        self.assertIn('player', gs.players)


class MultiplayerServerActorTests(unittest.TestCase):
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

    def test_two_clients_get_independent_characters(self):
        server_state = make_game(0)
        server_state.state = 'game'
        server = GameServer(server_state, host='127.0.0.1', port=0, max_clients=3,
                            heartbeat_interval=0.2, client_timeout=5.0)
        server.start()
        self._servers.append(server)

        c1_state = GameState(event_system=EventSystem())
        c1 = GameClient('127.0.0.1', server.port, name='法师', room_code=server.room_code,
                        class_name='mage', local_state=c1_state, connect_timeout=3.0)
        self._clients.append(c1)
        w1 = c1.connect()
        self.assertEqual(w1['actor_id'], c1.player_id)

        c2_state = GameState(event_system=EventSystem())
        c2 = GameClient('127.0.0.1', server.port, name='弓手', room_code=server.room_code,
                        class_name='archer', local_state=c2_state, connect_timeout=3.0)
        self._clients.append(c2)
        c2.connect()

        self.assertNotEqual(c1.actor_id, c2.actor_id)
        self.assertIn(c1.actor_id, server_state.players)
        self.assertIn(c2.actor_id, server_state.players)
        self.assertEqual(server_state.players[c1.actor_id].char_class, 'mage')
        self.assertEqual(server_state.players[c2.actor_id].char_class, 'archer')
        self.assertEqual(c1_state.player.char_class, 'mage')
        self.assertEqual(c2_state.player.char_class, 'archer')
        self.assertEqual(c2_state.player.actor_id, c2.actor_id)

        # 客机行动只影响自己的角色
        guest_player = server_state.players[c1.actor_id]
        host_player = server_state.player
        host_gold = host_player.gold
        guest_player.hp = max(1, guest_player.max_hp - 25)
        guest_gold = guest_player.gold = 200
        host_hp = host_player.hp
        result = c1.send_command({'type': 'village_rest'}, timeout=5.0)
        self.assertTrue(result.ok, result.message)
        self.assertEqual(guest_player.hp, guest_player.max_hp)
        self.assertLess(guest_player.gold, guest_gold)
        self.assertEqual(host_player.gold, host_gold)
        self.assertEqual(host_player.hp, host_hp)

    def test_host_session_lobby_and_start_game(self):
        gs = make_game(0)
        gs.state = 'game'
        server = start_host(gs, host='127.0.0.1', port=0, max_clients=2)
        self._servers.append(server)
        self.assertTrue(gs.mp_server is server)
        self.assertEqual(gs.multiplayer_role, 'host')
        self.assertEqual(gs.mp_room_code, server.room_code)
        self.assertGreaterEqual(len(gs.mp_players), 1)
        self.assertTrue(gs.mp_players[0].get('host'))

        # 客户端加入大厅
        client_state = GameState(event_system=EventSystem())
        client = connect_client(client_state, '127.0.0.1', server.port, server.room_code,
                                name='队友', class_name='priest')
        self._clients.append(client)
        self.assertEqual(client_state.multiplayer_role, 'client')
        self.assertEqual(client_state.local_player_id, client.actor_id)
        self.assertEqual(client_state.player.char_class, 'priest')
        self.assertEqual(client_state.state, 'multiplayer_lobby')
        self.assertTrue(any(not p.get('host') for p in gs.mp_players))

        gs.state = 'multiplayer_lobby'
        # 未准备时房主不能开始游戏
        self.assertFalse(start_multiplayer_game(gs))
        self.assertEqual(gs.state, 'multiplayer_lobby')
        self.assertIn('未准备', gs.mp_notice_text)
        client.set_ready(True)
        import time
        deadline = time.time() + 3.0
        while time.time() < deadline and not any(
                p.get('player_id') == client.player_id and p.get('ready')
                for p in gs.mp_players):
            time.sleep(0.02)
        self.assertTrue(any(p.get('player_id') == client.player_id and p.get('ready')
                            for p in gs.mp_players))
        self.assertTrue(start_multiplayer_game(gs))
        self.assertEqual(gs.state, 'game')
        client.wait_for_snapshot(min_seq=client.seq + 1, timeout=3.0)
        self.assertEqual(client_state.state, 'game')
        stop_session(gs)
        self.assertIsNone(gs.mp_server)
        self.assertEqual(gs.mp_players, [])


class MultiplayerBattleUITests(unittest.TestCase):
    def test_battle_ui_draws_party_panel_for_all_teammates(self):
        from character import Enemy
        for size in ((800, 600), (1024, 600)):
            screen = ensure_screen(size)
            renderer = UIRenderer(screen)
            gs = make_game(0)
            gs.add_player('player_2', char_class='mage', name='法师队友')
            gs.add_player('player_3', char_class='archer', name='弓手队友')
            enemy = Enemy('训练木桩', 9999, 0, 0, 1, 0, 0)
            gs.start_battle(enemy=enemy)
            gs.players['player_2'].hp = max(1, gs.players['player_2'].max_hp // 2)
            renderer.render(gs, 0.016, 60)
            rects = getattr(gs, 'ui_battle_party_rects', [])
            self.assertEqual(len(rects), 3)
            screen_rect = screen.get_rect()
            for rect in rects:
                self.assertTrue(screen_rect.contains(rect))
                self.assertGreaterEqual(rect.top, renderer.battle_top)
                self.assertLessEqual(rect.bottom, renderer.battle_bottom)
            for i in range(len(rects)):
                for j in range(i + 1, len(rects)):
                    self.assertFalse(rects[i].colliderect(rects[j]))
        ensure_screen((1280, 720))


class MultiplayerMenuUITests(unittest.TestCase):
    def test_main_menu_contains_multiplayer_option(self):
        gs = make_game(0)
        keys = [key for _, key in get_main_menu_options(gs)]
        self.assertIn('multiplayer', keys)

    def test_multiplayer_screens_render_and_register_buttons(self):
        for size in ((800, 600), (1024, 600)):
            screen = ensure_screen(size)
            renderer = UIRenderer(screen)
            gs = make_game(0)
            gs.state = 'multiplayer_menu'
            renderer.render(gs, 0.016, 60)
            actions = {b['action'] for b in renderer.buttons}
            self.assertTrue({'mp_host', 'mp_join', 'mp_back'} <= actions)
            for button in renderer.buttons:
                self.assertTrue(screen.get_rect().contains(button['rect']))

            gs.state = 'multiplayer_join'
            gs.mp_client_class = 'mage'
            renderer.render(gs, 0.016, 60)
            actions = {b['action'] for b in renderer.buttons}
            self.assertTrue({'mp_field_0', 'mp_field_1', 'mp_field_2', 'mp_field_3',
                             'mp_field_4', 'mp_connect', 'mp_back', 'mp_cycle_class'} <= actions)

            gs.state = 'multiplayer_lobby'
            gs.multiplayer_role = 'host'
            gs.mp_room_code = 'ABC123'
            gs.mp_players = [
                {'player_id': 'player', 'name': '房主', 'ready': True, 'host': True},
                {'player_id': 'player_2', 'name': '队友', 'ready': False, 'host': False},
            ]
            renderer.render(gs, 0.016, 60)
            actions = {b['action'] for b in renderer.buttons}
            self.assertTrue({'mp_start', 'mp_leave', 'chat_open', 'mp_copy_code',
                             'mp_password_open', 'mp_kick_player_2'} <= actions)
            for button in renderer.buttons:
                self.assertTrue(screen.get_rect().contains(button['rect']))
        ensure_screen((1280, 720))

    def test_multiplayer_menu_navigation_actions(self):
        gs = make_game(0)
        ui = None
        screen = None
        dispatch_action('main_menu_multiplayer', gs, ui, screen)
        self.assertEqual(gs.state, 'multiplayer_menu')
        dispatch_action('mp_join', gs, ui, screen)
        self.assertEqual(gs.state, 'class_select')
        self.assertEqual(gs.multiplayer_pending_role, 'client')
        gs.select_class(1)
        handle_class_selected(gs, 'mage')
        self.assertEqual(gs.state, 'multiplayer_join')
        self.assertEqual(gs.mp_client_class, 'mage')
        dispatch_action('mp_cycle_class', gs, ui, screen)
        self.assertNotEqual(gs.mp_client_class, 'mage')
        dispatch_action('mp_back', gs, ui, screen)
        self.assertEqual(gs.state, 'main_menu')

        # 大厅返回/离开清理
        dispatch_action('mp_host', gs, ui, screen)
        self.assertEqual(gs.multiplayer_pending_role, 'host')
        gs.multiplayer_pending_role = None
        gs.multiplayer_role = 'client'
        dispatch_action('mp_leave', gs, ui, screen)
        self.assertEqual(gs.state, 'main_menu')
        self.assertIsNone(gs.multiplayer_role)


if __name__ == '__main__':
    unittest.main()
