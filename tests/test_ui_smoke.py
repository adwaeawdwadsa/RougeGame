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
        self.assertNotIn('close_player_status', self.actions())
        dispatch_action('toggle_status_detail', gs, self.renderer, self.screen, None)
        self.assertTrue(gs.status_detail_view)
        self.renderer.render(gs, 0.016, 60)
        self.assertIn('toggle_status_detail', self.actions())
        self.assertNotIn('close_player_status', self.actions())

    def test_talent_ultimate_card_render_and_click(self):
        from action_dispatch import dispatch_action
        gs = make_game(0)
        gs.state = 'game'
        gs.active_menu = 'talent'
        gs.talent_branch_index = 0
        gs.player.talent_points = 20
        self.renderer.render(gs, 0.016, 60)
        self.assertIn('talent_learn_0_6', self.actions())  # 攻击系第7个普通天赋: 战技精通
        self.assertIn('talent_learn_0_7', self.actions())  # 攻击系第8个普通天赋: 猎杀本能
        self.assertIn('talent_learn_0_8', self.actions())  # 攻击系8普通+终极卡
        dispatch_action('talent_learn_0_8', gs, self.renderer, self.screen, None)
        self.assertNotIn('ult_war_god', gs.player.learned_talents)
        for _ in range(5):
            gs.player.learn_talent('atk_pwr')
        for _ in range(3):
            gs.player.learn_talent('crit_rate')
        self.renderer.render(gs, 0.016, 60)
        dispatch_action('talent_learn_0_8', gs, self.renderer, self.screen, None)
        self.assertEqual(gs.player.learned_talents.get('ult_war_god'), 1)

    def test_talent_hover_tooltip_shows_details(self):
        from unittest.mock import patch
        gs = make_game(0)
        gs.state = 'game'
        gs.active_menu = 'talent'
        gs.talent_branch_index = 0
        gs.player.talent_points = 20
        gs.player.learn_talent('atk_pwr')
        self.renderer.render(gs, 0.016, 60)
        actions = {b['action']: b['rect'] for b in self.renderer.buttons
                   if b['action'].startswith('talent_learn_')}
        rect = actions['talent_learn_0_0']
        with patch('pygame.mouse.get_pos', return_value=rect.center):
            self.renderer.render(gs, 0.016, 60)
        joined = '\n'.join(getattr(gs, 'talent_tooltip_lines', []))
        self.assertIn('力量强化', joined)
        self.assertIn('当前效果', joined)
        self.assertIn('下一级', joined)
        self.assertIn('本系已投入', joined)
        self.assertIn('说明:', joined)
        # 终极卡未解锁时显示解锁条件
        rect_ult = actions['talent_learn_0_8']
        with patch('pygame.mouse.get_pos', return_value=rect_ult.center):
            self.renderer.render(gs, 0.016, 60)
        joined_ult = '\n'.join(getattr(gs, 'talent_tooltip_lines', []))
        self.assertIn('解锁条件', joined_ult)
        # 关闭显示提示后不弹窗
        gs.settings['show_tips'] = False
        with patch('pygame.mouse.get_pos', return_value=rect.center):
            self.renderer.render(gs, 0.016, 60)
        self.assertEqual(getattr(gs, 'talent_tooltip_lines', []), [])

    def test_skill_manage_screen_upgrade_awaken_and_reset(self):
        from action_dispatch import dispatch_action
        gs = make_game(0)
        gs.state = 'game'
        gs.active_menu = 'skill_manage'
        gs.player.skill_points = 8
        gs.player.gold = 1000
        self.renderer.render(gs, 0.016, 60)
        actions = {b['action']: b['rect'] for b in self.renderer.buttons}
        self.assertIn('skill_manage_upgrade_1', actions)
        self.assertNotIn('close_skill_manage', actions)
        dispatch_action('skill_manage_upgrade_1', gs, self.renderer, self.screen, None)
        self.assertEqual(gs.player.skill_levels[1], 2)
        for _ in range(3):
            dispatch_action('skill_manage_upgrade_1', gs, self.renderer, self.screen, None)
        self.assertEqual(gs.player.skill_levels[1], 5)
        self.renderer.render(gs, 0.016, 60)
        actions = {b['action']: b['rect'] for b in self.renderer.buttons}
        self.assertIn('skill_awaken_1_power', actions)
        self.assertIn('skill_awaken_1_swift', actions)
        self.assertIn('skill_reset', actions)
        dispatch_action('skill_awaken_1_power', gs, self.renderer, self.screen, None)
        self.assertEqual(gs.player.get_skill_awakening(1), 'power')
        # 洗点需二次确认
        dispatch_action('skill_reset', gs, self.renderer, self.screen, None)
        self.assertTrue(gs.skill_reset_confirm)
        self.assertEqual(gs.player.skill_levels[1], 5)
        dispatch_action('skill_reset', gs, self.renderer, self.screen, None)
        self.assertEqual(gs.player.skill_levels[1], 1)
        self.assertEqual(gs.player.skill_points, 8)
        # 关闭界面
        dispatch_action('close_skill_manage', gs, self.renderer, self.screen, None)
        self.assertIsNone(gs.active_menu)

    def test_village_and_storage_ui_render(self):
        from action_dispatch import dispatch_action
        gs = make_game(0)
        gs.state = 'game'
        gs.player.gold = 500
        gs.player.inventory = [{'name': '铁剑', 'rarity': 'common', 'type': 'equipment'}]
        gs.player.storage = [{'name': '药水', 'quantity': 2, 'rarity': 'common', 'type': 'consumable'}]
        dispatch_action('explore_village', gs, self.renderer, self.screen, None)
        q = gs.ensure_village_quest()
        q['kills'] = q['target_kills']  # 悬赏可领取时按钮才会注册
        self.renderer.render(gs, 0.016, 60)
        actions = set(self.actions())
        for expected in ('village_rest', 'village_claim_quest', 'village_open_storage',
                         'village_goto_shop', 'village_goto_crafting', 'village_goto_runes'):
            self.assertIn(expected, actions)
        self.assertNotIn('close_village', actions)
        dispatch_action('village_open_storage', gs, self.renderer, self.screen, None)
        self.renderer.render(gs, 0.016, 60)
        actions = set(self.actions())
        self.assertIn('village_store_0', actions)
        self.assertIn('village_take_0', actions)
        self.assertNotIn('close_village_storage', actions)
        dispatch_action('village_store_0', gs, self.renderer, self.screen, None)
        self.assertEqual(gs.player.inventory, [])
        self.assertEqual(len(gs.player.storage), 2)

    def test_divine_crafting_and_blueprint_ui_render(self):
        from crafting import get_recipes_by_category
        from items import create_item_instance, generate_divine_weapon
        gs = make_game(0)
        gs.state = 'game'
        gs.active_menu = 'crafting'
        gs.crafting_category = 'forge'
        recipes = get_recipes_by_category('forge')
        gs.selected_craft_index = next(i for i, r in enumerate(recipes)
                                       if r['id'] == 'forge_divine_weapon')
        gs.player.gold = 5000
        self.renderer.render(gs, 0.016, 60)
        self.assertIn('craft_execute', self.actions())
        gs.player.inventory.append(create_item_instance('blueprint_divine_weapon'))
        gs.player.inventory.append(generate_divine_weapon('warrior', 5))
        self.renderer.render(gs, 0.016, 60)
        gs.active_menu = 'inventory'
        gs.inventory_filter = 'all'
        gs.inventory_selected_index = len(gs.player.inventory) - 1
        self.renderer.render(gs, 0.016, 60)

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


