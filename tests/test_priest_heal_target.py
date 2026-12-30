# -*- coding: utf-8 -*-
"""牧师治疗技能多人目标选择回归测试。"""
import unittest

import pygame

from tests.helpers import ensure_screen, make_game

from character import Enemy
from combat_loop import CombatLoop
from data.classes import CLASSES
from game_commands import apply_command
from ui import UIRenderer

PRIEST_INDEX = list(CLASSES.keys()).index('priest')
HEAL_SKILL = 3       # 治愈术
SHIELD_SKILL = 4     # 神圣护盾
BUFF_SKILL = 5       # 祝福
CLEANSE_SKILL = 6    # 净化
SHIELD_HEAL_SKILL = 9  # 圣辉庇护


def _setup_coop_battle():
    gs = make_game(PRIEST_INDEX)
    host = gs.player
    ally = gs.add_player('player_2', char_class='warrior', name='队友')
    enemy = Enemy('训练木桩', 99999, 0, 0, 1, 0, 0)
    gs.start_battle(enemy=enemy)
    host.mp = 999
    host.hp = host.max_hp
    ally.hp = 20
    return gs, host, ally


class HealTargetLogicTests(unittest.TestCase):
    def test_single_player_heal_defaults_to_self(self):
        gs = make_game(PRIEST_INDEX)
        p = gs.player
        p.hp = 10
        p.mp = 999
        enemy = Enemy('木桩', 99999, 0, 0, 1, 0, 0)
        gs.start_battle(enemy=enemy)
        res, msg = p.use_skill(HEAL_SKILL, enemy)
        self.assertIsNotNone(res, msg)
        self.assertGreater(res['heal'], 0)
        self.assertGreater(p.hp, 10)
        self.assertEqual(res.get('target_name'), p.name)

    def test_heal_skill_targets_ally_in_coop(self):
        gs, host, ally = _setup_coop_battle()
        result = apply_command(gs, {
            'type': 'combat_action', 'action_type': 'skill',
            'skill_index': HEAL_SKILL, 'target_actor_id': 'player_2',
        }, actor_id='player')
        self.assertTrue(result.ok, result.message)
        raw = result.data.get('raw') or {}
        self.assertEqual(raw.get('target_actor_id'), 'player_2')
        self.assertGreater(ally.hp, 20)
        self.assertEqual(host.hp, host.max_hp)
        self.assertLess(host.mp, 999)
        self.assertIn('队友', gs.log_messages[-1][0] if gs.log_messages else '')
        self.assertEqual(gs.current_actor_id, 'player_2')

    def test_shield_heal_and_cleanse_target_ally(self):
        gs, host, ally = _setup_coop_battle()
        host.level = 12
        host.unlock_skills_for_level(notify=False)
        ally.hp = 20
        ally.shield = 0

        res = apply_command(gs, {
            'type': 'combat_action', 'action_type': 'skill',
            'skill_index': SHIELD_HEAL_SKILL, 'target_actor_id': 'player_2',
        }, actor_id='player')
        self.assertTrue(res.ok, res.message)
        self.assertGreater(ally.shield, 0)
        self.assertGreater(ally.hp, 20)
        self.assertEqual(host.shield, 0)

        gs.current_actor_id = 'player'
        ally.hp = 15
        ally.add_status('poison', 5, 3, '中毒')
        ally.add_status('atk_down', 20, 3, '降攻')
        host.mp = 999
        res = apply_command(gs, {
            'type': 'combat_action', 'action_type': 'skill',
            'skill_index': CLEANSE_SKILL, 'target_actor_id': 'player_2',
        }, actor_id='player')
        self.assertTrue(res.ok, res.message)
        self.assertFalse(ally.has_status('poison'))
        self.assertFalse(ally.has_status('atk_down'))
        self.assertGreater(ally.hp, 15)

    def test_invalid_or_dead_target_rejected(self):
        gs, host, ally = _setup_coop_battle()
        res = apply_command(gs, {
            'type': 'combat_action', 'action_type': 'skill',
            'skill_index': HEAL_SKILL, 'target_actor_id': 'ghost',
        }, actor_id='player')
        self.assertFalse(res.ok)
        self.assertEqual(res.code, 'invalid_target')

        ally.hp = 0
        ally.is_alive = False
        res = apply_command(gs, {
            'type': 'combat_action', 'action_type': 'skill',
            'skill_index': HEAL_SKILL, 'target_actor_id': 'player_2',
        }, actor_id='player')
        self.assertFalse(res.ok)
        self.assertEqual(res.code, 'invalid_target')
        self.assertEqual(host.mp, 999)

    def test_skill_description_mentions_target_choice(self):
        gs = make_game(PRIEST_INDEX)
        for idx in (HEAL_SKILL, CLEANSE_SKILL, SHIELD_HEAL_SKILL, SHIELD_SKILL, BUFF_SKILL):
            desc = '\n'.join(gs.player.get_skill_description(idx))
            self.assertIn('选择生效目标', desc, idx)

    def test_shield_and_buff_skills_target_ally(self):
        gs, host, ally = _setup_coop_battle()
        host.level = 6
        host.unlock_skills_for_level(notify=False)
        host.shield = 0
        ally.shield = 0

        res = apply_command(gs, {
            'type': 'combat_action', 'action_type': 'skill',
            'skill_index': SHIELD_SKILL, 'target_actor_id': 'player_2',
        }, actor_id='player')
        self.assertTrue(res.ok, res.message)
        raw = res.data.get('raw') or {}
        self.assertEqual(raw.get('target_actor_id'), 'player_2')
        self.assertGreater(ally.shield, 0)
        self.assertTrue(ally.has_status('def_up'))
        self.assertEqual(host.shield, 0)
        self.assertFalse(host.has_status('def_up'))

        gs.current_actor_id = 'player'
        host.mp = 999
        res = apply_command(gs, {
            'type': 'combat_action', 'action_type': 'skill',
            'skill_index': BUFF_SKILL, 'target_actor_id': 'player_2',
        }, actor_id='player')
        self.assertTrue(res.ok, res.message)
        self.assertTrue(ally.has_status('atk_up'))
        self.assertFalse(host.has_status('atk_up'))

        # 阵亡目标同样拦截
        gs.current_actor_id = 'player'
        ally.hp = 0
        ally.is_alive = False
        res = apply_command(gs, {
            'type': 'combat_action', 'action_type': 'skill',
            'skill_index': SHIELD_SKILL, 'target_actor_id': 'player_2',
        }, actor_id='player')
        self.assertFalse(res.ok)
        self.assertEqual(res.code, 'invalid_target')

    def test_single_player_shield_and_buff_stay_self(self):
        gs = make_game(PRIEST_INDEX)
        p = gs.player
        p.level = 6
        p.unlock_skills_for_level(notify=False)
        p.mp = 999
        p.shield = 0
        enemy = Enemy('木桩', 99999, 0, 0, 1, 0, 0)
        gs.start_battle(enemy=enemy)
        res, msg = p.use_skill(SHIELD_SKILL, enemy)
        self.assertIsNotNone(res, msg)
        self.assertGreater(p.shield, 0)
        self.assertTrue(p.has_status('def_up'))
        res, msg = p.use_skill(BUFF_SKILL, enemy)
        self.assertIsNotNone(res, msg)
        self.assertTrue(p.has_status('atk_up'))

    def test_all_priest_support_skills_are_targetable(self):
        from data.classes import ALLY_TARGET_SKILL_TYPES
        damage_types = {'physical', 'fire', 'ice', 'lightning', 'shadow'}
        priest_skills = CLASSES['priest']['skills']
        for idx, skill in enumerate(priest_skills):
            stype = skill['type']
            if stype in damage_types:
                self.assertNotIn(stype, ALLY_TARGET_SKILL_TYPES, idx)
            else:
                self.assertIn(stype, ALLY_TARGET_SKILL_TYPES,
                              f"牧师技能 {skill['name']}({stype}) 未支持选择生效目标")


