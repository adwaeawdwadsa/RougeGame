# -*- coding: utf-8 -*-
"""存档/读档管理：3 个槽位 + 自动存档"""
import json
import os
import time

from settings import DATA_DIR

SAVE_DIR = os.path.join(DATA_DIR, 'saves')
SLOT_COUNT = 3


def _ensure_save_dir():
    if not os.path.exists(SAVE_DIR):
        os.makedirs(SAVE_DIR, exist_ok=True)


def _slot_filename(slot_index):
    if isinstance(slot_index, int) and 0 <= slot_index < SLOT_COUNT:
        return os.path.join(SAVE_DIR, f'save_slot_{slot_index}.json')
    if slot_index == 'auto':
        return os.path.join(SAVE_DIR, 'save_auto.json')
    raise ValueError(f'非法存档槽位: {slot_index}')


def list_slots():
    """返回所有槽位信息（包括自动存档），每个槽位是字典或None"""
    _ensure_save_dir()
    slots = []
    for i in range(SLOT_COUNT):
        path = _slot_filename(i)
        slots.append(_read_slot_info(path, i))
    # 自动存档作为额外槽位返回（key='auto'）
    auto_path = _slot_filename('auto')
    auto_info = _read_slot_info(auto_path, 'auto')
    return slots, auto_info


def _read_slot_info(path, slot):
    if not os.path.exists(path):
        return None
    try:
        with open(path, 'r', encoding='utf-8') as f:
            data = json.load(f)
        player = data.get('player', {})
        return {
            'slot': slot,
            'path': path,
            'timestamp': data.get('timestamp', 0),
            'saved_at': data.get('saved_at', ''),
            'class_name': player.get('class_name', ''),
            'level': player.get('level', 1),
            'floor': data.get('dungeon_floor', 1),
            'gold': player.get('gold', 0),
            'kills': data.get('total_kills', 0),
        }
    except Exception:
        return None


def save_game(game_state, slot_index):
    """将游戏状态保存到指定槽位（0,1,2）或 'auto' 自动档"""
    _ensure_save_dir()
    path = _slot_filename(slot_index)
    now = time.time()
    data = {
        'version': 1,
        'timestamp': int(now),
        'saved_at': time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(now)),
        'difficulty': game_state.settings.get('difficulty', 'normal'),
        'state': game_state.state,
        'dungeon_floor': game_state.dungeon_floor,
        'enemies_defeated_floor': game_state.enemies_defeated_floor,
        'enemies_per_floor': game_state.enemies_per_floor,
        'boss_floor_interval': getattr(game_state, 'boss_floor_interval', 3),
        'total_kills': game_state.total_kills,
        'total_gold': game_state.total_gold,
        'in_village': getattr(game_state, 'in_village', True),
        'game_mode': getattr(game_state, 'game_mode', 'normal'),
        'ending_shown': bool(getattr(game_state, '_ending_shown', False)),
        'rebirth_count': getattr(game_state, 'rebirth_count', 0),
        'rebirth_points': getattr(game_state, 'rebirth_points', 0),
        'rebirth_perks': getattr(game_state, 'rebirth_perks', {}),
        'player': _player_to_dict(game_state.player) if game_state.player else None,
    }
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    return True, path


