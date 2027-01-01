# -*- coding: utf-8 -*-
"""村庄 NPC 支线与服务：铁匠、炼金师、酒馆老板（星轨先知见 npc_system.py）。"""
import random

from npc_system import NPC_NAME as SEER_NAME, NPC_PORTRAIT as SEER_PORTRAIT, NPC_TITLE as SEER_TITLE

NPC_IDS = ('astral_seer', 'blacksmith', 'alchemist', 'tavern')

NPC_DATA = {
    'astral_seer': {
        'id': 'astral_seer',
        'name': SEER_NAME,
        'title': SEER_TITLE,
        'portrait': SEER_PORTRAIT,
        'color': (210, 180, 255),
        'short': '星轨占卜 / 星辉祝福',
    },
    'blacksmith': {
        'id': 'blacksmith',
        'name': '铁匠 · 格罗姆',
        'title': '炉火与钢铁的守望者',
        'portrait': '068_card_0.png',
        'color': (236, 168, 110),
        'short': '锻造强化 / 铁匠支线',
    },
    'alchemist': {
        'id': 'alchemist',
        'name': '炼金师 · 薇拉',
        'title': '草药与蒸馏的炼金术士',
        'portrait': '086_card_0.png',
        'color': (150, 232, 168),
        'short': '药水合成 / 临时涂油',
    },
    'tavern': {
        'id': 'tavern',
        'name': '酒馆老板 · 巴洛',
        'title': '情报与佣兵的酒馆主人',
        'portrait': '000_card_0.png',
        'color': (255, 204, 128),
        'short': '临时伙伴 / 悬赏情报',
    },
}

SIDEQUEST_DEFS = {
    'blacksmith': {
        'name': '重铸之誓', 'desc': '完成 3 次锻造、强化或装备重铸',
        'target': 3, 'reward_gold': 180, 'reward_essence': 5,
        'unlock_desc': '神品锻造费用 -20%，神品锻造额外 +1 词条',
    },
    'alchemist': {
        'name': '炼金初试', 'desc': '使用 2 次炼金师服务',
        'target': 2, 'reward_gold': 150, 'reward_essence': 0,
        'unlock_desc': '炼金师服务费用 -20%',
    },
    'tavern': {
        'name': '酒馆的耳朵', 'desc': '使用 2 次酒馆服务',
        'target': 2, 'reward_gold': 120, 'reward_essence': 0,
        'unlock_desc': '打听情报免费',
    },
}

SERVICE_COSTS = {
    'alchemist_brew': 40,
    'alchemist_oil': 60,
    'alchemist_elixir': 80,
    'tavern_recruit': 90,
    'tavern_refresh': 50,
    'tavern_rumor': 30,
}

SERVICE_NAMES = {
    'alchemist_brew': '药水合成',
    'alchemist_oil': '元素涂油',
    'alchemist_elixir': '属性药剂',
    'tavern_recruit': '招募临时伙伴',
    'tavern_refresh': '刷新悬赏',
    'tavern_rumor': '打听情报',
}

SERVICE_BUFF_DEFS = {
    'alchemist_oil': {
        'name': '元素涂油', 'battles': 3,
        'desc': '武器涂上炼金油，元素伤害提升。',
        'bonuses': {'elem_damage_mult': 15},
    },
    'alchemist_elixir': {
        'name': '狂战药剂', 'battles': 3,
        'desc': '饮下属性药剂，暴击率与暴击伤害提升。',
        'bonuses': {'crit_rate': 10, 'crit_damage': 20},
    },
    'tavern_recruit': {
        'name': '佣兵 · 阿铁', 'battles': 3,
        'desc': '酒馆佣兵随行，提升技能威力、减伤与金币获取。',
        'bonuses': {'skill_power_mult': 10, 'dmg_reduction': 6, 'gold_bonus': 10},
    },
    'tavern_rumor': {
        'name': '敌人情报', 'battles': 3,
        'desc': '掌握敌人弱点，暴击率与减伤提升。',
        'bonuses': {'crit_rate': 8, 'dmg_reduction': 5},
    },
}

BUFF_STAT_LABELS = {
    'elem_damage_mult': '元素伤害',
    'crit_rate': '暴击率',
    'crit_damage': '暴击伤害',
    'skill_power_mult': '技能倍率',
    'dmg_reduction': '伤害减免',
    'gold_bonus': '金币获取',
    'exp_bonus': '经验获取',
    'lifesteal': '生命汲取',
    'dodge_rate': '闪避率',
}


