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
        self.exp_to_next = self.exp_to_next_for_level(self.level)
        self.is_alive = True
        self.buffs = []  # 状态效果列表，每个元素为 {'type', 'value', 'duration', 'name'}
        self.shield = 0  # 护盾值
        self.stunned = False  # 是否眩晕

    def add_status(self, status_type, value, duration, name=''):
        """添加状态效果"""
        # 韧性：概率抵抗负面状态
        negative_types = ('poison', 'stun', 'atk_down', 'def_down')
        if status_type in negative_types and hasattr(self, 'get_talent_stat'):
            resist = self.get_talent_stat('status_resist', 0) / 100.0
            if resist > 0 and random.random() < min(0.6, resist):
                return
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
        # 天赋：回合回复（仅Player有 get_talent_stat）
        if hasattr(self, 'get_talent_stat') and self.is_alive:
            hp_regen = self.get_talent_stat('hp_regen', 0)
            if hp_regen > 0 and self.hp < self.max_hp:
                healed = self.heal(hp_regen)
                if healed > 0:
                    logs.append(f"{self.name} 生命回复 +{healed} HP")
            mp_regen = self.get_talent_stat('mp_regen', 0)
            if mp_regen > 0 and self.mp < self.max_mp:
                self.restore_mp(mp_regen)
                logs.append(f"{self.name} 魔力回复 +{mp_regen} MP")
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

    def take_damage(self, damage, attacker=None, is_elemental=False):
        """受到伤害（含护盾、防御、天赋减免、荆棘反伤、闪避、破甲）

        is_elemental: 元素伤害不触发荆棘反伤（避免多元素攻击被多次反伤）
        """
        # 闪避判定（仅对攻击者发起的直接伤害，元素跳伤不闪避）
        if attacker and not is_elemental and hasattr(self, 'get_talent_stat'):
            dodge = self.get_talent_stat('dodge_rate', 0) / 100.0
            if dodge > 0 and random.random() < min(0.5, dodge):
                self._last_dodged = True
                return 0
            self._last_dodged = False
        # 护盾抵扣
        if self.shield > 0:
            absorbed = min(self.shield, damage)
            self.shield -= absorbed
            # 同步扣减"每战护盾"的记账,供下一场战斗刷新时不叠加
            equip_shield_left = getattr(self, '_equip_shield_remaining', 0)
            if equip_shield_left > 0:
                used = min(equip_shield_left, absorbed)
                self._equip_shield_remaining = equip_shield_left - used
            damage -= absorbed
        if damage <= 0:
            # 护盾完全吸收(或伤害本身为 0): 不造成伤害, 也不触发防御保底/荆棘反伤
            return 0
        # 防御递减收益公式：防御越高收益递减，但永远有效
        defense = self.get_defense()
        # 破甲：攻击方无视部分防御
        if attacker and hasattr(attacker, 'get_talent_stat'):
            pierce = attacker.get_talent_stat('armor_pierce', 0) / 100.0
            defense = int(defense * (1.0 - min(0.9, pierce)))
        actual_damage = max(1, int(damage * (100.0 / (100.0 + defense))))
        # 天赋：伤害减免（仅Player有此方法），上限80%，防止>100%时受击反而回血
        if hasattr(self, 'get_talent_stat'):
            dmg_reduce = self.get_talent_rate('dmg_reduction')
            actual_damage = max(0, int(actual_damage * (1.0 - dmg_reduce)))
            # 荆棘反伤（元素伤害不触发；_reflecting 标志阻断递归链）
            # damage_reflect(装备词条"反伤")与 thorns 同源,合并后按上限75%钳制
            thorns = min(0.75, max(0.0,
                (self.get_talent_stat('thorns', 0)
                 + self.get_talent_stat('damage_reflect', 0)) / 100.0))
            if (thorns > 0 and attacker and attacker.is_alive
                    and not is_elemental and not getattr(self, '_reflecting', False)):
                reflect = int(actual_damage * thorns)
                if reflect > 0:
                    self._reflecting = True
                    try:
                        if hasattr(attacker, 'take_damage'):
                            attacker.take_damage(reflect, attacker=self)
                        else:
                            attacker.hp = max(0, attacker.hp - reflect)
                            if attacker.hp <= 0:
                                attacker.is_alive = False
                    finally:
                        self._reflecting = False
        self.hp -= actual_damage
        if self.hp <= 0:
            self.hp = 0
            self.is_alive = False
        return actual_damage
    
    def heal(self, amount):
        """治疗，返回实际治疗量"""
        before = self.hp
        self.hp = min(self.max_hp, self.hp + amount)
        return self.hp - before

    def gain_shield(self, amount):
        """获得护盾，返回实际增加量。护盾上限为最大生命的50%，防止无限叠加"""
        cap = int(self.max_hp * 0.5)
        before = self.shield
        self.shield = min(cap, self.shield + amount)
        return self.shield - before
    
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
    
    def get_attack_power(self, with_variance=True):
        """获取攻击力（含buff计算）

        with_variance=True 时附带 -2~+3 的随机浮动（实际出手时使用）；
        with_variance=False 返回稳定的基础值（用于伤害预估等显示场景）。
        """
        base = self.attack + (random_range(-2, 3) if with_variance else 0)
        # 攻击增益/减益
        if self.has_status('atk_up'):
            base = int(base * (1 + self.get_status_value('atk_up') / 100.0))
        if self.has_status('atk_down'):
            base = int(base * (1 - self.get_status_value('atk_down') / 100.0))
        return max(1, base)

    def get_attack_power_range(self):
        """返回含随机浮动的攻击力区间 (min, max)，供伤害预估稳定显示"""
        def _apply_buffs(v):
            if self.has_status('atk_up'):
                v = int(v * (1 + self.get_status_value('atk_up') / 100.0))
            if self.has_status('atk_down'):
                v = int(v * (1 - self.get_status_value('atk_down') / 100.0))
            return max(1, v)
        return _apply_buffs(self.attack - 2), _apply_buffs(self.attack + 3)
    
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
    
    @staticmethod
    def exp_to_next_for_level(level):
        """升级所需经验曲线(唯一权威公式): 100 * 1.28^(level-1)。

        升级、新角色初始化、存档缺省兜底三处共用,避免曲线参数漂移。
        """
        return int(100 * (1.28 ** max(0, level - 1)))

    def level_up(self):
        """升级"""
        self.exp -= self.exp_to_next
        self.level += 1
        self.exp_to_next = self.exp_to_next_for_level(self.level)
        self.max_hp += random_range(18, 30)
        self.hp = self.max_hp
        self.max_mp += random_range(6, 12)
        self.mp = self.max_mp
        self.attack += random_range(3, 5)
        self.defense += random_range(2, 4)
        self.speed += random_range(1, 2)
        # 升级音效
        try:
            import sounds
            sounds.play('levelup')
        except Exception:
            pass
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


