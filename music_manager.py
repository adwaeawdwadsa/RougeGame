# music_manager.py — 游戏音乐后端：本地音乐库播放 + 外部播放器(SMTC)控制
import os
import threading
import asyncio

try:
    import pygame
except ImportError:  # 无头/服务端环境允许导入
    pygame = None

from settings import PATHS

MUSIC_SOURCE_ORDER = ['bgm', 'local', 'netease', 'external', 'off']
MUSIC_SOURCE_OPTIONS = MUSIC_SOURCE_ORDER
MUSIC_SOURCE_LABELS = {
    'bgm': '游戏配乐',
    'off': '关闭',
    'local': '本地音乐库',
    'netease': '网易云音乐(登录)',
    'external': '外部控制(仅外部客户端)',
}
AUDIO_EXTS = ('.mp3', '.ogg', '.flac', '.wav')
MAX_LOCAL_TRACKS = 2000

# 内置场景配乐（CC BY 曲目，署名见 assets/sounds/music/ATTRIBUTION.txt）
SCENE_BGM_TRACKS = {
    'menu': {
        'file': 'menu_title_fall_of_arcana.mp3',
        'title': 'The Fall of Arcana',
        'artist': 'Matthew Pablo',
    },
    'village': {
        'file': 'village_night_town.mp3',
        'title': 'Fantasy Music - Night Town',
        'artist': 'Angus Macnaughton',
    },
    'tower': {
        'file': 'tower_dark_hall.mp3',
        'title': 'Dark Hall',
        'artist': 'Alexandr Zhelanov',
    },
    'forest': {
        'file': 'forest_mystery_forest.mp3',
        'title': 'Mystery Forest',
        'artist': 'Alexandr Zhelanov',
    },
    'volcano': {
        'file': 'volcano_defying_commodus.mp3',
        'title': 'Defying Commodus',
        'artist': 'Matthew Pablo',
    },
    'tundra': {
        'file': 'tundra_caves_of_sorrow.ogg',
        'title': 'Caves of Sorrow',
        'artist': 'Alexandr Zhelanov',
    },
    'highland': {
        'file': 'highland_journey_east_rocks.ogg',
        'title': 'Journey to the East Rocks',
        'artist': 'Alexandr Zhelanov',
    },
    'crypt': {
        'file': 'crypt_spiritwatcher.mp3',
        'title': 'Spiritwatcher',
        'artist': 'Matthew Pablo',
    },
    'battle': {
        'file': 'battle_dark_descent.mp3',
        'title': 'Dark Descent',
        'artist': 'Matthew Pablo',
    },
    'boss': {
        'file': 'boss_heroic_demise.mp3',
        'title': 'Heroic Demise',
        'artist': 'Matthew Pablo',
    },
    'ending': {
        'file': 'ending_soliloquy.mp3',
        'title': 'Soliloquy',
        'artist': 'Matthew Pablo',
    },
}
SCENE_BGM_ORDER = ['menu', 'village', 'tower', 'forest', 'volcano',
                   'tundra', 'highland', 'crypt', 'battle', 'boss', 'ending']
MENU_STATES = ('main_menu', 'class_select', 'multiplayer_menu', 'multiplayer_join',
               'multiplayer_lobby', 'tutorial', 'help')


def resolve_bgm_scene(game_state):
    """根据当前游戏状态解析应播放的内置配乐场景。"""
    if game_state is None:
        return 'menu'
    state = str(getattr(game_state, 'state', '') or 'main_menu')
    if state == 'ending':
        return 'ending'
    if state in MENU_STATES:
        return 'menu'
    if state == 'settings':
        prev_state = getattr(game_state, 'previous_state', None)
        if prev_state != 'pause_menu' and prev_state != 'game':
            if getattr(game_state, 'player', None) is None or prev_state == 'main_menu':
                return 'menu'
    player = getattr(game_state, 'player', None)
    if player is None and state not in ('game', 'pause_menu', 'inventory', 'shop'):
        return 'menu'
    if getattr(game_state, 'game_over', False):
        return 'ending'
    if getattr(game_state, 'battle_active', False):
        enemy = getattr(game_state, 'current_enemy', None)
        if enemy is not None and getattr(enemy, 'is_boss', False):
            return 'boss'
        return 'battle'
    active_menu = str(getattr(game_state, 'active_menu', '') or '')
    if state == 'shop' or active_menu in ('village', 'village_storage', 'npc_dialogue'):
        return 'village'
    region_id = 'main'
    try:
        import world_map
        region_id = world_map.get_active_region_id(game_state)
    except Exception:
        region_id = str(getattr(game_state, 'current_region', 'main') or 'main')
    if region_id in ('forest', 'volcano', 'tundra', 'highland', 'crypt'):
        return region_id
    # 新增地区复用气质相近的现有配乐场景
    alias = {'desert': 'volcano', 'ocean': 'tundra', 'sky': 'highland'}.get(region_id)
    if alias:
        return alias
    return 'tower'


