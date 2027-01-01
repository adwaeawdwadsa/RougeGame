# -*- coding: utf-8 -*-
"""星轨先知 NPC 对话与星辉占卜回归测试。"""
import json
import os
import tempfile
import unittest

from tests.helpers import ensure_screen, make_game

from action_dispatch import dispatch_action
from game_state import GameState
from npc_system import (DIVINATION_BATTLES, NPC_NAME, NPC_PORTRAIT, STAR_BLESSINGS,
                        get_divination_cost, get_prophecy, roll_divination_cards)
from settings import PATHS
from ui import UIRenderer, get_npc_image
import save_manager


class NpcAssetAndDataTests(unittest.TestCase):
    def test_npc_portrait_exists_and_loads(self):
        path = os.path.join(PATHS['CHARACTERS'], NPC_PORTRAIT)
        self.assertTrue(os.path.exists(path), f'缺少 NPC 贴图: {path}')
        ensure_screen((800, 600))
        img = get_npc_image(NPC_PORTRAIT)
        self.assertIsNotNone(img)
        self.assertGreater(img.get_width(), 0)
        self.assertGreater(img.get_height(), 0)
        self.assertTrue(NPC_NAME)

    def test_divination_cards_are_three_distinct_and_cost_scales(self):
        cards = roll_divination_cards()
        self.assertEqual(len(cards), 3)
        self.assertEqual(len({c['id'] for c in cards}), 3)
        for card in cards:
            self.assertTrue(card.get('name'))
            self.assertTrue(card.get('desc'))
            self.assertTrue(card.get('bonuses'))
        self.assertLess(get_divination_cost(1), get_divination_cost(10))
        self.assertGreaterEqual(len(STAR_BLESSINGS), 3)

    def test_prophecy_is_dynamic_and_non_empty(self):
        gs = make_game(0)
        text1 = get_prophecy(gs)
        self.assertTrue(text1)
        gs.dungeon_floor = 10
        gs.player.level = 10
        text2 = get_prophecy(gs)
        self.assertTrue(text2)
        self.assertIn('进阶', text2)


