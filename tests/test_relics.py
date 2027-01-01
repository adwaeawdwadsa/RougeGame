"""局内遗物 / 深渊契约系统测试。

覆盖：遗物定义与携带上限、规则型效果、掉落来源、随机事件、
存档/联机快照往返、详细属性总览与 UI 渲染。
"""
import os
import unittest
from unittest import mock

from tests.helpers import make_game, ensure_screen
from relics import (RELICS, RELIC_ORDER, MAX_RELICS, RELIC_ICON_DIR,
                    RELIC_KIND_LABELS, RELIC_RARITY_COLORS,
                    DEFAULT_RELIC_RARITY_WEIGHTS, RELIC_SOURCE_RARITY_WEIGHTS,
                    add_relic, get_relic_mod, has_relic_flag, grant_random_relic,
                    roll_relic_drop, get_relic_rarity_weights, get_active_resonances,
                    reset_battle_relic_state, get_relic_stat_rows,
                    get_relic_icon_path, get_relic_slots)
from character import Enemy
from combat import CombatSystem
from items import create_item_instance, use_item
from random_events import EVENTS, REGION_EVENTS
from save_manager import serialize_player, deserialize_player
from net.sync import serialize_game_state, deserialize_game_state


class RelicDefinitionTests(unittest.TestCase):
    def test_relic_catalog_has_enough_rule_changing_relics(self):
        self.assertGreaterEqual(len(RELICS), 20)
        self.assertLessEqual(len(RELICS), 30)
        self.assertEqual(MAX_RELICS, 5)
        self.assertEqual(len(RELIC_ORDER), len(RELICS))
        names = set()
        for rid, relic in RELICS.items():
            self.assertEqual(relic['id'], rid)
            self.assertTrue(relic.get('name'), rid)
            self.assertTrue(relic.get('desc'), rid)
            self.assertIn(relic.get('kind'), ('relic', 'contract'), rid)
            self.assertIn(relic.get('rarity'), ('common', 'rare', 'epic', 'cursed'), rid)
            self.assertTrue(relic.get('mods') or relic.get('flags'), rid)
            self.assertNotIn(relic['name'], names, rid)
            names.add(relic['name'])
        # 关键规则型契约/遗物存在
        for rid in ('abyss_combo', 'abyss_undying', 'abyss_echo', 'abyss_auto_potion',
                    'abyss_merchant', 'abyss_glass'):
            self.assertIn(rid, RELICS)

    def test_add_relic_limit_duplicate_and_full_conversion(self):
        gs = make_game(0)
        p = gs.player
        first = RELIC_ORDER[0]
        ok, msg, _ = add_relic(p, first, gs)
        self.assertTrue(ok)
        self.assertIn(RELICS[first]['name'], msg)
        ok, msg, _ = add_relic(p, first, gs)
        self.assertFalse(ok)
        self.assertIn('已拥有', msg)
        for rid in RELIC_ORDER[1:MAX_RELICS]:
            ok, _, _ = add_relic(p, rid, gs)
            self.assertTrue(ok)
        self.assertEqual(len(p.relics), MAX_RELICS)
        ok, msg, _ = add_relic(p, RELIC_ORDER[MAX_RELICS], gs)
        self.assertFalse(ok)
        self.assertIn('已满', msg)

        # 栏位已满时随机遗物转化为金币
        gold_before = p.gold
        ok, msg, _ = grant_random_relic(p, gs, chance=1.0, source='BOSS')
        self.assertFalse(ok)
        self.assertIn('金币', msg)
        self.assertGreater(p.gold, gold_before)

    def test_rarity_weighted_drop_and_source_bias(self):
        p = make_game(0).player
        rid = roll_relic_drop(p, chance=1.0,
                              rarity_weights={'rare': 0, 'epic': 1, 'cursed': 0})
        self.assertEqual(RELICS[rid]['rarity'], 'epic')
        self.assertEqual(get_relic_rarity_weights('BOSS'), RELIC_SOURCE_RARITY_WEIGHTS['boss'])
        self.assertEqual(get_relic_rarity_weights('精英'), RELIC_SOURCE_RARITY_WEIGHTS['elite'])
        self.assertEqual(get_relic_rarity_weights('森林事件'), RELIC_SOURCE_RARITY_WEIGHTS['event'])
        self.assertEqual(get_relic_rarity_weights(''), DEFAULT_RELIC_RARITY_WEIGHTS)

    def test_full_slots_only_convert_gold_when_chance_hits(self):
        gs = make_game(0)
        p = gs.player
        for rid in RELIC_ORDER[:MAX_RELICS]:
            add_relic(p, rid, gs)
        gold_before = p.gold
        with mock.patch('relics.random.random', return_value=0.99):
            ok, msg, _ = grant_random_relic(p, gs, chance=0.5, source='精英')
        self.assertFalse(ok)
        self.assertEqual(msg, '')
        self.assertEqual(p.gold, gold_before)
        with mock.patch('relics.random.random', return_value=0.1):
            ok, msg, _ = grant_random_relic(p, gs, chance=0.5, source='精英')
        self.assertFalse(ok)
        self.assertIn('金币', msg)
        self.assertGreater(p.gold, gold_before)

    def test_relic_resonances_activate_and_apply_mods(self):
        gs = make_game(0)
        p = gs.player
        self.assertEqual(get_active_resonances(p), [])
        add_relic(p, 'abyss_combo', gs)
        add_relic(p, 'abyss_undying', gs)
        self.assertIn('abyss_pact', {r['id'] for r in get_active_resonances(p)})
        self.assertEqual(get_relic_mod(p, 'dmg_dealt_pct'), 6)
        self.assertEqual(get_relic_mod(p, 'dmg_taken_pct'), -4)
        rows = get_relic_stat_rows(p)
        self.assertTrue(any(k.startswith('[共鸣]') for k, _ in rows))

        p2 = make_game(0).player
        for rid in ('abyss_fire', 'abyss_frost', 'abyss_venom_elem'):
            add_relic(p2, rid, None)
        self.assertIn('elemental', {r['id'] for r in get_active_resonances(p2)})
        self.assertEqual(get_relic_mod(p2, 'elem_all_pct'), 10)
        self.assertEqual(get_relic_mod(p2, 'elemental_reaction_pct'), 10)

        p3 = make_game(0).player
        for rid in ('abyss_boss', 'abyss_elite', 'abyss_execute'):
            add_relic(p3, rid, None)
        self.assertIn('slayer', {r['id'] for r in get_active_resonances(p3)})
        self.assertEqual(get_relic_mod(p3, 'crit_rate_pct'), 5)
        self.assertEqual(get_relic_mod(p3, 'execute_pct'), 15)

    def test_relic_stat_overview_rows(self):
        gs = make_game(0)
        p = gs.player
        rows = get_relic_stat_rows(p)
        self.assertEqual(len(rows), 1)
        self.assertIn('尚未获得', rows[0][0])
        add_relic(p, 'abyss_combo', gs)
        add_relic(p, 'abyss_echo', gs)
        rows = get_relic_stat_rows(p)
        self.assertEqual(len(rows), 3)
        self.assertTrue(rows[0][0].startswith('[契约]'))
        self.assertTrue(rows[1][0].startswith('[遗物]'))
        self.assertEqual(rows[-1], ('遗物栏位', f'2/{MAX_RELICS}'))
        groups = p.get_detailed_stat_groups()
        self.assertEqual(groups[-1][0], '遗物/契约')
        self.assertTrue(any('无尽连击' in k for k, _ in groups[-1][1]))


