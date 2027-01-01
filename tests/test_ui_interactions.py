# -*- coding: utf-8 -*-
"""界面交互增强测试: 手型光标、右键返回、滚轮滚动/翻页与悬停反馈渲染。"""
import unittest
from unittest import mock

import pygame

from tests.helpers import ensure_screen, make_game
from ui import UIRenderer
import main as main_module
from action_dispatch import handle_mouse_wheel
from combat_loop import CombatLoop
from items import create_item_instance


class _Wheel:
    def __init__(self, y):
        self.y = y


class UIInteractionTests(unittest.TestCase):
    def setUp(self):
        self.screen = ensure_screen((1280, 720))
        self.renderer = UIRenderer(self.screen)

    def test_right_click_back_conditions(self):
        gs = make_game(0)
        gs.state = 'game'
        loop = CombatLoop(gs)
        self.assertTrue(main_module.should_right_click_back(gs, loop))
        gs.chat_input_active = True
        self.assertFalse(main_module.should_right_click_back(gs, loop))
        gs.chat_input_active = False
        gs.mp_password_modal_active = True
        self.assertFalse(main_module.should_right_click_back(gs, loop))
        gs.mp_password_modal_active = False
        gs.active_menu = 'room_select'
        self.assertFalse(main_module.should_right_click_back(gs, loop))
        gs.active_menu = 'random_event'
        self.assertFalse(main_module.should_right_click_back(gs, loop))
        gs.active_menu = None
        gs.battle_active = True
        self.assertFalse(main_module.should_right_click_back(gs, loop))
        gs.state = 'pause_menu'
        self.assertTrue(main_module.should_right_click_back(gs, loop))

    def test_pointer_cursor_hand_over_button(self):
        gs = make_game(0)
        gs.state = 'game'
        gs.battle_active = False
        ui = self.renderer
        ui.buttons = [{'action': 'dummy', 'rect': pygame.Rect(100, 100, 120, 40)}]
        cache = {'kind': None}
        calls = []
        with mock.patch.object(main_module, 'apply_custom_cursor', return_value=False), \
                mock.patch.object(pygame.mouse, 'get_pos', return_value=(150, 120)), \
                mock.patch.object(pygame.mouse, 'set_cursor', side_effect=lambda c: calls.append(c)):
            main_module.update_pointer_cursor(ui, gs, cache)
            self.assertEqual(cache['kind'], 'hand')
            self.assertEqual(calls[-1], pygame.SYSTEM_CURSOR_HAND)
            # 状态未变时不重复调用 set_cursor
            main_module.update_pointer_cursor(ui, gs, cache)
            self.assertEqual(len(calls), 1)
        with mock.patch.object(main_module, 'apply_custom_cursor', return_value=False), \
                mock.patch.object(pygame.mouse, 'get_pos', return_value=(10, 10)), \
                mock.patch.object(pygame.mouse, 'set_cursor', side_effect=lambda c: calls.append(c)):
            main_module.update_pointer_cursor(ui, gs, cache)
            self.assertEqual(cache['kind'], 'arrow')
            self.assertEqual(calls[-1], pygame.SYSTEM_CURSOR_ARROW)

    def test_pointer_cursor_prefers_custom_cursor(self):
        gs = make_game(0)
        gs.state = 'game'
        gs.battle_active = False
        ui = self.renderer
        ui.buttons = []
        cache = {'kind': None}
        with mock.patch.object(main_module, 'apply_custom_cursor', return_value=True) as apply_mock, \
                mock.patch.object(pygame.mouse, 'get_pos', return_value=(5, 5)), \
                mock.patch.object(pygame.mouse, 'set_cursor') as set_mock:
            main_module.update_pointer_cursor(ui, gs, cache)
            self.assertTrue(cache.get('custom'))
            self.assertEqual(apply_mock.call_count, 1)
            set_mock.assert_not_called()

    def test_pointer_cursor_over_battle_action_rect(self):
        gs = make_game(0)
        gs.state = 'game'
        gs.battle_active = True
        gs.ui_battle_action_rects = [(0, pygame.Rect(200, 400, 100, 50))]
        gs.ui_skill_card_rects = []
        gs.ui_escape_confirm_rects = {}
        ui = self.renderer
        ui.buttons = []
        cache = {'kind': None}
        with mock.patch.object(main_module, 'apply_custom_cursor', return_value=False), \
                mock.patch.object(pygame.mouse, 'get_pos', return_value=(210, 410)), \
                mock.patch.object(pygame.mouse, 'set_cursor') as mocked:
            main_module.update_pointer_cursor(ui, gs, cache)
        self.assertEqual(cache['kind'], 'hand')
        mocked.assert_called_with(pygame.SYSTEM_CURSOR_HAND)

    def test_wheel_scrolls_bestiary(self):
        gs = make_game(0)
        gs.state = 'game'
        gs.active_menu = 'bestiary'
        gs.bestiary_scroll = 0
        handle_mouse_wheel(gs, self.renderer, _Wheel(-1))
        self.assertEqual(gs.bestiary_scroll, 1)
        handle_mouse_wheel(gs, self.renderer, _Wheel(1))
        handle_mouse_wheel(gs, self.renderer, _Wheel(1))
        self.assertEqual(gs.bestiary_scroll, 0)

    def test_wheel_flips_inventory_page(self):
        gs = make_game(0)
        gs.state = 'inventory'
        gs.inventory_filter = 'all'
        gs.inventory_sort = 'default'
        gs.inventory_page = 0
        gs.player.inventory = [create_item_instance('small_hp_potion') for _ in range(gs.items_per_page + 5)]
        handle_mouse_wheel(gs, self.renderer, _Wheel(-1))
        self.assertEqual(gs.inventory_page, 1)
        handle_mouse_wheel(gs, self.renderer, _Wheel(1))
        self.assertEqual(gs.inventory_page, 0)

    def test_wheel_switches_shop_selection(self):
        gs = make_game(0)
        gs.state = 'shop'
        gs.shop_tab = 'auction'
        gs.auction_items = [{'item': create_item_instance('small_hp_potion')} for _ in range(3)]
        gs.selected_auction_index = 0
        handle_mouse_wheel(gs, self.renderer, _Wheel(-1))
        self.assertEqual(gs.selected_auction_index, 1)
        handle_mouse_wheel(gs, self.renderer, _Wheel(1))
        self.assertEqual(gs.selected_auction_index, 0)
        gs.shop_tab = 'blackmarket'
        gs.selected_bm_index = 0
        handle_mouse_wheel(gs, self.renderer, _Wheel(-1))
        self.assertEqual(gs.selected_bm_index, 1)

    def test_hover_render_no_error(self):
        # 悬停反馈相关界面渲染不报错
        gs = make_game(0)
        gs.state = 'game'
        gs.active_menu = 'achievement'
        gs.achievement_scroll = 0
        gs.achievement_index = 1
        self.renderer.render(gs, 0.016, 60)
        gs.active_menu = 'crafting'
        gs.crafting_category = 'all'
        gs.selected_craft_index = 1
        self.renderer.render(gs, 0.016, 60)
        gs.active_menu = 'talent'
        gs.talent_branch_index = 1
        self.renderer.render(gs, 0.016, 60)
        gs.active_menu = 'player_status'
        gs.relic_overview_open = False
        self.renderer.render(gs, 0.016, 60)
        gs = make_game(0)
        gs.state = 'inventory'
        self.renderer.render(gs, 0.016, 60)
        gs = make_game(0)
        gs.state = 'shop'
        gs.shop_tab = 'auction'
        gs.refresh_shop()
        self.renderer.render(gs, 0.016, 60)


if __name__ == '__main__':
    unittest.main()
