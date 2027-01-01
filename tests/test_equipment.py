# -*- coding: utf-8 -*-
import os
import random
import unittest
from unittest.mock import patch

from tests.helpers import make_game

from data.classes import CLASSES
from character import Player
from crafting import (CRAFTING_RECIPES, can_craft, execute_craft, get_scaled_cost,
                      count_item_in_inventory, get_recipes_by_category)
from items import (_generate_equipment, create_item_instance, drop_random_item, equip_item,
                   generate_boss_drop, generate_class_equipment, generate_shop_inventory,
                   generate_starter_equipment, get_equip_allowed_classes, get_random_item_by_rarity,
                   get_random_item_id, is_item_usable_by_class, is_weapon_usable_by_class,
                   ITEMS, use_item, ACCESSORY_ADJECTIVES, adapt_equipment_icon,
                   CLASS_EQUIPMENT_CONFIG, ITEM_RARITY, EQUIP_RARITY_PRICE_MULT,
                   get_accessory_icon_kind, normalize_equipment_slot, resolve_equipment_slot,
                   RING_ICON_ASSETS, NECKLACE_ICON_ASSETS,
                   CLASS_DIVINE_SETS, generate_divine_weapon,
                   generate_divine_armor, generate_divine_accessory,
                   get_divine_blueprint_drop_chance, get_dismantle_essence,
                   dismantle_item, get_slot_rarity_icon, ARMOR_RARITY_ICONS,
                   HELMET_RARITY_ICONS, LEGS_RARITY_ICONS, _BOOTS_ICON_POOL)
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

        # 星锤（原斧类）：仅战士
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


class NewItemAssetTests(unittest.TestCase):
    NEW_ICONS = [
        'itembig_1001101003.png', 'itembig_1001101004.png', 'itembig_1001101005.png',
        'itembig_1001101006.png', 'itembig_1001101008.png', 'itembig_1001101009.png',
        'itembig_1001501001.png', 'itembig_1001503001.png', 'itembig_1001505001.png',
        'itembig_1001501011.png', 'itembig_1001503013.png',
        'itembig_1001501013.png', 'itembig_1001503011.png', '7142-1.png', '7178-1.png',
        '7486-1.png', '7488-1.png', '13057-1.png', '7619-1.png', '7645-1.png',
        '10823-1.png', '10833-1.png', '10837-1.png', '10911-1.png', '11133-1.png',
        '11091-1.png', '10873-1.png', 'equip_106106.png', 'equip_110106.png',
        'itembig_1003000014.png', 'itembig_1009600002.png',
        '10644-1.png', 'itembig_1012300010.png', 'itembig_1012300103.png',
        'itembig_1012300203.png', 'itembig_1012300303.png',
    ]
    NEW_IDS = [
        'necklace_flame', 'necklace_moon', 'necklace_venom', 'necklace_holy',
        'necklace_wind', 'necklace_pearl', 'ring_jade', 'helmet_ember',
        'helmet_crimson', 'helmet_frost', 'helmet_plume', 'helmet_star',
        'helmet_shadow', 'helmet_amethyst', 'helmet_sun', 'chest_dragon',
        'crystal_exp', 'crystal_mana', 'crystal_power', 'crystal_guard',
    ]

    def test_new_assets_registered_as_items(self):
        for item_id in self.NEW_IDS:
            self.assertIn(item_id, ITEMS, item_id)
        icons = {item.get('icon') for item in ITEMS.values()}
        for icon in self.NEW_ICONS:
            self.assertIn(icon, icons, icon)

    def test_new_equipment_naming_and_slots(self):
        for item_id in self.NEW_IDS:
            item = ITEMS[item_id]
            if item['type'] != 'equipment':
                continue
            self.assertEqual(item.get('icon_type'), 'image')
            slot = item['slot']
            self.assertIn(slot, ('helmet', 'ring', 'necklace'))
            self.assertEqual(item['category'], slot)
            if slot in ('ring', 'necklace'):
                suffix = '戒指' if slot == 'ring' else '项链'
                self.assertTrue(item['name'].endswith(suffix), item['name'])
                adj = item['name'][:-len(suffix)]
                all_adjs = [a for pool in ACCESSORY_ADJECTIVES.values() for a in pool]
                self.assertIn(adj, all_adjs, item['name'])
            inst = create_item_instance(item_id)
            self.assertEqual(inst['slot'], slot)
            self.assertTrue(inst.get('buy_price', 0) > 0)
            self.assertTrue(inst.get('sell_price', 0) > 0)

    def test_new_equipment_can_equip(self):
        gs = make_game(0)
        player = gs.player
        for item_id, slot in (('helmet_sun', 'helmet'), ('ring_jade', 'ring'),
                              ('necklace_flame', 'necklace')):
            item = create_item_instance(item_id)
            player.inventory.append(item)
            ok, msg = equip_item(player, item)
            self.assertTrue(ok, msg)
            self.assertEqual(player.equipped_items.get(slot), item)
        self.assertGreaterEqual(player.get_talent_stat('crit_damage'), 20)
        self.assertGreaterEqual(player.get_talent_stat('lifesteal'), 3)

    def test_new_consumables_usable(self):
        gs = make_game(0)
        player = gs.player
        gold_before = player.gold
        exp_before = player.exp
        ok, msg = use_item(player, create_item_instance('chest_dragon'))
        self.assertTrue(ok, msg)
        self.assertGreater(player.gold, gold_before)
        self.assertGreaterEqual(player.exp, exp_before + 40)

        ok, msg = use_item(player, create_item_instance('crystal_mana'))
        self.assertTrue(ok, msg)
        self.assertIn('MP', msg)

        ok, msg = use_item(player, create_item_instance('crystal_power'))
        self.assertTrue(ok, msg)
        self.assertTrue(player.has_status('atk_up'))

        ok, msg = use_item(player, create_item_instance('crystal_guard'))
        self.assertTrue(ok, msg)
        self.assertTrue(player.has_status('def_up'))

        ok, msg = use_item(player, create_item_instance('crystal_exp'))
        self.assertTrue(ok, msg)
        self.assertIn('经验', msg)

        from ui.inventory_ui import format_consumable_effect_lines
        for item_id in ('chest_dragon', 'crystal_exp', 'crystal_mana', 'crystal_power', 'crystal_guard'):
            lines = format_consumable_effect_lines(ITEMS[item_id]['effect'])
            self.assertTrue(lines, item_id)

    def test_new_consumables_in_shop_pool(self):
        self.assertEqual(
            get_random_item_id(item_type='consumable', categories=['chest']),
            'chest_dragon')
        crystal_ids = ('crystal_exp', 'crystal_mana', 'crystal_power', 'crystal_guard',
                       'orb_mana', 'orb_guard', 'orb_power', 'orb_shadow', 'blood_essence')
        for _ in range(30):
            item_id = get_random_item_id(item_type='consumable', categories=['crystal'])
            self.assertIn(item_id, crystal_ids)
        self.assertEqual(get_random_item_id(item_type='consumable', categories=['scroll']), 'scroll_insight')
        self.assertEqual(get_random_item_id(item_type='consumable', categories=['relic']), 'totem_dragon')
        random.seed(2026)
        shop = generate_shop_inventory(floor=8, count=60, category_filter='consumable')
        self.assertTrue(shop)
        for item in shop:
            self.assertIn(item.get('category'),
                          ('potion', 'food', 'book', 'crystal', 'scroll', 'relic', 'chest', 'gold', 'coins'))

    def test_additional_special_items_registered_and_usable(self):
        item_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                                'assets', 'images', 'items')
        special_ids = [
            'weapon_crystal_sword', 'weapon_flame_sword', 'weapon_gold_staff', 'weapon_thorn_bow',
            'armor_dragon', 'helmet_phantom', 'boots_traveler', 'ring_dragon', 'necklace_glow',
            'potion_arcane', 'potion_blood', 'scroll_insight', 'totem_dragon',
            'orb_mana', 'orb_guard', 'orb_power', 'orb_shadow', 'blood_essence',
        ]
        for item_id in special_ids:
            self.assertIn(item_id, ITEMS, item_id)
            self.assertTrue(os.path.exists(os.path.join(item_dir, ITEMS[item_id]['icon'])),
                            ITEMS[item_id]['icon'])

        self.assertTrue(is_weapon_usable_by_class(ITEMS['weapon_crystal_sword'], 'warrior'))
        self.assertFalse(is_weapon_usable_by_class(ITEMS['weapon_crystal_sword'], 'mage'))
        self.assertTrue(is_weapon_usable_by_class(ITEMS['weapon_thorn_bow'], 'archer'))
        self.assertFalse(is_weapon_usable_by_class(ITEMS['weapon_thorn_bow'], 'warrior'))
        self.assertTrue(is_weapon_usable_by_class(ITEMS['weapon_gold_staff'], 'mage'))
        self.assertFalse(is_weapon_usable_by_class(ITEMS['weapon_gold_staff'], 'warrior'))

        gs = make_game(0)
        player = gs.player
        for item_id, slot in (('weapon_crystal_sword', 'weapon'), ('armor_dragon', 'armor'),
                              ('helmet_phantom', 'helmet'), ('boots_traveler', 'boots'),
                              ('ring_dragon', 'ring'), ('necklace_glow', 'necklace')):
            item = create_item_instance(item_id)
            player.inventory.append(item)
            ok, msg = equip_item(player, item)
            self.assertTrue(ok, (item_id, msg))
            self.assertEqual(player.equipped_items.get(slot), item)

        gs2 = make_game(0)
        for item_id in ('potion_arcane', 'potion_blood', 'scroll_insight', 'totem_dragon',
                        'orb_mana', 'orb_guard', 'orb_power', 'orb_shadow', 'blood_essence'):
            ok, msg = use_item(gs2.player, create_item_instance(item_id))
            self.assertTrue(ok, (item_id, msg))


