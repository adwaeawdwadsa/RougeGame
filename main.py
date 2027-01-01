import os
# 显示系统输入法候选栏（需在 pygame/SDL 初始化前设置）
os.environ.setdefault('SDL_IME_SHOW_UI', '1')
import pygame
import sys
from collections import OrderedDict
from settings import SCREEN_WIDTH, SCREEN_HEIGHT, FPS, SCREEN_SIZES, WINDOW_MODES, PATHS, MIN_WINDOW_WIDTH, MIN_WINDOW_HEIGHT
from game_state import GameState
from ui import UIRenderer, ACH_CARD_H_FRAC, ACH_CARD_SEP_Y, ACH_COLS
from combat import CombatSystem
from utils import load_settings, save_settings, reset_settings, center_window, get_settings_scroll_metrics
import character
from action_dispatch import (dispatch_action, update_hover_selection, handle_mouse_wheel,
                             PAUSE_MENU_OPTIONS, SETTINGS_ITEMS, is_in_multiplayer,
                             get_multiplayer_menu_options)
from combat_loop import CombatLoop

def create_screen(size_index, window_mode_index=0):
    """根据索引创建窗口"""
    size = SCREEN_SIZES[size_index]
    window_mode = WINDOW_MODES[window_mode_index]
    
    if size['width'] == 0 and size['height'] == 0:
        return pygame.display.set_mode((0, 0), pygame.FULLSCREEN)
    else:
        return pygame.display.set_mode((size['width'], size['height']), window_mode['flag'])

def apply_volume_settings(settings):
    sound_vol = settings.get('sound_volume', 100) / 100.0
    for channel in range(pygame.mixer.get_num_channels()):
        pygame.mixer.Channel(channel).set_volume(sound_vol)
    try:
        import sounds
        sounds.init_volume(sound_vol)
    except Exception:
        pass
    try:
        from music_manager import get_music_manager
        get_music_manager().configure(settings)
    except Exception:
        pass


def is_chat_open_key(game_state, event):
    """判断按键是否应打开联机聊天框。

    战斗中 Enter 用于执行行动，因此战斗中统一用 T 打开聊天；
    探索状态保留 Enter/T 两种方式。
    """
    if event.type != pygame.KEYDOWN:
        return False
    if not is_in_multiplayer(game_state):
        return False
    if getattr(game_state, 'state', None) != 'game':
        return False
    if getattr(game_state, 'active_menu', None) not in (None, 'action'):
        return False
    if len(getattr(game_state, 'players', {}) or {}) <= 1:
        return False
    if event.key == pygame.K_t:
        return True
    if not getattr(game_state, 'battle_active', False) and event.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
        return True
    return False


def _append_chat_input_text(game_state, text):
    cleaned = str(text or '').replace('\n', ' ').replace('\r', '')
    if not cleaned:
        return False
    cur = getattr(game_state, 'chat_input_text', '') or ''
    if len(cur) >= 80:
        return False
    game_state.chat_input_text = (cur + cleaned)[:80]
    return True


def handle_text_input_event(game_state, event):
    """处理 TEXTINPUT：统一接收键盘/中文输入法提交的文本。"""
    text = str(getattr(event, 'text', '') or '')
    if getattr(game_state, 'chat_input_active', False):
        appended = _append_chat_input_text(game_state, text)
        game_state.chat_ime_text = ''
        game_state.chat_ime_active = False
        if appended:
            game_state.chat_last_textinput_ts = pygame.time.get_ticks()
        return True
    if getattr(game_state, 'mp_password_modal_active', False):
        cleaned = text.replace('\n', '').replace('\r', '')
        cur = getattr(game_state, 'mp_password_input', '') or ''
        if cleaned and len(cur) < 16:
            game_state.mp_password_input = (cur + cleaned)[:16]
            game_state.mp_password_last_textinput_ts = pygame.time.get_ticks()
        game_state.mp_password_ime_text = ''
        return True
    if getattr(game_state, 'state', None) == 'multiplayer_join':
        from multiplayer_session import append_join_field_text
        appended = append_join_field_text(game_state, text)
        game_state.mp_join_ime_text = ''
        if appended:
            game_state.mp_join_last_textinput_ts = pygame.time.get_ticks()
        return True
    return False


def handle_text_editing_event(game_state, event):
    """处理 TEXTEDITING：记录输入法组合中的临时文本，用于界面预览。"""
    text = str(getattr(event, 'text', '') or '')
    if getattr(game_state, 'chat_input_active', False):
        game_state.chat_ime_text = text
        game_state.chat_ime_active = bool(text)
        return True
    if getattr(game_state, 'mp_password_modal_active', False):
        game_state.mp_password_ime_text = text
        return True
    if getattr(game_state, 'state', None) == 'multiplayer_join':
        game_state.mp_join_ime_text = text
        return True
    return False


_CUSTOM_CURSOR = {'tried': False, 'cursor': None}
CURSOR_ASSET_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                 'assets', 'images', 'ui', 'cursors', '1_爱给网_aigei_com.tga')
CURSOR_HOTSPOT = (7, 10)  # 指针尖端(素材左上角可见区域起点附近)


def get_custom_cursor():
    """加载窗口内鼠标指针素材(TGA), 用 pygame 原生彩色指针 API 创建; 失败返回 None。

    注: 不再用 ctypes 直接调用 SDL2.dll 创建/设置指针, 该方式在部分环境下会造成
    原生内存损坏, 表现为选择职业后进入游戏时随机闪退(访问冲突)。
    """
    if _CUSTOM_CURSOR['tried']:
        return _CUSTOM_CURSOR['cursor']
    _CUSTOM_CURSOR['tried'] = True
    try:
        surf = pygame.image.load(CURSOR_ASSET_PATH).convert_alpha()
        width, height = surf.get_size()
        hotspot = CURSOR_HOTSPOT
        # Windows 彩色指针尺寸上限通常为 32x32, 素材过大时等比缩小并换算热点
        if max(width, height) > 32:
            k = 32.0 / max(width, height)
            surf = pygame.transform.smoothscale(
                surf, (max(1, int(width * k)), max(1, int(height * k))))
            hotspot = (min(surf.get_width() - 1, int(CURSOR_HOTSPOT[0] * k)),
                       min(surf.get_height() - 1, int(CURSOR_HOTSPOT[1] * k)))
        cursor = pygame.cursors.Cursor(hotspot, surf)
        _CUSTOM_CURSOR['cursor'] = cursor
        return cursor
    except Exception:
        return None


def apply_custom_cursor():
    """将自定义指针应用到游戏窗口, 成功返回 True。"""
    try:
        cursor = get_custom_cursor()
        if not cursor:
            return False
        pygame.mouse.set_cursor(cursor)
        return True
    except Exception:
        return False


def should_right_click_back(game_state, combat_loop):
    """右键返回/关闭是否生效：文本输入中与战斗菜单内不触发（战斗由 CombatLoop 自行处理右键取消）。"""
    if getattr(game_state, 'chat_input_active', False):
        return False
    if getattr(game_state, 'mp_password_modal_active', False):
        return False
    if combat_loop.is_in_battle_menu():
        return False
    if game_state.state == 'game' and getattr(game_state, 'active_menu', None) in ('room_select', 'random_event'):
        return False  # 房间选择/随机事件不可跳过, 与 ESC 行为保持一致
    return True


def update_pointer_cursor(ui, game_state, state_cache):
    """鼠标悬停在可点击控件上时切换手型指针, 其余恢复箭头指针。"""
    try:
        pos = pygame.mouse.get_pos()
        clickable = False
        for button in getattr(ui, 'buttons', None) or []:
            rect = button.get('rect') if isinstance(button, dict) else None
            if isinstance(rect, pygame.Rect) and rect.collidepoint(pos):
                clickable = True
                break
        if not clickable:
            for item in (getattr(ui, 'settings_slider_rects', None) or {}).values():
                srect = item[0] if isinstance(item, (tuple, list)) and item else None
                if isinstance(srect, pygame.Rect) and srect.collidepoint(pos):
                    clickable = True
                    break
        if not clickable and game_state.state == 'game' and getattr(game_state, 'battle_active', False):
            for attr in ('ui_battle_action_rects', 'ui_skill_card_rects'):
                for entry in getattr(game_state, attr, None) or []:
                    rect = entry[1] if isinstance(entry, (tuple, list)) and len(entry) >= 2 else entry
                    if isinstance(rect, pygame.Rect) and rect.collidepoint(pos):
                        clickable = True
                        break
                if clickable:
                    break
            if not clickable:
                for rect in (getattr(game_state, 'ui_escape_confirm_rects', None) or {}).values():
                    if isinstance(rect, pygame.Rect) and rect.collidepoint(pos):
                        clickable = True
                        break
        kind = 'hand' if clickable else 'arrow'
        if state_cache.get('kind') != kind:
            state_cache['kind'] = kind
            # 优先使用自定义指针素材(普通/悬停同一指针); 失败时回退系统指针
            if state_cache.get('custom'):
                return
            if apply_custom_cursor():
                state_cache['custom'] = True
                return
            cursor = pygame.SYSTEM_CURSOR_HAND if clickable else pygame.SYSTEM_CURSOR_ARROW
            pygame.mouse.set_cursor(cursor)
    except Exception:
        pass


