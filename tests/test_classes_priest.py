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
        p.level = 12
        p.unlock_skills_for_level(notify=False)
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

    def test_initial_only_four_skills_unlocked(self):
        for key in CLASSES:
            p = Player(char_class=key)
            for idx in range(len(p.skills)):
                self.assertEqual(p.is_skill_unlocked(idx), idx < 4, (key, idx))

    def test_locked_skill_cannot_use_or_upgrade(self):
        p = Player(char_class='warrior')
        enemy = Enemy('木桩', 999999, 1, 0, 1, 0, 0)
        p.skill_points = 5
        p.mp = 9999
        res, msg = p.use_skill(4, enemy)
        self.assertIsNone(res)
        self.assertIn('未解锁', msg)
        ok, msg = p.upgrade_skill(4)
        self.assertFalse(ok)
        self.assertIn('未解锁', msg)
        self.assertEqual(p.skill_points, 5)

    def test_skill_unlocks_with_level_up(self):
        p = Player(char_class='warrior')
        enemy = Enemy('木桩', 999999, 1, 0, 1, 0, 0)
        p.gain_exp(p.exp_to_next)  # 升到2级解锁第5个技能(索引4)
        self.assertEqual(p.level, 2)
        self.assertTrue(p.is_skill_unlocked(4))
        self.assertFalse(p.is_skill_unlocked(5))
        p.mp = 9999
        res, msg = p.use_skill(4, enemy)
        self.assertIsNotNone(res, msg)
        # 继续升级到12级, 全部技能解锁
        while p.level < 12:
            p.gain_exp(p.exp_to_next)
        self.assertTrue(all(p.is_skill_unlocked(i) for i in range(len(p.skills))))

    def test_detailed_stat_groups_and_caps(self):
        p = Player('测试', 'warrior')
        p._affix_crit_rate = 120
        p._affix_lifesteal = 100
        p._affix_thorns = 50
        p._affix_damage_reflect = 40
        p._affix_dmg_reduction = 100
        p._affix_dodge_rate = 80
        p.element_dmg['fire'] = 10
        p._affix_elem_damage_mult = 20
        groups = p.get_detailed_stat_groups()
        self.assertEqual([g[0] for g in groups], ['基础属性', '战斗属性', '元素属性'])
        flat = {k: v for _, rows in groups for k, v in rows}
        self.assertEqual(flat['暴击率'], '95%')
        self.assertEqual(flat['吸血'], '60%')
        self.assertEqual(flat['荆棘反伤'], '75%')
        self.assertEqual(flat['伤害减免'], '80%')
        self.assertEqual(flat['闪避率'], '50%')
        self.assertEqual(flat['火焰伤害'], '+12')
        self.assertIn('元素抗性', flat)
        self.assertIn('火焰抗性', flat)

    def test_ultimate_talents_data_and_unlock_gate(self):
        from talents import TALENT_TREES, get_branch_invested_points
        for branch in TALENT_TREES.values():
            ult = branch.get('ultimate')
            self.assertIsNotNone(ult)
            self.assertTrue(ult.get('is_ultimate'))
            self.assertEqual(ult['max_level'], 1)
            self.assertGreaterEqual(ult.get('required_branch_points', 0), 8)
            self.assertGreaterEqual(len(ult.get('bonus_stats', {})), 2)

        p = Player('测试', 'warrior')
        p.talent_points = 20
        ok, msg = p.learn_talent('ult_war_god')
        self.assertFalse(ok)
        self.assertIn('尚未解锁', msg)
        self.assertEqual(p.learned_talents, {})
        self.assertEqual(p.talent_points, 20)

        for _ in range(5):
            self.assertTrue(p.learn_talent('atk_pwr')[0])
        for _ in range(2):
            self.assertTrue(p.learn_talent('crit_rate')[0])
        self.assertEqual(get_branch_invested_points(p.learned_talents, 'attack'), 7)
        ok, msg = p.learn_talent('ult_war_god')
        self.assertFalse(ok)
        self.assertIn('当前7点', msg)

        self.assertTrue(p.learn_talent('crit_rate')[0])  # 攻击系累计8点
        before_crit = p.get_talent_stat('crit_rate')
        before_crit_dmg = p.get_talent_stat('crit_damage')
        ok, msg = p.learn_talent('ult_war_god')
        self.assertTrue(ok, msg)
        self.assertEqual(p.learned_talents['ult_war_god'], 1)
        self.assertEqual(p.get_talent_stat('crit_rate'), before_crit + 10)
        self.assertEqual(p.get_talent_stat('crit_damage'), before_crit_dmg + 40)
        ok, msg = p.learn_talent('ult_war_god')
        self.assertFalse(ok)
        self.assertIn('满级', msg)

    def test_ultimate_talent_effects_reset_and_save_load(self):
        p = Player('测试', 'warrior')
        p.talent_points = 30
        for _ in range(5):
            p.learn_talent('elem_pwr')
        for _ in range(3):
            p.learn_talent('elem_resist')
        base_mult = p.get_talent_stat('elem_damage_mult')
        base_res = p.get_talent_stat('elem_resist')
        ok, msg = p.learn_talent('ult_elem_lord')
        self.assertTrue(ok, msg)
        self.assertEqual(p.get_talent_stat('elem_damage_mult'), base_mult + 25)
        self.assertEqual(p.get_talent_stat('elem_resist'), base_res + 10)
        for elem in ('fire', 'ice', 'lightning', 'poison', 'shadow'):
            self.assertGreaterEqual(p.element_dmg[elem], 5)
        tp_before = p.talent_points
        ok, msg, refunded = p.reset_talents()
        self.assertTrue(ok)
        self.assertEqual(refunded, 9)  # 8普通 + 1终极
        self.assertEqual(p.learned_talents, {})
        self.assertEqual(p.talent_points, tp_before + 9)
        for elem in ('fire', 'ice', 'lightning', 'poison', 'shadow'):
            self.assertEqual(p.element_dmg[elem], 0)
        self.assertEqual(p.get_talent_stat('elem_damage_mult'), 0)

        import tempfile
        import save_manager
        from game_state import GameState
        tmp = tempfile.TemporaryDirectory()
        old_dir = save_manager.SAVE_DIR
        save_manager.SAVE_DIR = tmp.name
        try:
            gs = make_game(0)
            gp = gs.player
            gp.talent_points = 20
            base_elem = dict(gp.element_dmg)
            for _ in range(5):
                gp.learn_talent('elem_pwr')
            for _ in range(3):
                gp.learn_talent('fire_mastery')
            ok, msg = gp.learn_talent('ult_elem_lord')
            self.assertTrue(ok, msg)
            before_elem = dict(gp.element_dmg)
            ok, path = save_manager.save_game(gs, 0)
            self.assertTrue(ok, path)
            gs2 = GameState()
            ok, msg = save_manager.load_game(gs2, 0)
            self.assertTrue(ok, msg)
            self.assertEqual(gs2.player.learned_talents.get('ult_elem_lord'), 1)
            self.assertEqual(gs2.player.element_dmg, before_elem)
            self.assertEqual(gs2.player.get_talent_stat('elem_damage_mult'), gp.get_talent_stat('elem_damage_mult'))
            ok, msg, _ = gs2.player.reset_talents()
            self.assertTrue(ok)
            self.assertEqual(gs2.player.element_dmg, base_elem)
        finally:
            save_manager.SAVE_DIR = old_dir
            tmp.cleanup()

    def test_skill_unlock_persists_after_save_load(self):
        import tempfile
        import save_manager
        from game_state import GameState
        tmp = tempfile.TemporaryDirectory()
        old_dir = save_manager.SAVE_DIR
        save_manager.SAVE_DIR = tmp.name
        try:
            gs = make_game(0)
            gs.player.gain_exp(gs.player.exp_to_next)  # 2级解锁索引4
            self.assertTrue(gs.player.is_skill_unlocked(4))
            ok, path = save_manager.save_game(gs, 0)
            self.assertTrue(ok, path)
            gs2 = GameState()
            ok, msg = save_manager.load_game(gs2, 0)
            self.assertTrue(ok, msg)
            self.assertTrue(gs2.player.is_skill_unlocked(4))
            self.assertFalse(gs2.player.is_skill_unlocked(5))
        finally:
            save_manager.SAVE_DIR = old_dir
            tmp.cleanup()


if __name__ == '__main__':
    unittest.main()