class SceneBgmBackend:
    """内置配乐后端：按当前游戏场景自动切换并循环播放，支持暂停与手动切歌。"""

    def __init__(self, music_dir=None):
        self.music_dir = music_dir or PATHS.get('MUSIC', '')
        self.volume = 0.6
        self.scene = None
        self.track_key = None
        self.manual_key = None
        self.playing = False
        self.paused = False
        self.notice = ''
        self._active = False

    def _mixer_ready(self):
        return pygame is not None and pygame.mixer.get_init() is not None

    def set_active(self, active):
        active = bool(active)
        if self._active and not active:
            self.stop()
        self._active = active

    def set_volume(self, volume):
        self.volume = max(0.0, min(1.0, float(volume)))
        if self._active and self._mixer_ready():
            try:
                pygame.mixer.music.set_volume(self.volume)
            except Exception:
                pass

    def _track_path(self, key):
        info = SCENE_BGM_TRACKS.get(key)
        if not info:
            return ''
        return os.path.join(self.music_dir, info['file'])

    def track_exists(self, key):
        path = self._track_path(key)
        return bool(path) and os.path.exists(path)

    def play_key(self, key):
        info = SCENE_BGM_TRACKS.get(key)
        path = self._track_path(key)
        self.track_key = key
        if not info or not path or not os.path.exists(path):
            self.playing = False
            self.paused = False
            self.notice = '内置配乐文件缺失'
            return False
        if not self._mixer_ready():
            self.playing = False
            self.paused = False
            self.notice = '音频设备不可用'
            return False
        try:
            # 场景切换交叉淡入淡出: 旧曲先短暂淡出, 新曲淡入
            if self.playing and not self.paused:
                fadeout = getattr(pygame.mixer.music, 'fadeout', None)
                if callable(fadeout):
                    fadeout(180)
            pygame.mixer.music.load(path)
            pygame.mixer.music.set_volume(self.volume)
            pygame.mixer.music.play(-1, fade_ms=450)
            self.playing = True
            self.paused = False
            self.notice = ''
            return True
        except Exception as exc:
            self.playing = False
            self.paused = False
            self.notice = f'播放失败: {exc}'
            return False

    def update_scene(self, game_state=None):
        if not self._active:
            return
        scene = resolve_bgm_scene(game_state)
        if scene != self.scene:
            self.scene = scene
            self.manual_key = None
            self.play_key(scene)
        elif self.track_key is None and not self.paused:
            self.play_key(self.manual_key or scene)

    def toggle(self):
        if not self._mixer_ready():
            self.notice = '音频设备不可用'
            return False
        try:
            if self.paused:
                pygame.mixer.music.unpause()
                self.paused = False
                self.playing = True
                return True
            if self.playing and pygame.mixer.music.get_busy():
                pygame.mixer.music.pause()
                self.paused = True
                return True
        except Exception as exc:
            self.notice = f'播放控制失败: {exc}'
            return False
        key = self.manual_key or self.scene or 'menu'
        return self.play_key(key)

    def _step_track(self, step):
        keys = [k for k in SCENE_BGM_ORDER if self.track_exists(k)] or list(SCENE_BGM_ORDER)
        base = self.manual_key or self.scene or keys[0]
        idx = keys.index(base) if base in keys else 0
        key = keys[(idx + step) % len(keys)]
        self.manual_key = key
        return self.play_key(key)

    def next(self):
        return self._step_track(1)

    def prev(self):
        return self._step_track(-1)

    def stop(self):
        if self._mixer_ready():
            try:
                pygame.mixer.music.stop()
            except Exception:
                pass
        self.playing = False
        self.paused = False
        self.track_key = None
        self.manual_key = None

    def current_info(self):
        info = SCENE_BGM_TRACKS.get(self.track_key)
        if not info:
            return '', ''
        return info.get('title', ''), info.get('artist', '')


