# netease_music.py — 网易云音乐扫码登录与游戏内播放后端（非官方接口，仅供本机个人使用）
import os
import json
import time
import threading

import requests

try:
    import pygame
except ImportError:  # 无头/服务端环境允许导入
    pygame = None

from settings import DATA_DIR

COOKIE_FILE = os.path.join(DATA_DIR, 'config', 'netease_cookie.json')
CACHE_DIR = os.path.join(DATA_DIR, 'music_cache', 'netease')
API_BASE = 'https://music.163.com'
HEADERS = {
    'User-Agent': ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
                   '(KHTML, like Gecko) Chrome/120.0 Safari/537.36'),
    'Referer': 'https://music.163.com/',
}


class NeteaseClient:
    """网易云音乐网页接口客户端：二维码登录、读取歌单、获取歌曲地址并缓存。"""

    def __init__(self):
        self.session = requests.Session()
        self.session.headers.update(HEADERS)
        # 通过 cookie jar 携带客户端标识，避免手动 Cookie 头覆盖登录凭据
        self.session.cookies.set('os', 'pc', domain='.music.163.com', path='/')
        self.session.cookies.set('appver', '2.9.7', domain='.music.163.com', path='/')
        self.user = {}
        self.playlist_name = ''
        self._load_cookie()

    def _load_cookie(self):
        try:
            if os.path.exists(COOKIE_FILE):
                with open(COOKIE_FILE, 'r', encoding='utf-8') as f:
                    cookies = json.load(f)
                if isinstance(cookies, dict):
                    for name, value in cookies.items():
                        self.session.cookies.set(name, value, domain='.music.163.com', path='/')
        except Exception:
            pass

    def _save_cookie(self):
        try:
            os.makedirs(os.path.dirname(COOKIE_FILE), exist_ok=True)
            with open(COOKIE_FILE, 'w', encoding='utf-8') as f:
                json.dump(self.session.cookies.get_dict(), f, ensure_ascii=False, indent=2)
        except Exception:
            pass

    def clear_cookie(self):
        try:
            if os.path.exists(COOKIE_FILE):
                os.remove(COOKIE_FILE)
        except Exception:
            pass
        self.session.cookies.clear()
        self.user = {}

    def _post(self, path, data=None, timeout=10):
        resp = self.session.post(API_BASE + path, data=data or {}, timeout=timeout)
        return resp.json()

    def qr_key(self):
        data = self._post('/api/login/qrcode/unikey', {'type': 1})
        return data.get('unikey')

    def qr_check(self, key):
        return self._post('/api/login/qrcode/client/login', {'key': key, 'type': 1})

    def account(self):
        data = self._post('/api/w/nuser/account/get')
        account = data.get('account') or {}
        profile = data.get('profile') or {}
        uid = account.get('id') or profile.get('userId')
        if uid:
            self.user = profile or {'userId': uid}
        else:
            self.user = {}
        return uid

    def fetch_my_tracks(self):
        uid = self.account()
        if not uid:
            return []
        data = self._post('/api/user/playlist', {'uid': uid, 'limit': 100, 'offset': 0})
        playlists = data.get('playlist') or []
        chosen = None
        for playlist in playlists:
            if playlist.get('id') and (playlist.get('trackCount') or 0) > 0:
                chosen = playlist
                break
        if chosen is None and playlists:
            chosen = playlists[0]
        if not chosen:
            return []
        self.playlist_name = str(chosen.get('name', '') or '')
        detail = self._post('/api/v6/playlist/detail',
                            {'id': chosen.get('id'), 'n': 1000, 's': 8})
        tracks = ((detail.get('playlist') or {}).get('tracks') or [])
        result = []
        for track in tracks:
            artists = '/'.join(
                a.get('name', '') for a in (track.get('ar') or track.get('artists') or [])
                if a.get('name'))
            result.append({
                'id': track.get('id'),
                'name': str(track.get('name', '') or ''),
                'artist': artists,
            })
        return result

    def get_song_url(self, song_id):
        data = self._post('/api/song/enhance/player/url/v1', {
            'ids': f'[{song_id}]',
            'level': 'standard',
            'encodeType': 'mp3',
        })
        items = data.get('data') or []
        if items and items[0].get('url'):
            return items[0]['url']
        data = self._post('/api/song/enhance/player/url', {'ids': f'[{song_id}]', 'br': 128000})
        items = data.get('data') or []
        if items and items[0].get('url'):
            return items[0]['url']
        return None

    def download_song(self, track):
        os.makedirs(CACHE_DIR, exist_ok=True)
        path = os.path.join(CACHE_DIR, f"{track.get('id')}.mp3")
        if os.path.exists(path) and os.path.getsize(path) > 1024:
            return path
        url = self.get_song_url(track.get('id'))
        if not url:
            return None
        resp = self.session.get(url, stream=True, timeout=20)
        resp.raise_for_status()
        tmp_path = path + '.part'
        with open(tmp_path, 'wb') as f:
            for chunk in resp.iter_content(64 * 1024):
                if chunk:
                    f.write(chunk)
        os.replace(tmp_path, path)
        return path


