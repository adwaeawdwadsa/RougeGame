# -*- coding: utf-8 -*-
"""第4项: 装备/符文词条重铸、预设保存与切换、背包批量出售/分解。"""
import json
import unittest

from tests.helpers import ensure_screen, make_game

from action_dispatch import dispatch_action
from affixes import (RARITY_AFFIX_COUNT, get_item_reforge_cost,
                     reroll_item_affixes, roll_affixes)
from character import Player
from items import (ITEMS, create_item_instance, dismantle_item, equip_item,
                   get_dismantle_essence, is_weapon_usable_by_class,
                   load_equipment_preset, save_equipment_preset, unequip_item)
from runes import (apply_rune_contribution, create_rune_instance, equip_rune,
                   get_rune_affix_reroll_cost, get_rune_level, get_rune_set_bonus,
                   get_rune_total_stats, load_rune_preset, reroll_rune_affixes,
                   save_rune_preset)
from ui import UIRenderer


def _warrior_weapon_id():
    for item_id, data in ITEMS.items():
        if data.get('type') == 'equipment' and data.get('slot') == 'weapon':
            if is_weapon_usable_by_class(data, 'warrior'):
                return item_id
    raise AssertionError('未找到战士可用武器')


def _make_equipment(rarity='rare'):
    item = create_item_instance(_warrior_weapon_id())
    item['rarity'] = rarity
    item['affixes'] = roll_affixes(rarity, item.get('category'))
    return item


def _assert_rects_in_screen(testcase, buttons, width, height):
    for btn in buttons:
        rect = btn['rect']
        testcase.assertGreaterEqual(rect.left, 0, btn['action'])
        testcase.assertGreaterEqual(rect.top, 0, btn['action'])
        testcase.assertLessEqual(rect.right, width, btn['action'])
        testcase.assertLessEqual(rect.bottom, height, btn['action'])


