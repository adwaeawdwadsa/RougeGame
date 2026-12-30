# -*- coding: utf-8 -*-
"""暂停菜单「玩家列表」功能回归测试。"""
import unittest

from tests.helpers import ensure_screen, make_game

from action_dispatch import PAUSE_MENU_OPTIONS, dispatch_action
from character import Enemy
from data.classes import CLASSES
from ui import UIRenderer


class PausePlayerListTests(unittest.TestCase):
    def _actions(self, renderer):
        return [b['action'] for b in renderer.buttons]

    def test_pause_menu_has_player_list_and_fits_screen(self):
        for size in ((800, 600), (1024, 600), (1280, 720)):
            screen = ensure_screen(size)
            renderer = UIRenderer(screen)
            gs = make_game(0)
            gs.state = 'pause_menu'
            renderer.render(gs, 0.016, 60)
            pause_buttons = [b for b in renderer.buttons if b['action'].startswith('pause_menu_')]
            self.assertEqual(len(pause_buttons), len(PAUSE_MENU_OPTIONS))
            self.assertIn('pause_menu_player_list', self._actions(renderer))
            screen_rect = screen.get_rect()
            for btn in pause_buttons:
                self.assertTrue(screen_rect.contains(btn['rect']), (size, btn))
            for i in range(len(pause_buttons)):
                for j in range(i + 1, len(pause_buttons)):
                    self.assertFalse(pause_buttons[i]['rect'].colliderect(pause_buttons[j]['rect']),
                                     (size, pause_buttons[i], pause_buttons[j]))

    def test_open_and_close_player_list_dispatch(self):
        screen = ensure_screen((1280, 720))
        renderer = UIRenderer(screen)
        gs = make_game(0)
        gs.state = 'pause_menu'
        self.assertTrue(dispatch_action('pause_menu_player_list', gs, renderer, screen, None))
        self.assertEqual(gs.state, 'game')
        self.assertEqual(gs.active_menu, 'player_list')
        self.assertEqual(gs.previous_state, 'pause_menu')

        renderer.render(gs, 0.016, 60)
        self.assertIn('close_player_list', self._actions(renderer))
        self.assertTrue(dispatch_action('close_player_list', gs, renderer, screen, None))
        self.assertIsNone(gs.active_menu)
        self.assertEqual(gs.state, 'pause_menu')
        self.assertIsNone(gs.previous_state)

    def test_player_list_render_single_player(self):
        for size in ((800, 600), (1280, 720)):
            screen = ensure_screen(size)
            renderer = UIRenderer(screen)
            gs = make_game(list(CLASSES.keys()).index('priest'))
            gs.state = 'game'
            gs.active_menu = 'player_list'
            renderer.render(gs, 0.016, 60)
            self.assertIn('close_player_list', self._actions(renderer))
            close_btn = next(b for b in renderer.buttons if b['action'] == 'close_player_list')
            self.assertTrue(screen.get_rect().contains(close_btn['rect']))

    def test_player_list_render_multiplayer(self):
        for size in ((800, 600), (1024, 600), (1280, 720)):
            screen = ensure_screen(size)
            renderer = UIRenderer(screen)
            gs = make_game(list(CLASSES.keys()).index('priest'))
            gs.add_player('player_2', char_class='mage', name='法师队友')
            gs.add_player('player_3', char_class='warrior', name='很长很长的测试玩家名字用于验证截断显示')
            enemy = Enemy('训练木桩', 9999, 1, 0, 1, 0, 0)
            gs.start_battle(enemy=enemy)
            gs.players['player_2'].hp = 10
            gs.players['player_2'].shield = 25
            gs.players['player_3'].hp = 0
            gs.players['player_3'].is_alive = False
            gs.current_actor_id = 'player_2'
            gs.state = 'game'
            gs.active_menu = 'player_list'
            renderer.render(gs, 0.016, 60)
            self.assertIn('close_player_list', self._actions(renderer))
            close_btn = next(b for b in renderer.buttons if b['action'] == 'close_player_list')
            self.assertTrue(screen.get_rect().contains(close_btn['rect']))


if __name__ == '__main__':
    unittest.main()
