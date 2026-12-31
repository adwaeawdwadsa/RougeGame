# -*- coding: utf-8 -*-
"""终局内容测试：梦魇/折磨难度、深渊回廊、试炼塔、每周挑战与本地排行榜。"""
import os
import random
import tempfile
import time
import unittest
from datetime import date

from tests.helpers import make_game, ensure_screen

import save_manager
import game_modes
from game_commands import apply_command
from game_modes import (GameRecordManager, apply_difficulty_affixes, apply_game_mode,
                        get_main_menu_options, record_current_run)
from game_state import GameState
from character import DIFFICULTY_MODIFIERS, Enemy, get_random_enemy
from endgame import (ABYSS_FINAL_BOSS_IMAGE, ABYSS_FINAL_BOSS_NAME, ABYSS_FINAL_FLOOR, ABYSS_START_FLOOR,
                     BOSS_RUSH_FLOORS, BOSS_RUSH_TOTAL, DIFFICULTY_AFFIX_COUNTS,
                     WEEKLY_AFFIXES, apply_abyss_to_enemy, apply_weekly_affix_to_enemy,
                     calculate_boss_rush_score, create_abyss_final_boss,
                     get_floor_label, get_week_key, get_weekly_affix,
                     get_weekly_reward_mults, get_weekly_seed, is_abyss_floor)
from rebirth import (ENDING_FLOOR, get_available_difficulties, is_difficulty_unlocked,
                     is_unlocked)
from story import ENDING_GALLERY, ENDING_ORDER, get_chapter_for_floor


class _TempRecordsMixin:
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.old_records_file = game_modes.RECORDS_FILE
        self.old_save_dir = game_modes.SAVE_DIR
        game_modes.SAVE_DIR = self.tmp.name
        game_modes.RECORDS_FILE = os.path.join(self.tmp.name, 'game_records.json')
        GameRecordManager._instance = None

    def tearDown(self):
        game_modes.RECORDS_FILE = self.old_records_file
        game_modes.SAVE_DIR = self.old_save_dir
        GameRecordManager._instance = None
        self.tmp.cleanup()


class DifficultyEndgameTests(unittest.TestCase):
    def test_rebirth_8_and_10_unlock_nightmare_and_torment(self):
        gs = GameState()
        gs.rebirth_count = 7
        self.assertFalse(is_unlocked(gs, 'unlock_nightmare'))
        self.assertFalse(is_difficulty_unlocked(gs, 'nightmare'))
        self.assertNotIn('nightmare', get_available_difficulties(gs))

        gs.rebirth_count = 8
        self.assertTrue(is_unlocked(gs, 'unlock_nightmare'))
        self.assertTrue(is_difficulty_unlocked(gs, 'nightmare'))
        self.assertFalse(is_difficulty_unlocked(gs, 'torment'))
        self.assertIn('nightmare', get_available_difficulties(gs))
        self.assertNotIn('torment', get_available_difficulties(gs))

        gs.rebirth_count = 10
        self.assertTrue(is_unlocked(gs, 'unlock_torment'))
        self.assertEqual(
            get_available_difficulties(gs),
            ['easy', 'normal', 'hard', 'nightmare', 'torment'])

    def test_nightmare_torment_lock_and_fallback(self):
        gs = make_game(rebirth_count=7)
        gs.settings['difficulty'] = 'nightmare'
        self.assertEqual(gs.get_difficulty(), 'normal')
        gs.normalize_settings_difficulty()
        self.assertEqual(gs.settings['difficulty'], 'normal')

        gs.rebirth_count = 8
        gs.settings['difficulty'] = 'nightmare'
        self.assertEqual(gs.get_difficulty(), 'nightmare')
        gs.rebirth_count = 10
        gs.settings['difficulty'] = 'torment'
        self.assertEqual(gs.get_difficulty(), 'torment')

    def test_difficulty_modifiers(self):
        self.assertGreater(DIFFICULTY_MODIFIERS['nightmare']['enemy_stat'],
                           DIFFICULTY_MODIFIERS['hard']['enemy_stat'])
        self.assertGreater(DIFFICULTY_MODIFIERS['torment']['enemy_stat'],
                           DIFFICULTY_MODIFIERS['nightmare']['enemy_stat'])
        self.assertGreater(DIFFICULTY_MODIFIERS['nightmare']['player_exp'], 1.0)
        self.assertGreater(DIFFICULTY_MODIFIERS['torment']['player_gold'], 1.0)

    def test_difficulty_affixes_counts(self):
        self.assertEqual(DIFFICULTY_AFFIX_COUNTS['nightmare'], 1)
        self.assertEqual(DIFFICULTY_AFFIX_COUNTS['torment'], 2)
        random.seed(5)
        e1 = Enemy('测试怪', 500, 20, 5, 10, 10, 10)
        base_exp = e1.exp_reward
        self.assertEqual(apply_difficulty_affixes(e1, 'normal', 5), [])
        aff = apply_difficulty_affixes(e1, 'nightmare', 5)
        self.assertEqual(len(aff), 1)
        self.assertIn('梦魇', e1.name)
        self.assertGreater(e1.exp_reward, base_exp)
        self.assertEqual(apply_difficulty_affixes(e1, 'nightmare', 5), aff)

        e2 = Enemy('测试怪2', 500, 20, 5, 10, 10, 10)
        aff2 = apply_difficulty_affixes(e2, 'torment', 5)
        self.assertEqual(len(aff2), 2)
        self.assertIn('折磨', e2.name)

    def test_battle_applies_nightmare_affix(self):
        gs = make_game(rebirth_count=8)
        gs.settings['difficulty'] = 'nightmare'
        gs.state = 'game'
        random.seed(3)
        gs.start_battle()
        self.assertIsNotNone(gs.current_enemy)
        self.assertEqual(len(getattr(gs.current_enemy, 'difficulty_affixes', [])), 1)


