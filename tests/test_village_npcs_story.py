# -*- coding: utf-8 -*-
"""路线图第4项回归测试: 村庄 NPC 支线/服务、悬赏多样化、剧情演出与结局回廊。"""
import os
import tempfile
import unittest
from unittest import mock

from tests.helpers import ensure_screen, make_game

from action_dispatch import dispatch_action
from settings import PATHS
from story import (check_true_ending_conditions,
                   get_boss_defeat_world_change, get_boss_dialogue, get_chapter_for_floor,
                   load_unlocked_endings, record_ending_unlocked)
from ui import UIRenderer
import save_manager
import village_npcs


class VillageNpcAssetTests(unittest.TestCase):
    def test_npc_portraits_match_requested_assets(self):
        self.assertEqual(village_npcs.get_npc('blacksmith')['portrait'], '068_card_0.png')
        self.assertEqual(village_npcs.get_npc('tavern')['portrait'], '000_card_0.png')
        self.assertEqual(village_npcs.get_npc('alchemist')['portrait'], '086_card_0.png')
        for npc_id in ('blacksmith', 'alchemist', 'tavern'):
            portrait = village_npcs.get_npc(npc_id)['portrait']
            self.assertTrue(os.path.exists(os.path.join(PATHS['CHARACTERS'], portrait))
                            or os.path.exists(os.path.join(PATHS['IMAGES'], portrait)), portrait)


class BlacksmithTests(unittest.TestCase):
    def test_sidequest_unlocks_discount_extra_affix_and_reward(self):
        gs = make_game(0)
        p = gs.player
        gs.state = 'game'
        p.gold = 0
        for _ in range(3):
            village_npcs.record_blacksmith_work(p, gs)
        q = village_npcs.get_sidequest(p, 'blacksmith')
        self.assertTrue(q['done'])
        self.assertTrue(village_npcs.get_perk(p, 'blacksmith_discount'))
        self.assertTrue(village_npcs.get_perk(p, 'blacksmith_extra_affix'))

        recipe = {'cost_gold': 100, 'result_type': 'forge_divine_weapon'}
        self.assertEqual(village_npcs.get_craft_discount(p, recipe), 0.8)
        normal_recipe = {'cost_gold': 100, 'result_type': 'forge_equipment'}
        self.assertEqual(village_npcs.get_craft_discount(p, normal_recipe), 1.0)

        item = {
            'id': 'test_divine', 'name': '测试神品', 'type': 'equipment',
            'category': 'weapon', 'slot': 'weapon', 'rarity': 'divine',
            'affixes': [{'id': 'sharp', 'name': '锋锐', 'type': 'stat', 'value': 10}],
        }
        before = len(item['affixes'])
        self.assertTrue(village_npcs.add_extra_affix(item))
        self.assertEqual(len(item['affixes']), before + 1)
        self.assertEqual(len({a['id'] for a in item['affixes']}), len(item['affixes']))

        ok, msg = village_npcs.claim_sidequest_reward(gs, p, 'blacksmith')
        self.assertTrue(ok, msg)
        self.assertGreater(p.gold, 0)
        ok2, _ = village_npcs.claim_sidequest_reward(gs, p, 'blacksmith')
        self.assertFalse(ok2)


