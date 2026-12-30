# -*- coding: utf-8 -*-
"""多人联机符文赠送功能测试。"""
import time
import unittest

from tests.helpers import ensure_screen, make_game

from action_dispatch import dispatch_action
from events import EventSystem
from game_commands import apply_command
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


def _make_rune(rarity='common'):
    from runes import create_rune_instance, get_rune_types
    return create_rune_instance(get_rune_types()[0], floor=1, rarity=rarity)


class MultiplayerRuneGiftTests(unittest.TestCase):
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

    def _make_coop(self):
        gs = make_game(0)
        gs.add_player('player_2', char_class='priest', name='牧师队友')
        gs.state = 'game'
        gs.player.runes = gs.player.runes or []
        gs.players['player_2'].runes = gs.players['player_2'].runes or []
        return gs, gs.player, gs.players['player_2']

    def _setup_session(self):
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
        return gs, server, guest_state, client

    def test_gift_rune_command_moves_rune(self):
        gs, host, ally = self._make_coop()
        r1, r2 = _make_rune(), _make_rune('rare')
        host.runes = [r1, r2]
        res = apply_command(gs, {'type': 'gift_rune', 'index': 0,
                                 'target_actor_id': 'player_2'}, actor_id='player')
        self.assertTrue(res.ok, res.message)
        self.assertEqual(host.runes, [r2])
        self.assertEqual(len(ally.runes), 1)
        self.assertEqual(ally.runes[0].get('id'), r1.get('id'))
        self.assertIn('赠送', res.message)

    def test_gift_rune_validation(self):
        gs, host, ally = self._make_coop()
        host.runes = [_make_rune()]
        self.assertFalse(apply_command(gs, {'type': 'gift_rune', 'index': 0,
                                            'target_actor_id': 'player'}).ok)
        self.assertFalse(apply_command(gs, {'type': 'gift_rune', 'index': 5,
                                            'target_actor_id': 'player_2'}).ok)
        self.assertFalse(apply_command(gs, {'type': 'gift_rune', 'index': 0,
                                            'target_actor_id': 'ghost'}).ok)
        ally.hp = 0
        ally.is_alive = False
        self.assertFalse(apply_command(gs, {'type': 'gift_rune', 'index': 0,
                                            'target_actor_id': 'player_2'}).ok)
        single = make_game(0)
        single.player.runes = [_make_rune()]
        res = apply_command(single, {'type': 'gift_rune', 'index': 0,
                                     'target_actor_id': 'player_2'})
        self.assertFalse(res.ok)
        self.assertEqual(res.code, 'not_multiplayer')

    def test_rune_gift_ui_dispatch_flow(self):
        gs, host, ally = self._make_coop()
        r1, r2 = _make_rune(), _make_rune()
        host.runes = [r1, r2]
        gs.active_menu = 'runes'
        self.assertTrue(dispatch_action('rune_gift_bag_0', gs, None, None, None))
        self.assertEqual(gs.rune_gift_pending_index, 0)
        # 取消
        dispatch_action('rune_gift_cancel', gs, None, None, None)
        self.assertEqual(gs.rune_gift_pending_index, -1)
        self.assertEqual(len(host.runes), 2)
        # 重新打开并确认
        dispatch_action('rune_gift_bag_0', gs, None, None, None)
        dispatch_action('rune_gift_select_0', gs, None, None, None)
        self.assertEqual(gs.rune_gift_target_index, 0)
        dispatch_action('rune_gift_confirm', gs, None, None, None)
        self.assertEqual(gs.rune_gift_pending_index, -1)
        self.assertEqual(len(host.runes), 1)
        self.assertEqual(len(ally.runes), 1)
        self.assertTrue(gs.rune_notice_text)

    def test_rune_gift_blocked_single_player(self):
        gs = make_game(0)
        gs.player.runes = [_make_rune()]
        gs.state = 'game'
        gs.active_menu = 'runes'
        dispatch_action('rune_gift_bag_0', gs, None, None, None)
        self.assertEqual(gs.rune_gift_pending_index, -1)
        self.assertIn('单人', gs.rune_notice_text)

    def test_network_rune_gift_syncs(self):
        gs, server, guest_state, client = self._setup_session()
        host = gs.player
        guest = gs.players[client.actor_id]
        rune = _make_rune('epic')
        guest.runes = [rune]
        server.broadcast_state()
        self.assertTrue(_wait_until(
            lambda: len(guest_state.players[client.actor_id].runes or []) == 1))
        res = client.send_command({'type': 'gift_rune', 'index': 0,
                                   'target_actor_id': 'player'}, timeout=5.0)
        self.assertTrue(res.ok, res.message)
        self.assertEqual(len(gs.players[client.actor_id].runes), 0)
        self.assertTrue(any(r.get('id') == rune.get('id') for r in host.runes))
        self.assertTrue(_wait_until(
            lambda: len(guest_state.players[client.actor_id].runes or []) == 0))
        self.assertTrue(_wait_until(
            lambda: any(r.get('id') == rune.get('id')
                        for r in guest_state.players['player'].runes)))

    def test_rune_gift_ui_renders(self):
        for size in ((800, 600), (1024, 600), (1280, 720)):
            screen = ensure_screen(size)
            renderer = UIRenderer(screen)
            gs, host, ally = self._make_coop()
            host.runes = [_make_rune(), _make_rune('rare')]
            gs.active_menu = 'runes'
            gs.rune_page = 0
            renderer.render(gs, 0.016, 60)
            actions = [b['action'] for b in renderer.buttons]
            self.assertTrue(any(a.startswith('rune_gift_bag_') for a in actions), size)
            dispatch_action('rune_gift_bag_0', gs, None, None, None)
            renderer.render(gs, 0.016, 60)
            actions = [b['action'] for b in renderer.buttons]
            self.assertIn('rune_gift_confirm', actions, size)
            self.assertIn('rune_gift_cancel', actions, size)
            self.assertIn('rune_gift_select_0', actions, size)
            # 模态框打开时底层按钮应被屏蔽
            self.assertFalse(any(a.startswith('rune_equip_') for a in actions), size)
            screen_rect = screen.get_rect()
            for btn in renderer.buttons:
                self.assertTrue(screen_rect.contains(btn['rect']), (size, btn))
            for i in range(len(renderer.buttons)):
                for j in range(i + 1, len(renderer.buttons)):
                    self.assertFalse(
                        renderer.buttons[i]['rect'].colliderect(renderer.buttons[j]['rect']),
                        (size, renderer.buttons[i], renderer.buttons[j]))


if __name__ == '__main__':
    unittest.main()
