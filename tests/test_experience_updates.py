# -*- coding: utf-8 -*-
"""路线图第3项回归测试: 战斗速度/战后统计/地区再来一场/整套配装预设/音效/辅助设置/图鉴筛选。"""
import os
import unittest

from tests.helpers import make_game

from action_dispatch import adjust_setting, dispatch_action, SETTINGS_ITEMS
from character import Character
from game_commands import apply_command
from items import ITEMS, create_item_instance, equip_item, is_weapon_usable_by_class, unequip_item
from loadouts import save_loadout_preset, load_loadout_preset, LOADOUT_PRESET_COUNT
from runes import create_rune_instance, equip_rune, unequip_rune
from settings import PATHS
from utils import cycle_battle_speed, get_battle_speed, _sanitize_settings
import bestiary
import save_manager
import sounds


def _warrior_weapon_id():
    for item_id, data in ITEMS.items():
        if data.get('type') == 'equipment' and data.get('slot') == 'weapon':
            if is_weapon_usable_by_class(data, 'warrior'):
                return item_id
    raise AssertionError('未找到战士可用武器')


class BattleSpeedTests(unittest.TestCase):
    def test_sanitize_and_cycle_battle_speed(self):
        settings = {'battle_speed': 99, 'reduce_flash': 'yes', 'high_contrast': 1}
        _sanitize_settings(settings)
        self.assertEqual(settings['battle_speed'], 1)
        self.assertFalse(settings['reduce_flash'])
        self.assertFalse(settings['high_contrast'])

        s = {'battle_speed': 1}
        self.assertEqual(cycle_battle_speed(s), 2)
        self.assertEqual(cycle_battle_speed(s), 3)
        self.assertEqual(cycle_battle_speed(s), 1)
        self.assertEqual(get_battle_speed({'battle_speed': 'bad'}), 1)

    def test_settings_adjust_battle_speed(self):
        gs = make_game(0)
        gs.settings['battle_speed'] = 1
        idx = next(i for i, it in enumerate(SETTINGS_ITEMS) if it['key'] == 'battle_speed')
        adjust_setting(gs, idx)
        self.assertEqual(gs.settings['battle_speed'], 2)
        adjust_setting(gs, idx)
        self.assertEqual(gs.settings['battle_speed'], 3)
        adjust_setting(gs, idx)
        self.assertEqual(gs.settings['battle_speed'], 1)


class BattleStatsTests(unittest.TestCase):
    def test_tracks_damage_taken_dealt_heal_and_combo(self):
        gs = make_game(0)
        p = gs.player
        enemy = Character('训练木桩', 500, 0, 5, 0, 1)
        enemy.game_state = gs
        enemy._get_game_state = lambda: gs
        p.game_state = gs
        gs.state = 'game'
        gs.battle_active = True
        gs.reset_battle_stats()

        p.take_damage(40, attacker=enemy)
        enemy.take_damage(60, attacker=p)
        p.hp = max(1, p.max_hp - 100)
        healed = p.heal(30)
        gs.record_battle_combo(4)
        gs.record_battle_combo(7)
        gs.record_battle_combo(2)

        stats = gs.finalize_battle_stats()
        self.assertGreater(stats['damage_taken'], 0)
        self.assertEqual(stats['damage_dealt'], 60)
        self.assertEqual(stats['healing_done'], healed)
        self.assertEqual(stats['max_combo'], 7)
        self.assertEqual(gs.last_battle_stats['damage_dealt'], 60)

    def test_tracks_real_enemy_damage_and_ignores_enemy_heal(self):
        from character import Enemy
        gs = make_game(0)
        p = gs.player
        enemy = Enemy('训练魔像', 200, 10, 0, 1, 5, 5)
        enemy.game_state = gs
        enemy._get_game_state = lambda: gs
        p.game_state = gs
        gs.state = 'game'
        gs.battle_active = True
        gs.reset_battle_stats()

        dealt = enemy.take_damage(40, attacker=p)
        enemy.hp = max(1, enemy.hp - 20)
        enemy.heal(10)
        taken = p.take_damage(30, attacker=enemy)
        enemy.add_status('poison', 10, 2, '测试')
        enemy.tick_statuses()

        stats = gs.finalize_battle_stats()
        self.assertGreater(dealt, 0)
        self.assertGreater(taken, 0)
        self.assertGreater(stats['damage_dealt'], dealt)
        self.assertEqual(stats['damage_taken'], taken)
        self.assertEqual(stats['healing_done'], 0)

    def test_region_again_command_starts_battle(self):
        gs = make_game(0)
        gs.state = 'game'
        gs.map_unlocked = True
        gs.dungeon_floor = 15
        gs.current_region = 'forest'
        result = apply_command(gs, {'type': 'region_again'})
        self.assertTrue(result.ok, result.message)
        self.assertTrue(gs.battle_active)

        gs.battle_active = False
        gs.current_region = 'main'
        result2 = apply_command(gs, {'type': 'region_again'})
        self.assertFalse(result2.ok)


