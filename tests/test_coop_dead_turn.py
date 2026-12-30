# -*- coding: utf-8 -*-
"""联机合作战斗：当前行动者阵亡时的回合推进与战后扶起测试。"""
import unittest
from unittest import mock

from tests.helpers import make_game
from character import Enemy
from game_commands import apply_command


class CoopDeadTurnTests(unittest.TestCase):
    def _make_coop_battle(self, enemy):
        gs = make_game(0)
        gs.enemies_per_floor = 99
        guest = gs.add_player('player_2', char_class='mage', name='法师队友')
        gs.start_battle(enemy=enemy)
        return gs, gs.player, guest

    def test_enemy_turn_kill_next_actor_advances_turn(self):
        enemy = Enemy('狂暴凶兽', 99999, 800, 0, 1, 0, 0)
        gs, host, guest = self._make_coop_battle(enemy)
        host.hp = 10  # 血量比例最低，敌人会优先攻击主机
        self.assertEqual(gs.current_actor_id, 'player')

        r1 = apply_command(gs, {'type': 'combat_action', 'action_type': 'attack'}, actor_id='player')
        self.assertTrue(r1.ok, r1.message)
        self.assertEqual(gs.current_actor_id, 'player_2')

        # 队友行动后轮到敌人；敌人击杀下一回合原本的行动者（主机）
        r2 = apply_command(gs, {'type': 'combat_action', 'action_type': 'defend'}, actor_id='player_2')
        self.assertTrue(r2.ok, r2.message)
        self.assertTrue(host.is_dead())
        self.assertTrue(gs.battle_active)
        # 关键：当前行动者不能停留在已阵亡的主机上，应自动交给存活队友
        self.assertEqual(gs.current_actor_id, 'player_2')
        self.assertNotIn('player', gs.turn_order)

        r3 = apply_command(gs, {'type': 'combat_action', 'action_type': 'defend'}, actor_id='player_2')
        self.assertTrue(r3.ok, r3.message)

    def test_dead_current_actor_command_auto_advances(self):
        enemy = Enemy('训练木桩', 99999, 0, 0, 1, 0, 0)
        gs, host, guest = self._make_coop_battle(enemy)
        host.hp = 0
        host.is_alive = False
        gs.current_actor_id = 'player'
        gs.turn_order = ['player', 'player_2']

        res = apply_command(gs, {'type': 'combat_action', 'action_type': 'attack'}, actor_id='player_2')
        self.assertTrue(res.ok, res.message)
        self.assertTrue(gs.battle_active)
        self.assertEqual(gs.current_actor_id, 'player_2')

    def test_victory_revives_fallen_teammate(self):
        enemy = Enemy('残血怪物', 1, 0, 0, 1, 0, 0)
        enemy.exp_reward = 50
        enemy.gold_reward = 30
        gs, host, guest = self._make_coop_battle(enemy)
        host.hp = 0
        host.is_alive = False
        self.assertTrue(host.is_dead())

        gs.end_battle(victory=True)

        self.assertFalse(host.is_dead())
        self.assertEqual(host.hp, max(1, int(host.max_hp * 0.3)))
        self.assertTrue(any('被队友扶起' in str(msg) for msg in gs.log_messages[-12:]))
        self.assertFalse(gs.battle_active)

    def test_escape_revives_fallen_teammate(self):
        enemy = Enemy('训练木桩', 99999, 0, 0, 1, 0, 0)
        gs, host, guest = self._make_coop_battle(enemy)
        host.hp = 0
        host.is_alive = False
        with mock.patch('random.random', return_value=0.0):
            self.assertTrue(gs.escape_battle())
        self.assertFalse(host.is_dead())
        self.assertEqual(host.hp, max(1, int(host.max_hp * 0.3)))


if __name__ == '__main__':
    unittest.main()