class EquipmentReforgeTests(unittest.TestCase):
    def test_reforge_cost_only_for_affix_rarities(self):
        common = create_item_instance(_warrior_weapon_id())
        common['rarity'] = 'common'
        self.assertEqual(get_item_reforge_cost(common), 0)
        rare = _make_equipment('rare')
        self.assertGreater(get_item_reforge_cost(rare, 1), 0)
        self.assertGreater(get_item_reforge_cost(rare, 5), get_item_reforge_cost(rare, 1))
        self.assertEqual(get_item_reforge_cost({'type': 'consumable'}), 0)

    def test_reroll_equipped_affixes_symmetric_and_costs_gold(self):
        p = Player('测试', 'warrior')
        p.gold = 5000
        item = _make_equipment('rare')
        ok, _ = equip_item(p, item)
        self.assertTrue(ok)
        cost = get_item_reforge_cost(item, 1)
        before_affixes = json.dumps(item['affixes'], ensure_ascii=False, sort_keys=True)
        ok, msg, spent = reroll_item_affixes(p, item, floor=1)
        self.assertTrue(ok, msg)
        self.assertEqual(spent, cost)
        self.assertEqual(p.gold, 5000 - cost)
        self.assertIn('词条重铸完成', msg)
        self.assertEqual(len(item['affixes']), RARITY_AFFIX_COUNT['rare'])
        # 反复重铸直到词条变化, 验证不是空操作
        changed = json.dumps(item['affixes'], ensure_ascii=False, sort_keys=True) != before_affixes
        for _ in range(5):
            if changed:
                break
            p.gold = 5000
            reroll_item_affixes(p, item, floor=1)
            changed = json.dumps(item['affixes'], ensure_ascii=False, sort_keys=True) != before_affixes
        self.assertTrue(changed)

        # 已装备重铸后属性应与重新穿戴一次完全一致, 且卸下后回到基础值
        p2 = Player('测试', 'warrior')
        equip_item(p2, item)
        self.assertEqual(p.attack, p2.attack)
        self.assertEqual(p.defense, p2.defense)
        self.assertEqual(p.max_hp, p2.max_hp)
        self.assertEqual(p.max_mp, p2.max_mp)
        self.assertEqual(p.speed, p2.speed)
        for key, value in vars(p).items():
            if key.startswith('_affix_') or key.startswith('_equip_'):
                self.assertEqual(value, getattr(p2, key, 0), key)

        unequip_item(p, 'weapon')
        base = Player('测试', 'warrior')
        self.assertEqual(p.attack, base.attack)
        self.assertEqual(p.defense, base.defense)
        self.assertEqual(p.max_hp, base.max_hp)
        for key, value in vars(p).items():
            if key.startswith('_affix_') or key.startswith('_equip_'):
                self.assertEqual(value, 0, key)

    def test_reroll_fails_without_affixes_or_gold(self):
        p = Player('测试', 'warrior')
        p.gold = 0
        common = create_item_instance(_warrior_weapon_id())
        common['rarity'] = 'common'
        ok, msg, cost = reroll_item_affixes(p, common)
        self.assertFalse(ok)
        self.assertEqual(cost, 0)
        self.assertIn('没有可重铸的词条', msg)

        rare = _make_equipment('rare')
        ok, msg, cost = reroll_item_affixes(p, rare, floor=1)
        self.assertFalse(ok)
        self.assertGreater(cost, 0)
        self.assertIn('金币不足', msg)
        self.assertEqual(p.gold, 0)

    def test_reforge_action_and_equipment_dialog_buttons(self):
        screen = ensure_screen((800, 600))
        renderer = UIRenderer(screen)
        gs = make_game(0)
        gs.state = 'game'
        gs.active_menu = 'equipment'
        p = gs.player
        p.gold = 5000
        weapon = _make_equipment('rare')
        ok, _ = equip_item(p, weapon)
        self.assertTrue(ok)
        # 未打开确认框时: 装备预设按钮存在
        renderer.render(gs, 0.016, 60)
        actions = [b['action'] for b in renderer.buttons]
        for action in ('equip_preset_save_0', 'equip_preset_save_1',
                       'equip_preset_load_0', 'equip_preset_load_1'):
            self.assertIn(action, actions)
        _assert_rects_in_screen(self, renderer.buttons, 800, 600)

        gs.equip_confirm_dialog = 'weapon'
        renderer.render(gs, 0.016, 60)
        actions = [b['action'] for b in renderer.buttons]
        self.assertIn('equip_reforge', actions)
        self.assertIn('confirm_unequip', actions)
        self.assertIn('cancel_unequip', actions)
        _assert_rects_in_screen(self, renderer.buttons, 800, 600)

        cost = get_item_reforge_cost(weapon, gs.dungeon_floor)
        self.assertTrue(dispatch_action('equip_reforge', gs, renderer, screen, None))
        self.assertEqual(p.gold, 5000 - cost)
        self.assertEqual(gs.equip_confirm_dialog, 'weapon')
        self.assertIn('重铸', gs.equip_notice_text)
        renderer.render(gs, 0.016, 60)

        # 无词条装备不显示重铸按钮
        common = create_item_instance(_warrior_weapon_id())
        common['rarity'] = 'common'
        p.equipped_items['weapon'] = common
        renderer.render(gs, 0.016, 60)
        actions = [b['action'] for b in renderer.buttons]
        self.assertNotIn('equip_reforge', actions)

        # 大分辨率渲染正常
        screen2 = ensure_screen((1600, 900))
        renderer2 = UIRenderer(screen2)
        renderer2.render(gs, 0.016, 60)
        _assert_rects_in_screen(self, renderer2.buttons, 1600, 900)


