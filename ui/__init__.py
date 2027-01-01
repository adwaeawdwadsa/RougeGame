# ui/__init__.py
import pygame
import os
import math
import datetime
from collections import OrderedDict
from settings import *
from utils import get_font, draw_health_bar, wrap_text, get_ui_scale
from resources import resource_manager
from character import CLASSES

ACH_CARD_H_FRAC = 0.155
ACH_CARD_SEP_Y = 12
ACH_CARD_SEP_X = 16
ACH_COLS = 2
ACH_VIEW_H_DEFAULT = 420

_image_cache = {}


def _scale_cover(image, target_w, target_h):
    """等比缩放并居中裁剪, 使背景铺满目标尺寸且不拉伸变形。"""
    target_w = max(1, int(target_w))
    target_h = max(1, int(target_h))
    iw, ih = image.get_size()
    if iw <= 0 or ih <= 0:
        return pygame.Surface((target_w, target_h))
    src_ratio = iw / ih
    dst_ratio = target_w / target_h
    if abs(src_ratio - dst_ratio) < 1e-4:
        return pygame.transform.smoothscale(image, (target_w, target_h))
    if src_ratio > dst_ratio:
        crop_w = max(1, int(round(ih * dst_ratio)))
        crop_rect = pygame.Rect((iw - crop_w) // 2, 0, crop_w, ih)
    else:
        crop_h = max(1, int(round(iw / dst_ratio)))
        crop_rect = pygame.Rect(0, (ih - crop_h) // 2, iw, crop_h)
    cropped = image.subsurface(crop_rect)
    return pygame.transform.smoothscale(cropped, (target_w, target_h))


def get_char_image(player):
    char_class = player.char_class.lower()
    if char_class in _image_cache:
        return _image_cache[char_class]

    class_image_map = {
        'warrior': '111_card_1.png',
        'mage': '198_card_1.png',
        'archer': '076_card_1.png',
        'priest': '106_card_1.png',
        'necromancer': '105_card_1.png',
        'assassin': '090_card_1.png',
    }
    class_filename = class_image_map.get(char_class, f'{char_class}.png')
    search_paths = [
        os.path.join(PATHS['CHARACTERS'], class_filename),
        os.path.join(PATHS['CHARACTERS'], 'frames', class_filename),
        os.path.join(PATHS['CHARACTERS'], char_class, class_filename),
        os.path.join(PATHS['CHARACTERS'], 'player', class_filename),
    ]

    for class_image_path in search_paths:
        if os.path.exists(class_image_path):
            try:
                img = pygame.image.load(class_image_path).convert_alpha()
                _image_cache[char_class] = img
                return img
            except:
                pass
    _image_cache[char_class] = None
    return None


def get_attribute_name(attr):
    # 统一走 items 的共享属性名映射, 避免各处本地映射漂移
    from items import EQUIP_STAT_DISPLAY_NAMES
    return EQUIP_STAT_DISPLAY_NAMES.get(attr, attr)


def get_class_image(char_class):
    char_class = char_class.lower()
    if char_class in _image_cache:
        return _image_cache[char_class]

    class_image_map = {
        'warrior': '111_card_1.png',
        'mage': '198_card_1.png',
        'archer': '076_card_1.png',
        'priest': '106_card_1.png',
        'necromancer': '105_card_1.png',
        'assassin': '090_card_1.png',
    }
    class_filename = class_image_map.get(char_class, f'{char_class}.png')
    search_paths = [
        os.path.join(PATHS['CHARACTERS'], class_filename),
        os.path.join(PATHS['CHARACTERS'], 'frames', class_filename),
        os.path.join(PATHS['CHARACTERS'], char_class, class_filename),
        os.path.join(PATHS['CHARACTERS'], 'player', class_filename),
    ]

    for class_image_path in search_paths:
        if os.path.exists(class_image_path):
            try:
                img = pygame.image.load(class_image_path).convert_alpha()
                _image_cache[char_class] = img
                return img
            except:
                pass
    _image_cache[char_class] = None
    return None


def get_npc_image(filename='063_card_0.png'):
    """加载并缓存 NPC 立绘素材。"""
    key = f'npc_{filename}'
    if key in _image_cache:
        return _image_cache[key]
    path = os.path.join(PATHS['CHARACTERS'], filename)
    if os.path.exists(path):
        try:
            img = pygame.image.load(path).convert_alpha()
            _image_cache[key] = img
            return img
        except Exception:
            pass
    _image_cache[key] = None
    return None


from .battle_ui import BattleUIMixin
from .menu_ui import MenuUIMixin
from .inventory_ui import InventoryUIMixin
from .progress_ui import ProgressUIMixin
from .game_ui import GameUIMixin
from .rune_ui import RuneUIMixin
from .map_ui import MapUIMixin
from .skill_ui import SkillUIMixin
from .village_ui import VillageUIMixin
from .multiplayer_ui import MultiplayerUIMixin
from .class_ui import ClassUIMixin
from .npc_ui import NpcUIMixin
from .story_ui import StoryUIMixin


class UIRenderer(BattleUIMixin, MenuUIMixin, InventoryUIMixin, ProgressUIMixin, GameUIMixin, RuneUIMixin, MapUIMixin, SkillUIMixin, VillageUIMixin, ClassUIMixin, NpcUIMixin, StoryUIMixin, MultiplayerUIMixin):
    """UI渲染器"""

    def __init__(self, screen):
        self.screen = screen
        self.width, self.height = screen.get_size()

        self.buttons = []
        # 面板淡入与按钮三态反馈状态
        self._fade_key = None
        self._fade_start = 0
        self._fade_duration = 120
        self._log_anim_key = None
        self._log_anim_start = 0
        self.mouse_pos = None
        self.pressed_action = None
        self.pressed_time = 0

        self.main_menu_bg = None
        # 优先使用无水印的高清战斗背景作为主菜单背景, 缺失时回退旧素材
        for bg_name in ('fightbg.png', 'parallax-mountain.png'):
            bg_path = os.path.join(PATHS['BACKGROUNDS'], bg_name)
            if os.path.exists(bg_path):
                try:
                    self.main_menu_bg = pygame.image.load(bg_path).convert()
                    break
                except Exception as e:
                    print(f"加载背景图失败: {e}")

        self.battle_bg = None
        battle_bg_path = os.path.join(PATHS['BACKGROUNDS'], 'fightbg.png')
        if os.path.exists(battle_bg_path):
            try:
                self.battle_bg = pygame.image.load(battle_bg_path).convert_alpha()
            except Exception as e:
                print(f"加载战斗背景图失败: {e}")

        self.explore_bg = None
        explore_bg_path = os.path.join(PATHS['BACKGROUNDS'], '探索背景.jpg')
        if os.path.exists(explore_bg_path):
            try:
                self.explore_bg = pygame.image.load(explore_bg_path).convert()
            except Exception as e:
                print(f"加载探索背景图失败: {e}")

        # 各地区主题背景（主塔 + 5 个刷怪地区 + 村庄据点），缺失时回退旧背景
        self.region_bgs = {}
        self.region_bg_scaled = {}
        self._load_region_backgrounds()

        self.button_bg = None
        button_path = os.path.join(PATHS['IMAGES'], 'ui', 'button.png')
        if os.path.exists(button_path):
            try:
                self.button_bg = pygame.image.load(button_path).convert_alpha()
            except Exception as e:
                print(f"加载按钮图失败: {e}")

        # 主菜单棕金按钮（normal / hover / press 三态贴图，缺失时回退 shadcn 按钮）
        self.btn_gold_rect = {}
        for state_key, file_name in (('normal', 'btn_gold_rect_normal.png'),
                                     ('hover', 'btn_gold_rect_hover.png'),
                                     ('press', 'btn_gold_rect_press.png')):
            gold_rect_path = os.path.join(PATHS['IMAGES'], 'ui', file_name)
            if os.path.exists(gold_rect_path):
                try:
                    self.btn_gold_rect[state_key] = pygame.image.load(gold_rect_path).convert_alpha()
                except Exception as e:
                    print(f"加载主菜单按钮图失败: {e}")

        # 主菜单选项左侧图标（纯图形素材，缺失时该选项不显示图标）
        self.menu_icons = {}
        for icon_key, file_name in (('start', 'menu_start.png'),
                                    ('endless', 'icon_endless.png'),
                                    ('daily', 'menu_challenge.png'),
                                    ('weekly', 'menu_challenge.png'),
                                    ('chaos', 'menu_chaos.png'),
                                    ('boss_rush', 'menu_boss_rush.png'),
                                    ('multiplayer', 'menu_multiplayer.png'),
                                    ('tutorial', 'menu_tutorial.png'),
                                    ('settings', 'icon_settings.png'),
                                    ('quit', 'menu_endless.png')):
            icon_path = os.path.join(PATHS['IMAGES'], 'ui', 'icons', file_name)
            if os.path.exists(icon_path):
                try:
                    self.menu_icons[icon_key] = pygame.image.load(icon_path).convert_alpha()
                except Exception as e:
                    print(f"加载主菜单图标失败: {e}")

        # 村庄据点设施卡片图标（022 圆形功能图标，缺失时回退主题色圆点）
        self.village_icons = {}
        for icon_key, file_name in (('inn', 'icon_inn.png'),
                                    ('bounty', 'icon_bounty.png'),
                                    ('storage', 'icon_storage.png'),
                                    ('shop', 'icon_shop.png'),
                                    ('forge', 'icon_forge.png'),
                                    ('runeforge', 'icon_runeforge.png')):
            icon_path = os.path.join(PATHS['IMAGES'], 'ui', 'icons', file_name)
            if os.path.exists(icon_path):
                try:
                    self.village_icons[icon_key] = pygame.image.load(icon_path).convert_alpha()
                except Exception as e:
                    print(f"加载村庄设施图标失败: {e}")

        # 探索模式底部入口小图标（022 圆形功能图标，缺失时仅显示文字）
        self.explore_icons = {}
        for icon_key, file_name in (('explore', 'icon_explore.png'),
                                    ('shop', 'icon_shop.png'),
                                    ('help', 'icon_help.png'),
                                    ('inventory', 'icon_storage.png'),
                                    ('equipment', 'icon_equip.png'),
                                    ('talent', 'icon_talent.png'),
                                    ('skills', 'icon_skill.png'),
                                    ('class_advance', 'icon_advance.png'),
                                    ('village', 'icon_village.png'),
                                    ('status', 'icon_status.png'),
                                    ('crafting', 'icon_forge.png'),
                                    ('runes', 'icon_runes.png'),
                                    ('map', 'icon_map.png'),
                                    ('bestiary', 'icon_bestiary.png'),
                                    ('save', 'icon_save.png'),
                                    ('load', 'icon_load.png'),
                                    ('achievement', 'icon_achievement.png'),
                                    ('rebirth', 'icon_rebirth.png'),
                                    ('again', 'icon_explore.png'),
                                    ('defend', 'icon_defend.png'),
                                    # 以下仅用于遗留界面的标题图标，不进入探索底栏
                                    ('story', 'icon_story.png'),
                                    ('players', 'icon_players.png'),
                                    ('relic', 'icon_relic.png'),
                                    ('ending', 'icon_ending.png'),
                                    ('pause', 'icon_pause.png'),
                                    ('event', 'icon_event.png'),
                                    ('event_result', 'icon_event_result.png'),
                                    ('npc', 'icon_npc.png'),
                                    ('auction', 'icon_auction.png'),
                                    ('blackmarket', 'icon_blackmarket.png'),
                                    ('gameover', 'icon_gameover.png')):
            icon_path = os.path.join(PATHS['IMAGES'], 'ui', 'icons', file_name)
            if os.path.exists(icon_path):
                try:
                    self.explore_icons[icon_key] = pygame.image.load(icon_path).convert_alpha()
                except Exception as e:
                    print(f"加载探索入口图标失败: {e}")

        self.gold_icon = None
        gold_path = os.path.join(PATHS['IMAGES'], 'items', 'Money (2).png')
        if os.path.exists(gold_path):
            try:
                self.gold_icon = pygame.image.load(gold_path).convert_alpha()
            except Exception as e:
                print(f"加载金币图失败: {e}")

        self.equip_bg = None
        equip_bg_path = os.path.join(PATHS['IMAGES'], 'ui', '00032.BMP')
        if os.path.exists(equip_bg_path):
            try:
                self.equip_bg = pygame.image.load(equip_bg_path).convert_alpha()
            except Exception as e:
                print(f"加载装备界面背景图失败: {e}")

        self.equip_slot_bg = None
        equip_slot_path = os.path.join(PATHS['IMAGES'], 'ui', '00542.BMP')
        if os.path.exists(equip_slot_path):
            try:
                self.equip_slot_bg = pygame.image.load(equip_slot_path)
            except Exception as e:
                print(f"加载装备格子背景图失败: {e}")

        self.equip_close_btn = None
        equip_close_path = os.path.join(PATHS['IMAGES'], 'ui', '00814.BMP')
        if os.path.exists(equip_close_path):
            try:
                self.equip_close_btn = pygame.image.load(equip_close_path).convert_alpha()
            except Exception as e:
                print(f"加载状态界面关闭按钮图失败: {e}")

        self.equip_border = None
        equip_border_path = os.path.join(PATHS['IMAGES'], 'ui', '00483.BMP')
        if os.path.exists(equip_border_path):
            try:
                self.equip_border = pygame.image.load(equip_border_path)
            except Exception as e:
                print(f"加载装备界面边框图失败: {e}")

        self.status_bg_clean = None
        status_bg_path = os.path.join(PATHS['IMAGES'], 'ui', 'status_bg_clean.png')
        if os.path.exists(status_bg_path):
            try:
                self.status_bg_clean = pygame.image.load(status_bg_path).convert_alpha()
            except Exception as e:
                print(f"加载属性面板背景图失败: {e}")

        self.attr_bg = None
        attr_bg_path = os.path.join(PATHS['IMAGES'], 'ui', '01613.BMP')
        if os.path.exists(attr_bg_path):
            try:
                self.attr_bg = pygame.image.load(attr_bg_path).convert_alpha()
            except Exception as e:
                print(f"加载属性文本框背景图失败: {e}")

        self.status_equip_bg = None
        status_equip_bg_path = os.path.join(PATHS['IMAGES'], 'ui', '03182.BMP')
        if os.path.exists(status_equip_bg_path):
            try:
                self.status_equip_bg = pygame.image.load(status_equip_bg_path).convert_alpha()
            except Exception as e:
                print(f"加载装备属性文本框背景图失败: {e}")

        self.pause_bg = None
        pause_bg_path = os.path.join(PATHS['IMAGES'], 'ui', '00032.BMP')
        if os.path.exists(pause_bg_path):
            try:
                self.pause_bg = pygame.image.load(pause_bg_path).convert_alpha()
            except Exception as e:
                print(f"加载暂停菜单背景图失败: {e}")

        self.status_panel_frame = None
        frame_path = os.path.join(PATHS['IMAGES'], 'ui', '00500.png')
        if os.path.exists(frame_path):
            try:
                self.status_panel_frame = pygame.image.load(frame_path).convert_alpha()
            except Exception as e:
                print(f"加载状态面板边框图失败: {e}")

        self.inv_filter_bg = None
        inv_filter_path = os.path.join(PATHS['IMAGES'], 'ui', '03181.BMP')
        if os.path.exists(inv_filter_path):
            try:
                self.inv_filter_bg = pygame.image.load(inv_filter_path)
            except Exception as e:
                print(f"加载背包筛选按钮图失败: {e}")

        # 与装备槽位共用同一张格子纹理, 避免重复加载
        self.inv_slot_bg = self.equip_slot_bg

        self.inv_detail_bg = None
        inv_detail_path = os.path.join(PATHS['IMAGES'], 'ui', '03182.BMP')
        if os.path.exists(inv_detail_path):
            try:
                self.inv_detail_bg = pygame.image.load(inv_detail_path)
            except Exception as e:
                print(f"加载背包详情面板图失败: {e}")

        self.inv_btn_left = None
        inv_btn_left_path = os.path.join(PATHS['IMAGES'], 'ui', '03192.BMP')
        if os.path.exists(inv_btn_left_path):
            try:
                self.inv_btn_left = pygame.image.load(inv_btn_left_path).convert_alpha()
            except Exception as e:
                print(f"加载背包左侧按钮图失败: {e}")

        self.inv_btn_right = None
        inv_btn_right_path = os.path.join(PATHS['IMAGES'], 'ui', '03193.BMP')
        if os.path.exists(inv_btn_right_path):
            try:
                self.inv_btn_right = pygame.image.load(inv_btn_right_path).convert_alpha()
            except Exception as e:
                print(f"加载背包右侧按钮图失败: {e}")

        self.gameover_panel_bg = None
        gameover_panel_path = os.path.join(PATHS['IMAGES'], 'ui', '00235.BMP')
        if os.path.exists(gameover_panel_path):
            try:
                self.gameover_panel_bg = pygame.image.load(gameover_panel_path)
            except Exception as e:
                print(f"加载游戏结束面板图失败: {e}")

        self.gameover_btn_bg = None
        gameover_btn_path = os.path.join(PATHS['IMAGES'], 'ui', '03192.BMP')
        if os.path.exists(gameover_btn_path):
            try:
                self.gameover_btn_bg = pygame.image.load(gameover_btn_path)
            except Exception as e:
                print(f"加载游戏结束按钮图失败: {e}")

        self.class_btn_bg = None
        class_btn_path = os.path.join(PATHS['IMAGES'], 'ui', '00814.BMP')
        if os.path.exists(class_btn_path):
            try:
                self.class_btn_bg = pygame.image.load(class_btn_path).convert_alpha()
            except Exception as e:
                print(f"加载职业选择按钮图失败: {e}")

        self.class_card_bg = None
        class_card_path = os.path.join(PATHS['IMAGES'], 'ui', '00380.BMP')
        if os.path.exists(class_card_path):
            try:
                self.class_card_bg = pygame.image.load(class_card_path).convert_alpha()
            except Exception as e:
                print(f"加载职业卡片背景图失败: {e}")

        self.class_attr_bg = None
        class_attr_path = os.path.join(PATHS['IMAGES'], 'ui', '03182.BMP')
        if os.path.exists(class_attr_path):
            try:
                self.class_attr_bg = pygame.image.load(class_attr_path).convert_alpha()
            except Exception as e:
                print(f"加载职业属性背景图失败: {e}")

        self.resize(self.width, self.height)

    def resize(self, width, height):
        """重新计算布局"""
        self.width = width
        self.height = height
        self.buttons = []

        self.top_bar_height = int(self.height * UI_RATIOS['TOP_BAR_HEIGHT'])
        self.battle_top = int(self.height * UI_RATIOS['BATTLE_AREA_TOP'])
        self.battle_bottom = int(self.height * UI_RATIOS['BATTLE_AREA_BOTTOM'])
        self.log_height = int(self.height * UI_RATIOS['LOG_AREA_HEIGHT'])
        self.action_height = int(self.height * UI_RATIOS['ACTION_BAR_HEIGHT'])

        self.battle_area_height = self.battle_bottom - self.battle_top
        self.log_top = self.battle_bottom
        self.action_top = self.height - self.action_height

        self.overlay = pygame.Surface((self.width, self.height))
        self.log_bg = pygame.Surface((self.width, self.log_height - 5))
        self.action_bar_bg = pygame.Surface((self.width, self.action_height - 5))

        self.toast_queue = []
        self.TOAST_DURATION = 3600

        if self.main_menu_bg:
            self.main_menu_bg_scaled = _scale_cover(self.main_menu_bg, self.width, self.height)

        if self.battle_bg:
            self.battle_bg_scaled = _scale_cover(self.battle_bg, self.width, self.height)

        if self.explore_bg:
            self.explore_bg_scaled = _scale_cover(self.explore_bg, self.width, self.height)

    def _load_region_backgrounds(self):
        """加载各地区主题背景（assets/images/backgrounds/region_*.png）。"""
        try:
            from world_map import REGIONS, VILLAGE_BACKGROUND
            bg_map = {rid: info.get('background') for rid, info in REGIONS.items() if info.get('background')}
            if VILLAGE_BACKGROUND:
                bg_map['village'] = VILLAGE_BACKGROUND
        except Exception:
            bg_map = {}
        for key, filename in bg_map.items():
            path = os.path.join(PATHS['BACKGROUNDS'], filename)
            if not os.path.exists(path):
                continue
            try:
                self.region_bgs[key] = pygame.image.load(path).convert()
            except Exception as e:
                print(f"加载地区背景图失败({filename}): {e}")

    def _get_region_bg_surface(self, key):
        """按当前窗口尺寸缩放并缓存地区背景，缺失时返回 None。"""
        surf = getattr(self, 'region_bgs', {}).get(key)
        if not surf:
            return None
        cache = getattr(self, 'region_bg_scaled', None)
        if cache is None:
            cache = {}
            self.region_bg_scaled = cache
        size = (self.width, self.height)
        cached = cache.get(key)
        if cached is not None and cached.get_size() == size:
            return cached
        scaled = _scale_cover(surf, self.width, self.height)
        cache[key] = scaled
        return scaled

    def _get_active_region_bg(self, game_state):
        """根据当前地区/村庄界面选择主题背景，未命中返回 None。"""
        if not game_state or game_state.state != 'game':
            return None
        if getattr(game_state, 'active_menu', None) == 'village':
            surf = self._get_region_bg_surface('village')
            if surf is not None:
                return surf
        try:
            from world_map import get_active_region_id
            rid = get_active_region_id(game_state)
        except Exception:
            rid = 'main'
        return self._get_region_bg_surface(rid)

    def draw_background(self, game_state=None):
        """绘制背景：游戏内按当前地区使用主题背景，其余回退原有背景。"""
        region_bg = self._get_active_region_bg(game_state) if game_state else None
        if region_bg is not None:
            self.screen.blit(region_bg, (0, 0))
        elif game_state and game_state.battle_active and self.battle_bg and hasattr(self, 'battle_bg_scaled'):
            self.screen.blit(self.battle_bg_scaled, (0, 0))
        elif game_state and game_state.state == 'game' and not game_state.battle_active and self.explore_bg and hasattr(self, 'explore_bg_scaled'):
            self.screen.blit(self.explore_bg_scaled, (0, 0))
        else:
            self.screen.fill(COLORS['BG_COLOR'])

        pygame.draw.line(self.screen, COLORS['DARK_GRAY'],
                        (0, self.top_bar_height), (self.width, self.top_bar_height), 2)
        pygame.draw.line(self.screen, COLORS['DARK_GRAY'],
                        (0, self.log_top), (self.width, self.log_top), 2)
        pygame.draw.line(self.screen, COLORS['DARK_GRAY'],
                        (0, self.action_top), (self.width, self.action_top), 2)

    def draw_fps(self, fps):
        font = get_font('SMALL')
        fps_text = font.render(f"FPS: {int(fps)}", True, COLORS['WHITE'])
        self.screen.blit(fps_text, (self.width - int(self.width * 0.08), int(self.height * 0.01)))

    def push_toast(self, title, subtitle='', color=None):
        """屏幕右上角弹出成就/存档通知。"""
        if color is None:
            color = COLORS['GOLD']
        self.toast_queue.append({
            'title': title,
            'subtitle': subtitle,
            'color': color,
            'remain_ms': self.TOAST_DURATION,
        })
        if len(self.toast_queue) > 3:
            self.toast_queue.pop(0)

    def draw_multiplayer_reconnect_overlay(self, game_state):
        """断线自动重连时绘制全屏遮罩与倒计时提示。"""
        if not getattr(game_state, 'mp_reconnecting', False):
            return
        veil = pygame.Surface((self.width, self.height), pygame.SRCALPHA)
        veil.fill((0, 0, 0, 170))
        self.screen.blit(veil, (0, 0))
        panel_w = max(320, int(self.width * 0.42))
        panel_h = max(150, int(self.height * 0.26))
        panel = pygame.Rect((self.width - panel_w) // 2, (self.height - panel_h) // 2,
                            panel_w, panel_h)
        bg = pygame.Surface(panel.size, pygame.SRCALPHA)
        bg.fill((20, 26, 46, 240))
        self.screen.blit(bg, panel.topleft)
        pygame.draw.rect(self.screen, COLORS['GOLD'], panel, 2, border_radius=10)

        title_font = get_font('TITLE')
        med_font = get_font('MEDIUM')
        small_font = get_font('SMALL')
        title = title_font.render("连接已断开", True, COLORS['RED'])
        self.screen.blit(title, title.get_rect(center=(panel.centerx, panel.y + int(panel_h * 0.26))))

        remaining = float(getattr(game_state, 'mp_reconnect_remaining', 0.0) or 0.0)
        attempt = int(getattr(game_state, 'mp_reconnect_attempt', 0) or 0)
        line1 = med_font.render(
            f"正在重新连接服务器… 剩余 {int(remaining + 0.999)} 秒", True, COLORS['WHITE'])
        self.screen.blit(line1, line1.get_rect(center=(panel.centerx, panel.y + int(panel_h * 0.52))))
        line2 = small_font.render(
            f"第 {max(1, attempt)} 次尝试，重连期间已锁定操作", True, COLORS['LIGHT_GRAY'])
        self.screen.blit(line2, line2.get_rect(center=(panel.centerx, panel.y + int(panel_h * 0.72))))

    def draw_global_toasts(self, delta_time_ms):
        """在每帧末尾渲染右上角通知。"""
        if not self.toast_queue:
            return
        small = get_font('SMALL')
        med = get_font('MEDIUM')
        width = int(self.width * 0.26)
        row_h = int(self.height * 0.075)
        margin = int(self.width * 0.012)
        top = int(self.height * 0.08)
        right = self.width - margin
        self.toast_queue = [t for t in self.toast_queue if (t['remain_ms'] - delta_time_ms) > 0]
        for t in self.toast_queue:
            t['remain_ms'] -= delta_time_ms
        for idx, toast in enumerate(self.toast_queue):
            y = top + idx * (row_h + 6)
            color = toast['color']
            alpha = 255
            remain = toast['remain_ms']
            if remain < 600:
                alpha = max(20, int(255 * remain / 600))
            surf = pygame.Surface((width, row_h), pygame.SRCALPHA)
            surf.fill((30, 28, 55, int(235 * alpha / 255)))
            pygame.draw.rect(surf, (color[0], color[1], color[2], alpha),
                             (0, 0, width, row_h), 2)
            self.screen.blit(surf, (right - width, y))

            def _blit_alpha(surface, x, y):
                if alpha >= 255:
                    self.screen.blit(surface, (x, y))
                    return
                tmp = pygame.Surface(surface.get_size(), pygame.SRCALPHA)
                tmp.fill((255, 255, 255, 0))
                tmp.blit(surface, (0, 0))
                tmp.set_alpha(alpha)
                self.screen.blit(tmp, (x, y))

            title_text = med.render(f"★ {toast['title']}", True, color)
            _blit_alpha(title_text, right - width + 10, y + 4)
            if toast.get('subtitle'):
                sub = small.render(toast['subtitle'], True, COLORS['LIGHT_GRAY'])
                _blit_alpha(sub, right - width + 10, y + 4 + title_text.get_height() + 2)

    def draw_close_button(self, action, label="关闭 [ESC]", font_key='SMALL'):
        """右下角统一关闭按钮: 尺寸随字体缩放, 避免文字溢出或压住底部提示行。"""
        scale = get_ui_scale()
        font = get_font(font_key)
        text_surf = font.render(label, True, (255, 150, 150))
        btn_w = max(int(100 * scale), text_surf.get_width() + int(24 * scale))
        btn_h = max(int(32 * scale), text_surf.get_height() + int(10 * scale))
        margin_x = int(20 * scale)
        margin_bottom = int(12 * scale)
        btn_x = self.width - btn_w - margin_x
        btn_y = self.height - btn_h - margin_bottom
        rect = pygame.Rect(btn_x, btn_y, btn_w, btn_h)
        from . import theme
        theme.draw_button(self.screen, rect, label, font, variant='destructive',
                          hover=rect.collidepoint(pygame.mouse.get_pos()),
                          radius_px=theme.RADIUS_MD)
        self.buttons.append({'action': action, 'rect': rect})
        return rect

    def get_footer_top(self, font_key='SMALL'):
        """底部提示行/关闭按钮区域的上边界 y, 供全屏界面预留底部空间。"""
        scale = get_ui_scale()
        font = get_font(font_key)
        btn_h = max(int(32 * scale), font.get_height() + int(10 * scale))
        return self.height - int(12 * scale) - btn_h

    def blit_contained(self, image, rect, smooth=True):
        """保持比例把图片完整绘制到 rect 内并居中, 返回实际绘制矩形。"""
        if image is None:
            return None
        iw, ih = image.get_size()
        if iw <= 0 or ih <= 0 or rect.width <= 0 or rect.height <= 0:
            return None
        factor = min(rect.width / iw, rect.height / ih)
        tw = max(1, int(round(iw * factor)))
        th = max(1, int(round(ih * factor)))
        if (tw, th) != (iw, ih):
            if smooth and hasattr(pygame.transform, 'smoothscale'):
                image = pygame.transform.smoothscale(image, (tw, th))
            else:
                image = pygame.transform.scale(image, (tw, th))
        dest = image.get_rect(center=rect.center)
        self.screen.blit(image, dest)
        return dest

    def draw_footer_hint(self, text, color=None, font_key='SMALL', reserve_right=True):
        """底部居中提示行, 与右下角关闭按钮同一基线区域; 自动避让/缩放/截断避免重叠。"""
        scale = get_ui_scale()
        font = get_font(font_key)
        if color is None:
            from . import theme
            color = theme.MUTED_FG
        side_margin = int(20 * scale)
        close_w = 0
        gap = 0
        if reserve_right:
            close_w = max(int(100 * scale), font.size("关闭 [ESC]")[0] + int(24 * scale))
            gap = int(10 * scale)
        safe_left = side_margin
        safe_right = self.width - side_margin - close_w - gap
        max_w = max(int(60 * scale), safe_right - safe_left)
        surf = font.render(text, True, color)
        if surf.get_width() > max_w:
            tiny = get_font('TINY')
            if tiny.size(text)[0] <= max_w:
                font = tiny
                surf = font.render(text, True, color)
            else:
                trunc = text
                while trunc and font.size(trunc + '…')[0] > max_w:
                    trunc = trunc[:-1]
                surf = font.render((trunc + '…') if trunc else '…', True, color)
        margin_bottom = int(12 * scale)
        rect = surf.get_rect(center=((safe_left + safe_right) // 2,
                                     self.height - margin_bottom - font.get_height() // 2))
        self.screen.blit(surf, rect)
        self.footer_hint_rect = rect
        return rect

    def draw_chat_overlay(self, game_state):
        """联机聊天框: 左上角显示最近聊天记录, 输入时显示输入行。"""
        players = getattr(game_state, 'players', None) or {}
        if len(players) <= 1:
            return
        all_messages = getattr(game_state, 'chat_messages', None) or []
        messages = [m for m in all_messages if isinstance(m, dict)][-4:]
        input_active = bool(getattr(game_state, 'chat_input_active', False))
        input_text = getattr(game_state, 'chat_input_text', '') or ''
        scale = get_ui_scale()
        font = get_font('SMALL')
        line_h = font.get_height() + int(4 * scale)
        pad = int(8 * scale)
        box_w = min(int(self.width * 0.36), int(430 * scale))
        extra_line = 1 if (input_active or not messages) else 0
        box_h = pad * 2 + line_h * max(1, len(messages) + extra_line)
        box_x = int(8 * scale)
        box_y = int(self.height * 0.13)
        from . import theme
        bg = pygame.Surface((box_w, box_h), pygame.SRCALPHA)
        bg.fill((*theme.CARD, 190))
        self.screen.blit(bg, (box_x, box_y))
        pygame.draw.rect(self.screen, theme.BORDER_STRONG, (box_x, box_y, box_w, box_h), 1,
                         border_radius=theme.radius(theme.RADIUS_SM))

        local_id = getattr(game_state, 'local_player_id', None)
        if not local_id and game_state.player is not None:
            local_id = getattr(game_state.player, 'actor_id', 'player')
        y = box_y + pad
        for msg in messages:
            sender = msg.get('sender', '')
            name = msg.get('name', '玩家')
            text = str(msg.get('text', ''))
            prefix = f"{name}: "
            prefix_color = (255, 215, 120) if sender == local_id else (140, 200, 255)
            p_surf = font.render(prefix, True, prefix_color)
            max_text_w = max(10, box_w - pad * 2 - p_surf.get_width())
            t_surf = font.render(text, True, (235, 235, 240))
            if t_surf.get_width() > max_text_w:
                short = text
                while short and font.size(short + "…")[0] > max_text_w:
                    short = short[:-1]
                t_surf = font.render((short + "…") if short else "…", True, (235, 235, 240))
            self.screen.blit(p_surf, (box_x + pad, y))
            self.screen.blit(t_surf, (box_x + pad + p_surf.get_width(), y))
            y += line_h

        if input_active:
            prompt_surf = font.render("聊天: ", True, (140, 255, 160))
            cursor = "|" if (pygame.time.get_ticks() // 500) % 2 == 0 else " "
            ime_text = str(getattr(game_state, 'chat_ime_text', '') or '')
            shown = input_text + ime_text + cursor
            max_w = max(10, box_w - pad * 2 - prompt_surf.get_width())
            t_surf = font.render(shown, True, COLORS['WHITE'])
            while t_surf.get_width() > max_w and len(shown) > 1:
                shown = shown[1:]
                t_surf = font.render(shown, True, COLORS['WHITE'])
            self.screen.blit(prompt_surf, (box_x + pad, y))
            self.screen.blit(t_surf, (box_x + pad + prompt_surf.get_width(), y))
            self.chat_input_rect = pygame.Rect(box_x + pad, y, max(40, box_w - pad * 2), line_h)
        else:
            self.chat_input_rect = None
            if not messages:
                open_hint = "[T] 聊天" if getattr(game_state, 'battle_active', False) else "[Enter/T] 聊天"
                hint_surf = font.render(open_hint, True, (170, 180, 200))
                self.screen.blit(hint_surf, (box_x + pad, y))

    def render(self, game_state, delta_time=0, fps=0):
        """完整渲染一帧"""
        self.buttons = []
        self.footer_hint_rect = None
        # 屏幕/菜单切换时启动淡入过渡(由 draw_fade_overlay 绘制), 时长受文字速度设置影响
        speed_mode = getattr(game_state, 'settings', {}).get('text_speed', 'normal')
        speed_factor = {'slow': 1.6, 'normal': 1.0, 'fast': 0.5}.get(speed_mode, 1.0)
        self._fade_duration = max(40, int(120 * speed_factor))
        if getattr(game_state, 'settings', {}).get('reduce_flash', False):
            self._fade_key = None
        else:
            fade_key = (game_state.state, game_state.active_menu)
            if fade_key != self._fade_key:
                self._fade_key = fade_key
                self._fade_start = pygame.time.get_ticks()
        if game_state.state == 'main_menu':
            self.draw_main_menu(game_state.main_menu_selection, game_state)
            return

        if game_state.state == 'tutorial':
            self.draw_tutorial(game_state)
            return

        if game_state.state == 'help':
            self.draw_help(game_state)
            return

        if game_state.state == 'settings':
            self.draw_settings(game_state)
            return

        if game_state.state == 'class_select':
            self.draw_class_select(game_state.selected_class, game_state)
            return

        if game_state.state == 'multiplayer_menu':
            self.draw_multiplayer_menu(game_state)
            return

        if game_state.state == 'multiplayer_join':
            self.draw_multiplayer_join(game_state)
            return

        if game_state.state == 'multiplayer_lobby':
            self.draw_multiplayer_lobby(game_state)
            return

        if game_state.state == 'ending':
            self.draw_ending(game_state)
            return

        if game_state.state == 'pause_menu':
            self.draw_background(game_state)
            self.draw_pause_menu(game_state)
            return

        if game_state.active_menu == 'equipment':
            self.draw_background(game_state)
            self.draw_equipment_screen(game_state)
            return

        if game_state.active_menu == 'talent':
            self.draw_background(game_state)
            self.draw_talent_screen(game_state)
            return

        if game_state.active_menu == 'skill_manage':
            self.draw_background(game_state)
            self.draw_skill_manage_screen(game_state)
            return

        if game_state.active_menu == 'class_advance':
            self.draw_background(game_state)
            self.draw_class_advance_screen(game_state)
            return

        if game_state.active_menu == 'npc_dialogue':
            self.draw_background(game_state)
            self.draw_npc_dialogue_screen(game_state)
            return

        if game_state.active_menu == 'story':
            self.draw_background(game_state)
            self.draw_story_screen(game_state)
            return

        if game_state.active_menu == 'ending_gallery':
            self.draw_background(game_state)
            self.draw_ending_gallery_screen(game_state)
            return

        if game_state.active_menu == 'village':
            self.draw_background(game_state)
            self.draw_village_screen(game_state)
            return

        if game_state.active_menu == 'village_storage':
            self.draw_background(game_state)
            self.draw_village_storage_screen(game_state)
            return

        if game_state.active_menu == 'player_status':
            self.draw_background(game_state)
            if getattr(game_state, 'relic_overview_open', False):
                self.draw_relic_overview(game_state)
            else:
                self.draw_player_status_standalone(game_state)
            return

        if game_state.active_menu == 'player_list':
            self.draw_background(game_state)
            self.draw_player_list_screen(game_state)
            return

        if game_state.active_menu in ('save_slot', 'load_slot'):
            self.draw_background(game_state)
            self.draw_save_load_screen(game_state)
            return

        if game_state.active_menu == 'achievement':
            self.draw_background(game_state)
            self.draw_achievement_screen(game_state)
            return

        if game_state.active_menu == 'crafting':
            self.draw_background(game_state)
            self.draw_crafting_screen(game_state)
            return

        if game_state.active_menu == 'runes':
            self.draw_background(game_state)
            self.draw_rune_screen(game_state)
            return

        if game_state.active_menu == 'world_map':
            self.draw_background(game_state)
            self.draw_world_map(game_state)
            return

        if game_state.active_menu == 'region_exchange':
            self.draw_background(game_state)
            self.draw_region_exchange(game_state)
            return

        if game_state.active_menu == 'bestiary':
            self.draw_background(game_state)
            self.draw_bestiary_screen(game_state)
            return

        if game_state.active_menu == 'rebirth':
            self.draw_background(game_state)
            self.draw_rebirth_screen(game_state)
            return

        if game_state.active_menu == 'room_select':
            self.draw_background(game_state)
            self.draw_room_select(game_state)
            return

        if game_state.active_menu == 'random_event':
            self.draw_background(game_state)
            self.draw_random_event(game_state)
            return

        if game_state.active_menu == 'random_event_result':
            self.draw_background(game_state)
            self.draw_random_event_result(game_state)
            return

        if game_state.state == 'inventory':
            self.draw_background(game_state)
            self.draw_inventory_screen(game_state)
            return

        if game_state.state == 'shop':
            self.draw_background(game_state)
            self.draw_shop_screen(game_state)
            return

        self.draw_background(game_state)
        self.draw_top_bar(game_state.player, game_state.current_enemy, game_state)
        self.draw_battle_area(game_state.player, game_state.current_enemy, game_state, delta_time)
        # 技能菜单/治疗目标选择打开时下方整块区域让给面板, 不再绘制日志避免重叠
        if game_state.active_menu not in ('skills', 'heal_target'):
            self.draw_log_area(game_state)
        if game_state.active_menu == 'skills':
            self.draw_skill_detail(game_state)
        self.draw_action_bar(game_state)
        if not game_state.game_over:
            self.draw_chat_overlay(game_state)

        if game_state.settings.get('show_fps', False):
            self.draw_fps(fps)

        if game_state.game_over:
            # 结算弹窗为模态界面，屏蔽底层探索按钮，仅保留重新开始
            self.buttons = []
            self.draw_game_over(game_state)

        try:
            import achievements
            am = achievements.AchievementManager.get()
            while True:
                nxt = am.pop_notification()
                if not nxt:
                    break
                self.push_toast(nxt[0], nxt[1], COLORS['GOLD'])
                try:
                    import sounds
                    sounds.play('achievement')
                except Exception:
                    pass
        except Exception:
            pass
        try:
            from bestiary import BestiaryManager
            bm = BestiaryManager.get()
            while True:
                nxt = bm.pop_notification()
                if not nxt:
                    break
                self.push_toast(nxt[0], nxt[1], (190, 150, 255))
                try:
                    import sounds
                    sounds.play('achievement')
                except Exception:
                    pass
        except Exception:
            pass
        if getattr(game_state, 'save_notification_text', ''):
            self.push_toast(game_state.save_notification_text, '', game_state.save_notification_color or COLORS['GOLD'])
            game_state.save_notification_text = ''

        self.draw_global_toasts(int(delta_time * 1000))

    # ---------- 全局交互反馈(P2: 按钮三态 + 面板淡入) ----------

    def set_pressed(self, action):
        """记录按下按钮, 150ms 内显示按压态。"""
        self.pressed_action = action
        self.pressed_time = pygame.time.get_ticks()

    def clear_pressed(self):
        self.pressed_action = None

    def draw_button_feedback(self, mouse_pos=None):
        """按钮 hover/pressed 反馈: 悬停金色描边+微亮, 按下加粗描边+压暗。"""
        if mouse_pos is None:
            return
        now = pygame.time.get_ticks()
        pressed = None
        if self.pressed_action is not None and now - self.pressed_time < 150:
            pressed = self.pressed_action
        hovered_action = None
        for btn in self.buttons:
            rect = btn['rect']
            if rect.collidepoint(mouse_pos):
                hovered_action = btn.get('action')
                break
        if hovered_action != getattr(self, '_last_hover_action', None):
            self._last_hover_action = hovered_action
            if hovered_action:
                try:
                    import sounds
                    sounds.play('ui_hover')
                except Exception:
                    pass
        for btn in self.buttons:
            rect = btn['rect']
            if not rect.collidepoint(mouse_pos) and btn.get('action') != pressed:
                continue
            overlay = pygame.Surface((rect.width, rect.height), pygame.SRCALPHA)
            if btn.get('action') == pressed:
                overlay.fill((0, 0, 0, 60))
                self.screen.blit(overlay, rect)
                pygame.draw.rect(self.screen, COLORS['WHITE'], rect, 3)
            else:
                overlay.fill((255, 255, 255, 26))
                self.screen.blit(overlay, rect)
                pygame.draw.rect(self.screen, COLORS['GOLD'], rect, 2)

    def draw_fade_overlay(self):
        """面板切换后前 120ms 的全屏淡入过渡(黑幕 alpha 255->0)。"""
        if self._fade_key is None:
            return
        elapsed = pygame.time.get_ticks() - self._fade_start
        if elapsed <= 0 or elapsed >= self._fade_duration:
            return
        alpha = 255 - int(255 * elapsed / self._fade_duration)
        overlay = pygame.Surface((self.width, self.height))
        overlay.fill(COLORS['BLACK'])
        overlay.set_alpha(alpha)
        self.screen.blit(overlay, (0, 0))