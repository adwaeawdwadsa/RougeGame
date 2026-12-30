# random_events.py
"""随机事件系统 — 打破"打怪→下一层→打怪"的枯燥循环
v2: 增加了更多有意义的选择、风险回报权衡、剧情事件
"""
import random

from events import EventType


class RandomEvent:
    """单个随机事件定义"""
    def __init__(self, eid, title, desc, choices, weight=10, min_floor=1, max_floor=999):
        self.id = eid
        self.title = title
        self.desc = desc
        self.choices = choices  # list of dict: {'text', 'effect': func(player, game_state)->str}
        self.weight = weight
        self.min_floor = min_floor
        self.max_floor = max_floor


# ========== 事件效果函数 ==========

def _notify_gold(game_state, amount, source='random_event'):
    """通知事件系统获得金币（用于成就/统计监听，不重复加金币）"""
    if amount > 0:
        game_state.trigger_event(EventType.GOLD_GAINED, {'amount': int(amount), 'source': source})

def _notify_exp(game_state, amount, source='random_event'):
    if amount > 0:
        game_state.trigger_event(EventType.EXP_GAINED, {'amount': int(amount), 'source': source})

def _notify_item(game_state, item, source='random_event'):
    if not item:
        return
    game_state.trigger_event(EventType.ITEM_PICKUP, {
        'item_name': item.get('name', '物品'),
        'rarity': item.get('rarity', 'common'),
        'item_id': item.get('id', ''),
        'source': source,
    })


def _party_players(player, game_state):
    """联机合作时返回 (所有存活队员, True)，单机返回 ([当前玩家], False)。"""
    players = getattr(game_state, 'players', None) or {}
    if len(players) > 1 and hasattr(game_state, 'get_alive_players'):
        alive = game_state.get_alive_players()
        if alive:
            return alive, True
    return [player], False

def _effect_gold_find(player, game_state):
    recipients, coop = _party_players(player, game_state)
    parts = []
    for recipient in recipients:
        amount = random.randint(30, 80) + game_state.dungeon_floor * 10
        recipient.gold += amount
        game_state.total_gold += amount
        _notify_gold(game_state, amount)
        if coop:
            parts.append(f"{getattr(recipient, 'name', '队员')} 获得 {amount} 金币")
        else:
            return f"你在草丛中发现了一个旧布袋，里面有 {amount} 金币！"
    return f"队伍在草丛中发现了旧布袋：{'；'.join(parts)}！"

def _effect_gold_loss(player, game_state):
    recipients, coop = _party_players(player, game_state)
    parts = []
    for recipient in recipients:
        amount = min(recipient.gold, random.randint(20, 50) + game_state.dungeon_floor * 5)
        if amount <= 0:
            continue
        recipient.gold -= amount
        if coop:
            parts.append(f"{getattr(recipient, 'name', '队员')} 被抢走 {amount} 金币")
        else:
            return f"一只突然窜出的怪物抢走了你 {amount} 金币！"
    if coop:
        if not parts:
            return "怪物在队伍身上翻了半天，一枚金币也没找到，悻悻地逃走了。"
        return f"一只突然窜出的怪物抢走了金币：{'；'.join(parts)}！"
    return "怪物在你身上翻了半天，一枚金币也没找到，悻悻地逃走了。"

def _effect_heal(player, game_state):
    recipients, coop = _party_players(player, game_state)
    parts = []
    for recipient in recipients:
        hp_before, mp_before = recipient.hp, recipient.mp
        recipient.heal(int(recipient.max_hp * random.uniform(0.3, 0.5)))
        recipient.restore_mp(int(recipient.max_mp * random.uniform(0.2, 0.4)))
        healed = max(0, recipient.hp - hp_before)
        restored = max(0, recipient.mp - mp_before)
        if coop:
            parts.append(f"{getattr(recipient, 'name', '队员')} 恢复 {healed} HP、{restored} MP")
        else:
            return f"你发现了一处清泉，恢复了 {healed} HP 和 {restored} MP！"
    return f"队伍发现了一处清泉：{'；'.join(parts)}！"