def load_game(game_state, slot_index):
    """从指定槽位读档；成功返回True，失败返回(False, 原因)"""
    path = _slot_filename(slot_index)
    if not os.path.exists(path):
        return False, '存档不存在'
    try:
        with open(path, 'r', encoding='utf-8') as f:
            data = json.load(f)
    except Exception as e:
        return False, f'存档损坏: {e}'

    version = data.get('version', 0)
    if version != 1:
        return False, f'不兼容的存档版本: {version}'

    if not data.get('player'):
        return False, '存档缺少玩家数据'

    # 恢复 settings.difficulty
    if 'difficulty' in data:
        game_state.settings['difficulty'] = data['difficulty']

    # 恢复 game_state 字段
    game_state.state = data.get('state', 'game')
    game_state.dungeon_floor = data.get('dungeon_floor', 1)
    game_state.enemies_defeated_floor = data.get('enemies_defeated_floor', 0)
    game_state.enemies_per_floor = data.get('enemies_per_floor', 5)
    game_state.boss_floor_interval = data.get('boss_floor_interval', 3)
    game_state.total_kills = data.get('total_kills', 0)
    game_state.total_gold = data.get('total_gold', 0)
    game_state.in_village = data.get('in_village', True)
    game_state.game_mode = data.get('game_mode', 'normal')
    game_state.rebirth_count = data.get('rebirth_count', 0)
    game_state.rebirth_points = data.get('rebirth_points', 0)
    game_state.rebirth_perks = data.get('rebirth_perks', {})
    # 恢复通关结局触发标记; 结局界面不存档, 读档回到探索状态
    game_state._ending_shown = bool(data.get('ending_shown', False))
    game_state.ending_type = None
    if game_state.state == 'ending':
        game_state.state = 'game'
    # 未解锁困难难度时回退普通难度(旧存档可能保存了困难)
    game_state.normalize_settings_difficulty()

    # 恢复玩家
    ok, player_or_msg = _player_from_dict(data['player'])
    if not ok:
        return False, player_or_msg
    game_state.player = player_or_msg

    # 战斗状态重置
    game_state.battle_active = False
    game_state.in_battle = False
    game_state.active_menu = None
    game_state.current_enemy = None
    game_state.player_turn = True
    game_state.turn_count = 0
    game_state.game_over = False

    # 刷新商店以便与当前层数匹配
    try:
        game_state.refresh_shop()
    except Exception:
        pass

    # 重新计算套装效果
    try:
        from set_effects import get_active_set_bonuses
        player = game_state.player
        if player and hasattr(player, 'equipped_items'):
            player._active_set_bonuses = get_active_set_bonuses(player)
    except Exception:
        pass

    # 仅恢复未序列化的转生百分比修饰符，扁平属性/金币已在存档中，不能重复叠加
    try:
        from rebirth import restore_rebirth_modifiers
        restore_rebirth_modifiers(game_state)
    except Exception:
        pass

    return True, '读档成功'


def delete_slot(slot_index):
    path = _slot_filename(slot_index)
    if os.path.exists(path):
        try:
            os.remove(path)
            return True
        except Exception:
            return False
    return True


# ===== Player 序列化 =====

def _player_to_dict(p):
    # 装备/背包物品直接整份序列化(实例自带全部数据)。
    # 动态物品不再注册进全局 ITEMS,旧的 embedded_items 机制已移除。
    equipped_saved = {slot: (dict(it) if it else None)
                      for slot, it in (p.equipped_items or {}).items()}
    inv_saved = [dict(it) for it in (p.inventory or [])]

    # 计算基础属性: 临时剥离装备与套装贡献后快照,再原样恢复。
    # 读档时以基础属性为准并用当前逻辑重施,存档不固化"总属性"
    hp_saved, mp_saved = p.hp, p.mp
    equipped_vals = [it for it in equipped_saved.values() if it]
    # 套装贡献也必须从基础属性快照中剥离,否则读档重施会重复计算;
    # 百分比 _set_ 修饰符本就不入库,读档后按装备重算
    from items import _apply_item_contribution, _apply_set_bonus_delta
    cached_sets = getattr(p, '_active_set_bonuses', {})
    for it in equipped_vals:
        _apply_item_contribution(p, it, -1)
    _apply_set_bonus_delta(p, cached_sets, {})
    base_stats = {'max_hp': p.max_hp, 'max_mp': p.max_mp,
                  'attack': p.attack, 'defense': p.defense, 'speed': p.speed}
    # 先恢复装备,使序列化的 element_dmg = 基础 + 装备(不含套装);
    # 读档时装备会被剥离再重施,套装元素伤害随后单独重施
    for it in equipped_vals:
        _apply_item_contribution(p, it, +1)
    element_saved = dict(p.element_dmg)
    # 最后恢复套装贡献,玩家回到存档前的完整状态
    _apply_set_bonus_delta(p, {}, cached_sets)
    p.hp = min(hp_saved, p.max_hp)
    p.mp = min(mp_saved, p.max_mp)

    return {
        'name': p.name,
        'class_name': getattr(p, 'char_class', 'warrior'),
        'level': p.level,
        'exp': p.exp,
        'exp_to_next': p.exp_to_next,
        'hp': p.hp,
        'max_hp': p.max_hp,
        'mp': p.mp,
        'max_mp': p.max_mp,
        'attack': p.attack,
        'defense': p.defense,
        'speed': p.speed,
        'shield': getattr(p, 'shield', 0),
        'gold': getattr(p, 'gold', 0),
        'alive': p.is_alive,
        'skill_levels': list(p.skill_levels),
        'skill_points': p.skill_points,
        'unlocked_skills': sorted(getattr(p, 'unlocked_skills', set())),
        'talent_points': p.talent_points,
        'learned_talents': dict(p.learned_talents),
        'element_dmg': element_saved,
        'element_resist': dict(p.element_resist),
        'buffs': [dict(b) for b in (getattr(p, 'buffs', None) or [])],
        'base_stats': base_stats,
        'inventory': inv_saved,
        'equipped_items': equipped_saved,
    }


