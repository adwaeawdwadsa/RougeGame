import os
import random
import tempfile
import unittest
from unittest.mock import patch

import random_events
import save_manager
from events import EventSystem, EventType, event_system
from game_state import GameState
from items import create_item_instance, find_item_by
from random_events import RandomEvent
from tests.helpers import make_game


class RandomEventSystemTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.old_dir = save_manager.SAVE_DIR
        save_manager.SAVE_DIR = self.tmp.name

    def tearDown(self):
        save_manager.SAVE_DIR = self.old_dir
        self.tmp.cleanup()

    def test_event_system_singleton_shared(self):
        self.assertIs(event_system, EventSystem.get())

    def test_resolve_event_triggers_random_event_notification(self):
        received = []
        es = EventSystem.get()

        def listener(event):
            received.append(event)

        es.register_listener(EventType.RANDOM_EVENT, listener)
        try:
            gs = make_game(0)
            event = RandomEvent(
                'test_ev', '测试事件', '描述',
                [{'text': '选择A', 'effect': lambda p, g: '获得测试奖励'}],
            )
            gs._open_random_event(event)
            self.assertEqual(gs.active_menu, 'random_event')
            gs.selected_room_index = 0
            gs.resolve_random_event(0)
            self.assertEqual(gs.active_menu, 'random_event_result')
            self.assertIsNone(gs.pending_random_event)
            self.assertEqual(gs.event_result_title, '测试事件')
            self.assertEqual(gs.event_result_text, '获得测试奖励')
            self.assertEqual(gs.selected_room_index, 0)
            self.assertEqual(len(received), 1)
            data = received[0].data
            self.assertEqual(data['event_id'], 'test_ev')
            self.assertEqual(data['title'], '测试事件')
            self.assertEqual(data['choice_index'], 0)
            self.assertEqual(data['choice_text'], '选择A')
            self.assertEqual(data['result'], '获得测试奖励')
            self.assertIs(received[0].context, gs.player)
        finally:
            es.unregister_listener(EventType.RANDOM_EVENT, listener)

    def test_invalid_choice_and_none_event_are_safe(self):
        gs = make_game(0)
        gs._open_random_event(None)
        self.assertIsNone(gs.pending_random_event)
        event = RandomEvent(
            'test_ev', '测试事件', '描述',
            [{'text': 'A', 'effect': lambda p, g: 'ok'}],
        )
        gs._open_random_event(event)
        gs.resolve_random_event(-1)
        gs.resolve_random_event(5)
        self.assertIs(gs.pending_random_event, event)
        self.assertEqual(gs.active_menu, 'random_event')

    def test_event_effect_exception_is_contained(self):
        gs = make_game(0)
        event = RandomEvent(
            'broken_ev', '异常事件', '描述',
            [{'text': '触发异常', 'effect': lambda p, g: 1 / 0}],
        )
        gs._open_random_event(event)
        with patch('traceback.print_exc'):
            gs.resolve_random_event(0)
        self.assertEqual(gs.active_menu, 'random_event_result')
        self.assertIsNone(gs.pending_random_event)
        self.assertTrue(gs.event_result_text)

    def test_merchant_sell_stacked_item_only_sells_one(self):
        random.seed(3)
        gs = make_game(0)
        player = gs.player
        template = find_item_by(item_type='consumable')
        self.assertIsNotNone(template)
        stack = create_item_instance(template['id'], quantity=3)
        stack['sell_price'] = 20
        player.inventory = [stack]
        gold_before = player.gold
        text = random_events._effect_merchant_sell(player, gs)
        self.assertEqual(len(player.inventory), 1)
        self.assertEqual(player.inventory[0]['quantity'], 2)
        self.assertGreater(player.gold, gold_before)
        self.assertIn('1 件', text)

    def test_merchant_sell_single_item_removed(self):
        gs = make_game(0)
        player = gs.player
        template = find_item_by(item_type='consumable')
        item = create_item_instance(template['id'], quantity=1)
        item['sell_price'] = 20
        player.inventory = [item]
        random_events._effect_merchant_sell(player, gs)
        self.assertEqual(player.inventory, [])

    def test_heal_reports_actual_restored_amount(self):
        gs = make_game(0)
        player = gs.player
        player.hp = player.max_hp
        player.mp = player.max_mp
        text = random_events._effect_heal(player, gs)
        self.assertIn('恢复了 0 HP 和 0 MP', text)

    def test_gold_event_notifies_listener(self):
        received = []
        es = EventSystem.get()

        def listener(event):
            received.append(event.data)

        es.register_listener(EventType.GOLD_GAINED, listener)
        try:
            gs = make_game(0)
            text = random_events._effect_gold_find(gs.player, gs)
            self.assertIn('金币', text)
            self.assertEqual(len(received), 1)
            self.assertGreater(received[0]['amount'], 0)
            self.assertEqual(received[0]['source'], 'random_event')
        finally:
            es.unregister_listener(EventType.GOLD_GAINED, listener)

    def test_merchant_buy_failure_messages(self):
        gs = make_game(0)
        gs.dungeon_floor = 2
        player = gs.player
        cost = 50 + gs.dungeon_floor * 15
        player.gold = cost - 1
        text = random_events._effect_merchant_buy(player, gs)
        self.assertIn('金币不够', text)
        self.assertIn('持有', text)
        self.assertEqual(player.gold, cost - 1)

        player.gold = cost + 100
        before_gold = player.gold
        with patch('items.drop_random_item', return_value=None):
            text = random_events._effect_merchant_buy(player, gs)
        self.assertEqual(player.gold, before_gold)
        self.assertNotIn('金币不够', text)

    def test_load_clears_pending_event_state(self):
        gs = make_game(0)
        ok, path = save_manager.save_game(gs, 0)
        self.assertTrue(ok, path)
        gs.pending_random_event = RandomEvent(
            'ev', '事件', '描述', [{'text': 'A', 'effect': lambda p, g: 'ok'}])
        gs.event_result_text = '残留结果'
        gs.event_result_title = '残留标题'
        gs._chaos_floor_event_pending = True

        gs2 = GameState()
        ok, msg = save_manager.load_game(gs2, 0)
        self.assertTrue(ok, msg)
        self.assertIsNone(gs2.pending_random_event)
        self.assertIsNone(gs2.event_result_text)
        self.assertIsNone(gs2.event_result_title)
        self.assertFalse(gs2._chaos_floor_event_pending)
        self.assertIsNone(gs2.active_menu)