def get_npc(npc_id):
    return NPC_DATA.get(npc_id or 'astral_seer') or NPC_DATA['astral_seer']


def get_npc_list():
    return [NPC_DATA[nid] for nid in NPC_IDS]


def ensure_npc_state(player):
    """确保玩家身上存在 NPC 支线/特权/服务增益字段（兼容旧存档）。"""
    if player is None:
        return None
    if not isinstance(getattr(player, 'npc_sidequests', None), dict):
        player.npc_sidequests = {}
    if not isinstance(getattr(player, 'npc_perks', None), dict):
        player.npc_perks = {}
    if not isinstance(getattr(player, 'service_buffs', None), dict):
        player.service_buffs = {}
    for npc_id in ('blacksmith', 'alchemist', 'tavern', 'astral_seer'):
        q = player.npc_sidequests.get(npc_id)
        if not isinstance(q, dict):
            if npc_id == 'astral_seer':
                player.npc_sidequests[npc_id] = {
                    'id': 'seer_divination', 'name': '星轨的回应',
                    'desc': '完成 1 次星轨占卜', 'progress': 0, 'target': 1,
                    'done': False, 'claimed': False,
                }
            else:
                d = SIDEQUEST_DEFS[npc_id]
                player.npc_sidequests[npc_id] = {
                    'id': f'{npc_id}_sidequest', 'name': d['name'], 'desc': d['desc'],
                    'progress': 0, 'target': d['target'], 'done': False, 'claimed': False,
                }
    return player


def get_sidequest(player, npc_id):
    if player is None:
        return None
    ensure_npc_state(player)
    return player.npc_sidequests.get(npc_id)


def get_perk(player, key):
    if player is None:
        return False
    perks = getattr(player, 'npc_perks', None) or {}
    return bool(perks.get(key))


def advance_sidequest(player, npc_id, amount=1):
    """推进 NPC 支线进度；新完成时解锁对应特权并返回 True。"""
    if player is None or npc_id not in SIDEQUEST_DEFS:
        return False
    q = get_sidequest(player, npc_id)
    if q.get('done'):
        return False
    q['progress'] = min(int(q.get('target', 1) or 1),
                        int(q.get('progress', 0) or 0) + max(1, int(amount or 1)))
    if q['progress'] >= int(q.get('target', 1) or 1):
        q['done'] = True
        if npc_id == 'blacksmith':
            player.npc_perks['blacksmith_discount'] = True
            player.npc_perks['blacksmith_extra_affix'] = True
        elif npc_id == 'alchemist':
            player.npc_perks['alchemist_discount'] = True
        elif npc_id == 'tavern':
            player.npc_perks['tavern_free_rumor'] = True
        return True
    return False


def claim_sidequest_reward(game_state, player, npc_id):
    """领取已完成支线的奖励，返回 (ok, msg)。"""
    q = get_sidequest(player, npc_id)
    if not q:
        return False, '没有可领取的支线'
    if not q.get('done'):
        return False, f"支线尚未完成（{q.get('progress', 0)}/{q.get('target', 1)}）"
    if q.get('claimed'):
        return False, '该支线奖励已领取'
    q['claimed'] = True
    if npc_id == 'astral_seer':
        gold = 100
        player.gold = int(getattr(player, 'gold', 0) or 0) + gold
        msg = f"星轨支线奖励：获得 {gold} 金币"
    else:
        d = SIDEQUEST_DEFS[npc_id]
        gold = int(d.get('reward_gold', 0) or 0)
        essence = int(d.get('reward_essence', 0) or 0)
        player.gold = int(getattr(player, 'gold', 0) or 0) + gold
        if essence > 0:
            try:
                from items import add_item_to_inventory
                add_item_to_inventory(player, 'forge_essence', quantity=essence)
            except Exception:
                pass
        msg = f"完成支线【{d['name']}】：获得 {gold} 金币" + (f"、{essence} 神铸精粹" if essence else '')
    if game_state is not None:
        game_state.add_log(f"[村庄支线] {msg}", (255, 215, 120))
    return True, msg