class EquipmentPresetTests(unittest.TestCase):
    def test_preset_swap_without_duplication(self):
        p = Player('测试', 'warrior')
        a = _make_equipment('rare')
        b = _make_equipment('epic')
        ok, _ = equip_item(p, a)
        self.assertTrue(ok)
        ok, msg = save_equipment_preset(p, 0)
        self.assertTrue(ok, msg)

        # 换上一件不同装备, 背包保留 a, 保存第二套预设
        unequip_item(p, 'weapon')
        ok, _ = equip_item(p, b)
        self.assertTrue(ok)
        ok, msg = save_equipment_preset(p, 1)
        self.assertTrue(ok, msg)
        self.assertEqual(len(p.inventory), 1)

        # 读取预设 1: 消耗背包中的 a 原件, 旧装备 b 放回背包
        ok, msg = load_equipment_preset(p, 0)
        self.assertTrue(ok, msg)
        self.assertIn('切换装备预设 1', msg)
        equipped = p.equipped_items.get('weapon')
        self.assertIsNot(equipped, a)
        self.assertEqual(equipped.get('name'), a.get('name'))
        self.assertEqual(equipped.get('stats'), a.get('stats'))
        self.assertEqual(equipped.get('affixes'), a.get('affixes'))
        self.assertEqual(len(p.inventory), 1)
        self.assertEqual(p.inventory[0].get('name'), b.get('name'))

        # 属性与全新角色穿戴 a 一致
        ref = Player('测试', 'warrior')
        equip_item(ref, a)
        self.assertEqual(p.attack, ref.attack)
        self.assertEqual(p.defense, ref.defense)
        self.assertEqual(p.max_hp, ref.max_hp)
        for key, value in vars(p).items():
            if key.startswith('_affix_') or key.startswith('_equip_'):
                self.assertEqual(value, getattr(ref, key, 0), key)

        # 读取预设 2 切回 b: 消耗背包中的 b, 旧装备 a 放回背包
        ok, _ = load_equipment_preset(p, 1)
        self.assertTrue(ok)
        self.assertEqual(p.equipped_items['weapon'].get('name'), b.get('name'))
        self.assertEqual(len(p.inventory), 1)
        self.assertEqual(p.inventory[0].get('name'), a.get('name'))

        # 重复读取同一预设不会复制物品
        ok, _ = load_equipment_preset(p, 1)
        self.assertTrue(ok)
        self.assertEqual(len(p.inventory), 1)
        self.assertEqual(p.equipped_items['weapon'].get('name'), b.get('name'))

    def test_save_then_unequip_then_load_consumes_original(self):
        p = Player('测试', 'warrior')
        a = _make_equipment('rare')
        equip_item(p, a)
        save_equipment_preset(p, 0)
        unequip_item(p, 'weapon')
        self.assertEqual(len(p.inventory), 1)
        ok, _ = load_equipment_preset(p, 0)
        self.assertTrue(ok)
        self.assertEqual(len(p.inventory), 0)
        self.assertIsNotNone(p.equipped_items.get('weapon'))
        ref = Player('测试', 'warrior')
        equip_item(ref, a)
        self.assertEqual(p.attack, ref.attack)

    def test_empty_preset_and_actions(self):
        screen = ensure_screen((1280, 720))
        renderer = UIRenderer(screen)
        gs = make_game(0)
        gs.state = 'game'
        gs.active_menu = 'equipment'
        p = Player('测试', 'warrior')
        gs.player = p
        ok, msg = load_equipment_preset(p, 0)
        self.assertFalse(ok)
        self.assertIn('为空', msg)
        ok, msg = save_equipment_preset(p, 0)
        self.assertFalse(ok)
        self.assertIn('没有穿戴', msg)

        weapon = _make_equipment('rare')
        equip_item(p, weapon)
        self.assertTrue(dispatch_action('equip_preset_save_0', gs, renderer, screen, None))
        self.assertIn('已保存装备预设 1', gs.equip_notice_text)
        self.assertTrue(dispatch_action('equip_preset_save_1', gs, renderer, screen, None))
        self.assertIn('已保存装备预设 2', gs.equip_notice_text)
        # 卸下后读取预设 1
        unequip_item(p, 'weapon')
        self.assertTrue(dispatch_action('equip_preset_load_0', gs, renderer, screen, None))
        self.assertIsNotNone(p.equipped_items.get('weapon'))
        self.assertIn('已切换装备预设 1', gs.equip_notice_text)
        # 越界索引安全失败
        dispatch_action('equip_preset_load_9', gs, renderer, screen, None)
        self.assertIn('无效', gs.equip_notice_text)


