# -*- coding: utf-8 -*-
import random
import unittest
from unittest.mock import patch

from tests.helpers import make_game

from character import (BOSS_KEYWORDS, ENEMY_CONFIG, Enemy, create_enemy_by_config,
                       get_boss_enemy, get_random_enemy, get_player_level_scale,
                       calculate_floor_multiplier, calculate_defense_multiplier,
                       calculate_reward_multiplier, apply_fallback_modifier,
                       DIFFICULTY_MODIFIERS)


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
        self.assertAlmostEqual(calculate_floor_multiplier(10), 1 + 0.82 * 9)
        self.assertAlmostEqual(calculate_floor_multiplier(20), 1 + 0.82 * 19)
        self.assertAlmostEqual(calculate_floor_multiplier(30), 1 + 0.82 * 19 + 0.50 * 10)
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
        self.assertLess(max_hp, 3600)

    def test_defense_multiplier_curve(self):
        self.assertEqual(calculate_defense_multiplier(1), 1.0)
        self.assertAlmostEqual(calculate_defense_multiplier(10), 1 + 0.20 * 9)
        self.assertAlmostEqual(calculate_defense_multiplier(20), 1 + 0.20 * 19)
        self.assertAlmostEqual(calculate_defense_multiplier(30), 1 + 0.20 * 19 + 0.12 * 10)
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
                self.assertLess(max_hp, 5600)
            self.assertTrue(all(b.attack > 20 for b in bosses))
            if floor == 15:
                # 15 层 BOSS 单次攻击不会溢出
                self.assertLess(max(b.attack for b in bosses), 520)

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
        self.assertAlmostEqual(get_player_level_scale(p, 5), 1.50, places=4)

        key = find_key('goblin')
        p.level = 1
        low = create_enemy_by_config(key, 5, 'normal', player=p)
        p.level = 20
        high = create_enemy_by_config(key, 5, 'normal', player=p)
        self.assertGreater(high.max_hp, low.max_hp)
        self.assertGreater(high.attack, low.attack)

    def test_enemy_element_resist_scales(self):
        key = find_key('goblin')
        e1 = create_enemy_by_config(key, 1, 'normal')
        e10 = create_enemy_by_config(key, 10, 'normal')
        e20 = create_enemy_by_config(key, 20, 'normal')
        self.assertEqual(e1.get_element_resist('fire'), 0)
        self.assertGreater(e10.get_element_resist('fire'), 0)
        self.assertGreaterEqual(e20.get_element_resist('fire'), e10.get_element_resist('fire'))
        self.assertLessEqual(e20.get_element_resist('fire'), 25)

        random.seed(5)
        boss10 = get_boss_enemy(10, 'normal')
        boss20 = get_boss_enemy(20, 'normal')
        self.assertGreater(boss10.get_element_resist('fire'), e10.get_element_resist('fire'))
        self.assertGreaterEqual(boss20.get_element_resist('fire'), boss10.get_element_resist('fire'))
        self.assertLessEqual(boss20.get_element_resist('fire'), 45)

    def test_fallback_weakens_enemy_at_low_hp_and_defeats(self):
        base = calculate_floor_multiplier(10)
        gs = make_game()
        p = gs.player
        p.max_hp = 1000
        p.hp = 1000
        full = apply_fallback_modifier(base, p, 0)
        p.hp = 150  # 低于30%血量阈值
        low = apply_fallback_modifier(base, p, 0)
        p.hp = 50
        lower = apply_fallback_modifier(base, p, 0)
        self.assertLess(low, full)
        self.assertLess(lower, low)

        p.hp = 1000
        self.assertLess(apply_fallback_modifier(base, p, 2), full)
        self.assertLess(apply_fallback_modifier(base, p, 4), apply_fallback_modifier(base, p, 2))

    def test_boss_archetypes_and_passives(self):
        from character import get_boss_archetype
        self.assertEqual(get_boss_archetype('reddragon', '红龙'), 'dragon')
        self.assertEqual(get_boss_archetype('diablo', '暗黑破坏神'), 'demon')
        self.assertEqual(get_boss_archetype('gigas', '巨人'), 'giant')
        self.assertEqual(get_boss_archetype('behemotking', '巨兽王'), 'king')

        dragon = Enemy('BOSS - 红龙', 5000, 100, 0, 10, 100, 100, image_name='reddragon', is_boss=True)
        dragon._ensure_boss_archetype()
        self.assertEqual(dragon.boss_archetype, 'dragon')
        self.assertEqual(dragon.get_talent_stat('dmg_reduction'), 15)
        self.assertEqual(dragon.take_damage(1000), 850)

        giant = Enemy('BOSS - 巨人', 5000, 100, 0, 10, 100, 100, image_name='gigas', is_boss=True)
        giant._ensure_boss_archetype()
        self.assertEqual(giant.get_talent_stat('thorns'), 20)

        demon = Enemy('BOSS - 暗黑破坏神', 5000, 100, 0, 10, 100, 100, image_name='diablo', is_boss=True)
        demon._ensure_boss_archetype()
        self.assertEqual(demon.get_talent_stat('lifesteal'), 20)

        king = Enemy('BOSS - 巨兽王', 5000, 100, 0, 10, 100, 100, image_name='behemotking', is_boss=True)
        king._ensure_boss_archetype()
        self.assertEqual(king.get_talent_stat('hp_regen'), 150)
        king.hp = 4000
        king.tick_statuses()
        self.assertEqual(king.hp, 4150)

        random.seed(5)
        boss = get_boss_enemy(10, 'normal')
        self.assertIn(boss.boss_archetype, ('dragon', 'giant', 'demon', 'king', 'generic'))
        self.assertTrue(boss.boss_archetype_hint)

    def test_elite_trait_behaviors(self):
        from unittest.mock import patch
        p = make_game().player
        # 守护型精英: 概率触发护盾与防御提升
        guardian = Enemy('精英·守卫', 1000, 20, 0, 5, 10, 10)
        guardian.is_elite = True
        guardian.elite_trait = 'guardian'
        with patch('character.random.random', return_value=0.0):
            act, data, msg = guardian.ai_action(p)
        self.assertEqual(act, 'special')
        self.assertEqual(data.get('skill'), 'elite_guard')
        self.assertGreater(guardian.shield, 0)

        # 狂暴型精英: 低血量时进入狂暴
        berserk = Enemy('精英·狂战', 1000, 20, 0, 5, 10, 10)
        berserk.is_elite = True
        berserk.elite_trait = 'berserk'
        berserk.hp = 100
        act, data, msg = berserk.ai_action(p)
        self.assertEqual(data.get('skill'), 'elite_berserk')
        self.assertTrue(berserk.has_status('atk_up'))

        # 剧毒型精英: 命中后概率使玩家中毒
        venom = Enemy('精英·毒蛛', 1000, 20, 0, 5, 10, 10)
        venom.is_elite = True
        venom.elite_trait = 'venom'
        with patch('character.random.random', return_value=0.0):
            extra = venom._elite_on_hit_effect(p, 10)
        self.assertIn('中毒', extra)
        self.assertTrue(p.has_status('poison'))

    def test_boss_unique_skills_effects(self):
        from unittest.mock import patch
        gs = make_game()
        p = gs.player
        p.max_hp = p.hp = 999999
        p.defense = 0
        p.buffs = []
        p._affix_status_resist = -1000

        dragon = Enemy('BOSS - 红龙', 5000, 100, 0, 10, 100, 100, image_name='reddragon', is_boss=True)
        with patch('character.random.choice', return_value='boss_dragon_breath'):
            act, data, msg = dragon._boss_ai(p)
        self.assertEqual(act, 'special')
        self.assertEqual(data['skill'], 'dragon_breath')
        self.assertGreater(data['damage'], 0)
        self.assertTrue(p.has_status('poison'))

        p.buffs = []
        demon = Enemy('BOSS - 暗黑破坏神', 5000, 100, 0, 10, 100, 100, image_name='diablo', is_boss=True)
        demon.hp = 1000
        with patch('character.random.choice', return_value='boss_demon_pact'):
            act, data, msg = demon._boss_ai(p)
        self.assertEqual(data['skill'], 'demon_pact')
        self.assertTrue(demon._demon_pact_used)
        self.assertEqual(demon.hp, 900)
        self.assertGreater(demon.shield, 0)
        self.assertTrue(demon.has_status('atk_up'))

        p.buffs = []
        king = Enemy('BOSS - 巨兽王', 5000, 100, 0, 10, 100, 100, image_name='behemotking', is_boss=True)
        king.hp = 1000
        king.add_status('poison', 50, 3, '毒')
        king.add_status('def_down', 30, 3, '破甲')
        with patch('character.random.choice', return_value='boss_king_roar'):
            act, data, msg = king._boss_ai(p)
        self.assertEqual(data['skill'], 'king_roar')
        self.assertFalse(king.has_status('poison'))
        self.assertFalse(king.has_status('def_down'))
        self.assertTrue(king.has_status('atk_up'))
        self.assertTrue(king.has_status('def_up'))

        p.buffs = []
        giant = Enemy('BOSS - 巨人', 5000, 100, 0, 10, 100, 100, image_name='gigas', is_boss=True)
        with patch('character.random.choice', return_value='boss_giant_quake'):
            act, data, msg = giant._boss_ai(p)
        self.assertEqual(data['skill'], 'giant_quake')
        self.assertTrue(p.has_status('def_down'))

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

    def test_high_defense_monster_damage_at_least_one(self):
        gs = make_game()
        p = gs.player
        p.max_hp = p.hp = 99999
        p.defense = 100000
        p.shield = 0
        p.buffs = []
        e = Enemy('测试怪', 500, 100, 0, 5, 10, 10)
        # 高防御叠加80%伤害减免时, 直接攻击仍应至少造成1点伤害
        with patch.object(p, 'get_talent_rate',
                          side_effect=lambda name, default=0.0: 0.8 if name == 'dmg_reduction' else default):
            dmg = p.take_damage(100, attacker=e)
        self.assertEqual(dmg, 1)
        # 实际怪物行动也应造成伤害, 不能出现0伤害
        p.defense = 100000
        e2 = Enemy('测试怪', 500, 100, 0, 5, 10, 10)
        act, data, msg = e2.ai_action(p)
        self.assertGreaterEqual(data.get('damage', 0), 1)

    def test_enemy_element_assignment(self):
        from character import ENEMY_ELEMENTS
        random.seed(3)
        key = find_key('goblin')
        normal = create_enemy_by_config(key, 5, 'normal')
        self.assertEqual(len(normal.elements), 1)
        self.assertIn(normal.elements[0], ENEMY_ELEMENTS)
        # 精英化后补足为2个互不相同的元素
        gs = make_game()
        gs._upgrade_enemy_to_elite(normal)
        self.assertEqual(len(normal.elements), 2)
        self.assertEqual(len(set(normal.elements)), 2)
        # BOSS固定拥有2-3个互不相同的元素
        random.seed(11)
        for _ in range(30):
            boss = get_boss_enemy(10, 'normal')
            self.assertIn(len(boss.elements), (2, 3))
            self.assertEqual(len(set(boss.elements)), len(boss.elements))
            self.assertTrue(all(e in ENEMY_ELEMENTS for e in boss.elements))

    def test_enemy_element_attack_reduced_by_player_resist(self):
        gs = make_game()
        p = gs.player
        p.max_hp = p.hp = 100000
        p.defense = 0
        p.buffs = []
        p.shield = 0
        p.element_resist = {k: 0 for k in p.element_resist}
        enemy = Enemy('火焰怪', 1000, 100, 0, 5, 10, 10)
        enemy.elements = ['fire']
        p.hp = p.max_hp
        _, data_base, msg_base = enemy._normal_attack_action(p)
        self.assertIn('元素附伤', msg_base)
        self.assertIn('火焰', msg_base)

        # 玩家火抗 50% 后，元素附伤与总伤害均下降
        p.hp = p.max_hp
        p.buffs = []
        p.element_resist['fire'] = 50
        _, data_resist, msg_resist = enemy._normal_attack_action(p)
        self.assertLess(data_resist['damage'], data_base['damage'])
        self.assertIn('火焰', msg_resist)

        # 无元素敌人不产生元素附伤
        p.hp = p.max_hp
        p.buffs = []
        p.element_resist['fire'] = 0
        plain = Enemy('无元素怪', 1000, 100, 0, 5, 10, 10)
        _, data_plain, msg_plain = plain._normal_attack_action(p)
        self.assertNotIn('元素附伤', msg_plain)
        self.assertLess(data_plain['damage'], data_base['damage'])

    def test_boss_elemental_attack_deals_extra_damage(self):
        gs = make_game()
        p = gs.player
        p.max_hp = p.hp = 100000
        p.defense = 0
        p.buffs = []
        p.shield = 0
        p.element_resist = {k: 0 for k in p.element_resist}
        boss = Enemy('BOSS - 测试', 5000, 100, 0, 10, 100, 100, is_boss=True)
        boss.elements = ['fire', 'ice']
        with patch('character.random.choice', return_value='attack'):
            act, data, msg = boss._boss_ai(p)
        self.assertEqual(act, 'attack')
        self.assertGreater(data['damage'], 0)
        self.assertIn('元素附伤', msg)
        self.assertIn('火焰', msg)
        self.assertIn('冰霜', msg)


if __name__ == '__main__':
    unittest.main()
