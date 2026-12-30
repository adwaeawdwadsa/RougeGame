import time
import traceback


class EventType:
    PLAYER_ATTACK = 'player_attack'
    PLAYER_SKILL = 'player_skill'
    PLAYER_DEFEND = 'player_defend'
    PLAYER_ESCAPE = 'player_escape'
    PLAYER_LEVEL_UP = 'player_level_up'
    LEVEL_UP = 'player_level_up'  # 别名，兼容成就系统写法
    PLAYER_HEAL = 'player_heal'
    PLAYER_DAMAGED = 'player_damaged'
    PLAYER_DEATH = 'player_death'
    ENEMY_ATTACK = 'enemy_attack'
    ENEMY_DEATH = 'enemy_death'
    BATTLE_START = 'battle_start'
    BATTLE_VICTORY = 'battle_victory'
    BATTLE_DEFEAT = 'battle_defeat'
    FLOOR_CHANGE = 'floor_change'
    FLOOR_ENTERED = 'floor_change'  # 别名
    GOLD_GAIN = 'gold_gain'
    GOLD_GAINED = 'gold_gain'  # 别名
    EXP_GAIN = 'exp_gain'
    EXP_GAINED = 'exp_gain'  # 别名
    ITEM_PICKUP = 'item_pickup'
    ITEM_USE = 'item_use'
    ITEM_BOUGHT = 'item_bought'
    ITEM_EQUIPPED = 'item_equipped'
    ITEM_SOLD = 'item_sold'
    TALENT_LEARNED = 'talent_learned'
    SKILL_UPGRADED = 'skill_upgraded'
    CLASS_ADVANCED = 'class_advanced'
    BOSS_DEFEATED = 'boss_defeated'
    GAME_STARTED = 'game_started'
    GAME_OVER = 'game_over'
    GAME_SAVED = 'game_saved'
    GAME_LOADED = 'game_loaded'
    RANDOM_EVENT = 'random_event'
    ENDING_REACHED = 'ending_reached'
    ACHIEVEMENT_UNLOCKED = 'achievement_unlocked'
    # 符文系统
    RUNE_OBTAINED = 'rune_obtained'
    RUNE_EQUIPPED = 'rune_equipped'
    RUNE_UPGRADED = 'rune_upgraded'
    RUNE_SALVAGED = 'rune_salvaged'
    RUNE_SYNTHESIZED = 'rune_synthesized'
    # 世界地图 / 地区刷怪
    REGION_TRAVEL = 'region_travel'
    REGION_KILL = 'region_kill'
    REGION_MILESTONE = 'region_milestone'
    # 装备/符文重铸、预设与批量操作
    EQUIPMENT_REFORGED = 'equipment_reforged'
    EQUIPMENT_PRESET = 'equipment_preset'
    RUNE_REFORGED = 'rune_reforged'
    RUNE_PRESET = 'rune_preset'
    INVENTORY_BULK = 'inventory_bulk'
    REBIRTH_DONE = 'rebirth_done'
    RUN_RECORDED = 'run_recorded'


class GameEvent:
    def __init__(self, event_type, data=None, timestamp=None, context=None):
        self.event_type = event_type
        self.data = data or {}
        self.timestamp = timestamp if timestamp is not None else time.time()
        self.context = context  # 通常是 Player 对象或 None


class EventSystem:
    _instance = None

    @classmethod
    def get(cls):
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def __init__(self):
        self.listeners = {}
        self.event_history = []
        self.max_history = 100
    
    def register_listener(self, event_type, callback):
        if event_type not in self.listeners:
            self.listeners[event_type] = []
        self.listeners[event_type].append(callback)
    
    def unregister_listener(self, event_type, callback):
        if event_type in self.listeners and callback in self.listeners[event_type]:
            self.listeners[event_type].remove(callback)
    
    def trigger_event(self, event_type, data=None, context=None):
        event = GameEvent(event_type, data, context=context)
        
        self.event_history.append(event)
        if len(self.event_history) > self.max_history:
            self.event_history.pop(0)
        
        if event_type in self.listeners:
            for callback in list(self.listeners[event_type]):
                try:
                    callback(event)
                except Exception:
                    # 单个 listener 失败不影响其他，但保留堆栈便于排查
                    traceback.print_exc()
    
    def get_events_by_type(self, event_type):
        return [e for e in self.event_history if e.event_type == event_type]
    
    def get_recent_events(self, count=10):
        return self.event_history[-count:]


