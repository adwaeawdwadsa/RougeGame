# game_modes.py
"""每日挑战 / 无尽模式

无尽模式：不设层数上限，敌人无限增强，记录最高层数。
每日挑战：固定种子，所有玩家面对相同地图/敌人/事件，比拼分数。
"""
import os
import json
import random
import hashlib
from datetime import date

from settings import DATA_DIR

SAVE_DIR = os.path.join(DATA_DIR, 'saves')
RECORDS_FILE = os.path.join(SAVE_DIR, 'game_records.json')


class GameRecordManager:
    """游戏记录管理器（单例）"""
    _instance = None

    @classmethod
    def get(cls):
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def __init__(self):
        self.records = {'endless': {'max_floor': 0, 'max_kills': 0, 'runs': 0},
                        'daily': {}}
        self._load()

    def _load(self):
        try:
            if os.path.exists(RECORDS_FILE):
                with open(RECORDS_FILE, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    self.records.update(data)
        except Exception:
            pass

    def save(self):
        try:
            os.makedirs(SAVE_DIR, exist_ok=True)
            with open(RECORDS_FILE, 'w', encoding='utf-8') as f:
                json.dump(self.records, f, ensure_ascii=False, indent=2)
        except Exception:
            pass

    def get_today_str(self):
        return date.today().isoformat()

    def get_daily_seed(self):
        """根据当天日期生成固定种子"""
        today = self.get_today_str()
        h = hashlib.md5(today.encode()).hexdigest()
        return int(h[:8], 16)

    def get_daily_challenge(self):
        """获取今日每日挑战信息"""
        today = self.get_today_str()
        seed = self.get_daily_seed()
        daily_data = self.records['daily'].get(today, {'completed': False, 'score': 0, 'floor': 0})
        return {
            'date': today,
            'seed': seed,
            'completed': daily_data.get('completed', False),
            'best_score': daily_data.get('score', 0),
            'best_floor': daily_data.get('floor', 0),
        }

    def record_endless_run(self, floor, kills):
        """记录一次无尽模式成绩"""
        self.records['endless']['runs'] += 1
        if floor > self.records['endless']['max_floor']:
            self.records['endless']['max_floor'] = floor
        if kills > self.records['endless']['max_kills']:
            self.records['endless']['max_kills'] = kills
        self.save()

    def record_daily_result(self, score, floor):
        """记录每日挑战成绩"""
        today = self.get_today_str()
        existing = self.records['daily'].get(today, {'completed': False, 'score': 0, 'floor': 0})
        if score > existing.get('score', 0):
            self.records['daily'][today] = {
                'completed': True,
                'score': score,
                'floor': floor,
            }
        self.save()

    def get_endless_records(self):
        return self.records.get('endless', {})


def apply_game_mode(game_state, mode='normal'):
    """应用游戏模式设置"""
    game_state.game_mode = mode  # 'normal', 'endless', 'daily'
    
    if mode == 'endless':
        game_state.enemies_per_floor = 4
        game_state.boss_floor_interval = 5
        game_state.endless_enabled = True
        game_state.add_log("【无尽模式】挑战无上限，敌人无限增强！", (255, 100, 100))
    elif mode == 'daily':
        rm = GameRecordManager.get()
        seed = rm.get_daily_seed()
        random.seed(seed)
        game_state.enemies_per_floor = 4
        game_state.boss_floor_interval = 4
        game_state.daily_seed = seed
        game_state.add_log(f"【每日挑战】种子: {seed}", (100, 200, 255))
        game_state.add_log("所有玩家面对相同的地图与敌人！", (100, 200, 255))
    else:
        game_state.endless_enabled = False
        game_state.enemies_per_floor = 5
        game_state.boss_floor_interval = 3


def calculate_score(game_state):
    """计算游戏分数"""
    score = 0
    score += game_state.dungeon_floor * 100
    score += game_state.total_kills * 20
    score += getattr(game_state, 'total_gold', 0) // 10
    if game_state.player:
        score += game_state.player.level * 50
    return score
