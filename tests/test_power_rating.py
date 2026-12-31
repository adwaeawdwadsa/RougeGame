# -*- coding: utf-8 -*-
"""玩家战力评估系统测试：战力计算、敌人按战力动态调整、UI/日志展示。"""
import unittest

from tests.helpers import make_game
from character import (calculate_player_combat_power, calculate_party_combat_power,
                       calculate_enemy_combat_power, get_expected_power_for_floor,
                       get_player_power_scale, get_power_rating,
                       create_enemy_by_config, get_boss_enemy, ENEMY_CONFIG)


def _goblin_key():
    return next(k for k in ENEMY_CONFIG if 'goblin' in k.lower())


class PowerRatingTests(unittest.TestCase):
    def test_combat_power_reflects_equipment_stats(self):
        gs = make_game(0)
        p = gs.player
        base = calculate_player_combat_power(p)
        self.assertGreater(base, 0)

        p.attack += 60
        self.assertGreater(calculate_player_combat_power(p), base)

        p2 = make_game(0).player
        p2.max_hp += 500
        p2.defense += 80
        self.assertGreater(calculate_player_combat_power(p2), base)

        p3 = make_game(0).player
        p3.element_dmg['fire'] += 80
        self.assertGreater(calculate_player_combat_power(p3), base)

    def test_expected_power_curve_and_starter_scale(self):
        # 预期战力曲线按实测中位数拟合：1 层约 1300、10 层约 7300、20 层约 12300
        self.assertAlmostEqual(get_expected_power_for_floor(1), 1300.0, delta=1.0)
        self.assertAlmostEqual(get_expected_power_for_floor(10), 7300.0, delta=400.0)
        self.assertAlmostEqual(get_expected_power_for_floor(20), 12300.0, delta=600.0)
        gs = make_game(0)
        rating = get_power_rating(gs.player, 1, party=gs.players)
        self.assertLess(rating['ratio'], 0.5)
        # 初始裸装角色低于预期：仅温和削弱到下限 0.88
        self.assertAlmostEqual(rating['scale'], 0.88, places=4)

    def test_enemy_power_tracks_player_power_at_floor_10(self):
        key = _goblin_key()
        baseline = create_enemy_by_config(key, 10, 'normal')
        base_power = calculate_enemy_combat_power(baseline)
        self.assertGreater(base_power, 0)

        gs = make_game(0)
        p = gs.player
        p.attack = 300
        p.defense = 120
        p.max_hp = 1100
        p.hp = p.max_hp
        p.speed = 25
        p.element_dmg['fire'] = 100
        expected = get_expected_power_for_floor(10)
        ratio = calculate_player_combat_power(p) / expected
        self.assertGreater(ratio, 2.0)

        enemy = create_enemy_by_config(key, 10, 'normal', player=p, party=gs.players)
        self.assertGreater(enemy.power_scale, 1.85)  # 突破旧封顶，强战力不再被压制
        self.assertGreater(enemy.max_hp, baseline.max_hp)
        self.assertGreater(enemy.attack, baseline.attack)
        # 敌人有效战力大致按玩家战力比值同步放大
        self.assertAlmostEqual(calculate_enemy_combat_power(enemy) / base_power, ratio, delta=ratio * 0.25)

        # 极端强力角色：倍率封顶 3.0
        p.attack = 5000
        p.defense = 2000
        p.max_hp = 30000
        self.assertAlmostEqual(get_player_power_scale(p, 10, party=gs.players), 3.0, places=4)

    def test_power_scale_boosts_enemy_for_overgeared_player(self):
        key = _goblin_key()
        gs = make_game(0)
        base_enemy = create_enemy_by_config(key, 5, 'normal', player=gs.player, party=gs.players)
        self.assertLessEqual(getattr(base_enemy, 'power_scale', 1.0), 1.0)

        p = gs.player
        p.attack += 250
        p.defense += 120
        p.max_hp += 900
        p.hp = p.max_hp
        p.element_dmg['fire'] += 120
        strong_enemy = create_enemy_by_config(key, 5, 'normal', player=p, party=gs.players)
        self.assertGreater(strong_enemy.power_scale, 2.0)
        self.assertGreater(strong_enemy.max_hp, base_enemy.max_hp)
        self.assertGreater(strong_enemy.attack, base_enemy.attack)
        self.assertGreater(strong_enemy.defense, base_enemy.defense)
        # 奖励随战力评估温和提升
        self.assertGreater(strong_enemy.exp_reward, base_enemy.exp_reward)

    def test_boss_also_scales_with_power(self):
        import random
        gs = make_game(0)
        p = gs.player
        random.seed(11)
        weak = get_boss_enemy(10, 'normal', player=p, party=gs.players)
        p.attack += 400
        p.defense += 150
        p.max_hp += 1200
        p.hp = p.max_hp
        random.seed(11)
        strong = get_boss_enemy(10, 'normal', player=p, party=gs.players)
        self.assertGreater(strong.power_scale, weak.power_scale)
        self.assertLessEqual(strong.power_scale, 2.6)
        self.assertGreater(strong.max_hp, weak.max_hp)
        self.assertGreater(strong.attack, weak.attack)

    def test_power_scale_capped_and_never_below_min(self):
        gs = make_game(0)
        p = gs.player
        # 极端强力角色：普通敌人封顶 ×3.0，BOSS 封顶 ×2.6
        p.attack = 5000
        p.defense = 2000
        p.max_hp = 30000
        p.element_dmg['fire'] = 2000
        self.assertAlmostEqual(get_player_power_scale(p, 5, party=gs.players), 3.0, places=4)
        self.assertAlmostEqual(get_player_power_scale(p, 5, party=gs.players, max_scale=2.6), 2.6, places=4)
        # 极弱角色：最多削弱到下限 0.88
        weak = make_game(0).player
        weak.attack = 1
        weak.defense = 0
        weak.max_hp = 1
        self.assertAlmostEqual(get_player_power_scale(weak, 10), 0.88, places=4)

    def test_party_power_counts_all_alive_members(self):
        gs = make_game(0)
        p = gs.player
        p.attack = 100
        p.defense = 40
        p.max_hp = 400
        gs.add_player('player_2', char_class='mage', name='法师队友')
        single = calculate_player_combat_power(p)
        total = calculate_party_combat_power(gs.players)
        self.assertGreater(total, single)
        scale_single = get_player_power_scale(p, 1)
        scale_party = get_player_power_scale(p, 1, party=gs.players)
        self.assertGreater(scale_party, scale_single)
        # 阵亡成员不计入战力
        gs.players['player_2'].is_alive = False
        self.assertEqual(calculate_party_combat_power(gs.players), single)

    def test_battle_log_and_status_show_power_evaluation(self):
        gs = make_game(0)
        gs.enemies_per_floor = 99
        p = gs.player
        p.attack += 300
        p.defense += 100
        p.max_hp += 1000
        gs.start_battle()
        recent = [str(msg) for msg in gs.log_messages[-10:]]
        self.assertTrue(any('战力评估' in m and '敌方战力' in m for m in recent))
        groups = p.get_detailed_stat_groups()
        flat = {k: v for _, rows in groups for k, v in rows}
        self.assertIn('战力评估', flat)
        self.assertEqual(flat['战力评估'], str(calculate_player_combat_power(p)))


if __name__ == '__main__':
    unittest.main()
