# -*- coding: utf-8 -*-
"""核心逻辑解耦与纯逻辑命令层回归测试。"""
import os
import subprocess
import sys
import unittest

from tests.helpers import make_game

from events import EventSystem, EventType
from game_clock import now_ms
from game_commands import apply_command, get_command_names
from game_state import GameState
from items import ITEMS, create_item_instance, is_weapon_usable_by_class


class CoreDecouplingTests(unittest.TestCase):
    def test_core_modules_import_without_pygame(self):
        """核心逻辑与命令层不应在导入阶段依赖 pygame。"""
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        code = (
            "import sys; sys.modules['pygame'] = None; "
            "import game_state, game_commands, character, combat, items, runes, npc_system, save_manager; "
            "print('CORE_HEADLESS_OK')"
        )
        proc = subprocess.run(
            [sys.executable, '-c', code], cwd=root,
            capture_output=True, text=True, timeout=60,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn('CORE_HEADLESS_OK', proc.stdout)

    def test_game_state_has_no_pygame_import_and_uses_clock(self):
        import game_state as gs_module
        self.assertNotIn('pygame', vars(gs_module))
        t1 = now_ms()
        t2 = now_ms()
        self.assertGreaterEqual(t2, t1)

    def test_event_bus_isolated_per_game_state(self):
        bus = EventSystem()
        gs = GameState(event_system=bus)
        gs.select_class(0)
        self.assertIs(gs.event_system, bus)
        self.assertIs(gs.player._get_event_bus(), bus)
        self.assertIs(gs.player._get_game_state(), gs)

        received = []
        bus.register_listener(EventType.GOLD_GAINED, lambda ev: received.append(ev))
        gs.trigger_event(EventType.GOLD_GAINED, {'amount': 10})
        self.assertEqual(len(received), 1)
        self.assertEqual(received[0].data['amount'], 10)
        # 事件只进入本实例总线，不污染全局单例
        global_bus = EventSystem.get()
        self.assertNotIn(received[0], global_bus.event_history)

    def test_apply_command_explore_and_enemy_context(self):
        gs = make_game(0)
        gs.state = 'game'
        gs.battle_active = False
        result = apply_command(gs, {'type': 'explore'})
        self.assertTrue(result.ok)
        self.assertEqual(result.code, 'battle_started')
        self.assertTrue(gs.battle_active)
        self.assertIsNotNone(gs.current_enemy)
        self.assertIs(gs.current_enemy.game_state, gs)

    def test_apply_command_validation(self):
        gs = make_game(0)
        unknown = apply_command(gs, {'type': 'not_a_real_command'})
        self.assertFalse(unknown.ok)
        self.assertEqual(unknown.code, 'unknown_command')
        self.assertIn('explore', get_command_names())

        bad_actor = apply_command(gs, {'type': 'skill_upgrade', 'skill_index': 0}, actor_id='ghost')
        self.assertFalse(bad_actor.ok)
        self.assertEqual(bad_actor.code, 'unknown_actor')

    def test_command_inventory_equip_without_ui(self):
        gs = make_game(0)
        gs.state = 'inventory'
        weapon_id = None
        for item_id, data in ITEMS.items():
            if data.get('type') == 'equipment' and data.get('slot') == 'weapon':
                if is_weapon_usable_by_class(data, 'warrior'):
                    weapon_id = item_id
                    break
        self.assertIsNotNone(weapon_id)
        weapon = create_item_instance(weapon_id)
        gs.player.inventory = [weapon]
        gs.selected_item_index = 0
        result = apply_command(gs, {'type': 'inventory_equip', 'index': 0})
        self.assertTrue(result.ok, result.message)
        self.assertIn(weapon, gs.player.equipped_items.values())
        self.assertNotIn(weapon, gs.player.inventory)

    def test_command_npc_divination_flow(self):
        gs = make_game(0)
        gs.state = 'game'
        gs.active_menu = 'npc_dialogue'
        gs.player.gold = 1000
        start = apply_command(gs, {'type': 'npc_open_divination'})
        self.assertTrue(start.ok)
        self.assertEqual(gs.npc_dialogue_stage, 'divination')
        self.assertEqual(len(gs.npc_divination_cards), 3)

        gold_before = gs.player.gold
        pick = apply_command(gs, {'type': 'npc_pick_card', 'index': 0})
        self.assertTrue(pick.ok)
        self.assertEqual(gs.npc_dialogue_stage, 'result')
        self.assertIsNotNone(gs.player.npc_blessing)
        self.assertLess(gs.player.gold, gold_before)


if __name__ == '__main__':
    unittest.main()
