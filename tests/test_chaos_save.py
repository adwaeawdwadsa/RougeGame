# -*- coding: utf-8 -*-
import json
import os
import random
import tempfile
import unittest

from tests.helpers import make_game

import save_manager
import game_modes
from game_modes import (apply_chaos_enemy_affixes, apply_game_mode, get_main_menu_options)
from game_state import GameState
from data.classes import CLASSES
from character import get_random_enemy


class ChaosModeTests(unittest.TestCase):
    def test_chaos_locked_falls_back_to_normal(self):
        gs = make_game(rebirth_count=0)
        apply_game_mode(gs, 'chaos')
        self.assertEqual(gs.game_mode, 'normal')
        options = [k for _, k in get_main_menu_options(gs)]
        self.assertNotIn('chaos', options)

    def test_chaos_unlocked_menu_and_mode(self):
        gs = make_game(rebirth_count=5)
        options = [k for _, k in get_main_menu_options(gs)]
        self.assertIn('chaos', options)
        apply_game_mode(gs, 'chaos')
        self.assertEqual(gs.game_mode, 'chaos')
        self.assertEqual(gs.enemies_per_floor, 5)
        self.assertEqual(gs.boss_floor_interval, 3)

    def test_chaos_enemy_affixes(self):
        random.seed(11)
        e_low = get_random_enemy(3, 'normal')
        base_exp, base_gold = e_low.exp_reward, e_low.gold_reward
        affixes = apply_chaos_enemy_affixes(e_low, floor=3)
        self.assertEqual(len(affixes), 1)
        self.assertTrue(e_low.chaos_affix_desc)
        self.assertIn('【', e_low.name)
        self.assertGreater(e_low.exp_reward, base_exp)
        self.assertGreater(e_low.gold_reward, base_gold)
        # 重复调用不会叠加
        hp = e_low.max_hp
        self.assertEqual(apply_chaos_enemy_affixes(e_low, floor=3), affixes)
        self.assertEqual(e_low.max_hp, hp)

        random.seed(12)
        e_high = get_random_enemy(8, 'normal')
        self.assertEqual(len(apply_chaos_enemy_affixes(e_high, floor=8)), 2)

    def test_chaos_floor_event_before_room(self):
        random.seed(21)
        gs = make_game(rebirth_count=5)
        apply_game_mode(gs, 'chaos')
        gs.dungeon_floor = 2  # 非BOSS层
        gs._enter_new_floor()
        self.assertEqual(gs.active_menu, 'random_event')
        self.assertIsNotNone(gs.pending_random_event)
        self.assertTrue(gs._chaos_floor_event_pending)
        gs.resolve_random_event(0)
        self.assertEqual(gs.active_menu, 'random_event_result')
        gs.close_event_result()
        self.assertFalse(gs._chaos_floor_event_pending)
        self.assertEqual(gs.active_menu, 'room_select')

    def test_chaos_boss_floor_event_then_boss_battle(self):
        random.seed(22)
        gs = make_game(rebirth_count=5)
        apply_game_mode(gs, 'chaos')
        gs.dungeon_floor = 3  # BOSS层
        gs._enter_new_floor()
        self.assertEqual(gs.active_menu, 'random_event')
        gs.resolve_random_event(0)
        gs.close_event_result()
        self.assertTrue(gs.battle_active)
        self.assertIsNotNone(gs.current_enemy)
        self.assertTrue(gs.current_enemy.is_boss)
        # 混沌词缀也应用到BOSS
        self.assertTrue(getattr(gs.current_enemy, 'chaos_affixes', []))


class SaveRoundTripTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.old_dir = save_manager.SAVE_DIR
        save_manager.SAVE_DIR = self.tmp.name

    def tearDown(self):
        save_manager.SAVE_DIR = self.old_dir
        self.tmp.cleanup()

    def test_save_load_roundtrip_chaos_assassin(self):
        gs = make_game(list(CLASSES.keys()).index('assassin'), rebirth_count=5)
        gs.game_mode = 'chaos'
        apply_game_mode(gs, 'chaos')
        gs.dungeon_floor = 7
        gs.enemies_defeated_floor = 2
        gs.total_kills = 42
        gs.total_gold = 1234
        gs.player.gold = 888
        gs.settings['difficulty'] = 'hard'
        weapon_name = gs.player.equipped_items['weapon']['name']

        ok, path = save_manager.save_game(gs, 0)
        self.assertTrue(ok)
        self.assertTrue(os.path.exists(path))

        gs2 = GameState()
        ok, msg = save_manager.load_game(gs2, 0)
        self.assertTrue(ok, msg)
        self.assertEqual(gs2.game_mode, 'chaos')
        self.assertEqual(gs2.rebirth_count, 5)
        self.assertEqual(gs2.dungeon_floor, 7)
        self.assertEqual(gs2.enemies_defeated_floor, 2)
        self.assertEqual(gs2.total_kills, 42)
        self.assertEqual(gs2.player.char_class, 'assassin')
        self.assertEqual(gs2.player.gold, 888)
        self.assertEqual(gs2.player.equipped_items['weapon']['name'], weapon_name)
        self.assertEqual(gs2.get_difficulty(), 'hard')

    def test_corrupt_save_returns_error(self):
        os.makedirs(save_manager.SAVE_DIR, exist_ok=True)
        with open(os.path.join(save_manager.SAVE_DIR, 'save_slot_1.json'), 'w', encoding='utf-8') as f:
            f.write('{bad json')
        gs = GameState()
        ok, msg = save_manager.load_game(gs, 1)
        self.assertFalse(ok)
        self.assertIn('损坏', msg)

    def test_hard_save_falls_back_when_not_unlocked(self):
        gs = make_game(rebirth_count=0)
        gs.settings['difficulty'] = 'hard'
        save_manager.save_game(gs, 2)
        gs2 = GameState()
        ok, msg = save_manager.load_game(gs2, 2)
        self.assertTrue(ok, msg)
        self.assertEqual(gs2.settings['difficulty'], 'normal')
        self.assertEqual(gs2.get_difficulty(), 'normal')


class DailyModeTests(unittest.TestCase):
    def test_daily_seed_deterministic(self):
        g1 = make_game()
        apply_game_mode(g1, 'daily')
        seed1 = g1.daily_seed
        val1 = random.random()

        g2 = make_game()
        apply_game_mode(g2, 'daily')
        seed2 = g2.daily_seed
        val2 = random.random()
        self.assertEqual(seed1, seed2)
        self.assertEqual(val1, val2)

    def test_daily_save_load_restores_seed_and_rng(self):
        tmp = tempfile.TemporaryDirectory()
        old_save_dir = save_manager.SAVE_DIR
        save_manager.SAVE_DIR = tmp.name
        try:
            gs = make_game()
            apply_game_mode(gs, 'daily')
            gs.dungeon_floor = 4
            gs.total_kills = 12
            ok, _ = save_manager.save_game(gs, 0)
            self.assertTrue(ok)
            expected_next = random.random()

            gs2 = GameState()
            ok, msg = save_manager.load_game(gs2, 0)
            self.assertTrue(ok, msg)
            self.assertEqual(gs2.game_mode, 'daily')
            self.assertEqual(gs2.daily_seed, gs.daily_seed)
            self.assertEqual(random.random(), expected_next)
        finally:
            save_manager.SAVE_DIR = old_save_dir
            tmp.cleanup()


class RecordAndAuctionTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.old_records_file = game_modes.RECORDS_FILE
        self.old_save_dir = game_modes.SAVE_DIR
        game_modes.SAVE_DIR = self.tmp.name
        game_modes.RECORDS_FILE = os.path.join(self.tmp.name, 'game_records.json')
        game_modes.GameRecordManager._instance = None

    def tearDown(self):
        game_modes.RECORDS_FILE = self.old_records_file
        game_modes.SAVE_DIR = self.old_save_dir
        game_modes.GameRecordManager._instance = None
        self.tmp.cleanup()

    def test_record_current_run_dedupes_and_records_on_menu_return(self):
        gs = make_game(rebirth_count=5)
        gs.game_mode = 'endless'
        gs.dungeon_floor = 5
        gs.total_kills = 10
        game_modes.record_current_run(gs)
        game_modes.record_current_run(gs)
        rm = game_modes.GameRecordManager.get()
        self.assertEqual(rm.get_endless_records()['max_floor'], 5)
        self.assertEqual(rm.get_endless_records()['runs'], 1)

        # 返回主菜单时同样记录当前模式成绩
        gs2 = make_game(rebirth_count=5)
        gs2.game_mode = 'chaos'
        gs2.dungeon_floor = 7
        gs2.total_kills = 20
        gs2.reset_to_main_menu()
        rm2 = game_modes.GameRecordManager.get()
        self.assertEqual(rm2.get_chaos_records()['max_floor'], 7)
        self.assertEqual(rm2.get_chaos_records()['runs'], 1)

    def test_daily_record_on_ending(self):
        gs = make_game()
        apply_game_mode(gs, 'daily')
        gs.dungeon_floor = 15
        gs.total_kills = 50
        gs.record_mode_result()
        rm = game_modes.GameRecordManager.get()
        today = rm.get_today_str()
        self.assertIn(today, rm.records['daily'])
        self.assertTrue(rm.records['daily'][today]['completed'])

    def test_auction_time_limit_and_sellback(self):
        from auction import tick_auction_items
        gs = make_game()
        gs.auction_items = [
            {'item': {'name': 'A'}, 'auction_price': 100, 'sellback_price': 80, 'time_limit': 1},
            {'item': {'name': 'B'}, 'auction_price': 200, 'sellback_price': 160, 'time_limit': 3},
        ]
        expired = tick_auction_items(gs)
        self.assertEqual(expired, 1)
        self.assertEqual(len(gs.auction_items), 1)
        self.assertEqual(gs.auction_items[0]['time_limit'], 2)

        gs.player.gold = 500
        entry = gs.auction_items[0]
        entry['auction_price'] = 100
        entry['sellback_price'] = 80
        ok, msg = gs.buy_auction_item(0)
        self.assertTrue(ok, msg)
        bought = gs.player.inventory[-1]
        self.assertGreaterEqual(bought.get('sell_price', 0), 80)

    def test_battle_item_use_consumes_turn(self):
        from action_dispatch import _h_inventory_use
        from character import Enemy
        gs = make_game()
        gs.state = 'game'
        gs.current_enemy = Enemy('木桩', 99999, 5, 0, 1, 0, 0)
        gs.battle_active = True
        gs.active_menu = 'action'
        gs.player.hp = 30
        potion = {'name': '治疗药水', 'type': 'consumable', 'category': 'potion',
                  'quantity': 2, 'effect': {'heal': 20}}
        gs.player.inventory = [potion]
        gs.log_messages = []
        gs.state = 'inventory'
        gs.selected_item_index = 0
        hp_before = gs.player.hp
        _h_inventory_use(gs, None, None, None)
        # 药水回复20, 木桩攻击约5点, 净回复应大于0, 且药水消耗1瓶
        self.assertGreater(gs.player.hp, hp_before)
        self.assertEqual(potion['quantity'], 1)
        self.assertEqual(gs.state, 'game')
        self.assertEqual(gs.active_menu, 'action')
        self.assertTrue(any('木桩' in msg for msg, _ in gs.log_messages))

    def test_quick_potion_key_consumes_turn(self):
        from combat_loop import CombatLoop
        from character import Enemy
        import pygame
        gs = make_game()
        gs.state = 'game'
        gs.current_enemy = Enemy('木桩', 99999, 1, 0, 1, 0, 0)
        gs.battle_active = True
        gs.active_menu = 'action'
        gs.player.hp = 30
        gs.player.mp = gs.player.max_mp
        potion = {'name': '治疗药水', 'type': 'consumable', 'category': 'potion',
                  'quantity': 1, 'effect': {'heal': 20}}
        gs.player.inventory = [potion]
        gs.log_messages = []
        loop = CombatLoop(gs)
        gs.set_combat_loop(loop)
        ev = pygame.event.Event(pygame.KEYDOWN, {'key': pygame.K_h})
        self.assertTrue(loop.handle_event(ev))
        self.assertGreater(gs.player.hp, 30)
        self.assertEqual(len(gs.player.inventory), 0)
        self.assertTrue(any('使用了' in msg for msg, _ in gs.log_messages))