class RelicRuleEffectTests(unittest.TestCase):
    def test_combo_cap_and_turn_hp_drain(self):
        gs = make_game(0)
        p = gs.player
        self.assertEqual(CombatSystem._combo_cap(p), 15)
        add_relic(p, 'abyss_combo', gs)
        self.assertEqual(CombatSystem._combo_cap(p), 18)
        gs.current_combo = 17
        CombatSystem._update_combo(gs, 10)
        self.assertEqual(gs.current_combo, 18)
        CombatSystem._update_combo(gs, 10)
        self.assertEqual(gs.current_combo, 18)

        p.hp = p.max_hp
        before = p.hp
        expected = max(1, int(p.max_hp * 0.03))
        CombatSystem._apply_player_turn_end_relics(gs, p)
        self.assertEqual(p.hp, before - expected)
        # 反噬不会直接扣死玩家
        p.hp = 1
        CombatSystem._apply_player_turn_end_relics(gs, p)
        self.assertEqual(p.hp, 1)
        self.assertTrue(p.is_alive)

    def test_cheat_death_once_per_battle_and_reset(self):
        gs = make_game(0)
        p = gs.player
        add_relic(p, 'abyss_undying', gs)
        self.assertTrue(has_relic_flag(p, 'cheat_death'))
        enemy = Enemy('处刑者', 100, 10, 0, 1, 0, 0)
        p.take_damage(999999, attacker=enemy)
        self.assertTrue(p.is_alive)
        self.assertEqual(p.hp, 1)
        self.assertTrue(p._relic_battle_used.get('cheat_death'))

        reset_battle_relic_state(p)
        self.assertEqual(p._relic_battle_used, {})
        # 同一场战斗第二次致命伤害无法再次免死
        p.is_alive = True
        p.hp = 1
        p._relic_battle_used['cheat_death'] = True
        p.take_damage(999999, attacker=enemy)
        self.assertFalse(p.is_alive)
        self.assertEqual(p.hp, 0)
        # 新一场战斗重置后再次拥有一次免死
        reset_battle_relic_state(p)
        p.is_alive = True
        p.hp = 1
        p.take_damage(999999, attacker=enemy)
        self.assertTrue(p.is_alive)
        self.assertEqual(p.hp, 1)

    def test_glass_cannon_outgoing_and_taken_damage(self):
        gs = make_game(0)
        base = make_game(0).player
        p = gs.player
        add_relic(p, 'abyss_glass', gs)
        self.assertAlmostEqual(p._relic_outgoing_mult(None, gs), 1.25, places=3)
        # 受到的直接伤害 +25%（防御减免后按比例放大）
        base.hp = base.max_hp = 1000
        p.hp = p.max_hp = 1000
        base_dmg = base.take_damage(100)
        relic_dmg = p.take_damage(100)
        self.assertEqual(relic_dmg, int(base_dmg * 1.25))

    def test_elemental_echo_reaction_and_taken_elemental(self):
        gs = make_game(0)
        p = gs.player
        # 元素反应 +40%：火 + 中毒(爆燃) 基础 30+20=50 -> 70
        t_base = Enemy('木桩', 1000, 1, 0, 1, 0, 0)
        t_base.add_status('poison', 10, 3)
        base_extra, _ = p._apply_elemental_reactions(t_base, {'fire': 100}, gs)
        add_relic(p, 'abyss_echo', gs)
        t_relic = Enemy('木桩', 1000, 1, 0, 1, 0, 0)
        t_relic.add_status('poison', 10, 3)
        relic_extra, notes = p._apply_elemental_reactions(t_relic, {'fire': 100}, gs)
        self.assertEqual(base_extra, 50)
        self.assertEqual(relic_extra, 70)
        self.assertEqual(notes[0][0], '爆燃')
        # 受到元素伤害 +15%
        base = make_game(0).player
        base.hp = base.max_hp = 1000
        p.hp = p.max_hp = 1000
        base_elem = base.take_damage(100, is_elemental=True)
        relic_elem = p.take_damage(100, is_elemental=True)
        self.assertEqual(relic_elem, int(base_elem * 1.15))

    def test_potion_master_and_auto_potion(self):
        gs = make_game(0)
        p = gs.player
        p.max_hp, p.hp = 1000, 100
        p.max_mp, p.mp = 1000, 0
        add_relic(p, 'abyss_potion', gs)
        potion = create_item_instance('health_potion_1', quantity=1)
        p.inventory.append(potion)
        base_heal = potion['effect']['heal']
        expected_heal = max(1, int(base_heal * 1.5))
        ok, msg = use_item(p, potion)
        self.assertTrue(ok)
        # 药水效果 +50%；额外恢复 8% 最大魔力 = 80
        self.assertEqual(p.hp, 100 + expected_heal)
        self.assertEqual(p.mp, 80)
        self.assertIn(str(expected_heal), msg)

        # 应急药剂：首次低于30%自动使用一次治疗药水
        gs2 = make_game(0)
        p2 = gs2.player
        p2.max_hp, p2.hp = 1000, 100
        add_relic(p2, 'abyss_auto_potion', gs2)
        potion2 = create_item_instance('health_potion_1', quantity=1)
        p2.inventory = [potion2]
        self.assertTrue(CombatSystem._try_auto_potion(gs2, p2))
        self.assertGreater(p2.hp, 100)
        self.assertNotIn(potion2, p2.inventory)
        self.assertTrue(p2._relic_battle_used.get('auto_potion'))
        p2.hp = 50
        self.assertFalse(CombatSystem._try_auto_potion(gs2, p2))

    def test_merchant_discount_and_no_flee(self):
        gs = make_game(0)
        p = gs.player
        item = {'buy_price': 100}
        self.assertEqual(gs.get_shop_buy_price(item), 100)
        add_relic(p, 'abyss_merchant', gs)
        self.assertEqual(gs.get_shop_buy_price(item), 70)
        gs.battle_active = True
        gs.current_enemy = Enemy('木桩', 100, 1, 0, 1, 0, 0)
        with mock.patch('game_state.random.random', return_value=0.0):
            self.assertFalse(gs.escape_battle())
        self.assertTrue(gs.battle_active)

    def test_mana_spell_vampire_and_thorns_mods(self):
        gs = make_game(0)
        p = gs.player
        # 找一个有 MP 消耗的技能
        idx = next((i for i, s in enumerate(p.skills) if s.get('cost', 0) > 0), None)
        self.assertIsNotNone(idx)
        base_cost = p.get_skill_cost(idx)
        add_relic(p, 'abyss_mana', gs)
        self.assertEqual(p.get_skill_cost(idx), max(1, int(base_cost * 0.75)))
        self.assertAlmostEqual(p._relic_outgoing_mult(None, gs, is_skill=False, is_physical=True), 0.85)

        p2 = make_game(0).player
        add_relic(p2, 'abyss_vampire', None)
        p2.max_hp, p2.hp = 1000, 100
        self.assertEqual(p2.heal(100), 70)
        self.assertEqual(get_relic_mod(p2, 'lifesteal_pct'), 15)

        p3 = make_game(0).player
        add_relic(p3, 'abyss_thorns', None)
        p3.max_hp = p3.hp = 1000
        attacker = Enemy('攻击者', 1000, 1, 0, 1, 0, 0)
        taken = p3.take_damage(100, attacker=attacker)
        self.assertLess(attacker.hp, 1000)
        self.assertEqual(1000 - attacker.hp, int(taken * 0.20))

    def test_element_target_and_region_multipliers(self):
        gs = make_game(0)
        p = gs.player
        p.element_dmg = {'fire': 100, 'ice': 100, 'lightning': 100, 'poison': 100, 'shadow': 100}
        add_relic(p, 'abyss_fire', gs)
        add_relic(p, 'abyss_frost', gs)
        totals = p.get_total_element_dmg()
        self.assertEqual(totals['fire'], 120)   # +30% -10% = +20%
        self.assertEqual(totals['ice'], 125)
        self.assertEqual(totals['lightning'], 125)
        self.assertEqual(totals['poison'], 90)
        self.assertEqual(totals['shadow'], 90)

        # 目标类型修正
        boss = Enemy('BOSS', 1000, 1, 0, 1, 0, 0, is_boss=True)
        normal = Enemy('小怪', 1000, 1, 0, 1, 0, 0)
        elite = Enemy('精英·守卫', 1000, 1, 0, 1, 0, 0)
        p2 = make_game(0).player
        add_relic(p2, 'abyss_boss', None)
        self.assertAlmostEqual(p2._relic_outgoing_mult(boss, gs), 1.25, places=3)
        self.assertAlmostEqual(p2._relic_outgoing_mult(normal, gs), 0.90, places=3)
        p3 = make_game(0).player
        add_relic(p3, 'abyss_elite', None)
        self.assertAlmostEqual(p3._relic_outgoing_mult(elite, gs), 1.25, places=3)
        self.assertAlmostEqual(p3._relic_outgoing_mult(boss, gs), 1.0, places=3)

        # 主塔/地区修正
        p4 = make_game(0).player
        add_relic(p4, 'abyss_tower', None)
        self.assertAlmostEqual(p4._relic_outgoing_mult(None, gs), 1.20, places=3)
        p5 = make_game(0).player
        add_relic(p5, 'abyss_region', None)
        self.assertAlmostEqual(p5._relic_outgoing_mult(None, gs), 0.90, places=3)
        from world_map import travel_to_region
        gs.dungeon_floor = 20
        gs.map_unlocked = True
        ok, _ = travel_to_region(gs, 'forest')
        self.assertTrue(ok)
        self.assertAlmostEqual(p4._relic_outgoing_mult(None, gs), 0.90, places=3)
        self.assertAlmostEqual(p5._relic_outgoing_mult(None, gs), 1.20, places=3)

    def test_exp_and_poison_mods(self):
        gs = make_game(0)
        p = gs.player
        p.exp = 0
        p.exp_to_next = 999999
        p.gain_exp(10)
        self.assertEqual(p.exp, 10)
        p2 = make_game(0).player
        p2.exp = 0
        p2.exp_to_next = 999999
        add_relic(p2, 'abyss_scholar', None)
        p2.gain_exp(10)
        self.assertEqual(p2.exp, 12)  # +25% 取整
        p2.attack = 100
        self.assertEqual(p2.get_attack_power(with_variance=False), 90)  # 攻击力 -10%

        p3 = make_game(0).player
        p3.max_hp = p3.hp = 1000
        p3.attack = 100
        add_relic(p3, 'abyss_poison', None)
        skill = {'poison': 20}
        base_poison = int(20 * 1.0) + int(p3.get_attack_power(with_variance=False) * 0.20)
        self.assertEqual(p3._calc_poison_damage(skill, 1.0), int(base_poison * 1.5))
        # 自身受到中毒伤害 +25%
        p3.add_status('poison', 100, 2)
        hp_before = p3.hp
        p3.tick_statuses()
        self.assertEqual(hp_before - p3.hp, 125)

    def test_post_battle_heal_and_drops(self):
        gs = make_game(0)
        p = gs.player
        add_relic(p, 'abyss_resolve', gs)
        enemy = Enemy('木桩', 100, 1, 0, 1, 0, 0)
        gs.start_battle(enemy=enemy)
        p.hp = 10
        expected = max(1, int(p.max_hp * 0.08))
        gs.end_battle(victory=True)
        self.assertEqual(p.hp, min(p.max_hp, 10 + expected))

        # BOSS 必定掉落遗物
        gs2 = make_game(0)
        boss = Enemy('BOSS', 1000, 1, 0, 1, 0, 0, is_boss=True)
        gs2.start_battle(enemy=boss)
        gs2.end_battle(victory=True)
        self.assertEqual(len(gs2.player.relics), 1)
        self.assertIn(gs2.player.relics[0], RELICS)

    def test_random_event_relic_sources(self):
        gs = make_game(0)
        p = gs.player
        altar = next(e for e in EVENTS if e.id == 'relic_altar')
        msg = altar.choices[0]['effect'](p, gs)
        self.assertIn('取走', msg)
        self.assertEqual(len(p.relics), 1)

        # 地区探索事件成功时概率额外掉落遗物
        gs2 = make_game(0)
        p2 = gs2.player
        ev = next(e for e in REGION_EVENTS['forest'] if e.id.endswith('_relic'))
        with mock.patch('random_events.random.random', side_effect=[0.1, 0.1]), \
                mock.patch('random_events.random.randint', return_value=30):
            text = ev.choices[0]['effect'](p2, gs2)
        self.assertIn('中的秘密', text)
        self.assertIn('获得', text)
        self.assertEqual(len(p2.relics), 1)


