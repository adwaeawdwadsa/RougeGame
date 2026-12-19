# bestiary.py
"""图鉴系统 — 记录已遇到的敌人和已获得的物品"""
import os
import json
import time

from settings import DATA_DIR

SAVE_DIR = os.path.join(DATA_DIR, 'saves')
BESTIARY_FILE = os.path.join(SAVE_DIR, 'bestiary.json')


class BestiaryManager:
    """图鉴管理器（单例）"""
    _instance = None

    @classmethod
    def get(cls):
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def __init__(self):
        self.enemies_encountered = {}   # {enemy_name: {'count': int, 'first_floor': int, 'last_floor': int}}
        self.items_obtained = {}        # {item_name: {'count': int, 'rarity': str}}
        self.bosses_defeated = {}       # {boss_name: {'count': int, 'floor': int}}
        self._dirty = False
        self._last_save_time = 0
        self._load()

    def _load(self):
        try:
            if os.path.exists(BESTIARY_FILE):
                with open(BESTIARY_FILE, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    self.enemies_encountered = data.get('enemies', {})
                    self.items_obtained = data.get('items', {})
                    self.bosses_defeated = data.get('bosses', {})
        except Exception:
            pass

    def save(self, force=False):
        """保存到磁盘。force=True 立即保存，否则防抖（至少间隔 2 秒）"""
        if not force:
            now = time.time()
            if now - self._last_save_time < 2:
                self._dirty = True
                return
        try:
            os.makedirs(SAVE_DIR, exist_ok=True)
            with open(BESTIARY_FILE, 'w', encoding='utf-8') as f:
                json.dump({
                    'enemies': self.enemies_encountered,
                    'items': self.items_obtained,
                    'bosses': self.bosses_defeated,
                }, f, ensure_ascii=False, indent=2)
            self._dirty = False
            self._last_save_time = time.time()
        except Exception:
            pass

    def flush(self):
        """主循环退出时调用，确保脏数据写入磁盘"""
        if self._dirty:
            self.save(force=True)

    def record_enemy(self, name, floor):
        """记录遇到的敌人"""
        if name not in self.enemies_encountered:
            self.enemies_encountered[name] = {'count': 0, 'first_floor': floor, 'last_floor': floor}
        entry = self.enemies_encountered[name]
        entry['count'] += 1
        entry['last_floor'] = max(entry['last_floor'], floor)
        self.save()

    def record_boss(self, name, floor):
        """记录击败的BOSS"""
        if name not in self.bosses_defeated:
            self.bosses_defeated[name] = {'count': 0, 'floor': floor}
        self.bosses_defeated[name]['count'] += 1
        self.bosses_defeated[name]['floor'] = floor
        self.save()

    def record_item(self, name, rarity='common', icon=None, icon_type=None):
        """记录获得的物品。

        icon/icon_type 为可选参数: 动态生成的物品(名称池随机)无法从名称反查图标,
        记录时顺带保存图标信息, 图鉴界面即可显示真实缩略图。
        """
        if name not in self.items_obtained:
            self.items_obtained[name] = {'count': 0, 'rarity': rarity,
                                         'icon': icon, 'icon_type': icon_type}
        else:
            # 老记录可能没有图标, 仅在新信息缺失时补齐
            if self.items_obtained[name].get('icon') is None and icon:
                self.items_obtained[name]['icon'] = icon
                self.items_obtained[name]['icon_type'] = icon_type
        self.items_obtained[name]['count'] += 1
        self.save()

    def get_enemy_list(self):
        """返回敌人图鉴列表"""
        return sorted(self.enemies_encountered.items(), key=lambda x: x[1]['first_floor'])

    def get_boss_list(self):
        """返回BOSS图鉴列表"""
        return sorted(self.bosses_defeated.items(), key=lambda x: x[1]['floor'])

    def get_item_list(self):
        """返回物品图鉴列表"""
        return sorted(self.items_obtained.items(), key=lambda x: x[0])

    def get_stats(self):
        """返回图鉴统计"""
        return {
            'enemy_count': len(self.enemies_encountered),
            'boss_count': len(self.bosses_defeated),
            'item_count': len(self.items_obtained),
        }


def attach_bestiary_listener():
    """接入事件系统，自动记录图鉴"""
    try:
        from events import EventType, EventSystem
        es = EventSystem.get()
        bm = BestiaryManager.get()

        def _listener(event):
            try:
                et = event.event_type
                data = event.data or {}
                if et == EventType.BATTLE_VICTORY:
                    name = data.get('enemy_name', '未知敌人')
                    floor = data.get('floor', 1)
                    bm.record_enemy(name, floor)
                    if data.get('is_boss'):
                        bm.record_boss(name, floor)
                elif et == EventType.ITEM_PICKUP:
                    name = data.get('name', '未知物品')
                    rarity = data.get('rarity', 'common')
                    bm.record_item(name, rarity,
                                   icon=data.get('icon'), icon_type=data.get('icon_type'))
            except Exception:
                pass

        for et_val in sorted(set(v for v in vars(EventType).values() if isinstance(v, str) and not v.startswith('_'))):
            es.register_listener(et_val, _listener)
        return True
    except Exception:
        return False
