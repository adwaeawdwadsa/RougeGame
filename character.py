# character.py
import random
import relics
from utils import random_range, clamp
from data import CLASSES, ENEMY_NAME_MAP, get_advanced_class_info
from data.classes import ALLY_TARGET_SKILL_TYPES
from data.enemies import TYPE_KEYWORDS, PREFIX_MAP

# 敌人可拥有的元素类型与每元素攻击附伤比例(占敌人本次攻击伤害的比例)
ENEMY_ELEMENTS = ('fire', 'ice', 'lightning', 'poison', 'shadow')
ENEMY_ELEMENT_ATTACK_RATIO = 0.15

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
        self.element_resist = {'fire': 0, 'ice': 0, 'lightning': 0, 'poison': 0, 'shadow': 0}

    def get_element_resist(self, element=None):
        """基础元素抗性百分比（0-80）；Player 会覆盖此方法叠加天赋抗性。"""
        resists = getattr(self, 'element_resist', None) or {}
        if element:
            return max(0, min(80, resists.get(element, 0)))
        return max(0, min(80, max(resists.values()) if resists else 0))

    def add_status(self, status_type, value, duration, name=''):
        """添加状态效果"""
        # 韧性：概率抵抗负面状态
        negative_types = ('poison', 'stun', 'atk_down', 'def_down')
        if status_type in negative_types and hasattr(self, 'get_talent_stat'):
            resist = self.get_talent_stat('status_resist', 0) / 100.0
            if resist > 0 and random.random() < min(0.6, resist):
                return
        # 同类型状态取较强者，避免弱毒/弱减益覆盖强状态
        existing = next((b for b in self.buffs if b['type'] == status_type), None)
        if existing is not None:
            if existing['value'] > value:
                existing['duration'] = max(existing['duration'], duration)
                return
            self.buffs.remove(existing)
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

    def remove_status(self, status_type):
        """移除指定类型状态, 返回移除数量"""
        before = len(self.buffs)
        self.buffs = [b for b in self.buffs if b['type'] != status_type]
        if status_type == 'stun':
            self.stunned = self.has_status('stun')
        return before - len(self.buffs)

    def _trigger_counter(self, attacker):
        """防御反击: 消耗反击姿态, 对攻击者造成基于自身攻击力的反击伤害。"""
        pct = self.get_status_value('counter', 0)
        self.remove_status('counter')
        if pct <= 0 or attacker is None or not attacker.is_alive:
            return 0
        counter_dmg = max(1, int(self.get_attack_power(with_variance=False) * pct / 100.0))
        self._countering = True
        self._reflecting = True
        try:
            dealt = attacker.take_damage(counter_dmg, attacker=self)
        finally:
            self._countering = False
            self._reflecting = False
        self._last_counter_damage = dealt
        return dealt

    def tick_statuses(self, log=None, skip_poison=False):
        """回合结束时处理状态效果，返回日志列表

        skip_poison: 跳过中毒伤害结算(敌人毒发已提前到其行动前处理, 避免重复扣血)
        """
        logs = []
        # 中毒伤害
        for b in self.buffs:
            if b['type'] == 'poison' and not skip_poison:
                dmg = b['value']
                if hasattr(self, 'get_talent_stat'):
                    pct = relics.get_relic_mod(self, 'poison_taken_pct')
                    if pct:
                        dmg = max(1, int(dmg * max(0.1, 1 + pct / 100.0)))
                self.hp = max(0, self.hp - dmg)
                logs.append(f"{self.name} 受到 {dmg} 点中毒伤害")
                try:
                    get_gs = getattr(self, '_get_game_state', None)
                    gs = get_gs() if callable(get_gs) else None
                    if gs is not None and getattr(gs, 'battle_active', False):
                        if isinstance(self, Player):
                            gs.record_battle_damage_taken(dmg)
                        else:
                            gs.record_battle_damage_dealt(dmg)
                except Exception:
                    pass
                if self.hp <= 0:
                    self.is_alive = False
        # 护盾不随回合衰减，由 take_damage 消耗
        # 天赋：回合回复（仅Player有 get_talent_stat）
        if hasattr(self, 'get_talent_stat') and self.is_alive:
            hp_regen = self.get_talent_stat('hp_regen', 0)
            hp_regen_pct = self.get_talent_stat('hp_regen_pct', 0)
            if hp_regen_pct > 0 and self.max_hp > 0:
                hp_regen += max(1, int(self.max_hp * hp_regen_pct / 100.0))
            if hp_regen > 0 and self.hp < self.max_hp:
                healed = self.heal(hp_regen)
                if healed > 0:
                    logs.append(f"{self.name} 生命回复 +{healed} HP")
            mp_regen = self.get_talent_stat('mp_regen', 0)
            mp_regen_pct = self.get_talent_stat('mp_regen_pct', 0)
            if mp_regen_pct > 0 and self.max_mp > 0:
                mp_regen += max(1, int(self.max_mp * mp_regen_pct / 100.0))
            if mp_regen > 0 and self.mp < self.max_mp:
                before_mp = self.mp
                self.restore_mp(mp_regen)
                gained_mp = self.mp - before_mp
                if gained_mp > 0:
                    logs.append(f"{self.name} 魔力回复 +{gained_mp} MP")
            # 神品装备被动：头盔【神启】回蓝、项链【神恩】低血回复
            if hasattr(self, 'get_divine_effect'):
                mp_pct = self.get_divine_effect('mp_regen_pct', 0)
                if mp_pct > 0 and self.mp < self.max_mp:
                    restored = max(1, int(self.max_mp * mp_pct / 100.0))
                    before_mp = self.mp
                    self.restore_mp(restored)
                    gained_mp = self.mp - before_mp
                    if gained_mp > 0:
                        logs.append(f"{self.name} 神启回复 +{gained_mp} MP")
                low_pct = self.get_divine_effect('low_hp_regen_pct', 0)
                if low_pct > 0 and self.hp < self.max_hp * 0.5:
                    healed = self.heal(max(1, int(self.max_hp * low_pct / 100.0)))
                    if healed > 0:
                        logs.append(f"{self.name} 神恩回复 +{healed} HP")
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

    def get_dodge_rate(self):
        """闪避概率(0~0.5)；Player 会覆盖此方法叠加天赋/装备闪避。"""
        return 0.0

    def _relic_outgoing_mult(self, target=None, game_state=None, is_skill=False, is_physical=False):
        """局内遗物/契约对本次输出的综合乘区(百分比类遗物汇总)。"""
        if not hasattr(self, 'get_talent_stat'):
            return 1.0
        mods = relics.get_relic_mod(self, 'dmg_dealt_pct')
        mods += relics.get_relic_mod(self, 'skill_dmg_pct' if is_skill else 'basic_dmg_pct')
        if is_physical:
            mods += relics.get_relic_mod(self, 'physical_dmg_pct')
        if target is not None:
            if getattr(target, 'is_boss', False):
                mods += relics.get_relic_mod(self, 'boss_dmg_pct')
            elif getattr(target, 'is_elite', False) or str(getattr(target, 'name', '')).startswith('精英·'):
                mods += relics.get_relic_mod(self, 'elite_dmg_pct')
            else:
                mods += relics.get_relic_mod(self, 'normal_dmg_pct')
        rid = 'main'
        if game_state is None:
            try:
                game_state = self._get_game_state()
            except Exception:
                game_state = None
        if game_state is not None:
            try:
                rid = game_state._get_active_region_id()
            except Exception:
                rid = 'main'
        mods += relics.get_relic_mod(self, 'region_dmg_pct' if rid != 'main' else 'tower_dmg_pct')
        return max(0.1, 1.0 + mods / 100.0)

    def get_speed_damage_reduction(self):
        """速度身法减伤(0~0.15)；仅 Player 覆盖生效。"""
        return 0.0

    def take_damage(self, damage, attacker=None, is_elemental=False):
        """受到伤害（含护盾、防御、天赋减免、荆棘反伤、闪避、破甲）

        is_elemental: 元素伤害不触发荆棘反伤（避免多元素攻击被多次反伤）
        """
        # 已死亡目标不再结算伤害，避免溢伤/鞭尸影响吸血与连击统计
        if not self.is_alive:
            return 0
        # 闪避判定（仅对攻击者发起的直接伤害，元素跳伤不闪避）
        if attacker and not is_elemental:
            dodge = self.get_dodge_rate()
            if dodge > 0 and random.random() < dodge:
                self._last_dodged = True
                if hasattr(self, '_on_divine_dodge'):
                    self._on_divine_dodge()
                return 0
            self._last_dodged = False
        # 防御反击姿态: 被直接攻击命中(未闪避)时消耗姿态并反击攻击者
        if (attacker and not is_elemental and self.has_status('counter')
                and not getattr(self, '_countering', False)):
            self._trigger_counter(attacker)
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
        # 速度身法减伤(仅Player有非零值)
        speed_dr = self.get_speed_damage_reduction()
        if speed_dr > 0:
            actual_damage = max(1, int(actual_damage * (1.0 - speed_dr)))
        # 防御姿态【守护】: 下一次受到的直接伤害降低(受击后消耗)
        if self.has_status('guard'):
            guard_pct = min(80, max(0, self.get_status_value('guard', 0)))
            if guard_pct > 0:
                actual_damage = max(1, int(actual_damage * (1.0 - guard_pct / 100.0)))
            self.remove_status('guard')
        # 天赋：伤害减免（仅Player有此方法），上限80%，防止>100%时受击反而回血
        # 经过护盾/闪避判定后的直接攻击至少造成1点伤害, 避免高防御叠加高减伤时出现0伤害
        if hasattr(self, 'get_talent_stat'):
            dmg_reduce = self.get_talent_rate('dmg_reduction')
            # 天赋【背水一战】: 生命低于50%时额外减伤(与伤害减免叠加, 总减伤上限95%)
            if self.hp < self.max_hp * 0.5:
                low_dr = max(0, min(50, self.get_talent_stat('low_hp_dr', 0))) / 100.0
                dmg_reduce = min(0.95, dmg_reduce + low_dr)
            actual_damage = max(1, int(actual_damage * (1.0 - dmg_reduce)))
            # 局内遗物/契约：受到伤害与受到元素伤害修正
            taken_mod = relics.get_relic_mod(self, 'dmg_taken_pct')
            if is_elemental:
                taken_mod += relics.get_relic_mod(self, 'elemental_taken_pct')
            if taken_mod:
                actual_damage = max(1, int(actual_damage * max(0.1, 1.0 + taken_mod / 100.0)))
            # 荆棘反伤（元素伤害不触发；_reflecting 标志阻断递归链）
            # damage_reflect(装备词条"反伤")与 thorns 同源,合并后按上限75%钳制
            thorns = min(0.75, max(0.0,
                (self.get_talent_stat('thorns', 0)
                 + self.get_talent_stat('damage_reflect', 0)
                 + relics.get_relic_mod(self, 'thorns_pct')) / 100.0))
            if (thorns > 0 and attacker and attacker.is_alive
                    and not is_elemental
                    and not getattr(self, '_reflecting', False)
                    and not getattr(attacker, '_reflecting', False)):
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
        hp_before = self.hp
        self.hp -= actual_damage
        if self.hp <= 0:
            self.hp = 0
            self.is_alive = False
            # 神品护腿【不朽意志】：每场战斗首次致命伤害免死
            if hasattr(self, '_try_divine_cheat_death'):
                self._try_divine_cheat_death()
            # 遗物【不朽契约】：每场战斗首次致命伤害免死
            if not self.is_alive and hasattr(self, 'get_talent_stat') and relics.has_relic_flag(self, 'cheat_death'):
                used = getattr(self, '_relic_battle_used', None)
                if not isinstance(used, dict):
                    used = {}
                    self._relic_battle_used = used
                if not used.get('cheat_death'):
                    used['cheat_death'] = True
                    self.hp = 1
                    self.is_alive = True
                    try:
                        gs = self._get_game_state()
                        if gs:
                            gs.add_log(f"✦ 遗物【不朽契约】触发！{self.name} 免疫致命伤害并保留 1 点生命",
                                       (255, 210, 120))
                    except Exception:
                        pass
        # 返回实际扣除的生命值(不含溢伤)
        dealt = min(actual_damage, hp_before)
        # 战斗统计: 区分玩家承伤 / 玩家对敌输出(仅战斗进行中且存在有效攻击者时计入)
        try:
            get_gs = getattr(self, '_get_game_state', None)
            gs = get_gs() if callable(get_gs) else None
            if gs is not None and getattr(gs, 'battle_active', False):
                if isinstance(self, Player):
                    if attacker is not None and not isinstance(attacker, Player):
                        gs.record_battle_damage_taken(dealt)
                elif attacker is not None and isinstance(attacker, Player):
                    gs.record_battle_damage_dealt(dealt)
        except Exception:
            pass
        return dealt
    
    def heal(self, amount):
        """治疗，返回实际治疗量"""
        if amount <= 0:
            return 0
        if hasattr(self, 'get_talent_stat'):
            pct = relics.get_relic_mod(self, 'heal_pct')
            if pct:
                amount = max(1, int(amount * max(0.0, 1.0 + pct / 100.0)))
        before = self.hp
        self.hp = min(self.max_hp, self.hp + amount)
        healed = self.hp - before
        if healed > 0 and isinstance(self, Player):
            try:
                get_gs = getattr(self, '_get_game_state', None)
                gs = get_gs() if callable(get_gs) else None
                if gs is not None and getattr(gs, 'battle_active', False):
                    gs.record_battle_heal(healed)
            except Exception:
                pass
        return healed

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
        if hasattr(self, 'get_talent_stat'):
            atk_mod = relics.get_relic_mod(self, 'attack_pct')
            if atk_mod:
                base = int(base * max(0.1, 1.0 + atk_mod / 100.0))
        return max(1, base)

    def get_attack_power_range(self):
        """返回含随机浮动的攻击力区间 (min, max)，供伤害预估稳定显示"""
        def _apply_buffs(v):
            if self.has_status('atk_up'):
                v = int(v * (1 + self.get_status_value('atk_up') / 100.0))
            if self.has_status('atk_down'):
                v = int(v * (1 - self.get_status_value('atk_down') / 100.0))
            if hasattr(self, 'get_talent_stat'):
                atk_mod = relics.get_relic_mod(self, 'attack_pct')
                if atk_mod:
                    v = int(v * max(0.1, 1.0 + atk_mod / 100.0))
            return max(1, v)
        return _apply_buffs(self.attack - 2), _apply_buffs(self.attack + 3)
    
    def get_defense(self):
        """获取防御力（含buff计算）"""
        base = self.defense
        if self.has_status('def_up'):
            base = int(base * (1 + self.get_status_value('def_up') / 100.0))
        if self.has_status('def_down'):
            base = int(base * (1 - self.get_status_value('def_down') / 100.0))
        if hasattr(self, 'get_talent_stat'):
            def_mod = relics.get_relic_mod(self, 'defense_pct')
            if def_mod:
                base = int(base * max(0.1, 1.0 + def_mod / 100.0))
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
            from events import EventType
            self._get_event_bus().trigger_event(EventType.LEVEL_UP, {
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
SKILL_LEVEL_MULT = {1: 1.00, 2: 1.20, 3: 1.45, 4: 1.75, 5: 2.10, 6: 2.50, 7: 2.95}

# 治疗/护盾技能除固定值外按最大生命比例成长, 避免高层数值失效
HEAL_MAX_HP_PCT = 0.08
SHIELD_MAX_HP_PCT = 0.06
# 中毒伤害额外按攻击力比例成长, 避免高层固定毒伤过低
POISON_ATTACK_SCALE = 0.20
# 速度换算身法减伤: 每点速度 0.1%, 上限 15%(仅玩家生效, 避免高层敌人速度膨胀)
SPEED_DR_PER_POINT = 0.001
SPEED_DR_CAP = 0.15

class Player(Character):
    """玩家类"""
    def __init__(self, name="勇者", char_class='warrior'):
        class_data = CLASSES.get(char_class, CLASSES['warrior'])
        stats = class_data['stats']
        super().__init__(name, max_hp=stats['max_hp'], max_mp=stats['max_mp'], 
                        attack=stats['attack'], defense=stats['defense'], speed=stats['speed'])
        self.gold = 0
        self.inventory = []
        # 村庄仓库: 可存入/取出物品(随存档保存)
        self.storage = []
        # 装备/符文预设(2 套快捷配置, 随存档保存)
        self.equipment_presets = [None, None]
        self.rune_presets = [None, None]
        self.loadout_presets = [None, None]
        # 符文系统: 符文背包、已装备符文槽、符文经验(分解获得, 用于强化符文)与符文碎片(分解获得, 用于合成符文)
        self.runes = []
        self.equipped_runes = []
        self.rune_exp = 0
        self.rune_shards = 0
        self.skills = class_data['skills']
        self.selected_skill_index = 0
        self.char_class = char_class
        # 职业进阶: 达成等级与楼层条件后可进阶为高阶职业
        self.class_advanced = False
        # NPC 星轨占卜祝福: {'id','name','desc','battles_left','bonuses'}
        self.npc_blessing = None
        self.npc_sidequests = {}
        self.npc_perks = {}
        self.service_buffs = {}
        # 所属对局与事件总线（由 GameState._bind_player 注入，解除全局单例依赖）
        self.game_state = None
        self.event_bus = None
        # 职业被动(如刺客的高暴击/高闪避), 走 _class_ 修饰符由 get_talent_stat 汇总
        for stat_name, value in class_data.get('passive', {}).items():
            setattr(self, f'_class_{stat_name}', value)
        from items import DEFAULT_EQUIPPED_SLOTS
        self.equipped_items = dict(DEFAULT_EQUIPPED_SLOTS)
        # 技能升级系统
        self.skill_levels = [1] * len(self.skills)  # 每个技能的等级
        self.skill_points = 0  # 可用技能点
        # 技能觉醒: 技能满5级后可选择一次觉醒分支('power'威力/'swift'迅捷)
        self.skill_awakenings = [None] * len(self.skills)
        # 技能冷却(战斗中生效): 每个技能剩余冷却回合数, 跨战斗保留
        self.skill_cooldowns = [0] * len(self.skills)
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
        # 地区声望与地区首领击败记录(随存档保存)
        self.region_reputation = {}
        self.region_rep_total = {}
        self.region_boss_defeated = {}
        # 局内遗物/深渊契约(仅当前这一局生效, 随存档保存, 新开局清空)
        self.relics = []
        self._relic_battle_used = {}

    # ===== 上下文访问（多实例/服务端兼容） =====

    def _get_event_bus(self):
        bus = getattr(self, 'event_bus', None)
        if bus is not None:
            return bus
        from events import EventSystem
        return EventSystem.get()

    def _get_game_state(self):
        gs = getattr(self, 'game_state', None)
        if gs is not None:
            return gs
        from game_state import GameState
        return GameState.get_instance()

    # ===== NPC 星辉祝福 =====

    def apply_npc_blessing(self, blessing):
        """应用星轨占卜祝福，持续固定场次战斗。"""
        if not isinstance(blessing, dict):
            return False
        from npc_system import DIVINATION_BATTLES
        self.npc_blessing = {
            'id': blessing.get('id', ''),
            'name': blessing.get('name', '星辉'),
            'desc': blessing.get('desc', ''),
            'battles_left': int(DIVINATION_BATTLES),
            'bonuses': {str(k): int(v) for k, v in (blessing.get('bonuses') or {}).items()},
        }
        self._sync_npc_blessing_modifiers()
        return True

    def _sync_npc_blessing_modifiers(self):
        """重建 _blessing_ 百分比通道，确保祝福生效/过期时对称增减。"""
        from npc_system import STAR_BLESSINGS
        all_stats = set()
        for blessing in STAR_BLESSINGS:
            all_stats.update((blessing.get('bonuses') or {}).keys())
        for stat in all_stats:
            setattr(self, f'_blessing_{stat}', 0)
        current = getattr(self, 'npc_blessing', None)
        if isinstance(current, dict):
            for stat, value in (current.get('bonuses') or {}).items():
                key = f'_blessing_{stat}'
                setattr(self, key, (getattr(self, key, 0) or 0) + int(value))

    def tick_npc_blessing(self):
        """战斗胜利后消耗 1 场祝福；到期自动清除。返回提示文本或 None。"""
        current = getattr(self, 'npc_blessing', None)
        if not isinstance(current, dict):
            return None
        left = int(current.get('battles_left', 0) or 0) - 1
        name = current.get('name', '星辉')
        if left <= 0:
            self.npc_blessing = None
            self._sync_npc_blessing_modifiers()
            return f"{name}已消散"
        current['battles_left'] = left
        self._sync_npc_blessing_modifiers()
        return f"{name}剩余 {left} 场战斗"

    # ===== 村庄服务增益（炼金涂油/药剂、酒馆佣兵/情报）=====

    def _sync_service_buff_modifiers(self):
        """重建 _service_ 百分比通道，确保服务增益生效/过期时对称增减。"""
        from village_npcs import SERVICE_BUFF_DEFS
        all_stats = set()
        for defn in SERVICE_BUFF_DEFS.values():
            all_stats.update((defn.get('bonuses') or {}).keys())
        for stat in all_stats:
            setattr(self, f'_service_{stat}', 0)
        buffs = getattr(self, 'service_buffs', None)
        if isinstance(buffs, dict):
            for buff in buffs.values():
                if not isinstance(buff, dict):
                    continue
                for stat, value in (buff.get('bonuses') or {}).items():
                    key = f'_service_{stat}'
                    setattr(self, key, (getattr(self, key, 0) or 0) + int(value))

    def tick_service_buffs(self):
        """战斗胜利后消耗服务增益场次，返回提示文本列表。"""
        from village_npcs import tick_service_buffs
        return tick_service_buffs(self)

    # ===== 职业进阶 =====

    def get_class_advancement_info(self):
        """返回当前基础职业对应的高阶职业配置。"""
        return get_advanced_class_info(getattr(self, 'char_class', ''))

    def get_class_display_name(self):
        """返回当前职业显示名：已进阶时显示高阶职业名。"""
        if getattr(self, 'class_advanced', False):
            info = self.get_class_advancement_info()
            if info:
                return info.get('name', self.char_class)
        return CLASSES.get(getattr(self, 'char_class', ''), {}).get('name', getattr(self, 'char_class', ''))

    def _apply_advanced_passive(self):
        """把高阶职业的被动加成叠加到 _class_ 修饰符通道（不重复加五维属性）。"""
        info = self.get_class_advancement_info()
        if not info:
            return
        for stat_name, value in (info.get('passive_bonus') or {}).items():
            key = f'_class_{stat_name}'
            setattr(self, key, (getattr(self, key, 0) or 0) + value)

    def get_class_advancement_status(self, game_state=None):
        """返回职业进阶条件与当前进度，供界面和操作逻辑共用。"""
        from data.classes import CLASS_ADVANCEMENT_MIN_LEVEL, CLASS_ADVANCEMENT_MIN_FLOOR
        info = self.get_class_advancement_info()
        advanced = bool(getattr(self, 'class_advanced', False))
        base_name = CLASSES.get(getattr(self, 'char_class', ''), {}).get('name', getattr(self, 'char_class', ''))
        if not info:
            return {
                'available': False, 'advanced': advanced, 'can_advance': False,
                'info': None, 'base_name': base_name, 'advanced_name': '',
                'current_level': int(getattr(self, 'level', 1) or 1),
                'required_level': 0, 'current_floor': 1, 'required_floor': 0,
                'level_ok': False, 'floor_ok': False, 'missing': ['该职业暂未开放进阶'],
            }
        req = info.get('requirements') or {}
        required_level = int(req.get('level', CLASS_ADVANCEMENT_MIN_LEVEL) or CLASS_ADVANCEMENT_MIN_LEVEL)
        required_floor = int(req.get('floor', CLASS_ADVANCEMENT_MIN_FLOOR) or CLASS_ADVANCEMENT_MIN_FLOOR)
        current_level = int(getattr(self, 'level', 1) or 1)
        current_floor = int(getattr(game_state, 'dungeon_floor', 1) or 1) if game_state is not None else 1
        level_ok = current_level >= required_level
        floor_ok = current_floor >= required_floor
        missing = []
        if not advanced:
            if not level_ok:
                missing.append(f"角色等级达到 Lv.{required_level}")
            if not floor_ok:
                missing.append(f"抵达第 {required_floor} 层")
        return {
            'available': True,
            'advanced': advanced,
            'can_advance': (not advanced) and level_ok and floor_ok,
            'info': info,
            'base_name': base_name,
            'advanced_name': info.get('name', ''),
            'current_level': current_level,
            'required_level': required_level,
            'current_floor': current_floor,
            'required_floor': required_floor,
            'level_ok': level_ok,
            'floor_ok': floor_ok,
            'missing': missing,
        }

    def advance_class(self, game_state=None):
        """执行职业进阶：应用五维加成、强化被动并发放技能点/天赋点奖励。"""
        status = self.get_class_advancement_status(game_state)
        if status['advanced']:
            return False, "已经完成职业进阶"
        if not status['available']:
            return False, "该职业暂未开放进阶"
        if not status['can_advance']:
            return False, "尚未满足进阶条件：" + "、".join(status['missing'])
        info = status['info']
        self.class_advanced = True
        self._apply_advanced_passive()
        from items import _apply_flat_stat
        for stat_name, value in (info.get('stat_bonus') or {}).items():
            _apply_flat_stat(self, stat_name, int(value or 0))
        # 进阶后恢复全部 HP/MP
        self.hp = self.max_hp
        self.mp = self.max_mp
        reward = info.get('reward') or {}
        sp = int(reward.get('skill_points', 0) or 0)
        tp = int(reward.get('talent_points', 0) or 0)
        if sp > 0:
            self.skill_points = int(getattr(self, 'skill_points', 0) or 0) + sp
        if tp > 0:
            self.talent_points = int(getattr(self, 'talent_points', 0) or 0) + tp
        try:
            from events import EventType
            self._get_event_bus().trigger_event(EventType.CLASS_ADVANCED, {
                'base_class': self.char_class,
                'base_name': status['base_name'],
                'advanced_name': status['advanced_name'],
                'level': self.level,
            }, self)
        except Exception:
            pass
        reward_parts = []
        if sp > 0:
            reward_parts.append(f"技能点 +{sp}")
        if tp > 0:
            reward_parts.append(f"天赋点 +{tp}")
        reward_parts.append(f"技能上限提升至 {self.get_skill_max_level()} 级")
        reward_text = f"，获得 {'、'.join(reward_parts)}" if reward_parts else ""
        return True, f"职业进阶成功：{status['base_name']} → {status['advanced_name']}{reward_text}"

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

    def get_skill_max_level(self):
        """技能等级上限：基础职业 5 级，职业进阶后提升至 7 级。"""
        from data.classes import BASE_SKILL_LEVEL_CAP, ADVANCED_SKILL_LEVEL_CAP
        if getattr(self, 'class_advanced', False):
            return ADVANCED_SKILL_LEVEL_CAP
        return BASE_SKILL_LEVEL_CAP

    def _apply_advanced_growth(self):
        """职业进阶后的每级成长加成（在升级时生效）。"""
        info = self.get_class_advancement_info()
        if not info:
            return
        growth = info.get('growth_bonus') or {}
        if not growth:
            return
        from items import _apply_flat_stat
        for stat_name, value in growth.items():
            _apply_flat_stat(self, stat_name, int(value or 0))

    def level_up(self):
        """升级并检查是否有新技能解锁"""
        super().level_up()
        if getattr(self, 'class_advanced', False):
            self._apply_advanced_growth()
            self.hp = self.max_hp
            self.mp = self.max_mp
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
        if self.skill_levels[skill_index] >= self.get_skill_max_level():
            if not getattr(self, 'class_advanced', False):
                return False, "技能已满级（职业进阶后可继续突破）"
            return False, "技能已满级"
        self.skill_levels[skill_index] += 1
        self.skill_points -= 1
        # 发送技能升级事件
        try:
            from events import EventType
            skill = self.skills[skill_index]
            self._get_event_bus().trigger_event(EventType.SKILL_UPGRADED, {
                'skill_index': skill_index,
                'skill_name': skill.get('name'),
                'new_level': self.skill_levels[skill_index],
            }, self)
        except Exception:
            pass
        return True, f"{self.skills[skill_index]['name']} 升级到 {self.skill_levels[skill_index]} 级"

    # ===== 技能觉醒 / 洗点 =====

    def _ensure_skill_awakenings(self):
        if not hasattr(self, 'skill_awakenings') or len(self.skill_awakenings) != len(self.skills):
            old = getattr(self, 'skill_awakenings', None) or []
            fixed = [None] * len(self.skills)
            for i in range(min(len(old), len(fixed))):
                fixed[i] = old[i]
            self.skill_awakenings = fixed

    def get_skill_awakening(self, skill_index):
        """返回技能觉醒分支: 'power'/'swift'/None"""
        self._ensure_skill_awakenings()
        if 0 <= skill_index < len(self.skill_awakenings):
            return self.skill_awakenings[skill_index]
        return None

    def awaken_skill(self, skill_index, choice):
        """技能满5级后选择一次觉醒分支(免费, 不可更改除非洗点)。"""
        if not (0 <= skill_index < len(self.skills)):
            return False, "技能不存在"
        if not self.is_skill_unlocked(skill_index):
            required = self.get_skill_unlock_level(skill_index)
            return False, f"{self.skills[skill_index]['name']}尚未解锁（需要等级 {required}）"
        if self.skill_levels[skill_index] < 5:
            return False, "技能达到5级后才能觉醒"
        if self.get_skill_awakening(skill_index) is not None:
            return False, "该技能已觉醒，洗点后可重新选择"
        if choice not in ('power', 'swift'):
            return False, "未知的觉醒分支"
        self._ensure_skill_awakenings()
        self.skill_awakenings[skill_index] = choice
        label = '威力觉醒' if choice == 'power' else '迅捷觉醒'
        return True, f"{self.skills[skill_index]['name']} 完成{label}"

    def reset_skills(self):
        """重置所有技能等级与觉醒，返还全部已投入技能点。返回 (成功, 消息, 返还点数)"""
        self._ensure_skill_awakenings()
        refunded = 0
        for idx, lvl in enumerate(self.skill_levels):
            if lvl > 1:
                refunded += lvl - 1
        if refunded <= 0 and not any(self.skill_awakenings):
            return False, "尚未学习任何技能等级", 0
        self.skill_levels = [1] * len(self.skills)
        self.skill_awakenings = [None] * len(self.skills)
        self.skill_points += refunded
        return True, f"已重置技能，返还 {refunded} 技能点", refunded

    def get_skill_multiplier(self, skill_index):
        """根据技能等级返回效果倍率(非线性曲线)"""
        lvl = self.skill_levels[skill_index] if skill_index < len(self.skill_levels) else 1
        base_mult = SKILL_LEVEL_MULT.get(lvl, 1.0)
        # 天赋：技能强化
        skill_bonus = self.get_talent_stat('skill_power_mult', 0) / 100.0
        mult = base_mult * (1.0 + skill_bonus)
        # 觉醒：威力觉醒额外 +25% 技能倍率
        if self.get_skill_awakening(skill_index) == 'power':
            mult *= 1.25
        return mult

    def get_skill_cost(self, skill_index):
        """获取当前等级下的技能MP消耗(每级+10%)"""
        base = self.skills[skill_index].get('cost', 0) if skill_index < len(self.skills) else 0
        if base == 0:
            return 0
        lvl = self.skill_levels[skill_index] if skill_index < len(self.skill_levels) else 1
        cost = int(base * (1.0 + (lvl - 1) * 0.10))
        # 觉醒：迅捷觉醒 MP消耗 -20%
        if self.get_skill_awakening(skill_index) == 'swift':
            cost = int(cost * 0.8)
        mp_mod = relics.get_relic_mod(self, 'mp_cost_pct')
        if mp_mod:
            cost = max(1, int(cost * max(0.1, 1.0 + mp_mod / 100.0)))
        return cost

    # ===== 技能冷却 =====

    def _ensure_skill_cooldowns(self):
        if not hasattr(self, 'skill_cooldowns') or len(self.skill_cooldowns) != len(self.skills):
            self.skill_cooldowns = [0] * len(self.skills)

    def reset_skill_cooldowns(self):
        """战斗开始/结束时重置所有技能冷却。"""
        self.skill_cooldowns = [0] * len(self.skills)

    def get_skill_cooldown_reduction(self):
        """冷却缩减百分比(急速词条等来源), 钳制在 0~80%。"""
        try:
            red = float(self.get_talent_stat('cooldown_reduction', 0) or 0)
        except (TypeError, ValueError):
            red = 0.0
        return max(0.0, min(80.0, red))

    def get_skill_base_cooldown(self, skill_index):
        """技能基础冷却回合数。

        无消耗技能(普攻)0 冷却; 其余按 MP 消耗分档 2~5 回合, 连击终结技额外 +2。
        技能数据可通过 'cooldown' 字段显式覆盖。
        """
        if not (0 <= skill_index < len(self.skills)):
            return 0
        skill = self.skills[skill_index]
        if 'cooldown' in skill:
            return max(0, int(skill.get('cooldown', 0) or 0))
        cost = skill.get('cost', 0) or 0
        if cost <= 0:
            return 0
        if cost <= 10:
            base = 2
        elif cost <= 18:
            base = 3
        elif cost <= 26:
            base = 4
        else:
            base = 5
        if skill.get('combo_finisher'):
            base += 2
        return base

    def get_skill_cooldown(self, skill_index):
        """应用冷却缩减后的实际冷却回合数。

        只要拥有冷却缩减(>0), 至少减少 1 回合; 高冷却技能(终结技)可随缩减数值进一步减少。
        """
        base = self.get_skill_base_cooldown(skill_index)
        if base <= 0:
            return 0
        # 觉醒：迅捷觉醒基础冷却 -1 回合
        if self.get_skill_awakening(skill_index) == 'swift':
            base = max(0, base - 1)
            if base <= 0:
                return 0
        red = self.get_skill_cooldown_reduction()
        if red <= 0:
            return base
        return max(0, int(base * (1.0 - red / 100.0) + 1e-9))

    def get_skill_cooldown_remaining(self, skill_index):
        self._ensure_skill_cooldowns()
        if 0 <= skill_index < len(self.skill_cooldowns):
            return int(self.skill_cooldowns[skill_index])
        return 0

    def is_skill_on_cooldown(self, skill_index):
        return self.get_skill_cooldown_remaining(skill_index) > 0

    def start_skill_cooldown(self, skill_index):
        """技能使用成功后进入冷却。"""
        self._ensure_skill_cooldowns()
        if 0 <= skill_index < len(self.skill_cooldowns):
            self.skill_cooldowns[skill_index] = self.get_skill_cooldown(skill_index)

    def tick_skill_cooldowns(self):
        """玩家回合结束时所有技能冷却 -1。"""
        self._ensure_skill_cooldowns()
        for i, remaining in enumerate(self.skill_cooldowns):
            if remaining > 0:
                self.skill_cooldowns[i] = remaining - 1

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
            from events import EventType
            self._get_event_bus().trigger_event(EventType.TALENT_LEARNED, {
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
        # 合并已装备符文的百分比/特殊属性
        total += getattr(self, f'_rune_{stat_name}', 0) or 0
        # 合并符文共鸣套装加成
        total += getattr(self, f'_rune_set_{stat_name}', 0) or 0
        # 合并 NPC 星辉祝福临时加成
        total += getattr(self, f'_blessing_{stat_name}', 0) or 0
        # 合并村庄服务增益（炼金涂油/药剂、酒馆佣兵/情报）临时加成
        total += getattr(self, f'_service_{stat_name}', 0) or 0
        # 合并地区赐福永久加成(刷地区提升声望与征服首领获得)
        total += getattr(self, f'_region_{stat_name}', 0) or 0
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

    # ===== 神品装备专属被动 =====

    def get_equipped_divine_effects(self):
        """汇总已装备神品装备的触发型被动效果（同名效果叠加）。"""
        effects = {}
        equipped = getattr(self, 'equipped_items', None) or {}
        for item in equipped.values():
            if not isinstance(item, dict) or item.get('rarity') != 'divine':
                continue
            from items import ensure_divine_passive
            ensure_divine_passive(item)
            for key, value in ((item.get('divine_passive') or {}).get('effects') or {}).items():
                if isinstance(value, (int, float)):
                    effects[key] = effects.get(key, 0) + value
        return effects

    def get_divine_effect(self, key, default=0):
        """读取某项神品被动的触发效果数值。"""
        return self.get_equipped_divine_effects().get(key, default)

    def _apply_divine_crit_effects(self, damage, is_crit):
        """神品武器【神罚】与神品戒指【元素共鸣】：暴击时追加伤害并回复生命。"""
        if not is_crit or damage <= 0:
            return damage
        effects = self.get_equipped_divine_effects()
        bonus = 0
        crit_bonus = effects.get('crit_bonus_pct', 0)
        if crit_bonus > 0:
            bonus += int(damage * crit_bonus / 100.0)
        burst = effects.get('crit_elem_burst_pct', 0)
        if burst > 0:
            elem = self.get_total_element_dmg()
            top_elem = max(elem.values()) if elem else 0
            bonus += int(top_elem * burst / 100.0)
        heal_pct = effects.get('crit_heal_pct', 0)
        if heal_pct > 0:
            self.heal(max(1, int(self.max_hp * heal_pct / 100.0)))
        return damage + bonus

    def _try_divine_cheat_death(self):
        """神品护腿【不朽意志】：每场战斗首次致命伤害免死并恢复生命。"""
        if getattr(self, '_divine_cheat_death_used', False):
            return False
        pct = self.get_divine_effect('cheat_death_pct', 0)
        if pct <= 0:
            return False
        self._divine_cheat_death_used = True
        self.hp = max(1, int(self.max_hp * pct / 100.0))
        self.is_alive = True
        try:
            gs = self._get_game_state()
            if gs:
                gs.add_log(f"✦ 神品护腿【不朽意志】触发！{self.name} 免于死亡并恢复 {self.hp} HP",
                           (255, 120, 120))
        except Exception:
            pass
        return True

    def _on_divine_dodge(self):
        """神品靴子【神行】：闪避成功后恢复生命与魔力。"""
        effects = self.get_equipped_divine_effects()
        heal_pct = effects.get('dodge_heal_pct', 0)
        mp_gain = effects.get('dodge_mp', 0)
        if heal_pct <= 0 and mp_gain <= 0:
            return
        healed = self.heal(max(1, int(self.max_hp * heal_pct / 100.0))) if heal_pct > 0 else 0
        if mp_gain > 0:
            self.restore_mp(mp_gain)
        try:
            gs = self._get_game_state()
            if gs:
                gs.add_log(f"✦ 神品靴子【神行】触发！{self.name} 闪避后恢复 {healed} HP、{mp_gain} MP",
                           (150, 255, 255))
        except Exception:
            pass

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
        all_relic_pct = relics.get_relic_mod(self, 'elem_all_pct')
        for k in total:
            pct = all_relic_pct + relics.get_relic_mod(self, f'elem_{k}_pct')
            total[k] = max(0, int(total[k] * elem_mult * max(0.1, 1.0 + pct / 100.0)))
        return total

    def get_element_resist(self, element=None):
        """获取元素抗性百分比（0-80）；element指定时叠加该系独立抗性。"""
        base = self.get_talent_stat('elem_resist', 0)
        if element:
            base += getattr(self, 'element_resist', {}).get(element, 0)
        return max(0, min(80, base))  # 最多80%抗性

    def get_dodge_rate(self):
        """闪避概率 = 天赋/装备闪避，上限 50%。"""
        pct = self.get_talent_stat('dodge_rate', 0) + relics.get_relic_mod(self, 'dodge_pct')
        return min(0.5, max(0.0, pct / 100.0))

    def get_speed_damage_reduction(self):
        """速度身法减伤 = 速度 × 0.1%，上限 15%。"""
        return min(SPEED_DR_CAP, max(0.0, self.speed * SPEED_DR_PER_POINT))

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

        # 荆棘反伤 = thorns + damage_reflect + 遗物, 合并后上限75%(与 take_damage 一致)
        thorns = min(RATE_CAPS.get('thorns', 75), max(0,
            self.get_talent_stat('thorns', 0) + self.get_talent_stat('damage_reflect', 0)
            + relics.get_relic_mod(self, 'thorns_pct')))
        # 闪避/破甲/状态抗性按战斗实际钳制上限显示(闪避含速度换算)
        dodge = self.get_dodge_rate() * 100.0
        armor_pierce = min(90, max(0, self.get_talent_stat('armor_pierce', 0)))
        status_resist = min(60, max(0, self.get_talent_stat('status_resist', 0)))
        # 每回合回复 = 固定回复 + 最大生命/魔力百分比回复(与 tick_statuses 一致)
        hp_regen_total = self.get_talent_stat('hp_regen', 0)
        if self.max_hp > 0:
            hp_regen_total += max(1, int(self.max_hp * self.get_talent_stat('hp_regen_pct', 0) / 100.0)) \
                if self.get_talent_stat('hp_regen_pct', 0) > 0 else 0
        mp_regen_total = self.get_talent_stat('mp_regen', 0)
        if self.max_mp > 0:
            mp_regen_total += max(1, int(self.max_mp * self.get_talent_stat('mp_regen_pct', 0) / 100.0)) \
                if self.get_talent_stat('mp_regen_pct', 0) > 0 else 0

        basic = [
            ('等级', str(self.level)),
            ('战力评估', str(calculate_player_combat_power(self))),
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
            (names['crit_rate'], pct(min(95, self.get_talent_rate('crit_rate') * 100
                                        + relics.get_relic_mod(self, 'crit_rate_pct')))),
            (names['crit_damage'], pct(150 + self.get_talent_stat('crit_damage', 0))),
            (names['double_strike_chance'], pct(self.get_talent_rate('double_strike_chance') * 100)),
            (names['execute_threshold'], pct(min(75, self.get_talent_rate('execute_threshold') * 100
                                                + relics.get_relic_mod(self, 'execute_pct')))),
            (names['lifesteal'], pct(min(75, self.get_talent_rate('lifesteal') * 100
                                        + relics.get_relic_mod(self, 'lifesteal_pct')))),
            (names['dodge_rate'], pct(dodge)),
            (names['dmg_reduction'], pct(self.get_talent_rate('dmg_reduction') * 100)),
            (names['thorns'], pct(thorns)),
            (names['shield_per_battle'], flat(self.get_talent_stat('shield_per_battle', 0))),
            (names['armor_pierce'], pct(armor_pierce)),
            (names['status_resist'], pct(status_resist)),
            (names['hp_regen'], f"+{flat(hp_regen_total)}/回合"),
            (names['mp_regen'], f"+{flat(mp_regen_total)}/回合"),
            ('守护强化', bonus_pct(self.get_talent_stat('guard_bonus', 0))),
            ('背水减伤', bonus_pct(min(50, self.get_talent_stat('low_hp_dr', 0)))),
            ('猎杀增伤(精英/BOSS)', bonus_pct(self.get_talent_stat('boss_damage', 0))),
            ('元素穿透', pct(min(60, self.get_talent_stat('elem_penetration', 0)))),
            (names['gold_bonus'], bonus_pct(self.get_talent_stat('gold_bonus', 0))),
            (names['exp_bonus'], bonus_pct(self.get_talent_stat('exp_bonus', 0))),
            (names['skill_power_mult'], bonus_pct(self.get_talent_stat('skill_power_mult', 0))),
            (names['cooldown_reduction'], bonus_pct(self.get_skill_cooldown_reduction())),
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

        relic_rows = relics.get_relic_stat_rows(self)
        return [('基础属性', basic), ('战斗属性', combat), ('元素属性', element_rows),
                ('遗物/契约', relic_rows)]

    # ===== 元素伤害 =====

    def _is_elite_or_boss(self, target):
        """目标是否为精英或BOSS(用于猎杀本能等增伤判定)"""
        if target is None:
            return False
        return bool(getattr(target, 'is_boss', False) or getattr(target, 'is_elite', False)
                    or str(getattr(target, 'name', '')).startswith('精英·'))

    def _effective_element_resist(self, target, element):
        """计算目标对指定元素的有效抗性(扣除元素穿透天赋)。"""
        resist = target.get_element_resist(element) if hasattr(target, 'get_element_resist') else 0
        pen = max(0, min(60, self.get_talent_stat('elem_penetration', 0)))
        return max(0, resist - pen)

    def _apply_elemental_reactions(self, target, element_hits, game_state=None):
        """元素反应: 根据目标已有负面状态触发额外伤害与效果。

        fire + 中毒 -> 爆燃(消耗中毒, 额外30%伤害 + 2倍毒伤)
        fire + 冰冻/降攻 -> 融化(消耗降攻, 额外35%伤害)
        lightning + 冰冻/降攻 -> 超导(消耗降攻, 额外20%伤害并附加降防)
        shadow + 任意负面状态 -> 暗蚀(额外15%伤害)
        返回 (额外总伤害, [(反应名, 伤害), ...])。
        """
        if target is None or not getattr(target, 'is_alive', False):
            return 0, []
        extra_total = 0
        notes = []
        for elem, hit_dmg in element_hits.items():
            if hit_dmg <= 0 or not target.is_alive:
                continue
            bonus = 0
            react_name = ''
            if elem == 'fire':
                if target.has_status('poison'):
                    poison_val = target.get_status_value('poison', 0)
                    bonus = max(1, int(hit_dmg * 0.30) + int(poison_val * 2))
                    target.remove_status('poison')
                    react_name = '爆燃'
                elif target.has_status('atk_down'):
                    bonus = max(1, int(hit_dmg * 0.35))
                    target.remove_status('atk_down')
                    react_name = '融化'
            elif elem == 'lightning' and target.has_status('atk_down'):
                bonus = max(1, int(hit_dmg * 0.20))
                target.remove_status('atk_down')
                target.add_status('def_down', 20, 2, '超导')
                react_name = '超导'
            elif elem == 'shadow' and any(
                    target.has_status(t) for t in ('poison', 'atk_down', 'def_down', 'stun')):
                bonus = max(1, int(hit_dmg * 0.15))
                react_name = '暗蚀'
            if bonus > 0:
                if hasattr(self, 'get_talent_stat'):
                    react_mod = relics.get_relic_mod(self, 'elemental_reaction_pct')
                    if react_mod:
                        bonus = max(1, int(bonus * max(0.1, 1.0 + react_mod / 100.0)))
                actual = target.take_damage(bonus, attacker=self, is_elemental=True)
                extra_total += actual
                notes.append((react_name, actual))
                if game_state is None:
                    try:
                        game_state = self._get_game_state()
                    except Exception:
                        game_state = None
                if game_state:
                    reaction_details = {
                        '爆燃': '火 + 中毒：消耗中毒并引爆毒伤',
                        '融化': '火 + 冰冻/降攻：消耗降攻',
                        '超导': '雷 + 冰冻/降攻：消耗降攻并附加降防',
                        '暗蚀': '暗影 + 负面状态',
                    }
                    detail = reaction_details.get(react_name, '')
                    detail_str = f"{detail}，" if detail else ''
                    game_state.add_log(
                        f"元素反应【{react_name}】！{detail_str}对 {target.name} 造成额外 {actual} 点伤害",
                        (255, 180, 80))
                    game_state.add_floating_text(f"{react_name} -{actual}", 0.85, 0.30, (255, 180, 80))
        return extra_total, notes

    def _apply_element_procs(self, target, elements):
        """元素命中后的状态触发(冰冻/麻痹/暗蚀)，须在反应结算之后调用以避免自触发。"""
        from data.classes import ELEMENT_CONFIG
        if target is None or not getattr(target, 'is_alive', False):
            return
        for elem in elements:
            cfg = ELEMENT_CONFIG.get(elem)
            proc = cfg.get('proc') if cfg else None
            if not proc:
                continue
            if random.random() < proc['chance']:
                target.add_status(proc['status'], proc['value'], proc['duration'], proc['name'])
                if proc['status'] == 'stun':
                    target.stunned = target.has_status('stun')

    def _build_skill_reaction_hits(self, skill_type, skill, base_damage, element_hits=None):
        """汇总技能本次命中的各元素伤害，作为元素反应判定基数。"""
        hits = {k: max(0, int(v)) for k, v in (element_hits or {}).items() if v > 0}
        main_elem = skill_type if skill_type in ('fire', 'ice', 'lightning', 'shadow') else None
        extra_elem = skill.get('element') if isinstance(skill, dict) else None
        if main_elem is None and extra_elem in ('fire', 'ice', 'lightning', 'shadow'):
            main_elem = extra_elem
        if main_elem:
            hits[main_elem] = max(0, int(base_damage)) + hits.get(main_elem, 0)
        return hits

    def _skill_reaction_bonus(self, target, skill_type, skill, base_damage, element_hits=None, game_state=None):
        """技能命中后的元素反应额外伤害(支持技能主元素、附加 element 字段与装备元素附伤)。"""
        hits = self._build_skill_reaction_hits(skill_type, skill, base_damage, element_hits)
        if not hits:
            return 0
        bonus, _ = self._apply_elemental_reactions(target, hits, game_state=game_state)
        return bonus

    def calculate_attack(self, target, combo_mult=1.0, game_state=None):
        """计算攻击伤害（含连击增伤、暴击、元素、斩杀、连击几率、生命汲取）

        combo_mult: 当前连击增伤倍率(由战斗系统传入), 在防御/护盾结算前乘入基础攻击
        返回 (total_damage, element_dmg_dict, is_crit, is_double)
        """
        import random as _rng
        base = self.get_attack_power()
        if combo_mult and combo_mult > 1.0:
            combo_mod = relics.get_relic_mod(self, 'combo_dmg_pct')
            if combo_mod:
                combo_mult = combo_mult * max(0.1, 1.0 + combo_mod / 100.0)
            base = int(base * combo_mult)
        # 遗物/契约：普攻综合输出乘区(含目标类型与主塔/地区修正)
        base = int(base * self._relic_outgoing_mult(target, game_state, is_skill=False, is_physical=True))
        # 天赋【猎杀本能】: 对精英/BOSS增伤
        if self._is_elite_or_boss(target):
            boss_bonus = max(0, self.get_talent_stat('boss_damage', 0)) / 100.0
            if boss_bonus > 0:
                base = int(base * (1.0 + boss_bonus))
        
        # 暴击（暴击率上限95%，含遗物修正）
        crit_rate = min(0.95, self.get_talent_rate('crit_rate')
                        + relics.get_relic_mod(self, 'crit_rate_pct') / 100.0)
        crit_damage = 1.5 + self.get_talent_stat('crit_damage', 0) / 100.0
        is_crit = _rng.random() < crit_rate
        if is_crit:
            base = int(base * crit_damage)
        base = self._apply_divine_crit_effects(base, is_crit)

        # 斩杀（斩杀线上限75%，含遗物修正）
        execute_threshold = min(0.75, self.get_talent_rate('execute_threshold')
                                + relics.get_relic_mod(self, 'execute_pct') / 100.0)
        if execute_threshold > 0 and target.hp < target.max_hp * execute_threshold:
            base = int(base * 2)
        
        # 物理伤害(传入 attacker 以触发目标荆棘反伤/破甲等结算)
        actual_damage = target.take_damage(base, attacker=self)
        
        # 元素伤害（也走 take_damage，使护盾/防御/减免生效；is_elemental=True 避免触发荆棘反伤）
        elem_dmg = self.get_total_element_dmg()
        elem_out_mult = self._relic_outgoing_mult(target, game_state, is_skill=False, is_physical=False)
        total_elem = 0
        elem_hits = {}
        for elem, dmg in elem_dmg.items():
            if dmg > 0 and target.is_alive:
                target_resist = self._effective_element_resist(target, elem)
                actual_elem = int(dmg * elem_out_mult * (1.0 - target_resist / 100.0))
                actual_elem = target.take_damage(actual_elem, attacker=self, is_elemental=True)
                total_elem += actual_elem
                elem_hits[elem] = elem_hits.get(elem, 0) + actual_elem
        if elem_hits and target.is_alive:
            reaction_bonus, _ = self._apply_elemental_reactions(target, elem_hits, game_state=game_state)
            total_elem += reaction_bonus
            # 元素状态触发在反应结算之后，避免同一次攻击自触发反应
            self._apply_element_procs(target, list(elem_hits.keys()))
        total = actual_damage + total_elem
        
        # 连击（连击率上限75%）
        double_chance = self.get_talent_rate('double_strike_chance')
        is_double = _rng.random() < double_chance
        if is_double and target.is_alive:
            extra = target.take_damage(int(base * 0.5), attacker=self)
            total += extra

        # 生命汲取（吸血上限75%，含遗物修正）
        lifesteal = min(0.75, self.get_talent_rate('lifesteal')
                        + relics.get_relic_mod(self, 'lifesteal_pct') / 100.0)
        if lifesteal > 0 and total > 0:
            self.heal(int(total * lifesteal))
        
        return total, elem_dmg, is_crit, is_double

    def gain_exp(self, amount):
        """获得经验值，升级时奖励技能点和天赋点"""
        # 天赋：经验加成 + 遗物修正
        exp_bonus = self.get_talent_stat('exp_bonus', 0) / 100.0
        exp_relic = relics.get_relic_mod(self, 'exp_gain_pct') / 100.0
        amount = int(amount * max(0.1, 1.0 + exp_bonus + exp_relic))
        self.exp += amount
        while self.exp >= self.exp_to_next:
            self.level_up()
            # 每升一级获得1技能点，每5级额外再得1点
            self.skill_points += 1
            if self.level % 5 == 0:
                self.skill_points += 1
            # 每升一级获得1天赋点
            self.talent_points += 1

    def _apply_skill_offense(self, damage, target, game_state=None, skill_type='physical'):
        """技能伤害统一乘区: 遗物、暴击、斩杀与猎杀本能(与普攻一致, 让天赋/遗物对技能生效)"""
        is_physical = skill_type in ('physical', 'multi_hit', 'drain', 'debuff_damage', 'poison_damage')
        damage = int(damage * self._relic_outgoing_mult(
            target, game_state, is_skill=True, is_physical=is_physical))
        if skill_type in ('poison_damage', 'poison'):
            poison_mod = relics.get_relic_mod(self, 'poison_dmg_pct')
            if poison_mod:
                damage = int(damage * max(0.1, 1.0 + poison_mod / 100.0))
        if self._is_elite_or_boss(target):
            boss_bonus = max(0, self.get_talent_stat('boss_damage', 0)) / 100.0
            if boss_bonus > 0:
                damage = int(damage * (1.0 + boss_bonus))
        crit_rate = min(0.95, self.get_talent_rate('crit_rate')
                        + relics.get_relic_mod(self, 'crit_rate_pct') / 100.0)
        crit_damage = 1.5 + self.get_talent_stat('crit_damage', 0) / 100.0
        is_crit = random.random() < crit_rate
        if is_crit:
            damage = int(damage * crit_damage)
        execute_threshold = min(0.75, self.get_talent_rate('execute_threshold')
                                + relics.get_relic_mod(self, 'execute_pct') / 100.0)
        if execute_threshold > 0 and target.hp < target.max_hp * execute_threshold:
            damage = int(damage * 2)
        damage = self._apply_divine_crit_effects(damage, is_crit)
        return damage, is_crit

    def _calc_aoe_hit(self, target, skill, skill_type, skill_mult, is_finisher, game_state):
        """计算群体技能对副目标的伤害与附带效果，返回 (总伤害, 是否暴击)。"""
        base_damage = self.get_attack_power()
        multiplier = skill.get('damage_mult', 1.0) * skill_mult
        if is_finisher:
            multiplier = self._apply_combo_finisher(multiplier)
        damage = int(base_damage * multiplier)
        if skill_type in ['physical', 'fire', 'ice', 'lightning', 'shadow']:
            from data.classes import ELEMENT_CONFIG
            elem_cfg = ELEMENT_CONFIG.get(skill_type, ELEMENT_CONFIG['physical'])
            damage = int(damage * elem_cfg['mult'])
        elif skill_type == 'multi_hit':
            damage = int(damage * skill.get('hits', 2))
        # 群体技能对副目标造成 75% 伤害
        damage = max(1, int(damage * 0.75))
        damage, is_crit = self._apply_skill_offense(damage, target, game_state=game_state, skill_type=skill_type)
        actual_damage = target.take_damage(damage, attacker=self)
        elem_hits = self._skill_element_hits(target, skill_type, skill.get('element'))
        elem_bonus = sum(elem_hits.values())
        reaction_hits = self._build_skill_reaction_hits(skill_type, skill, actual_damage, elem_hits)
        react_bonus = 0
        if reaction_hits:
            react_bonus, _ = self._apply_elemental_reactions(target, reaction_hits, game_state=game_state)
        total_damage = actual_damage + elem_bonus + react_bonus
        self._apply_element_procs(target, reaction_hits.keys())
        if target.is_alive:
            if skill_type == 'poison_damage':
                target.add_status('poison', self._calc_poison_damage(skill, skill_mult),
                                  skill.get('duration', 3), skill.get('name', ''))
            elif skill_type == 'debuff_damage':
                target.add_status(skill.get('debuff', 'def_down'),
                                  int(skill.get('value', 30) * skill_mult),
                                  skill.get('duration', 3), skill.get('name', ''))
        return total_damage, is_crit

    def _apply_aoe_followup(self, game_state, primary_target, skill, skill_type, skill_mult,
                            is_finisher, result, message):
        """群体技能：对除主目标外的其余存活敌人结算 75% 伤害并汇总结果。"""
        if not skill.get('aoe') or game_state is None or not hasattr(game_state, 'get_alive_enemies'):
            return result, message
        others = [e for e in game_state.get_alive_enemies()
                  if e is not primary_target and e is not None]
        if not others:
            return result, message
        primary_damage = result.get('damage', 0)
        total_damage = primary_damage
        aoe_targets = []
        parts = []
        for other in others:
            dmg, crit = self._calc_aoe_hit(other, skill, skill_type, skill_mult, is_finisher, game_state)
            total_damage += dmg
            try:
                x = float(getattr(other, 'battle_x', 0.85))
            except (TypeError, ValueError):
                x = 0.85
            aoe_targets.append({'name': other.name, 'damage': dmg, 'is_crit': crit, 'x': x})
            parts.append(f"{other.name}（{dmg}伤害）")
        result['primary_damage'] = primary_damage
        result['damage'] = total_damage
        result['aoe_targets'] = aoe_targets
        if any(t.get('is_crit') for t in aoe_targets):
            result['is_crit'] = True
        if parts:
            message = f"{message}，并波及 {'、'.join(parts)}"
        return result, message

    def _apply_aoe_poison_followup(self, game_state, primary_target, skill, skill_mult, result, message):
        """群体纯中毒技能：对除主目标外的其余存活敌人施加同等中毒效果。"""
        if not skill.get('aoe') or game_state is None or not hasattr(game_state, 'get_alive_enemies'):
            return result, message
        others = [e for e in game_state.get_alive_enemies()
                  if e is not primary_target and e is not None]
        if not others:
            return result, message
        poison_dmg = self._calc_poison_damage(skill, skill_mult)
        duration = skill.get('duration', 3)
        skill_name = skill.get('name', '')
        aoe_targets = []
        parts = []
        for other in others:
            other.add_status('poison', poison_dmg, duration, skill_name)
            try:
                x = float(getattr(other, 'battle_x', 0.85))
            except (TypeError, ValueError):
                x = 0.85
            aoe_targets.append({'name': other.name, 'damage': 0, 'poison': poison_dmg, 'x': x})
            parts.append(f"{other.name}（中毒 {poison_dmg}）")
        result['aoe_targets'] = aoe_targets
        if parts:
            message = f"{message}，并波及 {'、'.join(parts)}"
        return result, message

    def use_skill(self, skill_index, target, ally_target=None, game_state=None):
        """使用技能；治疗类技能可通过 ally_target 指定友方生效目标（默认自身）。"""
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

        # 友方辅助技能生效目标: 多人联机可选择存活队友(含自身), 未指定或目标无效时默认自身
        support_target = self
        if ally_target is not None and ally_target is not self and hasattr(ally_target, 'heal'):
            if not ally_target.is_dead() and getattr(ally_target, 'hp', 1) > 0:
                support_target = ally_target
        support_target_name = getattr(support_target, 'name', '')
        support_target_id = getattr(support_target, 'actor_id', None)
        ally_prefix = f"为 {support_target_name} " if support_target is not self else ""

        # 治疗(固定值 + 最大生命比例成长)
        if skill_type == 'heal':
            heal_amount = int(skill.get('heal_amount', 20) * skill_mult) + int(self.max_hp * HEAL_MAX_HP_PCT)
            actual = support_target.heal(heal_amount)
            return {'type': 'heal', 'amount': actual, 'heal': actual,
                    'target_actor_id': support_target_id, 'target_name': support_target_name}, \
                   f"{self.name} 使用了 {name}，{ally_prefix}恢复了 {actual} HP"

        # 护盾+治疗
        if skill_type == 'shield_heal':
            shield_amount = int(skill.get('shield', 20) * skill_mult) + int(self.max_hp * SHIELD_MAX_HP_PCT)
            heal_amount = int(skill.get('heal_amount', 20) * skill_mult) + int(self.max_hp * HEAL_MAX_HP_PCT)
            shield_amount = support_target.gain_shield(shield_amount)
            actual_heal = support_target.heal(heal_amount)
            return {'type': 'shield_heal', 'shield': shield_amount, 'heal': actual_heal,
                    'target_actor_id': support_target_id, 'target_name': support_target_name}, \
                   f"{self.name} 使用了 {name}，{ally_prefix}恢复 {actual_heal} HP 并获得 {shield_amount} 护盾"

        # 净化（治疗+清除负面状态）
        if skill_type == 'cleanse':
            heal_amount = int(skill.get('heal_amount', 20) * skill_mult) + int(self.max_hp * HEAL_MAX_HP_PCT)
            actual = support_target.heal(heal_amount)
            removed = 0
            for b in list(support_target.buffs):
                if b['type'] in ['poison', 'atk_down', 'def_down', 'stun']:
                    support_target.buffs.remove(b)
                    removed += 1
            support_target.stunned = support_target.has_status('stun')
            return {'type': 'heal', 'amount': actual, 'heal': actual, 'cleanse': removed,
                    'target_actor_id': support_target_id, 'target_name': support_target_name}, \
                   f"{self.name} 使用了 {name}，{ally_prefix}恢复 {actual} HP，清除 {removed} 个负面状态"

        # 护盾(固定值 + 最大生命比例成长)
        if skill_type == 'shield':
            shield_amount = int(skill.get('shield', 20) * skill_mult) + int(self.max_hp * SHIELD_MAX_HP_PCT)
            gained = support_target.gain_shield(shield_amount)
            def_up_val = int(20 * skill_mult)
            # 自施加减益在回合末会先扣1回合, +1 保证描述中的持续回合数完整生效
            support_target.add_status('def_up', def_up_val, skill.get('duration', 3) + 1, name)
            if support_target is not self:
                msg = f"{self.name} 使用了 {name}，为 {support_target_name} 提供 {gained} 点护盾"
            else:
                msg = f"{self.name} 使用了 {name}，获得 {gained} 点护盾"
            return {'type': 'shield', 'amount': gained,
                    'target_actor_id': support_target_id, 'target_name': support_target_name}, msg

        # 纯增益buff
        if skill_type == 'buff':
            buff_type = skill.get('buff', 'atk_up')
            value = int(skill.get('value', 30) * skill_mult)
            support_target.add_status(buff_type, value, skill.get('duration', 3) + 1, name)
            buff_name = '攻击力' if buff_type == 'atk_up' else '防御力'
            if support_target is not self:
                msg = f"{self.name} 使用了 {name}，为 {support_target_name} 提升{buff_name} {value}%"
            else:
                msg = f"{self.name} 使用了 {name}，{buff_name}提升 {value}%"
            return {'type': 'buff', 'buff': buff_type, 'value': value,
                    'target_actor_id': support_target_id, 'target_name': support_target_name}, msg

        # 纯中毒（无伤害）
        if skill_type == 'poison':
            poison_dmg = self._calc_poison_damage(skill, skill_mult)
            target.add_status('poison', poison_dmg, skill.get('duration', 3), name)
            result = {'type': 'poison', 'amount': poison_dmg}
            message = f"{self.name} 使用了 {name}，使 {target.name} 中毒，每回合 {poison_dmg} 伤害"
            if skill.get('aoe'):
                result, message = self._apply_aoe_poison_followup(
                    game_state, target, skill, skill_mult, result, message)
            return result, message

        # 伤害+中毒
        if skill_type == 'poison_damage':
            base_damage = self.get_attack_power()
            multiplier = skill.get('damage_mult', 1.0) * skill_mult
            if is_finisher:
                multiplier = self._apply_combo_finisher(multiplier)
            damage = int(base_damage * multiplier)
            damage, is_crit = self._apply_skill_offense(damage, target, game_state=game_state, skill_type=skill_type)
            actual_damage = target.take_damage(damage, attacker=self)
            # 装备/天赋元素附加(固定值,不吃倍率; 死灵法师复合技能通过 element 字段附加暗影伤害)
            elem_hits = self._skill_element_hits(target, skill_type, skill.get('element'))
            elem_bonus = sum(elem_hits.values())
            reaction_hits = self._build_skill_reaction_hits(skill_type, skill, actual_damage, elem_hits)
            react_bonus = 0
            if reaction_hits:
                react_bonus, _ = self._apply_elemental_reactions(
                    target, reaction_hits, game_state=game_state)
            total_damage = actual_damage + elem_bonus + react_bonus
            self._apply_element_procs(target, reaction_hits.keys())
            poison_dmg = self._calc_poison_damage(skill, skill_mult)
            target.add_status('poison', poison_dmg, skill.get('duration', 3), name)
            crit_str = " 暴击!" if is_crit else ""
            result = {'type': 'damage', 'damage': total_damage, 'skill_name': name, 'poison': poison_dmg, 'is_finisher': is_finisher, 'is_crit': is_crit}
            message = f"{self.name} 使用 {name} 对 {target.name} 造成 {total_damage} 点伤害{crit_str}并使其中毒"
            if skill.get('aoe'):
                result, message = self._apply_aoe_followup(
                    game_state, target, skill, skill_type, skill_mult, is_finisher, result, message)
            return result, message

        # 伤害+减益
        if skill_type == 'debuff_damage':
            base_damage = self.get_attack_power()
            multiplier = skill.get('damage_mult', 1.0) * skill_mult
            if is_finisher:
                multiplier = self._apply_combo_finisher(multiplier)
            damage = int(base_damage * multiplier)
            damage, is_crit = self._apply_skill_offense(damage, target, game_state=game_state, skill_type=skill_type)
            actual_damage = target.take_damage(damage, attacker=self)
            # 装备/天赋元素附加(固定值,不吃倍率; 死灵法师复合技能通过 element 字段附加暗影伤害)
            elem_hits = self._skill_element_hits(target, skill_type, skill.get('element'))
            elem_bonus = sum(elem_hits.values())
            reaction_hits = self._build_skill_reaction_hits(skill_type, skill, actual_damage, elem_hits)
            react_bonus = 0
            if reaction_hits:
                react_bonus, _ = self._apply_elemental_reactions(
                    target, reaction_hits, game_state=game_state)
            total_damage = actual_damage + elem_bonus + react_bonus
            self._apply_element_procs(target, reaction_hits.keys())
            debuff_type = skill.get('debuff', 'def_down')
            value = int(skill.get('value', 30) * skill_mult)
            target.add_status(debuff_type, value, skill.get('duration', 3), name)
            debuff_name = '防御力' if debuff_type == 'def_down' else '攻击力'
            crit_str = " 暴击!" if is_crit else ""
            result = {'type': 'damage', 'damage': total_damage, 'skill_name': name, 'debuff': debuff_type, 'is_finisher': is_finisher, 'is_crit': is_crit}
            message = f"{self.name} 使用 {name} 对 {target.name} 造成 {total_damage} 点伤害{crit_str}并降低其{debuff_name}"
            if skill.get('aoe'):
                result, message = self._apply_aoe_followup(
                    game_state, target, skill, skill_type, skill_mult, is_finisher, result, message)
            return result, message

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
                if not target.is_alive:
                    break
                damage = int(base_damage * multiplier)
                damage, is_crit = self._apply_skill_offense(damage, target, game_state=game_state, skill_type=skill_type)
                any_crit = any_crit or is_crit
                total += target.take_damage(damage, attacker=self)
            # 多段技能同样附带装备元素伤害并参与元素反应(元素附伤仅结算一次,不吃段数倍率)
            elem_hits = self._skill_element_hits(target, skill_type, skill.get('element'))
            elem_bonus = sum(elem_hits.values())
            reaction_hits = self._build_skill_reaction_hits(skill_type, skill, total, elem_hits)
            react_bonus = 0
            if reaction_hits:
                react_bonus, _ = self._apply_elemental_reactions(
                    target, reaction_hits, game_state=game_state)
            total += elem_bonus + react_bonus
            self._apply_element_procs(target, reaction_hits.keys())
            crit_str = " 暴击!" if any_crit else ""
            result = {'type': 'damage', 'damage': total, 'skill_name': name, 'hits': hits, 'is_finisher': is_finisher, 'is_crit': any_crit}
            message = f"{self.name} 使用 {name}，{hits}连击对 {target.name} 共造成 {total} 点伤害{crit_str}"
            if skill.get('aoe'):
                result, message = self._apply_aoe_followup(
                    game_state, target, skill, skill_type, skill_mult, is_finisher, result, message)
            return result, message

        # 吸血
        if skill_type == 'drain':
            base_damage = self.get_attack_power()
            multiplier = skill.get('damage_mult', 1.0) * skill_mult
            if is_finisher:
                multiplier = self._apply_combo_finisher(multiplier)
            damage = int(base_damage * multiplier)
            damage, is_crit = self._apply_skill_offense(damage, target, game_state=game_state, skill_type=skill_type)
            actual_damage = target.take_damage(damage, attacker=self)
            # 装备/天赋元素附加(固定值,不吃倍率; 死灵法师吸血虹吸附带暗影伤害)
            elem_hits = self._skill_element_hits(target, skill_type, skill.get('element'))
            elem_bonus = sum(elem_hits.values())
            reaction_hits = self._build_skill_reaction_hits(skill_type, skill, actual_damage, elem_hits)
            react_bonus = 0
            if reaction_hits:
                react_bonus, _ = self._apply_elemental_reactions(
                    target, reaction_hits, game_state=game_state)
            total_damage = actual_damage + elem_bonus + react_bonus
            self._apply_element_procs(target, reaction_hits.keys())
            drain_ratio = skill.get('drain', 0.5)
            healed = self.heal(int(actual_damage * drain_ratio))
            crit_str = " 暴击!" if is_crit else ""
            result = {'type': 'damage', 'damage': total_damage, 'skill_name': name, 'drain': healed, 'is_finisher': is_finisher, 'is_crit': is_crit}
            message = f"{self.name} 使用 {name} 对 {target.name} 造成 {total_damage} 点伤害{crit_str}并吸取 {healed} HP"
            if skill.get('aoe'):
                result, message = self._apply_aoe_followup(
                    game_state, target, skill, skill_type, skill_mult, is_finisher, result, message)
            return result, message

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
            damage, is_crit = self._apply_skill_offense(damage, target, game_state=game_state, skill_type=skill_type)
            actual_damage = target.take_damage(damage, attacker=self)
            # 装备/天赋元素附加(固定值,不吃倍率; 死灵法师普攻通过 element 字段附带暗影伤害)
            elem_hits = self._skill_element_hits(target, skill_type, skill.get('element'))
            elem_bonus = sum(elem_hits.values())
            # 元素反应在本次技能附加新状态之前结算, 避免同一次技能自触发
            reaction_hits = self._build_skill_reaction_hits(skill_type, skill, actual_damage, elem_hits)
            react_bonus = 0
            if reaction_hits:
                react_bonus, _ = self._apply_elemental_reactions(
                    target, reaction_hits, game_state=game_state)
            total_damage = actual_damage + elem_bonus + react_bonus
            # 技能主元素与装备元素附伤均可触发冰冻/麻痹/暗蚀状态(反应结算之后)
            self._apply_element_procs(target, reaction_hits.keys())
            crit_str = " 暴击!" if is_crit else ""
            result = {'type': 'damage', 'damage': total_damage, 'skill_name': name, 'is_finisher': is_finisher, 'is_crit': is_crit}
            message = f"{self.name} 使用 {name} 对 {target.name} 造成 {total_damage} 点伤害{crit_str}"
            if skill.get('aoe'):
                result, message = self._apply_aoe_followup(
                    game_state, target, skill, skill_type, skill_mult, is_finisher, result, message)
            return result, message
        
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
            heal_val = int(skill.get('heal_amount', 20) * mult) + int(self.max_hp * HEAL_MAX_HP_PCT)
            lines.append(f"恢复 {heal_val} 点HP(含{int(HEAL_MAX_HP_PCT * 100)}%最大生命)")
        elif skill_type == 'shield':
            shield_val = int(skill.get('shield', 20) * mult) + int(self.max_hp * SHIELD_MAX_HP_PCT)
            lines.append(f"获得 {shield_val} 点护盾(含{int(SHIELD_MAX_HP_PCT * 100)}%最大生命)，防御提升 {int(20 * mult)}%")
        elif skill_type == 'shield_heal':
            heal_val = int(skill.get('heal_amount', 20) * mult) + int(self.max_hp * HEAL_MAX_HP_PCT)
            shield_val = int(skill.get('shield', 20) * mult) + int(self.max_hp * SHIELD_MAX_HP_PCT)
            lines.append(f"恢复 {heal_val} HP，获得 {shield_val} 护盾")
        elif skill_type == 'cleanse':
            heal_val = int(skill.get('heal_amount', 20) * mult) + int(self.max_hp * HEAL_MAX_HP_PCT)
            lines.append(f"恢复 {heal_val} HP，清除负面状态")
        if skill_type in ALLY_TARGET_SKILL_TYPES:
            lines.append("多人联机时可选择生效目标（默认自身）")
        elif skill_type == 'buff':
            buff_name = '攻击力' if skill.get('buff') == 'atk_up' else '防御力'
            lines.append(f"{buff_name}提升 {int(skill.get('value', 30) * mult)}%，持续{skill.get('duration', 3)}回合")
        elif skill_type == 'poison':
            lines.append(f"使敌人中毒，每回合 {self._calc_poison_damage(skill, mult)} 伤害(受攻击力加成)，持续{skill.get('duration', 3)}回合")
        elif skill_type == 'poison_damage':
            lines.append(f"造成 {skill.get('damage_mult', 1.0) * mult:.1f}x 攻击力伤害")
            lines.append(f"并附加中毒，每回合 {self._calc_poison_damage(skill, mult)} 伤害(受攻击力加成)，持续{skill.get('duration', 3)}回合")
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

        # 群体技能说明行
        if skill.get('aoe'):
            if skill_type == 'poison':
                lines.append("群体技能：使所有存活敌人中毒")
            else:
                lines.append("群体技能：对主目标全额伤害，其余存活敌人 75% 伤害")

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
            lines.append(f"连击终结(消耗当前连击): {' / '.join(parts)}")

        # MP 消耗行
        cost = self.get_skill_cost(skill_index)
        if cost > 0:
            lines.append(f"消耗 MP: {cost}")

        # 冷却行(受急速等冷却缩减影响)
        cd = self.get_skill_cooldown(skill_index)
        if cd > 0:
            base_cd = self.get_skill_base_cooldown(skill_index)
            red = self.get_skill_cooldown_reduction()
            if red > 0 and base_cd != cd:
                lines.append(f"冷却: {cd}回合 (基础{base_cd}回合，冷却缩减{int(round(red))}%)")
            elif red > 0:
                lines.append(f"冷却: {cd}回合 (冷却缩减{int(round(red))}%)")
            else:
                lines.append(f"冷却: {cd}回合")

        # 觉醒行
        awakening = self.get_skill_awakening(skill_index) if level_override is None else None
        if awakening == 'power':
            lines.append("【威力觉醒】技能倍率额外 +25%")
        elif awakening == 'swift':
            lines.append("【迅捷觉醒】冷却 -1 回合，MP消耗 -20%")

        return lines

    def _calc_poison_damage(self, skill, skill_mult):
        """中毒每回合伤害 = 技能固定值 × 技能倍率 + 攻击力比例加成(受遗物毒伤修正)。"""
        base = int(skill.get('poison', 8) * skill_mult)
        atk_bonus = int(self.get_attack_power(with_variance=False) * POISON_ATTACK_SCALE)
        total = max(1, base + atk_bonus)
        poison_mod = relics.get_relic_mod(self, 'poison_dmg_pct')
        if poison_mod:
            total = max(1, int(total * max(0.1, 1.0 + poison_mod / 100.0)))
        return total

    def _apply_combo_finisher(self, base_multiplier):
        """连击终结技增伤并消耗当前连击(阈值/倍率引用 combat.COMBO_THRESHOLDS 唯一事实源)"""
        from combat import COMBO_THRESHOLDS
        gs = self._get_game_state()
        combo = getattr(gs, 'current_combo', 0) if gs else 0
        for threshold, mult in COMBO_THRESHOLDS:
            if combo >= threshold:
                if gs:
                    gs.current_combo = 0
                    gs.combo_timer = 0
                return base_multiplier * mult
        return base_multiplier

    def _skill_element_hits(self, target, skill_type, element=None):
        """技能附加装备/天赋元素伤害，返回 {元素: 实际伤害}（已扣抗性并完成结算）。

        - 元素技能: 附加对应元素伤害
        - 毒系技能(poison_damage): 映射到 poison 元素
        - 物理/复合技能(无 element 字段): 附加全部元素伤害(与普攻一致)
        - 带 element 字段的复合技能: 仅附加该元素(如死灵法师暗影)
        """
        elem = element or skill_type
        elem_dmg_map = self.get_total_element_dmg()
        if elem == 'poison_damage':
            elem = 'poison'
        if elem in ('fire', 'ice', 'lightning', 'poison', 'shadow'):
            elems = [elem]
        elif skill_type in ('physical', 'multi_hit', 'drain', 'debuff_damage'):
            elems = [k for k, v in elem_dmg_map.items() if v > 0]
        else:
            return {}
        hits = {}
        elem_out_mult = self._relic_outgoing_mult(
            target, self._get_game_state(), is_skill=True, is_physical=False)
        for k in elems:
            dmg = elem_dmg_map.get(k, 0)
            if dmg <= 0 or not target.is_alive:
                continue
            resist = self._effective_element_resist(target, k)
            actual = int(dmg * elem_out_mult * (1.0 - resist / 100.0))
            dealt = target.take_damage(actual, attacker=self, is_elemental=True)
            if dealt > 0:
                hits[k] = hits.get(k, 0) + dealt
        return hits

    def _skill_element_bonus(self, target, skill_type, element=None):
        """兼容旧调用: 返回技能附加元素伤害总量。"""
        return sum(self._skill_element_hits(target, skill_type, element).values())


BOSS_ARCHETYPE_INFO = {
    'dragon': {'name': '龙族', 'hint': '龙鳞减伤15%，会喷吐龙息与龙威咆哮'},
    'giant': {'name': '巨人', 'hint': '荆棘反伤20%，会地裂震击与投掷巨石'},
    'demon': {'name': '恶魔', 'hint': '攻击吸血20%，会地狱烈焰与恶魔契约'},
    'king': {'name': '巨兽王', 'hint': '每回合回复3%生命，会王者践踏与王者咆哮'},
    'generic': {'name': '首领', 'hint': '拥有强力首领技能'},
}


def get_boss_archetype(image_name='', name=''):
    """根据 BOSS 模板/名称判断其类型，用于赋予专属被动与技能。"""
    try:
        from data.boss_pack import get_boss_pack_archetype
        pack_arch = get_boss_pack_archetype(image_name)
        if pack_arch:
            return pack_arch
    except Exception:
        pass
    key = f"{image_name or ''} {name or ''}".lower()
    if 'dragon' in key or '飞鸟龙' in key:
        return 'dragon'
    if 'gigas' in key or '巨人' in key:
        return 'giant'
    if ('diablo' in key or 'belfagel' in key or 'nyarlathotep' in key
            or '暗黑破坏神' in key or '贝尔法格' in key or '奈落' in key):
        return 'demon'
    if 'behemotking' in key or '巨兽王' in key:
        return 'king'
    try:
        from data.monster_pack import MONSTER_PACK_BOSS_STEMS, normalize_pack_stem
        if normalize_pack_stem(image_name) in MONSTER_PACK_BOSS_STEMS:
            return 'demon'
    except Exception:
        pass
    return 'generic'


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
        self.is_region_boss = False
        self.region_id = None
        self.special_skill = False
        self.boss_archetype = None
        self.boss_archetype_name = ''
        self.boss_archetype_hint = ''
        # BOSS 阶段(1/2/3)与敌方意图预告
        self.boss_phase = 1
        self._intent_action = None
        self._intent_label = ''
        # 敌人拥有的元素(普通怪随机1个, 精英2个, BOSS 2-3个), 决定攻击附带的元素伤害
        self.elements = []
        # 所属对局上下文（由 GameState 注入）
        self.game_state = None

    def get_elements(self):
        """返回敌人拥有的元素列表(过滤非法值, 兼容旧存档/旧快照)。"""
        return [e for e in (getattr(self, 'elements', None) or []) if e in ENEMY_ELEMENTS]

    def get_element_names(self):
        """返回敌人元素的中文名称列表(供日志与界面展示)。"""
        from items import ELEMENT_DISPLAY_NAMES
        return [ELEMENT_DISPLAY_NAMES.get(e, e) for e in self.get_elements()]

    def _deal_attack_damage(self, player, damage):
        """对玩家造成物理伤害并按自身元素附加元素伤害(受玩家元素抗性减免)。

        返回 (总实际伤害, [(元素, 实际元素伤害), ...])。
        """
        actual_damage = player.take_damage(damage, attacker=self)
        elem_parts = []
        if damage <= 0 or getattr(player, '_last_dodged', False):
            return actual_damage, elem_parts
        for elem in self.get_elements():
            if not player.is_alive:
                break
            raw = max(1, int(damage * ENEMY_ELEMENT_ATTACK_RATIO))
            resist = player.get_element_resist(elem) if hasattr(player, 'get_element_resist') else 0
            elem_dmg = int(raw * (1.0 - max(0, min(100, resist)) / 100.0))
            if elem_dmg <= 0:
                continue
            dealt = player.take_damage(elem_dmg, attacker=self, is_elemental=True)
            if dealt > 0:
                elem_parts.append((elem, dealt))
        return actual_damage + sum(d for _, d in elem_parts), elem_parts

    def _format_element_suffix(self, elem_parts):
        """把元素附伤列表格式化为战斗日志后缀。"""
        if not elem_parts:
            return ''
        from items import ELEMENT_DISPLAY_NAMES
        parts = [f"{ELEMENT_DISPLAY_NAMES.get(e, e)} {d}" for e, d in elem_parts]
        return f"（元素附伤：{'、'.join(parts)}）"

    def _get_game_state(self):
        gs = getattr(self, 'game_state', None)
        if gs is not None:
            return gs
        from game_state import GameState
        return GameState.get_instance()

    # ===== 敌方意图预告 =====

    def get_boss_phase_label(self):
        phase = getattr(self, 'boss_phase', 1) or 1
        return {1: '第一阶段', 2: '第二阶段', 3: '最终阶段'}.get(phase, '第一阶段')

    def choose_intent(self):
        """为下一次敌方行动选择意图并记录标签(普通/精英精确预告, BOSS显示阶段与技能预告)。"""
        import random
        self._intent_action = None
        self._intent_label = ''
        if not self.is_alive:
            return None
        if self.stunned or self.has_status('stun'):
            self._intent_label = '眩晕中'
            return {'type': 'stunned', 'label': '眩晕中'}
        if self.is_boss:
            self.update_boss_phase()
            self._intent_label = f"{self.get_boss_phase_label()}·BOSS技能"
            return {'type': 'boss', 'label': self._intent_label}
        if getattr(self, 'is_elite', False):
            if not getattr(self, 'elite_trait', None):
                self.elite_trait = random.choice(['berserk', 'guardian', 'venom', 'vampire'])
            trait = self.elite_trait
            if trait == 'berserk' and not getattr(self, '_elite_enraged', False) and self.hp < self.max_hp * 0.4:
                self._intent_action = 'berserk'
                self._intent_label = '精英狂暴'
                return {'type': 'special', 'label': '精英狂暴'}
            if trait == 'guardian' and random.random() < 0.22:
                self._intent_action = 'guardian'
                self._intent_label = '架起防御'
                return {'type': 'guardian', 'label': '架起防御'}
        actions = ['attack']
        weights = [100]
        if self.hp <= self.max_hp * 0.3:
            actions.append('defend')
            weights.append(35)
        if getattr(self, 'special_skill', False):
            actions.append('special')
            weights.append(35)
        chosen = random.choices(actions, weights=weights)[0]
        labels = {'attack': '攻击', 'defend': '防御', 'special': '蓄力重击'}
        self._intent_action = chosen
        self._intent_label = labels.get(chosen, '攻击')
        return {'type': chosen, 'label': self._intent_label}

    def get_intent_label(self):
        """返回当前意图标签(供战斗界面显示)。"""
        if not self.is_alive:
            return ''
        if self.stunned or self.has_status('stun'):
            return '眩晕中'
        if self.is_boss:
            return f"{self.get_boss_phase_label()}·BOSS技能"
        if getattr(self, 'is_elite', False):
            if getattr(self, 'elite_trait', None) == 'berserk' and self.hp < self.max_hp * 0.4 \
                    and not getattr(self, '_elite_enraged', False):
                return '精英狂暴'
        return getattr(self, '_intent_label', '') or '攻击'

    def update_boss_phase(self):
        """BOSS 血量阶段转换: 66%进入第二阶段, 33%进入最终阶段(每阶段一次性强化)。"""
        if not self.is_boss:
            return getattr(self, 'boss_phase', 1) or 1
        phase = getattr(self, 'boss_phase', 1) or 1
        ratio = (self.hp / self.max_hp) if self.max_hp > 0 else 0
        new_phase = 1
        if ratio <= 0.33:
            new_phase = 3
        elif ratio <= 0.66:
            new_phase = 2
        if new_phase <= phase:
            return phase
        self.boss_phase = new_phase
        try:
            gs = self._get_game_state()
        except Exception:
            gs = None
        if new_phase == 2:
            self.add_status('atk_up', 15, 999, '阶段·狂怒')
            msg = f"{self.name} 进入第二阶段：攻击力提升15%！"
        else:
            self.add_status('atk_up', 30, 999, '阶段·绝境')
            shield = self.gain_shield(max(1, int(self.max_hp * 0.10)))
            msg = f"{self.name} 进入最终阶段：攻击力提升30%，并获得 {shield} 护盾！"
        if gs:
            gs.add_log(msg, (255, 120, 80))
        return self.boss_phase

    def _ensure_boss_archetype(self):
        """确定 BOSS 类型并赋予类型专属被动（幂等，兼容手动创建/旧存档）。"""
        if getattr(self, '_boss_passive_applied', False):
            return getattr(self, 'boss_archetype', 'generic') or 'generic'
        archetype = (getattr(self, 'boss_archetype', None)
                     or get_boss_archetype(getattr(self, 'image_name', ''), getattr(self, 'name', '')))
        self.boss_archetype = archetype
        info = BOSS_ARCHETYPE_INFO.get(archetype, BOSS_ARCHETYPE_INFO['generic'])
        self.boss_archetype_name = info['name']
        self.boss_archetype_hint = info['hint']
        if archetype == 'dragon':
            self._affix_dmg_reduction = max(getattr(self, '_affix_dmg_reduction', 0), 15)
        elif archetype == 'giant':
            self._affix_thorns = max(getattr(self, '_affix_thorns', 0), 20)
        elif archetype == 'demon':
            self._affix_lifesteal = max(getattr(self, '_affix_lifesteal', 0), 20)
        elif archetype == 'king':
            self._affix_hp_regen = max(getattr(self, '_affix_hp_regen', 0), max(3, int(self.max_hp * 0.03)))
        self._boss_passive_applied = True
        return archetype
        
    def get_talent_stat(self, stat_name, default=0):
        """敌人词缀通道: 读取 _affix_<stat> 修饰符(混沌模式敌人词缀使用, 默认0不影响普通敌人)"""
        return getattr(self, f'_affix_{stat_name}', default) or 0

    def get_talent_rate(self, stat_name, default=0.0):
        from talents import RATE_CAPS
        pct = self.get_talent_stat(stat_name, 0)
        cap_pct = RATE_CAPS.get(stat_name, 100)
        return min(cap_pct / 100.0, max(0.0, pct / 100.0))
        
    def _elite_on_hit_effect(self, player, damage):
        """精英怪命中后的词缀效果(剧毒/吸血), 返回追加日志文本。"""
        import random
        trait = getattr(self, 'elite_trait', None)
        if damage <= 0 or not player.is_alive or not trait:
            return ''
        if trait == 'venom' and random.random() < 0.35:
            poison = max(1, int(self.attack * 0.25))
            player.add_status('poison', poison, 2, '精英毒液')
            return f"，并使{player.name}中毒（每回合 {poison} 点）"
        if trait == 'vampire' and self.hp < self.max_hp:
            healed = self.heal(max(1, int(damage * 0.25)))
            if healed > 0:
                return f"，并吸取 {healed} HP"
        return ''

    def _normal_attack_action(self, player):
        damage = self.get_attack_power()
        actual_damage, elem_parts = self._deal_attack_damage(player, damage)
        extra = self._elite_on_hit_effect(player, actual_damage)
        elem_text = self._format_element_suffix(elem_parts)
        return 'attack', {'damage': actual_damage}, f"{self.name} 攻击了 {player.name}，造成 {actual_damage} 点伤害{elem_text}{extra}"

    def _normal_defend_action(self):
        from utils import random_range
        heal_amt = random_range(2, 6)
        self.heal(heal_amt)
        return 'defend', {'heal': heal_amt}, f"{self.name} 防御并恢复了 {heal_amt} HP"

    def _normal_special_action(self, player):
        damage = int(self.get_attack_power() * 1.75)
        actual_damage, elem_parts = self._deal_attack_damage(player, damage)
        extra = self._elite_on_hit_effect(player, actual_damage)
        elem_text = self._format_element_suffix(elem_parts)
        return 'special', {'damage': actual_damage}, f"{self.name} 发动特殊技能，对 {player.name} 造成 {actual_damage} 点伤害{elem_text}{extra}"

    def _elite_guardian_action(self):
        shield_amt = self.gain_shield(max(1, int(self.max_hp * 0.08)))
        self.add_status('def_up', 25, 2, '精英防御')
        return 'special', {'shield': shield_amt, 'skill': 'elite_guard'}, \
               f"{self.name} 架起防御，获得 {shield_amt} 护盾并提升防御25%"

    def _elite_berserk_action(self):
        self._elite_enraged = True
        self.add_status('atk_up', 30, 999, '精英狂暴')
        return 'special', {'skill': 'elite_berserk'}, f"{self.name} 进入狂暴状态，攻击力提升30%！"

    def ai_action(self, player):
        """AI决策，返回 (action_type, data, message)"""
        import random
        from utils import random_range
        
        # BOSS专属技能AI
        if self.is_boss:
            return self._boss_ai(player)

        # 优先执行已预告的意图(保证战斗界面意图预告与实际行动一致)
        intent = getattr(self, '_intent_action', None)
        self._intent_action = None
        if intent:
            if intent == 'berserk':
                return self._elite_berserk_action()
            if intent == 'guardian':
                return self._elite_guardian_action()
            if intent == 'defend':
                return self._normal_defend_action()
            if intent == 'special':
                return self._normal_special_action(player)
            if intent == 'attack':
                return self._normal_attack_action(player)

        # 精英怪专属行为(未预选意图时的兜底逻辑)
        if getattr(self, 'is_elite', False):
            if not getattr(self, 'elite_trait', None):
                self.elite_trait = random.choice(['berserk', 'guardian', 'venom', 'vampire'])
            trait = self.elite_trait
            if trait == 'berserk' and not getattr(self, '_elite_enraged', False) and self.hp < self.max_hp * 0.4:
                return self._elite_berserk_action()
            if trait == 'guardian' and random.random() < 0.22:
                return self._elite_guardian_action()
        
        # 未预选意图时的兜底随机选择
        actions = []
        if self.hp > self.max_hp * 0.3:
            actions.append('attack')
        else:
            if random.random() < 0.65:
                actions.append('attack')
            else:
                actions.append('defend')
        if getattr(self, 'special_skill', False) and random.random() < 0.35:
            actions.append('special')
        chosen = random.choice(actions) if actions else 'attack'
        if chosen == 'defend':
            return self._normal_defend_action()
        if chosen == 'special':
            return self._normal_special_action(player)
        return self._normal_attack_action(player)
    
    def _boss_ai(self, player):
        """BOSS专属AI：通用技能 + 类型专属技能/被动"""
        import random
        from utils import random_range
        
        archetype = self._ensure_boss_archetype()
        self.update_boss_phase()
        phase = getattr(self, 'boss_phase', 1) or 1
        hp_ratio = self.hp / self.max_hp
        actions = []
        
        # 基础攻击（始终可用）
        actions.append(('attack', 26, f"{self.name} 挥出重击"))
        
        # 技能1：狂暴打击 - 高伤害单体攻击
        actions.append(('boss_rage', 28, f"{self.name} 蓄力发动狂暴打击！"))
        
        # 技能2：暗影诅咒 - 降低玩家攻击力
        actions.append(('boss_curse', 22, f"{self.name} 施放暗影诅咒！"))
        
        # 技能3：生命汲取 - 伤害玩家并恢复自身HP
        actions.append(('boss_drain', 22, f"{self.name} 发动生命汲取！"))
        
        # 技能4：护盾壁垒 - 获得护盾并提升防御（血量低于50%时）
        if hp_ratio < 0.5:
            actions.append(('boss_shield', 15, f"{self.name} 召唤护盾壁垒！"))
        
        # 技能5：狂暴模式 - 血量低于40%时大幅提升攻击（一次性）
        if hp_ratio < 0.4 and not getattr(self, '_enraged', False):
            actions.append(('boss_enrage', 10, f"{self.name} 进入狂暴模式！"))
        
        # 技能6：中毒吐息 - 使玩家中毒
        if random.random() < 0.3:
            actions.append(('boss_poison', 15, f"{self.name} 喷吐毒雾！"))

        # ===== 类型专属技能 =====
        if archetype == 'dragon':
            actions.append(('boss_dragon_breath', 24 if hp_ratio >= 0.5 else 32,
                            f"{self.name} 喷吐灼热龙息！"))
            if hp_ratio < 0.6:
                actions.append(('boss_dragon_roar', 16, f"{self.name} 发出震天龙吼！"))
        elif archetype == 'giant':
            actions.append(('boss_giant_quake', 26, f"{self.name} 撼动大地发动地裂震击！"))
            actions.append(('boss_giant_boulder', 18, f"{self.name} 投掷巨石并架起防御！"))
        elif archetype == 'demon':
            actions.append(('boss_demon_inferno', 25, f"{self.name} 召唤地狱烈焰！"))
            if hp_ratio < 0.5 and not getattr(self, '_demon_pact_used', False):
                actions.append(('boss_demon_pact', 14, f"{self.name} 献祭生命签订恶魔契约！"))
        elif archetype == 'king':
            actions.append(('boss_king_stomp', 25, f"{self.name} 发动王者践踏！"))
            if hp_ratio < 0.5 and not getattr(self, '_king_roar_used', False):
                actions.append(('boss_king_roar', 18, f"{self.name} 发出王者咆哮，驱散负面状态！"))
        
        # 随机选择(阶段2/3提高非普攻技能权重)
        weighted = []
        for act, weight, msg in actions:
            if phase == 2 and act != 'attack':
                weight = max(1, int(weight * 1.25))
            elif phase >= 3 and act != 'attack':
                weight = max(1, int(weight * 1.5))
            weighted.extend([act] * weight)
        chosen_action = random.choice(weighted)
        
        # 找到对应消息
        chosen_msg = next(m for a, w, m in actions if a == chosen_action)
        
        if chosen_action == 'attack':
            damage = int(self.get_attack_power() * 1.25)
            actual_damage, elem_parts = self._deal_attack_damage(player, damage)
            elem_text = self._format_element_suffix(elem_parts)
            return 'attack', {'damage': actual_damage}, f"{chosen_msg} 对 {player.name} 造成 {actual_damage} 点伤害{elem_text}"
        
        elif chosen_action == 'boss_rage':
            damage = int(self.get_attack_power() * 1.9)
            actual_damage, elem_parts = self._deal_attack_damage(player, damage)
            elem_text = self._format_element_suffix(elem_parts)
            return 'special', {'damage': actual_damage, 'skill': 'rage'}, f"{chosen_msg} 对 {player.name} 造成 {actual_damage} 点重创伤害{elem_text}！"
        
        elif chosen_action == 'boss_curse':
            player.add_status('atk_down', 30, 3, '诅咒')
            damage = int(self.get_attack_power() * 0.5)
            actual_damage, elem_parts = self._deal_attack_damage(player, damage)
            elem_text = self._format_element_suffix(elem_parts)
            return 'special', {'damage': actual_damage, 'skill': 'curse'}, f"{chosen_msg} {player.name} 攻击力下降30%，持续3回合，受到 {actual_damage} 点伤害{elem_text}"
        
        elif chosen_action == 'boss_drain':
            damage = int(self.get_attack_power() * 1.45)
            actual_damage, elem_parts = self._deal_attack_damage(player, damage)
            heal_amt = int(actual_damage * 0.6)
            self.heal(heal_amt)
            elem_text = self._format_element_suffix(elem_parts)
            return 'special', {'damage': actual_damage, 'heal': heal_amt, 'skill': 'drain'}, \
                   f"{chosen_msg} 对 {player.name} 造成 {actual_damage} 伤害{elem_text}并恢复 {heal_amt} HP"
        
        elif chosen_action == 'boss_shield':
            shield_amt = self.gain_shield(int(self.max_hp * 0.18))
            self.add_status('def_up', 45, 4, '壁垒')
            return 'special', {'shield': shield_amt, 'skill': 'shield'}, \
                   f"{chosen_msg} 获得 {shield_amt} 护盾，防御提升45%"
        
        elif chosen_action == 'boss_enrage':
            self._enraged = True
            self.add_status('atk_up', 60, 999, '狂暴')
            return 'special', {'skill': 'enrage'}, \
                   f"{chosen_msg} 攻击力永久提升60%！"
        
        elif chosen_action == 'boss_poison':
            poison_dmg = max(1, int(self.attack * 0.35))
            player.add_status('poison', poison_dmg, 3, '毒雾')
            return 'special', {'skill': 'poison', 'poison': poison_dmg}, \
                   f"{chosen_msg} {player.name} 中毒，每回合 {poison_dmg} 伤害"

        # ===== 类型专属技能效果 =====
        elif chosen_action == 'boss_dragon_breath':
            damage = int(self.get_attack_power() * 1.6)
            actual_damage, elem_parts = self._deal_attack_damage(player, damage)
            elem_text = self._format_element_suffix(elem_parts)
            burn = max(4, int(self.attack * 0.3))
            if player.is_alive:
                player.add_status('poison', burn, 3, '龙息灼烧')
            return 'special', {'damage': actual_damage, 'skill': 'dragon_breath', 'poison': burn}, \
                   f"{chosen_msg} 对 {player.name} 造成 {actual_damage} 点伤害{elem_text}并附加灼烧（每回合 {burn} 点，持续3回合）"

        elif chosen_action == 'boss_dragon_roar':
            damage = int(self.get_attack_power() * 1.1)
            actual_damage, elem_parts = self._deal_attack_damage(player, damage)
            elem_text = self._format_element_suffix(elem_parts)
            if player.is_alive:
                player.add_status('atk_down', 25, 2, '龙威')
            return 'special', {'damage': actual_damage, 'skill': 'dragon_roar'}, \
                   f"{chosen_msg} 对 {player.name} 造成 {actual_damage} 点伤害{elem_text}，攻击力下降25%（持续2回合）"

        elif chosen_action == 'boss_giant_quake':
            damage = int(self.get_attack_power() * 1.8)
            actual_damage, elem_parts = self._deal_attack_damage(player, damage)
            elem_text = self._format_element_suffix(elem_parts)
            if player.is_alive:
                player.add_status('def_down', 25, 2, '地裂')
            extra = ''
            if (player.is_alive and not getattr(self, '_giant_stun_used', False)
                    and random.random() < 0.2):
                self._giant_stun_used = True
                player.add_status('stun', 1, 1, '震晕')
                extra = '，并将你震晕1回合'
            return 'special', {'damage': actual_damage, 'skill': 'giant_quake'}, \
                   f"{chosen_msg} 对 {player.name} 造成 {actual_damage} 点伤害{elem_text}，防御力下降25%（持续2回合）{extra}"

        elif chosen_action == 'boss_giant_boulder':
            damage = int(self.get_attack_power() * 1.3)
            actual_damage, elem_parts = self._deal_attack_damage(player, damage)
            elem_text = self._format_element_suffix(elem_parts)
            self.add_status('def_up', 30, 3, '巨石防御')
            return 'special', {'damage': actual_damage, 'skill': 'giant_boulder'}, \
                   f"{chosen_msg} 对 {player.name} 造成 {actual_damage} 点伤害{elem_text}，自身防御提升30%（持续2回合）"

        elif chosen_action == 'boss_demon_inferno':
            damage = int(self.get_attack_power() * 1.5)
            actual_damage, elem_parts = self._deal_attack_damage(player, damage)
            elem_text = self._format_element_suffix(elem_parts)
            burn = max(4, int(self.attack * 0.35))
            if player.is_alive:
                player.add_status('poison', burn, 3, '地狱烈焰')
            heal_amt = int(actual_damage * 0.35)
            if heal_amt > 0:
                self.heal(heal_amt)
            return 'special', {'damage': actual_damage, 'heal': heal_amt, 'skill': 'demon_inferno'}, \
                   f"{chosen_msg} 对 {player.name} 造成 {actual_damage} 点伤害{elem_text}并附加灼烧，恢复 {heal_amt} HP"

        elif chosen_action == 'boss_demon_pact':
            self._demon_pact_used = True
            cost = max(1, int(self.hp * 0.1))
            self.hp = max(1, self.hp - cost)
            self.add_status('atk_up', 35, 999, '恶魔契约')
            shield_amt = self.gain_shield(max(1, int(self.max_hp * 0.15)))
            return 'special', {'skill': 'demon_pact', 'shield': shield_amt, 'cost': cost}, \
                   f"{chosen_msg} 献祭 {cost} 点生命，攻击力永久提升35%，获得 {shield_amt} 点护盾"

        elif chosen_action == 'boss_king_stomp':
            damage = int(self.get_attack_power() * 1.7)
            actual_damage, elem_parts = self._deal_attack_damage(player, damage)
            elem_text = self._format_element_suffix(elem_parts)
            if player.is_alive:
                player.add_status('atk_down', 20, 2, '王者威压')
            return 'special', {'damage': actual_damage, 'skill': 'king_stomp'}, \
                   f"{chosen_msg} 对 {player.name} 造成 {actual_damage} 点伤害{elem_text}，攻击力下降20%（持续2回合）"

        elif chosen_action == 'boss_king_roar':
            self._king_roar_used = True
            self.buffs = [b for b in self.buffs
                          if b['type'] not in ('poison', 'stun', 'atk_down', 'def_down')]
            self.stunned = self.has_status('stun')
            self.add_status('atk_up', 30, 4, '王者咆哮')
            self.add_status('def_up', 30, 4, '王者咆哮')
            damage = int(self.get_attack_power() * 1.2)
            actual_damage, elem_parts = self._deal_attack_damage(player, damage)
            elem_text = self._format_element_suffix(elem_parts)
            return 'special', {'damage': actual_damage, 'skill': 'king_roar'}, \
                   f"{chosen_msg} 驱散负面状态并提升攻防30%（持续3回合），对 {player.name} 造成 {actual_damage} 点伤害{elem_text}"
        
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
        
        # 纯数字后缀素材(如 formunknown5 / page999): 保留序号并翻译基础词, 避免露出原始文件名
        if prefix.isdigit():
            return f"{ENEMY_NAME_MAP[longest_match]}·{prefix}"
        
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
    elif 'diablo' in base_name_lower or 'belfagel' in base_name_lower or 'nyarlathotep' in base_name_lower:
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
    elif 'ogre' in base_name_lower:
        difficulty = 1.6
    elif 'basilisk' in base_name_lower:
        difficulty = 1.4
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

        try:
            from data.monster_pack import (build_monster_pack_config,
                                           is_excluded_monster_pack_image)
            if is_excluded_monster_pack_image(image_name):
                continue
            pack_config = build_monster_pack_config(image_name)
        except Exception:
            pack_config = None
        if pack_config is not None:
            config[image_name] = pack_config
            continue

        name = generate_enemy_name(image_name)
        stats = calculate_enemy_stats(image_name)

        config[image_name] = {
            'name': name,
            **stats,
        }

    # 扫描 enemies/BOSS 子目录：该目录下的素材全部作为 BOSS 模板
    boss_dir = os.path.join(enemy_dir, 'BOSS')
    if os.path.isdir(boss_dir):
        for filename in os.listdir(boss_dir):
            if filename.lower().endswith('.bmp'):
                image_name = filename.replace('.bmp', '')
            elif filename.lower().endswith('.png'):
                image_name = filename.replace('.png', '')
            else:
                continue
            try:
                from data.boss_pack import build_boss_pack_config
                boss_config = build_boss_pack_config(image_name)
            except Exception:
                boss_config = None
            if boss_config is None:
                name = generate_enemy_name(image_name)
                stats = calculate_enemy_stats(image_name)
                boss_config = {'name': name, **stats}
            config[image_name] = boss_config

    return config

ENEMY_CONFIG = discover_enemies()

# 难度设置对敌人属性与奖励的倍率
DIFFICULTY_MODIFIERS = {
    'easy':      {'enemy_stat': 0.80, 'enemy_exp': 1.00, 'enemy_gold': 1.00, 'player_exp': 1.15, 'player_gold': 1.10},
    'normal':    {'enemy_stat': 1.00, 'enemy_exp': 1.00, 'enemy_gold': 1.00, 'player_exp': 1.00, 'player_gold': 1.00},
    'hard':      {'enemy_stat': 1.40, 'enemy_exp': 1.00, 'enemy_gold': 1.00, 'player_exp': 1.35, 'player_gold': 1.30},
    'nightmare': {'enemy_stat': 1.75, 'enemy_exp': 1.00, 'enemy_gold': 1.00, 'player_exp': 1.60, 'player_gold': 1.55},
    'torment':   {'enemy_stat': 2.20, 'enemy_exp': 1.00, 'enemy_gold': 1.00, 'player_exp': 2.00, 'player_gold': 2.00},
}

# 保底机制配置
FALLBACK_CONFIG = {
    'low_hp_threshold': 0.3,    # 低血量阈值（30%以下触发保底）
    'low_hp_reduction': 0.88,   # 低血量时敌人属性基础降低12%，血量越低降低越多
    'consecutive_defeat_limit': 2,  # 连续失败次数限制
    'defeat_reduction': 0.85,   # 连续失败时敌人属性降低15%
    'no_drop_grace': 3,         # 连续无掉落的宽松次数
    'drop_guarantee_chance': 0.7,  # 保底掉落概率
}


def calculate_floor_multiplier(floor):
    """计算普通敌人属性楼层倍率。

    怪物属性需跟上玩家攻击/防御成长, 因此前期每层线性提升 82%,
    20 层后转为较缓的线性成长, 避免无尽模式数值失控。
    """
    floor = max(1, floor)
    if floor <= 20:
        return 1.0 + 0.82 * (floor - 1)
    return 1.0 + 0.82 * 19 + (floor - 20) * 0.50


def calculate_defense_multiplier(floor):
    """计算防御独立成长倍率。

    防御在减伤公式 100/(100+防御) 中收益递减, 若与生命/攻击同倍率线性增长,
    高层会把玩家伤害压到 20%~35%, 导致战斗回合数失控。因此防御采用更缓的
    独立曲线: 20 层内每层 +0.20, 20 层后每层 +0.12。
    """
    floor = max(1, floor)
    if floor <= 20:
        return 1.0 + 0.20 * (floor - 1)
    return 1.0 + 0.20 * 19 + (floor - 20) * 0.12


def calculate_reward_multiplier(floor):
    """计算战斗经验/金币楼层倍率(温和增长, 避免升级过快)"""
    floor = max(1, floor)
    if floor <= 20:
        return 1.0 + 0.20 * (floor - 1)
    return 1.0 + 0.20 * 19 + (floor - 20) * 0.12


def calculate_boss_multiplier(floor):
    """计算BOSS属性倍率(以普通敌人倍率为基准, BOSS强度系数0.54)"""
    return calculate_floor_multiplier(floor) * 0.54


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
    
    # 低血量保底：血量越低，敌人削弱越多
    if player and hasattr(player, 'hp') and hasattr(player, 'max_hp'):
        hp_ratio = player.hp / max(1, player.max_hp)
        if hp_ratio < config['low_hp_threshold']:
            severity = 1 - (hp_ratio / config['low_hp_threshold'])
            hp_reduction = max(0.5, config['low_hp_reduction'] - 0.15 * severity)
            modifier *= hp_reduction
    
    # 连续失败保底：连败越多，敌人削弱越多
    if consecutive_defeats >= config['consecutive_defeat_limit']:
        defeat_severity = min(1.0, (consecutive_defeats - config['consecutive_defeat_limit'] + 1) * 0.1)
        defeat_reduction = max(0.5, config['defeat_reduction'] - 0.10 * defeat_severity)
        modifier *= defeat_reduction
    
    return base_multiplier * modifier


def get_player_level_scale(player, floor, max_bonus=0.50):
    """玩家等级高于当前层预期等级时, 敌人获得适度成长(封顶 max_bonus)。

    避免高等级/刷级玩家碾压当前层怪物; 玩家等级正常或偏低时不加成。
    """
    if not player or not hasattr(player, 'level'):
        return 1.0
    expected = max(1.0, floor * 1.5)
    ratio = player.level / expected
    if ratio <= 1.2:
        return 1.0
    return 1.0 + min(max_bonus, (ratio - 1.2) * 0.35)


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


def calculate_player_combat_power(player):
    """评估单个角色的综合战力（整数）。

    综合攻击/元素附伤/暴击连击等输出属性与生命/防御/闪避/速度等生存属性，
    用于敌人难度的动态评估，避免强力装备导致难度失衡。
    """
    if player is None:
        return 0
    try:
        atk = max(1.0, float(getattr(player, 'attack', 1) or 1))
        defense = max(0.0, float(getattr(player, 'defense', 0) or 0))
        max_hp = max(1.0, float(getattr(player, 'max_hp', 1) or 1))
        speed = max(0.0, float(getattr(player, 'speed', 0) or 0))
    except (TypeError, ValueError):
        return 0
    # 元素附伤：普攻与物理技能每击附加的总元素伤害
    elem_total = 0.0
    if hasattr(player, 'get_total_element_dmg'):
        try:
            elem_total = float(sum((player.get_total_element_dmg() or {}).values()))
        except Exception:
            elem_total = 0.0
    # 百分比类天赋折算为等效攻击倍率
    rate_bonus = 0.0
    if hasattr(player, 'get_talent_rate'):
        for stat_name, weight in (('crit_rate', 0.7), ('double_strike_chance', 0.5),
                                  ('execute_threshold', 0.4), ('lifesteal', 0.6)):
            try:
                rate_bonus += float(player.get_talent_rate(stat_name)) * weight
            except Exception:
                pass
    attack_score = (atk + elem_total) * (1.0 + min(1.5, max(0.0, rate_bonus)))
    # 有效生命：生命 × 防御减伤换算 × 闪避/速度减伤
    ehp = max_hp * (1.0 + defense / 100.0)
    if hasattr(player, 'get_dodge_rate'):
        try:
            ehp *= (1.0 + min(0.5, max(0.0, float(player.get_dodge_rate()))) * 0.5)
        except Exception:
            pass
    if hasattr(player, 'get_speed_damage_reduction'):
        try:
            ehp *= (1.0 + max(0.0, float(player.get_speed_damage_reduction())))
        except Exception:
            pass
    return int(round(attack_score * (ehp ** 0.5)))


def calculate_party_combat_power(players=None, fallback_player=None):
    """队伍总战力：存活成员战力之和；无队伍数据时回退到单个玩家。"""
    total = 0
    if isinstance(players, dict):
        for member in players.values():
            if member is None:
                continue
            if hasattr(member, 'is_dead') and member.is_dead():
                continue
            total += calculate_player_combat_power(member)
    if total <= 0 and fallback_player is not None:
        total = calculate_player_combat_power(fallback_player)
    return total


def calculate_enemy_combat_power(enemy):
    """评估敌人综合战力：攻击 × √(生命 × 防御减伤换算)，与玩家战力同口径便于对比。"""
    if enemy is None:
        return 0
    try:
        atk = max(1.0, float(getattr(enemy, 'attack', 1) or 1))
        defense = max(0.0, float(getattr(enemy, 'defense', 0) or 0))
        max_hp = max(1.0, float(getattr(enemy, 'max_hp', 1) or 1))
    except (TypeError, ValueError):
        return 0
    return int(round(atk * ((max_hp * (1.0 + defense / 100.0)) ** 0.5)))


def get_expected_power_for_floor(floor):
    """当前层数下的预期队伍战力（按常规等级 + 该层常规装备水平的实测中位数拟合）。

    拟合基准：1 层约 1300、5 层约 4340、10 层约 7300、20 层约 12300、30 层约 16600。
    """
    floor = max(1, int(floor or 1))
    return max(1.0, 1300.0 * (floor ** 0.75))


def get_player_power_scale(player=None, floor=1, party=None, max_scale=3.0, min_scale=0.88):
    """按「队伍战力 / 当前层预期战力」计算敌人属性倍率系数。

    战力高于当前层预期时按 ratio**0.7 提升（普通敌人封顶 ×3.0），使敌人有效战力
    随玩家战力同步增长，解决强力装备在 10 层后碾压怪物的问题；
    战力不足时仅温和削弱到 min_scale，避免越级无脑通关。
    """
    power = calculate_party_combat_power(party, fallback_player=player)
    if power <= 0:
        return 1.0
    expected = get_expected_power_for_floor(floor)
    ratio = power / expected
    if ratio <= 1.0:
        return max(min_scale, 1.0 - (1.0 - ratio) * 0.35)
    return min(max_scale, ratio ** 0.7)


def get_power_rating(player=None, floor=1, party=None):
    """返回战力评估详情：{'power','expected','ratio','scale','label'}，供 UI 与战斗日志展示。"""
    power = calculate_party_combat_power(party, fallback_player=player)
    expected = get_expected_power_for_floor(floor)
    ratio = power / expected if expected > 0 else 1.0
    scale = get_player_power_scale(player, floor, party=party)
    if ratio >= 1.6:
        label = '碾压'
    elif ratio >= 1.2:
        label = '强大'
    elif ratio >= 0.85:
        label = '均衡'
    elif ratio >= 0.6:
        label = '吃力'
    else:
        label = '危险'
    return {
        'power': power,
        'expected': int(expected),
        'ratio': ratio,
        'scale': scale,
        'label': label,
    }


def assign_enemy_elements(enemy, mode='normal'):
    """为敌人随机分配元素：普通1个、精英2个、BOSS 2-3个（互不重复，保留已有元素）。"""
    if enemy is None:
        return []
    existing = [e for e in (getattr(enemy, 'elements', None) or []) if e in ENEMY_ELEMENTS]
    if mode == 'boss':
        count = random.randint(2, 3)
    elif mode == 'elite':
        count = 2
    else:
        count = 1
    if len(existing) >= count:
        enemy.elements = existing[:count]
        return enemy.elements
    pool = [e for e in ENEMY_ELEMENTS if e not in existing]
    need = min(count - len(existing), len(pool))
    enemy.elements = existing + random.sample(pool, need)
    return enemy.elements


def create_enemy_by_config(image_name, floor=1, difficulty='normal', player=None, consecutive_defeats=0, party=None):
    """根据配置创建敌人，属性随层数、难度与玩家战力动态调整
    
    Args:
        image_name: 敌人图像名称
        floor: 当前楼层
        difficulty: 难度等级
        player: 玩家对象（用于保底机制）
        consecutive_defeats: 连续失败次数
        party: 队伍角色字典（联机时传入全部队员，用于战力评估）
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
    # 战力评估：按玩家战力与层数预期之比提升敌人强度，使敌人有效战力跟随玩家战力增长
    power_scale = get_player_power_scale(player, floor, party=party)
    power_hp_mult = power_scale
    power_atk_mult = power_scale ** 0.8
    power_def_mult = power_scale ** 0.4
    power_spd_mult = power_scale ** 0.3
    power_reward_mult = 1.0 + min(1.2, max(0.0, power_scale - 1.0) * 0.5)
    
    diff_mod = DIFFICULTY_MODIFIERS.get(difficulty, DIFFICULTY_MODIFIERS['normal'])
    stat_mult = diff_mod['enemy_stat'] * level_scale
    exp_mult = diff_mod['enemy_exp']
    gold_mult = diff_mod['enemy_gold']
    
    # 普通敌人基础属性设置软上限, 避免少数精英模板(如巨人/法师)在高层倍率下过于离谱
    base_hp = min(config['max_hp'], 250)
    base_atk = min(config['attack'], 40)
    base_def = min(config['defense'], 24)
    # 防御使用独立成长曲线(同时受保底机制影响), 避免高层防御减免吞噬玩家技能伤害
    defense_multiplier = apply_fallback_modifier(calculate_defense_multiplier(floor), player, consecutive_defeats)
    
    enemy = Enemy(
        name=config['name'],
        max_hp=int(base_hp * floor_multiplier * stat_mult * power_hp_mult),
        attack=int(base_atk * floor_multiplier * stat_mult * power_atk_mult),
        defense=int(base_def * defense_multiplier * stat_mult * power_def_mult),
        speed=int(config['speed'] * floor_multiplier * diff_mod['enemy_stat'] * power_spd_mult),
        exp_reward=int(config['exp_reward'] * reward_multiplier * level_scale * exp_mult * power_reward_mult),
        gold_reward=int(config['gold_reward'] * reward_multiplier * level_scale * gold_mult * power_reward_mult),
        image_name=image_name,
        floor_min=config['floor_min'],
        floor_max=config['floor_max']
    )
    enemy.level = floor
    enemy.difficulty = difficulty
    enemy.power_scale = power_scale
    # 中高层敌人获得元素抗性，抑制多元素装备的碾压
    elem_resist = min(25, max(0, (floor - 3) * 2))
    if elem_resist > 0:
        enemy.element_resist = {k: elem_resist for k in enemy.element_resist}
    # 普通怪物随机拥有1个元素(精英化后补足为2个)
    assign_enemy_elements(enemy, 'normal')
    # 多数敌人拥有特殊技能(弱小的史莱姆/蝙蝠等除外)
    if config['exp_reward'] >= 80:
        enemy.special_skill = True
    return enemy

# BOSS专属敌人关键词(不作为普通小怪随机出现)
BOSS_KEYWORDS = ['king', 'lord', 'god', 'titan', 'dragon', 'diablo', 'gigas', 'behemoth', 'belfagel']
try:
    from data.monster_pack import MONSTER_PACK_BOSS_STEMS
    BOSS_KEYWORDS = BOSS_KEYWORDS + [
        stem.lower() for stem in sorted(MONSTER_PACK_BOSS_STEMS)
        if stem.lower() not in BOSS_KEYWORDS
    ]
except Exception:
    pass
try:
    from settings import PATHS as _PATHS
    _boss_dir = os.path.join(_PATHS['ENEMIES'], 'BOSS')
    if os.path.isdir(_boss_dir):
        for _filename in os.listdir(_boss_dir):
            if _filename.lower().endswith(('.png', '.bmp')):
                _stem = os.path.splitext(_filename)[0].lower()
                if _stem not in BOSS_KEYWORDS:
                    BOSS_KEYWORDS.append(_stem)
except Exception:
    pass


def get_random_enemy(floor=1, difficulty='normal', player=None, consecutive_defeats=0, party=None,
                     region_id=None):
    """根据层数与难度随机生成敌人(仅从普通敌人中抽取, BOSS模板不出现在普通战斗中)

    传入 region_id 时从地区专属敌人池抽取，并把地区主题元素绑定到敌人。
    """
    import random
    region_pool = []
    if region_id and region_id != 'main':
        try:
            from world_map import get_region_enemy_pool
            region_pool = [img for img in get_region_enemy_pool(region_id) if img in ENEMY_CONFIG]
        except Exception:
            region_pool = []
    if region_pool:
        image_name = random.choice(region_pool)
        enemy = create_enemy_by_config(image_name, floor, difficulty, player, consecutive_defeats, party=party)
        if enemy is not None:
            try:
                from world_map import apply_region_elements_to_enemy
                apply_region_elements_to_enemy(enemy, region_id)
            except Exception:
                pass
        return enemy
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
    return create_enemy_by_config(image_name, floor, difficulty, player, consecutive_defeats, party=party)


def get_boss_enemy(floor=1, difficulty='normal', player=None, consecutive_defeats=0, party=None,
                   image_name=None):
    """根据层数与难度生成BOSS敌人

    image_name 传入时强制使用指定敌人模板(用于地区小BOSS等定制BOSS)。
    """
    import random
    
    if image_name and image_name in ENEMY_CONFIG:
        config = ENEMY_CONFIG.get(image_name, {})
    else:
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
    # 攻击倍率略低于生命倍率, 并在上一轮基础上小幅回调(0.50→0.47), 缓解高层BOSS对防御型职业的压制
    boss_attack_multiplier = boss_multiplier * (0.47 / 0.6)
    reward_multiplier = calculate_reward_multiplier(floor)
    # 玩家等级高于当前层预期等级时, BOSS也获得适度成长
    level_scale = get_player_level_scale(player, floor, max_bonus=0.45)
    # 战力评估：玩家战力高于当前层预期时，BOSS 同样获得额外强度（封顶略低于普通敌人）
    power_scale = get_player_power_scale(player, floor, party=party, max_scale=2.6)
    power_hp_mult = power_scale
    power_atk_mult = power_scale ** 0.75
    power_def_mult = power_scale ** 0.35
    power_spd_mult = power_scale ** 0.25
    power_reward_mult = 1.0 + min(1.0, max(0.0, power_scale - 1.0) * 0.5)
    
    diff_mod = DIFFICULTY_MODIFIERS.get(difficulty, DIFFICULTY_MODIFIERS['normal'])
    stat_mult = diff_mod['enemy_stat'] * level_scale
    exp_mult = diff_mod['enemy_exp']
    gold_mult = diff_mod['enemy_gold']
    
    # 部分BOSS配置偏弱/偏强, 通过基准下限与软上限统一BOSS强度区间
    # 强化BOSS生命/攻击/防御基准, 让BOSS战更有压迫感
    base_hp = min(max(config.get('max_hp', 50), 340), 540)
    base_atk = min(max(config.get('attack', 10), 44), 58)
    base_def = min(max(config.get('defense', 5), 32), 40)
    # BOSS防御同样走独立曲线(在普通防御曲线基础上 ×1.22), 不再与生命同倍率膨胀
    boss_defense_multiplier = apply_fallback_modifier(calculate_defense_multiplier(floor), player, consecutive_defeats) * 1.22
    
    boss = Enemy(
        name=f"BOSS - {config.get('name', image_name)}",
        max_hp=int(base_hp * boss_multiplier * stat_mult * power_hp_mult),
        attack=int(base_atk * boss_attack_multiplier * stat_mult * power_atk_mult),
        defense=int(base_def * boss_defense_multiplier * stat_mult * power_def_mult),
        speed=int(config.get('speed', 5) * boss_multiplier * 0.8 * diff_mod['enemy_stat'] * power_spd_mult),
        exp_reward=int(config.get('exp_reward', 50) * reward_multiplier * 3 * level_scale * exp_mult * power_reward_mult),
        gold_reward=int(config.get('gold_reward', 20) * reward_multiplier * 3 * level_scale * gold_mult * power_reward_mult),
        image_name=image_name,
        floor_min=config.get('floor_min', 1),
        floor_max=config.get('floor_max', 20),
        is_boss=True
    )
    boss.level = floor
    boss.difficulty = difficulty
    boss.power_scale = power_scale
    boss.special_skill = True
    # 确定BOSS类型并赋予类型专属被动（龙鳞/荆棘/吸血/再生）
    boss.boss_archetype = get_boss_archetype(image_name, config.get('name', image_name))
    boss._ensure_boss_archetype()
    # BOSS拥有更高的元素抗性，避免多元素爆发直接融化
    boss_resist = min(45, 15 + floor * 2)
    boss.element_resist = {k: boss_resist for k in boss.element_resist}
    # BOSS固定拥有2-3个元素
    assign_enemy_elements(boss, 'boss')
    
    return boss