# -*- coding: utf-8 -*-
import json
import os
import random
import tempfile
import unittest

from tests.helpers import make_game

import save_manager
import game_modes
from game_modes import (apply_chaos_enemy_affixes, apply_game_mode, get_main_menu_options)
from game_state import GameState
from data.classes import CLASSES
from character import get_random_enemy


class ChaosModeTests(unittest.TestCase):
    def test_chaos_locked_falls_back_to_normal(self):
        gs = make_game(rebirth_count=0)
        apply_game_mode(gs, 'chaos')
        self.assertEqual(gs.game_mode, 'normal')
        options = [k for _, k in get_main_menu_options(gs)]
        self.assertNotIn('chaos', options)

    def test_chaos_unlocked_menu_and_mode(self):
        gs = make_game(rebirth_count=5)
        options = [k for _, k in get_main_menu_options(gs)]
        self.assertIn('chaos', options)
        apply_game_mode(gs, 'chaos')
        self.assertEqual(gs.game_mode, 'chaos')
        self.assertEqual(gs.enemies_per_floor, 5)
        self.assertEqual(gs.boss_floor_interval, 3)

    def test_chaos_enemy_affixes(self):
        random.seed(11)
        e_low = get_random_enemy(3, 'normal')
        base_exp, base_gold = e_low.exp_reward, e_low.gold_reward
        affixes = apply_chaos_enemy_affixes(e_low, floor=3)
        self.assertEqual(len(affixes), 1)
        self.assertTrue(e_low.chaos_affix_desc)
        self.assertIn('【', e_low.name)
        self.assertGreater(e_low.exp_reward, base_exp)
        self.assertGreater(e_low.gold_reward, base_gold)
        # 重复调用不会叠加
        hp = e_low.max_hp
        self.assertEqual(apply_chaos_enemy_affixes(e_low, floor=3), affixes)
        self.assertEqual(e_low.max_hp, hp)

        random.seed(12)
        e_high = get_random_enemy(8, 'normal')
        self.assertEqual(len(apply_chaos_enemy_affixes(e_high, floor=8)), 2)

    def test_chaos_floor_event_before_room(self):
        random.seed(21)
        gs = make_game(rebirth_count=5)
        apply_game_mode(gs, 'chaos')
        gs.dungeon_floor = 2  # 非BOSS层
        gs._enter_new_floor()
        self.assertEqual(gs.active_menu, 'random_event')
        self.assertIsNotNone(gs.pending_random_event)
        self.assertTrue(gs._chaos_floor_event_pending)
        gs.resolve_random_event(0)
        self.assertEqual(gs.active_menu, 'random_event_result')
        gs.close_event_result()
        self.assertFalse(gs._chaos_floor_event_pending)
        self.assertEqual(gs.active_menu, 'room_select')

    def test_chaos_boss_floor_event_then_boss_battle(self):
        random.seed(22)
        gs = make_game(rebirth_count=5)
        apply_game_mode(gs, 'chaos')
        gs.dungeon_floor = 3  # BOSS层
        gs._enter_new_floor()
        self.assertEqual(gs.active_menu, 'random_event')
        gs.resolve_random_event(0)
        gs.close_event_result()
        self.assertTrue(gs.battle_active)
        self.assertIsNotNone(gs.current_enemy)
        self.assertTrue(gs.current_enemy.is_boss)
        # 混沌词缀也应用到BOSS
        self.assertTrue(getattr(gs.current_enemy, 'chaos_affixes', []))


class SaveRoundTripTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.old_dir = save_manager.SAVE_DIR
        save_manager.SAVE_DIR = self.tmp.name

    def tearDown(self):
        save_manager.SAVE_DIR = self.old_dir
        self.tmp.cleanup()

    def test_save_load_roundtrip_chaos_assassin(self):
        gs = make_game(list(CLASSES.keys()).index('assassin'), rebirth_count=5)
        gs.game_mode = 'chaos'
        apply_game_mode(gs, 'chaos')
        gs.dungeon_floor = 7
        gs.enemies_defeated_floor = 2
        gs.total_kills = 42
        gs.total_gold = 1234
        gs.player.gold = 888
        gs.settings['difficulty'] = 'hard'
        weapon_name = gs.player.equipped_items['weapon']['name']

        ok, path = save_manager.save_game(gs, 0)
        self.assertTrue(ok)
        self.assertTrue(os.path.exists(path))

        gs2 = GameState()
        ok, msg = save_manager.load_game(gs2, 0)
        self.assertTrue(ok, msg)
        self.assertEqual(gs2.game_mode, 'chaos')
        self.assertEqual(gs2.rebirth_count, 5)
        self.assertEqual(gs2.dungeon_floor, 7)
        self.assertEqual(gs2.enemies_defeated_floor, 2)
        self.assertEqual(gs2.total_kills, 42)
        self.assertEqual(gs2.player.char_class, 'assassin')
        self.assertEqual(gs2.player.gold, 888)
        self.assertEqual(gs2.player.equipped_items['weapon']['name'], weapon_name)
        self.assertEqual(gs2.get_difficulty(), 'hard')

    def test_corrupt_save_returns_error(self):
        os.makedirs(save_manager.SAVE_DIR, exist_ok=True)
        with open(os.path.join(save_manager.SAVE_DIR, 'save_slot_1.json'), 'w', encoding='utf-8') as f:
            f.write('{bad json')
        gs = GameState()
        ok, msg = save_manager.load_game(gs, 1)
        self.assertFalse(ok)
        self.assertIn('损坏', msg)

    def test_hard_save_falls_back_when_not_unlocked(self):
        gs = make_game(rebirth_count=0)
        gs.settings['difficulty'] = 'hard'
        save_manager.save_game(gs, 2)
        gs2 = GameState()
        ok, msg = save_manager.load_game(gs2, 2)
        self.assertTrue(ok, msg)
        self.assertEqual(gs2.settings['difficulty'], 'normal')
        self.assertEqual(gs2.get_difficulty(), 'normal')


class DailyModeTests(unittest.TestCase):
    def test_daily_seed_deterministic(self):
        g1 = make_game()
        apply_game_mode(g1, 'daily')
        seed1 = g1.daily_seed
        val1 = random.random()

        g2 = make_game()
        apply_game_mode(g2, 'daily')
        seed2 = g2.daily_seed
        val2 = random.random()
        self.assertEqual(seed1, seed2)
        self.assertEqual(val1, val2)


if __name__ == '__main__':
    unittest.main()
