# combat.py
import random
from game_state import GameState
from utils import random_range

class CombatSystem:
    """战斗系统"""
    
    @staticmethod
    def process_player_action(game_state, action_type, skill_index=0):
        """处理玩家行动"""
        if not game_state.battle_active:
            return
        
        player = game_state.player
        enemy = game_state.current_enemy
        
        if enemy is None or not enemy.is_alive:
            return
        
        result = None
        
        if action_type == 'attack':
            # 普通攻击
            damage = player.get_attack_power()
            actual_damage = enemy.take_damage(damage)
            game_state.add_log(f"{player.name} 攻击 {enemy.name}，造成 {actual_damage} 点伤害", (255, 200, 100))
            result = {'damage': actual_damage}
            
        elif action_type == 'skill':
            # 使用技能
            skill_result, message = player.use_skill(skill_index, enemy)
            game_state.add_log(message)
            result = skill_result
            
        elif action_type == 'defend':
            # 防御
            heal_amt = random_range(3, 8)
            player.heal(heal_amt)
            game_state.add_log(f"{player.name} 防御并恢复了 {heal_amt} HP", (100, 200, 255))
            result = {'heal': heal_amt}
            
        elif action_type == 'escape':
            # 逃跑
            success = game_state.escape_battle()
            if success:
                return 'escaped'
            result = {'escaped': False}
        
        # 检查敌人是否死亡
        if enemy.is_dead():
            game_state.add_log(f"{enemy.name} 被击败了！", (255, 200, 50))
            game_state.end_battle(victory=True)
            return 'victory'
        
        # 敌人回合（如果战斗仍在进行且未逃跑）
        if game_state.battle_active and enemy.is_alive:
            return CombatSystem.process_enemy_turn(game_state)
        
        return result
    
    @staticmethod
    def process_enemy_turn(game_state):
        """处理敌人回合"""
        enemy = game_state.current_enemy
        player = game_state.player
        
        if enemy is None or not enemy.is_alive:
            return
        
        # 敌人AI
        action_type, data, message = enemy.ai_action(player)
        game_state.add_log(message, (255, 150, 150))
        
        # 检查玩家是否死亡
        if player.is_dead():
            game_state.add_log(f"{player.name} 被击败了...", (255, 50, 50))
            game_state.end_battle(victory=False)
            return 'defeat'
        
        return {'enemy_action': action_type, 'data': data}
    
    @staticmethod
    def perform_turn(game_state, action_type, skill_index=0):
        """执行完整回合"""
        if not game_state.battle_active:
            return
        
        # 玩家行动
        result = CombatSystem.process_player_action(game_state, action_type, skill_index)
        
        # 如果战斗结束或玩家死亡，返回
        if result == 'victory' or result == 'defeat' or result == 'escaped':
            return result
        
        return result