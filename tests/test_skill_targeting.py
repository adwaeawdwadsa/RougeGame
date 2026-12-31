# -*- coding: utf-8 -*-
"""多敌人编队下的技能释放目标选择测试。"""
import unittest

import pygame

from tests.helpers import make_game, ensure_screen
from character import Enemy
from combat_loop import CombatLoop
from game_commands import apply_command


def _make_battle(floor=5, class_index=0, enemy_count=3):
    gs = make_game(class_index=class_index, rebirth_count=2 if class_index == 5 else 0)
    gs.state = 'game'
    gs.pending_story_id = None
    gs.dungeon_floor = floor
    gs.start_battle()
    enemies = []
    for i in range(enemy_count):
        e = Enemy(f'木桩{i + 1}', 10000, 1, 0, 1, 1, 1)
        e.is_alive = True
        e.elements = []
        e.element_resist = {}
        enemies.append(e)
    gs.set_battle_enemies(enemies)
    gs.player.level = 20
    gs.player.mp = 999
    gs.player.max_mp = 999
    gs.player.attack = 500
    gs.player.speed = 999
    return gs, enemies


class SkillTargetSelectionTests(unittest.TestCase):
    def test_single_target_skill_opens_target_menu_without_consuming_turn(self):
        gs, enemies = _make_battle()
        loop = CombatLoop(gs)
        loop._use_skill(1)  # 战士 重击: 单体物理伤害
        self.assertEqual(gs.active_menu, CombatLoop.MENU_ENEMY_TARGET)
        self.assertEqual(gs.enemy_target_choices, [0, 1, 2])
        self.assertEqual(gs.enemy_target_pending_skill_index, 1)
        self.assertEqual(gs.enemy_target_index, 0)
        self.assertEqual(gs.turn_count, 0)
        self.assertEqual(gs.player.mp, 999)
        self.assertTrue(all(e.hp == 10000 for e in enemies))

    def test_default_target_follows_current_enemy(self):
        gs, enemies = _make_battle()
        gs.select_enemy_target(enemy=enemies[1])
        loop = CombatLoop(gs)
        loop._use_skill(1)
        self.assertEqual(gs.active_menu, CombatLoop.MENU_ENEMY_TARGET)
        self.assertEqual(gs.enemy_target_choices[gs.enemy_target_index], 1)

    def test_keyboard_confirm_releases_skill_on_selected_enemy(self):
        gs, enemies = _make_battle()
        loop = CombatLoop(gs)
        loop._use_skill(1)
        loop.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RIGHT))
        self.assertEqual(gs.enemy_target_index, 1)
        loop.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN))
        self.assertLess(enemies[1].hp, 10000)
        self.assertEqual(enemies[0].hp, 10000)
        self.assertEqual(enemies[2].hp, 10000)
        self.assertIs(gs.current_enemy, enemies[1])
        self.assertEqual(gs.active_menu, CombatLoop.MENU_ACTION)
        self.assertLess(gs.player.mp, 999)
        self.assertEqual(gs.turn_count, 1)
        self.assertEqual(gs.enemy_target_choices, [])
        self.assertIsNone(gs.enemy_target_pending_skill_index)

    def test_cancel_returns_to_skill_menu_without_turn(self):
        gs, enemies = _make_battle()
        loop = CombatLoop(gs)
        loop._use_skill(1)
        loop.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE))
        self.assertEqual(gs.active_menu, CombatLoop.MENU_SKILLS)
        self.assertEqual(gs.enemy_target_choices, [])
        self.assertIsNone(gs.enemy_target_pending_skill_index)
        self.assertEqual(gs.turn_count, 0)
        self.assertEqual(gs.player.mp, 999)
        self.assertTrue(all(e.hp == 10000 for e in enemies))

    def test_right_click_cancels_target_menu(self):
        gs, _enemies = _make_battle()
        loop = CombatLoop(gs)
        loop._use_skill(1)
        loop.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=3, pos=(10, 10)))
        self.assertEqual(gs.active_menu, CombatLoop.MENU_SKILLS)
        self.assertEqual(gs.turn_count, 0)

    def test_click_target_card_releases_skill(self):
        from ui import UIRenderer
        gs, enemies = _make_battle()
        loop = CombatLoop(gs)
        loop._use_skill(1)
        screen = ensure_screen((1280, 720))
        renderer = UIRenderer(screen)
        renderer.render(gs, 0.016, 60)
        rects = gs.ui_enemy_target_rects
        self.assertEqual(len(rects), 3)
        enemy_index, rect = rects[2]
        self.assertEqual(enemy_index, 2)
        loop.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=rect.center))
        self.assertLess(enemies[2].hp, 10000)
        self.assertEqual(enemies[0].hp, 10000)
        self.assertEqual(enemies[1].hp, 10000)
        self.assertIs(gs.current_enemy, enemies[2])

    def test_aoe_skill_skips_target_menu(self):
        gs, enemies = _make_battle()
        loop = CombatLoop(gs)
        loop._use_skill(2)  # 战士 旋风斩: 群体技能
        self.assertNotEqual(gs.active_menu, CombatLoop.MENU_ENEMY_TARGET)
        self.assertTrue(all(e.hp < 10000 for e in enemies))
        self.assertEqual(gs.enemy_target_choices, [])

    def test_single_enemy_skill_executes_directly(self):
        gs, enemies = _make_battle(floor=1, enemy_count=1)
        loop = CombatLoop(gs)
        loop._use_skill(1)
        self.assertEqual(gs.enemy_target_choices, [])
        self.assertLess(enemies[0].hp, 10000)

    def test_network_command_with_target_enemy_index(self):
        gs, enemies = _make_battle()
        res = apply_command(gs, {
            'type': 'combat_action', 'action_type': 'skill',
            'skill_index': 1, 'target_enemy_index': 2,
        }, actor_id='player')
        self.assertTrue(res.ok, getattr(res, 'message', ''))
        self.assertLess(enemies[2].hp, 10000)
        self.assertEqual(enemies[0].hp, 10000)
        self.assertEqual(enemies[1].hp, 10000)
        self.assertIs(gs.current_enemy, enemies[2])

    def test_network_command_rejects_invalid_target(self):
        gs, enemies = _make_battle()
        res = apply_command(gs, {
            'type': 'combat_action', 'action_type': 'skill',
            'skill_index': 1, 'target_enemy_index': 99,
        }, actor_id='player')
        self.assertFalse(res.ok)
        self.assertTrue(all(e.hp == 10000 for e in enemies))


