# -*- coding: utf-8 -*-
import os
import random
import unittest

from tests.helpers import make_game, PROJECT_ROOT

from data.classes import CLASSES, SKILL_ICON_IDS
from character import Enemy, Player


class ClassDataTests(unittest.TestCase):
    def test_six_classes_and_ten_skills(self):
        self.assertEqual(len(CLASSES), 6)
        self.assertIn('assassin', CLASSES)
        for key, data in CLASSES.items():
            self.assertEqual(len(data['skills']), 10, key)
            for s in data['skills']:
                for field in ('name', 'cost', 'type'):
                    self.assertIn(field, s, (key, s))
            icons = SKILL_ICON_IDS[key]
            self.assertEqual(len(icons), 10, key)
            for icon in icons:
                path = os.path.join(PROJECT_ROOT, 'assets', 'images', 'ui', 'skills', f'{icon}.png')
                self.assertTrue(os.path.exists(path), path)

    def test_assassin_passive_applied(self):
        p = Player(char_class='assassin')
        self.assertEqual(p.char_class, 'assassin')
        self.assertGreaterEqual(p.get_talent_stat('crit_rate'), 15)
        self.assertGreaterEqual(p.get_talent_stat('crit_damage'), 30)
        self.assertGreaterEqual(p.get_talent_stat('dodge_rate'), 8)

    def test_priest_elemental_skills(self):
        skills = CLASSES['priest']['skills']
        types = [s['type'] for s in skills]
        self.assertEqual(types.count('physical'), 1)
        elems = [t for t in types if t in ('fire', 'ice', 'lightning')]
        self.assertEqual(len(elems), 4)

        gs = make_game(list(CLASSES.keys()).index('priest'))
        p = gs.player
        enemy = Enemy('木桩', 999999, 1, 0, 1, 0, 0)
        gs.start_battle(enemy)
        random.seed(3)
        for idx in (1, 2, 7, 8):
            p.mp = 9999
            res, msg = p.use_skill(idx, enemy)
            self.assertTrue(res, (idx, msg))
            self.assertEqual(res['type'], 'damage', (idx, res))
            self.assertGreater(res['damage'], 0, (idx, res))
        for idx in range(10):
            self.assertTrue(p.get_skill_description(idx), idx)

    def test_skill_can_crit_and_execute(self):
        p = Player('测试', 'warrior')
        dummy = Enemy('木桩', 999999, 1, 0, 1, 0, 0)
        # 暴击率上限 95%，暴击伤害默认 1.5x
        p._affix_crit_rate = 95
        random.seed(1)
        crit_hits = 0
        non_crit_hits = 0
        for _ in range(200):
            dmg, is_crit = p._apply_skill_offense(100, dummy)
            if is_crit:
                crit_hits += 1
                self.assertEqual(dmg, 150)
            else:
                non_crit_hits += 1
                self.assertEqual(dmg, 100)
        self.assertGreater(crit_hits, 0)
        self.assertGreater(non_crit_hits, 0)

        # 斩杀：目标血量低于斩杀线时技能伤害翻倍
        p2 = Player('测试2', 'warrior')
        low = Enemy('残血木桩', 100, 1, 0, 1, 0, 0)
        low.hp = 10
        p2._affix_execute_threshold = 75
        dmg, is_crit = p2._apply_skill_offense(100, low)
        self.assertFalse(is_crit)
        self.assertEqual(dmg, 200)

    def test_skill_use_returns_crit_flag(self):
        gs = make_game(list(CLASSES.keys()).index('priest'))
        p = gs.player
        p._affix_crit_rate = 95
        enemy = Enemy('木桩', 999999, 1, 0, 1, 0, 0)
        random.seed(5)
        crit_result = None
        for _ in range(200):
            p.mp = 9999
            res, msg = p.use_skill(1, enemy)  # 圣光击
            self.assertIn('is_crit', res)
            if res.get('is_crit'):
                crit_result = (res, msg)
                break
        self.assertIsNotNone(crit_result, '技能应能触发暴击')
        self.assertIn('暴击', crit_result[1])

    def test_skill_power_balance(self):
        def best_non_finisher(key):
            best = 0
            for s in CLASSES[key]['skills']:
                if s.get('combo_finisher') or 'damage_mult' not in s:
                    continue
                best = max(best, s['damage_mult'] * s.get('hits', 1))
            return best

        # 牧师输出技能补强后最高非终结技倍率不低于 2.0
        self.assertGreaterEqual(best_non_finisher('priest'), 2.0)
        # 刺客多段非终结技总倍率不超过 5.0，避免 2 转职业过度碾压
        self.assertLessEqual(best_non_finisher('assassin'), 5.0)
        # 牧师基础攻击不再低于 12
        self.assertGreaterEqual(CLASSES['priest']['stats']['attack'], 12)


if __name__ == '__main__':
    unittest.main()
