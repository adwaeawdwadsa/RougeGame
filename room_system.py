# room_system.py
"""地图/房间选择系统 — Roguelike 核心机制

每层通关后，玩家可从 2~3 个房间中选择下一个房间类型。
不同房间有不同效果（战斗/商店/事件/休息/宝箱等）。
v2: 增加了更多房间类型、动态权重调整、玩家状态感知。
v3: 增强隐藏房间机制 — 揭示道具、特殊触发、独特奖励。
"""
import random


class Room:
    """房间类型定义"""
    def __init__(self, room_type, name, desc, icon, color, hidden=False):
        self.room_type = room_type
        self.name = name
        self.desc = desc
        self.icon = icon
        self.color = color
        self.hidden = hidden  # 是否为隐藏房间（默认不显示在选项中）


# ========== 房间类型 ==========

ROOM_TYPES = {
    'battle': Room('battle', '战斗房间', '遭遇普通敌人，获胜获得经验和金币。', '战', (220, 80, 80)),
    'elite': Room('elite', '精英战斗', '遭遇更强的精英敌人，奖励更丰厚！', '精', (180, 50, 180)),
    'shop': Room('shop', '商店房间', '神秘商人出售各类物品。', '商', (255, 190, 80)),
    'event': Room('event', '事件房间', '可能发生各种随机事件。', '?', (100, 200, 255)),
    'rest': Room('rest', '休息室', '恢复HP和MP，安心休整。', '休', (100, 255, 150)),
    'treasure': Room('treasure', '宝箱房间', '必定获得一件物品！', '宝', (255, 215, 0)),
    'forge': Room('forge', '锻造室', '可以锻造或强化装备。', '锻', (200, 150, 80)),
    'library': Room('library', '图书馆', '阅读书籍获得经验。', '书', (150, 100, 255)),
    'inn': Room('inn', '旅馆', '花金币休息，完全恢复状态。', '宿', (255, 180, 120)),
    # v2 新增房间类型
    'arena': Room('arena', '竞技场', '连续战斗，连战奖励丰厚！', '斗', (255, 80, 80)),
    'altar': Room('altar', '祭坛', '献祭金币换取随机祝福。', '祭', (180, 100, 255)),
    'secret': Room('secret', '隐秘房间', '稀有事件和奖励的神秘之地。', '秘', (255, 255, 100)),
    'training': Room('training', '训练场', '安全训练，获得少量经验。', '练', (150, 200, 255)),
    # v3: 隐藏房间（需揭示或特殊条件触发）
    'hidden': Room('hidden', '隐藏房间', '极少出现的神秘房间，藏有非凡的宝物！', '★', (200, 150, 255), hidden=True),
    'boss_chamber': Room('boss_chamber', 'BOSS密室', '强大的BOSS盘踞之地，奖励极其丰厚。', '王', (255, 80, 80), hidden=True),
    'treasure_vault': Room('treasure_vault', '宝藏密室', '传说中的宝藏，装满金币与宝石。', '金', (255, 215, 0), hidden=True),
}