# ===== 铁匠：支线推进、折扣与额外词条 =====

def record_blacksmith_work(player, game_state=None, amount=1):
    """锻造/强化/重铸成功后推进铁匠支线。"""
    if player is None:
        return False
    completed = advance_sidequest(player, 'blacksmith', amount)
    if completed and game_state is not None:
        game_state.add_log("[村庄支线] 铁匠支线【重铸之誓】完成！已解锁神品锻造折扣与额外词条",
                           (255, 215, 120))
    return completed


def get_craft_discount(player, recipe):
    """铁匠特权：神品锻造配方金币费用 8 折。"""
    if player is None or not isinstance(recipe, dict):
        return 1.0
    if not get_perk(player, 'blacksmith_discount'):
        return 1.0
    if str(recipe.get('result_type', '')).startswith('forge_divine'):
        return 0.8
    return 1.0


def add_extra_affix(item):
    """铁匠特权：为神品装备追加一条不重复的额外词条。"""
    if not isinstance(item, dict):
        return False
    try:
        from affixes import (AFFIX_POOL, RARITY_AFFIX_COUNT, RARITY_AFFIX_VALUE_MULT,
                             get_affixes_for_category)
        category = item.get('category', 'weapon')
        pool = get_affixes_for_category(category)
        existing = {a.get('id') for a in (item.get('affixes') or [])}
        rarity = item.get('rarity', 'divine')
        order = list(RARITY_AFFIX_COUNT.keys())
        rarity_idx = order.index(rarity) if rarity in order else len(order) - 1
        candidates = [
            a for a in pool if a.get('id') not in existing and (
                a.get('min_rarity') is None or order.index(a['min_rarity']) <= rarity_idx)
        ] or [a for a in AFFIX_POOL if a.get('id') not in existing]
        if not candidates:
            return False
        pick = random.choice(candidates)
        mult = RARITY_AFFIX_VALUE_MULT.get(rarity, 1.0)
        val = int(random.randint(pick['min'], pick['max']) * mult)
        item.setdefault('affixes', []).append({
            'id': pick['id'], 'name': pick['name'], 'type': pick['type'],
            'stat': pick.get('stat'), 'element': pick.get('element'),
            'value': val, 'category': pick.get('category', 'universal'),
        })
        return True
    except Exception:
        return False


# ===== 服务增益（涂油/药剂/佣兵/情报）=====

def apply_service_buff(player, buff_id, game_state=None):
    """为玩家添加/刷新一个持续若干场战斗的服务增益。"""
    if player is None or buff_id not in SERVICE_BUFF_DEFS:
        return False, '未知的服务增益'
    ensure_npc_state(player)
    defn = SERVICE_BUFF_DEFS[buff_id]
    player.service_buffs[buff_id] = {
        'id': buff_id,
        'name': defn['name'],
        'desc': defn['desc'],
        'battles_left': int(defn.get('battles', 3) or 3),
        'bonuses': {str(k): int(v) for k, v in (defn.get('bonuses') or {}).items()},
    }
    if hasattr(player, '_sync_service_buff_modifiers'):
        player._sync_service_buff_modifiers()
    return True, f"获得【{defn['name']}】（持续 {defn.get('battles', 3)} 场战斗）"


def tick_service_buffs(player):
    """战斗胜利后消耗服务增益场次，返回提示列表。"""
    if player is None:
        return []
    ensure_npc_state(player)
    messages = []
    changed = False
    for buff_id, buff in list(player.service_buffs.items()):
        if not isinstance(buff, dict):
            player.service_buffs.pop(buff_id, None)
            changed = True
            continue
        left = int(buff.get('battles_left', 0) or 0) - 1
        name = buff.get('name', '增益')
        if left <= 0:
            player.service_buffs.pop(buff_id, None)
            messages.append(f"{name}已结束")
        else:
            buff['battles_left'] = left
            messages.append(f"{name}剩余 {left} 场战斗")
        changed = True
    if changed and hasattr(player, '_sync_service_buff_modifiers'):
        player._sync_service_buff_modifiers()
    return messages


def format_service_buff_lines(buff):
    parts = []
    for stat, value in (buff.get('bonuses') or {}).items():
        label = BUFF_STAT_LABELS.get(stat, stat)
        parts.append(f"{label}+{int(value)}%")
    return parts