class RuneReforgeTests(unittest.TestCase):
    def test_reroll_epic_rune_keeps_slots_and_updates_equipped_stats(self):
        p = Player('测试', 'warrior')
        p.gold = 5000
        rune = create_rune_instance('flame', 1, rarity='epic', level=3)
        self.assertEqual(get_rune_level(rune), 3)
        unlocked = [a for a in rune['affixes'] if a.get('unlocked')]
        self.assertEqual(len(unlocked), 1)
        slot_levels = [a.get('unlock_level') for a in rune['affixes']]
        p.runes = [rune]
        ok, _ = equip_rune(p, 0)
        self.assertTrue(ok)
        equipped = p.equipped_runes[0]

        cost = get_rune_affix_reroll_cost(equipped)
        self.assertGreater(cost, 0)
        ok, msg, spent = reroll_rune_affixes(p, equipped)
        self.assertTrue(ok, msg)
        self.assertEqual(spent, cost)
        self.assertEqual(p.gold, 5000 - cost)
        self.assertIn('词条重铸完成', msg)
        # 槽位数量/解锁等级保留, 仍只有达到等级的词条解锁
        self.assertEqual([a.get('unlock_level') for a in equipped['affixes']], slot_levels)
        self.assertEqual(len([a for a in equipped['affixes'] if a.get('unlocked')]), 1)
        self.assertTrue(equipped['affixes'][0].get('unlocked'))
        self.assertFalse(equipped['affixes'][1].get('unlocked'))
        self.assertEqual(get_rune_level(equipped), 3)

        # 已装备符文属性对称更新: 与全新角色施加该符文贡献一致
        ref = Player('测试', 'warrior')
        apply_rune_contribution(ref, equipped, +1)
        self.assertEqual(p.attack, ref.attack)
        self.assertEqual(p.defense, ref.defense)
        self.assertEqual(p.max_hp, ref.max_hp)
        self.assertEqual(p.max_mp, ref.max_mp)
        self.assertEqual(p.element_dmg, ref.element_dmg)
        for key, value in vars(p).items():
            if key.startswith('_rune'):
                self.assertEqual(value, getattr(ref, key, 0), key)

    def test_reroll_fails_for_locked_or_poor_gold(self):
        p = Player('测试', 'warrior')
        p.gold = 0
        rare = create_rune_instance('flame', 1, rarity='rare')
        self.assertEqual(get_rune_affix_reroll_cost(rare), 0)
        ok, msg, cost = reroll_rune_affixes(p, rare)
        self.assertFalse(ok)
        self.assertEqual(cost, 0)
        self.assertIn('没有已解锁词条', msg)

        epic = create_rune_instance('flame', 1, rarity='epic', level=3)
        cost = get_rune_affix_reroll_cost(epic)
        self.assertGreater(cost, 0)
        ok, msg, _ = reroll_rune_affixes(p, epic)
        self.assertFalse(ok)
        self.assertIn('金币不足', msg)
        self.assertEqual(p.gold, 0)


