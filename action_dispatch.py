# action_dispatch.py - 统一动作分发与集中化设置定义
# Phase 1: 统一 action 分发机制 + 集中化 settings 定义

import pygame
import sys
import os
import character

# ============================================================
# 集中化设置项定义（从 main.py 中提取，避免重复定义）
# ============================================================

SETTINGS_ITEMS = [
    # 音乐音量已移除: 项目内无 BGM 资源, mixer.music 从未加载任何曲目, 滑条无实际作用
    {'key': 'sound_volume', 'name': '音效音量', 'type': 'slider'},
    {'key': 'text_speed', 'name': '文字速度', 'type': 'choice'},
    {'key': 'difficulty', 'name': '难度', 'type': 'choice'},
    {'key': 'screen_size', 'name': '界面大小', 'type': 'screen_size'},
    {'key': 'show_fps', 'name': '显示帧率', 'type': 'toggle'},
    {'key': 'battle_animation', 'name': '战斗动画', 'type': 'toggle'},
    {'key': 'auto_save', 'name': '自动保存', 'type': 'toggle'},
    {'key': 'show_tips', 'name': '显示提示', 'type': 'toggle'},
]

PAUSE_MENU_OPTIONS = ['continue', 'save', 'load', 'achievement', 'status', 'settings', 'main_menu', 'quit']
MAIN_MENU_OPTIONS = ['start', 'endless', 'daily', 'chaos', 'tutorial', 'settings', 'quit']


# ============================================================
# 工具函数
# ============================================================

def get_settings_item(idx):
    if 0 <= idx < len(SETTINGS_ITEMS):
        return SETTINGS_ITEMS[idx]
    return None


def get_settings_count():
    return len(SETTINGS_ITEMS)


def adjust_setting(game_state, item_idx):
    """调整指定索引的设置项值"""
    item = get_settings_item(item_idx)
    if not item:
        return
    key = item['key']
    value = game_state.settings.get(key)

    if item['type'] == 'toggle':
        game_state.settings[key] = not value if value is not None else True
    elif item['type'] == 'slider':
        try:
            current = int(value) if value is not None else 50
        except (ValueError, TypeError):
            current = 50
        game_state.settings[key] = min(100, max(0, current + 10))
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
        game_state.settings[key] = options[(current_idx + 1) % len(options)]
    elif item['type'] == 'screen_size':
        try:
            current = int(value) if value is not None else 1
        except (ValueError, TypeError):
            current = 1
        game_state.settings[key] = min(3, current + 1)


# ============================================================
# 统一动作分发
# ============================================================

def dispatch_action(action, game_state, ui, screen=None, button_click_sound=None):
    """
    统一动作分发函数。

    参数:
        action: 按钮的 action 字符串
        game_state: GameState 实例
        ui: UIRenderer 实例
        screen: pygame.Surface 实例
        button_click_sound: pygame.mixer.Sound 实例

    返回:
        bool - 是否已处理该 action
    """
    if not action:
        return False

    handler = _ACTION_REGISTRY.get(action)
    if handler:
        return handler(game_state, ui, screen, button_click_sound)

    # 前缀匹配的 action
    for prefix, handler in _PREFIX_HANDLERS.items():
        if action.startswith(prefix):
            return handler(action, game_state, ui, screen, button_click_sound)

    return False


# ============================================================
# 具体处理器
# ============================================================

def _h_main_menu_start(game_state, ui, screen, sound):
    game_state.game_mode = 'normal'
    game_state.state = 'class_select'
    game_state.selected_class = 0
    return True


def _h_main_menu_endless(game_state, ui, screen, sound):
    game_state.game_mode = 'endless'
    game_state.state = 'class_select'
    game_state.selected_class = 0
    return True


def _h_main_menu_daily(game_state, ui, screen, sound):
    game_state.game_mode = 'daily'
    game_state.state = 'class_select'
    game_state.selected_class = 0
    return True


def _h_main_menu_chaos(game_state, ui, screen, sound):
    # 混沌模式入口仅在5次转生解锁后显示, 未解锁时忽略
    from rebirth import is_unlocked
    if not is_unlocked(game_state, 'unlock_chaos'):
        return True
    game_state.game_mode = 'chaos'
    game_state.state = 'class_select'
    game_state.selected_class = 0
    return True


def _h_main_menu_settings(game_state, ui, screen, sound):
    game_state.normalize_settings_difficulty()
    game_state.state = 'settings'
    game_state.settings_selection = 0
    game_state.original_settings = game_state.settings.copy()
    return True


def _h_main_menu_quit(game_state, ui, screen, sound):
    game_state.running = False
    return True


def _h_main_menu_tutorial(game_state, ui, screen, sound):
    game_state.tutorial_step = 0
    game_state.tutorial_from_state = 'main_menu'
    game_state.state = 'tutorial'
    return True


def _h_tutorial_skip(game_state, ui, screen, sound):
    from tutorial import mark_tutorial_completed
    mark_tutorial_completed()
    from_state = game_state.tutorial_from_state or 'main_menu'
    game_state.state = from_state
    return True


def _h_tutorial_prev(game_state, ui, screen, sound):
    if game_state.tutorial_step > 0:
        game_state.tutorial_step -= 1
    return True


