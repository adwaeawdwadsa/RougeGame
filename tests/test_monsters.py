# -*- coding: utf-8 -*-
import random
import unittest

from tests.helpers import make_game

from character import (BOSS_KEYWORDS, ENEMY_CONFIG, Enemy, create_enemy_by_config,
                       get_boss_enemy, get_random_enemy, get_player_level_scale,
                       calculate_floor_multiplier, calculate_defense_multiplier,
                       calculate_reward_multiplier, DIFFICULTY_MODIFIERS)


def find_key(sub):
    for k in ENEMY_CONFIG:
        if sub in k.lower():
            return k
    raise AssertionError(sub)


class MonsterScalingTests(unittest.TestCase):
    def test_type_modifiers_applied(self):
        dragon = ENEMY_CONFIG[find_key('bluedragon')]
        slime = ENEMY_CONFIG[find_key('slime')]
        self.assertGreater(dragon['max_hp'], slime['max_hp'] * 2)
        self.assertGreater(dragon['attack'], slime['attack'] * 2)

    def test_floor_multiplier_curve(self):
        self.assertEqual(calculate_floor_multiplier(1), 1.0)
        self.assertAlmostEqual(calculate_floor_multiplier(10), 1 + 0.72 * 9)
        self.assertAlmostEqual(calculate_floor_multiplier(20), 1 + 0.72 * 19)
        self.assertAlmostEqual(calculate_floor_multiplier(30), 1 + 0.72 * 19 + 0.40 * 10)
        self.assertAlmostEqual(calculate_reward_multiplier(10), 1 + 0.20 * 9)
        self.assertAlmostEqual(calculate_reward_multiplier(30), 1 + 0.20 * 19 + 0.12 * 10)

    def test_normal_enemy_pool_excludes_bosses(self):
        random.seed(7)
        for floor in (1, 5, 10, 15, 20):
            for _ in range(80):
                e = get_random_enemy(floor, 'normal')
                self.assertIsNotNone(e)
                self.assertFalse(any(k in e.image_name.lower() for k in BOSS_KEYWORDS),
                                 (floor, e.image_name))
                self.assertGreater(e.max_hp, 50)
        # 高层普通敌人属性不会失控
        random.seed(8)
        max_hp = max(get_random_enemy(15, 'normal').max_hp for _ in range(120))
        self.assertLess(max_hp, 2600)

    def test_defense_multiplier_curve(self):
        self.assertEqual(calculate_defense_multiplier(1), 1.0)
        self.assertAlmostEqual(calculate_defense_multiplier(10), 1 + 0.18 * 9)
        self.assertAlmostEqual(calculate_defense_multiplier(20), 1 + 0.18 * 19)
        self.assertAlmostEqual(calculate_defense_multiplier(30), 1 + 0.18 * 19 + 0.10 * 10)
        # 防御成长必须慢于生命/攻击成长，避免高层减伤吞噬玩家技能伤害
        self.assertLess(calculate_defense_multiplier(20), calculate_floor_multiplier(20) * 0.5)

    def test_stats_increase_with_floor(self):
        key = find_key('goblin')
        e1 = create_enemy_by_config(key, 1, 'normal')
        e10 = create_enemy_by_config(key, 10, 'normal')
        self.assertGreater(e10.max_hp, e1.max_hp * 4)
        self.assertGreater(e10.attack, e1.attack * 4)
        # 防御随楼层提升，但成长曲线明显缓于生命/攻击
        self.assertGreater(e10.defense, e1.defense * 2)
        self.assertLess(e10.defense / e1.defense, e10.max_hp / e1.max_hp)

    def test_boss_stats_reasonable(self):
        random.seed(5)
        for floor in (3, 10, 15):
            bosses = [get_boss_enemy(floor, 'normal') for _ in range(30)]
            self.assertTrue(all(b.is_boss for b in bosses))
            max_hp = max(b.max_hp for b in bosses)
            self.assertGreater(max_hp, 300)
            if floor >= 10:
                self.assertLess(max_hp, 3800)
            self.assertTrue(all(b.attack > 20 for b in bosses))
            if floor == 15:
                # BOSS 攻击基准区间下调后，15 层 BOSS 单次攻击不会溢出
                self.assertLess(max(b.attack for b in bosses), 360)

    def test_hard_difficulty_multiplier(self):
        self.assertEqual(DIFFICULTY_MODIFIERS['hard']['enemy_stat'], 1.40)
        key = find_key('goblin')
        normal = create_enemy_by_config(key, 5, 'normal')
        hard = create_enemy_by_config(key, 5, 'hard')
        self.assertGreater(hard.max_hp, normal.max_hp)
        self.assertGreater(hard.attack, normal.attack)

    def test_level_scale_cap(self):
        gs = make_game()
        p = gs.player
        p.level = 1
        self.assertEqual(get_player_level_scale(p, 5), 1.0)
        p.level = 20
        self.assertAlmostEqual(get_player_level_scale(p, 5), 1.35, places=4)

        key = find_key('goblin')
        p.level = 1
        low = create_enemy_by_config(key, 5, 'normal', player=p)
        p.level = 20
        high = create_enemy_by_config(key, 5, 'normal', player=p)
        self.assertGreater(high.max_hp, low.max_hp)
        self.assertGreater(high.attack, low.attack)

    def test_enemy_special_skill_deals_damage(self):
        gs = make_game()
        p = gs.player
        p.max_hp = p.hp = 999999
        random.seed(12)
        special_hits = 0
        for _ in range(300):
            e = Enemy('测试怪', 500, 30, 0, 5, 10, 10)
            e.special_skill = True
            act, data, msg = e.ai_action(p)
            if act == 'special':
                special_hits += 1
                self.assertGreater(data.get('damage', 0), 0, msg)
        self.assertGreater(special_hits, 20)


if __name__ == '__main__':
    unittest.main()
