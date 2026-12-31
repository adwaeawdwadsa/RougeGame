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
        self.assertEqual([g[0] for g in groups], ['基础属性', '战斗属性', '元素属性', '遗物/契约'])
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


class TalentMechanicsTests(unittest.TestCase):
    """新增/重做天赋的机制验证"""

    def _learn_max(self, p, talent_id, level=5):
        p.talent_points = level
        for _ in range(level):
            ok, msg = p.learn_talent(talent_id)
            self.assertTrue(ok, msg)

    def test_hunter_instinct_boss_damage(self):
        from unittest.mock import patch
        p = Player('测试', 'warrior')
        self._learn_max(p, 'hunter_instinct')
        self.assertEqual(p.get_talent_stat('boss_damage'), 30)
        normal = Enemy('普通怪', 1000, 10, 0, 5, 0, 0)
        boss = Enemy('BOSS', 1000, 10, 0, 5, 0, 0, is_boss=True)
        with patch('character.random.random', return_value=0.99):
            dmg_normal, _ = p._apply_skill_offense(100, normal)
            dmg_boss, _ = p._apply_skill_offense(100, boss)
        self.assertEqual(dmg_normal, 100)
        self.assertEqual(dmg_boss, 130)

    def test_guard_mastery_and_last_stand(self):
        from unittest.mock import patch
        from combat import CombatSystem
        gs = make_game(0)
        gs.state = 'game'
        p = gs.player
        p.talent_points = 10
        for _ in range(5):
            self.assertTrue(p.learn_talent('guard_mastery')[0])
            self.assertTrue(p.learn_talent('last_stand')[0])
        # 战士职业被动 guard_bonus +10, 天赋满级 +20 => 合计 +30
        self.assertEqual(p.get_talent_stat('guard_bonus'), 30)
        self.assertEqual(p.get_talent_stat('low_hp_dr'), 15)
        gs.battle_active = True
        gs.current_enemy = Enemy('木桩', 9999, 10, 0, 1, 0, 0)
        p.mp = 999
        p.buffs = []
        with patch.object(CombatSystem, 'process_enemy_turn', return_value=None):
            CombatSystem.perform_turn(gs, 'defend')
        guard = next(b for b in p.buffs if b['type'] == 'guard')
        counter = next(b for b in p.buffs if b['type'] == 'counter')
        self.assertEqual(guard['value'], 75)   # 45 + 20天赋 + 10职业被动
        self.assertEqual(counter['value'], 110)  # 80 + 20 + 10
        # 背水一战: 低血量时额外减伤15%
        p2 = Player('测试', 'warrior')
        self._learn_max(p2, 'last_stand')
        p2.hp = p2.max_hp
        dmg_high = p2.take_damage(20)
        p2.hp = int(p2.max_hp * 0.4)
        dmg_low = p2.take_damage(20)
        self.assertLess(dmg_low, dmg_high)
        self.assertLessEqual(dmg_low, int(dmg_high * 0.87) + 1)

    def test_regen_pct_and_swift_bonus(self):
        p = Player('测试', 'warrior')
        p.talent_points = 10
        for _ in range(5):
            self.assertTrue(p.learn_talent('regen')[0])
            self.assertTrue(p.learn_talent('mp_regen')[0])
        self.assertEqual(p.get_talent_stat('hp_regen_pct'), 5)
        self.assertEqual(p.get_talent_stat('mp_regen_pct'), 5)
        p.hp = p.max_hp - 100
        p.mp = max(0, p.max_mp - 100)
        hp_before, mp_before = p.hp, p.mp
        p.tick_statuses()
        expected_hp = max(1, int(p.max_hp * 0.05))
        expected_mp = max(1, int(p.max_mp * 0.05))
        self.assertEqual(p.hp - hp_before, min(expected_hp, 100))
        self.assertEqual(p.mp - mp_before, min(expected_mp, 100))
        # 迅捷之风: 速度+2/级 且 闪避率+1%/级
        p.talent_points = 5
        speed_before = p.speed
        dodge_before = p.get_talent_stat('dodge_rate')
        for _ in range(5):
            self.assertTrue(p.learn_talent('swift')[0])
        self.assertEqual(p.speed, speed_before + 10)
        self.assertEqual(p.get_talent_stat('dodge_rate'), dodge_before + 5)

    def test_elem_penetration_and_omniscient_cooldown(self):
        p = Player('测试', 'warrior')
        self._learn_max(p, 'elem_penetration')
        self.assertEqual(p.get_talent_stat('elem_penetration'), 30)
        target = Enemy('抗性怪', 1000, 10, 0, 5, 0, 0)
        target.element_resist = {'fire': 50, 'ice': 0, 'lightning': 0, 'poison': 0, 'shadow': 0}
        self.assertEqual(p._effective_element_resist(target, 'fire'), 20)
        # 辅助系终极天赋新增冷却缩减+10%
        p.talent_points = 10
        for _ in range(5):
            self.assertTrue(p.learn_talent('skill_pwr')[0])
        for _ in range(3):
            self.assertTrue(p.learn_talent('mp_up')[0])
        ok, msg = p.learn_talent('ult_omniscient')
        self.assertTrue(ok, msg)
        self.assertEqual(p.get_talent_stat('cooldown_reduction'), 10)

    def test_talent_reset_requires_confirmation(self):
        from action_dispatch import dispatch_action
        from talents import get_reset_cost
        gs = make_game(0)
        gs.state = 'game'
        gs.active_menu = 'talent'
        gs.player.gold = 5000
        gs.player.talent_points = 1
        self.assertTrue(gs.player.learn_talent('atk_pwr')[0])
        cost = get_reset_cost(gs.dungeon_floor)
        dispatch_action('talent_reset', gs, None, None, None)
        self.assertTrue(getattr(gs, 'talent_reset_confirm', False))
        self.assertIn('atk_pwr', gs.player.learned_talents)
        self.assertEqual(gs.player.gold, 5000)
        dispatch_action('talent_reset', gs, None, None, None)
        self.assertFalse(getattr(gs, 'talent_reset_confirm', False))
        self.assertNotIn('atk_pwr', gs.player.learned_talents)
        self.assertEqual(gs.player.gold, 5000 - cost)