class EquipmentIconAdaptationTests(unittest.TestCase):
    ITEM_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                            'assets', 'images', 'items')

    def _make(self, slot, rarity, element=None, subtype=None):
        item = {
            'id': f"demo_{slot}_{rarity}_{element}_{subtype}", 'type': 'equipment',
            'slot': slot, 'category': slot, 'rarity': rarity, 'stats': {},
            'element_dmg': {element: 10} if element else {},
        }
        if slot == 'weapon':
            item['weapon_subtype'] = subtype
        return item

    def test_adaptation_uses_existing_asset_files(self):
        cases = [
            ('helmet', 'common', None, None), ('helmet', 'legendary', None, None),
            ('boots', 'rare', None, None), ('armor', 'common', None, None),
            ('armor', 'legendary', None, None), ('ring', 'rare', None, None),
            ('necklace', 'rare', None, None), ('weapon', 'common', None, 'sword'),
            ('weapon', 'rare', None, 'staff'), ('weapon', 'epic', None, 'bow'),
            ('weapon', 'epic', None, 'mace'),
        ]
        for slot, rarity, elem, subtype in cases:
            item = self._make(slot, rarity, elem, subtype)
            adapt_equipment_icon(item)
            self.assertTrue(item.get('icon'), (slot, rarity, elem, subtype))
            self.assertTrue(os.path.exists(os.path.join(self.ITEM_DIR, item['icon'])),
                            (slot, item['icon']))

        # 元素与稀有度影响图标选择
        ring_fire = self._make('ring', 'epic', 'fire')
        adapt_equipment_icon(ring_fire)
        self.assertEqual(ring_fire['icon'], '火焰戒指.png')
        necklace_ice = self._make('necklace', 'epic', 'ice')
        adapt_equipment_icon(necklace_ice)
        self.assertEqual(necklace_ice['icon'], '冰属性项链.png')
        sword_fire = self._make('weapon', 'epic', 'fire', 'sword')
        adapt_equipment_icon(sword_fire)
        self.assertEqual(sword_fire['icon'], '12671-1.png')
        sword_ice = self._make('weapon', 'epic', 'ice', 'sword')
        adapt_equipment_icon(sword_ice)
        self.assertEqual(sword_ice['icon'], '12322-1.png')
        staff_ice = self._make('weapon', 'rare', 'ice', 'staff')
        adapt_equipment_icon(staff_ice)
        self.assertEqual(staff_ice['icon'], 'itembig_1000103004.png')
        boots = self._make('boots', 'rare')
        adapt_equipment_icon(boots)
        self.assertIn(boots['icon'], _BOOTS_ICON_POOL)
        for rarity, expected in HELMET_RARITY_ICONS.items():
            helmet = self._make('helmet', rarity, 'fire')
            adapt_equipment_icon(helmet)
            self.assertEqual(helmet['icon'], expected, rarity)

    def test_adaptation_preserves_locked_icons_and_diversifies_templates(self):
        for item_id in ('ring_jade', 'helmet_sun', 'necklace_flame', 'weapon_flame_sword',
                        'ring_dragon', 'helmet_phantom'):
            inst = create_item_instance(item_id)
            self.assertEqual(inst['icon'], ITEMS[item_id]['icon'], item_id)
            self.assertTrue(inst.get('icon_locked'))
        helm_icons = {ITEMS[f'helmet_{i}']['icon'] for i in range(6)}
        self.assertGreaterEqual(len(helm_icons), 2)
        boots_icons = {ITEMS[f'boots_{i}']['icon'] for i in range(6)}
        self.assertGreaterEqual(len(boots_icons), 2)
        ring_icons = {ITEMS[k]['icon'] for k in ('acc_ring', 'acc_ring_1', 'acc_ring_2', 'acc_ring_3', 'acc_ring_4')}
        self.assertGreaterEqual(len(ring_icons), 2)
        random.seed(1)
        for _ in range(12):
            for drop in generate_boss_drop(floor=5, player_class='warrior'):
                if drop.get('type') == 'equipment' and drop.get('slot') == 'helmet':
                    self.assertEqual(drop['icon'], get_slot_rarity_icon('helmet', drop['rarity']))


