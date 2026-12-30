# -*- coding: utf-8 -*-
"""多人联机互赠装备/金币功能测试。"""
import time
import unittest

from tests.helpers import ensure_screen, make_game

from action_dispatch import dispatch_action
from events import EventSystem
from game_commands import apply_command
from game_state import GameState
from multiplayer_session import connect_client, start_host, start_multiplayer_game
from ui import UIRenderer


def _wait_until(predicate, timeout=5.0, interval=0.02):
    deadline = time.time() + timeout
    while time.time() < deadline:
        if predicate():
            return True
        time.sleep(interval)
    return predicate()


def _make_equipment(player, rarity='rare'):
    from items import get_random_item_by_rarity, create_item_instance
    item_id = get_random_item_by_rarity(
        rarity, player_class=getattr(player, 'char_class', None), class_bias=3.0)
    item = create_item_instance(item_id) if item_id else None
    if item is None:
        item = {'id': 'test_sword', 'name': '测试之剑', 'type': 'equipment',
                'slot': 'weapon', 'rarity': rarity, 'attack': 5}
    item['type'] = 'equipment'
    return item


def _make_consumable():
    return {'id': 'test_potion', 'name': '测试药水', 'type': 'consumable',
            'rarity': 'common', 'quantity': 1, 'heal': 10}