def get_room_pool(floor, game_state=None):
    """根据当前楼层和玩家状态返回可选房间池
    
    Args:
        floor: 当前层数
        game_state: 游戏状态（用于动态调整权重）
    """
    pool = []
    
    # 动态权重：基于玩家血量调整休息室概率
    player_hp_ratio = 1.0
    if game_state and game_state.player:
        player_hp_ratio = game_state.player.hp / max(1, game_state.player.max_hp)
    
    # 动态权重：基于金币数量调整商店权重
    player_gold = 0
    if game_state and game_state.player:
        player_gold = game_state.player.gold

    # 动态权重：转生次数增加隐藏房间概率
    rebirth_count = 0
    if game_state:
        rebirth_count = getattr(game_state, 'rebirth_count', 0)
    
    # 低血量时隐藏房间也可能出现（好运房间帮助）
    hidden_bonus = 0
    if game_state:
        # 持有揭示地图道具
        item_mods = getattr(game_state, 'hidden_room_bonus', 0)
        hidden_bonus += item_mods
        if rebirth_count > 0:
            hidden_bonus += rebirth_count * 2
    
    # 基础房间
    base_battle_weight = 20
    if player_hp_ratio < 0.3:
        base_battle_weight = 15  # 低血量时减少战斗房
    
    pool.append(('battle', base_battle_weight))
    pool.append(('shop', 12 if player_gold >= 50 else 8))  # 没钱时商店少
    pool.append(('event', 15))
    # 低血量时休息室更常见
    pool.append(('rest', 10 if player_hp_ratio > 0.5 else 18))
    pool.append(('treasure', 8))
    pool.append(('library', 8))
    
    # 2层后解锁
    if floor >= 2:
        pool.append(('elite', 8))
        pool.append(('inn', 6))
        # v2: 竞技场
        pool.append(('arena', 5 if floor >= 4 else 3))
    
    # 3层后解锁
    if floor >= 3:
        pool.append(('forge', 7))
        pool.append(('altar', 4))
    
    # 5层后解锁：稀有房间
    if floor >= 5:
        pool.append(('secret', 3))
        pool.append(('training', 5))
    
    # 高层更多精英房
    if floor >= 7:
        pool.append(('elite', 10))  # 额外精英房
        pool.append(('treasure', 10))  # 额外宝箱

    # ===== 隐藏房间触发 =====
    # 隐藏房间不直接加入房间池，而是通过额外机制注入
    # 返回时通过额外字段携带
    pool_meta = {
        'hidden_room_bonus': hidden_bonus,
        'floor': floor,
        'rebirth_count': rebirth_count,
    }
    
    return pool, pool_meta


def _try_inject_hidden_room(choices, pool_meta, game_state=None):
    """尝试在选项中注入一个隐藏房间（替换最弱的一个选项）
    
    触发条件（任一即可）：
    1. floor >= 5 且随机概率 < 0.05 + hidden_bonus * 0.03
    2. 持有揭示道具 (hidden_room_bonus > 0) 概率 +15%
    3. 转生次数 >= 2 必定触发概率提升
    """
    hidden_bonus = pool_meta.get('hidden_room_bonus', 0)
    floor = pool_meta.get('floor', 1)
    rebirth_count = pool_meta.get('rebirth_count', 0)
    
    # 计算触发概率
    base_prob = 0.0
    if floor >= 5:
        base_prob = 0.05 + hidden_bonus * 0.03
    if rebirth_count >= 2:
        base_prob += 0.1
    if hidden_bonus > 0:
        base_prob += 0.15
    
    if random.random() > base_prob:
        return choices
    
    # 根据条件选择隐藏房间类型
    hidden_type = None
    roll = random.random()
    if floor >= 10 and roll < 0.4:
        hidden_type = 'boss_chamber'
    elif roll < 0.7:
        hidden_type = 'treasure_vault'
    else:
        hidden_type = 'hidden'
    
    if hidden_type not in ROOM_TYPES:
        return choices
    
    # 替换第一个选项
    choices[0] = ROOM_TYPES[hidden_type]
    return choices


def generate_room_choices(floor, count=3, game_state=None):
    """为玩家生成 count 个房间选择
    
    Args:
        floor: 当前层数
        count: 选项数量
        game_state: 游戏状态（用于动态调整）
    """
    pool, pool_meta = get_room_pool(floor, game_state)
    types = [t for t, w in pool]
    weights = [w for t, w in pool]
    
    # 随机选择不重复的房间类型
    chosen = []
    available = list(zip(types, weights))
    for _ in range(min(count, len(available))):
        t_list = [t for t, w in available]
        w_list = [w for t, w in available]
        pick = random.choices(t_list, weights=w_list, k=1)[0]
        chosen.append(ROOM_TYPES[pick])
        # 移除已选
        available = [(t, w) for t, w in available if t != pick]
    
    # 如果数量不够，补充普通战斗
    while len(chosen) < count:
        chosen.append(ROOM_TYPES['battle'])

    # 尝试注入隐藏房间
    chosen = _try_inject_hidden_room(chosen, pool_meta, game_state)
    
    return chosen


