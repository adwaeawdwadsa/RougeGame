# -*- coding: utf-8 -*-
"""第5项: 成就奖励与扩展、生涯记录/对局历史、音效资源与存档细节。"""
import json
import os
import tempfile
import unittest
from unittest.mock import Mock, patch

from tests.helpers import ensure_screen, make_game

from action_dispatch import dispatch_action
from achievements import (ACHIEVEMENTS, AchievementManager,
                          format_achievement_reward, get_achievement_reward)
from affixes import roll_affixes
from character import Player
from events import EventSystem, EventType
from game_state import GameState
from items import (ITEMS, create_item_instance, equip_item,
                   is_weapon_usable_by_class)
from runes import create_rune_instance, equip_rune
from ui import UIRenderer
import achievements
import bestiary
import game_modes
import save_manager
import sounds


def _warrior_weapon_id():
    for item_id, data in ITEMS.items():
        if data.get('type') == 'equipment' and data.get('slot') == 'weapon':
            if is_weapon_usable_by_class(data, 'warrior'):
                return item_id
    raise AssertionError('未找到战士可用武器')


def _make_equipment(rarity='common'):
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


class _EventCollector:
    """临时注册到 EventSystem 的事件收集器，测试结束自动注销。"""

    def __init__(self, event_types):
        self.event_types = tuple(event_types)
        self.events = []
        self.es = EventSystem.get()

    def _listener(self, event):
        self.events.append((event.event_type, dict(event.data or {})))

    def __enter__(self):
        for et in self.event_types:
            self.es.register_listener(et, self._listener)
        return self

    def __exit__(self, exc_type, exc, tb):
        for et in self.event_types:
            self.es.unregister_listener(et, self._listener)

    def count(self, event_type):
        return sum(1 for et, _ in self.events if et == event_type)

    def last_data(self, event_type):
        for et, data in reversed(self.events):
            if et == event_type:
                return data
        return None


class AchievementRewardTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = os.path.join(self.tmp.name, 'achievements.json')
        self.old_path = achievements.SAVE_PATH
        achievements.SAVE_PATH = self.path
        self.am = AchievementManager()

    def tearDown(self):
        achievements.SAVE_PATH = self.old_path
        self.tmp.cleanup()

    def test_unlock_grants_gold_reward_and_notification(self):
        p = Player('测试', 'warrior')
        p.gold = 100
        p.rune_shards = 0
        unlocked = self.am.handle_event(EventType.BATTLE_VICTORY, {'is_boss': False}, p)
        self.assertIn('first_blood', unlocked)
        self.assertEqual(p.gold, 150)
        self.assertTrue(self.am.is_unlocked('first_blood'))
        nxt = self.am.pop_notification()
        self.assertIsNotNone(nxt)
        self.assertIn('初次猎杀', nxt[0])
        self.assertIn('奖励', nxt[1])
        self.assertIn('金币+50', nxt[1])
        self.assertTrue(os.path.exists(self.path))

    def test_shard_rewards_granted_on_kill_milestones(self):
        p = Player('测试', 'warrior')
        p.gold = 0
        p.rune_shards = 0
        for _ in range(55):
            self.am.handle_event(EventType.BATTLE_VICTORY, {'is_boss': False}, p)
        # first_blood(50) + killer_10(120) + killer_50(300金+5碎片)
        self.assertEqual(p.gold, 470)
        self.assertEqual(p.rune_shards, 5)
        self.assertTrue(self.am.is_unlocked('killer_50'))
        self.assertFalse(self.am.is_unlocked('killer_100'))

    def test_unlock_without_player_does_not_crash(self):
        unlocked = self.am.handle_event(EventType.BATTLE_VICTORY, {'is_boss': False}, None)
        self.assertIn('first_blood', unlocked)
        nxt = self.am.pop_notification()
        self.assertIsNotNone(nxt)
        self.assertIn('金币+50', nxt[1])

    def test_all_achievements_have_rewards_and_ui_fields(self):
        for ach in ACHIEVEMENTS:
            reward = get_achievement_reward(ach['id'])
            self.assertTrue(reward, ach['id'])
            self.assertTrue(format_achievement_reward(reward), ach['id'])
        ui_items = self.am.achievements_for_ui()
        self.assertEqual(len(ui_items), len(ACHIEVEMENTS))
        for item in ui_items:
            self.assertIn('reward', item)
            self.assertIn('reward_text', item)
            self.assertTrue(item['reward_text'])

    def test_new_achievement_conditions(self):
        unlocked = self.am.handle_event(
            EventType.BATTLE_VICTORY,
            {'is_boss': False, 'combo': 15, 'no_hit_streak': 3}, None)
        self.assertIn('combo_15', unlocked)
        self.assertIn('no_hit_3', unlocked)

        unlocked = self.am.handle_event(EventType.FLOOR_ENTERED, {'floor': 20}, None)
        self.assertIn('floor_20', unlocked)
        self.assertIn('floor_15', unlocked)

        for mode, aid in (('endless', 'endless_first'),
                          ('daily', 'daily_first'),
                          ('chaos', 'chaos_first')):
            unlocked = self.am.handle_event(EventType.RUN_RECORDED, {'mode': mode}, None)
            self.assertIn(aid, unlocked)

        for et, aid in (
            (EventType.EQUIPMENT_REFORGED, 'reforge_first'),
            (EventType.EQUIPMENT_PRESET, 'preset_first'),
            (EventType.RUNE_REFORGED, 'rune_reforge_first'),
            (EventType.RUNE_PRESET, 'rune_preset_first'),
            (EventType.INVENTORY_BULK, 'bulk_first'),
            (EventType.REBIRTH_DONE, 'rebirth_first'),
        ):
            unlocked = self.am.handle_event(et, {}, None)
            self.assertIn(aid, unlocked)

    def test_achievement_save_recovers_from_backup(self):
        p = Player('测试', 'warrior')
        self.am.handle_event(EventType.BATTLE_VICTORY, {'is_boss': False}, p)
        # 第二次写入前会生成 .bak 备份
        self.am.handle_event(EventType.BATTLE_VICTORY, {'is_boss': False}, p)
        bak = self.path + '.bak'
        self.assertTrue(os.path.exists(bak))
        with open(self.path, 'w', encoding='utf-8') as f:
            f.write('{bad json')
        am2 = AchievementManager()
        self.assertTrue(am2.is_unlocked('first_blood'))

    def test_new_game_resets_achievement_progress_and_unlocks(self):
        old_instance = AchievementManager._instance
        try:
            AchievementManager._instance = self.am
            p = Player('测试', 'warrior')
            self.am.handle_event(EventType.BATTLE_VICTORY, {'is_boss': False}, p)
            self.am.handle_event(EventType.GOLD_GAINED, {'amount': 10}, p)
            self.assertTrue(self.am.is_unlocked('first_blood'))
            self.assertEqual(self.am.progress.get('gold_100'), 10)
            self.assertTrue(self.am.pending_notifications)
            # 再写一次生成 .bak，验证重置时会一并清理旧备份
            self.am.save()
            self.assertTrue(os.path.exists(self.path + '.bak'))

            gs = GameState()
            self.assertTrue(gs.select_class(0))

            self.assertEqual(self.am.unlocked, {})
            self.assertEqual(self.am.progress, {})
            self.assertEqual(self.am.pending_notifications, [])
            self.assertFalse(os.path.exists(self.path + '.bak'))
            with open(self.path, 'r', encoding='utf-8') as f:
                saved = json.load(f)
            self.assertEqual(saved, {'progress': {}, 'unlocked': {}})
            # 重新从磁盘加载也不应恢复上一局成就
            am2 = AchievementManager()
            self.assertFalse(am2.is_unlocked('first_blood'))
            self.assertEqual(am2.progress, {})
        finally:
            AchievementManager._instance = old_instance

    def test_achievement_ui_renders_with_rewards(self):
        screen = ensure_screen((800, 600))
        renderer = UIRenderer(screen)
        gs = make_game(0)
        gs.state = 'game'
        gs.active_menu = 'achievement'
        renderer.render(gs, 0.016, 60)
        actions = [b['action'] for b in renderer.buttons]
        self.assertNotIn('close_achievement', actions)
        self.assertTrue(any(a.startswith('ach_card_') for a in actions))
        _assert_rects_in_screen(self, renderer.buttons, 800, 600)

        screen2 = ensure_screen((1600, 900))
        renderer2 = UIRenderer(screen2)
        renderer2.render(gs, 0.016, 60)
        _assert_rects_in_screen(self, renderer2.buttons, 1600, 900)


class LifetimeRecordTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.old_dir = game_modes.SAVE_DIR
        self.old_file = game_modes.RECORDS_FILE
        game_modes.SAVE_DIR = self.tmp.name
        game_modes.RECORDS_FILE = os.path.join(self.tmp.name, 'game_records.json')
        game_modes.GameRecordManager._instance = None

    def tearDown(self):
        game_modes.SAVE_DIR = self.old_dir
        game_modes.RECORDS_FILE = self.old_file
        game_modes.GameRecordManager._instance = None
        self.tmp.cleanup()

    def test_lifetime_and_history_recorded_for_all_modes(self):
        gs = make_game(rebirth_count=5)
        gs.game_mode = 'normal'
        gs.dungeon_floor = 4
        gs.total_kills = 12
        gs.boss_kills = 1
        gs.total_gold = 300
        gs.max_combo_reached = 9
        gs.best_no_hit_streak = 2
        with _EventCollector([EventType.RUN_RECORDED]) as collector:
            game_modes.record_current_run(gs)
            game_modes.record_current_run(gs)
        self.assertEqual(collector.count(EventType.RUN_RECORDED), 1)
        self.assertEqual(collector.last_data(EventType.RUN_RECORDED)['mode'], 'normal')
        rm = game_modes.GameRecordManager.get()
        life = rm.get_lifetime_records()
        self.assertEqual(life['runs'], 1)
        self.assertEqual(life['kills'], 12)
        self.assertEqual(life['bosses'], 1)
        self.assertEqual(life['max_floor'], 4)
        self.assertEqual(life['max_combo'], 9)
        self.assertEqual(life['best_no_hit_streak'], 2)
        self.assertEqual(life['gold_earned'], 300)
        history = rm.get_run_history(5)
        self.assertEqual(len(history), 1)
        self.assertEqual(history[0]['mode'], 'normal')
        self.assertEqual(history[0]['floor'], 4)

        gs2 = make_game(rebirth_count=5)
        gs2.game_mode = 'endless'
        gs2.dungeon_floor = 6
        gs2.total_kills = 20
        gs2.boss_kills = 2
        gs2.total_gold = 100
        msg = game_modes.record_current_run(gs2)
        self.assertIn('无尽模式记录', msg)
        life = rm.get_lifetime_records()
        self.assertEqual(life['runs'], 2)
        self.assertEqual(life['kills'], 32)
        self.assertEqual(life['bosses'], 3)
        self.assertEqual(life['max_floor'], 6)
        history = rm.get_run_history(5)
        self.assertEqual(history[0]['mode'], 'endless')
        self.assertEqual(history[1]['mode'], 'normal')
        self.assertEqual(rm.get_endless_records()['runs'], 1)

    def test_history_limit_and_persistence(self):
        for i in range(12):
            gs = make_game()
            gs.dungeon_floor = i + 1
            gs.total_kills = i + 1
            game_modes.record_current_run(gs)
        rm = game_modes.GameRecordManager.get()
        self.assertEqual(len(rm.records['history']), 10)
        self.assertEqual(rm.records['history'][0]['floor'], 12)
        self.assertEqual(rm.records['history'][-1]['floor'], 3)
        self.assertEqual(rm.get_lifetime_records()['runs'], 12)
        self.assertEqual(rm.get_lifetime_records()['max_floor'], 12)

        game_modes.GameRecordManager._instance = None
        rm2 = game_modes.GameRecordManager.get()
        self.assertEqual(len(rm2.records['history']), 10)
        self.assertEqual(rm2.get_lifetime_records()['runs'], 12)
        self.assertEqual(rm2.get_run_history(1)[0]['floor'], 12)

    def test_old_records_file_compat(self):
        with open(game_modes.RECORDS_FILE, 'w', encoding='utf-8') as f:
            json.dump({
                'endless': {'max_floor': 3, 'max_kills': 5, 'runs': 1},
                'daily': {},
                'chaos': {'max_floor': 2, 'runs': 1},
            }, f)
        rm = game_modes.GameRecordManager.get()
        self.assertEqual(rm.get_endless_records()['max_floor'], 3)
        life = rm.get_lifetime_records()
        self.assertEqual(life['runs'], 0)
        self.assertEqual(life['kills'], 0)
        self.assertEqual(rm.get_run_history(), [])

    def test_main_menu_records_render_with_lifetime_and_history(self):
        gs = make_game()
        gs.dungeon_floor = 5
        gs.total_kills = 8
        game_modes.record_current_run(gs)

        screen = ensure_screen((800, 600))
        renderer = UIRenderer(screen)
        menu_gs = make_game()
        menu_gs.state = 'main_menu'
        renderer.render(menu_gs, 0.016, 60)
        _assert_rects_in_screen(self, renderer.buttons, 800, 600)

        screen2 = ensure_screen((1600, 900))
        renderer2 = UIRenderer(screen2)
        renderer2.render(menu_gs, 0.016, 60)
        _assert_rects_in_screen(self, renderer2.buttons, 1600, 900)


class SaveDetailTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.old_dir = save_manager.SAVE_DIR
        save_manager.SAVE_DIR = self.tmp.name

    def tearDown(self):
        save_manager.SAVE_DIR = self.old_dir
        self.tmp.cleanup()

    def test_atomic_save_creates_backup_and_reloads(self):
        gs = make_game()
        gs.player.gold = 100
        ok, path = save_manager.save_game(gs, 0)
        self.assertTrue(ok)
        self.assertTrue(os.path.exists(path))
        self.assertFalse(os.path.exists(path + '.bak'))
        self.assertFalse(os.path.exists(path + '.tmp'))
        with open(path, 'r', encoding='utf-8') as f:
            data = json.load(f)
        self.assertEqual(data.get('version'), save_manager.SAVE_VERSION)

        gs.player.gold = 777
        gs.boss_kills = 4
        ok, _ = save_manager.save_game(gs, 0)
        self.assertTrue(ok)
        self.assertTrue(os.path.exists(path + '.bak'))
        self.assertFalse(os.path.exists(path + '.tmp'))

        from game_state import GameState
        gs2 = GameState()
        ok, msg = save_manager.load_game(gs2, 0)
        self.assertTrue(ok, msg)
        self.assertEqual(gs2.player.gold, 777)
        self.assertEqual(gs2.boss_kills, 4)

    def test_corrupt_main_falls_back_to_backup(self):
        gs = make_game()
        gs.player.gold = 100
        save_manager.save_game(gs, 0)
        gs.player.gold = 777
        save_manager.save_game(gs, 0)
        path = save_manager._slot_filename(0)
        with open(path, 'w', encoding='utf-8') as f:
            f.write('{bad json')
        from game_state import GameState
        gs2 = GameState()
        ok, msg = save_manager.load_game(gs2, 0)
        self.assertTrue(ok, msg)
        self.assertIn('备份', msg)
        self.assertEqual(gs2.player.gold, 100)

    def test_corrupt_main_without_backup_returns_error(self):
        path = save_manager._slot_filename(1)
        os.makedirs(save_manager.SAVE_DIR, exist_ok=True)
        with open(path, 'w', encoding='utf-8') as f:
            f.write('{bad json')
        from game_state import GameState
        gs = GameState()
        ok, msg = save_manager.load_game(gs, 1)
        self.assertFalse(ok)
        self.assertIn('损坏', msg)

    def test_save_version_compatibility(self):
        gs = make_game()
        save_manager.save_game(gs, 0)
        path = save_manager._slot_filename(0)
        with open(path, 'r', encoding='utf-8') as f:
            data = json.load(f)
        data['version'] = 1
        with open(path, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False)
        from game_state import GameState
        ok, msg = save_manager.load_game(GameState(), 0)
        self.assertTrue(ok, msg)

        data['version'] = 99
        with open(path, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False)
        ok, msg = save_manager.load_game(GameState(), 0)
        self.assertFalse(ok)
        self.assertIn('不兼容', msg)

    def test_delete_slot_removes_backup_and_tmp(self):
        gs = make_game()
        save_manager.save_game(gs, 0)
        save_manager.save_game(gs, 0)
        path = save_manager._slot_filename(0)
        with open(path + '.tmp', 'w', encoding='utf-8') as f:
            f.write('tmp')
        self.assertTrue(save_manager.delete_slot(0))
        self.assertFalse(os.path.exists(path))
        self.assertFalse(os.path.exists(path + '.bak'))
        self.assertFalse(os.path.exists(path + '.tmp'))
        from game_state import GameState
        ok, msg = save_manager.load_game(GameState(), 0)
        self.assertFalse(ok)
        self.assertIn('不存在', msg)

    def test_list_slots_recovers_from_backup(self):
        gs = make_game()
        save_manager.save_game(gs, 0)
        save_manager.save_game(gs, 0)
        path = save_manager._slot_filename(0)
        with open(path, 'w', encoding='utf-8') as f:
            f.write('{bad json')
        slots, _auto = save_manager.list_slots()
        self.assertIsNotNone(slots[0])
        self.assertTrue(slots[0].get('recovered_from_backup'))

    def test_bestiary_recovers_from_backup(self):
        path = os.path.join(self.tmp.name, 'bestiary.json')
        old_file = bestiary.BESTIARY_FILE
        bestiary.BESTIARY_FILE = path
        bestiary.BestiaryManager._instance = None
        try:
            bm = bestiary.BestiaryManager()
            bm.record_enemy('史莱姆', 1)
            bm.save(force=True)
            bm.record_enemy('哥布林', 2)
            bm.save(force=True)
            self.assertTrue(os.path.exists(path + '.bak'))
            with open(path, 'w', encoding='utf-8') as f:
                f.write('{bad json')
            bestiary.BestiaryManager._instance = None
            bm2 = bestiary.BestiaryManager()
            self.assertIn('史莱姆', bm2.enemies_encountered)
            self.assertNotIn('哥布林', bm2.enemies_encountered)
        finally:
            bestiary.BESTIARY_FILE = old_file
            bestiary.BestiaryManager._instance = None


