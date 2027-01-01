# bestiary.py
"""图鉴系统 — 记录已遇到的敌人和已获得的物品。

敌人按基础名称合并: 精英前缀「精英·」、BOSS 前缀「BOSS - 」与混沌词缀后缀
「【...】」都会归并到同一个基础条目, 同时统计精英/混沌变体遭遇次数。
图鉴收集度按 敌人 / BOSS / 物品 目录计算, 达到里程碑时自动发放金币与符文碎片奖励。
"""
import os
import json
import re
import time

from settings import DATA_DIR
from utils import atomic_write_json
from events import EventType

SAVE_DIR = os.path.join(DATA_DIR, 'saves')
BESTIARY_FILE = os.path.join(SAVE_DIR, 'bestiary.json')

# 图鉴筛选模式: 已记录 / 全部(含未记录) / 未记录
BESTIARY_FILTER_MODES = ('recorded', 'all', 'unrecorded')
BESTIARY_FILTER_NAMES = {
    'recorded': '已记录',
    'all': '全部',
    'unrecorded': '未记录',
}

# 收集度里程碑奖励（百分比按 敌人+BOSS+物品 总收集度计算）
BESTIARY_REWARDS = [
    {'id': '10', 'percent': 10, 'gold': 200, 'shards': 0},
    {'id': '25', 'percent': 25, 'gold': 400, 'shards': 3},
    {'id': '50', 'percent': 50, 'gold': 700, 'shards': 6},
    {'id': '75', 'percent': 75, 'gold': 1000, 'shards': 10},
    {'id': '100', 'percent': 100, 'gold': 2000, 'shards': 20},
]

_CHAOS_SUFFIX_RE = re.compile(r'【[^】]*】')
_ELITE_PREFIX = '精英·'
_BOSS_PREFIX = 'BOSS - '


def analyze_enemy_name(name):
    """解析敌人名称，返回 (基础名称, 变体标记)。

    变体标记: {'elite': bool, 'chaos': bool, 'boss': bool}
    """
    raw = str(name or '').strip()
    s = raw
    elite = False
    chaos = False
    boss = False
    # 混沌词缀后缀 【...】（可能存在多个）
    if _CHAOS_SUFFIX_RE.search(s):
        chaos = True
        s = _CHAOS_SUFFIX_RE.sub('', s).strip()
    changed = True
    while changed:
        changed = False
        while s.startswith(_ELITE_PREFIX):
            elite = True
            s = s[len(_ELITE_PREFIX):].strip()
            changed = True
        if s.startswith('BOSS - '):
            boss = True
            s = s[len(_BOSS_PREFIX):].strip()
            changed = True
        elif s.startswith('BOSS -'):
            boss = True
            s = s[len('BOSS -'):].strip()
            changed = True
        if _CHAOS_SUFFIX_RE.search(s):
            chaos = True
            s = _CHAOS_SUFFIX_RE.sub('', s).strip()
            changed = True
    return (s or raw), {'elite': elite, 'chaos': chaos, 'boss': boss}


def normalize_enemy_name(name):
    """把精英/BOSS/混沌变体名称归一化为图鉴基础名称。"""
    return analyze_enemy_name(name)[0]


def _get_asset_display_name_map():
    """返回 {素材文件名: 中文显示名}，用于把旧图鉴里误记的原始素材名迁移为中文名。"""
    mapping = {}
    try:
        from character import ENEMY_CONFIG
        for img_name, cfg in (ENEMY_CONFIG or {}).items():
            display = str((cfg or {}).get('name', '') or '')
            if display and display != img_name:
                mapping[str(img_name)] = display
    except Exception:
        pass
    return mapping


# ===== 地区筛选 / 掉落来源 =====

BESTIARY_REGION_ORDER = ('all', 'main', 'forest', 'volcano', 'tundra', 'highland', 'crypt',
                         'desert', 'ocean', 'sky')
BESTIARY_REGION_NAMES = {
    'all': '全部地区',
    'main': '试炼主塔',
    'forest': '幽暗森林',
    'volcano': '熔火深渊',
    'tundra': '霜寂雪原',
    'highland': '雷鸣高地',
    'crypt': '暗影墓园',
    'desert': '炙沙王陵',
    'ocean': '沉没深海',
    'sky': '苍穹天阙',
}