def _h_tutorial_next(game_state, ui, screen, sound):
    from tutorial import get_total_steps, mark_tutorial_completed
    if game_state.tutorial_step >= get_total_steps() - 1:
        mark_tutorial_completed()
        from_state = game_state.tutorial_from_state or 'main_menu'
        game_state.state = from_state
    else:
        game_state.tutorial_step += 1
    return True


def _h_help_back(game_state, ui, screen, sound):
    prev = getattr(game_state, 'help_prev_state', 'main_menu')
    game_state.state = prev
    return True


def _h_help_section(action, game_state, ui, screen, sound):
    key = action.replace('help_section_', '')
    game_state.help_section = key
    return True


def _h_explore_explore(game_state, ui, screen, sound):
    if not game_state.battle_active and game_state.state == 'game':
        game_state.start_battle()
    return True


def _h_explore_inventory(game_state, ui, screen, sound):
    if not game_state.battle_active and game_state.state == 'game':
        game_state.state = 'inventory'
        game_state.selected_item_index = 0
        game_state.inventory_page = 0
    return True


def _h_explore_shop(game_state, ui, screen, sound):
    if not game_state.battle_active and game_state.state == 'game':
        if not game_state.shop_inventory:
            game_state.refresh_shop()
        game_state.state = 'shop'
        game_state.selected_shop_index = 0
        game_state.shop_page = 0
    return True


def _h_explore_equipment(game_state, ui, screen, sound):
    if not game_state.battle_active and game_state.state == 'game':
        game_state.active_menu = 'equipment'
    return True


def _h_explore_talent(game_state, ui, screen, sound):
    if not game_state.battle_active and game_state.state == 'game':
        game_state.active_menu = 'talent'
        game_state.talent_branch_index = 0
    return True


def _h_explore_status(game_state, ui, screen, sound):
    if not game_state.battle_active and game_state.state == 'game':
        game_state.active_menu = 'player_status'
    return True


def _h_explore_save(game_state, ui, screen, sound):
    if not game_state.battle_active and game_state.state == 'game':
        game_state.active_menu = 'save_slot'
        game_state.selected_save_slot = 0
    return True


def _h_explore_load(game_state, ui, screen, sound):
    if not game_state.battle_active and game_state.state == 'game':
        game_state.active_menu = 'load_slot'
        game_state.selected_save_slot = 0
    return True


def _h_explore_achievement(game_state, ui, screen, sound):
    if game_state.state in ('game', 'pause_menu'):
        game_state.active_menu = 'achievement'
        game_state.achievement_scroll = 0
        game_state.ach_cat_tab = 0
        game_state.ach_rarity_tab = 0
        game_state.achievement_index = 0
    return True


def _h_explore_crafting(game_state, ui, screen, sound):
    if not game_state.battle_active and game_state.state == 'game':
        game_state.active_menu = 'crafting'
        game_state.crafting_category = 'all'
        game_state.selected_craft_index = 0
        game_state.crafting_scroll = 0
    return True


def _h_explore_bestiary(game_state, ui, screen, sound):
    if game_state.state == 'game':
        game_state.active_menu = 'bestiary'
        game_state.bestiary_tab = 'enemy'
        game_state.bestiary_scroll = 0
    return True


def _h_explore_rebirth(game_state, ui, screen, sound):
    if game_state.state == 'game':
        game_state.active_menu = 'rebirth'
    return True


def _h_explore_help(game_state, ui, screen, sound):
    if game_state.state == 'game':
        game_state.help_prev_state = game_state.state
        game_state.state = 'help'
    return True


def _h_room_select(action, game_state, ui, screen, sound):
    idx = int(action.replace('room_select_', ''))
    game_state.select_room(idx)
    return True


def _h_event_choice(action, game_state, ui, screen, sound):
    choice_idx = int(action.replace('event_choice_', ''))
    game_state.resolve_random_event(choice_idx)
    game_state.selected_room_index = 0
    return True


def _h_event_result_close(game_state, ui, screen, sound):
    game_state.close_event_result()
    return True


def _h_ach_cat(action, game_state, ui, screen, sound):
    try:
        ti = int(action.replace('ach_cat_', ''))
        game_state.ach_cat_tab = ti
        game_state.achievement_scroll = 0
        game_state.achievement_index = 0
    except Exception:
        pass
    return True


def _h_ach_rarity(action, game_state, ui, screen, sound):
    try:
        ti = int(action.replace('ach_rarity_', ''))
        game_state.ach_rarity_tab = ti
        game_state.achievement_scroll = 0
        game_state.achievement_index = 0
    except Exception:
        pass
    return True


def _h_ach_card(action, game_state, ui, screen, sound):
    try:
        ci = int(action.replace('ach_card_', ''))
        game_state.achievement_index = ci
        # 滚动定位
        from ui import ACH_CARD_H_FRAC, ACH_CARD_SEP_Y, ACH_COLS
        screen_h = screen.get_height()
        ch = int(screen_h * ACH_CARD_H_FRAC)
        row = ci // ACH_COLS
        target_top = row * (ch + ACH_CARD_SEP_Y)
        target_bottom = (row + 1) * (ch + ACH_CARD_SEP_Y)
        view_h = 3 * ch + 2 * ACH_CARD_SEP_Y
        if target_top < game_state.achievement_scroll:
            game_state.achievement_scroll = target_top
        elif target_bottom > game_state.achievement_scroll + view_h:
            game_state.achievement_scroll = max(0, target_bottom - view_h)
    except Exception:
        pass
    return True


