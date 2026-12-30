# game_modes.py
"""每日挑战 / 无尽模式

无尽模式：不设层数上限，敌人无限增强，记录最高层数。
每日挑战：固定种子，所有玩家面对相同地图/敌人/事件，比拼分数。
"""
import os
import json
import random
import hashlib
import time
from datetime import date

from settings import DATA_DIR
from utils import atomic_write_json

SAVE_DIR = os.path.join(DATA_DIR, 'saves')
RECORDS_FILE = os.path.join(SAVE_DIR, 'game_records.json')

LIFETIME_DEFAULTS = {
    'runs': 0,
    'kills': 0,
    'bosses': 0,
    'max_floor': 0,
    'max_combo': 0,
    'best_no_hit_streak': 0,
    'gold_earned': 0,
    'deaths': 0,
    'endings': 0,
}
HISTORY_LIMIT = 10
MODE_DISPLAY_NAMES = {
    'normal': '普通',
    'endless': '无尽',
    'daily': '每日',
    'chaos': '混沌',
}
RESULT_DISPLAY_NAMES = {
    'defeat': '战败',
    'ending': '通关',
    'ended': '结束',
}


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
                        'chaos': {'max_floor': 0, 'runs': 0},
                        'lifetime': dict(LIFETIME_DEFAULTS),
                        'history': []}
        self._load()
        # 兼容旧记录文件: 缺少混沌/生涯/历史字段时补默认值
        self.records.setdefault('chaos', {'max_floor': 0, 'runs': 0})
        lifetime = self.records.setdefault('lifetime', {})
        if not isinstance(lifetime, dict):
            lifetime = {}
            self.records['lifetime'] = lifetime
        for key, default in LIFETIME_DEFAULTS.items():
            lifetime.setdefault(key, default)
        history = self.records.get('history')
        if not isinstance(history, list):
            self.records['history'] = []

    def _load(self):
        try:
            if os.path.exists(RECORDS_FILE):
                with open(RECORDS_FILE, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                if isinstance(data, dict):
                    self.records.update(data)
        except Exception:
            pass

    def save(self):
        try:
            atomic_write_json(RECORDS_FILE, self.records)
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

    def get_lifetime_records(self):
        """返回跨对局累计的生涯统计。"""
        lifetime = self.records.get('lifetime')
        if not isinstance(lifetime, dict):
            lifetime = dict(LIFETIME_DEFAULTS)
            self.records['lifetime'] = lifetime
        for key, default in LIFETIME_DEFAULTS.items():
            lifetime.setdefault(key, default)
        return lifetime

    def get_run_history(self, limit=5):
        """返回最近的对局历史（新的在前）。"""
        history = self.records.get('history')
        if not isinstance(history, list):
            return []
        try:
            limit = max(0, int(limit))
        except (TypeError, ValueError):
            limit = 5
        return history[:limit]

    def record_run_summary(self, game_state, result=None):
        """记录一局对局的生涯统计与历史摘要（所有模式通用）。"""
        if game_state is None:
            return None
        player = getattr(game_state, 'player', None)
        mode = getattr(game_state, 'game_mode', 'normal') or 'normal'
        floor = max(1, int(getattr(game_state, 'dungeon_floor', 1) or 1))
        kills = max(0, int(getattr(game_state, 'total_kills', 0) or 0))
        boss_kills = max(0, int(getattr(game_state, 'boss_kills', 0) or 0))
        if not boss_kills:
            # 旧状态没有单独统计 BOSS 数时, 以每 BOSS 间隔层数粗略估算
            interval = max(1, int(getattr(game_state, 'boss_floor_interval', 3) or 3))
            boss_kills = max(0, (floor - 1) // interval)

        lifetime = self.get_lifetime_records()
        lifetime['runs'] = int(lifetime.get('runs', 0) or 0) + 1
        lifetime['kills'] = int(lifetime.get('kills', 0) or 0) + kills
        lifetime['bosses'] = int(lifetime.get('bosses', 0) or 0) + boss_kills
        lifetime['max_floor'] = max(int(lifetime.get('max_floor', 0) or 0), floor)
        lifetime['max_combo'] = max(
            int(lifetime.get('max_combo', 0) or 0),
            int(getattr(game_state, 'max_combo_reached', 0) or 0))
        lifetime['best_no_hit_streak'] = max(
            int(lifetime.get('best_no_hit_streak', 0) or 0),
            int(getattr(game_state, 'best_no_hit_streak', 0) or 0))
        lifetime['gold_earned'] = int(lifetime.get('gold_earned', 0) or 0) + max(
            0, int(getattr(game_state, 'total_gold', 0) or 0))
        if result == 'defeat':
            lifetime['deaths'] = int(lifetime.get('deaths', 0) or 0) + 1
        elif result == 'ending':
            lifetime['endings'] = int(lifetime.get('endings', 0) or 0) + 1

        entry = {
            'mode': mode,
            'floor': floor,
            'kills': kills,
            'score': calculate_score(game_state),
            'level': int(getattr(player, 'level', 1) or 1) if player else 1,
            'char_class': getattr(player, 'char_class', 'warrior') if player else 'warrior',
            'result': result or 'ended',
            'date': time.strftime('%Y-%m-%d %H:%M', time.localtime()),
            'timestamp': int(time.time()),
        }
        history = self.records.get('history')
        if not isinstance(history, list):
            history = []
            self.records['history'] = history
        history.insert(0, entry)
        del history[HISTORY_LIMIT:]
        self.save()
        return entry


# 混沌模式敌人词缀池
CHAOS_ENEMY_AFFIXES = [
    {'id': 'frenzy', 'name': '狂暴', 'desc': '攻击+35%'},
    {'id': 'tough', 'name': '铁壁', 'desc': '防御+40%'},
    {'id': 'giant', 'name': '巨躯', 'desc': '最大生命+40%'},
    {'id': 'swift', 'name': '迅捷', 'desc': '速度+35%'},
    {'id': 'regen', 'name': '再生', 'desc': '每回合回复6%最大生命'},
    {'id': 'vampire', 'name': '嗜血', 'desc': '攻击回复25%伤害的HP'},
    {'id': 'venom', 'name': '剧毒', 'desc': '攻击有60%概率使目标中毒'},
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
            enemy.attack = max(1, int(enemy.attack * 1.35))
        elif aid == 'tough':
            enemy.defense = int(enemy.defense * 1.4) + 2
        elif aid == 'giant':
            enemy.max_hp = max(1, int(enemy.max_hp * 1.4))
            enemy.hp = enemy.max_hp
        elif aid == 'swift':
            enemy.speed = int(enemy.speed * 1.35) + 1
        elif aid == 'regen':
            # 走 Enemy.get_talent_stat('hp_regen') 通道, 在回合结束 tick_statuses 时回复
            enemy._affix_hp_regen = max(3, int(enemy.max_hp * 0.06))
        elif aid == 'vampire':
            enemy._affix_lifesteal = 25
        elif aid == 'venom':
            # 中毒伤害随层数成长但有上限, 避免高层秒杀
            enemy._affix_poison = max(4, min(60, 4 + floor))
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
    options.append(('联机游戏', 'multiplayer'))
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
        game_state.enemies_per_floor = 5
        game_state.boss_floor_interval = 3
        game_state.add_log("【混沌模式】每层触发随机事件，敌人附带随机词缀！", (200, 100, 255))
        game_state.add_log("带词缀的敌人更危险，但经验和金币奖励更高。", (200, 150, 255))
    else:
        game_state.enemies_per_floor = 5
        game_state.boss_floor_interval = 3


def record_current_run(game_state):
    """统一记录当前对局的模式成绩(每局仅记录一次)。

    在战败、触发结局、返回主菜单、退出游戏时调用, 避免无尽/每日/混沌成绩只在战败时保存。
    返回写入日志的提示文本(无记录时返回 None)。
    """
    if game_state is None or getattr(game_state, '_run_recorded', False):
        return None
    if getattr(game_state, 'player', None) is None:
        return None
    mode = getattr(game_state, 'game_mode', 'normal')
    game_state._run_recorded = True
    # 没有实际推进的空对局不计入记录
    if getattr(game_state, 'total_kills', 0) <= 0 and getattr(game_state, 'dungeon_floor', 1) <= 1:
        return None
    try:
        rm = GameRecordManager.get()
        result = 'defeat' if getattr(game_state, 'game_over', False) else (
            'ending' if getattr(game_state, '_ending_shown', False) else 'ended')
        summary = rm.record_run_summary(game_state, result=result)
        msg = None
        if mode == 'endless':
            rm.record_endless_run(game_state.dungeon_floor, getattr(game_state, 'total_kills', 0))
            rec = rm.get_endless_records()
            msg = f"【无尽模式记录】最高层数: {rec.get('max_floor', 0)} | 最高击杀: {rec.get('max_kills', 0)}"
        elif mode == 'daily':
            score = calculate_score(game_state)
            rm.record_daily_result(score, game_state.dungeon_floor)
            msg = f"【每日挑战】本次分数: {score} | 到达层数: {game_state.dungeon_floor}"
        elif mode == 'chaos':
            rm.record_chaos_run(game_state.dungeon_floor)
            rec = rm.get_chaos_records()
            msg = f"【混沌模式记录】最高层数: {rec.get('max_floor', 0)} | 本次到达: {game_state.dungeon_floor}"
        if msg:
            game_state.add_log(msg, (255, 215, 0))
        try:
            from events import EventType
            game_state.trigger_event(EventType.RUN_RECORDED, {
                'mode': mode,
                'floor': getattr(game_state, 'dungeon_floor', 1),
                'kills': getattr(game_state, 'total_kills', 0),
                'score': summary.get('score', 0) if summary else 0,
                'result': result,
            })
        except Exception:
            pass
        return msg
    except Exception:
        import traceback
        traceback.print_exc()
        return None


def calculate_score(game_state):
    """计算游戏分数"""
    score = 0
    score += game_state.dungeon_floor * 100
    score += game_state.total_kills * 20
    score += getattr(game_state, 'total_gold', 0) // 10
    if game_state.player:
        score += game_state.player.level * 50
    return score