class DivineForgeTests(unittest.TestCase):
    ITEM_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                            'assets', 'images', 'items')

    def test_divine_rarity_and_blueprint_item(self):
        self.assertEqual(ITEM_RARITY['divine']['name'], '神品')
        r, g, b = ITEM_RARITY['divine']['color']
        self.assertGreater(r, g)
        self.assertGreater(r, b)
        self.assertIn('divine', EQUIP_RARITY_PRICE_MULT)
        bp = ITEMS['blueprint_divine_weapon']
        self.assertEqual(bp['name'], '神品锻造图纸')
        self.assertEqual(bp['icon'], 'itembig_1003000031.png')
        self.assertEqual(bp['category'], 'blueprint')
        self.assertEqual(bp['rarity'], 'divine')
        self.assertTrue(os.path.exists(os.path.join(self.ITEM_DIR, bp['icon'])))
        p = Player('测试', 'warrior')
        ok, msg = use_item(p, create_item_instance('blueprint_divine_weapon'))
        self.assertFalse(ok)
        self.assertIn('锻造', msg)
        # 神品不会通过普通随机掉落产生
        self.assertEqual(ITEM_RARITY['divine']['drop_rate'], 0.0)

    def test_boss_drops_divine_blueprint(self):
        # 6层前BOSS不掉图纸, 中高层概率提升但有上限
        self.assertEqual(get_divine_blueprint_drop_chance(1), 0.0)
        self.assertEqual(get_divine_blueprint_drop_chance(5), 0.0)
        self.assertGreater(get_divine_blueprint_drop_chance(10), 0.0)
        self.assertLess(get_divine_blueprint_drop_chance(10), 0.2)
        self.assertLessEqual(get_divine_blueprint_drop_chance(80), 0.30)
        # BOSS精魄掉落概率始终高于神品锻造图纸
        from items import get_boss_essence_drop_chance
        for floor in (1, 5, 6, 10, 15, 20, 30, 80):
            self.assertGreater(get_boss_essence_drop_chance(floor),
                               get_divine_blueprint_drop_chance(floor), floor)
        with patch('items.random.random', return_value=0.0):
            for floor in (1, 5):
                drops = generate_boss_drop(floor=floor, player_class='warrior')
                self.assertFalse(any(it.get('id') == 'blueprint_divine_weapon' for it in drops))
        random.seed(2026)
        found = 0
        for floor in (6, 10, 15):
            for _ in range(80):
                for it in generate_boss_drop(floor=floor, player_class='warrior'):
                    if it.get('id') == 'blueprint_divine_weapon':
                        found += 1
                        self.assertEqual(it['icon'], 'itembig_1003000031.png')
        self.assertGreater(found, 0)

    def test_forge_divine_weapon_for_each_class(self):
        recipe = next(r for r in CRAFTING_RECIPES if r['id'] == 'forge_divine_weapon')
        self.assertEqual(recipe['materials'].get('blueprint_divine_weapon'), 1)
        need_essence = recipe['materials'].get('forge_essence', 0)
        self.assertGreaterEqual(need_essence, 20)
        # 神品锻造需要额外的地区材料（至少来自3个不同地区）
        region_mats = {m: q for m, q in recipe['materials'].items()
                       if m not in ('blueprint_divine_weapon', 'forge_essence')}
        self.assertGreaterEqual(len(region_mats), 3)
        for idx, cls in enumerate(CLASSES.keys()):
            gs = make_game(idx, rebirth_count=2)
            player = gs.player
            gs.dungeon_floor = 8
            player.gold = 5000

            # 没有图纸与精粹不能锻造，也不扣金币
            ok, msg = can_craft(recipe, player, 8)
            self.assertFalse(ok)
            self.assertIn('缺少材料', msg)
            gold_before = player.gold
            ok, msg, _ = execute_craft(recipe, player, gs)
            self.assertFalse(ok)
            self.assertEqual(player.gold, gold_before)

            # 仅有图纸与精粹但缺少地区材料时也不能锻造
            player.inventory.append(create_item_instance('blueprint_divine_weapon'))
            player.inventory.append(create_item_instance('forge_essence', quantity=need_essence))
            ok, msg = can_craft(recipe, player, 8)
            self.assertFalse(ok)
            self.assertIn('缺少材料', msg)

            # 补齐地区材料后可以打造本职业毕业神装武器
            for mat_id, qty in region_mats.items():
                player.inventory.append(create_item_instance(mat_id, quantity=qty))
            ok, msg = can_craft(recipe, player, 8)
            self.assertTrue(ok, msg)
            cost = get_scaled_cost(recipe, 8)
            ok, msg, _ = execute_craft(recipe, player, gs)
            self.assertTrue(ok, msg)
            self.assertEqual(player.gold, gold_before - cost)
            self.assertEqual(count_item_in_inventory(player, 'blueprint_divine_weapon'), 0)
            self.assertEqual(count_item_in_inventory(player, 'forge_essence'), 0)
            for mat_id in region_mats:
                self.assertEqual(count_item_in_inventory(player, mat_id), 0, mat_id)
            divine_items = [it for it in player.inventory
                            if it.get('type') == 'equipment' and it.get('rarity') == 'divine']
            self.assertEqual(len(divine_items), 1, cls)
            weapon = divine_items[0]
            # 毕业神装：职业专属命名 + 职业套装归属 + 仅本职业可穿戴
            self.assertEqual(weapon.get('set_id'), f'divine_{cls}')
            self.assertEqual(weapon.get('required_class'), cls)
            self.assertEqual(weapon['name'], CLASS_DIVINE_SETS[cls]['pieces']['weapon'][0])
            self.assertEqual(weapon['slot'], 'weapon')
            self.assertTrue(is_weapon_usable_by_class(weapon, cls))
            self.assertGreater(weapon['stats'].get('attack', 0), 100)
            self.assertTrue(weapon.get('element_dmg'))
            # 毕业神装武器附带3种元素伤害
            self.assertEqual(len(weapon['element_dmg']), 3)
            self.assertIn('神品', weapon['description'])
            self.assertGreaterEqual(len(weapon.get('affixes', [])), 1)
            self.assertTrue(os.path.exists(os.path.join(self.ITEM_DIR, weapon['icon'])),
                            weapon['icon'])

    def test_class_divine_weapon_is_class_locked(self):
        # 每个职业的毕业神装武器固定为本职业专属武器, 且其他职业无法穿戴
        random.seed(20261219)
        for cls in CLASS_DIVINE_SETS:
            expected_subtype = CLASS_DIVINE_SETS[cls]['weapon_subtype']
            for _ in range(10):
                weapon = generate_divine_weapon(cls, 5)
                self.assertEqual(weapon['rarity'], 'divine')
                self.assertEqual(weapon['set_id'], f'divine_{cls}')
                self.assertEqual(weapon['required_class'], cls)
                self.assertEqual(weapon.get('weapon_subtype'), expected_subtype)
                self.assertTrue(is_weapon_usable_by_class(weapon, cls), cls)
                for other in CLASSES:
                    if other != cls:
                        self.assertFalse(is_weapon_usable_by_class(weapon, other), (cls, other))

    def test_boss_drops_essence_material(self):
        essence = ITEMS['boss_essence']
        self.assertEqual(essence['name'], 'BOSS精魄')
        self.assertEqual(essence['type'], 'material')
        self.assertEqual(essence['rarity'], 'legendary')
        self.assertTrue(os.path.exists(os.path.join(self.ITEM_DIR, essence['icon'])))
        for floor, expected_qty in ((5, 1), (12, 2), (22, 3)):
            drops = generate_boss_drop(floor=floor, player_class='warrior')
            found = [it for it in drops if it.get('id') == 'boss_essence']
            self.assertEqual(len(found), 1, floor)
            self.assertEqual(found[0].get('quantity'), expected_qty, floor)
        # BOSS精魄不会混入普通掉落/商店池
        random.seed(2026)
        for rarity in ('rare', 'epic', 'legendary'):
            for _ in range(30):
                self.assertNotEqual(get_random_item_by_rarity(rarity), 'boss_essence')
        shop = generate_shop_inventory(floor=12, count=40, player_class='warrior')
        self.assertFalse(any(it.get('id') == 'boss_essence' for it in shop))

    def test_forge_boss_equipment_recipes(self):
        recipes = {r['id']: r for r in CRAFTING_RECIPES if r['id'].startswith('forge_boss_')}
        self.assertEqual(set(recipes), {'forge_boss_weapon', 'forge_boss_armor',
                                        'forge_boss_accessory'})
        for recipe in recipes.values():
            self.assertEqual(recipe['category'], 'forge')
            self.assertEqual(recipe['materials'].get('boss_essence'), 2)

        random.seed(20261230)
        for idx, cls in enumerate(CLASSES.keys()):
            for rid, slot_kind in (('forge_boss_weapon', 'weapon'),
                                   ('forge_boss_armor', 'armor'),
                                   ('forge_boss_accessory', 'accessory')):
                recipe = recipes[rid]
                gs = make_game(idx, rebirth_count=2)
                player = gs.player
                gs.dungeon_floor = 8
                player.gold = 5000

                # 精魄不足时不能锻造且不扣金币
                ok, msg = can_craft(recipe, player, 8)
                self.assertFalse(ok)
                self.assertIn('缺少材料', msg)
                gold_before = player.gold
                ok, msg, _ = execute_craft(recipe, player, gs)
                self.assertFalse(ok)
                self.assertEqual(player.gold, gold_before)

                # 持有 2 个BOSS精魄后可打造对应传说装备/饰品
                player.inventory.append(create_item_instance('boss_essence', quantity=2))
                ok, msg = can_craft(recipe, player, 8)
                self.assertTrue(ok, (cls, rid, msg))
                cost = get_scaled_cost(recipe, 8)
                ok, msg, _ = execute_craft(recipe, player, gs)
                self.assertTrue(ok, (cls, rid, msg))
                self.assertEqual(player.gold, gold_before - cost)
                self.assertEqual(count_item_in_inventory(player, 'boss_essence'), 0)
                crafted = [it for it in player.inventory
                           if it.get('boss_forged') and it.get('type') == 'equipment']
                self.assertEqual(len(crafted), 1, (cls, rid))
                item = crafted[0]
                self.assertEqual(item['rarity'], 'legendary')
                self.assertIn('BOSS锻造', item['description'])
                self.assertTrue(is_item_usable_by_class(item, cls), (cls, rid, item.get('name')))
                if slot_kind == 'weapon':
                    self.assertEqual(item.get('slot'), 'weapon')
                elif slot_kind == 'armor':
                    self.assertIn(item.get('slot'), ('armor', 'helmet', 'legs', 'boots'))
                else:
                    self.assertIn(item.get('slot'), ('ring', 'necklace'))
                    self.assertEqual(get_accessory_icon_kind(item.get('icon')), item.get('slot'))

    def test_craft_divine_blueprint_with_essence(self):
        recipe = next(r for r in CRAFTING_RECIPES if r['id'] == 'craft_divine_blueprint')
        self.assertEqual(recipe['category'], 'material')
        self.assertEqual(recipe['materials'].get('forge_essence'), 60)
        self.assertEqual(recipe['result_item_id'], 'blueprint_divine_weapon')
        self.assertIn(recipe, get_recipes_by_category('material'))

        gs = make_game(0, rebirth_count=2)
        player = gs.player
        gs.dungeon_floor = 8
        player.gold = 3000

        # 精粹不足时无法合成，且不扣金币
        player.inventory.append(create_item_instance('forge_essence', quantity=59))
        ok, msg = can_craft(recipe, player, 8)
        self.assertFalse(ok)
        self.assertIn('缺少材料', msg)
        gold_before = player.gold
        ok, msg, _ = execute_craft(recipe, player, gs)
        self.assertFalse(ok)
        self.assertEqual(player.gold, gold_before)
        self.assertEqual(count_item_in_inventory(player, 'forge_essence'), 59)
        self.assertEqual(count_item_in_inventory(player, 'blueprint_divine_weapon'), 0)

        # 补足精粹后可合成图纸，并按层数扣除金币与材料
        player.inventory.append(create_item_instance('forge_essence', quantity=1))
        ok, msg = can_craft(recipe, player, 8)
        self.assertTrue(ok, msg)
        cost = get_scaled_cost(recipe, 8)
        ok, msg, _ = execute_craft(recipe, player, gs)
        self.assertTrue(ok, msg)
        self.assertEqual(player.gold, gold_before - cost)
        self.assertEqual(count_item_in_inventory(player, 'forge_essence'), 0)
        self.assertEqual(count_item_in_inventory(player, 'blueprint_divine_weapon'), 1)

        # 再次合成应叠加到同一图纸条目
        player.inventory.append(create_item_instance('forge_essence', quantity=60))
        ok, msg, _ = execute_craft(recipe, player, gs)
        self.assertTrue(ok, msg)
        self.assertEqual(count_item_in_inventory(player, 'blueprint_divine_weapon'), 2)
        bp_entries = [it for it in player.inventory if it.get('id') == 'blueprint_divine_weapon']
        self.assertEqual(len(bp_entries), 1)
        self.assertEqual(bp_entries[0]['quantity'], 2)

    def test_forge_divine_armor_and_accessory(self):
        random.seed(20261219)
        for rid, expected_slots in (
            ('forge_divine_armor', ('armor', 'helmet', 'legs', 'boots')),
            ('forge_divine_accessory', ('ring', 'necklace')),
        ):
            recipe = next(r for r in CRAFTING_RECIPES if r['id'] == rid)
            self.assertEqual(recipe['materials'].get('blueprint_divine_weapon'), 1)
            need_essence = recipe['materials'].get('forge_essence', 0)
            self.assertGreaterEqual(need_essence, 20)
            gs = make_game(0, rebirth_count=2)
            player = gs.player
            gs.dungeon_floor = 8
            player.gold = 5000
            ok, msg = can_craft(recipe, player, 8)
            self.assertFalse(ok)
            self.assertIn('缺少材料', msg)

            seen_slots = set()
            region_mats = {m: q for m, q in recipe['materials'].items()
                           if m not in ('blueprint_divine_weapon', 'forge_essence')}
            self.assertGreaterEqual(len(region_mats), 3, rid)
            for _ in range(30):
                player.gold = 5000
                player.inventory.append(create_item_instance('blueprint_divine_weapon'))
                player.inventory.append(create_item_instance('forge_essence', quantity=need_essence))
                for mat_id, qty in region_mats.items():
                    player.inventory.append(create_item_instance(mat_id, quantity=qty))
                gold_before = player.gold
                expected_cost = get_scaled_cost(recipe, 8, player)
                ok, msg, _ = execute_craft(recipe, player, gs)
                self.assertTrue(ok, msg)
                self.assertEqual(player.gold, gold_before - expected_cost)
                self.assertEqual(count_item_in_inventory(player, 'blueprint_divine_weapon'), 0)
                self.assertEqual(count_item_in_inventory(player, 'forge_essence'), 0)
                for mat_id in region_mats:
                    self.assertEqual(count_item_in_inventory(player, mat_id), 0, mat_id)
                item = player.inventory[-1]
                self.assertEqual(item['rarity'], 'divine')
                self.assertIn(item['slot'], expected_slots)
                self.assertEqual(item.get('set_id'), 'divine_warrior')
                self.assertEqual(item.get('required_class'), 'warrior')
                seen_slots.add(item['slot'])
                self.assertIn('神品', item['description'])
                self.assertTrue(item.get('element_dmg'))
                self.assertEqual(len(item['element_dmg']), 3)
                self.assertGreaterEqual(len(item.get('affixes', [])), 1)
                self.assertTrue(os.path.exists(os.path.join(self.ITEM_DIR, item['icon'])),
                                item['icon'])
                ok2, msg2 = equip_item(player, item)
                self.assertTrue(ok2, msg2)
            self.assertEqual(seen_slots, set(expected_slots), rid)

    def test_class_divine_full_set_bonus_and_no_random_drop(self):
        # 每个职业7件毕业神装穿齐后激活4档套装加成, 且该套装不参与随机掉落/商店分配
        from set_effects import get_active_set_bonuses, sets_for_slot
        from items import CLASS_DIVINE_SLOTS, generate_class_divine_equipment
        for cls in CLASS_DIVINE_SETS:
            self.assertIsNone(generate_class_divine_equipment('unknown_class', slot='weapon'))
            player = Player('毕业测试', cls)
            names = set()
            for slot in CLASS_DIVINE_SLOTS:
                item = generate_class_divine_equipment(cls, slot=slot, floor=10)
                self.assertIsNotNone(item, (cls, slot))
                self.assertEqual(item['set_id'], f'divine_{cls}')
                self.assertEqual(item['required_class'], cls)
                self.assertEqual(item['slot'], slot)
                names.add(item['name'])
                ok, msg = equip_item(player, item)
                self.assertTrue(ok, msg)
            # 7 件件名互不重复
            self.assertEqual(len(names), 7, cls)
            active = get_active_set_bonuses(player)
            self.assertIn(f'divine_{cls}', active)
            info = active[f'divine_{cls}']
            self.assertEqual(info['count'], 7)
            self.assertEqual(sorted(info['bonuses'].keys()), [2, 4, 6, 7])
            # 套装加成实际生效到玩家属性(攻击力/生命上限提升)
            self.assertGreater(player.attack, 0)
            for slot in ('weapon', 'armor', 'helmet', 'legs', 'boots', 'ring', 'necklace'):
                for sid in sets_for_slot(slot):
                    self.assertFalse(sid.startswith('divine_'), (slot, sid))

    def test_generate_divine_armor_and_accessory_explicit_slots(self):
        for slot in ('armor', 'helmet', 'legs', 'boots'):
            item = generate_divine_armor(5, slot=slot, class_key='necromancer')
            self.assertEqual(item['slot'], slot)
            self.assertEqual(item['rarity'], 'divine')
            self.assertIn('神品', item['description'])
        for slot in ('ring', 'necklace'):
            item = generate_divine_accessory(5, slot=slot, class_key='necromancer')
            self.assertEqual(item['slot'], slot)
            self.assertEqual(item['rarity'], 'divine')
            self.assertEqual(get_accessory_icon_kind(item['icon']), slot)
            self.assertIn('神品', item['description'])

    def test_failed_material_craft_refunds_materials(self):
        # 强化失败场景：材料配方在失败时应退还金币与材料
        recipe = {
            'id': 'test_material_enhance', 'name': '测试', 'category': 'enhance',
            'cost_gold': 10, 'materials': {'blueprint_divine_weapon': 1},
            'result_type': 'enhance', 'enhance_stat': 'attack', 'enhance_value': 1,
        }
        gs = make_game(0)
        p = gs.player
        p.gold = 100
        p.equipped_items = {}
        p.inventory.append(create_item_instance('blueprint_divine_weapon'))
        ok, msg, _ = execute_craft(recipe, p, gs)
        self.assertFalse(ok)
        self.assertEqual(p.gold, 100)
        self.assertEqual(count_item_in_inventory(p, 'blueprint_divine_weapon'), 1)