def _effect_trap(player, game_state):
    recipients, coop = _party_players(player, game_state)
    parts = []
    for recipient in recipients:
        dmg = max(1, int(recipient.max_hp * random.uniform(0.1, 0.2)))
        recipient.hp = max(1, recipient.hp - dmg)
        if coop:
            parts.append(f"{getattr(recipient, 'name', '队员')} 受到 {dmg} 点伤害")
        else:
            return f"你踩到了一个陷阱！受到 {dmg} 点伤害（HP不会归零）。"
    return f"队伍踩到了陷阱！{'；'.join(parts)}（HP不会归零）。"

def _effect_item_find(player, game_state):
    from items import drop_random_item, item_text_label
    recipients, coop = _party_players(player, game_state)
    parts = []
    for recipient in recipients:
        item = drop_random_item(game_state.dungeon_floor,
                                player_class=getattr(recipient, 'char_class', None))
        if item:
            recipient.inventory.append(item)
            _notify_item(game_state, item)
            if coop:
                parts.append(f"{getattr(recipient, 'name', '队员')} 获得 {item_text_label(item)}")
            else:
                return f"你在废墟中找到了 {item_text_label(item)}！"
    if coop:
        if not parts:
            return "队伍搜索了半天，什么也没找到..."
        return f"队伍在废墟中找到了：{'；'.join(parts)}！"
    return "你搜索了半天，什么也没找到..."

def _effect_exp(player, game_state):
    recipients, coop = _party_players(player, game_state)
    parts = []
    for recipient in recipients:
        exp = random.randint(30, 60) + game_state.dungeon_floor * 8
        recipient.gain_exp(exp)
        _notify_exp(game_state, exp)
        if coop:
            parts.append(f"{getattr(recipient, 'name', '队员')} 获得 {exp} 经验")
        else:
            return f"你阅读了一本古老的卷轴，获得 {exp} 点经验！"
    return f"队伍阅读了一本古老的卷轴：{'；'.join(parts)}！"

def _effect_shrine_buff(player, game_state):
    """神龛增益：随机一个永久小幅属性提升（联机时全队各自获得）"""
    recipients, coop = _party_players(player, game_state)
    parts = []
    for recipient in recipients:
        stat = random.choice(['attack', 'defense', 'max_hp', 'max_mp', 'speed'])
        val = random.randint(2, 5)
        if stat == 'max_hp':
            recipient.max_hp += val * 10
            recipient.hp += val * 10
            desc = f"最大HP +{val * 10}"
        elif stat == 'max_mp':
            recipient.max_mp += val * 5
            recipient.mp += val * 5
            desc = f"最大MP +{val * 5}"
        elif stat == 'attack':
            recipient.attack += val
            desc = f"攻击力 +{val}"
        elif stat == 'defense':
            recipient.defense += val
            desc = f"防御力 +{val}"
        else:
            recipient.speed += val
            desc = f"速度 +{val}"
        if coop:
            parts.append(f"{getattr(recipient, 'name', '队员')} {desc}")
        else:
            return f"神龛之力涌入体内！{desc}！"
    return f"神龛之力涌入队伍体内：{'；'.join(parts)}！"

def _effect_shrine_ignore(player, game_state):
    return "你决定不触碰神龛，谨慎地离开了。"

def _effect_merchant_buy(player, game_state):
    """神秘商人：花金币买到一件随机装备"""
    cost = 50 + game_state.dungeon_floor * 15
    if player.gold < cost:
        return f"你身上的金币不够（需要 {cost}，持有 {player.gold}），商人摇了摇头。"
    from items import drop_random_item, item_text_label
    item = drop_random_item(game_state.dungeon_floor, player_class=getattr(player, 'char_class', None))
    if not item:
        return "商人翻了翻包裹，没有找到合适的货物，只好作罢。"
    player.gold -= cost
    player.inventory.append(item)
    _notify_item(game_state, item)
    return f"你花费 {cost} 金币购买了 {item_text_label(item)}！"

def _effect_merchant_decline(player, game_state):
    return "你摇了摇头，商人消失在迷雾中。"