class AbyssTests(_TempRecordsMixin, unittest.TestCase):
    def test_abyss_floor_helpers_and_chapters(self):
        self.assertTrue(is_abyss_floor(ABYSS_START_FLOOR))
        self.assertTrue(is_abyss_floor(ABYSS_FINAL_FLOOR))
        self.assertFalse(is_abyss_floor(15))
        self.assertFalse(is_abyss_floor(31))
        self.assertEqual(get_floor_label(15), '试炼主塔')
        self.assertEqual(get_floor_label(16), '深渊回廊')
        self.assertEqual(get_chapter_for_floor(16)['id'], 'ch16')
        self.assertEqual(get_chapter_for_floor(30)['id'], 'ch30')
        self.assertIn('abyss', ENDING_GALLERY)
        self.assertIn('abyss', ENDING_ORDER)

    def test_abyss_enemy_enhancement(self):
        e = Enemy('深渊小怪', 1000, 50, 20, 10, 10, 10)
        hp_before, atk_before = e.max_hp, e.attack
        apply_abyss_to_enemy(e, 20)
        self.assertTrue(getattr(e, 'is_abyss', False))
        self.assertGreater(e.max_hp, hp_before)
        self.assertGreater(e.attack, atk_before)

    def test_abyss_final_boss_creation(self):
        boss = create_abyss_final_boss(ABYSS_FINAL_FLOOR, 'normal')
        self.assertIsNotNone(boss)
        self.assertEqual(boss.name, ABYSS_FINAL_BOSS_NAME)
        self.assertTrue(boss.is_boss)
        self.assertTrue(boss.is_abyss_boss)
        self.assertEqual(boss.image_name, ABYSS_FINAL_BOSS_IMAGE)
        self.assertEqual(boss.boss_archetype, 'demon')

    def test_floor_30_spawns_final_boss_and_abyss_ending(self):
        old_save_dir = save_manager.SAVE_DIR
        save_manager.SAVE_DIR = self.tmp.name
        try:
            gs = make_game(rebirth_count=3)
            gs.state = 'game'
            gs.dungeon_floor = ABYSS_FINAL_FLOOR
            gs.enemies_per_floor = 5
            gs.boss_floor_interval = 3
            gs._ending_shown = False
            gs._continue_floor_entry()
            self.assertIsNotNone(gs.current_enemy)
            self.assertTrue(getattr(gs.current_enemy, 'is_abyss_boss', False))
            gs.end_battle(True)
            self.assertTrue(gs.abyss_boss_defeated)
            self.assertEqual(gs.state, 'ending')
            self.assertEqual(gs.ending_type, 'abyss')
            from story import load_unlocked_endings
            self.assertIn('abyss', load_unlocked_endings())
            gs.close_ending()
            self.assertEqual(gs.state, 'game')
            self.assertIsNone(gs.ending_type)
        finally:
            save_manager.SAVE_DIR = old_save_dir