def _make_qr_surface(content, size=240):
    try:
        import qrcode
        from PIL import Image
        qr = qrcode.QRCode(border=2, box_size=10)
        qr.add_data(content)
        qr.make(fit=True)
        image = qr.make_image(fill_color='black', back_color='white').convert('RGB')
        image = image.resize((size, size), Image.NEAREST)
        if pygame is None:
            return None
        raw = image.tobytes()
        try:
            return pygame.image.fromstring(raw, (size, size), 'RGB')
        except Exception:
            return pygame.image.frombytes(raw, (size, size), 'RGB')
    except Exception:
        return None


class NeteaseBackend:
    """网易云音乐游戏内播放后端：扫码登录后加载歌单，下载缓存并用游戏内播放器播放。"""

    def __init__(self):
        self.client = NeteaseClient()
        self.volume = 0.6
        self.tracks = []
        self.index = -1
        self.playing = False
        self.paused = False
        self.notice = ''
        self.logged_in = False
        self.nickname = ''
        self.playlist_name = ''
        self.loading = False
        self._active = False
        self._account_checked = False
        self._login_active = False
        self._login_status = ''
        self._qr_surface = None
        self._login_stop = threading.Event()
        self._login_thread = None
        self._account_thread = None

    def _mixer_ready(self):
        return pygame is not None and pygame.mixer.get_init() is not None

    def set_active(self, active):
        active = bool(active)
        if self._active and not active:
            self.stop()
        self._active = active
        if active and not self._account_checked:
            self._start_account_load()

    def set_volume(self, volume):
        self.volume = max(0.0, min(1.0, float(volume)))
        if self._active and self._mixer_ready():
            try:
                pygame.mixer.music.set_volume(self.volume)
            except Exception:
                pass

    # ---------- 账号/歌单加载 ----------
    def _start_account_load(self):
        if self._account_thread is not None and self._account_thread.is_alive():
            return
        self._account_checked = True
        self.loading = True
        self._account_thread = threading.Thread(target=self._account_worker,
                                                name='netease-account', daemon=True)
        self._account_thread.start()

    def _account_worker(self):
        try:
            uid = self.client.account()
            if not uid:
                self.logged_in = False
                self.nickname = ''
                self.loading = False
                return
            profile = self.client.user or {}
            self.nickname = str(profile.get('nickname', '') or '')
            tracks = self.client.fetch_my_tracks()
            self.tracks = tracks
            self.index = 0 if tracks else -1
            self.playlist_name = self.client.playlist_name
            self.logged_in = True
            self.notice = ''
        except Exception as exc:
            self.logged_in = False
            self.notice = f'加载歌单失败: {exc}'
        finally:
            self.loading = False

    # ---------- 扫码登录 ----------
    @property
    def login_active(self):
        return self._login_active

    @property
    def login_status(self):
        return self._login_status

    @property
    def qr_surface(self):
        return self._qr_surface

    def start_login(self):
        if self._login_active:
            return True
        self._login_status = '正在获取二维码…'
        try:
            unikey = self.client.qr_key()
        except Exception as exc:
            self._login_status = f'获取二维码失败: {exc}'
            self.notice = self._login_status
            return False
        if not unikey:
            self._login_status = '获取二维码失败，请稍后重试'
            self.notice = self._login_status
            return False
        content = f'https://music.163.com/login?codekey={unikey}'
        self._qr_surface = _make_qr_surface(content)
        self._login_active = True
        self._login_status = '请使用网易云音乐 App 扫码登录'
        self._login_stop.clear()
        self._login_thread = threading.Thread(target=self._login_worker, args=(unikey,),
                                              name='netease-qr', daemon=True)
        self._login_thread.start()
        return True

    def _login_worker(self, unikey):
        try:
            while self._login_active and not self._login_stop.is_set():
                try:
                    data = self.client.qr_check(unikey)
                except Exception as exc:
                    self._login_status = f'登录状态查询失败: {exc}'
                    time.sleep(2)
                    continue
                code = data.get('code')
                if code == 800:
                    self._login_status = '二维码已过期，请关闭后重新点击登录'
                    self._login_active = False
                    break
                if code == 802:
                    self._login_status = '已扫码，请在手机上确认登录'
                elif code == 803:
                    self.client._save_cookie()
                    self._login_status = '登录成功，正在加载歌单…'
                    self._login_active = False
                    self._account_checked = False
                    self._start_account_load()
                    break
                elif code == 801:
                    if not self._login_status.startswith('请使用'):
                        self._login_status = '等待扫码…'
                if self._login_stop.wait(2.0):
                    break
        finally:
            if not self._login_active and self._login_status.startswith('登录成功'):
                pass

    def cancel_login(self):
        self._login_active = False
        self._login_stop.set()
        self._login_status = ''
        self._qr_surface = None

    # ---------- 播放控制 ----------
    def play_index(self, index):
        if not self.tracks:
            self.notice = '暂无可用歌单，请先登录网易云音乐'
            return False
        if not self._mixer_ready():
            self.notice = '音频设备不可用'
            return False
        self.index = index % len(self.tracks)
        track = self.tracks[self.index]
        self.notice = f"正在加载: {track.get('name', '')}"
        try:
            path = self.client.download_song(track)
        except Exception as exc:
            self.notice = f"下载歌曲失败: {exc}"
            return False
        if not path:
            self.notice = '该歌曲无法播放（可能为 VIP 或版权受限歌曲）'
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
        if not self.logged_in:
            if self.loading:
                self.notice = '正在加载网易云歌单，请稍候…'
            else:
                self.notice = '请先点击“网易云登录”扫码登录'
            return False
        if not self.tracks:
            self._account_checked = False
            self._start_account_load()
            self.notice = '正在加载歌单，请稍候再试'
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
        if not self.tracks:
            self.notice = '暂无可用歌单'
            return False
        return self.play_index(self.index + 1)

    def prev(self):
        if not self.tracks:
            self.notice = '暂无可用歌单'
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
        if not self.playing or self.paused:
            return
        if not self._mixer_ready():
            return
        try:
            if not pygame.mixer.music.get_busy():
                if len(self.tracks) > 1:
                    self.play_index(self.index + 1)
                else:
                    self.playing = False
        except Exception:
            pass

    def current_info(self):
        if 0 <= self.index < len(self.tracks):
            track = self.tracks[self.index]
            return track.get('name', ''), track.get('artist', '')
        return '', ''

    def shutdown(self):
        self.cancel_login()
        self.stop()

    def get_status(self):
        title, artist = self.current_info()
        if self.paused:
            state = '已暂停'
        elif self.playing:
            state = '播放中'
        else:
            state = '未播放'
        if self.loading:
            detail = '正在加载网易云歌单…'
        elif not self.logged_in:
            detail = '未登录，点击“网易云登录”扫码登录'
        else:
            playlist = self.playlist_name or '我的歌单'
            detail = f"{playlist} · {len(self.tracks)} 首"
        if self.notice:
            detail = self.notice
        return {
            'source': 'netease',
            'available': True,
            'playing': self.playing,
            'paused': self.paused,
            'title': title,
            'artist': artist,
            'app': '',
            'state_text': state,
            'detail': detail,
            'folder': '',
            'track_count': len(self.tracks),
            'logged_in': self.logged_in,
            'nickname': self.nickname,
            'login_active': self._login_active,
            'login_status': self._login_status,
            'in_game_audio': True,
        }