def _effect_cursed_chest_open(player, game_state):
    """诅咒宝箱：有概率出好东西，也有概率受伤（联机合作时全队共同结算）"""
    from items import (drop_random_item, get_random_item_by_rarity, create_item_instance,
                       item_text_label, CLASS_ELEMENT_PREFERENCE)
    recipients, coop = _party_players(player, game_state)
    roll = random.random()
    if roll < 0.55:
        # 提升稀有度(按各自职业限制过滤不可用装备)
        rarity = random.choice(['rare', 'epic', 'legendary'])
        parts = []
        for recipient in recipients:
            player_class = getattr(recipient, 'char_class', None)
            item = None
            item_id = get_random_item_by_rarity(
                rarity, player_class=player_class, class_bias=3.0)
            if item_id:
                item = create_item_instance(item_id,
                                            preferred_element=CLASS_ELEMENT_PREFERENCE.get(player_class))
            if item is None:
                item = drop_random_item(game_state.dungeon_floor, player_class=player_class)
            if not item:
                continue
            recipient.inventory.append(item)
            _notify_item(game_state, item)
            if coop:
                parts.append(f"{getattr(recipient, 'name', '队员')} 获得 {item_text_label(item)}")
            else:
                parts.append(item_text_label(item))
        if coop:
            if not parts:
                return "诅咒宝箱里空空如也，不过好在诅咒没有发作。"
            return f"诅咒宝箱里藏着宝物！{'；'.join(parts)}。"
        if parts:
            return f"诅咒宝箱里竟是一件 {parts[0]}！运气真好！"
        return "诅咒宝箱里空空如也，不过好在诅咒没有发作。"
    else:
        parts = []
        for recipient in recipients:
            dmg = max(1, int(recipient.max_hp * random.uniform(0.15, 0.3)))
            recipient.hp = max(1, recipient.hp - dmg)
            if coop:
                parts.append(f"{getattr(recipient, 'name', '队员')} 受到 {dmg} 点伤害")
            else:
                parts.append(f"你受到 {dmg} 点伤害")
        if coop:
            return f"诅咒宝箱爆发了黑暗能量！{'，'.join(parts)}！"
        return f"诅咒宝箱爆发了黑暗能量！{parts[0]}！"

def _effect_cursed_chest_leave(player, game_state):
    return "你明智地离开了被诅咒的宝箱。"

def _effect_wounded_traveler_help(player, game_state):
    """受伤的旅行者：帮助他获得感谢（联机时全队获得）"""
    recipients, coop = _party_players(player, game_state)
    parts = []
    for recipient in recipients:
        exp = random.randint(20, 40) + game_state.dungeon_floor * 5
        gold = random.randint(15, 30) + game_state.dungeon_floor * 3
        recipient.gain_exp(exp)
        recipient.gold += gold
        game_state.total_gold += gold
        _notify_exp(game_state, exp)
        _notify_gold(game_state, gold)
        if coop:
            parts.append(f"{getattr(recipient, 'name', '队员')} 获得 {gold} 金币和 {exp} 经验")
        else:
            return f"旅行者感激涕零，给了你 {gold} 金币和 {exp} 经验。"
    return f"旅行者感激涕零：{'；'.join(parts)}。"

def _effect_wounded_traveler_rob(player, game_state):
    recipients, coop = _party_players(player, game_state)
    parts = []
    total = 0
    for recipient in recipients:
        gold = random.randint(40, 80) + game_state.dungeon_floor * 8
        recipient.gold += gold
        game_state.total_gold += gold
        _notify_gold(game_state, gold)
        total += gold
        if coop:
            parts.append(f"{getattr(recipient, 'name', '队员')} 抢到 {gold} 金币")
    # 50% 概率遭到报复（全队共同承担）
    if random.random() < 0.5:
        dmg_parts = []
        for recipient in recipients:
            dmg = max(1, int(recipient.max_hp * 0.1))
            recipient.hp = max(1, recipient.hp - dmg)
            if coop:
                dmg_parts.append(f"{getattr(recipient, 'name', '队员')} 受到 {dmg} 伤害")
            else:
                return f"你抢到了 {total} 金币，但旅行者反击造成 {dmg} 伤害！"
        return f"队伍抢到金币（{'；'.join(parts)}），但旅行者反击：{'，'.join(dmg_parts)}！"
    if coop:
        return f"队伍冷酷地抢走了金币：{'；'.join(parts)}。没有人看到。"
    return f"你冷酷地抢走了 {total} 金币。没有人看到。"

