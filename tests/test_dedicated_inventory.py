# -*- coding: utf-8 -*-
"""无头专用服务端背包操作测试：服务端 state 始终为 game，房主客户端仍可正常装备。"""
import os
import tempfile
import time
import unittest

from tests.helpers import make_game

import save_manager
from action_dispatch import dispatch_action
from events import EventSystem
from game_state import GameState
from multiplayer_session import connect_client
from net.server import GameServer


def _wait_until(predicate, timeout=5.0, interval=0.02):
    deadline = time.time() + timeout
    while time.time() < deadline:
        if predicate():
            return True
        time.sleep(interval)
    return predicate()


class DedicatedInventoryTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.old_mp_dir = save_manager.MP_SAVE_DIR
        save_manager.MP_SAVE_DIR = os.path.join(self.tmp.name, 'multiplayer')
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
        save_manager.MP_SAVE_DIR = self.old_mp_dir
        self.tmp.cleanup()

    def _start_and_join(self, room_code='INV001'):
        server_state = make_game(0)
        server_state.state = 'multiplayer_lobby'
        server_state.mp_dedicated = True
        server = GameServer(server_state, host='127.0.0.1', port=0, room_code=room_code,
                            max_clients=4, dedicated=True, auto_start=False, password='')
        server.start()
        self._servers.append(server)
        client_state = GameState(event_system=EventSystem())
        client = connect_client(client_state, '127.0.0.1', server.port, room_code,
                                name='死灵法师玩家', class_name='necromancer')
        self._clients.append(client)
        dispatch_action('mp_start', client_state, None, None, None)
        self.assertTrue(_wait_until(lambda: client_state.state == 'game'))
        return server, server_state, client_state

    def test_single_player_can_equip_from_inventory_on_dedicated_server(self):
        server, server_state, client_state = self._start_and_join()
        # 服务端 state 保持 game，只有客户端本地切到 inventory
        self.assertEqual(server_state.state, 'game')
        actor_id = server.get_players()[0]['actor_id']
        server_player = server_state.get_player(actor_id)
        tome = {
            'id': 'test_tome_1', 'name': '圣光法典', 'type': 'equipment', 'category': 'tome',
            'slot': 'weapon', 'rarity': 'legendary',
            'stats': {'attack': 30, 'max_mp': 40, 'max_hp': 20, 'defense': 10},
            'icon': 'WhiteKnightBook.png', 'icon_type': 'image',
            'is_tome': True, 'weapon_subtype': '__tome__',
        }
        server_player.inventory.append(tome)
        server.broadcast_state()
        self.assertTrue(_wait_until(
            lambda: any(it.get('id') == 'test_tome_1' for it in client_state.player.inventory)))

        client_state.state = 'inventory'
        client_state.inventory_filter = 'all'
        client_state.inventory_sort = 'default'
        display = client_state.get_display_inventory()
        client_state.selected_item_index = next(
            i for i, it in enumerate(display) if it.get('id') == 'test_tome_1')

        dispatch_action('inventory_equip', client_state, None, None, None)

        equipped = server_player.equipped_items.get('weapon')
        self.assertIsNotNone(equipped)
        self.assertEqual(equipped.get('id'), 'test_tome_1')
        self.assertFalse(any(it.get('id') == 'test_tome_1' for it in server_player.inventory))
        self.assertIn('装备了', client_state.equip_notice_text)
        self.assertTrue(_wait_until(
            lambda: client_state.player.equipped_items.get('weapon') is not None
            and client_state.player.equipped_items['weapon'].get('id') == 'test_tome_1'))
        self.assertFalse(any(it.get('id') == 'test_tome_1' for it in client_state.player.inventory))

    def test_craft_execute_uses_client_category_and_index(self):
        server, server_state, client_state = self._start_and_join('INV002')
        actor_id = server.get_players()[0]['actor_id']
        server_player = server_state.get_player(actor_id)
        server_player.gold = 5000
        from items import add_item_to_inventory
        add_item_to_inventory(server_player, 'boss_essence', 2)

        from crafting import get_recipes_by_category
        recipes = get_recipes_by_category('forge')
        boss_idx = next(i for i, r in enumerate(recipes) if r.get('id') == 'forge_boss_weapon')
        client_state.active_menu = 'crafting'
        client_state.crafting_category = 'forge'
        client_state.selected_craft_index = boss_idx
        before = list(server_player.inventory)

        dispatch_action('craft_execute', client_state, None, None, None)

        added = [it for it in server_player.inventory if it not in before]
        self.assertEqual(len(added), 1)
        forged = added[0]
        self.assertEqual(forged.get('type'), 'equipment')
        self.assertTrue(forged.get('boss_forged'))
        self.assertEqual(forged.get('slot'), 'weapon')
        self.assertFalse(any(it.get('type') == 'consumable' for it in added))


if __name__ == '__main__':
    unittest.main()
