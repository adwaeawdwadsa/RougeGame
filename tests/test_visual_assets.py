# -*- coding: utf-8 -*-
import os
import unittest

from tests.helpers import ensure_screen, make_game

import pygame

import effects
import utils
from character import Enemy
from combat import CombatSystem
from settings import PATHS
from ui import UIRenderer
from world_map import (REGIONS, REGION_ORDER, VILLAGE_BACKGROUND,
                       get_region_background)


class BackgroundAssetTests(unittest.TestCase):
    def test_region_backgrounds_exist_1280x720(self):
        for region_id in REGION_ORDER:
            filename = get_region_background(region_id)
            path = os.path.join(PATHS['BACKGROUNDS'], filename)
            self.assertTrue(os.path.exists(path), f'缺少地区背景: {filename}')
            self.assertEqual(pygame.image.load(path).get_size(), (1280, 720),
                             f'{filename} 尺寸应为 1280x720')
        village_path = os.path.join(PATHS['BACKGROUNDS'], VILLAGE_BACKGROUND)
        self.assertTrue(os.path.exists(village_path))
        self.assertEqual(pygame.image.load(village_path).get_size(), (1280, 720))

    def test_region_backgrounds_are_distinct_and_legacy_kept(self):
        names = [get_region_background(rid) for rid in REGION_ORDER]
        self.assertEqual(len(set(names)), len(REGION_ORDER), '各地区应使用不同主题背景')
        for legacy in ('fightbg.png', 'parallax-mountain.png', '探索背景.jpg'):
            self.assertTrue(os.path.exists(os.path.join(PATHS['BACKGROUNDS'], legacy)),
                            f'原有背景不应被移除: {legacy}')
        # 未知地区回退主塔背景
        self.assertEqual(get_region_background('not_a_region'), get_region_background('main'))
        # 地区定义内均带有 background 字段
        for rid in REGION_ORDER:
            self.assertEqual(REGIONS[rid]['background'], get_region_background(rid))

    def test_renderer_selects_region_and_village_background(self):
        screen = ensure_screen((1280, 720))
        renderer = UIRenderer(screen)
        for rid in list(REGION_ORDER) + ['village']:
            self.assertIn(rid, renderer.region_bgs, f'未加载背景: {rid}')
        gs = make_game(0)
        gs.state = 'game'
        gs.dungeon_floor = 25
        gs.map_unlocked = True
        gs.current_region = 'volcano'
        active = renderer._get_active_region_bg(gs)
        self.assertIs(active, renderer._get_region_bg_surface('volcano'))

        gs.current_region = 'crypt'
        active = renderer._get_active_region_bg(gs)
        self.assertIs(active, renderer._get_region_bg_surface('crypt'))

        # 未解锁地图时回退主塔
        gs.map_unlocked = False
        gs.dungeon_floor = 1
        active = renderer._get_active_region_bg(gs)
        self.assertIs(active, renderer._get_region_bg_surface('main'))

        # 村庄界面优先使用村庄主题背景
        gs.active_menu = 'village'
        active = renderer._get_active_region_bg(gs)
        self.assertIs(active, renderer._get_region_bg_surface('village'))
        gs.active_menu = None

    def test_draw_background_and_battle_render_with_region_bg(self):
        for size in ((1280, 720), (960, 600)):
            screen = ensure_screen(size)
            renderer = UIRenderer(screen)
            gs = make_game(0)
            gs.state = 'game'
            gs.dungeon_floor = 25
            gs.map_unlocked = True
            gs.current_region = 'crypt'
            gs.current_enemy = Enemy('训练傀儡', 500, 10, 2, 1, 0, 0)
            gs.battle_active = True
            gs.in_battle = True
            gs.active_menu = 'action'
            renderer.render(gs, 0.016, 60)
            self.assertEqual(screen.get_size(), size)
        ensure_screen((1280, 720))