class RunePresetTests(unittest.TestCase):
    def test_rune_preset_swap_keeps_inventory_and_resonance(self):
        p = Player('测试', 'warrior')
        flame = create_rune_instance('flame', 1, rarity='common')
        frost = create_rune_instance('frost', 1, rarity='common')
        shadow = create_rune_instance('shadow', 1, rarity='common')
        p.runes = [flame, frost, shadow]
        equip_rune(p, 0)  # flame
        equip_rune(p, 0)  # frost
        self.assertEqual(len(p.equipped_runes), 2)
        ok, msg = save_rune_preset(p, 0)
        self.assertTrue(ok, msg)

        # 切换当前佩戴为 shadow
        while p.equipped_runes:
            from runes import unequip_rune
            unequip_rune(p, 0)
        # 找到 shadow 并装备
        shadow_idx = next(i for i, r in enumerate(p.runes) if r.get('rune_type') == 'shadow')
        equip_rune(p, shadow_idx)
        self.assertEqual([r['rune_type'] for r in p.equipped_runes], ['shadow'])
        inv_before = list(p.runes)

        ok, msg = load_rune_preset(p, 0)
        self.assertTrue(ok, msg)
        self.assertIn('切换符文预设 1', msg)
        self.assertEqual(sorted(r['rune_type'] for r in p.equipped_runes), ['flame', 'frost'])
        # 消耗背包中的 flame/frost 原件, 切换前的 shadow 放回背包: 不复制符文
        self.assertEqual(len(p.runes), 1)
        self.assertEqual(sorted(r['rune_type'] for r in p.runes), ['shadow'])
        # 预设保持不变
        self.assertEqual(sorted(r['rune_type'] for r in p.rune_presets[0]),
                         ['flame', 'frost'])
        # 共鸣 2 件套 (不同符文 2 种) 生效
        bonus = get_rune_set_bonus(p.equipped_runes)
        self.assertEqual(bonus.get('crit_rate'), 3)
        self.assertEqual(bonus.get('dmg_reduction'), 3)
        ref = Player('测试', 'warrior')
        for r in p.equipped_runes:
            apply_rune_contribution(ref, r, +1)
        from runes import _apply_rune_set_delta
        _apply_rune_set_delta(ref, {}, bonus)
        self.assertEqual(p._rune_set_crit_rate, 3)
        self.assertEqual(p._rune_set_dmg_reduction, 3)
        self.assertEqual(p.attack, ref.attack)
        self.assertEqual(p.max_hp, ref.max_hp)

        # 重复读取同一预设不复制符文, 共鸣保持
        ok, _ = load_rune_preset(p, 0)
        self.assertTrue(ok)
        self.assertEqual(sorted(r['rune_type'] for r in p.equipped_runes), ['flame', 'frost'])
        self.assertEqual(len(p.runes), 1)
        self.assertEqual(p._rune_set_crit_rate, 3)

    def test_rune_preset_empty_and_actions(self):
        screen = ensure_screen((1280, 720))
        renderer = UIRenderer(screen)
        gs = make_game(0)
        gs.state = 'game'
        gs.active_menu = 'runes'
        p = gs.player
        ok, msg = load_rune_preset(p, 0)
        self.assertFalse(ok)
        self.assertIn('为空', msg)
        ok, msg = save_rune_preset(p, 0)
        self.assertFalse(ok)
        self.assertIn('没有装备', msg)

        p.runes = [create_rune_instance('flame', 1, rarity='common')]
        equip_rune(p, 0)
        self.assertTrue(dispatch_action('rune_preset_save_0', gs, renderer, screen, None))
        self.assertIn('已保存符文预设 1', gs.rune_notice_text)
        self.assertTrue(dispatch_action('rune_preset_save_1', gs, renderer, screen, None))
        self.assertIn('已保存符文预设 2', gs.rune_notice_text)
        from runes import unequip_rune
        unequip_rune(p, 0)
        self.assertTrue(dispatch_action('rune_preset_load_0', gs, renderer, screen, None))
        self.assertEqual(len(p.equipped_runes), 1)
        self.assertIn('已切换符文预设 1', gs.rune_notice_text)
        dispatch_action('rune_preset_load_9', gs, renderer, screen, None)
        self.assertIn('无效', gs.rune_notice_text)


class PresetSaveLoadTests(unittest.TestCase):
    def test_player_dict_roundtrip_presets(self):
        from save_manager import _player_from_dict, _player_to_dict
        p = Player('测试', 'warrior')
        p.gold = 5000
        weapon = _make_equipment('rare')
        equip_item(p, weapon)
        save_equipment_preset(p, 0)
        p.runes = [create_rune_instance('flame', 1, rarity='epic', level=3)]
        equip_rune(p, 0)
        save_rune_preset(p, 1)

        data = _player_to_dict(p)
        data = json.loads(json.dumps(data, ensure_ascii=False))
        ok, p2 = _player_from_dict(data)
        self.assertTrue(ok)
        self.assertIsNotNone(p2.equipment_presets[0])
        self.assertEqual(p2.equipment_presets[0]['weapon'].get('name'), weapon.get('name'))
        self.assertIsNone(p2.equipment_presets[1])
        self.assertIsNotNone(p2.rune_presets[1])
        self.assertEqual(p2.rune_presets[1][0].get('rune_type'), 'flame')
        self.assertIsNone(p2.rune_presets[0])
        # 读档后可直接读取预设
        ok, _ = load_equipment_preset(p2, 0)
        self.assertTrue(ok)
        ok, _ = load_rune_preset(p2, 1)
        self.assertTrue(ok)

    def test_old_save_without_presets_gets_empty_slots(self):
        from save_manager import _player_from_dict, _player_to_dict
        p = Player('测试', 'warrior')
        data = _player_to_dict(p)
        data.pop('equipment_presets', None)
        data.pop('rune_presets', None)
        ok, p2 = _player_from_dict(data)
        self.assertTrue(ok)
        self.assertEqual(p2.equipment_presets, [None, None])
        self.assertEqual(p2.rune_presets, [None, None])