class BattleInteractionTests(unittest.TestCase):
    """战斗界面交互: 鼠标点击/悬停、按钮热区、面板关闭与误触保护"""

    def setUp(self):
        import pygame
        from combat_loop import CombatLoop
        self.pygame = pygame
        self.screen = ensure_screen((1024, 600))
        self.renderer = UIRenderer(self.screen)
        self.loop = CombatLoop(None)

    def _setup_battle(self, class_index=0, enemy_hp=99999):
        from character import Enemy
        gs = make_game(class_index)
        gs.state = 'game'
        gs.current_enemy = Enemy('木桩', enemy_hp, 1, 0, 1, 0, 0)
        gs.battle_active = True
        gs.active_menu = 'action'
        gs.selected_action = 0
        gs.log_messages = []
        self.loop.game_state = gs
        return gs

    def _click(self, pos, button=1):
        ev = self.pygame.event.Event(self.pygame.MOUSEBUTTONDOWN, {'pos': pos, 'button': button})
        return self.loop.handle_event(ev)

    def test_action_bar_registers_rects_and_click_defend(self):
        gs = self._setup_battle()
        gs.player.hp = 50
        self.renderer.render(gs, 0.016, 60)
        rects = dict(gs.ui_battle_action_rects)
        self.assertEqual(len(rects), 6)
        self.assertTrue(self._click(rects[1].center))
        self.assertGreater(gs.player.hp, 50)
        # 回合结束后重置回主行动菜单
        self.assertEqual(gs.active_menu, 'action')

    def test_skill_hover_select_and_click_use(self):
        from action_dispatch import update_hover_selection
        gs = self._setup_battle(class_index=1)
        gs.active_menu = 'skills'
        gs.player.selected_skill_index = 0
        self.renderer.render(gs, 0.016, 60)
        rects = dict(gs.ui_skill_card_rects)
        target = rects[1]
        motion = self.pygame.event.Event(self.pygame.MOUSEMOTION, {'pos': target.center})
        self.assertFalse(self.loop.handle_event(motion))  # 非战斗循环事件
        update_hover_selection(gs, self.renderer, target.center)
        self.assertEqual(gs.player.selected_skill_index, 1)
        self.assertTrue(self._click(target.center))
        self.assertEqual(gs.active_menu, 'action')
        self.assertLess(gs.current_enemy.hp, gs.current_enemy.max_hp)

    def test_click_skill_without_mp_does_not_consume_turn(self):
        gs = self._setup_battle(class_index=1)
        gs.active_menu = 'skills'
        gs.player.mp = 0
        gs.player.selected_skill_index = 0
        self.renderer.render(gs, 0.016, 60)
        rect = dict(gs.ui_skill_card_rects)[1]
        hp_before = gs.current_enemy.hp
        self.assertTrue(self._click(rect.center))
        self.assertEqual(gs.current_enemy.hp, hp_before)
        self.assertEqual(gs.player.mp, 0)
        self.assertEqual(gs.active_menu, 'skills')
        self.assertTrue(any('MP不足' in msg for msg, _ in gs.log_messages))

    def test_skill_on_cooldown_click_blocked_without_consuming_turn(self):
        gs = self._setup_battle(class_index=0)
        gs.player.mp = 999
        gs.active_menu = 'skills'
        gs.player.selected_skill_index = 0
        self.renderer.render(gs, 0.016, 60)
        rect = dict(gs.ui_skill_card_rects)[1]
        self.assertTrue(self._click(rect.center))
        self.assertEqual(gs.player.get_skill_cooldown_remaining(1), 1)
        self.assertEqual(gs.active_menu, 'action')

        # 冷却中再次点击: 停留在技能菜单, 不消耗回合与MP
        gs.active_menu = 'skills'
        self.renderer.render(gs, 0.016, 60)
        enemy_hp = gs.current_enemy.hp
        mp_before = gs.player.mp
        self.assertTrue(self._click(rect.center))
        self.assertEqual(gs.current_enemy.hp, enemy_hp)
        self.assertEqual(gs.player.mp, mp_before)
        self.assertEqual(gs.active_menu, 'skills')
        self.assertTrue(any('冷却中' in msg for msg, _ in gs.log_messages))

    def test_escape_confirm_buttons_clickable(self):
        gs = self._setup_battle()
        gs.active_menu = 'escape_confirm'
        self.renderer.render(gs, 0.016, 60)
        rects = gs.ui_escape_confirm_rects
        self.assertIn('yes', rects)
        self.assertIn('no', rects)
        self.assertTrue(self._click(rects['no'].center))
        self.assertEqual(gs.active_menu, 'action')

    def test_enemy_info_close_and_sprite_click(self):
        gs = self._setup_battle()
        self.renderer.render(gs, 0.016, 60)
        self.assertTrue(self._click(gs.ui_battle_enemy_rect.center))
        self.assertEqual(gs.active_menu, 'enemy_info')
        self.renderer.render(gs, 0.016, 60)
        self.assertIsNotNone(gs.ui_enemy_info_close_rect)
        self.assertTrue(self._click(gs.ui_enemy_info_close_rect.center))
        self.assertEqual(gs.active_menu, 'action')

    def test_player_sprite_click_opens_status(self):
        gs = self._setup_battle()
        self.renderer.render(gs, 0.016, 60)
        self.assertTrue(self._click(gs.ui_battle_player_rect.center))
        self.assertEqual(gs.active_menu, 'player_status')