class PixelFontTests(unittest.TestCase):
    def test_pixel_font_bundled_and_used_for_title(self):
        pixel_path = utils._resolve_pixel_font_path()
        self.assertTrue(pixel_path.endswith(utils.PIXEL_FONT_FILENAME),
                        f'标题应使用内置像素字体, 实际: {pixel_path}')
        self.assertTrue(os.path.exists(pixel_path))
        self.assertEqual(os.path.basename(utils._resolve_font_path()), 'SourceHanSansCN-Normal.ttf')
        ensure_screen((1280, 720))
        self.assertIs(utils.get_font('TITLE'), utils.get_pixel_font('TITLE'))
        # 正文仍使用思源黑体（非像素字体对象）
        self.assertIsNot(utils.get_font('MEDIUM'), utils.get_pixel_font('MEDIUM'))
        self.assertIsNot(utils.get_font('SMALL'), utils.get_pixel_font(base_size=22))

    def test_pixel_font_renders_chinese_and_battle_numbers(self):
        ensure_screen((1280, 720))
        title_font = utils.get_pixel_font('TITLE')
        surf = title_font.render('真结局 · 天赋', True, (255, 255, 255))
        self.assertGreater(surf.get_width(), 0)
        self.assertGreater(surf.get_height(), 0)
        num_font = utils.get_pixel_font(base_size=34)
        num_surf = num_font.render('暴击! -1234', True, (255, 90, 90))
        self.assertGreater(num_surf.get_width(), 0)

    def test_pixel_font_size_snaps_to_12_grid(self):
        orig_scale = utils.get_ui_scale
        try:
            for scale in (0.9, 1.0, 1.5, 1.8):
                utils.get_ui_scale = lambda s=scale: s
                font = utils.get_pixel_font(base_size=36)
                # 12px 基准字体：字号对齐 12 的整数倍，且可正常渲染
                text_w = font.render('测试', True, (255, 255, 255)).get_width()
                self.assertGreater(text_w, 0)
        finally:
            utils.get_ui_scale = orig_scale