class SoundTests(unittest.TestCase):
    def test_all_sfx_files_exist(self):
        from settings import PATHS
        for name, filename in sounds.SFX_FILES.items():
            path = os.path.join(PATHS['EFFECTS'], filename)
            self.assertTrue(os.path.exists(path), f"缺少音效文件: {name} -> {filename}")

    def test_new_sounds_play_safely(self):
        for name in ('achievement', 'reforge', 'preset', 'buy', 'salvage'):
            sounds._sounds.pop(name, None)
            sounds.play(name)
        for name in ('achievement', 'reforge', 'preset', 'buy', 'salvage'):
            self.assertTrue(sounds._sounds.get(name), f"音效未加载: {name}")

    def test_achievement_toast_plays_achievement_sound(self):
        screen = ensure_screen((800, 600))
        renderer = UIRenderer(screen)
        gs = make_game(0)
        fake_am = Mock()
        fake_am.pop_notification.side_effect = [('测试成就', '奖励: 金币+50'), None]
        with patch.object(achievements.AchievementManager, 'get', return_value=fake_am):
            with patch.object(sounds, 'play') as mock_play:
                renderer.render(gs, 0.016, 60)
                self.assertTrue(any(call.args and call.args[0] == 'achievement'
                                    for call in mock_play.call_args_list))


