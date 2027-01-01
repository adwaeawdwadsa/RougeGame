# -*- coding: utf-8 -*-
"""地区专属内容测试：专属敌人/元素绑定、地区事件、地区首领、声望兑换与存档同步。"""
import os
import random
import tempfile
import unittest
from unittest import mock

import save_manager
from tests.helpers import make_game
from character import get_random_enemy, ENEMY_CONFIG
from items import create_item_instance, generate_region_equipment
from random_events import (REGION_EVENTS, get_random_event,
                           should_trigger_region_event)
from runes import RUNE_TEMPLATES
from world_map import (REGIONS, REGION_ORDER, REGION_BOSS_KILL_STEP,
                       apply_region_elements_to_enemy, travel_to_region,
                       add_region_reputation, get_region_reputation,
                       get_region_exchange_offers, exchange_region_offer,
                       get_region_material_count, get_region_boss_progress,
                       create_region_boss_enemy)
from game_commands import apply_command
from net.sync import serialize_game_state, deserialize_game_state


REGION_IDS = [r for r in REGION_ORDER if r != 'main']


class RegionContentTests(unittest.TestCase):
    def _region_game(self, rid='forest', floor=20):
        gs = make_game(0)
        gs.dungeon_floor = floor
        gs.map_unlocked = True
        ok, _ = travel_to_region(gs, rid)
        self.assertTrue(ok)
        return gs

    def test_region_definitions_have_exclusive_content(self):
        for rid in REGION_IDS:
            region = REGIONS[rid]
            pool = region.get('enemy_pool') or []
            self.assertGreaterEqual(len(pool), 3, rid)
            self.assertLessEqual(len(pool), 5, rid)
            for img in pool:
                self.assertIn(img, ENEMY_CONFIG, f'{rid} 敌人素材 {img} 不存在')
            self.assertTrue(region.get('elements'), rid)
            self.assertTrue(region.get('elite_elements'), rid)
            self.assertTrue(region.get('mini_boss'), rid)
            self.assertTrue(region.get('material_id'), rid)
            self.assertTrue(region.get('set_id'), rid)
            self.assertTrue(region.get('rune_type'), rid)
            events = REGION_EVENTS.get(rid) or []
            self.assertGreaterEqual(len(events), 6, rid)
            self.assertLessEqual(len(events), 8, rid)
            for ev in events:
                self.assertEqual(ev.region_id, rid)
                self.assertGreaterEqual(len(ev.choices), 1)
                self.assertTrue(ev.title)

    def test_new_region_exclusive_assets_defined(self):
        from items import ITEMS
        from set_effects import EQUIPMENT_SETS
        for rid in ('desert', 'ocean', 'sky'):
            region = REGIONS[rid]
            self.assertIn(region['material_id'], ITEMS, rid)
            self.assertIn(region['set_id'], EQUIPMENT_SETS, rid)
            self.assertTrue(RUNE_TEMPLATES.get(region['rune_type']), rid)
            self.assertTrue(region.get('flavor'), rid)

    def test_region_enemy_pool_and_theme_elements(self):
        gs = self._region_game('volcano', floor=25)
        pool = REGIONS['volcano']['enemy_pool']
        region = REGIONS['volcano']
        random.seed(7)
        for _ in range(20):
            enemy = get_random_enemy(25, 'normal', region_id='volcano')
            self.assertIn(enemy.image_name, pool)
            self.assertEqual(enemy.elements, region['elements'])
        # 精英化后绑定为地区双元素
        random.seed(8)
        gs.start_battle()
        gs._upgrade_enemy_to_elite(gs.current_enemy)
        apply_region_elements_to_enemy(gs.current_enemy, 'volcano')
        self.assertEqual(gs.current_enemy.elements, region['elite_elements'][:2])
        self.assertEqual(len(gs.current_enemy.elements), 2)
        # 主塔仍使用全局普通池，不强制绑定地区元素
        random.seed(9)
        main_enemy = get_random_enemy(10, 'normal')
        self.assertIsNotNone(main_enemy)
        self.assertLessEqual(len(main_enemy.elements), 1)

    def test_region_events_pool_and_trigger(self):
        for rid in REGION_IDS:
            for _ in range(10):
                ev = get_random_event(20, region_id=rid)
                self.assertEqual(ev.region_id, rid)
                self.assertIn(ev, REGION_EVENTS[rid])
        # 地区探索在触发判定成功时打开地区事件
        gs = self._region_game('crypt', floor=35)
        random.seed(1)
        with mock.patch('random_events.random.random', return_value=0.01):
            self.assertTrue(should_trigger_region_event(gs))
            result = apply_command(gs, {'type': 'explore_step'})
        self.assertTrue(result.ok)
        self.assertEqual(result.code, 'random_event_triggered')
        self.assertIsNotNone(gs.pending_random_event)
        self.assertEqual(gs.pending_random_event.region_id, 'crypt')

    def test_region_event_effects_grant_progress(self):
        for rid in REGION_IDS:
            region = REGIONS[rid]
            floor = max(25, int(region.get('unlock_floor', 25) or 25))
            for ev in REGION_EVENTS[rid]:
                for choice in ev.choices:
                    gs = self._region_game(rid, floor=floor)
                    gs.player.max_hp = gs.player.hp = 10000
                    gs.player.gold = 5000
                    choice['effect'](gs.player, gs)
                    # 事件应正常返回文本，且不出现负血量/负金币
                    self.assertGreaterEqual(gs.player.hp, 1)
                    self.assertGreaterEqual(gs.player.gold, 0)
            # 至少有一个事件能给到地区材料或声望
            gs = self._region_game(rid, floor=floor)
            ev = next(e for e in REGION_EVENTS[rid] if e.id.endswith('_gather'))
            ev.choices[0]['effect'](gs.player, gs)
            self.assertGreaterEqual(get_region_reputation(gs.player, rid), 5)
            self.assertGreaterEqual(get_region_material_count(gs.player, region['material_id']), 1)

    def test_region_boss_spawn_and_rewards(self):
        gs = self._region_game('forest', floor=20)
        gs.region_kills = REGION_BOSS_KILL_STEP - 1
        gs.start_battle()
        self.assertFalse(gs.current_enemy.is_region_boss)
        gs.end_battle(victory=True)
        self.assertEqual(gs.region_kills, REGION_BOSS_KILL_STEP)
        self.assertTrue(gs.region_boss_pending)
        _, remain = get_region_boss_progress(gs)
        self.assertEqual(remain, 0)

        # 下一次探索迎战地区首领
        gs.start_battle()
        boss = gs.current_enemy
        self.assertTrue(boss.is_boss)
        self.assertTrue(boss.is_region_boss)
        self.assertEqual(boss.region_id, 'forest')
        self.assertEqual(boss.elements, REGIONS['forest']['elite_elements'][:2])
        self.assertIn('地区首领', boss.name)
        self.assertGreaterEqual(len(boss.elements), 2)

        before_items = len(gs.player.inventory)
        before_runes = len(gs.player.runes)
        gs.end_battle(victory=True)
        self.assertFalse(gs.region_boss_pending)
        self.assertEqual(gs.player.region_boss_defeated.get('forest'), 1)
        self.assertGreaterEqual(get_region_reputation(gs.player, 'forest'), 20)
        region_items = [it for it in gs.player.inventory[before_items:]
                        if it.get('region_exclusive') == 'forest']
        self.assertTrue(region_items)
        self.assertTrue(any(it.get('set_id') == 'venom' for it in region_items))
        new_runes = gs.player.runes[before_runes:]
        self.assertTrue(any(r.get('rune_type') == 'earth' for r in new_runes))
        self.assertGreaterEqual(get_region_material_count(gs.player, 'forest_spore'), 3)

    def test_region_exchange_equipment_rune_supply(self):
        gs = self._region_game('crypt', floor=35)
        p = gs.player
        # 资源不足时失败
        ok, msg, _ = exchange_region_offer(gs, p, 'crypt', 'equipment')
        self.assertFalse(ok)
        self.assertIn('声望不足', msg)
        # 准备资源
        add_region_reputation(p, 'crypt', 200)
        p.inventory.append(create_item_instance('crypt_dust', quantity=20))
        # 装备兑换
        ok, msg, _ = exchange_region_offer(gs, p, 'crypt', 'equipment')
        self.assertTrue(ok)
        eq = [it for it in p.inventory if it.get('region_exclusive') == 'crypt'][-1]
        self.assertEqual(eq.get('set_id'), 'shadow')
        self.assertGreater(eq.get('element_dmg', {}).get('shadow', 0), 0)
        self.assertIn('暗影墓园', eq.get('name', ''))
        self.assertEqual(get_region_reputation(p, 'crypt'), 170)
        # 符文兑换
        before_runes = len(p.runes)
        ok, msg, _ = exchange_region_offer(gs, p, 'crypt', 'rune')
        self.assertTrue(ok)
        self.assertEqual(len(p.runes), before_runes + 1)
        self.assertEqual(p.runes[-1].get('rune_type'), 'shadow')
        self.assertEqual(get_region_reputation(p, 'crypt'), 120)
        # 补给兑换
        before_gold = p.gold
        before_mat = get_region_material_count(p, 'crypt_dust')
        ok, msg, _ = exchange_region_offer(gs, p, 'crypt', 'supply')
        self.assertTrue(ok)
        self.assertEqual(get_region_material_count(p, 'crypt_dust'), before_mat + 2)
        self.assertGreater(p.gold, before_gold)
        # 命令通道也可执行兑换
        add_region_reputation(p, 'crypt', 30)
        p.inventory.append(create_item_instance('crypt_dust', quantity=4))
        res = apply_command(gs, {'type': 'region_exchange',
                                 'region_id': 'crypt', 'offer_id': 'equipment'})
        self.assertTrue(res.ok)

    def test_region_progress_saved_and_synced(self):
        gs = self._region_game('highland', floor=25)
        p = gs.player
        add_region_reputation(p, 'highland', 37)
        p.region_boss_defeated['highland'] = 2
        gs.region_boss_pending = True
        p.inventory.append(create_item_instance('highland_shard', quantity=3))

        # 网络快照往返
        gs.state = 'game'
        snapshot = serialize_game_state(gs)
        self.assertEqual(snapshot['state']['region_boss_pending'], True)
        guest = make_game(0)
        deserialize_game_state(guest, snapshot)
        self.assertTrue(guest.region_boss_pending)
        self.assertEqual(guest.player.region_reputation.get('highland'), 37)
        self.assertEqual(guest.player.region_boss_defeated.get('highland'), 2)

        # 存档往返(使用临时存档目录避免影响本地存档)
        old_dir = save_manager.SAVE_DIR
        with tempfile.TemporaryDirectory() as tmp:
            save_manager.SAVE_DIR = tmp
            try:
                gs.state = 'game'
                ok, _path = save_manager.save_game(gs, 0)
                self.assertTrue(ok)
                loaded = make_game(0)
                ok, _msg = save_manager.load_game(loaded, 0)
                self.assertTrue(ok)
                self.assertEqual(loaded.current_region, 'highland')
                self.assertTrue(loaded.region_boss_pending)
                self.assertEqual(loaded.player.region_reputation.get('highland'), 37)
                self.assertEqual(loaded.player.region_boss_defeated.get('highland'), 2)
                self.assertGreaterEqual(get_region_material_count(loaded.player, 'highland_shard'), 3)
            finally:
                save_manager.SAVE_DIR = old_dir

    def test_region_boss_creation_for_all_regions(self):
        random.seed(12)
        for rid in REGION_IDS:
            gs = make_game(0)
            gs.dungeon_floor = REGIONS[rid]['unlock_floor']
            boss = create_region_boss_enemy(rid, gs.dungeon_floor, 'normal', gs.player)
            self.assertIsNotNone(boss, rid)
            self.assertTrue(boss.is_region_boss)
            self.assertEqual(boss.elements, REGIONS[rid]['elite_elements'][:2])
            self.assertTrue(RUNE_TEMPLATES.get(REGIONS[rid]['rune_type']))


if __name__ == '__main__':
    unittest.main()