# 技能升级曲线(非线性,每级收益递增)
SKILL_LEVEL_MULT = {1: 1.00, 2: 1.20, 3: 1.45, 4: 1.75, 5: 2.10}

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
        # 职业被动(如刺客的高暴击/高闪避), 走 _class_ 修饰符由 get_talent_stat 汇总
        for stat_name, value in class_data.get('passive', {}).items():
            setattr(self, f'_class_{stat_name}', value)
        from items import DEFAULT_EQUIPPED_SLOTS
        self.equipped_items = dict(DEFAULT_EQUIPPED_SLOTS)
        # 技能升级系统
        self.skill_levels = [1] * len(self.skills)  # 每个技能的等级
        self.skill_points = 0  # 可用技能点
        # 技能解锁系统: 初始仅解锁前4个技能, 其余随角色等级提升自动解锁
        self.unlocked_skills = set()
        self.pending_skill_unlock_messages = []
        self.unlock_skills_for_level(notify=False)
        
        # 天赋系统
        self.talent_points = 0  # 可用天赋点
        self.learned_talents = {}  # {talent_id: level}
        
        # 元素伤害属性（来自装备和天赋）
        self.element_dmg = {'fire': 0, 'ice': 0, 'lightning': 0, 'poison': 0, 'shadow': 0}
        # 元素抗性
        self.element_resist = {'fire': 0, 'ice': 0, 'lightning': 0, 'poison': 0, 'shadow': 0}

    def get_skill_unlock_level(self, skill_index):
        """返回技能的解锁等级(初始技能为1级)"""
        from data.classes import INITIAL_UNLOCKED_SKILL_COUNT, SKILL_UNLOCK_LEVELS
        if skill_index < 0 or skill_index >= len(self.skills):
            return 1
        if skill_index < INITIAL_UNLOCKED_SKILL_COUNT:
            return 1
        if skill_index < len(SKILL_UNLOCK_LEVELS):
            return SKILL_UNLOCK_LEVELS[skill_index]
        return 1

    def is_skill_unlocked(self, skill_index):
        """技能是否已解锁"""
        if skill_index < 0 or skill_index >= len(self.skills):
            return False
        if not hasattr(self, 'unlocked_skills'):
            self.unlocked_skills = set()
        return skill_index in self.unlocked_skills

    def unlock_skills_for_level(self, notify=True):
        """按当前等级解锁技能, 返回本次新解锁的技能索引列表"""
        from data.classes import INITIAL_UNLOCKED_SKILL_COUNT
        if not hasattr(self, 'unlocked_skills'):
            self.unlocked_skills = set()
        if not hasattr(self, 'pending_skill_unlock_messages'):
            self.pending_skill_unlock_messages = []
        newly = []
        for idx in range(len(self.skills)):
            if idx in self.unlocked_skills:
                continue
            # 前N个技能为初始技能, 始终解锁
            required = 1 if idx < INITIAL_UNLOCKED_SKILL_COUNT else self.get_skill_unlock_level(idx)
            if required <= self.level:
                self.unlocked_skills.add(idx)
                newly.append(idx)
                if notify and idx >= INITIAL_UNLOCKED_SKILL_COUNT:
                    name = self.skills[idx].get('name', f'技能{idx + 1}')
                    self.pending_skill_unlock_messages.append(
                        f"★ 解锁新技能：{name}（{required}级解锁）")
        return newly

    def consume_skill_unlock_messages(self):
        """取出并清空待显示的技能解锁提示"""
        msgs = getattr(self, 'pending_skill_unlock_messages', None) or []
        if msgs:
            self.pending_skill_unlock_messages = []
        return msgs

    def level_up(self):
        """升级并检查是否有新技能解锁"""
        super().level_up()
        self.unlock_skills_for_level(notify=True)
        return True

    def upgrade_skill(self, skill_index):
        """升级技能，消耗1技能点"""
        if skill_index >= len(self.skills):
            return False, "技能不存在"
        if not self.is_skill_unlocked(skill_index):
            required = self.get_skill_unlock_level(skill_index)
            return False, f"{self.skills[skill_index]['name']}尚未解锁（需要等级 {required}）"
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
        """根据技能等级返回效果倍率(非线性曲线)"""
        lvl = self.skill_levels[skill_index] if skill_index < len(self.skill_levels) else 1
        base_mult = SKILL_LEVEL_MULT.get(lvl, 1.0)
        # 天赋：技能强化
        skill_bonus = self.get_talent_stat('skill_power_mult', 0) / 100.0
        return base_mult * (1.0 + skill_bonus)

    def get_skill_cost(self, skill_index):
        """获取当前等级下的技能MP消耗(每级+10%)"""
        base = self.skills[skill_index].get('cost', 0) if skill_index < len(self.skills) else 0
        if base == 0:
            return 0
        lvl = self.skill_levels[skill_index] if skill_index < len(self.skill_levels) else 1
        return int(base * (1.0 + (lvl - 1) * 0.10))

    # ===== 天赋系统 =====

    def learn_talent(self, talent_id):
        """学习/升级天赋，消耗1天赋点（终极天赋需本系投入达到门槛）"""
        from talents import get_talent_by_id, get_talent_unlock_info
        talent = get_talent_by_id(talent_id)
        if not talent:
            return False, "天赋不存在"
        current_lvl = self.learned_talents.get(talent_id, 0)
        if current_lvl >= talent['max_level']:
            return False, f"{talent['name']} 已满级"
        unlocked, required, invested, branch_name = get_talent_unlock_info(talent, self.learned_talents)
        if not unlocked:
            return False, f"{talent['name']}尚未解锁：需要{branch_name}系投入{required}点（当前{invested}点）"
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

    def reset_talents(self):
        """重置所有天赋，返还全部天赋点，撤销固定属性加成"""
        from talents import get_talent_by_id
        if not self.learned_talents:
            return False, "尚未学习任何天赋", 0
        refunded = 0
        for tid, lvl in list(self.learned_talents.items()):
            talent = get_talent_by_id(tid)
            if talent:
                # 逆向撤销固定属性加成
                self._apply_talent_stat(talent, 0, lvl)
                refunded += lvl
        self.learned_talents = {}
        self.talent_points += refunded
        return True, f"已重置天赋，返还 {refunded} 天赋点", refunded

    def get_talent_stat(self, stat_name, default=0):
        """获取某项天赋属性的总加成（含词条和套装百分比属性）"""
        from talents import get_talent_by_id
        total = 0
        for tid, lvl in self.learned_talents.items():
            talent = get_talent_by_id(tid)
            if not talent:
                continue
            bonus = talent.get('bonus_stats')
            if bonus:
                total += bonus.get(stat_name, 0) * lvl
            elif talent['stat'] == stat_name:
                total += talent['effect_per_level'] * lvl
        # 合并词条百分比属性(各来源理论上都是数值,用 or 兜底防止异常 None 污染累加)
        total += getattr(self, f'_affix_{stat_name}', 0) or 0
        # 合并装备基础条目中的百分比/特殊属性(如传说法典的 elem_damage_mult)
        total += getattr(self, f'_equip_{stat_name}', 0) or 0
        # 合并套装百分比属性
        total += getattr(self, f'_set_{stat_name}', 0) or 0
        # 合并转生永久增益
        total += getattr(self, f'_rebirth_{stat_name}', 0) or 0
        # 合并职业被动(如刺客的暴击/暴击伤害/闪避)
        total += getattr(self, f'_class_{stat_name}', 0) or 0
        return total

    def get_talent_rate(self, stat_name, default=0.0):
        """获取百分比类天赋属性的"生效比例"，按 talents.RATE_CAPS 统一钳制到安全上限。

        返回 [0, cap/100] 的小数；未配置上限的属性默认不超过 1.0。
        所有战斗随机判定（暴击/连击/斩杀/吸血/减伤/反伤等）都应走这里，
        避免多来源叠加超过 100% 导致数值语义崩坏。
        """
        from talents import RATE_CAPS
        pct = self.get_talent_stat(stat_name, 0)
        cap_pct = RATE_CAPS.get(stat_name, 100)
        return min(cap_pct / 100.0, max(0.0, pct / 100.0))

    def _apply_talent_stat(self, talent, new_lvl, old_lvl):
        """应用天赋固定属性加成（含终极天赋多属性）"""
        lvl_diff = new_lvl - old_lvl
        if lvl_diff == 0:
            return
        bonus = talent.get('bonus_stats')
        if bonus:
            for stat_name, per_level in bonus.items():
                self._apply_single_talent_stat(stat_name, lvl_diff * per_level)
        else:
            self._apply_single_talent_stat(talent['stat'], lvl_diff * talent['effect_per_level'])

    def _apply_single_talent_stat(self, stat, diff):
        """按属性名应用单项固定属性增减（百分比属性由 get_talent_stat 动态汇总）"""
        if diff == 0:
            return
        if stat == 'attack':
            self.attack += diff
        elif stat == 'defense':
            self.defense += diff
        elif stat == 'max_hp':
            self.max_hp = max(1, self.max_hp + diff)
            # 升级学习时同步加血; 重置(diff<0)残血场景下钳制到 [1, 新上限],
            # 洗天赋不应把玩家扣到负血/直接死亡
            self.hp = min(max(1, self.hp + diff), self.max_hp)
        elif stat == 'max_mp':
            self.max_mp = max(0, self.max_mp + diff)
            self.mp = min(max(0, self.mp + diff), self.max_mp)
        elif stat in ('fire_dmg', 'ice_dmg', 'lightning_dmg', 'poison_dmg', 'shadow_dmg'):
            elem_key = stat.replace('_dmg', '')
            self.element_dmg[elem_key] += diff
        elif stat == 'speed':
            self.speed += diff

    def get_total_element_dmg(self):
        """获取总元素伤害（装备+天赋）"""
        total = dict(self.element_dmg)
        # 天赋：元素亲和增伤
        elem_mult = 1.0 + self.get_talent_stat('elem_damage_mult', 0) / 100.0
        for k in total:
            total[k] = int(total[k] * elem_mult)
        return total

    def get_element_resist(self, element=None):
        """获取元素抗性百分比（0-80）；element指定时叠加该系独立抗性。"""
        base = self.get_talent_stat('elem_resist', 0)
        if element:
            base += getattr(self, 'element_resist', {}).get(element, 0)
        return max(0, min(80, base))  # 最多80%抗性

    def get_detailed_stat_groups(self):
        """返回状态界面详细属性分组: [(分组标题, [(属性名, 显示值), ...]), ...]

        所有数值均按战斗实际生效规则计算(含上限钳制/合并反伤), 供 UI 只读展示。
        """
        from items import EQUIP_STAT_DISPLAY_NAMES as names, ELEMENT_DISPLAY_NAMES as elem_names
        from talents import RATE_CAPS

        def pct(v):
            return f"{int(round(v))}%"

        def bonus_pct(v):
            return f"+{int(round(v))}%"

        def flat(v):
            return str(int(round(v)))

        atk = self.get_attack_power(with_variance=False)
        dfn = self.get_defense()
        atk_text = f"{atk} (基础 {self.attack})" if atk != self.attack else str(atk)
        dfn_text = f"{dfn} (基础 {self.defense})" if dfn != self.defense else str(dfn)

        # 荆棘反伤 = thorns + damage_reflect, 合并后上限75%(与 take_damage 一致)
        thorns = min(RATE_CAPS.get('thorns', 75), max(0,
            self.get_talent_stat('thorns', 0) + self.get_talent_stat('damage_reflect', 0)))
        # 闪避/破甲/状态抗性按战斗实际钳制上限显示
        dodge = min(50, max(0, self.get_talent_stat('dodge_rate', 0)))
        armor_pierce = min(90, max(0, self.get_talent_stat('armor_pierce', 0)))
        status_resist = min(60, max(0, self.get_talent_stat('status_resist', 0)))

        basic = [
            ('等级', str(self.level)),
            ('生命', f"{self.hp}/{self.max_hp}"),
            ('魔力', f"{self.mp}/{self.max_mp}"),
            ('护盾', flat(getattr(self, 'shield', 0))),
            (names['attack'], atk_text),
            (names['defense'], dfn_text),
            (names['speed'], str(self.speed)),
            ('经验', f"{self.exp}/{self.exp_to_next}"),
            ('金币', str(getattr(self, 'gold', 0))),
            ('技能点', str(getattr(self, 'skill_points', 0))),
            ('天赋点', str(getattr(self, 'talent_points', 0))),
        ]

        combat = [
            (names['crit_rate'], pct(self.get_talent_rate('crit_rate') * 100)),
            (names['crit_damage'], pct(150 + self.get_talent_stat('crit_damage', 0))),
            (names['double_strike_chance'], pct(self.get_talent_rate('double_strike_chance') * 100)),
            (names['execute_threshold'], pct(self.get_talent_rate('execute_threshold') * 100)),
            (names['lifesteal'], pct(self.get_talent_rate('lifesteal') * 100)),
            (names['dodge_rate'], pct(dodge)),
            (names['dmg_reduction'], pct(self.get_talent_rate('dmg_reduction') * 100)),
            (names['thorns'], pct(thorns)),
            (names['shield_per_battle'], flat(self.get_talent_stat('shield_per_battle', 0))),
            (names['armor_pierce'], pct(armor_pierce)),
            (names['status_resist'], pct(status_resist)),
            (names['hp_regen'], f"+{flat(self.get_talent_stat('hp_regen', 0))}/回合"),
            (names['mp_regen'], f"+{flat(self.get_talent_stat('mp_regen', 0))}/回合"),
            (names['gold_bonus'], bonus_pct(self.get_talent_stat('gold_bonus', 0))),
            (names['exp_bonus'], bonus_pct(self.get_talent_stat('exp_bonus', 0))),
            (names['skill_power_mult'], bonus_pct(self.get_talent_stat('skill_power_mult', 0))),
            (names['elem_damage_mult'], bonus_pct(self.get_talent_stat('elem_damage_mult', 0))),
        ]

        elem_dmg = self.get_total_element_dmg()
        element_rows = []
        for elem in ('fire', 'ice', 'lightning', 'poison', 'shadow'):
            val = elem_dmg.get(elem, 0)
            element_rows.append((f"{elem_names.get(elem, elem)}伤害", f"+{flat(val)}" if val > 0 else "0"))
        element_rows.append(('元素伤害合计', f"+{flat(sum(elem_dmg.values()))}"))
        element_rows.append((names['elem_resist'], pct(self.get_element_resist())))
        for elem in ('fire', 'ice', 'lightning', 'poison', 'shadow'):
            element_rows.append((f"{elem_names.get(elem, elem)}抗性", pct(self.get_element_resist(elem))))

        return [('基础属性', basic), ('战斗属性', combat), ('元素属性', element_rows)]

    # ===== 元素伤害 =====

    def calculate_attack(self, target):
        """计算攻击伤害（含暴击、元素、斩杀、连击），返回 (total_damage, element_dmg_dict, is_crit, is_double)"""
        import random as _rng
        base = self.get_attack_power()
        
        # 暴击（暴击率上限95%）
        crit_rate = self.get_talent_rate('crit_rate')
        crit_damage = 1.5 + self.get_talent_stat('crit_damage', 0) / 100.0
        is_crit = _rng.random() < crit_rate
        if is_crit:
            base = int(base * crit_damage)

        # 斩杀（斩杀线上限75%）
        execute_threshold = self.get_talent_rate('execute_threshold')
        if execute_threshold > 0 and target.hp < target.max_hp * execute_threshold:
            base = int(base * 2)
        
        # 物理伤害
        actual_damage = target.take_damage(base)
        
        # 元素伤害（也走 take_damage，使护盾/防御/减免生效；is_elemental=True 避免触发荆棘反伤）
        elem_dmg = self.get_total_element_dmg()
        total_elem = 0
        for elem, dmg in elem_dmg.items():
            if dmg > 0:
                target_resist = target.get_element_resist(elem) if hasattr(target, 'get_element_resist') else 0
                actual_elem = int(dmg * (1.0 - target_resist / 100.0))
                actual_elem = target.take_damage(actual_elem, attacker=self, is_elemental=True)
                total_elem += actual_elem
        total = actual_damage + total_elem
        
        # 连击（连击率上限75%）
        double_chance = self.get_talent_rate('double_strike_chance')
        is_double = _rng.random() < double_chance
        if is_double and target.is_alive:
            extra = target.take_damage(int(base * 0.5))
            total += extra

        # 生命汲取（吸血上限60%）
        lifesteal = self.get_talent_rate('lifesteal')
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

    def _apply_skill_offense(self, damage, target):
        """技能伤害统一乘区: 暴击与斩杀(与普攻一致, 让暴击/斩杀天赋对技能生效)"""
        crit_rate = self.get_talent_rate('crit_rate')
        crit_damage = 1.5 + self.get_talent_stat('crit_damage', 0) / 100.0
        is_crit = random.random() < crit_rate
        if is_crit:
            damage = int(damage * crit_damage)
        execute_threshold = self.get_talent_rate('execute_threshold')
        if execute_threshold > 0 and target.hp < target.max_hp * execute_threshold:
            damage = int(damage * 2)
        return damage, is_crit

    def use_skill(self, skill_index, target):
        """使用技能"""
        if skill_index >= len(self.skills):
            return None, "技能不存在"
        if not self.is_skill_unlocked(skill_index):
            required = self.get_skill_unlock_level(skill_index)
            return None, f"{self.skills[skill_index]['name']}尚未解锁（需要等级 {required}）"
        
        skill = self.skills[skill_index]
        skill_mult = self.get_skill_multiplier(skill_index)
        
        # 检查MP(当前等级实际消耗)
        cost = self.get_skill_cost(skill_index)
        if cost > 0:
            if not self.use_mp(cost):
                return None, f"MP不足！需要 {cost} MP"
        
        skill_type = skill['type']
        name = skill['name']

        # 连击终结技检查
        is_finisher = skill.get('combo_finisher', False)
        
        # 治疗
        if skill_type == 'heal':
            heal_amount = int(skill.get('heal_amount', 20) * skill_mult)
            actual = self.heal(heal_amount)
            return {'type': 'heal', 'amount': actual, 'heal': actual}, f"{self.name} 使用了 {name}，恢复了 {actual} HP"

        # 护盾+治疗
        if skill_type == 'shield_heal':
            shield_amount = int(skill.get('shield', 20) * skill_mult)
            heal_amount = int(skill.get('heal_amount', 20) * skill_mult)
            shield_amount = self.gain_shield(shield_amount)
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
            return {'type': 'heal', 'amount': actual, 'heal': actual, 'cleanse': removed}, \
                   f"{self.name} 使用了 {name}，恢复 {actual} HP，清除 {removed} 个负面状态"

        # 护盾
        if skill_type == 'shield':
            shield_amount = int(skill.get('shield', 20) * skill_mult)
            gained = self.gain_shield(shield_amount)
            def_up_val = int(20 * skill_mult)
            self.add_status('def_up', def_up_val, skill.get('duration', 3), name)
            return {'type': 'shield', 'amount': gained}, \
                   f"{self.name} 使用了 {name}，获得 {gained} 点护盾"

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
            damage, is_crit = self._apply_skill_offense(damage, target)
            actual_damage = target.take_damage(damage)
            # 装备/天赋元素附加(固定值,不吃倍率; 死灵法师复合技能通过 element 字段附加暗影伤害)
            elem_bonus = self._skill_element_bonus(target, skill_type, skill.get('element'))
            total_damage = actual_damage + elem_bonus
            poison_dmg = int(skill.get('poison', 8) * skill_mult)
            target.add_status('poison', poison_dmg, skill.get('duration', 3), name)
            crit_str = " 暴击!" if is_crit else ""
            return {'type': 'damage', 'damage': total_damage, 'skill_name': name, 'poison': poison_dmg, 'is_finisher': is_finisher, 'is_crit': is_crit}, \
                   f"{self.name} 使用 {name} 对 {target.name} 造成 {total_damage} 点伤害{crit_str}并使其中毒"

        # 伤害+减益
        if skill_type == 'debuff_damage':
            base_damage = self.get_attack_power()
            multiplier = skill.get('damage_mult', 1.0) * skill_mult
            if is_finisher:
                multiplier = self._apply_combo_finisher(multiplier)
            damage = int(base_damage * multiplier)
            damage, is_crit = self._apply_skill_offense(damage, target)
            actual_damage = target.take_damage(damage)
            # 装备/天赋元素附加(固定值,不吃倍率; 死灵法师复合技能通过 element 字段附加暗影伤害)
            elem_bonus = self._skill_element_bonus(target, skill_type, skill.get('element'))
            total_damage = actual_damage + elem_bonus
            debuff_type = skill.get('debuff', 'def_down')
            value = int(skill.get('value', 30) * skill_mult)
            target.add_status(debuff_type, value, skill.get('duration', 3), name)
            debuff_name = '防御力' if debuff_type == 'def_down' else '攻击力'
            crit_str = " 暴击!" if is_crit else ""
            return {'type': 'damage', 'damage': total_damage, 'skill_name': name, 'debuff': debuff_type, 'is_finisher': is_finisher, 'is_crit': is_crit}, \
                   f"{self.name} 使用 {name} 对 {target.name} 造成 {total_damage} 点伤害{crit_str}并降低其{debuff_name}"

        # 多次攻击
        if skill_type == 'multi_hit':
            hits = skill.get('hits', 2)
            base_damage = self.get_attack_power()
            multiplier = skill.get('damage_mult', 1.0) * skill_mult
            if is_finisher:
                multiplier = self._apply_combo_finisher(multiplier)
            total = 0
            any_crit = False
            for _ in range(hits):
                damage = int(base_damage * multiplier)
                damage, is_crit = self._apply_skill_offense(damage, target)
                any_crit = any_crit or is_crit
                total += target.take_damage(damage)
            crit_str = " 暴击!" if any_crit else ""
            return {'type': 'damage', 'damage': total, 'skill_name': name, 'hits': hits, 'is_finisher': is_finisher, 'is_crit': any_crit}, \
                   f"{self.name} 使用 {name}，{hits}连击对 {target.name} 共造成 {total} 点伤害{crit_str}"

        # 吸血
        if skill_type == 'drain':
            base_damage = self.get_attack_power()
            multiplier = skill.get('damage_mult', 1.0) * skill_mult
            if is_finisher:
                multiplier = self._apply_combo_finisher(multiplier)
            damage = int(base_damage * multiplier)
            damage, is_crit = self._apply_skill_offense(damage, target)
            actual_damage = target.take_damage(damage)
            # 装备/天赋元素附加(固定值,不吃倍率; 死灵法师吸血虹吸附带暗影伤害)
            elem_bonus = self._skill_element_bonus(target, skill_type, skill.get('element'))
            total_damage = actual_damage + elem_bonus
            drain_ratio = skill.get('drain', 0.5)
            healed = self.heal(int(actual_damage * drain_ratio))
            crit_str = " 暴击!" if is_crit else ""
            return {'type': 'damage', 'damage': total_damage, 'skill_name': name, 'drain': healed, 'is_finisher': is_finisher, 'is_crit': is_crit}, \
                   f"{self.name} 使用 {name} 对 {target.name} 造成 {total_damage} 点伤害{crit_str}并吸取 {healed} HP"

        # 普通元素伤害
        if skill_type in ['physical', 'fire', 'ice', 'lightning', 'shadow']:
            from data.classes import ELEMENT_CONFIG
            elem_cfg = ELEMENT_CONFIG.get(skill_type, ELEMENT_CONFIG['physical'])
            base_damage = self.get_attack_power()
            multiplier = skill.get('damage_mult', 1.0) * skill_mult
            if is_finisher:
                multiplier = self._apply_combo_finisher(multiplier)
            damage = int(base_damage * multiplier)
            # 元素加成(查表驱动)
            damage = int(damage * elem_cfg['mult'])
            damage, is_crit = self._apply_skill_offense(damage, target)
            proc = elem_cfg.get('proc')
            if proc and random.random() < proc['chance']:
                target.add_status(proc['status'], proc['value'], proc['duration'], proc['name'])
                if proc['status'] == 'stun':
                    target.stunned = True
            actual_damage = target.take_damage(damage)
            # 装备/天赋元素附加(固定值,不吃倍率; 死灵法师普攻通过 element 字段附带暗影伤害)
            elem_bonus = self._skill_element_bonus(target, skill_type, skill.get('element'))
            total_damage = actual_damage + elem_bonus
            crit_str = " 暴击!" if is_crit else ""
            return {'type': 'damage', 'damage': total_damage, 'skill_name': name, 'is_finisher': is_finisher, 'is_crit': is_crit}, \
                   f"{self.name} 使用 {name} 对 {target.name} 造成 {total_damage} 点伤害{crit_str}"
        
        return None, "技能效果未知"

    def get_skill_description(self, skill_index, level_override=None):
        """由技能数据自动生成完整描述(唯一事实源)。返回 [行, ...]

        level_override: 指定等级生成预览文案(如升级预览), None 时用当前等级。
        """
        from data.classes import ELEMENT_CONFIG
        from combat import COMBO_THRESHOLDS

        if skill_index >= len(self.skills):
            return []
        skill = self.skills[skill_index]
        if level_override is not None:
            lvl = level_override
        else:
            lvl = self.skill_levels[skill_index] if skill_index < len(self.skill_levels) else 1
        mult = SKILL_LEVEL_MULT.get(lvl, 1.0)
        skill_type = skill.get('type', 'physical')
        lines = []

        # 风味文本(数据层手写 desc)
        if skill.get('desc'):
            lines.append(skill['desc'])

        # 主效果行
        if skill_type == 'heal':
            lines.append(f"恢复 {int(skill.get('heal_amount', 20) * mult)} 点HP")
        elif skill_type == 'shield':
            lines.append(f"获得 {int(skill.get('shield', 20) * mult)} 点护盾，持续{skill.get('duration', 3)}回合")
        elif skill_type == 'shield_heal':
            lines.append(f"恢复 {int(skill.get('heal_amount', 20) * mult)} HP，获得 {int(skill.get('shield', 20) * mult)} 护盾")
        elif skill_type == 'cleanse':
            lines.append(f"恢复 {int(skill.get('heal_amount', 20) * mult)} HP，清除负面状态")
        elif skill_type == 'buff':
            buff_name = '攻击力' if skill.get('buff') == 'atk_up' else '防御力'
            lines.append(f"{buff_name}提升 {int(skill.get('value', 30) * mult)}%，持续{skill.get('duration', 3)}回合")
        elif skill_type == 'poison':
            lines.append(f"使敌人中毒，每回合 {int(skill.get('poison', 10) * mult)} 伤害，持续{skill.get('duration', 3)}回合")
        elif skill_type == 'poison_damage':
            lines.append(f"造成 {skill.get('damage_mult', 1.0) * mult:.1f}x 攻击力伤害")
            lines.append(f"并附加中毒，每回合 {int(skill.get('poison', 8) * mult)} 伤害，持续{skill.get('duration', 3)}回合")
        elif skill_type == 'debuff_damage':
            lines.append(f"造成 {skill.get('damage_mult', 1.0) * mult:.1f}x 攻击力伤害")
            debuff_name = '防御力' if skill.get('debuff') == 'def_down' else '攻击力'
            lines.append(f"并降低敌人{debuff_name} {int(skill.get('value', 30) * mult)}%，持续{skill.get('duration', 3)}回合")
        elif skill_type == 'multi_hit':
            hits = skill.get('hits', 2)
            lines.append(f"{hits}连击，每击 {skill.get('damage_mult', 1.0) * mult:.1f}x 伤害")
        elif skill_type == 'drain':
            lines.append(f"造成 {skill.get('damage_mult', 1.0) * mult:.1f}x 攻击力伤害")
            lines.append(f"吸取 {int(skill.get('drain', 0.5) * 100)}% 伤害值为HP")
        else:  # physical/fire/ice/lightning/shadow
            lines.append(f"造成 {skill.get('damage_mult', 1.0) * mult:.1f}x 攻击力伤害")

        # 元素行
        elem_names = {'fire': '火焰', 'ice': '冰霜', 'lightning': '雷电', 'shadow': '暗影', 'physical': '物理'}
        proc_names = {'atk_down': '降攻', 'stun': '麻痹', 'def_down': '降防'}
        if skill_type in ELEMENT_CONFIG:
            cfg = ELEMENT_CONFIG[skill_type]
            elem_line = f"{elem_names.get(skill_type, skill_type)}: 伤害 x{cfg['mult']}"
            proc = cfg.get('proc')
            if proc:
                proc_name = proc_names.get(proc['status'], proc['status'])
                elem_line += f"，{int(proc['chance']*100)}% 概率{proc_name}"
                if proc['value'] > 0:
                    elem_line += f"({proc['value']}%, {proc['duration']}回合)"
            lines.append(elem_line)

        # 额外元素附魔行(死灵法师复合技能/普攻通过 element 字段附带暗影元素伤害)
        extra_elem = skill.get('element')
        if extra_elem and extra_elem != skill_type and extra_elem in ELEMENT_CONFIG:
            lines.append(f"附带{elem_names.get(extra_elem, extra_elem)}元素伤害")

        # 连击终结行
        if skill.get('combo_finisher'):
            parts = [f"{t}连x{m}" for t, m in COMBO_THRESHOLDS]
            lines.append(f"连击终结: {' / '.join(parts)}")

        # MP 消耗行
        cost = self.get_skill_cost(skill_index)
        if cost > 0:
            lines.append(f"消耗 MP: {cost}")

        return lines

    def _apply_combo_finisher(self, base_multiplier):
        """连击终结技增伤(阈值/倍率引用 combat.COMBO_THRESHOLDS 唯一事实源)"""
        from combat import COMBO_THRESHOLDS
        from game_state import GameState
        gs = GameState.get_instance()
        combo = getattr(gs, 'current_combo', 0) if gs else 0
        for threshold, mult in COMBO_THRESHOLDS:
            if combo >= threshold:
                return base_multiplier * mult
        return base_multiplier

    def _skill_element_bonus(self, target, skill_type, element=None):
        """元素系技能/暗影附魔附加装备/天赋元素伤害, 返回附加伤害总量(无元素返回0)"""
        elem = element or skill_type
        if elem not in ('fire', 'ice', 'lightning', 'poison', 'shadow'):
            return 0
        elem_dmg = self.get_total_element_dmg().get(elem, 0)
        if elem_dmg <= 0:
            return 0
        resist = target.get_element_resist(elem) if hasattr(target, 'get_element_resist') else 0
        actual = int(elem_dmg * (1.0 - resist / 100.0))
        return target.take_damage(actual, attacker=self, is_elemental=True)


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
        self.special_skill = False
        
    def get_talent_stat(self, stat_name, default=0):
        """敌人词缀通道: 读取 _affix_<stat> 修饰符(混沌模式敌人词缀使用, 默认0不影响普通敌人)"""
        return getattr(self, f'_affix_{stat_name}', default) or 0

    def get_talent_rate(self, stat_name, default=0.0):
        from talents import RATE_CAPS
        pct = self.get_talent_stat(stat_name, 0)
        cap_pct = RATE_CAPS.get(stat_name, 100)
        return min(cap_pct / 100.0, max(0.0, pct / 100.0))
        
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
        if getattr(self, 'special_skill', False) and random.random() < 0.25:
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
        
        elif chosen[0] == 'special':
            # 特殊技能: 蓄力重击(1.6倍攻击)
            damage = int(self.get_attack_power() * 1.6)
            actual_damage = player.take_damage(damage, attacker=self)
            return 'special', {'damage': actual_damage}, f"{self.name} 发动特殊技能，对 {player.name} 造成 {actual_damage} 点伤害"
        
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
    
    # 使用子串匹配(兼容 bluedragon / behemotking 等全小写拼接文件名)
    if 'dragon' in base_name_lower:
        difficulty = 3.0
    elif 'diablo' in base_name_lower or 'belfagel' in base_name_lower:
        difficulty = 3.0
    elif 'behemoth' in base_name_lower:
        difficulty = 2.8
    elif 'king' in base_name_lower or 'lord' in base_name_lower:
        difficulty = 2.5
    elif 'titan' in base_name_lower:
        difficulty = 2.5
    elif 'giant' in base_name_lower or 'gigas' in base_name_lower:
        difficulty = 2.0
    elif 'demon' in base_name_lower or 'devil' in base_name_lower:
        difficulty = 1.8
    elif 'mage' in base_name_lower or 'necromancer' in base_name_lower or 'wizard' in base_name_lower:
        difficulty = 1.5
    elif 'knight' in base_name_lower or 'warrior' in base_name_lower or 'berserker' in base_name_lower:
        difficulty = 1.3
    elif 'wolf' in base_name_lower or 'bear' in base_name_lower or 'pantera' in base_name_lower:
        difficulty = 1.1
    elif 'slime' in base_name_lower or 'bat' in base_name_lower or 'spider' in base_name_lower or 'goblin' in base_name_lower:
        difficulty = 0.7
    elif 'skeleton' in base_name_lower or 'zombie' in base_name_lower or 'ghost' in base_name_lower or 'mummy' in base_name_lower:
        difficulty = 0.9
    
    if 'great' in base_name_lower or 'grand' in base_name_lower or 'mega' in base_name_lower:
        difficulty *= 1.3
    if 'dark' in base_name_lower or 'black' in base_name_lower or 'shadow' in base_name_lower:
        difficulty *= 1.2
    if 'crystal' in base_name_lower or 'magic' in base_name_lower or 'mithril' in base_name_lower:
        difficulty *= 1.4
    if 'ancient' in base_name_lower or 'archeo' in base_name_lower:
        difficulty *= 1.5
    # 防止多重前缀叠加导致数值失控
    difficulty = min(difficulty, 4.0)
    
    # 强化后的怪物基础属性: 进一步提高生命/攻击/防御, 让玩家需要更认真地规划战斗
    max_hp = int(45 + difficulty * 85)
    attack = int(7 + difficulty * 15)
    defense = int(4 + difficulty * 8)
    speed = int(5 + difficulty * 3)
    
    exp_reward = int(38 + difficulty * 55)
    gold_reward = int(15 + difficulty * 30)
    
    floor_min = max(1, int(difficulty))
    floor_max = min(20, floor_min + 5)
    
    for keyword, type_info in TYPE_KEYWORDS.items():
        if keyword in base_name_lower:
            modifiers = type_info['modifiers']
            # 显式逐项应用修正(原先 exec 在函数作用域内无法可靠修改局部变量,
            # 导致 dragon/giant/demon 等类型修正实际上从未生效)
            if 'max_hp' in modifiers:
                max_hp = int(max_hp * modifiers['max_hp'])
            if 'attack' in modifiers:
                attack = int(attack * modifiers['attack'])
            if 'defense' in modifiers:
                defense = int(defense * modifiers['defense'])
            if 'speed' in modifiers:
                speed = int(speed * modifiers['speed'])
            if 'exp_reward' in modifiers:
                exp_reward = int(exp_reward * modifiers['exp_reward'])
            if 'gold_reward' in modifiers:
                gold_reward = int(gold_reward * modifiers['gold_reward'])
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
    'hard':   {'enemy_stat': 1.40, 'enemy_exp': 1.00, 'enemy_gold': 1.00, 'player_exp': 1.35, 'player_gold': 1.30},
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
    """计算普通敌人属性楼层倍率。

    怪物属性需跟上玩家攻击/防御成长, 因此前期每层线性提升 72%,
    20 层后转为较缓的线性成长, 避免无尽模式数值失控。
    """
    floor = max(1, floor)
    if floor <= 20:
        return 1.0 + 0.72 * (floor - 1)
    return 1.0 + 0.72 * 19 + (floor - 20) * 0.40


