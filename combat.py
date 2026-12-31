# combat.py
import random
import relics
import sounds
from game_state import GameState
from data.classes import ALLY_TARGET_SKILL_TYPES

# 连击终结技阈值与倍率(唯一事实源,降序)
COMBO_THRESHOLDS = [(15, 2.0), (10, 1.7), (5, 1.4), (3, 1.2)]
# 基础连击计数上限(遗物【无尽连击】可 +3)
COMBO_BASE_CAP = 15

# 元素/技能类型 → 战斗特效 key（对应 assets/images/effects/ 下的帧目录）
_ELEMENT_FX_MAP = {
    'fire': 'fire', 'ice': 'ice', 'lightning': 'lightning',
    'poison': 'poison', 'shadow': 'shadow',
}
_SKILL_FX_MAP = {
    'fire': 'fire', 'ice': 'ice', 'lightning': 'lightning',
    'shadow': 'shadow', 'drain': 'shadow', 'debuff_damage': 'shadow',
    'poison': 'poison', 'poison_damage': 'poison',
    'heal': 'heal', 'shield_heal': 'heal', 'cleanse': 'heal',
    'shield': 'heal', 'buff': 'heal',
    'physical': 'hit', 'multi_hit': 'hit',
}
_PLAYER_FX_X = 0.15
_ENEMY_FX_X = 0.85
_FX_Y = 0.40


def _enemy_fx_x(enemy):
    """敌人飘字/特效的水平位置；多敌人编队时使用各自的站位。"""
    try:
        return float(getattr(enemy, 'battle_x', _ENEMY_FX_X))
    except (TypeError, ValueError):
        return _ENEMY_FX_X


def _choose_basic_effect(elem_dmg, is_crit):
    """普攻特效：暴击优先，其次取伤害最高的元素，否则为命中特效。"""
    if is_crit:
        return 'crit'
    if elem_dmg:
        best_elem, best_val = max(elem_dmg.items(), key=lambda kv: kv[1] or 0)
        if best_val and best_val > 0:
            return _ELEMENT_FX_MAP.get(best_elem, 'hit')
    return 'hit'


def _choose_skill_effect(player, skill_index, skill_result):
    """技能特效：按技能类型映射，物理/多段暴击时改用暴击特效。"""
    skill_type = ''
    try:
        skill_type = player.skills[skill_index].get('type', '')
    except (AttributeError, IndexError, TypeError):
        skill_type = ''
    if skill_type in ('physical', 'multi_hit'):
        if skill_result and skill_result.get('is_crit'):
            return 'crit'
    if skill_type in ('heal', 'shield_heal', 'cleanse'):
        return 'heal'
    return _SKILL_FX_MAP.get(skill_type, 'hit')


def _spawn_battle_effect(game_state, name, x, y):
    if not name:
        return
    try:
        import effects
        effects.spawn_battle_effect(game_state, name, x, y + 0.08)
    except Exception:
        pass

