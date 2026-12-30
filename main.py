import pygame
import sys
import os
from collections import OrderedDict
from settings import SCREEN_WIDTH, SCREEN_HEIGHT, FPS, SCREEN_SIZES, WINDOW_MODES, PATHS, MIN_WINDOW_WIDTH, MIN_WINDOW_HEIGHT
from game_state import GameState
from ui import UIRenderer, ACH_CARD_H_FRAC, ACH_CARD_SEP_Y, ACH_COLS
from combat import CombatSystem
from utils import load_settings, save_settings, reset_settings
import character
from action_dispatch import dispatch_action, update_hover_selection, handle_mouse_wheel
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

def main():
    pygame.init()
    pygame.mixer.init()
    
    screen = pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.RESIZABLE)
    pygame.display.set_caption("肉鸽RPG")
    
    icon_path = os.path.join(PATHS['UI'], 'icon.png')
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
            print(f"成功加载按钮点击音效: {click_sound_path}")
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
                            slider_rect = getattr(ui, 'settings_slider_rect', None)
                            track = getattr(ui, 'settings_slider_track', None)
                            if slider_rect and track and slider_rect.collidepoint(mouse_pos):
                                slider_x, slider_width = track
                                ratio = (mouse_pos[0] - slider_x) / max(1, slider_width)
                                value = max(0, min(100, int(round(ratio * 20) * 5)))
                                game_state.settings['sound_volume'] = value
                                game_state.settings_selection = 0
                                apply_volume_settings(game_state.settings)
                                if button_click_sound:
                                    button_click_sound.set_volume(value / 100.0)
                                    button_click_sound.play()
                                handled = True
                        for button in ([] if handled else ui.buttons):
                            if button['rect'].collidepoint(mouse_pos):
                                if button_click_sound:
                                    button_click_sound.play()
                                ui.set_pressed(button['action'])
                                dispatch_action(button['action'], game_state, ui, screen, button_click_sound)
                                handled = True
                                break
                    if not handled and combat_loop.is_in_battle_menu():
                        combat_loop.handle_event(event)
            elif event.type == pygame.MOUSEBUTTONUP:
                if event.button == 1:
                    ui.clear_pressed()
                            
            elif event.type == pygame.KEYDOWN:
                # 通关结局界面处理
                if game_state.state == 'ending':
                    if event.key in (pygame.K_RETURN, pygame.K_KP_ENTER,
                                     pygame.K_SPACE, pygame.K_ESCAPE):
                        game_state.close_ending()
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
                        elif selected_option == 'chaos':
                            game_state.game_mode = 'chaos'
                            game_state.state = 'class_select'
                            game_state.selected_class = 0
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
                    if game_state.reset_confirm:
                        if event.key == pygame.K_y:
                            game_state.settings = reset_settings()
                            game_state.settings_selection = 0
                            game_state.reset_confirm = False
                            apply_volume_settings(game_state.settings)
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
                    
                    settings_items = [
                        {'key': 'sound_volume', 'type': 'slider'},
                        {'key': 'text_speed', 'type': 'choice'},
                        {'key': 'difficulty', 'type': 'choice'},
                        {'key': 'screen_size', 'type': 'screen_size'},
                        {'key': 'show_fps', 'type': 'toggle'},
                        {'key': 'battle_animation', 'type': 'toggle'},
                        {'key': 'auto_save', 'type': 'toggle'},
                        {'key': 'show_tips', 'type': 'toggle'},
                    ]
                    total_items = len(settings_items) + 3  # +3 for save, reset, and back buttons
                    
                    if event.key == pygame.K_DOWN:
                        game_state.settings_selection = (game_state.settings_selection + 1) % total_items
                        if game_state.settings_selection < len(settings_items):
                            item_height = 45 + 15
                            visible_height = ui.height - 180 - 130
                            max_scroll = max(0, len(settings_items) * item_height - visible_height)
                            target_scroll = game_state.settings_selection * item_height - visible_height // 2
                            if not hasattr(game_state, 'settings_scroll'):
                                game_state.settings_scroll = 0
                            game_state.settings_scroll = max(0, min(max_scroll, target_scroll))
                    elif event.key == pygame.K_UP:
                        game_state.settings_selection = (game_state.settings_selection - 1) % total_items
                        if game_state.settings_selection < len(settings_items):
                            item_height = 45 + 15
                            target_scroll = game_state.settings_selection * item_height - 60
                            if not hasattr(game_state, 'settings_scroll'):
                                game_state.settings_scroll = 0
                            game_state.settings_scroll = max(0, game_state.settings_scroll)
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
                                if key == 'sound_volume':
                                    # 音量调整立即生效, 方便实时试听
                                    apply_volume_settings(game_state.settings)
                                    if button_click_sound:
                                        button_click_sound.set_volume(new_value / 100.0)
                            elif item['type'] == 'choice':
                                if key == 'text_speed':
                                    options = ['slow', 'normal', 'fast']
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
                            elif item['type'] == 'screen_size':
                                max_size = len(SCREEN_SIZES) - 1
                                try:
                                    current = int(value) if value is not None else 1
                                except (ValueError, TypeError):
                                    current = 1
                                if event.key == pygame.K_RIGHT:
                                    new_idx = min(max_size, current + 1)
                                else:
                                    new_idx = max(0, current - 1)
                                game_state.settings[key] = new_idx
                            
                            elif item['type'] == 'toggle':
                                game_state.settings[key] = not value if value is not None else True
                    elif event.key == pygame.K_RETURN:
                        if game_state.settings_selection == len(settings_items):
                            # 保存按钮 - 保存设置并应用界面大小设置
                            game_state.normalize_settings_difficulty()
                            save_settings(game_state.settings)
                            apply_volume_settings(game_state.settings)
                            if button_click_sound:
                                button_click_sound.set_volume(game_state.settings.get('sound_volume', 100) / 100.0)
                            new_size_index = game_state.settings.get('screen_size', 1)
                            size = SCREEN_SIZES[new_size_index]
                            screen = pygame.display.set_mode((size['width'], size['height']), pygame.RESIZABLE)
                            ui.screen = screen
                            ui.resize(size['width'], size['height'])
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
                            game_state.select_class(game_state.selected_class)
                    elif event.key == pygame.K_ESCAPE:
                        game_state.state = 'main_menu'
                    continue
                
                # ===== 房间选择界面 =====
                if game_state.state == 'game' and game_state.active_menu == 'room_select':
                    if event.key == pygame.K_LEFT:
                        game_state.selected_room_index = max(0, game_state.selected_room_index - 1)
                    elif event.key == pygame.K_RIGHT:
                        game_state.selected_room_index = min(len(game_state.room_choices) - 1, game_state.selected_room_index + 1)
                    elif event.key == pygame.K_RETURN:
                        game_state.select_room(game_state.selected_room_index)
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
                                game_state.resolve_random_event(idx)
                                game_state.selected_room_index = 0
                        elif event.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                            game_state.resolve_random_event(game_state.selected_room_index)
                            game_state.selected_room_index = 0
                    continue

                # ===== 随机事件结果确认界面 =====
                if game_state.state == 'game' and game_state.active_menu == 'random_event_result':
                    if event.key in (pygame.K_RETURN, pygame.K_KP_ENTER,
                                     pygame.K_SPACE, pygame.K_ESCAPE):
                        game_state.close_event_result()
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
                        cats = ['all', 'consumable', 'enhance', 'forge']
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
                    elif event.key == pygame.K_UP:
                        game_state.bestiary_scroll = max(0, game_state.bestiary_scroll - 1)
                    elif event.key == pygame.K_DOWN:
                        game_state.bestiary_scroll += 1
                    continue

                # ===== 存档槽位界面 =====
                if game_state.state in ('game', 'pause_menu') and game_state.active_menu in ('save_slot', 'load_slot'):
                    import save_manager
                    is_save = (game_state.active_menu == 'save_slot')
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
                                success, message = use_item(game_state.player, item)
                                if success:
                                    game_state.add_log(message, (100, 255, 100))
                                    if item.get('quantity', 1) > 1:
                                        item['quantity'] -= 1
                                    else:
                                        inventory.remove(item)
                                        game_state.selected_item_index = max(0, min(game_state.selected_item_index, len(display_inventory) - 2))
                                    if game_state.battle_active:
                                        from action_dispatch import finish_battle_inventory_action
                                        finish_battle_inventory_action(game_state)
                            elif item.get('type') == 'equipment':
                                success, message = equip_item(game_state.player, item)
                                if success:
                                    game_state.add_log(message, (100, 200, 255))
                                    inventory.remove(item)
                                    game_state.selected_item_index = max(0, min(game_state.selected_item_index, len(display_inventory) - 2))
                                    if game_state.battle_active:
                                        from action_dispatch import finish_battle_inventory_action
                                        finish_battle_inventory_action(game_state)
                                else:
                                    game_state.add_log(f"装备失败: {message}", (255, 120, 120))
                    elif event.key == pygame.K_g:
                        from action_dispatch import dismantle_inventory_selection
                        dismantle_inventory_selection(game_state)
                    elif event.key == pygame.K_d:
                        if game_state.selected_item_index >= 0 and game_state.selected_item_index < len(display_inventory):
                            item = display_inventory[game_state.selected_item_index]
                            from items import item_text_label
                            game_state.add_log(f"丢弃了 {item_text_label(item)}", (255, 150, 100))
                            inventory.remove(item)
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
                            success, msg = game_state.buy_auction_item(game_state.selected_auction_index)
                            color = (100, 255, 100) if success else (255, 120, 120)
                            game_state.add_log(msg, color)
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
                            success, msg = game_state.execute_black_market_purchase(game_state.selected_bm_index)
                            color = (255, 100, 100) if success else (150, 150, 150)
                            game_state.add_log(msg, color)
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
                        REFRESH_COST = 500
                        if game_state.player.gold < REFRESH_COST:
                            game_state.add_log(f"金币不足，刷新需要{REFRESH_COST}金币", (255, 120, 120))
                        else:
                            game_state.player.gold -= REFRESH_COST
                            game_state.refresh_shop()
                            game_state.add_log(f"商店货物已刷新（消耗{REFRESH_COST}金币）", (255, 215, 0))
                    elif event.key == pygame.K_RETURN or event.key == pygame.K_1:
                        success, message = game_state.buy_shop_item(game_state.selected_shop_index)
                        if not success:
                            game_state.add_log(message, (255, 120, 120))
                    game_state.shop_page = max(0, game_state.selected_shop_index // per_page) if total_items else 0
                    continue
                
                # ESC暂停菜单处理
                if game_state.state == 'pause_menu':
                    menu_options = ['continue', 'save', 'load', 'achievement', 'status', 'settings', 'main_menu', 'quit']
                    if event.key == pygame.K_DOWN:
                        game_state.pause_menu_selection = (game_state.pause_menu_selection + 1) % len(menu_options)
                    elif event.key == pygame.K_UP:
                        game_state.pause_menu_selection = (game_state.pause_menu_selection - 1) % len(menu_options)
                    elif event.key == pygame.K_RETURN:
                        selected_option = menu_options[game_state.pause_menu_selection]
                        if selected_option == 'continue':
                            game_state.state = 'game'
                            if game_state.battle_active and not game_state.active_menu:
                                game_state.active_menu = 'action'
                        elif selected_option == 'save':
                            game_state.previous_state = 'pause_menu'
                            game_state.state = 'game'
                            game_state.active_menu = 'save_slot'
                            game_state.selected_save_slot = 0
                        elif selected_option == 'load':
                            game_state.previous_state = 'pause_menu'
                            game_state.state = 'game'
                            game_state.active_menu = 'load_slot'
                            game_state.selected_save_slot = 0
                        elif selected_option == 'achievement':
                            game_state.previous_state = 'pause_menu'
                            game_state.state = 'game'
                            game_state.active_menu = 'achievement'
                            game_state.achievement_scroll = 0
                        elif selected_option == 'status':
                            game_state.previous_state = 'pause_menu'
                            game_state.state = 'game'
                            game_state.active_menu = 'player_status'
                        elif selected_option == 'settings':
                            game_state.normalize_settings_difficulty()
                            game_state.previous_state = 'pause_menu'
                            game_state.state = 'settings'
                            game_state.settings_selection = 0
                            game_state.original_settings = game_state.settings.copy()
                        elif selected_option == 'main_menu':
                            # 保留转生进度(解锁的刺客/困难难度/混沌模式不会丢失)
                            game_state.reset_to_main_menu()
                        elif selected_option == 'quit':
                            game_state.record_mode_result()
                            game_state.running = False
                    elif event.key == pygame.K_ESCAPE:
                        game_state.state = 'game'
                        if game_state.battle_active and not game_state.active_menu:
                            game_state.active_menu = 'action'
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
                    elif game_state.active_menu in ('player_status', 'equipment', 'talent', 'save_slot', 'load_slot', 'achievement', 'runes', 'world_map'):
                        if game_state.equip_confirm_dialog:
                            game_state.equip_confirm_dialog = None
                        else:
                            game_state.active_menu = None
                    else:
                        game_state.state = 'pause_menu'
                        game_state.pause_menu_selection = 0
                    continue
                
                if game_state.game_over:
                    if event.key == pygame.K_r:
                        game_state.record_mode_result()
                        game_state = GameState()
                        combat_loop = CombatLoop(game_state)
                        game_state.set_combat_loop(combat_loop)
                    elif event.key == pygame.K_t:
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
                        # 地区刷怪时直接进入战斗, 不触发随机事件
                        in_region = False
                        try:
                            from world_map import get_active_region_id
                            in_region = get_active_region_id(game_state) != 'main'
                        except Exception:
                            in_region = False
                        from random_events import should_trigger_event
                        if (not in_region) and should_trigger_event(
                            game_state.dungeon_floor,
                            game_state.enemies_defeated_floor,
                            game_state.enemies_per_floor,
                            event_already_triggered=game_state.event_choices_made > 0,
                        ):
                            game_state.trigger_random_event()
                        else:
                            game_state.start_battle()
                            combat_loop.reset()  # 重置战斗循环状态
                    elif event.key == pygame.K_i:
                        game_state.state = 'inventory'
                        game_state.selected_item_index = 0
                        game_state.inventory_page = 0
                    elif event.key == pygame.K_m:
                        if not game_state.shop_inventory:
                            game_state.refresh_shop()
                        game_state.state = 'shop'
                        game_state.selected_shop_index = 0
                        game_state.shop_page = 0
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
                    elif event.key == pygame.K_c:
                        game_state.active_menu = 'crafting'
                        game_state.crafting_category = 'all'
                        game_state.selected_craft_index = 0
                        game_state.crafting_scroll = 0
                    elif event.key == pygame.K_r and game_state.active_menu not in ('talent', 'rebirth'):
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
                        game_state.active_menu = 'save_slot'
                        game_state.selected_save_slot = 0
                    elif event.key == pygame.K_F9:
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
                    elif event.key == pygame.K_ESCAPE and game_state.active_menu in ['player_status', 'equipment', 'talent', 'skill_manage', 'class_advance', 'village', 'village_storage', 'npc_dialogue', 'save_slot', 'load_slot', 'achievement', 'rebirth', 'bestiary', 'crafting', 'runes', 'world_map', 'room_select', 'random_event']:
                        if game_state.equip_confirm_dialog:
                            game_state.equip_confirm_dialog = None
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
                                    success, msg = game_state.player.learn_talent(talent['id'])
                                    color = (255, 215, 0) if success else (255, 100, 100)
                                    game_state.add_log(f"[天赋] {msg}", color)
                        # R 重置天赋（需二次确认；费用与UI共用 talents.get_reset_cost）
                        if event.key == pygame.K_r:
                            from talents import get_reset_cost
                            cost = get_reset_cost(game_state.dungeon_floor)
                            player = game_state.player
                            if sum(player.learned_talents.values()) == 0:
                                game_state.talent_reset_confirm = False
                                game_state.add_log("[天赋] 尚未学习任何天赋", (200, 200, 200))
                            elif player.gold >= cost:
                                if not getattr(game_state, 'talent_reset_confirm', False):
                                    game_state.talent_reset_confirm = True
                                    game_state.add_log(
                                        f"[天赋] 再次按 R 或点击确认重置天赋（花费 {cost} 金币）",
                                        (255, 200, 100))
                                else:
                                    game_state.talent_reset_confirm = False
                                    success, msg, refunded = player.reset_talents()
                                    if success:
                                        player.gold -= cost
                                        game_state.add_log(f"[天赋] {msg} (花费 {cost} 金币)", (255, 180, 80))
                                    else:
                                        game_state.add_log(f"[天赋] {msg}", (200, 200, 200))
                            else:
                                game_state.talent_reset_confirm = False
                                game_state.add_log(f"[天赋] 重置需要 {cost} 金币，金币不足", (255, 100, 100))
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
                # 自动保存游戏进度（如果游戏已经开始）
                if getattr(game_state, 'player', None) and game_state.state in ('game', 'pause_menu'):
                    try:
                        import save_manager
                        save_manager.save_game(game_state, 'auto')
                    except Exception:
                        pass
                last_save_time = current_time
        
        ui.render(game_state, delta_time, fps)
        ui.draw_button_feedback(getattr(ui, 'mouse_pos', None))
        ui.draw_fade_overlay()
        pygame.display.flip()
    
    # 退出前确保图鉴数据写入磁盘
    try:
        from bestiary import BestiaryManager
        BestiaryManager.get().flush()
    except Exception:
        pass
    pygame.quit()
    sys.exit()

if __name__ == "__main__":
    main()