def _h_craft_select(action, game_state, ui, screen, sound):
    craft_idx = int(action.replace('craft_select_', ''))
    game_state.selected_craft_index = craft_idx
    return True


def _h_craft_execute(game_state, ui, screen, sound):
    if game_state.active_menu != 'crafting':
        return False
    try:
        from crafting import get_recipes_by_category, execute_craft
        recipes = get_recipes_by_category(game_state.crafting_category)
        if 0 <= game_state.selected_craft_index < len(recipes):
            ok, msg, color = execute_craft(recipes[game_state.selected_craft_index], game_state.player, game_state)
            game_state.add_log(f"[锻造] {msg}", color)
    except Exception as e:
        game_state.add_log(f"锻造失败: {e}", (255, 120, 120))
    return True


def _h_craft_cat(action, game_state, ui, screen, sound):
    cat = action.replace('craft_cat_', '')
    game_state.crafting_category = cat
    game_state.selected_craft_index = 0
    return True


def _h_bestiary_tab(action, game_state, ui, screen, sound):
    tab = action.replace('bestiary_tab_', '')
    game_state.bestiary_tab = tab
    game_state.bestiary_scroll = 0
    return True


def _h_close_crafting(game_state, ui, screen, sound):
    game_state.active_menu = None
    return True


def _h_close_bestiary(game_state, ui, screen, sound):
    game_state.active_menu = None
    return True


def _h_close_room_select(game_state, ui, screen, sound):
    game_state.active_menu = None
    return True


def _h_close_talent(game_state, ui, screen, sound):
    game_state.active_menu = None
    return True


def _h_talent_learn(action, game_state, ui, screen, sound):
    """鼠标点击天赋卡学习: talent_learn_{系序号}_{天赋序号}"""
    try:
        parts = action.split('_')
        bi, ti = int(parts[2]), int(parts[3])
    except (ValueError, IndexError, AttributeError):
        return False
    if game_state.active_menu != 'talent':
        return False
    from talents import TALENT_TREES
    branch_keys = list(TALENT_TREES.keys())
    if not (0 <= bi < len(branch_keys)):
        return False
    branch = TALENT_TREES[branch_keys[bi]]
    talents = branch['talents']
    if 0 <= ti < len(talents):
        talent = talents[ti]
    elif ti == len(talents) and branch.get('ultimate'):
        talent = branch['ultimate']
    else:
        return False
    success, msg = game_state.player.learn_talent(talent['id'])
    color = (255, 215, 0) if success else (255, 100, 100)
    game_state.add_log(f"[天赋] {msg}", color)
    return True


def _h_talent_branch(action, game_state, ui, screen, sound):
    """鼠标点击系标题切换天赋系: talent_branch_{系序号}"""
    try:
        bi = int(action.rsplit('_', 1)[-1])
    except ValueError:
        return False
    from talents import TALENT_TREES
    if 0 <= bi < len(TALENT_TREES):
        game_state.talent_branch_index = bi
    return True


def _h_talent_reset(game_state, ui, screen, sound):
    """鼠标点击重置天赋（与键盘 R 同规则、同费用）"""
    if game_state.active_menu != 'talent':
        return False
    from talents import get_reset_cost
    cost = get_reset_cost(game_state.dungeon_floor)
    player = game_state.player
    if sum(player.learned_talents.values()) == 0:
        game_state.add_log("[天赋] 尚未学习任何天赋", (200, 200, 200))
        return True
    if player.gold < cost:
        game_state.add_log(f"[天赋] 金币不足，重置需要 {cost} 金币", (255, 100, 100))
        return True
    success, msg, refunded = player.reset_talents()
    if success:
        player.gold -= cost
        game_state.add_log(f"[天赋] {msg} (花费 {cost} 金币)", (255, 180, 80))
    return True


def _h_close_rebirth(game_state, ui, screen, sound):
    game_state.active_menu = None
    return True


def _h_close_save_slot(game_state, ui, screen, sound):
    game_state.active_menu = None
    return True


def _h_close_load_slot(game_state, ui, screen, sound):
    game_state.active_menu = None
    return True


def _h_slot_select(action, game_state, ui, screen, sound):
    slot_raw = action.replace('slot_select_', '')
    game_state.selected_save_slot = int(slot_raw)
    return True


def _h_slot_save(action, game_state, ui, screen, sound):
    if game_state.state not in ('game', 'pause_menu'):
        return False
    slot_raw = action.replace('slot_save_', '')
    slot_idx = 'auto' if slot_raw == 'auto' else int(slot_raw)
    try:
        import save_manager
        ok, msg = save_manager.save_game(game_state, slot_idx)
        if ok:
            game_state.add_save_notification("保存成功", (100, 255, 150))
            game_state.add_log(f"[存档] 已保存到 {'自动存档' if slot_idx == 'auto' else f'槽位{slot_idx+1}'}", (100, 255, 150))
        else:
            game_state.add_save_notification("保存失败", (255, 120, 120))
            game_state.add_log(f"[存档] 保存失败: {msg}", (255, 120, 120))
    except Exception as e:
        game_state.add_log(f"存档错误: {e}", (255, 120, 120))
    return True