def _clamp_volume(value):
    try:
        return max(0.0, min(1.0, float(value) / 100.0))
    except (TypeError, ValueError):
        return 0.6


def choose_music_folder(initial_dir=''):
    """弹出系统文件夹选择框，返回选中的目录；取消或不可用时返回空字符串。"""
    try:
        import tkinter as tk
        from tkinter import filedialog
        root = tk.Tk()
        root.withdraw()
        try:
            root.attributes('-topmost', True)
        except Exception:
            pass
        kwargs = {'title': '选择音乐文件夹'}
        if initial_dir and os.path.isdir(initial_dir):
            kwargs['initialdir'] = initial_dir
        folder = filedialog.askdirectory(parent=root, **kwargs)
        try:
            root.destroy()
        except Exception:
            pass
        return folder or ''
    except Exception:
        return ''


def _read_track_info(path):
    """读取曲目名称与歌手：优先 mutagen 标签，缺失时回退为文件名。"""
    title = os.path.splitext(os.path.basename(path))[0]
    artist = ''
    try:
        from mutagen import File as MutagenFile
        audio = MutagenFile(path, easy=True)
        tags = getattr(audio, 'tags', None)
        if tags:
            title_tag = tags.get('title')
            artist_tag = tags.get('artist')
            if title_tag:
                title = str(title_tag[0])
            if artist_tag:
                artist = str(artist_tag[0])
    except Exception:
        pass
    return title, artist


class LocalMusicBackend:
    """本地音乐库后端：使用 pygame.mixer.music 播放，与音效通道互不干扰。"""

    def __init__(self):
        self.folder = ''
        self.playlist = []
        self.index = -1
        self.volume = 0.6
        self.playing = False
        self.paused = False
        self.notice = ''

    def _mixer_ready(self):
        return pygame is not None and pygame.mixer.get_init() is not None

    def set_folder(self, folder):
        new_folder = folder or ''
        if new_folder != self.folder:
            self.stop()
        self.folder = new_folder
        self.playlist = []
        self.index = -1
        if not self.folder or not os.path.isdir(self.folder):
            self.notice = '未选择音乐文件夹' if not self.folder else '音乐文件夹不存在'
            return
        tracks = []
        try:
            for root, dirs, names in os.walk(self.folder):
                dirs.sort()
                for name in sorted(names):
                    if name.lower().endswith(AUDIO_EXTS):
                        tracks.append(os.path.join(root, name))
                        if len(tracks) >= MAX_LOCAL_TRACKS:
                            break
                if len(tracks) >= MAX_LOCAL_TRACKS:
                    break
        except Exception as exc:
            self.notice = f'扫描音乐文件夹失败: {exc}'
            return
        self.playlist = tracks
        if tracks:
            self.notice = f'已加载 {len(tracks)} 首曲目'
        else:
            self.notice = '该文件夹中没有支持的音频文件'

    def set_volume(self, volume):
        self.volume = max(0.0, min(1.0, float(volume)))
        if self._mixer_ready():
            try:
                pygame.mixer.music.set_volume(self.volume)
            except Exception:
                pass

    def play_index(self, index):
        if not self.playlist:
            self.notice = '没有可播放的曲目'
            return False
        if not self._mixer_ready():
            self.notice = '音频设备不可用'
            return False
        self.index = index % len(self.playlist)
        path = self.playlist[self.index]
        if not os.path.exists(path):
            self.notice = '音乐文件不存在'
            return False
        try:
            pygame.mixer.music.load(path)
            pygame.mixer.music.set_volume(self.volume)
            pygame.mixer.music.play()
            self.playing = True
            self.paused = False
            self.notice = ''
            return True
        except Exception as exc:
            self.playing = False
            self.paused = False
            self.notice = f'播放失败: {exc}'
            return False

    def toggle(self):
        if not self.playlist:
            if self.folder:
                self.set_folder(self.folder)
            if not self.playlist:
                self.notice = '没有可播放的曲目'
                return False
        if not self._mixer_ready():
            self.notice = '音频设备不可用'
            return False
        try:
            if self.paused:
                pygame.mixer.music.unpause()
                self.paused = False
                self.playing = True
                return True
            if self.playing and pygame.mixer.music.get_busy():
                pygame.mixer.music.pause()
                self.paused = True
                return True
        except Exception as exc:
            self.notice = f'播放控制失败: {exc}'
            return False
        return self.play_index(self.index if self.index >= 0 else 0)

    def next(self):
        if not self.playlist:
            self.notice = '没有可播放的曲目'
            return False
        return self.play_index(self.index + 1)

    def prev(self):
        if not self.playlist:
            self.notice = '没有可播放的曲目'
            return False
        return self.play_index(self.index - 1)

    def stop(self):
        if self._mixer_ready():
            try:
                pygame.mixer.music.stop()
            except Exception:
                pass
        self.playing = False
        self.paused = False

    def tick(self):
        """曲目自然播放结束后自动切换到下一首。"""
        if not self.playing or self.paused:
            return
        if not self._mixer_ready():
            return
        try:
            if not pygame.mixer.music.get_busy():
                if len(self.playlist) > 1:
                    self.play_index(self.index + 1)
                else:
                    self.playing = False
        except Exception:
            pass

    def current_info(self):
        if 0 <= self.index < len(self.playlist):
            return _read_track_info(self.playlist[self.index])
        return '', ''


