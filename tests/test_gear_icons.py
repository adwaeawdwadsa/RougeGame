"""护甲、头盔、护腿新素材图标测试：稀有度映射、生成器与旧存档迁移。"""

import os
import random
import unittest

from items import (ARMOR_RARITY_ICONS, HELMET_RARITY_ICONS, ITEMS,
                   LEGS_RARITY_ICONS, PROTECTED_UNIQUE_GEAR_ICONS,
                   SLOT_RARITY_ICONS, adapt_equipment_icon,
                   generate_boss_drop, generate_class_equipment,
                   generate_divine_armor, generate_starter_equipment,
                   get_slot_rarity_icon, is_legacy_gear_icon,
                   migrate_legacy_gear_icons, should_replace_legacy_gear_icon)


def _gear(slot, rarity='common', icon=None, locked=False, **extra):
    item = {
        'id': f'test_{slot}_{rarity}', 'name': '测试防具', 'type': 'equipment',
        'slot': slot, 'category': slot, 'rarity': rarity, 'stats': {},
        'icon': icon or get_slot_rarity_icon(slot, rarity), 'icon_type': 'image',
    }
    if locked:
        item['icon_locked'] = True
    item.update(extra)
    return item


class GearIconTests(unittest.TestCase):
    ITEM_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                            'assets', 'images', 'items')

    def test_new_gear_icons_exist_and_map_by_rarity(self):
        for slot, table in SLOT_RARITY_ICONS.items():
            for rarity in ('common', 'uncommon', 'rare', 'epic', 'legendary', 'divine'):
                icon = get_slot_rarity_icon(slot, rarity)
                self.assertTrue(icon, (slot, rarity))
                self.assertTrue(os.path.isfile(os.path.join(self.ITEM_DIR, icon)), icon)
            for rarity, expected in table.items():
                item = _gear(slot, rarity, icon='itembig_280201.png' if slot == 'armor'
                             else ('itembig_1001501011.png' if slot == 'helmet'
                                   else 'itembig_1001901013.png'))
                adapt_equipment_icon(item)
                self.assertEqual(item['icon'], expected, (slot, rarity))

    def test_generic_templates_no_longer_use_legacy_gear_icons(self):
        for item_id, item in ITEMS.items():
            slot = item.get('slot')
            if item.get('type') == 'equipment' and slot in SLOT_RARITY_ICONS:
                # 独特装备（龙鳞重甲、新下载独特装备等）允许保留专属图标，但不得残留旧版图标
                if item.get('icon_locked'):
                    if item.get('icon') in PROTECTED_UNIQUE_GEAR_ICONS:
                        continue
                    self.assertFalse(is_legacy_gear_icon(slot, item.get('icon')), item_id)
                    continue
                self.assertIn(item.get('icon'), set(SLOT_RARITY_ICONS[slot].values()), item_id)
        # 模板按稀有度覆盖新图标
        for idx, rarity in enumerate(('common', 'uncommon', 'rare', 'epic', 'legendary')):
            self.assertEqual(ITEMS[f'armor_{idx}']['icon'], ARMOR_RARITY_ICONS[rarity])
            self.assertEqual(ITEMS[f'helmet_{idx}']['icon'], HELMET_RARITY_ICONS[rarity])
            self.assertEqual(ITEMS[f'legs_{idx}']['icon'], LEGS_RARITY_ICONS[rarity])

    def test_generators_use_new_gear_icons(self):
        new_icons = {icon for table in SLOT_RARITY_ICONS.values() for icon in table.values()}
        starter_armor = [it for it in generate_starter_equipment('warrior') if it.get('slot') == 'armor'][0]
        self.assertEqual(starter_armor['icon'], ARMOR_RARITY_ICONS['common'])
        for _ in range(6):
            armor = generate_class_equipment('warrior', 8, rarity='rare', slot='armor')
            self.assertEqual(armor['icon'], ARMOR_RARITY_ICONS['rare'])
        for slot in ('armor', 'helmet', 'legs'):
            divine = generate_divine_armor(floor=10, slot=slot)
            self.assertEqual(divine['icon'], get_slot_rarity_icon(slot, 'divine'), slot)
        random.seed(3)
        for _ in range(15):
            for drop in generate_boss_drop(floor=8, player_class='warrior'):
                if drop.get('type') == 'equipment' and drop.get('slot') in SLOT_RARITY_ICONS:
                    self.assertEqual(drop['icon'],
                                     get_slot_rarity_icon(drop['slot'], drop['rarity']))
                    self.assertIn(drop['icon'], new_icons)

    def test_locked_unique_gear_icons_preserved(self):
        for item_id in ('helmet_sun', 'helmet_phantom', 'armor_dragon'):
            inst = ITEMS[item_id]
            before = inst['icon']
            adapt_equipment_icon(inst)
            self.assertEqual(inst['icon'], before, item_id)
            self.assertFalse(should_replace_legacy_gear_icon(inst), item_id)

    def test_legacy_gear_icon_migration(self):
        nested = {
            'inventory': [
                _gear('armor', 'rare', icon='itembig_280201.png'),
                _gear('helmet', 'epic', icon='6954-1.png'),
                _gear('legs', 'uncommon', icon='itembig_1001901013.png'),
            ],
            'equipped': {
                'helmet': _gear('helmet', 'legendary', icon='7440-1.png', locked=True),
                'armor': _gear('armor', 'legendary', icon='7826-1.png', locked=True),
            },
        }
        changed = migrate_legacy_gear_icons(nested)
        self.assertEqual(changed, 4)
        self.assertEqual(nested['inventory'][0]['icon'], ARMOR_RARITY_ICONS['rare'])
        self.assertEqual(nested['inventory'][1]['icon'], HELMET_RARITY_ICONS['epic'])
        self.assertEqual(nested['inventory'][2]['icon'], LEGS_RARITY_ICONS['uncommon'])
        self.assertEqual(nested['equipped']['helmet']['icon'], HELMET_RARITY_ICONS['legendary'])
        # 独特装备保留专属图标
        self.assertEqual(nested['equipped']['armor']['icon'], '7826-1.png')
        self.assertEqual(migrate_legacy_gear_icons(nested), 0)

    def test_legacy_detection(self):
        self.assertTrue(is_legacy_gear_icon('armor', 'itembig_280201.png'))
        self.assertTrue(is_legacy_gear_icon('legs', 'itembig_1001901013.png'))
        # 被误用为头盔的非头盔素材（红巾/金饰/胸甲）需要迁移
        for bad_helmet in ('6954-1.png', '7040-1.png', '7440-1.png'):
            self.assertTrue(is_legacy_gear_icon('helmet', bad_helmet), bad_helmet)
        # 10809-1 实为胸甲，旧存档中作为护腿使用时应迁移
        self.assertTrue(is_legacy_gear_icon('legs', '10809-1.png'))
        self.assertTrue(should_replace_legacy_gear_icon(_gear('legs', 'rare', icon='10809-1.png')))
        # 上一版图标重新启用，不再视为旧图标
        self.assertFalse(is_legacy_gear_icon('armor', '10001-1.png'))
        self.assertFalse(is_legacy_gear_icon('helmet', '6938-1.png'))
        self.assertFalse(is_legacy_gear_icon('legs', '11139-1.png'))
        self.assertFalse(is_legacy_gear_icon('armor', ARMOR_RARITY_ICONS['divine']))
        self.assertFalse(is_legacy_gear_icon('helmet', HELMET_RARITY_ICONS['legendary']))
        self.assertFalse(is_legacy_gear_icon('legs', LEGS_RARITY_ICONS['divine']))
        # 角盔系列是现行头盔素材，不能被当成旧图标迁移
        for current in HELMET_RARITY_ICONS.values():
            self.assertFalse(is_legacy_gear_icon('helmet', current), current)

    def test_previous_gen_gear_icons_are_preserved(self):
        nested = {
            'inventory': [
                _gear('armor', 'rare', icon='10005-1.png'),
                _gear('helmet', 'epic', icon='6938-1.png'),
                _gear('legs', 'uncommon', icon='10883-1.png'),
            ],
        }
        changed = migrate_legacy_gear_icons(nested)
        self.assertEqual(changed, 0)
        self.assertEqual(nested['inventory'][0]['icon'], '10005-1.png')
        self.assertEqual(nested['inventory'][1]['icon'], '6938-1.png')
        self.assertEqual(nested['inventory'][2]['icon'], '10883-1.png')


if __name__ == '__main__':
    unittest.main()