def _effect_wounded_traveler_ignore(player, game_state):
    return "你匆匆走过，假装没有看到。"

# 各装备格附魔时可出现的属性池(重复键=权重更高),
# 避免"靴子加魔力、武器加生命"这类与部位无关的附魔
_ENCHANT_SLOT_STATS = {
    'weapon':   ['attack', 'attack', 'speed', 'max_mp'],
    'helmet':   ['defense', 'max_hp', 'max_mp'],
    'armor':    ['defense', 'defense', 'max_hp'],
    'legs':     ['defense', 'max_hp', 'speed'],
    'boots':    ['speed', 'speed', 'defense', 'max_hp'],
    'necklace': ['max_mp', 'max_hp', 'speed', 'attack', 'defense'],
    'ring':     ['attack', 'max_hp', 'max_mp', 'speed', 'defense'],
}


def _effect_enchant_weapon(player, game_state):
    """附魔台：随机强化一件已装备的装备(属性池与装备部位匹配)"""
    equipped = [(slot, item) for slot, item in player.equipped_items.items() if item]
    if not equipped:
        return "你没有装备任何物品，附魔台无法使用。"
    slot, item = random.choice(equipped)
    stats = item.setdefault('stats', {})
    stat_pool = _ENCHANT_SLOT_STATS.get(slot, ['attack', 'defense', 'max_hp', 'max_mp', 'speed'])
    stat = random.choice(stat_pool)
    val = random.randint(3, 8)
    stats[stat] = stats.get(stat, 0) + val
    # 装备正穿着: 立即结算增量到玩家,否则要重穿才生效
    from items import _apply_flat_stat
    _apply_flat_stat(player, stat, val)
    from items import EQUIP_STAT_DISPLAY_NAMES
    stat_name = EQUIP_STAT_DISPLAY_NAMES.get(stat, stat)
    return f"附魔台闪烁着光芒！{item.get('name', '装备')} 的{stat_name} +{val}！"

def _effect_enchant_skip(player, game_state):
    return "附魔台散发着诡异的气息，你决定离开。"


# ========== v2 新增事件效果 ==========

def _gamble_bet(player, game_state):
    """本次赌局的赌注: 楼层递增, 以身上金币为上限"""
    return min(player.gold, 30 + game_state.dungeon_floor * 10)


def _effect_gamble_join(player, game_state):
    """参与赌博: 50% 双倍返还, 50% 输掉赌注"""
    bet = _gamble_bet(player, game_state)
    if bet <= 0:
        return "你没有金币可以赌博。"
    player.gold -= bet
    if random.random() < 0.5:
        winnings = bet * 2
        player.gold += winnings
        game_state.total_gold += bet  # 仅净赚部分计入累计获得
        _notify_gold(game_state, bet, source='gamble')
        return f"★ 骰子开出对你有利的点数！你赢得 {winnings} 金币（净赚 {bet}）！"
    return f"× 骰子点数不利，你输掉了 {bet} 金币。"

def _effect_gamble_watch(player, game_state):
    """旁观: 零风险, 小概率从观摩中获得经验（联机时全队共享）"""
    if random.random() < 0.3:
        recipients, coop = _party_players(player, game_state)
        parts = []
        for recipient in recipients:
            exp = random.randint(10, 20) + game_state.dungeon_floor * 2
            recipient.gain_exp(exp)
            _notify_exp(game_state, exp)
            if coop:
                parts.append(f"{getattr(recipient, 'name', '队员')} 获得 {exp} 经验")
            else:
                return f"你在一旁默默观察，从赌徒们的心理博弈中悟出些心得，获得 {exp} 经验。"
        return f"队伍在一旁默默观察，悟出些心得：{'；'.join(parts)}。"
    return "你在旁观战了一会儿，见好就收，平静地离开了。"

def _effect_training_pay(player, game_state):
    """付费训练"""
    cost = 20 + game_state.dungeon_floor * 5
    if player.gold < cost:
        return f"训练需要 {cost} 金币，你的金币不够。"
    player.gold -= cost
    exp = random.randint(50, 100) + game_state.dungeon_floor * 15
    player.gain_exp(exp)
    _notify_exp(game_state, exp)
    return f"你花费 {cost} 金币进行训练，获得 {exp} 经验！"