def _h_slot_load(action, game_state, ui, screen, sound):
    if game_state.state not in ('game', 'pause_menu'):
        return False
    slot_raw = action.replace('slot_load_', '')
    slot_idx = 'auto' if slot_raw == 'auto' else int(slot_raw)
    try:
        import save_manager
        ok, msg = save_manager.load_game(game_state, slot_idx)
        if ok:
            game_state.add_save_notification("读取成功", (100, 200, 255))
            game_state.add_log(f"[读档] 已读取 {'自动存档' if slot_idx == 'auto' else f'槽位{slot_idx+1}'}", (100, 200, 255))
        else:
            game_state.add_save_notification("读取失败", (255, 120, 120))
            game_state.add_log(f"[读档] 读取失败: {msg}", (255, 120, 120))
    except Exception as e:
        game_state.add_log(f"读档错误: {e}", (255, 120, 120))
    return True


def _h_close_save_slot(game_state, ui, screen, sound):
    game_state.active_menu = None
    if getattr(game_state, 'previous_state', None) == 'pause_menu':
        game_state.state = 'pause_menu'
        game_state.previous_state = None
    return True


def _h_close_load_slot(game_state, ui, screen, sound):
    game_state.active_menu = None
    if getattr(game_state, 'previous_state', None) == 'pause_menu':
        game_state.state = 'pause_menu'
        game_state.previous_state = None
    return True


def _h_close_achievement(game_state, ui, screen, sound):
    game_state.active_menu = None
    if getattr(game_state, 'previous_state', None) == 'pause_menu':
        game_state.state = 'pause_menu'
        game_state.previous_state = None
    return True


def _h_close_player_status(game_state, ui, screen, sound):
    game_state.active_menu = None
    if getattr(game_state, 'previous_state', None) == 'pause_menu':
        game_state.state = 'pause_menu'
        game_state.previous_state = None
    return True


def _h_toggle_status_detail(game_state, ui, screen, sound):
    game_state.status_detail_view = not getattr(game_state, 'status_detail_view', False)
    return True


def _h_close_equipment(game_state, ui, screen, sound):
    game_state.active_menu = None
    return True


def _h_equip_unequip(action, game_state, ui, screen, sound):
    slot_name = action.replace('equip_unequip_', '')
    game_state.equip_confirm_dialog = slot_name
    return True


def _h_equip_select(action, game_state, ui, screen, sound):
    slot_name = action.replace('equip_select_', '')
    game_state.selected_equip_slot = slot_name
    return True


def _h_confirm_unequip(game_state, ui, screen, sound):
    if game_state.equip_confirm_dialog:
        from items import unequip_item
        success, message = unequip_item(game_state.player, game_state.equip_confirm_dialog)
        if success:
            game_state.add_log(message, (255, 200, 100))
        game_state.equip_confirm_dialog = None
    return True


def _h_cancel_unequip(game_state, ui, screen, sound):
    game_state.equip_confirm_dialog = None
    return True


def _h_class_select(action, game_state, ui, screen, sound):
    char_class = action.replace('class_select_', '')
    game_state.selected_class = list(character.CLASSES.keys()).index(char_class)
    game_state.select_class(game_state.selected_class)
    return True


def _h_inventory_use(game_state, ui, screen, sound):
    if game_state.state != 'inventory':
        return False
    from items import use_item, equip_item
    inventory = game_state.player.inventory
    filtered = game_state.get_display_inventory()
    if 0 <= game_state.selected_item_index < len(filtered):
        item = filtered[game_state.selected_item_index]
        if item.get('type') == 'consumable':
            success, message = use_item(game_state.player, item)
            if success:
                game_state.add_log(message, (100, 255, 100))
                if item.get('quantity', 1) > 1:
                    item['quantity'] -= 1
                else:
                    inventory.remove(item)
                game_state.selected_item_index = max(0, min(game_state.selected_item_index, len(filtered) - 2))
    return True


def _h_inventory_equip(game_state, ui, screen, sound):
    if game_state.state != 'inventory':
        return False
    try:
        from items import equip_item
        inventory = game_state.player.inventory
        filtered = game_state.get_display_inventory()
        if 0 <= game_state.selected_item_index < len(filtered):
            item = filtered[game_state.selected_item_index]
            if item.get('type') == 'equipment':
                success, message = equip_item(game_state.player, item)
                if success:
                    game_state.add_log(message, (100, 200, 255))
                    inventory.remove(item)
                    game_state.selected_item_index = max(0, min(game_state.selected_item_index, len(filtered) - 2))
                else:
                    game_state.add_log(f"装备失败: {message}", (255, 120, 120))
            else:
                game_state.add_log(f"该物品不是装备: {item.get('type')}", (255, 150, 100))
        else:
            game_state.add_log("请先选择一件装备", (255, 200, 100))
    except Exception as e:
        game_state.add_log(f"装备异常: {str(e)}", (255, 100, 100))
    return True