class SkillManageTests(unittest.TestCase):
    """技能管理界面: 技能觉醒、洗点、存档与职业被动"""

    def test_skill_awakening_power_and_swift(self):
        p = Player('测试', 'warrior')
        p.skill_points = 10
        self.assertFalse(p.awaken_skill(1, 'power')[0])  # 未满5级不可觉醒
        for _ in range(4):
            self.assertTrue(p.upgrade_skill(1)[0])
        self.assertEqual(p.skill_levels[1], 5)
        mult_before = p.get_skill_multiplier(1)
        ok, msg = p.awaken_skill(1, 'power')
        self.assertTrue(ok, msg)
        self.assertAlmostEqual(p.get_skill_multiplier(1), mult_before * 1.25, places=5)
        self.assertFalse(p.awaken_skill(1, 'swift')[0])  # 已觉醒不可重复选择
        desc = '\n'.join(p.get_skill_description(1))
        self.assertIn('威力觉醒', desc)

        p2 = Player('测试2', 'warrior')
        p2.skill_points = 10
        for _ in range(4):
            p2.upgrade_skill(1)
        cost_before = p2.get_skill_cost(1)
        cd_before = p2.get_skill_cooldown(1)
        ok, msg = p2.awaken_skill(1, 'swift')
        self.assertTrue(ok, msg)
        self.assertEqual(p2.get_skill_cost(1), int(cost_before * 0.8))
        self.assertEqual(p2.get_skill_cooldown(1), max(0, cd_before - 1))
        self.assertIn('迅捷觉醒', '\n'.join(p2.get_skill_description(1)))

    def test_skill_reset_confirm_refunds_points_and_gold(self):
        from action_dispatch import dispatch_action
        gs = make_game(0)
        gs.state = 'game'
        gs.active_menu = 'skill_manage'
        gs.player.gold = 1000
        gs.player.skill_points = 8
        for _ in range(4):
            gs.player.upgrade_skill(1)
        gs.player.awaken_skill(1, 'power')
        cost = 100 + gs.dungeon_floor * 30
        dispatch_action('skill_reset', gs, None, None, None)
        self.assertTrue(gs.skill_reset_confirm)
        self.assertEqual(gs.player.skill_levels[1], 5)
        dispatch_action('skill_reset', gs, None, None, None)
        self.assertFalse(gs.skill_reset_confirm)
        self.assertEqual(gs.player.skill_levels[1], 1)
        self.assertIsNone(gs.player.get_skill_awakening(1))
        self.assertEqual(gs.player.skill_points, 8)
        self.assertEqual(gs.player.gold, 1000 - cost)

    def test_skill_awakening_and_cooldown_save_load(self):
        from save_manager import _player_to_dict, _player_from_dict
        p = Player('测试', 'warrior')
        p.skill_points = 8
        for _ in range(4):
            p.upgrade_skill(1)
        p.awaken_skill(1, 'swift')
        p.skill_cooldowns[1] = 3
        data = _player_to_dict(p)
        ok, p2 = _player_from_dict(data)
        self.assertTrue(ok)
        self.assertEqual(p2.get_skill_awakening(1), 'swift')
        self.assertEqual(p2.get_skill_cooldown_remaining(1), 3)

    def test_class_passives_are_applied(self):
        warrior = Player('测试', 'warrior')
        self.assertEqual(warrior.get_talent_stat('guard_bonus'), 10)
        self.assertEqual(warrior.get_talent_stat('dmg_reduction'), 8)
        mage = Player('测试', 'mage')
        self.assertEqual(mage.get_talent_stat('elem_damage_mult'), 15)
        self.assertEqual(mage.get_talent_stat('elem_penetration'), 10)
        archer = Player('测试', 'archer')
        self.assertEqual(archer.get_talent_stat('crit_rate'), 10)
        self.assertEqual(archer.get_talent_stat('double_strike_chance'), 8)
        priest = Player('测试', 'priest')
        self.assertEqual(priest.get_talent_stat('skill_power_mult'), 15)
        self.assertEqual(priest.get_talent_stat('hp_regen_pct'), 1)
        necro = Player('测试', 'necromancer')
        self.assertEqual(necro.get_talent_stat('lifesteal'), 8)
        self.assertEqual(necro.get_talent_stat('elem_damage_mult'), 10)