class RoomEffectTests(unittest.TestCase):
    def test_forge_room_opens_crafting_screen(self):
        from room_system import ROOM_TYPES
        from tests.helpers import ensure_screen
        from ui import UIRenderer

        gs = make_game(0)
        gs.state = 'game'
        gs.active_menu = 'room_select'
        gs.room_choices = [ROOM_TYPES['forge']]
        gs.crafting_category = 'forge'
        gs.crafting_scroll = 4
        gs.selected_craft_index = 2
        gs.select_room(0)

        self.assertEqual(gs.active_menu, 'crafting')
        self.assertEqual(gs.crafting_category, 'all')
        self.assertEqual(gs.crafting_scroll, 0)
        self.assertEqual(gs.selected_craft_index, 0)
        self.assertEqual(gs.room_choices, [])
        self.assertIsNone(gs.pending_random_event)

        screen = ensure_screen((1280, 720))
        renderer = UIRenderer(screen)
        renderer.render(gs, 0.016, 60)
        actions = [b['action'] for b in renderer.buttons]
        self.assertIn('craft_execute', actions)
        self.assertNotIn('close_crafting', actions)
        self.assertIn('craft_cat_all', actions)

    def test_rest_room_returns_to_exploration(self):
        from room_system import ROOM_TYPES

        gs = make_game(0)
        gs.state = 'game'
        gs.active_menu = 'room_select'
        gs.player.hp = 1
        gs.room_choices = [ROOM_TYPES['rest']]
        gs.select_room(0)

        self.assertIsNone(gs.active_menu)
        self.assertGreater(gs.player.hp, 1)

    def test_event_room_preserves_random_event_menu(self):
        from room_system import ROOM_TYPES

        gs = make_game(0)
        gs.state = 'game'
        gs.active_menu = 'room_select'
        gs.room_choices = [ROOM_TYPES['event']]
        gs.select_room(0)

        self.assertEqual(gs.active_menu, 'random_event')
        self.assertIsNotNone(gs.pending_random_event)


if __name__ == '__main__':
    unittest.main()