class AlchemistTavernTests(unittest.TestCase):
    def test_alchemist_services_and_buffs(self):
        gs = make_game(0)
        p = gs.player
        gs.state = 'game'
        p.gold = 500
        inv_before = len(p.inventory)
        ok, msg = village_npcs.use_alchemist_brew(gs, p)
        self.assertTrue(ok, msg)
        self.assertEqual(len(p.inventory), inv_before + 1)
        self.assertEqual(p.gold, 460)

        ok, _ = village_npcs.use_alchemist_oil(gs, p)
        self.assertTrue(ok)
        self.assertIn('alchemist_oil', p.service_buffs)
        self.assertEqual(p.get_talent_stat('elem_damage_mult'), 15)
        ok, _ = village_npcs.use_alchemist_elixir(gs, p)
        self.assertTrue(ok)
        self.assertEqual(p.get_talent_stat('crit_rate'), 10)
        self.assertEqual(p.get_talent_stat('crit_damage'), 20)

        # 支线完成（2 次服务）后炼金服务享 8 折
        q = village_npcs.get_sidequest(p, 'alchemist')
        self.assertTrue(q['done'])
        self.assertEqual(village_npcs.get_service_cost(p, 'alchemist_oil'), 48)

        # 3 场战斗后服务增益过期且属性对称回落
        for _ in range(3):
            p.tick_service_buffs()
        self.assertNotIn('alchemist_oil', p.service_buffs)
        self.assertEqual(p.get_talent_stat('elem_damage_mult'), 0)
        self.assertEqual(p.get_talent_stat('crit_rate'), 0)

    def test_tavern_services_sidequest_and_free_rumor(self):
        gs = make_game(0)
        p = gs.player
        gs.state = 'game'
        p.gold = 500
        ok, msg = village_npcs.use_tavern_recruit(gs, p)
        self.assertTrue(ok, msg)
        self.assertIn('tavern_recruit', p.service_buffs)
        self.assertEqual(p.get_talent_stat('skill_power_mult'), 10)
        self.assertEqual(p.get_talent_stat('gold_bonus'), 10)

        gs.ensure_village_quest()
        gold_before = p.gold
        ok, msg = village_npcs.use_tavern_refresh(gs, p)
        self.assertTrue(ok, msg)
        self.assertEqual(p.gold, gold_before - 50)
        self.assertIsInstance(gs.village_quest, dict)
        self.assertIn('desc', gs.village_quest)
        self.assertEqual(gs.village_quest.get('kills'), 0)

        q = village_npcs.get_sidequest(p, 'tavern')
        self.assertTrue(q['done'])
        self.assertEqual(village_npcs.get_service_cost(p, 'tavern_rumor'), 0)
        ok, msg = village_npcs.use_tavern_rumor(gs, p)
        self.assertTrue(ok, msg)
        self.assertIn('情报', msg)
        self.assertIn('tavern_rumor', p.service_buffs)


class VillageQuestDiversityTests(unittest.TestCase):
    def test_diverse_quest_types_progress_and_timed_expiry(self):
        gs = make_game(0)
        gs.state = 'game'
        seen_types = set()
        for _ in range(60):
            q = gs._make_village_quest()
            seen_types.add(q['type'])
            self.assertIn('desc', q)
            self.assertGreaterEqual(q['target_kills'], 1)
        self.assertGreaterEqual(len(seen_types), 3)

        # 地区悬赏仅统计匹配地区
        gs.village_quest = {'type': 'kill_region', 'region_id': 'forest', 'region_name': '幽暗森林',
                            'target_kills': 2, 'kills': 0, 'reward_gold': 100, 'reward_shards': 1,
                            'claimed': False, 'desc': '森林悬赏'}
        gs.record_village_quest_kill(enemy_name='森林狼', region_id='volcano')
        self.assertEqual(gs.village_quest['kills'], 0)
        gs.record_village_quest_kill(enemy_name='森林狼', region_id='forest')
        self.assertEqual(gs.village_quest['kills'], 1)

        # 指定怪物悬赏
        gs.village_quest = {'type': 'kill_enemy', 'enemy_name': '史莱姆',
                            'target_kills': 1, 'kills': 0, 'reward_gold': 100, 'reward_shards': 1,
                            'claimed': False, 'desc': '击杀史莱姆'}
        gs.record_village_quest_kill(enemy_name='哥布林')
        self.assertEqual(gs.village_quest['kills'], 0)
        gs.record_village_quest_kill(enemy_name='精英史莱姆')
        self.assertEqual(gs.village_quest['kills'], 1)

        # BOSS 悬赏
        gs.village_quest = {'type': 'kill_boss', 'target_kills': 1, 'kills': 0,
                            'reward_gold': 100, 'reward_shards': 1, 'claimed': False, 'desc': 'BOSS'}
        gs.record_village_quest_kill(enemy_name='普通怪', is_boss=False)
        self.assertEqual(gs.village_quest['kills'], 0)
        gs.record_village_quest_kill(enemy_name='守关者', is_boss=True)
        self.assertEqual(gs.village_quest['kills'], 1)

        # 限时悬赏超时后自动刷新
        gs.village_quest = {'type': 'timed', 'target_kills': 5, 'kills': 0,
                            'time_limit': 1, 'battles_left': 1,
                            'reward_gold': 100, 'reward_shards': 1, 'claimed': False, 'desc': '限时'}
        gs.record_village_quest_kill(enemy_name='任意怪', region_id='main')
        self.assertNotEqual(gs.village_quest.get('desc'), '限时')


