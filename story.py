# -*- coding: utf-8 -*-
"""剧情演出与结局回廊：序章、楼层主线章节、BOSS 台词/世界变化、结局图鉴。"""
import json
import os

STORY_CHAPTERS = {
    'prologue': {
        'id': 'prologue', 'floor': 1, 'title': '序章 · 主塔的召唤',
        'lines': [
            "王国的地平线上，一座名为「试炼主塔」的巨塔拔地而起。",
            "塔中回荡着古老的契约，吞噬着被它选中的灵魂。",
            "你带着仅有的武器与行囊踏入塔门——为了寻回失落的真相，也为了斩断轮回。",
            "塔内的守关者正在等待下一位挑战者，而你的名字，将从这里开始被书写。",
        ],
    },
    'ch3': {
        'id': 'ch3', 'floor': 3, 'title': '第三章 · 钢铁与誓言',
        'lines': [
            "第三层的石壁上刻满了旧日铁匠的誓言：「凡经我手者，必不屈服于黑暗。」",
            "塔中的怪物似乎也畏惧那些铭文，它们在火光边缘低吼着退去。",
            "村庄的铁匠格罗姆或许知道这些誓言的来历，也许该回去问问他。",
        ],
    },
    'ch5': {
        'id': 'ch5', 'floor': 5, 'title': '第五章 · 深渊的回声',
        'lines': [
            "越往塔顶，空气越沉重。你听见自己的心跳在石廊中反复回响。",
            "某个遥远的声音低语着：轮回并非诅咒，而是某人设下的枷锁。",
            "星轨先知奥瑞恩曾说过，三度轮回者将窥见真相——你开始明白这句话的分量。",
        ],
    },
    'ch10': {
        'id': 'ch10', 'floor': 10, 'title': '第十章 · 命运的分岔',
        'lines': [
            "第十层的门前，两道光痕向不同方向延伸：一条通往力量，一条通往记忆。",
            "你意识到，真正的敌人也许并不在塔顶，而在每一次选择之后的自己。",
            "无论选择哪条路，塔顶的守关者都在等着你。",
        ],
    },
    'ch15': {
        'id': 'ch15', 'floor': 15, 'title': '第十五章 · 守关者',
        'lines': [
            "第十五层的穹顶下，守关者缓缓抬起头，眼中映出你前世的影子。",
            "「又见面了，旅者。」它的声音像从塔底传来，「这一次，你能斩断它吗？」",
            "答案不在言语里，而在你手中的武器上。",
        ],
    },
    'ch16': {
        'id': 'ch16', 'floor': 16, 'title': '第十六章 · 深渊回廊',
        'lines': [
            "塔顶的阶梯并未通向天空，而是向下延伸，通往被遗忘的深渊回廊。",
            "这里的空气带着腐朽的甜味，墙壁上刻满了历代失败者的名字。",
            "回廊尽头，有什么东西正在等待——那是连守关者都畏惧的存在。",
        ],
    },
    'ch30': {
        'id': 'ch30', 'floor': 30, 'title': '第三十章 · 奈落之底',
        'lines': [
            "回廊的尽头，一扇由黑曜石铸成的巨门缓缓开启。",
            "「终于有人走到这里了。」深渊主宰·奈落的声音在虚空中回响。",
            "它抬起手，整座回廊的阴影都化作利刃——最后一战，开始了。",
        ],
    },
}

CHAPTER_ORDER = ['prologue', 'ch3', 'ch5', 'ch10', 'ch15', 'ch16', 'ch30']


def get_chapter(chapter_id):
    return STORY_CHAPTERS.get(chapter_id)


def get_chapter_for_floor(floor):
    """返回该楼层触发的剧情章节（仅 3/5/10/15 层触发主线章节）。"""
    try:
        floor = int(floor or 1)
    except (TypeError, ValueError):
        floor = 1
    for chapter in STORY_CHAPTERS.values():
        if chapter.get('floor') == floor and chapter.get('id') != 'prologue':
            return chapter
    return None


def get_boss_dialogue(game_state, enemy=None):
    """生成 BOSS 战前登场台词，返回 {'speaker', 'text'}。"""
    enemy = enemy or getattr(game_state, 'current_enemy', None)
    name = getattr(enemy, 'name', '守关者') if enemy is not None else '守关者'
    floor = max(1, int(getattr(game_state, 'dungeon_floor', 1) or 1))
    if getattr(enemy, 'is_region_boss', False):
        text = f"「这里是我的领地，{name} 从不退让。」——它踏碎了脚下的岩石，向你逼近。"
    elif getattr(enemy, 'is_abyss_boss', False):
        text = f"「深渊从未有过尽头，{name} 便是尽头本身。」——阴影在它身后张开了双翼。"
    elif floor >= 15:
        text = f"「轮回的锁链就在你眼前，{name} 在此等候多时。」"
    elif floor % 5 == 0:
        text = f"「塔的意志不容违逆。」{name} 的声音在石廊中回荡。"
    else:
        text = f"{name} 从阴影中现身，挡住了通往更高层的道路。"
    return {'speaker': name, 'text': text}