class CombatSystem:
    """战斗系统 - 增强版，包含连击、先手、无伤奖励"""
    
    @staticmethod
    def _combo_cap(player):
        cap = COMBO_BASE_CAP
        if player is not None:
            cap += int(relics.get_relic_mod(player, 'combo_cap_add'))
        return max(1, cap)

    @staticmethod
    def _try_auto_potion(game_state, player):
        """遗物【应急药剂】：生命首次低于30%时自动使用一瓶治疗药水(每场1次)。"""
        if game_state is None or player is None or not getattr(player, 'is_alive', False):
            return False
        if not relics.has_relic_flag(player, 'auto_potion'):
            return False
        if player.hp > player.max_hp * 0.30:
            return False
        used = getattr(player, '_relic_battle_used', None)
        if not isinstance(used, dict):
            used = {}
            player._relic_battle_used = used
        if used.get('auto_potion'):
            return False
        inv = getattr(player, 'inventory', None) or []
        potion = None
        for item in inv:
            if item.get('type') != 'consumable':
                continue
            effect = item.get('effect') or {}
            if (effect.get('heal', 0) or 0) > 0:
                potion = item
                break
        if potion is None:
            return False
        from items import use_item
        ok, msg = use_item(player, potion)
        if not ok:
            return False
        used['auto_potion'] = True
        qty = int(potion.get('quantity', 1) or 1)
        if qty <= 1:
            inv.remove(potion)
        else:
            potion['quantity'] = qty - 1
        game_state.add_log(f"✦ 遗物【应急药剂】自动触发：{msg}", (150, 255, 180))
        game_state.add_floating_text("自动药水", _PLAYER_FX_X, _FX_Y, (150, 255, 180), effect='heal')
        return True

    @staticmethod
    def _apply_player_turn_end_relics(game_state, player):
        """玩家回合结束的遗物效果：回合扣血与自动药水检查。"""
        if game_state is None or player is None:
            return
        if getattr(player, 'is_alive', False) and hasattr(player, 'get_talent_stat'):
            drain = relics.get_relic_mod(player, 'turn_hp_drain_pct')
            if drain > 0:
                dmg = max(1, int(player.max_hp * drain / 100.0))
                before = player.hp
                player.hp = max(1, player.hp - dmg)
                actual = before - player.hp
                if actual > 0:
                    game_state.add_log(f"✦ 遗物【无尽连击】反噬：{player.name} 损失 {actual} 点生命",
                                       (255, 150, 120))
        CombatSystem._try_auto_potion(game_state, player)

    @staticmethod
    def _update_combo(game_state, damage_dealt):
        """更新连击计数"""
        if damage_dealt > 0:
            cap = CombatSystem._combo_cap(getattr(game_state, 'player', None))
            game_state.current_combo = min(cap, game_state.current_combo + 1)
            game_state.combo_timer = 3  # 3回合内延续连击
        else:
            game_state.current_combo = max(0, game_state.current_combo - 1)
        game_state.max_combo_reached = max(game_state.max_combo_reached, game_state.current_combo)
        if hasattr(game_state, 'record_battle_combo'):
            game_state.record_battle_combo(game_state.current_combo)
        return game_state.current_combo
    
    @staticmethod
    def _get_combo_multiplier(combo_count):
        """连击增伤倍率"""
        for threshold, mult in COMBO_THRESHOLDS:
            if combo_count >= threshold:
                return mult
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
    def _perform_basic_attack(game_state, player, enemy):
        """执行完整普攻: 连击增伤、暴击、斩杀、元素、连击几率、生命汲取"""
        combo_count = game_state.current_combo
        combo_mult = CombatSystem._get_combo_multiplier(combo_count)
        try:
            total_dmg, elem_dmg, is_crit, is_double = player.calculate_attack(
                enemy, combo_mult=combo_mult, game_state=game_state)
        except TypeError as exc:
            if 'game_state' not in str(exc):
                raise
            total_dmg, elem_dmg, is_crit, is_double = player.calculate_attack(
                enemy, combo_mult=combo_mult)

        if total_dmg > 0:
            cap = CombatSystem._combo_cap(player)
            game_state.current_combo = min(cap, game_state.current_combo + 1)
            game_state.combo_timer = 3
        game_state.max_combo_reached = max(game_state.max_combo_reached, game_state.current_combo)
        if hasattr(game_state, 'record_battle_combo'):
            game_state.record_battle_combo(game_state.current_combo)

        crit_str = " 暴击!" if is_crit else ""
        double_str = " 连击!" if is_double else ""
        combo_str = ""
        if game_state.current_combo >= 3:
            combo_str = f"  [{game_state.current_combo}连击!]"
        elem_str = ""
        elem_names = {'fire': '火', 'ice': '冰', 'lightning': '雷', 'poison': '毒', 'shadow': '影'}
        for elem, val in elem_dmg.items():
            if val > 0:
                elem_str += f" {elem_names.get(elem, elem)}{val}"

        game_state.add_log(
            f"{player.name} 攻击 {enemy.name}，造成 {total_dmg} 点伤害{crit_str}{double_str}{combo_str}{elem_str}",
            (255, 200, 100) if not is_crit else (255, 100, 100)
        )
        if total_dmg > 0:
            game_state.add_floating_text(
                f"暴击! -{total_dmg}" if is_crit else f"-{total_dmg}",
                _enemy_fx_x(enemy), _FX_Y, (255, 90, 90) if is_crit else (255, 220, 120), big=is_crit,
                effect=_choose_basic_effect(elem_dmg, is_crit))
            sounds.play('crit' if is_crit else 'hit')
        return {'damage': total_dmg, 'crit': is_crit, 'double': is_double, 'combo': game_state.current_combo}

    @staticmethod
    def process_player_action(game_state, action_type, skill_index=0, target_actor_id=None,
                              target_enemy_index=None):
        """处理玩家行动"""
        if not game_state.battle_active:
            return
        
        player = game_state.player
        # 技能目标选择: 按索引指定本回合的攻击目标(多敌人编队)
        if target_enemy_index is not None and hasattr(game_state, 'get_enemies'):
            try:
                enemies = game_state.get_enemies()
                idx = int(target_enemy_index)
                if 0 <= idx < len(enemies):
                    chosen = enemies[idx]
                    if (chosen is not None and getattr(chosen, 'is_alive', False)
                            and getattr(chosen, 'hp', 0) > 0):
                        game_state.current_enemy = chosen
                        game_state.selected_enemy_index = idx
            except (TypeError, ValueError):
                pass
        enemy = (game_state.get_target_enemy() if hasattr(game_state, 'get_target_enemy')
                 else game_state.current_enemy)
        
        if enemy is None or not enemy.is_alive:
            return
        
        # 治疗/护盾/增益类技能在多人联机下可指定友方目标(默认自身)
        ally_target = None
        if action_type == 'skill' and target_actor_id:
            try:
                skill_type = player.skills[skill_index].get('type', '')
            except (AttributeError, IndexError, TypeError):
                skill_type = ''
            if skill_type in ALLY_TARGET_SKILL_TYPES:
                candidate = game_state.get_player(target_actor_id) if hasattr(game_state, 'get_player') else None
                if candidate is not None and candidate is not player and \
                        not candidate.is_dead() and getattr(candidate, 'hp', 1) > 0:
                    ally_target = candidate
        
        result = None

        # 技能冷却中: 直接提示且不消耗回合
        if (action_type == 'skill' and hasattr(player, 'is_skill_on_cooldown')
                and player.is_skill_on_cooldown(skill_index)):
            skill_name = (player.skills[skill_index]['name']
                          if 0 <= skill_index < len(player.skills) else '技能')
            game_state.add_log(
                f"{skill_name}冷却中，还需 {player.get_skill_cooldown_remaining(skill_index)} 回合",
                (255, 100, 100))
            return None

        # 玩家被眩晕: 跳过行动(与敌人侧对称, combat.py 敌人回合有相同检查)
        if player.stunned or player.has_status('stun'):
            game_state.add_log(f"{player.name} 处于眩晕状态，无法行动！", (200, 200, 100))
            if hasattr(player, 'tick_skill_cooldowns'):
                player.tick_skill_cooldowns()
            player.tick_statuses(log=lambda msg: game_state.add_log(msg, (180, 180, 220)))
            CombatSystem._apply_player_turn_end_relics(game_state, player)
            if player.is_dead():
                game_state.add_log(f"{player.name} 被击败了...", (255, 50, 50))
                game_state.current_combo = 0
                if hasattr(game_state, 'is_coop_battle') and game_state.is_coop_battle() and not game_state.all_players_dead():
                    if game_state.advance_coop_turn() and game_state.battle_active and enemy.is_alive:
                        return CombatSystem.process_enemy_turn(game_state)
                    return result
                game_state.end_battle(victory=False)
                return 'defeat'
            if game_state.battle_active and enemy.is_alive:
                if hasattr(game_state, 'is_coop_battle') and game_state.is_coop_battle():
                    if game_state.advance_coop_turn():
                        return CombatSystem.process_enemy_turn(game_state)
                    return result
                return CombatSystem.process_enemy_turn(game_state)
            return result

        # 连击倒计时(防御会稳住连击, 不在此处递减/中断)
        if action_type != 'defend' and game_state.combo_timer > 0:
            game_state.combo_timer -= 1
            if game_state.combo_timer <= 0:
                if game_state.current_combo >= 3:
                    game_state.add_log(f"连击中断！（原连击 {game_state.current_combo}）", (150, 150, 150))
                game_state.current_combo = 0

        # 普攻: 技能0(普通攻击)与 attack 行动统一走完整普攻结算,
        # 使连击增伤/连击几率/生命汲取/元素伤害等系统在实战中真正生效
        is_basic_attack = (action_type == 'attack'
                           or (action_type == 'skill' and skill_index == 0))
        if is_basic_attack and hasattr(player, 'calculate_attack'):
            result = CombatSystem._perform_basic_attack(game_state, player, enemy)
        elif action_type == 'attack':
            damage = player.get_attack_power()
            actual_damage = enemy.take_damage(damage, attacker=player)
            CombatSystem._update_combo(game_state, actual_damage)
            game_state.add_log(f"{player.name} 攻击 {enemy.name}，造成 {actual_damage} 点伤害", (255, 200, 100))
            if actual_damage > 0:
                game_state.add_floating_text(f"-{actual_damage}", _enemy_fx_x(enemy), _FX_Y, (255, 220, 120), effect='hit')
                sounds.play('hit')
            result = {'damage': actual_damage}
            
        elif action_type == 'skill':
            # 使用技能
            skill_result, message = player.use_skill(
                skill_index, enemy, ally_target=ally_target, game_state=game_state)
            if skill_result is not None and hasattr(player, 'start_skill_cooldown'):
                player.start_skill_cooldown(skill_index)
                cd = player.get_skill_cooldown_remaining(skill_index)
                if cd > 0:
                    message = f"{message}（冷却 {cd} 回合）"
            game_state.add_log(message)
            skill_type = ''
            try:
                skill_type = player.skills[skill_index].get('type', '')
            except (AttributeError, IndexError, TypeError):
                skill_type = ''
            element_sound = {
                'fire': 'skill_fire', 'ice': 'skill_ice', 'lightning': 'skill_lightning',
                'poison': 'skill_poison', 'poison_damage': 'skill_poison',
                'shadow': 'skill_shadow', 'drain': 'skill_shadow',
                'debuff_damage': 'skill_shadow',
            }.get(skill_type)
            sounds.play(element_sound or 'skill')
            if skill_result and skill_result.get('is_crit'):
                sounds.play('crit')
            skill_fx = _choose_skill_effect(player, skill_index, skill_result)
            fx_spawned = False
            if skill_result and skill_result.get('damage', 0) > 0:
                # 注意: skill_result['damage'] 在多段/群体技能中已是总伤害, 不能再乘 hits
                total_skill_dmg = skill_result['damage']
                primary_dmg = skill_result.get('primary_damage', total_skill_dmg)
                game_state.add_floating_text(f"-{primary_dmg}", _enemy_fx_x(enemy), _FX_Y, (255, 200, 80), big=True,
                                             effect=skill_fx)
                for hit in skill_result.get('aoe_targets', []) or []:
                    try:
                        game_state.add_floating_text(
                            f"-{hit.get('damage', 0)}", float(hit.get('x', _ENEMY_FX_X)),
                            _FX_Y, (255, 200, 80), effect=skill_fx)
                    except (TypeError, ValueError):
                        pass
                fx_spawned = True
                # 多段技能按一次行动计 1 次连击, 避免 5 段技能瞬间叠满连击
                CombatSystem._update_combo(game_state, total_skill_dmg)
                # 生命汲取对技能伤害同样生效(含遗物修正)
                lifesteal = 0
                if hasattr(player, 'get_talent_rate'):
                    lifesteal = min(0.75, player.get_talent_rate('lifesteal')
                                    + relics.get_relic_mod(player, 'lifesteal_pct') / 100.0)
                if lifesteal > 0:
                    healed = player.heal(int(total_skill_dmg * lifesteal))
                    if healed > 0:
                        game_state.add_log(f"{player.name} 生命汲取回复 {healed} HP", (120, 255, 120))
            if skill_result and skill_result.get('heal', 0) > 0:
                heal_text = f"+{skill_result['heal']}"
                target_actor = skill_result.get('target_actor_id')
                if target_actor and target_actor != getattr(player, 'actor_id', 'player') \
                        and skill_result.get('target_name'):
                    heal_text = f"{skill_result['target_name']} +{skill_result['heal']}"
                game_state.add_floating_text(heal_text, _PLAYER_FX_X, _FX_Y, (120, 255, 120), effect='heal')
                fx_spawned = True
            elif skill_result and skill_result.get('drain', 0) > 0:
                game_state.add_floating_text(f"+{skill_result['drain']}", _PLAYER_FX_X, _FX_Y, (120, 255, 120), effect='heal')
                fx_spawned = True
            elif skill_result and skill_result.get('type') == 'poison':
                # 纯中毒技能无伤害数字，但需要展示毒系特效与提示
                game_state.add_floating_text(f"中毒 {skill_result.get('amount', 0)}", _enemy_fx_x(enemy), _FX_Y,
                                             (160, 220, 90), effect='poison')
                for hit in skill_result.get('aoe_targets', []) or []:
                    try:
                        game_state.add_floating_text(
                            f"中毒 {hit.get('poison', 0)}", float(hit.get('x', _ENEMY_FX_X)),
                            _FX_Y, (160, 220, 90), effect='poison')
                    except (TypeError, ValueError):
                        pass
                fx_spawned = True
            if not fx_spawned and skill_result and skill_fx:
                spawn_x = _PLAYER_FX_X if skill_fx == 'heal' else _ENEMY_FX_X
                _spawn_battle_effect(game_state, skill_fx, spawn_x, _FX_Y)
            result = skill_result
            
        elif action_type == 'defend':
            # 防御：以生存与资源循环为核心
            # 回复HP/MP + 护盾 + 下一次受击减伤45% + 反击 + 稳住连击
            heal_amt = max(4, int(player.max_hp * 0.05))
            mp_restore = max(4, int(player.max_mp * 0.08))
            healed = player.heal(heal_amt)
            mp_before = player.mp
            player.restore_mp(mp_restore)
            mp_gained = player.mp - mp_before
            shield_gained = player.gain_shield(max(1, int(player.max_hp * 0.08)))
            # 天赋【守护专精】提升守护减伤与反击伤害
            guard_bonus = player.get_talent_stat('guard_bonus', 0) if hasattr(player, 'get_talent_stat') else 0
            guard_val = min(80, 45 + max(0, guard_bonus))
            counter_val = min(150, 80 + max(0, guard_bonus))
            # 自施加 buff 在回合末先减1回合, +1 保证覆盖下一次敌方攻击
            player.add_status('def_up', 40, 3, '防御')
            player.add_status('guard', guard_val, 3, '守护')
            player.add_status('counter', counter_val, 3, '反击')
            # 防御稳住连击: 不中断连击倒计时
            if game_state.current_combo > 0:
                game_state.combo_timer = max(game_state.combo_timer, 3)
            game_state.add_log(
                f"{player.name} 进入防御姿态：恢复 {healed} HP、{mp_gained} MP，获得 {shield_gained} 护盾，"
                f"下次受击减伤{guard_val}%并反击{counter_val}%攻击力", (100, 200, 255))
            if healed > 0:
                game_state.add_floating_text(f"+{healed}", _PLAYER_FX_X, _FX_Y, (120, 255, 120), effect='heal')
            if shield_gained > 0:
                game_state.add_floating_text(f"盾+{shield_gained}", 0.15, 0.52, (120, 200, 255))
            result = {'heal': healed, 'mp_restore': mp_gained, 'shield': shield_gained}
            
        elif action_type == 'escape':
            # 逃跑
            success = game_state.escape_battle()
            if success:
                return 'escaped'
            result = {'escaped': False}
        
        # 玩家回合结束结算: 无论是否击杀敌人, 本回合都要计入
        # (技能冷却 -1、状态持续时间递减、回复/毒伤结算)
        if hasattr(player, 'tick_skill_cooldowns'):
            player.tick_skill_cooldowns()
        player.tick_statuses(log=lambda msg: game_state.add_log(msg, (180, 180, 220)))
        CombatSystem._apply_player_turn_end_relics(game_state, player)
        if player.is_dead():
            game_state.add_log(f"{player.name} 被击败了...", (255, 50, 50))
            game_state.current_combo = 0
            if hasattr(game_state, 'is_coop_battle') and game_state.is_coop_battle() and not game_state.all_players_dead():
                if game_state.advance_coop_turn() and game_state.battle_active and enemy.is_alive:
                    return CombatSystem.process_enemy_turn(game_state)
                return result
            game_state.end_battle(victory=False)
            return 'defeat'

        # 检查敌人是否死亡
        if enemy.is_dead():
            game_state.add_log(f"{enemy.name} 被击败了！", (255, 200, 50))
            all_dead = (game_state.all_enemies_dead() if hasattr(game_state, 'all_enemies_dead') else True)
            if all_dead:
                # 首杀奖励
                if not hasattr(game_state, 'first_kill_bonus_given'):
                    game_state.first_kill_bonus_given = False
                if game_state.current_combo >= 5:
                    game_state.add_log(f"★ 高连击终结！{game_state.current_combo} 连击奖励！", (255, 100, 50))
                    bonus_mult = 1.0 + game_state.current_combo * 0.05
                    game_state._combo_finisher_mult = bonus_mult
                game_state.end_battle(victory=True)
                return 'victory'
            if hasattr(game_state, 'select_enemy_target'):
                next_target = game_state.select_enemy_target()
                if next_target is not None:
                    game_state.add_log(f"切换目标：{next_target.name}", (255, 200, 100))
        
        # 敌人回合（如果战斗仍在进行且未逃跑）
        alive_enemies = (game_state.get_alive_enemies() if hasattr(game_state, 'get_alive_enemies')
                         else ([enemy] if enemy is not None and enemy.is_alive else []))
        if game_state.battle_active and alive_enemies:
            if hasattr(game_state, 'is_coop_battle') and game_state.is_coop_battle():
                # 多人合作：所有存活玩家行动完毕后敌人才行动
                if game_state.advance_coop_turn():
                    return CombatSystem.process_enemy_turn(game_state)
                return result
            return CombatSystem.process_enemy_turn(game_state)
        
        return result
    
    @staticmethod
    def process_enemy_turn(game_state):
        """处理敌人回合: 编队内所有存活敌人依次行动。"""
        if hasattr(game_state, 'get_alive_enemies'):
            enemies = list(game_state.get_alive_enemies())
        else:
            enemy = getattr(game_state, 'current_enemy', None)
            enemies = [enemy] if enemy is not None and enemy.is_alive else []
        if not enemies:
            return None
        last_result = None
        for enemy in enemies:
            if not game_state.battle_active:
                break
            if enemy is None or not getattr(enemy, 'is_alive', False):
                continue
            player = (game_state.get_enemy_target() if hasattr(game_state, 'get_enemy_target')
                      else game_state.player)
            if player is None:
                break
            outcome = CombatSystem._process_single_enemy_turn(game_state, enemy, player)
            if outcome in ('victory', 'defeat', 'escaped'):
                return outcome
            if outcome is not None:
                last_result = outcome
        if hasattr(game_state, 'ensure_alive_current_actor'):
            game_state.ensure_alive_current_actor()
        return last_result

    @staticmethod
    def _process_single_enemy_turn(game_state, enemy, player):
        """处理单个敌人的回合行动。"""
        def _all_dead():
            if hasattr(game_state, 'all_enemies_dead'):
                return game_state.all_enemies_dead()
            return not getattr(enemy, 'is_alive', False)

        # 毒发先于敌人行动: 致命毒伤可以阻止敌人本回合行动
        if enemy.is_alive and enemy.has_status('poison'):
            for b in list(enemy.buffs):
                if b['type'] == 'poison':
                    dmg = b['value']
                    enemy.hp = max(0, enemy.hp - dmg)
                    game_state.add_log(f"{enemy.name} 受到 {dmg} 点中毒伤害", (180, 180, 220))
                    game_state.add_floating_text(f"中毒 -{dmg}", _enemy_fx_x(enemy), 0.36, (170, 225, 100), effect='poison')
                    if enemy.hp <= 0:
                        enemy.is_alive = False
            if enemy.is_dead():
                game_state.add_log(f"{enemy.name} 被击败了！", (255, 200, 50))
                if _all_dead():
                    game_state.end_battle(victory=True)
                    return 'victory'
                if hasattr(game_state, 'select_enemy_target'):
                    game_state.select_enemy_target()
                return {'enemy_action': 'poisoned'}
        
        # 眩晕跳过回合
        if enemy.stunned or enemy.has_status('stun'):
            game_state.add_log(f"{enemy.name} 处于眩晕状态，无法行动！", (200, 200, 100))
            enemy.tick_statuses(log=lambda msg: game_state.add_log(msg, (180, 180, 220)), skip_poison=True)
            if enemy.is_dead():
                game_state.add_log(f"{enemy.name} 被击败了！", (255, 200, 50))
                if _all_dead():
                    game_state.end_battle(victory=True)
                    return 'victory'
                if hasattr(game_state, 'select_enemy_target'):
                    game_state.select_enemy_target()
                return {'enemy_action': 'stunned'}
            if hasattr(enemy, 'choose_intent'):
                enemy.choose_intent()
            return {'enemy_action': 'stunned'}
        
        # 敌人AI
        action_type, data, message = enemy.ai_action(player)
        # 闪避提示
        if getattr(player, '_last_dodged', False):
            game_state.add_log(f"◇ {player.name} 闪避了 {enemy.name} 的攻击！", (150, 255, 255))
            game_state.add_floating_text("闪避!", 0.15, 0.36, (150, 255, 255))
            player._last_dodged = False
        else:
            game_state.add_log(message, (255, 150, 150))
            if data and data.get('damage', 0) > 0:
                game_state.add_floating_text(f"-{data['damage']}", _PLAYER_FX_X, _FX_Y, (255, 90, 90), effect='hit')
                sounds.play('hit')
        
        # 防御反击: 玩家在防御姿态下受击后触发的反击伤害
        counter_dmg = getattr(player, '_last_counter_damage', 0)
        if counter_dmg > 0:
            player._last_counter_damage = 0
            game_state.add_log(f"◇ {player.name} 防御反击，对 {enemy.name} 造成 {counter_dmg} 点伤害！", (150, 255, 255))
            game_state.add_floating_text(f"反击 -{counter_dmg}", _enemy_fx_x(enemy), 0.50, (150, 255, 255), effect='hit')

        # 混沌词缀: 嗜血(攻击吸血)/剧毒(攻击附带中毒), 对普通敌人与BOSS均生效
        if data and data.get('damage', 0) > 0 and enemy.is_alive:
            ls = getattr(enemy, '_affix_lifesteal', 0)
            if ls > 0 and enemy.hp < enemy.max_hp:
                healed = enemy.heal(int(data['damage'] * ls / 100.0))
                if healed > 0:
                    game_state.add_log(f"{enemy.name} 嗜血吸取了 {healed} 点生命！", (200, 120, 120))
            poison_val = getattr(enemy, '_affix_poison', 0)
            if poison_val > 0 and player.is_alive and random.random() < 0.6:
                player.add_status('poison', poison_val, 2, '剧毒')
                game_state.add_log(f"{player.name} 中了剧毒！每回合受到 {poison_val} 点伤害", (160, 220, 100))
        
        # 玩家受到伤害，打断连击
        if data and data.get('damage', 0) > 0:
            if game_state.current_combo >= 3:
                game_state.add_log(f"受到攻击，连击中断！", (200, 100, 100))
            game_state.current_combo = 0
            game_state._player_hit_this_battle = True
        
        # 遗物【应急药剂】：受击后生命过低时自动使用治疗药水(每场1次)
        CombatSystem._try_auto_potion(game_state, player)

        # 玩家若已被敌人行动击败：多人时队友仍存活则继续战斗，否则判负
        if player.is_dead():
            game_state.add_log(f"{player.name} 被击败了...", (255, 50, 50))
            if hasattr(game_state, 'is_coop_battle') and game_state.is_coop_battle() and not game_state.all_players_dead():
                game_state.current_combo = 0
            else:
                game_state.end_battle(victory=False)
                return 'defeat'

        # 敌人回合结束：结算敌人状态效果(毒伤已在回合开始前结算)
        enemy.tick_statuses(log=lambda msg: game_state.add_log(msg, (180, 180, 220)), skip_poison=True)
        
        # 检查敌人是否因中毒死亡
        if enemy.is_dead():
            game_state.add_log(f"{enemy.name} 被击败了！", (255, 200, 50))
            if _all_dead():
                game_state.end_battle(victory=True)
                return 'victory'
            if hasattr(game_state, 'select_enemy_target'):
                game_state.select_enemy_target()

        # 为下一回合生成敌方意图预告
        if enemy.is_alive and hasattr(enemy, 'choose_intent'):
            enemy.choose_intent()

        return {'enemy_action': action_type, 'data': data}
    
    @staticmethod
    def perform_item_action(game_state):
        """战斗中使用物品/更换装备后的回合推进: 结算状态并让敌人行动。"""
        if not game_state.battle_active:
            return None
        player = game_state.player
        enemy = (game_state.get_target_enemy() if hasattr(game_state, 'get_target_enemy')
                 else game_state.current_enemy)
        if enemy is None or not enemy.is_alive:
            return None

        # 连击倒计时(与正常行动一致)
        if game_state.combo_timer > 0:
            game_state.combo_timer -= 1
            if game_state.combo_timer <= 0:
                if game_state.current_combo >= 3:
                    game_state.add_log(f"连击中断！（原连击 {game_state.current_combo}）", (150, 150, 150))
                game_state.current_combo = 0

        # 玩家回合结束: 技能冷却 -1 并结算状态
        if hasattr(player, 'tick_skill_cooldowns'):
            player.tick_skill_cooldowns()
        player.tick_statuses(log=lambda msg: game_state.add_log(msg, (180, 180, 220)))
        CombatSystem._apply_player_turn_end_relics(game_state, player)
        if player.is_dead():
            game_state.add_log(f"{player.name} 被击败了...", (255, 50, 50))
            game_state.current_combo = 0
            if hasattr(game_state, 'is_coop_battle') and game_state.is_coop_battle() and not game_state.all_players_dead():
                if game_state.advance_coop_turn() and game_state.battle_active and enemy.is_alive:
                    return CombatSystem.process_enemy_turn(game_state)
                return {'item_action': True}
            game_state.end_battle(victory=False)
            return 'defeat'

        alive_enemies = (game_state.get_alive_enemies() if hasattr(game_state, 'get_alive_enemies')
                         else ([enemy] if enemy is not None and enemy.is_alive else []))
        if game_state.battle_active and alive_enemies:
            if hasattr(game_state, 'is_coop_battle') and game_state.is_coop_battle():
                if game_state.advance_coop_turn():
                    return CombatSystem.process_enemy_turn(game_state)
                return {'item_action': True}
            return CombatSystem.process_enemy_turn(game_state)
        return {'item_action': True}

    @staticmethod
    def perform_turn(game_state, action_type, skill_index=0, target_actor_id=None,
                     target_enemy_index=None):
        """执行完整回合"""
        if not game_state.battle_active:
            return
        
        # 玩家行动
        result = CombatSystem.process_player_action(game_state, action_type, skill_index,
                                                    target_actor_id=target_actor_id,
                                                    target_enemy_index=target_enemy_index)
        if result:
            game_state.turn_count = int(getattr(game_state, 'turn_count', 0) or 0) + 1
        
        # 如果战斗结束或玩家死亡，返回
        if result == 'victory' or result == 'defeat' or result == 'escaped':
            return result
        
        return result