class ExternalMediaBackend:
    """外部播放器后端：通过 Windows SMTC 读取并控制网易云/QQ音乐客户端。"""

    POLL_INTERVAL = 1.0

    def __init__(self):
        self._api = None
        self._available = None
        self._error = ''
        self._thread = None
        self._loop = None
        self._manager = None
        self._stop_event = threading.Event()
        self._lock = threading.Lock()
        self._status = {
            'available': False,
            'has_session': False,
            'playing': False,
            'title': '',
            'artist': '',
            'app': '',
        }

    def _load_api(self):
        if self._api is not None:
            return self._api
        for module_path in ('winsdk.windows.media.control',
                            'winrt.windows.media.control'):
            try:
                module = __import__(module_path, fromlist=['GlobalSystemMediaTransportControlsSessionManager'])
                self._api = module.GlobalSystemMediaTransportControlsSessionManager
                return self._api
            except Exception:
                continue
        return None

    def start(self):
        if self._thread is not None and self._thread.is_alive():
            return
        self._stop_event.clear()
        with self._lock:
            self._available = None
            self._error = ''
        self._thread = threading.Thread(target=self._run, name='smtc-music', daemon=True)
        self._thread.start()

    def _run(self):
        api = self._load_api()
        if api is None:
            with self._lock:
                self._available = False
                self._error = '未安装 winsdk（或 winrt-Windows.Media.Control）'
                self._status = dict(self._status, available=False)
            return
        loop = asyncio.new_event_loop()
        self._loop = loop
        asyncio.set_event_loop(loop)
        try:
            self._manager = loop.run_until_complete(api.request_async())
            with self._lock:
                self._available = True
                self._error = ''
        except Exception as exc:
            with self._lock:
                self._available = False
                self._error = f'媒体会话不可用: {exc}'
            try:
                loop.close()
            except Exception:
                pass
            self._loop = None
            return
        try:
            loop.run_until_complete(self._worker())
        finally:
            self._manager = None
            self._loop = None
            try:
                loop.close()
            except Exception:
                pass

    async def _worker(self):
        # 事件循环保持运行，确保主线程通过 run_coroutine_threadsafe 下发的控制命令可立即执行
        while not self._stop_event.is_set():
            try:
                await self._poll_once()
            except Exception as exc:
                with self._lock:
                    self._error = str(exc)
            await asyncio.sleep(self.POLL_INTERVAL)

    async def _poll_once(self):
        session = self._manager.get_current_session() if self._manager else None
        if session is None:
            with self._lock:
                self._status = {
                    'available': True,
                    'has_session': False,
                    'playing': False,
                    'title': '',
                    'artist': '',
                    'app': '',
                }
            return
        props = await session.try_get_media_properties_async()
        playing = False
        try:
            info = session.get_playback_info()
            playback_status = getattr(info, 'playback_status', None)
            status_name = getattr(playback_status, 'name', None) or str(playback_status)
            playing = 'PLAYING' in str(status_name).upper()
        except Exception:
            playing = False
        with self._lock:
            self._status = {
                'available': True,
                'has_session': True,
                'playing': playing,
                'title': str(getattr(props, 'title', '') or ''),
                'artist': str(getattr(props, 'artist', '') or ''),
                'app': str(getattr(session, 'source_app_user_model_id', '') or ''),
            }

    def _run_coro(self, coro_factory):
        loop = self._loop
        if loop is None:
            return False
        try:
            future = asyncio.run_coroutine_threadsafe(coro_factory(), loop)
            return bool(future.result(timeout=1.5))
        except Exception:
            return False

    async def _invoke_session(self, sync_name, async_name):
        """兼容新旧 WinRT 投影：优先同步方法，缺失时调用异步版本。"""
        session = self._manager.get_current_session() if self._manager else None
        if session is None:
            return False
        sync_fn = getattr(session, sync_name, None)
        if callable(sync_fn):
            return bool(sync_fn())
        async_fn = getattr(session, async_name, None)
        if callable(async_fn):
            result = async_fn()
            if hasattr(result, '__await__'):
                result = await result
            return bool(result)
        return False

    async def _toggle_async(self):
        return await self._invoke_session('try_toggle_play_pause', 'try_toggle_play_pause_async')

    async def _next_async(self):
        return await self._invoke_session('try_skip_next', 'try_skip_next_async')

    async def _prev_async(self):
        return await self._invoke_session('try_skip_previous', 'try_skip_previous_async')

    def toggle(self):
        return self._run_coro(self._toggle_async)

    def next(self):
        return self._run_coro(self._next_async)

    def prev(self):
        return self._run_coro(self._prev_async)

    def stop(self):
        self._stop_event.set()
        thread = self._thread
        if thread is not None and thread.is_alive():
            thread.join(timeout=1.5)
        self._thread = None
        self._loop = None

    def get_status(self):
        with self._lock:
            status = dict(self._status)
            pending = self._available is None
            status['pending'] = pending
            status['available'] = bool(self._available) if not pending else True
            status['error'] = self._error
        return status


