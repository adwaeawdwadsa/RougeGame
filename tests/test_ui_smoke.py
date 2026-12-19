# -*- coding: utf-8 -*-
import unittest

from tests.helpers import ensure_screen, make_game

from data.classes import CLASSES
from game_state import GameState
from ui import UIRenderer


class UISmokeTests(unittest.TestCase):
    def setUp(self):
        self.screen = ensure_screen((1280, 720))
        self.renderer = UIRenderer(self.screen)

    def actions(self):
        return [b['action'] for b in self.renderer.buttons]

    def test_main_menu_locked_and_unlocked(self):
        gs = GameState()
        gs.state = 'main_menu'
        self.renderer.render(gs, 0.016, 60)
        self.assertNotIn('main_menu_chaos', self.actions())

        gs.rebirth_count = 5
        self.renderer.render(gs, 0.016, 60)
        self.assertIn('main_menu_chaos', self.actions())

    def test_class_select_locked_assassin(self):
        gs = GameState()
        gs.state = 'class_select'
        gs.selected_class = list(CLASSES.keys()).index('assassin')
        self.renderer.render(gs, 0.016, 60)
        self.assertNotIn('class_select_assassin', self.actions())

        gs.rebirth_count = 2
        self.renderer.render(gs, 0.016, 60)
        self.assertIn('class_select_assassin', self.actions())

    def test_equipment_screen_has_no_close_button(self):
        gs = make_game()
        gs.active_menu = 'equipment'
        self.renderer.render(gs, 0.016, 60)
        self.assertNotIn('close_equipment', self.actions())

    def test_exploration_and_panels_render(self):
        gs = make_game(list(CLASSES.keys()).index('priest'), rebirth_count=2)
        gs.state = 'game'
        gs.active_menu = None
        self.renderer.render(gs, 0.016, 60)
        for menu in ('inventory', 'player_status', 'talent'):
            gs.active_menu = menu
            self.renderer.render(gs, 0.016, 60)

    def test_ending_screen_render(self):
        gs = make_game(rebirth_count=3)
        gs.state = 'ending'
        gs.ending_type = 'true'
        self.renderer.render(gs, 0.016, 60)
        self.assertIn('ending_continue', self.actions())

    def test_necromancer_shadow_battle_skill_render(self):
        from character import Enemy
        gs = make_game(list(CLASSES.keys()).index('necromancer'), rebirth_count=2)
        gs.state = 'game'
        gs.current_enemy = Enemy('暗影木桩', 500, 10, 2, 1, 0, 0)
        gs.battle_active = True
        gs.active_menu = 'skills'
        gs.player.selected_skill_index = 1
        self.renderer.render(gs, 0.016, 60)
        self.assertIn('暗影', ' '.join(gs.player.get_skill_description(1)))
        gs.active_menu = 'talent'
        self.renderer.render(gs, 0.016, 60)

    def test_status_detail_view_toggle_and_render(self):
        from action_dispatch import dispatch_action
        gs = make_game(0)
        gs.state = 'game'
        gs.active_menu = 'player_status'
        gs.status_detail_view = False
        self.renderer.render(gs, 0.016, 60)
        self.assertIn('toggle_status_detail', self.actions())
        self.assertIn('close_player_status', self.actions())
        dispatch_action('toggle_status_detail', gs, self.renderer, self.screen, None)
        self.assertTrue(gs.status_detail_view)
        self.renderer.render(gs, 0.016, 60)
        self.assertIn('toggle_status_detail', self.actions())
        self.assertIn('close_player_status', self.actions())

    def test_talent_ultimate_card_render_and_click(self):
        from action_dispatch import dispatch_action
        gs = make_game(0)
        gs.state = 'game'
        gs.active_menu = 'talent'
        gs.talent_branch_index = 0
        gs.player.talent_points = 20
        self.renderer.render(gs, 0.016, 60)
        self.assertIn('talent_learn_0_6', self.actions())  # 攻击系6普通+终极卡
        dispatch_action('talent_learn_0_6', gs, self.renderer, self.screen, None)
        self.assertNotIn('ult_war_god', gs.player.learned_talents)
        for _ in range(5):
            gs.player.learn_talent('atk_pwr')
        for _ in range(3):
            gs.player.learn_talent('crit_rate')
        self.renderer.render(gs, 0.016, 60)
        dispatch_action('talent_learn_0_6', gs, self.renderer, self.screen, None)
        self.assertEqual(gs.player.learned_talents.get('ult_war_god'), 1)

    def test_locked_skill_battle_menu_render(self):
        from character import Enemy
        gs = make_game(0)
        gs.state = 'game'
        gs.current_enemy = Enemy('木桩', 500, 10, 2, 1, 0, 0)
        gs.battle_active = True
        gs.active_menu = 'skills'
        gs.player.selected_skill_index = 4
        self.assertFalse(gs.player.is_skill_unlocked(4))
        self.renderer.render(gs, 0.016, 60)
        self.assertTrue(gs.player.is_skill_unlocked(0))


if __name__ == '__main__':
    unittest.main()
