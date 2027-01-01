# -*- coding: utf-8 -*-
"""职业进阶系统回归测试：条件判定、属性/被动加成、界面操作与存档兼容。"""
import json
import tempfile
import unittest

from tests.helpers import ensure_screen, make_game

from action_dispatch import dispatch_action
from data.classes import (ADVANCED_CLASSES, CLASS_ADVANCEMENT_MIN_FLOOR,
                          CLASS_ADVANCEMENT_MIN_LEVEL, CLASSES)
from game_state import GameState
from ui import UIRenderer
import save_manager


class ClassAdvancementDataTests(unittest.TestCase):
    def test_all_base_classes_have_advanced_config(self):
        self.assertEqual(set(ADVANCED_CLASSES.keys()), set(CLASSES.keys()))
        names = set()
        for key, info in ADVANCED_CLASSES.items():
            self.assertTrue(info.get('name'), key)
            self.assertNotEqual(info['name'], CLASSES[key]['name'], key)
            names.add(info['name'])
            self.assertTrue(info.get('description'), key)
            req = info.get('requirements') or {}
            self.assertEqual(req.get('level'), CLASS_ADVANCEMENT_MIN_LEVEL, key)
            self.assertEqual(req.get('floor'), CLASS_ADVANCEMENT_MIN_FLOOR, key)
            self.assertTrue(info.get('stat_bonus'), key)
            self.assertTrue(info.get('passive_bonus'), key)
            self.assertTrue(info.get('growth_bonus'), key)
            self.assertTrue(info.get('reward'), key)
            self.assertGreaterEqual(info['reward'].get('skill_points', 0), 3, key)
            self.assertGreaterEqual(info['reward'].get('talent_points', 0), 2, key)
        self.assertEqual(len(names), len(CLASSES), '高阶职业名称不应重复')