class NpcDialogueFlowTests(unittest.TestCase):
    def setUp(self):
        self.screen = ensure_screen((800, 600))
        self.renderer = UIRenderer(self.screen)

    def _open(self):
        gs = make_game(0)
        gs.state = 'game'
        gs.active_menu = 'village'
        gs.in_village = True
        dispatch_action('npc_open_dialogue', gs, self.renderer, self.screen, None)
        return gs

    def test_village_shows_npc_entry_and_dialogue_stages_render(self):
        gs = make_game(0)
        gs.state = 'game'
        gs.active_menu = 'village'
        gs.in_village = True
        self.renderer.render(gs, 0.016, 60)
        actions = [b['action'] for b in self.renderer.buttons]
        self.assertIn('npc_open_dialogue', actions)
        for btn in self.renderer.buttons:
            self.assertGreaterEqual(btn['rect'].left, 0, btn['action'])
            self.assertGreaterEqual(btn['rect'].top, 0, btn['action'])
            self.assertLessEqual(btn['rect'].right, 800, btn['action'])
            self.assertLessEqual(btn['rect'].bottom, 600, btn['action'])

        for size in ((800, 600), (1024, 600)):
            screen = ensure_screen(size)
            renderer = UIRenderer(screen)
            gs = make_game(0)
            gs.state = 'game'
            gs.player.gold = 999
            gs.active_menu = 'village'
            dispatch_action('npc_open_dialogue', gs, renderer, screen, None)
            self.assertEqual(gs.active_menu, 'npc_dialogue')
            self.assertEqual(gs.npc_dialogue_stage, 'greeting')
            for stage in ('greeting', 'prophecy', 'divination', 'result'):
                if stage == 'prophecy':
                    dispatch_action('npc_talk_prophecy', gs, renderer, screen, None)
                elif stage == 'divination':
                    dispatch_action('npc_back_greeting', gs, renderer, screen, None)
                    dispatch_action('npc_open_divination', gs, renderer, screen, None)
                elif stage == 'result':
                    dispatch_action('npc_pick_0', gs, renderer, screen, None)
                self.assertEqual(gs.npc_dialogue_stage, stage)
                renderer.render(gs, 0.016, 60)
                actions = [b['action'] for b in renderer.buttons]
                if stage == 'divination':
                    self.assertIn('npc_back_greeting', actions, stage)
                else:
                    self.assertIn('close_npc_dialogue', actions, stage)
                for btn in renderer.buttons:
                    rect = btn['rect']
                    self.assertGreaterEqual(rect.left, 0, f'{stage}:{btn["action"]}')
                    self.assertGreaterEqual(rect.top, 0, f'{stage}:{btn["action"]}')
                    self.assertLessEqual(rect.right, size[0], f'{stage}:{btn["action"]}')
                    self.assertLessEqual(rect.bottom, size[1], f'{stage}:{btn["action"]}')
        ensure_screen((1280, 720))

    def test_dialogue_choices_prophecy_divination_and_blessing(self):
        gs = self._open()
        self.assertEqual(gs.active_menu, 'npc_dialogue')
        self.renderer.render(gs, 0.016, 60)
        actions = [b['action'] for b in self.renderer.buttons]
        self.assertIn('npc_talk_prophecy', actions)
        self.assertIn('npc_open_divination', actions)

        dispatch_action('npc_talk_prophecy', gs, self.renderer, self.screen, None)
        self.assertEqual(gs.npc_dialogue_stage, 'prophecy')
        self.renderer.render(gs, 0.016, 60)
        self.assertIn('npc_back_greeting', [b['action'] for b in self.renderer.buttons])

        # 金币不足时无法开启占卜
        dispatch_action('npc_back_greeting', gs, self.renderer, self.screen, None)
        gs.player.gold = 0
        dispatch_action('npc_open_divination', gs, self.renderer, self.screen, None)
        self.assertEqual(gs.npc_dialogue_stage, 'greeting')
        self.assertIn('金币不足', gs.npc_notice_text)

        # 金币充足时进入星牌选择
        cost = get_divination_cost(gs)
        gs.player.gold = cost + 50
        dispatch_action('npc_open_divination', gs, self.renderer, self.screen, None)
        self.assertEqual(gs.npc_dialogue_stage, 'divination')
        self.assertEqual(len(gs.npc_divination_cards), 3)
        self.renderer.render(gs, 0.016, 60)
        actions = [b['action'] for b in self.renderer.buttons]
        for i in range(3):
            self.assertIn(f'npc_pick_{i}', actions)

        chosen = gs.npc_divination_cards[0]
        before_stats = {k: gs.player.get_talent_stat(k, 0) for k in chosen['bonuses']}
        dispatch_action('npc_pick_0', gs, self.renderer, self.screen, None)
        self.assertEqual(gs.npc_dialogue_stage, 'result')
        self.assertEqual(gs.player.gold, 50)
        self.assertIsNotNone(gs.player.npc_blessing)
        self.assertEqual(gs.player.npc_blessing['id'], chosen['id'])
        self.assertEqual(gs.player.npc_blessing['battles_left'], DIVINATION_BATTLES)
        for stat, bonus in chosen['bonuses'].items():
            self.assertEqual(gs.player.get_talent_stat(stat, 0), before_stats[stat] + bonus, stat)
        self.renderer.render(gs, 0.016, 60)
        actions = [b['action'] for b in self.renderer.buttons]
        self.assertIn('npc_back_greeting', actions)
        self.assertIn('close_npc_dialogue', actions)

        # 祝福生效期间不能重复占卜
        dispatch_action('npc_back_greeting', gs, self.renderer, self.screen, None)
        gs.player.gold = 999
        dispatch_action('npc_open_divination', gs, self.renderer, self.screen, None)
        self.assertEqual(gs.npc_dialogue_stage, 'greeting')
        self.assertIn('仍在生效', gs.npc_notice_text)

        # 关闭对话返回村庄
        dispatch_action('close_npc_dialogue', gs, self.renderer, self.screen, None)
        self.assertEqual(gs.active_menu, 'village')
        self.assertTrue(gs.in_village)

    def test_blessing_ticks_down_and_expires_symmetrically(self):
        gs = make_game(0)
        gs.player.gold = 999
        gs.active_menu = 'npc_dialogue'
        gs.npc_dialogue_stage = 'greeting'
        dispatch_action('npc_open_divination', gs, self.renderer, self.screen, None)
        chosen = gs.npc_divination_cards[1]
        base = {k: gs.player.get_talent_stat(k, 0) for k in chosen['bonuses']}
        dispatch_action('npc_pick_1', gs, self.renderer, self.screen, None)
        self.assertIsNotNone(gs.player.npc_blessing)

        for expected in (2, 1):
            msg = gs.player.tick_npc_blessing()
            self.assertIn('剩余', msg)
            self.assertEqual(gs.player.npc_blessing['battles_left'], expected)
            for stat, bonus in chosen['bonuses'].items():
                self.assertEqual(gs.player.get_talent_stat(stat, 0), base[stat] + bonus, stat)

        msg = gs.player.tick_npc_blessing()
        self.assertIn('消散', msg)
        self.assertIsNone(gs.player.npc_blessing)
        for stat in chosen['bonuses']:
            self.assertEqual(gs.player.get_talent_stat(stat, 0), base[stat], stat)
        self.assertIsNone(gs.player.tick_npc_blessing())


class NpcBlessingSaveTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.old_dir = save_manager.SAVE_DIR
        save_manager.SAVE_DIR = self.tmp.name

    def tearDown(self):
        save_manager.SAVE_DIR = self.old_dir
        self.tmp.cleanup()

    def test_blessing_saved_and_restored_with_modifiers(self):
        gs = make_game(0)
        gs.player.gold = 999
        gs.active_menu = 'npc_dialogue'
        gs.npc_dialogue_stage = 'greeting'
        dispatch_action('npc_open_divination', gs, None, None, None)
        chosen = gs.npc_divination_cards[0]
        dispatch_action('npc_pick_0', gs, None, None, None)
        self.assertIsNotNone(gs.player.npc_blessing)
        stats = {k: gs.player.get_talent_stat(k, 0) for k in chosen['bonuses']}
        ok, _ = save_manager.save_game(gs, 0)
        self.assertTrue(ok)
        path = save_manager._slot_filename(0)
        with open(path, 'r', encoding='utf-8') as f:
            data = json.load(f)
        self.assertEqual(data['player']['npc_blessing']['id'], chosen['id'])

        gs2 = GameState()
        ok, msg = save_manager.load_game(gs2, 0)
        self.assertTrue(ok, msg)
        self.assertIsNotNone(gs2.player.npc_blessing)
        self.assertEqual(gs2.player.npc_blessing['id'], chosen['id'])
        self.assertEqual(gs2.player.npc_blessing['battles_left'], DIVINATION_BATTLES)
        for stat in chosen['bonuses']:
            self.assertEqual(gs2.player.get_talent_stat(stat, 0), stats[stat], stat)

    def test_old_save_without_blessing_defaults_to_none(self):
        gs = make_game(0)
        save_manager.save_game(gs, 0)
        path = save_manager._slot_filename(0)
        with open(path, 'r', encoding='utf-8') as f:
            data = json.load(f)
        data['player'].pop('npc_blessing', None)
        with open(path, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False)
        gs2 = GameState()
        ok, msg = save_manager.load_game(gs2, 0)
        self.assertTrue(ok, msg)
        self.assertIsNone(gs2.player.npc_blessing)


if __name__ == '__main__':
    unittest.main()