def handle_chat_input_keydown(game_state, event, ui, screen, sound):
    """聊天输入激活时的按键处理：拦截全部按键，兼容输入法组合与回车提交防抖。"""
    if getattr(game_state, 'chat_ime_text', '') or getattr(game_state, 'chat_ime_active', False):
        # 输入法组合中：交给输入法处理，避免 Enter/Backspace 等误触发发送或删字
        if event.key == pygame.K_ESCAPE:
            game_state.chat_ime_text = ''
            game_state.chat_ime_active = False
        return True
    if event.key == pygame.K_ESCAPE:
        dispatch_action('chat_cancel', game_state, ui, screen, sound)
    elif event.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
        now = pygame.time.get_ticks()
        last = int(getattr(game_state, 'chat_last_textinput_ts', 0) or 0)
        if now - last < 180:
            # 刚提交输入法文本后的回车仅用于上屏，不立即发送
            return True
        dispatch_action('chat_send', game_state, ui, screen, sound)
    elif event.key == pygame.K_BACKSPACE:
        game_state.chat_input_text = (getattr(game_state, 'chat_input_text', '') or '')[:-1]
    return True


def sync_ime_candidate_rect(game_state, ui):
    """把输入法候选框锚定到当前文本框位置。"""
    rect = None
    if getattr(game_state, 'chat_input_active', False):
        rect = getattr(ui, 'chat_input_rect', None)
    elif getattr(game_state, 'mp_password_modal_active', False):
        rect = getattr(ui, 'mp_modal_input_rect', None)
    elif getattr(game_state, 'state', None) == 'multiplayer_join':
        rect = getattr(ui, 'mp_join_field_rect', None)
    if rect is not None:
        try:
            from utils import set_ime_input_rect
            set_ime_input_rect(rect)
        except Exception:
            pass