class HealTargetLoopTests(unittest.TestCase):
    def test_loop_opens_menu_and_defaults_to_most_injured(self):
        gs, host, ally = _setup_coop_battle()
        loop = CombatLoop(gs)
        loop._use_skill(HEAL_SKILL)
        self.assertEqual(gs.active_menu, 'heal_target')
        self.assertEqual(gs.heal_target_choices, ['player', 'player_2'])
        self.assertEqual(gs.heal_target_index, 1)
        self.assertEqual(gs.heal_pending_skill_index, HEAL_SKILL)

        self.assertTrue(loop.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN)))
        self.assertEqual(gs.active_menu, 'action')
        self.assertGreater(ally.hp, 20)
        self.assertEqual(host.hp, host.max_hp)
        self.assertLess(host.mp, 999)
        self.assertEqual(gs.current_actor_id, 'player_2')

    def test_loop_cancel_and_self_target(self):
        gs, host, ally = _setup_coop_battle()
        host.hp = 30
        ally.hp = 30
        loop = CombatLoop(gs)
        loop._use_skill(HEAL_SKILL)
        self.assertEqual(gs.active_menu, 'heal_target')
        # ESC 取消返回技能菜单且不消耗 MP
        self.assertTrue(loop.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE)))
        self.assertEqual(gs.active_menu, 'skills')
        self.assertEqual(host.mp, 999)
        self.assertEqual(host.hp, 30)

        # 数字键选择自己后回车确认
        loop._use_skill(HEAL_SKILL)
        self.assertTrue(loop.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_1)))
        self.assertEqual(gs.heal_target_index, 0)
        self.assertTrue(loop.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN)))
        self.assertEqual(gs.active_menu, 'action')
        self.assertGreater(host.hp, 30)
        self.assertEqual(ally.hp, 30)

    def test_loop_opens_target_menu_for_shield_and_buff(self):
        gs, host, ally = _setup_coop_battle()
        host.level = 6
        host.unlock_skills_for_level(notify=False)
        host.shield = 0
        loop = CombatLoop(gs)
        loop._use_skill(SHIELD_SKILL)
        self.assertEqual(gs.active_menu, 'heal_target')
        self.assertEqual(gs.heal_pending_skill_index, SHIELD_SKILL)
        self.assertTrue(loop.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN)))
        self.assertEqual(gs.active_menu, 'action')
        self.assertGreater(ally.shield, 0)
        self.assertEqual(host.shield, 0)

        gs.current_actor_id = 'player'
        host.mp = 999
        loop._use_skill(BUFF_SKILL)
        self.assertEqual(gs.active_menu, 'heal_target')
        self.assertTrue(loop.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN)))
        self.assertTrue(ally.has_status('atk_up'))
        self.assertFalse(host.has_status('atk_up'))

    def test_loop_mouse_click_target(self):
        screen = ensure_screen((1280, 720))
        renderer = UIRenderer(screen)
        gs, host, ally = _setup_coop_battle()
        loop = CombatLoop(gs)
        loop._use_skill(HEAL_SKILL)
        renderer.render(gs, 0.016, 60)
        rects = dict(getattr(gs, 'ui_heal_target_rects', []))
        self.assertIn('player_2', rects)
        click = pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1,
                                   pos=rects['player_2'].center)
        self.assertTrue(loop.handle_event(click))
        self.assertEqual(gs.active_menu, 'action')
        self.assertGreater(ally.hp, 20)
        self.assertEqual(host.hp, host.max_hp)