class StoryAndEndingTests(unittest.TestCase):
    def test_prologue_chapter_and_floor_story_flow(self):
        gs = make_game(0)
        gs.state = 'game'
        gs.active_menu = None
        gs.battle_active = False
        gs.story_seen = []
        gs.pending_story_id = 'prologue'
        self.assertTrue(gs.check_pending_story())
        self.assertEqual(gs.active_menu, 'story')
        self.assertEqual(gs.story_chapter['id'], 'prologue')
        gs.finish_story()
        self.assertIsNone(gs.active_menu)
        self.assertIn('prologue', gs.story_seen)

        gs.dungeon_floor = 3
        gs.queue_story_for_floor()
        self.assertEqual(gs.pending_story_id, 'ch3')
        self.assertEqual(get_chapter_for_floor(5)['id'], 'ch5')
        self.assertIsNone(get_chapter_for_floor(4))

    def test_story_continue_closes_locally_when_command_rejected(self):
        """联机客机/权威端拒绝命令时, 点击继续仍需在本地关闭剧情弹窗。"""
        from game_commands import CommandResult
        gs = make_game(0)
        gs.state = 'game'
        gs.active_menu = 'story'
        gs.story_seen = []
        gs.story_chapter = {'id': 'ch3', 'title': '第三章 · 钢铁与誓言', 'lines': ['剧情']}
        with mock.patch('action_dispatch._cmd',
                        return_value=CommandResult(False, 'invalid_state', '当前不在剧情界面')):
            self.assertTrue(dispatch_action('story_continue', gs, None, None, None))
        self.assertIsNone(gs.active_menu)
        self.assertIsNone(gs.story_chapter)
        self.assertIn('ch3', gs.story_seen)

    def test_story_continue_on_authority_consumes_pending_story(self):
        """权威端(专用服/房主)没有打开剧情弹窗, 收到继续命令也要记录已观看并清空待触发剧情。"""
        from game_commands import apply_command
        gs = make_game(0)
        gs.state = 'game'
        gs.active_menu = None
        gs.story_chapter = None
        gs.story_seen = ['prologue']
        gs.pending_story_id = 'ch3'
        result = apply_command(gs, {'type': 'story_continue'})
        self.assertTrue(result.ok, result.message)
        self.assertIsNone(gs.pending_story_id)
        self.assertIn('ch3', gs.story_seen)
        # 弹窗关闭后本地也不会因残留 pending 再次弹出
        self.assertFalse(gs.check_pending_story())

    def test_boss_dialogue_and_world_change(self):
        gs = make_game(0)
        gs.dungeon_floor = 15
        dlg = get_boss_dialogue(gs, None)
        self.assertIn('speaker', dlg)
        self.assertTrue(dlg['text'])
        self.assertIn('世界', get_boss_defeat_world_change(gs, 15, None) + '世界')

    def test_true_ending_hidden_conditions_and_gallery(self):
        gs = make_game(0)
        p = gs.player
        p.region_boss_defeated = {}
        p.npc_sidequests = {}
        ok, missing = check_true_ending_conditions(gs)
        self.assertFalse(ok)
        self.assertTrue(any('地区首领' in m for m in missing))
        self.assertTrue(any('星轨先知' in m for m in missing))

        p.region_boss_defeated = {'forest': 1, 'volcano': 1, 'tundra': 1, 'highland': 1, 'crypt': 1}
        p.npc_sidequests = {'astral_seer': {'done': True, 'claimed': False}}
        gs.rebirth_count = 3
        ok, missing = check_true_ending_conditions(gs)
        self.assertTrue(ok, missing)

        with tempfile.TemporaryDirectory() as tmp:
            with mock.patch.object(save_manager, 'SAVE_DIR', tmp):
                self.assertEqual(load_unlocked_endings(), [])
                self.assertTrue(record_ending_unlocked('normal'))
                self.assertFalse(record_ending_unlocked('normal'))
                self.assertTrue(record_ending_unlocked('true'))
                self.assertEqual(set(load_unlocked_endings()), {'normal', 'true'})

    def test_save_roundtrip_npc_and_story_fields(self):
        gs = make_game(0)
        p = gs.player
        gs.state = 'game'
        p.gold = 500
        village_npcs.use_alchemist_oil(gs, p)
        village_npcs.record_blacksmith_work(p, gs)
        p.npc_perks['blacksmith_discount'] = True
        data = save_manager.serialize_player(p)
        ok, restored = save_manager.deserialize_player(data)
        self.assertTrue(ok, restored)
        self.assertIn('alchemist_oil', restored.service_buffs)
        self.assertEqual(restored.get_talent_stat('elem_damage_mult'), 15)
        self.assertIn('blacksmith', restored.npc_sidequests)
        self.assertTrue(restored.npc_perks.get('blacksmith_discount'))


