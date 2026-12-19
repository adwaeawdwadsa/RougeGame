# -*- coding: utf-8 -*-
"""成就系统
复用 events.EventSystem，对事件进行检查并在达成条件时解锁成就。
成就持久化：保存在 saves/achievements.json（跨存档全局）
"""
import json
import os
import time as _t
from events import EventType, EventSystem
from settings import DATA_DIR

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
        'track_key': lambda data: 1 if data and data.get('rarity') in ('rare', 'epic', 'legendary') else 0,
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
]

ACHIEVEMENT_BY_ID = {a['id']: a for a in ACHIEVEMENTS}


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
        if not os.path.exists(SAVE_PATH):
            self.progress = {}
            self.unlocked = {}
            return
        try:
            with open(SAVE_PATH, 'r', encoding='utf-8') as f:
                data = json.load(f)
            self.progress = dict(data.get('progress', {}))
            self.unlocked = dict(data.get('unlocked', {}))
        except Exception:
            self.progress = {}
            self.unlocked = {}

    def save(self):
        d = os.path.dirname(SAVE_PATH)
        if not os.path.exists(d):
            os.makedirs(d, exist_ok=True)
        try:
            with open(SAVE_PATH, 'w', encoding='utf-8') as f:
                json.dump({'progress': self.progress, 'unlocked': self.unlocked},
                          f, ensure_ascii=False, indent=2)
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
                    self.pending_notifications.append((a['name'], a['desc']))
            self.save()
        elif progress_changed:
            # 每个游戏事件最多写一次，未解锁的进度也不会在退出后丢失
            self.save()

        return unlocked_this_tick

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
            results.append({
                **a,
                'current': prog if target else ('✓' if unlocked else ''),
                'target': target if target else '达成',
                'unlocked': unlocked,
                'unlocked_at': unlocked_at,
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