def get_enemy_region_map():
    """返回 {图鉴基础名: {地区id...}}，来源为世界地图地区敌人池与地区首领。"""
    mapping = {}
    try:
        from character import ENEMY_CONFIG
        from world_map import REGIONS
        for rid, region in (REGIONS or {}).items():
            if rid == 'main':
                continue
            for img in (region.get('enemy_pool') or []):
                cfg = ENEMY_CONFIG.get(img) or {}
                name = normalize_enemy_name(cfg.get('name', ''))
                if name:
                    mapping.setdefault(name, set()).add(rid)
            mini_boss = region.get('mini_boss') or {}
            boss_name = normalize_enemy_name(mini_boss.get('name', ''))
            if boss_name:
                mapping.setdefault(boss_name, set()).add(rid)
    except Exception:
        pass
    return mapping


def get_enemy_regions(name):
    """返回某敌人/BOSS 出没的地区 id 集合；未归类时归入 main。"""
    base = normalize_enemy_name(name)
    mapping = get_enemy_region_map()
    regions = set(mapping.get(base, set()))
    if not regions:
        for key, rids in mapping.items():
            if key and (base in key or key in base):
                regions |= set(rids)
                break
    return regions or {'main'}


def filter_bestiary_by_region(entries, region_id):
    """按地区筛选图鉴条目 [(name, data)]；region_id 为 all 时原样返回。"""
    if not region_id or region_id == 'all':
        return list(entries)
    return [(name, data) for name, data in entries if region_id in get_enemy_regions(name)]


def get_item_source_hint(name):
    """根据物品模板给出获取来源提示。"""
    try:
        from items import ITEMS
        tpl = next((t for t in ITEMS.values()
                    if isinstance(t, dict) and t.get('name') == name), None)
        if tpl is None:
            return '探索获取'
        if tpl.get('source'):
            return str(tpl['source'])
        if tpl.get('type') == 'material':
            return '地区兑换 / 分解装备'
        category = tpl.get('category')
        if category == 'chest':
            return '商店购买 / 探索掉落'
        if tpl.get('type') == 'consumable':
            return '商店购买 / 探索掉落 / 事件奖励'
        if tpl.get('type') == 'equipment':
            return '战斗掉落 / 锻造 / 商店'
        return '探索获取'
    except Exception:
        return '探索获取'


def format_bestiary_reward(reward):
    """把图鉴里程碑奖励格式化为文本，例如 '金币+400 符文碎片+3'。"""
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


def get_bestiary_catalog():
    """返回图鉴全目录（敌人不含 BOSS 池，物品不含锻造材料）。"""
    enemy_names = []
    boss_names = []
    try:
        from character import ENEMY_CONFIG, BOSS_KEYWORDS
        for img_name, cfg in ENEMY_CONFIG.items():
            name = (cfg or {}).get('name', '')
            if not name:
                continue
            img_lower = str(img_name).lower()
            is_boss = any(k in img_lower for k in BOSS_KEYWORDS)
            target = boss_names if is_boss else enemy_names
            if name not in target:
                target.append(name)
    except Exception:
        pass
    item_names = []
    try:
        from items import ITEMS
        for tpl in ITEMS.values():
            if not isinstance(tpl, dict):
                continue
            if tpl.get('type') == 'material':
                continue
            name = tpl.get('name')
            if name and name not in item_names:
                item_names.append(name)
    except Exception:
        pass
    return {
        'enemy': sorted(enemy_names),
        'boss': sorted(boss_names),
        'item': sorted(item_names),
    }


def get_item_catalog_meta():
    """返回物品目录的模板元信息 {name: {'rarity','icon','icon_type'}}。"""
    meta = {}
    try:
        from items import ITEMS
        for tpl in ITEMS.values():
            if not isinstance(tpl, dict) or tpl.get('type') == 'material':
                continue
            name = tpl.get('name')
            if not name or name in meta:
                continue
            meta[name] = {
                'rarity': tpl.get('rarity', 'common'),
                'icon': tpl.get('icon'),
                'icon_type': tpl.get('icon_type'),
            }
    except Exception:
        pass
    return meta