class InventoryBulkTests(unittest.TestCase):
    def _make_bulk_game(self):
        gs = make_game(0)
        gs.state = 'inventory'
        gs.player.gold = 100
        common = _make_equipment('common')
        common['sell_price'] = 30
        uncommon = _make_equipment('uncommon')
        uncommon['sell_price'] = 60
        rare = _make_equipment('rare')
        rare['sell_price'] = 200
        epic = _make_equipment('epic')
        epic['sell_price'] = 500
        potion = {'name': '药水', 'type': 'consumable', 'rarity': 'common', 'quantity': 2}
        gs.player.inventory = [common, uncommon, rare, epic, potion]
        return gs, common, uncommon, rare, epic, potion

    def test_bulk_sell_requires_confirm_and_only_common_uncommon(self):
        gs, common, uncommon, rare, epic, potion = self._make_bulk_game()
        targets = gs.get_bulk_equipment_targets()
        self.assertEqual(len(targets), 2)
        self.assertIn(common, targets)
        self.assertIn(uncommon, targets)

        self.assertTrue(dispatch_action('inventory_bulk_sell', gs, None, None, None))
        self.assertEqual(gs.inventory_bulk_confirm, 'sell')
        # 未确认前不产生变化
        self.assertEqual(gs.player.gold, 100)
        self.assertEqual(len(gs.player.inventory), 5)

        self.assertTrue(dispatch_action('inventory_bulk_confirm_cancel', gs, None, None, None))
        self.assertIsNone(gs.inventory_bulk_confirm)
        self.assertEqual(gs.player.gold, 100)
        self.assertEqual(len(gs.player.inventory), 5)

        self.assertTrue(dispatch_action('inventory_bulk_sell', gs, None, None, None))
        self.assertTrue(dispatch_action('inventory_bulk_confirm_yes', gs, None, None, None))
        self.assertIsNone(gs.inventory_bulk_confirm)
        self.assertEqual(gs.player.gold, 100 + 30 + 60)
        self.assertEqual(gs.player.inventory, [rare, epic, potion])

    def test_bulk_dismantle_requires_confirm_and_gives_essence(self):
        gs, common, uncommon, rare, epic, potion = self._make_bulk_game()
        expected_essence = get_dismantle_essence(common) + get_dismantle_essence(uncommon)
        self.assertGreater(expected_essence, 0)
        self.assertTrue(dispatch_action('inventory_bulk_dismantle', gs, None, None, None))
        self.assertEqual(gs.inventory_bulk_confirm, 'dismantle')
        self.assertEqual(len(gs.player.inventory), 5)
        self.assertTrue(dispatch_action('inventory_bulk_confirm_yes', gs, None, None, None))
        self.assertIsNone(gs.inventory_bulk_confirm)
        others = [it for it in gs.player.inventory if it.get('id') != 'forge_essence']
        self.assertEqual(others, [rare, epic, potion])
        essence_items = [it for it in gs.player.inventory if it.get('id') == 'forge_essence']
        self.assertEqual(len(essence_items), 1)
        self.assertEqual(essence_items[0].get('quantity'), expected_essence)

    def test_bulk_respects_filter_and_empty_state(self):
        gs, common, uncommon, rare, epic, potion = self._make_bulk_game()
        gs.inventory_filter = 'consumable'
        self.assertEqual(gs.get_bulk_equipment_targets(), [])
        self.assertTrue(dispatch_action('inventory_bulk_sell', gs, None, None, None))
        self.assertIsNone(gs.inventory_bulk_confirm)
        self.assertEqual(len(gs.player.inventory), 5)

        gs.inventory_filter = 'all'
        gs.player.inventory = [rare, epic, potion]
        self.assertTrue(dispatch_action('inventory_bulk_dismantle', gs, None, None, None))
        self.assertIsNone(gs.inventory_bulk_confirm)
        self.assertEqual(len(gs.player.inventory), 3)

    def test_bulk_ui_buttons_and_confirm_modal(self):
        screen = ensure_screen((800, 600))
        renderer = UIRenderer(screen)
        gs, *_ = self._make_bulk_game()
        renderer.render(gs, 0.016, 60)
        actions = [b['action'] for b in renderer.buttons]
        self.assertIn('inventory_bulk_sell', actions)
        self.assertIn('inventory_bulk_dismantle', actions)
        _assert_rects_in_screen(self, renderer.buttons, 800, 600)

        dispatch_action('inventory_bulk_sell', gs, renderer, screen, None)
        renderer.render(gs, 0.016, 60)
        actions = [b['action'] for b in renderer.buttons]
        self.assertEqual(sorted(actions),
                         ['inventory_bulk_confirm_cancel', 'inventory_bulk_confirm_yes'])
        _assert_rects_in_screen(self, renderer.buttons, 800, 600)
        dispatch_action('inventory_bulk_confirm_cancel', gs, renderer, screen, None)

        screen2 = ensure_screen((1600, 900))
        renderer2 = UIRenderer(screen2)
        renderer2.render(gs, 0.016, 60)
        _assert_rects_in_screen(self, renderer2.buttons, 1600, 900)


