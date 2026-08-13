# combat.py
import random
from game_state import GameState
from utils import random_range

class CombatSystem:
    """战斗系统 - 增强版，包含连击、先手、无伤奖励"""
    
    @staticmethod
    def _update_combo(game_state, damage_dealt):
        """更新连击计数"""
        if damage_dealt > 0:
            game_state.current_combo += 1
            game_state.combo_timer = 3  # 3回合内延续连击
        else:
            game_state.current_combo = max(0, game_state.current_combo - 1)
        game_state.max_combo_reached = max(game_state.max_combo_reached, game_state.current_combo)
        return game_state.current_combo
    
    @staticmethod
    def _get_combo_multiplier(combo_count):
        """连击增伤倍率"""
        if combo_count >= 15:
            return 2.0
        elif combo_count >= 10:
            return 1.7
        elif combo_count >= 5:
            return 1.4
        elif combo_count >= 3:
            return 1.2
        return 1.0
    
    @staticmethod
    def _get_combo_color(combo_count):
        """连击显示颜色"""
        if combo_count >= 15:
            return (255, 50, 50)
        elif combo_count >= 10:
            return (255, 100, 50)
        elif combo_count >= 5:
            return (255, 180, 50)
        elif combo_count >= 3:
            return (255, 230, 100)
        return (255, 255, 255)
    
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
        
        # 连击倒计时
        if game_state.combo_timer > 0:
            game_state.combo_timer -= 1
            if game_state.combo_timer <= 0:
                if game_state.current_combo >= 3:
                    game_state.add_log(f"连击中断！（原连击 {game_state.current_combo}）", (150, 150, 150))
                game_state.current_combo = 0
        
        if action_type == 'attack':
            # 普通攻击（含暴击、元素、斩杀、连击）
            if hasattr(player, 'calculate_attack'):
                total_dmg, elem_dmg, is_crit, is_double = player.calculate_attack(enemy)
                
                # 连击增伤
                combo_count = game_state.current_combo
                combo_mult = CombatSystem._get_combo_multiplier(combo_count)
                if combo_mult > 1.0:
                    extra_dmg = int(total_dmg * (combo_mult - 1))
                    enemy.hp = max(0, enemy.hp - extra_dmg)
                    total_dmg += extra_dmg
                
                # 更新连击
                if total_dmg > 0:
                    game_state.current_combo += 1
                    game_state.combo_timer = 3
                
                crit_str = " 暴击!" if is_crit else ""
                double_str = " 连击!" if is_double else ""
                combo_str = ""
                if game_state.current_combo >= 3:
                    color = CombatSystem._get_combo_color(game_state.current_combo)
                    combo_str = f"  [{game_state.current_combo}连击!]"
                
                elem_str = ""
                for elem, val in elem_dmg.items():
                    if val > 0:
                        elem_names = {'fire': '火', 'ice': '冰', 'lightning': '雷', 'poison': '毒'}
                        elem_str += f" {elem_names.get(elem, elem)}{val}"
                
                game_state.add_log(
                    f"{player.name} 攻击 {enemy.name}，造成 {total_dmg} 点伤害{crit_str}{double_str}{combo_str}{elem_str}", 
                    (255, 200, 100) if not is_crit else (255, 100, 100)
                )
                result = {'damage': total_dmg, 'crit': is_crit, 'double': is_double, 'combo': game_state.current_combo}
            else:
                damage = player.get_attack_power()
                actual_damage = enemy.take_damage(damage)
                CombatSystem._update_combo(game_state, actual_damage)
                game_state.add_log(f"{player.name} 攻击 {enemy.name}，造成 {actual_damage} 点伤害", (255, 200, 100))
                result = {'damage': actual_damage}
            
        elif action_type == 'skill':
            # 使用技能
            skill_result, message = player.use_skill(skill_index, enemy)
            game_state.add_log(message)
            if skill_result and skill_result.get('damage', 0) > 0:
                CombatSystem._update_combo(game_state, skill_result['damage'])
            result = skill_result
            
        elif action_type == 'defend':
            # 防御：恢复HP、提升防御、重置连击倒计时
            heal_amt = random_range(5, 12)
            mp_restore = random_range(3, 6)
            player.heal(heal_amt)
            player.restore_mp(mp_restore)
            player.add_status('def_up', 40, 2, '防御')
            game_state.add_log(f"{player.name} 进入防御姿态，恢复 {heal_amt} HP 和 {mp_restore} MP", (100, 200, 255))
            result = {'heal': heal_amt, 'mp_restore': mp_restore}
            
        elif action_type == 'escape':
            # 逃跑
            success = game_state.escape_battle()
            if success:
                return 'escaped'
            result = {'escaped': False}
        
        # 检查敌人是否死亡
        if enemy.is_dead():
            # 首杀奖励
            if not hasattr(game_state, 'first_kill_bonus_given'):
                game_state.first_kill_bonus_given = False
            if game_state.current_combo >= 5:
                game_state.add_log(f"🔥 高连击终结！{game_state.current_combo} 连击奖励！", (255, 100, 50))
                bonus_mult = 1.0 + game_state.current_combo * 0.05
                game_state._combo_finisher_mult = bonus_mult
            game_state.add_log(f"{enemy.name} 被击败了！", (255, 200, 50))
            game_state.end_battle(victory=True)
            return 'victory'
        
        # 玩家回合结束：结算玩家状态效果
        player.tick_statuses(log=lambda msg: game_state.add_log(msg, (180, 180, 220)))
        if player.is_dead():
            game_state.add_log(f"{player.name} 被击败了...", (255, 50, 50))
            game_state.current_combo = 0
            game_state.end_battle(victory=False)
            return 'defeat'
        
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
        
        # 眩晕跳过回合
        if enemy.stunned or enemy.has_status('stun'):
            game_state.add_log(f"{enemy.name} 处于眩晕状态，无法行动！", (200, 200, 100))
            enemy.tick_statuses(log=lambda msg: game_state.add_log(msg, (180, 180, 220)))
            if enemy.is_dead():
                game_state.add_log(f"{enemy.name} 被击败了！", (255, 200, 50))
                game_state.end_battle(victory=True)
                return 'victory'
            return {'enemy_action': 'stunned'}
        
        # 敌人AI
        action_type, data, message = enemy.ai_action(player)
        game_state.add_log(message, (255, 150, 150))
        
        # 玩家受到伤害，打断连击
        if data and data.get('damage', 0) > 0:
            if game_state.current_combo >= 3:
                game_state.add_log(f"受到攻击，连击中断！", (200, 100, 100))
            game_state.current_combo = 0
            game_state._player_hit_this_battle = True
        
        # 敌人回合结束：结算敌人状态效果
        enemy.tick_statuses(log=lambda msg: game_state.add_log(msg, (180, 180, 220)))
        
        # 检查敌人是否因中毒死亡
        if enemy.is_dead():
            game_state.add_log(f"{enemy.name} 被击败了！", (255, 200, 50))
            game_state.end_battle(victory=True)
            return 'victory'
        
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