class DismantleTests(unittest.TestCase):
    def test_forge_essence_item_uses_dragonshard_icon(self):
        ess = ITEMS['forge_essence']
        self.assertEqual(ess['name'], '神铸精粹')
        self.assertEqual(ess['icon'], 'Dragonshard (2).png')
        self.assertEqual(ess['icon_type'], 'image')
        item_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                                'assets', 'images', 'items')
        self.assertTrue(os.path.exists(os.path.join(item_dir, ess['icon'])))

    def test_dismantle_yield_formula(self):
        for rarity, expected in (('common', 1), ('uncommon', 2), ('rare', 4), ('epic', 8), ('legendary', 16)):
            self.assertEqual(get_dismantle_essence(
                {'type': 'equipment', 'rarity': rarity, 'floor': 0, 'buy_price': 0}), expected)
        self.assertEqual(get_dismantle_essence(
            {'type': 'equipment', 'rarity': 'epic', 'floor': 16, 'buy_price': 0}), 10)
        self.assertEqual(get_dismantle_essence({'type': 'equipment', 'rarity': 'divine'}), 0)
        self.assertEqual(get_dismantle_essence({'type': 'consumable'}), 0)

    def test_dismantle_item_stacks_essence_and_blocks_divine(self):
        gs = make_game(0)
        p = gs.player
        p.inventory = []
        item = {'name': '测试护甲', 'type': 'equipment', 'rarity': 'epic', 'floor': 0, 'buy_price': 0}
        p.inventory.append(item)
        ok, essence, msg = dismantle_item(p, item)
        self.assertTrue(ok, msg)
        self.assertEqual(essence, 8)
        self.assertNotIn(item, p.inventory)
        self.assertEqual(count_item_in_inventory(p, 'forge_essence'), 8)
        # 再分解一件应叠加到同一精粹条目
        item2 = {'name': '测试护甲2', 'type': 'equipment', 'rarity': 'epic', 'floor': 0, 'buy_price': 0}
        p.inventory.append(item2)
        ok, essence2, _ = dismantle_item(p, item2)
        self.assertTrue(ok)
        self.assertEqual(count_item_in_inventory(p, 'forge_essence'), 16)
        stacks = [it for it in p.inventory if it.get('id') == 'forge_essence']
        self.assertEqual(len(stacks), 1)
        # 神品装备不可分解
        divine = {'name': '神品武器', 'type': 'equipment', 'rarity': 'divine'}
        p.inventory.append(divine)
        ok, essence3, msg3 = dismantle_item(p, divine)
        self.assertFalse(ok)
        self.assertEqual(essence3, 0)
        self.assertIn(divine, p.inventory)

    def test_dismantle_handler_and_material_filter(self):
        from action_dispatch import _h_inventory_dismantle, _h_inventory_filter
        gs = make_game(0)
        gs.state = 'inventory'
        gs.player.inventory = [{'name': '测试护甲', 'type': 'equipment', 'rarity': 'rare', 'floor': 0, 'buy_price': 0}]
        gs.inventory_filter = 'all'
        gs.selected_item_index = 0
        _h_inventory_dismantle(gs, None, None, None)
        self.assertEqual(count_item_in_inventory(gs.player, 'forge_essence'), 4)
        self.assertTrue(_h_inventory_filter('inventory_filter_material', gs, None, None, None))
        self.assertEqual(gs.inventory_filter, 'material')
        self.assertTrue(any(it.get('id') == 'forge_essence' for it in gs.get_display_inventory()))

    def test_essence_excluded_from_shop_and_random_pools(self):
        random.seed(2026)
        for rarity in ('common', 'uncommon', 'rare', 'epic', 'legendary'):
            for _ in range(30):
                self.assertNotEqual(get_random_item_by_rarity(rarity), 'forge_essence')
        for floor in (1, 10, 25):
            for it in generate_shop_inventory(floor, count=120, player_class='warrior'):
                self.assertNotEqual(it.get('id'), 'forge_essence')
                self.assertNotEqual(it.get('type'), 'material')


