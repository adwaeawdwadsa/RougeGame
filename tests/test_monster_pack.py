"""魔物系专用敌人素材包：怪物配置、BOSS 池与最终 BOSS 回归测试。"""

import os
import re
import unittest

from settings import PATHS
from data.monster_pack import (MONSTER_PACK_BOSS_STEMS, MONSTER_PACK_DATA,
                               MONSTER_PACK_EXCLUDE, TIER_SETTINGS,
                               build_monster_pack_config, normalize_pack_stem)
from character import (BOSS_KEYWORDS, ENEMY_CONFIG, get_boss_archetype,
                       get_boss_enemy, get_random_enemy)


class MonsterPackTests(unittest.TestCase):
    def test_pack_data_is_complete_and_clean(self):
        self.assertEqual(len(MONSTER_PACK_DATA), 216)
        self.assertEqual(len(MONSTER_PACK_EXCLUDE), 4)
        self.assertFalse(set(MONSTER_PACK_DATA) & set(MONSTER_PACK_EXCLUDE))
        names = [v[0] for v in MONSTER_PACK_DATA.values()]
        self.assertEqual(len(names), len(set(names)), '怪物名不应重复')
        self.assertTrue(MONSTER_PACK_BOSS_STEMS.issubset(set(MONSTER_PACK_DATA)))
        for stem, (name, tier) in MONSTER_PACK_DATA.items():
            self.assertIn(tier, TIER_SETTINGS, stem)
            self.assertTrue(re.search(r'[\u4e00-\u9fff]', name), (stem, name))

    def test_pack_images_exist_and_parts_excluded(self):
        enemy_dir = PATHS['ENEMIES']
        for stem in list(MONSTER_PACK_DATA) + list(MONSTER_PACK_EXCLUDE):
            candidates = [f'{stem}[1].png', f'{stem}.png']
            self.assertTrue(any(os.path.isfile(os.path.join(enemy_dir, f)) for f in candidates), stem)
        for stem in MONSTER_PACK_EXCLUDE:
            self.assertNotIn(f'{stem}[1]', ENEMY_CONFIG)
            self.assertNotIn(stem, ENEMY_CONFIG)
        self.assertIsNone(build_monster_pack_config('not-a-pack-enemy'))

    def test_pack_enemies_use_curated_configs(self):
        for stem, (name, tier) in MONSTER_PACK_DATA.items():
            key = f'{stem}[1]'
            if key not in ENEMY_CONFIG:
                key = stem
            self.assertIn(key, ENEMY_CONFIG, stem)
            cfg = ENEMY_CONFIG[key]
            self.assertEqual(cfg['name'], name)
            self.assertEqual(cfg['floor_min'], TIER_SETTINGS[tier]['floor_min'])
            self.assertGreater(cfg['max_hp'], 50)
            self.assertGreater(cfg['attack'], 0)
            self.assertNotEqual(cfg['name'], normalize_pack_stem(key))

    def test_pack_bosses_enter_boss_pool_and_not_normal_pool(self):
        for stem in ('cthluh-re-vx', 'hastur-vx', 'dagon-vx', 'yog', 'king-in-yellow-vx',
                     'nyarlathotep-face-vx', 'shub-niggurath-xp', 'tsathoggua'):
            self.assertIn(f'{stem}[1]', ENEMY_CONFIG)
            self.assertTrue(any(kw in f'{stem}[1]'.lower() for kw in BOSS_KEYWORDS), stem)
        boss = get_boss_enemy(15, 'normal', image_name='cthluh-re-vx[1]')
        self.assertIn('克苏鲁', boss.name)
        self.assertTrue(boss.is_boss)
        self.assertEqual(boss.boss_archetype, 'demon')
        self.assertEqual(get_boss_archetype('cthluh-re-vx[1]', '克苏鲁'), 'demon')

        import random
        random.seed(123)
        for floor in (1, 6, 9, 15):
            for _ in range(60):
                enemy = get_random_enemy(floor, 'normal')
                self.assertFalse(any(k in enemy.image_name.lower() for k in BOSS_KEYWORDS),
                                 (floor, enemy.image_name))

    def test_final_boss_uses_pack_config(self):
        from endgame import ABYSS_FINAL_BOSS_IMAGE, create_abyss_final_boss
        self.assertEqual(ABYSS_FINAL_BOSS_IMAGE, 'nyarlathotep-face-vx[1]')
        boss = create_abyss_final_boss(30, 'normal')
        self.assertEqual(boss.image_name, ABYSS_FINAL_BOSS_IMAGE)
        self.assertEqual(boss.name, '深渊主宰·奈落')
        self.assertEqual(boss.boss_archetype, 'demon')
        cfg = ENEMY_CONFIG[ABYSS_FINAL_BOSS_IMAGE]
        self.assertEqual(cfg['name'], '奈亚拉托提普·无貌之面')
        self.assertEqual(cfg['floor_min'], 15)


if __name__ == '__main__':
    unittest.main()
