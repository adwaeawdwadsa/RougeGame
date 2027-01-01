# -*- coding: utf-8 -*-
"""第6项: 图鉴合并（精英/BOSS/混沌变体）、收集度奖励与筛选展示。"""
import json
import os
import tempfile
import unittest
from unittest.mock import Mock, patch

from tests.helpers import ensure_screen, make_game

from action_dispatch import dispatch_action
from bestiary import (BESTIARY_FILTER_MODES, BESTIARY_REWARDS, BestiaryManager,
                      analyze_enemy_name, format_bestiary_reward,
                      make_bestiary_listener, normalize_enemy_name)
from character import Player
from events import EventType, GameEvent
from ui import UIRenderer
import bestiary
import sounds


SMALL_CATALOG = {
    'enemy': ['史莱姆', '哥布林', '狼', '蝙蝠'],
    'boss': ['巨龙'],
    'item': ['药水'],
}


class BestiaryMergeTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.old_file = bestiary.BESTIARY_FILE
        bestiary.BESTIARY_FILE = os.path.join(self.tmp.name, 'bestiary.json')
        BestiaryManager._instance = None

    def tearDown(self):
        bestiary.BESTIARY_FILE = self.old_file
        BestiaryManager._instance = None
        self.tmp.cleanup()

    def test_analyze_enemy_name(self):
        self.assertEqual(analyze_enemy_name('史莱姆'),
                         ('史莱姆', {'elite': False, 'chaos': False, 'boss': False}))
        self.assertEqual(analyze_enemy_name('精英·史莱姆'),
                         ('史莱姆', {'elite': True, 'chaos': False, 'boss': False}))
        self.assertEqual(analyze_enemy_name('哥布林【迅捷·嗜血】'),
                         ('哥布林', {'elite': False, 'chaos': True, 'boss': False}))
        self.assertEqual(analyze_enemy_name('BOSS - 巨龙'),
                         ('巨龙', {'elite': False, 'chaos': False, 'boss': True}))
        self.assertEqual(analyze_enemy_name('精英·BOSS - 巨龙【迅捷】'),
                         ('巨龙', {'elite': True, 'chaos': True, 'boss': True}))
        self.assertEqual(normalize_enemy_name('精英·史莱姆【再生】'), '史莱姆')

    def test_record_enemy_merges_variants(self):
        bm = BestiaryManager()
        bm.record_enemy('史莱姆', 2)
        bm.record_enemy('精英·史莱姆', 3)
        bm.record_enemy('史莱姆【迅捷】', 4)
        bm.record_enemy('精英·史莱姆【迅捷·再生】', 5)
        entries = bm.get_enemy_list()
        self.assertEqual(len(entries), 1)
        name, data = entries[0]
        self.assertEqual(name, '史莱姆')
        self.assertEqual(data['count'], 4)
        self.assertEqual(data['first_floor'], 2)
        self.assertEqual(data['last_floor'], 5)
        self.assertEqual(data['elite_count'], 2)
        self.assertEqual(data['chaos_count'], 2)
        self.assertTrue(data['recorded'])

    def test_boss_routing_and_merge(self):
        bm = BestiaryManager()
        bm.record_enemy('BOSS - 巨龙', 6)
        self.assertEqual(bm.enemies_encountered, {})
        self.assertEqual(bm.bosses_defeated['巨龙'], {'count': 1, 'floor': 6})
        bm.record_boss('BOSS - 巨龙', 8)
        self.assertEqual(bm.bosses_defeated['巨龙'], {'count': 2, 'floor': 6})
        bm.record_enemy('精英·BOSS - 巨龙【迅捷】', 9)
        self.assertEqual(bm.bosses_defeated['巨龙'], {'count': 3, 'floor': 6})
        self.assertEqual(bm.enemies_encountered, {})
        self.assertEqual(len(bm.get_boss_list()), 1)

    def test_legacy_bestiary_migration(self):
        legacy = {
            'enemies': {
                '精英·史莱姆': {'count': 2, 'first_floor': 1, 'last_floor': 2},
                '哥布林【迅捷】': {'count': 3, 'first_floor': 2, 'last_floor': 4},
                'BOSS - 巨龙': {'count': 1, 'first_floor': 3, 'last_floor': 3},
            },
            'bosses': {
                'BOSS - 巨龙': {'count': 2, 'floor': 3},
            },
            'items': {
                '药水': {'count': 1, 'rarity': 'common'},
            },
            'rewards_claimed': ['10'],
        }
        with open(bestiary.BESTIARY_FILE, 'w', encoding='utf-8') as f:
            json.dump(legacy, f, ensure_ascii=False)
        bm = BestiaryManager()
        self.assertEqual(set(bm.enemies_encountered.keys()), {'史莱姆', '哥布林'})
        slime = bm.enemies_encountered['史莱姆']
        self.assertEqual(slime['count'], 2)
        self.assertEqual(slime['first_floor'], 1)
        self.assertEqual(slime['last_floor'], 2)
        self.assertEqual(slime['elite_count'], 2)
        self.assertEqual(slime['chaos_count'], 0)
        goblin = bm.enemies_encountered['哥布林']
        self.assertEqual(goblin['count'], 3)
        self.assertEqual(goblin['chaos_count'], 3)
        self.assertEqual(bm.bosses_defeated, {'巨龙': {'count': 3, 'floor': 3}})
        self.assertEqual(bm.rewards_claimed, ['10'])
        # 迁移标记为脏数据，flush 后写回规范化数据
        self.assertTrue(bm._dirty)
        bm.flush()
        with open(bestiary.BESTIARY_FILE, 'r', encoding='utf-8') as f:
            saved = json.load(f)
        self.assertIn('史莱姆', saved['enemies'])
        self.assertNotIn('精英·史莱姆', saved['enemies'])
        self.assertIn('巨龙', saved['bosses'])
        self.assertNotIn('BOSS - 巨龙', saved['bosses'])
        self.assertEqual(saved.get('rewards_claimed'), ['10'])

    def test_legacy_bestiary_raw_asset_names_migrated(self):
        legacy = {
            'enemies': {
                'formunknown1': {'count': 3, 'first_floor': 2, 'last_floor': 5},
                'page256': {'count': 1, 'first_floor': 4, 'last_floor': 4},
                '未知形态·甲': {'count': 2, 'first_floor': 1, 'last_floor': 3},
            },
            'bosses': {},
            'items': {},
            'rewards_claimed': [],
        }
        with open(bestiary.BESTIARY_FILE, 'w', encoding='utf-8') as f:
            json.dump(legacy, f, ensure_ascii=False)
        bm = BestiaryManager()
        self.assertEqual(set(bm.enemies_encountered.keys()), {'未知形态·甲', '书页·丙'})
        merged = bm.enemies_encountered['未知形态·甲']
        self.assertEqual(merged['count'], 5)
        self.assertEqual(merged['first_floor'], 1)
        self.assertEqual(merged['last_floor'], 5)
        self.assertTrue(bm._dirty)

    def test_enemy_config_has_no_raw_asset_names(self):
        from character import ENEMY_CONFIG
        leaked = [k for k, cfg in ENEMY_CONFIG.items()
                  if cfg.get('name') and cfg.get('name') == k]
        self.assertEqual(leaked, [])

    def test_listener_records_merged_variants_and_item_name_fallback(self):
        bm = BestiaryManager()
        listener = make_bestiary_listener(bm)
        p = Player('测试', 'warrior')
        p.gold = 0
        listener(GameEvent(EventType.BATTLE_VICTORY, {
            'enemy_name': '精英·史莱姆【迅捷】', 'floor': 4, 'is_boss': False,
        }, context=p))
        listener(GameEvent(EventType.BATTLE_VICTORY, {
            'enemy_name': 'BOSS - 巨龙', 'floor': 6, 'is_boss': True,
        }, context=p))
        listener(GameEvent(EventType.ITEM_PICKUP, {
            'item_name': '药水', 'rarity': 'uncommon',
        }, context=p))
        self.assertEqual(list(bm.enemies_encountered.keys()), ['史莱姆'])
        slime = bm.enemies_encountered['史莱姆']
        self.assertEqual(slime['count'], 1)
        self.assertEqual(slime['elite_count'], 1)
        self.assertEqual(slime['chaos_count'], 1)
        self.assertEqual(bm.bosses_defeated, {'巨龙': {'count': 1, 'floor': 6}})
        self.assertIn('药水', bm.items_obtained)
        self.assertEqual(bm.items_obtained['药水']['count'], 1)
        self.assertEqual(bm.items_obtained['药水']['rarity'], 'uncommon')


class BestiaryRewardTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.old_file = bestiary.BESTIARY_FILE
        bestiary.BESTIARY_FILE = os.path.join(self.tmp.name, 'bestiary.json')
        BestiaryManager._instance = None
        self.catalog_patcher = patch('bestiary.get_bestiary_catalog',
                                     return_value=SMALL_CATALOG)
        self.catalog_patcher.start()

    def tearDown(self):
        self.catalog_patcher.stop()
        bestiary.BESTIARY_FILE = self.old_file
        BestiaryManager._instance = None
        self.tmp.cleanup()

    def test_completion_rewards_claimed_once(self):
        bm = BestiaryManager()
        p = Player('测试', 'warrior')
        p.gold = 0
        p.rune_shards = 0

        bm.record_enemy('史莱姆', 1, player=p)  # 1/6 = 17% -> 10%
        self.assertEqual(p.gold, 200)
        self.assertEqual(p.rune_shards, 0)
        self.assertEqual(bm.rewards_claimed, ['10'])
        nxt = bm.pop_notification()
        self.assertIn('10%', nxt[1])
        self.assertIn('金币+200', nxt[1])

        bm.record_enemy('哥布林', 2, player=p)  # 2/6 = 33% -> 25%
        self.assertEqual(p.gold, 200 + 400)
        self.assertEqual(p.rune_shards, 3)
        self.assertEqual(bm.rewards_claimed, ['10', '25'])

        bm.record_enemy('狼', 3, player=p)  # 3/6 = 50% -> 50%
        self.assertEqual(p.gold, 200 + 400 + 700)
        self.assertEqual(p.rune_shards, 3 + 6)
        stats = bm.get_stats()
        self.assertEqual(stats['completion_percent'], 50)
        self.assertEqual(stats['rewards_claimed'], ['10', '25', '50'])
        self.assertEqual(stats['next_reward']['percent'], 75)

        # 重复记录不重复发奖
        bm.record_enemy('史莱姆', 1, player=p)
        self.assertEqual(p.gold, 1300)
        self.assertEqual(p.rune_shards, 9)
        self.assertEqual(len(bm.pending_notifications), 2)  # 还剩 25%、50% 两条未弹出

        bm.record_boss('巨龙', 5, player=p)   # 4/6 = 67%
        self.assertEqual(p.gold, 1300)
        bm.record_item('药水', 'common', player=p)  # 5/6 = 83% -> 75%
        self.assertEqual(p.gold, 1300 + 1000)
        self.assertEqual(p.rune_shards, 9 + 10)
        self.assertEqual(bm.rewards_claimed, ['10', '25', '50', '75'])

        # 重新读档保留已领取奖励，不重复发放
        BestiaryManager._instance = None
        bm2 = BestiaryManager()
        self.assertEqual(bm2.rewards_claimed, ['10', '25', '50', '75'])
        p2 = Player('测试', 'warrior')
        p2.gold = 0
        p2.rune_shards = 0
        bm2.record_item('药水', 'common', player=p2)
        self.assertEqual(p2.gold, 0)
        self.assertEqual(p2.rune_shards, 0)

    def test_check_rewards_waits_for_player_context(self):
        bm = BestiaryManager()
        bm.record_enemy('史莱姆', 1)
        bm.record_enemy('哥布林', 2)
        self.assertEqual(bm.rewards_claimed, [])
        self.assertEqual(bm.get_stats()['completion_percent'], 33)
        p = Player('测试', 'warrior')
        p.gold = 0
        p.rune_shards = 0
        claimed = bm.check_rewards(p)
        self.assertEqual([m['id'] for m in claimed], ['10', '25'])
        self.assertEqual(p.gold, 600)
        self.assertEqual(p.rune_shards, 3)
        self.assertEqual(len(bm.pending_notifications), 2)

    def test_format_reward_text(self):
        self.assertEqual(format_bestiary_reward({'gold': 400, 'shards': 3}),
                         '金币+400 符文碎片+3')
        self.assertEqual(format_bestiary_reward({'gold': 200}), '金币+200')
        self.assertEqual(format_bestiary_reward({}), '')

    def test_filters_and_lists(self):
        bm = BestiaryManager()
        bm.record_enemy('史莱姆', 1)
        bm.record_boss('巨龙', 5)
        bm.record_item('药水', 'common')
        recorded = bm.get_enemy_list('recorded')
        self.assertEqual(len(recorded), 1)
        self.assertEqual(recorded[0][0], '史莱姆')
        unrecorded = bm.get_enemy_list('unrecorded')
        self.assertEqual(len(unrecorded), 3)
        self.assertTrue(all(not d['recorded'] for _, d in unrecorded))
        self.assertNotIn('史莱姆', [n for n, _ in unrecorded])
        all_entries = bm.get_enemy_list('all')
        self.assertEqual(len(all_entries), 4)
        self.assertEqual(all_entries[0][0], '史莱姆')
        self.assertTrue(all_entries[0][1]['recorded'])
        self.assertFalse(all_entries[-1][1]['recorded'])

        self.assertEqual(len(bm.get_boss_list('recorded')), 1)
        self.assertEqual(len(bm.get_boss_list('unrecorded')), 0)
        self.assertEqual(len(bm.get_boss_list('all')), 1)
        self.assertEqual(len(bm.get_item_list('recorded')), 1)
        self.assertEqual(len(bm.get_item_list('unrecorded')), 0)

        stats = bm.get_stats()
        self.assertEqual(stats['enemy_found'], 1)
        self.assertEqual(stats['enemy_total'], 4)
        self.assertEqual(stats['boss_found'], 1)
        self.assertEqual(stats['item_found'], 1)
        self.assertEqual(stats['completion_percent'], 50)
        self.assertEqual(stats['next_reward']['percent'], 75)
        self.assertEqual(len(BESTIARY_REWARDS), 5)

    def test_reward_notification_ui_poll(self):
        screen = ensure_screen((800, 600))
        renderer = UIRenderer(screen)
        gs = make_game(0)
        fake_bm = Mock()
        fake_bm.pop_notification.side_effect = [
            ('图鉴里程碑 10%', '收集度达到 10%（奖励: 金币+200）'), None,
        ]
        with patch.object(BestiaryManager, 'get', return_value=fake_bm):
            with patch.object(sounds, 'play') as mock_play:
                renderer.render(gs, 0.016, 60)
                self.assertTrue(any(call.args and call.args[0] == 'achievement'
                                    for call in mock_play.call_args_list))