def _h_inventory_discard(game_state, ui, screen, sound):
    if game_state.state != 'inventory':
        return False
    inventory = game_state.player.inventory
    filtered = game_state.get_display_inventory()
    if 0 <= game_state.selected_item_index < len(filtered):
        item = filtered[game_state.selected_item_index]
        from items import item_text_label
        game_state.add_log(f"丢弃了 {item_text_label(item)}", (255, 150, 100))
        inventory.remove(item)
        game_state.selected_item_index = max(0, min(game_state.selected_item_index, len(filtered) - 2))
    return True


def _h_inventory_sell(game_state, ui, screen, sound):
    if game_state.state != 'inventory':
        return False
    inventory = game_state.player.inventory
    filtered = game_state.get_display_inventory()
    if 0 <= game_state.selected_item_index < len(filtered):
        item = filtered[game_state.selected_item_index]
        sell_price = item.get('sell_price', item.get('buy_price', 0) // 2)
        game_state.player.gold += sell_price
        from items import item_text_label
        game_state.add_log(f"出售了 {item_text_label(item)}，获得 {sell_price} 金币", (255, 200, 100))
        inventory.remove(item)
        game_state.selected_item_index = max(0, min(game_state.selected_item_index, len(filtered) - 2))
    return True


def _h_inventory_sort_cycle(game_state, ui, screen, sound):
    """循环切换背包排序方式"""
    if game_state.state != 'inventory':
        return False
    modes = ['default', 'rarity', 'type', 'price']
    cur = getattr(game_state, 'inventory_sort', 'default')
    game_state.inventory_sort = modes[(modes.index(cur) + 1) % len(modes)]
    game_state.inventory_page = 0
    game_state.selected_item_index = -1
    return True


def _h_inventory_select(action, game_state, ui, screen, sound):
    selected_idx = int(action.replace('inventory_select_', ''))
    game_state.selected_item_index = selected_idx
    return True


def _h_inventory_filter(action, game_state, ui, screen, sound):
    """切换背包筛选，保持与键盘 F 相同的状态重置规则。"""
    if game_state.state != 'inventory':
        return False
    filter_key = action.replace('inventory_filter_', '')
    if filter_key not in ('all', 'consumable', 'equipment'):
        return False
    game_state.inventory_filter = filter_key
    game_state.selected_item_index = 0
    game_state.inventory_page = 0
    return True


def _change_inventory_page(game_state, delta):
    filtered = game_state.get_display_inventory()
    total_pages = max(1, (len(filtered) + game_state.items_per_page - 1) // game_state.items_per_page)
    game_state.inventory_page = max(0, min(total_pages - 1, game_state.inventory_page + delta))


def _h_inventory_page_prev(game_state, ui, screen, sound):
    if game_state.state != 'inventory':
        return False
    _change_inventory_page(game_state, -1)
    return True


def _h_inventory_page_next(game_state, ui, screen, sound):
    if game_state.state != 'inventory':
        return False
    _change_inventory_page(game_state, 1)
    return True


def _h_shop_select(action, game_state, ui, screen, sound):
    if game_state.state == 'shop':
        game_state.selected_shop_index = int(action.replace('shop_select_', ''))
    return True


def _h_shop_buy(game_state, ui, screen, sound):
    if game_state.state != 'shop':
        return False
    success, message = game_state.buy_shop_item(game_state.selected_shop_index)
    if not success:
        game_state.add_log(message, (255, 120, 120))
    return True


def _h_shop_filter(action, game_state, ui, screen, sound):
    if game_state.state == 'shop':
        filter_key = action.replace('shop_filter_', '')
        game_state.set_shop_filter(filter_key)
    return True


def _h_shop_tab(action, game_state, ui, screen, sound):
    if game_state.state == 'shop':
        tab_key = action.replace('shop_tab_', '')
        if tab_key in ('normal', 'auction', 'blackmarket'):
            game_state.shop_tab = tab_key
            game_state.selected_shop_index = 0
            game_state.selected_auction_index = 0
            game_state.selected_bm_index = 0
    return True


def _h_auction_select(action, game_state, ui, screen, sound):
    if game_state.state == 'shop' and getattr(game_state, 'shop_tab', 'normal') == 'auction':
        idx = int(action.replace('auction_select_', ''))
        if 0 <= idx < len(game_state.auction_items):
            game_state.selected_auction_index = idx
    return True


def _h_auction_buy(game_state, ui, screen, sound):
    if game_state.state == 'shop' and getattr(game_state, 'shop_tab', 'normal') == 'auction':
        if game_state.auction_items:
            success, msg = game_state.buy_auction_item(game_state.selected_auction_index)
            game_state.add_log(msg, (100, 255, 100) if success else (255, 120, 120))
            game_state.selected_auction_index = max(0, min(game_state.selected_auction_index, len(game_state.auction_items) - 1))
    return True


def _h_bm_select(action, game_state, ui, screen, sound):
    if game_state.state == 'shop' and getattr(game_state, 'shop_tab', 'normal') == 'blackmarket':
        from auction import get_black_market_items
        idx = int(action.replace('bm_select_', ''))
        if 0 <= idx < len(get_black_market_items()):
            game_state.selected_bm_index = idx
    return True


def _h_bm_trade(game_state, ui, screen, sound):
    if game_state.state == 'shop' and getattr(game_state, 'shop_tab', 'normal') == 'blackmarket':
        success, msg = game_state.execute_black_market_purchase(game_state.selected_bm_index)
        game_state.add_log(msg, (255, 100, 100) if success else (150, 150, 150))
    return True


def _h_pause_menu(action, game_state, ui, screen, sound):
    if game_state.state != 'pause_menu':
        return False
    option_key = action.replace('pause_menu_', '')
    if option_key not in PAUSE_MENU_OPTIONS:
        return False
    game_state.pause_menu_selection = PAUSE_MENU_OPTIONS.index(option_key)

    if option_key == 'continue':
        game_state.state = 'game'
        if game_state.battle_active and not game_state.active_menu:
            game_state.active_menu = 'action'
    elif option_key == 'save':
        game_state.previous_state = 'pause_menu'
        game_state.state = 'game'
        game_state.active_menu = 'save_slot'
        game_state.selected_save_slot = 0
    elif option_key == 'load':
        game_state.previous_state = 'pause_menu'
        game_state.state = 'game'
        game_state.active_menu = 'load_slot'
        game_state.selected_save_slot = 0
    elif option_key == 'achievement':
        game_state.previous_state = 'pause_menu'
        game_state.state = 'game'
        game_state.active_menu = 'achievement'
        game_state.achievement_scroll = 0
    elif option_key == 'status':
        game_state.previous_state = 'pause_menu'
        game_state.state = 'game'
        game_state.active_menu = 'player_status'
    elif option_key == 'settings':
        game_state.normalize_settings_difficulty()
        game_state.previous_state = 'pause_menu'
        game_state.state = 'settings'
        game_state.settings_selection = 0
        game_state.original_settings = game_state.settings.copy()
    elif option_key == 'main_menu':
        game_state.reset_to_main_menu()
    elif option_key == 'quit':
        pygame.quit()
        sys.exit()
    return True


def _h_settings_item(action, game_state, ui, screen, sound):
    if game_state.state != 'settings':
        return False
    item_idx = int(action.replace('settings_item_', ''))
    game_state.settings_selection = item_idx
    adjust_setting(game_state, item_idx)
    return True


def _apply_settings_runtime(game_state, ui, screen, sound):
    """应用设置到当前窗口、UI和音频，供鼠标保存路径复用。"""
    from settings import SCREEN_SIZES, WINDOW_MODES
    try:
        pygame.mixer.music.set_volume(game_state.settings.get('music_volume', 80) / 100.0)
        for channel in range(pygame.mixer.get_num_channels()):
            pygame.mixer.Channel(channel).set_volume(game_state.settings.get('sound_volume', 100) / 100.0)
    except Exception:
        pass
    if sound:
        sound.set_volume(game_state.settings.get('sound_volume', 100) / 100.0)

    size_idx = max(0, min(len(SCREEN_SIZES) - 1, int(game_state.settings.get('screen_size', 1))))
    mode_idx = max(0, min(len(WINDOW_MODES) - 1, int(game_state.settings.get('window_mode', 0))))
    size = SCREEN_SIZES[size_idx]
    if size['width'] == 0 and size['height'] == 0:
        new_screen = pygame.display.set_mode((0, 0), pygame.FULLSCREEN)
    else:
        new_screen = pygame.display.set_mode((size['width'], size['height']), WINDOW_MODES[mode_idx]['flag'])
    ui.screen = new_screen
    ui.resize(*new_screen.get_size())
    return new_screen


def _h_settings_save(game_state, ui, screen, sound):
    if game_state.state != 'settings':
        return False
    from utils import save_settings
    game_state.normalize_settings_difficulty()
    save_settings(game_state.settings)
    _apply_settings_runtime(game_state, ui, screen, sound)
    game_state.show_save_notification = True
    game_state.save_notification_time = pygame.time.get_ticks()
    game_state.original_settings = game_state.settings.copy()
    game_state.state = getattr(game_state, 'previous_state', 'main_menu')
    return True


def _h_settings_reset(game_state, ui, screen, sound):
    if game_state.state != 'settings':
        return False
    game_state.reset_confirm = True
    return True


def _h_settings_back(game_state, ui, screen, sound):
    if game_state.state != 'settings':
        return False
    if hasattr(game_state, 'original_settings') and game_state.settings != game_state.original_settings:
        game_state.unsaved_changes_confirm = True
    else:
        game_state.state = getattr(game_state, 'previous_state', 'main_menu')
    return True


def _h_reset_confirm_yes(game_state, ui, screen, sound):
    if game_state.state != 'settings':
        return False
    from utils import reset_settings
    game_state.settings = reset_settings()
    game_state.settings_selection = 0
    game_state.reset_confirm = False
    return True


def _h_reset_confirm_no(game_state, ui, screen, sound):
    if game_state.state != 'settings':
        return False
    game_state.reset_confirm = False
    return True


def _h_unsaved_confirm_save(game_state, ui, screen, sound):
    if game_state.state != 'settings':
        return False
    from utils import save_settings
    save_settings(game_state.settings)
    # 应用窗口和音量，与键盘保存路径保持一致
    _apply_settings_runtime(game_state, ui, screen, sound)
    game_state.show_save_notification = True
    game_state.save_notification_time = pygame.time.get_ticks()
    game_state.state = 'pause_menu' if getattr(game_state, 'previous_state', None) == 'pause_menu' else 'main_menu'
    game_state.unsaved_changes_confirm = False
    return True


def _h_unsaved_confirm_discard(game_state, ui, screen, sound):
    if game_state.state != 'settings':
        return False
    if hasattr(game_state, 'original_settings'):
        game_state.settings = game_state.original_settings.copy()
    game_state.state = 'pause_menu' if getattr(game_state, 'previous_state', None) == 'pause_menu' else 'main_menu'
    game_state.unsaved_changes_confirm = False
    return True


def _h_unsaved_confirm_cancel(game_state, ui, screen, sound):
    if game_state.state != 'settings':
        return False
    game_state.unsaved_changes_confirm = False
    return True


def _h_class_select_action(action, game_state, ui, screen, sound):
    char_class = action.replace('class_select_', '')
    game_state.selected_class = list(character.CLASSES.keys()).index(char_class)
    game_state.select_class(game_state.selected_class)
    return True


def _h_ending_continue(game_state, ui, screen, sound):
    """结局界面: 继续冒险"""
    game_state.close_ending()
    return True


def _h_game_restart(game_state, ui, screen, sound):
    """游戏结束后重新开始：与键盘 R 一样回到干净的主菜单。"""
    game_state.reset_to_main_menu()
    return True


# ============================================================
# Action 注册表
# ============================================================

_ACTION_REGISTRY = {
    # 主菜单
    'main_menu_start': _h_main_menu_start,
    'main_menu_endless': _h_main_menu_endless,
    'main_menu_daily': _h_main_menu_daily,
    'main_menu_chaos': _h_main_menu_chaos,
    'main_menu_settings': _h_main_menu_settings,
    'main_menu_tutorial': _h_main_menu_tutorial,
    'main_menu_quit': _h_main_menu_quit,
    'game_restart': _h_game_restart,
    'ending_continue': _h_ending_continue,

    # 教程
    'tutorial_skip': _h_tutorial_skip,
    'tutorial_prev': _h_tutorial_prev,
    'tutorial_next': _h_tutorial_next,

    # 帮助
    'help_back': _h_help_back,

    # 探索
    'explore_explore': _h_explore_explore,
    'explore_inventory': _h_explore_inventory,
    'explore_shop': _h_explore_shop,
    'explore_equipment': _h_explore_equipment,
    'explore_talent': _h_explore_talent,
    'explore_status': _h_explore_status,
    'explore_save': _h_explore_save,
    'explore_load': _h_explore_load,
    'explore_achievement': _h_explore_achievement,
    'explore_crafting': _h_explore_crafting,
    'explore_bestiary': _h_explore_bestiary,
    'explore_rebirth': _h_explore_rebirth,
    'explore_help': _h_explore_help,

    # 关闭面板
    'close_crafting': _h_close_crafting,
    'close_bestiary': _h_close_bestiary,
    'close_room_select': _h_close_room_select,
    'event_result_close': _h_event_result_close,
    'close_save_slot': _h_close_save_slot,
    'close_load_slot': _h_close_load_slot,
    'close_achievement': _h_close_achievement,
    'close_player_status': _h_close_player_status,
    'toggle_status_detail': _h_toggle_status_detail,
    'close_equipment': _h_close_equipment,
    'close_talent': _h_close_talent,
    'talent_reset': _h_talent_reset,
    'close_rebirth': _h_close_rebirth,

    # 装备操作
    'confirm_unequip': _h_confirm_unequip,
    'cancel_unequip': _h_cancel_unequip,

    # 背包操作
    'inventory_use': _h_inventory_use,
    'inventory_equip': _h_inventory_equip,
    'inventory_discard': _h_inventory_discard,
    'inventory_sort_cycle': _h_inventory_sort_cycle,
    'inventory_sell': _h_inventory_sell,
    'inventory_page_prev': _h_inventory_page_prev,
    'inventory_page_next': _h_inventory_page_next,

    # 商店
    'shop_buy': _h_shop_buy,
    'auction_buy': _h_auction_buy,
    'bm_trade': _h_bm_trade,

    # 职业选择（探索菜单中）
    'class_select': _h_class_select_action,

    # 暂停菜单（非前缀的情况）
    'pause_menu_continue': lambda gs, ui, sc, snd: _h_pause_menu('pause_menu_continue', gs, ui, sc, snd),
    'pause_menu_save': lambda gs, ui, sc, snd: _h_pause_menu('pause_menu_save', gs, ui, sc, snd),
    'pause_menu_load': lambda gs, ui, sc, snd: _h_pause_menu('pause_menu_load', gs, ui, sc, snd),
    'pause_menu_achievement': lambda gs, ui, sc, snd: _h_pause_menu('pause_menu_achievement', gs, ui, sc, snd),
    'pause_menu_status': lambda gs, ui, sc, snd: _h_pause_menu('pause_menu_status', gs, ui, sc, snd),
    'pause_menu_settings': lambda gs, ui, sc, snd: _h_pause_menu('pause_menu_settings', gs, ui, sc, snd),
    'pause_menu_main_menu': lambda gs, ui, sc, snd: _h_pause_menu('pause_menu_main_menu', gs, ui, sc, snd),
    'pause_menu_quit': lambda gs, ui, sc, snd: _h_pause_menu('pause_menu_quit', gs, ui, sc, snd),

    # 设置
    'settings_save': _h_settings_save,
    'settings_reset': _h_settings_reset,
    'settings_back': _h_settings_back,
    'reset_confirm_yes': _h_reset_confirm_yes,
    'reset_confirm_no': _h_reset_confirm_no,
    'unsaved_confirm_save': _h_unsaved_confirm_save,
    'unsaved_confirm_discard': _h_unsaved_confirm_discard,
    'unsaved_confirm_cancel': _h_unsaved_confirm_cancel,

    # 锻造
    'craft_execute': _h_craft_execute,
}

# 前缀 -> 处理器
_PREFIX_HANDLERS = {
    'room_select_': _h_room_select,
    'event_choice_': _h_event_choice,
    'talent_learn_': _h_talent_learn,
    'talent_branch_': _h_talent_branch,
    'ach_cat_': _h_ach_cat,
    'ach_rarity_': _h_ach_rarity,
    'ach_card_': _h_ach_card,
    'craft_select_': _h_craft_select,
    'craft_cat_': _h_craft_cat,
    'bestiary_tab_': _h_bestiary_tab,
    'slot_save_': _h_slot_save,
    'slot_load_': _h_slot_load,
    'slot_select_': _h_slot_select,
    'equip_unequip_': _h_equip_unequip,
    'equip_select_': _h_equip_select,
    'class_select_': _h_class_select,
    'inventory_select_': _h_inventory_select,
    'inventory_filter_': _h_inventory_filter,
    'shop_select_': _h_shop_select,
    'shop_tab_': _h_shop_tab,
    'shop_filter_': _h_shop_filter,
    'auction_select_': _h_auction_select,
    'bm_select_': _h_bm_select,
    'pause_menu_': _h_pause_menu,
    'settings_item_': _h_settings_item,
    'help_section_': _h_help_section,
}


# ============================================================
# 悬停选择辅助
# ============================================================

def update_hover_selection(game_state, ui, mouse_pos):
    """更新鼠标悬停选择状态（替代 main.py 中的 MOUSEMOTION 处理）"""
    if game_state.state == 'pause_menu':
        for button in ui.buttons:
            if button['action'].startswith('pause_menu_') and button['rect'].collidepoint(mouse_pos):
                option_key = button['action'].replace('pause_menu_', '')
                if option_key in PAUSE_MENU_OPTIONS:
                    game_state.pause_menu_selection = PAUSE_MENU_OPTIONS.index(option_key)
                break

    elif game_state.state == 'main_menu':
        from game_modes import get_main_menu_options
        menu_keys = [key for _, key in get_main_menu_options(game_state)]
        for button in ui.buttons:
            if button['action'].startswith('main_menu_') and button['rect'].collidepoint(mouse_pos):
                option_key = button['action'].replace('main_menu_', '')
                if option_key in menu_keys:
                    game_state.main_menu_selection = menu_keys.index(option_key)
                break

    elif game_state.state == 'class_select':
        for button in ui.buttons:
            if button['action'].startswith('class_select_') and button['rect'].collidepoint(mouse_pos):
                class_key = button['action'].replace('class_select_', '')
                game_state.selected_class = list(character.CLASSES.keys()).index(class_key)
                break

    elif game_state.state == 'settings':
        for button in ui.buttons:
            if button['action'].startswith('settings_item_') and button['rect'].collidepoint(mouse_pos):
                item_idx = int(button['action'].replace('settings_item_', ''))
                game_state.settings_selection = item_idx
                break
            elif button['action'] == 'settings_save' and button['rect'].collidepoint(mouse_pos):
                game_state.settings_selection = len(SETTINGS_ITEMS)
                break
            elif button['action'] == 'settings_reset' and button['rect'].collidepoint(mouse_pos):
                game_state.settings_selection = len(SETTINGS_ITEMS) + 1
                break
            elif button['action'] == 'settings_back' and button['rect'].collidepoint(mouse_pos):
                game_state.settings_selection = len(SETTINGS_ITEMS) + 2
                break


def handle_mouse_wheel(game_state, ui, event):
    """处理鼠标滚轮事件"""
    if game_state.state == 'settings':
        if not hasattr(game_state, 'settings_scroll'):
            game_state.settings_scroll = 0
        scroll_speed = 60
        if event.y > 0:
            game_state.settings_scroll -= scroll_speed
        else:
            game_state.settings_scroll += scroll_speed
        item_height = 45 + 15
        visible_height = ui.height - 180 - 130
        max_scroll = max(0, len(SETTINGS_ITEMS) * item_height - visible_height)
        game_state.settings_scroll = max(0, min(max_scroll, game_state.settings_scroll))

    elif game_state.state in ('game', 'pause_menu') and game_state.active_menu in ('save_slot', 'load_slot'):
        if event.y > 0:
            game_state.selected_save_slot = max(-1, game_state.selected_save_slot - 1)
        else:
            game_state.selected_save_slot = min(2, game_state.selected_save_slot + 1)

    elif game_state.state in ('game', 'pause_menu') and game_state.active_menu == 'achievement':
        step = 60 if event.y < 0 else -60
        game_state.achievement_scroll = max(0, game_state.achievement_scroll + step)