class RelicPersistenceAndUITests(unittest.TestCase):
    def test_serialize_deserialize_filters_and_resets_battle_flags(self):
        gs = make_game(0)
        p = gs.player
        add_relic(p, 'abyss_combo', gs)
        add_relic(p, 'abyss_echo', gs)
        p._relic_battle_used = {'cheat_death': True}
        data = serialize_player(p)
        self.assertEqual(data['relics'], ['abyss_combo', 'abyss_echo'])

        data['relics'] = ['abyss_combo', 'abyss_combo', 'not_exist'] + RELIC_ORDER[1:9]
        ok, restored = deserialize_player(data)
        self.assertTrue(ok)
        self.assertEqual(len(restored.relics), MAX_RELICS)
        self.assertEqual(restored.relics[0], 'abyss_combo')
        self.assertEqual(len(set(restored.relics)), len(restored.relics))
        self.assertNotIn('not_exist', restored.relics)
        self.assertEqual(restored._relic_battle_used, {})

        # 旧存档无 relics 字段时回退为空列表
        legacy = serialize_player(p)
        legacy.pop('relics', None)
        ok, legacy_p = deserialize_player(legacy)
        self.assertTrue(ok)
        self.assertEqual(legacy_p.relics, [])

    def test_network_snapshot_roundtrip_keeps_relics(self):
        gs = make_game(0)
        add_relic(gs.player, 'abyss_glass', gs)
        add_relic(gs.player, 'abyss_undying', gs)
        gs.state = 'game'
        snapshot = serialize_game_state(gs)
        self.assertEqual(snapshot['player']['relics'], ['abyss_glass', 'abyss_undying'])
        guest = make_game(0)
        deserialize_game_state(guest, snapshot)
        self.assertEqual(guest.player.relics, ['abyss_glass', 'abyss_undying'])
        self.assertEqual(guest.player._relic_battle_used, {})

    def test_status_detail_renders_with_relics(self):
        from ui import UIRenderer
        for size in ((800, 600), (1024, 600)):
            screen = ensure_screen(size)
            renderer = UIRenderer(screen)
            gs = make_game(0)
            for rid in RELIC_ORDER[:MAX_RELICS]:
                add_relic(gs.player, rid, gs)
            gs.state = 'game'
            gs.active_menu = 'player_status'
            gs.status_detail_view = True
            renderer.render(gs, 0.016, 60)
            self.assertTrue(renderer.buttons)
            rect = screen.get_rect()
            for btn in renderer.buttons:
                self.assertTrue(rect.contains(btn['rect']), (size, btn))


