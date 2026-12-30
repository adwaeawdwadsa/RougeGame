# combat_loop.py - 战斗循环系统
# Phase 2: 将战斗逻辑从 main.py 中解耦

import pygame
from combat import CombatSystem


class CombatLoop:
    """战斗循环处理器 - 封装所有战斗相关的状态管理和事件处理"""
    
    # 战斗菜单状态常量
    MENU_ACTION = 'action'
    MENU_SKILLS = 'skills'
    MENU_ESCAPE_CONFIRM = 'escape_confirm'
    MENU_ENEMY_INFO = 'enemy_info'
    MENU_PLAYER_STATUS = 'player_status'
    
    # 行动选项(与 battle_ui 行动栏顺序保持一致)
    BATTLE_ACTIONS = ['skill', 'defend', 'escape', 'enemy_info', 'inventory', 'player_status']
    ACTION_SKILL = 0
    ACTION_DEFEND = 1
    ACTION_ESCAPE = 2
    ACTION_ENEMY_INFO = 3
    ACTION_INVENTORY = 4
    ACTION_PLAYER_STATUS = 5
    
    def __init__(self, game_state):
        self.game_state = game_state
        # 不调用 reset()，避免在非战斗状态下错误设置 active_menu
        # reset() 只在真正开始战斗时调用
    
    def reset(self):
        """重置战斗循环状态"""
        gs = self.game_state
        gs.active_menu = self.MENU_ACTION
        gs.selected_action = 0
        if gs.player and hasattr(gs.player, 'selected_skill_index'):
            gs.player.selected_skill_index = 0
    
    def handle_event(self, event):
        """处理战斗相关的按键事件
        
        返回:
            bool - 是否已处理该事件
        """
        gs = self.game_state
        if not (gs.state == 'game' and gs.battle_active):
            return False
        
        menu = gs.active_menu

        # 兜底:战斗中菜单状态丢失(如从暂停菜单子界面异常返回)时恢复行动菜单,
        # 避免玩家看到战斗画面却无法操作。弹层菜单(save_slot/equipment等)保持
        # None 以外的原值,由 main.py 对应处理块响应。
        if menu is None:
            gs.active_menu = self.MENU_ACTION
            menu = self.MENU_ACTION

        if menu == self.MENU_ACTION:
            return self._handle_action_menu(event)
        elif menu == self.MENU_SKILLS:
            return self._handle_skills_menu(event)
        elif menu == self.MENU_ESCAPE_CONFIRM:
            return self._handle_escape_confirm(event)
        elif menu == self.MENU_ENEMY_INFO:
            return self._handle_enemy_info(event)
        elif menu == self.MENU_PLAYER_STATUS:
            return self._handle_player_status(event)
        
        return False
    
    def _handle_action_menu(self, event):
        """处理主行动菜单"""
        gs = self.game_state

        # 鼠标左键: 点击行动按钮 / 点击角色或敌人立绘快捷查看信息
        if event.type == pygame.MOUSEBUTTONDOWN:
            if event.button == 1:
                for idx, rect in getattr(gs, 'ui_battle_action_rects', None) or []:
                    if rect.collidepoint(event.pos):
                        gs.selected_action = idx
                        return self._execute_selected_action()
                enemy_rect = getattr(gs, 'ui_battle_enemy_rect', None)
                if enemy_rect and enemy_rect.collidepoint(event.pos):
                    gs.active_menu = self.MENU_ENEMY_INFO
                    return True
                player_rect = getattr(gs, 'ui_battle_player_rect', None)
                if player_rect and player_rect.collidepoint(event.pos):
                    gs.active_menu = self.MENU_PLAYER_STATUS
                    return True
            return False

        # 鼠标滚轮: 循环切换行动项
        if event.type == pygame.MOUSEWHEEL:
            count = len(self.BATTLE_ACTIONS)
            gs.selected_action = (gs.selected_action - event.y) % count
            return True

        if event.type != pygame.KEYDOWN:
            return False

        if event.key == pygame.K_s:
            gs.active_menu = self.MENU_SKILLS
            return True
        elif event.key == pygame.K_d:
            result = CombatSystem.perform_turn(gs, 'defend')
            self._on_turn_result(result)
            return True
        elif event.key == pygame.K_q:
            gs.active_menu = self.MENU_PLAYER_STATUS
            return True
        elif event.key == pygame.K_e:
            gs.active_menu = self.MENU_ESCAPE_CONFIRM
            return True
        elif event.key == pygame.K_i:
            gs.active_menu = self.MENU_ENEMY_INFO
            return True
        elif event.key == pygame.K_b:
            gs.state = 'inventory'
            gs.selected_item_index = 0
            gs.inventory_page = 0
            return True
        elif event.key == pygame.K_h:
            return self._quick_use_potion()
        elif event.key == pygame.K_LEFT:
            gs.selected_action = max(0, gs.selected_action - 1)
            return True
        elif event.key == pygame.K_RIGHT:
            gs.selected_action = min(len(self.BATTLE_ACTIONS) - 1, gs.selected_action + 1)
            return True
        elif event.key == pygame.K_UP:
            gs.selected_action = max(0, gs.selected_action - 3)
            return True
        elif event.key == pygame.K_DOWN:
            gs.selected_action = min(len(self.BATTLE_ACTIONS) - 1, gs.selected_action + 3)
            return True
        elif event.key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE):
            return self._execute_selected_action()
        
        return False
    
    def _quick_use_potion(self):
        """战斗中按 H 快速使用恢复药水(消耗一个回合)。"""
        gs = self.game_state
        player = gs.player
        if not player or not gs.battle_active:
            return False
        from items import use_item
        consumables = [it for it in player.inventory
                       if it.get('type') == 'consumable' and it.get('category') != 'blueprint']
        target = None
        for it in consumables:
            eff = it.get('effect', {})
            if 'heal' in eff and player.hp < player.max_hp:
                target = it
                break
        if target is None:
            for it in consumables:
                eff = it.get('effect', {})
                if ('restore_mp' in eff or 'mana' in eff) and player.mp < player.max_mp:
                    target = it
                    break
        if target is None:
            gs.add_log("没有可用的恢复药水", (255, 180, 100))
            return True
        success, message = use_item(player, target)
        if not success:
            gs.add_log(message, (255, 180, 100))
            return True
        gs.add_log(message, (100, 255, 100))
        if target.get('quantity', 1) > 1:
            target['quantity'] -= 1
        else:
            player.inventory.remove(target)
        result = CombatSystem.perform_item_action(gs)
        self._on_turn_result(result)
        return True

    def _execute_selected_action(self):
        """执行当前选中的行动"""
        gs = self.game_state
        actions = self.BATTLE_ACTIONS
        action_type = actions[gs.selected_action] if gs.selected_action < len(actions) else 'skill'
        
        if action_type == 'skill':
            gs.active_menu = self.MENU_SKILLS
        elif action_type == 'defend':
            result = CombatSystem.perform_turn(gs, 'defend')
            self._on_turn_result(result)
        elif action_type == 'escape':
            gs.active_menu = self.MENU_ESCAPE_CONFIRM
        elif action_type == 'enemy_info':
            gs.active_menu = self.MENU_ENEMY_INFO
        elif action_type == 'inventory':
            gs.state = 'inventory'
            gs.selected_item_index = 0
            gs.inventory_page = 0
        elif action_type == 'player_status':
            gs.active_menu = self.MENU_PLAYER_STATUS
        
        return True
    
    def _handle_skills_menu(self, event):
        """处理技能菜单"""
        gs = self.game_state

        # 鼠标左键: 悬停已同步选中, 点击卡片直接使用; 右键返回行动菜单
        if event.type == pygame.MOUSEBUTTONDOWN:
            if event.button == 1:
                card_rects = getattr(gs, 'ui_skill_card_rects', None) or []
                for idx, rect in card_rects:
                    if rect.collidepoint(event.pos):
                        gs.player.selected_skill_index = idx
                        self._use_skill(idx)
                        return True
                return False
            if event.button == 3:
                gs.active_menu = self.MENU_ACTION
                return True
            return False

        # 滚轮: 上下移动选中项
        if event.type == pygame.MOUSEWHEEL:
            max_idx = len(gs.player.skills) - 1
            gs.player.selected_skill_index = max(0, min(max_idx, gs.player.selected_skill_index - event.y))
            return True

        if event.type != pygame.KEYDOWN:
            return False

        # 数字键1-9, 0选择技能(含小键盘)
        skill_keys = [pygame.K_1, pygame.K_2, pygame.K_3, pygame.K_4,
                      pygame.K_5, pygame.K_6, pygame.K_7, pygame.K_8,
                      pygame.K_9, pygame.K_0]
        keypad_keys = [pygame.K_KP1, pygame.K_KP2, pygame.K_KP3, pygame.K_KP4,
                       pygame.K_KP5, pygame.K_KP6, pygame.K_KP7, pygame.K_KP8,
                       pygame.K_KP9, pygame.K_KP0]
        for i, k in enumerate(skill_keys):
            if event.key == k and i < len(gs.player.skills):
                self._use_skill(i)
                return True
        for i, k in enumerate(keypad_keys):
            if event.key == k and i < len(gs.player.skills):
                self._use_skill(i)
                return True

        # 回车/空格: 使用当前选中技能
        if event.key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE):
            self._use_skill(gs.player.selected_skill_index)
            return True

        # U键升级当前选中技能
        if event.key == pygame.K_u and hasattr(gs.player, 'upgrade_skill'):
            if gs.player.skill_points > 0:
                idx = gs.player.selected_skill_index
                success, msg = gs.player.upgrade_skill(idx)
                gs.add_log(msg, (255, 215, 0) if success else (255, 100, 100))
            else:
                gs.add_log("没有可用技能点！", (255, 100, 100))
            return True
        # 左右键切换选中技能
        elif event.key in (pygame.K_LEFT, pygame.K_a):
            gs.player.selected_skill_index = max(0, gs.player.selected_skill_index - 1)
            return True
        elif event.key in (pygame.K_RIGHT, pygame.K_d):
            max_idx = len(gs.player.skills) - 1
            gs.player.selected_skill_index = min(max_idx, gs.player.selected_skill_index + 1)
            return True
        # 上下键按4列网格跨行移动
        elif event.key == pygame.K_UP:
            gs.player.selected_skill_index = max(0, gs.player.selected_skill_index - 4)
            return True
        elif event.key == pygame.K_DOWN:
            max_idx = len(gs.player.skills) - 1
            gs.player.selected_skill_index = min(max_idx, gs.player.selected_skill_index + 4)
            return True
        elif event.key == pygame.K_BACKSPACE:
            gs.active_menu = self.MENU_ACTION
            return True
        elif event.key == pygame.K_ESCAPE:
            gs.active_menu = self.MENU_ACTION
            return True

        return False
    
    def _use_skill(self, skill_index):
        """使用指定索引的技能"""
        gs = self.game_state
        player = gs.player
        if skill_index < 0 or skill_index >= len(player.skills):
            return
        if hasattr(player, 'is_skill_unlocked') and not player.is_skill_unlocked(skill_index):
            required = player.get_skill_unlock_level(skill_index) if hasattr(player, 'get_skill_unlock_level') else 1
            gs.add_log(f"{player.skills[skill_index]['name']}尚未解锁（需要等级 {required}）", (255, 100, 100))
            return
        # 技能冷却中时直接提示且不消耗回合
        if hasattr(player, 'is_skill_on_cooldown') and player.is_skill_on_cooldown(skill_index):
            gs.add_log(f"{player.skills[skill_index]['name']}冷却中，还需 {player.get_skill_cooldown_remaining(skill_index)} 回合", (255, 100, 100))
            return
        # MP不足时直接提示且不消耗回合, 避免误触导致空过
        cost = player.get_skill_cost(skill_index) if hasattr(player, 'get_skill_cost') else player.skills[skill_index].get('cost', 0)
        if cost > player.mp:
            gs.add_log(f"MP不足，无法使用 {player.skills[skill_index]['name']}（需要 {cost} MP）", (255, 100, 100))
            return
        result = CombatSystem.perform_turn(gs, 'skill', skill_index)
        self._on_turn_result(result)
    
    def _handle_escape_confirm(self, event):
        """处理逃跑确认"""
        gs = self.game_state

        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            rects = getattr(gs, 'ui_escape_confirm_rects', None) or {}
            if rects.get('yes') and rects['yes'].collidepoint(event.pos):
                result = CombatSystem.perform_turn(gs, 'escape')
                self._on_turn_result(result)
                return True
            if rects.get('no') and rects['no'].collidepoint(event.pos):
                gs.active_menu = self.MENU_ACTION
                return True
            return False
        if event.type != pygame.KEYDOWN:
            return False

        if event.key == pygame.K_y:
            result = CombatSystem.perform_turn(gs, 'escape')
            self._on_turn_result(result)
            return True
        elif event.key in (pygame.K_n, pygame.K_ESCAPE):
            gs.active_menu = self.MENU_ACTION
            return True
        
        return False
    
    def _handle_enemy_info(self, event):
        """处理敌人信息界面"""
        gs = self.game_state
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            close_rect = getattr(gs, 'ui_enemy_info_close_rect', None)
            panel_rect = getattr(gs, 'ui_enemy_info_panel_rect', None)
            if close_rect and close_rect.collidepoint(event.pos):
                gs.active_menu = self.MENU_ACTION
                return True
            if panel_rect and not panel_rect.collidepoint(event.pos):
                gs.active_menu = self.MENU_ACTION
                return True
            return True
        if event.type != pygame.KEYDOWN:
            return False
        if event.key in (pygame.K_ESCAPE, pygame.K_BACKSPACE, pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE):
            gs.active_menu = self.MENU_ACTION
            return True
        return False
    
    def _handle_player_status(self, event):
        """处理玩家状态界面"""
        gs = self.game_state
        if event.type != pygame.KEYDOWN:
            return False
        if event.key in (pygame.K_ESCAPE, pygame.K_BACKSPACE):
            gs.active_menu = self.MENU_ACTION
            return True
        if event.key == pygame.K_TAB:
            gs.status_detail_view = not getattr(gs, 'status_detail_view', False)
            return True
        return False
    
    def _on_turn_result(self, result):
        """处理回合结果"""
        gs = self.game_state
        
        if result == 'victory':
            # 战斗胜利，game_state.end_battle 已经处理了后续
            pass
        elif result == 'defeat':
            # 战斗失败
            pass
        elif result == 'escaped':
            # 逃跑成功
            pass
        elif result and isinstance(result, dict) and result.get('escaped'):
            gs.add_log("逃跑失败！", (255, 150, 150))
        
        # 检查战斗是否结束
        if gs.game_over or gs.state != 'game' or not gs.battle_active:
            return
        
        # 重置菜单到主行动菜单
        self.reset()
    
    def is_in_battle_menu(self):
        """检查是否在战斗菜单中"""
        gs = self.game_state
        return gs.state == 'game' and gs.battle_active
