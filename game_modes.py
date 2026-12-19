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
                        'daily': {},
                        'chaos': {'max_floor': 0, 'runs': 0}}
        self._load()
        # 兼容旧记录文件: 缺少混沌模式记录时补默认值
        self.records.setdefault('chaos', {'max_floor': 0, 'runs': 0})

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

    def record_chaos_run(self, floor):
        """记录一次混沌模式成绩"""
        chaos = self.records.setdefault('chaos', {'max_floor': 0, 'runs': 0})
        chaos['runs'] = chaos.get('runs', 0) + 1
        if floor > chaos.get('max_floor', 0):
            chaos['max_floor'] = floor
        self.save()

    def get_chaos_records(self):
        return self.records.get('chaos', {'max_floor': 0, 'runs': 0})


# 混沌模式敌人词缀池
CHAOS_ENEMY_AFFIXES = [
    {'id': 'frenzy', 'name': '狂暴', 'desc': '攻击+25%'},
    {'id': 'tough', 'name': '铁壁', 'desc': '防御+30%'},
    {'id': 'giant', 'name': '巨躯', 'desc': '最大生命+30%'},
    {'id': 'swift', 'name': '迅捷', 'desc': '速度+30%'},
    {'id': 'regen', 'name': '再生', 'desc': '每回合回复5%最大生命'},
    {'id': 'vampire', 'name': '嗜血', 'desc': '攻击回复20%伤害的HP'},
    {'id': 'venom', 'name': '剧毒', 'desc': '攻击有50%概率使目标中毒'},
]


def apply_chaos_enemy_affixes(enemy, floor=1):
    """混沌模式: 为敌人附加随机词缀(5层前1个, 5层起2个), 返回词缀列表。

    重复调用不会叠加; 词缀敌人经验/金币奖励提升(每个词缀+10%)。
    """
    if enemy is None:
        return []
    if getattr(enemy, 'chaos_affixes', None):
        return enemy.chaos_affixes
    count = 1 if floor < 5 else 2
    chosen = random.sample(CHAOS_ENEMY_AFFIXES, min(count, len(CHAOS_ENEMY_AFFIXES)))
    for aff in chosen:
        aid = aff['id']
        if aid == 'frenzy':
            enemy.attack = max(1, int(enemy.attack * 1.25))
        elif aid == 'tough':
            enemy.defense = int(enemy.defense * 1.3) + 2
        elif aid == 'giant':
            enemy.max_hp = max(1, int(enemy.max_hp * 1.3))
            enemy.hp = enemy.max_hp
        elif aid == 'swift':
            enemy.speed = int(enemy.speed * 1.3) + 1
        elif aid == 'regen':
            # 走 Enemy.get_talent_stat('hp_regen') 通道, 在回合结束 tick_statuses 时回复
            enemy._affix_hp_regen = max(3, int(enemy.max_hp * 0.05))
        elif aid == 'vampire':
            enemy._affix_lifesteal = 20
        elif aid == 'venom':
            # 中毒伤害随层数成长但有上限, 避免高层秒杀
            enemy._affix_poison = max(4, min(40, 4 + floor))
    enemy.chaos_affixes = [aff['id'] for aff in chosen]
    enemy.chaos_affix_desc = '、'.join(f"{a['name']}({a['desc']})" for a in chosen)
    enemy.name = f"{enemy.name}【{'·'.join(a['name'] for a in chosen)}】"
    bonus = 1.0 + 0.10 * len(chosen)
    enemy.exp_reward = int(enemy.exp_reward * bonus)
    enemy.gold_reward = int(enemy.gold_reward * bonus)
    return enemy.chaos_affixes


def get_main_menu_options(game_state=None):
    """主菜单选项(按转生解锁动态显示混沌模式)。返回 [(显示文本, 选项key), ...]"""
    options = [('开始游戏', 'start'), ('无尽模式', 'endless'), ('每日挑战', 'daily')]
    try:
        from rebirth import is_unlocked
        if is_unlocked(game_state, 'unlock_chaos'):
            options.append(('混沌模式', 'chaos'))
    except Exception:
        pass
    options.extend([('新手教程', 'tutorial'), ('游戏设置', 'settings'), ('退出游戏', 'quit')])
    return options


def apply_game_mode(game_state, mode='normal'):
    """应用游戏模式设置"""
    # 混沌模式需要 5 次转生解锁, 未解锁时回退普通模式
    if mode == 'chaos':
        try:
            from rebirth import is_unlocked
            unlocked = is_unlocked(game_state, 'unlock_chaos')
        except Exception:
            unlocked = False
        if not unlocked:
            mode = 'normal'
    game_state.game_mode = mode  # 'normal', 'endless', 'daily', 'chaos'
    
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
    elif mode == 'chaos':
        game_state.endless_enabled = False
        game_state.enemies_per_floor = 5
        game_state.boss_floor_interval = 3
        game_state.add_log("【混沌模式】每层触发随机事件，敌人附带随机词缀！", (200, 100, 255))
        game_state.add_log("带词缀的敌人更危险，但经验和金币奖励更高。", (200, 150, 255))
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
