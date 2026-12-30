"""内置奇幻配乐（Undying Dusk CC BY 曲目）接入测试。"""
import os
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from tests.helpers import make_game

import music_manager
from music_manager import (
    SCENE_BGM_ORDER,
    SCENE_BGM_TRACKS,
    MusicManager,
    SceneBgmBackend,
    resolve_bgm_scene,
)
from settings import PATHS


class _FakeMusic:
    """伪造 pygame.mixer.music，记录调用而不接触真实音频设备。"""

    def __init__(self):
        self.loaded = []
        self.volume = None
        self.played = []
        self.stopped = 0
        self.paused = 0
        self.unpaused = 0
        self.busy = False

    def load(self, path):
        self.loaded.append(path)

    def set_volume(self, value):
        self.volume = value

    def play(self, loops=0, fade_ms=0):
        self.played.append((loops, fade_ms))
        self.busy = True

    def get_busy(self):
        return self.busy

    def pause(self):
        self.paused += 1
        self.busy = False

    def unpause(self):
        self.unpaused += 1
        self.busy = True

    def stop(self):
        self.stopped += 1
        self.busy = False


class _FakeMixer:
    def __init__(self):
        self.music = _FakeMusic()

    def get_init(self):
        return (44100, -16, 2, 512)


def _fake_pygame():
    return SimpleNamespace(mixer=_FakeMixer())


class SceneResolutionTests(unittest.TestCase):
    def test_menu_states(self):
        for state in ('main_menu', 'class_select', 'multiplayer_menu', 'tutorial', 'help'):
            gs = make_game(0)
            gs.state = state
            self.assertEqual(resolve_bgm_scene(gs), 'menu', state)

    def test_settings_in_main_menu_and_pause_menu(self):
        gs = make_game(0)
        gs.state = 'settings'
        gs.previous_state = 'main_menu'
        self.assertEqual(resolve_bgm_scene(gs), 'menu')

        gs.state = 'game'
        gs.active_menu = None
        gs.dungeon_floor = 3
        gs.previous_state = 'pause_menu'
        gs.state = 'settings'
        self.assertEqual(resolve_bgm_scene(gs), 'tower')

    def test_village_and_shop(self):
        gs = make_game(0)
        gs.state = 'game'
        gs.active_menu = 'village'
        self.assertEqual(resolve_bgm_scene(gs), 'village')
        gs.active_menu = 'npc_dialogue'
        self.assertEqual(resolve_bgm_scene(gs), 'village')
        gs.state = 'shop'
        gs.active_menu = None
        self.assertEqual(resolve_bgm_scene(gs), 'village')

    def test_battle_and_boss(self):
        gs = make_game(0)
        gs.state = 'game'
        gs.battle_active = True
        gs.current_enemy = SimpleNamespace(is_boss=False, name='史莱姆')
        self.assertEqual(resolve_bgm_scene(gs), 'battle')
        gs.current_enemy = SimpleNamespace(is_boss=True, name='巨龙')
        self.assertEqual(resolve_bgm_scene(gs), 'boss')

    def test_ending_and_game_over(self):
        gs = make_game(0)
        gs.state = 'ending'
        self.assertEqual(resolve_bgm_scene(gs), 'ending')
        gs.state = 'game'
        gs.game_over = True
        self.assertEqual(resolve_bgm_scene(gs), 'ending')

    def test_regions_and_tower(self):
        gs = make_game(0)
        gs.state = 'game'
        gs.active_menu = None
        gs.dungeon_floor = 30
        gs.map_unlocked = True
        gs.current_region = 'main'
        self.assertEqual(resolve_bgm_scene(gs), 'tower')
        for region in ('forest', 'volcano', 'tundra', 'highland', 'crypt'):
            gs.current_region = region
            self.assertEqual(resolve_bgm_scene(gs), region)


class SceneBgmAssetsTests(unittest.TestCase):
    def test_all_scene_tracks_and_attribution_present(self):
        self.assertEqual(set(SCENE_BGM_ORDER), set(SCENE_BGM_TRACKS.keys()))
        music_dir = PATHS['MUSIC']
        for key, info in SCENE_BGM_TRACKS.items():
            path = os.path.join(music_dir, info['file'])
            self.assertTrue(os.path.isfile(path), f'缺少内置配乐: {key} -> {path}')
            self.assertGreater(os.path.getsize(path), 100 * 1024, f'配乐文件过小: {path}')
        self.assertTrue(os.path.isfile(os.path.join(music_dir, 'ATTRIBUTION.txt')))


class SceneBgmBackendTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        for key, info in SCENE_BGM_TRACKS.items():
            if key == 'crypt':
                continue
            with open(os.path.join(self.tmp.name, info['file']), 'wb') as f:
                f.write(b'fake-audio')
        self.fake_pygame = _fake_pygame()
        self.backend = SceneBgmBackend(music_dir=self.tmp.name)
        self.backend.set_active(True)

    def tearDown(self):
        self.tmp.cleanup()

    def test_play_scene_and_switch(self):
        gs = make_game(0)
        gs.state = 'main_menu'
        with patch.object(music_manager, 'pygame', self.fake_pygame):
            self.backend.update_scene(gs)
            music = self.fake_pygame.mixer.music
            self.assertTrue(self.backend.playing)
            self.assertEqual(self.backend.track_key, 'menu')
            self.assertTrue(music.loaded[-1].endswith('menu_title_fall_of_arcana.mp3'))
            self.assertEqual(music.played[-1][0], -1)

            gs.state = 'game'
            gs.active_menu = 'village'
            self.backend.update_scene(gs)
            self.assertEqual(self.backend.track_key, 'village')
            self.assertTrue(music.loaded[-1].endswith('village_night_town.mp3'))

    def test_same_scene_does_not_restart(self):
        gs = make_game(0)
        gs.state = 'main_menu'
        with patch.object(music_manager, 'pygame', self.fake_pygame):
            self.backend.update_scene(gs)
            self.backend.update_scene(gs)
            self.assertEqual(len(self.fake_pygame.mixer.music.loaded), 1)

    def test_manual_next_prev_and_scene_change_resets(self):
        gs = make_game(0)
        gs.state = 'main_menu'
        with patch.object(music_manager, 'pygame', self.fake_pygame):
            self.backend.update_scene(gs)
            self.assertTrue(self.backend.next())
            self.assertEqual(self.backend.track_key, 'village')
            self.assertEqual(self.backend.manual_key, 'village')
            self.assertTrue(self.backend.prev())
            self.assertEqual(self.backend.track_key, 'menu')
            self.backend.next()
            gs.state = 'game'
            gs.active_menu = 'village'
            self.backend.update_scene(gs)
            self.assertEqual(self.backend.track_key, 'village')
            self.assertIsNone(self.backend.manual_key)

    def test_next_skips_missing_files(self):
        gs = make_game(0)
        gs.state = 'game'
        gs.active_menu = None
        gs.dungeon_floor = 30
        gs.map_unlocked = True
        gs.current_region = 'highland'
        with patch.object(music_manager, 'pygame', self.fake_pygame):
            self.backend.update_scene(gs)
            self.assertEqual(self.backend.track_key, 'highland')
            self.backend.next()
            # crypt 不存在，应被跳过
            self.assertEqual(self.backend.track_key, 'battle')

    def test_toggle_pause_unpause_and_volume(self):
        gs = make_game(0)
        gs.state = 'main_menu'
        with patch.object(music_manager, 'pygame', self.fake_pygame):
            self.backend.update_scene(gs)
            self.backend.set_volume(0.35)
            self.assertAlmostEqual(self.fake_pygame.mixer.music.volume, 0.35)

            self.assertTrue(self.backend.toggle())
            self.assertTrue(self.backend.paused)
            self.assertEqual(self.fake_pygame.mixer.music.paused, 1)

            self.assertTrue(self.backend.toggle())
            self.assertFalse(self.backend.paused)
            self.assertEqual(self.fake_pygame.mixer.music.unpaused, 1)

    def test_missing_file_sets_notice_and_does_not_crash(self):
        gs = make_game(0)
        gs.state = 'game'
        gs.active_menu = None
        gs.dungeon_floor = 30
        gs.map_unlocked = True
        gs.current_region = 'crypt'
        with patch.object(music_manager, 'pygame', self.fake_pygame):
            self.backend.update_scene(gs)
            self.assertEqual(self.backend.track_key, 'crypt')
            self.assertFalse(self.backend.playing)
            self.assertEqual(self.backend.notice, '内置配乐文件缺失')

    def test_no_mixer_sets_notice(self):
        gs = make_game(0)
        gs.state = 'main_menu'
        fake = SimpleNamespace(mixer=SimpleNamespace(get_init=lambda: None, music=_FakeMusic()))
        with patch.object(music_manager, 'pygame', fake):
            self.backend.update_scene(gs)
            self.assertFalse(self.backend.playing)
            self.assertEqual(self.backend.notice, '音频设备不可用')