class DivinePassiveTests(unittest.TestCase):
    def _equip_divine(self, player, slot):
        if slot == 'weapon':
            item = generate_divine_weapon(player.char_class, 5)
        elif slot in ('armor', 'helmet', 'legs', 'boots'):
            item = generate_divine_armor(5, slot=slot, class_key=player.char_class)
        else:
            item = generate_divine_accessory(5, slot=slot, class_key=player.char_class)
        ok, msg = equip_item(player, item)
        self.assertTrue(ok, (slot, msg))
        return item

    def test_all_slots_have_unique_passive_and_description(self):
        from items import DIVINE_PASSIVE_BY_SLOT, ensure_divine_passive
        seen_ids = set()
        for slot, cfg in DIVINE_PASSIVE_BY_SLOT.items():
            p = Player('测试', 'warrior')
            item = self._equip_divine(p, slot)
            passive = item.get('divine_passive')
            self.assertIsNotNone(passive, slot)
            self.assertEqual(passive['id'], cfg['id'])
            self.assertEqual(passive['name'], cfg['name'])
            self.assertIn(f"【神品被动·{cfg['name']}】", item['description'])
            seen_ids.add(passive['id'])
            desc = item['description']
            ensure_divine_passive(item)
            self.assertEqual(item['description'], desc)
        self.assertEqual(len(seen_ids), len(DIVINE_PASSIVE_BY_SLOT))

    def test_passive_stats_are_symmetric_on_equip_and_unequip(self):
        from items import unequip_item
        p = Player('测试', 'warrior')
        keys = ('skill_power_mult', 'dodge_rate', 'elem_damage_mult', 'gold_bonus', 'exp_bonus')
        before = {k: p.get_talent_stat(k) for k in keys}
        for slot in ('helmet', 'boots', 'ring', 'necklace'):
            self._equip_divine(p, slot)
        # 神品装备还带随机词缀，被动属性按"至少增加"断言
        self.assertGreaterEqual(p.get_talent_stat('skill_power_mult'), before['skill_power_mult'] + 20)
        self.assertGreaterEqual(p.get_talent_stat('dodge_rate'), before['dodge_rate'] + 10)
        self.assertGreaterEqual(p.get_talent_stat('elem_damage_mult'), before['elem_damage_mult'] + 25)
        self.assertGreaterEqual(p.get_talent_stat('gold_bonus'), before['gold_bonus'] + 20)
        self.assertGreaterEqual(p.get_talent_stat('exp_bonus'), before['exp_bonus'] + 20)
        for slot in ('helmet', 'boots', 'ring', 'necklace'):
            ok, msg = unequip_item(p, slot)
            self.assertTrue(ok, msg)
        for k in keys:
            self.assertEqual(p.get_talent_stat(k), before[k], k)

    def test_weapon_and_ring_crit_passives(self):
        from unittest.mock import patch
        from character import Enemy
        p = Player('测试', 'warrior')
        p._equip_crit_rate = 100
        p.hp = 50
        weapon = self._equip_divine(p, 'weapon')
        ring = self._equip_divine(p, 'ring')
        target = Enemy('木桩', 10000, 1, 0, 1, 0, 0)
        with patch('character.random.random', return_value=0.0):
            damage, is_crit = p._apply_skill_offense(100, target)
        self.assertTrue(is_crit)
        crit_damage = 1.5 + p.get_talent_stat('crit_damage') / 100.0
        base = int(100 * crit_damage)
        top_elem = max(p.get_total_element_dmg().values())
        expected = base + int(base * 0.35) + int(top_elem * 0.40)
        self.assertEqual(damage, expected)
        self.assertGreater(p.hp, 50)  # 神罚暴击回血
        self.assertEqual(weapon['divine_passive']['name'], '神罚')
        self.assertEqual(ring['divine_passive']['name'], '元素共鸣')

    def test_armor_start_shield_and_legs_cheat_death(self):
        from character import Enemy
        gs = make_game(0)
        p = Player('测试', 'warrior')
        gs.player = p
        self._equip_divine(p, 'armor')
        p.shield = 0
        gs._grant_equipment_battle_shield()
        self.assertGreaterEqual(p.shield, max(1, int(p.max_hp * 0.20)))
        self.assertEqual(p._equip_shield_remaining, p.shield)

        self._equip_divine(p, 'legs')
        p.hp = 10
        p.shield = 0
        p._divine_cheat_death_used = False
        p.take_damage(99999)
        self.assertTrue(p.is_alive)
        self.assertEqual(p.hp, max(1, int(p.max_hp * 0.25)))
        self.assertTrue(p._divine_cheat_death_used)
        # 同场战斗第二次致命伤害不再免死
        p.hp = 1
        p.take_damage(99999)
        self.assertFalse(p.is_alive)
        # 新战斗重置免死次数
        p.is_alive = True
        p.hp = p.max_hp
        gs.start_battle(enemy=Enemy('木桩', 100, 10, 0, 1, 0, 0))
        self.assertFalse(p._divine_cheat_death_used)

    def test_boots_dodge_and_helmet_necklace_turn_passives(self):
        from unittest.mock import patch
        from character import Enemy
        p = Player('测试', 'warrior')
        self._equip_divine(p, 'boots')
        self._equip_divine(p, 'helmet')
        self._equip_divine(p, 'necklace')
        p.max_hp = 1000
        p.hp = 400
        p.max_mp = 200
        p.mp = 0
        with patch('character.random.random', return_value=0.0):
            dmg = p.take_damage(100, attacker=Enemy('木桩', 100, 10, 0, 1, 0, 0))
        self.assertEqual(dmg, 0)
        self.assertTrue(p._last_dodged)
        self.assertEqual(p.hp, 400 + int(1000 * 0.06))
        self.assertEqual(p.mp, 8)

        p.hp = 400
        p.mp = 0
        p.tick_statuses()
        self.assertGreaterEqual(p.hp - 400, int(1000 * 0.05))
        self.assertGreaterEqual(p.mp, int(200 * 0.04))

    def test_legacy_divine_item_gets_passive_on_ensure(self):
        from items import ensure_divine_passive
        legacy = {
            'id': 'old_divine', 'name': '旧神品护腿', 'type': 'equipment',
            'category': 'legs', 'slot': 'legs', 'rarity': 'divine',
            'stats': {'defense': 50}, 'description': '旧描述',
        }
        self.assertNotIn('divine_passive', legacy)
        ensure_divine_passive(legacy)
        self.assertEqual(legacy['divine_passive']['id'], 'divine_undying')
        self.assertIn('【神品被动·不朽意志】', legacy['description'])
        self.assertIn('旧描述', legacy['description'])
        desc = legacy['description']
        ensure_divine_passive(legacy)
        self.assertEqual(legacy['description'], desc)


