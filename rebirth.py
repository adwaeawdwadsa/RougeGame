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
REBIRTH_MIN_FLOOR = 15

# 通关结局触发层数: 击败该层及以上的BOSS即视为通关(3次转生解锁真结局)
ENDING_FLOOR = 15

# 转生次数解锁内容（非数值成长动力）
REBIRTH_UNLOCKS = [
    {'count': 1, 'id': 'unlock_hard', 'name': '困难难度', 'desc': '设置中解锁困难难度选项', 'type': 'difficulty'},
    {'count': 2, 'id': 'unlock_assassin', 'name': '刺客职业', 'desc': '职业选择解锁刺客（高暴击高速度）', 'type': 'class'},
    {'count': 3, 'id': 'unlock_ending', 'name': '真结局', 'desc': '通关后触发真结局剧情', 'type': 'story'},
    {'count': 5, 'id': 'unlock_chaos', 'name': '混沌模式', 'desc': '每层随机事件+敌人词缀', 'type': 'mode'},
    {'count': 8, 'id': 'unlock_nightmare', 'name': '梦魇难度', 'desc': '解锁梦魇难度：敌人更强并附带 1 条梦魇词缀', 'type': 'difficulty'},
    {'count': 10, 'id': 'unlock_torment', 'name': '折磨难度', 'desc': '解锁折磨难度：敌人更强并附带 2 条折磨词缀', 'type': 'difficulty'},
]


def get_rebirth_count(game_state):
    return getattr(game_state, 'rebirth_count', 0)


def get_unlocked_content(game_state):
    """获取当前已解锁的转生内容"""
    count = get_rebirth_count(game_state)
    return [u for u in REBIRTH_UNLOCKS if count >= u['count']]


def get_next_unlock(game_state):
    """获取下一个待解锁内容"""
    count = get_rebirth_count(game_state)
    for u in REBIRTH_UNLOCKS:
        if count < u['count']:
            return u
    return None


def is_unlocked(game_state, unlock_id):
    """检查某项内容是否已解锁"""
    count = get_rebirth_count(game_state)
    unlock = next((u for u in REBIRTH_UNLOCKS if u['id'] == unlock_id), None)
    if not unlock:
        return False
    return count >= unlock['count']


# 需要转生解锁的职业 -> 对应解锁项 id
CLASS_UNLOCK_MAP = {
    'assassin': 'unlock_assassin',
}


def get_class_unlock_info(class_key):
    """获取某职业的解锁条件信息(无需解锁的职业返回 None)"""
    unlock_id = CLASS_UNLOCK_MAP.get(class_key)
    if not unlock_id:
        return None
    return next((u for u in REBIRTH_UNLOCKS if u['id'] == unlock_id), None)


def is_class_unlocked(game_state, class_key):
    """检查职业是否已解锁(未配置解锁条件的职业默认解锁)"""
    unlock_id = CLASS_UNLOCK_MAP.get(class_key)
    if not unlock_id:
        return True
    return is_unlocked(game_state, unlock_id)


# 难度 -> 解锁项 id；easy/normal 默认解锁
DIFFICULTY_UNLOCK_MAP = {
    'hard': 'unlock_hard',
    'nightmare': 'unlock_nightmare',
    'torment': 'unlock_torment',
}
DIFFICULTY_ORDER = ['easy', 'normal', 'hard', 'nightmare', 'torment']


def is_difficulty_unlocked(game_state, difficulty):
    """检查指定难度是否已解锁（easy/normal 默认解锁）。"""
    unlock_id = DIFFICULTY_UNLOCK_MAP.get(difficulty)
    if not unlock_id:
        return True
    return is_unlocked(game_state, unlock_id)


def is_hard_unlocked(game_state):
    """困难难度是否已解锁(1次转生解锁)"""
    return is_unlocked(game_state, 'unlock_hard')