def _effect_training_free(player, game_state):
    """免费训练（联机时全队共享）"""
    recipients, coop = _party_players(player, game_state)
    parts = []
    for recipient in recipients:
        exp = random.randint(15, 30) + game_state.dungeon_floor * 3
        recipient.gain_exp(exp)
        _notify_exp(game_state, exp)
        if coop:
            parts.append(f"{getattr(recipient, 'name', '队员')} 获得 {exp} 经验")
        else:
            return f"你在一旁观摩学习，获得 {exp} 经验。"
    return f"队伍在一旁观摩学习：{'；'.join(parts)}。"

def _effect_hp_trade(player, game_state):
    """用HP换金币"""
    if player.hp <= player.max_hp * 0.3:
        return "你的血量太低，不能再牺牲了。"
    hp_loss = max(1, int(player.max_hp * 0.15))
    player.hp = max(1, player.hp - hp_loss)
    gold = 50 + game_state.dungeon_floor * 20
    player.gold += gold
    game_state.total_gold += gold
    _notify_gold(game_state, gold)
    return f"你用 {hp_loss} HP 换得了 {gold} 金币！"

def _effect_refuse_trade(player, game_state):
    return "你拒绝了这个危险的交易。"

def _effect_sharpen_weapon(player, game_state):
    """磨刀石：短暂提升攻击力（联机时全队共享）"""
    recipients, coop = _party_players(player, game_state)
    for recipient in recipients:
        recipient.add_status('atk_up', 30, 5, '锋利')
    if coop:
        return "队伍找到了一块磨刀石！全体攻击力提升 30%，持续 5 回合。"
    return "你找到了一块磨刀石！攻击力提升 30%，持续 5 回合。"

def _effect_old_man_talk(player, game_state):
    """神秘老人 - 搭话有风险: 65% 祝福, 35% 诅咒（联机时全队共同承担）"""
    recipients, coop = _party_players(player, game_state)
    is_bless = random.random() < 0.65
    parts = []
    for recipient in recipients:
        fn = _effect_old_mand_buff if is_bless else _effect_old_mand_curse
        text = fn(recipient, game_state)
        if coop:
            parts.append(f"{getattr(recipient, 'name', '队员')}：{text}")
        else:
            return text
    return '；'.join(parts)

def _effect_old_mand_buff(player, game_state):
    """神秘老人 - 祝福"""
    roll = random.random()
    if roll < 0.33:
        player.attack += 3
        return "老人说：'你有战士的灵魂。' 攻击力 +3！"
    elif roll < 0.66:
        player.max_hp += 20
        player.hp += 20
        return "老人说：'你的生命将延续。' 最大HP +20！"
    else:
        player.max_mp += 15
        player.mp += 15
        return "老人说：'魔力与你同在。' 最大MP +15！"

def _effect_old_mand_curse(player, game_state):
    """神秘老人 - 诅咒"""
    if random.random() < 0.5:
        player.attack = max(1, player.attack - 2)
        return "老人冷笑道：'你不配拥有力量。' 攻击力 -2！"
    else:
        dmg = max(1, int(player.max_hp * 0.15))
        player.hp = max(1, player.hp - dmg)
        return f"老人诅咒了你！你受到 {dmg} 伤害。"

