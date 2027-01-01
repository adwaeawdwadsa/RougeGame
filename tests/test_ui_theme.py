# -*- coding: utf-8 -*-
"""UI 设计系统(theme)与重设计界面的渲染/布局回归测试。"""
import unittest

import pygame

from tests.helpers import ensure_screen, make_game

from ui import UIRenderer, theme


class UIThemePrimitivesTests(unittest.TestCase):
    def setUp(self):
        self.screen = ensure_screen((1024, 600))

    def test_semantic_tokens_defined(self):
        for name in ('BG', 'CARD', 'CARD_ELEVATED', 'FOREGROUND', 'MUTED_FG', 'PRIMARY',
                     'PRIMARY_SOFT', 'BORDER', 'RING', 'SUCCESS', 'WARNING', 'DESTRUCTIVE',
                     'INFO', 'GOLD', 'PURPLE'):
            color = getattr(theme, name)
            self.assertEqual(len(color), 3, name)
            self.assertTrue(all(0 <= c <= 255 for c in color), name)

    def test_primitives_render_without_error(self):
        surf = pygame.Surface((640, 360))
        rect = pygame.Rect(20, 20, 220, 120)
        theme.draw_card(surf, rect, accent=theme.PRIMARY, selected=True, accent_bar=True)
        theme.draw_card(surf, pygame.Rect(260, 20, 220, 120), hover=True, accent=theme.INFO)
        btn = pygame.Rect(20, 160, 160, 34)
        theme.draw_button(surf, btn, "确认按钮", pygame.font.Font(None, 16), variant='default', selected=True)
        theme.draw_button(surf, btn, "禁用按钮", pygame.font.Font(None, 16), enabled=False)
        badge_rect = theme.draw_badge(surf, (20, 210), "已准备", variant='success')
        self.assertGreater(badge_rect.width, 0)
        theme.draw_input(surf, pygame.Rect(20, 240, 200, 32), "hello", pygame.font.Font(None, 16), active=True)
        theme.draw_progress(surf, pygame.Rect(20, 290, 200, 8), 0.6, color=theme.SUCCESS)
        theme.draw_dialog(surf, pygame.Rect(260, 160, 300, 160), accent=theme.GOLD)
        theme.draw_empty_state(surf, pygame.Rect(260, 160, 300, 160), "空状态", "暂无内容",
                               pygame.font.Font(None, 18), pygame.font.Font(None, 14))
        theme.draw_section_header(surf, 20, 320, "标题", pygame.font.Font(None, 16),
                                  subtitle="副标题", small_font=pygame.font.Font(None, 12),
                                  divider_width=200)

    def test_button_truncates_long_text(self):
        font = pygame.font.Font(None, 20)
        self.assertTrue(theme.truncate_text("这是一个非常非常长的按钮文字", font, 40).endswith("…"))
        self.assertEqual(theme.truncate_text("短", font, 400), "短")


class RedesignedScreensTests(unittest.TestCase):
    def _render(self, game_state, size):
        screen = ensure_screen(size)
        renderer = UIRenderer(screen)
        renderer.render(game_state, 0.016, 60)
        rect = screen.get_rect()
        for btn in renderer.buttons:
            self.assertTrue(rect.contains(btn['rect']), (size, game_state.state,
                                                         game_state.active_menu, btn))
        return renderer, screen

    def test_main_menu_and_multiplayer_screens(self):
        for size in ((800, 600), (1024, 600), (1280, 720)):
            screen = ensure_screen(size)
            renderer = UIRenderer(screen)
            gs = make_game(0)
            gs.state = 'main_menu'
            renderer.render(gs, 0.016, 60)
            actions = [b['action'] for b in renderer.buttons]
            self.assertIn('main_menu_start', actions)
            screen_rect = screen.get_rect()
            for btn in renderer.buttons:
                self.assertTrue(screen_rect.contains(btn['rect']), (size, btn))

            for state in ('multiplayer_menu', 'multiplayer_join', 'multiplayer_lobby'):
                gs = make_game(0)
                gs.state = state
                gs.multiplayer_role = 'host'
                self._render(gs, size)

    def test_class_advance_skill_village_map_screens(self):
        for size in ((800, 600), (1024, 600), (1280, 720)):
            # 职业进阶
            gs = make_game(0)
            gs.state = 'game'
            gs.active_menu = 'class_advance'
            self._render(gs, size)
            # 技能管理
            gs = make_game(0)
            gs.state = 'game'
            gs.active_menu = 'skill_manage'
            gs.player.skill_points = 5
            renderer, _ = self._render(gs, size)
            actions = [b['action'] for b in renderer.buttons]
            self.assertTrue(any(a.startswith('skill_manage_upgrade_') or a == 'skill_reset'
                                for a in actions), size)
            self.assertNotIn('close_skill_manage', actions, size)
            # 村庄
            gs = make_game(0)
            gs.state = 'game'
            gs.active_menu = 'village'
            renderer, _ = self._render(gs, size)
            actions = [b['action'] for b in renderer.buttons]
            self.assertIn('npc_open_dialogue', actions)
            self.assertIn('village_open_storage', actions)
            self.assertIn('village_goto_shop', actions)
            # 世界地图: 未解锁 + 已解锁
            gs = make_game(0)
            gs.state = 'game'
            gs.active_menu = 'world_map'
            gs.dungeon_floor = 1
            self._render(gs, size)
            gs.dungeon_floor = 16
            self._render(gs, size)

    def test_region_exchange_screen(self):
        from world_map import travel_to_region, add_region_reputation
        for size in ((800, 600), (1024, 600), (1280, 720)):
            gs = make_game(0)
            gs.state = 'game'
            gs.active_menu = 'world_map'
            gs.dungeon_floor = 20
            gs.map_unlocked = True
            travel_to_region(gs, 'forest')
            renderer, _ = self._render(gs, size)
            actions = [b['action'] for b in renderer.buttons]
            self.assertIn('map_open_exchange', actions)
            add_region_reputation(gs.player, 'forest', 50)
            gs.active_menu = 'region_exchange'
            renderer, _ = self._render(gs, size)
            actions = [b['action'] for b in renderer.buttons]
            self.assertIn('region_exchange_offer_0', actions)
            self.assertNotIn('close_region_exchange', actions)


if __name__ == '__main__':
    unittest.main()
