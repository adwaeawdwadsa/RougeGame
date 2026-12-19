# -*- coding: utf-8 -*-
import os
import random
import tempfile
import unittest

from tests.helpers import make_game

from data.classes import CLASSES, ELEMENT_CONFIG
from data.talents_data import TALENT_TREES
from character import Enemy
from items import (CLASS_ELEMENT_PREFERENCE, ELEMENT_DISPLAY_NAMES, ELEMENT_RING_ICONS,
                   generate_class_equipment, generate_shop_inventory, generate_starter_equipment)
from affixes import AFFIX_POOL
from set_effects import EQUIPMENT_SETS, assign_set_to_item
import save_manager
from game_state import GameState


NECRO_INDEX = list(CLASSES.keys()).index('necromancer')


class ShadowElementTests(unittest.TestCase):
    def test_shadow_element_config(self):
        cfg = ELEMENT_CONFIG['shadow']
        self.assertGreater(cfg['mult'], 1.0)
        proc = cfg['proc']
        self.assertEqual(proc['status'], 'def_down')
        self.assertEqual(proc['value'], 20)
        self.assertGreater(proc['chance'], 0)
        self.assertIn('shadow', ELEMENT_DISPLAY_NAMES)
        self.assertEqual(ELEMENT_DISPLAY_NAMES['shadow'], '暗影')
        self.assertIn('shadow', ELEMENT_RING_ICONS)
        self.assertEqual(CLASS_ELEMENT_PREFERENCE['necromancer'], 'shadow')

    def test_necromancer_skills_use_shadow(self):
        skills = CLASSES['necromancer']['skills']
        by_name = {s['name']: s for s in skills}
        # 纯暗影技能
        self.assertEqual(by_name['暗影箭']['type'], 'shadow')
        self.assertEqual(by_name['灵魂爆裂']['type'], 'shadow')
        # 复合技能与普攻全部附带暗影元素
        for name in ('普通攻击', '腐蚀诅咒', '吸血虹吸', '虚弱诅咒', '死亡凋零'):
            self.assertEqual(by_name[name].get('element'), 'shadow', name)

        gs = make_game(NECRO_INDEX)
        p = gs.player
        for idx in (0, 1, 2, 3, 4, 6, 7):
            desc = p.get_skill_description(idx)
            text = ' '.join(desc) if isinstance(desc, (list, tuple)) else str(desc)
            self.assertIn('暗影', text, (idx, desc))

    def test_shadow_skill_damage_and_proc(self):
        gs = make_game(NECRO_INDEX)
        p = gs.player
        # 初始武器附带暗影元素伤害
        self.assertGreater(p.element_dmg.get('shadow', 0), 0)
        enemy = Enemy('木桩', 999999, 1, 0, 1, 0, 0)
        # 固定随机种子下多次使用暗影箭, 应至少触发一次暗蚀(30% 概率)
        random.seed(7)
        procced = False
        for _ in range(80):
            p.mp = 9999
            res, msg = p.use_skill(1, enemy)
            self.assertEqual(res['type'], 'damage')
            self.assertGreater(res['damage'], 0)
            if any(b['type'] == 'def_down' for b in enemy.buffs):
                procced = True
                break
        self.assertTrue(procced, '暗影箭应能触发暗蚀降防')

    def test_shadow_bonus_applies_to_composite_skills(self):
        gs = make_game(NECRO_INDEX)
        p = gs.player
        p.level = 12
        p.unlock_skills_for_level(notify=False)
        enemy = Enemy('木桩', 999999, 1, 0, 1, 0, 0)
        random.seed(3)
        p.mp = 9999
        res_no_bonus, _ = p.use_skill(2, enemy)
        p.mp = 9999
        p.element_dmg['shadow'] += 20
        random.seed(3)
        res_with_bonus, _ = p.use_skill(2, enemy)
        self.assertEqual(res_no_bonus['type'], 'damage')
        self.assertEqual(res_with_bonus['type'], 'damage')
        self.assertGreater(res_with_bonus['damage'], res_no_bonus['damage'])

        for idx in (3, 6, 7):  # 吸血虹吸/虚弱诅咒/死亡凋零
            p.mp = 9999
            res, msg = p.use_skill(idx, enemy)
            self.assertEqual(res['type'], 'damage', (idx, msg))
            self.assertGreater(res['damage'], 0, (idx, msg))

    def test_starter_and_class_equipment_have_shadow(self):
        starters = generate_starter_equipment('necromancer')
        weapon = [i for i in starters if i.get('slot') == 'weapon'][0]
        self.assertEqual(weapon.get('element_dmg', {}).get('shadow'), 2)
        self.assertIn('暗影', weapon.get('element_desc', ''))
        warrior_weapon = [i for i in generate_starter_equipment('warrior')
                          if i.get('slot') == 'weapon'][0]
        self.assertNotIn('shadow', warrior_weapon.get('element_dmg', {}))

        random.seed(9)
        w = generate_class_equipment('necromancer', 5, rarity='rare', slot='weapon')
        a = generate_class_equipment('necromancer', 5, rarity='rare', slot='armor')
        self.assertGreater(w['element_dmg'].get('shadow', 0), 0)
        self.assertGreater(a['element_dmg'].get('shadow', 0), 0)
        self.assertEqual(w.get('set_id'), 'shadow')

    def test_shadow_affix_set_and_talent(self):
        self.assertTrue(any(a.get('id') == 'shadow_dmg' and a.get('element') == 'shadow'
                            for a in AFFIX_POOL))
        self.assertIn('shadow', EQUIPMENT_SETS)
        item = {'type': 'equipment', 'slot': 'weapon', 'element_dmg': {'shadow': 5}, 'stats': {}}
        assign_set_to_item(item)
        self.assertEqual(item.get('set_id'), 'shadow')

        elem_talents = TALENT_TREES['elemental']['talents']
        self.assertTrue(any(t.get('stat') == 'shadow_dmg' for t in elem_talents))
        gs = make_game(NECRO_INDEX)
        p = gs.player
        before = p.element_dmg['shadow']
        p.talent_points = 5
        for _ in range(5):
            ok, msg = p.learn_talent('shadow_mastery')
            self.assertTrue(ok, msg)
        self.assertEqual(p.element_dmg['shadow'], before + 25)

    def test_necromancer_shop_prefers_shadow(self):
        random.seed(123)
        shop = generate_shop_inventory(5, count=40, player_class='necromancer')
        shadow_items = 0
        for it in shop:
            if it.get('type') != 'equipment':
                continue
            if it.get('element_dmg', {}).get('shadow', 0) > 0:
                shadow_items += 1
                continue
            if any(a.get('type') == 'element' and a.get('element') == 'shadow'
                   for a in it.get('affixes', [])):
                shadow_items += 1
        self.assertGreaterEqual(shadow_items, 1)


class ShadowSaveTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.old_dir = save_manager.SAVE_DIR
        save_manager.SAVE_DIR = self.tmp.name

    def tearDown(self):
        save_manager.SAVE_DIR = self.old_dir
        self.tmp.cleanup()

    def test_shadow_element_save_roundtrip(self):
        gs = make_game(NECRO_INDEX)
        gs.player.element_dmg['shadow'] = 33
        gs.player.element_resist['shadow'] = 12
        ok, path = save_manager.save_game(gs, 0)
        self.assertTrue(ok, path)

        gs2 = GameState()
        ok, msg = save_manager.load_game(gs2, 0)
        self.assertTrue(ok, msg)
        self.assertEqual(gs2.player.element_dmg.get('shadow'), 33)
        self.assertEqual(gs2.player.element_resist.get('shadow'), 12)


if __name__ == '__main__':
    unittest.main()