def _effect_treasure_map_search(player, game_state):
    """藏宝图 - 按图索骥: 70% 找到宝物, 30% 遭遇假图陷阱（联机合作时全队共同结算）"""
    from items import (get_random_item_by_rarity, create_item_instance, item_text_label,
                       CLASS_ELEMENT_PREFERENCE)
    recipients, coop = _party_players(player, game_state)
    if random.random() < 0.7:
        rarity = random.choice(['rare', 'epic'])
        parts = []
        for recipient in recipients:
            player_class = getattr(recipient, 'char_class', None)
            item = None
            item_id = get_random_item_by_rarity(
                rarity, player_class=player_class, class_bias=3.0)
            if item_id:
                item = create_item_instance(item_id,
                                            preferred_element=CLASS_ELEMENT_PREFERENCE.get(player_class))
            if item:
                recipient.inventory.append(item)
                _notify_item(game_state, item)
                if coop:
                    parts.append(f"{getattr(recipient, 'name', '队员')} 获得 {item_text_label(item)}")
                else:
                    parts.append(f"藏宝图指引你找到了 {item_text_label(item)}！")
            else:
                gold = random.randint(80, 150) + game_state.dungeon_floor * 15
                recipient.gold += gold
                game_state.total_gold += gold
                _notify_gold(game_state, gold)
                if coop:
                    parts.append(f"{getattr(recipient, 'name', '队员')} 获得 {gold} 金币")
                else:
                    parts.append(f"藏宝图指引你找到了 {gold} 金币！")
        if coop:
            if not parts:
                return "藏宝图指引的方向什么也没有……"
            return f"藏宝图指引队伍找到了宝藏：{'；'.join(parts)}！"
        return parts[0] if parts else "藏宝图指引的方向什么也没有……"
    parts = []
    for recipient in recipients:
        dmg = max(1, int(recipient.max_hp * 0.1))
        recipient.hp = max(1, recipient.hp - dmg)
        if coop:
            parts.append(f"{getattr(recipient, 'name', '队员')} 受到 {dmg} 点伤害")
        else:
            parts.append(f"你落入陷阱，受到 {dmg} 点伤害")
    if coop:
        return f"藏宝图是假的！队伍落入陷阱：{'，'.join(parts)}！"
    return f"藏宝图是假的！{parts[0]}。"

def _effect_treasure_map_discard(player, game_state):
    """藏宝图 - 丢弃(安全)"""
    return "你觉得这张地图来路不明，把它丢在一旁继续前进。"

def _effect_fountain_blessing(player, game_state):
    """祝福之泉（联机时全队共享）"""
    recipients, coop = _party_players(player, game_state)
    parts = []
    for recipient in recipients:
        hp_before, mp_before = recipient.hp, recipient.mp
        recipient.heal(int(recipient.max_hp * 0.4))
        recipient.restore_mp(int(recipient.max_mp * 0.4))
        healed = max(0, recipient.hp - hp_before)
        restored = max(0, recipient.mp - mp_before)
        recipient.add_status('def_up', 20, 3, '泉水祝福')
        if coop:
            parts.append(f"{getattr(recipient, 'name', '队员')} 恢复 {healed} HP、{restored} MP 并提升防御")
        else:
            return f"祝福之泉涌出！恢复 {healed} HP、{restored} MP，并提升防御！"
    return f"祝福之泉涌出：{'；'.join(parts)}！"

def _effect_fountain_curse(player, game_state):
    """诅咒之泉（联机时全队共同承担）"""
    recipients, coop = _party_players(player, game_state)
    parts = []
    for recipient in recipients:
        dmg = max(1, int(recipient.max_hp * 0.2))
        recipient.hp = max(1, recipient.hp - dmg)
        recipient.add_status('atk_down', 15, 2, '诅咒')
        if coop:
            parts.append(f"{getattr(recipient, 'name', '队员')} 受到 {dmg} 伤害且攻击力下降")
        else:
            return f"泉水被污染了！受到 {dmg} 伤害，攻击力下降！"
    return f"泉水被污染了：{'；'.join(parts)}！"