class ClassAdvancementLogicTests(unittest.TestCase):
    def test_requirements_need_both_level_and_floor(self):
        gs = make_game(0)
        player = gs.player
        gs.dungeon_floor = CLASS_ADVANCEMENT_MIN_FLOOR
        player.level = CLASS_ADVANCEMENT_MIN_LEVEL - 1
        status = player.get_class_advancement_status(gs)
        self.assertFalse(status['can_advance'])
        self.assertTrue(status['floor_ok'])
        self.assertFalse(status['level_ok'])
        self.assertFalse(player.advance_class(gs)[0])

        gs.dungeon_floor = CLASS_ADVANCEMENT_MIN_FLOOR - 1
        player.level = CLASS_ADVANCEMENT_MIN_LEVEL
        status = player.get_class_advancement_status(gs)
        self.assertFalse(status['can_advance'])
        self.assertFalse(status['floor_ok'])
        self.assertTrue(status['level_ok'])

        gs.dungeon_floor = CLASS_ADVANCEMENT_MIN_FLOOR
        status = player.get_class_advancement_status(gs)
        self.assertTrue(status['can_advance'])
        self.assertEqual(status['advanced_name'], ADVANCED_CLASSES['warrior']['name'])

    def test_advance_applies_stats_passive_rewards_and_display_name(self):
        gs = make_game(0)
        player = gs.player
        player.level = CLASS_ADVANCEMENT_MIN_LEVEL
        gs.dungeon_floor = CLASS_ADVANCEMENT_MIN_FLOOR
        player.hp = 1
        player.mp = 0
        player.skill_points = 0
        player.talent_points = 0
        before = {
            'max_hp': player.max_hp, 'max_mp': player.max_mp,
            'attack': player.attack, 'defense': player.defense, 'speed': player.speed,
            'dmg_reduction': player.get_talent_stat('dmg_reduction', 0),
            'guard_bonus': player.get_talent_stat('guard_bonus', 0),
            'skill_power_mult': player.get_talent_stat('skill_power_mult', 0),
        }
        info = ADVANCED_CLASSES['warrior']
        ok, msg = player.advance_class(gs)
        self.assertTrue(ok, msg)
        self.assertIn(info['name'], msg)
        self.assertTrue(player.class_advanced)
        self.assertEqual(player.char_class, 'warrior')
        self.assertEqual(player.get_class_display_name(), info['name'])
        self.assertEqual(player.hp, player.max_hp)
        self.assertEqual(player.mp, player.max_mp)
        self.assertEqual(player.max_hp, before['max_hp'] + info['stat_bonus']['max_hp'])
        self.assertEqual(player.max_mp, before['max_mp'] + info['stat_bonus']['max_mp'])
        self.assertEqual(player.attack, before['attack'] + info['stat_bonus']['attack'])
        self.assertEqual(player.defense, before['defense'] + info['stat_bonus']['defense'])
        self.assertEqual(player.speed, before['speed'] + info['stat_bonus']['speed'])
        for stat, bonus in info['passive_bonus'].items():
            self.assertEqual(player.get_talent_stat(stat, 0), before.get(stat, 0) + bonus, stat)
        self.assertEqual(player.skill_points, info['reward']['skill_points'])
        self.assertEqual(player.talent_points, info['reward']['talent_points'])

        # 不可重复进阶
        ok2, msg2 = player.advance_class(gs)
        self.assertFalse(ok2)
        self.assertIn('已经', msg2)
        self.assertEqual(player.attack, before['attack'] + info['stat_bonus']['attack'])

    def test_advance_unlocks_skill_cap_and_level_growth(self):
        gs = make_game(0)
        player = gs.player
        player.level = CLASS_ADVANCEMENT_MIN_LEVEL
        gs.dungeon_floor = CLASS_ADVANCEMENT_MIN_FLOOR
        self.assertEqual(player.get_skill_max_level(), 5)
        player.skill_levels[0] = 5
        player.skill_points = 1
        ok, msg = player.upgrade_skill(0)
        self.assertFalse(ok)
        self.assertIn('满级', msg)

        ok, msg = player.advance_class(gs)
        self.assertTrue(ok, msg)
        self.assertIn('技能上限', msg)
        self.assertEqual(player.get_skill_max_level(), 7)

        # 进阶后升级额外获得成长加成
        info = ADVANCED_CLASSES['warrior']
        growth = info['growth_bonus']
        before = {'max_hp': player.max_hp, 'max_mp': player.max_mp,
                  'attack': player.attack, 'defense': player.defense, 'speed': player.speed}
        player.exp = player.exp_to_next
        player.level_up()
        self.assertGreaterEqual(player.max_hp - before['max_hp'], growth['max_hp'] + 18)
        self.assertGreaterEqual(player.max_mp - before['max_mp'], growth['max_mp'] + 6)
        self.assertGreaterEqual(player.attack - before['attack'], growth['attack'] + 3)
        self.assertGreaterEqual(player.defense - before['defense'], growth['defense'] + 2)
        self.assertGreaterEqual(player.speed - before['speed'], growth['speed'] + 1)
        self.assertEqual(player.hp, player.max_hp)
        self.assertEqual(player.mp, player.max_mp)

        # 技能可突破 5 级上限至 7 级
        player.skill_points = 5
        self.assertTrue(player.upgrade_skill(0)[0])
        self.assertEqual(player.skill_levels[0], 6)
        self.assertTrue(player.upgrade_skill(0)[0])
        self.assertEqual(player.skill_levels[0], 7)
        ok, msg = player.upgrade_skill(0)
        self.assertFalse(ok)
        self.assertIn('满级', msg)
        self.assertGreater(player.get_skill_multiplier(0), 2.10)

    def test_class_advance_dispatch_requires_confirm_and_renders(self):
        screen = ensure_screen((800, 600))
        renderer = UIRenderer(screen)
        gs = make_game(0)
        gs.state = 'game'
        gs.active_menu = 'class_advance'
        gs.player.level = CLASS_ADVANCEMENT_MIN_LEVEL
        gs.dungeon_floor = CLASS_ADVANCEMENT_MIN_FLOOR
        renderer.render(gs, 0.016, 60)
        actions = [b['action'] for b in renderer.buttons]
        self.assertIn('class_advance_confirm', actions)
        self.assertNotIn('close_class_advance', actions)
        for btn in renderer.buttons:
            rect = btn['rect']
            self.assertGreaterEqual(rect.left, 0, btn['action'])
            self.assertGreaterEqual(rect.top, 0, btn['action'])
            self.assertLessEqual(rect.right, 800, btn['action'])
            self.assertLessEqual(rect.bottom, 600, btn['action'])

        # 首次点击进入确认态，不直接进阶
        dispatch_action('class_advance_confirm', gs, renderer, screen, None)
        self.assertTrue(gs.class_advance_confirm)
        self.assertFalse(gs.player.class_advanced)
        # 再次点击才真正进阶
        dispatch_action('class_advance_confirm', gs, renderer, screen, None)
        self.assertTrue(gs.player.class_advanced)
        self.assertFalse(gs.class_advance_confirm)
        self.assertIn('职业进阶成功', gs.class_notice_text)

        renderer.render(gs, 0.016, 60)
        self.assertNotIn('class_advance_confirm', [b['action'] for b in renderer.buttons])
        dispatch_action('close_class_advance', gs, renderer, screen, None)
        self.assertIsNone(gs.active_menu)

    def test_ineligible_screen_has_no_advance_button(self):
        screen = ensure_screen((1024, 600))
        renderer = UIRenderer(screen)
        gs = make_game(0)
        gs.state = 'game'
        gs.active_menu = 'class_advance'
        renderer.render(gs, 0.016, 60)
        actions = [b['action'] for b in renderer.buttons]
        self.assertNotIn('class_advance_confirm', actions)
        self.assertNotIn('close_class_advance', actions)
        for btn in renderer.buttons:
            rect = btn['rect']
            self.assertGreaterEqual(rect.left, 0, btn['action'])
            self.assertGreaterEqual(rect.top, 0, btn['action'])
            self.assertLessEqual(rect.right, 1024, btn['action'])
            self.assertLessEqual(rect.bottom, 600, btn['action'])


class ClassAdvancementSaveTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.old_dir = save_manager.SAVE_DIR
        save_manager.SAVE_DIR = self.tmp.name

    def tearDown(self):
        save_manager.SAVE_DIR = self.old_dir
        self.tmp.cleanup()

    def test_save_load_preserves_advanced_state_stats_and_passive(self):
        gs = make_game(0)
        gs.player.level = CLASS_ADVANCEMENT_MIN_LEVEL
        gs.dungeon_floor = CLASS_ADVANCEMENT_MIN_FLOOR
        self.assertTrue(gs.player.advance_class(gs)[0])
        advanced_name = gs.player.get_class_display_name()
        attack = gs.player.attack
        max_hp = gs.player.max_hp
        dmg_reduction = gs.player.get_talent_stat('dmg_reduction', 0)
        ok, path = save_manager.save_game(gs, 0)
        self.assertTrue(ok)
        with open(path, 'r', encoding='utf-8') as f:
            data = json.load(f)
        self.assertTrue(data['player']['class_advanced'])
        self.assertEqual(data['player']['class_display_name'], advanced_name)

        gs2 = GameState()
        ok, msg = save_manager.load_game(gs2, 0)
        self.assertTrue(ok, msg)
        self.assertTrue(gs2.player.class_advanced)
        self.assertEqual(gs2.player.char_class, 'warrior')
        self.assertEqual(gs2.player.get_class_display_name(), advanced_name)
        self.assertEqual(gs2.player.attack, attack)
        self.assertEqual(gs2.player.max_hp, max_hp)
        self.assertEqual(gs2.player.get_talent_stat('dmg_reduction', 0), dmg_reduction)

        slots, _auto = save_manager.list_slots()
        self.assertEqual(slots[0]['class_display_name'], advanced_name)
        self.assertTrue(slots[0]['class_advanced'])

    def test_old_save_without_advanced_field_defaults_to_base_class(self):
        gs = make_game(0)
        save_manager.save_game(gs, 0)
        path = save_manager._slot_filename(0)
        with open(path, 'r', encoding='utf-8') as f:
            data = json.load(f)
        data['player'].pop('class_advanced', None)
        data['player'].pop('class_display_name', None)
        with open(path, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False)
        gs2 = GameState()
        ok, msg = save_manager.load_game(gs2, 0)
        self.assertTrue(ok, msg)
        self.assertFalse(gs2.player.class_advanced)
        self.assertEqual(gs2.player.get_class_display_name(), CLASSES['warrior']['name'])


if __name__ == '__main__':
    unittest.main()