class RelicIconAndOverviewTests(unittest.TestCase):
    def test_all_relics_have_unique_existing_icons(self):
        icons = set()
        for rid, relic in RELICS.items():
            self.assertTrue(relic.get('icon'), rid)
            path = get_relic_icon_path(rid)
            self.assertTrue(path and os.path.isfile(path), (rid, relic.get('icon')))
            icons.add(relic['icon'])
        self.assertEqual(len(icons), len(RELICS))
        pngs = {f for f in os.listdir(RELIC_ICON_DIR) if f.endswith('.png')}
        self.assertEqual(icons, pngs)
        self.assertIsNone(get_relic_icon_path('not_exist'))
        self.assertIsNone(get_relic_icon_path(None))

    def test_relic_slots_include_icon_and_labels(self):
        gs = make_game(0)
        p = gs.player
        add_relic(p, 'abyss_echo', gs)
        slots = get_relic_slots(p)
        self.assertEqual(len(slots), MAX_RELICS)
        self.assertIsNotNone(slots[0])
        self.assertEqual(slots[0]['id'], 'abyss_echo')
        self.assertEqual(slots[0]['kind_label'], RELIC_KIND_LABELS[RELICS['abyss_echo']['kind']])
        self.assertEqual(slots[0]['rarity_color'], RELIC_RARITY_COLORS[RELICS['abyss_echo']['rarity']])
        self.assertTrue(slots[0]['icon_path'] and os.path.isfile(slots[0]['icon_path']))
        self.assertTrue(slots[0]['desc'])
        self.assertTrue(all(s is None for s in slots[1:]))

    def test_status_screen_has_relic_button_and_dispatch(self):
        from ui import UIRenderer
        from action_dispatch import dispatch_action

        screen = ensure_screen((800, 600))
        renderer = UIRenderer(screen)
        gs = make_game(0)
        gs.state = 'game'
        gs.active_menu = 'player_status'
        gs.relic_overview_open = False
        renderer.render(gs, 0.016, 60)
        actions = [b['action'] for b in renderer.buttons]
        self.assertIn('open_relic_overview', actions)
        self.assertIn('toggle_status_detail', actions)
        self.assertIn('close_player_status', actions)

        dispatch_action('open_relic_overview', gs, renderer, screen)
        self.assertTrue(gs.relic_overview_open)
        renderer.render(gs, 0.016, 60)
        actions = [b['action'] for b in renderer.buttons]
        self.assertNotIn('open_relic_overview', actions)
        self.assertIn('close_relic_overview', actions)

        dispatch_action('close_relic_overview', gs, renderer, screen)
        self.assertFalse(gs.relic_overview_open)
        dispatch_action('toggle_relic_overview', gs, renderer, screen)
        self.assertTrue(gs.relic_overview_open)
        dispatch_action('close_player_status', gs, renderer, screen)
        self.assertFalse(gs.relic_overview_open)

    def test_relic_overview_renders_icons_without_click_through(self):
        from ui import UIRenderer

        for size in ((800, 600), (1024, 600), (1280, 720)):
            screen = ensure_screen(size)
            renderer = UIRenderer(screen)
            gs = make_game(0)
            add_relic(gs.player, 'abyss_echo', gs)
            add_relic(gs.player, 'abyss_vampire', gs)
            gs.state = 'game'
            gs.active_menu = 'player_status'
            gs.relic_overview_open = True
            renderer.render(gs, 0.016, 60)
            actions = [b['action'] for b in renderer.buttons]
            self.assertIn('close_relic_overview', actions)
            self.assertNotIn('close_player_status', actions)
            self.assertNotIn('toggle_status_detail', actions)
            self.assertNotIn('open_relic_overview', actions)
            rect = screen.get_rect()
            for btn in renderer.buttons:
                self.assertTrue(rect.contains(btn['rect']), (size, btn))
            self.assertTrue(getattr(renderer, '_relic_icon_cache', {}))

    def test_relic_overview_empty_slots_render(self):
        from ui import UIRenderer

        screen = ensure_screen((800, 600))
        renderer = UIRenderer(screen)
        gs = make_game(0)
        gs.state = 'game'
        gs.active_menu = 'player_status'
        gs.relic_overview_open = True
        renderer.render(gs, 0.016, 60)
        actions = [b['action'] for b in renderer.buttons]
        self.assertEqual(actions, ['close_relic_overview'])


if __name__ == '__main__':
    unittest.main()