class AccessoryAssetConsistencyTests(unittest.TestCase):
    def test_all_static_accessory_icons_match_slot(self):
        for iid, it in ITEMS.items():
            if it.get('slot') in ('ring', 'necklace'):
                kind = get_accessory_icon_kind(it.get('icon'))
                self.assertEqual(kind, it['slot'], (iid, it['slot'], it.get('icon')))
        # 两个分类集合不应互相混入素材
        self.assertFalse(RING_ICON_ASSETS & NECKLACE_ICON_ASSETS)

    def test_element_accessory_icon_mappings_are_correct_type(self):
        from items import ELEMENT_ACCESSORY_ICONS, ELEMENT_RING_ICONS
        for slot in ('ring', 'necklace'):
            for elem, icon in ELEMENT_ACCESSORY_ICONS[slot].items():
                self.assertEqual(get_accessory_icon_kind(icon), slot, (slot, elem, icon))
        for elem, icon in ELEMENT_RING_ICONS.items():
            self.assertEqual(get_accessory_icon_kind(icon), 'ring', (elem, icon))

    def test_dynamic_generated_accessories_match_slot(self):
        random.seed(2027)
        class_keys = list(CLASSES.keys())
        checked = 0
        for _ in range(250):
            for it in generate_boss_drop(random.randint(1, 15),
                                         player_class=random.choice(class_keys)):
                if it.get('slot') in ('ring', 'necklace'):
                    self.assertEqual(get_accessory_icon_kind(it.get('icon')), it['slot'],
                                     (it.get('name'), it['slot'], it.get('icon')))
                    self.assertEqual(it.get('accessory_subtype'), it['slot'])
                    self.assertEqual(it.get('accessory_subtype_name'),
                                     '戒指' if it['slot'] == 'ring' else '项链')
                    checked += 1
        for _ in range(250):
            it = drop_random_item(random.randint(1, 15),
                                  player_class=random.choice(class_keys))
            if it and it.get('slot') in ('ring', 'necklace'):
                self.assertEqual(get_accessory_icon_kind(it.get('icon')), it['slot'],
                                 (it.get('name'), it['slot'], it.get('icon')))
                checked += 1
        for filt in ('all', 'accessory', 'consumable'):
            shop = generate_shop_inventory(floor=10, count=40, category_filter=filt,
                                           player_class='warrior')
            for it in shop:
                if it.get('slot') in ('ring', 'necklace'):
                    self.assertEqual(get_accessory_icon_kind(it.get('icon')), it['slot'],
                                     (it.get('name'), it['slot'], it.get('icon')))
                    checked += 1
        self.assertGreater(checked, 50)

    def test_legacy_accessory_slot_resolution_and_icon_fix(self):
        p = Player('测试', 'warrior')
        # 旧数据：笼统 accessory 槽 + 项链名称/素材，应进入项链槽而非戒指槽
        neck = {
            'id': 'legacy_neck', 'name': '星辰项链', 'type': 'equipment',
            'category': 'accessory', 'slot': 'accessory', 'rarity': 'rare',
            'stats': {'max_mp': 10}, 'icon': 'itembig_1001101007.png',
            'icon_type': 'image',
        }
        normalize_equipment_slot(neck)
        self.assertEqual(neck['slot'], 'necklace')
        self.assertEqual(neck['category'], 'necklace')
        self.assertEqual(neck['accessory_subtype_name'], '项链')
        ok, msg = equip_item(p, neck)
        self.assertTrue(ok, msg)
        self.assertIs(p.equipped_items['necklace'], neck)
        self.assertIsNone(p.equipped_items['ring'])

        # 旧数据：暗影戒指误用项链素材，应自动修正为戒指素材并进入戒指槽
        bad_ring = {
            'id': 'legacy_shadow_ring', 'name': '暗影属性戒指', 'type': 'equipment',
            'category': 'accessory', 'slot': 'ring', 'rarity': 'epic',
            'stats': {'attack': 10}, 'element_dmg': {'shadow': 12},
            'icon': 'itembig_1010300003.png', 'icon_type': 'image', 'icon_locked': True,
        }
        ok, msg = equip_item(p, bad_ring)
        self.assertTrue(ok, msg)
        self.assertIs(p.equipped_items['ring'], bad_ring)
        self.assertEqual(get_accessory_icon_kind(bad_ring['icon']), 'ring')
        self.assertNotEqual(bad_ring['icon'], 'itembig_1010300003.png')