def calculate_defense_multiplier(floor):
    """计算防御独立成长倍率。

    防御在减伤公式 100/(100+防御) 中收益递减, 若与生命/攻击同倍率线性增长,
    高层会把玩家伤害压到 20%~35%, 导致战斗回合数失控。因此防御采用更缓的
    独立曲线: 20 层内每层 +0.18, 20 层后每层 +0.10。
    """
    floor = max(1, floor)
    if floor <= 20:
        return 1.0 + 0.18 * (floor - 1)
    return 1.0 + 0.18 * 19 + (floor - 20) * 0.10


def calculate_reward_multiplier(floor):
    """计算战斗经验/金币楼层倍率(温和增长, 避免升级过快)"""
    floor = max(1, floor)
    if floor <= 20:
        return 1.0 + 0.20 * (floor - 1)
    return 1.0 + 0.20 * 19 + (floor - 20) * 0.12


def calculate_boss_multiplier(floor):
    """计算BOSS属性倍率(以普通敌人倍率为基准, 保留BOSS强度系数0.6)"""
    return calculate_floor_multiplier(floor) * 0.6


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


def get_player_level_scale(player, floor, max_bonus=0.35):
    """玩家等级高于当前层预期等级时, 敌人获得适度成长(封顶 max_bonus)。

    避免高等级/刷级玩家碾压当前层怪物; 玩家等级正常或偏低时不加成。
    """
    if not player or not hasattr(player, 'level'):
        return 1.0
    expected = max(1.0, floor * 1.5)
    ratio = player.level / expected
    if ratio <= 1.2:
        return 1.0
    return 1.0 + min(max_bonus, (ratio - 1.2) * 0.25)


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
    
    # 敌人属性倍率与奖励倍率分离: 属性紧跟玩家战力成长, 奖励温和增长避免升级过快
    base_multiplier = calculate_floor_multiplier(floor)
    # 应用保底机制(仅影响敌人属性, 不影响奖励)
    floor_multiplier = apply_fallback_modifier(base_multiplier, player, consecutive_defeats)
    reward_multiplier = calculate_reward_multiplier(floor)
    # 玩家等级高于当前层预期等级时, 敌人获得适度成长
    level_scale = get_player_level_scale(player, floor)
    
    diff_mod = DIFFICULTY_MODIFIERS.get(difficulty, DIFFICULTY_MODIFIERS['normal'])
    stat_mult = diff_mod['enemy_stat'] * level_scale
    exp_mult = diff_mod['enemy_exp']
    gold_mult = diff_mod['enemy_gold']
    
    # 普通敌人基础属性设置软上限, 避免少数精英模板(如巨人/法师)在高层倍率下过于离谱
    base_hp = min(config['max_hp'], 220)
    base_atk = min(config['attack'], 40)
    base_def = min(config['defense'], 22)
    # 防御使用独立成长曲线(同时受保底机制影响), 避免高层防御减免吞噬玩家技能伤害
    defense_multiplier = apply_fallback_modifier(calculate_defense_multiplier(floor), player, consecutive_defeats)
    
    enemy = Enemy(
        name=config['name'],
        max_hp=int(base_hp * floor_multiplier * stat_mult),
        attack=int(base_atk * floor_multiplier * stat_mult),
        defense=int(base_def * defense_multiplier * stat_mult),
        speed=int(config['speed'] * floor_multiplier * diff_mod['enemy_stat']),
        exp_reward=int(config['exp_reward'] * reward_multiplier * level_scale * exp_mult),
        gold_reward=int(config['gold_reward'] * reward_multiplier * level_scale * gold_mult),
        image_name=image_name,
        floor_min=config['floor_min'],
        floor_max=config['floor_max']
    )
    enemy.level = floor
    enemy.difficulty = difficulty
    # 多数敌人拥有特殊技能(弱小的史莱姆/蝙蝠等除外)
    if config['exp_reward'] >= 80:
        enemy.special_skill = True
    return enemy