def main():
    pygame.init()
    pygame.mixer.init()
    
    screen = pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.RESIZABLE)
    center_window(SCREEN_WIDTH, SCREEN_HEIGHT)
    pygame.display.set_caption("肉鸽RPG")
    
    icon_path = os.path.join(PATHS['UI'], 'icons', 'icon.png')
    if os.path.exists(icon_path):
        try:
            icon = pygame.image.load(icon_path)
            icon_size = 64
            icon = pygame.transform.scale(icon, (icon_size, icon_size))
            pygame.display.set_icon(icon)
        except Exception as e:
            print(f"加载图标失败: {e}")
    
    clock = pygame.time.Clock()
    
    game_state = GameState()
    game_state.settings = load_settings()
    apply_volume_settings(game_state.settings)
    try:
        from ui import theme
        theme.apply_high_contrast(bool(game_state.settings.get('high_contrast', False)))
    except Exception:
        pass
    
    # 创建战斗循环处理器
    combat_loop = CombatLoop(game_state)
    game_state.set_combat_loop(combat_loop)
    
    button_click_sound = None
    click_sound_path = os.path.join(PATHS['EFFECTS'], '轻击光标按钮.wav')
    if os.path.exists(click_sound_path):
        try:
            button_click_sound = pygame.mixer.Sound(click_sound_path)
            sound_vol = game_state.settings.get('sound_volume', 100) / 100.0
            button_click_sound.set_volume(sound_vol)
        except Exception as e:
            print(f"加载按钮点击音效失败: {e}")
    
    ui = UIRenderer(screen)
    
    # 启用成就事件监听
    try:
        import achievements
        achievements.attach_achievement_listener()
    except Exception as e:
        print(f"成就监听初始化失败: {e}")
    
    # 启用图鉴事件监听
    try:
        import bestiary
        bestiary.attach_bestiary_listener()
    except Exception as e:
        print(f"图鉴监听初始化失败: {e}")
    
    selected_skill = 0
    last_save_time = 0
    auto_save_interval = 30000
    cursor_state = {'kind': None}

    # 首次启动自动显示新手教程
    try:
        from tutorial import is_first_launch
        if is_first_launch():
            game_state.tutorial_step = 0
            game_state.tutorial_from_state = 'main_menu'
            game_state.state = 'tutorial'
    except Exception:
        pass

    while game_state.running:
        for event in pygame.event.get():
            if getattr(game_state, 'mp_reconnecting', False) and \
                    event.type not in (pygame.QUIT, pygame.VIDEORESIZE):
                continue
            if event.type == pygame.QUIT:
                game_state.record_mode_result()
                game_state.running = False
                
            elif event.type == pygame.VIDEORESIZE:
                new_width, new_height = event.size
                # 强制最小窗口尺寸
                new_width = max(new_width, MIN_WINDOW_WIDTH)
                new_height = max(new_height, MIN_WINDOW_HEIGHT)
                screen = pygame.display.set_mode((new_width, new_height), pygame.RESIZABLE | pygame.SHOWN)
                ui.screen = screen
                ui.resize(new_width, new_height)
                cursor_state['kind'] = None  # 窗口重建后重新应用自定义指针
                cursor_state['custom'] = False

            elif event.type in (pygame.WINDOWFOCUSGAINED, pygame.WINDOWENTER):
                cursor_state['kind'] = None  # 重新聚焦/移入窗口时重新应用自定义指针
                cursor_state['custom'] = False

            elif event.type == pygame.MOUSEMOTION:
                ui.mouse_pos = event.pos
                update_hover_selection(game_state, ui, event.pos)
            elif event.type == pygame.MOUSEWHEEL:
                if combat_loop.is_in_battle_menu():
                    combat_loop.handle_event(event)
                else:
                    handle_mouse_wheel(game_state, ui, event)
            elif event.type == pygame.MOUSEBUTTONDOWN:
                if event.button in (1, 3):
                    mouse_pos = event.pos
                    ui.mouse_pos = mouse_pos
                    handled = False
                    if event.button == 1:
                        # 设置界面: 鼠标点击音量滑块直接按位置设置音量
                        if game_state.state == 'settings':
                            from music_manager import get_music_manager
                            login_modal = get_music_manager().netease.login_active
                            if login_modal:
                                handled = True
                                for button in ui.buttons:
                                    if button['action'].startswith('music_login_') and button['rect'].collidepoint(mouse_pos):
                                        if button_click_sound:
                                            button_click_sound.play()
                                        ui.set_pressed(button['action'])
                                        dispatch_action(button['action'], game_state, ui, screen, button_click_sound)
                                        break
                            else:
                                slider_map = getattr(ui, 'settings_slider_rects', None) or {}
                                for slider_key, (slider_rect, track) in slider_map.items():
                                    if not (slider_rect and track and slider_rect.collidepoint(mouse_pos)):
                                        continue
                                    slider_x, slider_width = track
                                    ratio = (mouse_pos[0] - slider_x) / max(1, slider_width)
                                    value = max(0, min(100, int(round(ratio * 20) * 5)))
                                    game_state.settings[slider_key] = value
                                    item_idx = next((i for i, it in enumerate(SETTINGS_ITEMS)
                                                     if it.get('key') == slider_key), 0)
                                    game_state.settings_selection = item_idx
                                    apply_volume_settings(game_state.settings)
                                    if button_click_sound and slider_key == 'sound_volume':
                                        button_click_sound.set_volume(value / 100.0)
                                        button_click_sound.play()
                                    handled = True
                                    break
                        for button in ([] if handled else ui.buttons):
                            if button['rect'].collidepoint(mouse_pos):
                                if button_click_sound:
                                    button_click_sound.play()
                                ui.set_pressed(button['action'])
                                dispatch_action(button['action'], game_state, ui, screen, button_click_sound)
                                handled = True
                                break
                    elif event.button == 3:
                        # 右键快捷返回/关闭: 复用各界面既有的 ESC 返回逻辑
                        if should_right_click_back(game_state, combat_loop):
                            pygame.event.post(pygame.event.Event(
                                pygame.KEYDOWN, key=pygame.K_ESCAPE, mod=0, unicode='', scancode=41))
                            handled = True
                    if not handled and combat_loop.is_in_battle_menu():
                        combat_loop.handle_event(event)
            elif event.type == pygame.MOUSEBUTTONUP:
                if event.button == 1:
                    ui.clear_pressed()
                            
            elif event.type == pygame.TEXTINPUT:
                # 联机聊天/房间密码/加入表单: 统一接收键盘与中文输入法提交文本
                handle_text_input_event(game_state, event)

            elif event.type == pygame.TEXTEDITING:
                # 输入法组合预览（拼音/候选阶段）
                handle_text_editing_event(game_state, event)

            elif event.type == pygame.KEYDOWN:
                # 联机聊天输入中: 拦截全部按键, 避免触发其他快捷键
                if getattr(game_state, 'chat_input_active', False):
                    handle_chat_input_keydown(game_state, event, ui, screen, button_click_sound)
                    continue

                # 联机大厅房间密码输入中: 拦截全部按键
                if getattr(game_state, 'mp_password_modal_active', False):
                    if getattr(game_state, 'mp_password_ime_text', ''):
                        if event.key == pygame.K_ESCAPE:
                            game_state.mp_password_ime_text = ''
                        continue
                    if event.key == pygame.K_ESCAPE:
                        dispatch_action('mp_password_cancel', game_state, ui, screen, button_click_sound)
                    elif event.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                        now = pygame.time.get_ticks()
                        last = int(getattr(game_state, 'mp_password_last_textinput_ts', 0) or 0)
                        if now - last >= 180:
                            dispatch_action('mp_password_confirm', game_state, ui, screen, button_click_sound)
                    elif event.key == pygame.K_BACKSPACE:
                        game_state.mp_password_input = (getattr(game_state, 'mp_password_input', '') or '')[:-1]
                    continue

                # 通关结局界面处理
                if game_state.state == 'ending':
                    if event.key in (pygame.K_RETURN, pygame.K_KP_ENTER,
                                     pygame.K_SPACE, pygame.K_ESCAPE):
                        dispatch_action('ending_continue', game_state, ui, screen, button_click_sound)
                    continue

                # 主菜单处理
                if game_state.state == 'main_menu':
                    from game_modes import get_main_menu_options
                    menu_options = [key for _, key in get_main_menu_options(game_state)]
                    if game_state.main_menu_selection >= len(menu_options):
                        game_state.main_menu_selection = 0
                    if event.key == pygame.K_DOWN:
                        game_state.main_menu_selection = (game_state.main_menu_selection + 1) % len(menu_options)
                    elif event.key == pygame.K_UP:
                        game_state.main_menu_selection = (game_state.main_menu_selection - 1) % len(menu_options)
                    elif event.key == pygame.K_RETURN:
                        selected_option = menu_options[game_state.main_menu_selection]
                        if selected_option == 'start':
                            game_state.game_mode = 'normal'
                            game_state.state = 'class_select'
                            game_state.selected_class = 0
                        elif selected_option == 'endless':
                            game_state.game_mode = 'endless'
                            game_state.state = 'class_select'
                            game_state.selected_class = 0
                        elif selected_option == 'daily':
                            game_state.game_mode = 'daily'
                            game_state.state = 'class_select'
                            game_state.selected_class = 0
                        elif selected_option == 'weekly':
                            game_state.game_mode = 'weekly'
                            game_state.state = 'class_select'
                            game_state.selected_class = 0
                        elif selected_option == 'boss_rush':
                            from rebirth import is_unlocked
                            if is_unlocked(game_state, 'unlock_ending'):
                                game_state.game_mode = 'boss_rush'
                                game_state.state = 'class_select'
                                game_state.selected_class = 0
                        elif selected_option == 'chaos':
                            game_state.game_mode = 'chaos'
                            game_state.state = 'class_select'
                            game_state.selected_class = 0
                        elif selected_option == 'multiplayer':
                            game_state.state = 'multiplayer_menu'
                            game_state.multiplayer_menu_selection = 0
                            game_state.mp_notice_text = ''
                            try:
                                import mp_servers
                                mp_servers.refresh_saved_servers(game_state)
                            except Exception:
                                pass
                        elif selected_option == 'tutorial':
                            game_state.tutorial_step = 0
                            game_state.tutorial_from_state = 'main_menu'
                            game_state.state = 'tutorial'
                        elif selected_option == 'settings':
                            game_state.normalize_settings_difficulty()
                            game_state.state = 'settings'
                            game_state.settings_selection = 0
                            game_state.original_settings = game_state.settings.copy()
                        elif selected_option == 'quit':
                            game_state.record_mode_result()
                            game_state.running = False
                    continue

                # 联机大厅菜单
                if game_state.state == 'multiplayer_menu':
                    mp_actions = [action for _, action, _ in get_multiplayer_menu_options(game_state)]
                    sel = int(getattr(game_state, 'multiplayer_menu_selection', 0) or 0) % len(mp_actions)
                    if event.key == pygame.K_DOWN:
                        game_state.multiplayer_menu_selection = (sel + 1) % len(mp_actions)
                    elif event.key == pygame.K_UP:
                        game_state.multiplayer_menu_selection = (sel - 1) % len(mp_actions)
                    elif event.key == pygame.K_RETURN:
                        dispatch_action(mp_actions[sel], game_state, ui, screen, button_click_sound)
                    elif event.key == pygame.K_ESCAPE:
                        dispatch_action('mp_back', game_state, ui, screen, button_click_sound)
                    continue

                # 加入房间输入表单（文本输入由 TEXTINPUT 统一处理，支持中文输入法）
                if game_state.state == 'multiplayer_join':
                    from multiplayer_session import MP_JOIN_FIELD_ATTRS
                    if getattr(game_state, 'mp_join_ime_text', ''):
                        # 输入法组合中：忽略 Tab/Enter/Backspace，交给输入法处理
                        if event.key == pygame.K_ESCAPE:
                            game_state.mp_join_ime_text = ''
                        continue
                    field = int(getattr(game_state, 'mp_join_field', 0) or 0)
                    field = max(0, min(len(MP_JOIN_FIELD_ATTRS) - 1, field))
                    if event.key == pygame.K_TAB:
                        game_state.mp_join_field = (field + 1) % len(MP_JOIN_FIELD_ATTRS)
                        game_state.mp_join_ime_text = ''
                    elif event.key == pygame.K_BACKSPACE:
                        attr = MP_JOIN_FIELD_ATTRS[field]
                        setattr(game_state, attr, str(getattr(game_state, attr, ''))[:-1])
                    elif event.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                        now = pygame.time.get_ticks()
                        last = int(getattr(game_state, 'mp_join_last_textinput_ts', 0) or 0)
                        if now - last >= 180:
                            dispatch_action('mp_connect', game_state, ui, screen, button_click_sound)
                    elif event.key == pygame.K_F5:
                        dispatch_action('mp_save_server', game_state, ui, screen, button_click_sound)
                    elif event.key == pygame.K_ESCAPE:
                        dispatch_action('mp_back', game_state, ui, screen, button_click_sound)
                    continue

                # 联机大厅等待界面
                if game_state.state == 'multiplayer_lobby':
                    if getattr(game_state, 'active_menu', None) in ('load_slot', 'save_slot'):
                        is_mp_save = (game_state.active_menu == 'save_slot')
                        sel = int(getattr(game_state, 'selected_save_slot', 0) or 0)
                        sel = max(0, min(2, sel))
                        if event.key == pygame.K_ESCAPE:
                            dispatch_action('close_save_slot' if is_mp_save else 'close_load_slot',
                                            game_state, ui, screen, button_click_sound)
                        elif event.key == pygame.K_UP:
                            game_state.selected_save_slot = max(0, sel - 1)
                        elif event.key == pygame.K_DOWN:
                            game_state.selected_save_slot = min(2, sel + 1)
                        elif event.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                            action = ('slot_save_' if is_mp_save else 'slot_load_') + str(sel)
                            dispatch_action(action, game_state, ui, screen, button_click_sound)
                        continue
                    if event.key == pygame.K_RETURN:
                        if getattr(game_state, 'multiplayer_role', None) == 'host':
                            dispatch_action('mp_start', game_state, ui, screen, button_click_sound)
                        else:
                            dispatch_action('mp_ready', game_state, ui, screen, button_click_sound)
                    elif event.key == pygame.K_r and getattr(game_state, 'multiplayer_role', None) == 'client':
                        dispatch_action('mp_ready', game_state, ui, screen, button_click_sound)
                    elif event.key == pygame.K_t:
                        dispatch_action('chat_open', game_state, ui, screen, button_click_sound)
                    elif event.key == pygame.K_ESCAPE:
                        dispatch_action('mp_leave', game_state, ui, screen, button_click_sound)
                    continue

                # 新手教程处理
                if game_state.state == 'tutorial':
                    from tutorial import get_total_steps, mark_tutorial_completed
                    total = get_total_steps()
                    if event.key in (pygame.K_ESCAPE, pygame.K_BACKSPACE):
                        from_state = game_state.tutorial_from_state or 'main_menu'
                        game_state.state = from_state
                    elif event.key == pygame.K_LEFT:
                        if game_state.tutorial_step > 0:
                            game_state.tutorial_step -= 1
                    elif event.key in (pygame.K_RIGHT, pygame.K_RETURN, pygame.K_SPACE):
                        if game_state.tutorial_step >= total - 1:
                            mark_tutorial_completed()
                            from_state = game_state.tutorial_from_state or 'main_menu'
                            game_state.state = from_state
                        else:
                            game_state.tutorial_step += 1
                    elif event.key == pygame.K_h:
                        game_state.help_prev_state = game_state.state
                        game_state.state = 'help'
                    continue

                # 帮助文档处理
                if game_state.state == 'help':
                    if event.key == pygame.K_ESCAPE:
                        prev = getattr(game_state, 'help_prev_state', 'main_menu')
                        game_state.state = prev
                    elif event.key == pygame.K_h:
                        prev = getattr(game_state, 'help_prev_state', 'main_menu')
                        game_state.state = prev
                    continue

                # 设置界面处理
                if game_state.state == 'settings':
                    from music_manager import get_music_manager
                    if get_music_manager().netease.login_active:
                        if event.key == pygame.K_ESCAPE:
                            get_music_manager().cancel_netease_login()
                        continue
                    if game_state.reset_confirm:
                        if event.key == pygame.K_y:
                            game_state.settings = reset_settings()
                            game_state.settings_selection = 0
                            game_state.reset_confirm = False
                            apply_volume_settings(game_state.settings)
                            try:
                                from ui import theme
                                theme.apply_high_contrast(False)
                            except Exception:
                                pass
                            if button_click_sound:
                                button_click_sound.set_volume(game_state.settings.get('sound_volume', 100) / 100.0)
                        elif event.key == pygame.K_n or event.key == pygame.K_ESCAPE:
                            game_state.reset_confirm = False
                        continue
                    
                    if game_state.unsaved_changes_confirm:
                        if event.key == pygame.K_y:
                            save_settings(game_state.settings)
                            apply_volume_settings(game_state.settings)
                            if button_click_sound:
                                button_click_sound.set_volume(game_state.settings.get('sound_volume', 100) / 100.0)
                            game_state.show_save_notification = True
                            game_state.save_notification_time = pygame.time.get_ticks()
                            if hasattr(game_state, 'previous_state') and game_state.previous_state == 'pause_menu':
                                game_state.state = 'pause_menu'
                            else:
                                game_state.state = 'main_menu'
                            game_state.unsaved_changes_confirm = False
                        elif event.key == pygame.K_n:
                            if hasattr(game_state, 'original_settings'):
                                game_state.settings = game_state.original_settings.copy()
                            apply_volume_settings(game_state.settings)
                            if button_click_sound:
                                button_click_sound.set_volume(game_state.settings.get('sound_volume', 100) / 100.0)
                            if hasattr(game_state, 'previous_state') and game_state.previous_state == 'pause_menu':
                                game_state.state = 'pause_menu'
                            else:
                                game_state.state = 'main_menu'
                            game_state.unsaved_changes_confirm = False
                        elif event.key == pygame.K_ESCAPE:
                            game_state.unsaved_changes_confirm = False
                        continue
                    
                    settings_items = SETTINGS_ITEMS
                    total_items = len(settings_items) + 3  # +3 for save, reset, and back buttons
                    
                    if event.key in (pygame.K_DOWN, pygame.K_UP):
                        if event.key == pygame.K_DOWN:
                            game_state.settings_selection = (game_state.settings_selection + 1) % total_items
                        else:
                            game_state.settings_selection = (game_state.settings_selection - 1) % total_items
                        if game_state.settings_selection < len(settings_items):
                            metrics = get_settings_scroll_metrics(ui.height, len(settings_items))
                            step = metrics['item_height'] + metrics['item_spacing']
                            item_top = game_state.settings_selection * step
                            if not hasattr(game_state, 'settings_scroll'):
                                game_state.settings_scroll = 0
                            scroll = game_state.settings_scroll
                            if item_top < scroll:
                                scroll = item_top
                            elif item_top + metrics['item_height'] > scroll + metrics['visible_height']:
                                scroll = item_top + metrics['item_height'] - metrics['visible_height']
                            game_state.settings_scroll = max(0, min(metrics['max_scroll'], scroll))
                    elif event.key == pygame.K_LEFT or event.key == pygame.K_RIGHT:
                        # 调整设置值
                        if game_state.settings_selection < len(settings_items):
                            item = settings_items[game_state.settings_selection]
                            key = item['key']
                            value = game_state.settings.get(key)
                            
                            if item['type'] == 'slider':
                                delta = 10 if event.key == pygame.K_RIGHT else -10
                                try:
                                    current = int(value) if value is not None else 50
                                except (ValueError, TypeError):
                                    current = 50
                                new_value = max(0, min(100, current + delta))
                                game_state.settings[key] = new_value
                                if key in ('sound_volume', 'music_volume'):
                                    # 音量调整立即生效, 方便实时试听
                                    apply_volume_settings(game_state.settings)
                                    if button_click_sound and key == 'sound_volume':
                                        button_click_sound.set_volume(new_value / 100.0)
                            elif item['type'] == 'choice':
                                if key == 'text_speed':
                                    options = ['slow', 'normal', 'fast']
                                elif key == 'battle_speed':
                                    options = [1, 2, 3]
                                elif key == 'music_source':
                                    from music_manager import MUSIC_SOURCE_ORDER
                                    options = MUSIC_SOURCE_ORDER
                                else:
                                    # 困难难度需1次转生解锁, 未解锁时不进入可选项
                                    from rebirth import get_available_difficulties
                                    options = get_available_difficulties(game_state)
                                    if value not in options:
                                        value = 'normal'
                                current_idx = options.index(value) if value in options else 0
                                if event.key == pygame.K_RIGHT:
                                    new_idx = (current_idx + 1) % len(options)
                                else:
                                    new_idx = (current_idx - 1) % len(options)
                                game_state.settings[key] = options[new_idx]
                                if key == 'music_source':
                                    apply_volume_settings(game_state.settings)
                            elif item['type'] == 'music_controls':
                                from music_manager import get_music_manager
                                manager = get_music_manager()
                                if event.key == pygame.K_LEFT:
                                    manager.prev_track()
                                else:
                                    manager.next_track()
                            elif item['type'] == 'screen_size':
                                try:
                                    current = int(value) if value is not None else 0
                                except (ValueError, TypeError):
                                    current = 0
                                if event.key == pygame.K_RIGHT:
                                    new_idx = (current + 1) % len(SCREEN_SIZES)
                                else:
                                    new_idx = (current - 1) % len(SCREEN_SIZES)
                                game_state.settings[key] = new_idx
                            
                            elif item['type'] == 'toggle':
                                game_state.settings[key] = not value if value is not None else True
                                if key == 'high_contrast':
                                    try:
                                        from ui import theme
                                        theme.apply_high_contrast(bool(game_state.settings[key]))
                                    except Exception:
                                        pass
                    elif event.key == pygame.K_RETURN:
                        if game_state.settings_selection < len(settings_items):
                            item = settings_items[game_state.settings_selection]
                            if item['type'] == 'music_controls':
                                from music_manager import get_music_manager
                                get_music_manager().toggle_play()
                            elif item['type'] == 'music_folder':
                                if game_state.settings.get('music_source') == 'netease':
                                    from music_manager import get_music_manager
                                    get_music_manager().start_netease_login()
                                else:
                                    from music_manager import choose_music_folder
                                    folder = choose_music_folder(game_state.settings.get('music_folder', ''))
                                    if folder:
                                        game_state.settings['music_folder'] = folder
                                        apply_volume_settings(game_state.settings)
                        elif game_state.settings_selection == len(settings_items):
                            # 保存按钮 - 保存设置并应用界面大小设置
                            game_state.normalize_settings_difficulty()
                            save_settings(game_state.settings)
                            apply_volume_settings(game_state.settings)
                            if button_click_sound:
                                button_click_sound.set_volume(game_state.settings.get('sound_volume', 100) / 100.0)
                            new_size_index = game_state.settings.get('screen_size', 0)
                            try:
                                new_size_index = max(0, min(len(SCREEN_SIZES) - 1, int(new_size_index)))
                            except (ValueError, TypeError):
                                new_size_index = 0
                            screen = create_screen(new_size_index, 0)
                            ui.screen = screen
                            ui.resize(*screen.get_size())
                            center_window(*screen.get_size())
                            game_state.show_save_notification = True
                            game_state.save_notification_time = pygame.time.get_ticks()
                        elif game_state.settings_selection == len(settings_items) + 1:
                            # 重置按钮 - 显示确认对话框
                            game_state.reset_confirm = True
                        elif game_state.settings_selection == len(settings_items) + 2:
                            # 返回按钮
                            if hasattr(game_state, 'original_settings') and game_state.settings != game_state.original_settings:
                                game_state.unsaved_changes_confirm = True
                            elif hasattr(game_state, 'previous_state') and game_state.previous_state == 'pause_menu':
                                game_state.state = 'pause_menu'
                            else:
                                game_state.state = 'main_menu'
                    elif event.key == pygame.K_ESCAPE:
                        if hasattr(game_state, 'original_settings') and game_state.settings != game_state.original_settings:
                            game_state.unsaved_changes_confirm = True
                        elif hasattr(game_state, 'previous_state') and game_state.previous_state == 'pause_menu':
                            game_state.state = 'pause_menu'
                        else:
                            game_state.state = 'main_menu'
                    continue
                
                if game_state.state == 'class_select':
                    from rebirth import is_class_unlocked
                    class_keys = list(character.CLASSES.keys())
                    # 仅允许在已解锁职业间切换(未解锁职业灰显跳过)
                    selectable = [i for i, k in enumerate(class_keys) if is_class_unlocked(game_state, k)]
                    if not selectable:
                        selectable = [0]
                    if game_state.selected_class not in selectable:
                        game_state.selected_class = selectable[0]
                    if event.key == pygame.K_DOWN:
                        pos = selectable.index(game_state.selected_class)
                        game_state.selected_class = selectable[(pos + 1) % len(selectable)]
                    elif event.key == pygame.K_UP:
                        pos = selectable.index(game_state.selected_class)
                        game_state.selected_class = selectable[(pos - 1) % len(selectable)]
                    elif event.key == pygame.K_RETURN:
                        if game_state.selected_class in selectable:
                            chosen_key = class_keys[game_state.selected_class]
                            game_state.select_class(game_state.selected_class)
                            from multiplayer_session import handle_class_selected
                            handle_class_selected(game_state, chosen_key)
                    elif event.key == pygame.K_ESCAPE:
                        if getattr(game_state, 'multiplayer_pending_role', None):
                            game_state.multiplayer_pending_role = None
                            game_state.multiplayer_role = None
                            game_state.state = 'multiplayer_menu'
                        else:
                            game_state.state = 'main_menu'
                    continue
                
                # ===== 房间选择界面 =====
                if game_state.state == 'game' and game_state.active_menu == 'room_select':
                    if event.key == pygame.K_LEFT:
                        game_state.selected_room_index = max(0, game_state.selected_room_index - 1)
                    elif event.key == pygame.K_RIGHT:
                        game_state.selected_room_index = min(len(game_state.room_choices) - 1, game_state.selected_room_index + 1)
                    elif event.key == pygame.K_RETURN:
                        dispatch_action(f'room_select_{game_state.selected_room_index}',
                                        game_state, None, None, None)
                    elif event.key == pygame.K_ESCAPE:
                        # 不允许ESC跳过房间选择
                        pass
                    continue
                
                # ===== 随机事件界面 =====
                if game_state.state == 'game' and game_state.active_menu == 'random_event':
                    if game_state.pending_random_event:
                        num_choices = len(game_state.pending_random_event.choices)
                        event_num_keys = [pygame.K_1, pygame.K_2, pygame.K_3, pygame.K_4,
                                          pygame.K_5, pygame.K_6, pygame.K_7, pygame.K_8, pygame.K_9]
                        if event.key == pygame.K_UP:
                            game_state.selected_room_index = max(0, game_state.selected_room_index - 1)
                        elif event.key == pygame.K_DOWN:
                            game_state.selected_room_index = min(num_choices - 1, game_state.selected_room_index + 1)
                        elif event.key in event_num_keys:
                            idx = event_num_keys.index(event.key)
                            if 0 <= idx < num_choices:
                                game_state.selected_room_index = idx
                                dispatch_action(f'event_choice_{idx}', game_state, None, None, None)
                                game_state.selected_room_index = 0
                        elif event.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                            dispatch_action(f'event_choice_{game_state.selected_room_index}',
                                            game_state, None, None, None)
                            game_state.selected_room_index = 0
                    continue

                # ===== 随机事件结果确认界面 =====
                if game_state.state == 'game' and game_state.active_menu == 'random_event_result':
                    if event.key in (pygame.K_RETURN, pygame.K_KP_ENTER,
                                     pygame.K_SPACE, pygame.K_ESCAPE):
                        dispatch_action('event_result_close', game_state, None, None, None)
                    continue
                
                # ===== 锻造界面 =====
                if game_state.state == 'game' and game_state.active_menu == 'crafting':
                    from crafting import get_recipes_by_category, CRAFTING_RECIPES
                    recipes = get_recipes_by_category(game_state.crafting_category)
                    if event.key == pygame.K_ESCAPE:
                        game_state.active_menu = None
                    elif event.key == pygame.K_UP:
                        game_state.selected_craft_index = max(0, game_state.selected_craft_index - 1)
                    elif event.key == pygame.K_DOWN:
                        game_state.selected_craft_index = min(len(recipes) - 1, game_state.selected_craft_index + 1)
                    elif event.key == pygame.K_RETURN:
                        if 0 <= game_state.selected_craft_index < len(recipes):
                            recipe = recipes[game_state.selected_craft_index]
                            from crafting import execute_craft
                            ok, msg, color = execute_craft(recipe, game_state.player, game_state)
                            game_state.add_log(f"[锻造] {msg}", color)
                    elif event.key == pygame.K_TAB:
                        cats = ['all', 'consumable', 'enhance', 'forge', 'material']
                        cur = cats.index(game_state.crafting_category) if game_state.crafting_category in cats else 0
                        game_state.crafting_category = cats[(cur + 1) % len(cats)]
                        game_state.selected_craft_index = 0
                    continue
                
                # ===== 图鉴界面 =====
                if game_state.state == 'game' and game_state.active_menu == 'bestiary':
                    if event.key == pygame.K_ESCAPE:
                        game_state.active_menu = None
                    elif event.key == pygame.K_TAB:
                        tabs = ['enemy', 'boss', 'item']
                        cur = tabs.index(game_state.bestiary_tab) if game_state.bestiary_tab in tabs else 0
                        game_state.bestiary_tab = tabs[(cur + 1) % len(tabs)]
                        game_state.bestiary_scroll = 0
                    elif event.key == pygame.K_f:
                        from bestiary import BESTIARY_FILTER_MODES
                        cur = getattr(game_state, 'bestiary_filter', 'recorded')
                        idx = BESTIARY_FILTER_MODES.index(cur) if cur in BESTIARY_FILTER_MODES else 0
                        game_state.bestiary_filter = BESTIARY_FILTER_MODES[(idx + 1) % len(BESTIARY_FILTER_MODES)]
                        game_state.bestiary_scroll = 0
                    elif event.key == pygame.K_g:
                        dispatch_action('bestiary_region_cycle', game_state, ui, screen, button_click_sound)
                    elif event.key == pygame.K_UP:
                        game_state.bestiary_scroll = max(0, game_state.bestiary_scroll - 1)
                    elif event.key == pygame.K_DOWN:
                        game_state.bestiary_scroll += 1
                    continue

                # ===== 存档槽位界面 =====
                if game_state.state in ('game', 'pause_menu') and game_state.active_menu in ('save_slot', 'load_slot'):
                    import save_manager
                    is_save = (game_state.active_menu == 'save_slot')
                    if is_in_multiplayer(game_state):
                        sel = int(getattr(game_state, 'selected_save_slot', 0) or 0)
                        sel = max(0, min(2, sel))
                        if event.key == pygame.K_ESCAPE:
                            dispatch_action('close_save_slot' if is_save else 'close_load_slot',
                                            game_state, ui, screen, button_click_sound)
                        elif event.key == pygame.K_UP:
                            game_state.selected_save_slot = max(0, sel - 1)
                        elif event.key == pygame.K_DOWN:
                            game_state.selected_save_slot = min(2, sel + 1)
                        elif event.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                            action = ('slot_save_' if is_save else 'slot_load_') + str(sel)
                            dispatch_action(action, game_state, ui, screen, button_click_sound)
                        continue
                    if event.key == pygame.K_ESCAPE:
                        if getattr(game_state, 'previous_state', None) == 'pause_menu' or game_state.state == 'pause_menu':
                            game_state.state = 'pause_menu'
                            game_state.previous_state = None
                        game_state.active_menu = None
                    elif event.key == pygame.K_UP:
                        game_state.selected_save_slot = max(-1, game_state.selected_save_slot - 1)
                    elif event.key == pygame.K_DOWN:
                        game_state.selected_save_slot = min(2, game_state.selected_save_slot + 1)
                    elif event.key == pygame.K_RETURN:
                        if is_save:
                            if game_state.selected_save_slot in (-1, 0, 1, 2):
                                slot_idx = 'auto' if game_state.selected_save_slot == -1 else game_state.selected_save_slot
                                ok, msg_or_path = save_manager.save_game(game_state, slot_idx)
                                if ok:
                                    game_state.add_save_notification("保存成功", (100, 255, 150))
                                    game_state.add_log(f"[存档] 已保存到 {'自动存档' if slot_idx == 'auto' else f'槽位{slot_idx+1}'}", (100, 255, 150))
                                else:
                                    game_state.add_save_notification("保存失败", (255, 120, 120))
                                    game_state.add_log(f"[存档] 保存失败: {msg_or_path}", (255, 120, 120))
                        else:
                            if game_state.selected_save_slot in (-1, 0, 1, 2):
                                slot_idx = 'auto' if game_state.selected_save_slot == -1 else game_state.selected_save_slot
                                ok, msg_or_gs = save_manager.load_game(game_state, slot_idx)
                                if ok:
                                    # load_game 已经对 game_state 做了 in-place 更新
                                    game_state.add_save_notification("读取成功", (100, 200, 255))
                                    game_state.add_log(f"[读档] 已读取 {'自动存档' if slot_idx == 'auto' else f'槽位{slot_idx+1}'}", (100, 200, 255))
                                else:
                                    game_state.add_save_notification("读取失败", (255, 120, 120))
                                    game_state.add_log(f"[读档] 读取失败: {msg_or_gs}", (255, 120, 120))
                    continue

                # ===== 成就界面 =====
                if game_state.state in ('game', 'pause_menu') and game_state.active_menu == 'achievement':
                    import achievements
                    am = achievements.AchievementManager.get()
                    all_ach = am.achievements_for_ui()
                    # 计算分类 Tab 数量
                    groups = OrderedDict()
                    for a in all_ach:
                        cat = a.get('category', '其他')
                        groups.setdefault(cat, []).append(a)
                    cat_count = len(groups) + 1  # +1 for 全部
                    rarity_count = 3
                    # 过滤后的数量（用于索引范围）
                    cat_tab = getattr(game_state, 'ach_cat_tab', 0)
                    rarity_tab = getattr(game_state, 'ach_rarity_tab', 0)
                    tabs_list = ['ALL'] + list(groups.keys())
                    filter_cat = None if cat_tab == 0 else tabs_list[cat_tab]
                    filtered = []
                    for a in all_ach:
                        if filter_cat and a.get('category', '其他') != filter_cat:
                            continue
                        if rarity_tab == 1 and not a['unlocked']:
                            continue
                        if rarity_tab == 2 and a['unlocked']:
                            continue
                        filtered.append(a)
                    cols = 2
                    total_filtered = len(filtered)

                    if event.key == pygame.K_ESCAPE or event.key == pygame.K_a:
                        if getattr(game_state, 'previous_state', None) == 'pause_menu' or game_state.state == 'pause_menu':
                            game_state.state = 'pause_menu'
                            game_state.previous_state = None
                        game_state.active_menu = None
                    # Tab / Q / W 切换分类
                    elif event.key == pygame.K_TAB:
                        mods = pygame.key.get_mods()
                        if mods & pygame.KMOD_SHIFT:
                            game_state.ach_cat_tab = (cat_tab - 1) % cat_count
                        else:
                            game_state.ach_cat_tab = (cat_tab + 1) % cat_count
                        game_state.achievement_scroll = 0
                        game_state.achievement_index = 0
                    elif event.key in (pygame.K_q, pygame.K_COMMA):
                        game_state.ach_rarity_tab = (rarity_tab - 1) % rarity_count
                        game_state.achievement_scroll = 0
                        game_state.achievement_index = 0
                    elif event.key in (pygame.K_w, pygame.K_PERIOD):
                        game_state.ach_rarity_tab = (rarity_tab + 1) % rarity_count
                        game_state.achievement_scroll = 0
                        game_state.achievement_index = 0
                    # 方向键：网格选择（上下左右）
                    elif event.key == pygame.K_UP:
                        idx = getattr(game_state, 'achievement_index', 0)
                        new_idx = max(0, idx - cols)
                        game_state.achievement_index = min(new_idx, max(0, total_filtered - 1))
                        screen_h = screen.get_height()
                        ch = int(screen_h * ACH_CARD_H_FRAC)
                        cy = game_state.achievement_index // cols
                        tt = cy * (ch + ACH_CARD_SEP_Y)
                        game_state.achievement_scroll = max(0, min(game_state.achievement_scroll, tt))
                    elif event.key == pygame.K_DOWN:
                        idx = getattr(game_state, 'achievement_index', 0)
                        new_idx = min(max(0, total_filtered - 1), idx + cols)
                        game_state.achievement_index = new_idx
                        screen_h = screen.get_height()
                        ch = int(screen_h * ACH_CARD_H_FRAC)
                        nr = new_idx // cols
                        tb = (nr + 1) * (ch + ACH_CARD_SEP_Y)
                        # 可视高度 = 3 行 + 2 间距
                        vh = 3 * ch + 2 * ACH_CARD_SEP_Y
                        if tb > game_state.achievement_scroll + vh:
                            game_state.achievement_scroll = tb - vh
                    elif event.key == pygame.K_LEFT:
                        idx = getattr(game_state, 'achievement_index', 0)
                        col = idx % cols
                        if col > 0:
                            game_state.achievement_index = idx - 1
                        else:
                            if idx >= cols:
                                game_state.achievement_index = idx - 1
                    elif event.key == pygame.K_RIGHT:
                        idx = getattr(game_state, 'achievement_index', 0)
                        col = idx % cols
                        if col < cols - 1 and idx + 1 < total_filtered:
                            game_state.achievement_index = idx + 1
                        else:
                            if idx + 1 < total_filtered:
                                game_state.achievement_index = idx + 1
                    elif event.key in (pygame.K_PAGEUP,):
                        game_state.achievement_scroll = max(0, game_state.achievement_scroll - 120)
                    elif event.key in (pygame.K_PAGEDOWN,):
                        game_state.achievement_scroll += 120
                    elif event.key in (pygame.K_HOME,):
                        game_state.achievement_scroll = 0
                        game_state.achievement_index = 0
                    elif event.key in (pygame.K_END,):
                        screen_h = screen.get_height()
                        ch = int(screen_h * ACH_CARD_H_FRAC)
                        rows_needed = (total_filtered + cols - 1) // cols
                        total_h = rows_needed * (ch + ACH_CARD_SEP_Y) - ACH_CARD_SEP_Y
                        game_state.achievement_scroll = max(0, total_h)
                        game_state.achievement_index = max(0, total_filtered - 1)
                    continue

                if game_state.state == 'inventory':
                    from items import use_item, equip_item

                    # 联机赠送装备: 目标选择模态框按键处理
                    if game_state.active_menu == 'gift_target':
                        targets = game_state.get_gift_targets()
                        if event.key == pygame.K_ESCAPE:
                            dispatch_action('gift_target_cancel', game_state, ui, screen, button_click_sound)
                        elif event.key in (pygame.K_UP, pygame.K_w):
                            game_state.gift_target_index = max(0, int(getattr(game_state, 'gift_target_index', 0)) - 1)
                        elif event.key in (pygame.K_DOWN, pygame.K_s):
                            game_state.gift_target_index = min(
                                max(0, len(targets) - 1), int(getattr(game_state, 'gift_target_index', 0)) + 1)
                        elif event.key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE, pygame.K_1):
                            dispatch_action('gift_target_confirm', game_state, ui, screen, button_click_sound)
                        continue

                    inventory = game_state.player.inventory
                    # 与UI显示共用筛选+排序后的列表，避免索引错位
                    display_inventory = game_state.get_display_inventory()

                    filter_buttons = ['all', 'consumable', 'equipment', 'material']

                    if event.key == pygame.K_ESCAPE:
                        game_state.state = 'game'
                        game_state.selected_item_index = -1
                        if game_state.battle_active:
                            game_state.active_menu = 'action'
                    elif event.key == pygame.K_f:
                        current_idx = filter_buttons.index(game_state.inventory_filter)
                        game_state.inventory_filter = filter_buttons[(current_idx + 1) % len(filter_buttons)]
                        game_state.selected_item_index = 0
                        game_state.inventory_page = 0
                    elif event.key == pygame.K_LEFT:
                        game_state.selected_item_index = max(0, game_state.selected_item_index - 1)
                    elif event.key == pygame.K_RIGHT:
                        game_state.selected_item_index = min(len(display_inventory) - 1, game_state.selected_item_index + 1)
                    elif event.key == pygame.K_UP:
                        game_state.selected_item_index = max(0, game_state.selected_item_index - 5)
                    elif event.key == pygame.K_DOWN:
                        game_state.selected_item_index = min(len(display_inventory) - 1, game_state.selected_item_index + 5)
                    elif event.key == pygame.K_PAGEUP:
                        game_state.inventory_page = max(0, game_state.inventory_page - 1)
                    elif event.key == pygame.K_PAGEDOWN:
                        filtered_count = len(display_inventory)
                        total_pages = max(1, (filtered_count + game_state.items_per_page - 1) // game_state.items_per_page)
                        game_state.inventory_page = min(total_pages - 1, game_state.inventory_page + 1)
                    elif event.key == pygame.K_1:
                        if game_state.selected_item_index >= 0 and game_state.selected_item_index < len(display_inventory):
                            item = display_inventory[game_state.selected_item_index]
                            if item.get('type') == 'consumable':
                                dispatch_action('inventory_use', game_state, ui, screen, button_click_sound)
                                game_state.selected_item_index = max(0, min(game_state.selected_item_index, len(display_inventory) - 2))
                            elif item.get('type') == 'equipment':
                                dispatch_action('inventory_equip', game_state, ui, screen, button_click_sound)
                                game_state.selected_item_index = max(0, min(game_state.selected_item_index, len(display_inventory) - 2))
                    elif event.key == pygame.K_g:
                        from action_dispatch import dismantle_inventory_selection
                        dismantle_inventory_selection(game_state)
                    elif event.key == pygame.K_t:
                        dispatch_action('inventory_gift_open', game_state, ui, screen, button_click_sound)
                    elif event.key == pygame.K_d:
                        if game_state.selected_item_index >= 0 and game_state.selected_item_index < len(display_inventory):
                            item = display_inventory[game_state.selected_item_index]
                            dispatch_action('inventory_discard', game_state, ui, screen, button_click_sound)
                            game_state.selected_item_index = max(0, min(game_state.selected_item_index, len(display_inventory) - 2))
                    continue
                
                # 商店界面处理
                if game_state.state == 'shop':
                    total_items = len(game_state.shop_inventory)
                    per_page = 24
                    
                    # Tab切换：普通商店/拍卖行/黑市
                    if event.key == pygame.K_TAB:
                        if not hasattr(game_state, 'shop_tab'):
                            game_state.shop_tab = 'normal'
                        tabs = ['normal', 'auction', 'blackmarket']
                        idx = tabs.index(game_state.shop_tab) if game_state.shop_tab in tabs else 0
                        game_state.shop_tab = tabs[(idx + 1) % len(tabs)]
                        game_state.selected_auction_index = 0
                        game_state.selected_bm_index = 0
                        game_state.selected_shop_index = 0
                        tab_names = {'normal': '普通商店', 'auction': '拍卖行', 'blackmarket': '黑市商人'}
                        game_state.add_log(f"[{tab_names[game_state.shop_tab]}]", (255, 215, 0))
                        continue
                    
                    current_tab = getattr(game_state, 'shop_tab', 'normal')
                    
                    if current_tab == 'auction':
                        # 拍卖行操作
                        if event.key == pygame.K_ESCAPE:
                            game_state.state = 'game'
                        elif event.key == pygame.K_UP:
                            game_state.selected_auction_index = max(0, game_state.selected_auction_index - 1)
                        elif event.key == pygame.K_DOWN:
                            game_state.selected_auction_index = min(len(game_state.auction_items) - 1, game_state.selected_auction_index + 1)
                        elif event.key == pygame.K_RETURN:
                            dispatch_action('auction_buy', game_state, ui, screen, button_click_sound)
                        continue
                    
                    if current_tab == 'blackmarket':
                        # 黑市操作
                        if event.key == pygame.K_ESCAPE:
                            game_state.state = 'game'
                        elif event.key == pygame.K_UP:
                            from auction import get_black_market_items
                            game_state.selected_bm_index = max(0, game_state.selected_bm_index - 1)
                        elif event.key == pygame.K_DOWN:
                            from auction import get_black_market_items
                            game_state.selected_bm_index = min(len(get_black_market_items()) - 1, game_state.selected_bm_index + 1)
                        elif event.key == pygame.K_RETURN:
                            dispatch_action('bm_trade', game_state, ui, screen, button_click_sound)
                        continue
                    
                    # 普通商店操作
                    if event.key == pygame.K_ESCAPE:
                        game_state.state = 'game'
                    elif event.key == pygame.K_LEFT:
                        game_state.selected_shop_index = max(0, game_state.selected_shop_index - 1)
                    elif event.key == pygame.K_RIGHT:
                        game_state.selected_shop_index = min(total_items - 1, game_state.selected_shop_index + 1)
                    elif event.key == pygame.K_UP:
                        game_state.selected_shop_index = max(0, game_state.selected_shop_index - 8)
                    elif event.key == pygame.K_DOWN:
                        game_state.selected_shop_index = min(total_items - 1, game_state.selected_shop_index + 8)
                    elif event.key == pygame.K_PAGEUP:
                        game_state.shop_page = max(0, game_state.shop_page - 1)
                        game_state.selected_shop_index = game_state.shop_page * per_page
                    elif event.key == pygame.K_PAGEDOWN:
                        total_pages = max(1, (total_items + per_page - 1) // per_page)
                        game_state.shop_page = min(total_pages - 1, game_state.shop_page + 1)
                        game_state.selected_shop_index = min(total_items - 1, game_state.shop_page * per_page)
                    elif event.key == pygame.K_r:
                        dispatch_action('shop_refresh', game_state, ui, screen, button_click_sound)
                    elif event.key == pygame.K_RETURN or event.key == pygame.K_1:
                        dispatch_action('shop_buy', game_state, ui, screen, button_click_sound)
                    game_state.shop_page = max(0, game_state.selected_shop_index // per_page) if total_items else 0
                    continue
                
                # ESC暂停菜单处理
                if game_state.state == 'pause_menu':
                    menu_options = PAUSE_MENU_OPTIONS
                    if event.key == pygame.K_DOWN:
                        game_state.pause_menu_selection = (game_state.pause_menu_selection + 1) % len(menu_options)
                    elif event.key == pygame.K_UP:
                        game_state.pause_menu_selection = (game_state.pause_menu_selection - 1) % len(menu_options)
                    elif event.key == pygame.K_RETURN:
                        selected_option = menu_options[game_state.pause_menu_selection]
                        if selected_option == 'quit':
                            game_state.record_mode_result()
                            game_state.running = False
                        else:
                            # 与鼠标点击共用同一套处理逻辑(含联机存档限制/返回主菜单断开会话)
                            dispatch_action(f'pause_menu_{selected_option}', game_state, ui, screen, button_click_sound)
                    elif event.key == pygame.K_ESCAPE:
                        game_state.state = 'game'
                        if game_state.battle_active and not game_state.active_menu:
                            game_state.active_menu = 'action'
                    continue
                
                # 联机聊天: 战斗中按 T 打开（避免与 Enter 执行行动冲突），探索时 Enter/T 均可
                if is_chat_open_key(game_state, event):
                    dispatch_action('chat_open', game_state, ui, screen, button_click_sound)
                    continue

                # 战斗子菜单处理（委托给 CombatLoop）
                if combat_loop.is_in_battle_menu():
                    if combat_loop.handle_event(event):
                        continue

                # 游戏中按ESC打开暂停菜单（但不在room_select/random_event/crafting/bestiary等弹层时）
                if game_state.state == 'game' and event.key == pygame.K_ESCAPE:
                    if game_state.active_menu in ('crafting', 'bestiary'):
                        game_state.active_menu = None
                    elif game_state.active_menu in ('room_select', 'random_event'):
                        pass  # 不允许ESC跳过房间选择和随机事件
                    elif game_state.active_menu == 'random_event_result':
                        game_state.close_event_result()
                    elif game_state.active_menu == 'player_list':
                        game_state.active_menu = None
                        if getattr(game_state, 'previous_state', None) == 'pause_menu':
                            game_state.state = 'pause_menu'
                            game_state.previous_state = None
                    elif game_state.active_menu in ('player_status', 'equipment', 'talent', 'save_slot', 'load_slot', 'achievement', 'runes', 'world_map'):
                        if game_state.active_menu == 'player_status' and getattr(game_state, 'relic_overview_open', False):
                            game_state.relic_overview_open = False
                        elif game_state.equip_confirm_dialog:
                            game_state.equip_confirm_dialog = None
                        else:
                            game_state.active_menu = None
                            game_state.relic_overview_open = False
                    else:
                        game_state.state = 'pause_menu'
                        game_state.pause_menu_selection = 0
                    continue
                
                if game_state.game_over:
                    if event.key == pygame.K_r:
                        # 重新开始：联机时先断开当前会话再回到干净主菜单
                        dispatch_action('game_restart', game_state, ui, screen, button_click_sound)
                    elif event.key == pygame.K_t:
                        if is_in_multiplayer(game_state):
                            game_state.add_log("[转生] 联机模式不支持转生", (255, 180, 80))
                            continue
                        # 转生
                        try:
                            from rebirth import can_rebirth, execute_rebirth
                            if can_rebirth(game_state):
                                success, msg = execute_rebirth(game_state)
                                color = (255, 200, 100) if success else (255, 100, 100)
                                game_state.add_log(msg, color)
                            else:
                                game_state.add_log("需要到达第9层才能转生", (255, 100, 100))
                        except Exception as e:
                            game_state.add_log(f"转生失败: {e}", (255, 100, 100))
                    continue
                
                if not game_state.battle_active and game_state.state == 'game':
                    if event.key == pygame.K_SPACE:
                        # 联机时探索指令交由权威主机统一掷骰并广播, 避免各端各自刷出不同怪物
                        dispatch_action('explore_step', game_state, ui, screen, button_click_sound)
                        if game_state.battle_active:
                            combat_loop.reset()  # 重置战斗循环状态
                    elif event.key == pygame.K_f and getattr(game_state, 'last_battle_was_region', False):
                        dispatch_action('explore_again', game_state, ui, screen, button_click_sound)
                        if game_state.battle_active:
                            combat_loop.reset()
                    elif event.key == pygame.K_i:
                        game_state.state = 'inventory'
                        game_state.selected_item_index = 0
                        game_state.inventory_page = 0
                    elif event.key == pygame.K_m:
                        dispatch_action('explore_shop', game_state, ui, screen, button_click_sound)
                    elif event.key == pygame.K_e:
                        game_state.active_menu = 'equipment'
                        game_state.equip_notice_text = ''
                    elif event.key == pygame.K_t:
                        game_state.active_menu = 'talent'
                        game_state.talent_branch_index = 0
                    elif event.key == pygame.K_k:
                        game_state.active_menu = 'skill_manage'
                        game_state.skill_notice_text = ''
                        game_state.skill_reset_confirm = False
                    elif event.key == pygame.K_j:
                        game_state.active_menu = 'class_advance'
                        game_state.class_notice_text = ''
                        game_state.class_advance_confirm = False
                    elif event.key == pygame.K_n:
                        game_state.active_menu = 'village'
                        game_state.in_village = True
                        game_state.village_notice_text = ''
                        game_state.village_inv_page = 0
                        game_state.village_storage_page = 0
                        game_state.ensure_village_quest()
                    elif event.key == pygame.K_s:
                        game_state.active_menu = 'player_status'
                        game_state.relic_overview_open = False
                        game_state.status_equip_scroll = 0
                    elif event.key == pygame.K_c:
                        game_state.active_menu = 'crafting'
                        game_state.crafting_category = 'all'
                        game_state.selected_craft_index = 0
                        game_state.crafting_scroll = 0
                    elif event.key == pygame.K_r and game_state.active_menu == 'world_map':
                        dispatch_action('map_open_exchange', game_state, ui, screen, button_click_sound)
                    elif (game_state.active_menu == 'region_exchange'
                          and event.key in (pygame.K_1, pygame.K_2, pygame.K_3,
                                            pygame.K_KP1, pygame.K_KP2, pygame.K_KP3)):
                        idx = {pygame.K_1: 0, pygame.K_2: 1, pygame.K_3: 2,
                               pygame.K_KP1: 0, pygame.K_KP2: 1, pygame.K_KP3: 2}[event.key]
                        dispatch_action(f'region_exchange_offer_{idx}', game_state, ui, screen, button_click_sound)
                    elif event.key == pygame.K_r and game_state.active_menu == 'player_status':
                        dispatch_action('toggle_relic_overview', game_state, ui, screen, button_click_sound)
                    elif event.key == pygame.K_r and game_state.active_menu not in ('talent', 'rebirth', 'region_exchange', 'world_map', 'player_status'):
                        game_state.active_menu = 'runes'
                        game_state.rune_page = 0
                        game_state.rune_notice_text = ''
                    elif event.key == pygame.K_g and game_state.active_menu not in ('talent', 'rebirth'):
                        from world_map import is_map_unlocked, MAP_UNLOCK_FLOOR
                        if is_map_unlocked(game_state):
                            game_state.active_menu = 'world_map'
                            game_state.map_notice_text = ''
                        else:
                            game_state.add_log(f"到达第 {MAP_UNLOCK_FLOOR} 层后解锁世界地图", (255, 180, 80))
                    elif event.key == pygame.K_b:
                        game_state.active_menu = 'bestiary'
                        game_state.bestiary_tab = 'enemy'
                        game_state.bestiary_scroll = 0
                        game_state.bestiary_filter = 'recorded'
                    elif event.key == pygame.K_F5:
                        if is_in_multiplayer(game_state) and getattr(game_state, 'multiplayer_role', None) != 'host':
                            game_state.add_log("[联机存档] 仅房主可以保存联机存档", (255, 180, 80))
                        else:
                            game_state.active_menu = 'save_slot'
                            game_state.selected_save_slot = 0
                    elif event.key == pygame.K_F9:
                        if is_in_multiplayer(game_state) and getattr(game_state, 'multiplayer_role', None) != 'host':
                            game_state.add_log("[联机读档] 仅房主可以读取联机存档", (255, 180, 80))
                        else:
                            game_state.active_menu = 'load_slot'
                            game_state.selected_save_slot = 0
                    elif event.key == pygame.K_a:
                        game_state.active_menu = 'achievement'
                        game_state.achievement_scroll = 0
                    elif event.key == pygame.K_v:
                        game_state.active_menu = 'rebirth'
                    elif event.key == pygame.K_h:
                        game_state.help_prev_state = game_state.state
                        game_state.state = 'help'
                    elif event.key == pygame.K_TAB and game_state.active_menu == 'player_status':
                        game_state.status_detail_view = not getattr(game_state, 'status_detail_view', False)
                    elif (game_state.active_menu == 'player_list' and is_in_multiplayer(game_state)
                          and event.key in (pygame.K_LEFT, pygame.K_RIGHT, pygame.K_RETURN,
                                            pygame.K_KP_ENTER, pygame.K_1, pygame.K_2,
                                            pygame.K_3, pygame.K_4)):
                        # 玩家列表: 互赠金币操作
                        if event.key == pygame.K_LEFT:
                            dispatch_action('gift_gold_dec', game_state, ui, screen, button_click_sound)
                        elif event.key == pygame.K_RIGHT:
                            dispatch_action('gift_gold_inc', game_state, ui, screen, button_click_sound)
                        elif event.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                            dispatch_action('gift_gold_confirm', game_state, ui, screen, button_click_sound)
                        else:
                            dispatch_action(f'gift_target_pick_{event.key - pygame.K_1}',
                                            game_state, ui, screen, button_click_sound)
                    elif (game_state.active_menu == 'runes'
                          and getattr(game_state, 'rune_gift_pending_index', -1) >= 0
                          and event.key == pygame.K_ESCAPE):
                        dispatch_action('rune_gift_cancel', game_state, ui, screen, button_click_sound)
                    elif game_state.active_menu == 'story' and event.key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE):
                        dispatch_action('story_continue', game_state, ui, screen, button_click_sound)
                    elif event.key == pygame.K_ESCAPE and game_state.active_menu in ['player_status', 'player_list', 'equipment', 'talent', 'skill_manage', 'class_advance', 'village', 'village_storage', 'npc_dialogue', 'story', 'ending_gallery', 'save_slot', 'load_slot', 'achievement', 'rebirth', 'bestiary', 'crafting', 'runes', 'world_map', 'region_exchange', 'room_select', 'random_event']:
                        if game_state.active_menu == 'story':
                            game_state.finish_story()
                        elif game_state.active_menu == 'ending_gallery':
                            game_state.active_menu = 'village'
                            game_state.in_village = True
                        elif game_state.active_menu == 'player_status' and getattr(game_state, 'relic_overview_open', False):
                            game_state.relic_overview_open = False
                        elif game_state.equip_confirm_dialog:
                            game_state.equip_confirm_dialog = None
                        elif game_state.active_menu == 'region_exchange':
                            game_state.active_menu = 'world_map'
                        elif game_state.active_menu == 'npc_dialogue':
                            game_state.active_menu = 'village'
                            game_state.in_village = True
                            game_state.npc_dialogue_stage = 'greeting'
                            game_state.npc_notice_text = ''
                            game_state.npc_pending_blessing = None
                            game_state.npc_divination_cards = []
                        elif game_state.active_menu == 'village_storage':
                            game_state.active_menu = 'village'
                            game_state.in_village = True
                            game_state.village_notice_text = ''
                        else:
                            game_state.active_menu = None
                            game_state.relic_overview_open = False
                            game_state.skill_reset_confirm = False
                            game_state.class_advance_confirm = False
                            game_state.in_village = False
                            if getattr(game_state, 'previous_state', None) == 'pause_menu':
                                game_state.state = 'pause_menu'
                                game_state.previous_state = None

                    # 天赋界面按键处理
                    if game_state.active_menu == 'talent':
                        from talents import TALENT_TREES
                        branch_keys = list(TALENT_TREES.keys())
                        bi = getattr(game_state, 'talent_branch_index', 0)
                        # 除 R 外的任意按键取消重置确认
                        if event.key != pygame.K_r:
                            game_state.talent_reset_confirm = False
                        # Tab切换分支
                        if event.key == pygame.K_TAB:
                            bi = (bi + 1) % len(branch_keys)
                            game_state.talent_branch_index = bi
                        # 数字键1-9升级天赋（1-8普通天赋，9终极天赋；支持主键盘与小键盘）
                        talent_keys = [pygame.K_1, pygame.K_2, pygame.K_3, pygame.K_4,
                                       pygame.K_5, pygame.K_6, pygame.K_7, pygame.K_8, pygame.K_9,
                                       pygame.K_KP1, pygame.K_KP2, pygame.K_KP3, pygame.K_KP4,
                                       pygame.K_KP5, pygame.K_KP6, pygame.K_KP7, pygame.K_KP8, pygame.K_KP9]
                        for i, k in enumerate(talent_keys):
                            if event.key == k:
                                idx = i % 9
                                branch = TALENT_TREES[branch_keys[bi]]
                                if idx == 8:
                                    talent = branch.get('ultimate')
                                elif idx < len(branch['talents']):
                                    talent = branch['talents'][idx]
                                else:
                                    talent = None
                                if talent:
                                    dispatch_action(f'talent_learn_{bi}_{idx}', game_state, ui, screen, button_click_sound)
                        # R 重置天赋（需二次确认；费用与UI共用 talents.get_reset_cost）
                        if event.key == pygame.K_r:
                            dispatch_action('talent_reset', game_state, ui, screen, button_click_sound)
                        # 空格返回
                        if event.key == pygame.K_SPACE:
                            game_state.active_menu = None
                    
                    # 职业进阶界面按键处理
                    if game_state.active_menu == 'class_advance':
                        if event.key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE):
                            dispatch_action('class_advance_confirm', game_state, ui, screen, button_click_sound)
                        elif event.key == pygame.K_ESCAPE:
                            game_state.active_menu = None
                            game_state.class_advance_confirm = False
                        continue

                    # 转生界面按键处理
                    if game_state.active_menu == 'rebirth':
                        if event.key == pygame.K_ESCAPE or event.key == pygame.K_SPACE:
                            game_state.active_menu = None
                        elif event.key == pygame.K_r:
                            if is_in_multiplayer(game_state):
                                game_state.add_log("[转生] 联机模式不支持转生", (255, 180, 80))
                                continue
                            # 执行转生
                            try:
                                from rebirth import can_rebirth, execute_rebirth
                                if can_rebirth(game_state):
                                    success, msg = execute_rebirth(game_state)
                                    color = (255, 200, 100) if success else (255, 100, 100)
                                    game_state.add_log(msg, color)
                                    if success:
                                        game_state.active_menu = None
                                else:
                                    from rebirth import REBIRTH_MIN_FLOOR
                                    game_state.add_log(f"需要到达第{REBIRTH_MIN_FLOOR}层才能转生", (255, 100, 100))
                            except Exception as e:
                                game_state.add_log(f"转生失败: {e}", (255, 100, 100))
                        else:
                            # 数字键购买增益
                            if is_in_multiplayer(game_state):
                                game_state.add_log("[转生] 联机模式不支持转生商店", (255, 180, 80))
                                continue
                            num_keys = [pygame.K_1, pygame.K_2, pygame.K_3, pygame.K_4, pygame.K_5,
                                        pygame.K_6, pygame.K_7, pygame.K_8, pygame.K_9, pygame.K_0]
                            for i, k in enumerate(num_keys):
                                if event.key == k and i < 10:
                                    try:
                                        from rebirth import REBIRTH_PERKS, buy_perk
                                        if i < len(REBIRTH_PERKS):
                                            success, msg = buy_perk(game_state, REBIRTH_PERKS[i]['id'])
                                            color = (255, 215, 0) if success else (255, 100, 100)
                                            game_state.add_log(f"[转生] {msg}", color)
                                    except Exception as e:
                                        game_state.add_log(f"购买失败: {e}", (255, 100, 100))
                                    break
        
        delta_time_s = clock.tick(FPS) / 1000.0
        delta_time_ms = int(delta_time_s * 1000)
        delta_time = delta_time_s
        fps = 1.0 / delta_time if delta_time > 0 else 0
        
        if game_state.show_save_notification:
            if pygame.time.get_ticks() - game_state.save_notification_time > 2000:
                game_state.show_save_notification = False
        
        # save_notification_text 倒计时过期（屏幕顶部通知）
        game_state.tick_save_notification(delta_time_ms)
        
        current_time = pygame.time.get_ticks()
        if game_state.settings.get('auto_save', True):
            if current_time - last_save_time >= auto_save_interval:
                save_settings(game_state.settings)
                # 自动保存游戏进度（如果游戏已经开始；联机中不写入本地自动存档）
                if (not is_in_multiplayer(game_state)) and getattr(game_state, 'player', None) \
                        and game_state.state in ('game', 'pause_menu'):
                    try:
                        import save_manager
                        save_manager.save_game(game_state, 'auto')
                    except Exception:
                        pass
                last_save_time = current_time
        
        try:
            from music_manager import get_music_manager
            get_music_manager().tick(game_state)
        except Exception:
            pass
        try:
            from multiplayer_session import tick_multiplayer_reconnect
            tick_multiplayer_reconnect(game_state)
        except Exception:
            pass
        try:
            if game_state.state == 'game' and not game_state.battle_active:
                game_state.check_pending_story()
        except Exception:
            pass
        ui.render(game_state, delta_time, fps)
        update_pointer_cursor(ui, game_state, cursor_state)
        ui.draw_multiplayer_reconnect_overlay(game_state)
        sync_ime_candidate_rect(game_state, ui)
        ui.draw_button_feedback(getattr(ui, 'mouse_pos', None))
        ui.draw_fade_overlay()
        pygame.display.flip()
    
    # 退出前确保图鉴数据写入磁盘
    try:
        from bestiary import BestiaryManager
        BestiaryManager.get().flush()
    except Exception:
        pass
    try:
        from music_manager import get_music_manager
        get_music_manager().shutdown()
    except Exception:
        pass
    pygame.quit()
    sys.exit()

if __name__ == "__main__":
    main()
