import pygame
import sys
from settings import SCREEN_WIDTH, SCREEN_HEIGHT, FPS, SCREEN_SIZES, WINDOW_MODES
from game_state import GameState
from ui import UIRenderer
from combat import CombatSystem
from utils import load_settings, save_settings
import character

def create_screen(size_index, window_mode_index=0):
    """根据索引创建窗口"""
    size = SCREEN_SIZES[size_index]
    window_mode = WINDOW_MODES[window_mode_index]
    
    if size['width'] == 0 and size['height'] == 0:
        return pygame.display.set_mode((0, 0), pygame.FULLSCREEN)
    else:
        return pygame.display.set_mode((size['width'], size['height']), window_mode['flag'])

def apply_volume_settings(settings):
    music_vol = settings.get('music_volume', 80) / 100.0
    sound_vol = settings.get('sound_volume', 100) / 100.0
    pygame.mixer.music.set_volume(music_vol)
    for channel in range(pygame.mixer.get_num_channels()):
        pygame.mixer.Channel(channel).set_volume(sound_vol)

def main():
    pygame.init()
    pygame.mixer.init()
    
    screen = pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.RESIZABLE)
    pygame.display.set_caption("肉鸽RPG")
    
    import os
    icon_path = os.path.join(os.path.dirname(__file__), 'assets', 'images', 'ui', 'icon.png')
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
    
    ui = UIRenderer(screen)
    
    selected_skill = 0
    last_save_time = 0
    auto_save_interval = 30000
    
    while game_state.running:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                game_state.running = False
                
            elif event.type == pygame.VIDEORESIZE:
                new_width, new_height = event.size
                screen = pygame.display.set_mode((new_width, new_height), pygame.RESIZABLE | pygame.SHOWN)
                ui.screen = screen
                ui.resize(new_width, new_height)
                
            elif event.type == pygame.MOUSEMOTION:
                mouse_pos = event.pos
                
                if game_state.state == 'pause_menu':
                    menu_options = ['continue', 'status', 'settings', 'main_menu', 'quit']
                    for button in ui.buttons:
                        if button['action'].startswith('pause_menu_') and button['rect'].collidepoint(mouse_pos):
                            option_key = button['action'].replace('pause_menu_', '')
                            if option_key in menu_options:
                                game_state.pause_menu_selection = menu_options.index(option_key)
                            break
                
                elif game_state.state == 'main_menu':
                    menu_options = ['start', 'settings', 'quit']
                    for button in ui.buttons:
                        if button['action'].startswith('main_menu_') and button['rect'].collidepoint(mouse_pos):
                            option_key = button['action'].replace('main_menu_', '')
                            if option_key in menu_options:
                                game_state.main_menu_selection = menu_options.index(option_key)
                            break
                
                elif game_state.state == 'class_select':
                    import character
                    for button in ui.buttons:
                        if button['action'].startswith('class_select_') and button['rect'].collidepoint(mouse_pos):
                            class_key = button['action'].replace('class_select_', '')
                            game_state.selected_class = list(character.CLASSES.keys()).index(class_key)
                            break
                
                elif game_state.state == 'settings':
                    settings_items = [
                        {'key': 'music_volume', 'name': '音乐音量', 'type': 'slider'},
                        {'key': 'sound_volume', 'name': '音效音量', 'type': 'slider'},
                        {'key': 'text_speed', 'name': '文字速度', 'type': 'choice'},
                        {'key': 'difficulty', 'name': '难度', 'type': 'choice'},
                        {'key': 'screen_size', 'name': '界面大小', 'type': 'screen_size'},
                        {'key': 'show_fps', 'name': '显示帧率', 'type': 'toggle'},
                        {'key': 'battle_animation', 'name': '战斗动画', 'type': 'toggle'},
                        {'key': 'auto_save', 'name': '自动保存', 'type': 'toggle'},
                        {'key': 'show_tips', 'name': '显示提示', 'type': 'toggle'},
                    ]
                    for button in ui.buttons:
                        if button['action'].startswith('settings_item_') and button['rect'].collidepoint(mouse_pos):
                            item_idx = int(button['action'].replace('settings_item_', ''))
                            game_state.settings_selection = item_idx
                            break
                        elif button['action'] == 'settings_save' and button['rect'].collidepoint(mouse_pos):
                            game_state.settings_selection = len(settings_items)
                            break
                        elif button['action'] == 'settings_reset' and button['rect'].collidepoint(mouse_pos):
                            game_state.settings_selection = len(settings_items) + 1
                            break
                        elif button['action'] == 'settings_back' and button['rect'].collidepoint(mouse_pos):
                            game_state.settings_selection = len(settings_items) + 2
                            break
            elif event.type == pygame.MOUSEWHEEL:
                if game_state.state == 'settings':
                    if not hasattr(game_state, 'settings_scroll'):
                        game_state.settings_scroll = 0
                    scroll_speed = 60
                    if event.y > 0:
                        game_state.settings_scroll -= scroll_speed
                    else:
                        game_state.settings_scroll += scroll_speed
                    settings_items = [
                        {'key': 'music_volume', 'name': '音乐音量', 'type': 'slider'},
                        {'key': 'sound_volume', 'name': '音效音量', 'type': 'slider'},
                        {'key': 'text_speed', 'name': '文字速度', 'type': 'choice'},
                        {'key': 'difficulty', 'name': '难度', 'type': 'choice'},
                        {'key': 'screen_size', 'name': '界面大小', 'type': 'screen_size'},
                        {'key': 'show_fps', 'name': '显示帧率', 'type': 'toggle'},
                        {'key': 'battle_animation', 'name': '战斗动画', 'type': 'toggle'},
                        {'key': 'auto_save', 'name': '自动保存', 'type': 'toggle'},
                        {'key': 'show_tips', 'name': '显示提示', 'type': 'toggle'},
                    ]
                    item_height = 45 + 15
                    visible_height = ui.height - 180 - 130
                    max_scroll = max(0, len(settings_items) * item_height - visible_height)
                    game_state.settings_scroll = max(0, min(max_scroll, game_state.settings_scroll))
            elif event.type == pygame.MOUSEBUTTONDOWN:
                if event.button == 1:
                    mouse_pos = event.pos
                    for button in ui.buttons:
                        if button['rect'].collidepoint(mouse_pos):
                            action = button['action']
                            if action == 'main_menu_start':
                                game_state.state = 'class_select'
                            elif action == 'main_menu_settings':
                                game_state.state = 'settings'
                                game_state.settings_selection = 0
                                game_state.original_settings = game_state.settings.copy()
                            elif action == 'main_menu_quit':
                                game_state.running = False
                            elif action == 'explore_explore':
                                if not game_state.battle_active and game_state.state == 'game':
                                    game_state.start_battle()
                            elif action == 'explore_inventory':
                                if not game_state.battle_active and game_state.state == 'game':
                                    game_state.state = 'inventory'
                                    game_state.selected_item_index = 0
                                    game_state.inventory_page = 0
                            elif action == 'explore_shop':
                                if not game_state.battle_active and game_state.state == 'game':
                                    if not game_state.shop_inventory:
                                        game_state.refresh_shop()
                                    game_state.state = 'shop'
                                    game_state.selected_shop_index = 0
                                    game_state.shop_page = 0
                            elif action == 'explore_equipment':
                                if not game_state.battle_active and game_state.state == 'game':
                                    game_state.active_menu = 'equipment'
                            elif action == 'explore_status':
                                if not game_state.battle_active and game_state.state == 'game':
                                    game_state.active_menu = 'player_status'
                            elif action == 'close_player_status':
                                game_state.active_menu = None
                            elif action == 'close_equipment':
                                game_state.active_menu = None
                            elif action.startswith('equip_unequip_'):
                                slot_name = action.replace('equip_unequip_', '')
                                game_state.equip_confirm_dialog = slot_name
                            elif action == 'confirm_unequip':
                                from items import unequip_item
                                if game_state.equip_confirm_dialog:
                                    success, message = unequip_item(game_state.player, game_state.equip_confirm_dialog)
                                    if success:
                                        game_state.add_log(message, (255, 200, 100))
                                    game_state.equip_confirm_dialog = None
                            elif action == 'cancel_unequip':
                                game_state.equip_confirm_dialog = None
                            elif action.startswith('class_select_'):
                                char_class = action.replace('class_select_', '')
                                import character
                                game_state.selected_class = list(character.CLASSES.keys()).index(char_class)
                                game_state.select_class(game_state.selected_class)
                            elif action == 'inventory_use' and game_state.state == 'inventory':
                                from items import use_item, equip_item
                                inventory = game_state.player.inventory
                                filtered_inventory = [i for i in inventory if game_state.inventory_filter == 'all' or i.get('type') == game_state.inventory_filter]
                                if game_state.selected_item_index >= 0 and game_state.selected_item_index < len(filtered_inventory):
                                    item = filtered_inventory[game_state.selected_item_index]
                                    if item.get('type') == 'consumable':
                                        success, message = use_item(game_state.player, item)
                                        if success:
                                            game_state.add_log(message, (100, 255, 100))
                                            if item.get('quantity', 1) > 1:
                                                item['quantity'] -= 1
                                            else:
                                                inventory.remove(item)
                                                game_state.selected_item_index = max(0, min(game_state.selected_item_index, len(filtered_inventory) - 2))
                            elif action == 'inventory_equip' and game_state.state == 'inventory':
                                from items import use_item, equip_item
                                inventory = game_state.player.inventory
                                filtered_inventory = [i for i in inventory if game_state.inventory_filter == 'all' or i.get('type') == game_state.inventory_filter]
                                if game_state.selected_item_index >= 0 and game_state.selected_item_index < len(filtered_inventory):
                                    item = filtered_inventory[game_state.selected_item_index]
                                    if item.get('type') == 'equipment':
                                        success, message = equip_item(game_state.player, item)
                                        if success:
                                            game_state.add_log(message, (100, 200, 255))
                                            inventory.remove(item)
                                            game_state.selected_item_index = max(0, min(game_state.selected_item_index, len(filtered_inventory) - 2))
                            elif action == 'inventory_discard' and game_state.state == 'inventory':
                                from items import use_item, equip_item
                                inventory = game_state.player.inventory
                                filtered_inventory = [i for i in inventory if game_state.inventory_filter == 'all' or i.get('type') == game_state.inventory_filter]
                                if game_state.selected_item_index >= 0 and game_state.selected_item_index < len(filtered_inventory):
                                    item = filtered_inventory[game_state.selected_item_index]
                                    game_state.add_log(f"丢弃了 {item['icon']} {item['name']}", (255, 150, 100))
                                    inventory.remove(item)
                                    game_state.selected_item_index = max(0, min(game_state.selected_item_index, len(filtered_inventory) - 2))
                            elif action.startswith('inventory_select_') and game_state.state == 'inventory':
                                selected_idx = int(action.replace('inventory_select_', ''))
                                game_state.selected_item_index = selected_idx
                            elif action.startswith('shop_select_') and game_state.state == 'shop':
                                game_state.selected_shop_index = int(action.replace('shop_select_', ''))
                            elif action == 'shop_buy' and game_state.state == 'shop':
                                success, message = game_state.buy_shop_item(game_state.selected_shop_index)
                                if not success:
                                    game_state.add_log(message, (255, 120, 120))
                            elif action.startswith('pause_menu_') and game_state.state == 'pause_menu':
                                option_key = action.replace('pause_menu_', '')
                                menu_options = ['continue', 'status', 'settings', 'main_menu', 'quit']
                                game_state.pause_menu_selection = menu_options.index(option_key)
                                if option_key == 'continue':
                                    game_state.state = 'game'
                                elif option_key == 'status':
                                    game_state.state = 'game'
                                    game_state.active_menu = 'player_status'
                                elif option_key == 'settings':
                                    game_state.previous_state = 'pause_menu'
                                    game_state.state = 'settings'
                                    game_state.settings_selection = 0
                                    game_state.original_settings = game_state.settings.copy()
                                elif option_key == 'main_menu':
                                    game_state.state = 'main_menu'
                                elif option_key == 'quit':
                                    pygame.quit()
                                    sys.exit()
                            elif action.startswith('settings_item_') and game_state.state == 'settings':
                                item_idx = int(action.replace('settings_item_', ''))
                                game_state.settings_selection = item_idx
                                settings_items = [
                                    {'key': 'show_fps', 'name': '显示帧率', 'type': 'toggle'},
                                    {'key': 'show_log', 'name': '显示日志', 'type': 'toggle'},
                                    {'key': 'music_volume', 'name': '音乐音量', 'type': 'slider'},
                                    {'key': 'sound_volume', 'name': '音效音量', 'type': 'slider'},
                                    {'key': 'auto_battle', 'name': '自动战斗', 'type': 'toggle'},
                                    {'key': 'difficulty', 'name': '游戏难度', 'type': 'slider'},
                                    {'key': 'screen_width', 'name': '窗口宽度', 'type': 'slider'},
                                    {'key': 'screen_height', 'name': '窗口高度', 'type': 'slider'},
                                ]
                                if item_idx < len(settings_items):
                                    item = settings_items[item_idx]
                                    key = item['key']
                                    value = game_state.settings.get(key)
                                    if item['type'] == 'toggle':
                                        game_state.settings[key] = not value
                                    elif item['type'] == 'slider':
                                        game_state.settings[key] = min(100, max(0, value + 10))
                            elif action == 'settings_save' and game_state.state == 'settings':
                                save_settings(game_state.settings)
                                game_state.state = game_state.previous_state if hasattr(game_state, 'previous_state') else 'main_menu'
                            elif action == 'settings_reset' and game_state.state == 'settings':
                                game_state.reset_confirm = True
                            elif action == 'settings_back' and game_state.state == 'settings':
                                if hasattr(game_state, 'original_settings') and game_state.settings != game_state.original_settings:
                                    game_state.reset_confirm = True
                                else:
                                    game_state.state = game_state.previous_state if hasattr(game_state, 'previous_state') else 'main_menu'
                            break
                            
            elif event.type == pygame.KEYDOWN:
                # 主菜单处理
                if game_state.state == 'main_menu':
                    menu_options = ['start', 'settings', 'quit']
                    if event.key == pygame.K_DOWN:
                        game_state.main_menu_selection = (game_state.main_menu_selection + 1) % len(menu_options)
                    elif event.key == pygame.K_UP:
                        game_state.main_menu_selection = (game_state.main_menu_selection - 1) % len(menu_options)
                    elif event.key == pygame.K_RETURN:
                        selected_option = menu_options[game_state.main_menu_selection]
                        if selected_option == 'start':
                            game_state.state = 'class_select'
                        elif selected_option == 'settings':
                            game_state.state = 'settings'
                            game_state.settings_selection = 0
                            game_state.original_settings = game_state.settings.copy()
                        elif selected_option == 'quit':
                            game_state.running = False
                    continue
                
                # 设置界面处理
                if game_state.state == 'settings':
                    if game_state.reset_confirm:
                        if event.key == pygame.K_y:
                            from utils import reset_settings
                            game_state.settings = reset_settings()
                            game_state.settings_selection = 0
                            game_state.reset_confirm = False
                        elif event.key == pygame.K_n or event.key == pygame.K_ESCAPE:
                            game_state.reset_confirm = False
                        continue
                    
                    if game_state.unsaved_changes_confirm:
                        if event.key == pygame.K_y:
                            save_settings(game_state.settings)
                            apply_volume_settings(game_state.settings)
                            game_state.show_save_notification = True
                            game_state.save_notification_time = pygame.time.get_ticks()
                            if hasattr(game_state, 'previous_state') and game_state.previous_state == 'pause_menu':
                                game_state.state = 'pause_menu'
                            else:
                                game_state.state = 'main_menu'
                            game_state.unsaved_changes_confirm = False
                        elif event.key == pygame.K_n:
                            if hasattr(game_state, 'previous_state') and game_state.previous_state == 'pause_menu':
                                game_state.state = 'pause_menu'
                            else:
                                game_state.state = 'main_menu'
                            game_state.unsaved_changes_confirm = False
                        elif event.key == pygame.K_ESCAPE:
                            game_state.unsaved_changes_confirm = False
                        continue
                    
                    settings_items = [
                        {'key': 'music_volume', 'type': 'slider'},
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
                                new_value = max(0, min(100, value + delta))
                                game_state.settings[key] = new_value
                            elif item['type'] == 'choice':
                                if key == 'text_speed':
                                    options = ['slow', 'normal', 'fast']
                                else:
                                    options = ['easy', 'normal', 'hard']
                                current_idx = options.index(value) if value in options else 1
                                if event.key == pygame.K_RIGHT:
                                    new_idx = (current_idx + 1) % len(options)
                                else:
                                    new_idx = (current_idx - 1) % len(options)
                                game_state.settings[key] = options[new_idx]
                            elif item['type'] == 'screen_size':
                                max_size = len(SCREEN_SIZES) - 1
                                if event.key == pygame.K_RIGHT:
                                    new_idx = min(max_size, value + 1)
                                else:
                                    new_idx = max(0, value - 1)
                                game_state.settings[key] = new_idx
                            
                            elif item['type'] == 'toggle':
                                game_state.settings[key] = not value
                    elif event.key == pygame.K_RETURN:
                        if game_state.settings_selection == len(settings_items):
                            # 保存按钮 - 保存设置并应用界面大小设置
                            save_settings(game_state.settings)
                            apply_volume_settings(game_state.settings)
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
                    import character
                    num_classes = len(character.CLASSES)
                    if event.key == pygame.K_DOWN:
                        game_state.selected_class = (game_state.selected_class + 1) % num_classes
                    elif event.key == pygame.K_UP:
                        game_state.selected_class = (game_state.selected_class - 1) % num_classes
                    elif event.key == pygame.K_RETURN:
                        game_state.select_class(game_state.selected_class)
                    elif event.key == pygame.K_ESCAPE:
                        game_state.state = 'main_menu'
                    continue
                
                if game_state.state == 'inventory':
                    from items import use_item, equip_item
                    
                    inventory = game_state.player.inventory
                    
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
                        filtered_count = len([i for i in inventory if game_state.inventory_filter == 'all' or i.get('type') == game_state.inventory_filter])
                        game_state.selected_item_index = min(filtered_count - 1, game_state.selected_item_index + 1)
                    elif event.key == pygame.K_UP:
                        game_state.selected_item_index = max(0, game_state.selected_item_index - 5)
                    elif event.key == pygame.K_DOWN:
                        filtered_count = len([i for i in inventory if game_state.inventory_filter == 'all' or i.get('type') == game_state.inventory_filter])
                        game_state.selected_item_index = min(filtered_count - 1, game_state.selected_item_index + 5)
                    elif event.key == pygame.K_PAGEUP:
                        game_state.inventory_page = max(0, game_state.inventory_page - 1)
                    elif event.key == pygame.K_PAGEDOWN:
                        filtered_count = len([i for i in inventory if game_state.inventory_filter == 'all' or i.get('type') == game_state.inventory_filter])
                        total_pages = max(1, (filtered_count + game_state.items_per_page - 1) // game_state.items_per_page)
                        game_state.inventory_page = min(total_pages - 1, game_state.inventory_page + 1)
                    elif event.key == pygame.K_1:
                        filtered_inventory = [i for i in inventory if game_state.inventory_filter == 'all' or i.get('type') == game_state.inventory_filter]
                        if game_state.selected_item_index >= 0 and game_state.selected_item_index < len(filtered_inventory):
                            item = filtered_inventory[game_state.selected_item_index]
                            if item.get('type') == 'consumable':
                                success, message = use_item(game_state.player, item)
                                if success:
                                    game_state.add_log(message, (100, 255, 100))
                                    if item.get('quantity', 1) > 1:
                                        item['quantity'] -= 1
                                    else:
                                        inventory.remove(item)
                                        game_state.selected_item_index = max(0, min(game_state.selected_item_index, len(filtered_inventory) - 2))
                            elif item.get('type') == 'equipment':
                                success, message = equip_item(game_state.player, item)
                                if success:
                                    game_state.add_log(message, (100, 200, 255))
                                    inventory.remove(item)
                                    game_state.selected_item_index = max(0, min(game_state.selected_item_index, len(filtered_inventory) - 2))
                    elif event.key == pygame.K_d:
                        filtered_inventory = [i for i in inventory if game_state.inventory_filter == 'all' or i.get('type') == game_state.inventory_filter]
                        if game_state.selected_item_index >= 0 and game_state.selected_item_index < len(filtered_inventory):
                            item = filtered_inventory[game_state.selected_item_index]
                            game_state.add_log(f"丢弃了 {item['icon']} {item['name']}", (255, 150, 100))
                            inventory.remove(item)
                            game_state.selected_item_index = max(0, min(game_state.selected_item_index, len(filtered_inventory) - 2))
                    continue
                
                # 商店界面处理
                if game_state.state == 'shop':
                    total_items = len(game_state.shop_inventory)
                    per_page = 24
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
                        game_state.refresh_shop()
                        game_state.add_log("商店货物已刷新", (255, 215, 0))
                    elif event.key == pygame.K_RETURN or event.key == pygame.K_1:
                        success, message = game_state.buy_shop_item(game_state.selected_shop_index)
                        if not success:
                            game_state.add_log(message, (255, 120, 120))
                    game_state.shop_page = max(0, game_state.selected_shop_index // per_page) if total_items else 0
                    continue
                
                # ESC暂停菜单处理
                if game_state.state == 'pause_menu':
                    menu_options = ['continue', 'status', 'settings', 'main_menu', 'quit']
                    if event.key == pygame.K_DOWN:
                        game_state.pause_menu_selection = (game_state.pause_menu_selection + 1) % len(menu_options)
                    elif event.key == pygame.K_UP:
                        game_state.pause_menu_selection = (game_state.pause_menu_selection - 1) % len(menu_options)
                    elif event.key == pygame.K_RETURN:
                        selected_option = menu_options[game_state.pause_menu_selection]
                        if selected_option == 'continue':
                            game_state.state = 'game'
                        elif selected_option == 'status':
                            game_state.state = 'game'
                            game_state.active_menu = 'player_status'
                        elif selected_option == 'settings':
                            game_state.previous_state = 'pause_menu'
                            game_state.state = 'settings'
                            game_state.settings_selection = 0
                            game_state.original_settings = game_state.settings.copy()
                        elif selected_option == 'main_menu':
                            game_state = GameState()
                        elif selected_option == 'quit':
                            game_state.running = False
                    elif event.key == pygame.K_ESCAPE:
                        game_state.state = 'game'
                    continue
                
                # 战斗子菜单处理
                if game_state.state == 'game' and game_state.battle_active:
                    if game_state.active_menu == 'action':
                        if event.key == pygame.K_a:
                            CombatSystem.perform_turn(game_state, 'attack')
                        elif event.key == pygame.K_s:
                            game_state.active_menu = 'skills'
                        elif event.key == pygame.K_q:
                            game_state.active_menu = 'player_status'
                        elif event.key == pygame.K_d:
                            CombatSystem.perform_turn(game_state, 'defend')
                        elif event.key == pygame.K_e:
                            game_state.active_menu = 'escape_confirm'
                        elif event.key == pygame.K_i:
                            game_state.active_menu = 'enemy_info'
                        elif event.key == pygame.K_b:
                            game_state.state = 'inventory'
                            game_state.selected_item_index = 0
                            game_state.inventory_page = 0
                        elif event.key == pygame.K_LEFT:
                            game_state.selected_action = max(0, game_state.selected_action - 1)
                        elif event.key == pygame.K_RIGHT:
                            game_state.selected_action = min(6, game_state.selected_action + 1)
                        elif event.key == pygame.K_UP:
                            game_state.selected_action = max(0, game_state.selected_action - 4)
                        elif event.key == pygame.K_DOWN:
                            game_state.selected_action = min(6, game_state.selected_action + 4)
                        elif event.key == pygame.K_RETURN:
                            actions = ['attack', 'skill', 'defend', 'escape', 'enemy_info', 'inventory', 'player_status']
                            action_type = actions[game_state.selected_action]
                            if action_type == 'skill':
                                game_state.active_menu = 'skills'
                            elif action_type == 'escape':
                                game_state.active_menu = 'escape_confirm'
                            elif action_type == 'enemy_info':
                                game_state.active_menu = 'enemy_info'
                            elif action_type == 'inventory':
                                game_state.state = 'inventory'
                                game_state.selected_item_index = 0
                                game_state.inventory_page = 0
                            elif action_type == 'player_status':
                                game_state.active_menu = 'player_status'
                            else:
                                CombatSystem.perform_turn(game_state, action_type)
                    
                    elif game_state.active_menu == 'skills':
                        if event.key == pygame.K_1:
                            CombatSystem.perform_turn(game_state, 'skill', 0)
                        elif event.key == pygame.K_2:
                            CombatSystem.perform_turn(game_state, 'skill', 1)
                        elif event.key == pygame.K_3:
                            CombatSystem.perform_turn(game_state, 'skill', 2)
                        elif event.key == pygame.K_4:
                            CombatSystem.perform_turn(game_state, 'skill', 3)
                        elif event.key == pygame.K_BACKSPACE:
                            game_state.active_menu = 'action'
                        elif event.key == pygame.K_ESCAPE:
                            game_state.active_menu = 'action'
                    
                    elif game_state.active_menu == 'escape_confirm':
                        if event.key == pygame.K_y:
                            CombatSystem.perform_turn(game_state, 'escape')
                        elif event.key == pygame.K_n or event.key == pygame.K_ESCAPE:
                            game_state.active_menu = 'action'
                    
                    elif game_state.active_menu == 'enemy_info':
                        if event.key == pygame.K_ESCAPE or event.key == pygame.K_BACKSPACE:
                            game_state.active_menu = 'action'
                    
                    elif game_state.active_menu == 'player_status':
                        if event.key == pygame.K_ESCAPE or event.key == pygame.K_BACKSPACE:
                            game_state.active_menu = 'action'
                    continue
                
                # 游戏中按ESC打开暂停菜单
                if game_state.state == 'game' and event.key == pygame.K_ESCAPE:
                    game_state.state = 'pause_menu'
                    game_state.pause_menu_selection = 0
                    continue
                
                if game_state.game_over:
                    if event.key == pygame.K_r:
                        game_state = GameState()
                    continue
                
                if not game_state.battle_active and game_state.state == 'game':
                    if event.key == pygame.K_SPACE:
                        game_state.start_battle()
                    elif event.key == pygame.K_i:
                        game_state.state = 'inventory'
                        game_state.selected_item_index = 0
                        game_state.inventory_page = 0
                    elif event.key == pygame.K_h:
                        if not game_state.shop_inventory:
                            game_state.refresh_shop()
                        game_state.state = 'shop'
                        game_state.selected_shop_index = 0
                        game_state.shop_page = 0
                    elif event.key == pygame.K_e:
                        game_state.active_menu = 'equipment'
                    elif event.key == pygame.K_s:
                        game_state.active_menu = 'player_status'
                    elif event.key == pygame.K_ESCAPE and game_state.active_menu in ['player_status', 'equipment']:
                        if game_state.equip_confirm_dialog:
                            game_state.equip_confirm_dialog = None
                        else:
                            game_state.active_menu = None
        
        delta_time = clock.tick(FPS) / 1000.0
        fps = 1.0 / delta_time if delta_time > 0 else 0
        
        if game_state.show_save_notification:
            if pygame.time.get_ticks() - game_state.save_notification_time > 2000:
                game_state.show_save_notification = False
        
        if game_state.settings.get('auto_save', True):
            current_time = pygame.time.get_ticks()
            if current_time - last_save_time >= auto_save_interval:
                save_settings(game_state.settings)
                last_save_time = current_time
        
        ui.render(game_state, delta_time, fps)
        
        pygame.display.flip()
    
    pygame.quit()
    sys.exit()

if __name__ == "__main__":
    main()