class DefendMechanicsTests(unittest.TestCase):
    def test_guard_reduces_damage_and_is_consumed(self):
        p1 = make_game().player
        p1.buffs = []
        p1.shield = 0
        base = p1.take_damage(100)
        p2 = make_game().player
        p2.buffs = []
        p2.shield = 0
        p2.add_status('guard', 45, 3, '守护')
        reduced = p2.take_damage(100)
        self.assertLess(reduced, base)
        self.assertFalse(p2.has_status('guard'))

    def test_defend_grants_shield_and_keeps_combo(self):
        from combat import CombatSystem
        from character import Enemy
        from unittest.mock import patch
        gs = make_game()
        gs.state = 'game'
        gs.current_enemy = Enemy('木桩', 10000, 1, 0, 1, 0, 0)
        gs.battle_active = True
        gs.player.hp = 40
        gs.player.mp = 0
        gs.player.shield = 0
        gs.player.buffs = []
        gs.current_combo = 5
        gs.combo_timer = 1
        gs.log_messages = []
        with patch('character.random.random', return_value=0.99):
            CombatSystem.perform_turn(gs, 'defend')
        # 护盾吸收1点攻击, HP净回复(5%最大生命)
        self.assertGreater(gs.player.hp, 40)
        self.assertGreater(gs.player.shield, 0)
        self.assertGreater(gs.player.mp, 0)
        self.assertGreaterEqual(gs.current_combo, 5)
        self.assertTrue(any('护盾' in msg for msg, _ in gs.log_messages))

    def test_defend_counter_damages_enemy_and_consumes_guard(self):
        from combat import CombatSystem
        from character import Enemy
        from unittest.mock import patch
        gs = make_game()
        gs.state = 'game'
        enemy = Enemy('木桩', 10000, 150, 0, 1, 0, 0)
        gs.current_enemy = enemy
        gs.battle_active = True
        gs.player.hp = gs.player.max_hp
        gs.player.mp = 0
        gs.player.shield = 0
        gs.player.buffs = []
        gs.current_combo = 5
        gs.combo_timer = 2
        gs.log_messages = []
        with patch('character.random.random', return_value=0.99):
            CombatSystem.perform_turn(gs, 'defend')
        self.assertLess(enemy.hp, enemy.max_hp)
        self.assertFalse(gs.player.has_status('guard'))
        self.assertFalse(gs.player.has_status('counter'))
        self.assertTrue(any('防御反击' in msg for msg, _ in gs.log_messages))