class ShopRarityCoverageTests(unittest.TestCase):
    RARITIES = ('common', 'uncommon', 'rare', 'epic', 'legendary')

    def test_each_equipment_slot_covers_all_rarities(self):
        for slot in ('legs', 'necklace', 'ring', 'helmet', 'armor', 'boots'):
            slot_rarities = {it.get('rarity') for it in ITEMS.values()
                             if it.get('type') == 'equipment' and it.get('slot') == slot
                             and it.get('category') == slot}
            for rarity in self.RARITIES:
                self.assertIn(rarity, slot_rarities, (slot, rarity))
        for subtype in ('sword', 'dagger', 'staff', 'bow', 'axe', 'dao', 'hammer', 'mace'):
            sub_rarities = {it.get('rarity') for it in ITEMS.values()
                            if it.get('type') == 'equipment' and it.get('slot') == 'weapon'
                            and it.get('weapon_subtype') == subtype}
            for rarity in self.RARITIES:
                self.assertIn(rarity, sub_rarities, (subtype, rarity))

    def test_shop_can_stock_legendary_legs_and_necklace(self):
        self.assertEqual(ITEMS['legs_4']['rarity'], 'legendary')
        self.assertEqual(ITEMS['acc_necklace_4']['rarity'], 'legendary')
        self.assertEqual(get_random_item_id(categories=['legs'], rarities=['legendary']), 'legs_4')
        legendary_necklaces = {
            iid for iid, it in ITEMS.items()
            if it.get('category') == 'necklace' and it.get('rarity') == 'legendary'
        }
        self.assertIn('acc_necklace_4', legendary_necklaces)
        self.assertIn(get_random_item_id(categories=['necklace'], rarities=['legendary']),
                      legendary_necklaces)

        # 多种子采样, 避免模板初始化顺序差异导致的偶发波动
        armor_shop = []
        accessory_shop = []
        for seed in range(2026, 2032):
            random.seed(seed)
            armor_shop.extend(generate_shop_inventory(floor=15, count=120, category_filter='armor'))
            random.seed(seed)
            accessory_shop.extend(generate_shop_inventory(floor=15, count=120, category_filter='accessory'))
        self.assertTrue(any(it.get('category') == 'legs' and it.get('rarity') == 'legendary'
                            for it in armor_shop))
        self.assertTrue(any(it.get('category') == 'necklace' and it.get('rarity') == 'legendary'
                            for it in accessory_shop))

        all_shop = []
        for seed in range(2026, 2056):
            random.seed(seed)
            all_shop.extend(generate_shop_inventory(floor=15, count=60, category_filter='all'))
        self.assertTrue(any(it.get('category') == 'legs' and it.get('rarity') == 'legendary'
                            for it in all_shop))
        self.assertTrue(any(it.get('category') == 'necklace' and it.get('rarity') == 'legendary'
                            for it in all_shop))


class AccessoryAffixPoolTests(unittest.TestCase):
    def test_ring_and_necklace_share_accessory_affix_pool(self):
        from affixes import AFFIX_POOL, get_affixes_for_category
        accessory_ids = {a['id'] for a in get_affixes_for_category('accessory')}
        for cat in ('ring', 'necklace'):
            ids = {a['id'] for a in get_affixes_for_category(cat)}
            self.assertEqual(ids, accessory_ids, cat)
            for exclusive in ('gold_bonus', 'exp_bonus', 'cooldown_reduction'):
                self.assertIn(exclusive, ids, (cat, exclusive))
        # 武器/防具专属词条不应混入饰品池
        for a in get_affixes_for_category('ring'):
            self.assertIn(a.get('category', 'universal'), ('universal', 'accessory'), a['id'])
        # 急速词条定义: 冷却缩减 +5~15%
        rush = next(a for a in AFFIX_POOL if a['id'] == 'cooldown_reduction')
        self.assertEqual(rush['name'], '急速')
        self.assertEqual(rush['stat'], 'cooldown_reduction')
        self.assertEqual(rush['type'], 'stat_pct')
        self.assertEqual((rush['min'], rush['max']), (5, 15))
        self.assertEqual(rush['category'], 'accessory')

    def test_ring_and_necklace_roll_accessory_exclusive_affixes(self):
        from affixes import roll_affixes
        random.seed(2026)
        seen = set()
        for _ in range(300):
            for cat in ('ring', 'necklace'):
                for a in roll_affixes('legendary', cat):
                    seen.add(a['name'])
        for name in ('贪欲', '感悟', '急速'):
            self.assertIn(name, seen)
        # 不会 Roll 出武器/防具专属词条
        for forbidden in ('锋锐', '致命', '守护', '荆棘', '炎息', '元素精通'):
            self.assertNotIn(forbidden, seen)

    def test_accessory_affixes_apply_and_unequip_symmetric(self):
        from items import unequip_item
        p = Player('测试', 'warrior')
        keys = ('gold_bonus', 'exp_bonus', 'cooldown_reduction')
        before = {k: p.get_talent_stat(k) for k in keys}
        ring = {
            'id': 'test_accessory_affix_ring', 'name': '测试戒指', 'type': 'equipment',
            'category': 'ring', 'slot': 'ring', 'rarity': 'legendary',
            'stats': {}, 'element_dmg': {}, 'icon': '10576-1.png', 'icon_type': 'image',
            'affixes': [
                {'id': 'gold_bonus', 'name': '贪欲', 'type': 'stat_pct',
                 'stat': 'gold_bonus', 'value': 20, 'category': 'accessory'},
                {'id': 'exp_bonus', 'name': '感悟', 'type': 'stat_pct',
                 'stat': 'exp_bonus', 'value': 15, 'category': 'accessory'},
                {'id': 'cooldown_reduction', 'name': '急速', 'type': 'stat_pct',
                 'stat': 'cooldown_reduction', 'value': 10, 'category': 'accessory'},
            ],
        }
        ok, msg = equip_item(p, ring)
        self.assertTrue(ok, msg)
        self.assertEqual(p.get_talent_stat('gold_bonus'), before['gold_bonus'] + 20)
        self.assertEqual(p.get_talent_stat('exp_bonus'), before['exp_bonus'] + 15)
        self.assertEqual(p.get_talent_stat('cooldown_reduction'),
                         before['cooldown_reduction'] + 10)
        ok, msg = unequip_item(p, 'ring')
        self.assertTrue(ok, msg)
        for k in keys:
            self.assertEqual(p.get_talent_stat(k), before[k], k)