# BOSS专属敌人关键词(不作为普通小怪随机出现)
BOSS_KEYWORDS = ['king', 'lord', 'god', 'titan', 'dragon', 'diablo', 'gigas', 'behemoth', 'belfagel']


def get_random_enemy(floor=1, difficulty='normal', player=None, consecutive_defeats=0):
    """根据层数与难度随机生成敌人(仅从普通敌人中抽取, BOSS模板不出现在普通战斗中)
    
    Args:
        floor: 当前楼层
        difficulty: 难度等级
        player: 玩家对象（用于保底机制）
        consecutive_defeats: 连续失败次数
    """
    import random
    normal_enemies = [
        img_name for img_name in ENEMY_CONFIG.keys()
        if not any(keyword in img_name.lower() for keyword in BOSS_KEYWORDS)
    ]
    # 普通敌人按 floor_min 解锁, 不受 floor_max 限制(避免7-13层只剩巨人、14层后只剩BOSS)
    available_enemies = [
        img_name for img_name in normal_enemies
        if ENEMY_CONFIG[img_name]['floor_min'] <= floor
    ]
    if not available_enemies:
        available_enemies = normal_enemies or list(ENEMY_CONFIG.keys())
    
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
    
    available_bosses = [
        img_name for img_name, config in ENEMY_CONFIG.items()
        if any(keyword in img_name.lower() for keyword in BOSS_KEYWORDS) and config['floor_min'] <= floor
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
    
    # BOSS属性倍率(生命/防御)与攻击倍率(略低, 避免秒杀玩家)
    base_boss_multiplier = calculate_boss_multiplier(floor)
    # 应用保底机制(仅影响属性)
    boss_multiplier = apply_fallback_modifier(base_boss_multiplier, player, consecutive_defeats)
    boss_attack_multiplier = boss_multiplier * (0.5 / 0.6)
    reward_multiplier = calculate_reward_multiplier(floor)
    # 玩家等级高于当前层预期等级时, BOSS也获得适度成长
    level_scale = get_player_level_scale(player, floor, max_bonus=0.30)
    
    diff_mod = DIFFICULTY_MODIFIERS.get(difficulty, DIFFICULTY_MODIFIERS['normal'])
    stat_mult = diff_mod['enemy_stat'] * level_scale
    exp_mult = diff_mod['enemy_exp']
    gold_mult = diff_mod['enemy_gold']
    
    # 部分BOSS配置偏弱/偏强, 通过基准下限与软上限统一BOSS强度区间
    # 攻击基准区间适度下调(54~72 → 44~58), 与玩家技能/装备成长匹配, 避免BOSS战回合数过长
    base_hp = min(max(config.get('max_hp', 50), 330), 500)
    base_atk = min(max(config.get('attack', 10), 44), 58)
    base_def = min(max(config.get('defense', 5), 30), 36)
    # BOSS防御同样走独立曲线(在普通防御曲线基础上 ×1.15), 不再与生命同倍率膨胀
    boss_defense_multiplier = apply_fallback_modifier(calculate_defense_multiplier(floor), player, consecutive_defeats) * 1.15
    
    boss = Enemy(
        name=f"BOSS - {config.get('name', image_name)}",
        max_hp=int(base_hp * boss_multiplier * stat_mult),
        attack=int(base_atk * boss_attack_multiplier * stat_mult),
        defense=int(base_def * boss_defense_multiplier * stat_mult),
        speed=int(config.get('speed', 5) * boss_multiplier * 0.8 * diff_mod['enemy_stat']),
        exp_reward=int(config.get('exp_reward', 50) * reward_multiplier * 3 * level_scale * exp_mult),
        gold_reward=int(config.get('gold_reward', 20) * reward_multiplier * 3 * level_scale * gold_mult),
        image_name=image_name,
        floor_min=config.get('floor_min', 1),
        floor_max=config.get('floor_max', 20),
        is_boss=True
    )
    boss.level = floor
    boss.difficulty = difficulty
    boss.special_skill = True
    
    return boss