class SettingsVolumeTests(unittest.TestCase):
    def test_init_volume_updates_cached_sounds(self):
        import sounds

        class Dummy:
            def __init__(self):
                self.vol = None

            def set_volume(self, v):
                self.vol = v

        old = dict(sounds._sounds)
        old_vol = sounds._volume
        try:
            d = Dummy()
            sounds._sounds.clear()
            sounds._sounds['hit'] = d
            sounds.init_volume(0.35)
            self.assertAlmostEqual(d.vol, 0.35)
            self.assertAlmostEqual(sounds._volume, 0.35)
            sounds.init_volume(1.5)
            self.assertAlmostEqual(d.vol, 1.0)
        finally:
            sounds._sounds.clear()
            sounds._sounds.update(old)
            sounds._volume = old_vol

    def test_settings_slider_adjust_applies_volume_immediately(self):
        from unittest.mock import patch
        from action_dispatch import _h_settings_item
        gs = make_game(0)
        gs.state = 'settings'
        gs.settings['sound_volume'] = 40
        gs.settings_selection = 0
        calls = []

        class DummySound:
            def set_volume(self, v):
                calls.append(('button', v))

        with patch('sounds.init_volume', side_effect=lambda v: calls.append(('sfx', v))):
            _h_settings_item('settings_item_0', gs, None, None, DummySound())
        self.assertEqual(gs.settings['sound_volume'], 50)
        self.assertIn(('sfx', 0.5), calls)
        self.assertIn(('button', 0.5), calls)
        # 100 再点回到 0, 便于降低音量
        gs.settings['sound_volume'] = 100
        calls.clear()
        with patch('sounds.init_volume', side_effect=lambda v: calls.append(('sfx', v))):
            _h_settings_item('settings_item_0', gs, None, None, DummySound())
        self.assertEqual(gs.settings['sound_volume'], 0)
        self.assertIn(('sfx', 0.0), calls)

    def test_apply_settings_runtime_syncs_sfx_volume(self):
        from unittest.mock import patch
        from action_dispatch import _apply_volume_only
        gs = make_game(0)
        gs.settings['sound_volume'] = 25
        calls = []

        class DummySound:
            def set_volume(self, v):
                calls.append(v)

        with patch('sounds.init_volume', side_effect=lambda v: calls.append(('sfx', v))):
            _apply_volume_only(gs, DummySound())
        self.assertIn(('sfx', 0.25), calls)
        self.assertIn(0.25, calls)

    def test_settings_volume_slider_rect_registered(self):
        screen = ensure_screen((1024, 600))
        r = UIRenderer(screen)
        gs = make_game(0)
        gs.state = 'settings'
        r.render(gs, 0.016, 60)
        self.assertIsNotNone(r.settings_slider_rect)
        self.assertIsNotNone(r.settings_slider_track)
        self.assertLessEqual(r.settings_slider_rect.right, 1024)


