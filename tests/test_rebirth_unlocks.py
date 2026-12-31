# -*- coding: utf-8 -*-
import unittest
from unittest.mock import patch

from tests.helpers import make_game

from data.classes import CLASSES
from game_state import GameState
from rebirth import (ENDING_FLOOR, REBIRTH_MIN_FLOOR, execute_rebirth, is_unlocked,
                     is_class_unlocked, get_available_difficulties, is_hard_unlocked)


class RebirthUnlockTests(unittest.TestCase):
    def test_unlock_thresholds(self):
        gs = GameState()
        self.assertFalse(is_unlocked(gs, 'unlock_hard'))
        self.assertFalse(is_unlocked(gs, 'unlock_assassin'))
        self.assertFalse(is_unlocked(gs, 'unlock_ending'))
        self.assertFalse(is_unlocked(gs, 'unlock_chaos'))

        gs.rebirth_count = 1
        self.assertTrue(is_unlocked(gs, 'unlock_hard'))
        self.assertFalse(is_unlocked(gs, 'unlock_assassin'))

        gs.rebirth_count = 2
        self.assertTrue(is_unlocked(gs, 'unlock_assassin'))
        self.assertFalse(is_unlocked(gs, 'unlock_ending'))

        gs.rebirth_count = 3
        self.assertTrue(is_unlocked(gs, 'unlock_ending'))
        self.assertFalse(is_unlocked(gs, 'unlock_chaos'))

        gs.rebirth_count = 5
        self.assertTrue(is_unlocked(gs, 'unlock_chaos'))

    def test_assassin_class_locked_until_2_rebirths(self):
        keys = list(CLASSES.keys())
        idx = keys.index('assassin')

        gs = GameState()
        self.assertFalse(is_class_unlocked(gs, 'assassin'))
        self.assertTrue(is_class_unlocked(gs, 'warrior'))
        self.assertFalse(gs.select_class(idx))
        self.assertIsNone(gs.player)

        gs.rebirth_count = 2
        self.assertTrue(is_class_unlocked(gs, 'assassin'))
        self.assertTrue(gs.select_class(idx))
        self.assertEqual(gs.player.char_class, 'assassin')

    def test_hard_difficulty_lock_and_fallback(self):
        gs = GameState()
        self.assertEqual(get_available_difficulties(gs), ['easy', 'normal'])
        gs.settings['difficulty'] = 'hard'
        self.assertEqual(gs.get_difficulty(), 'normal')
        gs.normalize_settings_difficulty()
        self.assertEqual(gs.settings['difficulty'], 'normal')

        gs.rebirth_count = 1
        self.assertTrue(is_hard_unlocked(gs))
        self.assertEqual(get_available_difficulties(gs), ['easy', 'normal', 'hard'])
        gs.settings['difficulty'] = 'hard'
        self.assertEqual(gs.get_difficulty(), 'hard')

    def test_rebirth_execute_keeps_assassin_class(self):
        gs = GameState()
        gs.rebirth_count = 2
        idx = list(CLASSES.keys()).index('assassin')
        self.assertTrue(gs.select_class(idx))
        gs.dungeon_floor = REBIRTH_MIN_FLOOR
        gs.total_kills = 25

        # 避免测试写入真实 game_records.json
        with patch.object(gs, 'record_mode_result', return_value=None):
            ok, msg = execute_rebirth(gs)
        self.assertTrue(ok, msg)
        self.assertEqual(gs.rebirth_count, 3)
        self.assertIsNotNone(gs.player)
        self.assertEqual(gs.player.char_class, 'assassin')
        self.assertGreaterEqual(gs.rebirth_points, 1)
        # 3 次转生解锁真结局提示
        logs = '\n'.join(str(x) for x in gs.log_messages)
        self.assertIn('真结局', logs)

    def test_rebirth_requires_min_floor(self):
        gs = make_game()
        gs.dungeon_floor = REBIRTH_MIN_FLOOR - 1
        ok, msg = execute_rebirth(gs)
        self.assertFalse(ok)
        self.assertIn(str(REBIRTH_MIN_FLOOR), msg)

    def test_ending_requires_3_rebirths_and_floor_15(self):
        self.assertEqual(ENDING_FLOOR, 15)
        gs = make_game()
        gs._trigger_ending()
        self.assertEqual(gs.ending_type, 'normal')
        self.assertEqual(gs.state, 'ending')

        gs2 = GameState()
        gs2.rebirth_count = 3
        gs2.select_class(0)
        # 真结局隐藏条件：击败全部地区首领 + 完成星轨先知支线
        gs2.player.region_boss_defeated = {
            'forest': 1, 'volcano': 1, 'tundra': 1, 'highland': 1, 'crypt': 1,
        }
        gs2.player.npc_sidequests = {'astral_seer': {'done': True, 'claimed': False}}
        gs2._trigger_ending()
        self.assertEqual(gs2.ending_type, 'true')
        self.assertEqual(gs2.state, 'ending')
        gs2.close_ending()
        self.assertEqual(gs2.state, 'game')
        self.assertIsNone(gs2.ending_type)

        # 仅满足 3 次转生但未满足隐藏条件时，只能达成普通结局
        gs3 = GameState()
        gs3.rebirth_count = 3
        gs3.select_class(0)
        gs3._trigger_ending()
        self.assertEqual(gs3.ending_type, 'normal')


if __name__ == '__main__':
    unittest.main()
