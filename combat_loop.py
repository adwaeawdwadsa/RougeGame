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
    
    # 行动选项
    ACTION_SKILL = 0
    ACTION_ESCAPE = 1
    ACTION_ENEMY_INFO = 2
    ACTION_INVENTORY = 3
    ACTION_PLAYER_STATUS = 4
    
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
        
        if event.key == pygame.K_s:
            gs.active_menu = self.MENU_SKILLS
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
        elif event.key == pygame.K_LEFT:
            gs.selected_action = max(0, gs.selected_action - 1)
            return True
        elif event.key == pygame.K_RIGHT:
            gs.selected_action = min(4, gs.selected_action + 1)
            return True
        elif event.key == pygame.K_UP:
            gs.selected_action = max(0, gs.selected_action - 3)
            return True
        elif event.key == pygame.K_DOWN:
            gs.selected_action = min(4, gs.selected_action + 3)
            return True
        elif event.key == pygame.K_RETURN:
            return self._execute_selected_action()
        
        return False
    
    def _execute_selected_action(self):
        """执行当前选中的行动"""
        gs = self.game_state
        actions = ['skill', 'escape', 'enemy_info', 'inventory', 'player_status']
        action_type = actions[gs.selected_action] if gs.selected_action < len(actions) else 'skill'
        
        if action_type == 'skill':
            gs.active_menu = self.MENU_SKILLS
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
        
        # 数字键1-9, 0选择技能
        skill_keys = [pygame.K_1, pygame.K_2, pygame.K_3, pygame.K_4,
                      pygame.K_5, pygame.K_6, pygame.K_7, pygame.K_8,
                      pygame.K_9, pygame.K_0]
        for i, k in enumerate(skill_keys):
            if event.key == k and i < len(gs.player.skills):
                self._use_skill(i)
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
        result = CombatSystem.perform_turn(gs, 'skill', skill_index)
        self._on_turn_result(result)
    
    def _handle_escape_confirm(self, event):
        """处理逃跑确认"""
        gs = self.game_state
        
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
        if event.key in (pygame.K_ESCAPE, pygame.K_BACKSPACE):
            gs.active_menu = self.MENU_ACTION
            return True
        return False
    
    def _handle_player_status(self, event):
        """处理玩家状态界面"""
        gs = self.game_state
        if event.key in (pygame.K_ESCAPE, pygame.K_BACKSPACE):
            gs.active_menu = self.MENU_ACTION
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
