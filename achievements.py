# -*- coding: utf-8 -*-
"""成就系统
复用 events.EventSystem，对事件进行检查并在达成条件时解锁成就。
成就持久化：保存在 saves/achievements.json（每局新游戏开始时重置）
"""
import json
import os
import time as _t
from events import EventType, EventSystem
from settings import DATA_DIR
from utils import atomic_write_json

SAVE_PATH = os.path.join(DATA_DIR, 'saves', 'achievements.json')


# =========================================================
# 成就定义
# =========================================================
# target: 目标值；reward: 解锁时给予玩家的奖励描述（仅显示）
ACHIEVEMENTS = [
    # ===== 击杀类 =====
    {
        'id': 'first_blood',
        'name': '初次猎杀',
        'desc': '击败第一个敌人',
        'category': '击杀',
        'event': EventType.BATTLE_VICTORY,
        'target': 1,
        'track_key': lambda data: 1,  # 每次 BATTLE_VICTORY +1
    },
    {
        'id': 'killer_10',
        'name': '小试牛刀',
        'desc': '累计击败 10 个敌人',
        'category': '击杀',
        'event': EventType.BATTLE_VICTORY,
        'target': 10,
        'track_key': lambda data: 1,
    },
    {
        'id': 'killer_50',
        'name': '屠魔行者',
        'desc': '累计击败 50 个敌人',
        'category': '击杀',
        'event': EventType.BATTLE_VICTORY,
        'target': 50,
        'track_key': lambda data: 1,
    },
    {
        'id': 'boss_slayer_first',
        'name': '屠龙勇士',
        'desc': '击败第一个 BOSS',
        'category': '击杀',
        'event': EventType.BATTLE_VICTORY,
        'target': 1,
        'track_key': lambda data: 1 if data and data.get('is_boss') else 0,
    },
    {
        'id': 'boss_slayer_5',
        'name': 'BOSS终结者',
        'desc': '累计击败 5 个 BOSS',
        'category': '击杀',
        'event': EventType.BATTLE_VICTORY,
        'target': 5,
        'track_key': lambda data: 1 if data and data.get('is_boss') else 0,
    },

    # ===== 成长类 =====
    {
        'id': 'level_up_1',
        'name': '新手成长',
        'desc': '升到 2 级',
        'category': '成长',
        'event': EventType.LEVEL_UP,
        'target': 1,  # 升级事件次数
        'track_key': lambda data: 1,
    },
    {
        'id': 'level_5',
        'name': '独当一面',
        'desc': '达到 5 级',
        'category': '成长',
        'event': EventType.LEVEL_UP,
        'target': None,  # 特殊：用 custom_check
        'custom_check': lambda data, player: (player is not None and getattr(player, 'level', 0) >= 5),
    },
    {
        'id': 'level_10',
        'name': '百战老兵',
        'desc': '达到 10 级',
        'category': '成长',
        'event': EventType.LEVEL_UP,
        'target': None,
        'custom_check': lambda data, player: (player is not None and getattr(player, 'level', 0) >= 10),
    },
    {
        'id': 'talent_5',
        'name': '天赋异禀',
        'desc': '学习任意天赋累计 5 级',
        'category': '成长',
        'event': EventType.TALENT_LEARNED,
        'target': 5,
        'track_key': lambda data: int(data.get('level_delta', 0) if data else 0) or 1,
    },
    {
        'id': 'skill_upgrade_10',
        'name': '精通之路',
        'desc': '累计升级技能 10 次',
        'category': '成长',
        'event': EventType.SKILL_UPGRADED,
        'target': 10,
        'track_key': lambda data: 1,
    },

    # ===== 经济类 =====
    {
        'id': 'gold_100',
        'name': '小有积蓄',
        'desc': '累计获得 100 金币',
        'category': '经济',
        'event': EventType.GOLD_GAINED,
        'target': 100,
        'track_key': lambda data: int(data.get('amount', 0) if data else 0),
    },
    {
        'id': 'gold_1000',
        'name': '小富由俭',
        'desc': '累计获得 1000 金币',
        'category': '经济',
        'event': EventType.GOLD_GAINED,
        'target': 1000,
        'track_key': lambda data: int(data.get('amount', 0) if data else 0),
    },
    {
        'id': 'gold_10000',
        'name': '腰缠万贯',
        'desc': '累计获得 10000 金币',
        'category': '经济',
        'event': EventType.GOLD_GAINED,
        'target': 10000,
        'track_key': lambda data: int(data.get('amount', 0) if data else 0),
    },
    {
        'id': 'shop_buy_10',
        'name': '消费达人',
        'desc': '在商店累计购买 10 次',
        'category': '经济',
        'event': EventType.ITEM_BOUGHT,
        'target': 10,
        'track_key': lambda data: 1,
    },

    # ===== 探索类 =====
    {
        'id': 'floor_5',
        'name': '深入险境',
        'desc': '抵达第 5 层',
        'category': '探索',
        'event': EventType.FLOOR_ENTERED,
        'target': None,
        'custom_check': lambda data, player: (data and data.get('floor', 0) >= 5),
    },
    {
        'id': 'floor_10',
        'name': '深渊行者',
        'desc': '抵达第 10 层',
        'category': '探索',
        'event': EventType.FLOOR_ENTERED,
        'target': None,
        'custom_check': lambda data, player: (data and data.get('floor', 0) >= 10),
    },

    # ===== 装备类 =====
    {
        'id': 'equip_rare',
        'name': '稀世珍品',
        'desc': '装备一件稀有或更高品质装备',
        'category': '装备',
        'event': EventType.ITEM_EQUIPPED,
        'target': 1,
        'track_key': lambda data: 1 if data and data.get('rarity') in ('rare', 'epic', 'legendary', 'divine') else 0,
    },
    {
        'id': 'equip_legendary',
        'name': '传说在手',
        'desc': '装备一件传说品质装备',
        'category': '装备',
        'event': EventType.ITEM_EQUIPPED,
        'target': 1,
        'track_key': lambda data: 1 if data and data.get('rarity') == 'legendary' else 0,
    },

    # ===== 符文类 =====
    {
        'id': 'rune_equip_first',
        'name': '符文初启',
        'desc': '装备第一枚符文',
        'category': '符文',
        'event': EventType.RUNE_EQUIPPED,
        'target': 1,
        'track_key': lambda data: 1,
    },
    {
        'id': 'rune_upgrade_5',
        'name': '符文匠人',
        'desc': '累计强化符文 5 次',
        'category': '符文',
        'event': EventType.RUNE_UPGRADED,
        'target': 5,
        'track_key': lambda data: 1,
    },
    {
        'id': 'rune_legendary_equip',
        'name': '传说铭文',
        'desc': '装备一枚传说或神品品质符文',
        'category': '符文',
        'event': EventType.RUNE_EQUIPPED,
        'target': 1,
        'track_key': lambda data: 1 if data and data.get('rarity') in ('legendary', 'divine') else 0,
    },

    # ===== 世界地图 / 地区刷怪类 =====
    {
        'id': 'floor_15',
        'name': '塔巅之外',
        'desc': '抵达第 15 层并解锁世界地图',
        'category': '探索',
        'event': EventType.FLOOR_ENTERED,
        'target': None,
        'custom_check': lambda data, player: (data and data.get('floor', 0) >= 15),
    },
    {
        'id': 'region_travel_first',
        'name': '远行猎手',
        'desc': '首次前往其他地区刷怪',
        'category': '探索',
        'event': EventType.REGION_TRAVEL,
        'target': 1,
        'track_key': lambda data: 1,
    },
    {
        'id': 'region_kill_10',
        'name': '地区清道夫',
        'desc': '在地区中累计击杀 10 只怪物',
        'category': '探索',
        'event': EventType.REGION_KILL,
        'target': 10,
        'track_key': lambda data: 1,
    },
    {
        'id': 'region_milestone_first',
        'name': '里程碑',
        'desc': '首次达成地区击杀里程碑',
        'category': '探索',
        'event': EventType.REGION_MILESTONE,
        'target': 1,
        'track_key': lambda data: 1,
    },

    # ===== 进阶战斗 / 模式 / 重铸与预设类 =====
    {
        'id': 'killer_100',
        'name': '百人斩',
        'desc': '累计击败 100 个敌人',
        'category': '击杀',
        'event': EventType.BATTLE_VICTORY,
        'target': 100,
        'track_key': lambda data: 1,
    },
    {
        'id': 'boss_slayer_10',
        'name': '屠龙宗师',
        'desc': '累计击败 10 个 BOSS',
        'category': '击杀',
        'event': EventType.BATTLE_VICTORY,
        'target': 10,
        'track_key': lambda data: 1 if data and data.get('is_boss') else 0,
    },
    {
        'id': 'combo_15',
        'name': '连击大师',
        'desc': '单场战斗达成 15 连击',
        'category': '击杀',
        'event': EventType.BATTLE_VICTORY,
        'target': None,
        'custom_check': lambda data, player: bool(data and data.get('combo', 0) >= 15),
    },
    {
        'id': 'no_hit_3',
        'name': '无伤连胜',
        'desc': '连续 3 场战斗不受伤害',
        'category': '击杀',
        'event': EventType.BATTLE_VICTORY,
        'target': None,
        'custom_check': lambda data, player: bool(data and data.get('no_hit_streak', 0) >= 3),
    },
    {
        'id': 'floor_20',
        'name': '塔之尽头',
        'desc': '抵达第 20 层',
        'category': '探索',
        'event': EventType.FLOOR_ENTERED,
        'target': None,
        'custom_check': lambda data, player: bool(data and data.get('floor', 0) >= 20),
    },
    {
        'id': 'reforge_first',
        'name': '匠心重铸',
        'desc': '首次重铸装备词条',
        'category': '装备',
        'event': EventType.EQUIPMENT_REFORGED,
        'target': 1,
        'track_key': lambda data: 1,
    },
    {
        'id': 'preset_first',
        'name': '整装待发',
        'desc': '首次保存或读取装备预设',
        'category': '装备',
        'event': EventType.EQUIPMENT_PRESET,
        'target': 1,
        'track_key': lambda data: 1,
    },
    {
        'id': 'rune_reforge_first',
        'name': '符文铭刻',
        'desc': '首次重铸符文词条',
        'category': '符文',
        'event': EventType.RUNE_REFORGED,
        'target': 1,
        'track_key': lambda data: 1,
    },
    {
        'id': 'rune_preset_first',
        'name': '铭文编组',
        'desc': '首次保存或读取符文预设',
        'category': '符文',
        'event': EventType.RUNE_PRESET,
        'target': 1,
        'track_key': lambda data: 1,
    },
    {
        'id': 'bulk_first',
        'name': '仓库整理',
        'desc': '首次批量出售或分解装备',
        'category': '经济',
        'event': EventType.INVENTORY_BULK,
        'target': 1,
        'track_key': lambda data: 1,
    },
    {
        'id': 'endless_first',
        'name': '无尽初探',
        'desc': '完成一次无尽模式对局',
        'category': '探索',
        'event': EventType.RUN_RECORDED,
        'target': 1,
        'track_key': lambda data: 1 if data and data.get('mode') == 'endless' else 0,
    },
    {
        'id': 'daily_first',
        'name': '每日一练',
        'desc': '完成一次每日挑战对局',
        'category': '探索',
        'event': EventType.RUN_RECORDED,
        'target': 1,
        'track_key': lambda data: 1 if data and data.get('mode') == 'daily' else 0,
    },
    {
        'id': 'chaos_first',
        'name': '混沌行者',
        'desc': '完成一次混沌模式对局',
        'category': '探索',
        'event': EventType.RUN_RECORDED,
        'target': 1,
        'track_key': lambda data: 1 if data and data.get('mode') == 'chaos' else 0,
    },
    {
        'id': 'rebirth_first',
        'name': '轮回新生',
        'desc': '完成首次转生',
        'category': '成长',
        'event': EventType.REBIRTH_DONE,
        'target': 1,
        'track_key': lambda data: 1,
    },
]

