# auction.py
"""商店拍卖行 / 特殊商人系统

拍卖行：限时物品，价格随时间波动，可低买高卖。
黑市商人：用HP/MP换取稀有道具。
"""
import random
import time


# ========== 拍卖行 ==========
def generate_auction_items(floor, count=6, player_class=None):
    """生成拍卖行物品（价格波动、限时）"""
    from items import (ITEMS, create_item_instance, get_random_item_by_rarity,
                       ITEM_RARITY, CLASS_ELEMENT_PREFERENCE)
    
    auction_items = []
    seen_ids = set()
    
    for _ in range(count):
        # 拍卖行偏好高稀有度
        roll = random.random()
        if roll < 0.10:
            rarity = 'legendary'
        elif roll < 0.30:
            rarity = 'epic'
        elif roll < 0.60:
            rarity = 'rare'
        else:
            rarity = 'uncommon'
        
        item_id = get_random_item_by_rarity(rarity, player_class=player_class)
        if not item_id or item_id in seen_ids:
            continue
        seen_ids.add(item_id)
        
        item = create_item_instance(item_id, preferred_element=CLASS_ELEMENT_PREFERENCE.get(player_class))
        if not item:
            continue
        
        base_price = item.get('buy_price', 50)
        # 拍卖行价格波动：0.7x ~ 1.5x
        price_modifier = random.uniform(0.7, 1.5)
        auction_price = max(1, int(base_price * price_modifier * (1 + floor * 0.1)))
        
        # 拍卖行可以卖出更高价
        sellback_price = max(1, int(auction_price * 0.8))
        
        auction_items.append({
            'item': item,
            'auction_price': auction_price,
            'original_price': base_price,
            'sellback_price': sellback_price,
            'price_trend': 'up' if price_modifier > 1.2 else ('down' if price_modifier < 0.9 else 'stable'),
            'time_limit': random.randint(3, 8),  # "剩余X次战斗后下架"
        })
    
    return auction_items


def get_price_trend_text(trend):
    """价格趋势文本"""
    return {'up': '↑看涨', 'down': '↓看跌', 'stable': '→平稳'}.get(trend, '')


def tick_auction_items(game_state, battles=1):
    """战斗胜利后推进拍卖行限时倒计时, 到期物品下架; 返回下架数量。"""
    entries = getattr(game_state, 'auction_items', None) or []
    if not entries:
        return 0
    remaining = []
    expired = 0
    for entry in entries:
        entry['time_limit'] = int(entry.get('time_limit', 0) or 0) - battles
        if entry['time_limit'] > 0:
            remaining.append(entry)
        else:
            expired += 1
    if expired:
        game_state.auction_items = remaining
        game_state.add_log(f"拍卖行有 {expired} 件物品到期下架", (255, 180, 80))
        if getattr(game_state, 'selected_auction_index', 0) >= len(remaining):
            game_state.selected_auction_index = max(0, len(remaining) - 1)
    return expired


# ========== 黑市商人 ==========
BLACK_MARKET_ITEMS = [
    {
        'id': 'bm_full_heal',
        'name': '暗影恢复',
        'desc': '消耗最大HP的15%，完全恢复HP和MP',
        'cost_type': 'hp_pct',
        'cost_value': 15,
        'effect': 'full_restore',
    },
    {
        'id': 'bm_random_legendary',
        'name': '神秘盲盒',
        'desc': '消耗30%当前MP，获得一件随机传说装备',
        'cost_type': 'mp_pct',
        'cost_value': 30,
        'effect': 'random_legendary',
    },
    {
        'id': 'bm_stat_boost',
        'name': '恶魔契约',
        'desc': '消耗最大HP的10%，永久攻击力+3',
        'cost_type': 'hp_pct',
        'cost_value': 10,
        'effect': 'perm_atk',
    },
    {
        'id': 'bm_def_boost',
        'name': '钢铁意志',
        'desc': '消耗最大HP的10%，永久防御力+3',
        'cost_type': 'hp_pct',
        'cost_value': 10,
        'effect': 'perm_def',
    },
    {
        'id': 'bm_exp_boost',
        'name': '禁忌知识',
        'desc': '消耗最大MP的25%，获得500+层数×50经验',
        'cost_type': 'mp_pct',
        'cost_value': 25,
        'effect': 'exp_gain',
    },
    {
        'id': 'bm_cleanse',
        'name': '灵魂净化',
        'desc': '消耗最大HP的5%，清除所有负面状态',
        'cost_type': 'hp_pct',
        'cost_value': 5,
        'effect': 'cleanse',
    },
]


def get_black_market_items():
    """获取黑市商品列表"""
    return BLACK_MARKET_ITEMS


def execute_black_market_purchase(game_state, bm_item):
    """执行黑市购买"""
    player = game_state.player
    if not player:
        return False, "玩家不存在"
    
    cost_type = bm_item['cost_type']
    cost_val = bm_item['cost_value']
    
    # 检查并消耗代价
    if cost_type == 'hp_pct':
        hp_cost = max(1, int(player.max_hp * cost_val / 100))
        if player.hp <= hp_cost:
            return False, f"HP不足（需要{hp_cost}）"
        player.hp -= hp_cost
        cost_msg = f"消耗 {hp_cost} HP"
    elif cost_type == 'mp_pct':
        mp_cost = max(1, int(player.max_mp * cost_val / 100))
        if player.mp < mp_cost:
            return False, f"MP不足（需要{mp_cost}）"
        player.mp -= mp_cost
        cost_msg = f"消耗 {mp_cost} MP"
    else:
        return False, "未知代价类型"
    
    # 执行效果
    effect = bm_item['effect']
    if effect == 'full_restore':
        player.heal(player.max_hp)
        player.restore_mp(player.max_mp)
        return True, f"{cost_msg}，HP/MP完全恢复！"
    
    elif effect == 'random_legendary':
        from items import get_random_item_by_rarity, create_item_instance, item_text_label, CLASS_ELEMENT_PREFERENCE
        player_class = getattr(player, 'char_class', None)
        item_id = get_random_item_by_rarity('legendary', player_class=player_class)
        if item_id:
            item = create_item_instance(item_id, preferred_element=CLASS_ELEMENT_PREFERENCE.get(player_class))
            if item:
                # 附带词条
                from affixes import apply_affixes_to_item
                apply_affixes_to_item(item, preferred_element=CLASS_ELEMENT_PREFERENCE.get(player_class))
                player.inventory.append(item)
                return True, f"{cost_msg}，获得 {item_text_label(item)}！"
        return True, f"{cost_msg}，但盲盒是空的..."
    
    elif effect == 'perm_atk':
        player.attack += 3
        return True, f"{cost_msg}，攻击力永久+3！"
    
    elif effect == 'perm_def':
        player.defense += 3
        return True, f"{cost_msg}，防御力永久+3！"
    
    elif effect == 'exp_gain':
        exp = 500 + game_state.dungeon_floor * 50
        player.gain_exp(exp)
        return True, f"{cost_msg}，获得 {exp} 经验！"
    
    elif effect == 'cleanse':
        # 角色状态统一存储在buffs列表中
        negative = {'atk_down', 'def_down', 'poison', 'stun'}
        before = len(player.buffs)
        player.buffs = [b for b in player.buffs if b.get('type') not in negative]
        removed = before - len(player.buffs)
        player.stunned = False
        return True, f"{cost_msg}，清除了 {removed} 个负面状态"
    
    return False, "未知效果"
