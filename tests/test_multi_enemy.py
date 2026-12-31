# -*- coding: utf-8 -*-
"""多敌人编队战斗测试：编队生成、目标选择、单体/群体技能、敌方回合与奖励汇总。"""
import unittest

import pygame

from tests.helpers import make_game, ensure_screen
from character import Enemy
from combat import CombatSystem
from combat_loop import CombatLoop


def _make_battle(floor=5, class_index=0):
    gs = make_game(class_index=class_index)
    gs.state = 'game'
    gs.pending_story_id = None
    gs.dungeon_floor = floor
    gs.start_battle()
    return gs


def _make_dummy_enemies(gs, count, hp=10000):
    enemies = []
    for i in range(count):
        e = Enemy(f'木桩{i + 1}', hp, 1, 0, 1, 1, 1)
        e.is_alive = True
        e.elements = []
        e.element_resist = {}
        enemies.append(e)
    gs.set_battle_enemies(enemies)
    return enemies


class FormationSpawnTests(unittest.TestCase):
    def test_formation_size_by_floor(self):
        gs = _make_battle(floor=1)
        self.assertEqual(len(gs.enemies), 1)
        self.assertEqual(gs.current_enemy, gs.enemies[0])

        gs2 = _make_battle(floor=3)
        self.assertEqual(len(gs2.enemies), 2)
        self.assertEqual(len({round(e.battle_x, 3) for e in gs2.enemies}), 2)
        self.assertTrue(all(getattr(e, 'formation_scaled', False) for e in gs2.enemies))

        gs3 = _make_battle(floor=5)
        self.assertEqual(len(gs3.enemies), 3)
        self.assertEqual(len({round(e.battle_x, 3) for e in gs3.enemies}), 3)
        self.assertEqual([e.slot_index for e in gs3.enemies], [0, 1, 2])
        self.assertEqual([e.game_state for e in gs3.enemies], [gs3, gs3, gs3])

    def test_elite_battle_has_escort(self):
        gs = make_game()
        gs.state = 'game'
        gs.pending_story_id = None
        gs.dungeon_floor = 3
        gs.start_elite_battle()
        self.assertEqual(len(gs.enemies), 2)
        self.assertTrue(getattr(gs.enemies[0], 'is_elite', False) or gs.enemies[0].name.startswith('精英·'))
        self.assertFalse(getattr(gs.enemies[1], 'is_elite', False))

    def test_boss_battle_stays_single(self):
        gs = make_game()
        gs.state = 'game'
        gs.pending_story_id = None
        gs.dungeon_floor = 3
        gs.enemies_per_floor = 5
        gs.boss_floor_interval = 3
        gs._continue_floor_entry()
        self.assertEqual(len(gs.get_enemies()), 1)
        self.assertTrue(gs.current_enemy.is_boss)


class TargetingTests(unittest.TestCase):
    def test_cycle_and_select_target(self):
        gs = _make_battle(floor=5)
        _make_dummy_enemies(gs, 3)
        self.assertIs(gs.current_enemy, gs.enemies[0])
        self.assertIs(gs.cycle_enemy_target(1), gs.enemies[1])
        self.assertIs(gs.cycle_enemy_target(1), gs.enemies[2])
        self.assertIs(gs.cycle_enemy_target(1), gs.enemies[0])
        self.assertIs(gs.cycle_enemy_target(-1), gs.enemies[2])
        self.assertIs(gs.select_enemy_target(index=1), gs.enemies[1])
        self.assertEqual(gs.selected_enemy_index, 1)

    def test_dead_target_auto_switches(self):
        gs = _make_battle(floor=5)
        enemies = _make_dummy_enemies(gs, 3)
        gs.select_enemy_target(enemy=enemies[1])
        enemies[1].hp = 0
        enemies[1].is_alive = False
        target = gs.get_target_enemy()
        self.assertIn(target, (enemies[0], enemies[2]))
        self.assertTrue(target.is_alive)
        self.assertIs(gs.current_enemy, target)


