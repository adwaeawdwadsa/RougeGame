# -*- coding: utf-8 -*-
import json
import os
import tempfile
import unittest
from unittest.mock import patch

from tests.helpers import ensure_screen, make_game

from action_dispatch import dispatch_action
from character import Enemy, Player
from game_state import GameState
from runes import (RUNE_AFFIX_POOL, RUNE_AFFIX_UNLOCK_LEVELS,
                   RUNE_MAX_LEVEL, RUNE_SLOTS, RUNE_SYNTHESIS_COST, RUNE_TEMPLATES,
                   create_rune_instance, equip_rune, format_rune_effects,
                   format_rune_affix, get_rune_affix_slot_count, get_rune_affix_stats,
                   get_rune_display_name, get_rune_drop_chance, get_rune_level,
                   get_rune_quality_rank, get_rune_salvage_exp, get_rune_salvage_shards,
                   get_rune_total_stats, get_rune_types, get_rune_upgrade_cost,
                   merge_duplicate_runes, roll_rune_drop, roll_rune_quality,
                   salvage_rune, synthesize_rune, unequip_rune, upgrade_rune,
                   get_active_same_rune_entries, get_rune_same_bonus,
                   get_rune_distinct_bonus, get_rune_set_bonus)
from ui import UIRenderer


def _fixed_affix_patches(stat):
    """固定词条随机结果: 优先返回指定 stat 的词条模板, 槽位选择返回第一个候选。"""
    tpl = next(t for t in RUNE_AFFIX_POOL if t['stat'] == stat)

    def fake_choice(seq):
        if seq and isinstance(seq[0], dict) and 'unlock_level' in seq[0]:
            return seq[0]
        if tpl in seq:
            return tpl
        return seq[0]

    return (patch('runes.random.choice', side_effect=fake_choice),
            patch('runes.random.randint', return_value=tpl['min']),
            tpl)