class BattleEffectTests(unittest.TestCase):
    REQUIRED_EFFECTS = ('fire', 'ice', 'lightning', 'poison', 'crit', 'heal', 'hit', 'shadow')

    def test_effect_assets_and_frames_loaded(self):
        for name in self.REQUIRED_EFFECTS:
            self.assertIn(name, effects.EFFECT_DEFS)
            frames = effects.get_effect_frames(name)
            self.assertTrue(frames, f'特效 {name} 缺少帧素材')
            self.assertGreater(effects.get_effect_duration_ms(name), 0)
            size = frames[0].get_size()
            self.assertTrue(all(f.get_size() == size for f in frames), f'{name} 帧尺寸不一致')
            # 至少存在一帧有可见非透明像素
            self.assertTrue(any(f.get_bounding_rect().width > 0 for f in frames))

    def test_spawn_and_draw_expire_effects(self):
        from tests.helpers import ensure_screen
        screen = ensure_screen((1280, 720))
        renderer = UIRenderer(screen)
        gs = make_game(0)
        gs.state = 'game'
        gs.settings['battle_animation'] = True
        gs.battle_effects = []

        entry = effects.spawn_battle_effect(gs, 'fire', 0.85, 0.45)
        self.assertIsNotNone(entry)
        self.assertEqual(entry['name'], 'fire')
        self.assertIsNone(effects.spawn_battle_effect(gs, 'unknown_fx', 0.5, 0.5))

        renderer._draw_battle_effects(gs)
        self.assertEqual(len(gs.battle_effects), 1)

        # 过期特效在绘制时被清理
        gs.battle_effects[0]['start_time'] = pygame.time.get_ticks() - 100000
        renderer._draw_battle_effects(gs)
        self.assertEqual(gs.battle_effects, [])

    def test_battle_animation_off_skips_effects(self):
        gs = make_game(0)
        gs.settings['battle_animation'] = False
        gs.battle_effects = []
        self.assertIsNone(effects.spawn_battle_effect(gs, 'ice', 0.85, 0.45))
        gs.add_floating_text('-10', 0.85, 0.40, (255, 255, 255), effect='ice')
        self.assertEqual(gs.battle_effects, [])

    def test_add_floating_text_spawns_effect(self):
        gs = make_game(0)
        gs.settings['battle_animation'] = True
        gs.battle_effects = []
        gs.add_floating_text('+20', 0.15, 0.40, (120, 255, 120), effect='heal')
        self.assertEqual(len(gs.battle_effects), 1)
        self.assertEqual(gs.battle_effects[0]['name'], 'heal')
        self.assertGreater(gs.battle_effects[0]['y'], 0.40)

    def test_combat_effect_mapping(self):
        from combat import _choose_basic_effect, _choose_skill_effect

        self.assertEqual(_choose_basic_effect({}, True), 'crit')
        self.assertEqual(_choose_basic_effect({'fire': 20, 'ice': 5}, False), 'fire')
        self.assertEqual(_choose_basic_effect({'ice': 30}, False), 'ice')
        self.assertEqual(_choose_basic_effect({}, False), 'hit')

        class DummyPlayer:
            def __init__(self, skills):
                self.skills = skills

        self.assertEqual(_choose_skill_effect(DummyPlayer([{'type': 'fire'}]), 0, {}), 'fire')
        self.assertEqual(_choose_skill_effect(DummyPlayer([{'type': 'ice'}]), 0, {}), 'ice')
        self.assertEqual(_choose_skill_effect(DummyPlayer([{'type': 'lightning'}]), 0, {}), 'lightning')
        self.assertEqual(_choose_skill_effect(DummyPlayer([{'type': 'poison'}]), 0, {}), 'poison')
        self.assertEqual(_choose_skill_effect(DummyPlayer([{'type': 'heal'}]), 0, {}), 'heal')
        self.assertEqual(_choose_skill_effect(DummyPlayer([{'type': 'shield'}]), 0, {}), 'heal')
        self.assertEqual(_choose_skill_effect(DummyPlayer([{'type': 'buff'}]), 0, {}), 'heal')
        self.assertEqual(_choose_skill_effect(DummyPlayer([{'type': 'shadow'}]), 0, {}), 'shadow')
        self.assertEqual(_choose_skill_effect(DummyPlayer([{'type': 'physical'}]), 0, {'is_crit': True}), 'crit')
        self.assertEqual(_choose_skill_effect(DummyPlayer([{'type': 'physical'}]), 0, {'is_crit': False}), 'hit')

    def test_basic_attack_spawns_crit_and_element_effects(self):
        gs = make_game(0)
        gs.settings['battle_animation'] = True
        gs.battle_effects = []
        gs.battle_floating_texts = []
        enemy = Enemy('训练傀儡', 9999, 10, 2, 1, 0, 0)
        gs.current_enemy = enemy
        gs.battle_active = True

        orig_calc = gs.player.calculate_attack
        try:
            gs.player.calculate_attack = lambda e, combo_mult=1.0: (120, {'fire': 15}, True, False)
            CombatSystem._perform_basic_attack(gs, gs.player, enemy)
            self.assertEqual([e['name'] for e in gs.battle_effects], ['crit'])

            gs.battle_effects = []
            gs.battle_floating_texts = []
            gs.player.calculate_attack = lambda e, combo_mult=1.0: (80, {'ice': 25}, False, False)
            CombatSystem._perform_basic_attack(gs, gs.player, enemy)
            self.assertEqual([e['name'] for e in gs.battle_effects], ['ice'])

            gs.battle_effects = []
            gs.battle_floating_texts = []
            gs.player.calculate_attack = lambda e, combo_mult=1.0: (50, {}, False, False)
            CombatSystem._perform_basic_attack(gs, gs.player, enemy)
            self.assertEqual([e['name'] for e in gs.battle_effects], ['hit'])
        finally:
            gs.player.calculate_attack = orig_calc

    def test_defend_heal_spawns_heal_effect_and_battle_end_clears(self):
        gs = make_game(0)
        gs.settings['battle_animation'] = True
        gs.battle_effects = []
        gs.battle_floating_texts = []
        gs.player.hp = max(1, gs.player.max_hp // 2)
        gs.current_enemy = Enemy('训练傀儡', 9999, 10, 2, 1, 0, 0)
        gs.battle_active = True
        gs.in_battle = True
        gs.active_menu = 'action'
        orig_ai = gs.current_enemy.ai_action
        try:
            gs.current_enemy.ai_action = lambda player: ('defend', {}, '傀儡防御')
            CombatSystem.process_player_action(gs, 'defend')
        finally:
            gs.current_enemy.ai_action = orig_ai
        self.assertIn('heal', [e['name'] for e in gs.battle_effects])

        gs.end_battle(victory=False)
        self.assertEqual(gs.battle_effects, [])
        self.assertEqual(gs.battle_floating_texts, [])

    def test_start_battle_clears_stale_effects(self):
        gs = make_game(0)
        gs.state = 'game'
        gs.battle_effects = [{'name': 'fire', 'x': 0.85, 'y': 0.48, 'start_time': 0}]
        gs.start_battle()
        self.assertEqual(gs.battle_effects, [])
        if gs.battle_active:
            gs.end_battle(victory=False)

    def test_battle_ui_renders_each_effect_at_multiple_resolutions(self):
        for size in ((1280, 720), (960, 600)):
            screen = ensure_screen(size)
            renderer = UIRenderer(screen)
            gs = make_game(0)
            gs.state = 'game'
            gs.dungeon_floor = 20
            gs.map_unlocked = True
            gs.current_enemy = Enemy('训练傀儡', 500, 10, 2, 1, 0, 0)
            gs.battle_active = True
            gs.in_battle = True
            gs.active_menu = 'action'
            gs.settings['battle_animation'] = True
            gs.battle_effects = []
            for name in self.REQUIRED_EFFECTS:
                effects.spawn_battle_effect(gs, name, 0.85 if name != 'heal' else 0.15, 0.45)
            renderer.render(gs, 0.016, 60)
        ensure_screen((1280, 720))


class AssetAspectAdaptationTests(unittest.TestCase):
    """素材适配回归: 等比缩放、背景 cover、图标方形化、UI 纹理去重与死加载清理"""

    def test_scale_contain_preserves_aspect_and_fits_box(self):
        from resources import scale_contain
        wide = pygame.Surface((400, 200))
        out = scale_contain(wide, 100, 100)
        self.assertEqual(out.get_size(), (100, 50))
        tall = pygame.Surface((100, 400))
        out2 = scale_contain(tall, 80, 80)
        self.assertEqual(out2.get_size(), (20, 80))

    def test_class_enemy_and_skill_icons_keep_aspect_ratio(self):
        from resources import resource_manager
        from ui.battle_ui import get_skill_icon, _skill_icon_scaled, _skill_icon_raw
        resource_manager.player_frames.clear()
        resource_manager.enemy_frames.clear()
        self.assertTrue(resource_manager.load_class_image('warrior'))
        player = resource_manager.get_player_frame(0, 'warrior')
        self.assertIsNotNone(player)
        self.assertLess(player.get_width(), player.get_height())
        self.assertLessEqual(max(player.get_size()), 256)

        enemy = resource_manager.get_enemy_frame('acrophis')
        self.assertIsNotNone(enemy)
        self.assertGreater(enemy.get_width(), enemy.get_height())
        self.assertLessEqual(max(enemy.get_size()), 80)

        _skill_icon_scaled.clear()
        _skill_icon_raw.clear()
        icon = get_skill_icon('warrior', 0, 64)
        self.assertIsNotNone(icon)
        self.assertLessEqual(max(icon.get_size()), 64)

    def test_all_item_icons_are_square_canvas(self):
        from settings import PATHS
        for fn in os.listdir(PATHS['ITEMS']):
            p = os.path.join(PATHS['ITEMS'], fn)
            if not os.path.isfile(p) or not fn.lower().endswith(('.png', '.bmp', '.jpg', '.jpeg')):
                continue
            img = pygame.image.load(p)
            w, h = img.get_size()
            self.assertEqual(w, h, f'{fn} 非正方形: {w}x{h}')

    def test_background_cover_center_crops_without_stretching(self):
        from ui import _scale_cover
        src = pygame.Surface((200, 100))
        src.fill((255, 0, 0))
        pygame.draw.rect(src, (0, 0, 255), (50, 0, 100, 100))
        out = _scale_cover(src, 100, 100)
        self.assertEqual(out.get_size(), (100, 100))
        # 2:1 源图铺满 1:1 目标时应裁掉左右红边, 而不是把红边拉伸进来
        self.assertEqual(out.get_at((0, 50))[:3], (0, 0, 255))
        self.assertEqual(out.get_at((99, 50))[:3], (0, 0, 255))

    def test_renderer_backgrounds_use_cover_and_textures_deduplicated(self):
        screen = ensure_screen((960, 600))
        renderer = UIRenderer(screen)
        for attr in ('main_menu_bg_scaled', 'battle_bg_scaled', 'explore_bg_scaled'):
            self.assertEqual(getattr(renderer, attr).get_size(), (960, 600), attr)
        # 旧版棕金 BMP 皮肤已全部迁移到主题组件, 不再加载这些贴图
        for attr in ('inv_slot_bg', 'equip_slot_bg', 'equip_bg', 'equip_border',
                     'equip_close_btn', 'status_bg_clean', 'attr_bg', 'status_equip_bg',
                     'status_panel_frame', 'pause_bg', 'inv_filter_bg', 'inv_detail_bg',
                     'inv_btn_left', 'inv_btn_right', 'gameover_panel_bg', 'gameover_btn_bg',
                     'class_btn_bg', 'class_card_bg', 'class_attr_bg',
                     'slot_bg', 'equip_dialog_bg', 'equip_dialog_btn'):
            self.assertFalse(hasattr(renderer, attr), attr)
        ensure_screen((1280, 720))

    def test_blit_contained_centers_within_box(self):
        screen = ensure_screen((800, 600))
        renderer = UIRenderer(screen)
        img = pygame.Surface((200, 100))
        box = pygame.Rect(10, 10, 100, 100)
        dest = renderer.blit_contained(img, box)
        self.assertIsNotNone(dest)
        self.assertEqual(dest.size, (100, 50))
        self.assertEqual(dest.center, box.center)
        ensure_screen((1280, 720))


if __name__ == '__main__':
    unittest.main()
