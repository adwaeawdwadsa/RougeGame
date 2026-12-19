# -*- coding: utf-8 -*-
import random
import unittest

from tests.helpers import make_game

from data.classes import CLASSES
from character import Player
from items import (_generate_equipment, create_item_instance, drop_random_item, equip_item,
                   generate_boss_drop, generate_class_equipment, generate_shop_inventory,
                   generate_starter_equipment, get_equip_allowed_classes, get_random_item_by_rarity,
                   get_random_item_id, is_item_usable_by_class, is_weapon_usable_by_class)
import room_system
import random_events


def make_weapon(subtype):
    return _generate_equipment(f't_{subtype}', 'weapon', 'icon', subtype=subtype)


class StarterEquipmentTests(unittest.TestCase):
    def test_every_class_gets_starter_weapon_and_armor(self):
        for idx, cls in enumerate(CLASSES.keys()):
            gs = make_game(idx, rebirth_count=2)
            equipped = gs.player.equipped_items
            self.assertIsNotNone(equipped.get('weapon'), cls)
            self.assertIsNotNone(equipped.get('armor'), cls)
            weapon = equipped['weapon']
            armor = equipped['armor']
            self.assertEqual(weapon['rarity'], 'common')
            self.assertEqual(armor['rarity'], 'common')
            names = [it['name'] for it in gs.player.inventory]
            self.assertTrue(any('治疗药水' in n for n in names), names)
            self.assertTrue(any('魔力药水' in n for n in names), names)

    def test_unknown_class_fallback(self):
        items = generate_starter_equipment('not_a_class')
        self.assertEqual(len(items), 2)


class ClassWeaponRestrictionTests(unittest.TestCase):
    def test_weapon_restrictions(self):
        # 剑：战士/刺客可用，法师/弓箭手不可用
        sword = make_weapon('sword')
        self.assertTrue(is_weapon_usable_by_class(sword, 'warrior'))
        self.assertTrue(is_weapon_usable_by_class(sword, 'assassin'))
        self.assertFalse(is_weapon_usable_by_class(sword, 'mage'))
        self.assertFalse(is_weapon_usable_by_class(sword, 'archer'))

        # 弓：仅弓箭手
        bow = make_weapon('bow')
        self.assertTrue(is_weapon_usable_by_class(bow, 'archer'))
        self.assertFalse(is_weapon_usable_by_class(bow, 'warrior'))

        # 法杖：法师/牧师/死灵法师
        staff = make_weapon('staff')
        for cls in ('mage', 'priest', 'necromancer'):
            self.assertTrue(is_weapon_usable_by_class(staff, cls), cls)
        for cls in ('warrior', 'archer', 'assassin'):
            self.assertFalse(is_weapon_usable_by_class(staff, cls), cls)

        # 匕首：刺客/死灵法师
        dagger = make_weapon('dagger')
        self.assertTrue(is_weapon_usable_by_class(dagger, 'assassin'))
        self.assertTrue(is_weapon_usable_by_class(dagger, 'necromancer'))
        self.assertFalse(is_weapon_usable_by_class(dagger, 'warrior'))

        # 斧：仅战士
        axe = make_weapon('axe')
        self.assertTrue(is_weapon_usable_by_class(axe, 'warrior'))
        self.assertFalse(is_weapon_usable_by_class(axe, 'assassin'))

    def test_armor_and_accessories_unrestricted(self):
        armor = _generate_equipment('t_armor', 'armor', 'icon', subtype='armor')
        self.assertEqual(get_equip_allowed_classes(armor), [])
        ring = _generate_equipment('t_ring', 'ring', 'icon', subtype='ring')
        self.assertEqual(get_equip_allowed_classes(ring), [])

    def test_tome_restriction(self):
        tome = {'name': '测试法典', 'type': 'equipment', 'category': 'tome', 'slot': 'weapon',
                'is_tome': True, 'stats': {}, 'rarity': 'rare', 'icon': 'tome'}
        for cls in ('mage', 'priest', 'necromancer'):
            self.assertTrue(is_weapon_usable_by_class(tome, cls), cls)
        for cls in ('warrior', 'archer', 'assassin'):
            self.assertFalse(is_weapon_usable_by_class(tome, cls), cls)

    def test_equip_item_rejects_wrong_weapon(self):
        mage = Player(char_class='mage')
        sword = make_weapon('sword')
        mage.inventory.append(sword)
        ok, msg = equip_item(mage, sword)
        self.assertFalse(ok)
        self.assertIn('仅限', msg)

        warrior = Player(char_class='warrior')
        warrior.inventory.append(sword)
        ok, msg = equip_item(warrior, sword)
        self.assertTrue(ok, msg)

    def test_assassin_class_equipment_exists(self):
        weapon = generate_class_equipment('assassin', floor=8, rarity='epic', slot='weapon')
        armor = generate_class_equipment('assassin', floor=8, rarity='epic', slot='armor')
        self.assertIsNotNone(weapon)
        self.assertIsNotNone(armor)
        self.assertIn('assassin', get_equip_allowed_classes(weapon))