class BossRushTests(_TempRecordsMixin, unittest.TestCase):
    def test_boss_rush_unlock_and_menu(self):
        gs = make_game(rebirth_count=2)
        keys = [k for _, k in get_main_menu_options(gs)]
        self.assertNotIn('boss_rush', keys)
        apply_game_mode(gs, 'boss_rush')
        self.assertEqual(gs.game_mode, 'normal')

        gs2 = make_game(rebirth_count=3)
        keys2 = [k for _, k in get_main_menu_options(gs2)]
        self.assertIn('boss_rush', keys2)
        apply_game_mode(gs2, 'boss_rush')
        self.assertEqual(gs2.game_mode, 'boss_rush')
        self.assertEqual(gs2.boss_rush_wave, 0)
        self.assertEqual(gs2.boss_rush_clears, 0)
        self.assertGreater(gs2.boss_rush_start_time, 0)

    def test_boss_rush_score_formula(self):
        self.assertEqual(calculate_boss_rush_score(0, 0, 0), 0)
        self.assertEqual(calculate_boss_rush_score(5, 0, 0), 5000)
        full = calculate_boss_rush_score(BOSS_RUSH_TOTAL, 0, 0)
        self.assertEqual(full, BOSS_RUSH_TOTAL * 1000 + 3000)
        self.assertLess(calculate_boss_rush_score(5, 100, 0), 5000)
        self.assertLess(calculate_boss_rush_score(5, 0, 400), 5000)
        self.assertEqual(calculate_boss_rush_score(0, 9999, 9999), 0)

    def test_boss_rush_battle_progression_and_finish(self):
        gs = make_game(rebirth_count=3)
        apply_game_mode(gs, 'boss_rush')
        gs.state = 'game'
        gs.pending_story_id = None
        gs.start_battle()
        self.assertTrue(gs.battle_active)
        self.assertIsNotNone(gs.current_enemy)
        self.assertTrue(getattr(gs.current_enemy, 'is_boss_rush', False))
        self.assertEqual(getattr(gs.current_enemy, 'boss_rush_wave', -1), 0)
        self.assertTrue(gs.current_enemy.is_boss)
        gs.end_battle(True)
        self.assertEqual(gs.boss_rush_clears, 1)
        self.assertEqual(gs.boss_rush_wave, 1)
        self.assertGreaterEqual(gs.boss_rush_damage_taken, 0)

        # 模拟最后一位守关者胜利
        gs.boss_rush_wave = BOSS_RUSH_TOTAL - 1
        gs.boss_rush_clears = BOSS_RUSH_TOTAL - 1
        gs.boss_rush_start_time = time.time() - 90
        gs.battle_active = False
        gs.start_battle()
        self.assertTrue(gs.current_enemy.is_boss_rush)
        gs.end_battle(True)
        self.assertTrue(gs._boss_rush_finished)
        self.assertEqual(gs.state, 'ending')
        self.assertEqual(gs.ending_type, 'boss_rush')
        self.assertGreater(gs._boss_rush_score, 0)
        rm = GameRecordManager.get()
        rec = rm.get_boss_rush_records()
        self.assertEqual(rec['best_clears'], BOSS_RUSH_TOTAL)
        self.assertEqual(rec['runs'], 1)
        self.assertTrue(rec['leaderboard'])

    def test_boss_rush_explore_skips_random_events(self):
        gs = make_game(rebirth_count=3)
        apply_game_mode(gs, 'boss_rush')
        gs.state = 'game'
        gs.pending_story_id = None
        res = apply_command(gs, 'explore_step')
        self.assertTrue(res.ok)
        self.assertTrue(gs.battle_active)
        self.assertIsNone(gs.pending_random_event)
        self.assertTrue(getattr(gs.current_enemy, 'is_boss_rush', False))