def _effect_merchant_sell(player, game_state):
    """商人收购物品: 随机挑选一件, 以不低于其卖价的价格收购(小幅溢价)"""
    if not player.inventory:
        return "你没有可出售的物品。"
    item = random.choice(player.inventory)
    base_price = item.get('sell_price') or max(5, item.get('buy_price', 10) // 2)
    price = max(base_price, int(base_price * random.uniform(1.0, 1.5)))
    # 堆叠物品只出售其中1件，避免整堆被移除却只支付单件价格
    if item.get('quantity', 1) > 1:
        item['quantity'] -= 1
    else:
        player.inventory.remove(item)
    player.gold += price
    game_state.total_gold += price
    _notify_gold(game_state, price)
    from items import item_text_label
    return f"商人看上了 1 件 {item_text_label(item)}，以 {price} 金币收购。"


# ========== 事件定义 ==========

EVENTS = [
    RandomEvent(
        'gold_find', '路边遗物',
        '你在探索途中发现了一个破旧的布袋，里面似乎有什么东西...',
        [
            {'text': '拾取', 'effect': _effect_gold_find},
            {'text': '忽略', 'effect': lambda p, gs: "你没有理会那个布袋。"},
        ],
        weight=15,
    ),
    RandomEvent(
        'healing_spring', '神秘清泉',
        '你发现了一处散发着柔和光芒的清泉，水质清澈见底。',
        [
            {'text': '饮用泉水', 'effect': _effect_heal},
            {'text': '不喝，继续前进', 'effect': lambda p, gs: "你保持警惕，离开了清泉。"},
        ],
        weight=12,
    ),
    RandomEvent(
        'trap', '隐藏陷阱',
        '你走在昏暗的走廊上，脚下忽然一空！',
        [
            {'text': '忍痛继续', 'effect': _effect_trap},
        ],
        weight=10,
    ),
    RandomEvent(
        'item_cache', '废弃营地',
        '你来到了一个废弃的营地，地上散落着各种物品。',
        [
            {'text': '搜索营地', 'effect': _effect_item_find},
            {'text': '快速通过', 'effect': lambda p, gs: "你没有停留，快速穿过了营地。"},
        ],
        weight=12,
    ),
    RandomEvent(
        'old_scroll', '古老卷轴',
        '你在一面墙壁上发现了一张古老的卷轴，上面记载着战斗的秘术。',
        [
            {'text': '研读卷轴', 'effect': _effect_exp},
            {'text': '收起卷轴', 'effect': lambda p, gs: "你小心地收起了卷轴，留待日后参考。"},
        ],
        weight=10,
    ),
    RandomEvent(
        'shrine', '神秘神龛',
        '你发现了一座古老的神龛，散发着微弱的魔力波动。触摸它可能获得力量，也可能有代价...',
        [
            {'text': '触摸神龛', 'effect': _effect_shrine_buff},
            {'text': '敬而远之', 'effect': _effect_shrine_ignore},
        ],
        weight=8, min_floor=2,
    ),
    RandomEvent(
        'mysterious_merchant', '神秘商人',
        '一个戴着兜帽的神秘商人出现在你面前，他展示着一件密封的包裹。',
        [
            {'text': f'购买（花费金币）', 'effect': _effect_merchant_buy},
            {'text': '出售物品', 'effect': _effect_merchant_sell},
            {'text': '拒绝交易', 'effect': _effect_merchant_decline},
        ],
        weight=8, min_floor=2,
    ),
    RandomEvent(
        'cursed_chest', '诅咒宝箱',
        '你发现了一个散发着紫色幽光的宝箱，上面刻满了诡异的符文。',
        [
            {'text': '强行打开', 'effect': _effect_cursed_chest_open},
            {'text': '离开宝箱', 'effect': _effect_cursed_chest_leave},
        ],
        weight=7, min_floor=3,
    ),
    RandomEvent(
        'wounded_traveler', '受伤的旅行者',
        '路边躺着一个受伤的旅行者，他看起来很虚弱，似乎有些值钱的东西...',
        [
            {'text': '帮助他', 'effect': _effect_wounded_traveler_help},
            {'text': '抢夺他的财物', 'effect': _effect_wounded_traveler_rob},
            {'text': '无视他', 'effect': _effect_wounded_traveler_ignore},
        ],
        weight=9,
    ),
    RandomEvent(
        'enchant_altar', '附魔台',
        '你发现了一座古老的附魔台，它可以为你的装备注入魔力。但效果是随机的...',
        [
            {'text': '附魔装备', 'effect': _effect_enchant_weapon},
            {'text': '离开', 'effect': _effect_enchant_skip},
        ],
        weight=6, min_floor=3,
    ),
    RandomEvent(
        'gold_loss', '怪物袭击',
        '一只敏捷的小怪物突然窜出，抓走了你的一些金币！',
        [
            {'text': '追上去！', 'effect': _effect_gold_loss},
        ],
        weight=8,
    ),
    RandomEvent(
        'lucky_stone', '幸运石碑',
        '你遇到了一块刻着古老符文的石碑，触摸它可以获得好运。',
        [
            {'text': '触摸石碑', 'effect': _effect_shrine_buff},
            {'text': '绕道而行', 'effect': lambda p, gs: "你绕开了石碑。"},
        ],
        weight=5, min_floor=2,
    ),
    # v2 新增事件
    RandomEvent(
        'gamble', '地下赌局',
        '你发现一群冒险者在玩骰子。押注赢了双倍返还，输了血本无归；也可以只在一旁看看...',
        [
            {'text': '押注参与（50%双倍）', 'effect': _effect_gamble_join},
            {'text': '旁观学习（零风险）', 'effect': _effect_gamble_watch},
            {'text': '离开', 'effect': lambda p, gs: "你不感兴趣，离开了。"},
        ],
        weight=5, min_floor=2,
    ),
    RandomEvent(
        'training_grounds', '训练场',
        '一名退役战士邀请你进行特训，当然需要一些报酬...',
        [
            {'text': '付费训练', 'effect': _effect_training_pay},
            {'text': '免费观摩', 'effect': _effect_training_free},
            {'text': '婉言谢绝', 'effect': lambda p, gs: "你礼貌地拒绝了。"},
        ],
        weight=7,
    ),
    RandomEvent(
        'blood_deal', '血色交易',
        '一个黑暗的身影提议用你的生命换取财富...',
        [
            {'text': '接受交易', 'effect': _effect_hp_trade},
            {'text': '拒绝', 'effect': _effect_refuse_trade},
        ],
        weight=4, min_floor=3,
    ),
    RandomEvent(
        'sharpening_stone', '磨刀石',
        '走廊角落里有一块散发着微光的磨刀石。',
        [
            {'text': '使用磨刀石', 'effect': _effect_sharpen_weapon},
            {'text': '离开', 'effect': lambda p, gs: "你觉得不感兴趣。"},
        ],
        weight=6,
    ),
    RandomEvent(
        'mysterious_old_man', '神秘老人',
        '一位白胡子老人坐在路边向你招手，他的笑容和善，眼底却闪过一丝难以捉摸的光...',
        [
            {'text': '上前搭话（可能有得有失）', 'effect': _effect_old_man_talk},
            {'text': '警惕离开', 'effect': lambda p, gs: "你谨慎地绕开了老人。"},
        ],
        weight=5, min_floor=3,
    ),
    RandomEvent(
        'treasure_map', '藏宝图',
        '你捡到一张破旧的藏宝图，它似乎指向某个地方，但图上的墨迹有些可疑...',
        [
            {'text': '按图索骥（七三开）', 'effect': _effect_treasure_map_search},
            {'text': '丢弃地图', 'effect': _effect_treasure_map_discard},
        ],
        weight=4, min_floor=4,
    ),
    RandomEvent(
        'blessed_fountain', '祝福之泉',
        '一座神圣的喷泉在你面前闪耀，散发出温暖的光芒...',
        [
            {'text': '沐浴泉水', 'effect': _effect_fountain_blessing},
            {'text': '不敢亵渎', 'effect': lambda p, gs: "你不敢惊扰神圣的泉水。"},
        ],
        weight=5, min_floor=2,
    ),
    RandomEvent(
        'cursed_fountain', '诅咒之泉',
        '一座散发黑气的喷泉，似乎有诡异的力量...',
        [
            {'text': '饮用泉水', 'effect': _effect_fountain_curse},
            {'text': '远离它', 'effect': lambda p, gs: "你不敢冒险，转身离开了。"},
        ],
        weight=3, min_floor=4,
    ),
]


def get_random_event(floor):
    """根据当前楼层随机抽取一个事件"""
    available = [e for e in EVENTS if e.min_floor <= floor <= e.max_floor]
    if not available:
        available = EVENTS
    weights = [e.weight for e in available]
    return random.choices(available, weights=weights, k=1)[0]


def should_trigger_event(floor, enemies_defeated, enemies_per_floor, event_already_triggered=False):
    """判断探索时是否触发随机事件。

    规则：每层最多一次；击败第 1~3 个敌人后(且未到本层目标数)有 35% 概率。
    event_already_triggered 由调用方传入本层是否已触发过，
    避免"函数判断 + 外部计数"双重分散导致越层多次触发。
    """
    if event_already_triggered:
        return False
    if enemies_defeated < 1:
        return False
    # 本层敌人已清完时不再触发
    if enemies_defeated >= enemies_per_floor:
        return False
    # 在击败第 1~3 个敌人后有概率触发
    if enemies_defeated not in {1, 2, 3}:
        return False
    return random.random() < 0.35
