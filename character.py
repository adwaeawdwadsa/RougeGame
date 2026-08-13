# character.py
import random
from utils import random_range, clamp
from data import CLASSES, ENEMY_NAME_MAP
from data.enemies import TYPE_KEYWORDS, PREFIX_MAP

class Character:
    """角色基类"""
    def __init__(self, name, max_hp, max_mp, attack, defense, speed):
        self.name = name
        self.max_hp = max_hp
        self.hp = max_hp
        self.max_mp = max_mp
        self.mp = max_mp
        self.attack = attack
        self.defense = defense
        self.speed = speed
        self.level = 1
        self.exp = 0
        self.exp_to_next = 100
        self.is_alive = True
        self.buffs = []  # 状态效果列表，每个元素为 {'type', 'value', 'duration', 'name'}
        self.shield = 0  # 护盾值
        self.stunned = False  # 是否眩晕

    def add_status(self, status_type, value, duration, name=''):
        """添加状态效果"""
        # 移除同类型的旧状态（取较强者）
        self.buffs = [b for b in self.buffs if b['type'] != status_type]
        self.buffs.append({
            'type': status_type,
            'value': value,
            'duration': duration,
            'name': name or status_type,
        })

    def has_status(self, status_type):
        """是否拥有某类状态"""
        return any(b['type'] == status_type for b in self.buffs)

    def get_status_value(self, status_type, default=0):
        """获取状态效果数值"""
        for b in self.buffs:
            if b['type'] == status_type:
                return b['value']
        return default

    def tick_statuses(self, log=None):
        """回合结束时处理状态效果，返回日志列表"""
        logs = []
        # 中毒伤害
        for b in self.buffs:
            if b['type'] == 'poison':
                dmg = b['value']
                self.hp = max(0, self.hp - dmg)
                logs.append(f"{self.name} 受到 {dmg} 点中毒伤害")
                if self.hp <= 0:
                    self.is_alive = False
        # 护盾不随回合衰减，由 take_damage 消耗
        # 减少持续时间
        expired = []
        for b in self.buffs:
            b['duration'] -= 1
            if b['duration'] <= 0:
                expired.append(b)
        for b in expired:
            self.buffs.remove(b)
            logs.append(f"{self.name} 的 {b['name']} 效果消失了")
        # 更新眩晕标记
        self.stunned = self.has_status('stun')
        if log:
            for msg in logs:
                log(msg)
        return logs

    def take_damage(self, damage, attacker=None):
        """受到伤害（含护盾、防御、天赋减免、荆棘反伤）"""
        # 护盾抵扣
        if self.shield > 0:
            absorbed = min(self.shield, damage)
            self.shield -= absorbed
            damage -= absorbed
        actual_damage = max(1, damage - self.get_defense() // 2)
        # 天赋：伤害减免（仅Player有此方法）
        if hasattr(self, 'get_talent_stat'):
            dmg_reduce = self.get_talent_stat('dmg_reduction', 0) / 100.0
            actual_damage = int(actual_damage * (1.0 - dmg_reduce))
            # 荆棘反伤
            thorns = self.get_talent_stat('thorns', 0) / 100.0
            if thorns > 0 and attacker and attacker.is_alive:
                reflect = int(actual_damage * thorns)
                if hasattr(attacker, 'take_damage'):
                    attacker.take_damage(reflect, attacker=self)
                else:
                    attacker.hp = max(0, attacker.hp - reflect)
                    if attacker.hp <= 0:
                        attacker.is_alive = False
        self.hp -= actual_damage
        if self.hp <= 0:
            self.hp = 0
            self.is_alive = False
        return actual_damage
    
    def heal(self, amount):
        """治疗"""
        self.hp = min(self.max_hp, self.hp + amount)
        return amount
    
    def use_mp(self, amount):
        """消耗MP"""
        if self.mp >= amount:
            self.mp -= amount
            return True
        return False
    
    def restore_mp(self, amount):
        """恢复MP"""
        self.mp = min(self.max_mp, self.mp + amount)
        return amount
    
    def get_attack_power(self):
        """获取攻击力（含buff计算）"""
        base = self.attack + random_range(-2, 3)
        # 攻击增益/减益
        if self.has_status('atk_up'):
            base = int(base * (1 + self.get_status_value('atk_up') / 100.0))
        if self.has_status('atk_down'):
            base = int(base * (1 - self.get_status_value('atk_down') / 100.0))
        return max(1, base)
    
    def get_defense(self):
        """获取防御力（含buff计算）"""
        base = self.defense
        if self.has_status('def_up'):
            base = int(base * (1 + self.get_status_value('def_up') / 100.0))
        if self.has_status('def_down'):
            base = int(base * (1 - self.get_status_value('def_down') / 100.0))
        return max(0, base)
    
    def is_dead(self):
        """是否死亡"""
        return not self.is_alive
    
    def gain_exp(self, amount):
        """获得经验值"""
        self.exp += amount
        while self.exp >= self.exp_to_next:
            self.level_up()
    
    def level_up(self):
        """升级"""
        self.exp -= self.exp_to_next
        self.level += 1
        self.exp_to_next = int(self.exp_to_next * 1.35)
        self.max_hp += random_range(18, 30)
        self.hp = self.max_hp
        self.max_mp += random_range(6, 12)
        self.mp = self.max_mp
        self.attack += random_range(3, 5)
        self.defense += random_range(2, 4)
        self.speed += random_range(1, 2)
        # 发送升级事件（成就系统）
        try:
            from events import EventType, EventSystem
            EventSystem.get().trigger_event(EventType.LEVEL_UP, {
                'new_level': self.level,
            }, self)
        except Exception:
            pass
        return True
    
    def to_dict(self):
        """序列化"""
        return {
            'name': self.name,
            'max_hp': self.max_hp,
            'hp': self.hp,
            'max_mp': self.max_mp,
            'mp': self.mp,
            'attack': self.attack,
            'defense': self.defense,
            'speed': self.speed,
            'level': self.level,
            'exp': self.exp,
            'exp_to_next': self.exp_to_next,
            'is_alive': self.is_alive
        }


class Player(Character):
    """玩家类"""
    def __init__(self, name="勇者", char_class='warrior'):
        class_data = CLASSES.get(char_class, CLASSES['warrior'])
        stats = class_data['stats']
        super().__init__(name, max_hp=stats['max_hp'], max_mp=stats['max_mp'], 
                        attack=stats['attack'], defense=stats['defense'], speed=stats['speed'])
        self.gold = 0
        self.inventory = []
        self.skills = class_data['skills']
        self.selected_skill_index = 0
        self.char_class = char_class
        self.equipped_items = {
            'helmet': None,
            'armor': None,
            'legs': None,
            'boots': None,
            'weapon': None,
            'necklace': None,
            'ring': None,
        }
        # 技能升级系统
        self.skill_levels = [1] * len(self.skills)  # 每个技能的等级
        self.skill_points = 0  # 可用技能点
        
        # 天赋系统
        self.talent_points = 0  # 可用天赋点
        self.learned_talents = {}  # {talent_id: level}
        
        # 元素伤害属性（来自装备和天赋）
        self.element_dmg = {'fire': 0, 'ice': 0, 'lightning': 0, 'poison': 0}
        # 元素抗性
        self.element_resist = {'fire': 0, 'ice': 0, 'lightning': 0, 'poison': 0}

    def upgrade_skill(self, skill_index):
        """升级技能，消耗1技能点"""
        if skill_index >= len(self.skills):
            return False, "技能不存在"
        if self.skill_points <= 0:
            return False, "没有可用技能点"
        if self.skill_levels[skill_index] >= 5:
            return False, "技能已满级"
        self.skill_levels[skill_index] += 1
        self.skill_points -= 1
        # 发送技能升级事件
        try:
            from events import EventType, EventSystem
            skill = self.skills[skill_index]
            EventSystem.get().trigger_event(EventType.SKILL_UPGRADED, {
                'skill_index': skill_index,
                'skill_name': skill.get('name'),
                'new_level': self.skill_levels[skill_index],
            }, self)
        except Exception:
            pass
        return True, f"{self.skills[skill_index]['name']} 升级到 {self.skill_levels[skill_index]} 级"

    def get_skill_multiplier(self, skill_index):
        """根据技能等级返回效果倍率"""
        lvl = self.skill_levels[skill_index] if skill_index < len(self.skill_levels) else 1
        base_mult = 1.0 + (lvl - 1) * 0.15  # 每级+15%效果
        # 天赋：技能强化
        skill_bonus = self.get_talent_stat('skill_power_mult', 0) / 100.0
        return base_mult * (1.0 + skill_bonus)

    # ===== 天赋系统 =====

    def learn_talent(self, talent_id):
        """学习/升级天赋，消耗1天赋点"""
        from talents import get_talent_by_id
        talent = get_talent_by_id(talent_id)
        if not talent:
            return False, "天赋不存在"
        current_lvl = self.learned_talents.get(talent_id, 0)
        if current_lvl >= talent['max_level']:
            return False, f"{talent['name']} 已满级"
        if self.talent_points <= 0:
            return False, "没有可用天赋点"
        new_lvl = current_lvl + 1
        self.learned_talents[talent_id] = new_lvl
        self.talent_points -= 1
        # 立即应用固定属性加成
        self._apply_talent_stat(talent, new_lvl, current_lvl)
        # 发送天赋学习事件
        try:
            from events import EventType, EventSystem
            EventSystem.get().trigger_event(EventType.TALENT_LEARNED, {
                'talent_id': talent_id,
                'talent_name': talent.get('name'),
                'new_level': new_lvl,
                'level_delta': new_lvl - current_lvl,
            }, self)
        except Exception:
            pass
        return True, f"{talent['name']} 提升到 {new_lvl} 级"

    def get_talent_stat(self, stat_name, default=0):
        """获取某项天赋属性的总加成（含词条和套装百分比属性）"""
        from talents import get_talent_by_id
        total = 0
        for tid, lvl in self.learned_talents.items():
            talent = get_talent_by_id(tid)
            if talent and talent['stat'] == stat_name:
                total += talent['effect_per_level'] * lvl
        # 合并词条百分比属性
        affix_val = getattr(self, f'_affix_{stat_name}', 0)
        total += affix_val
        # 合并套装百分比属性
        set_val = getattr(self, f'_set_{stat_name}', 0)
        total += set_val
        # 合并转生永久增益
        rebirth_val = getattr(self, f'_rebirth_{stat_name}', 0)
        total += rebirth_val
        return total

    def _apply_talent_stat(self, talent, new_lvl, old_lvl):
        """应用天赋固定属性加成（attack/defense/max_hp/max_mp）"""
        diff = (new_lvl - old_lvl) * talent['effect_per_level']
        stat = talent['stat']
        if stat == 'attack':
            self.attack += diff
        elif stat == 'defense':
            self.defense += diff
        elif stat == 'max_hp':
            self.max_hp += diff
            self.hp += diff
        elif stat == 'max_mp':
            self.max_mp += diff
            self.mp += diff
        elif stat in ('fire_dmg', 'ice_dmg', 'lightning_dmg'):
            elem_key = stat.replace('_dmg', '')
            self.element_dmg[elem_key] += diff

    def get_total_element_dmg(self):
        """获取总元素伤害（装备+天赋）"""
        total = dict(self.element_dmg)
        # 天赋：元素亲和增伤
        elem_mult = 1.0 + self.get_talent_stat('elem_damage_mult', 0) / 100.0
        for k in total:
            total[k] = int(total[k] * elem_mult)
        return total

    def get_element_resist(self):
        """获取元素抗性百分比（0-100）"""
        base = self.get_talent_stat('elem_resist', 0)
        return max(0, min(80, base))  # 最多80%抗性

    # ===== 元素伤害 =====

    def calculate_attack(self, target):
        """计算攻击伤害（含暴击、元素、斩杀、连击），返回 (total_damage, element_dmg_dict, is_crit, is_double)"""
        import random as _rng
        base = self.get_attack_power()
        
        # 暴击
        crit_rate = self.get_talent_stat('crit_rate', 0) / 100.0
        crit_damage = 1.5 + self.get_talent_stat('crit_damage', 0) / 100.0
        is_crit = _rng.random() < crit_rate
        if is_crit:
            base = int(base * crit_damage)
        
        # 斩杀
        execute_threshold = self.get_talent_stat('execute_threshold', 0) / 100.0
        if execute_threshold > 0 and target.hp < target.max_hp * execute_threshold:
            base = int(base * 2)
        
        # 物理伤害
        actual_damage = target.take_damage(base)
        
        # 元素伤害（也走 take_damage，使护盾/防御/减免/荆棘生效）
        elem_dmg = self.get_total_element_dmg()
        total_elem = 0
        target_resist = getattr(target, 'get_element_resist', lambda: 0)() if hasattr(target, 'get_element_resist') else 0
        resist_mult = 1.0 - target_resist / 100.0
        for elem, dmg in elem_dmg.items():
            if dmg > 0:
                actual_elem = int(dmg * resist_mult)
                actual_elem = target.take_damage(actual_elem, attacker=self)
                total_elem += actual_elem
        total = actual_damage + total_elem
        
        # 连击
        double_chance = self.get_talent_stat('double_strike_chance', 0) / 100.0
        is_double = _rng.random() < double_chance
        if is_double and target.is_alive:
            extra = target.take_damage(int(base * 0.5))
            total += extra
        
        # 生命汲取
        lifesteal = self.get_talent_stat('lifesteal', 0) / 100.0
        if lifesteal > 0:
            self.heal(int(total * lifesteal))
        
        return total, elem_dmg, is_crit, is_double

    def gain_exp(self, amount):
        """获得经验值，升级时奖励技能点和天赋点"""
        # 天赋：经验加成
        exp_bonus = self.get_talent_stat('exp_bonus', 0) / 100.0
        amount = int(amount * (1.0 + exp_bonus))
        self.exp += amount
        while self.exp >= self.exp_to_next:
            self.level_up()
            # 每升一级获得1技能点，每5级额外再得1点
            self.skill_points += 1
            if self.level % 5 == 0:
                self.skill_points += 1
            # 每升一级获得1天赋点
            self.talent_points += 1

    def use_skill(self, skill_index, target):
        """使用技能"""
        if skill_index >= len(self.skills):
            return None, "技能不存在"
        
        skill = self.skills[skill_index]
        skill_mult = self.get_skill_multiplier(skill_index)
        
        # 检查MP
        if skill.get('cost', 0) > 0:
            if not self.use_mp(skill['cost']):
                return None, f"MP不足！需要 {skill['cost']} MP"
        
        skill_type = skill['type']
        name = skill['name']

        # 连击终结技检查
        is_finisher = skill.get('combo_finisher', False)
        
        # 治疗
        if skill_type == 'heal':
            heal_amount = int(skill.get('heal_amount', 20) * skill_mult)
            actual = self.heal(heal_amount)
            return {'type': 'heal', 'amount': actual}, f"{self.name} 使用了 {name}，恢复了 {actual} HP"

        # 护盾+治疗
        if skill_type == 'shield_heal':
            shield_amount = int(skill.get('shield', 20) * skill_mult)
            heal_amount = int(skill.get('heal_amount', 20) * skill_mult)
            self.shield += shield_amount
            actual_heal = self.heal(heal_amount)
            return {'type': 'shield_heal', 'shield': shield_amount, 'heal': actual_heal}, \
                   f"{self.name} 使用了 {name}，恢复 {actual_heal} HP 并获得 {shield_amount} 护盾"

        # 净化（治疗+清除负面状态）
        if skill_type == 'cleanse':
            heal_amount = int(skill.get('heal_amount', 20) * skill_mult)
            actual = self.heal(heal_amount)
            removed = 0
            for b in list(self.buffs):
                if b['type'] in ['poison', 'atk_down', 'def_down', 'stun']:
                    self.buffs.remove(b)
                    removed += 1
            self.stunned = self.has_status('stun')
            return {'type': 'heal', 'amount': actual, 'cleanse': removed}, \
                   f"{self.name} 使用了 {name}，恢复 {actual} HP，清除 {removed} 个负面状态"

        # 护盾
        if skill_type == 'shield':
            shield_amount = int(skill.get('shield', 20) * skill_mult)
            self.shield += shield_amount
            self.add_status('def_up', 20, skill.get('duration', 3), name)
            return {'type': 'shield', 'amount': shield_amount}, \
                   f"{self.name} 使用了 {name}，获得 {shield_amount} 点护盾"

        # 纯增益buff
        if skill_type == 'buff':
            buff_type = skill.get('buff', 'atk_up')
            value = int(skill.get('value', 30) * skill_mult)
            self.add_status(buff_type, value, skill.get('duration', 3), name)
            buff_name = '攻击力' if buff_type == 'atk_up' else '防御力'
            return {'type': 'buff', 'buff': buff_type, 'value': value}, \
                   f"{self.name} 使用了 {name}，{buff_name}提升 {value}%"

        # 纯中毒（无伤害）
        if skill_type == 'poison':
            poison_dmg = int(skill.get('poison', 10) * skill_mult)
            target.add_status('poison', poison_dmg, skill.get('duration', 3), name)
            return {'type': 'poison', 'amount': poison_dmg}, \
                   f"{self.name} 使用了 {name}，使 {target.name} 中毒，每回合 {poison_dmg} 伤害"

        # 伤害+中毒
        if skill_type == 'poison_damage':
            base_damage = self.get_attack_power()
            multiplier = skill.get('damage_mult', 1.0) * skill_mult
            if is_finisher:
                multiplier = self._apply_combo_finisher(multiplier)
            damage = int(base_damage * multiplier)
            actual_damage = target.take_damage(damage)
            poison_dmg = int(skill.get('poison', 8) * skill_mult)
            target.add_status('poison', poison_dmg, skill.get('duration', 3), name)
            return {'type': 'damage', 'damage': actual_damage, 'skill_name': name, 'poison': poison_dmg, 'is_finisher': is_finisher}, \
                   f"{self.name} 使用 {name} 对 {target.name} 造成 {actual_damage} 点伤害并使其中毒"

        # 伤害+减益
        if skill_type == 'debuff_damage':
            base_damage = self.get_attack_power()
            multiplier = skill.get('damage_mult', 1.0) * skill_mult
            if is_finisher:
                multiplier = self._apply_combo_finisher(multiplier)
            damage = int(base_damage * multiplier)
            actual_damage = target.take_damage(damage)
            debuff_type = skill.get('debuff', 'def_down')
            value = int(skill.get('value', 30) * skill_mult)
            target.add_status(debuff_type, value, skill.get('duration', 3), name)
            debuff_name = '防御力' if debuff_type == 'def_down' else '攻击力'
            return {'type': 'damage', 'damage': actual_damage, 'skill_name': name, 'debuff': debuff_type, 'is_finisher': is_finisher}, \
                   f"{self.name} 使用 {name} 对 {target.name} 造成 {actual_damage} 点伤害并降低其{debuff_name}"

        # 多次攻击
        if skill_type == 'multi_hit':
            hits = skill.get('hits', 2)
            base_damage = self.get_attack_power()
            multiplier = skill.get('damage_mult', 1.0) * skill_mult
            if is_finisher:
                multiplier = self._apply_combo_finisher(multiplier)
            total = 0
            for _ in range(hits):
                damage = int(base_damage * multiplier)
                total += target.take_damage(damage)
            return {'type': 'damage', 'damage': total, 'skill_name': name, 'hits': hits, 'is_finisher': is_finisher}, \
                   f"{self.name} 使用 {name}，{hits}连击对 {target.name} 共造成 {total} 点伤害"

        # 吸血
        if skill_type == 'drain':
            base_damage = self.get_attack_power()
            multiplier = skill.get('damage_mult', 1.0) * skill_mult
            if is_finisher:
                multiplier = self._apply_combo_finisher(multiplier)
            damage = int(base_damage * multiplier)
            actual_damage = target.take_damage(damage)
            drain_ratio = skill.get('drain', 0.5)
            healed = self.heal(int(actual_damage * drain_ratio))
            return {'type': 'damage', 'damage': actual_damage, 'skill_name': name, 'drain': healed, 'is_finisher': is_finisher}, \
                   f"{self.name} 使用 {name} 对 {target.name} 造成 {actual_damage} 点伤害并吸取 {healed} HP"

        # 普通元素伤害
        if skill_type in ['physical', 'fire', 'ice', 'lightning']:
            base_damage = self.get_attack_power()
            multiplier = skill.get('damage_mult', 1.0) * skill_mult
            if is_finisher:
                multiplier = self._apply_combo_finisher(multiplier)
            damage = int(base_damage * multiplier)
            # 元素加成
            if skill_type == 'fire':
                damage = int(damage * 1.2)
            elif skill_type == 'ice':
                damage = int(damage * 1.1)
                # 冰霜有概率减速（降低攻击）
                if random.random() < 0.3:
                    target.add_status('atk_down', 20, 2, '冰冻')
            elif skill_type == 'lightning':
                damage = int(damage * 1.15)
                # 闪电有概率眩晕
                if random.random() < 0.2:
                    target.add_status('stun', 0, 1, '麻痹')
                    target.stunned = True
            actual_damage = target.take_damage(damage)
            return {'type': 'damage', 'damage': actual_damage, 'skill_name': name, 'is_finisher': is_finisher}, \
                   f"{self.name} 使用 {name} 对 {target.name} 造成 {actual_damage} 点伤害"
        
        return None, "技能效果未知"

    def _apply_combo_finisher(self, base_multiplier):
        """连击终结技增伤"""
        from game_state import GameState
        gs = GameState.get_instance()
        combo = getattr(gs, 'current_combo', 0) if gs else 0
        if combo >= 15:
            return base_multiplier * 2.0
        elif combo >= 10:
            return base_multiplier * 1.7
        elif combo >= 5:
            return base_multiplier * 1.4
        elif combo >= 3:
            return base_multiplier * 1.2
        return base_multiplier


class Enemy(Character):
    """敌人类"""
    def __init__(self, name, max_hp, attack, defense, speed, exp_reward, gold_reward, image_name=None, floor_min=1, floor_max=20, is_boss=False):
        super().__init__(name, max_hp, max_mp=20, attack=attack, defense=defense, speed=speed)
        self.exp_reward = exp_reward
        self.gold_reward = gold_reward
        self.ai_behavior = 'aggressive'
        self.image_name = image_name
        self.floor_min = floor_min
        self.floor_max = floor_max
        self.is_boss = is_boss
        
    def ai_action(self, player):
        """AI决策，返回 (action_type, data, message)"""
        import random
        from utils import random_range
        
        # BOSS专属技能AI
        if self.is_boss:
            return self._boss_ai(player)
        
        # 随机选择行为
        actions = []
        
        # 攻击（基础概率）
        if self.hp > self.max_hp * 0.3:
            actions.append(('attack', None, f"{self.name} 发动攻击"))
        else:
            # 血量低时可能逃跑或防御
            if random.random() < 0.4:
                actions.append(('attack', None, f"{self.name} 垂死挣扎"))
            else:
                actions.append(('defend', None, f"{self.name} 进入防御姿态"))
        
        # 偶尔使用特殊技能（如果有）
        if hasattr(self, 'special_skill') and random.random() < 0.2:
            actions.append(('special', None, f"{self.name} 使用特殊技能"))
        
        # 选一个动作
        chosen = random.choice(actions) if actions else ('attack', None, f"{self.name} 攻击")
        
        if chosen[0] == 'attack':
            damage = self.get_attack_power()
            actual_damage = player.take_damage(damage, attacker=self)
            return 'attack', {'damage': actual_damage}, f"{self.name} 攻击了 {player.name}，造成 {actual_damage} 点伤害"
        
        elif chosen[0] == 'defend':
            # 防御：恢复少量HP或增加防御
            heal_amt = random_range(3, 8)
            self.heal(heal_amt)
            return 'defend', {'heal': heal_amt}, f"{self.name} 防御并恢复了 {heal_amt} HP"
        
        return 'attack', {}, f"{self.name} 攻击了 {player.name}"
    
    def _boss_ai(self, player):
        """BOSS专属AI，拥有多种独立技能"""
        import random
        from utils import random_range
        
        hp_ratio = self.hp / self.max_hp
        actions = []
        
        # 基础攻击（始终可用）
        actions.append(('attack', 30, f"{self.name} 挥出重击"))
        
        # 技能1：狂暴打击 - 高伤害单体攻击
        actions.append(('boss_rage', 25, f"{self.name} 蓄力发动狂暴打击！"))
        
        # 技能2：暗影诅咒 - 降低玩家攻击力
        actions.append(('boss_curse', 20, f"{self.name} 施放暗影诅咒！"))
        
        # 技能3：生命汲取 - 伤害玩家并恢复自身HP
        actions.append(('boss_drain', 20, f"{self.name} 发动生命汲取！"))
        
        # 技能4：护盾壁垒 - 获得护盾并提升防御（血量低于50%时）
        if hp_ratio < 0.5:
            actions.append(('boss_shield', 15, f"{self.name} 召唤护盾壁垒！"))
        
        # 技能5：狂暴模式 - 血量低于30%时大幅提升攻击（一次性）
        if hp_ratio < 0.3 and not getattr(self, '_enraged', False):
            actions.append(('boss_enrage', 10, f"{self.name} 进入狂暴模式！"))
        
        # 技能6：中毒吐息 - 使玩家中毒
        if random.random() < 0.3:
            actions.append(('boss_poison', 15, f"{self.name} 喷吐毒雾！"))
        
        # 随机选择
        weighted = []
        for act, weight, msg in actions:
            weighted.extend([act] * weight)
        chosen_action = random.choice(weighted)
        
        # 找到对应消息
        chosen_msg = next(m for a, w, m in actions if a == chosen_action)
        
        if chosen_action == 'attack':
            damage = int(self.get_attack_power() * 1.2)
            actual_damage = player.take_damage(damage, attacker=self)
            return 'attack', {'damage': actual_damage}, f"{chosen_msg} 对 {player.name} 造成 {actual_damage} 点伤害"
        
        elif chosen_action == 'boss_rage':
            damage = int(self.get_attack_power() * 2.0)
            actual_damage = player.take_damage(damage, attacker=self)
            return 'special', {'damage': actual_damage, 'skill': 'rage'}, f"{chosen_msg} 对 {player.name} 造成 {actual_damage} 点重创伤害！"
        
        elif chosen_action == 'boss_curse':
            player.add_status('atk_down', 30, 3, '诅咒')
            damage = int(self.get_attack_power() * 0.5)
            actual_damage = player.take_damage(damage, attacker=self)
            return 'special', {'damage': actual_damage, 'skill': 'curse'}, f"{chosen_msg} {player.name} 攻击力下降30%，持续3回合，受到 {actual_damage} 点伤害"
        
        elif chosen_action == 'boss_drain':
            damage = int(self.get_attack_power() * 1.5)
            actual_damage = player.take_damage(damage, attacker=self)
            heal_amt = int(actual_damage * 0.6)
            self.heal(heal_amt)
            return 'special', {'damage': actual_damage, 'heal': heal_amt, 'skill': 'drain'}, \
                   f"{chosen_msg} 对 {player.name} 造成 {actual_damage} 伤害并恢复 {heal_amt} HP"
        
        elif chosen_action == 'boss_shield':
            shield_amt = int(self.max_hp * 0.15)
            self.shield += shield_amt
            self.add_status('def_up', 40, 3, '壁垒')
            return 'special', {'shield': shield_amt, 'skill': 'shield'}, \
                   f"{chosen_msg} 获得 {shield_amt} 护盾，防御提升40%"
        
        elif chosen_action == 'boss_enrage':
            self._enraged = True
            self.add_status('atk_up', 60, 999, '狂暴')
            return 'special', {'skill': 'enrage'}, \
                   f"{chosen_msg} 攻击力永久提升60%！"
        
        elif chosen_action == 'boss_poison':
            poison_dmg = int(self.attack * 0.3)
            player.add_status('poison', poison_dmg, 3, '毒雾')
            return 'special', {'skill': 'poison', 'poison': poison_dmg}, \
                   f"{chosen_msg} {player.name} 中毒，每回合 {poison_dmg} 伤害"
        
        return 'attack', {}, f"{self.name} 攻击了 {player.name}"


import os

def generate_enemy_name(base_name):
    """根据文件名生成敌人名称"""
    base_name_lower = base_name.lower()
    
    exact_matches = [k for k in ENEMY_NAME_MAP.keys() if k == base_name_lower]
    if exact_matches:
        return ENEMY_NAME_MAP[exact_matches[0]]
    
    longest_match = None
    max_length = 0
    for keyword in ENEMY_NAME_MAP.keys():
        if keyword in base_name_lower and len(keyword) > max_length:
            max_length = len(keyword)
            longest_match = keyword
    
    if longest_match:
        prefix = base_name_lower.replace(longest_match, '')
        
        for p_key, p_value in PREFIX_MAP.items():
            if prefix == p_key or (prefix and p_key in prefix):
                return p_value + ENEMY_NAME_MAP[longest_match]
        
        words = []
        current_word = ''
        for c in base_name:
            if c.isupper() and current_word:
                words.append(current_word.lower())
                current_word = c.lower()
            else:
                current_word += c.lower()
        if current_word:
            words.append(current_word)
        
        name_parts = []
        for word in words:
            if word in PREFIX_MAP:
                name_parts.append(PREFIX_MAP[word])
            elif word == longest_match:
                name_parts.append(ENEMY_NAME_MAP[word])
        
        if name_parts:
            return ''.join(name_parts)
    
    words = []
    current_word = ''
    for c in base_name:
        if c.isupper() and current_word:
            words.append(current_word.lower())
            current_word = c.lower()
        else:
            current_word += c.lower()
    if current_word:
        words.append(current_word)
    
    name_parts = []
    for word in words:
        if word in ENEMY_NAME_MAP:
            name_parts.append(ENEMY_NAME_MAP[word])
    
    return ''.join(name_parts) if name_parts else base_name

def calculate_enemy_stats(base_name):
    """根据文件名计算敌人属性"""
    base_name_lower = base_name.lower()
    
    difficulty = 1.0
    words = []
    current_word = ''
    for c in base_name:
        if c.isupper() and current_word:
            words.append(current_word.lower())
            current_word = c.lower()
        else:
            current_word += c.lower()
    if current_word:
        words.append(current_word)
    
    if 'dragon' in words:
        difficulty = 3.0
    elif 'king' in words or 'lord' in words:
        difficulty = 2.5
    elif 'giant' in words or 'gigas' in words:
        difficulty = 2.0
    elif 'demon' in words or 'devil' in words:
        difficulty = 1.8
    elif 'mage' in words or 'necromancer' in words or 'wizard' in words:
        difficulty = 1.5
    elif 'knight' in words or 'warrior' in words or 'berserker' in words:
        difficulty = 1.3
    elif 'wolf' in words or 'bear' in words or 'pantera' in words:
        difficulty = 1.1
    elif 'slime' in words or 'bat' in words or 'spider' in words or 'goblin' in words:
        difficulty = 0.7
    elif 'skeleton' in words or 'zombie' in words or 'ghost' in words or 'mummy' in words:
        difficulty = 0.9
    
    if 'great' in words or 'grand' in words or 'mega' in words:
        difficulty *= 1.3
    if 'dark' in words or 'black' in words or 'shadow' in words:
        difficulty *= 1.2
    if 'crystal' in words or 'magic' in words or 'mithril' in words:
        difficulty *= 1.4
    if 'ancient' in words or 'archeo' in words:
        difficulty *= 1.5
    
    max_hp = int(30 + difficulty * 50)
    attack = int(5 + difficulty * 10)
    defense = int(2 + difficulty * 5)
    speed = int(5 + difficulty * 3)
    
    exp_reward = int(30 + difficulty * 45)
    gold_reward = int(12 + difficulty * 25)
    
    floor_min = max(1, int(difficulty))
    floor_max = min(20, floor_min + 5)
    
    for keyword, type_info in TYPE_KEYWORDS.items():
        if keyword in base_name_lower:
            modifiers = type_info['modifiers']
            for stat, multiplier in modifiers.items():
                if stat in ['max_hp', 'attack', 'defense', 'speed']:
                    exec(f"{stat} = int({stat} * multiplier)")
                else:
                    exec(f"{stat} = int({stat} * multiplier)")
            if 'floor_min' in type_info:
                floor_min = max(floor_min, type_info['floor_min'])
    
    floor_max = max(floor_min + 3, min(20, floor_min + 5))
    
    return {
        'max_hp': max(10, max_hp),
        'attack': max(2, attack),
        'defense': max(1, defense),
        'speed': max(2, speed),
        'exp_reward': max(5, exp_reward),
        'gold_reward': max(2, gold_reward),
        'floor_min': floor_min,
        'floor_max': floor_max,
    }

def discover_enemies():
    """自动扫描enemies文件夹并生成敌人配置"""
    from settings import PATHS
    
    enemy_dir = PATHS['ENEMIES']
    config = {}
    
    if not os.path.exists(enemy_dir):
        return config
    
    for filename in os.listdir(enemy_dir):
        if filename.lower().endswith('.bmp'):
            image_name = filename.replace('.bmp', '')
        elif filename.lower().endswith('.png'):
            image_name = filename.replace('.png', '')
        else:
            continue
        
        name = generate_enemy_name(image_name)
        stats = calculate_enemy_stats(image_name)
        
        config[image_name] = {
            'name': name,
            **stats,
        }
    
    return config

ENEMY_CONFIG = discover_enemies()

# 难度设置对敌人属性与奖励的倍率
DIFFICULTY_MODIFIERS = {
    'easy':   {'enemy_stat': 0.80, 'enemy_exp': 1.00, 'enemy_gold': 1.00, 'player_exp': 1.15, 'player_gold': 1.10},
    'normal': {'enemy_stat': 1.00, 'enemy_exp': 1.00, 'enemy_gold': 1.00, 'player_exp': 1.00, 'player_gold': 1.00},
    'hard':   {'enemy_stat': 1.25, 'enemy_exp': 1.00, 'enemy_gold': 1.00, 'player_exp': 1.35, 'player_gold': 1.30},
}

# 平滑难度曲线配置
# 使用指数衰减因子，让每层难度递增更平滑
DIFFICULTY_CURVE = {
    'base_increase': 0.12,      # 基础递增系数（比原来的0.15更平缓）
    'decay_factor': 0.98,       # 衰减因子（每层递减递增率）
    'max_increase': 0.25,       # 单层最大递增率
    'min_increase': 0.05,       # 单层最小递增率
    'boss_base_increase': 0.15, # BOSS基础递增
    'boss_decay': 0.97,         # BOSS衰减因子
}

# 保底机制配置
FALLBACK_CONFIG = {
    'low_hp_threshold': 0.3,    # 低血量阈值（30%以下触发保底）
    'low_hp_reduction': 0.85,   # 低血量时敌人属性降低15%
    'consecutive_defeat_limit': 2,  # 连续失败次数限制
    'defeat_reduction': 0.80,   # 连续失败时敌人属性降低20%
    'no_drop_grace': 3,         # 连续无掉落的宽松次数
    'drop_guarantee_chance': 0.7,  # 保底掉落概率
}


def calculate_floor_multiplier(floor):
    """计算楼层难度倍率（平滑曲线）
    
    使用递减的递增率，让难度曲线更平滑：
    - 低楼层（1-10层）：快速提升，让玩家快速成长
    - 中楼层（11-25层）：稳定提升
    - 高楼层（26+层）：缓慢提升，避免难度爆炸
    """
    config = DIFFICULTY_CURVE
    multiplier = 1.0
    
    for i in range(1, floor):
        # 每层递增率逐渐衰减
        increase_rate = config['base_increase'] * (config['decay_factor'] ** i)
        # 限制在最小和最大递增率之间
        increase_rate = max(config['min_increase'], min(config['max_increase'], increase_rate))
        multiplier += increase_rate
    
    return multiplier


def calculate_boss_multiplier(floor):
    """计算BOSS难度倍率（更陡峭但有上限）"""
    config = DIFFICULTY_CURVE
    multiplier = 2.0  # BOSS基础是普通敌人的2倍
    
    for i in range(1, floor):
        increase_rate = config['boss_base_increase'] * (config['boss_decay'] ** i)
        increase_rate = max(0.03, min(0.30, increase_rate))
        multiplier += increase_rate
    
    return multiplier


def calculate_floor_multiplier_simple(floor):
    """简单版本：使用分段线性难度曲线"""
    if floor <= 5:
        # 1-5层：快速入门期
        return 1.0 + (floor - 1) * 0.10
    elif floor <= 15:
        # 6-15层：稳定成长期
        return 1.5 + (floor - 5) * 0.12
    elif floor <= 30:
        # 16-30层：挑战期
        return 2.7 + (floor - 15) * 0.10
    else:
        # 31+层：困难期（非线性）
        import math
        return 4.2 + (floor - 30) * 0.08 * math.log(floor - 29)


def apply_fallback_modifier(base_multiplier, player=None, consecutive_defeats=0):
    """应用保底机制修正
    
    Args:
        base_multiplier: 基础难度倍率
        player: 玩家对象（用于检查血量）
        consecutive_defeats: 连续失败次数
    
    Returns:
        float: 修正后的倍率
    """
    config = FALLBACK_CONFIG
    modifier = 1.0  # 修正系数
    
    # 低血量保底
    if player and hasattr(player, 'hp') and hasattr(player, 'max_hp'):
        hp_ratio = player.hp / max(1, player.max_hp)
        if hp_ratio < config['low_hp_threshold']:
            # 血量越低，保底越强
            severity = 1 - (hp_ratio / config['low_hp_threshold'])
            hp_reduction = config['low_hp_reduction'] + (1 - config['low_hp_reduction']) * severity
            modifier *= hp_reduction
    
    # 连续失败保底
    if consecutive_defeats >= config['consecutive_defeat_limit']:
        defeat_severity = min(1.0, (consecutive_defeats - config['consecutive_defeat_limit'] + 1) * 0.1)
        defeat_reduction = config['defeat_reduction'] + (1 - config['defeat_reduction']) * defeat_severity
        modifier *= defeat_reduction
    
    return base_multiplier * modifier


def get_difficulty_description(floor, player=None):
    """获取当前难度描述（用于UI显示）
    
    Returns:
        tuple: (difficulty_level, description, color)
    """
    import math
    
    # 计算玩家预期应该达到的等级
    expected_level = max(1, floor * 1.5)
    
    if player and hasattr(player, 'level'):
        level_ratio = player.level / max(1, expected_level)
    else:
        level_ratio = 1.0
    
    if floor <= 5:
        return ("入门", "适合新手熟悉游戏", (100, 200, 100))
    elif floor <= 15:
        if level_ratio < 0.7:
            return ("挑战", "当前等级偏低，注意装备", (255, 180, 50))
        return ("普通", "适合当前等级", (180, 180, 180))
    elif floor <= 30:
        if level_ratio < 0.8:
            return ("困难", "建议升级后再来挑战", (255, 100, 100))
        return ("挑战", "有一定难度的冒险", (255, 150, 50))
    else:
        if level_ratio < 0.6:
            return ("极难", "可能需要更多准备", (255, 50, 50))
        return ("困难", "高级冒险者的挑战", (200, 100, 255))


def create_enemy_by_config(image_name, floor=1, difficulty='normal', player=None, consecutive_defeats=0):
    """根据配置创建敌人，属性随层数与难度动态调整
    
    Args:
        image_name: 敌人图像名称
        floor: 当前楼层
        difficulty: 难度等级
        player: 玩家对象（用于保底机制）
        consecutive_defeats: 连续失败次数
    """
    config = ENEMY_CONFIG.get(image_name)
    if not config:
        return None
    
    # 使用新的平滑难度曲线
    base_multiplier = calculate_floor_multiplier(floor)
    # 应用保底机制
    floor_multiplier = apply_fallback_modifier(base_multiplier, player, consecutive_defeats)
    
    diff_mod = DIFFICULTY_MODIFIERS.get(difficulty, DIFFICULTY_MODIFIERS['normal'])
    stat_mult = diff_mod['enemy_stat']
    exp_mult = diff_mod['enemy_exp']
    gold_mult = diff_mod['enemy_gold']
    
    enemy = Enemy(
        name=config['name'],
        max_hp=int(config['max_hp'] * floor_multiplier * stat_mult),
        attack=int(config['attack'] * floor_multiplier * stat_mult),
        defense=int(config['defense'] * floor_multiplier * stat_mult),
        speed=int(config['speed'] * floor_multiplier * stat_mult),
        exp_reward=int(config['exp_reward'] * floor_multiplier * exp_mult),
        gold_reward=int(config['gold_reward'] * floor_multiplier * gold_mult),
        image_name=image_name,
        floor_min=config['floor_min'],
        floor_max=config['floor_max']
    )
    enemy.level = floor
    enemy.difficulty = difficulty
    if config['exp_reward'] >= 200:
        enemy.special_skill = True
    return enemy

def get_random_enemy(floor=1, difficulty='normal', player=None, consecutive_defeats=0):
    """根据层数与难度随机生成敌人
    
    Args:
        floor: 当前楼层
        difficulty: 难度等级
        player: 玩家对象（用于保底机制）
        consecutive_defeats: 连续失败次数
    """
    import random
    available_enemies = [
        img_name for img_name, config in ENEMY_CONFIG.items()
        if config['floor_min'] <= floor <= config['floor_max']
    ]
    if not available_enemies:
        available_enemies = list(ENEMY_CONFIG.keys())
    
    image_name = random.choice(available_enemies)
    return create_enemy_by_config(image_name, floor, difficulty, player, consecutive_defeats)


def get_boss_enemy(floor=1, difficulty='normal', player=None, consecutive_defeats=0):
    """根据层数与难度生成BOSS敌人
    
    Args:
        floor: 当前楼层
        difficulty: 难度等级
        player: 玩家对象（用于保底机制）
        consecutive_defeats: 连续失败次数
    """
    import random
    
    boss_keywords = ['king', 'lord', 'god', 'titan', 'dragon', 'diablo', 'gigas', 'behemoth', 'belfagel']
    
    available_bosses = [
        img_name for img_name, config in ENEMY_CONFIG.items()
        if any(keyword in img_name.lower() for keyword in boss_keywords) and config['floor_min'] <= floor
    ]
    
    if not available_bosses:
        available_bosses = [
            img_name for img_name, config in ENEMY_CONFIG.items()
            if config['floor_min'] <= floor
        ]
        if not available_bosses:
            available_bosses = list(ENEMY_CONFIG.keys())
    
    image_name = random.choice(available_bosses)
    config = ENEMY_CONFIG.get(image_name, {})
    
    # 使用BOSS专属难度曲线
    base_boss_multiplier = calculate_boss_multiplier(floor)
    # 应用保底机制
    boss_multiplier = apply_fallback_modifier(base_boss_multiplier, player, consecutive_defeats)
    
    diff_mod = DIFFICULTY_MODIFIERS.get(difficulty, DIFFICULTY_MODIFIERS['normal'])
    stat_mult = diff_mod['enemy_stat']
    exp_mult = diff_mod['enemy_exp']
    gold_mult = diff_mod['enemy_gold']
    
    boss = Enemy(
        name=f"BOSS - {config.get('name', image_name)}",
        max_hp=int(config.get('max_hp', 50) * boss_multiplier * stat_mult),
        attack=int(config.get('attack', 10) * boss_multiplier * stat_mult),
        defense=int(config.get('defense', 5) * boss_multiplier * stat_mult),
        speed=int(config.get('speed', 5) * boss_multiplier * 0.8 * stat_mult),
        exp_reward=int(config.get('exp_reward', 50) * boss_multiplier * 3 * exp_mult),
        gold_reward=int(config.get('gold_reward', 20) * boss_multiplier * 3 * gold_mult),
        image_name=image_name,
        floor_min=config.get('floor_min', 1),
        floor_max=config.get('floor_max', 20),
        is_boss=True
    )
    boss.level = floor
    boss.difficulty = difficulty
    boss.special_skill = True
    
    return boss