def get_boss_defeat_world_change(game_state, floor=None, enemy=None):
    """BOSS 被击败后的世界变化描述。"""
    floor = int(floor if floor is not None else getattr(game_state, 'dungeon_floor', 1) or 1)
    if getattr(enemy, 'is_region_boss', False):
        return "地区首领倒下了，笼罩这片地区的阴霾散开，远方的村庄传来欢呼。"
    if getattr(enemy, 'is_abyss_boss', False):
        return "深渊主宰轰然倒下，回廊尽头的黑曜石巨门崩解，深渊的阴影第一次褪去。"
    if floor >= 15:
        return "守关者轰然倒下，塔顶的契约之光开始松动，世界仿佛屏住了呼吸。"
    if floor >= 10:
        return "高层的石门缓缓开启，塔内的回声变得清晰，仿佛有谁在为你让路。"
    return "BOSS 的倒下震动了塔身，石廊深处亮起微弱的灯火，新的道路显现。"


# ===== 真结局隐藏条件 =====

def get_region_boss_status(game_state):
    """返回 (已击败地区数, 地区总数, 未击败地区id列表)。"""
    player = getattr(game_state, 'player', None)
    defeated = getattr(player, 'region_boss_defeated', None) or {}
    try:
        from world_map import REGIONS
        region_ids = [rid for rid in REGIONS.keys() if rid != 'main']
    except Exception:
        region_ids = ['forest', 'volcano', 'tundra', 'highland', 'crypt']
    missing = [rid for rid in region_ids if not int(defeated.get(rid, 0) or 0)]
    return len(region_ids) - len(missing), len(region_ids), missing


def is_seer_sidequest_done(game_state):
    player = getattr(game_state, 'player', None)
    quests = getattr(player, 'npc_sidequests', None) or {}
    q = quests.get('astral_seer')
    return bool(isinstance(q, dict) and q.get('done'))


def check_true_ending_conditions(game_state):
    """检查真结局隐藏条件，返回 (是否满足, 未满足条件列表)。"""
    missing = []
    from rebirth import is_unlocked
    if not is_unlocked(game_state, 'unlock_ending'):
        missing.append('完成 3 次转生')
    done_regions, total_regions, missing_regions = get_region_boss_status(game_state)
    if missing_regions:
        missing.append(f'击败全部地区首领（{done_regions}/{total_regions}）')
    if not is_seer_sidequest_done(game_state):
        missing.append('完成星轨先知支线（进行一次星轨占卜）')
    return (len(missing) == 0), missing


# ===== 结局回廊（跨存档持久化）=====

ENDING_GALLERY = {
    'normal': {
        'id': 'normal', 'title': '通关结局 · 黎明之前',
        'condition': '击败第 15 层守关者',
        'desc': '守关者倒下，地牢的阴霾暂时散去；但地牢最深处的秘密，仍无人知晓。',
        'lines': [
            '你击败了盘踞地牢深处的守关者，地牢的阴霾暂时散去。',
            '勇者的名字被吟游诗人传唱，但关于地牢最深处的秘密，仍无人知晓……',
            '（据说，经历 3 次转生轮回的勇者，将窥见命运的真相。）',
        ],
    },
    'true': {
        'id': 'true', 'title': '真结局 · 轮回的终章',
        'condition': '3 次转生 + 击败全部地区首领 + 完成星轨先知支线',
        'desc': '三度轮回的记忆汇聚，你斩断古老契约的锁链，走出没有终点的自由。',
        'lines': [
            '当守关者倒下的那一刻，你听见了来自灵魂深处的回响——',
            '三度轮回的记忆如潮水般涌来：每一次倒下、每一次重生，都是你亲手写下的命运。',
            '地牢的尽头并非终点，而是轮回的起点。你终于明白，束缚这个世界的是古老的契约。',
            '你举起武器，将前世的执念化作光芒，斩断了循环的锁链。',
            '黎明破晓，地牢崩塌。这一次，你终于走出了轮回，迎向没有终点的自由。',
        ],
    },
    'abyss': {
        'id': 'abyss', 'title': '深渊结局 · 奈落之底',
        'condition': '击败第 30 层深渊主宰·奈落',
        'desc': '你穿过深渊回廊，在奈落之底终结了连守关者都畏惧的存在。',
        'lines': [
            '深渊主宰·奈落倒下的瞬间，回廊中回荡千年的低语终于停息。',
            '那些刻在墙上的名字逐一亮起微光，像是终于等到了有人替他们走完这条路。',
            '黑曜石巨门崩解，深渊的阴影褪去，你回头望向来时的阶梯。',
            '塔顶的晨光第一次照进回廊，你带着所有前人的记忆，继续向前。',
        ],
    },
}
ENDING_ORDER = ['normal', 'true', 'abyss']


def _gallery_path():
    try:
        import save_manager
        base = save_manager.SAVE_DIR
    except Exception:
        base = 'saves'
    return os.path.join(base, 'endings.json')


def load_unlocked_endings():
    path = _gallery_path()
    try:
        with open(path, 'r', encoding='utf-8') as f:
            data = json.load(f)
        if isinstance(data, list):
            return [e for e in data if e in ENDING_GALLERY]
        if isinstance(data, dict) and isinstance(data.get('unlocked'), list):
            return [e for e in data['unlocked'] if e in ENDING_GALLERY]
    except Exception:
        pass
    return []


def record_ending_unlocked(ending_type):
    """记录已解锁结局（跨存档），返回是否新增。"""
    if ending_type not in ENDING_GALLERY:
        return False
    unlocked = load_unlocked_endings()
    if ending_type in unlocked:
        return False
    unlocked.append(ending_type)
    path = _gallery_path()
    try:
        os.makedirs(os.path.dirname(path) or '.', exist_ok=True)
        tmp = path + '.tmp'
        with open(tmp, 'w', encoding='utf-8') as f:
            json.dump({'unlocked': unlocked}, f, ensure_ascii=False, indent=2)
        os.replace(tmp, path)
    except Exception:
        pass
    return True