class DownloadedEquipmentAssetTests(unittest.TestCase):
    ITEM_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                            'assets', 'images', 'items')
    EXPECTED = [
        ('weapon_flame_blade', 'equip_101107.png', 'weapon', 'weapon', 'sword'),
        ('weapon_frost_bow', 'equip_104007.png', 'weapon', 'weapon', 'bow'),
        ('weapon_flame_bow', 'equip_104107.png', 'weapon', 'weapon', 'bow'),
        ('weapon_blaze_bow', 'equip_104107_2.png', 'weapon', 'weapon', 'bow'),
        ('weapon_moon_staff', 'equip_106008.png', 'weapon', 'weapon', 'staff'),
        ('weapon_flame_spear', 'equip_106107.png', 'weapon', 'weapon', 'dao'),
        ('weapon_hellfire_sword', 'equip_110107.png', 'weapon', 'weapon', 'sword'),
        ('weapon_amethyst_sword', 'equip_113007.png', 'weapon', 'weapon', 'sword'),
        ('weapon_holy_sword', 'equip_117007.png', 'weapon', 'weapon', 'sword'),
        ('weapon_crimson_sword', 'equip_118008.png', 'weapon', 'weapon', 'sword'),
        ('weapon_bloodthorn_sword', 'equip_120007.png', 'weapon', 'weapon', 'sword'),
        ('armor_holy_robe', 'equip_106103.png', 'armor', 'armor', None),
        ('armor_frost_plate', 'equip_110005.png', 'armor', 'armor', None),
        ('armor_lion', 'equip_110103.png', 'armor', 'armor', None),
        ('armor_purple_gold', 'equip_110105.png', 'armor', 'armor', None),
        ('armor_crimson_cloak', 'equip_120001.png', 'armor', 'armor', None),
        ('armor_shadow_robe', 'equip_289005.png', 'armor', 'armor', None),
        ('armor_starry_robe', 'equip_289009.png', 'armor', 'armor', None),
        ('helmet_flame_crown', 'equip_106101.png', 'helmet', 'helmet', None),
        ('helmet_lion', 'equip_110101.png', 'helmet', 'helmet', None),
        ('helmet_moon_crown', 'equip_114001.png', 'helmet', 'helmet', None),
        ('legs_platinum', '11091-1.png', 'legs', 'legs', None),
        ('legs_purple_gold', '10873-1.png', 'legs', 'legs', None),
        ('boots_platinum', 'equip_106106.png', 'boots', 'boots', None),
        ('boots_purple_gold', 'equip_110106.png', 'boots', 'boots', None),
        ('necklace_rune', '10602-1.png', 'necklace', 'necklace', None),
        ('necklace_starlight', '10648-1.png', 'necklace', 'necklace', None),
        ('necklace_dragon_soul', '10656-1.png', 'necklace', 'necklace', None),
        ('necklace_ghost', 'equip_189006.png', 'necklace', 'necklace', None),
        ('necklace_mystic', 'equip_189106.png', 'necklace', 'necklace', None),
        ('necklace_apocalypse', 'equip_189110.png', 'necklace', 'necklace', None),
        ('necklace_divine', 'equip_289002.png', 'necklace', 'necklace', None),
        ('ring_divine', 'equip_289003.png', 'ring', 'ring', None),
        ('ring_emerald_shadow', 'equip_289007.png', 'ring', 'ring', None),
        ('ring_radiant', 'equip_289008.png', 'ring', 'ring', None),
        ('ring_starlight', 'equip_289011.png', 'ring', 'ring', None),
        ('ring_holy', 'equip_289012.png', 'ring', 'ring', None),
    ]

    def test_all_downloaded_icons_registered(self):
        self.assertEqual(len(self.EXPECTED), 37)
        icons = set()
        for item_id, icon, slot, category, subtype in self.EXPECTED:
            self.assertIn(item_id, ITEMS, item_id)
            item = ITEMS[item_id]
            self.assertEqual(item['type'], 'equipment')
            self.assertEqual(item['slot'], slot, item_id)
            self.assertEqual(item['category'], category, item_id)
            self.assertEqual(item['icon'], icon, item_id)
            self.assertTrue(item.get('icon_locked'), item_id)
            if subtype:
                self.assertEqual(item.get('subtype') or item.get('weapon_subtype'),
                                 subtype, item_id)
            path = os.path.join(self.ITEM_DIR, icon)
            self.assertTrue(os.path.exists(path), icon)
            self.assertNotIn(icon, icons)
            icons.add(icon)
        self.assertEqual(len(icons), 37)

    def test_downloaded_accessory_icons_match_slots(self):
        for item_id, icon, slot, _category, _subtype in self.EXPECTED:
            if slot in ('ring', 'necklace'):
                self.assertEqual(get_accessory_icon_kind(icon), slot, item_id)
                item = ITEMS[item_id]
                suffix = '戒指' if slot == 'ring' else '项链'
                self.assertTrue(item['name'].endswith(suffix), item['name'])
                adjective = item['name'][:-len(suffix)]
                all_adjs = [a for pool in ACCESSORY_ADJECTIVES.values() for a in pool]
                self.assertIn(adjective, all_adjs, item['name'])

    def test_downloaded_weapons_respect_class_rules(self):
        self.assertTrue(is_weapon_usable_by_class(ITEMS['weapon_flame_blade'], 'assassin'))
        self.assertTrue(is_weapon_usable_by_class(ITEMS['weapon_flame_blade'], 'warrior'))
        self.assertFalse(is_weapon_usable_by_class(ITEMS['weapon_flame_blade'], 'mage'))
        self.assertTrue(is_weapon_usable_by_class(ITEMS['weapon_frost_bow'], 'archer'))
        self.assertFalse(is_weapon_usable_by_class(ITEMS['weapon_frost_bow'], 'warrior'))
        self.assertTrue(is_weapon_usable_by_class(ITEMS['weapon_moon_staff'], 'mage'))
        self.assertFalse(is_weapon_usable_by_class(ITEMS['weapon_moon_staff'], 'warrior'))
        self.assertTrue(is_weapon_usable_by_class(ITEMS['weapon_hellfire_sword'], 'warrior'))
        self.assertFalse(is_weapon_usable_by_class(ITEMS['weapon_hellfire_sword'], 'mage'))
        self.assertTrue(is_weapon_usable_by_class(ITEMS['weapon_flame_spear'], 'warrior'))

    def test_downloaded_equipment_can_equip_and_keeps_icon(self):
        gs = make_game(0)
        player = gs.player
        for item_id, slot in (('weapon_hellfire_sword', 'weapon'),
                              ('armor_lion', 'armor'),
                              ('helmet_lion', 'helmet'),
                              ('legs_platinum', 'legs'),
                              ('ring_divine', 'ring'),
                              ('necklace_divine', 'necklace')):
            item = create_item_instance(item_id)
            player.inventory.append(item)
            ok, msg = equip_item(player, item)
            self.assertTrue(ok, msg)
            self.assertEqual(player.equipped_items.get(slot), item)
            self.assertEqual(item['icon'], ITEMS[item_id]['icon'])

    def test_existing_equipment_mappings_are_preserved(self):
        self.assertEqual(ITEMS['weapon_flame_sword']['icon'], '12671-1.png')
        self.assertEqual(ITEMS['weapon_crystal_sword']['icon'], '12322-1.png')
        self.assertEqual(ITEMS['weapon_thorn_bow']['icon'], '12348-1.png')
        self.assertEqual(ITEMS['weapon_gold_staff']['icon'], '12316-1.png')
        self.assertEqual(ITEMS['armor_dragon']['icon'], '7826-1.png')
        self.assertEqual(ITEMS['helmet_phantom']['icon'], '7456-1.png')
        self.assertEqual(ITEMS['ring_dragon']['icon'], '10576-1.png')
        self.assertEqual(ITEMS['ring_jade']['icon'], '10644-1.png')
        self.assertEqual(ITEMS['necklace_flame']['icon'], 'itembig_1001101003.png')

    def test_asset_sets_do_not_contain_wrong_slot_icons(self):
        # 项链素材集合不应混入戒指/宝珠/护符；戒指素材集合不应混入项链/宝珠
        for bad_ring in ('10602-1.png', '10618-1.png', '10648-1.png',
                         '10654-1.png', '10656-1.png'):
            self.assertNotIn(bad_ring, RING_ICON_ASSETS, bad_ring)
        for good_ring in ('10590-1.png', '10594-1.png'):
            self.assertIn(good_ring, RING_ICON_ASSETS, good_ring)
        for bad_necklace in ('10590-1.png', '10594-1.png',
                             'equip_106108.png', 'equip_113008.png', 'equip_119008.png'):
            self.assertNotIn(bad_necklace, NECKLACE_ICON_ASSETS, bad_necklace)
        for good_necklace in ('10602-1.png', '10648-1.png', '10654-1.png', '10656-1.png'):
            self.assertIn(good_necklace, NECKLACE_ICON_ASSETS, good_necklace)
            self.assertEqual(get_accessory_icon_kind(good_necklace), 'necklace')
        # 靴子池不能再使用圣诞礼盒素材
        self.assertNotIn('10704-1.png', _BOOTS_ICON_POOL)
        for boots_id in ('boots_0', 'boots_1', 'boots_2', 'boots_3', 'boots_4', 'boots_5'):
            self.assertIn(ITEMS[boots_id]['icon'], _BOOTS_ICON_POOL, boots_id)
        # 头盔稀有度映射必须与盔甲映射区分开
        self.assertFalse(set(HELMET_RARITY_ICONS.values()) & set(ARMOR_RARITY_ICONS.values()))


if __name__ == '__main__':
    unittest.main()