def get_service_cost(player, service_id):
    base = int(SERVICE_COSTS.get(service_id, 0) or 0)
    if service_id == 'tavern_rumor' and get_perk(player, 'tavern_free_rumor'):
        return 0
    if service_id.startswith('alchemist_') and get_perk(player, 'alchemist_discount'):
        return max(1, int(round(base * 0.8)))
    return base


def _pay(player, cost):
    gold = int(getattr(player, 'gold', 0) or 0)
    if gold < cost:
        return False
    if cost > 0:
        player.gold = gold - cost
    return True


def use_alchemist_brew(game_state, player):
    cost = get_service_cost(player, 'alchemist_brew')
    if not _pay(player, cost):
        return False, f"金币不足，药水合成需要 {cost} 金币"
    from items import add_item_to_inventory, add_item_instance_to_inventory
    item = add_item_to_inventory(player, 'potion_blood', quantity=2)
    if item is None:
        item = {
            'id': 'alchemist_brew_potion', 'name': '炼金治疗药水', 'type': 'consumable',
            'category': 'potion', 'rarity': 'uncommon', 'icon': '药', 'icon_type': 'text',
            'description': '炼金师调制的治疗药水', 'effect': {'heal': 120},
            'buy_price': 60, 'sell_price': 20, 'quantity': 2,
        }
        add_item_instance_to_inventory(player, item)
        item_name = item['name']
    else:
        item_name = item.get('name', '生命灵药') if item else '生命灵药'
    advance_sidequest(player, 'alchemist')
    msg = f"药水合成完成：获得 {item_name} x2（花费 {cost} 金币）"
    if game_state is not None:
        game_state.add_log(f"[炼金师] {msg}", (150, 232, 168))
    return True, msg


def use_alchemist_oil(game_state, player):
    cost = get_service_cost(player, 'alchemist_oil')
    if not _pay(player, cost):
        return False, f"金币不足，元素涂油需要 {cost} 金币"
    ok, msg = apply_service_buff(player, 'alchemist_oil', game_state)
    advance_sidequest(player, 'alchemist')
    msg = f"{msg}（花费 {cost} 金币）"
    if game_state is not None:
        game_state.add_log(f"[炼金师] {msg}", (150, 232, 168))
    return ok, msg


def use_alchemist_elixir(game_state, player):
    cost = get_service_cost(player, 'alchemist_elixir')
    if not _pay(player, cost):
        return False, f"金币不足，属性药剂需要 {cost} 金币"
    ok, msg = apply_service_buff(player, 'alchemist_elixir', game_state)
    advance_sidequest(player, 'alchemist')
    msg = f"{msg}（花费 {cost} 金币）"
    if game_state is not None:
        game_state.add_log(f"[炼金师] {msg}", (150, 232, 168))
    return ok, msg


def use_tavern_recruit(game_state, player):
    cost = get_service_cost(player, 'tavern_recruit')
    if not _pay(player, cost):
        return False, f"金币不足，招募临时伙伴需要 {cost} 金币"
    ok, msg = apply_service_buff(player, 'tavern_recruit', game_state)
    advance_sidequest(player, 'tavern')
    msg = f"招募佣兵阿铁成功：{msg}（花费 {cost} 金币）"
    if game_state is not None:
        game_state.add_log(f"[酒馆] {msg}", (255, 204, 128))
    return ok, msg


def use_tavern_refresh(game_state, player):
    cost = get_service_cost(player, 'tavern_refresh')
    if not _pay(player, cost):
        return False, f"金币不足，刷新悬赏需要 {cost} 金币"
    if hasattr(game_state, 'refresh_village_quest'):
        game_state.refresh_village_quest()
    advance_sidequest(player, 'tavern')
    msg = f"悬赏已刷新（花费 {cost} 金币）"
    if game_state is not None:
        game_state.add_log(f"[酒馆] {msg}", (255, 204, 128))
    return True, msg


