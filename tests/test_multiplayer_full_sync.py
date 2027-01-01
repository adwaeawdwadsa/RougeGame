# -*- coding: utf-8 -*-
"""多人联机全面适配回归测试：本地界面隔离、权威命令、占卜同步、联机保护、全队共享效果。"""
import time
import unittest

from tests.helpers import make_game

from action_dispatch import dispatch_action, is_in_multiplayer
from events import EventSystem
from game_commands import apply_command
from game_state import GameState
from multiplayer_session import connect_client, start_host, start_multiplayer_game
from room_system import execute_room_effect


def _wait_until(predicate, timeout=5.0, interval=0.02):
    deadline = time.time() + timeout
    while time.time() < deadline:
        if predicate():
            return True
        time.sleep(interval)
    return predicate()


class MultiplayerFullSyncTests(unittest.TestCase):
    def setUp(self):
        self._servers = []
        self._clients = []

    def tearDown(self):
        for client in self._clients:
            try:
                client.close()
            except Exception:
                pass
        for server in self._servers:
            try:
                server.stop()
            except Exception:
                pass

    def _setup_session(self, host_class=0):
        gs = make_game(host_class)
        gs.state = 'game'
        server = start_host(gs, host='127.0.0.1', port=0, max_clients=2)
        self._servers.append(server)
        guest_state = GameState(event_system=EventSystem())
        client = connect_client(guest_state, '127.0.0.1', server.port, server.room_code,
                                name='客机玩家', class_name='priest')
        self._clients.append(client)
        client.set_ready(True)
        self.assertTrue(_wait_until(lambda: all(p.get('ready') for p in server.get_players())))
        self.assertTrue(start_multiplayer_game(gs))
        self.assertTrue(_wait_until(lambda: guest_state.state == 'game'))
        return gs, server, guest_state, client

    # ---------- 敌人元素快照同步 ----------
    def test_enemy_elements_roundtrip_in_snapshot(self):
        from character import Enemy
        from net.sync import serialize_game_state, deserialize_game_state
        gs = make_game(0)
        gs.state = 'game'
        enemy = Enemy('元素测试怪', 500, 50, 0, 5, 10, 10)
        enemy.elements = ['fire', 'ice']
        gs.current_enemy = enemy
        snapshot = serialize_game_state(gs)
        self.assertEqual(snapshot['current_enemy']['elements'], ['fire', 'ice'])

        guest = make_game(0)
        deserialize_game_state(guest, snapshot)
        self.assertEqual(guest.current_enemy.elements, ['fire', 'ice'])
        self.assertEqual(guest.current_enemy.get_element_names(), ['火焰', '冰霜'])

    def test_old_enemy_snapshot_without_elements_is_compatible(self):
        from character import Enemy
        from net.sync import serialize_game_state, deserialize_game_state
        gs = make_game(0)
        gs.state = 'game'
        enemy = Enemy('旧版怪物', 500, 50, 0, 5, 10, 10)
        gs.current_enemy = enemy
        snapshot = serialize_game_state(gs)
        # 模拟旧主机快照: 不包含 elements 字段
        snapshot['current_enemy'].pop('elements', None)

        guest = make_game(0)
        deserialize_game_state(guest, snapshot)
        self.assertIsNotNone(guest.current_enemy)
        self.assertEqual(guest.current_enemy.elements, [])
        self.assertEqual(guest.current_enemy.get_element_names(), [])
        # 旧快照敌人无元素时, 攻击玩家不应报错
        guest.player.max_hp = guest.player.hp = 99999
        guest.player.shield = 0
        guest.player.buffs = []
        _, data, msg = guest.current_enemy._normal_attack_action(guest.player)
        self.assertGreaterEqual(data.get('damage', 0), 1)
        self.assertNotIn('元素附伤', msg)

    # ---------- 本地界面隔离 ----------
    def test_host_opening_inventory_or_shop_does_not_open_on_client(self):
        gs, server, guest_state, client = self._setup_session()
        self.assertEqual(guest_state.state, 'game')
        gs.state = 'inventory'
        server.broadcast_state()
        time.sleep(0.15)
        self.assertEqual(guest_state.state, 'game')
        gs.state = 'shop'
        server.broadcast_state()
        time.sleep(0.15)
        self.assertEqual(guest_state.state, 'game')
        # 客机自己打开背包时, 主机切回 game 不应把客机关掉
        guest_state.state = 'inventory'
        gs.state = 'game'
        server.broadcast_state()
        self.assertTrue(_wait_until(lambda: gs.state == 'game'))
        time.sleep(0.15)
        self.assertEqual(guest_state.state, 'inventory')

    # ---------- 权威命令: 符文/装备/批量/商店 ----------
    def test_rune_equip_command_from_client_syncs(self):
        from runes import create_rune_instance, get_rune_types
        gs, server, guest_state, client = self._setup_session()
        guest = gs.players[client.actor_id]
        guest.runes = guest.runes or []
        rune = create_rune_instance(get_rune_types()[0], floor=1, rarity='common')
        guest.runes.append(rune)
        server.broadcast_state()
        self.assertTrue(_wait_until(lambda: len(guest_state.players[client.actor_id].runes) == 1))
        result = client.send_command({'type': 'rune_equip', 'index': 0}, timeout=5.0)
        self.assertTrue(result.ok, result.message)
        self.assertEqual(len(guest.equipped_runes), 1)
        self.assertTrue(_wait_until(
            lambda: len(guest_state.players[client.actor_id].equipped_runes) == 1))

    def test_equipment_unequip_and_auto_best_commands(self):
        from items import get_random_item_by_rarity, create_item_instance, equip_item
        gs, server, guest_state, client = self._setup_session()
        host = gs.player
        item_id = get_random_item_by_rarity('rare', player_class=getattr(host, 'char_class', None), class_bias=3.0)
        item = create_item_instance(item_id) if item_id else None
        if item is None or item.get('type') != 'equipment':
            self.skipTest('无法生成测试装备')
        host.inventory.append(item)
        ok, msg = equip_item(host, item)
        self.assertTrue(ok, msg)
        slot = item.get('slot') or next(iter(host.equipment.keys()))
        result = apply_command(gs, {'type': 'inventory_unequip', 'slot': slot})
        self.assertTrue(result.ok, result.message)
        self.assertIsNone(host.equipment.get(slot))
        result = apply_command(gs, {'type': 'equip_auto_best'})
        self.assertTrue(result.ok, result.message)

    def test_inventory_bulk_command_sell_and_dismantle(self):
        gs, server, guest_state, client = self._setup_session()
        host = gs.player
        from items import get_random_item_by_rarity, create_item_instance
        item_id = get_random_item_by_rarity('common', player_class=getattr(host, 'char_class', None), class_bias=3.0)
        common = create_item_instance(item_id) if item_id else None
        if common is None or common.get('type') != 'equipment':
            self.skipTest('无法生成普通装备')
        common['rarity'] = 'common'
        common['sell_price'] = 10
        host.inventory.append(common)
        gold_before = host.gold
        result = apply_command(gs, {'type': 'inventory_bulk', 'mode': 'sell', 'filter': 'all'})
        self.assertTrue(result.ok, result.message)
        self.assertGreater(host.gold, gold_before)
        self.assertNotIn(common, host.inventory)

    def test_shop_open_filter_and_refresh_commands_sync(self):
        gs, server, guest_state, client = self._setup_session()
        gs.shop_inventory = []
        gs._shop_base_inventory = []
        server.broadcast_state()
        self.assertTrue(_wait_until(lambda: not guest_state.shop_inventory))
        res = client.send_command({'type': 'shop_open'}, timeout=5.0)
        self.assertTrue(res.ok, res.message)
        self.assertTrue(gs.shop_inventory)
        self.assertTrue(_wait_until(lambda: len(guest_state.shop_inventory) == len(gs.shop_inventory)))
        res = client.send_command({'type': 'shop_filter', 'filter': 'weapon'}, timeout=5.0)
        self.assertTrue(res.ok, res.message)
        self.assertEqual(gs.shop_category_filter, 'weapon')
        self.assertTrue(_wait_until(
            lambda: guest_state.shop_category_filter == 'weapon'))
        self.assertTrue(_wait_until(
            lambda: [i.get('name') for i in guest_state.shop_inventory]
            == [i.get('name') for i in gs.shop_inventory]))
        gs.players[client.actor_id].gold = 5000
        gold_before = gs.players[client.actor_id].gold
        res = client.send_command({'type': 'shop_refresh', 'cost': 100}, timeout=5.0)
        self.assertTrue(res.ok, res.message)
        self.assertEqual(gs.players[client.actor_id].gold, gold_before - 100)

    # ---------- 占卜同步 ----------
    def test_npc_divination_available_on_client(self):
        gs, server, guest_state, client = self._setup_session()
        guest = gs.players[client.actor_id]
        guest.gold = 9999
        dispatch_action('npc_open_dialogue', guest_state, None, None, None)
        dispatch_action('npc_open_divination', guest_state, None, None, None)
        self.assertTrue(_wait_until(lambda: guest_state.npc_dialogue_stage == 'divination'))
        self.assertEqual(len(guest_state.npc_divination_cards), len(gs.npc_divination_cards))
        self.assertGreater(len(guest_state.npc_divination_cards), 0)
        dispatch_action('npc_pick_0', guest_state, None, None, None)
        self.assertTrue(_wait_until(lambda: guest_state.npc_dialogue_stage == 'result'))
        self.assertIsNotNone(guest_state.npc_pending_blessing)
        self.assertIsNotNone(guest.npc_blessing)
        self.assertTrue(guest_state.npc_notice_text)

    # ---------- 联机保护 ----------
    def test_save_load_blocked_in_multiplayer(self):
        gs, server, guest_state, client = self._setup_session()
        self.assertTrue(is_in_multiplayer(gs))
        self.assertTrue(is_in_multiplayer(guest_state))
        guest_state.state = 'pause_menu'
        guest_state.active_menu = None
        dispatch_action('pause_menu_save', guest_state, None, None, None)
        self.assertEqual(guest_state.state, 'pause_menu')
        dispatch_action('pause_menu_load', guest_state, None, None, None)
        self.assertEqual(guest_state.state, 'pause_menu')
        logs = [m[0] for m in guest_state.log_messages]
        self.assertTrue(any('仅房主可以保存联机存档' in m for m in logs))
        self.assertTrue(any('仅房主可以读取联机存档' in m for m in logs))
        self.assertIsNone(guest_state.active_menu)

    def test_reset_to_main_menu_stops_session(self):
        gs, server, guest_state, client = self._setup_session()
        self.assertIsNotNone(gs.mp_server)
        gs.reset_to_main_menu()
        self.assertIsNone(gs.mp_server)
        self.assertFalse(server._running)
        self.assertEqual(gs.state, 'main_menu')
        self.assertFalse(is_in_multiplayer(gs))

    def test_ending_continue_command(self):
        gs, server, guest_state, client = self._setup_session()
        gs.state = 'ending'
        gs.ending_type = 'true'
        server.broadcast_state()
        self.assertTrue(_wait_until(lambda: guest_state.state == 'ending'))
        dispatch_action('ending_continue', guest_state, None, None, None)
        self.assertTrue(_wait_until(lambda: gs.state == 'game'))
        self.assertTrue(_wait_until(lambda: guest_state.state == 'game'))

    # ---------- 全队共享: 房间/事件/悬赏 ----------
    def test_shared_rooms_apply_to_all_players(self):
        gs = make_game(0)
        gs.add_player('player_2', char_class='priest', name='牧师队友')
        host, ally = gs.player, gs.players['player_2']
        for p in (host, ally):
            p.hp = max(1, p.max_hp // 2)
            p.mp = 0
        execute_room_effect('rest', host, gs)
        for p in (host, ally):
            self.assertGreater(p.hp, p.max_hp // 2)
            self.assertGreater(p.mp, 0)
        exp_before = [p.exp for p in (host, ally)]
        lvl_before = [p.level for p in (host, ally)]
        execute_room_effect('library', host, gs)
        # 升级时经验会扣除升级所需值, 因此以"等级提升或经验增加"判定获得经验
        self.assertTrue(host.level > lvl_before[0] or host.exp > exp_before[0])
        self.assertTrue(ally.level > lvl_before[1] or ally.exp > exp_before[1])

    def test_shared_random_events_apply_to_all_players(self):
        import random_events
        gs = make_game(0)
        gs.add_player('player_2', char_class='priest', name='牧师队友')
        host, ally = gs.player, gs.players['player_2']
        gold_before = (host.gold, ally.gold)
        random_events._effect_gold_find(host, gs)
        self.assertGreater(host.gold, gold_before[0])
        self.assertGreater(ally.gold, gold_before[1])
        hp_before = (host.hp, ally.hp)
        random_events._effect_trap(host, gs)
        self.assertLess(host.hp, hp_before[0])
        self.assertLess(ally.hp, hp_before[1])
        host.add_status('atk_up', 30, 5, '测试')
        ally.add_status('atk_up', 30, 5, '测试')
        random_events._effect_sharpen_weapon(host, gs)
        self.assertTrue(host.has_status('atk_up'))
        self.assertTrue(ally.has_status('atk_up'))

    def test_village_quest_reward_all_players(self):
        gs = make_game(0)
        gs.add_player('player_2', char_class='priest', name='牧师队友')
        host, ally = gs.player, gs.players['player_2']
        gs.ensure_village_quest()
        self.assertIsNotNone(gs.village_quest)
        gs.village_quest['kills'] = gs.village_quest['target_kills']
        gs.village_quest['claimed'] = False
        host_gold, ally_gold = host.gold, ally.gold
        ok, msg, gold, shards = gs.claim_village_quest()
        self.assertTrue(ok, msg)
        self.assertEqual(host.gold, host_gold + gold)
        self.assertEqual(ally.gold, ally_gold + gold)
        self.assertIn('全队', msg)

    # ---------- 成就/图鉴同步 ----------
    def test_achievements_and_bestiary_sync_to_client(self):
        gs, server, guest_state, client = self._setup_session()
        from achievements import AchievementManager
        from bestiary import BestiaryManager
        ach_mgr = AchievementManager.get()
        best_mgr = BestiaryManager.get()
        old_progress = dict(getattr(ach_mgr, 'progress', {}))
        old_unlocked = dict(getattr(ach_mgr, 'unlocked', {}))
        old_enemies = dict(getattr(best_mgr, 'enemies_encountered', {}))
        try:
            ach_mgr.progress = dict(old_progress)
            ach_mgr.progress['test_ach'] = 3
            ach_mgr.unlocked = dict(old_unlocked)
            best_mgr.enemies_encountered = dict(old_enemies)
            best_mgr.enemies_encountered['test_enemy'] = 2
            server.broadcast_state()
            self.assertTrue(_wait_until(
                lambda: AchievementManager.get().progress.get('test_ach') == 3))
            self.assertEqual(BestiaryManager.get().enemies_encountered.get('test_enemy'), 2)
        finally:
            ach_mgr.progress = old_progress
            ach_mgr.unlocked = old_unlocked
            best_mgr.enemies_encountered = old_enemies


if __name__ == '__main__':
    unittest.main()