class BestiaryManager:
    """图鉴管理器（单例）"""
    _instance = None

    @classmethod
    def get(cls):
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def __init__(self):
        self.enemies_encountered = {}   # {base_name: {'count','first_floor','last_floor','elite_count','chaos_count'}}
        self.items_obtained = {}        # {item_name: {'count': int, 'rarity': str}}
        self.bosses_defeated = {}       # {boss_name: {'count': int, 'floor': int}}
        self.rewards_claimed = []       # 已领取的收集度里程碑 id
        self.pending_notifications = []
        self._dirty = False
        self._last_save_time = 0
        self._load()

    # ---------- 持久化与旧数据合并 ----------
    def _load(self):
        for path in (BESTIARY_FILE, BESTIARY_FILE + '.bak'):
            if not os.path.exists(path):
                continue
            try:
                with open(path, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                if not isinstance(data, dict):
                    continue
                migrated = self._apply_loaded_data(data)
                if migrated:
                    # 仅标记脏数据，等下一次记录或退出 flush 时写回，避免读档产生副作用
                    self._dirty = True
                return
            except Exception:
                continue

    def _apply_loaded_data(self, data):
        """载入并合并旧版变体条目，返回是否发生了迁移。"""
        self.enemies_encountered = {}
        self.bosses_defeated = {}
        self.items_obtained = dict(data.get('items', {}) or {})
        claimed = data.get('rewards_claimed', []) or []
        self.rewards_claimed = [str(x) for x in claimed if str(x)]
        migrated = False

        raw_enemies = data.get('enemies', {}) or {}
        asset_names = _get_asset_display_name_map()
        for raw_name, rec in raw_enemies.items():
            if not isinstance(rec, dict):
                continue
            base, flags = analyze_enemy_name(raw_name)
            base = asset_names.get(base, base)
            if base != raw_name:
                migrated = True
            if flags['boss']:
                self._merge_boss(base, int(rec.get('count', 1) or 1),
                                 int(rec.get('first_floor', rec.get('floor', 1)) or 1))
            else:
                self._merge_enemy(base, rec, flags)

        raw_bosses = data.get('bosses', {}) or {}
        for raw_name, rec in raw_bosses.items():
            if not isinstance(rec, dict):
                continue
            base, _flags = analyze_enemy_name(raw_name)
            base = asset_names.get(base, base)
            if base != raw_name:
                migrated = True
            self._merge_boss(base, int(rec.get('count', 1) or 1),
                             int(rec.get('floor', rec.get('first_floor', 1)) or 1))
        return migrated

    def _merge_enemy(self, base_name, rec, flags):
        count = max(0, int(rec.get('count', 0) or 0))
        first_floor = max(1, int(rec.get('first_floor', rec.get('last_floor', 1)) or 1))
        last_floor = max(first_floor, int(rec.get('last_floor', first_floor) or first_floor))
        entry = self.enemies_encountered.get(base_name)
        if entry is None:
            entry = {
                'count': 0,
                'first_floor': first_floor,
                'last_floor': last_floor,
                'elite_count': 0,
                'chaos_count': 0,
            }
            self.enemies_encountered[base_name] = entry
        entry['count'] += count
        entry['first_floor'] = min(entry['first_floor'], first_floor)
        entry['last_floor'] = max(entry['last_floor'], last_floor)
        entry['elite_count'] = int(entry.get('elite_count', 0) or 0) + int(
            rec.get('elite_count', 0) or 0) + (count if flags.get('elite') else 0)
        entry['chaos_count'] = int(entry.get('chaos_count', 0) or 0) + int(
            rec.get('chaos_count', 0) or 0) + (count if flags.get('chaos') else 0)

    def _merge_boss(self, base_name, count, floor):
        floor = max(1, int(floor or 1))
        entry = self.bosses_defeated.get(base_name)
        if entry is None:
            self.bosses_defeated[base_name] = {'count': max(1, count), 'floor': floor}
        else:
            entry['count'] += max(1, count)
            entry['floor'] = min(entry['floor'], floor)

    def save(self, force=False):
        """保存到磁盘。force=True 立即保存，否则防抖（至少间隔 2 秒）"""
        if not force:
            now = time.time()
            if now - self._last_save_time < 2:
                self._dirty = True
                return
        try:
            atomic_write_json(BESTIARY_FILE, {
                'enemies': self.enemies_encountered,
                'items': self.items_obtained,
                'bosses': self.bosses_defeated,
                'rewards_claimed': list(self.rewards_claimed),
            })
            self._dirty = False
            self._last_save_time = time.time()
        except Exception:
            pass

    def flush(self):
        """主循环退出时调用，确保脏数据写入磁盘"""
        if self._dirty:
            self.save(force=True)

    # ---------- 记录 ----------
    def record_enemy(self, name, floor, player=None):
        """记录遇到的普通敌人（自动合并精英/混沌变体；BOSS 前缀转交 BOSS 记录）。"""
        base_name, flags = analyze_enemy_name(name)
        floor = max(1, int(floor or 1))
        if flags.get('boss'):
            self.record_boss(name, floor, player=player)
            return
        entry = self.enemies_encountered.get(base_name)
        if entry is None:
            entry = {
                'count': 0,
                'first_floor': floor,
                'last_floor': floor,
                'elite_count': 0,
                'chaos_count': 0,
            }
            self.enemies_encountered[base_name] = entry
        entry['count'] = int(entry.get('count', 0) or 0) + 1
        entry['first_floor'] = min(int(entry.get('first_floor', floor) or floor), floor)
        entry['last_floor'] = max(int(entry.get('last_floor', floor) or floor), floor)
        if flags.get('elite'):
            entry['elite_count'] = int(entry.get('elite_count', 0) or 0) + 1
        if flags.get('chaos'):
            entry['chaos_count'] = int(entry.get('chaos_count', 0) or 0) + 1
        self.save()
        self.check_rewards(player)

    def record_boss(self, name, floor, player=None):
        """记录击败的 BOSS（自动去除 BOSS 前缀/混沌词缀/精英前缀）。"""
        base_name, _flags = analyze_enemy_name(name)
        floor = max(1, int(floor or 1))
        entry = self.bosses_defeated.get(base_name)
        if entry is None:
            self.bosses_defeated[base_name] = {'count': 1, 'floor': floor}
        else:
            entry['count'] = int(entry.get('count', 0) or 0) + 1
            entry['floor'] = min(int(entry.get('floor', floor) or floor), floor)
        self.save()
        self.check_rewards(player)

    def record_item(self, name, rarity='common', icon=None, icon_type=None, player=None):
        """记录获得的物品。

        icon/icon_type 为可选参数: 动态生成的物品(名称池随机)无法从名称反查图标,
        记录时顺带保存图标信息, 图鉴界面即可显示真实缩略图。
        """
        name = str(name or '未知物品')
        if name not in self.items_obtained:
            self.items_obtained[name] = {'count': 0, 'rarity': rarity,
                                         'icon': icon, 'icon_type': icon_type}
        else:
            # 老记录可能没有图标, 仅在新信息缺失时补齐
            if self.items_obtained[name].get('icon') is None and icon:
                self.items_obtained[name]['icon'] = icon
                self.items_obtained[name]['icon_type'] = icon_type
        self.items_obtained[name]['count'] = int(
            self.items_obtained[name].get('count', 0) or 0) + 1
        self.save()
        self.check_rewards(player)

    # ---------- 收集度与奖励 ----------
    def get_stats(self):
        """返回图鉴统计（含目录收集度与下一个里程碑奖励）。"""
        catalog = get_bestiary_catalog()
        enemy_found = sum(1 for n in catalog['enemy'] if n in self.enemies_encountered)
        boss_found = sum(1 for n in catalog['boss'] if n in self.bosses_defeated)
        item_found = sum(1 for n in catalog['item'] if n in self.items_obtained)
        enemy_total = len(catalog['enemy']) or len(self.enemies_encountered)
        boss_total = len(catalog['boss']) or len(self.bosses_defeated)
        item_total = len(catalog['item']) or len(self.items_obtained)
        total_found = enemy_found + boss_found + item_found
        total_all = enemy_total + boss_total + item_total
        percent = min(100, int(round(total_found * 100.0 / total_all))) if total_all else 0
        next_reward = None
        for milestone in BESTIARY_REWARDS:
            if milestone['id'] in self.rewards_claimed:
                continue
            if percent < milestone['percent']:
                next_reward = milestone
                break
        return {
            'enemy_count': len(self.enemies_encountered),
            'boss_count': len(self.bosses_defeated),
            'item_count': len(self.items_obtained),
            'enemy_found': enemy_found,
            'enemy_total': enemy_total,
            'boss_found': boss_found,
            'boss_total': boss_total,
            'item_found': item_found,
            'item_total': item_total,
            'completion_percent': percent,
            'rewards_claimed': list(self.rewards_claimed),
            'next_reward': next_reward,
        }

    def check_rewards(self, player=None):
        """检查并领取已达成的收集度里程碑奖励（需玩家上下文）。"""
        if player is None:
            return []
        stats = self.get_stats()
        percent = stats['completion_percent']
        claimed = []
        changed = False
        for milestone in BESTIARY_REWARDS:
            mid = milestone['id']
            if mid in self.rewards_claimed:
                continue
            if percent < milestone['percent']:
                continue
            self.rewards_claimed.append(mid)
            changed = True
            gold = int(milestone.get('gold', 0) or 0)
            shards = int(milestone.get('shards', 0) or 0)
            try:
                if gold > 0:
                    player.gold = int(getattr(player, 'gold', 0) or 0) + gold
                if shards > 0:
                    player.rune_shards = int(getattr(player, 'rune_shards', 0) or 0) + shards
            except Exception:
                pass
            reward_text = format_bestiary_reward(milestone)
            desc = f"收集度达到 {milestone['percent']}%"
            if reward_text:
                desc += f"（奖励: {reward_text}）"
            self.pending_notifications.append((f"图鉴里程碑 {milestone['percent']}%", desc))
            claimed.append(milestone)
        if changed:
            self.save(force=True)
        return claimed

    def pop_notification(self):
        if not self.pending_notifications:
            return None
        return self.pending_notifications.pop(0)

    # ---------- 列表（含筛选与未记录条目） ----------
    def _catalog_unrecorded(self, kind):
        catalog = get_bestiary_catalog()
        if kind == 'enemy':
            names = catalog['enemy']
            recorded = self.enemies_encountered
        elif kind == 'boss':
            names = catalog['boss']
            recorded = self.bosses_defeated
        else:
            names = catalog['item']
            recorded = self.items_obtained
        meta = get_item_catalog_meta() if kind == 'item' else {}
        result = []
        for name in names:
            if name in recorded:
                continue
            if kind == 'enemy':
                data = {'count': 0, 'first_floor': 0, 'last_floor': 0,
                        'elite_count': 0, 'chaos_count': 0, 'recorded': False}
            elif kind == 'boss':
                data = {'count': 0, 'floor': 0, 'recorded': False}
            else:
                tpl = meta.get(name, {})
                data = {'count': 0, 'rarity': tpl.get('rarity', 'common'),
                        'icon': tpl.get('icon'), 'icon_type': tpl.get('icon_type'),
                        'recorded': False}
            result.append((name, data))
        result.sort(key=lambda x: x[0])
        return result

    def _recorded_entries(self, kind):
        if kind == 'enemy':
            source = self.enemies_encountered
        elif kind == 'boss':
            source = self.bosses_defeated
        else:
            source = self.items_obtained
        entries = [(name, {**data, 'recorded': True}) for name, data in source.items()]
        if kind == 'enemy':
            entries.sort(key=lambda x: (x[1].get('first_floor', 0), x[0]))
        elif kind == 'boss':
            entries.sort(key=lambda x: (x[1].get('floor', 0), x[0]))
        else:
            entries.sort(key=lambda x: x[0])
        return entries

    def _build_list(self, kind, filter_mode):
        if filter_mode not in BESTIARY_FILTER_MODES:
            filter_mode = 'recorded'
        if filter_mode == 'recorded':
            return self._recorded_entries(kind)
        unrecorded = self._catalog_unrecorded(kind)
        if filter_mode == 'unrecorded':
            return unrecorded
        return self._recorded_entries(kind) + unrecorded

    def get_enemy_list(self, filter_mode='recorded'):
        """返回敌人图鉴列表 [(name, data)]。"""
        return self._build_list('enemy', filter_mode)

    def get_boss_list(self, filter_mode='recorded'):
        """返回BOSS图鉴列表 [(name, data)]。"""
        return self._build_list('boss', filter_mode)

    def get_item_list(self, filter_mode='recorded'):
        """返回物品图鉴列表 [(name, data)]。"""
        return self._build_list('item', filter_mode)


def make_bestiary_listener(bm):
    """创建图鉴事件监听回调（便于测试直接注入事件）。"""
    def _listener(event):
        try:
            et = event.event_type
            data = event.data or {}
            player = getattr(event, 'context', None)
            if et == EventType.BATTLE_VICTORY:
                floor = data.get('floor', 1)
                names = data.get('enemy_names')
                if isinstance(names, list) and names:
                    for name in names:
                        if data.get('is_boss'):
                            bm.record_boss(name, floor, player=player)
                        else:
                            bm.record_enemy(name, floor, player=player)
                else:
                    name = data.get('enemy_name', '未知敌人')
                    if data.get('is_boss'):
                        bm.record_boss(name, floor, player=player)
                    else:
                        bm.record_enemy(name, floor, player=player)
            elif et == EventType.ITEM_PICKUP:
                name = data.get('name') or data.get('item_name') or '未知物品'
                rarity = data.get('rarity', 'common')
                bm.record_item(name, rarity,
                               icon=data.get('icon'), icon_type=data.get('icon_type'),
                               player=player)
        except Exception:
            pass
    return _listener


def attach_bestiary_listener():
    """接入事件系统，自动记录图鉴"""
    try:
        from events import EventSystem
        es = EventSystem.get()
        bm = BestiaryManager.get()
        listener = make_bestiary_listener(bm)
        for et_val in sorted(set(v for v in vars(EventType).values()
                                 if isinstance(v, str) and not v.startswith('_'))):
            es.register_listener(et_val, listener)
        return True
    except Exception:
        return False