class CombatTests(unittest.TestCase):
    def test_single_target_attack_only_hits_selected(self):
        gs = _make_battle(floor=5)
        enemies = _make_dummy_enemies(gs, 3)
        gs.player.attack = 500
        gs.player.speed = 999
        gs.select_enemy_target(enemy=enemies[1])
        CombatSystem.process_player_action(gs, 'attack')
        self.assertLess(enemies[1].hp, 10000)
        self.assertEqual(enemies[0].hp, 10000)
        self.assertEqual(enemies[2].hp, 10000)
        self.assertTrue(gs.battle_active)

    def test_aoe_skill_hits_all_alive_enemies(self):
        gs = _make_battle(floor=5)
        enemies = _make_dummy_enemies(gs, 3)
        gs.player.attack = 500
        gs.player.speed = 999
        gs.player.level = 20
        gs.player.mp = 999
        skill_index = next(i for i, s in enumerate(gs.player.skills) if s.get('aoe'))
        CombatSystem.process_player_action(gs, 'skill', skill_index=skill_index)
        self.assertLess(enemies[0].hp, 10000)
        self.assertLess(enemies[1].hp, 10000)
        self.assertLess(enemies[2].hp, 10000)
        # 副目标伤害为 75%，主目标伤害更高
        self.assertGreater(10000 - enemies[0].hp, 10000 - enemies[1].hp)

    def test_victory_only_after_all_enemies_defeated(self):
        gs = _make_battle(floor=3)
        enemies = _make_dummy_enemies(gs, 2, hp=1)
        gs.player.attack = 500
        gs.player.speed = 999
        gs.select_enemy_target(enemy=enemies[0])
        CombatSystem.process_player_action(gs, 'attack')
        self.assertFalse(enemies[0].is_alive)
        self.assertTrue(gs.battle_active)
        self.assertIs(gs.current_enemy, enemies[1])
        CombatSystem.process_player_action(gs, 'attack')
        self.assertFalse(enemies[1].is_alive)
        self.assertFalse(gs.battle_active)
        self.assertEqual(gs.total_kills, 1)

    def test_all_alive_enemies_act_in_enemy_turn(self):
        gs = _make_battle(floor=5)
        enemies = _make_dummy_enemies(gs, 3)
        calls = []
        for e in enemies:
            e.ai_action = (lambda name: (lambda player: (calls.append(name) or ('attack', {'damage': 0}, f'{name} 行动'))))(e.name)
        CombatSystem.process_enemy_turn(gs)
        self.assertEqual(calls, [e.name for e in enemies])
        self.assertTrue(gs.battle_active)

    def test_poison_kill_does_not_end_battle_while_others_alive(self):
        gs = _make_battle(floor=5)
        enemies = _make_dummy_enemies(gs, 3)
        calls = []
        for e in enemies:
            e.ai_action = (lambda name: (lambda player: (calls.append(name) or ('attack', {'damage': 0}, f'{name} 行动'))))(e.name)
        enemies[0].hp = 1
        enemies[0].add_status('poison', 10, 1, '测试毒')
        CombatSystem.process_enemy_turn(gs)
        self.assertFalse(enemies[0].is_alive)
        self.assertTrue(gs.battle_active)
        self.assertIn(enemies[1].name, calls)
        self.assertIn(enemies[2].name, calls)

    def test_rewards_sum_all_enemies(self):
        gs = _make_battle(floor=3)
        enemies = gs.enemies
        total_gold = sum(e.gold_reward for e in enemies)
        gold_before = gs.player.gold
        for e in enemies:
            e.hp = 0
            e.is_alive = False
        gs.end_battle(victory=True)
        self.assertFalse(gs.battle_active)
        # 结算还包含无伤等额外奖励，因此至少应获得全部敌人的基础金币之和
        self.assertGreaterEqual(gs.player.gold - gold_before, total_gold)
        self.assertGreater(total_gold, 0)


class MultiEnemyUISyncTests(unittest.TestCase):
    def test_battle_ui_draws_all_enemies_and_click_switches_target(self):
        from ui import UIRenderer
        gs = _make_battle(floor=5)
        _make_dummy_enemies(gs, 3)
        gs.state = 'game'
        gs.active_menu = 'action'
        screen = ensure_screen((1280, 720))
        renderer = UIRenderer(screen)
        renderer.render(gs, 0.016, 60)
        rects = gs.ui_battle_enemy_rects
        self.assertEqual(len(rects), 3)
        target_unit, target_rect = rects[1]
        self.assertIs(target_unit, gs.enemies[1])
        loop = CombatLoop(gs)
        event = pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=target_rect.center)
        loop._handle_action_menu(event)
        self.assertIs(gs.current_enemy, gs.enemies[1])

    def test_snapshot_roundtrip_preserves_formation(self):
        from net.sync import serialize_game_state, deserialize_game_state
        gs = _make_battle(floor=5)
        gs.select_enemy_target(index=2)
        gs.enemies[1].hp = max(1, gs.enemies[1].max_hp - 7)
        snapshot = serialize_game_state(gs, include_logs=False)
        self.assertEqual(len(snapshot.get('enemies') or []), 3)
        guest = make_game()
        deserialize_game_state(guest, snapshot)
        self.assertEqual(len(guest.enemies), 3)
        self.assertIs(guest.current_enemy, guest.enemies[2])
        self.assertEqual(guest.enemies[1].hp, gs.enemies[1].hp)
        self.assertEqual([round(e.battle_x, 3) for e in guest.enemies],
                         [round(e.battle_x, 3) for e in gs.enemies])


if __name__ == '__main__':
    unittest.main()