class VillageSystemTests(unittest.TestCase):
    """村庄/据点系统: 休息、悬赏、仓库与设施入口"""

    def test_open_and_close_village(self):
        from action_dispatch import dispatch_action
        gs = make_game(0)
        gs.state = 'game'
        dispatch_action('explore_village', gs, None, None, None)
        self.assertEqual(gs.active_menu, 'village')
        self.assertTrue(gs.in_village)
        self.assertIsNotNone(gs.ensure_village_quest())
        dispatch_action('close_village', gs, None, None, None)
        self.assertIsNone(gs.active_menu)
        self.assertFalse(gs.in_village)

    def test_village_rest_restores_and_clears_debuffs(self):
        from action_dispatch import dispatch_action
        gs = make_game(0)
        gs.state = 'game'
        gs.active_menu = 'village'
        p = gs.player
        p.gold = 200
        p.hp = 1
        p.mp = 0
        p.add_status('poison', 5, 3, '毒')
        p.add_status('def_up', 30, 3, '防御')
        cost = gs.get_village_rest_cost()
        dispatch_action('village_rest', gs, None, None, None)
        self.assertEqual(p.gold, 200 - cost)
        self.assertEqual(p.hp, p.max_hp)
        self.assertEqual(p.mp, p.max_mp)
        self.assertFalse(p.has_status('poison'))
        self.assertTrue(p.has_status('def_up'))
        # 状态已满不扣费
        dispatch_action('village_rest', gs, None, None, None)
        self.assertEqual(p.gold, 200 - cost)
        self.assertIn('无需休息', gs.village_notice_text)
        # 金币不足不生效
        p.gold = 0
        p.hp = 1
        dispatch_action('village_rest', gs, None, None, None)
        self.assertEqual(p.hp, 1)
        self.assertIn('金币不足', gs.village_notice_text)

    def test_village_quest_progress_and_claim(self):
        from action_dispatch import dispatch_action
        gs = make_game(0)
        gs.state = 'game'
        gs.active_menu = 'village'
        q = gs.ensure_village_quest()
        target = q['target_kills']
        reward_gold = q['reward_gold']
        reward_shards = q['reward_shards']
        ok, _, _, _ = gs.claim_village_quest()
        self.assertFalse(ok)
        for _ in range(target):
            gs.record_village_quest_kill()
        gold_before = gs.player.gold
        shards_before = gs.player.rune_shards
        dispatch_action('village_claim_quest', gs, None, None, None)
        self.assertEqual(gs.player.gold, gold_before + reward_gold)
        self.assertEqual(gs.player.rune_shards, shards_before + reward_shards)
        self.assertEqual(gs.ensure_village_quest()['kills'], 0)
        self.assertIn('完成悬赏', gs.village_notice_text)

    def test_village_storage_store_and_take(self):
        from action_dispatch import dispatch_action
        gs = make_game(0)
        gs.state = 'game'
        gs.active_menu = 'village'
        p = gs.player
        p.inventory = [
            {'name': '铁剑', 'rarity': 'common', 'type': 'equipment'},
            {'name': '药水', 'quantity': 3, 'rarity': 'common', 'type': 'consumable'},
        ]
        p.storage = []
        dispatch_action('village_open_storage', gs, None, None, None)
        self.assertEqual(gs.active_menu, 'village_storage')
        dispatch_action('village_store_0', gs, None, None, None)
        self.assertEqual([it['name'] for it in p.inventory], ['药水'])
        self.assertEqual([it['name'] for it in p.storage], ['铁剑'])
        dispatch_action('village_take_0', gs, None, None, None)
        self.assertEqual([it['name'] for it in p.inventory], ['药水', '铁剑'])
        self.assertEqual(p.storage, [])
        dispatch_action('close_village_storage', gs, None, None, None)
        self.assertEqual(gs.active_menu, 'village')
        self.assertTrue(gs.in_village)

    def test_village_storage_and_quest_save_load(self):
        import tempfile
        import save_manager
        gs = make_game(0)
        gs.state = 'game'
        gs.player.storage = [{'name': '传家宝', 'rarity': 'rare', 'type': 'equipment'}]
        gs.village_quest = {'target_kills': 5, 'kills': 3,
                            'reward_gold': 125, 'reward_shards': 3, 'claimed': False}
        with tempfile.TemporaryDirectory() as tmp:
            old_dir = save_manager.SAVE_DIR
            save_manager.SAVE_DIR = tmp
            try:
                save_manager.save_game(gs, 0)
                gs2 = make_game(0)
                ok, msg = save_manager.load_game(gs2, 0)
                self.assertTrue(ok, msg)
                self.assertEqual(gs2.player.storage[0]['name'], '传家宝')
                self.assertEqual(gs2.village_quest['kills'], 3)
                self.assertEqual(gs2.village_quest['target_kills'], 5)
                self.assertFalse(gs2.in_village)
            finally:
                save_manager.SAVE_DIR = old_dir


