"""匕首图标素材测试：稀有度映射、毒属性覆盖与旧存档迁移。"""

import os
import unittest

from items import (DAGGER_RARITY_ICONS, FIXED_EQUIPMENT_ICONS, ITEMS,
                   LEGACY_DAGGER_ICON, POISON_DAGGER_ICON,
                   adapt_equipment_icon, generate_class_equipment,
                   generate_starter_equipment, get_dagger_icon,
                   is_dagger_item, item_has_poison_element,
                   migrate_legacy_dagger_icons)


def _dagger(rarity='common', element_dmg=None, affixes=None, **extra):
    item = {
        'id': f'test_dagger_{rarity}', 'name': '测试匕首', 'type': 'equipment',
        'slot': 'weapon', 'category': 'weapon', 'weapon_subtype': 'dagger',
        'rarity': rarity, 'stats': {}, 'element_dmg': element_dmg or {},
    }
    if affixes:
        item['affixes'] = affixes
    item.update(extra)
    return item


class DaggerIconTests(unittest.TestCase):
    ITEM_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                            'assets', 'images', 'items')

    def test_all_dagger_icons_exist_and_legacy_icon_disabled(self):
        expected_icons = set(DAGGER_RARITY_ICONS.values()) | {POISON_DAGGER_ICON}
        self.assertNotIn(LEGACY_DAGGER_ICON, expected_icons)
        for icon in expected_icons:
            self.assertTrue(os.path.isfile(os.path.join(self.ITEM_DIR, icon)), icon)
        self.assertNotEqual(FIXED_EQUIPMENT_ICONS['weapon']['dagger'], LEGACY_DAGGER_ICON)
        for item_id, template in ITEMS.items():
            if is_dagger_item(template):
                self.assertNotEqual(template.get('icon'), LEGACY_DAGGER_ICON, item_id)
                self.assertIn(template.get('icon'), expected_icons, item_id)

    def test_dagger_rarity_mapping(self):
        for rarity, expected in DAGGER_RARITY_ICONS.items():
            item = _dagger(rarity)
            adapt_equipment_icon(item)
            self.assertEqual(item['icon'], expected, rarity)
            self.assertEqual(get_dagger_icon(item), expected, rarity)
        # 非毒匕首即使带其他元素，也按稀有度取图标
        fire = _dagger('epic', {'fire': 12})
        adapt_equipment_icon(fire)
        self.assertEqual(fire['icon'], '12009-1.png')

    def test_poison_dagger_uses_poison_icon(self):
        for rarity in ('common', 'uncommon', 'rare', 'epic', 'legendary', 'divine'):
            elem_item = _dagger(rarity, {'poison': 8})
            self.assertTrue(item_has_poison_element(elem_item))
            adapt_equipment_icon(elem_item)
            self.assertEqual(elem_item['icon'], POISON_DAGGER_ICON, rarity)
        # 毒属性词条（剧毒）同样视为含毒属性
        affix_item = _dagger('rare', affixes=[{
            'id': 'poison_dmg', 'name': '剧毒', 'type': 'element',
            'element': 'poison', 'value': 6,
        }])
        self.assertTrue(item_has_poison_element(affix_item))
        adapt_equipment_icon(affix_item)
        self.assertEqual(affix_item['icon'], POISON_DAGGER_ICON)
        # icon_locked 的 BOSS/特殊毒匕首也必须使用毒匕首图标
        locked_poison = _dagger('legendary', {'poison': 15}, icon_locked=True,
                                icon='12013-1.png')
        adapt_equipment_icon(locked_poison)
        self.assertEqual(locked_poison['icon'], POISON_DAGGER_ICON)

    def test_generated_daggers_use_new_icons(self):
        new_icons = set(DAGGER_RARITY_ICONS.values()) | {POISON_DAGGER_ICON}
        for cls in ('necromancer', 'assassin'):
            for item in generate_starter_equipment(cls):
                if is_dagger_item(item):
                    self.assertIn(item['icon'], new_icons, (cls, item['icon']))
            for _ in range(4):
                item = generate_class_equipment(cls, 8, rarity='rare', slot='weapon')
                self.assertIn(item['icon'], new_icons, (cls, item['icon']))
                if item_has_poison_element(item):
                    self.assertEqual(item['icon'], POISON_DAGGER_ICON, cls)

    def test_legacy_dagger_icon_migration(self):
        nested = {
            'inventory': [
                _dagger('rare', icon=LEGACY_DAGGER_ICON, icon_type='image'),
                _dagger('legendary', {'poison': 10}, icon=LEGACY_DAGGER_ICON,
                        icon_type='image'),
            ],
            'equipped': {
                'weapon': _dagger('common', icon=LEGACY_DAGGER_ICON, icon_type='image'),
            },
        }
        changed = migrate_legacy_dagger_icons(nested)
        self.assertEqual(changed, 3)
        icons = [nested['inventory'][0]['icon'], nested['inventory'][1]['icon'],
                 nested['equipped']['weapon']['icon']]
        self.assertEqual(icons, ['12005-1.png', POISON_DAGGER_ICON, '11983-1.png'])
        # 再次迁移应幂等
        self.assertEqual(migrate_legacy_dagger_icons(nested), 0)


if __name__ == '__main__':
    unittest.main()