class UILayoutRegressionTests(unittest.TestCase):
    """界面布局回归: 符文/战斗/村庄/状态/天赋/成就/装备在窄窗口下的重叠与残影问题"""

    def _renderer_for(self, size):
        screen = ensure_screen(size)
        return screen, UIRenderer(screen)

    def _assert_buttons_valid(self, renderer, w, h):
        rects = []
        for b in renderer.buttons:
            r = b['rect']
            self.assertGreaterEqual(r.left, 0, b['action'])
            self.assertGreaterEqual(r.top, 0, b['action'])
            self.assertLessEqual(r.right, w, b['action'])
            self.assertLessEqual(r.bottom, h, b['action'])
            rects.append((b['action'], r))
        for i in range(len(rects)):
            for j in range(i + 1, len(rects)):
                a_name, ra = rects[i]
                b_name, rb = rects[j]
                inter = ra.clip(rb)
                self.assertFalse(
                    inter.width > 2 and inter.height > 2,
                    f'{a_name} 与 {b_name} 重叠: {inter}'
                )
        return dict(rects)

    def _make_runes_game(self):
        from runes import create_rune_instance, equip_rune
        gs = make_game(0)
        gs.state = 'game'
        gs.active_menu = 'runes'
        gs.player.runes = [
            create_rune_instance('flame', floor=3, rarity='rare', level=2),
            create_rune_instance('frost', floor=3, rarity='rare', level=2),
        ]
        for i in range(len(gs.player.runes)):
            equip_rune(gs.player, i)
        gs.rune_notice_text = '已保存符文预设 1'
        gs.rune_notice_color = (140, 220, 160)
        return gs

    def test_runes_screen_800_buttons_and_footer_hint_no_overlap(self):
        gs = self._make_runes_game()
        screen, renderer = self._renderer_for((800, 600))
        renderer.render(gs, 0.016, 60)
        rects = self._assert_buttons_valid(renderer, 800, 600)
        for action in ('rune_preset_save_0', 'rune_preset_load_0',
                       'rune_preset_save_1', 'rune_preset_load_1'):
            self.assertIn(action, rects)
        self.assertNotIn('close_runes', rects)
        hint = renderer.footer_hint_rect
        self.assertIsNotNone(hint)
        self.assertGreaterEqual(hint.left, 0)
        self.assertLessEqual(hint.right, 800)

    def test_runes_screen_1024_footer_hint_clear_of_close_button(self):
        gs = self._make_runes_game()
        screen, renderer = self._renderer_for((1024, 600))
        renderer.render(gs, 0.016, 60)
        rects = self._assert_buttons_valid(renderer, 1024, 600)
        self.assertNotIn('close_runes', rects)
        hint = renderer.footer_hint_rect
        self.assertIsNotNone(hint)
        self.assertGreaterEqual(hint.left, 0)
        self.assertLessEqual(hint.right, 1024)

    def test_battle_action_rects_no_overlap_at_800(self):
        from character import Enemy
        screen, renderer = self._renderer_for((800, 600))
        gs = make_game(0)
        gs.state = 'game'
        gs.current_enemy = Enemy('木桩', 500, 1, 0, 1, 0, 0)
        gs.battle_active = True
        gs.active_menu = 'action'
        gs.selected_action = 0
        renderer.render(gs, 0.016, 60)
        rects = [r for _, r in gs.ui_battle_action_rects]
        self.assertEqual(len(rects), 6)
        for r in rects:
            self.assertGreaterEqual(r.left, 0)
            self.assertLessEqual(r.right, 800)
        for i in range(len(rects)):
            for j in range(i + 1, len(rects)):
                inter = rects[i].clip(rects[j])
                self.assertFalse(inter.width > 0 and inter.height > 0,
                                 f'战斗行动按钮重叠: {rects[i]} / {rects[j]}')

    def test_village_and_storage_render_background_before_overlay(self):
        from unittest.mock import patch
        screen, renderer = self._renderer_for((1024, 600))
        gs = make_game(0)
        gs.state = 'game'
        gs.active_menu = 'village'
        calls = []
        with patch.object(renderer, 'draw_background',
                          side_effect=lambda *a, **k: calls.append('bg')), \
             patch.object(renderer, 'draw_village_screen',
                          side_effect=lambda *a, **k: calls.append('village')), \
             patch.object(renderer, 'draw_village_storage_screen',
                          side_effect=lambda *a, **k: calls.append('storage')):
            renderer.render(gs, 0.016, 60)
            self.assertEqual(calls, ['bg', 'village'])
            calls.clear()
            gs.active_menu = 'village_storage'
            renderer.render(gs, 0.016, 60)
            self.assertEqual(calls, ['bg', 'storage'])

    def test_status_detail_and_equipment_800_buttons_valid(self):
        screen, renderer = self._renderer_for((800, 600))
        gs = make_game(0)
        gs.state = 'game'
        gs.active_menu = 'player_status'
        gs.status_detail_view = True
        renderer.render(gs, 0.016, 60)
        self._assert_buttons_valid(renderer, 800, 600)

        gs.active_menu = 'equipment'
        gs.equip_confirm_dialog = None
        renderer.render(gs, 0.016, 60)
        self._assert_buttons_valid(renderer, 800, 600)

    def test_talent_and_achievement_800_buttons_valid(self):
        screen, renderer = self._renderer_for((800, 600))
        gs = make_game(0)
        gs.state = 'game'
        gs.active_menu = 'talent'
        gs.player.talent_points = 6
        renderer.render(gs, 0.016, 60)
        self._assert_buttons_valid(renderer, 800, 600)
        gs.active_menu = 'achievement'
        renderer.render(gs, 0.016, 60)
        self._assert_buttons_valid(renderer, 800, 600)


if __name__ == '__main__':
    unittest.main()