class CombatDepthTests(unittest.TestCase):
    """战斗机制深化: 敌方意图预告、元素反应与BOSS阶段"""

    def test_enemy_intent_matches_action_and_stun(self):
        from unittest.mock import patch
        p = Player('测试', 'warrior')
        enemy = Enemy('测试怪', 200, 10, 0, 5, 0, 0)
        with patch('random.choices', return_value=['defend']):
            intent = enemy.choose_intent()
        self.assertEqual(intent['type'], 'defend')
        self.assertEqual(enemy.get_intent_label(), '防御')
        action_type, data, msg = enemy.ai_action(p)
        self.assertEqual(action_type, 'defend')
        self.assertGreaterEqual(data.get('heal', 0), 0)
        # 被眩晕时意图显示眩晕中
        enemy.add_status('stun', 0, 1, '麻痹')
        enemy.stunned = True
        intent = enemy.choose_intent()
        self.assertEqual(intent['type'], 'stunned')
        self.assertEqual(enemy.get_intent_label(), '眩晕中')

    def test_boss_phase_transitions(self):
        boss = Enemy('测试BOSS', 1000, 10, 0, 5, 0, 0, is_boss=True)
        boss._ensure_boss_archetype()
        self.assertEqual(boss.get_boss_phase_label(), '第一阶段')
        boss.hp = 600  # 60%
        phase = boss.update_boss_phase()
        self.assertEqual(phase, 2)
        self.assertEqual(boss.get_boss_phase_label(), '第二阶段')
        self.assertTrue(boss.has_status('atk_up'))
        self.assertEqual(boss.get_status_value('atk_up'), 15)
        boss.hp = 300  # 30%
        phase = boss.update_boss_phase()
        self.assertEqual(phase, 3)
        self.assertEqual(boss.get_boss_phase_label(), '最终阶段')
        self.assertEqual(boss.get_status_value('atk_up'), 30)
        self.assertGreater(boss.shield, 0)
        # 再次调用不会重复叠加
        shield_before = boss.shield
        self.assertEqual(boss.update_boss_phase(), 3)
        self.assertEqual(boss.shield, shield_before)

    def test_elemental_reactions(self):
        p = Player('测试', 'mage')
        # 爆燃: 火 + 中毒 -> 额外 30% + 2倍毒伤并消耗中毒
        enemy = Enemy('木桩', 1000, 1, 0, 1, 0, 0)
        enemy.add_status('poison', 10, 3, '中毒')
        hp_before = enemy.hp
        extra, notes = p._apply_elemental_reactions(enemy, {'fire': 100})
        self.assertEqual(extra, 50)
        self.assertEqual(notes[0][0], '爆燃')
        self.assertFalse(enemy.has_status('poison'))
        self.assertEqual(hp_before - enemy.hp, 50)
        # 融化: 火 + 冰冻(降攻) -> 额外 35% 并消耗降攻
        enemy2 = Enemy('木桩2', 1000, 1, 0, 1, 0, 0)
        enemy2.add_status('atk_down', 20, 2, '冰冻')
        extra, notes = p._apply_elemental_reactions(enemy2, {'fire': 100})
        self.assertEqual(extra, 35)
        self.assertEqual(notes[0][0], '融化')
        self.assertFalse(enemy2.has_status('atk_down'))
        # 超导: 雷 + 冰冻 -> 额外 20% 并附加降防
        enemy3 = Enemy('木桩3', 1000, 1, 0, 1, 0, 0)
        enemy3.add_status('atk_down', 20, 2, '冰冻')
        extra, notes = p._apply_elemental_reactions(enemy3, {'lightning': 100})
        self.assertEqual(extra, 20)
        self.assertEqual(notes[0][0], '超导')
        self.assertFalse(enemy3.has_status('atk_down'))
        self.assertTrue(enemy3.has_status('def_down'))
        # 暗蚀: 暗影 + 任意负面状态 -> 额外 15%，不消耗状态
        enemy4 = Enemy('木桩4', 1000, 1, 0, 1, 0, 0)
        enemy4.add_status('def_down', 20, 2, '降防')
        extra, notes = p._apply_elemental_reactions(enemy4, {'shadow': 100})
        self.assertEqual(extra, 15)
        self.assertEqual(notes[0][0], '暗蚀')
        self.assertTrue(enemy4.has_status('def_down'))

    def test_basic_attack_triggers_reaction_bonus(self):
        from unittest.mock import patch
        p = Player('测试', 'warrior')
        p.element_dmg = {'fire': 10, 'ice': 0, 'lightning': 0, 'poison': 0, 'shadow': 0}
        clean = Enemy('干净木桩', 1000, 1, 0, 1, 0, 0)
        poisoned = Enemy('中毒木桩', 1000, 1, 0, 1, 0, 0)
        poisoned.add_status('poison', 5, 3, '中毒')
        with patch('character.random.random', return_value=0.99), \
                patch.object(p, 'get_attack_power', return_value=20):
            dmg_clean, _, _, _ = p.calculate_attack(clean)
            dmg_poisoned, _, _, _ = p.calculate_attack(poisoned)
        # 爆燃额外 = 10*0.3 + 5*2 = 13
        self.assertEqual(dmg_poisoned - dmg_clean, 13)
        self.assertFalse(poisoned.has_status('poison'))

    def test_physical_and_composite_skills_trigger_reactions(self):
        from unittest.mock import patch
        # 战士物理技能 + 火焰装备命中中毒目标 -> 爆燃
        gs = make_game(list(CLASSES.keys()).index('warrior'))
        p = gs.player
        p.level = 12
        p.unlock_skills_for_level(notify=False)
        p.element_dmg = {'fire': 50, 'ice': 0, 'lightning': 0, 'poison': 0, 'shadow': 0}
        p.mp = 9999
        enemy = Enemy('中毒木桩', 999999, 1, 0, 1, 0, 0)
        enemy.add_status('poison', 10, 3, '中毒')
        with patch('character.random.random', return_value=0.99):
            res, _ = p.use_skill(1, enemy, game_state=gs)  # 重击(physical)
        self.assertEqual(res['type'], 'damage')
        self.assertFalse(enemy.has_status('poison'))
        self.assertTrue(any('爆燃' in str(m) for m in gs.log_messages[-3:]))

        # 法师多段技能 + 火焰装备命中中毒目标 -> 爆燃
        gs2 = make_game(list(CLASSES.keys()).index('mage'))
        p2 = gs2.player
        p2.level = 12
        p2.unlock_skills_for_level(notify=False)
        p2.element_dmg = {'fire': 50, 'ice': 0, 'lightning': 0, 'poison': 0, 'shadow': 0}
        p2.mp = 9999
        enemy2 = Enemy('中毒木桩2', 999999, 1, 0, 1, 0, 0)
        enemy2.add_status('poison', 10, 3, '中毒')
        with patch('character.random.random', return_value=0.99):
            res2, _ = p2.use_skill(6, enemy2, game_state=gs2)  # 奥术爆发(multi_hit)
        self.assertEqual(res2['type'], 'damage')
        self.assertFalse(enemy2.has_status('poison'))
        self.assertTrue(any('爆燃' in str(m) for m in gs2.log_messages[-3:]))

    def test_elemental_skill_reactions(self):
        from unittest.mock import patch
        p = Player('测试', 'mage')
        p.level = 12
        p.unlock_skills_for_level(notify=False)
        p.mp = 9999
        # 火球命中冰冻/降攻目标 -> 融化并消耗降攻
        enemy = Enemy('冰冻木桩', 999999, 1, 0, 1, 0, 0)
        enemy.add_status('atk_down', 20, 2, '冰冻')
        with patch('character.random.random', return_value=0.99):
            res, _ = p.use_skill(1, enemy)  # 火球术
        self.assertEqual(res['type'], 'damage')
        self.assertFalse(enemy.has_status('atk_down'))
        # 雷电命中冰冻/降攻目标 -> 超导并附加降防
        enemy2 = Enemy('冰冻木桩2', 999999, 1, 0, 1, 0, 0)
        enemy2.add_status('atk_down', 20, 2, '冰冻')
        with patch('character.random.random', return_value=0.99):
            p.mp = 9999
            res2, _ = p.use_skill(4, enemy2)  # 雷电术
        self.assertEqual(res2['type'], 'damage')
        self.assertFalse(enemy2.has_status('atk_down'))
        self.assertTrue(enemy2.has_status('def_down'))

    def test_element_hit_procs_status_after_reaction(self):
        from unittest.mock import patch
        # 冰霜装备普攻可触发冰冻(降攻)，且本次攻击只结算一次反应，不会自触发
        p = Player('测试', 'warrior')
        p.element_dmg = {'fire': 0, 'ice': 40, 'lightning': 0, 'poison': 0, 'shadow': 0}
        enemy = Enemy('木桩', 999999, 1, 0, 1, 0, 0)
        with patch('character.random.random', return_value=0.01):
            p.calculate_attack(enemy)
        self.assertTrue(enemy.has_status('atk_down'))


if __name__ == '__main__':
    unittest.main()