class LogFormatter:
    @staticmethod
    def format_event(event):
        msg_map = {
            EventType.PLAYER_ATTACK: lambda d: f"{d.get('player_name', '玩家')} 攻击了 {d.get('enemy_name', '敌人')}，造成 {d.get('damage', 0)} 点伤害",
            EventType.PLAYER_SKILL: lambda d: f"{d.get('player_name', '玩家')} 使用了 {d.get('skill_name', '技能')}，造成 {d.get('damage', 0)} 点伤害",
            EventType.PLAYER_DEFEND: lambda d: f"{d.get('player_name', '玩家')} 进入防御姿态，恢复了 {d.get('heal', 0)} HP",
            EventType.PLAYER_ESCAPE: lambda d: "成功逃离战斗！" if d.get('success') else "逃离失败！",
            EventType.PLAYER_LEVEL_UP: lambda d: f"★ {d.get('player_name', '玩家')} 升级了！当前等级: {d.get('level', 1)}",
            EventType.PLAYER_HEAL: lambda d: f"{d.get('player_name', '玩家')} 恢复了 {d.get('amount', 0)} HP",
            EventType.PLAYER_DAMAGED: lambda d: f"{d.get('player_name', '玩家')} 受到了 {d.get('damage', 0)} 点伤害",
            EventType.PLAYER_DEATH: lambda d: f"{d.get('player_name', '玩家')} 被击败了...",
            EventType.ENEMY_ATTACK: lambda d: f"{d.get('enemy_name', '敌人')} 攻击了 {d.get('player_name', '玩家')}，造成 {d.get('damage', 0)} 点伤害",
            EventType.ENEMY_DEATH: lambda d: f"{d.get('enemy_name', '敌人')} 被击败了！",
            EventType.BATTLE_START: lambda d: f"◆ 遭遇了 {d.get('enemy_name', '敌人')}！",
            EventType.BATTLE_VICTORY: lambda d: f"★ 战斗胜利！获得 {d.get('exp', 0)} 经验和 {d.get('gold', 0)} 金币",
            EventType.BATTLE_DEFEAT: lambda d: "× 战斗失败...",
            EventType.FLOOR_CHANGE: lambda d: f"→ 进入第 {d.get('floor', 1)} 层",
            EventType.GOLD_GAIN: lambda d: f"◆ 获得 {d.get('amount', 0)} 金币",
            EventType.EXP_GAIN: lambda d: f"◆ 获得 {d.get('amount', 0)} 经验",
            EventType.ITEM_PICKUP: lambda d: f"◆ 获得了 {d.get('item_name', '物品')}",
            EventType.ITEM_USE: lambda d: f"◆ 使用了 {d.get('item_name', '物品')}",
            EventType.RANDOM_EVENT: lambda d: f"【随机事件】{d.get('title', '事件')}：{d.get('result', '')}",
        }
        
        formatter = msg_map.get(event.event_type)
        if formatter:
            return formatter(event.data)
        return f"[{event.event_type}] {event.data}"
    
    @staticmethod
    def get_event_color(event_type):
        color_map = {
            EventType.PLAYER_ATTACK: (255, 200, 100),
            EventType.PLAYER_SKILL: (100, 200, 255),
            EventType.PLAYER_DEFEND: (100, 200, 255),
            EventType.PLAYER_ESCAPE: (100, 255, 255),
            EventType.PLAYER_LEVEL_UP: (255, 215, 0),
            EventType.PLAYER_HEAL: (100, 255, 100),
            EventType.PLAYER_DAMAGED: (255, 100, 100),
            EventType.PLAYER_DEATH: (255, 50, 50),
            EventType.ENEMY_ATTACK: (255, 150, 150),
            EventType.ENEMY_DEATH: (255, 200, 50),
            EventType.BATTLE_START: (255, 200, 100),
            EventType.BATTLE_VICTORY: (100, 255, 100),
            EventType.BATTLE_DEFEAT: (255, 50, 50),
            EventType.FLOOR_CHANGE: (255, 215, 0),
            EventType.GOLD_GAIN: (255, 215, 0),
            EventType.EXP_GAIN: (100, 200, 255),
            EventType.ITEM_PICKUP: (255, 200, 100),
            EventType.ITEM_USE: (100, 255, 100),
            EventType.RANDOM_EVENT: (255, 200, 100),
        }
        return color_map.get(event_type, (255, 255, 255))


event_system = EventSystem.get()