def get_rumor_text(game_state):
    """根据当前楼层/地区生成一条可用情报。"""
    floor = max(1, int(getattr(game_state, 'dungeon_floor', 1) or 1))
    parts = [f"酒馆里的佣兵说，第 {floor + 1} 层附近游荡着不弱的敌人"]
    try:
        from world_map import get_active_region_id, get_region, get_region_boss_progress
        rid = get_active_region_id(game_state)
        if rid != 'main':
            region = get_region(rid)
            boss_name = (region.get('mini_boss') or {}).get('name', '地区首领')
            kills, remain = get_region_boss_progress(game_state)
            parts.append(f"{region.get('name', '地区')}的首领【{boss_name}】还需约 {remain} 次击杀现身")
        else:
            from character import get_boss_enemy
            parts.append("主塔每 5 层有 BOSS 镇守，记得提前备好药水")
    except Exception:
        parts.append("主塔深处有强敌镇守，记得提前备好药水")
    return "；".join(parts) + "。"


def use_tavern_rumor(game_state, player):
    cost = get_service_cost(player, 'tavern_rumor')
    if not _pay(player, cost):
        return False, f"金币不足，打听情报需要 {cost} 金币"
    ok, msg = apply_service_buff(player, 'tavern_rumor', game_state)
    rumor = get_rumor_text(game_state)
    advance_sidequest(player, 'tavern')
    msg = f"{msg}（花费 {cost} 金币）\n情报：{rumor}"
    if game_state is not None:
        game_state.add_log(f"[酒馆] {msg}", (255, 204, 128))
    return ok, msg


# ===== 对话文本 / 选项 =====

def get_greeting_text(game_state, npc_id):
    player = getattr(game_state, 'player', None)
    q = get_sidequest(player, npc_id) if player is not None else None
    if npc_id == 'blacksmith':
        if q and q.get('done'):
            return "炉火正旺，你的意志也经得起锤炼。支线【重铸之誓】已完成，我的折扣与手艺随时为你效劳。"
        return "想打造神兵，还是强化手头的家伙？替我完成几件活计，我会把压箱底的手艺交给你。"
    if npc_id == 'alchemist':
        if q and q.get('done'):
            return "试管里的颜色告诉我，你是个值得信赖的客人。炼金服务给你八折。"
        return "需要药水、涂油还是药剂？让我看看你的配方……顺便帮我试试新调制的药剂吧。"
    if npc_id == 'tavern':
        if q and q.get('done'):
            return "消息灵通的客人，酒馆永远欢迎你。想听什么风声，尽管开口。"
        return "坐吧，旅者。我这里有好酒、佣兵，还有你想知道的消息。"
    return ""


def get_npc_choices(game_state, npc_id):
    """返回非星轨先知 NPC 的对话按钮 [(label, action, color)]。"""
    player = getattr(game_state, 'player', None)
    q = get_sidequest(player, npc_id) if player is not None else None
    choices = []
    if npc_id == 'blacksmith':
        discount_tag = '神品 8 折' if get_perk(player, 'blacksmith_discount') else '锻造/强化'
        choices.append((f"前往锻造台（{discount_tag}）", 'npc_goto_crafting', (236, 168, 110)))
    elif npc_id == 'alchemist':
        choices.append((f"药水合成（{get_service_cost(player, 'alchemist_brew')} 金币）",
                        'npc_alchemist_brew', (150, 232, 168)))
        choices.append((f"元素涂油（{get_service_cost(player, 'alchemist_oil')} 金币，3 场）",
                        'npc_alchemist_oil', (120, 210, 220)))
        choices.append((f"属性药剂（{get_service_cost(player, 'alchemist_elixir')} 金币，3 场）",
                        'npc_alchemist_elixir', (230, 200, 120)))
    elif npc_id == 'tavern':
        choices.append((f"招募临时伙伴（{get_service_cost(player, 'tavern_recruit')} 金币，3 场）",
                        'npc_tavern_recruit', (255, 204, 128)))
        choices.append((f"刷新悬赏（{get_service_cost(player, 'tavern_refresh')} 金币）",
                        'npc_tavern_refresh', (255, 180, 100)))
        rumor_cost = get_service_cost(player, 'tavern_rumor')
        label = "打听情报（免费）" if rumor_cost == 0 else f"打听情报（{rumor_cost} 金币）"
        choices.append((label, 'npc_tavern_rumor', (170, 210, 255)))
    if q and q.get('done') and not q.get('claimed'):
        choices.append(("领取支线奖励", 'npc_claim_sidequest', (255, 215, 120)))
    choices.append(("离开", 'close_npc_dialogue', (200, 200, 210)))
    return choices
