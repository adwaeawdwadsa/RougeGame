# -*- coding: utf-8 -*-
"""多人联机探索同步测试：同一房间内各端必须打同一只怪/同一事件。"""
import time
import unittest
from unittest.mock import patch

from tests.helpers import make_game

from action_dispatch import dispatch_action
from events import EventSystem
from game_commands import apply_command
from game_state import GameState
from multiplayer_session import connect_client, start_host, start_multiplayer_game


def _wait_until(predicate, timeout=5.0, interval=0.02):
    deadline = time.time() + timeout
    while time.time() < deadline:
        if predicate():
            return True
        time.sleep(interval)
    return predicate()


class MultiplayerExploreSyncTests(unittest.TestCase):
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

    def _setup_session(self):
        gs = make_game(0)
        gs.state = 'game'
        server = start_host(gs, host='127.0.0.1', port=0, max_clients=2)
        self._servers.append(server)
        guest_state = GameState(event_system=EventSystem())
        client = connect_client(guest_state, '127.0.0.1', server.port, server.room_code,
                                name='冒险者', class_name='priest')
        self._clients.append(client)
        client.set_ready(True)
        self.assertTrue(_wait_until(lambda: all(p.get('ready') for p in server.get_players())))
        self.assertTrue(start_multiplayer_game(gs))
        self.assertTrue(_wait_until(lambda: guest_state.state == 'game'))
        return gs, server, guest_state, client

    def test_host_explore_step_broadcasts_same_enemy_to_client(self):
        gs, server, guest_state, client = self._setup_session()
        self.assertFalse(gs.battle_active)
        dispatch_action('explore_step', gs, None, None, None)
        self.assertTrue(gs.battle_active)
        self.assertIsNotNone(gs.current_enemy)
        self.assertTrue(_wait_until(lambda: guest_state.battle_active))
        self.assertIsNotNone(guest_state.current_enemy)
        self.assertEqual(guest_state.current_enemy.name, gs.current_enemy.name)
        self.assertEqual(guest_state.current_enemy.max_hp, gs.current_enemy.max_hp)

    def test_guest_explore_step_starts_shared_battle(self):
        gs, server, guest_state, client = self._setup_session()
        dispatch_action('explore_step', guest_state, None, None, None)
        self.assertTrue(_wait_until(lambda: gs.battle_active))
        self.assertTrue(_wait_until(lambda: guest_state.battle_active))
        self.assertIsNotNone(gs.current_enemy)
        self.assertIsNotNone(guest_state.current_enemy)
        self.assertEqual(guest_state.current_enemy.name, gs.current_enemy.name)
        self.assertEqual(guest_state.current_enemy.max_hp, gs.current_enemy.max_hp)

    def test_explore_step_does_not_reroll_enemy_in_battle(self):
        gs, server, guest_state, client = self._setup_session()
        dispatch_action('explore_step', gs, None, None, None)
        self.assertTrue(gs.battle_active)
        first_enemy = gs.current_enemy
        # 战斗进行中再次触发探索不应重掷敌人
        second = apply_command(gs, {'type': 'explore_step'})
        self.assertFalse(second.ok)
        self.assertEqual(second.code, 'invalid_state')
        dispatch_action('explore_step', gs, None, None, None)
        self.assertIs(gs.current_enemy, first_enemy)

    def test_explore_step_random_event_syncs_to_client(self):
        gs, server, guest_state, client = self._setup_session()
        with patch('random_events.should_trigger_event', return_value=True):
            dispatch_action('explore_step', gs, None, None, None)
        self.assertEqual(gs.active_menu, 'random_event')
        self.assertIsNotNone(gs.pending_random_event)
        self.assertTrue(_wait_until(lambda: guest_state.active_menu == 'random_event'))
        self.assertIsNotNone(guest_state.pending_random_event)
        self.assertEqual(guest_state.pending_random_event.title,
                         gs.pending_random_event.title)
        self.assertEqual([c['text'] for c in guest_state.pending_random_event.choices],
                         [c['text'] for c in gs.pending_random_event.choices])


if __name__ == '__main__':
    unittest.main()