def _player_from_dict(d):
    from character import Player
    from items import ITEMS

    try:
        p = Player(name=d.get('name', '勇者'), char_class=d.get('class_name', 'warrior'))
    except Exception as e:
        return False, f'无法重建玩家对象: {e}'

    # 旧版存档可能带有 embedded_items(动态物品注册机制已移除), 直接忽略;
    # 物品实例本身已整份序列化, 无需再注册回 ITEMS

    p.level = d.get('level', 1)
    p.exp = d.get('exp', 0)
    p.exp_to_next = d.get('exp_to_next') or Player.exp_to_next_for_level(p.level)
    p.max_hp = d.get('max_hp', p.max_hp)
    p.hp = d.get('hp', p.max_hp)
    p.max_mp = d.get('max_mp', p.max_mp)
    p.mp = d.get('mp', p.max_mp)
    p.attack = d.get('attack', p.attack)
    p.defense = d.get('defense', p.defense)
    p.speed = d.get('speed', p.speed)
    p.shield = d.get('shield', 0)
    p.gold = d.get('gold', 0)
    p.is_alive = d.get('alive', True)

    # 技能等级（若存档技能与当前版本技能数量不匹配则裁剪/补齐）
    skill_levels = d.get('skill_levels', [1] * len(p.skills))
    if len(skill_levels) >= len(p.skills):
        p.skill_levels = skill_levels[:len(p.skills)]
    else:
        p.skill_levels = skill_levels + [1] * (len(p.skills) - len(skill_levels))
    p.skill_points = d.get('skill_points', 0)
    # 技能解锁状态: 旧存档无此字段时按等级补算(至少解锁初始4个技能)
    raw_unlocked = d.get('unlocked_skills')
    p.unlocked_skills = set()
    if isinstance(raw_unlocked, (list, tuple, set)):
        for idx in raw_unlocked:
            try:
                idx = int(idx)
            except (TypeError, ValueError):
                continue
            if 0 <= idx < len(p.skills):
                p.unlocked_skills.add(idx)
    p.unlock_skills_for_level(notify=False)
    p.talent_points = d.get('talent_points', 0)
    p.learned_talents = dict(d.get('learned_talents', {}))

    p.element_dmg = {'fire': 0, 'ice': 0, 'lightning': 0, 'poison': 0, 'shadow': 0}
    p.element_dmg.update(d.get('element_dmg', {}) or {})
    p.element_resist = {'fire': 0, 'ice': 0, 'lightning': 0, 'poison': 0, 'shadow': 0}
    p.element_resist.update(d.get('element_resist', {}) or {})

    p.buffs = list(d.get('buffs', []) or [])
    p.shield = d.get('shield', 0)

    # 背包与装备
    p.inventory = list(d.get('inventory', []) or [])
    equipped = d.get('equipped_items', {}) or {}
    for slot in list(p.equipped_items.keys()):
        p.equipped_items[slot] = equipped.get(slot)

    # 新版存档: 以基础属性为准,用当前装备结算逻辑重施贡献,
    # 词条/元素/百分比通道全部重建(旧逻辑的重复计算/残留一并自愈);
    # 旧版存档无 base_stats, 保持读入的总属性不变(套装也不重施,避免双重计算)
    base_stats = d.get('base_stats')
    if base_stats:
        from items import _apply_item_contribution, _apply_set_bonus_delta
        from set_effects import get_active_set_bonuses
        hp_saved, mp_saved = p.hp, p.mp
        eq_items = [it for it in p.equipped_items.values() if it]
        for it in eq_items:
            _apply_item_contribution(p, it, -1)
        p.max_hp = base_stats.get('max_hp', p.max_hp)
        p.max_mp = base_stats.get('max_mp', p.max_mp)
        p.attack = base_stats.get('attack', p.attack)
        p.defense = base_stats.get('defense', p.defense)
        p.speed = base_stats.get('speed', p.speed)
        for it in eq_items:
            _apply_item_contribution(p, it, +1)
        p.hp = min(hp_saved, p.max_hp)
        p.mp = min(mp_saved, p.max_mp)
        # 套装全部从空状态重施(扁平/元素/百分比三通道一次性重建),
        # 缓存初始化为空,保证后续换装差值结算基准正确
        fresh_sets = get_active_set_bonuses(p)
        p._active_set_bonuses = {}
        _apply_set_bonus_delta(p, {}, fresh_sets)
        p._active_set_bonuses = fresh_sets
        # 套装/装备的生命与魔力上限重建不应改变存档时的当前值
        p.hp = max(0, min(hp_saved, p.max_hp))
        p.mp = max(0, min(mp_saved, p.max_mp))

    return True, p