class MusicManagerBgmTests(unittest.TestCase):
    def test_default_source_and_sanitize(self):
        from settings import GAME_SETTINGS
        from utils import _sanitize_settings

        self.assertEqual(GAME_SETTINGS['music_source'], 'bgm')
        data = GAME_SETTINGS.copy()
        data['music_source'] = 'bgm'
        _sanitize_settings(data)
        self.assertEqual(data['music_source'], 'bgm')

        data = GAME_SETTINGS.copy()
        data['music_source'] = 'invalid'
        _sanitize_settings(data)
        self.assertEqual(data['music_source'], 'bgm')

        data = GAME_SETTINGS.copy()
        data['music_source'] = 'local'
        _sanitize_settings(data)
        self.assertEqual(data['music_source'], 'local')

    def test_configure_bgm_and_tick(self):
        manager = MusicManager()
        fake = _fake_pygame()
        gs = make_game(0)
        gs.state = 'main_menu'
        with patch.object(music_manager, 'pygame', fake):
            changed = manager.configure({'music_source': 'bgm', 'music_volume': 40})
            self.assertTrue(changed)
            manager.tick(gs)
            self.assertTrue(manager.bgm.playing)
            self.assertAlmostEqual(fake.mixer.music.volume, 0.4)
            status = manager.get_status()
            self.assertEqual(status['source'], 'bgm')
            self.assertTrue(status['playing'])
            self.assertEqual(status['title'], 'The Fall of Arcana')
            self.assertEqual(status['artist'], 'Matthew Pablo')

            # 仅调整音量时不应重新加载曲目
            loaded_before = len(fake.mixer.music.loaded)
            manager.configure({'music_source': 'bgm', 'music_volume': 70})
            self.assertEqual(len(fake.mixer.music.loaded), loaded_before)
            self.assertAlmostEqual(fake.mixer.music.volume, 0.7)

    def test_toggle_next_prev_delegate_to_bgm(self):
        manager = MusicManager()
        fake = _fake_pygame()
        gs = make_game(0)
        gs.state = 'main_menu'
        with patch.object(music_manager, 'pygame', fake):
            manager.configure({'music_source': 'bgm', 'music_volume': 60})
            manager.tick(gs)
            self.assertTrue(manager.next_track())
            self.assertEqual(manager.bgm.track_key, 'village')
            self.assertTrue(manager.prev_track())
            self.assertEqual(manager.bgm.track_key, 'menu')
            self.assertTrue(manager.toggle_play())
            self.assertTrue(manager.bgm.paused)
            self.assertTrue(manager.toggle_play())
            self.assertFalse(manager.bgm.paused)

    def test_switch_to_off_and_local_stops_bgm(self):
        manager = MusicManager()
        fake = _fake_pygame()
        gs = make_game(0)
        gs.state = 'main_menu'
        with patch.object(music_manager, 'pygame', fake):
            manager.configure({'music_source': 'bgm', 'music_volume': 60})
            manager.tick(gs)
            self.assertTrue(manager.bgm.playing)

            manager.configure({'music_source': 'off', 'music_volume': 60})
            self.assertFalse(manager.bgm.playing)
            self.assertEqual(manager.get_status()['source'], 'off')
            self.assertFalse(manager.toggle_play())
            self.assertFalse(manager.next_track())

            manager.configure({'music_source': 'bgm', 'music_volume': 60})
            manager.tick(gs)
            self.assertTrue(manager.bgm.playing)

            manager.configure({'music_source': 'local', 'music_volume': 60, 'music_folder': ''})
            self.assertFalse(manager.bgm.playing)
            self.assertEqual(manager.get_status()['source'], 'local')

    def test_invalid_source_falls_back_to_bgm(self):
        manager = MusicManager()
        fake = _fake_pygame()
        with patch.object(music_manager, 'pygame', fake):
            manager.configure({'music_source': 'nonsense', 'music_volume': 60})
            self.assertEqual(manager.get_status()['source'], 'bgm')

    def test_shutdown_stops_playback(self):
        manager = MusicManager()
        fake = _fake_pygame()
        gs = make_game(0)
        gs.state = 'main_menu'
        with patch.object(music_manager, 'pygame', fake):
            manager.configure({'music_source': 'bgm', 'music_volume': 60})
            manager.tick(gs)
            manager.shutdown()
            self.assertFalse(manager.bgm.playing)
            self.assertEqual(manager.get_status()['source'], 'off')


if __name__ == '__main__':
    unittest.main()
