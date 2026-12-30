# -*- coding: utf-8 -*-
"""多人联机宝箱/宝藏奖励分配回归测试：宝箱事件应让所有存活队员都获得道具。"""
import unittest
from unittest.mock import patch

from tests.helpers import make_game

import random_events
from character import Enemy
from random_events import _effect_cursed_chest_open, _effect_treasure_map_search
from room_system import execute_room_effect


class CoopTreasureRewardTests(unittest.TestCase):
    def _make_coop(self):
        gs = make_game(0)
        gs.add_player('player_2', char_class='priest', name='牧师队友')
        gs.player.hp = gs.player.max_hp
        gs.players['player_2'].hp = gs.players['player_2'].max_hp
        return gs, gs.player, gs.players['player_2']

    def test_treasure_room_gives_item_to_all_alive_players(self):
        gs, host, ally = self._make_coop()
        host_inv = len(host.inventory)
        ally_inv = len(ally.inventory)
        messages, _, _ = execute_room_effect('treasure', host, gs)
        self.assertEqual(len(host.inventory), host_inv + 1)
        self.assertEqual(len(ally.inventory), ally_inv + 1)
        text = '\n'.join(m[0] for m in messages)
        self.assertIn(host.name, text)
        self.assertIn(ally.name, text)

    def test_treasure_room_single_player_unchanged(self):
        gs = make_game(0)
        inv = len(gs.player.inventory)
        messages, _, _ = execute_room_effect('treasure', gs.player, gs)
        self.assertEqual(len(gs.player.inventory), inv + 1)
        self.assertTrue(any('宝箱中是' in m[0] for m in messages))

    def test_treasure_vault_gives_gold_and_gem_to_all_players(self):
        gs, host, ally = self._make_coop()
        host_gold, ally_gold = host.gold, ally.gold
        execute_room_effect('treasure_vault', host, gs)
        self.assertGreater(host.gold, host_gold)
        # 校验宝石抗性同时写入双方
        self.assertGreater(ally.gold, ally_gold)
        self.assertTrue(getattr(host, 'element_resist', {}))
        self.assertTrue(getattr(ally, 'element_resist', {}))

    def test_cursed_chest_event_gives_item_to_all_players(self):
        gs, host, ally = self._make_coop()
        host_inv, ally_inv = len(host.inventory), len(ally.inventory)
        with patch.object(random_events.random, 'random', return_value=0.1):
            text = _effect_cursed_chest_open(host, gs)
        self.assertEqual(len(host.inventory), host_inv + 1)
        self.assertEqual(len(ally.inventory), ally_inv + 1)
        self.assertIn(host.name, text)
        self.assertIn(ally.name, text)

    def test_cursed_chest_event_by_guest_still_rewards_party(self):
        gs, host, ally = self._make_coop()
        host_inv, ally_inv = len(host.inventory), len(ally.inventory)
        with patch.object(random_events.random, 'random', return_value=0.1):
            _effect_cursed_chest_open(ally, gs)
        self.assertEqual(len(host.inventory), host_inv + 1)
        self.assertEqual(len(ally.inventory), ally_inv + 1)

    def test_cursed_chest_event_trap_hurts_all_players(self):
        gs, host, ally = self._make_coop()
        host_hp, ally_hp = host.hp, ally.hp
        with patch.object(random_events.random, 'random', return_value=0.9):
            text = _effect_cursed_chest_open(host, gs)
        self.assertLess(host.hp, host_hp)
        self.assertLess(ally.hp, ally_hp)
        self.assertGreaterEqual(host.hp, 1)
        self.assertGreaterEqual(ally.hp, 1)
        self.assertIn(host.name, text)
        self.assertIn(ally.name, text)

    def test_treasure_map_event_rewards_all_players(self):
        gs, host, ally = self._make_coop()
        host_inv, ally_inv = len(host.inventory), len(ally.inventory)
        host_gold, ally_gold = host.gold, ally.gold
        with patch.object(random_events.random, 'random', return_value=0.1):
            text = _effect_treasure_map_search(host, gs)
        self.assertTrue(len(host.inventory) > host_inv or host.gold > host_gold)
        self.assertTrue(len(ally.inventory) > ally_inv or ally.gold > ally_gold)
        self.assertIn(host.name, text)
        self.assertIn(ally.name, text)

    def test_treasure_map_trap_hurts_all_players(self):
        gs, host, ally = self._make_coop()
        host_hp, ally_hp = host.hp, ally.hp
        with patch.object(random_events.random, 'random', return_value=0.9):
            text = _effect_treasure_map_search(host, gs)
        self.assertLess(host.hp, host_hp)
        self.assertLess(ally.hp, ally_hp)
        self.assertIn(host.name, text)
        self.assertIn(ally.name, text)

    def test_dead_player_does_not_receive_treasure(self):
        gs, host, ally = self._make_coop()
        ally.hp = 0
        ally.is_alive = False
        ally_inv = len(ally.inventory)
        host_inv = len(host.inventory)
        execute_room_effect('treasure', host, gs)
        self.assertEqual(len(ally.inventory), ally_inv)
        self.assertEqual(len(host.inventory), host_inv + 1)


if __name__ == '__main__':
    unittest.main()