class WeeklyChallengeTests(_TempRecordsMixin, unittest.TestCase):
    def test_weekly_seed_and_affix_deterministic(self):
        wk = get_week_key(date(2027, 1, 1))
        self.assertEqual(wk, get_week_key(date(2027, 1, 3)))
        seed1 = get_weekly_seed(wk)
        seed2 = get_weekly_seed(get_week_key(date(2027, 1, 1)))
        self.assertEqual(seed1, seed2)
        self.assertNotEqual(seed1, get_weekly_seed(get_week_key(date(2027, 1, 12))))
        affix = get_weekly_affix(seed1)
        self.assertIn(affix, WEEKLY_AFFIXES)
        self.assertIs(get_weekly_affix(seed1), affix)

    def test_weekly_mode_apply_and_menu(self):
        gs = make_game()
        keys = [k for _, k in get_main_menu_options(gs)]
        self.assertIn('weekly', keys)
        apply_game_mode(gs, 'weekly')
        self.assertEqual(gs.game_mode, 'weekly')
        self.assertGreater(gs.weekly_seed, 0)
        self.assertIsInstance(gs.weekly_affix, dict)
        self.assertEqual(gs.enemies_per_floor, 4)
        self.assertEqual(gs.boss_floor_interval, 4)
        logs = '\n'.join(str(x) for x in gs.log_messages)
        self.assertIn('每周挑战', logs)

    def test_weekly_affix_effects_and_rewards(self):
        gs = make_game()
        gs.game_mode = 'weekly'
        gs.weekly_affix = {'id': 'frenzy', 'name': '狂潮', 'desc': '',
                           'enemy_attack': 1.20, 'gold_mult': 1.30}
        enemy = get_random_enemy(5, 'normal')
        atk_before = enemy.attack
        apply_weekly_affix_to_enemy(gs, enemy)
        self.assertGreater(enemy.attack, atk_before)
        self.assertEqual(get_weekly_reward_mults(gs), (1.0, 1.30))

        gs.weekly_affix = {'id': 'treasure', 'exp_mult': 1.40}
        self.assertEqual(get_weekly_reward_mults(gs), (1.40, 1.0))
        gs.game_mode = 'normal'
        self.assertEqual(get_weekly_reward_mults(gs), (1.0, 1.0))

    def test_weekly_leaderboard_sorting_and_trim(self):
        gs = make_game()
        rm = GameRecordManager.get()
        r1 = rm.record_weekly_result(100, 5, gs)
        r2 = rm.record_weekly_result(300, 8, gs)
        r3 = rm.record_weekly_result(200, 6, gs)
        board = rm.get_weekly_leaderboard()
        self.assertEqual([e['score'] for e in board], [300, 200, 100])
        # 返回值为提交当时的排名
        self.assertEqual(r1, 1)
        self.assertEqual(r2, 1)
        self.assertEqual(r3, 2)
        challenge = rm.get_weekly_challenge()
        self.assertEqual(challenge['best_score'], 300)
        self.assertEqual(challenge['seed'], get_weekly_seed())
        self.assertIn(challenge['affix'], WEEKLY_AFFIXES)

        for i in range(60):
            rm.record_weekly_result(50 + i, 2, gs)
        self.assertLessEqual(len(rm.records['weekly']['leaderboard']), 50)
        self.assertEqual(len(rm.get_weekly_leaderboard(limit=10)), 10)

    def test_weekly_record_current_run_dedupes(self):
        gs = make_game()
        apply_game_mode(gs, 'weekly')
        gs.dungeon_floor = 6
        gs.total_kills = 12
        msg = record_current_run(gs)
        self.assertIsNotNone(msg)
        self.assertIn('每周挑战', msg)
        rm = GameRecordManager.get()
        self.assertEqual(len(rm.get_weekly_leaderboard()), 1)
        record_current_run(gs)
        self.assertEqual(len(rm.get_weekly_leaderboard()), 1)

    def test_weekly_save_load_roundtrip(self):
        old_save_dir = save_manager.SAVE_DIR
        save_manager.SAVE_DIR = self.tmp.name
        try:
            gs = make_game()
            apply_game_mode(gs, 'weekly')
            gs.dungeon_floor = 5
            gs.total_kills = 9
            ok, _ = save_manager.save_game(gs, 0)
            self.assertTrue(ok)
            expected_next = random.random()

            gs2 = GameState()
            ok, msg = save_manager.load_game(gs2, 0)
            self.assertTrue(ok, msg)
            self.assertEqual(gs2.game_mode, 'weekly')
            self.assertEqual(gs2.weekly_seed, gs.weekly_seed)
            self.assertEqual(gs2.weekly_affix['id'], gs.weekly_affix['id'])
            self.assertEqual(random.random(), expected_next)
        finally:
            save_manager.SAVE_DIR = old_save_dir


class EndgameUISmokeTests(unittest.TestCase):
    def test_main_menu_with_all_endgame_options_renders(self):
        from ui import UIRenderer
        screen = ensure_screen((1280, 720))
        renderer = UIRenderer(screen)
        gs = make_game(rebirth_count=10)
        gs.state = 'main_menu'
        renderer.render(gs, 0.016, 60)
        actions = {b['action'] for b in renderer.buttons}
        self.assertIn('main_menu_weekly', actions)
        self.assertIn('main_menu_boss_rush', actions)
        for button in renderer.buttons:
            self.assertTrue(screen.get_rect().contains(button['rect']))

    def test_abyss_and_boss_rush_ending_screens_render(self):
        from ui import UIRenderer
        screen = ensure_screen((1280, 720))
        for ending_type in ('abyss', 'boss_rush'):
            renderer = UIRenderer(screen)
            gs = make_game(rebirth_count=3)
            gs.state = 'ending'
            gs.ending_type = ending_type
            if ending_type == 'boss_rush':
                gs.boss_rush_clears = BOSS_RUSH_TOTAL
                gs.boss_rush_damage_taken = 500
            renderer.render(gs, 0.016, 60)
            actions = {b['action'] for b in renderer.buttons}
            self.assertIn('ending_continue', actions)


if __name__ == '__main__':
    unittest.main()