def get_available_difficulties(game_state):
    """当前可选难度列表；困难/梦魇/折磨分别需 1/8/10 次转生解锁。"""
    return [d for d in DIFFICULTY_ORDER if is_difficulty_unlocked(game_state, d)]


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
    # 基础1点 + 每5层额外1点（原每3层，放缓转生点膨胀）
    floor = game_state.dungeon_floor
    points = 1 + floor // 5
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
    
    # 原地重置游戏状态，保留设置、转生进度和战斗循环引用
    old_class = game_state.player.char_class if game_state.player else 'warrior'
    game_state.reset_to_main_menu()
    # 先恢复转生次数, 确保转生解锁职业(如刺客)通过 select_class 的解锁校验
    game_state.rebirth_count = old_rebirth_count + 1
    class_keys = list(__import__('character').CLASSES.keys())
    if old_class not in class_keys:
        old_class = 'warrior'
    game_state.select_class(class_keys.index(old_class))
    if game_state.player is None:
        # 极端情况兜底: 职业选择失败时回到战士, 避免卡在主菜单
        game_state.select_class(0)
    
    # 恢复转生数据
    game_state.rebirth_count = old_rebirth_count + 1
    game_state.rebirth_points = old_rebirth_points + points_gained
    game_state.rebirth_perks = old_rebirth_perks
    
    # 应用永久增益
    apply_rebirth_perks(game_state)
    
    # 本次转生新解锁的内容提示(困难难度/刺客/真结局/混沌模式)
    new_count = old_rebirth_count + 1
    newly_unlocked = [u for u in REBIRTH_UNLOCKS if old_rebirth_count < u['count'] <= new_count]
    for u in newly_unlocked:
        game_state.add_log(f"★ 转生解锁：{u['name']} - {u['desc']}", (255, 200, 100))
    msg = f"转生成功！获得 {points_gained} 转生点（总计 {game_state.rebirth_points} 点）"
    if newly_unlocked:
        msg += "；解锁：" + "、".join(u['name'] for u in newly_unlocked)
    try:
        from events import EventType
        game_state.trigger_event(EventType.REBIRTH_DONE, {
            'rebirth_count': game_state.rebirth_count,
            'points_gained': points_gained,
        })
    except Exception:
        pass
    return True, msg


def _apply_perk_value(player, perk, val):
    """应用一份转生增益；购买时只传新增等级对应的增量。"""
    stat = perk['stat']
    if stat == 'start_gold':
        player.gold += val
    elif stat in ('gold_bonus', 'exp_bonus', 'crit_rate', 'lifesteal'):
        attr = f'_rebirth_{stat}'
        setattr(player, attr, getattr(player, attr, 0) + val)
    elif stat == 'max_hp':
        player.max_hp += val
        player.hp += val
    elif stat == 'max_mp':
        player.max_mp += val
        player.mp += val
    elif hasattr(player, stat):
        setattr(player, stat, getattr(player, stat) + val)


def apply_rebirth_perks(game_state):
    """将已购买的永久增益应用到新创建的玩家对象。"""
    if not game_state.player:
        return
    perks = getattr(game_state, 'rebirth_perks', {})
    for perk_id, level in perks.items():
        perk = next((p for p in REBIRTH_PERKS if p['id'] == perk_id), None)
        if perk and level > 0:
            _apply_perk_value(game_state.player, perk, perk['per_level'] * level)


def restore_rebirth_modifiers(game_state):
    """读档时仅恢复未序列化的百分比修饰符；扁平属性和金币已在存档中。"""
    if not game_state.player:
        return
    perks = getattr(game_state, 'rebirth_perks', {})
    for stat in ('gold_bonus', 'exp_bonus', 'crit_rate', 'lifesteal'):
        total = 0
        for perk_id, level in perks.items():
            perk = next((p for p in REBIRTH_PERKS if p['id'] == perk_id), None)
            if perk and perk['stat'] == stat and level > 0:
                total += perk['per_level'] * level
        setattr(game_state.player, f'_rebirth_{stat}', total)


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
    
    # 如果游戏进行中，只应用本次新增的一级，避免旧增益重复叠加
    if game_state.player:
        _apply_perk_value(game_state.player, perk, perk['per_level'])
    
    return True, f"购买 {perk['name']} Lv.{perks[perk_id]} 成功！"
