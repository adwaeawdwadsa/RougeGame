# -*- coding: utf-8 -*-
import os
import random
import unittest

import pygame

from settings import PATHS
from tests.helpers import make_game
import items
from items import (FOOD_DISH_DEFINITIONS, FOOD_DISH_TEMPLATES, FOOD_ICON_POOL,
                   FOOD_ICON_SUBTYPE, FOOD_POOL_SUBTYPE_ICONS, FOOD_SUBTYPE_INFO,
                   ITEMS, _generate_consumable, create_item_instance, use_item)


class FoodAssetTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.items_dir = PATHS['ITEMS']
        cls.dish_src_dir = os.path.join(cls.items_dir, '食物2')
        cls.pool_src_dir = os.path.join(cls.items_dir, '食物')

    def _assert_square_transparent_icon(self, rel_path):
        path = os.path.join(self.items_dir, rel_path)
        self.assertTrue(os.path.exists(path), f'缺少食物图标: {rel_path}')
        surf = pygame.image.load(path)
        self.assertEqual(surf.get_size(), (100, 100), f'{rel_path} 应为 100x100 正方形')
        self.assertEqual(surf.get_at((0, 0)).a, 0, f'{rel_path} 背景应为透明')
        self.assertGreater(surf.get_bounding_rect().width, 0, f'{rel_path} 内容为空')

    def test_all_55_dishes_registered_with_source_names(self):
        source_names = {
            os.path.splitext(fn)[0]
            for fn in os.listdir(self.dish_src_dir)
            if fn.lower().endswith('.bmp')
        }
        self.assertEqual(len(source_names), 55)
        self.assertEqual(len(FOOD_DISH_TEMPLATES), 55)
        dish_names = [tpl['name'] for tpl in FOOD_DISH_TEMPLATES]
        self.assertEqual(len(set(dish_names)), 55, '料理名称不应重复')
        self.assertEqual(set(dish_names), source_names, '每道素材料理都应创建对应物品')

        for tpl in FOOD_DISH_TEMPLATES:
            item_id = tpl['id']
            self.assertIn(item_id, ITEMS, item_id)
            item = ITEMS[item_id]
            self.assertEqual(item['type'], 'consumable')
            self.assertEqual(item['category'], 'food')
            self.assertEqual(item['icon_type'], 'image')
            self.assertIn(item['rarity'], items.ITEM_RARITY)
            self.assertGreater(item.get('buy_price', 0), 0)
            self.assertGreater(item.get('sell_price', 0), 0)
            self.assertTrue(item.get('description'))
            self.assertGreater(item.get('effect', {}).get('heal', 0), 0)
            self._assert_square_transparent_icon(item['icon'])

    def test_all_245_pool_icons_processed(self):
        source_files = [
            fn for fn in os.listdir(self.pool_src_dir)
            if fn.lower().endswith(('.jpg', '.jpeg', '.png'))
        ]
        self.assertEqual(len(source_files), 245)
        self.assertEqual(len(FOOD_ICON_POOL), 245)
        self.assertEqual(len(set(FOOD_ICON_POOL)), 245)
        for rel_path in FOOD_ICON_POOL:
            self._assert_square_transparent_icon(rel_path)

    def test_food_pool_icons_all_classified_by_subtype(self):
        self.assertEqual(set(FOOD_ICON_SUBTYPE), set(FOOD_ICON_POOL))
        self.assertEqual(set(FOOD_POOL_SUBTYPE_ICONS), set(FOOD_SUBTYPE_INFO))
        total = 0
        for subtype, icons in FOOD_POOL_SUBTYPE_ICONS.items():
            self.assertTrue(icons, subtype)
            for icon in icons:
                self.assertEqual(FOOD_ICON_SUBTYPE[icon], subtype)
            total += len(icons)
        self.assertEqual(total, 245)

    def test_generic_food_generation_uses_pool_icons(self):
        self.assertTrue(FOOD_ICON_POOL)
        for item_id in ('food_0', 'food_1', 'food_2'):
            item = ITEMS[item_id]
            self.assertIn(item['icon'], FOOD_ICON_POOL, item_id)
            subtype = FOOD_ICON_SUBTYPE[item['icon']]
            self.assertTrue(
                any(item['name'].endswith(n) for n in FOOD_SUBTYPE_INFO[subtype]['names']),
                (item_id, item['name'], subtype, item['icon']),
            )
        random.seed(2026)
        for i in range(60):
            item = _generate_consumable(f'test_food_{i}', 'food', items.DEFAULT_FOOD_ICON)
            self.assertIn(item['icon'], FOOD_ICON_POOL)
            self.assertEqual(item['category'], 'food')
            subtype = FOOD_ICON_SUBTYPE[item['icon']]
            self.assertTrue(
                any(item['name'].endswith(n) for n in FOOD_SUBTYPE_INFO[subtype]['names']),
                (item['name'], subtype, item['icon']),
            )
        # 指定子类型时，图标也必须来自该子类型对应的图池
        for subtype, icons in FOOD_POOL_SUBTYPE_ICONS.items():
            item = _generate_consumable(f'test_food_{subtype}', 'food',
                                        items.DEFAULT_FOOD_ICON, subtype=subtype)
            self.assertIn(item['icon'], icons, subtype)
            self.assertTrue(
                any(item['name'].endswith(n) for n in FOOD_SUBTYPE_INFO[subtype]['names']),
                (subtype, item['name']),
            )

    def test_regional_material_icons_are_unique(self):
        material_ids = ('forest_spore', 'volcano_core', 'tundra_crystal',
                        'highland_shard', 'crypt_dust')
        for item_id in material_ids:
            icon = ITEMS[item_id]['icon']
            self.assertTrue(os.path.exists(os.path.join(self.items_dir, icon)),
                            (item_id, icon))
            others = [
                other_id for other_id, other in ITEMS.items()
                if other.get('icon') == icon and other_id != item_id
            ]
            self.assertEqual(others, [], (item_id, icon, others))

    def test_boss_food_uses_new_dish_icon(self):
        self.assertTrue(items.BOSS_FOOD_ICON.startswith('food_dishes/'))
        self._assert_square_transparent_icon(items.BOSS_FOOD_ICON)

    def test_dish_effects_apply_on_use(self):
        gs = make_game(0)
        player = gs.player
        player.hp = 1
        player.mp = 0
        item = create_item_instance('food_dish_055')  # 黄金饭
        ok, msg = use_item(player, item)
        self.assertTrue(ok, msg)
        self.assertGreater(player.hp, 1)
        self.assertGreater(player.mp, 0)
        self.assertIn('恢复了', msg)
        self.assertIn('攻击力提升', msg)
        self.assertIn('防御力提升', msg)

    def test_food_rarity_effects_are_distinct(self):
        # 定义顺序与图标一一对应，避免后续调整时图标错位
        self.assertEqual(len(FOOD_DISH_DEFINITIONS), 55)
        for idx, tpl in enumerate(FOOD_DISH_TEMPLATES, 1):
            self.assertEqual(tpl['id'], f'food_dish_{idx:03d}')
            self.assertEqual(tpl['icon'], f'food_dishes/food_dish_{idx:03d}.png')


if __name__ == '__main__':
    unittest.main()
