# -*- coding: utf-8 -*-
"""多人联机端到端测试：牧师神圣护盾/祝福通过网络选择生效目标。"""
import time
import unittest

import pygame

from tests.helpers import ensure_screen, make_game

from character import Enemy
from combat_loop import CombatLoop
from data.classes import CLASSES
from events import EventSystem
from game_state import GameState
from multiplayer_session import connect_client, start_host, start_multiplayer_game
from ui import UIRenderer

PRIEST_INDEX = list(CLASSES.keys()).index('priest')
SHIELD_SKILL = 4  # 神圣护盾
BUFF_SKILL = 5    # 祝福


def _wait_until(predicate, timeout=5.0, interval=0.02):
    deadline = time.time() + timeout
    while time.time() < deadline:
        if predicate():
            return True
        time.sleep(interval)
    return predicate()


class MultiplayerSupportTargetTests(unittest.TestCase):
    def setUp(self):
        self._servers = []
        self._clients = []
        self.screen = ensure_screen((1280, 720))
        self.renderer = UIRenderer(self.screen)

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

    def test_host_priest_shield_and_buff_target_guest_over_network(self):
        gs = make_game(PRIEST_INDEX)
        gs.state = 'game'
        host = gs.player
        host.level = 6
        host.unlock_skills_for_level(notify=False)
        host.mp = 999
        host.hp = host.max_hp
        host.shield = 0
        server = start_host(gs, host='127.0.0.1', port=0, max_clients=2)
        self._servers.append(server)

        guest_state = GameState(event_system=EventSystem())
        client = connect_client(guest_state, '127.0.0.1', server.port, server.room_code,
                                name='队友', class_name='warrior')
        self._clients.append(client)
        client.set_ready(True)
        self.assertTrue(_wait_until(lambda: all(p.get('ready') for p in server.get_players())))
        self.assertTrue(start_multiplayer_game(gs))
        self.assertTrue(_wait_until(lambda: guest_state.state == 'game'))

        enemy = Enemy('训练木桩', 99999, 0, 0, 1, 0, 0)
        gs.start_battle(enemy=enemy)
        server.broadcast_state()
        self.assertTrue(_wait_until(lambda: guest_state.battle_active))
        guest_id = client.actor_id
        guest = gs.players[guest_id]
        guest.hp = 20
        guest.shield = 0
        server.broadcast_state()
        self.assertTrue(_wait_until(lambda: guest_state.players[guest_id].hp == 20))

        # 主机牧师选择神圣护盾 → 弹出目标选择面板
        loop = CombatLoop(gs)
        loop._use_skill(SHIELD_SKILL)
        self.assertEqual(gs.active_menu, 'heal_target')
        self.assertEqual(gs.heal_pending_skill_index, SHIELD_SKILL)
        self.assertEqual(set(gs.heal_target_choices), {'player', guest_id})
        self.assertEqual(gs.heal_target_choices[gs.heal_target_index], guest_id)  # 默认选中血量比例最低的队友
        self.renderer.render(gs, 0.016, 60)
        rect_map = dict(gs.ui_heal_target_rects)
        self.assertIn('player', rect_map)
        self.assertIn(guest_id, rect_map)

        mp_before = host.mp
        self.assertTrue(loop.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN)))
        self.assertEqual(gs.active_menu, 'action')
        self.assertLess(host.mp, mp_before)
        # 权威端: 护盾与防御增益落在队友身上, 牧师自身未获得
        self.assertGreater(guest.shield, 0)
        self.assertTrue(guest.has_status('def_up'))
        self.assertEqual(host.shield, 0)
        self.assertFalse(host.has_status('def_up'))
        self.assertEqual(gs.current_actor_id, guest_id)
        # 客户端快照同步一致
        self.assertTrue(_wait_until(lambda: guest_state.players[guest_id].shield > 0))
        self.assertTrue(guest_state.players[guest_id].has_status('def_up'))
        self.assertEqual(guest_state.players['player'].shield, 0)
        self.assertFalse(guest_state.players['player'].has_status('def_up'))
        self.assertEqual(guest_state.current_actor_id, guest_id)

        # 队友(客户端)防御一回合, 把行动权交还主机
        res = client.send_command({'type': 'combat_action', 'action_type': 'defend'}, timeout=5.0)
        self.assertTrue(res.ok, res.message)
        self.assertEqual(gs.current_actor_id, 'player')
        self.assertTrue(_wait_until(lambda: guest_state.current_actor_id == 'player'))

        # 主机牧师选择祝福 → 再次选择队友为目标
        loop._use_skill(BUFF_SKILL)
        self.assertEqual(gs.active_menu, 'heal_target')
        self.assertEqual(gs.heal_pending_skill_index, BUFF_SKILL)
        self.assertEqual(gs.heal_target_choices[gs.heal_target_index], guest_id)
        self.assertTrue(loop.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN)))
        self.assertEqual(gs.active_menu, 'action')
        self.assertTrue(guest.has_status('atk_up'))
        self.assertFalse(host.has_status('atk_up'))
        self.assertTrue(_wait_until(lambda: guest_state.players[guest_id].has_status('atk_up')))
        self.assertFalse(guest_state.players['player'].has_status('atk_up'))

    def test_guest_priest_shield_and_buff_target_host_over_network(self):
        gs = make_game(0)  # 主机战士
        gs.state = 'game'
        host = gs.player
        host.hp = 30
        host.shield = 0
        server = start_host(gs, host='127.0.0.1', port=0, max_clients=2)
        self._servers.append(server)

        guest_state = GameState(event_system=EventSystem())
        client = connect_client(guest_state, '127.0.0.1', server.port, server.room_code,
                                name='牧师队友', class_name='priest')
        self._clients.append(client)
        client.set_ready(True)
        self.assertTrue(_wait_until(lambda: all(p.get('ready') for p in server.get_players())))
        self.assertTrue(start_multiplayer_game(gs))
        self.assertTrue(_wait_until(lambda: guest_state.state == 'game'))
        guest_id = client.actor_id
        guest = gs.players[guest_id]
        guest.level = 6
        guest.unlock_skills_for_level(notify=False)
        guest.mp = 999
        guest.hp = guest.max_hp
        guest.shield = 0

        enemy = Enemy('训练木桩', 99999, 0, 0, 1, 0, 0)
        gs.start_battle(enemy=enemy)
        server.broadcast_state()
        self.assertTrue(_wait_until(lambda: guest_state.battle_active))
        self.assertTrue(_wait_until(lambda: guest_state.players[guest_id].level == 6))

        # 主机先攻击木桩, 把行动权交给牧师客户端
        r_host = server.apply_local_command(
            {'type': 'combat_action', 'action_type': 'attack'}, actor_id='player')
        self.assertTrue(r_host.ok, r_host.message)
        self.assertEqual(gs.current_actor_id, guest_id)
        self.assertTrue(_wait_until(lambda: guest_state.current_actor_id == guest_id))

        # 客户端牧师选择神圣护盾 → 本地弹出目标面板, 默认选中血量最低的主机
        guest_loop = CombatLoop(guest_state)
        guest_loop._use_skill(SHIELD_SKILL)
        self.assertEqual(guest_state.active_menu, 'heal_target')
        self.assertEqual(guest_state.heal_pending_skill_index, SHIELD_SKILL)
        self.assertEqual(set(guest_state.heal_target_choices), {'player', guest_id})
        self.assertEqual(guest_state.heal_target_choices[guest_state.heal_target_index], 'player')
        self.renderer.render(guest_state, 0.016, 60)
        self.assertIn('player', dict(guest_state.ui_heal_target_rects))

        self.assertTrue(guest_loop.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN)))
        self.assertEqual(guest_state.active_menu, 'action')
        self.assertTrue(_wait_until(lambda: host.has_status('def_up')))
        self.assertGreater(host.shield, 0)
        self.assertTrue(host.has_status('def_up'))
        self.assertEqual(guest.shield, 0)
        self.assertFalse(guest.has_status('def_up'))
        self.assertTrue(_wait_until(lambda: guest_state.players['player'].has_status('def_up')))
        self.assertEqual(guest_state.players['player'].shield, host.shield)
        self.assertEqual(guest_state.players['player'].hp, host.hp)
        self.assertEqual(guest_state.current_actor_id, 'player')

        # 主机再攻击一次, 把行动权再次交给牧师客户端
        r_host = server.apply_local_command(
            {'type': 'combat_action', 'action_type': 'attack'}, actor_id='player')
        self.assertTrue(r_host.ok, r_host.message)
        self.assertEqual(gs.current_actor_id, guest_id)
        self.assertTrue(_wait_until(lambda: guest_state.current_actor_id == guest_id))

        # 客户端牧师选择祝福 → 目标仍为血量最低的主机
        guest_loop._use_skill(BUFF_SKILL)
        self.assertEqual(guest_state.active_menu, 'heal_target')
        self.assertEqual(guest_state.heal_pending_skill_index, BUFF_SKILL)
        self.assertEqual(guest_state.heal_target_choices[guest_state.heal_target_index], 'player')
        self.assertTrue(guest_loop.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN)))
        self.assertEqual(guest_state.active_menu, 'action')
        self.assertTrue(_wait_until(lambda: host.has_status('atk_up')))
        self.assertTrue(host.has_status('atk_up'))
        self.assertFalse(guest.has_status('atk_up'))
        self.assertTrue(_wait_until(lambda: guest_state.players['player'].has_status('atk_up')))
        self.assertFalse(guest_state.players[guest_id].has_status('atk_up'))


if __name__ == '__main__':
    unittest.main()