class MusicManager:
    """统一音乐管理器：按设置切换本地/外部后端，提供统一播放控制与状态。"""

    def __init__(self):
        self.bgm = SceneBgmBackend()
        self.local = LocalMusicBackend()
        self.external = ExternalMediaBackend()
        from netease_music import NeteaseBackend
        self.netease = NeteaseBackend()
        self._source = 'off'
        self._volume = 0.6
        self._folder = ''
        self._configured = False

    def configure(self, settings):
        settings = settings or {}
        source = settings.get('music_source', 'bgm')
        if source not in MUSIC_SOURCE_OPTIONS:
            source = 'bgm'
        volume = _clamp_volume(settings.get('music_volume', 60))
        folder = settings.get('music_folder') or PATHS.get('MUSIC', '')

        source_changed = (not self._configured) or (source != self._source)
        folder_changed = folder != self._folder
        self._volume = volume
        self._folder = folder

        if source != self._source:
            if self._source == 'bgm':
                self.bgm.set_active(False)
            elif self._source == 'local':
                self.local.stop()
            elif self._source == 'netease':
                self.netease.set_active(False)
            elif self._source == 'external':
                self.external.stop()
            self._source = source

        if source == 'bgm':
            self.bgm.set_active(True)
            self.bgm.set_volume(self._volume)
        elif source == 'local':
            self.bgm.set_active(False)
            if folder_changed or not self.local.folder:
                self.local.set_folder(folder)
            self.local.set_volume(self._volume)
        elif source == 'netease':
            self.bgm.set_active(False)
            self.netease.set_active(True)
            self.netease.set_volume(self._volume)
        elif source == 'external':
            self.bgm.set_active(False)
            self.external.start()
        else:
            self.bgm.set_active(False)
            self.local.stop()
            self.netease.set_active(False)

        self._configured = True
        return source_changed

    def toggle_play(self):
        if self._source == 'bgm':
            return self.bgm.toggle()
        if self._source == 'local':
            return self.local.toggle()
        if self._source == 'netease':
            return self.netease.toggle()
        if self._source == 'external':
            return self.external.toggle()
        return False

    def next_track(self):
        if self._source == 'bgm':
            return self.bgm.next()
        if self._source == 'local':
            return self.local.next()
        if self._source == 'netease':
            return self.netease.next()
        if self._source == 'external':
            return self.external.next()
        return False

    def prev_track(self):
        if self._source == 'bgm':
            return self.bgm.prev()
        if self._source == 'local':
            return self.local.prev()
        if self._source == 'netease':
            return self.netease.prev()
        if self._source == 'external':
            return self.external.prev()
        return False

    def start_netease_login(self):
        return self.netease.start_login()

    def cancel_netease_login(self):
        self.netease.cancel_login()

    def tick(self, game_state=None):
        if self._source == 'bgm':
            self.bgm.update_scene(game_state)
        elif self._source == 'local':
            self.local.tick()
        elif self._source == 'netease':
            self.netease.tick()

    def shutdown(self):
        self.bgm.set_active(False)
        self.local.stop()
        self.netease.shutdown()
        self.external.stop()
        self._source = 'off'
        self._configured = False

    def get_status(self):
        if self._source == 'bgm':
            title, artist = self.bgm.current_info()
            if self.bgm.playing:
                state = '播放中'
            elif self.bgm.paused:
                state = '已暂停'
            else:
                state = '未播放'
            return {
                'source': 'bgm',
                'available': True,
                'playing': self.bgm.playing,
                'paused': self.bgm.paused,
                'title': title,
                'artist': artist,
                'app': '',
                'state_text': state,
                'detail': self.bgm.notice or '随场景自动切换',
                'folder': self.bgm.music_dir,
                'track_count': len(SCENE_BGM_TRACKS),
            }
        if self._source == 'local':
            title, artist = self.local.current_info()
            if self.local.paused:
                state = '已暂停'
            elif self.local.playing:
                state = '播放中'
            else:
                state = '未播放'
            return {
                'source': 'local',
                'available': True,
                'playing': self.local.playing,
                'paused': self.local.paused,
                'title': title,
                'artist': artist,
                'app': '',
                'state_text': state,
                'detail': self.local.notice or f'{len(self.local.playlist)} 首曲目',
                'folder': self.local.folder,
                'track_count': len(self.local.playlist),
            }
        if self._source == 'netease':
            return self.netease.get_status()
        if self._source == 'external':
            ext = self.external.get_status()
            app_name = _friendly_app_name(ext.get('app', ''))
            if ext.get('pending'):
                state = '检测中'
                detail = '正在连接外部播放器(SMTC)…'
            elif not ext.get('available'):
                state = '不可用'
                detail = ext.get('error') or 'SMTC 媒体会话不可用'
            elif not ext.get('has_session'):
                state = '未检测到媒体'
                detail = '请先打开并登录网易云/QQ音乐客户端播放'
            else:
                state = '播放中' if ext.get('playing') else '已暂停'
                detail = app_name or '外部播放器'
            return {
                'source': 'external',
                'available': bool(ext.get('available')),
                'playing': bool(ext.get('playing')),
                'paused': bool(ext.get('has_session') and not ext.get('playing')),
                'title': ext.get('title', ''),
                'artist': ext.get('artist', ''),
                'app': app_name,
                'state_text': state,
                'detail': detail,
                'in_game_audio': False,
                'folder': '',
                'track_count': 0,
            }
        return {
            'source': 'off',
            'available': True,
            'playing': False,
            'paused': False,
            'title': '',
            'artist': '',
            'app': '',
            'state_text': '已关闭',
            'detail': '',
            'folder': '',
            'track_count': 0,
        }


def _friendly_app_name(app_id):
    lower = (app_id or '').lower()
    if 'cloudmusic' in lower or 'netease' in lower:
        return '网易云音乐'
    if 'qqmusic' in lower:
        return 'QQ音乐'
    return app_id or ''


_music_manager = None


def get_music_manager():
    global _music_manager
    if _music_manager is None:
        _music_manager = MusicManager()
    return _music_manager