class ConvertedAoeSkillsTests(unittest.TestCase):
    def test_each_class_has_multiple_aoe_skills(self):
        from data.classes import CLASSES
        for class_key, cfg in CLASSES.items():
            aoe_names = [s.get('name') for s in cfg['skills'] if s.get('aoe')]
            self.assertGreaterEqual(len(aoe_names), 2, (class_key, aoe_names))
        all_aoe = {s.get('name') for cfg in CLASSES.values() for s in cfg['skills'] if s.get('aoe')}
        for name in ('反击风暴', '剧毒云', '元素风暴', '穿透箭', '多重射击',
                     '神圣审判', '腐蚀诅咒', '虚弱诅咒', '疾风连刺'):
            self.assertIn(name, all_aoe)

    def _cast(self, class_index, skill_name):
        gs, enemies = _make_battle(class_index=class_index, enemy_count=3)
        gs.player.level = 30
        gs.player.unlocked_skills = set(range(len(gs.player.skills)))
        gs.player.mp = 999
        gs.player.max_mp = 999
        gs.player.attack = 500
        skill_index = next(i for i, s in enumerate(gs.player.skills) if s.get('name') == skill_name)
        loop = CombatLoop(gs)
        loop._use_skill(skill_index)
        return gs, enemies, loop

    def test_converted_aoe_damage_skills_hit_all_enemies(self):
        cases = [
            (0, '反击风暴', 'physical'),
            (1, '元素风暴', 'fire'),
            (2, '穿透箭', 'physical'),
            (2, '多重射击', 'physical'),
            (3, '神圣审判', 'lightning'),
            (4, '腐蚀诅咒', 'poison_damage'),
            (4, '虚弱诅咒', 'debuff_damage'),
            (5, '疾风连刺', 'physical'),
        ]
        for class_index, skill_name, skill_type in cases:
            with self.subTest(skill=skill_name):
                gs, enemies, _loop = self._cast(class_index, skill_name)
                self.assertNotEqual(gs.active_menu, CombatLoop.MENU_ENEMY_TARGET)
                self.assertEqual(gs.enemy_target_choices, [])
                self.assertTrue(all(e.hp < 10000 for e in enemies), (skill_name, [e.hp for e in enemies]))
                if skill_type == 'poison_damage':
                    for e in enemies:
                        self.assertTrue(any(b.get('type') == 'poison' for b in e.buffs))
                elif skill_type == 'debuff_damage':
                    for e in enemies:
                        self.assertTrue(any(b.get('type') == 'atk_down' for b in e.buffs))

    def test_poison_cloud_aoe_poisons_all_enemies(self):
        gs, enemies, _loop = self._cast(1, '剧毒云')
        self.assertNotEqual(gs.active_menu, CombatLoop.MENU_ENEMY_TARGET)
        self.assertEqual(gs.enemy_target_choices, [])
        for e in enemies:
            self.assertTrue(any(b.get('type') == 'poison' for b in e.buffs), getattr(e, 'buffs', None))

    def test_aoe_skill_descriptions_mention_group(self):
        warrior = make_game(class_index=0).player
        idx = next(i for i, s in enumerate(warrior.skills) if s.get('name') == '反击风暴')
        lines = warrior.get_skill_description(idx)
        self.assertTrue(any('群体技能' in line for line in lines), lines)

        mage = make_game(class_index=1).player
        idx = next(i for i, s in enumerate(mage.skills) if s.get('name') == '剧毒云')
        lines = mage.get_skill_description(idx)
        self.assertTrue(any('群体技能' in line and '所有存活敌人' in line for line in lines), lines)


if __name__ == '__main__':
    unittest.main()