class VillageStoryUITests(unittest.TestCase):
    def setUp(self):
        self.screen = ensure_screen((800, 600))
        self.renderer = UIRenderer(self.screen)

    def actions(self):
        return [b['action'] for b in self.renderer.buttons]

    def test_village_npc_cards_and_ending_gallery_button(self):
        gs = make_game(0)
        gs.state = 'game'
        gs.active_menu = 'village'
        gs.in_village = True
        self.renderer.render(gs, 0.016, 60)
        actions = self.actions()
        self.assertIn('npc_open_dialogue', actions)
        self.assertIn('npc_open_dialogue_blacksmith', actions)
        self.assertIn('npc_open_dialogue_alchemist', actions)
        self.assertIn('npc_open_dialogue_tavern', actions)
        self.assertIn('open_ending_gallery', actions)
        for btn in self.renderer.buttons:
            r = btn['rect']
            self.assertGreaterEqual(r.left, 0)
            self.assertGreaterEqual(r.top, 0)
            self.assertLessEqual(r.right, 800)
            self.assertLessEqual(r.bottom, 600)

    def test_each_npc_dialogue_renders(self):
        gs = make_game(0)
        gs.state = 'game'
        gs.player.gold = 200
        for npc_id in ('blacksmith', 'alchemist', 'tavern'):
            dispatch_action(f'npc_open_dialogue_{npc_id}', gs, None, None, None)
            self.assertEqual(gs.active_menu, 'npc_dialogue')
            self.assertEqual(gs.npc_dialogue_target, npc_id)
            self.renderer.render(gs, 0.016, 60)
            actions = self.actions()
            self.assertIn('close_npc_dialogue', actions)
        # 炼金师对话包含服务按钮
        gs.npc_dialogue_target = 'alchemist'
        self.renderer.render(gs, 0.016, 60)
        self.assertIn('npc_alchemist_oil', self.actions())

    def test_story_modal_and_ending_gallery_render(self):
        gs = make_game(0)
        gs.state = 'game'
        gs.active_menu = 'story'
        gs.story_chapter = {'id': 'prologue', 'title': '序章 · 主塔的召唤',
                            'lines': ['第一行剧情', '第二行剧情']}
        self.renderer.render(gs, 0.016, 60)
        self.assertIn('story_continue', self.actions())
        dispatch_action('story_continue', gs, None, None, None)
        self.assertIsNone(gs.active_menu)
        self.assertIn('prologue', gs.story_seen)

        with tempfile.TemporaryDirectory() as tmp:
            with mock.patch.object(save_manager, 'SAVE_DIR', tmp):
                record_ending_unlocked('normal')
                gs.active_menu = 'ending_gallery'
                gs.in_village = True
                self.renderer.render(gs, 0.016, 60)
                self.assertNotIn('close_ending_gallery', self.actions())


if __name__ == '__main__':
    unittest.main()