ACHIEVEMENT_BY_ID = {a['id']: a for a in ACHIEVEMENTS}

# 解锁奖励（实际发放给当前玩家：金币 / 符文碎片）
ACHIEVEMENT_REWARDS = {
    'first_blood': {'gold': 50},
    'killer_10': {'gold': 120},
    'killer_50': {'gold': 300, 'shards': 5},
    'killer_100': {'gold': 600, 'shards': 10},
    'boss_slayer_first': {'gold': 150},
    'boss_slayer_5': {'gold': 400, 'shards': 8},
    'boss_slayer_10': {'gold': 800, 'shards': 15},
    'combo_15': {'gold': 250},
    'no_hit_3': {'gold': 250},
    'level_up_1': {'gold': 50},
    'level_5': {'gold': 150},
    'level_10': {'gold': 400},
    'talent_5': {'gold': 200},
    'skill_upgrade_10': {'gold': 200},
    'rebirth_first': {'gold': 500, 'shards': 10},
    'gold_100': {'gold': 50},
    'gold_1000': {'gold': 100},
    'gold_10000': {'gold': 300, 'shards': 5},
    'shop_buy_10': {'gold': 150},
    'bulk_first': {'gold': 100},
    'floor_5': {'gold': 150},
    'floor_10': {'gold': 300},
    'floor_15': {'gold': 500, 'shards': 8},
    'floor_20': {'gold': 800, 'shards': 12},
    'region_travel_first': {'gold': 150},
    'region_kill_10': {'gold': 200},
    'region_milestone_first': {'gold': 250},
    'endless_first': {'gold': 300, 'shards': 5},
    'daily_first': {'gold': 300, 'shards': 5},
    'chaos_first': {'gold': 500, 'shards': 8},
    'equip_rare': {'gold': 100},
    'equip_legendary': {'gold': 300, 'shards': 3},
    'reforge_first': {'gold': 150},
    'preset_first': {'gold': 120},
    'rune_equip_first': {'gold': 80},
    'rune_upgrade_5': {'gold': 200},
    'rune_legendary_equip': {'gold': 300, 'shards': 5},
    'rune_reforge_first': {'gold': 150},
    'rune_preset_first': {'gold': 120},
}


