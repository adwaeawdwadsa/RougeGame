# -*- coding: utf-8 -*-
import tempfile
import unittest
from unittest.mock import patch

from tests.helpers import ensure_screen, make_game

from action_dispatch import dispatch_action
from character import Enemy
from game_state import GameState
from ui import UIRenderer
from world_map import (MAP_UNLOCK_FLOOR, REGIONS, apply_region_to_enemy,
                       check_map_unlock, get_active_region_id, get_available_regions,
                       get_region, get_region_milestone_info, grant_region_milestone,
                       is_map_unlocked, travel_to_region)


class WorldMapTests(unittest.TestCase):
    def test_map_locked_before_15_and_unlocked_at_15(self):
        gs = make_game()
        gs.dungeon_floor = MAP_UNLOCK_FLOOR - 1
        gs.map_unlocked = False
        self.assertFalse(is_map_unlocked(gs))
        self.assertEqual(get_available_regions(gs), [])
        ok, msg = travel_to_region(gs, 'forest')
        self.assertFalse(ok)
        self.assertIn('解锁', msg)

        gs.dungeon_floor = MAP_UNLOCK_FLOOR
        self.assertTrue(is_map_unlocked(gs))
        available = get_available_regions(gs)
        self.assertIn('forest', available)
        self.assertIn('volcano', available)
        self.assertIn('tundra', available)
        self.assertNotIn('highland', available)
        self.assertNotIn('crypt', available)

        ok, _ = travel_to_region(gs, 'forest')
        self.assertTrue(ok)
        self.assertEqual(gs.current_region, 'forest')
        self.assertEqual(get_active_region_id(gs), 'forest')

        # 未达解锁层的地区不可前往
        ok, msg = travel_to_region(gs, 'highland')
        self.assertFalse(ok)
        self.assertIn('20', msg)
        self.assertEqual(get_active_region_id(gs), 'forest')

        # 可返回主塔
        ok, _ = travel_to_region(gs, 'main')
        self.assertTrue(ok)
        self.assertEqual(get_active_region_id(gs), 'main')

        gs.dungeon_floor = 20
        self.assertIn('highland', get_available_regions(gs))
        gs.dungeon_floor = 25
        self.assertIn('crypt', get_available_regions(gs))

    def test_map_unlock_announcement(self):
        gs = make_game()
        gs.dungeon_floor = 15
        gs.map_unlocked = False
        self.assertTrue(check_map_unlock(gs))
        self.assertTrue(gs.map_unlocked)
        self.assertTrue(any('世界地图' in m[0] for m in gs.log_messages))
        self.assertFalse(check_map_unlock(gs))

    def test_region_effects_on_enemy_and_elite_chance(self):
        gs = make_game()
        gs.dungeon_floor = 20
        gs.map_unlocked = True
        gs.current_region = 'volcano'

        enemy = Enemy('测试怪', 100, 20, 10, 10, 100, 100)
        apply_region_to_enemy(enemy, 'volcano', 20)
        self.assertEqual(enemy.max_hp, 100)
        self.assertEqual(enemy.attack, 24)
        self.assertEqual(enemy.element_resist.get('fire', 0), 20)

        # 雷鸣高地精英概率 20%
        gs.current_region = 'highland'
        enemy2 = Enemy('测试怪', 100, 20, 10, 10, 100, 100)
        with patch('game_state.random.random', return_value=0.0):
            gs._apply_region_effects_to_enemy(enemy2)
        self.assertTrue(getattr(enemy2, 'is_elite', False))
        self.assertTrue(enemy2.name.startswith('精英·'))

    def test_region_battle_does_not_advance_floor_and_applies_rewards(self):
        gs = make_game()
        gs.dungeon_floor = 15
        gs.map_unlocked = True
        gs.current_region = 'volcano'
        gs.region_kills = 0
        gs.enemies_defeated_floor = 0
        gs._player_hit_this_battle = True  # 关闭无伤奖励, 便于精确校验
        gs.player.gold = 0
        gs.player.rune_exp = 0
        gs.current_enemy = Enemy('测试怪', 10, 1, 0, 1, 100, 100)
        with patch('items.drop_random_item', return_value=None) as mocked_drop, \
                patch('runes.roll_rune_drop', return_value=None) as mocked_rune:
            gs.end_battle(victory=True)
        self.assertEqual(gs.enemies_defeated_floor, 0)
        self.assertEqual(gs.region_kills, 1)
        self.assertEqual(gs.dungeon_floor, 15)
        self.assertEqual(gs.player.gold, 140)  # 100 * 1.4 金币加成
        # 掉落参数应用了地区效果
        self.assertEqual(mocked_drop.call_args.kwargs.get('drop_mult'), 1.2)
        self.assertEqual(mocked_drop.call_args.kwargs.get('element_bias'), 'fire')
        self.assertEqual(mocked_rune.call_args.kwargs.get('bonus_chance'), 0.03)
        # 火山不提供击杀符文经验
        self.assertEqual(gs.player.rune_exp, 0)

        # 暗影墓园: 击杀额外符文经验
        gs.current_region = 'crypt'
        gs.dungeon_floor = 25
        gs.current_enemy = Enemy('测试怪', 10, 1, 0, 1, 100, 100)
        with patch('items.drop_random_item', return_value=None), \
                patch('runes.roll_rune_drop', return_value=None):
            gs.end_battle(victory=True)
        self.assertEqual(gs.region_kills, 2)
        self.assertEqual(gs.player.rune_exp, int(5 * (1 + 25 * 0.05)))

    def test_region_milestone_rewards_and_rune_drop(self):
        from runes import create_rune_instance

        gs = make_game()
        gs.dungeon_floor = 15
        gs.map_unlocked = True
        gs.current_region = 'volcano'
        gs.region_kills = 4
        gs._player_hit_this_battle = True
        gs.player.gold = 0
        gs.player.rune_exp = 0
        self.assertEqual(get_region_milestone_info(gs), (4, 1, 5))

        gs.current_enemy = Enemy('测试怪', 10, 1, 0, 1, 100, 100)
        with patch('items.drop_random_item', return_value=None), \
                patch('runes.roll_rune_drop', return_value=None):
            gs.end_battle(victory=True)
        self.assertEqual(gs.region_kills, 5)
        # 5 杀里程碑: 火山金币倍率 1.4 -> 里程碑金币 = int(80 * 1.4) = 112
        expected_milestone_gold = int((20 + 15 * 4) * 1.4)
        self.assertEqual(gs.player.gold, 140 + expected_milestone_gold)
        self.assertEqual(gs.player.rune_exp, int(4 + 15 * 0.4))
        self.assertTrue(any('地区里程碑' in m[0] for m in gs.log_messages))
        self.assertEqual(get_region_milestone_info(gs), (5, 5, 10))

        # 第 10 杀里程碑额外必掉一枚符文
        gs.region_kills = 9
        gs.current_enemy = Enemy('测试怪', 10, 1, 0, 1, 100, 100)
        drop_rune = create_rune_instance('flame', 15)
        with patch('items.drop_random_item', return_value=None), \
                patch('runes.roll_rune_drop', side_effect=[None, drop_rune]) as mocked:
            gs.end_battle(victory=True)
        self.assertEqual(gs.region_kills, 10)
        self.assertTrue(any(call.kwargs.get('bonus_chance') == 1.0 for call in mocked.call_args_list))
        self.assertEqual(len(gs.player.runes), 1)
        self.assertEqual(gs.player.runes[0]['rune_type'], 'flame')

        # 主塔不触发地区里程碑
        gs.current_region = 'main'
        gs.region_kills = 5
        self.assertIsNone(grant_region_milestone(gs, 'main'))

    def test_new_achievements_defined(self):
        from achievements import ACHIEVEMENT_BY_ID
        for aid in ('floor_15', 'region_travel_first', 'region_kill_10',
                    'region_milestone_first', 'rune_equip_first', 'rune_upgrade_5',
                    'rune_legendary_equip'):
            self.assertIn(aid, ACHIEVEMENT_BY_ID)

    def test_save_load_region_state(self):
        import save_manager
        gs = make_game()
        gs.dungeon_floor = 15
        gs.map_unlocked = True
        gs.current_region = 'tundra'
        gs.region_kills = 7
        with tempfile.TemporaryDirectory() as tmp:
            with patch.object(save_manager, 'SAVE_DIR', tmp):
                ok, _ = save_manager.save_game(gs, 0)
                self.assertTrue(ok)
                gs2 = GameState()
                ok, _ = save_manager.load_game(gs2, 0)
                self.assertTrue(ok)
                self.assertEqual(gs2.current_region, 'tundra')
                self.assertEqual(gs2.region_kills, 7)
                self.assertTrue(gs2.map_unlocked)

    def test_map_screen_render_and_travel_actions(self):
        screen = ensure_screen((1280, 720))
        renderer = UIRenderer(screen)
        gs = make_game()
        gs.state = 'game'
        gs.active_menu = None
        gs.dungeon_floor = 14
        gs.map_unlocked = False

        # 未解锁时打开地图只给提示, 不进入界面
        self.assertTrue(dispatch_action('explore_map', gs, renderer, screen, None))
        self.assertIsNone(gs.active_menu)
        self.assertTrue(any('世界地图' in m[0] for m in gs.log_messages))

        gs.dungeon_floor = 15
        self.assertTrue(dispatch_action('explore_map', gs, renderer, screen, None))
        self.assertEqual(gs.active_menu, 'world_map')
        renderer.render(gs, 0.016, 60)
        actions = [b['action'] for b in renderer.buttons]
        self.assertIn('map_travel_forest', actions)
        self.assertIn('map_travel_volcano', actions)
        self.assertIn('map_travel_tundra', actions)
        self.assertNotIn('map_travel_highland', actions)
        self.assertIn('close_map', actions)

        # 前往幽暗森林
        self.assertTrue(dispatch_action('map_travel_forest', gs, renderer, screen, None))
        self.assertIsNone(gs.active_menu)
        self.assertEqual(gs.current_region, 'forest')
        self.assertEqual(get_active_region_id(gs), 'forest')

        # 再次打开地图可返回主塔
        self.assertTrue(dispatch_action('explore_map', gs, renderer, screen, None))
        renderer.render(gs, 0.016, 60)
        actions = [b['action'] for b in renderer.buttons]
        self.assertIn('map_travel_main', actions)
        self.assertTrue(dispatch_action('map_travel_main', gs, renderer, screen, None))
        self.assertEqual(get_active_region_id(gs), 'main')

        self.assertTrue(dispatch_action('explore_map', gs, renderer, screen, None))
        self.assertTrue(dispatch_action('close_map', gs, renderer, screen, None))
        self.assertIsNone(gs.active_menu)


if __name__ == '__main__':
    unittest.main()