class EventIntegrationTests(unittest.TestCase):
    def test_item4_actions_trigger_events(self):
        gs = make_game(0)
        p = gs.player
        p.gold = 5000
        weapon = _make_equipment('rare')
        equip_item(p, weapon)
        gs.state = 'game'
        gs.active_menu = 'equipment'
        gs.equip_confirm_dialog = 'weapon'
        with _EventCollector([EventType.EQUIPMENT_REFORGED,
                              EventType.EQUIPMENT_PRESET]) as collector:
            dispatch_action('equip_reforge', gs, None, None, None)
            dispatch_action('equip_preset_save_0', gs, None, None, None)
        self.assertEqual(collector.count(EventType.EQUIPMENT_REFORGED), 1)
        self.assertEqual(collector.count(EventType.EQUIPMENT_PRESET), 1)

        gs.active_menu = 'runes'
        p.runes = [create_rune_instance('frost', 1, rarity='epic', level=3)]
        p.equipped_runes = [create_rune_instance('flame', 1, rarity='epic', level=3)]
        with _EventCollector([EventType.RUNE_REFORGED,
                              EventType.RUNE_PRESET]) as collector:
            dispatch_action('rune_reroll_bag_0', gs, None, None, None)
            dispatch_action('rune_preset_save_0', gs, None, None, None)
        self.assertEqual(collector.count(EventType.RUNE_REFORGED), 1)
        self.assertEqual(collector.count(EventType.RUNE_PRESET), 1)

        gs.active_menu = None
        gs.state = 'inventory'
        common = _make_equipment('common')
        p.inventory = [common]
        with _EventCollector([EventType.INVENTORY_BULK]) as collector:
            dispatch_action('inventory_bulk_sell', gs, None, None, None)
            dispatch_action('inventory_bulk_confirm_yes', gs, None, None, None)
        self.assertEqual(collector.count(EventType.INVENTORY_BULK), 1)
        self.assertEqual(collector.last_data(EventType.INVENTORY_BULK)['mode'], 'sell')

    def test_rebirth_triggers_event(self):
        from rebirth import REBIRTH_MIN_FLOOR, execute_rebirth
        gs = make_game(rebirth_count=0)
        gs.dungeon_floor = REBIRTH_MIN_FLOOR
        # 隔离真实记录文件, 避免转生重置时记录到真实 game_records.json
        with tempfile.TemporaryDirectory() as tmp:
            old_dir = game_modes.SAVE_DIR
            old_file = game_modes.RECORDS_FILE
            game_modes.SAVE_DIR = tmp
            game_modes.RECORDS_FILE = os.path.join(tmp, 'game_records.json')
            game_modes.GameRecordManager._instance = None
            try:
                with _EventCollector([EventType.REBIRTH_DONE]) as collector:
                    ok, msg = execute_rebirth(gs)
            finally:
                game_modes.SAVE_DIR = old_dir
                game_modes.RECORDS_FILE = old_file
                game_modes.GameRecordManager._instance = None
        self.assertTrue(ok, msg)
        self.assertEqual(collector.count(EventType.REBIRTH_DONE), 1)


if __name__ == '__main__':
    unittest.main()