class SkillCooldownTests(unittest.TestCase):
    """技能冷却与急速词条(冷却缩减)"""

    def _battle(self, class_index=0):
        from character import Enemy
        gs = make_game(class_index)
        gs.state = 'game'
        gs.current_enemy = Enemy('木桩', 99999, 1, 0, 1, 0, 0)
        gs.battle_active = True
        gs.player.mp = 999
        gs.player.hp = gs.player.max_hp
        gs.player.buffs = []
        gs.log_messages = []
        return gs

    def test_base_and_reduced_cooldown(self):
        p = make_game(0).player  # 战士
        # 普通攻击无冷却
        self.assertEqual(p.get_skill_base_cooldown(0), 0)
        self.assertEqual(p.get_skill_cooldown(0), 0)
        # 重击 cost 8 -> 2回合
        self.assertEqual(p.get_skill_base_cooldown(1), 2)
        self.assertEqual(p.get_skill_cooldown(1), 2)
        # 狂暴连击 cost 20 且为连击终结技 -> 4 + 2 = 6回合
        self.assertEqual(p.get_skill_base_cooldown(7), 6)
        # 无急速时描述包含基础冷却
        desc = p.get_skill_description(1)
        self.assertTrue(any('冷却: 2回合' in line for line in desc))
        # 急速 5%: 低冷却技能减少1回合, 高冷却技能 floor(6*0.95)=5
        p._affix_cooldown_reduction = 5
        self.assertEqual(p.get_skill_cooldown(1), 1)
        self.assertEqual(p.get_skill_cooldown(7), 5)
        # 急速 15%: 重击 floor(2*0.85)=1, 狂暴连击 floor(6*0.85)=5
        p._affix_cooldown_reduction = 15
        self.assertEqual(p.get_skill_cooldown(1), 1)
        self.assertEqual(p.get_skill_cooldown(7), 5)
        desc2 = p.get_skill_description(1)
        self.assertTrue(any('冷却: 1回合' in line and '冷却缩减15%' in line for line in desc2))
        # 急速 30%: 狂暴连击 floor(6*0.7)=4
        p._affix_cooldown_reduction = 30
        self.assertEqual(p.get_skill_cooldown(1), 1)
        self.assertEqual(p.get_skill_cooldown(7), 4)

    def test_skill_cooldown_blocks_and_ticks(self):
        from combat import CombatSystem
        gs = self._battle(0)
        p = gs.player
        CombatSystem.perform_turn(gs, 'skill', 1)  # 重击, 冷却2
        self.assertEqual(p.get_skill_cooldown_remaining(1), 1)  # 回合结束已 -1
        self.assertLess(gs.current_enemy.hp, gs.current_enemy.max_hp)
        self.assertTrue(any('冷却 2 回合' in msg for msg, _ in gs.log_messages))

        # 冷却中再次使用: 不扣MP、不消耗回合、敌人HP不变
        enemy_hp = gs.current_enemy.hp
        mp_before = p.mp
        result = CombatSystem.perform_turn(gs, 'skill', 1)
        self.assertIsNone(result)
        self.assertEqual(p.mp, mp_before)
        self.assertEqual(gs.current_enemy.hp, enemy_hp)
        self.assertEqual(p.get_skill_cooldown_remaining(1), 1)
        self.assertTrue(any('冷却中' in msg for msg, _ in gs.log_messages))

        # 空过一回合后冷却结束, 可再次使用
        CombatSystem.perform_turn(gs, 'attack')
        self.assertEqual(p.get_skill_cooldown_remaining(1), 0)
        CombatSystem.perform_turn(gs, 'skill', 1)
        self.assertLess(gs.current_enemy.hp, enemy_hp)

    def test_item_action_also_ticks_cooldown(self):
        from combat import CombatSystem
        gs = self._battle(0)
        p = gs.player
        CombatSystem.perform_turn(gs, 'skill', 1)  # 重击: 冷却2 -> 回合结束剩1
        self.assertEqual(p.get_skill_cooldown_remaining(1), 1)
        CombatSystem.perform_item_action(gs)  # 战斗内用道具/换装消耗回合
        self.assertEqual(p.get_skill_cooldown_remaining(1), 0)

    def test_rush_affix_reduces_battle_cooldown(self):
        from combat import CombatSystem
        gs = self._battle(0)
        p = gs.player
        p._affix_cooldown_reduction = 15  # 急速 +15%
        CombatSystem.perform_turn(gs, 'skill', 1)  # 重击: 2 -> 1回合
        self.assertEqual(p.get_skill_cooldown_remaining(1), 0)
        enemy_hp = gs.current_enemy.hp
        CombatSystem.perform_turn(gs, 'skill', 1)  # 下回合立即可再次使用
        self.assertLess(gs.current_enemy.hp, enemy_hp)

    def test_cooldown_persists_across_battles(self):
        """技能冷却跨战斗保留, 进入新战斗不会直接清空"""
        gs = make_game(0)
        gs.state = 'game'
        gs.player.skill_cooldowns[1] = 3
        gs.battle_active = False
        gs.start_battle()
        self.assertEqual(gs.player.get_skill_cooldown_remaining(1), 3)
        # 新角色初始无冷却
        self.assertEqual(make_game(0).player.get_skill_cooldown_remaining(1), 0)

    def test_cooldown_carries_over_after_victory(self):
        from combat import CombatSystem
        from character import Enemy
        gs = make_game(0)
        gs.state = 'game'
        gs.current_enemy = Enemy('脆皮怪', 1, 1, 0, 1, 0, 0)
        gs.battle_active = True
        gs.log_messages = []
        p = gs.player
        p.mp = 999
        p.buffs = []
        CombatSystem.perform_turn(gs, 'skill', 1)  # 重击秒杀: 冷却2 -> 回合结束剩1
        self.assertFalse(gs.battle_active)
        self.assertEqual(p.get_skill_cooldown_remaining(1), 1)
        # 进入下一场战斗: 剩余冷却保留
        gs.current_enemy = Enemy('新怪', 99999, 1, 0, 1, 0, 0)
        gs.battle_active = False
        gs.start_battle(enemy=gs.current_enemy)
        self.assertEqual(p.get_skill_cooldown_remaining(1), 1)
        # 新战斗中冷却中仍不可用, 空过一回合后恢复
        enemy_hp = gs.current_enemy.hp
        CombatSystem.perform_turn(gs, 'skill', 1)
        self.assertEqual(gs.current_enemy.hp, enemy_hp)
        self.assertEqual(p.get_skill_cooldown_remaining(1), 1)
        CombatSystem.perform_turn(gs, 'attack')
        self.assertEqual(p.get_skill_cooldown_remaining(1), 0)

    def test_talent_cooldown_reduction_applies_to_skills(self):
        """攻击系天赋【战技精通】提供冷却缩减并实际作用于技能冷却"""
        from talents import TALENT_TREES
        p = make_game(0).player
        talent = next(t for t in TALENT_TREES['attack']['talents']
                      if t['stat'] == 'cooldown_reduction')
        self.assertEqual(talent['name'], '战技精通')
        self.assertEqual(talent['effect_per_level'], 4)
        p.talent_points = 5
        for _ in range(5):
            ok, msg = p.learn_talent(talent['id'])
            self.assertTrue(ok, msg)
        self.assertEqual(p.get_talent_stat('cooldown_reduction'), 20)
        self.assertEqual(p.get_skill_cooldown_reduction(), 20.0)
        # 重击基础2 -> floor(2*0.8)=1; 狂暴连击基础6 -> floor(6*0.8)=4
        self.assertEqual(p.get_skill_cooldown(1), 1)
        self.assertEqual(p.get_skill_cooldown(7), 4)
        desc = p.get_skill_description(1)
        self.assertTrue(any('冷却缩减20%' in line for line in desc))
        # 重置天赋后恢复基础冷却
        ok, msg, refunded = p.reset_talents()
        self.assertTrue(ok, msg)
        self.assertEqual(refunded, 5)
        self.assertEqual(p.get_talent_stat('cooldown_reduction'), 0)
        self.assertEqual(p.get_skill_cooldown(1), 2)
        self.assertEqual(p.get_skill_cooldown(7), 6)

    def test_one_shot_kill_still_ticks_turn(self):
        """秒杀敌人时仍应结算玩家回合结束: 冷却-1、状态持续时间-1、毒伤/回复生效"""
        from combat import CombatSystem
        from character import Enemy
        gs = make_game(0)
        gs.state = 'game'
        enemy = Enemy('脆皮怪', 1, 1, 0, 1, 0, 0)
        gs.current_enemy = enemy
        gs.battle_active = True
        gs.log_messages = []
        p = gs.player
        p.hp = p.max_hp
        p.mp = 999
        p.buffs = []
        p.skill_cooldowns[1] = 0
        p.add_status('atk_up', 30, 3, '战吼')
        p.add_status('poison', 5, 2, '中毒')
        hp_before = p.hp
        result = CombatSystem.perform_turn(gs, 'skill', 1)  # 重击秒杀
        self.assertEqual(result, 'victory')
        self.assertFalse(gs.battle_active)
        self.assertTrue(enemy.is_dead())
        # 技能已进入冷却并在回合结束时 -1 (重击基础冷却2 -> 剩1)
        self.assertEqual(p.get_skill_cooldown_remaining(1), 1)
        # 增益持续时间递减: 3 -> 2
        atk_buff = next(b for b in p.buffs if b['type'] == 'atk_up')
        self.assertEqual(atk_buff['duration'], 2)
        # 中毒扣血并递减: 2 -> 1
        poison_buff = next(b for b in p.buffs if b['type'] == 'poison')
        self.assertEqual(poison_buff['duration'], 1)
        self.assertEqual(p.hp, hp_before - 5)

    def test_one_shot_attack_ticks_buff_duration(self):
        from combat import CombatSystem
        from character import Enemy
        gs = make_game(0)
        gs.state = 'game'
        gs.current_enemy = Enemy('脆皮怪', 1, 1, 0, 1, 0, 0)
        gs.battle_active = True
        gs.log_messages = []
        p = gs.player
        p.buffs = []
        p.add_status('atk_up', 30, 1, '战吼')
        result = CombatSystem.perform_turn(gs, 'attack')
        self.assertEqual(result, 'victory')
        self.assertFalse(p.has_status('atk_up'))
        self.assertTrue(any('效果消失了' in msg for msg, _ in gs.log_messages))


if __name__ == '__main__':
    unittest.main()
