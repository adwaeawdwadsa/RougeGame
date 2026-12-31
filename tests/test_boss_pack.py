"""Wen-M BOSS 素材包：BOSS 配置、BOSS 目录加载与战斗图片加载测试。"""

import os
import random
import re
import unittest

from settings import PATHS
from data.boss_pack import (BOSS_PACK_DATA, build_boss_pack_config,
                            get_boss_pack_archetype)
from character import (BOSS_KEYWORDS, ENEMY_CONFIG, get_boss_archetype,
                       get_boss_enemy, get_random_enemy)


class BossPackTests(unittest.TestCase):
    def test_boss_pack_data_and_files(self):
        self.assertEqual(len(BOSS_PACK_DATA), 29)
        names = [v[0] for v in BOSS_PACK_DATA.values()]
        self.assertEqual(len(names), len(set(names)), 'BOSS 名称不应重复')
        boss_dir = os.path.join(PATHS['ENEMIES'], 'BOSS')
        self.assertTrue(os.path.isdir(boss_dir))
        for stem, (name, tier, archetype) in BOSS_PACK_DATA.items():
            self.assertTrue(re.search(r'[\u4e00-\u9fff]', name), (stem, name))
            self.assertIn(archetype, ('dragon', 'giant', 'demon', 'king', 'generic'))
            self.assertTrue(os.path.isfile(os.path.join(boss_dir, f'{stem}.png')), stem)
            self.assertIn(stem, ENEMY_CONFIG, stem)
            self.assertEqual(ENEMY_CONFIG[stem]['name'], name)
            self.assertEqual(get_boss_archetype(stem), archetype)
            self.assertEqual(get_boss_pack_archetype(stem), archetype)
        self.assertIsNone(build_boss_pack_config('not-a-boss'))

    def test_boss_folder_assets_are_boss_only(self):
        for stem in BOSS_PACK_DATA:
            self.assertTrue(any(k in stem.lower() for k in BOSS_KEYWORDS), stem)
            boss = get_boss_enemy(15, 'normal', image_name=stem)
            self.assertTrue(boss.is_boss)
            self.assertEqual(boss.boss_archetype, BOSS_PACK_DATA[stem][2])
        random.seed(321)
        for floor in (1, 6, 9, 15):
            for _ in range(60):
                enemy = get_random_enemy(floor, 'normal')
                self.assertFalse(any(k in enemy.image_name.lower() for k in BOSS_KEYWORDS),
                                 (floor, enemy.image_name))

    def test_boss_images_load_from_boss_subfolder(self):
        from resources import resource_manager
        for stem in ('20060220100228-17', '20060220100228-11',
                     '20060220101826-1', '20060220101826-2'):
            frame = resource_manager.get_enemy_frame(stem)
            self.assertIsNotNone(frame, stem)

    def test_converted_boss_image_is_png(self):
        boss_dir = os.path.join(PATHS['ENEMIES'], 'BOSS')
        self.assertTrue(os.path.isfile(os.path.join(boss_dir, '20060220101826-2.png')))
        self.assertIn('20060220101826-2', ENEMY_CONFIG)
        self.assertEqual(ENEMY_CONFIG['20060220101826-2']['name'], '紫渊古神')


if __name__ == '__main__':
    unittest.main()