class DropBiasTests(unittest.TestCase):
    def test_normal_drop_all_usable(self):
        for cls in CLASSES.keys():
            random.seed(2026)
            total = 0
            for _ in range(400):
                it = drop_random_item(floor=8, player_class=cls)
                if not it:
                    continue
                total += 1
                self.assertTrue(is_item_usable_by_class(it, cls),
                                (cls, it.get('name'), get_equip_allowed_classes(it)))
            self.assertGreater(total, 100, cls)

    def test_elite_drop_guaranteed_and_usable(self):
        for cls in CLASSES.keys():
            random.seed(314)
            for _ in range(60):
                it = drop_random_item(floor=15, player_class=cls, is_elite=True)
                self.assertIsNotNone(it, cls)
                self.assertTrue(is_item_usable_by_class(it, cls), (cls, it.get('name')))

    def test_get_random_item_by_rarity_strict_for_class(self):
        for cls in CLASSES.keys():
            random.seed(77)
            for rarity in ('common', 'uncommon', 'rare', 'epic', 'legendary'):
                for _ in range(40):
                    item_id = get_random_item_by_rarity(rarity, player_class=cls, class_bias=3.0)
                    self.assertIsNotNone(item_id, (cls, rarity))
                    it = create_item_instance(item_id)
                    self.assertTrue(is_item_usable_by_class(it, cls), (cls, rarity, it.get('name')))

    def test_boss_drop_all_usable_and_no_forbidden_tome(self):
        for cls in CLASSES.keys():
            random.seed(99)
            for _ in range(25):
                drops = generate_boss_drop(floor=8, player_class=cls)
                self.assertTrue(drops)
                for it in drops:
                    allowed = get_equip_allowed_classes(it)
                    self.assertTrue(not allowed or cls in allowed, (cls, it['name'], allowed))
                    if it.get('is_tome') or it.get('category') == 'tome':
                        self.assertIn(cls, ('mage', 'priest', 'necromancer'), (cls, it['name']))

    def test_room_and_event_equipment_rewards_usable(self):
        for idx, cls in enumerate(CLASSES.keys()):
            random.seed(555 + idx)
            for _ in range(30):
                gs = make_game(idx, rebirth_count=2)
                player = gs.player
                before = len(player.inventory)
                room_system.execute_room_effect('treasure', player, gs)
                random_events._effect_cursed_chest_open(player, gs)
                random_events._effect_treasure_map_search(player, gs)
                for it in player.inventory[before:]:
                    if it.get('type') == 'equipment':
                        self.assertTrue(is_item_usable_by_class(it, cls),
                                        (cls, it.get('name'), get_equip_allowed_classes(it)))

    def test_shop_and_crafting_respect_class(self):
        for cls in CLASSES.keys():
            random.seed(888)
            shop_items = generate_shop_inventory(floor=8, count=24, player_class=cls)
            self.assertTrue(shop_items, cls)
            for it in shop_items:
                if it.get('type') == 'equipment':
                    self.assertTrue(is_item_usable_by_class(it, cls),
                                    (cls, it.get('name'), get_equip_allowed_classes(it)))
                if it.get('is_tome') or it.get('category') == 'tome':
                    self.assertIn(cls, ('mage', 'priest', 'necromancer'), (cls, it.get('name')))
            for _ in range(40):
                item_id = get_random_item_id(
                    item_type='equipment', categories=['weapon'],
                    rarities=['common', 'uncommon', 'rare', 'epic'], player_class=cls)
                if item_id:
                    it = create_item_instance(item_id)
                    self.assertTrue(is_item_usable_by_class(it, cls), (cls, it.get('name')))


if __name__ == '__main__':
    unittest.main()