def get_achievement_reward(achievement_id):
    """返回成就奖励字典副本（金币/符文碎片）。"""
    reward = ACHIEVEMENT_REWARDS.get(achievement_id)
    return dict(reward) if isinstance(reward, dict) else {}


def format_achievement_reward(reward):
    """把奖励字典格式化为显示文本，例如 '金币+150 符文碎片+5'。"""
    if not isinstance(reward, dict) or not reward:
        return ''
    parts = []
    gold = int(reward.get('gold', 0) or 0)
    shards = int(reward.get('shards', 0) or 0)
    if gold > 0:
        parts.append(f"金币+{gold}")
    if shards > 0:
        parts.append(f"符文碎片+{shards}")
    return ' '.join(parts)


# =========================================================
# 管理器：进度 + 解锁
# =========================================================
class AchievementManager:
    _instance = None  # 简单的进程内单例

    @classmethod
    def get(cls):
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def __init__(self):
        self.progress = {}   # {achievement_id: current_value}
        self.unlocked = {}   # {achievement_id: unlock_timestamp (秒)}
        self.pending_notifications = []  # [(name, desc)] 队列，UI 每帧弹出
        self.load()

    # ---------- 持久化 ----------
    def load(self):
        for path in (SAVE_PATH, SAVE_PATH + '.bak'):
            if not os.path.exists(path):
                continue
            try:
                with open(path, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                self.progress = dict(data.get('progress', {}))
                self.unlocked = dict(data.get('unlocked', {}))
                return
            except Exception:
                continue
        self.progress = {}
        self.unlocked = {}

    def save(self, backup=True):
        try:
            atomic_write_json(SAVE_PATH, {
                'progress': self.progress,
                'unlocked': self.unlocked,
            }, backup=backup)
        except Exception:
            pass

    def reset(self):
        """开始新游戏时清空成就进度、解锁状态与待弹出通知，并同步落盘。"""
        self.progress = {}
        self.unlocked = {}
        self.pending_notifications = []
        # 不保留旧进度备份, 避免主文件损坏时从 .bak 恢复出上一局成就
        self.save(backup=False)
        try:
            bak_path = SAVE_PATH + '.bak'
            if os.path.exists(bak_path):
                os.remove(bak_path)
        except Exception:
            pass

    # ---------- 解锁检查 ----------
    def is_unlocked(self, achievement_id):
        return achievement_id in self.unlocked

    def pop_notification(self):
        """UI 每帧调用弹出一个成就解锁通知，先进先出"""
        if self.pending_notifications:
            return self.pending_notifications.pop(0)
        return None

    def handle_event(self, event_type, event_data, player=None):
        """EventSystem 回调：处理事件，更新成就进度；若满足条件则解锁"""
        unlocked_this_tick = []
        progress_changed = False
        for ach in ACHIEVEMENTS:
            aid = ach['id']
            if aid in self.unlocked:
                continue
            if ach['event'] != event_type:
                continue

            value_delta = 0
            custom_ok = False
            if ach.get('custom_check'):
                try:
                    if ach['custom_check'](event_data, player):
                        custom_ok = True
                except Exception:
                    custom_ok = False
                if custom_ok:
                    # 直接解锁
                    self.unlocked[aid] = int(_t.time())
                    self.progress[aid] = ach.get('target') or 1
                    unlocked_this_tick.append(aid)
            else:
                try:
                    value_delta = ach['track_key'](event_data) or 0
                except Exception:
                    value_delta = 0
                if value_delta:
                    progress_changed = True
                    # 进度不允许为负(防御性钳制)
                    cur = max(0, self.progress.get(aid, 0) + value_delta)
                    self.progress[aid] = cur
                    target = ach.get('target', 0) or 0
                    if cur >= target:
                        self.unlocked[aid] = int(_t.time())
                        unlocked_this_tick.append(aid)

        if unlocked_this_tick:
            for aid in unlocked_this_tick:
                a = ACHIEVEMENT_BY_ID.get(aid)
                if a:
                    reward = get_achievement_reward(aid)
                    self._grant_reward(player, reward)
                    reward_text = format_achievement_reward(reward)
                    desc = a['desc']
                    if reward_text:
                        desc = f"{desc}（奖励: {reward_text}）"
                    self.pending_notifications.append((a['name'], desc))
            self.save()
        elif progress_changed:
            # 每个游戏事件最多写一次，未解锁的进度也不会在退出后丢失
            self.save()

        return unlocked_this_tick

    @staticmethod
    def _grant_reward(player, reward):
        """把成就奖励发放到当前玩家（金币/符文碎片）。"""
        if player is None or not isinstance(reward, dict) or not reward:
            return False
        gold = int(reward.get('gold', 0) or 0)
        shards = int(reward.get('shards', 0) or 0)
        if gold <= 0 and shards <= 0:
            return False
        try:
            if gold > 0:
                player.gold = int(getattr(player, 'gold', 0) or 0) + gold
            if shards > 0:
                player.rune_shards = int(getattr(player, 'rune_shards', 0) or 0) + shards
            return True
        except Exception:
            return False

    # ---------- 视图接口 ----------
    def achievements_for_ui(self):
        """返回所有成就加上解锁/进度信息"""
        results = []
        for a in ACHIEVEMENTS:
            aid = a['id']
            prog = self.progress.get(aid, 0)
            target = a.get('target')
            unlocked = aid in self.unlocked
            unlocked_at = self.unlocked.get(aid, 0)
            reward = get_achievement_reward(aid)
            results.append({
                **a,
                'current': prog if target else ('✓' if unlocked else ''),
                'target': target if target else '达成',
                'unlocked': unlocked,
                'unlocked_at': unlocked_at,
                'reward': reward,
                'reward_text': format_achievement_reward(reward),
            })
        return results


# =========================================================
# 把 AchievementManager 接入 EventSystem
# =========================================================
_EVENT_LISTENER_ATTACHED = False


def attach_achievement_listener(achievement_manager=None, event_system=None):
    """在游戏启动时调用一次，使 AchievementManager 自动监听事件"""
    global _EVENT_LISTENER_ATTACHED
    if _EVENT_LISTENER_ATTACHED:
        return
    am = achievement_manager or AchievementManager.get()
    es = event_system or EventSystem.get()

    def _listener(event):
        try:
            am.handle_event(event.event_type, event.data, getattr(event, 'context', None))
        except Exception:
            pass

    # 注册到所有实际 EventType 值（去重，避免别名重复监听）
    for et_val in sorted(set(v for v in vars(EventType).values() if isinstance(v, str) and not v.startswith('_'))):
        es.register_listener(et_val, _listener)

    _EVENT_LISTENER_ATTACHED = True
    return True