class RuneReforgeUITests(unittest.TestCase):
    def test_rune_screen_has_preset_and_reroll_buttons(self):
        screen = ensure_screen((800, 600))
        renderer = UIRenderer(screen)
        gs = make_game(0)
        gs.state = 'game'
        gs.active_menu = 'runes'
        p = gs.player
        p.gold = 5000
        p.runes = [create_rune_instance('frost', 1, rarity='epic', level=3)]
        p.equipped_runes = [create_rune_instance('flame', 1, rarity='epic', level=3)]
        renderer.render(gs, 0.016, 60)
        actions = [b['action'] for b in renderer.buttons]
        for action in ('rune_preset_save_0', 'rune_preset_save_1',
                       'rune_preset_load_0', 'rune_preset_load_1',
                       'rune_reroll_eq_0', 'rune_reroll_bag_0',
                       'rune_upgrade_eq_0', 'rune_unequip_0',
                       'rune_upgrade_bag_0', 'rune_salvage_0'):
            self.assertIn(action, actions)
        _assert_rects_in_screen(self, renderer.buttons, 800, 600)

        cost = get_rune_affix_reroll_cost(p.runes[0])
        self.assertTrue(dispatch_action('rune_reroll_bag_0', gs, renderer, screen, None))
        self.assertEqual(p.gold, 5000 - cost)
        self.assertIn('词条重铸完成', gs.rune_notice_text)
        renderer.render(gs, 0.016, 60)
        _assert_rects_in_screen(self, renderer.buttons, 800, 600)

        screen2 = ensure_screen((1600, 900))
        renderer2 = UIRenderer(screen2)
        renderer2.render(gs, 0.016, 60)
        self.assertIn('rune_reroll_eq_0', [b['action'] for b in renderer2.buttons])
        _assert_rects_in_screen(self, renderer2.buttons, 1600, 900)

    def test_tooltip_shows_reroll_cost_and_salvage_info(self):
        screen = ensure_screen((1280, 720))
        renderer = UIRenderer(screen)
        gs = make_game(0)
        gs.state = 'game'
        gs.active_menu = 'runes'
        rune = create_rune_instance('flame', 1, rarity='epic', level=3)
        gs.player.equipped_runes = [rune]
        renderer.render(gs, 0.016, 60)
        card = next(b['rect'] for b in renderer.buttons
                    if b['action'].startswith('rune_upgrade_eq_'))
        renderer.mouse_pos = card.center
        renderer.render(gs, 0.016, 60)
        joined = '\n'.join(renderer.rune_tooltip_lines)
        self.assertIn('重铸词条需', joined)
        self.assertIn('分解可得', joined)


if __name__ == '__main__':
    unittest.main()