def _room_recipients(player, game_state):
    """联机合作时返回 (所有存活队员, True)，单机返回 ([当前玩家], False)。"""
    coop = len(getattr(game_state, 'players', {}) or {}) > 1
    recipients = game_state.get_alive_players() if hasattr(game_state, 'get_alive_players') else [player]
    if not recipients:
        recipients = [player]
    return recipients, coop


def execute_room_effect(room_type, player, game_state):
    """执行房间效果，返回 (log_messages, trigger_battle, battle_is_elite)
    
    trigger_battle: 是否直接进入战斗
    battle_is_elite: 如果进入战斗，是否是精英战
    """
    messages = []
    trigger_battle = False
    battle_is_elite = False
    
    if room_type == 'battle':
        messages.append(("你推开了房门，一个敌人挡在面前！", (255, 200, 100)))
        trigger_battle = True
        
    elif room_type == 'elite':
        messages.append(("这间房里有一只精英敌人！它看起来很强...", (255, 100, 100)))
        trigger_battle = True
        battle_is_elite = True
        
    elif room_type == 'arena':
        # 竞技场：连续2场战斗，连胜奖励
        messages.append(("你进入了竞技场！准备连续战斗！", (255, 100, 100)))
        trigger_battle = True
        game_state._arena_battle_count = 2
        game_state._arena_reward_mult = 1.5
        
    elif room_type == 'shop':
        game_state.refresh_shop()
        game_state.state = 'shop'
        game_state.selected_shop_index = 0
        game_state.shop_page = 0
        messages.append(("你进入了一间商店。", (255, 190, 80)))
        
    elif room_type == 'event':
        # 统一走 GameState 的事件入口(与探索触发同一套界面/日志),
        # 事件房不占用探索事件的每层名额
        game_state.open_room_random_event()
        messages.append(("房间里似乎有什么在等待着你……", (100, 200, 255)))
        
    elif room_type == 'rest':
        recipients, coop = _room_recipients(player, game_state)
        for recipient in recipients:
            heal_amt = int(recipient.max_hp * 0.5)
            mp_amt = int(recipient.max_mp * 0.5)
            recipient.heal(heal_amt)
            recipient.restore_mp(mp_amt)
            if coop:
                messages.append((f"{getattr(recipient, 'name', '队员')} 在休息室安心休整，恢复了 {heal_amt} HP 和 {mp_amt} MP。", (100, 255, 150)))
            else:
                messages.append((f"你在休息室安心休整，恢复了 {heal_amt} HP 和 {mp_amt} MP。", (100, 255, 150)))
        
    elif room_type == 'treasure':
        try:
            import sounds
            sounds.play('chest')
        except Exception:
            pass
        from items import (drop_random_item, get_random_item_by_rarity, create_item_instance,
                           item_text_label, CLASS_ELEMENT_PREFERENCE, ITEM_RARITY)
        # 联机合作: 宝箱奖励发给所有存活队员, 各自按职业生成一件物品
        coop = len(getattr(game_state, 'players', {}) or {}) > 1
        recipients = game_state.get_alive_players() if hasattr(game_state, 'get_alive_players') else [player]
        if not recipients:
            recipients = [player]
        for recipient in recipients:
            player_class = getattr(recipient, 'char_class', None)
            # 宝箱房间：提高稀有度
            rarity_roll = random.random()
            if rarity_roll < 0.1:
                rarity = 'legendary'
            elif rarity_roll < 0.3:
                rarity = 'epic'
            elif rarity_roll < 0.55:
                rarity = 'rare'
            else:
                rarity = 'uncommon'
            item = None
            item_id = get_random_item_by_rarity(rarity, player_class=player_class, class_bias=3.0)
            if item_id:
                item = create_item_instance(item_id,
                                            preferred_element=CLASS_ELEMENT_PREFERENCE.get(player_class))
            if item is None:
                item = drop_random_item(game_state.dungeon_floor, player_class=player_class)
            if not item:
                continue
            recipient.inventory.append(item)
            color = ITEM_RARITY.get(item.get('rarity', rarity), {}).get('color', (255, 215, 0))
            if coop:
                messages.append((f"◆ 宝箱中为 {getattr(recipient, 'name', '队员')} 开出 {item_text_label(item)}！",
                                 color))
            else:
                messages.append((f"◆ 宝箱中是 {item_text_label(item)}！", color))
                
    elif room_type == 'forge':
        # 进入锻造界面: 初始化分类/选中项/滚动, 与快捷入口 [C] 保持一致
        game_state.active_menu = 'crafting'
        game_state.crafting_category = 'all'
        game_state.selected_craft_index = 0
        game_state.crafting_scroll = 0
        messages.append(("你进入了锻造室，可以在此强化装备。", (200, 150, 80)))
        
    elif room_type == 'library':
        recipients, coop = _room_recipients(player, game_state)
        for recipient in recipients:
            exp = random.randint(50, 100) + game_state.dungeon_floor * 10
            recipient.gain_exp(exp)
            if coop:
                messages.append((f"{getattr(recipient, 'name', '队员')} 在图书馆研读古籍，获得 {exp} 点经验！", (150, 100, 255)))
            else:
                messages.append((f"你在图书馆研读古籍，获得 {exp} 点经验！", (150, 100, 255)))
        
    elif room_type == 'inn':
        recipients, coop = _room_recipients(player, game_state)
        cost = 30 + game_state.dungeon_floor * 5
        for recipient in recipients:
            who = getattr(recipient, 'name', '队员')
            if recipient.gold >= cost:
                recipient.gold -= cost
                recipient.heal(recipient.max_hp)
                recipient.restore_mp(recipient.max_mp)
                if coop:
                    messages.append((f"{who} 花费 {cost} 金币在旅馆休息，完全恢复了HP和MP！", (255, 180, 120)))
                else:
                    messages.append((f"你花费 {cost} 金币在旅馆休息，完全恢复了HP和MP！", (255, 180, 120)))
            else:
                if coop:
                    messages.append((f"旅馆需要 {cost} 金币，{who} 的金币不够，只能在门口小憩。", (255, 120, 120)))
                else:
                    messages.append((f"旅馆需要 {cost} 金币，你的金币不够。只能在门口小憩。", (255, 120, 120)))
                recipient.heal(int(recipient.max_hp * 0.2))
                recipient.restore_mp(int(recipient.max_mp * 0.2))
    
    elif room_type == 'arena':
        # 竞技场已在上面处理，这里不应该到达
        pass
    
    elif room_type == 'altar':
        # 祭坛：献祭金币换祝福（联机时每名存活队员各自按自己的金币献祭）
        recipients, coop = _room_recipients(player, game_state)
        any_blessing = False
        for recipient in recipients:
            who = getattr(recipient, 'name', '队员')
            cost = min(recipient.gold, 50 + game_state.dungeon_floor * 20)
            if cost >= 30:
                recipient.gold -= cost
                blessings = [
                    ('attack', random.randint(3, 8), '攻击力'),
                    ('defense', random.randint(2, 6), '防御力'),
                    ('max_hp', random.randint(10, 25), '最大HP'),
                    ('max_mp', random.randint(8, 20), '最大MP'),
                    ('speed', random.randint(1, 3), '速度'),
                ]
                stat, val, name = random.choice(blessings)
                if stat == 'max_hp':
                    recipient.max_hp += val
                    recipient.hp += val
                elif stat == 'max_mp':
                    recipient.max_mp += val
                    recipient.mp += val
                else:
                    setattr(recipient, stat, getattr(recipient, stat) + val)
                any_blessing = True
                if coop:
                    messages.append((f"祭 {who} 献祭了 {cost} 金币，获得了{name} +{val}的祝福！", (180, 100, 255)))
                else:
                    messages.append((f"祭 你献祭了 {cost} 金币，获得了{name} +{val}的祝福！", (180, 100, 255)))
            elif not coop:
                messages.append(("金币太少，祭坛没有回应。", (150, 150, 150)))
        if coop and not any_blessing:
            messages.append(("金币太少，祭坛没有回应。", (150, 150, 150)))
    
    elif room_type == 'secret':
        # 隐秘房间：随机获得稀有奖励（联机时每名存活队员各得一份）
        recipients, coop = _room_recipients(player, game_state)
        for recipient in recipients:
            who = getattr(recipient, 'name', '队员')
            prefix = f"{who}：" if coop else ""
            roll = random.random()
            if roll < 0.4:
                # 获得稀有装备
                from items import (get_random_item_by_rarity, create_item_instance,
                                   item_text_label, CLASS_ELEMENT_PREFERENCE)
                rarity = random.choice(['epic', 'legendary'])
                player_class = getattr(recipient, 'char_class', None)
                item_id = get_random_item_by_rarity(
                    rarity, player_class=player_class, class_bias=3.0)
                if item_id:
                    item = create_item_instance(item_id, preferred_element=CLASS_ELEMENT_PREFERENCE.get(player_class))
                    if item:
                        recipient.inventory.append(item)
                        from items import ITEM_RARITY
                        color = ITEM_RARITY.get(rarity, {}).get('color', (255, 255, 255))
                        messages.append((f"◆ 隐秘房间中发现了 {item_text_label(item)}！{prefix}", color))
            elif roll < 0.7:
                # 大量金币
                gold = random.randint(100, 300) + game_state.dungeon_floor * 20
                recipient.gold += gold
                messages.append((f"◆ 隐秘房间中发现了 {gold} 金币！{prefix}", (255, 215, 0)))
            elif roll < 0.9:
                # 永久属性提升
                stat = random.choice(['attack', 'defense', 'speed'])
                val = random.randint(1, 3)
                setattr(recipient, stat, getattr(recipient, stat) + val)
                stat_names = {'attack': '攻击力', 'defense': '防御力', 'speed': '速度'}
                messages.append((f"◆ 神秘力量涌入体内！{stat_names[stat]} +{val}！{prefix}", (255, 255, 100)))
            else:
                if not coop:
                    messages.append(("这个隐秘房间空无一物...", (150, 150, 150)))
        if coop and not messages:
            messages.append(("这个隐秘房间空无一物...", (150, 150, 150)))
    
    elif room_type == 'training':
        # 训练场：安全获得经验（联机时全队共享）
        recipients, coop = _room_recipients(player, game_state)
        for recipient in recipients:
            exp = random.randint(20, 40) + game_state.dungeon_floor * 5
            recipient.gain_exp(exp)
            if coop:
                messages.append((f"◆ {getattr(recipient, 'name', '队员')} 在训练场练习，获得了 {exp} 点经验！", (150, 200, 255)))
            else:
                messages.append((f"◆ 你在训练场练习，获得了 {exp} 点经验！", (150, 200, 255)))

    elif room_type == 'hidden':
        # 隐藏房间：随机触发非凡奖励（联机时每名存活队员各得一份）
        recipients, coop = _room_recipients(player, game_state)
        for recipient in recipients:
            who = getattr(recipient, 'name', '队员')
            prefix = f"{who}：" if coop else ""
            roll = random.random()
            if roll < 0.35:
                # 永久属性大幅提升
                stat = random.choice(['attack', 'defense', 'speed', 'max_hp', 'max_mp'])
                val = random.randint(5, 12) + game_state.dungeon_floor
                if stat == 'max_hp':
                    recipient.max_hp += val
                    recipient.hp += val
                elif stat == 'max_mp':
                    recipient.max_mp += val
                    recipient.mp += val
                else:
                    setattr(recipient, stat, getattr(recipient, stat) + val)
                stat_names = {'attack': '攻击力', 'defense': '防御力', 'speed': '速度', 'max_hp': '最大HP', 'max_mp': '最大MP'}
                messages.append((f"◆ 隐藏房间的神秘力量涌入！{stat_names[stat]} 永久 +{val}！{prefix}", (200, 150, 255)))
            elif roll < 0.7:
                # 获得传说装备
                from items import (get_random_item_by_rarity, create_item_instance, ITEM_RARITY,
                                   item_text_label, CLASS_ELEMENT_PREFERENCE)
                player_class = getattr(recipient, 'char_class', None)
                item_id = get_random_item_by_rarity('legendary', player_class=player_class, class_bias=3.0)
                if item_id:
                    item = create_item_instance(item_id, preferred_element=CLASS_ELEMENT_PREFERENCE.get(player_class))
                    if item:
                        recipient.inventory.append(item)
                        color = ITEM_RARITY.get('legendary', {}).get('color', (255, 215, 0))
                        messages.append((f"◆ 隐藏房间中闪烁着光芒，获得 {item_text_label(item)}！{prefix}", color))
                else:
                    # 退回史诗
                    item_id = get_random_item_by_rarity('epic', player_class=player_class, class_bias=3.0)
                    if item_id:
                        item = create_item_instance(item_id, preferred_element=CLASS_ELEMENT_PREFERENCE.get(player_class))
                        if item:
                            recipient.inventory.append(item)
                            messages.append((f"◆ 隐藏房间中获得 {item_text_label(item)}！{prefix}", (180, 100, 255)))
            else:
                # 恢复满血并给予金币
                recipient.heal(recipient.max_hp)
                recipient.restore_mp(recipient.max_mp)
                gold = 200 + game_state.dungeon_floor * 30
                recipient.gold += gold
                messages.append((f"◆ 隐藏房间中充满魔力，完全恢复了状态，并获得 {gold} 金币！{prefix}", (200, 150, 255)))

    elif room_type == 'boss_chamber':
        # BOSS密室：直接进入BOSS战，胜利后给双倍奖励
        messages.append(("★ 你进入了BOSS密室！强大的BOSS正在等候你！", (255, 80, 80)))
        trigger_battle = True
        battle_is_elite = True
        # 标记为BOSS密室（combat_loop中应识别此标记给予双倍奖励）
        game_state._boss_chamber_active = True

    elif room_type == 'treasure_vault':
        try:
            import sounds
            sounds.play('chest')
        except Exception:
            pass
        # 宝藏密室：大量金币与稀有宝石（联机时全队共享）
        coop = len(getattr(game_state, 'players', {}) or {}) > 1
        recipients = game_state.get_alive_players() if hasattr(game_state, 'get_alive_players') else [player]
        if not recipients:
            recipients = [player]
        bonus_keys = ['fire_resist', 'ice_resist', 'lightning_resist', 'poison_resist', 'shadow_resist']
        name_map = {'fire_resist': '火焰抗性', 'ice_resist': '冰霜抗性', 'lightning_resist': '雷电抗性',
                    'poison_resist': '毒素抗性', 'shadow_resist': '暗影抗性'}
        for recipient in recipients:
            gold = random.randint(500, 1000) + game_state.dungeon_floor * 80
            recipient.gold += gold
            if coop:
                who = getattr(recipient, 'name', '队员')
                messages.append((f"◆ 宝藏密室中闪闪发光，{who} 获得了 {gold} 金币！", (255, 215, 0)))
            else:
                messages.append((f"◆ 宝藏密室中闪闪发光，你获得了 {gold} 金币！", (255, 215, 0)))
            # 宝石：永久元素抗性，写入战斗实际读取的element_resist
            key = random.choice(bonus_keys)
            value = random.randint(3, 8)
            elem = key.replace('_resist', '')
            if not hasattr(recipient, 'element_resist'):
                recipient.element_resist = {}
            recipient.element_resist[elem] = recipient.element_resist.get(elem, 0) + value
            if coop:
                messages.append((f"◆ {who} 还获得了宝石：{name_map[key]} +{value}（永久）！", (150, 200, 255)))
            else:
                messages.append((f"◆ 你还获得了宝石：{name_map[key]} +{value}（永久）！", (150, 200, 255)))
    
    return messages, trigger_battle, battle_is_elite