class MultiplayerGiftingTests(unittest.TestCase):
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

    def _make_coop(self):
        gs = make_game(0)
        gs.add_player('player_2', char_class='priest', name='牧师队友')
        return gs, gs.player, gs.players['player_2']

    def _setup_session(self):
        gs = make_game(0)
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

    # ---------- 金币赠送命令 ----------
    def test_gift_gold_command_success_and_validation(self):
        gs, host, ally = self._make_coop()
        host.gold, ally.gold = 500, 100
        res = apply_command(gs, {'type': 'gift_gold', 'target_actor_id': 'player_2', 'amount': 200})
        self.assertTrue(res.ok, res.message)
        self.assertEqual((host.gold, ally.gold), (300, 300))
        self.assertIn('赠送', res.message)
        # 各种非法情况
        self.assertFalse(apply_command(gs, {'type': 'gift_gold', 'target_actor_id': 'player', 'amount': 10}).ok)
        self.assertFalse(apply_command(gs, {'type': 'gift_gold', 'target_actor_id': 'player_2', 'amount': 0}).ok)
        self.assertFalse(apply_command(gs, {'type': 'gift_gold', 'target_actor_id': 'player_2', 'amount': 99999}).ok)
        self.assertFalse(apply_command(gs, {'type': 'gift_gold', 'target_actor_id': 'ghost', 'amount': 10}).ok)
        ally.hp = 0
        ally.is_alive = False
        self.assertFalse(apply_command(gs, {'type': 'gift_gold', 'target_actor_id': 'player_2', 'amount': 10}).ok)

    def test_gift_gold_blocked_in_single_player(self):
        gs = make_game(0)
        gs.player.gold = 500
        res = apply_command(gs, {'type': 'gift_gold', 'target_actor_id': 'player_2', 'amount': 10})
        self.assertFalse(res.ok)
        self.assertEqual(res.code, 'not_multiplayer')

    # ---------- 装备赠送命令 ----------
    def test_gift_item_moves_equipment_to_target(self):
        gs, host, ally = self._make_coop()
        item = _make_equipment(host)
        host.inventory.append(item)
        idx = len(host.inventory) - 1
        res = apply_command(gs, {'type': 'gift_item', 'index': idx,
                                 'filter': 'all', 'sort': 'default',
                                 'target_actor_id': 'player_2'})
        self.assertTrue(res.ok, res.message)
        self.assertNotIn(item, host.inventory)
        self.assertIn(item, ally.inventory)
        self.assertIn('赠送', res.message)

    def test_gift_item_only_equipment(self):
        gs, host, ally = self._make_coop()
        consumable = _make_consumable()
        host.inventory.append(consumable)
        idx = host.inventory.index(consumable)
        res = apply_command(gs, {'type': 'gift_item', 'index': idx, 'filter': 'all',
                                 'target_actor_id': 'player_2'})
        self.assertFalse(res.ok)
        self.assertEqual(res.code, 'not_equipment')
        self.assertIn(consumable, host.inventory)
        self.assertNotIn(consumable, ally.inventory)

    def test_gift_item_respects_client_filter(self):
        gs, host, ally = self._make_coop()
        consumable = _make_consumable()
        equip = _make_equipment(host)
        host.inventory = [consumable, equip]
        # 客机筛选"装备"后显示列表第0项是 equip
        res = apply_command(gs, {'type': 'gift_item', 'index': 0, 'filter': 'equipment',
                                 'sort': 'default', 'target_actor_id': 'player_2'})
        self.assertTrue(res.ok, res.message)
        self.assertNotIn(equip, host.inventory)
        self.assertIn(equip, ally.inventory)
        self.assertIn(consumable, host.inventory)

    # ---------- UI 派发: 背包赠送弹窗 ----------
    def test_inventory_gift_modal_flow(self):
        gs, host, ally = self._make_coop()
        equip = _make_equipment(host)
        host.inventory = [equip]
        gs.state = 'inventory'
        gs.selected_item_index = 0
        self.assertTrue(dispatch_action('inventory_gift_open', gs, None, None, None))
        self.assertEqual(gs.active_menu, 'gift_target')
        self.assertEqual(gs.gift_pending_index, 0)
        # 取消不改变物品
        self.assertTrue(dispatch_action('gift_target_cancel', gs, None, None, None))
        self.assertIsNone(gs.active_menu)
        self.assertIn(equip, host.inventory)
        # 重新打开并确认赠送
        self.assertTrue(dispatch_action('inventory_gift_open', gs, None, None, None))
        self.assertTrue(dispatch_action('gift_target_select_0', gs, None, None, None))
        self.assertEqual(gs.gift_target_index, 0)
        self.assertTrue(dispatch_action('gift_target_confirm', gs, None, None, None))
        self.assertIsNone(gs.active_menu)
        self.assertEqual(gs.gift_pending_index, -1)
        self.assertNotIn(equip, host.inventory)
        self.assertIn(equip, ally.inventory)

    def test_inventory_gift_blocked_single_player(self):
        gs = make_game(0)
        equip = _make_equipment(gs.player)
        gs.player.inventory = [equip]
        gs.state = 'inventory'
        gs.selected_item_index = 0
        dispatch_action('inventory_gift_open', gs, None, None, None)
        self.assertNotEqual(gs.active_menu, 'gift_target')
        self.assertTrue(any('单人' in m[0] for m in gs.log_messages))

    # ---------- UI 派发: 玩家列表赠送金币 ----------
    def test_player_list_gold_gift_flow(self):
        gs, host, ally = self._make_coop()
        host.gold, ally.gold = 1000, 0
        gs.active_menu = 'player_list'
        dispatch_action('gift_target_pick_0', gs, None, None, None)
        self.assertEqual(gs.gift_target_actor_id, 'player_2')
        gs.gift_gold_amount = 100
        dispatch_action('gift_gold_inc', gs, None, None, None)
        self.assertEqual(gs.gift_gold_amount, 200)
        dispatch_action('gift_gold_dec', gs, None, None, None)
        self.assertEqual(gs.gift_gold_amount, 100)
        dispatch_action('gift_gold_dec', gs, None, None, None)
        self.assertEqual(gs.gift_gold_amount, 100)
        dispatch_action('gift_gold_inc', gs, None, None, None)
        dispatch_action('gift_gold_confirm', gs, None, None, None)
        self.assertEqual(host.gold, 800)
        self.assertEqual(ally.gold, 200)

    # ---------- 联机网络同步 ----------
    def test_network_gifting_syncs_between_host_and_client(self):
        gs, server, guest_state, client = self._setup_session()
        host = gs.player
        guest = gs.players[client.actor_id]
        host.gold, guest.gold = 1000, 500
        equip = _make_equipment(guest)
        guest.inventory = [equip]
        server.broadcast_state()
        self.assertTrue(_wait_until(lambda: len(guest_state.players[client.actor_id].inventory) == 1))
        # 客机赠送给主机金币
        res = client.send_command({'type': 'gift_gold', 'target_actor_id': 'player', 'amount': 150},
                                  timeout=5.0)
        self.assertTrue(res.ok, res.message)
        self.assertEqual(gs.players[client.actor_id].gold, 350)
        self.assertEqual(host.gold, 1150)
        self.assertTrue(_wait_until(lambda: guest_state.players[client.actor_id].gold == 350))
        self.assertTrue(_wait_until(lambda: guest_state.players['player'].gold == 1150))
        # 客机赠送给主机装备
        res = client.send_command({'type': 'gift_item', 'index': 0, 'filter': 'all',
                                   'sort': 'default', 'target_actor_id': 'player'}, timeout=5.0)
        self.assertTrue(res.ok, res.message)
        self.assertEqual(len(gs.players[client.actor_id].inventory), 0)
        self.assertTrue(any(it.get('name') == equip.get('name') for it in host.inventory))
        self.assertTrue(_wait_until(
            lambda: len(guest_state.players[client.actor_id].inventory) == 0))
        self.assertTrue(_wait_until(
            lambda: any(it.get('name') == equip.get('name')
                        for it in guest_state.players['player'].inventory)))

    # ---------- 渲染与按钮布局 ----------
    def test_gift_ui_renders_and_buttons_inside_screen(self):
        for size in ((800, 600), (1024, 600), (1280, 720)):
            screen = ensure_screen(size)
            renderer = UIRenderer(screen)
            gs = make_game(0)
            gs.add_player('player_2', char_class='priest', name='牧师队友')
            equip = _make_equipment(gs.player)
            gs.player.inventory = [equip]
            gs.state = 'inventory'
            gs.selected_item_index = 0
            renderer.render(gs, 0.016, 60)
            actions = [b['action'] for b in renderer.buttons]
            self.assertIn('inventory_gift_open', actions, size)
            # 打开赠送目标弹窗
            dispatch_action('inventory_gift_open', gs, None, None, None)
            renderer.render(gs, 0.016, 60)
            actions = [b['action'] for b in renderer.buttons]
            self.assertIn('gift_target_confirm', actions, size)
            self.assertIn('gift_target_cancel', actions, size)
            screen_rect = screen.get_rect()
            for btn in renderer.buttons:
                self.assertTrue(screen_rect.contains(btn['rect']), (size, btn))
            for i in range(len(renderer.buttons)):
                for j in range(i + 1, len(renderer.buttons)):
                    self.assertFalse(
                        renderer.buttons[i]['rect'].colliderect(renderer.buttons[j]['rect']),
                        (size, renderer.buttons[i], renderer.buttons[j]))
            # 玩家列表赠送金币栏
            gs.state = 'game'
            gs.active_menu = 'player_list'
            renderer.render(gs, 0.016, 60)
            actions = [b['action'] for b in renderer.buttons]
            self.assertIn('gift_gold_confirm', actions, size)
            self.assertIn('gift_gold_dec', actions, size)
            self.assertIn('gift_gold_inc', actions, size)
            self.assertIn('player_list_select_player_2', actions, size)
            self.assertIn('close_player_list', actions, size)
            for btn in renderer.buttons:
                self.assertTrue(screen_rect.contains(btn['rect']), (size, btn))
            # 关闭按钮与赠送栏按钮不重叠
            close_btn = next(b for b in renderer.buttons if b['action'] == 'close_player_list')
            for b in renderer.buttons:
                if b['action'].startswith('gift_gold_'):
                    self.assertFalse(close_btn['rect'].colliderect(b['rect']), (size, b))


if __name__ == '__main__':
    unittest.main()