class HealTargetUITests(unittest.TestCase):
    def test_heal_target_panel_layout_all_resolutions(self):
        for size in ((800, 600), (1024, 600), (1280, 720)):
            screen = ensure_screen(size)
            renderer = UIRenderer(screen)
            gs = make_game(PRIEST_INDEX)
            gs.add_player('player_2', char_class='mage', name='法师队友')
            gs.add_player('player_3', char_class='archer', name='弓手队友')
            enemy = Enemy('训练木桩', 99999, 0, 0, 1, 0, 0)
            gs.start_battle(enemy=enemy)
            gs.player.mp = 999
            gs.players['player_2'].hp = max(1, gs.players['player_2'].max_hp // 2)
            loop = CombatLoop(gs)
            loop._use_skill(HEAL_SKILL)
            self.assertEqual(gs.active_menu, 'heal_target')
            renderer.render(gs, 0.016, 60)
            rects = getattr(gs, 'ui_heal_target_rects', [])
            self.assertEqual(len(rects), 3)
            screen_rect = screen.get_rect()
            for actor_id, rect in rects:
                self.assertTrue(screen_rect.contains(rect), (size, actor_id, rect))
                self.assertGreaterEqual(rect.top, renderer.log_top)
                self.assertLessEqual(rect.bottom, renderer.height)
            for i in range(len(rects)):
                for j in range(i + 1, len(rects)):
                    self.assertFalse(rects[i][1].colliderect(rects[j][1]))
        ensure_screen((1280, 720))


if __name__ == '__main__':
    unittest.main()