class BestiaryUITests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.old_file = bestiary.BESTIARY_FILE
        bestiary.BESTIARY_FILE = os.path.join(self.tmp.name, 'bestiary.json')
        BestiaryManager._instance = None
        self.catalog_patcher = patch('bestiary.get_bestiary_catalog',
                                     return_value=SMALL_CATALOG)
        self.catalog_patcher.start()
        self.bm = BestiaryManager()
        self.bm.record_enemy('精英·史莱姆', 2)
        self.bm.record_boss('BOSS - 巨龙', 5)
        self.bm.record_item('药水', 'common')

    def tearDown(self):
        self.catalog_patcher.stop()
        bestiary.BESTIARY_FILE = self.old_file
        BestiaryManager._instance = None
        self.tmp.cleanup()

    def test_bestiary_screen_filter_and_tabs(self):
        screen = ensure_screen((800, 600))
        renderer = UIRenderer(screen)
        gs = make_game(0)
        gs.state = 'game'
        gs.active_menu = 'bestiary'
        gs.bestiary_tab = 'enemy'
        gs.bestiary_filter = 'recorded'
        with patch.object(BestiaryManager, 'get', return_value=self.bm):
            renderer.render(gs, 0.016, 60)
            actions = [b['action'] for b in renderer.buttons]
            for action in ('bestiary_tab_enemy', 'bestiary_tab_boss',
                           'bestiary_tab_item', 'bestiary_filter_cycle'):
                self.assertIn(action, actions)
            self.assertNotIn('close_bestiary', actions)
            self._assert_bounds(renderer.buttons, 800, 600)

            # 筛选循环: recorded -> all -> unrecorded -> recorded
            for expected in ('all', 'unrecorded', 'recorded'):
                self.assertTrue(dispatch_action('bestiary_filter_cycle', gs, renderer, screen, None))
                self.assertEqual(gs.bestiary_filter, expected)
                renderer.render(gs, 0.016, 60)
                self._assert_bounds(renderer.buttons, 800, 600)

            # 三个分类在各筛选下都能正常渲染
            for tab in ('enemy', 'boss', 'item'):
                gs.bestiary_tab = tab
                for mode in BESTIARY_FILTER_MODES:
                    gs.bestiary_filter = mode
                    renderer.render(gs, 0.016, 60)
                    self._assert_bounds(renderer.buttons, 800, 600)

        screen2 = ensure_screen((1600, 900))
        renderer2 = UIRenderer(screen2)
        with patch.object(BestiaryManager, 'get', return_value=self.bm):
            gs.bestiary_tab = 'enemy'
            gs.bestiary_filter = 'all'
            renderer2.render(gs, 0.016, 60)
            self._assert_bounds(renderer2.buttons, 1600, 900)

    def test_open_bestiary_resets_filter(self):
        gs = make_game(0)
        gs.state = 'game'
        gs.active_menu = None
        gs.bestiary_filter = 'all'
        gs.bestiary_scroll = 3
        self.assertTrue(dispatch_action('explore_bestiary', gs, None, None, None))
        self.assertEqual(gs.active_menu, 'bestiary')
        self.assertEqual(gs.bestiary_tab, 'enemy')
        self.assertEqual(gs.bestiary_filter, 'recorded')
        self.assertEqual(gs.bestiary_scroll, 0)

    @staticmethod
    def _assert_bounds(buttons, width, height):
        for btn in buttons:
            rect = btn['rect']
            if not (0 <= rect.left and rect.right <= width and
                    0 <= rect.top and rect.bottom <= height):
                raise AssertionError(f"按钮越界: {btn['action']} {rect} in {width}x{height}")


if __name__ == '__main__':
    unittest.main()
