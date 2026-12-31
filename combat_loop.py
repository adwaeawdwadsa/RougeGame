# combat_loop.py - 战斗循环系统
# Phase 2: 将战斗逻辑从 main.py 中解耦

import pygame
from combat import CombatSystem
from data.classes import ALLY_TARGET_SKILL_TYPES, ENEMY_TARGET_SKILL_TYPES


class CombatLoop:
    """战斗循环处理器 - 封装所有战斗相关的状态管理和事件处理"""
    
    # 战斗菜单状态常量
    MENU_ACTION = 'action'
    MENU_SKILLS = 'skills'
    MENU_HEAL_TARGET = 'heal_target'
    MENU_ENEMY_TARGET = 'enemy_target'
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
    
    def _execute_turn(self, action_type, skill_index=0, target_actor_id=None, target_enemy_index=None):
        """联机时把战斗指令交给权威主机/服务器，单机直接本地结算。"""
        gs = self.game_state
        command = {'type': 'combat_action', 'action_type': action_type, 'skill_index': skill_index}
        if target_actor_id:
            command['target_actor_id'] = target_actor_id
        if target_enemy_index is not None:
            command['target_enemy_index'] = int(target_enemy_index)
        server = getattr(gs, 'mp_server', None)
        if server is not None and getattr(server, '_running', False):
            result = server.apply_local_command(command, actor_id=getattr(gs, 'local_player_id', 'player'))
            if not result.ok:
                if result.message:
                    gs.add_log(result.message, result.color)
                return None
            return result.data.get('raw')
        client = getattr(gs, 'mp_client', None)
        if client is not None and getattr(client, 'connected', False):
            try:
                result = client.send_command(command, timeout=5.0)
            except Exception as exc:
                gs.add_log(f"网络错误: {exc}", (255, 120, 120))
                return None
            if not result.ok:
                if result.message:
                    gs.add_log(result.message, result.color)
                return None
            return result.data.get('raw')
        return CombatSystem.perform_turn(gs, action_type, skill_index,
                                         target_actor_id=target_actor_id,
                                         target_enemy_index=target_enemy_index)

    def reset(self):
        """重置战斗循环状态"""
        gs = self.game_state
        gs.active_menu = self.MENU_ACTION
        gs.selected_action = 0
        gs.heal_target_choices = []
        gs.heal_target_index = 0
        gs.heal_pending_skill_index = None
        gs.enemy_target_choices = []
        gs.enemy_target_index = 0
        gs.enemy_target_pending_skill_index = None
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
        elif menu == self.MENU_HEAL_TARGET:
            return self._handle_heal_target_menu(event)
        elif menu == self.MENU_ENEMY_TARGET:
            return self._handle_enemy_target_menu(event)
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

        # 鼠标左键: 点击行动按钮 / 速度切换 / 点击角色或敌人立绘快捷查看信息
        if event.type == pygame.MOUSEBUTTONDOWN:
            if event.button == 1:
                speed_rect = getattr(gs, 'ui_battle_speed_rect', None)
                if speed_rect and speed_rect.collidepoint(event.pos):
                    from utils import cycle_battle_speed
                    new_speed = cycle_battle_speed(gs.settings)
                    gs.add_log(f"战斗速度切换为 {new_speed}x", (120, 220, 255))
                    try:
                        import sounds
                        sounds.play('ui_click')
                    except Exception:
                        pass
                    return True
                for idx, rect in getattr(gs, 'ui_battle_action_rects', None) or []:
                    if rect.collidepoint(event.pos):
                        gs.selected_action = idx
                        return self._execute_selected_action()
                enemy_rects = getattr(gs, 'ui_battle_enemy_rects', None) or []
                for unit, rect in enemy_rects:
                    if rect.collidepoint(event.pos):
                        alive = gs.get_alive_enemies() if hasattr(gs, 'get_alive_enemies') else []
                        if len(alive) > 1 and unit is not gs.current_enemy and hasattr(gs, 'select_enemy_target'):
                            gs.select_enemy_target(enemy=unit)
                            gs.add_log(f"切换目标：{unit.name}", (255, 200, 100))
                            try:
                                import sounds
                                sounds.play('ui_click')
                            except Exception:
                                pass
                            return True
                        gs.active_menu = self.MENU_ENEMY_INFO
                        return True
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
            result = self._execute_turn('defend')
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
        elif event.key == pygame.K_f:
            from utils import cycle_battle_speed
            new_speed = cycle_battle_speed(gs.settings)
            gs.add_log(f"战斗速度切换为 {new_speed}x", (120, 220, 255))
            try:
                import sounds
                sounds.play('ui_click')
            except Exception:
                pass
            return True
        elif event.key == pygame.K_TAB:
            if hasattr(gs, 'cycle_enemy_target'):
                target = gs.cycle_enemy_target(1)
                alive = gs.get_alive_enemies() if hasattr(gs, 'get_alive_enemies') else []
                if target is not None and len(alive) > 1:
                    gs.add_log(f"切换目标：{target.name}", (255, 200, 100))
                    try:
                        import sounds
                        sounds.play('ui_click')
                    except Exception:
                        pass
            return True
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
            result = self._execute_turn('defend')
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
        # 多人联机: 治疗/护盾/增益类技能先选择生效目标(存活队友/自身)
        skill = player.skills[skill_index]
        if skill.get('type') in ALLY_TARGET_SKILL_TYPES and self._should_choose_heal_target():
            self._open_heal_target_menu(skill_index)
            return
        # 多敌人编队: 伤害/控制类单体技能先选择释放目标
        if self._should_choose_enemy_target(skill):
            self._open_enemy_target_menu(skill_index)
            return
        result = self._execute_turn('skill', skill_index)
        self._on_turn_result(result)

    def _alive_party_ids(self):
        """按队伍顺序返回存活队员的 actor_id 列表。"""
        gs = self.game_state
        players = getattr(gs, 'players', None) or {}
        alive = []
        for actor_id, member in players.items():
            if member is None:
                continue
            if member.is_dead() or getattr(member, 'hp', 1) <= 0:
                continue
            alive.append(actor_id)
        return alive

    def _should_choose_heal_target(self):
        """仅在多人合作战斗且存活队友多于1人时需要选择治疗目标。"""
        gs = self.game_state
        if not (hasattr(gs, 'is_coop_battle') and gs.is_coop_battle()):
            return False
        return len(self._alive_party_ids()) > 1

    def _default_heal_target_index(self, choices):
        """默认选中生命比例最低的存活队员（比例并列时优先自己）。"""
        gs = self.game_state
        local_id = getattr(gs, 'local_player_id', None) or getattr(gs.player, 'actor_id', 'player')
        best_idx = 0
        best_key = None
        for i, actor_id in enumerate(choices):
            member = gs.get_player(actor_id) if hasattr(gs, 'get_player') else None
            if member is None:
                continue
            ratio = member.hp / max(1, member.max_hp)
            key = (ratio, 0 if actor_id == local_id else 1)
            if best_key is None or key < best_key:
                best_key = key
                best_idx = i
        return best_idx

    def _open_heal_target_menu(self, skill_index):
        gs = self.game_state
        choices = self._alive_party_ids()
        gs.heal_pending_skill_index = skill_index
        gs.heal_target_choices = choices
        gs.heal_target_index = self._default_heal_target_index(choices)
        gs.active_menu = self.MENU_HEAL_TARGET

    def _cancel_heal_target(self):
        gs = self.game_state
        gs.heal_target_choices = []
        gs.heal_target_index = 0
        gs.heal_pending_skill_index = None
        gs.active_menu = self.MENU_SKILLS
        return True

    def _handle_heal_target_menu(self, event):
        """处理治疗目标选择菜单: 点击/方向键/数字键选择, 回车确认, 右键/ESC返回。"""
        gs = self.game_state
        choices = list(getattr(gs, 'heal_target_choices', []) or [])
        if not choices:
            return self._cancel_heal_target()

        if event.type == pygame.MOUSEBUTTONDOWN:
            if event.button == 1:
                for actor_id, rect in getattr(gs, 'ui_heal_target_rects', None) or []:
                    if rect.collidepoint(event.pos):
                        return self._confirm_heal_target(actor_id)
                return False
            if event.button == 3:
                return self._cancel_heal_target()
            return False

        if event.type == pygame.MOUSEWHEEL:
            idx = (int(getattr(gs, 'heal_target_index', 0) or 0) - event.y) % len(choices)
            gs.heal_target_index = idx
            return True

        if event.type != pygame.KEYDOWN:
            return False

        idx = int(getattr(gs, 'heal_target_index', 0) or 0) % len(choices)
        if event.key in (pygame.K_LEFT, pygame.K_a, pygame.K_UP, pygame.K_w):
            gs.heal_target_index = (idx - 1) % len(choices)
            return True
        if event.key in (pygame.K_RIGHT, pygame.K_d, pygame.K_DOWN, pygame.K_s, pygame.K_TAB):
            gs.heal_target_index = (idx + 1) % len(choices)
            return True
        number_keys = [pygame.K_1, pygame.K_2, pygame.K_3, pygame.K_4,
                       pygame.K_5, pygame.K_6, pygame.K_7, pygame.K_8,
                       pygame.K_9, pygame.K_0]
        keypad_keys = [pygame.K_KP1, pygame.K_KP2, pygame.K_KP3, pygame.K_KP4,
                       pygame.K_KP5, pygame.K_KP6, pygame.K_KP7, pygame.K_KP8,
                       pygame.K_KP9, pygame.K_KP0]
        for i, key in enumerate(number_keys):
            if event.key == key and i < len(choices):
                gs.heal_target_index = i
                return True
        for i, key in enumerate(keypad_keys):
            if event.key == key and i < len(choices):
                gs.heal_target_index = i
                return True
        if event.key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE):
            return self._confirm_heal_target(choices[idx])
        if event.key in (pygame.K_ESCAPE, pygame.K_BACKSPACE):
            return self._cancel_heal_target()
        return False

    def _confirm_heal_target(self, actor_id):
        """确认治疗目标并释放技能（含技能状态二次校验）。"""
        gs = self.game_state
        skill_index = getattr(gs, 'heal_pending_skill_index', None)
        choices = list(getattr(gs, 'heal_target_choices', []) or [])
        gs.heal_target_choices = []
        gs.heal_target_index = 0
        gs.heal_pending_skill_index = None
        gs.active_menu = self.MENU_ACTION
        if skill_index is None or actor_id not in choices:
            return False
        player = gs.player
        if player is None or skill_index < 0 or skill_index >= len(player.skills):
            return False
        target_member = gs.get_player(actor_id) if hasattr(gs, 'get_player') else None
        if target_member is None or target_member.is_dead() or getattr(target_member, 'hp', 1) <= 0:
            gs.add_log("目标已无法选择，请重新选择", (255, 100, 100))
            gs.active_menu = self.MENU_SKILLS
            return True
        skill_name = player.skills[skill_index]['name']
        if hasattr(player, 'is_skill_on_cooldown') and player.is_skill_on_cooldown(skill_index):
            gs.add_log(f"{skill_name}冷却中，还需 {player.get_skill_cooldown_remaining(skill_index)} 回合", (255, 100, 100))
            return True
        cost = player.get_skill_cost(skill_index) if hasattr(player, 'get_skill_cost') else player.skills[skill_index].get('cost', 0)
        if cost > player.mp:
            gs.add_log(f"MP不足，无法使用 {skill_name}（需要 {cost} MP）", (255, 100, 100))
            return True
        result = self._execute_turn('skill', skill_index, target_actor_id=actor_id)
        self._on_turn_result(result)
        return True

    # ----- 多敌人编队: 技能释放目标选择 -----

    def _should_choose_enemy_target(self, skill):
        """多敌人编队下，非群体的伤害/控制类技能需要选择释放目标。"""
        gs = self.game_state
        if not skill or skill.get('aoe'):
            return False
        if skill.get('type') not in ENEMY_TARGET_SKILL_TYPES:
            return False
        alive = gs.get_alive_enemies() if hasattr(gs, 'get_alive_enemies') else []
        return len(alive) > 1

    def _open_enemy_target_menu(self, skill_index):
        gs = self.game_state
        enemies = gs.get_enemies() if hasattr(gs, 'get_enemies') else []
        choices = [i for i, enemy in enumerate(enemies)
                   if enemy is not None and getattr(enemy, 'is_alive', False)
                   and getattr(enemy, 'hp', 0) > 0]
        if not choices:
            return
        gs.enemy_target_choices = choices
        default_pos = 0
        current = getattr(gs, 'current_enemy', None)
        for pos, enemy_index in enumerate(choices):
            if enemies[enemy_index] is current:
                default_pos = pos
                break
        gs.enemy_target_index = default_pos
        gs.enemy_target_pending_skill_index = skill_index
        gs.active_menu = self.MENU_ENEMY_TARGET

    def _cancel_enemy_target(self):
        gs = self.game_state
        gs.enemy_target_choices = []
        gs.enemy_target_index = 0
        gs.enemy_target_pending_skill_index = None
        gs.active_menu = self.MENU_SKILLS
        return True

    def _handle_enemy_target_menu(self, event):
        """处理技能释放目标选择菜单: 点击/方向键/数字键选择, 回车/点击确认, 右键/ESC返回。"""
        gs = self.game_state
        choices = list(getattr(gs, 'enemy_target_choices', []) or [])
        if not choices:
            return self._cancel_enemy_target()

        if event.type == pygame.MOUSEBUTTONDOWN:
            if event.button == 1:
                for enemy_index, rect in getattr(gs, 'ui_enemy_target_rects', None) or []:
                    if rect.collidepoint(event.pos):
                        return self._confirm_enemy_target(enemy_index)
                enemies = gs.get_enemies() if hasattr(gs, 'get_enemies') else []
                for unit, rect in getattr(gs, 'ui_battle_enemy_rects', None) or []:
                    if rect.collidepoint(event.pos):
                        try:
                            idx = enemies.index(unit)
                        except ValueError:
                            continue
                        if idx in choices:
                            return self._confirm_enemy_target(idx)
                return False
            if event.button == 3:
                return self._cancel_enemy_target()
            return False

        if event.type == pygame.MOUSEWHEEL:
            idx = (int(getattr(gs, 'enemy_target_index', 0) or 0) - event.y) % len(choices)
            gs.enemy_target_index = idx
            return True

        if event.type != pygame.KEYDOWN:
            return False

        idx = int(getattr(gs, 'enemy_target_index', 0) or 0) % len(choices)
        if event.key in (pygame.K_LEFT, pygame.K_a, pygame.K_UP, pygame.K_w):
            gs.enemy_target_index = (idx - 1) % len(choices)
            return True
        if event.key in (pygame.K_RIGHT, pygame.K_d, pygame.K_DOWN, pygame.K_s, pygame.K_TAB):
            gs.enemy_target_index = (idx + 1) % len(choices)
            return True
        number_keys = [pygame.K_1, pygame.K_2, pygame.K_3, pygame.K_4,
                       pygame.K_5, pygame.K_6, pygame.K_7, pygame.K_8,
                       pygame.K_9, pygame.K_0]
        keypad_keys = [pygame.K_KP1, pygame.K_KP2, pygame.K_KP3, pygame.K_KP4,
                       pygame.K_KP5, pygame.K_KP6, pygame.K_KP7, pygame.K_KP8,
                       pygame.K_KP9, pygame.K_KP0]
        for i, key in enumerate(number_keys):
            if event.key == key and i < len(choices):
                gs.enemy_target_index = i
                return True
        for i, key in enumerate(keypad_keys):
            if event.key == key and i < len(choices):
                gs.enemy_target_index = i
                return True
        if event.key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE):
            return self._confirm_enemy_target(choices[idx])
        if event.key in (pygame.K_ESCAPE, pygame.K_BACKSPACE):
            return self._cancel_enemy_target()
        return False

    def _confirm_enemy_target(self, enemy_index):
        """确认技能释放目标并结算技能（含冷却/MP/目标状态二次校验）。"""
        gs = self.game_state
        skill_index = getattr(gs, 'enemy_target_pending_skill_index', None)
        choices = list(getattr(gs, 'enemy_target_choices', []) or [])
        gs.enemy_target_choices = []
        gs.enemy_target_index = 0
        gs.enemy_target_pending_skill_index = None
        gs.active_menu = self.MENU_ACTION
        if skill_index is None or enemy_index not in choices:
            return False
        player = gs.player
        if player is None or skill_index < 0 or skill_index >= len(player.skills):
            return False
        enemies = gs.get_enemies() if hasattr(gs, 'get_enemies') else []
        if enemy_index < 0 or enemy_index >= len(enemies):
            gs.add_log("目标已无法选择，请重新选择", (255, 100, 100))
            gs.active_menu = self.MENU_SKILLS
            return True
        target_enemy = enemies[enemy_index]
        if (target_enemy is None or not getattr(target_enemy, 'is_alive', False)
                or getattr(target_enemy, 'hp', 0) <= 0):
            gs.add_log("目标已倒下，请重新选择", (255, 100, 100))
            gs.active_menu = self.MENU_SKILLS
            return True
        skill_name = player.skills[skill_index].get('name', '技能')
        if hasattr(player, 'is_skill_on_cooldown') and player.is_skill_on_cooldown(skill_index):
            gs.add_log(f"{skill_name}冷却中，还需 {player.get_skill_cooldown_remaining(skill_index)} 回合", (255, 100, 100))
            return True
        cost = player.get_skill_cost(skill_index) if hasattr(player, 'get_skill_cost') else player.skills[skill_index].get('cost', 0)
        if cost > player.mp:
            gs.add_log(f"MP不足，无法使用 {skill_name}（需要 {cost} MP）", (255, 100, 100))
            return True
        if hasattr(gs, 'select_enemy_target'):
            gs.select_enemy_target(enemy=target_enemy)
        gs.add_log(f"选择目标：{target_enemy.name}", (255, 200, 100))
        result = self._execute_turn('skill', skill_index, target_enemy_index=enemy_index)
        self._on_turn_result(result)
        return True
    
    def _handle_escape_confirm(self, event):
        """处理逃跑确认"""
        gs = self.game_state

        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            rects = getattr(gs, 'ui_escape_confirm_rects', None) or {}
            if rects.get('yes') and rects['yes'].collidepoint(event.pos):
                result = self._execute_turn('escape')
                self._on_turn_result(result)
                return True
            if rects.get('no') and rects['no'].collidepoint(event.pos):
                gs.active_menu = self.MENU_ACTION
                return True
            return False
        if event.type != pygame.KEYDOWN:
            return False

        if event.key == pygame.K_y:
            result = self._execute_turn('escape')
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
            if getattr(gs, 'relic_overview_open', False):
                gs.relic_overview_open = False
                return True
            gs.active_menu = self.MENU_ACTION
            return True
        if event.key == pygame.K_r:
            gs.relic_overview_open = not getattr(gs, 'relic_overview_open', False)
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
