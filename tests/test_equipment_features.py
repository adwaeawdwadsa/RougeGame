# -*- coding: utf-8 -*-
import unittest
from unittest.mock import patch

from tests.helpers import ensure_screen, make_game

from action_dispatch import dispatch_action
from character import Player
from items import (ITEMS, auto_equip_best, create_item_instance, drop_random_item,
                   get_equip_allowed_classes, get_equipment_score, is_weapon_usable_by_class,
                   roll_rarity)
from ui import UIRenderer


class EquipmentFeatureTests(unittest.TestCase):
    def _find_weapon(self, usable_by):
        for item_id, data in ITEMS.items():
            if data.get('type') == 'equipment' and data.get('slot') == 'weapon':
                if is_weapon_usable_by_class(data, usable_by):
                    return item_id
        return None

    def test_equipment_score_and_class_restriction(self):
        weapon_id = self._find_weapon('warrior')
        self.assertIsNotNone(weapon_id)
        weak = create_item_instance(weapon_id)
        strong = create_item_instance(weapon_id)
        strong['stats'] = dict(strong.get('stats') or {})
        strong['stats']['attack'] = strong['stats'].get('attack', 0) + 200
        strong['rarity'] = 'legendary'
        self.assertGreater(get_equipment_score(strong), get_equipment_score(weak))

        # 不可穿戴职业评分为 -1
        other_class = None
        for class_key in ('priest', 'necromancer', 'ranger', 'assassin'):
            allowed = get_equip_allowed_classes(weak)
            if allowed and class_key not in allowed:
                other_class = class_key
                break
        if other_class:
            self.assertEqual(get_equipment_score(weak, player_class=other_class), -1)

    def test_auto_equip_best_equips_upgrade_and_is_idempotent(self):
        gs = make_game()
        player = gs.player
        weapon_id = self._find_weapon(player.char_class)
        self.assertIsNotNone(weapon_id)
        strong = create_item_instance(weapon_id)
        strong['stats'] = dict(strong.get('stats') or {})
        strong['stats']['attack'] = strong['stats'].get('attack', 0) + 500
        strong['rarity'] = 'legendary'
        weak = create_item_instance(weapon_id)
        weak['stats'] = dict(weak.get('stats') or {})
        weak['stats']['attack'] = 0
        weak['rarity'] = 'common'
        player.inventory.extend([weak, strong])

        changes = auto_equip_best(player)
        self.assertTrue(changes)
        self.assertIs(player.equipped_items.get('weapon'), strong)
        self.assertIn(weak, player.inventory)
        self.assertNotIn(strong, player.inventory)
        # 已是最优后再调用不会重复换装
        self.assertEqual(auto_equip_best(player), [])

    def test_drop_random_item_region_modifiers(self):
        # floor=1 普通掉率 0.28; random=0.4 时默认不掉, drop_mult=2.0 时掉落
        with patch('items.random.random', return_value=0.4):
            self.assertIsNone(drop_random_item(1, player_class='warrior', drop_mult=1.0))
            item = drop_random_item(1, player_class='warrior', drop_mult=2.0)
            self.assertIsNotNone(item)

        # 稀有度偏移: 同一随机值下更高 bonus 得到更高稀有度
        with patch('items.random.random', return_value=0.5):
            base_rarity = roll_rarity(0.0)
            boosted_rarity = roll_rarity(0.4)
        order = ['common', 'uncommon', 'rare', 'epic', 'legendary', 'divine']
        self.assertGreater(order.index(boosted_rarity), order.index(base_rarity))

    def test_auto_equip_action_and_equipment_screen_button(self):
        screen = ensure_screen((1280, 720))
        renderer = UIRenderer(screen)
        gs = make_game()
        gs.state = 'game'
        gs.active_menu = 'equipment'
        weapon_id = self._find_weapon(gs.player.char_class)
        strong = create_item_instance(weapon_id)
        strong['stats'] = dict(strong.get('stats') or {})
        strong['stats']['attack'] = strong['stats'].get('attack', 0) + 500
        strong['rarity'] = 'legendary'
        gs.player.inventory.append(strong)

        renderer.render(gs, 0.016, 60)
        actions = [b['action'] for b in renderer.buttons]
        self.assertIn('equip_auto_best', actions)
        self.assertTrue(dispatch_action('equip_auto_best', gs, renderer, screen, None))
        self.assertIs(gs.player.equipped_items.get('weapon'), strong)
        self.assertTrue(gs.equip_notice_text)
        # 带提示再次渲染不报错
        renderer.render(gs, 0.016, 60)


if __name__ == '__main__':
    unittest.main()