class RuneSystemTests(unittest.TestCase):
    def test_six_runes_use_cardpocket_materials(self):
        types = get_rune_types()
        self.assertEqual(len(types), 6)
        icons = [RUNE_TEMPLATES[t]['icon'] for t in types]
        self.assertEqual(icons, [f'CardPocket_{i}.png' for i in range(1, 7)])
        for t in types:
            self.assertEqual(RUNE_TEMPLATES[t].get('icon_type'), 'image')
            self.assertTrue(format_rune_effects(RUNE_TEMPLATES[t]))

    def test_drop_chance_boss_higher_than_normal(self):
        normal = get_rune_drop_chance(1)
        elite = get_rune_drop_chance(1, is_elite=True)
        boss = get_rune_drop_chance(1, is_boss=True)
        self.assertGreater(boss, elite)
        self.assertGreater(elite, normal)
        self.assertGreaterEqual(boss, 0.8)
        self.assertLessEqual(normal, 0.2)
        self.assertGreater(get_rune_drop_chance(10, is_boss=True), boss)
        self.assertGreater(get_rune_drop_chance(10), normal)

    def test_create_rune_scales_with_floor(self):
        low = create_rune_instance('flame', floor=1)
        high = create_rune_instance('flame', floor=10)
        self.assertEqual(low['icon'], 'CardPocket_1.png')
        self.assertGreater(high['stats']['attack'], low['stats']['attack'])
        self.assertGreater(high['element_dmg']['fire'], low['element_dmg']['fire'])
        # 百分比属性不随层数膨胀
        self.assertEqual(high['stats']['crit_rate'], low['stats']['crit_rate'])

    def test_roll_rune_drop_probability(self):
        with patch('runes.random.random', return_value=0.0):
            rune = roll_rune_drop(1)
            self.assertIsNotNone(rune)
            self.assertIn(rune['rune_type'], RUNE_TEMPLATES)
        with patch('runes.random.random', return_value=0.99):
            self.assertIsNone(roll_rune_drop(1))
            # BOSS 概率 0.8: 0.99 仍可能不中, 0.5 必中
        with patch('runes.random.random', return_value=0.5):
            self.assertIsNone(roll_rune_drop(1))
            self.assertIsNotNone(roll_rune_drop(1, is_boss=True))

    def test_equip_unequip_symmetric_and_slot_limit(self):
        p = Player('测试者', 'warrior')
        base = {
            'attack': p.attack, 'defense': p.defense, 'max_hp': p.max_hp,
            'max_mp': p.max_mp, 'speed': p.speed,
            'crit_rate': p.get_talent_stat('crit_rate'),
            'dmg_reduction': p.get_talent_stat('dmg_reduction'),
            'dodge_rate': p.get_talent_stat('dodge_rate'),
            'crit_damage': p.get_talent_stat('crit_damage'),
            'elem_damage_mult': p.get_talent_stat('elem_damage_mult'),
            'skill_power_mult': p.get_talent_stat('skill_power_mult'),
            'fire': p.element_dmg.get('fire', 0),
            'ice': p.element_dmg.get('ice', 0),
        }
        p.runes = [
            create_rune_instance('flame', 1),
            create_rune_instance('earth', 1),
            create_rune_instance('frost', 1),
            create_rune_instance('storm', 1),
        ]
        for _ in range(3):
            ok, _ = equip_rune(p, 0)
            self.assertTrue(ok)
        self.assertEqual(len(p.equipped_runes), 3)

        self.assertEqual(p.attack, base['attack'] + 10)
        self.assertEqual(p.defense, base['defense'] + 8 + 5)
        self.assertEqual(p.max_hp, base['max_hp'] + 80)
        # 3 种不同符文激活 2 件套(+3暴击/+3减伤) 与 3 件套(+15暴伤/+10元素/+10技能)
        self.assertEqual(p.get_talent_stat('crit_rate'), base['crit_rate'] + 5 + 3)
        self.assertEqual(p.get_talent_stat('dmg_reduction'), base['dmg_reduction'] + 4 + 3)
        self.assertEqual(p.get_talent_stat('crit_damage'), base['crit_damage'] + 15)
        self.assertEqual(p.get_talent_stat('elem_damage_mult'), base['elem_damage_mult'] + 10)
        self.assertEqual(p.get_talent_stat('skill_power_mult'), base['skill_power_mult'] + 10)
        # storm 未装备, 闪避不变
        self.assertEqual(p.get_talent_stat('dodge_rate'), base['dodge_rate'])
        self.assertEqual(p.element_dmg['fire'], base['fire'] + 8)
        self.assertEqual(p.element_dmg['ice'], base['ice'] + 8)

        # 全部卸下后属性完全还原
        while p.equipped_runes:
            ok, _ = unequip_rune(p, 0)
            self.assertTrue(ok)
        # 卸下后重新装备 storm 验证其效果(仅1种符文, 无共鸣加成)
        storm_idx = next(i for i, r in enumerate(p.runes) if r['rune_type'] == 'storm')
        ok, _ = equip_rune(p, storm_idx)
        self.assertTrue(ok)
        self.assertEqual(p.get_talent_stat('dodge_rate'), base['dodge_rate'] + 4)
        self.assertEqual(p.get_talent_stat('crit_damage'), base['crit_damage'] + 15)
        self.assertEqual(p.speed, base['speed'] + 4)
        self.assertEqual(p.element_dmg['lightning'], 8)
        ok, _ = unequip_rune(p, 0)
        self.assertTrue(ok)
        self.assertEqual(p.attack, base['attack'])
        self.assertEqual(p.defense, base['defense'])
        self.assertEqual(p.max_hp, base['max_hp'])
        self.assertEqual(p.max_mp, base['max_mp'])
        self.assertEqual(p.speed, base['speed'])
        self.assertEqual(p.get_talent_stat('crit_rate'), base['crit_rate'])
        self.assertEqual(p.get_talent_stat('dmg_reduction'), base['dmg_reduction'])
        self.assertEqual(p.get_talent_stat('dodge_rate'), base['dodge_rate'])
        self.assertEqual(p.get_talent_stat('crit_damage'), base['crit_damage'])
        self.assertEqual(p.get_talent_stat('elem_damage_mult'), base['elem_damage_mult'])
        self.assertEqual(p.get_talent_stat('skill_power_mult'), base['skill_power_mult'])
        self.assertEqual(p.element_dmg['fire'], base['fire'])
        self.assertEqual(p.element_dmg['ice'], base['ice'])
        self.assertEqual(len(p.runes), 4)

        # 符文槽扩展为 6 个: 装备 6 枚成功, 第 7 枚提示已满
        self.assertEqual(RUNE_SLOTS, 6)
        p6 = Player('测试者', 'warrior')
        p6.runes = [create_rune_instance(t, 1) for t in get_rune_types()] + [
            create_rune_instance('flame', 1)]
        for _ in range(RUNE_SLOTS):
            ok, _ = equip_rune(p6, 0)
            self.assertTrue(ok)
        self.assertEqual(len(p6.equipped_runes), RUNE_SLOTS)
        ok, msg = equip_rune(p6, 0)
        self.assertFalse(ok)
        self.assertIn('已满', msg)
        self.assertEqual(len(p6.runes), 1)

    def test_save_load_preserves_runes_without_double_count(self):
        import save_manager
        gs = make_game()
        p = gs.player
        p.runes = [create_rune_instance('flame', 1), create_rune_instance('earth', 1)]
        ok, _ = equip_rune(p, 0)
        self.assertTrue(ok)
        ok, _ = equip_rune(p, 0)
        self.assertTrue(ok)
        saved_stats = {
            'attack': p.attack, 'defense': p.defense, 'max_hp': p.max_hp,
            'crit_rate': p.get_talent_stat('crit_rate'),
            'dmg_reduction': p.get_talent_stat('dmg_reduction'),
            'fire': p.element_dmg.get('fire', 0),
        }
        with tempfile.TemporaryDirectory() as tmp:
            with patch.object(save_manager, 'SAVE_DIR', tmp):
                saved_ok, _ = save_manager.save_game(gs, 0)
                self.assertTrue(saved_ok)
                gs2 = GameState()
                loaded_ok, _ = save_manager.load_game(gs2, 0)
                self.assertTrue(loaded_ok)
                p2 = gs2.player
                self.assertEqual(len(p2.equipped_runes), 2)
                self.assertEqual(p2.equipped_runes[0]['rune_type'], 'flame')
                self.assertEqual(p2.equipped_runes[1]['rune_type'], 'earth')
                self.assertEqual(len(p2.runes), 0)
                self.assertEqual(p2.attack, saved_stats['attack'])
                self.assertEqual(p2.defense, saved_stats['defense'])
                self.assertEqual(p2.max_hp, saved_stats['max_hp'])
                self.assertEqual(p2.get_talent_stat('crit_rate'), saved_stats['crit_rate'])
                self.assertEqual(p2.get_talent_stat('dmg_reduction'), saved_stats['dmg_reduction'])
                self.assertEqual(p2.element_dmg.get('fire', 0), saved_stats['fire'])
                # 读档后卸下符文仍能正确扣除加成(含2件套共鸣, 无重复计算/残留)
                unequip_rune(p2, 0)
                self.assertEqual(p2.attack, saved_stats['attack'] - 10)
                self.assertEqual(p2.get_talent_stat('crit_rate'), saved_stats['crit_rate'] - 5 - 3)
                self.assertEqual(p2.get_talent_stat('dmg_reduction'), saved_stats['dmg_reduction'] - 3)
                self.assertEqual(p2.element_dmg.get('fire', 0), saved_stats['fire'] - 8)

    def test_battle_drops_rune_normal_and_boss(self):
        gs = make_game()
        gs.enemies_per_floor = 99
        gs.current_enemy = Enemy('测试怪', 10, 1, 0, 1, 10, 10)
        with patch('runes.roll_rune_drop', return_value=create_rune_instance('storm', 1)) as mocked:
            gs.end_battle(victory=True)
            self.assertEqual(len(gs.player.runes), 1)
            self.assertEqual(gs.player.runes[0]['rune_type'], 'storm')
            self.assertEqual(mocked.call_args.kwargs.get('is_boss'), False)

        gs.current_enemy = Enemy('测试BOSS', 10, 1, 0, 1, 10, 10, is_boss=True)
        with patch('runes.roll_rune_drop', return_value=create_rune_instance('shadow', 1)) as mocked, \
                patch('items.generate_boss_drop', return_value=[]), \
                patch('items.drop_random_item', return_value=None):
            gs.end_battle(victory=True)
            self.assertEqual(len(gs.player.runes), 2)
            self.assertEqual(gs.player.runes[1]['rune_type'], 'shadow')
            self.assertTrue(mocked.call_args.kwargs.get('is_boss'))

    def test_rune_quality_tiers(self):
        with patch('runes.random.random', return_value=0.0):
            self.assertEqual(roll_rune_quality(1), 'common')
        with patch('runes.random.random', return_value=0.5):
            self.assertEqual(roll_rune_quality(1), 'uncommon')
        with patch('runes.random.random', return_value=0.8):
            self.assertEqual(roll_rune_quality(1), 'rare')
        with patch('runes.random.random', return_value=0.95):
            self.assertEqual(roll_rune_quality(1), 'epic')
        with patch('runes.random.random', return_value=0.99):
            self.assertEqual(roll_rune_quality(1), 'legendary')
        with patch('runes.random.random', return_value=0.9995):
            self.assertEqual(roll_rune_quality(1), 'divine')
        # 同一随机值下 BOSS 品阶高于普通怪
        with patch('runes.random.random', return_value=0.6):
            normal = roll_rune_quality(1)
            boss = roll_rune_quality(1, is_boss=True)
            self.assertGreater(get_rune_quality_rank(boss), get_rune_quality_rank(normal))

        common = create_rune_instance('flame', 1, rarity='common')
        legendary = create_rune_instance('flame', 1, rarity='legendary')
        self.assertGreater(legendary['stats']['attack'], common['stats']['attack'])
        self.assertGreater(legendary['stats']['crit_rate'], common['stats']['crit_rate'])
        self.assertGreater(legendary['element_dmg']['fire'], common['element_dmg']['fire'])
        self.assertIn('传说', get_rune_display_name(legendary))
        self.assertEqual(get_rune_display_name(common), '赤焰符文')

    def test_rune_set_bonus_requires_distinct_types(self):
        p = Player('测试者', 'warrior')
        base_crit = p.get_talent_stat('crit_rate')
        base_crit_dmg = p.get_talent_stat('crit_damage')
        base_dmg_reduction = p.get_talent_stat('dmg_reduction')
        p.runes = [
            create_rune_instance('flame', 1),
            create_rune_instance('flame', 1),
            create_rune_instance('frost', 1),
            create_rune_instance('storm', 1),
        ]
        equip_rune(p, 0)
        equip_rune(p, 0)
        # 两枚同名符文只算 1 种, 不触发异名2件套; 但激活同名2件独特效果(暴伤+20)
        self.assertEqual(p.get_talent_stat('crit_rate'), base_crit + 10)
        self.assertEqual(p.get_talent_stat('crit_damage'), base_crit_dmg + 20)
        self.assertEqual(p.get_talent_stat('dmg_reduction'), base_dmg_reduction)
        # 卸下一枚并换上 frost 后共 2 种不同符文, 激活异名2件套, 同名效果消失
        unequip_rune(p, 0)
        frost_idx = next(i for i, r in enumerate(p.runes) if r['rune_type'] == 'frost')
        equip_rune(p, frost_idx)
        self.assertEqual(p.get_talent_stat('crit_rate'), base_crit + 5 + 3)
        self.assertEqual(p.get_talent_stat('dmg_reduction'), base_dmg_reduction + 4 + 3)
        self.assertEqual(p.get_talent_stat('crit_damage'), base_crit_dmg)
        # 再装备 storm, 共 3 种不同符文, 激活 3 件套
        storm_idx = next(i for i, r in enumerate(p.runes) if r['rune_type'] == 'storm')
        equip_rune(p, storm_idx)
        self.assertEqual(p.get_talent_stat('crit_damage'), base_crit_dmg + 15 + 15)
        self.assertEqual(p.get_talent_stat('elem_damage_mult'), 10)
        self.assertEqual(p.get_talent_stat('skill_power_mult'), 10)

    def test_same_rune_two_and_four_unique_bonuses(self):
        p = Player('测试者', 'warrior')
        base_attack = p.attack
        base_crit = p.get_talent_stat('crit_rate')
        base_crit_dmg = p.get_talent_stat('crit_damage')
        base_elem_mult = p.get_talent_stat('elem_damage_mult')
        p.runes = [create_rune_instance('flame', 1) for _ in range(4)]

        # 2 枚赤焰: 2件同名效果(攻击+12 暴伤+20%)
        equip_rune(p, 0)
        equip_rune(p, 0)
        self.assertEqual(p.attack, base_attack + 20 + 12)
        self.assertEqual(p.get_talent_stat('crit_rate'), base_crit + 10)
        self.assertEqual(p.get_talent_stat('crit_damage'), base_crit_dmg + 20)

        # 3 枚仍只保留 2 件效果
        equip_rune(p, 0)
        self.assertEqual(p.attack, base_attack + 30 + 12)
        self.assertEqual(p.get_talent_stat('crit_damage'), base_crit_dmg + 20)

        # 4 枚同时激活 2 件 + 4 件进阶效果(攻击+30 暴击+8 暴伤+30 元素增伤+10)
        equip_rune(p, 0)
        self.assertEqual(p.attack, base_attack + 40 + 12 + 30)
        self.assertEqual(p.get_talent_stat('crit_rate'), base_crit + 20 + 8)
        self.assertEqual(p.get_talent_stat('crit_damage'), base_crit_dmg + 20 + 30)
        self.assertEqual(p.get_talent_stat('elem_damage_mult'), base_elem_mult + 10)

        # 卸下 1 枚(4→3): 移除 4 件效果, 保留 2 件效果
        unequip_rune(p, 0)
        self.assertEqual(p.attack, base_attack + 30 + 12)
        self.assertEqual(p.get_talent_stat('crit_rate'), base_crit + 15)
        self.assertEqual(p.get_talent_stat('crit_damage'), base_crit_dmg + 20)
        self.assertEqual(p.get_talent_stat('elem_damage_mult'), base_elem_mult)

        # 3→2 仍保留 2 件效果; 2→1 时同名效果全部移除
        unequip_rune(p, 0)
        self.assertEqual(p.attack, base_attack + 20 + 12)
        unequip_rune(p, 0)
        self.assertEqual(p.attack, base_attack + 10)
        self.assertEqual(p.get_talent_stat('crit_damage'), base_crit_dmg)
        unequip_rune(p, 0)
        self.assertEqual(p.attack, base_attack)
        self.assertEqual(p.get_talent_stat('crit_rate'), base_crit)

        # 6 枚同名只结算一次 2 件+4 件效果, 不会重复叠加
        p6 = Player('测试者', 'warrior')
        p6.runes = [create_rune_instance('flame', 1) for _ in range(6)]
        for _ in range(6):
            equip_rune(p6, 0)
        self.assertEqual(p6.attack, base_attack + 60 + 12 + 30)
        self.assertEqual(p6.get_talent_stat('crit_rate'), base_crit + 30 + 8)

    def test_combined_distinct_and_same_rune_bonuses(self):
        p = Player('测试者', 'warrior')
        base_attack = p.attack
        base_defense = p.defense
        base_crit = p.get_talent_stat('crit_rate')
        base_dmg_reduction = p.get_talent_stat('dmg_reduction')
        base_crit_dmg = p.get_talent_stat('crit_damage')
        base_elem_mult = p.get_talent_stat('elem_damage_mult')
        p.runes = ([create_rune_instance('flame', 1) for _ in range(4)]
                   + [create_rune_instance('frost', 1) for _ in range(2)])
        for _ in range(6):
            equip_rune(p, 0)
        # 异名2件套(暴击+3 减伤+3) + 赤焰同名2/4件 + 霜寒同名2件
        self.assertEqual(p.attack, base_attack + 40 + 12 + 30)
        self.assertEqual(p.defense, base_defense + 16 + 12)
        self.assertEqual(p.get_talent_stat('crit_rate'), base_crit + 20 + 8 + 3)
        self.assertEqual(p.get_talent_stat('dmg_reduction'), base_dmg_reduction + 8 + 5 + 3)
        self.assertEqual(p.get_talent_stat('crit_damage'), base_crit_dmg + 20 + 30)
        self.assertEqual(p.get_talent_stat('elem_damage_mult'), base_elem_mult + 10)
        # 共鸣明细函数
        self.assertEqual(get_rune_same_bonus(p.equipped_runes).get('attack'), 42)
        self.assertEqual(get_rune_distinct_bonus(p.equipped_runes).get('crit_rate'), 3)
        entries = {e['rune_type']: e['tiers'] for e in get_active_same_rune_entries(p.equipped_runes)}
        self.assertEqual(entries.get('flame'), [2, 4])
        self.assertEqual(entries.get('frost'), [2])

    def test_save_load_preserves_same_rune_bonus(self):
        import save_manager
        gs = make_game()
        p = gs.player
        p.runes = [create_rune_instance('flame', 1) for _ in range(4)]
        for _ in range(4):
            equip_rune(p, 0)
        saved = {
            'attack': p.attack,
            'crit_rate': p.get_talent_stat('crit_rate'),
            'crit_damage': p.get_talent_stat('crit_damage'),
            'elem_damage_mult': p.get_talent_stat('elem_damage_mult'),
        }
        with tempfile.TemporaryDirectory() as tmp:
            with patch.object(save_manager, 'SAVE_DIR', tmp):
                ok, _ = save_manager.save_game(gs, 0)
                self.assertTrue(ok)
                gs2 = GameState()
                ok, _ = save_manager.load_game(gs2, 0)
                self.assertTrue(ok)
                p2 = gs2.player
                self.assertEqual(len(p2.equipped_runes), 4)
                self.assertEqual(p2.attack, saved['attack'])
                self.assertEqual(p2.get_talent_stat('crit_rate'), saved['crit_rate'])
                self.assertEqual(p2.get_talent_stat('crit_damage'), saved['crit_damage'])
                self.assertEqual(p2.get_talent_stat('elem_damage_mult'), saved['elem_damage_mult'])
                # 读档后卸下一枚: 正确移除 4 件效果并保留 2 件效果
                unequip_rune(p2, 0)
                self.assertEqual(p2.attack, saved['attack'] - 10 - 30)
                self.assertEqual(p2.get_talent_stat('crit_rate'), saved['crit_rate'] - 5 - 8)
                self.assertEqual(p2.get_talent_stat('crit_damage'), saved['crit_damage'] - 30)
                self.assertEqual(p2.get_talent_stat('elem_damage_mult'), saved['elem_damage_mult'] - 10)
                # 再卸下一枚(3→2)仍保留 2 件效果
                unequip_rune(p2, 0)
                self.assertEqual(p2.attack, saved['attack'] - 20 - 30)
                self.assertEqual(p2.get_talent_stat('crit_damage'), saved['crit_damage'] - 30)
                # 2→1 移除 2 件效果
                unequip_rune(p2, 0)
                self.assertEqual(p2.attack, saved['attack'] - 30 - 42)
                self.assertEqual(p2.get_talent_stat('crit_damage'), saved['crit_damage'] - 50)

    def test_merge_duplicate_runes_and_equipped_preservation(self):
        p = Player('测试者', 'warrior')
        base_attack = p.attack
        # 9 枚普通赤焰符文 -> 1 枚稀有赤焰符文(链式合成)
        p.runes = [create_rune_instance('flame', 2, rarity='common') for _ in range(9)]
        logs = merge_duplicate_runes(p)
        self.assertEqual(len(logs), 4)
        self.assertEqual(len(p.runes), 1)
        merged = p.runes[0]
        self.assertEqual(merged['rune_type'], 'flame')
        self.assertEqual(merged['rarity'], 'rare')
        self.assertEqual(merged['floor'], 2)

        # 背包 2 枚 + 已装备 1 枚 -> 合成后成品补回装备槽
        p2 = Player('测试者', 'warrior')
        base_defense = p2.defense
        p2.runes = [create_rune_instance('frost', 1, rarity='common')]
        equip_rune(p2, 0)
        p2.runes.extend([create_rune_instance('frost', 1, rarity='common'),
                         create_rune_instance('frost', 1, rarity='common')])
        logs2 = merge_duplicate_runes(p2)
        self.assertEqual(len(logs2), 1)
        self.assertEqual(len(p2.runes), 0)
        self.assertEqual(len(p2.equipped_runes), 1)
        self.assertEqual(p2.equipped_runes[0]['rarity'], 'uncommon')
        # 优秀品阶霜寒符文防御 = round(8 * 1.2) = 10
        self.assertEqual(p2.defense, base_defense + 10)

    def test_battle_auto_merges_third_duplicate(self):
        gs = make_game()
        gs.enemies_per_floor = 99
        for _ in range(3):
            gs.current_enemy = Enemy('测试怪', 10, 1, 0, 1, 10, 10)
            with patch('runes.roll_rune_drop', return_value=create_rune_instance('flame', 1, rarity='common')):
                gs.end_battle(victory=True)
        self.assertEqual(len(gs.player.runes), 1)
        self.assertEqual(gs.player.runes[0]['rarity'], 'uncommon')

    def test_salvage_rune_gains_exp_and_shards(self):
        p = Player('测试者', 'warrior')
        rune = create_rune_instance('flame', 2, rarity='rare', level=3)
        expected_exp = get_rune_salvage_exp(rune)
        expected_shards = get_rune_salvage_shards(rune)
        p.runes = [rune]
        self.assertEqual(p.rune_exp, 0)
        self.assertEqual(p.rune_shards, 0)
        ok, msg, gained_exp, gained_shards = salvage_rune(p, 0)
        self.assertTrue(ok)
        self.assertEqual(gained_exp, expected_exp)
        self.assertEqual(gained_shards, expected_shards)
        self.assertEqual(p.rune_exp, expected_exp)
        self.assertEqual(p.rune_shards, expected_shards)
        self.assertEqual(len(p.runes), 0)
        self.assertIn('符文碎片', msg)
        self.assertIn('符文经验', msg)
        # 无效索引不产生收益
        ok2, _, gained2, shards2 = salvage_rune(p, 0)
        self.assertFalse(ok2)
        self.assertEqual(gained2, 0)
        self.assertEqual(shards2, 0)

    def test_upgrade_rune_consumes_exp_and_caps_level(self):
        p = Player('测试者', 'warrior')
        rune = create_rune_instance('flame', 1, rarity='common')
        p.runes = [rune]
        cost = get_rune_upgrade_cost(rune)
        # 经验不足
        p.rune_exp = cost - 1
        ok, msg = upgrade_rune(p, 0)
        self.assertFalse(ok)
        self.assertIn('不足', msg)
        self.assertEqual(get_rune_level(rune), 1)
        # 经验充足: 升到2级并扣除经验
        p.rune_exp = cost + 50
        old_attack = rune['stats']['attack']
        ok, msg = upgrade_rune(p, 0)
        self.assertTrue(ok)
        self.assertEqual(get_rune_level(rune), 2)
        self.assertEqual(p.rune_exp, 50)
        self.assertGreater(rune['stats']['attack'], old_attack)
        # 连续强化到满级后不可再升
        p.rune_exp = 1000000
        while get_rune_level(rune) < RUNE_MAX_LEVEL:
            ok, _ = upgrade_rune(p, 0)
            self.assertTrue(ok)
        ok, msg = upgrade_rune(p, 0)
        self.assertFalse(ok)
        self.assertIn('最高等级', msg)
        self.assertEqual(get_rune_level(rune), RUNE_MAX_LEVEL)

    def test_upgrade_equipped_rune_updates_player_stats(self):
        p = Player('测试者', 'warrior')
        base_attack = p.attack
        base_crit = p.get_talent_stat('crit_rate')
        p.runes = [create_rune_instance('flame', 1, rarity='common')]
        equip_rune(p, 0)
        self.assertEqual(p.attack, base_attack + 10)
        p.rune_exp = 1000
        for _ in range(3):
            ok, _ = upgrade_rune(p, 0, equipped=True)
            self.assertTrue(ok)
        rune = p.equipped_runes[0]
        self.assertEqual(get_rune_level(rune), 4)
        self.assertEqual(p.attack, base_attack + rune['stats']['attack'])
        self.assertEqual(p.get_talent_stat('crit_rate'), base_crit + rune['stats']['crit_rate'])
        self.assertGreater(rune['stats']['attack'], 10)
        # 卸下后属性完全还原
        unequip_rune(p, 0)
        self.assertEqual(p.attack, base_attack)
        self.assertEqual(p.get_talent_stat('crit_rate'), base_crit)

    def test_save_load_preserves_rune_level_and_exp(self):
        import save_manager
        gs = make_game()
        p = gs.player
        rune = create_rune_instance('flame', 1, rarity='common')
        p.runes = [rune]
        p.rune_exp = 500
        upgrade_rune(p, 0)
        saved_attack_stat = p.runes[0]['stats']['attack']
        saved_level = get_rune_level(p.runes[0])
        with tempfile.TemporaryDirectory() as tmp:
            with patch.object(save_manager, 'SAVE_DIR', tmp):
                ok, _ = save_manager.save_game(gs, 0)
                self.assertTrue(ok)
                gs2 = GameState()
                ok, _ = save_manager.load_game(gs2, 0)
                self.assertTrue(ok)
                p2 = gs2.player
                self.assertEqual(p2.rune_exp, p.rune_exp)
                self.assertEqual(len(p2.runes), 1)
                self.assertEqual(get_rune_level(p2.runes[0]), saved_level)
                self.assertEqual(p2.runes[0]['stats']['attack'], saved_attack_stat)

    def test_rune_screen_render_and_actions(self):
        screen = ensure_screen((1280, 720))
        renderer = UIRenderer(screen)
        gs = make_game()
        gs.state = 'game'
        gs.active_menu = None
        gs.player.runes = [create_rune_instance('flame', 1), create_rune_instance('frost', 1)]

        self.assertTrue(dispatch_action('explore_runes', gs, renderer, screen, None))
        self.assertEqual(gs.active_menu, 'runes')
        renderer.render(gs, 0.016, 60)
        actions = [b['action'] for b in renderer.buttons]
        self.assertIn('rune_equip_0', actions)
        self.assertIn('rune_equip_1', actions)
        self.assertIn('rune_merge_all', actions)
        self.assertNotIn('close_runes', actions)

        # 强化/分解按钮存在且可触发
        self.assertIn('rune_upgrade_bag_0', actions)
        self.assertIn('rune_salvage_0', actions)
        gs.player.rune_exp = 1000
        self.assertTrue(dispatch_action('rune_upgrade_bag_0', gs, renderer, screen, None))
        self.assertEqual(get_rune_level(gs.player.runes[0]), 2)
        self.assertIn('强化至 Lv.2', gs.rune_notice_text)
        self.assertTrue(dispatch_action('rune_salvage_0', gs, renderer, screen, None))
        self.assertEqual(len(gs.player.runes), 1)
        self.assertIn('获得', gs.rune_notice_text)
        self.assertGreater(gs.player.rune_exp, 0)
        self.assertGreater(gs.player.rune_shards, 0)

        self.assertTrue(dispatch_action('rune_equip_0', gs, renderer, screen, None))
        self.assertEqual(len(gs.player.equipped_runes), 1)
        # 再装备第二枚不同符文, 激活2件套共鸣并渲染
        gs.player.runes.append(create_rune_instance('flame', 1))
        self.assertTrue(dispatch_action('rune_equip_0', gs, renderer, screen, None))
        self.assertEqual(len(gs.player.equipped_runes), 2)
        renderer.render(gs, 0.016, 60)
        actions = [b['action'] for b in renderer.buttons]
        self.assertIn('rune_unequip_0', actions)
        self.assertIn('rune_unequip_1', actions)
        self.assertIn('rune_upgrade_eq_0', actions)
        gs.player.rune_exp = 1000
        lv_before = get_rune_level(gs.player.equipped_runes[0])
        self.assertTrue(dispatch_action('rune_upgrade_eq_0', gs, renderer, screen, None))
        self.assertEqual(get_rune_level(gs.player.equipped_runes[0]), lv_before + 1)

        # 合成按钮: 3 枚同名同品阶可合成
        gs.player.runes = [create_rune_instance('flame', 1, rarity='common') for _ in range(3)]
        self.assertTrue(dispatch_action('rune_merge_all', gs, renderer, screen, None))
        self.assertEqual(len(gs.player.runes), 1)
        self.assertEqual(gs.player.runes[0]['rarity'], 'uncommon')
        self.assertIn('合成成功', gs.rune_notice_text)

        self.assertTrue(dispatch_action('rune_unequip_0', gs, renderer, screen, None))
        self.assertEqual(len(gs.player.equipped_runes), 1)

        self.assertTrue(dispatch_action('close_runes', gs, renderer, screen, None))
        self.assertIsNone(gs.active_menu)

    def test_six_rune_slots_layout_and_resonance_display(self):
        screen = ensure_screen((800, 600))
        renderer = UIRenderer(screen)
        gs = make_game()
        gs.state = 'game'
        gs.active_menu = 'runes'
        gs.player.runes = []
        gs.player.equipped_runes = (
            [create_rune_instance('flame', 1) for _ in range(4)]
            + [create_rune_instance('frost', 1) for _ in range(2)]
        )
        renderer.render(gs, 0.016, 60)
        actions = [b['action'] for b in renderer.buttons]
        for i in range(6):
            self.assertIn(f'rune_unequip_{i}', actions)
            self.assertIn(f'rune_upgrade_eq_{i}', actions)
        for b in renderer.buttons:
            r = b['rect']
            self.assertGreaterEqual(r.left, 0)
            self.assertGreaterEqual(r.top, 0)
            self.assertLessEqual(r.right, 800)
            self.assertLessEqual(r.bottom, 600)
        # 大分辨率同样正常渲染
        screen2 = ensure_screen((1600, 900))
        renderer2 = UIRenderer(screen2)
        renderer2.render(gs, 0.016, 60)
        self.assertIn('rune_unequip_5', [b['action'] for b in renderer2.buttons])

    # ===== 符文碎片 / 合成 / 史诗以上词条 =====

    def test_affix_slots_by_rarity_and_locked_display(self):
        for rarity, expected in (('common', 0), ('uncommon', 0), ('rare', 0),
                                 ('epic', 2), ('legendary', 3), ('divine', 4)):
            self.assertEqual(get_rune_affix_slot_count(rarity), expected)
            rune = create_rune_instance('flame', 1, rarity=rarity)
            self.assertEqual(len(rune.get('affixes', [])), expected)
            for slot in rune.get('affixes', []):
                self.assertFalse(slot['unlocked'])
                self.assertIsNone(slot['stat'])
                self.assertEqual(slot['value'], 0)
            self.assertEqual(get_rune_affix_stats(rune), {})
            # 未解锁词条不提供属性
            self.assertEqual(get_rune_total_stats(rune), rune['stats'])
            effects = format_rune_effects(rune)
            if expected:
                self.assertTrue(any('未解锁词条' in line for line in effects))
                self.assertEqual(
                    [s['unlock_level'] for s in rune['affixes']],
                    RUNE_AFFIX_UNLOCK_LEVELS[:expected])

    def test_affix_unlocks_on_upgrade_levels(self):
        p = Player('测试者', 'warrior')
        rune = create_rune_instance('flame', 1, rarity='epic')
        p.runes = [rune]
        p.rune_exp = 100000
        c1, c2, tpl = _fixed_affix_patches('crit_rate')
        with c1, c2:
            # 1 -> 2 级未到解锁等级
            ok, msg = upgrade_rune(p, 0)
            self.assertTrue(ok)
            self.assertEqual(get_rune_level(rune), 2)
            self.assertNotIn('解锁词条', msg)
            self.assertEqual(get_rune_affix_stats(rune), {})
            # 2 -> 3 级解锁第一个词条
            ok, msg = upgrade_rune(p, 0)
            self.assertTrue(ok)
            self.assertEqual(get_rune_level(rune), 3)
            self.assertIn('解锁词条', msg)
            self.assertIn('暴击', msg)
            self.assertEqual(get_rune_affix_stats(rune), {'crit_rate': tpl['min']})
            self.assertTrue(any('词条·暴击' in line for line in format_rune_effects(rune)))
            # 3 -> 4 级无新词条, 4 -> 5 级解锁第二个词条
            ok, msg = upgrade_rune(p, 0)
            self.assertTrue(ok)
            self.assertNotIn('解锁词条', msg)
            ok, msg = upgrade_rune(p, 0)
            self.assertTrue(ok)
            self.assertEqual(get_rune_level(rune), 5)
            self.assertIn('解锁词条', msg)
        unlocked = [a for a in rune['affixes'] if a['unlocked']]
        self.assertEqual(len(unlocked), 2)
        self.assertEqual(unlocked[0]['stat'], 'crit_rate')
        self.assertEqual(format_rune_affix(unlocked[0]), f"暴击 +{tpl['min']}%")
        self.assertEqual(unlocked[1]['stat'], 'crit_damage')
        self.assertFalse(rune['affixes'][0]['unlocked'] is False)

    def test_affix_stats_apply_to_equipped_and_unequip_symmetric(self):
        p = Player('测试者', 'warrior')
        base_attack = p.attack
        base_crit = p.get_talent_stat('crit_rate')

        # 扁平属性词条(攻击): 霜寒符文本身无攻击, 便于验证词条独立生效
        c1, c2, atk_tpl = _fixed_affix_patches('attack')
        with c1, c2:
            flat_rune = create_rune_instance('frost', 1, rarity='epic', level=3)
        self.assertEqual(get_rune_affix_stats(flat_rune), {'attack': atk_tpl['min']})
        p.runes = [flat_rune]
        ok, _ = equip_rune(p, 0)
        self.assertTrue(ok)
        self.assertEqual(p.attack, base_attack + atk_tpl['min'])
        ok, _ = unequip_rune(p, 0)
        self.assertTrue(ok)
        self.assertEqual(p.attack, base_attack)

        # 百分比词条(暴击)
        c3, c4, crit_tpl = _fixed_affix_patches('crit_rate')
        with c3, c4:
            pct_rune = create_rune_instance('flame', 1, rarity='epic', level=3)
        self.assertEqual(get_rune_affix_stats(pct_rune), {'crit_rate': crit_tpl['min']})
        p.runes = [pct_rune]
        ok, _ = equip_rune(p, 0)
        self.assertTrue(ok)
        self.assertEqual(
            p.get_talent_stat('crit_rate'),
            base_crit + pct_rune['stats']['crit_rate'] + crit_tpl['min'])
        ok, _ = unequip_rune(p, 0)
        self.assertTrue(ok)
        self.assertEqual(p.get_talent_stat('crit_rate'), base_crit)

    def test_upgrade_equipped_epic_unlocks_affix_updates_stats(self):
        p = Player('测试者', 'warrior')
        base_crit = p.get_talent_stat('crit_rate')
        base_attack = p.attack
        c1, c2, tpl = _fixed_affix_patches('crit_rate')
        with c1, c2:
            rune = create_rune_instance('flame', 1, rarity='epic', level=2)
            p.runes = [rune]
            equip_rune(p, 0)
            self.assertEqual(p.get_talent_stat('crit_rate'),
                             base_crit + rune['stats']['crit_rate'])
            p.rune_exp = 100000
            ok, msg = upgrade_rune(p, 0, equipped=True)
            self.assertTrue(ok)
            self.assertIn('解锁词条', msg)
            self.assertEqual(get_rune_level(rune), 3)
            self.assertEqual(get_rune_affix_stats(rune), {'crit_rate': tpl['min']})
            self.assertEqual(
                p.get_talent_stat('crit_rate'),
                base_crit + rune['stats']['crit_rate'] + tpl['min'])
            self.assertEqual(p.attack, base_attack + rune['stats']['attack'])
            ok, _ = unequip_rune(p, 0)
            self.assertTrue(ok)
            self.assertEqual(p.get_talent_stat('crit_rate'), base_crit)
            self.assertEqual(p.attack, base_attack)

    def test_synthesize_rune_consumes_shards(self):
        p = Player('测试者', 'warrior')
        p.rune_shards = RUNE_SYNTHESIS_COST - 1
        ok, msg, rune = synthesize_rune(p, floor=1)
        self.assertFalse(ok)
        self.assertIsNone(rune)
        self.assertIn('不足', msg)
        self.assertEqual(len(p.runes), 0)

        p.rune_shards = RUNE_SYNTHESIS_COST
        with patch('runes.random.choice', return_value='frost'), \
                patch('runes.random.random', return_value=0.0):
            ok, msg, rune = synthesize_rune(p, floor=1)
        self.assertTrue(ok)
        self.assertEqual(p.rune_shards, 0)
        self.assertEqual(len(p.runes), 1)
        self.assertEqual(rune['rune_type'], 'frost')
        self.assertEqual(rune['rarity'], 'common')
        self.assertIn('符文碎片', msg)
        self.assertIn('合成获得', msg)

        # 指定类型 + 高品阶随机
        p.rune_shards = RUNE_SYNTHESIS_COST * 2
        with patch('runes.random.random', return_value=0.999):
            ok, msg, rune2 = synthesize_rune(p, floor=10, rune_type='flame')
        self.assertTrue(ok)
        self.assertEqual(rune2['rune_type'], 'flame')
        self.assertEqual(rune2['rarity'], 'divine')
        self.assertEqual(p.rune_shards, RUNE_SYNTHESIS_COST)

    def test_save_load_preserves_affixes_shards_and_no_double_count(self):
        import save_manager
        gs = make_game()
        p = gs.player
        c1, c2, tpl = _fixed_affix_patches('attack')
        with c1, c2:
            rune = create_rune_instance('flame', 1, rarity='epic', level=3)
        p.runes = [rune]
        equip_rune(p, 0)
        p.rune_shards = 77
        expected_attack = p.attack
        expected_crit = p.get_talent_stat('crit_rate')
        with tempfile.TemporaryDirectory() as tmp:
            with patch.object(save_manager, 'SAVE_DIR', tmp):
                ok, _ = save_manager.save_game(gs, 0)
                self.assertTrue(ok)
                gs2 = GameState()
                ok, _ = save_manager.load_game(gs2, 0)
                self.assertTrue(ok)
        p2 = gs2.player
        self.assertEqual(p2.rune_shards, 77)
        self.assertEqual(len(p2.equipped_runes), 1)
        r2 = p2.equipped_runes[0]
        self.assertEqual(len(r2['affixes']), 2)
        self.assertTrue(r2['affixes'][0]['unlocked'])
        self.assertFalse(r2['affixes'][1]['unlocked'])
        self.assertEqual(get_rune_affix_stats(r2), {'attack': tpl['min']})
        self.assertEqual(p2.attack, expected_attack)
        self.assertEqual(p2.get_talent_stat('crit_rate'), expected_crit)
        # 读档后卸下仍对称还原
        total = get_rune_total_stats(r2)
        ok, _ = unequip_rune(p2, 0)
        self.assertTrue(ok)
        self.assertEqual(p2.attack, expected_attack - total['attack'])
        self.assertEqual(p2.get_talent_stat('crit_rate'), expected_crit - total['crit_rate'])

    def test_legacy_save_migrates_rune_affixes(self):
        import save_manager
        gs = make_game()
        p = gs.player
        base_attack = p.attack
        rune = create_rune_instance('flame', 1, rarity='epic', level=3)
        # 模拟旧存档: 无词条结构与符文碎片字段
        rune['affixes'] = []
        p.runes = [rune]
        equip_rune(p, 0)
        expected_old_attack = p.attack
        self.assertEqual(expected_old_attack, base_attack + rune['stats']['attack'])
        with tempfile.TemporaryDirectory() as tmp:
            with patch.object(save_manager, 'SAVE_DIR', tmp):
                ok, _ = save_manager.save_game(gs, 0)
                self.assertTrue(ok)
                path = save_manager._slot_filename(0)
                with open(path, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                data['player'].pop('rune_shards', None)
                with open(path, 'w', encoding='utf-8') as f:
                    json.dump(data, f, ensure_ascii=False)
                gs2 = GameState()
                c1, c2, tpl = _fixed_affix_patches('attack')
                with c1, c2:
                    ok, _ = save_manager.load_game(gs2, 0)
                self.assertTrue(ok)
        p2 = gs2.player
        self.assertEqual(p2.rune_shards, 0)
        r2 = p2.equipped_runes[0]
        self.assertEqual(len(r2['affixes']), 2)
        self.assertEqual(get_rune_affix_stats(r2), {'attack': tpl['min']})
        self.assertEqual(p2.attack, expected_old_attack + tpl['min'])
        ok, _ = unequip_rune(p2, 0)
        self.assertTrue(ok)
        self.assertEqual(p2.attack, base_attack)

    def test_rune_ui_synthesize_button_and_salvage_shards(self):
        screen = ensure_screen((1280, 720))
        renderer = UIRenderer(screen)
        gs = make_game()
        gs.state = 'game'
        gs.active_menu = 'runes'
        gs.player.runes = [create_rune_instance('flame', 1)]
        gs.player.rune_shards = RUNE_SYNTHESIS_COST - 1
        renderer.render(gs, 0.016, 60)
        actions = [b['action'] for b in renderer.buttons]
        self.assertNotIn('rune_synthesize', actions)

        # 分解获得符文碎片, 达到合成门槛后出现合成按钮
        self.assertTrue(dispatch_action('rune_salvage_0', gs, renderer, screen, None))
        self.assertIn('符文碎片', gs.rune_notice_text)
        self.assertGreaterEqual(gs.player.rune_shards, RUNE_SYNTHESIS_COST)
        renderer.render(gs, 0.016, 60)
        actions = [b['action'] for b in renderer.buttons]
        self.assertIn('rune_synthesize', actions)

        shards_before = gs.player.rune_shards
        with patch('runes.random.choice', return_value='flame'), \
                patch('runes.random.random', return_value=0.0):
            self.assertTrue(dispatch_action('rune_synthesize', gs, renderer, screen, None))
        self.assertEqual(gs.player.rune_shards, shards_before - RUNE_SYNTHESIS_COST)
        self.assertEqual(len(gs.player.runes), 1)
        self.assertIn('合成获得', gs.rune_notice_text)

    def test_rune_hover_tooltip_shows_all_bonuses(self):
        screen = ensure_screen((1280, 720))
        renderer = UIRenderer(screen)
        gs = make_game()
        gs.state = 'game'
        gs.active_menu = 'runes'
        gs.settings['show_tips'] = True
        c1, c2, tpl = _fixed_affix_patches('crit_rate')
        with c1, c2:
            rune = create_rune_instance('flame', 2, rarity='epic', level=3)
        gs.player.runes = [rune]

        # 未悬停在符文卡片上时不显示弹窗
        renderer.mouse_pos = (2, 2)
        renderer.render(gs, 0.016, 60)
        self.assertIsNone(renderer.rune_tooltip_rect)
        self.assertEqual(renderer.rune_tooltip_lines, [])

        # 悬停背包中的符文卡片
        card_rect = next(b['rect'] for b in renderer.buttons if b['action'] == 'rune_equip_0')
        renderer.mouse_pos = card_rect.center
        renderer.render(gs, 0.016, 60)
        tip_rect = renderer.rune_tooltip_rect
        self.assertIsNotNone(tip_rect)
        self.assertGreaterEqual(tip_rect.left, 0)
        self.assertGreaterEqual(tip_rect.top, 0)
        self.assertLessEqual(tip_rect.right, 1280)
        self.assertLessEqual(tip_rect.bottom, 720)
        joined = '\n'.join(renderer.rune_tooltip_lines)
        self.assertIn('赤焰符文', joined)
        self.assertIn('Lv.3', joined)
        self.assertIn('基础属性', joined)
        self.assertIn('元素伤害', joined)
        self.assertIn('火焰伤害', joined)
        self.assertIn('符文词条', joined)
        self.assertIn(f"词条·暴击 +{tpl['min']}%", joined)
        self.assertIn('未解锁词条（强化至 Lv.5 随机解锁）', joined)
        self.assertIn('同名共鸣', joined)
        # 弹窗包含卡面可能被截断的全部基础属性
        for stat, value in rune['stats'].items():
            from runes import _RUNE_STAT_SHORT_NAMES
            self.assertIn(f"{_RUNE_STAT_SHORT_NAMES.get(stat, stat)} +{value}", joined)

        # 悬停已装备符文槽同样显示
        equip_rune(gs.player, 0)
        renderer.render(gs, 0.016, 60)
        eq_rect = next(b['rect'] for b in renderer.buttons if b['action'] == 'rune_unequip_0')
        renderer.mouse_pos = eq_rect.center
        renderer.render(gs, 0.016, 60)
        self.assertIsNotNone(renderer.rune_tooltip_rect)
        self.assertIn('符文词条', '\n'.join(renderer.rune_tooltip_lines))

        # 关闭提示设置后不再显示
        gs.settings['show_tips'] = False
        renderer.render(gs, 0.016, 60)
        self.assertIsNone(renderer.rune_tooltip_rect)


if __name__ == '__main__':
    unittest.main()
