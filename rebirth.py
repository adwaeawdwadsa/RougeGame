# rebirth.py
"""多周目/转生系统 — 通关后转生重置等级但保留部分成长

转生奖励：
- 每次转生获得"转生点"，可用于购买永久增益
- 转生次数越多，初始属性越高
- 高转生次数解锁新内容
"""

REBIRTH_PERKS = [
    {'id': 'perm_atk', 'name': '永恒之力', 'desc': '永久攻击力+5/级', 'max_level': 10, 'cost': 1, 'stat': 'attack', 'per_level': 5},
    {'id': 'perm_def', 'name': '永恒之盾', 'desc': '永久防御力+3/级', 'max_level': 10, 'cost': 1, 'stat': 'defense', 'per_level': 3},
    {'id': 'perm_hp', 'name': '永恒生命', 'desc': '永久最大HP+50/级', 'max_level': 10, 'cost': 1, 'stat': 'max_hp', 'per_level': 50},
    {'id': 'perm_mp', 'name': '永恒魔力', 'desc': '永久最大MP+30/级', 'max_level': 10, 'cost': 1, 'stat': 'max_mp', 'per_level': 30},
    {'id': 'perm_spd', 'name': '永恒迅捷', 'desc': '永久速度+2/级', 'max_level': 5, 'cost': 2, 'stat': 'speed', 'per_level': 2},
    {'id': 'perm_gold', 'name': '永恒财富', 'desc': '金币获取+10%/级', 'max_level': 10, 'cost': 1, 'stat': 'gold_bonus', 'per_level': 10},
    {'id': 'perm_exp', 'name': '永恒智慧', 'desc': '经验获取+10%/级', 'max_level': 10, 'cost': 1, 'stat': 'exp_bonus', 'per_level': 10},
    {'id': 'perm_crit', 'name': '永恒锋锐', 'desc': '暴击率+3%/级', 'max_level': 5, 'cost': 3, 'stat': 'crit_rate', 'per_level': 3},
    {'id': 'perm_lifesteal', 'name': '永恒汲取', 'desc': '吸血+2%/级', 'max_level': 5, 'cost': 3, 'stat': 'lifesteal', 'per_level': 2},
    {'id': 'perm_startgold', 'name': '传承遗产', 'desc': '开局金币+200/级', 'max_level': 5, 'cost': 2, 'stat': 'start_gold', 'per_level': 200},
]

# 转生需要的最低层数
REBIRTH_MIN_FLOOR = 9


def get_rebirth_data(game_state):
    """从game_state获取转生数据"""
    return {
        'rebirth_count': getattr(game_state, 'rebirth_count', 0),
        'rebirth_points': getattr(game_state, 'rebirth_points', 0),
        'rebirth_perks': getattr(game_state, 'rebirth_perks', {}),
    }


def can_rebirth(game_state):
    """检查是否可以转生"""
    return game_state.dungeon_floor >= REBIRTH_MIN_FLOOR


def calculate_rebirth_points(game_state):
    """计算转生可获得点数"""
    # 基础1点 + 每3层额外1点
    floor = game_state.dungeon_floor
    points = 1 + floor // 3
    # 额外奖励：总击杀
    points += game_state.total_kills // 20
    return points


def execute_rebirth(game_state):
    """执行转生：重置等级/装备，保留转生点数和已购永久增益"""
    if not can_rebirth(game_state):
        return False, f"需要到达第{REBIRTH_MIN_FLOOR}层才能转生"
    
    points_gained = calculate_rebirth_points(game_state)
    
    # 保留数据
    old_rebirth_count = getattr(game_state, 'rebirth_count', 0)
    old_rebirth_points = getattr(game_state, 'rebirth_points', 0)
    old_rebirth_perks = getattr(game_state, 'rebirth_perks', {})
    
    # 重置游戏状态
    old_class = game_state.player.char_class if game_state.player else 'warrior'
    game_state.__init__()
    game_state.select_class(list(__import__('character').CLASSES.keys()).index(old_class))
    
    # 恢复转生数据
    game_state.rebirth_count = old_rebirth_count + 1
    game_state.rebirth_points = old_rebirth_points + points_gained
    game_state.rebirth_perks = old_rebirth_perks
    
    # 应用永久增益
    apply_rebirth_perks(game_state)
    
    return True, f"转生成功！获得 {points_gained} 转生点（总计 {game_state.rebirth_points} 点）"


def apply_rebirth_perks(game_state):
    """将已购买的永久增益应用到玩家"""
    if not game_state.player:
        return
    perks = getattr(game_state, 'rebirth_perks', {})
    player = game_state.player
    
    for perk_id, level in perks.items():
        perk = next((p for p in REBIRTH_PERKS if p['id'] == perk_id), None)
        if not perk or level <= 0:
            continue
        stat = perk['stat']
        val = perk['per_level'] * level
        
        if stat == 'start_gold':
            player.gold += val
        elif stat == 'gold_bonus':
            # 加到天赋属性中（通过临时属性）
            if not hasattr(player, '_rebirth_gold_bonus'):
                player._rebirth_gold_bonus = 0
            player._rebirth_gold_bonus += val
        elif stat == 'exp_bonus':
            if not hasattr(player, '_rebirth_exp_bonus'):
                player._rebirth_exp_bonus = 0
            player._rebirth_exp_bonus += val
        elif stat == 'crit_rate':
            if not hasattr(player, '_rebirth_crit_rate'):
                player._rebirth_crit_rate = 0
            player._rebirth_crit_rate += val
        elif stat == 'lifesteal':
            if not hasattr(player, '_rebirth_lifesteal'):
                player._rebirth_lifesteal = 0
            player._rebirth_lifesteal += val
        elif stat == 'max_hp':
            player.max_hp += val
            player.hp += val
        elif stat == 'max_mp':
            player.max_mp += val
            player.mp += val
        elif hasattr(player, stat):
            setattr(player, stat, getattr(player, stat) + val)


def buy_perk(game_state, perk_id):
    """购买永久增益"""
    perk = next((p for p in REBIRTH_PERKS if p['id'] == perk_id), None)
    if not perk:
        return False, "未知增益"
    
    perks = getattr(game_state, 'rebirth_perks', {})
    current_level = perks.get(perk_id, 0)
    if current_level >= perk['max_level']:
        return False, "已满级"
    
    points = getattr(game_state, 'rebirth_points', 0)
    if points < perk['cost']:
        return False, f"需要 {perk['cost']} 转生点"
    
    game_state.rebirth_points -= perk['cost']
    perks[perk_id] = current_level + 1
    game_state.rebirth_perks = perks
    
    # 如果游戏进行中，立即应用
    if game_state.player:
        apply_rebirth_perks(game_state)
    
    return True, f"购买 {perk['name']} Lv.{perks[perk_id]} 成功！"