class LoadoutPresetTests(unittest.TestCase):
    def test_save_and_load_restores_full_loadout(self):
        gs = make_game(0)
        p = gs.player
        gs.state = 'game'
        gs.active_menu = 'equipment'
        gs.dungeon_floor = 5

        weapon = create_item_instance(_warrior_weapon_id())
        ok, _ = equip_item(p, weapon)
        self.assertTrue(ok)
        rune = create_rune_instance('flame', 1, rarity='epic', level=3)
        p.runes = [rune]
        ok, _ = equip_rune(p, 0)
        self.assertTrue(ok)

        p.skill_points = 2
        p.upgrade_skill(0)
        p.upgrade_skill(0)
        p.talent_points = 2
        p.learn_talent('atk_pwr')
        p.learn_talent('atk_pwr')
        attack_before = p.attack

        ok, msg = save_loadout_preset(p, 0)
        self.assertTrue(ok, msg)
        self.assertEqual(len(p.loadout_presets), LOADOUT_PRESET_COUNT)

        # 打乱当前配置: 卸下装备/符文, 重置技能与天赋
        ok, _ = unequip_item(p, 'weapon')
        self.assertTrue(ok)
        ok, _ = unequip_rune(p, 0)
        self.assertTrue(ok)
        p.reset_skills()
        p.reset_talents()

        ok, msg = load_loadout_preset(p, 0)
        self.assertTrue(ok, msg)
        self.assertIsNotNone(p.equipped_items.get('weapon'))
        self.assertEqual(len(p.equipped_runes), 1)
        self.assertEqual(p.skill_levels[0], 3)
        self.assertEqual(p.skill_points, 0)
        self.assertEqual(p.learned_talents.get('atk_pwr'), 2)
        self.assertEqual(p.talent_points, 0)
        self.assertEqual(p.attack, attack_before)

    def test_loadout_command_and_notice(self):
        gs = make_game(0)
        p = gs.player
        gs.state = 'game'
        gs.active_menu = 'equipment'
        weapon = create_item_instance(_warrior_weapon_id())
        equip_item(p, weapon)
        dispatch_action('loadout_preset_save_0', gs, None, None, None)
        self.assertIn('配装预设', gs.equip_notice_text)
        dispatch_action('loadout_preset_load_0', gs, None, None, None)
        self.assertIn('配装预设', gs.equip_notice_text)

    def test_loadout_presets_save_roundtrip(self):
        gs = make_game(0)
        p = gs.player
        equip_item(p, create_item_instance(_warrior_weapon_id()))
        save_loadout_preset(p, 0)
        data = save_manager.serialize_player(p)
        ok, restored = save_manager.deserialize_player(data)
        self.assertTrue(ok, restored)
        self.assertIsInstance(restored.loadout_presets, list)
        self.assertEqual(len(restored.loadout_presets), 2)
        self.assertIsInstance(restored.loadout_presets[0], dict)


class SoundAndAccessibilityTests(unittest.TestCase):
    def test_new_sound_files_exist(self):
        for key in ('skill_fire', 'skill_ice', 'skill_lightning', 'skill_poison',
                    'skill_shadow', 'boss_intro', 'chest', 'discovery',
                    'ui_hover', 'ui_click'):
            filename = sounds.SFX_FILES.get(key)
            self.assertTrue(filename, key)
            path = os.path.join(PATHS['EFFECTS'], filename)
            self.assertTrue(os.path.exists(path), path)

    def test_high_contrast_toggle_restores_theme(self):
        from ui import theme
        original_border = theme.BORDER
        original_fg = theme.FOREGROUND
        theme.apply_high_contrast(True)
        self.assertNotEqual(theme.FOREGROUND, original_fg)
        theme.apply_high_contrast(False)
        self.assertEqual(theme.BORDER, original_border)
        self.assertEqual(theme.FOREGROUND, original_fg)


class BestiaryRegionFilterTests(unittest.TestCase):
    def test_region_filter_and_source_hint(self):
        mapping = bestiary.get_enemy_region_map()
        self.assertTrue(mapping)
        name, regions = next(iter(mapping.items()))
        rid = sorted(regions)[0]
        entries = [('测试无关敌人', {'recorded': True}), (name, {'recorded': True})]
        filtered = bestiary.filter_bestiary_by_region(entries, rid)
        self.assertIn(name, [n for n, _ in filtered])
        self.assertNotIn('测试无关敌人', [n for n, _ in filtered])
        self.assertEqual(bestiary.filter_bestiary_by_region(entries, 'all'), entries)

        any_item_name = next(t.get('name') for t in ITEMS.values()
                             if isinstance(t, dict) and t.get('name'))
        self.assertTrue(bestiary.get_item_source_hint(any_item_name))


if __name__ == '__main__':
    unittest.main()
