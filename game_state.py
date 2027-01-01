# game_state.py
import copy
import time
from character import Player, get_random_enemy, get_boss_enemy, DIFFICULTY_MODIFIERS
from events import EventType, EventSystem
from game_clock import now_ms
import random
import relics


SAVE_SLOT_COUNT = 3


class GameState:
    """游戏全局状态。

    支持多实例：可注入独立的 EventSystem 与随机源，便于联机/服务器按房间隔离。
    未注入时沿用全局 EventSystem.get() 与标准 random 模块，保持单机兼容。
    """
    _instance = None
    
    @classmethod
    def get_instance(cls):
        if cls._instance is None:
            return None
        return cls._instance
    
    def __init__(self, event_system=None, rng=None):
        GameState._instance = self
        # 每个 GameState 可拥有独立事件总线与随机源（默认走兼容单例）
        self.event_system = event_system if event_system is not None else EventSystem.get()
        self.rng = rng if rng is not None else random
        self.player = None
        # 多人模式：actor_id -> Player；单机时仅包含 'player'
        self.players = {}
        self.local_player_id = 'player'
        self.turn_order = []
        self.current_actor_id = 'player'
        self.multiplayer_role = None  # None / 'host' / 'client'
        self.mp_server = None
        self.mp_client = None
        self.mp_players = []
        self.mp_room_code = ''
        self.mp_notice_text = ''
        self.mp_notice_color = (255, 255, 255)
        self.mp_host_address = '127.0.0.1'
        self.mp_port = '7777'
        self.mp_room_input = ''
        self.mp_room_password_input = ''
        self.mp_room_password = ''
        self.mp_room_has_password = False
        self.mp_password_modal_active = False
        self.mp_password_input = ''
        self.mp_password_ime_text = ''
        self.mp_password_last_textinput_ts = 0
        self.mp_latency_ms = None
        # 联机战斗回合倒计时（由权威服务端设置 deadline）
        self.mp_turn_time_limit = 30.0
        self.mp_turn_deadline = 0.0
        self.mp_turn_actor_id = ''
        self.mp_server_time_offset = 0.0
        self.mp_turn_timeout_counts = {}
        # 客户端断线自动重连（本地状态）
        self.mp_reconnecting = False
        self.mp_reconnect_deadline = 0.0
        self.mp_reconnect_remaining = 0.0
        self.mp_reconnect_attempt = 0
        self.mp_reconnect_next_attempt = 0.0
        self.mp_reconnect_thread_running = False
        self.mp_player_name = '冒险者'
        self.mp_is_room_owner = False
        self.mp_dedicated = False
        # 无头专用服务端上的联机存档槽位信息（由服务端快照下发）
        self.mp_save_slots = []
        # 本地保存过的联机服务器信息（用于快速加入/表单自动填充）
        self.mp_saved_servers = []
        self.mp_join_field = 0
        self.mp_join_ime_text = ''
        self.mp_join_last_textinput_ts = 0
        self.multiplayer_pending_role = None
        self.current_enemy = None
        # 多敌人编队: enemies 保存本场全部敌人; current_enemy 始终指向当前选中的目标
        self.enemies = []
        self.selected_enemy_index = 0
        self.ui_battle_enemy_rects = []
        # 技能释放目标选择(多敌人编队)
        self.enemy_target_choices = []
        self.enemy_target_index = 0
        self.enemy_target_pending_skill_index = None
        self.ui_enemy_target_rects = []
        self.battle_active = False
        self.player_turn = True
        self.turn_count = 0
        self.in_battle = False
        self.game_over = False
        self.running = True
        self.battle_floating_texts = []  # 战斗伤害飘字(每场战斗清空)
        self.battle_effects = []  # 战斗特效动画队列(每场战斗清空)
        self.battle_stats = self._new_battle_stats()  # 本场战斗统计
        self.last_battle_stats = {}  # 上一场战斗统计(供战后展示)
        self.last_battle_was_region = False  # 上一场是否为地区刷怪胜利(用于"再来一场")
        self.ui_battle_speed_rect = None
        # 联机治疗目标选择状态（本地UI使用）
        self.heal_target_choices = []
        self.heal_target_index = 0
        self.heal_pending_skill_index = None
        
        # 游戏状态
        self.state = 'main_menu'  # main_menu, class_select, game, pause_menu, settings, save_load, achievements
        self.selected_class = 0
        self.pause_menu_selection = 0  # ESC菜单选项索引
        self.main_menu_selection = 0   # 主菜单选项索引
        self.settings_selection = 0    # 设置选项索引
        
        # 游戏设置（从默认值复制）
        from settings import GAME_SETTINGS
        self.settings = GAME_SETTINGS.copy()
        
        # UI状态
        self.active_menu = None  # action, skills, inventory, escape_confirm, equipment, talent, player_status, enemy_info, save_slot, load_slot
        self.selected_action = 0
        self.log_messages = []
        self.show_save_notification = False
        self.save_notification_time = 0
        self.reset_confirm = False
        self.unsaved_changes_confirm = False
        self.equip_confirm_dialog = None  # 装备卸下确认弹窗，值为槽位名称如 'weapon'
        self.achievement_index = 0
        self.achievement_scroll = 0
        self.ach_cat_tab = 0
        self.ach_rarity_tab = 0
        self.status_detail_view = False  # 状态界面: False=基础属性, True=详细属性
        self.relic_overview_open = False  # 状态界面内: 遗物/深渊契约图标总览
        # 职业进阶界面状态
        self.class_notice_text = ''
        self.class_notice_color = (255, 255, 255)
        self.class_advance_confirm = False
        
        # 背包状态
        self.selected_item_index = -1
        self.show_item_details = False
        self.inventory_filter = 'all'  # all, consumable, equipment, material
        self.inventory_sort = 'default'  # default, rarity, type, price
        self.inventory_page = 0
        self.items_per_page = 60
        self.inventory_bulk_confirm = None  # 批量出售/分解二次确认: 'sell' / 'dismantle' / None
        # 联机互赠(装备/金币) UI 状态
        self.gift_pending_index = -1      # 背包中待赠送装备的显示索引
        self.gift_target_index = 0        # 赠送目标选择框当前索引
        self.gift_target_actor_id = None  # 玩家列表选中的赠送目标
        self.gift_gold_amount = 100       # 玩家列表赠送金币数量
        # 联机聊天
        self.chat_messages = []           # 权威聊天记录(随快照同步): [{'sender','name','text','time'}]
        self.chat_input_active = False    # 本地: 聊天输入框是否打开
        self.chat_input_text = ''         # 本地: 输入中的文本
        self.chat_ime_text = ''           # 本地: 输入法组合中的临时文本
        self.chat_ime_active = False      # 本地: 输入法是否正在组合
        self.chat_last_textinput_ts = 0   # 本地: 最近一次提交文本的时间(用于避免回车误发送)
        # 符文界面状态
        self.rune_page = 0
        self.rune_gift_pending_index = -1  # 联机赠送符文: 待赠送符文的背包索引
        self.rune_gift_target_index = 0    # 联机赠送符文: 目标选择索引
        self.rune_notice_text = ''
        self.rune_notice_color = (255, 255, 255)
        # 装备界面提示
        self.equip_notice_text = ''
        self.equip_notice_color = (255, 255, 255)
        # 世界地图 / 地区刷怪
        self.current_region = 'main'
        self.region_kills = 0
        self.region_boss_pending = False
        self.map_unlocked = False
        self.map_notice_text = ''
        self.map_notice_color = (255, 255, 255)
        self.shop_inventory = []
        self._shop_base_inventory = []  # 未筛选的原始商店库存
        self.selected_shop_index = 0
        self.shop_page = 0
        self.shop_tab = 'normal'  # normal/auction/blackmarket
        self.shop_items_per_page = 24
        self.shop_category_filter = 'all'  # all, weapon, armor, accessory, consumable, material
        
        # 存档/读档
        self.save_mode = 'save'  # 'save' or 'load'
        self.save_slot_index = 0
        self.selected_save_slot = 0  # -1=自动档, 0/1/2=槽位
        self.save_confirm_dialog = None  # ('save', slot_index) or ('load', slot_index) 或 None
        self.save_notification_text = ''
        self.save_notification_color = (100, 255, 100)
        self.save_notification_timer = 0
        
        # 随机事件
        self.pending_random_event = None  # 当前等待玩家选择的随机事件
        self.event_result_text = None     # 事件选择后的结果文本(确认界面)
        self.event_result_title = None
        self.event_choices_made = 0       # 当前层已触发的事件数
        
        # 房间选择系统
        self.room_choices = []            # 当前可选的房间列表
        self.selected_room_index = 0      # 当前选中的房间索引
        self.current_room_type = None     # 当前所在房间类型
        
        # 锻造/合成系统
        self.crafting_category = 'all'    # 当前锻造分类
        self.selected_craft_index = 0     # 当前选中的配方索引
        self.crafting_scroll = 0          # 锻造界面滚动
        self.status_equip_scroll = 0      # 玩家状态界面装备属性框滚动
        
        # 图鉴系统
        self.bestiary_tab = 'enemy'       # 图鉴当前Tab: enemy/boss/item
        self.bestiary_scroll = 0          # 图鉴滚动
        self.bestiary_filter = 'recorded' # 图鉴筛选: recorded/all/unrecorded
        self.bestiary_region = 'all'      # 图鉴地区筛选: all/main/forest/...
        
        # 战斗统计
        self.total_kills = 0
        self.boss_kills = 0
        self.total_gold = 0
        self.max_combo_reached = 0
        self.current_combo = 0
        self.combo_timer = 0
        self._combo_finisher_mult = 1.0
        self.no_hit_streak = 0  # 无伤连击数
        self.best_no_hit_streak = 0
        self.consecutive_victories = 0  # 连续胜利数
        self._player_hit_this_battle = False  # 本场战斗是否受击
        
        # 游戏模式
        self.game_mode = 'normal'  # 'normal', 'endless', 'daily', 'weekly', 'chaos', 'boss_rush'
        self.daily_seed = 0
        self.weekly_seed = 0
        self.weekly_affix = None

        # 终局内容：试炼塔 / 深渊回廊
        self.boss_rush_wave = 0
        self.boss_rush_clears = 0
        self.boss_rush_damage_taken = 0
        self.boss_rush_start_time = 0.0
        self._boss_rush_finished = False
        self._boss_rush_score = 0
        self.abyss_boss_defeated = False
        self._abyss_ending_shown = False
        
        # 转生系统
        self.rebirth_count = 0
        self.rebirth_points = 0
        self.rebirth_perks = {}
        
        # 拍卖行 / 黑市
        self.auction_items = []
        self.auction_active = False
        self.black_market_active = False
        self.selected_auction_index = 0
        self.selected_bm_index = 0
        
        # 战斗循环处理器（由 main.py 设置）
        self._combat_loop = None
        
        # 村庄/据点状态
        self.in_village = False
        self.village_quest = None
        self.village_notice_text = ''
        self.village_notice_color = (255, 255, 255)
        self.village_inv_page = 0
        self.village_storage_page = 0

        # 星轨先知 NPC 对话/占卜状态
        self.npc_dialogue_target = 'astral_seer'  # 当前对话的 NPC id
        self.npc_dialogue_stage = 'greeting'  # greeting / prophecy / divination / result
        self.npc_notice_text = ''
        self.npc_notice_color = (255, 255, 255)
        self.npc_pending_blessing = None
        self.npc_divination_cards = []

        # 剧情演出状态
        self.pending_story_id = None   # 待触发的剧情章节 id
        self.story_chapter = None      # 当前打开的剧情章节
        self.story_seen = []           # 本局已观看的剧情章节
        self.boss_dialogue = None      # BOSS 战前登场台词 {'speaker','text'}

        # 教程/帮助系统
        self.tutorial_step = 0          # 当前教程步骤索引
        self.tutorial_from_state = None # 进入教程前的状态，用于返回
        self.help_section = 'game_controls'  # 帮助文档当前章节
        self.dungeon_floor = 1
        self.enemies_defeated_floor = 0
        self.enemies_per_floor = 5  # 每层需要击败的敌人数
        self.boss_floor_interval = 3  # 每N层出现一次BOSS（第3、6、9...层）
        self.first_boss_buff_given = False  # 首次BOSS增益仅在第一次BOSS战时提供

        # 通关结局状态
        self.ending_type = None       # None / 'normal' / 'true'
        self._ending_shown = False    # 本局是否已触发过通关结局(只触发一次)
        self._run_recorded = False    # 本局模式成绩是否已记录(防止重复记录)

    # ===== 战斗统计 =====

    @staticmethod
    def _new_battle_stats():
        return {'damage_dealt': 0, 'damage_taken': 0, 'healing_done': 0, 'max_combo': 0}

    def reset_battle_stats(self):
        """开始新一场战斗时清空本场统计。"""
        self.battle_stats = self._new_battle_stats()

    def record_battle_damage_dealt(self, amount):
        if self.battle_active and amount and amount > 0:
            self.battle_stats['damage_dealt'] = int(self.battle_stats.get('damage_dealt', 0)) + int(amount)

    def record_battle_damage_taken(self, amount):
        if self.battle_active and amount and amount > 0:
            self.battle_stats['damage_taken'] = int(self.battle_stats.get('damage_taken', 0)) + int(amount)

    def record_battle_heal(self, amount):
        if self.battle_active and amount and amount > 0:
            self.battle_stats['healing_done'] = int(self.battle_stats.get('healing_done', 0)) + int(amount)

    def record_battle_combo(self, combo):
        if self.battle_active and combo and combo > self.battle_stats.get('max_combo', 0):
            self.battle_stats['max_combo'] = int(combo)

    def finalize_battle_stats(self):
        """战斗结束时封存本场统计并返回统计字典。"""
        stats = dict(self._new_battle_stats())
        stats.update(getattr(self, 'battle_stats', None) or {})
        stats['max_combo'] = max(int(stats.get('max_combo', 0) or 0),
                                 int(getattr(self, 'current_combo', 0) or 0))
        self.last_battle_stats = stats
        return stats

    def record_mode_result(self):
        """记录当前对局的模式成绩(无尽/每日/混沌), 每局仅记录一次。"""
        try:
            from game_modes import record_current_run
            return record_current_run(self)
        except Exception:
            import traceback
            traceback.print_exc()
            return None

    # ===== 村庄/据点系统 =====

    def _make_village_quest(self):
        """生成多样化悬赏：任意击杀 / 指定地区 / 指定怪物 / BOSS / 限时挑战。"""
        floor = max(1, int(getattr(self, 'dungeon_floor', 1) or 1))
        base_gold = 100 + floor * 25
        base_shards = 3 + floor // 3
        qtype = 'kill_any'
        roll = random.random()
        region_ids = []
        region_names = {}
        enemy_names = []
        try:
            from world_map import REGIONS
            for rid, region in (REGIONS or {}).items():
                if rid != 'main':
                    region_ids.append(rid)
                    region_names[rid] = region.get('name', rid)
            from character import ENEMY_CONFIG
            for cfg in ENEMY_CONFIG.values():
                name = cfg.get('name', '')
                if name and not str(name).startswith('BOSS') and cfg.get('type') != 'boss':
                    if name not in enemy_names:
                        enemy_names.append(name)
        except Exception:
            pass
        if floor >= 3 and roll < 0.18:
            qtype = 'kill_boss'
        elif region_ids and roll < 0.42:
            qtype = 'kill_region'
        elif enemy_names and roll < 0.62:
            qtype = 'kill_enemy'
        elif roll < 0.82:
            qtype = 'timed'

        quest = {
            'type': qtype,
            'target_kills': 5 + floor // 5,
            'kills': 0,
            'reward_gold': base_gold,
            'reward_shards': base_shards,
            'claimed': False,
        }
        if qtype == 'kill_region':
            rid = random.choice(region_ids)
            quest['region_id'] = rid
            quest['region_name'] = region_names.get(rid, rid)
            quest['target_kills'] = 4 + floor // 6
            quest['reward_gold'] = int(base_gold * 1.3)
            quest['desc'] = f"在{quest['region_name']}击杀 {quest['target_kills']} 只敌人"
        elif qtype == 'kill_enemy':
            name = random.choice(enemy_names)
            quest['enemy_name'] = name
            quest['target_kills'] = 2 + (1 if floor >= 8 else 0)
            quest['reward_gold'] = int(base_gold * 1.25)
            quest['desc'] = f"击杀 {name} {quest['target_kills']} 只"
        elif qtype == 'kill_boss':
            quest['target_kills'] = 1
            quest['reward_gold'] = int(base_gold * 1.8)
            quest['reward_shards'] = base_shards + 2
            quest['desc'] = "击败任意 BOSS 1 次"
        elif qtype == 'timed':
            quest['target_kills'] = 5 + floor // 5
            quest['time_limit'] = quest['target_kills'] + 2
            quest['battles_left'] = quest['time_limit']
            quest['reward_gold'] = int(base_gold * 1.4)
            quest['reward_shards'] = base_shards + 1
            quest['desc'] = f"限时挑战：{quest['time_limit']} 场战斗内击杀 {quest['target_kills']} 只敌人"
        else:
            quest['desc'] = f"击杀任意敌人 {quest['target_kills']} 只"
        return quest

    def refresh_village_quest(self):
        """刷新村庄悬赏（酒馆服务/领取奖励后调用）。"""
        self.village_quest = self._make_village_quest()
        return self.village_quest

    def ensure_village_quest(self):
        """确保村庄悬赏任务存在(旧存档或初始化时自动生成)。"""
        q = getattr(self, 'village_quest', None)
        if not isinstance(q, dict) or 'target_kills' not in q:
            q = self._make_village_quest()
            self.village_quest = q
        q.setdefault('kills', 0)
        q.setdefault('claimed', False)
        return q

    def record_village_quest_kill(self, enemy_name=None, region_id=None, is_boss=False):
        """战斗胜利后推进村庄悬赏进度（支持任意/地区/指定怪物/BOSS/限时悬赏）。"""
        q = self.ensure_village_quest()
        qtype = q.get('type', 'kill_any')
        target = max(1, int(q.get('target_kills', 5) or 5))
        legacy_call = enemy_name is None and region_id is None and not is_boss
        matched = False
        if legacy_call or qtype in ('kill_any', 'timed'):
            matched = True
        elif qtype == 'kill_region':
            matched = (region_id == q.get('region_id'))
        elif qtype == 'kill_enemy':
            want = q.get('enemy_name', '')
            got = str(enemy_name or '')
            matched = bool(want and got and (want in got or got in want))
        elif qtype == 'kill_boss':
            matched = bool(is_boss)
        if matched and int(q.get('kills', 0) or 0) < target:
            q['kills'] = int(q.get('kills', 0) or 0) + 1
        if qtype == 'timed' and int(q.get('battles_left', 1) or 0) > 0:
            q['battles_left'] = int(q.get('battles_left', 1) or 0) - 1
            if q['battles_left'] <= 0 and int(q.get('kills', 0) or 0) < target:
                self.village_quest = self._make_village_quest()
                self.add_log("限时悬赏超时失败，酒馆已刷新新的悬赏。", (255, 160, 120))

    def claim_village_quest(self):
        """领取已完成的村庄悬赏，返回 (成功, 消息, 金币, 符文碎片)。"""
        q = self.ensure_village_quest()
        target = max(1, int(q.get('target_kills', 5) or 5))
        kills = int(q.get('kills', 0) or 0)
        if kills < target:
            return False, f"悬赏尚未完成（{kills}/{target}）", 0, 0
        gold = int(q.get('reward_gold', 0) or 0)
        shards = int(q.get('reward_shards', 0) or 0)
        # 悬赏进度为全队共享, 联机时奖励发放给所有存活队员
        recipients = self.get_alive_players() if len(getattr(self, 'players', {}) or {}) > 1 else []
        if not recipients and self.player is not None:
            recipients = [self.player]
        for recipient in recipients:
            recipient.gold += gold
            recipient.rune_shards = int(getattr(recipient, 'rune_shards', 0) or 0) + shards
        self.total_gold += gold * max(1, len(recipients))
        self.village_quest = self._make_village_quest()
        self.village_quest['claimed'] = False
        if len(recipients) > 1:
            msg = f"完成悬赏：全队各获得 {gold} 金币、{shards} 符文碎片"
        else:
            msg = f"完成悬赏：获得 {gold} 金币、{shards} 符文碎片"
        return True, msg, gold, shards

    def get_village_rest_cost(self):
        return 20 + max(1, int(getattr(self, 'dungeon_floor', 1) or 1)) * 5

    def reset_to_main_menu(self):
        """原地重置整局进度并返回主菜单，保留当前设置、转生进度和战斗循环引用。"""
        # 联机中返回主菜单/重新开始: 先关闭主机或客户端连接, 避免残留线程与队友掉线异常
        if getattr(self, 'mp_server', None) is not None or getattr(self, 'mp_client', None) is not None:
            try:
                from multiplayer_session import stop_session
                stop_session(self)
            except Exception:
                pass
        # 返回主菜单前记录当前模式成绩(已记录过的对局会自动跳过)
        self.record_mode_result()
        settings = self.settings
        combat_loop = self._combat_loop
        rebirth_count = getattr(self, 'rebirth_count', 0)
        rebirth_points = getattr(self, 'rebirth_points', 0)
        rebirth_perks = getattr(self, 'rebirth_perks', {})
        self.__init__()
        self.settings = settings
        self._combat_loop = combat_loop
        # 转生进度属于跨周目永久数据, 返回主菜单不能丢失(否则解锁的刺客/混沌模式会重新变灰)
        self.rebirth_count = rebirth_count
        self.rebirth_points = rebirth_points
        self.rebirth_perks = rebirth_perks
        if combat_loop:
            combat_loop.game_state = self

    def normalize_settings_difficulty(self):
        """未解锁对应难度时, 将设置中的高难度回退为普通(困难/梦魇/折磨需转生解锁)"""
        diff = self.settings.get('difficulty', 'normal')
        if diff in ('hard', 'nightmare', 'torment'):
            try:
                from rebirth import is_difficulty_unlocked
                if not is_difficulty_unlocked(self, diff):
                    self.settings['difficulty'] = 'normal'
            except Exception:
                self.settings['difficulty'] = 'normal'

    def get_difficulty(self):
        diff = self.settings.get('difficulty', 'normal')
        # 高难度需转生解锁, 未解锁时实际按普通难度结算
        if diff in ('hard', 'nightmare', 'torment'):
            try:
                from rebirth import is_difficulty_unlocked
                if not is_difficulty_unlocked(self, diff):
                    return 'normal'
            except Exception:
                return 'normal'
        return diff
    
    def get_difficulty_mod(self):
        return DIFFICULTY_MODIFIERS.get(self.get_difficulty(), DIFFICULTY_MODIFIERS['normal'])
    
    def _bind_player(self, player, actor_id='player', make_local=True):
        """绑定玩家到当前 GameState 与事件总线；支持多玩家 actor_id 隔离。"""
        if player is None:
            if make_local:
                self.player = None
            return
        actor_id = actor_id or 'player'
        self.players[actor_id] = player
        player.actor_id = actor_id
        player.game_state = self
        player.event_bus = self.event_system
        if make_local or actor_id == getattr(self, 'local_player_id', 'player') or self.player is None:
            self.player = player
            if make_local:
                self.local_player_id = actor_id

    def get_player(self, actor_id=None):
        if actor_id is None:
            return self.player
        if actor_id in self.players:
            return self.players[actor_id]
        if actor_id in ('player', 'local') and self.player is not None:
            return self.player
        return None

    def add_player(self, actor_id, char_class='warrior', name=None, make_local=False):
        """为联机房间创建独立角色（自带初始装备与药水，不影响其他玩家）。"""
        actor_id = actor_id or 'player'
        existing = self.players.get(actor_id)
        if existing is not None:
            return existing
        from character import CLASSES, Player
        from items import (equip_item, generate_starter_consumables,
                           generate_starter_equipment)
        if char_class not in CLASSES:
            char_class = 'warrior'
        player = Player(char_class=char_class)
        player.equipment = {}
        if name:
            player.name = str(name)[:24]
        hp_potion, mp_potion = generate_starter_consumables()
        from items import add_item_instance_to_inventory
        add_item_instance_to_inventory(player, hp_potion)
        add_item_instance_to_inventory(player, mp_potion)
        for gear in generate_starter_equipment(char_class):
            player.inventory.append(gear)
            ok, _ = equip_item(player, gear)
            if ok and gear in player.inventory:
                player.inventory.remove(gear)
        self._bind_player(player, actor_id=actor_id, make_local=make_local)
        if len(self.players) > 1:
            self.add_log(f"{player.name}（{CLASSES[char_class]['name']}）加入了队伍！", (120, 220, 255))
        return player

    def remove_player(self, actor_id):
        # 专用服务端没有本地主机角色，任何会话角色（含读档后成为 local_player_id 的房主）都应可移除
        if actor_id == 'player':
            return False
        if not getattr(self, 'mp_dedicated', False) \
                and actor_id == getattr(self, 'local_player_id', 'player'):
            return False
        player = self.players.pop(actor_id, None)
        if player is None:
            return False
        if actor_id in self.turn_order:
            self.turn_order = [pid for pid in self.turn_order if pid != actor_id]
        if self.current_actor_id == actor_id:
            self.current_actor_id = self.turn_order[0] if self.turn_order else 'player'
        if getattr(self, 'local_player_id', 'player') == actor_id:
            self.local_player_id = next(iter(self.players), 'player')
        if getattr(self, 'player', None) is player:
            self.player = next(iter(self.players.values()), None)
        self.add_log(f"{getattr(player, 'name', actor_id)} 离开了队伍", (200, 200, 200))
        return True

    def get_alive_players(self):
        players = self.players if self.players else ({'player': self.player} if self.player else {})
        return [p for p in players.values() if p is not None and not p.is_dead()]

    def all_players_dead(self):
        return len(self.get_alive_players()) == 0

    # ----- 多敌人编队辅助 -----

    @staticmethod
    def enemy_slot_x(index, total):
        """多敌人时每个敌人立绘的水平位置(屏幕宽度比例)。"""
        total = max(1, int(total or 1))
        if total <= 1:
            return 0.85
        if total == 2:
            return (0.73, 0.91)[max(0, min(1, index))]
        if total == 3:
            return (0.64, 0.80, 0.93)[max(0, min(2, index))]
        left, right = 0.60, 0.94
        step = (right - left) / (total - 1)
        return left + step * max(0, min(total - 1, index))

    def get_enemies(self):
        """返回当前战斗的全部敌人列表(兼容直接赋值 current_enemy 的单敌人旧逻辑/测试)。"""
        if self.enemies:
            return list(self.enemies)
        if self.current_enemy is not None:
            return [self.current_enemy]
        return []

    def get_alive_enemies(self):
        return [e for e in self.get_enemies()
                if e is not None and getattr(e, 'is_alive', False) and getattr(e, 'hp', 0) > 0]

    def all_enemies_dead(self):
        return len(self.get_alive_enemies()) == 0

    def set_battle_enemies(self, enemies, target_index=0):
        """设置本场战斗的敌人编队，并刷新位置与当前目标。"""
        self.enemies = [e for e in (enemies or []) if e is not None]
        total = len(self.enemies)
        for idx, enemy in enumerate(self.enemies):
            enemy.slot_index = idx
            enemy.battle_x = self.enemy_slot_x(idx, total)
            enemy.game_state = self
        if not self.enemies:
            self.current_enemy = None
            self.selected_enemy_index = 0
            return None
        target_index = max(0, min(int(target_index or 0), total - 1))
        self.selected_enemy_index = target_index
        self.current_enemy = self.enemies[target_index]
        return self.current_enemy

    def select_enemy_target(self, index=None, enemy=None):
        """选择攻击目标(仅限存活敌人)。"""
        alive = self.get_alive_enemies()
        if not alive:
            return None
        chosen = None
        if enemy is not None and enemy in alive:
            chosen = enemy
        elif index is not None:
            chosen = alive[int(index) % len(alive)]
        else:
            chosen = alive[0]
        all_enemies = self.get_enemies()
        try:
            self.selected_enemy_index = all_enemies.index(chosen)
        except ValueError:
            self.selected_enemy_index = 0
        self.current_enemy = chosen
        return chosen

    def get_target_enemy(self):
        """返回当前有效攻击目标；目标倒下时自动切换到下一个存活敌人。"""
        cur = self.current_enemy
        if cur is not None and getattr(cur, 'is_alive', False) and getattr(cur, 'hp', 0) > 0:
            return cur
        alive = self.get_alive_enemies()
        if alive:
            return self.select_enemy_target(enemy=alive[0])
        return None

    def cycle_enemy_target(self, delta=1):
        """按存活敌人顺序循环切换目标，返回新目标。"""
        alive = self.get_alive_enemies()
        if len(alive) <= 1:
            return self.get_target_enemy()
        cur = self.current_enemy
        if cur in alive:
            idx = (alive.index(cur) + int(delta)) % len(alive)
        else:
            idx = 0
        return self.select_enemy_target(enemy=alive[idx])

    def is_coop_battle(self):
        return bool(self.battle_active and (
            len(self.players) > 1 or getattr(self, 'mp_dedicated', False)))

    def get_turn_time_left(self):
        """联机合作战斗当前行动者剩余时间（秒）；非联机战斗返回 None。"""
        if not self.is_coop_battle():
            return None
        deadline = float(getattr(self, 'mp_turn_deadline', 0.0) or 0.0)
        if deadline <= 0:
            return None
        offset = float(getattr(self, 'mp_server_time_offset', 0.0) or 0.0)
        return max(0.0, deadline - (time.time() + offset))

    def _init_coop_turn_order(self):
        if self.players:
            alive_ids = [pid for pid, p in self.players.items()
                         if p is not None and not p.is_dead()]
            if self.local_player_id in alive_ids:
                alive_ids.remove(self.local_player_id)
                alive_ids.insert(0, self.local_player_id)
            self.turn_order = alive_ids
            self.current_actor_id = alive_ids[0] if alive_ids else self.local_player_id
        else:
            self.turn_order = [self.local_player_id]
            self.current_actor_id = self.local_player_id

    def get_enemy_target(self):
        if len(self.players) > 1:
            alive = self.get_alive_players()
            if alive:
                return min(alive, key=lambda p: p.hp / max(1, p.max_hp))
        return self.player

    def can_actor_act(self, actor_id):
        if not self.is_coop_battle():
            return True
        return actor_id == self.current_actor_id

    def advance_coop_turn(self, actor_id=None):
        """推进多人回合；返回 True 表示所有存活玩家已行动，应由敌人行动。"""
        if not self.is_coop_battle():
            return True
        actor_id = actor_id or getattr(self.player, 'actor_id', self.current_actor_id)
        alive_ids = [pid for pid, p in self.players.items()
                     if p is not None and not p.is_dead()]
        if not alive_ids:
            self.turn_order = []
            return True
        if actor_id in alive_ids:
            idx = alive_ids.index(actor_id)
            next_idx = idx + 1
        else:
            next_idx = 0
        if next_idx >= len(alive_ids):
            self.turn_order = alive_ids
            self.current_actor_id = alive_ids[0]
            return True
        self.turn_order = alive_ids
        self.current_actor_id = alive_ids[next_idx]
        return False

    def ensure_alive_current_actor(self):
        """联机合作战斗中若当前行动者已倒下，把回合交给下一名存活玩家；返回是否发生切换。"""
        if not self.is_coop_battle():
            return False
        players = self.players or {}
        current = players.get(getattr(self, 'current_actor_id', None))
        if current is not None and not current.is_dead():
            return False
        alive_ids = [pid for pid, p in players.items() if p is not None and not p.is_dead()]
        if not alive_ids:
            return False
        ordered = [pid for pid in (getattr(self, 'turn_order', None) or []) if pid in alive_ids]
        ordered += [pid for pid in alive_ids if pid not in ordered]
        self.turn_order = ordered
        self.current_actor_id = ordered[0]
        return True

    def revive_fallen_allies(self, hp_percent=0.3):
        """战斗结束后扶起倒下的队友：恢复一定比例生命并清除负面状态，返回被扶起的角色列表。"""
        revived = []
        pct = max(0.05, min(1.0, float(hp_percent or 0.3)))
        negative_types = ('poison', 'stun', 'burn', 'bleed', 'atk_down', 'def_down')
        for member in (self.players or {}).values():
            if member is None or not member.is_dead():
                continue
            max_hp = max(1, int(getattr(member, 'max_hp', 1) or 1))
            member.hp = max(1, min(max_hp, int(max_hp * pct)))
            if hasattr(member, 'is_alive'):
                member.is_alive = True
            buffs = getattr(member, 'buffs', None)
            if isinstance(buffs, list):
                member.buffs = [b for b in buffs if b.get('type') not in negative_types]
            if hasattr(member, 'stunned'):
                member.stunned = False
            revived.append(member)
        return revived

    def trigger_event(self, event_type, data=None):
        """发送事件到本实例的 EventSystem，附带当前玩家引用（用于成就检查）"""
        try:
            bus = getattr(self, 'event_system', None) or EventSystem.get()
            bus.trigger_event(event_type, data, self.player)
        except Exception:
            pass
    
    def select_class(self, class_index):
        """选择职业开始游戏"""
        from character import CLASSES
        from items import (generate_starter_equipment, generate_starter_consumables,
                           equip_item)
        class_keys = list(CLASSES.keys())
        if 0 <= class_index < len(class_keys):
            class_key = class_keys[class_index]
            # 转生解锁职业校验(如刺客需要2次转生)
            from rebirth import is_class_unlocked, get_class_unlock_info
            if not is_class_unlocked(self, class_key):
                unlock = get_class_unlock_info(class_key)
                need = unlock['count'] if unlock else 2
                self.add_log(f"{CLASSES[class_key]['name']}尚未解锁（需要 {need} 次转生）", (255, 120, 120))
                return False
            # 新开一局时重置成就进度与解锁状态
            try:
                from achievements import AchievementManager
                AchievementManager.get().reset()
            except Exception:
                pass
            self.players = {}
            self.local_player_id = 'player'
            self.turn_order = []
            self.current_actor_id = 'player'
            self._bind_player(Player(char_class=class_key), actor_id='player', make_local=True)
            self.player.equipment = {}
            self._run_recorded = False
            
            # 初始物品: 按职业发放固定属性的初始装备并自动穿戴, 附带普通品质药水
            hp_potion, mp_potion = generate_starter_consumables()
            from items import add_item_instance_to_inventory
            add_item_instance_to_inventory(self.player, hp_potion)
            add_item_instance_to_inventory(self.player, mp_potion)

            equipped_names = []
            for gear in generate_starter_equipment(class_key):
                self.player.inventory.append(gear)
                ok, _ = equip_item(self.player, gear)
                if ok:
                    if gear in self.player.inventory:
                        self.player.inventory.remove(gear)
                    equipped_names.append(gear['name'])
                else:
                    self.add_log(f"初始装备穿戴失败：{gear['name']}", (255, 120, 120))
            
            self.state = 'game'
            self.story_seen = []
            self.pending_story_id = 'prologue'
            self.story_chapter = None
            self.boss_dialogue = None
            self.refresh_shop()
            self.add_log(f"欢迎来到肉鸽RPG！你选择了 {CLASSES[class_key]['name']} 职业")
            self.add_log("按 [空格] 开始战斗")
            names = []
            if equipped_names:
                names.append("已装备 " + "、".join(equipped_names))
            names.append(f"{hp_potion['name']}x{hp_potion['quantity']}")
            names.append(f"{mp_potion['name']}x{mp_potion['quantity']}")
            self.add_log(f"你获得了初始物品：{'、'.join(names)}")
            self.trigger_event(EventType.GAME_STARTED, {'char_class': class_key})
            
            # 未解锁困难时先回退普通难度, 避免沿用旧设置
            self.normalize_settings_difficulty()

            # 应用游戏模式
            try:
                from game_modes import apply_game_mode
                apply_game_mode(self, self.game_mode)
            except Exception:
                pass
            
            # 应用转生永久增益
            try:
                from rebirth import apply_rebirth_perks
                apply_rebirth_perks(self)
            except Exception:
                pass
            return True
        return False

    def _apply_chaos_enemy_affixes(self, enemy):
        """混沌模式: 为当前敌人附加随机词缀并输出日志"""
        if enemy is None or getattr(self, 'game_mode', 'normal') != 'chaos':
            return
        try:
            from game_modes import apply_chaos_enemy_affixes
            affixes = apply_chaos_enemy_affixes(enemy, self.dungeon_floor)
            if affixes:
                self.add_log(f"混沌词缀: {enemy.chaos_affix_desc}", (200, 140, 255))
        except Exception:
            pass

    def _apply_mode_enemy_affixes(self, enemy):
        """按当前模式与难度为敌人附加词缀：混沌 + 梦魇/折磨难度词缀。"""
        if enemy is None:
            return
        self._apply_chaos_enemy_affixes(enemy)
        try:
            difficulty = self.get_difficulty()
            if difficulty in ('nightmare', 'torment'):
                from game_modes import apply_difficulty_affixes
                affixes = apply_difficulty_affixes(enemy, difficulty, self.dungeon_floor)
                if affixes:
                    from endgame import DIFFICULTY_LABELS
                    self.add_log(
                        f"{DIFFICULTY_LABELS.get(difficulty, difficulty)}词缀: {enemy.difficulty_affix_desc}",
                        (255, 140, 140))
        except Exception:
            pass

    def _apply_endgame_enemy_effects(self, enemy, allow_weekly=True):
        """应用每周挑战词缀与深渊回廊层数强化。"""
        if enemy is None:
            return enemy
        try:
            from endgame import apply_weekly_affix_to_enemy, apply_abyss_to_enemy, is_abyss_floor
            if allow_weekly:
                apply_weekly_affix_to_enemy(self, enemy)
            if (getattr(self, 'game_mode', 'normal') != 'boss_rush'
                    and not getattr(enemy, 'is_abyss_boss', False)
                    and self._get_active_region_id() == 'main'
                    and is_abyss_floor(self.dungeon_floor)):
                apply_abyss_to_enemy(enemy, self.dungeon_floor)
        except Exception:
            pass
        return enemy
        
    def add_log(self, message, color=(255, 255, 255)):
        """添加日志"""
        # 升级解锁新技能的提示在下次写日志时统一输出
        player = getattr(self, 'player', None)
        if player is not None and hasattr(player, 'consume_skill_unlock_messages'):
            for unlock_msg in player.consume_skill_unlock_messages():
                self.log_messages.append((unlock_msg, (255, 215, 0)))
        self.log_messages.append((message, color))
        if len(self.log_messages) > 50:
            del self.log_messages[:-50]
    
    def set_combat_loop(self, combat_loop):
        """设置战斗循环处理器"""
        self._combat_loop = combat_loop
    
    def _grant_equipment_battle_shield(self):
        """每场战斗开始时,按装备/词条的 shield_per_battle 给予护盾。

        先扣除上一场残留的同来源护盾(记录在 _equip_shield_remaining),
        再补满本场额度,避免跨战斗无限叠加。
        """
        player = self.player
        if not player:
            return
        leftover = getattr(player, '_equip_shield_remaining', 0)
        if leftover > 0:
            player.shield = max(0, player.shield - leftover)
        val = player.get_talent_stat('shield_per_battle', 0) if hasattr(player, 'get_talent_stat') else 0
        # 神品护甲【神圣壁垒】：按最大生命百分比额外获得开局护盾
        if hasattr(player, 'get_divine_effect'):
            shield_pct = player.get_divine_effect('start_shield_pct', 0)
            if shield_pct > 0:
                val += max(1, int(player.max_hp * shield_pct / 100.0))
        if val > 0:
            player.shield += val
            player._equip_shield_remaining = val
            self.add_log(f"装备护盾展开，获得 {val} 点护盾", (150, 200, 255))
        else:
            player._equip_shield_remaining = 0

    def _get_active_region_id(self):
        """返回当前生效地区 id（未解锁/非法回退 main）。"""
        try:
            from world_map import get_active_region_id
            return get_active_region_id(self)
        except Exception:
            return 'main'

    def _get_active_region(self):
        try:
            from world_map import get_active_region
            return get_active_region(self)
        except Exception:
            return {}

    def _upgrade_enemy_to_elite(self, enemy):
        """将敌人精英化（属性、奖励与抗性提升）。"""
        if enemy is None:
            return enemy
        enemy.max_hp = int(enemy.max_hp * 1.7)
        enemy.hp = enemy.max_hp
        enemy.attack = int(enemy.attack * 1.55)
        enemy.defense = int(enemy.defense * 1.45)
        enemy.exp_reward = int(enemy.exp_reward * 2.2)
        enemy.gold_reward = int(enemy.gold_reward * 2.8)
        enemy.element_resist = {
            k: min(60, v + 10) for k, v in (getattr(enemy, 'element_resist', {}) or {}).items()
        }
        enemy.is_elite = True
        # 精英敌人固定拥有2个元素
        try:
            from character import assign_enemy_elements
            assign_enemy_elements(enemy, 'elite')
        except Exception:
            pass
        if not getattr(enemy, 'elite_trait', None):
            enemy.elite_trait = random.choice(['berserk', 'guardian', 'venom', 'vampire'])
        enemy.elite_trait_name = {
            'berserk': '狂暴', 'guardian': '守护', 'venom': '剧毒', 'vampire': '吸血'
        }.get(enemy.elite_trait, '强化')
        if not str(getattr(enemy, 'name', '')).startswith('精英·'):
            enemy.name = f"精英·{enemy.name}"
        return enemy

    def _apply_region_effects_to_enemy(self, enemy, allow_elite_roll=True):
        """把当前地区效果应用到普通敌人（属性修正 + 地区精英概率）。"""
        if enemy is None:
            return enemy
        try:
            from world_map import (get_active_region_id, get_region, apply_region_to_enemy,
                                   apply_region_elements_to_enemy)
            rid = get_active_region_id(self)
            if rid == 'main':
                return enemy
            apply_region_to_enemy(enemy, rid, self.dungeon_floor)
            if allow_elite_roll and not getattr(enemy, 'is_boss', False) and not getattr(enemy, 'is_elite', False):
                region = get_region(rid)
                chance = float(region.get('elite_chance', 0.0) or 0.0)
                if chance > 0 and random.random() < chance:
                    self._upgrade_enemy_to_elite(enemy)
                    # 精英化会随机分配元素，这里重新绑定为地区主题双元素
                    apply_region_elements_to_enemy(enemy, rid)
        except Exception:
            pass
        return enemy

    @staticmethod
    def get_formation_size(floor):
        """普通战斗的敌人编队数量: 1层1只, 2-4层2只, 5层及以上3只。"""
        try:
            floor = int(floor or 1)
        except (TypeError, ValueError):
            floor = 1
        if floor <= 1:
            return 1
        if floor <= 4:
            return 2
        return 3

    def _scale_formation_enemies(self, enemies):
        """多敌人编队时下调单个敌人的属性与奖励, 使整队总强度接近单敌人。"""
        count = len(enemies or [])
        scales = {
            2: (0.60, 0.80, 0.85, 0.72),
            3: (0.45, 0.68, 0.80, 0.55),
        }.get(count)
        if not scales:
            return
        hp_m, atk_m, def_m, reward_m = scales
        for e in enemies:
            if e is None:
                continue
            e.max_hp = max(1, int(e.max_hp * hp_m))
            e.hp = e.max_hp
            e.attack = max(1, int(e.attack * atk_m))
            e.defense = max(0, int(e.defense * def_m))
            e.exp_reward = max(1, int(e.exp_reward * reward_m))
            e.gold_reward = max(0, int(e.gold_reward * reward_m))
            e.formation_scaled = True

    def start_battle(self, enemy=None):
        """开始战斗；可注入指定敌人（如BOSS密室），默认生成普通敌人。"""
        if not self.battle_active:
            # 试炼塔：按进度直接生成下一位 BOSS，每场开始前恢复满状态
            if getattr(self, 'game_mode', 'normal') == 'boss_rush' and enemy is None:
                try:
                    from endgame import (BOSS_RUSH_TOTAL, create_boss_rush_enemy,
                                         format_boss_rush_time, get_boss_rush_elapsed)
                    wave = int(getattr(self, 'boss_rush_wave', 0) or 0)
                    if wave >= BOSS_RUSH_TOTAL:
                        self.add_log("试炼塔已全部通关！可返回主菜单再次挑战。", (255, 215, 120))
                        return
                    enemy = create_boss_rush_enemy(self)
                    if enemy is None:
                        return
                    if self.player is not None:
                        self.player.heal(self.player.max_hp)
                        self.player.restore_mp(self.player.max_mp)
                    self.add_log(
                        f"【试炼塔】第 {wave + 1}/{BOSS_RUSH_TOTAL} 位守关者登场！"
                        f"已用时 {format_boss_rush_time(get_boss_rush_elapsed(self))}",
                        (255, 180, 80))
                except Exception:
                    enemy = None
                    return
            injected = enemy is not None
            region_id = self._get_active_region_id()
            region_boss_ready = (enemy is None and region_id != 'main'
                                 and getattr(self, 'region_boss_pending', False))
            battle_enemies = []
            if region_boss_ready:
                try:
                    from world_map import create_region_boss_enemy
                    region_boss = create_region_boss_enemy(
                        region_id, self.dungeon_floor, self.get_difficulty(),
                        self.player, getattr(self, 'consecutive_defeats', 0),
                        party=getattr(self, 'players', None))
                    if region_boss is not None:
                        battle_enemies = [region_boss]
                        injected = True
                except Exception:
                    battle_enemies = []
            if enemy is not None:
                battle_enemies = [enemy]
            elif not battle_enemies:
                # 普通战斗按层数生成 1-3 只敌人编队
                count = self.get_formation_size(self.dungeon_floor)
                for _ in range(count):
                    spawned = get_random_enemy(
                        self.dungeon_floor,
                        self.get_difficulty(),
                        self.player,
                        getattr(self, 'consecutive_defeats', 0),
                        party=getattr(self, 'players', None),
                        region_id=region_id if region_id != 'main' else None,
                    )
                    if spawned is not None:
                        battle_enemies.append(spawned)
                if len(battle_enemies) > 1:
                    self._scale_formation_enemies(battle_enemies)
            for unit in battle_enemies:
                if not injected:
                    self._apply_region_effects_to_enemy(unit)
                self._apply_endgame_enemy_effects(unit)
            self.set_battle_enemies(battle_enemies)
            boss_unit = next((u for u in battle_enemies
                              if getattr(u, 'is_boss', False) or getattr(u, 'is_region_boss', False)), None)
            self.battle_active = True
            self._init_coop_turn_order()
            self.player_turn = True
            self.turn_count = 0
            self.in_battle = True
            self.active_menu = 'action'
            self.selected_action = 0
            self.battle_effects = []  # 清空上一场战斗残留特效
            self.reset_battle_stats()
            self.last_battle_was_region = False
            if boss_unit is not None:
                try:
                    from story import get_boss_dialogue
                    self.boss_dialogue = get_boss_dialogue(self, boss_unit)
                except Exception:
                    self.boss_dialogue = None
            else:
                self.boss_dialogue = None
            self.heal_target_choices = []
            self.heal_target_index = 0
            self.heal_pending_skill_index = None
            self.enemy_target_choices = []
            self.enemy_target_index = 0
            self.enemy_target_pending_skill_index = None
            self.ui_enemy_target_rects = []
            # 重置连击状态，防止跨战斗延续（技能冷却跨战斗保留，不在此重置）
            self.current_combo = 0
            self.combo_timer = 0
            self._player_hit_this_battle = False
            # 重置神品护腿免死被动（每场战斗一次）
            self.player._divine_cheat_death_used = False
            self.player._last_counter_damage = 0
            # 重置局内遗物每场限次状态（免死/自动药水）
            for member in (getattr(self, 'players', None) or {}).values():
                relics.reset_battle_relic_state(member)
            relics.reset_battle_relic_state(self.player)
            # 装备"每战护盾"词条
            self._grant_equipment_battle_shield()
            # 混沌/梦魇/折磨词缀 + 敌方意图（对编队内每名敌人生效）
            for unit in battle_enemies:
                self._apply_mode_enemy_affixes(unit)
                if hasattr(unit, 'choose_intent'):
                    unit.choose_intent()
            names = '、'.join(u.name for u in battle_enemies) if battle_enemies else '敌人'
            self.add_log(f"遭遇了 {names}！", (255, 200, 100))
            if len(battle_enemies) > 1:
                self.add_log(f"敌方编队共 {len(battle_enemies)} 名敌人，按 [Tab] 或点击敌人切换目标！", (255, 180, 120))
            if battle_enemies:
                self.add_log(f"等级 {battle_enemies[0].level} 的敌人")
                for unit in battle_enemies:
                    if hasattr(unit, 'get_element_names'):
                        elem_names = unit.get_element_names()
                        if elem_names:
                            prefix = f"{unit.name} " if len(battle_enemies) > 1 else ""
                            self.add_log(f"{prefix}元素：{'、'.join(elem_names)}", (200, 220, 255))
            self._log_power_evaluation()
            for unit in battle_enemies:
                if getattr(unit, 'is_elite', False):
                    trait_name = getattr(unit, 'elite_trait_name', '')
                    if trait_name:
                        self.add_log(f"精英特性：{trait_name}", (255, 180, 80))
            if boss_unit is not None:
                try:
                    import sounds
                    sounds.play('boss_intro')
                except Exception:
                    pass
            # 重置战斗循环状态
            if self._combat_loop:
                self._combat_loop.reset()

    def _log_power_evaluation(self):
        """战斗开始时根据战力评估结果输出提示，让玩家了解双方战力对比与敌人强度调整。"""
        try:
            from character import get_power_rating, calculate_enemy_combat_power
            rating = get_power_rating(self.player, self.dungeon_floor, party=getattr(self, 'players', None))
            scale = float(rating.get('scale', 1.0) or 1.0)
            enemy_power = sum(calculate_enemy_combat_power(e) for e in self.get_alive_enemies())
            if enemy_power <= 0 and self.current_enemy is not None:
                enemy_power = calculate_enemy_combat_power(self.current_enemy)
            base = (f"【战力评估】我方战力 {rating['power']} / 敌方战力 {enemy_power}"
                    f"（{self.dungeon_floor}层预期 {rating['expected']}，{rating['label']}）")
            if abs(scale - 1.0) < 0.05:
                self.add_log(base, (200, 180, 255))
                return
            direction = '强化' if scale > 1.0 else '削弱'
            self.add_log(f"{base}：敌人属性已{direction} ×{scale:.2f}", (200, 180, 255))
        except Exception:
            pass

    def start_elite_battle(self):
        """开始精英战斗（敌人属性更强，奖励更高）"""
        if not self.battle_active:
            # 传入玩家与连败次数, 与普通战斗一致享受连败保底(apply_fallback_modifier)
            region_id = self._get_active_region_id()
            enemy = get_random_enemy(self.dungeon_floor, self.get_difficulty(),
                                     self.player, getattr(self, 'consecutive_defeats', 0),
                                     party=getattr(self, 'players', None),
                                     region_id=region_id if region_id != 'main' else None)
            # 地区属性修正后再精英化（地区效果不叠加额外精英概率）
            self._apply_region_effects_to_enemy(enemy, allow_elite_roll=False)
            # 精英化：属性大幅提升
            self._upgrade_enemy_to_elite(enemy)
            if region_id != 'main':
                try:
                    from world_map import apply_region_elements_to_enemy
                    apply_region_elements_to_enemy(enemy, region_id)
                except Exception:
                    pass
            self._apply_endgame_enemy_effects(enemy)
            enemy.game_state = self
            battle_enemies = [enemy]
            # 2 层起精英战附带 1 只普通随从，组成 2 人编队
            if self.get_formation_size(self.dungeon_floor) >= 2:
                try:
                    escort = get_random_enemy(
                        self.dungeon_floor, self.get_difficulty(), self.player,
                        getattr(self, 'consecutive_defeats', 0),
                        party=getattr(self, 'players', None),
                        region_id=region_id if region_id != 'main' else None)
                    if escort is not None:
                        escort.max_hp = max(1, int(escort.max_hp * 0.5))
                        escort.hp = escort.max_hp
                        escort.attack = max(1, int(escort.attack * 0.65))
                        escort.defense = max(0, int(escort.defense * 0.8))
                        escort.exp_reward = max(1, int(escort.exp_reward * 0.5))
                        escort.gold_reward = max(0, int(escort.gold_reward * 0.5))
                        self._apply_region_effects_to_enemy(escort, allow_elite_roll=False)
                        self._apply_endgame_enemy_effects(escort)
                        escort.game_state = self
                        battle_enemies.append(escort)
                except Exception:
                    pass
            self.set_battle_enemies(battle_enemies)
            self.battle_active = True
            self._init_coop_turn_order()
            self.player_turn = True
            self.turn_count = 0
            self.in_battle = True
            self.active_menu = 'action'
            self.selected_action = 0
            self.battle_effects = []
            self.reset_battle_stats()
            self.last_battle_was_region = False
            self.heal_target_choices = []
            self.heal_target_index = 0
            self.heal_pending_skill_index = None
            self.enemy_target_choices = []
            self.enemy_target_index = 0
            self.enemy_target_pending_skill_index = None
            self.ui_enemy_target_rects = []
            # 重置连击状态（技能冷却跨战斗保留）
            self.current_combo = 0
            self.combo_timer = 0
            self._player_hit_this_battle = False
            # 重置神品护腿免死被动（每场战斗一次）
            self.player._divine_cheat_death_used = False
            self.player._last_counter_damage = 0
            # 重置局内遗物每场限次状态（免死/自动药水）
            for member in (getattr(self, 'players', None) or {}).values():
                relics.reset_battle_relic_state(member)
            relics.reset_battle_relic_state(self.player)
            # 装备"每战护盾"词条
            self._grant_equipment_battle_shield()
            # 混沌/梦魇/折磨词缀 + 敌方意图
            for unit in battle_enemies:
                self._apply_mode_enemy_affixes(unit)
                if hasattr(unit, 'choose_intent'):
                    unit.choose_intent()
            names = '、'.join(u.name for u in battle_enemies)
            self.add_log(f"遭遇了 {names}！", (255, 100, 100))
            if len(battle_enemies) > 1:
                self.add_log(f"精英编队共 {len(battle_enemies)} 名敌人，按 [Tab] 或点击敌人切换目标！", (255, 180, 120))
            self.add_log(f"等级 {enemy.level} 的精英敌人")
            for unit in battle_enemies:
                if hasattr(unit, 'get_element_names'):
                    elem_names = unit.get_element_names()
                    if elem_names:
                        prefix = f"{unit.name} " if len(battle_enemies) > 1 else ""
                        self.add_log(f"{prefix}元素：{'、'.join(elem_names)}", (200, 220, 255))
            self._log_power_evaluation()
            trait_name = getattr(enemy, 'elite_trait_name', '')
            if trait_name:
                self.add_log(f"精英特性：{trait_name}", (255, 180, 80))
            # 重置战斗循环状态
            if self._combat_loop:
                self._combat_loop.reset()

    def _open_random_event(self, event):
        """打开随机事件选择界面(探索触发与事件房共用)"""
        if not event:
            return
        self.pending_random_event = event
        self.selected_room_index = 0
        self.active_menu = 'random_event'
        try:
            import sounds
            sounds.play('discovery')
        except Exception:
            pass
        self.add_log(f"【随机事件】{event.title}", (255, 200, 100))
        self.add_log(event.desc, (200, 200, 255))

    def trigger_random_event(self):
        """探索途中触发随机事件(占用本层一次探索事件名额)"""
        from random_events import get_random_event
        region_id = self._get_active_region_id()
        event = get_random_event(self.dungeon_floor, region_id=region_id)
        if not event:
            return
        self._open_random_event(event)
        self.event_choices_made += 1

    def open_room_random_event(self):
        """事件房触发随机事件(不占用探索事件名额)"""
        from random_events import get_random_event
        self._open_random_event(get_random_event(self.dungeon_floor,
                                                 region_id=self._get_active_region_id()))

    def resolve_random_event(self, choice_index):
        """处理玩家选择的随机事件选项，随后进入结果确认界面"""
        if not self.pending_random_event:
            return
        event = self.pending_random_event
        if choice_index < 0 or choice_index >= len(event.choices):
            return
        choice = event.choices[choice_index]
        try:
            result_text = choice['effect'](self.player, self)
        except Exception:
            import traceback
            traceback.print_exc()
            result_text = "事件似乎偏离了预期，什么也没有发生。"
        if not result_text:
            result_text = "什么也没有发生。"
        self.pending_random_event = None
        self.event_result_title = event.title
        self.event_result_text = result_text
        self.active_menu = 'random_event_result'
        self.selected_room_index = 0
        self.add_log(result_text, (255, 255, 200))
        # 通知事件系统（成就/日志监听器可消费随机事件结果）
        self.trigger_event(EventType.RANDOM_EVENT, {
            'event_id': getattr(event, 'id', ''),
            'title': event.title,
            'choice_index': choice_index,
            'choice_text': choice.get('text', ''),
            'result': result_text,
            'floor': self.dungeon_floor,
        })

    def close_event_result(self):
        """关闭事件结果确认界面，回到探索；混沌模式楼层事件结束后继续进入本层内容"""
        self.event_result_text = None
        self.event_result_title = None
        if self.active_menu == 'random_event_result':
            self.active_menu = None
        if getattr(self, '_chaos_floor_event_pending', False):
            self._chaos_floor_event_pending = False
            self._continue_floor_entry()

    def queue_story_for_floor(self):
        """到达主线楼层(3/5/10/15)时排入剧情章节（每局仅观看一次）。"""
        try:
            from story import get_chapter_for_floor
            chapter = get_chapter_for_floor(self.dungeon_floor)
            if chapter and chapter['id'] not in (getattr(self, 'story_seen', None) or []):
                self.pending_story_id = chapter['id']
        except Exception:
            pass

    def check_pending_story(self):
        """由主循环调用: 空闲状态下若有待触发剧情则打开剧情界面。"""
        if (getattr(self, 'pending_story_id', None) and self.state == 'game'
                and not self.battle_active and self.active_menu is None
                and not self.game_over):
            from story import get_chapter
            chapter = get_chapter(self.pending_story_id)
            self.pending_story_id = None
            if chapter:
                self.story_chapter = chapter
                self.active_menu = 'story'
                return True
        return False

    def finish_story(self):
        """关闭当前剧情章节并记录已观看。

        联机权威端(专用服/房主)不会打开剧情界面, 只持有待触发的 pending_story_id;
        此时同样按待触发章节记录已观看并清空 pending, 避免快照反复把剧情推回客户端。
        """
        chapter = getattr(self, 'story_chapter', None)
        if not chapter and getattr(self, 'pending_story_id', None):
            try:
                from story import get_chapter
                chapter = get_chapter(self.pending_story_id)
            except Exception:
                chapter = None
        if chapter:
            cid = chapter.get('id')
            seen = getattr(self, 'story_seen', None)
            if not isinstance(seen, list):
                seen = []
                self.story_seen = seen
            if cid and cid not in seen:
                seen.append(cid)
            if cid and getattr(self, 'pending_story_id', None) == cid:
                self.pending_story_id = None
        # 先清理界面状态, 再写日志: 即使日志环节异常也不会把弹窗卡住
        self.story_chapter = None
        if self.active_menu == 'story':
            self.active_menu = None
        if chapter:
            try:
                self.add_log(f"【剧情】{chapter.get('title', '')}", (210, 190, 255))
            except Exception:
                pass

    def _enter_new_floor(self):
        """进入新楼层流程入口: 先排队主线剧情, 混沌模式先触发一次本层随机事件, 关闭结果后再继续"""
        self.queue_story_for_floor()
        if getattr(self, 'game_mode', 'normal') == 'chaos':
            self._chaos_floor_event_pending = True
            self.open_room_random_event()
            return
        self._continue_floor_entry()

    def _continue_floor_entry(self):
        """进入新楼层后的实际内容: BOSS战或房间选择"""
        if self.dungeon_floor % self.boss_floor_interval == 0:
            # BOSS战前整顿
            self.player.heal(self.player.max_hp)
            self.player.restore_mp(self.player.max_mp)
            
            # 仅首次BOSS提供增益
            if not self.first_boss_buff_given:
                boss_shield = 100 + self.dungeon_floor * 25
                self.player.shield += boss_shield
                self.player.add_status('def_up', 40, 3, '备战')
                self.player.add_status('atk_up', 30, 3, '战意')
                self.add_log("BOSS战前整顿：HP/MP已完全恢复！", (100, 255, 150))
                self.add_log(f"首次BOSS增益：获得 {boss_shield} 点护盾、40%防御与30%攻击增益（持续3回合）", (100, 200, 255))
                self.first_boss_buff_given = True
            else:
                self.add_log("BOSS战前整顿：HP/MP已完全恢复！", (100, 255, 150))
            # 生成BOSS并开始战斗；第30层为深渊回廊最终BOSS
            try:
                from endgame import is_abyss_final_floor
                is_abyss_final = is_abyss_final_floor(self.dungeon_floor)
            except Exception:
                is_abyss_final = False
            if (is_abyss_final and self.game_mode != 'endless'
                    and not getattr(self, 'abyss_boss_defeated', False)):
                from endgame import create_abyss_final_boss
                self.current_enemy = create_abyss_final_boss(
                    self.dungeon_floor, self.get_difficulty(), self.player,
                    getattr(self, 'consecutive_defeats', 0),
                    party=getattr(self, 'players', None))
            else:
                self.current_enemy = get_boss_enemy(self.dungeon_floor, self.get_difficulty(),
                                                    self.player, getattr(self, 'consecutive_defeats', 0),
                                                    party=getattr(self, 'players', None))
            self._apply_endgame_enemy_effects(self.current_enemy)
            self.set_battle_enemies([self.current_enemy] if self.current_enemy is not None else [])
            if self.current_enemy:
                self.current_enemy.game_state = self
                try:
                    from story import get_boss_dialogue
                    self.boss_dialogue = get_boss_dialogue(self, self.current_enemy)
                except Exception:
                    self.boss_dialogue = None
                self.battle_active = True
                self._init_coop_turn_order()
                self.in_battle = True
                self.active_menu = 'action'
                self.player_turn = True
                self.turn_count = 0
                self.selected_action = 0
                self.battle_effects = []
                self.current_combo = 0
                self.combo_timer = 0
                self._player_hit_this_battle = False
                # 装备"每战护盾"词条(与首次BOSS备战护盾叠加)
                self._grant_equipment_battle_shield()
                # 混沌/梦魇/折磨词缀（BOSS同样适用）
                self._apply_mode_enemy_affixes(self.current_enemy)
                if hasattr(self.current_enemy, 'choose_intent'):
                    self.current_enemy.choose_intent()
                self.add_log(f"⚠ BOSS出现！{self.current_enemy.name}！⚠", (255, 0, 0))
                self._log_power_evaluation()
                boss_type_name = getattr(self.current_enemy, 'boss_archetype_name', '')
                boss_hint = getattr(self.current_enemy, 'boss_archetype_hint', '')
                if boss_type_name:
                    self.add_log(f"【{boss_type_name}】{boss_hint}", (255, 170, 80))
                self.add_log("准备战斗！", (255, 200, 0))
                # 重置战斗循环状态
                if self._combat_loop:
                    self._combat_loop.reset()
            else:
                self.current_enemy = None
                self.enemies = []
        else:
            # 非BOSS层：弹出房间选择界面（roguelike核心机制）
            from room_system import generate_room_choices
            self.room_choices = generate_room_choices(self.dungeon_floor, count=3, game_state=self)
            self.selected_room_index = 0
            self.active_menu = 'room_select'
            self.add_log("选择你要前往的房间！", (255, 215, 0))
            self.player.heal(15)
            self.player.restore_mp(10)
            self.current_enemy = None
            self.enemies = []

    def select_room(self, room_index):
        """选择房间并执行效果"""
        from room_system import execute_room_effect
        if room_index < 0 or room_index >= len(self.room_choices):
            return
        room = self.room_choices[room_index]
        self.current_room_type = room.room_type
        menu_before = self.active_menu
        messages, trigger_battle, is_elite = execute_room_effect(room.room_type, self.player, self)
        for msg, color in messages:
            self.add_log(msg, color)
        self.room_choices = []
        # 事件房会打开 random_event、锻造室会打开 crafting: 保留房间效果设置的界面,
        # 其余房间回到探索界面
        if not self.pending_random_event and self.active_menu == menu_before:
            self.active_menu = None
        
        if trigger_battle:
            if room.room_type == 'arena':
                # 竞技场：使用特殊标记，后续战斗逻辑可据此调整奖励
                self._in_arena = True
                self._arena_battle_count = getattr(self, '_arena_battle_count', 2)
                self._arena_reward_mult = getattr(self, '_arena_reward_mult', 1.5)
            
            if room.room_type == 'boss_chamber':
                self.start_battle(get_boss_enemy(self.dungeon_floor, self.get_difficulty(), self.player,
                                                 party=getattr(self, 'players', None)))
            elif is_elite:
                self.start_elite_battle()
            else:
                self.start_battle()
    
    def add_floating_text(self, text, x, y, color, big=False, effect=None):
        """添加战斗飘字, x/y 为屏幕比例坐标(0-1), 由 battle_ui 渲染渐隐上浮。

        effect: 可选战斗特效 key（fire/ice/lightning/poison/crit/heal/hit/shadow）。
        同一位置同时多条时自动向上错开, 避免重叠。"""
        if not hasattr(self, 'battle_floating_texts'):
            self.battle_floating_texts = []
        while any(abs(t['x'] - x) < 0.02 and abs(t['y'] - y) < 0.02 for t in self.battle_floating_texts):
            y -= 0.04
        self.battle_floating_texts.append({
            'text': text, 'x': x, 'y': y, 'color': color, 'big': big,
            'start_time': now_ms(),
        })
        if effect:
            try:
                import effects
                effects.spawn_battle_effect(self, effect, x, y + 0.08)
            except Exception:
                pass

    def _loot_recipients(self):
        """当前可获得战利品的队员：优先存活角色，全灭时回退本地玩家。"""
        alive = self.get_alive_players()
        if alive:
            return alive
        return [self.player] if self.player is not None else []

    def _next_loot_recipient(self):
        """轮询选择物品/符文归属者，保证多人掉落分配公平且可复现。"""
        recipients = self._loot_recipients()
        if not recipients:
            return None
        if len(recipients) == 1:
            return recipients[0]
        ordered = [p for p in self.players.values() if p in recipients]
        idx = int(getattr(self, '_loot_rr_index', 0)) % len(ordered)
        self._loot_rr_index = idx + 1
        return ordered[idx]

    def _grant_item_to_party(self, item, prefix):
        """把一件掉落物分配给轮到的队员并写入日志/成就事件。"""
        recipient = self._next_loot_recipient()
        if recipient is None or item is None:
            return None
        from items import ITEM_RARITY, item_text_label, add_item_instance_to_inventory
        if not hasattr(recipient, 'inventory') or recipient.inventory is None:
            recipient.inventory = []
        # 非装备类(材料/消耗品等)同类自动堆叠
        add_item_instance_to_inventory(recipient, item)
        rarity = item.get('rarity', 'common')
        rarity_color = ITEM_RARITY.get(rarity, {}).get('color', (100, 200, 255))
        if len(self.players) > 1:
            self.add_log(f"{prefix}：{item_text_label(item)} → {recipient.name}", rarity_color)
        else:
            self.add_log(f"{prefix}：{item_text_label(item)}", rarity_color)
        self.trigger_event(EventType.ITEM_PICKUP, {
            'name': item.get('name'), 'rarity': rarity,
            'icon': item.get('icon'), 'icon_type': item.get('icon_type'),
            'recipient': getattr(recipient, 'actor_id', 'player'),
        })
        return recipient

    def _try_drop_rune(self, is_boss=False, is_elite=False, bonus_chance=0.0):
        """战斗胜利后的符文掉落结算：普通怪低概率，精英较高，BOSS 高概率。"""
        try:
            from runes import roll_rune_drop, merge_duplicate_runes, get_rune_display_name
            if hasattr(self.player, 'get_talent_stat'):
                bonus_chance += relics.get_relic_mod(self.player, 'rune_rate_pct') / 100.0
            rune = roll_rune_drop(self.dungeon_floor, is_boss=is_boss, is_elite=is_elite,
                                  bonus_chance=bonus_chance)
        except Exception:
            return None
        if not rune:
            return None
        recipient = self._next_loot_recipient() or self.player
        if not hasattr(recipient, 'runes') or recipient.runes is None:
            recipient.runes = []
        recipient.runes.append(rune)
        try:
            from items import ITEM_RARITY
            color = ITEM_RARITY.get(rune.get('rarity', 'common'), {}).get('color', (255, 255, 255))
        except Exception:
            color = (190, 140, 255)
        self.trigger_event(EventType.RUNE_OBTAINED, {
            'rune_type': rune.get('rune_type'), 'rarity': rune.get('rarity', 'common'),
            'recipient': getattr(recipient, 'actor_id', 'player'),
        })
        display_name = get_rune_display_name(rune)
        suffix = f" → {recipient.name}" if len(self.players) > 1 else ""
        if is_boss:
            self.add_log(f"★ BOSS掉落符文：{display_name}{suffix}", color)
        elif is_elite:
            self.add_log(f"★ 精英掉落符文：{display_name}{suffix}", color)
        else:
            self.add_log(f"获得符文：{display_name}{suffix}", color)
        # 3 枚同名同品阶自动合成更高品阶
        try:
            for line in merge_duplicate_runes(recipient):
                self.add_log(f"[符文合成] {line}", (190, 140, 255))
        except Exception:
            pass
        return rune

    def _try_drop_relic(self, recipients, chance=1.0, source=''):
        """精英/BOSS 掉落局内遗物；遗物栏已满时自动转化为金币。"""
        if not recipients:
            return
        for member in recipients:
            if member is None:
                continue
            # grant_random_relic 内部已写日志，这里不再重复
            relics.grant_random_relic(member, game_state=self, chance=chance, source=source)

    def _grant_region_kill_rewards(self, region_id, region, recipients, is_elite=False):
        """地区普通/精英击杀：增加地区声望，概率掉落地区材料。"""
        try:
            from world_map import (ensure_region_progress, add_region_reputation,
                                   get_region_blessing_level, get_region_blessing_bonus,
                                   format_region_blessing_bonus)
            rep_gain = 5 if is_elite else 2
            for member in recipients:
                ensure_region_progress(member)
                before_level = get_region_blessing_level(member, region_id)
                add_region_reputation(member, region_id, rep_gain)
                after_level = get_region_blessing_level(member, region_id)
                if after_level > before_level:
                    bonus = get_region_blessing_bonus(member, region_id)
                    self.add_log(
                        f"✦ 【{region.get('name', '地区')}】地区赐福提升至 Lv.{after_level}："
                        f"{format_region_blessing_bonus(bonus)}（永久增强战力）", (255, 215, 100))
            material_id = region.get('material_id')
            if material_id:
                chance = 0.75 if is_elite else 0.35
                if random.random() < chance:
                    from items import create_item_instance
                    qty = 2 if is_elite else 1
                    self._grant_item_to_party(
                        create_item_instance(material_id, quantity=qty),
                        "精英地区材料" if is_elite else "地区材料")
        except Exception:
            import traceback
            traceback.print_exc()

    def _grant_region_boss_rewards(self, region_id, region, recipients):
        """地区首领专属奖励：地区套装装备、主题符文、地区材料与声望。"""
        try:
            from world_map import (ensure_region_progress, add_region_reputation,
                                   apply_region_blessings, get_region_blessing_level,
                                   get_region_blessing_bonus, format_region_blessing_bonus)
            from items import generate_region_equipment, create_item_instance, item_text_label
            from runes import create_rune_instance, get_rune_display_name, merge_duplicate_runes
            self.region_boss_pending = False
            first_conquest = []
            for member in recipients:
                ensure_region_progress(member)
                prev_defeated = int(member.region_boss_defeated.get(region_id, 0) or 0)
                member.region_boss_defeated[region_id] = prev_defeated + 1
                add_region_reputation(member, region_id, 20)
                if prev_defeated == 0:
                    first_conquest.append(member)
            rname = region.get('name', '地区')
            self.add_log(f"★ 击败地区首领！{rname}声望 +20", (255, 215, 100))
            # 首次征服该地区: 地区赐福额外 +1 层(永久增强战力)
            for member in first_conquest:
                apply_region_blessings(member)
                level = get_region_blessing_level(member, region_id)
                bonus = get_region_blessing_bonus(member, region_id)
                self.add_log(
                    f"★ 首次征服【{rname}】！地区赐福提升至 Lv.{level}："
                    f"{format_region_blessing_bonus(bonus)}（永久增强战力）", (255, 215, 100))
            # 每名队员获得一件地区专属史诗套装部件
            for member in recipients:
                eq = generate_region_equipment(
                    self.dungeon_floor, region_id=region_id, rarity='epic',
                    player_class=getattr(member, 'char_class', None))
                if not eq:
                    continue
                if not hasattr(member, 'inventory') or member.inventory is None:
                    member.inventory = []
                member.inventory.append(eq)
                self.trigger_event(EventType.ITEM_PICKUP, {
                    'name': eq.get('name'), 'rarity': eq.get('rarity', 'epic'),
                    'icon': eq.get('icon'), 'icon_type': eq.get('icon_type'),
                    'recipient': getattr(member, 'actor_id', 'player'),
                })
                suffix = f" → {member.name}" if len(self.players) > 1 else ""
                self.add_log(f"★ 地区首领掉落：{item_text_label(eq)}{suffix}", (255, 215, 100))
            material_id = region.get('material_id')
            if material_id:
                self._grant_item_to_party(
                    create_item_instance(material_id, quantity=3), "★ 地区首领材料")
            rune_type = region.get('rune_type')
            if rune_type:
                rune = create_rune_instance(rune_type, floor=self.dungeon_floor, rarity='epic')
                recipient = self._next_loot_recipient() or self.player
                if not hasattr(recipient, 'runes') or recipient.runes is None:
                    recipient.runes = []
                recipient.runes.append(rune)
                try:
                    for line in merge_duplicate_runes(recipient):
                        self.add_log(f"[符文合成] {line}", (190, 140, 255))
                except Exception:
                    pass
                self.trigger_event(EventType.RUNE_OBTAINED, {
                    'rune_type': rune.get('rune_type'), 'rarity': rune.get('rarity', 'common'),
                    'recipient': getattr(recipient, 'actor_id', 'player'),
                })
                suffix = f" → {recipient.name}" if len(self.players) > 1 else ""
                self.add_log(f"★ 地区首领符文：{get_rune_display_name(rune)}{suffix}", (190, 140, 255))
        except Exception:
            import traceback
            traceback.print_exc()

    def end_battle(self, victory=True):
        """结束战斗"""
        self.battle_active = False
        self.in_battle = False
        self.active_menu = None
        self.battle_floating_texts = []  # 战斗结束清空飘字
        self.battle_effects = []  # 战斗结束清空特效动画

        # 记录最高连击(无论胜负都更新, 否则失败场次的连击不会计入成就)
        if self.current_combo > self.max_combo_reached:
            self.max_combo_reached = self.current_combo

        # 封存本场战斗统计并输出摘要(总伤害/承伤/治疗/最高连击)
        stats = self.finalize_battle_stats()
        if any(stats.get(k, 0) for k in ('damage_dealt', 'damage_taken', 'healing_done', 'max_combo')):
            self.add_log(
                f"【战斗统计】造成伤害 {stats.get('damage_dealt', 0)} · 承受伤害 {stats.get('damage_taken', 0)}"
                f" · 治疗 {stats.get('healing_done', 0)} · 最高连击 {stats.get('max_combo', 0)}",
                (150, 220, 255))
        
        if victory:
            try:
                import sounds
                sounds.play('victory')
            except Exception:
                pass
            # 战斗胜利后扶起倒下的队友（恢复 30% 生命），避免阵亡角色无法继续后续冒险
            for member in self.revive_fallen_allies(0.3):
                self.add_log(
                    f"✦ {getattr(member, 'name', '队友')} 被队友扶起，恢复 {member.hp} HP，可以继续冒险！",
                    (120, 255, 150))
            enemy = self.current_enemy
            battle_enemies = [e for e in self.get_enemies() if e is not None]
            if enemy is None and battle_enemies:
                enemy = battle_enemies[0]
            boss_enemy = next((e for e in battle_enemies
                               if getattr(e, 'is_boss', False) or getattr(e, 'is_region_boss', False)), None)
            elite_enemy = next((e for e in battle_enemies
                                if getattr(e, 'is_elite', False) or str(getattr(e, 'name', '')).startswith('精英·')), None)
            ending_enemy = boss_enemy or enemy
            battle_floor = self.dungeon_floor  # 记录战斗所在层(层数推进前)
            diff_mod = self.get_difficulty_mod()
            
            # 连击奖励系数
            combo_mult = self._combo_finisher_mult if hasattr(self, '_combo_finisher_mult') and self._combo_finisher_mult > 1.0 else 1.0
            
            # 连续胜利
            self.consecutive_victories += 1
            
            # 地区效果(刷怪地区提供独立经验/金币/掉落加成)
            region_id = self._get_active_region_id()
            in_region = region_id != 'main'
            region = self._get_active_region() if in_region else {}
            self.last_battle_was_region = bool(in_region)

            # 难度加成：经验 × player_exp 系数；金币 × player_gold 系数（再乘天赋加成）
            # 多敌人编队: 汇总本场全部敌人的基础奖励
            if battle_enemies:
                base_exp_reward = sum(int(getattr(e, 'exp_reward', 0) or 0) for e in battle_enemies)
                base_gold_reward = sum(int(getattr(e, 'gold_reward', 0) or 0) for e in battle_enemies)
            else:
                base_exp_reward = int(getattr(enemy, 'exp_reward', 0) or 0)
                base_gold_reward = int(getattr(enemy, 'gold_reward', 0) or 0)
            actual_exp = int(base_exp_reward * diff_mod.get('player_exp', 1.0) * combo_mult)
            gold_bonus_mult = 1.0 + self.player.get_talent_stat('gold_bonus', 0) / 100.0 if hasattr(self.player, 'get_talent_stat') else 1.0
            actual_gold = int(base_gold_reward * gold_bonus_mult * diff_mod.get('player_gold', 1.0) * combo_mult)
            # 每周挑战词缀奖励倍率
            try:
                from endgame import get_weekly_reward_mults
                weekly_exp_mult, weekly_gold_mult = get_weekly_reward_mults(self)
                if weekly_exp_mult != 1.0:
                    actual_exp = int(actual_exp * weekly_exp_mult)
                if weekly_gold_mult != 1.0:
                    actual_gold = int(actual_gold * weekly_gold_mult)
            except Exception:
                pass
            if in_region:
                actual_exp = int(actual_exp * float(region.get('exp_mult', 1.0) or 1.0))
                actual_gold = int(actual_gold * float(region.get('gold_mult', 1.0) or 1.0))
            # 局内遗物：金币获取修正
            if hasattr(self.player, 'get_talent_stat'):
                gold_mod = relics.get_relic_mod(self.player, 'gold_gain_pct')
                if gold_mod:
                    actual_gold = max(1, int(actual_gold * max(0.1, 1.0 + gold_mod / 100.0)))
            
            # 连续胜利额外奖励
            streak_bonus_gold = 0
            if self.consecutive_victories >= 3:
                streak_bonus_gold = int(actual_gold * 0.1 * min(5, self.consecutive_victories - 2))
                actual_gold += streak_bonus_gold
            
            # 无伤奖励
            no_hit_bonus_gold = 0
            no_hit_bonus_exp = 0
            if hasattr(self, '_player_hit_this_battle') and not self._player_hit_this_battle:
                self.no_hit_streak += 1
                self.best_no_hit_streak = max(self.best_no_hit_streak, self.no_hit_streak)
                no_hit_bonus_gold = int(actual_gold * 0.15 * min(5, self.no_hit_streak))
                actual_gold += no_hit_bonus_gold
                no_hit_bonus_exp = int(actual_exp * 0.10 * min(5, self.no_hit_streak))
                actual_exp += no_hit_bonus_exp
            else:
                self.no_hit_streak = 0
            
            # 无伤经验计入总量后一次性发放，避免只写日志不加经验
            recipients = self._loot_recipients()
            for member in recipients:
                member.gain_exp(actual_exp)
                member.gold += actual_gold
            self.total_kills += 1
            self.total_gold += actual_gold
            is_boss = boss_enemy is not None or bool(hasattr(enemy, 'is_boss') and enemy.is_boss)
            primary_name = getattr(ending_enemy, 'name', None) if is_boss else getattr(enemy, 'name', None)
            self.record_village_quest_kill(
                enemy_name=primary_name,
                region_id=(region_id if in_region else 'main'),
                is_boss=is_boss,
            )
            if is_boss:
                self.boss_kills = int(getattr(self, 'boss_kills', 0) or 0) + 1
                if getattr(ending_enemy, 'is_abyss_boss', False):
                    self.abyss_boss_defeated = True
                try:
                    from story import get_boss_defeat_world_change
                    world_line = get_boss_defeat_world_change(self, battle_floor, ending_enemy)
                    if world_line:
                        self.add_log(f"【世界变化】{world_line}", (255, 220, 150))
                except Exception:
                    pass
            if not is_boss:
                if in_region:
                    self.region_kills += 1
                    self.trigger_event(EventType.REGION_KILL, {
                        'region': region_id, 'kills': self.region_kills,
                    })
                else:
                    self.enemies_defeated_floor += 1
            
            # 构建奖励消息
            reward_parts = [f"{actual_exp} 经验", f"{actual_gold} 金币"]
            if in_region:
                reward_parts.append(f"{region.get('name', '地区')}加成")
            if combo_mult > 1.0:
                reward_parts.append(f"连击加成 x{combo_mult:.1f}")
            if streak_bonus_gold > 0:
                reward_parts.append(f"连胜奖励 +{streak_bonus_gold}")
            if no_hit_bonus_gold > 0 or no_hit_bonus_exp > 0:
                reward_parts.append(f"无伤 x{self.no_hit_streak} +{no_hit_bonus_gold}金 +{no_hit_bonus_exp}经验")
            
            # 竞技场额外奖励
            if hasattr(self, '_in_arena') and self._in_arena:
                arena_mult = getattr(self, '_arena_reward_mult', 1.5)
                arena_bonus_exp = int(actual_exp * (arena_mult - 1))
                arena_bonus_gold = int(actual_gold * (arena_mult - 1))
                actual_exp += arena_bonus_exp
                actual_gold += arena_bonus_gold
                for member in recipients:
                    member.gain_exp(arena_bonus_exp)
                    member.gold += arena_bonus_gold
                self.total_gold += arena_bonus_gold
                reward_parts.append(f"竞技场 x{arena_mult:.1f}")
                self.add_log(f"★ 竞技场奖励：额外 {arena_bonus_exp} 经验和 {arena_bonus_gold} 金币！", (255, 150, 50))
                
                # 检查竞技场是否完成
                self._arena_battle_count = getattr(self, '_arena_battle_count', 2) - 1
                if self._arena_battle_count <= 0:
                    self._in_arena = False
                    self.add_log("★ 竞技场挑战完成！", (255, 215, 0))
                else:
                    self.add_log(f"竞技场还有 {self._arena_battle_count} 场战斗！", (255, 180, 50))
            
            party_prefix = f"全队{len(recipients)}人各" if len(recipients) > 1 else ""
            self.add_log(f"胜利！{party_prefix}获得 {'、'.join(reward_parts)}", (100, 255, 100))
            
            if self.get_difficulty() != 'normal':
                from endgame import DIFFICULTY_LABELS
                diff_label = DIFFICULTY_LABELS.get(self.get_difficulty(), self.get_difficulty())
                self.add_log(f"（{diff_label}难度奖励加成）", (255, 215, 0))
            
            if self.consecutive_victories >= 3:
                self.add_log(f"★ {self.consecutive_victories} 连胜！士气高涨！", (255, 180, 50))
            
            self.trigger_event(EventType.EXP_GAINED, {'amount': actual_exp, 'source': 'enemy'})
            self.trigger_event(EventType.GOLD_GAINED, {'amount': actual_gold, 'source': 'enemy'})
            defeated_names = '、'.join(getattr(e, 'name', '') for e in battle_enemies) if battle_enemies else enemy.name
            self.trigger_event(EventType.BATTLE_VICTORY, {
                'enemy_name': defeated_names,
                'enemy_names': [getattr(e, 'name', '') for e in battle_enemies],
                'is_boss': is_boss,
                'floor': self.dungeon_floor, 'combo': self.current_combo,
                'no_hit_streak': self.no_hit_streak,
            })
            if is_boss:
                self.trigger_event(EventType.BOSS_DEFEATED, {
                    'enemy_name': getattr(ending_enemy, 'name', defeated_names),
                    'floor': self.dungeon_floor,
                })
            
            from items import drop_random_item, ITEM_RARITY, generate_boss_drop, item_text_label
            player_class = getattr(self.player, 'char_class', None)
            
            if is_boss:
                boss_bonus_gold = int(50 * self.dungeon_floor * diff_mod.get('player_gold', 1.0))
                # 连击加成应用于BOSS奖励
                if combo_mult > 1.0:
                    boss_bonus_gold = int(boss_bonus_gold * combo_mult)
                for member in recipients:
                    member.gold += boss_bonus_gold
                self.total_gold += boss_bonus_gold
                self.add_log(f"★ BOSS奖励：额外获得 {boss_bonus_gold} 金币！", (255, 215, 0))
                self.trigger_event(EventType.GOLD_GAINED, {'amount': boss_bonus_gold, 'source': 'boss_bonus'})
                
                for member in recipients:
                    member.heal(member.max_hp)
                    member.restore_mp(member.max_mp)
                self.add_log("★ 全队完全恢复了HP和MP！" if len(recipients) > 1 else "★ 完全恢复了HP和MP！", (100, 255, 150))

                # BOSS天赋点奖励
                tp_reward = 1 + (self.dungeon_floor // 15)  # 15层后BOSS奖励2点
                for member in recipients:
                    member.talent_points += tp_reward
                self.add_log(f"◆ BOSS奖励：获得 {tp_reward} 天赋点！", (150, 200, 255))
                
                # 连胜奖励额外物品
                if self.consecutive_victories >= 5:
                    from items import drop_random_item
                    bonus_item = drop_random_item(self.dungeon_floor + 2, player_class=player_class)
                    if bonus_item:
                        self._grant_item_to_party(bonus_item, "★ 连胜奖励")
                
                # BOSS专属掉落
                boss_drops = generate_boss_drop(self.dungeon_floor, player_class=player_class)
                for dropped_item in boss_drops:
                    self._grant_item_to_party(dropped_item, "★ BOSS掉落")
                # BOSS 高概率掉落符文
                self._try_drop_rune(is_boss=True, bonus_chance=region.get('rune_drop_bonus', 0.0) if in_region else 0.0)
                # 地区首领专属奖励：地区套装装备、地区符文、地区材料与声望
                if getattr(ending_enemy, 'is_region_boss', False) and in_region:
                    self._grant_region_boss_rewards(region_id, region, recipients)
                # BOSS 必定掉落一件局内遗物/深渊契约
                self._try_drop_relic(recipients, chance=1.0, source='BOSS')
            else:
                is_elite_enemy = elite_enemy is not None
                drop_mult = region.get('drop_mult', 1.0) if in_region else 1.0
                if hasattr(self.player, 'get_talent_stat'):
                    drop_mod = relics.get_relic_mod(self.player, 'drop_rate_pct')
                    if drop_mod:
                        drop_mult *= max(0.1, 1.0 + drop_mod / 100.0)
                dropped_item = drop_random_item(
                    self.dungeon_floor, player_class=player_class, is_elite=is_elite_enemy,
                    drop_mult=drop_mult,
                    element_bias=region.get('element_bias') if in_region else None,
                    rarity_bonus=region.get('rarity_bonus', 0.0) if in_region else 0.0,
                )
                if dropped_item:
                    drop_prefix = "精英掉落" if is_elite_enemy else "获得物品"
                    self._grant_item_to_party(dropped_item, drop_prefix)
                # 普通怪/精英低概率掉落符文（地区可提供额外掉率）
                self._try_drop_rune(is_elite=is_elite_enemy,
                                    bonus_chance=region.get('rune_drop_bonus', 0.0) if in_region else 0.0)
                # 精英概率掉落局内遗物/深渊契约
                if is_elite_enemy:
                    self._try_drop_relic(recipients, chance=0.25, source='精英')
                # 地区击杀奖励声望与地区材料
                if in_region:
                    self._grant_region_kill_rewards(region_id, region, recipients, is_elite_enemy)

            # 地区刷怪额外奖励：击杀积累符文经验
            if in_region:
                base_re = int(region.get('rune_exp_per_kill', 0) or 0)
                if base_re > 0:
                    bonus_re = max(1, int(base_re * (1 + self.dungeon_floor * 0.05)))
                    for member in recipients:
                        member.rune_exp = int(getattr(member, 'rune_exp', 0) or 0) + bonus_re
                    self.add_log(f"【{region.get('name', '地区')}】击杀奖励：符文经验 +{bonus_re}", (190, 140, 255))
                # 地区击杀里程碑：每5击杀发放金币+符文经验，每10击杀额外必掉符文
                if not is_boss:
                    try:
                        from world_map import grant_region_milestone
                        milestone = grant_region_milestone(self, region_id)
                        if milestone and milestone.get('rune_drop'):
                            self._try_drop_rune(bonus_chance=1.0)
                    except Exception:
                        pass
            
            # BOSS密室：额外发放一份本场经验与金币（含BOSS金币奖励），实现双倍奖励
            if getattr(self, '_boss_chamber_active', False):
                chamber_bonus_exp = actual_exp
                chamber_bonus_gold = actual_gold + (boss_bonus_gold if is_boss else 0)
                for member in recipients:
                    member.gain_exp(chamber_bonus_exp)
                    member.gold += chamber_bonus_gold
                self.total_gold += chamber_bonus_gold
                self.add_log(f"★ BOSS密室双倍奖励：额外 {chamber_bonus_exp} 经验、{chamber_bonus_gold} 金币！", (255, 180, 60))
                self.trigger_event(EventType.EXP_GAINED, {'amount': chamber_bonus_exp, 'source': 'boss_chamber'})
                self.trigger_event(EventType.GOLD_GAINED, {'amount': chamber_bonus_gold, 'source': 'boss_chamber'})
                self._boss_chamber_active = False
            
            # 局内遗物：战斗胜利后回复生命（如【不屈意志】）
            for member in recipients:
                if hasattr(member, 'get_talent_stat') and member.is_alive:
                    heal_pct = relics.get_relic_mod(member, 'post_battle_heal_pct')
                    if heal_pct > 0 and member.hp < member.max_hp:
                        healed = member.heal(max(1, int(member.max_hp * heal_pct / 100.0)))
                        if healed > 0:
                            suffix = f" → {member.name}" if len(recipients) > 1 else ""
                            self.add_log(f"✦ 遗物回复：+{healed} HP{suffix}", (150, 255, 180))

            # 重置连击终结奖励系数（已消费完毕）
            self._combo_finisher_mult = 1.0

            # 星轨占卜祝福：本场战斗已享受加成，胜利后消耗 1 场
            for member in recipients:
                try:
                    if hasattr(member, 'tick_npc_blessing'):
                        blessing_msg = member.tick_npc_blessing()
                        if blessing_msg:
                            self.add_log(f"【星辉】{blessing_msg}", (200, 170, 255))
                except Exception:
                    pass
                try:
                    if hasattr(member, 'tick_service_buffs'):
                        for buff_msg in member.tick_service_buffs():
                            self.add_log(f"【村庄增益】{buff_msg}", (255, 210, 150))
                except Exception:
                    pass

            # 拍卖行限时: 每次战斗胜利后推进倒计时, 到期物品下架
            try:
                from auction import tick_auction_items
                tick_auction_items(self)
            except Exception:
                import traceback
                traceback.print_exc()

            # 试炼塔（BOSS Rush）：累计承伤并推进到下一场
            if getattr(self, 'game_mode', 'normal') == 'boss_rush':
                try:
                    self.boss_rush_damage_taken = (
                        int(getattr(self, 'boss_rush_damage_taken', 0) or 0)
                        + int(stats.get('damage_taken', 0) or 0))
                    self.boss_rush_clears = int(getattr(self, 'boss_rush_clears', 0) or 0) + 1
                    self.boss_rush_wave = int(getattr(self, 'boss_rush_wave', 0) or 0) + 1
                    from endgame import BOSS_RUSH_TOTAL
                    if self.boss_rush_wave >= BOSS_RUSH_TOTAL:
                        self._finish_boss_rush()
                    else:
                        self.add_log(
                            f"【试炼塔】已击败 {self.boss_rush_clears}/{BOSS_RUSH_TOTAL} 位守关者，"
                            "下一位即将登场！", (255, 180, 80))
                except Exception:
                    import traceback
                    traceback.print_exc()
            
            # 检查是否完成当前层（地区刷怪不推进主塔层数）
            if not in_region and self.enemies_defeated_floor >= self.enemies_per_floor:
                self.dungeon_floor += 1
                self.enemies_defeated_floor = 0
                self.event_choices_made = 0  # 重置事件计数
                self.refresh_shop()
                self.add_log(f"=== 进入第 {self.dungeon_floor} 层 ===", (255, 215, 0))
                if self.dungeon_floor == 16:
                    self.add_log("★ 已踏入深渊回廊（第16~30层），敌人全面强化，"
                                 "第30层潜伏着最终BOSS【深渊主宰·奈落】！", (255, 120, 200))
                self.trigger_event(EventType.FLOOR_ENTERED, {'floor': self.dungeon_floor})
                # 到达15层解锁世界地图
                try:
                    from world_map import check_map_unlock
                    check_map_unlock(self)
                except Exception:
                    pass
                # 奖励
                bonus_gold = int(20 * self.dungeon_floor * diff_mod.get('player_gold', 1.0))
                for member in recipients:
                    member.gold += bonus_gold
                self.total_gold += bonus_gold
                self.add_log(f"层数奖励：{bonus_gold} 金币", (255, 215, 0))
                self.trigger_event(EventType.GOLD_GAINED, {'amount': bonus_gold, 'source': 'floor_reward'})
                # 进入新楼层流程: 混沌模式先触发随机事件, 随后进入BOSS战或房间选择
                self._enter_new_floor()
            else:
                self.current_enemy = None
                self.enemies = []
            if not self.battle_active:
                self.current_enemy = None
                self.enemies = []

            # 通关结局: 击败第 ENDING_FLOOR 层及以上的BOSS触发(3次转生解锁真结局)
            # 无尽模式与试炼塔不触发结局, 保持挑战连续进行
            try:
                from rebirth import ENDING_FLOOR
                if (is_boss and battle_floor >= ENDING_FLOOR
                        and not getattr(ending_enemy, 'is_abyss_boss', False)
                        and self.game_mode not in ('endless', 'boss_rush')
                        and not getattr(self, '_ending_shown', False)):
                    self._trigger_ending()
            except Exception:
                pass
            # 深渊结局: 击败第30层深渊回廊最终BOSS
            try:
                from endgame import ABYSS_FINAL_FLOOR
                if (is_boss and battle_floor >= ABYSS_FINAL_FLOOR
                        and self.game_mode not in ('endless', 'boss_rush')
                        and not getattr(self, '_abyss_ending_shown', False)):
                    self._trigger_abyss_ending()
            except Exception:
                pass
        else:
            try:
                import sounds
                sounds.play('defeat')
            except Exception:
                pass
            self.add_log("战斗失败...", (255, 50, 50))
            self.last_battle_was_region = False
            self.game_over = True
            self.current_combo = 0
            self.combo_timer = 0
            self.consecutive_victories = 0
            self.no_hit_streak = 0
            self._combo_finisher_mult = 1.0
            self.current_enemy = None
            self.enemies = []
            
            # 记录游戏模式成绩(统一入口, 避免与结局/返回菜单/退出重复记录)
            self.record_mode_result()
    
    def _trigger_ending(self):
        """触发通关结局: 满足 3 次转生 + 隐藏条件(全地区首领/星轨支线) 为真结局，否则普通结局"""
        # 通关结局同样属于一局结束, 记录模式成绩
        self.record_mode_result()
        from rebirth import is_unlocked
        true_ending = False
        if is_unlocked(self, 'unlock_ending'):
            try:
                from story import check_true_ending_conditions
                true_ending, missing = check_true_ending_conditions(self)
                if not true_ending:
                    self.add_log("真结局隐藏条件尚未满足：" + "、".join(missing), (255, 200, 120))
            except Exception:
                true_ending = True
        self._ending_shown = True
        self.ending_type = 'true' if true_ending else 'normal'
        self.state = 'ending'
        self.add_log("★ 真结局 · 轮回的终章" if true_ending else "★ 通关结局 · 黎明之前", (255, 215, 0))
        try:
            from story import record_ending_unlocked
            record_ending_unlocked(self.ending_type)
        except Exception:
            pass
        try:
            self.trigger_event(EventType.ENDING_REACHED, {'ending': self.ending_type, 'floor': self.dungeon_floor})
        except Exception:
            pass

    def _finish_boss_rush(self):
        """试炼塔全部通关：记录成绩并打开结算界面。"""
        self._boss_rush_finished = True
        from game_modes import record_current_run
        record_current_run(self, result='ending')
        try:
            from endgame import (calculate_boss_rush_score,
                                 format_boss_rush_time, get_boss_rush_elapsed)
            elapsed = get_boss_rush_elapsed(self)
            score = calculate_boss_rush_score(
                self.boss_rush_clears, elapsed, self.boss_rush_damage_taken)
            self._boss_rush_score = score
            self._boss_rush_finish_time = elapsed
            self.add_log(
                f"★ 试炼塔全首领制霸！评分 {score} | 用时 {format_boss_rush_time(elapsed)}"
                f" | 总承伤 {self.boss_rush_damage_taken}", (255, 215, 0))
        except Exception:
            pass
        self.state = 'ending'
        self.ending_type = 'boss_rush'

    def _trigger_abyss_ending(self):
        """触发深渊回廊结局：击败第 30 层深渊主宰。"""
        self.record_mode_result()
        self._abyss_ending_shown = True
        self.ending_type = 'abyss'
        self.state = 'ending'
        self.add_log("★ 深渊结局 · 奈落之底", (255, 120, 200))
        try:
            from story import record_ending_unlocked
            record_ending_unlocked('abyss')
        except Exception:
            pass
        try:
            self.trigger_event(EventType.ENDING_REACHED, {'ending': 'abyss', 'floor': self.dungeon_floor})
        except Exception:
            pass

    def close_ending(self):
        """关闭结局界面, 继续当前冒险流程"""
        if self.state == 'ending':
            self.state = 'game'
        self.ending_type = None
        if getattr(self, '_boss_rush_finished', False):
            self.add_log("试炼塔挑战已完成，可返回主菜单再次挑战。", (200, 180, 255))
        else:
            self.add_log("冒险仍在继续……", (200, 180, 255))

    def escape_battle(self):
        """逃离战斗"""
        if self.battle_active:
            if relics.has_relic_flag(self.player, 'no_flee'):
                self.add_log("【黑市契约】无法逃离战斗！", (255, 120, 120))
                return False
            alive_enemies = self.get_alive_enemies()
            target = self.get_target_enemy() or self.current_enemy
            fastest_speed = max([getattr(e, 'speed', 0) for e in alive_enemies] or [getattr(target, 'speed', 0)])
            success_rate = 0.5 + (self.player.speed - fastest_speed) * 0.02
            success_rate = min(0.9, max(0.2, success_rate))
            
            if random.random() < success_rate:
                self.add_log("成功逃离战斗！", (100, 255, 255))
                self.battle_active = False
                self.in_battle = False
                self.active_menu = None
                self.current_enemy = None
                self.enemies = []
                self.last_battle_was_region = False
                self._boss_chamber_active = False
                # 逃跑后清理战斗内临时状态, 避免竞技场奖励/连击计数泄漏到后续战斗
                self._in_arena = False
                self._arena_battle_count = 0
                self._arena_reward_mult = 1.5
                self.current_combo = 0
                self.combo_timer = 0
                self._player_hit_this_battle = False
                for member in self.revive_fallen_allies(0.3):
                    self.add_log(
                        f"✦ {getattr(member, 'name', '队友')} 被扶起，恢复 {member.hp} HP",
                        (120, 255, 150))
                return True
            else:
                self.add_log("逃离失败！", (255, 100, 100))
                return False
        return False
    
    def get_display_inventory(self):
        """返回经过当前筛选和排序的背包列表。

        UI 渲染、鼠标点击处理、键盘操作必须共用此列表，
        否则显示顺序与操作索引错位（如选中剑却用到药水）。
        """
        inventory = self.player.inventory if self.player else []
        items = [
            item for item in inventory
            if self.inventory_filter == 'all' or item.get('type') == self.inventory_filter
        ]
        sort_mode = getattr(self, 'inventory_sort', 'default')
        if sort_mode != 'default':
            rarity_order = {'divine': 0, 'legendary': 1, 'epic': 2, 'rare': 3, 'uncommon': 4, 'common': 5}
            if sort_mode == 'rarity':
                items.sort(key=lambda i: rarity_order.get(i.get('rarity', 'common'), 5))
            elif sort_mode == 'type':
                items.sort(key=lambda i: (i.get('type', ''), i.get('name', '')))
            elif sort_mode == 'price':
                items.sort(key=lambda i: i.get('sell_price', 0), reverse=True)
        return items

    def get_gift_targets(self):
        """联机合作时可赠送的队友列表 [(actor_id, player), ...]（排除自己和已倒下玩家）。"""
        players = getattr(self, 'players', None) or {}
        if len(players) <= 1:
            return []
        local_id = getattr(self, 'local_player_id', None)
        if not local_id and self.player is not None:
            local_id = getattr(self.player, 'actor_id', 'player')
        result = []
        for aid, member in players.items():
            if member is None or aid == local_id:
                continue
            if hasattr(member, 'is_dead') and member.is_dead():
                continue
            result.append((aid, member))
        return result

    def get_bulk_equipment_targets(self):
        """返回当前筛选下可批量出售/分解的普通/精良装备。"""
        return [
            item for item in self.get_display_inventory()
            if isinstance(item, dict) and item.get('type') == 'equipment'
            and item.get('rarity', 'common') in ('common', 'uncommon')
        ]

    def refresh_shop(self):
        from items import generate_shop_inventory
        # 生成全部商品（不按筛选），然后缓存为原始库存
        player_class = self.player.char_class if self.player else None
        self._shop_base_inventory = generate_shop_inventory(self.dungeon_floor, count=24, player_class=player_class)
        # 应用当前筛选
        self._apply_shop_filter()
        self.selected_shop_index = 0
        self.shop_page = 0
        # 同时刷新拍卖行
        self.refresh_auction()
    
    def _apply_shop_filter(self):
        """根据当前筛选条件过滤原始库存"""
        from items import SHOP_CATEGORY_GROUPS
        group = SHOP_CATEGORY_GROUPS.get(self.shop_category_filter, SHOP_CATEGORY_GROUPS['all'])
        filter_cats = group.get('categories')
        if not filter_cats:
            # 全部：直接使用原始库存
            self.shop_inventory = list(self._shop_base_inventory)
        else:
            # 筛选：只保留符合类别的物品
            filter_cats_set = set(filter_cats)
            self.shop_inventory = [
                item for item in self._shop_base_inventory
                if item.get('category') in filter_cats_set
            ]
        self.selected_shop_index = 0
        self.shop_page = 0
    
    def refresh_auction(self):
        """刷新拍卖行物品"""
        try:
            from auction import generate_auction_items
            self.auction_items = generate_auction_items(
                self.dungeon_floor, count=6, player_class=getattr(self.player, 'char_class', None))
        except Exception:
            self.auction_items = []
    
    def buy_auction_item(self, index):
        """购买拍卖行物品"""
        if index < 0 or index >= len(self.auction_items):
            return False, "无效的选择"
        entry = self.auction_items[index]
        price = entry['auction_price']
        if self.player.gold < price:
            return False, "金币不足"
        self.player.gold -= price
        try:
            import sounds
            sounds.play('coin')
        except Exception:
            pass
        item = copy.deepcopy(entry['item'])
        # 附带词条(死灵法师偏好暗影词条)
        try:
            from affixes import apply_affixes_to_item
            from items import CLASS_ELEMENT_PREFERENCE
            apply_affixes_to_item(
                item, preferred_element=CLASS_ELEMENT_PREFERENCE.get(getattr(self.player, 'char_class', None)))
        except Exception:
            pass
        # 拍卖行购入的物品可按回收价卖回(通常为竞拍价的 80%)
        sellback = int(entry.get('sellback_price', 0) or 0)
        if sellback > 0:
            item['sell_price'] = max(item.get('sell_price', 0), sellback)
            item['auction_sellback'] = sellback
        from items import add_item_instance_to_inventory
        add_item_instance_to_inventory(self.player, item)
        self.auction_items.pop(index)
        extra = f"（回收价 {sellback} 金币）" if sellback > 0 else ""
        return True, f"以 {price} 金币拍得 {item.get('name', '物品')}！{extra}"
    
    def execute_black_market_purchase(self, index):
        """执行黑市购买"""
        try:
            from auction import get_black_market_items, execute_black_market_purchase as _exec
            items = get_black_market_items()
            if index < 0 or index >= len(items):
                return False, "无效的选择"
            return _exec(self, items[index])
        except Exception as e:
            return False, f"交易失败: {e}"
    
    def set_shop_filter(self, category_filter):
        """设置商店分类筛选（不重新生成商品）"""
        self.shop_category_filter = category_filter
        # 如果没有原始库存（首次进入商店），则生成一次
        if not self._shop_base_inventory:
            self.refresh_shop()
        else:
            # 否则只是重新过滤
            self._apply_shop_filter()
    
    def get_shop_buy_price(self, item):
        """商店购买价（含遗物【黑市契约】折扣）。"""
        price = int((item or {}).get('buy_price', 0) or 0)
        if hasattr(self.player, 'get_talent_stat'):
            shop_mod = relics.get_relic_mod(self.player, 'shop_buy_pct')
            if shop_mod:
                price = max(1, int(price * max(0.1, 1.0 + shop_mod / 100.0)))
        return price

    def buy_shop_item(self, index):
        if not self.shop_inventory:
            self.refresh_shop()
        if index < 0 or index >= len(self.shop_inventory):
            return False, "商品不存在"
        item = self.shop_inventory[index]
        price = self.get_shop_buy_price(item)
        if self.player.gold < price:
            return False, "金币不足"
        # 创建物品实例: 必须深拷贝, 否则与货架商品共享 stats/affixes 嵌套字典,
        # 强化其中一件会连带改动货架及其他已购同名装备
        bought_item = copy.deepcopy(item)
        bought_item['quantity'] = 1
        bought_item['buy_price'] = price
        self.player.gold -= price
        from items import add_item_instance_to_inventory
        add_item_instance_to_inventory(self.player, bought_item)
        try:
            import sounds
            sounds.play('buy')
        except Exception:
            pass
        self.add_log(f"购买了 {bought_item.get('name', bought_item.get('icon', '?'))}，花费 {price} 金币", (255, 215, 0))
        self.trigger_event(EventType.ITEM_BOUGHT, {
            'item_id': item.get('id'),
            'name': item.get('name'),
            'rarity': item.get('rarity'),
            'price': price,
        })
        # 消费不是"获得金币": 不再以负值触发 GOLD_GAINED, 否则会倒扣"累计金币"类成就进度
        return True, "购买成功"
    
    def get_enemy_info(self):
        """获取敌人信息"""
        if self.current_enemy:
            return {
                'name': self.current_enemy.name,
                'hp': self.current_enemy.hp,
                'max_hp': self.current_enemy.max_hp,
                'attack': self.current_enemy.attack,
                'defense': self.current_enemy.defense,
                'level': self.current_enemy.level,
                'exp_reward': self.current_enemy.exp_reward,
                'gold_reward': self.current_enemy.gold_reward,
                'enemy_count': len(self.get_enemies()),
                'enemies_alive': len(self.get_alive_enemies()),
            }
        return None

    # ===== 存档/读档 =====

    def save_to_slot(self, slot_index):
        """保存到指定槽位。返回 (ok, message)"""
        if not self.player:
            return False, '游戏尚未开始，无法存档'
        if self.state not in ('game', 'pause_menu'):
            return False, '当前状态无法存档'
        try:
            import save_manager
            save_manager.save_game(self, slot_index)
            return True, '存档成功'
        except Exception as e:
            return False, f'存档失败: {e}'

    def load_from_slot(self, slot_index):
        """从指定槽位读档。返回 (ok, message)"""
        try:
            import save_manager
            ok, msg = save_manager.load_game(self, slot_index)
            return ok, msg
        except Exception as e:
            return False, f'读档失败: {e}'

    def auto_save(self):
        """自动存档（当 settings.auto_save=True 时由主循环调用）"""
        if not self.settings.get('auto_save', True):
            return False, ''
        if not self.player or self.state not in ('game', 'pause_menu'):
            return False, ''
        try:
            import save_manager
            save_manager.save_game(self, 'auto')
            return True, '自动存档成功'
        except Exception:
            return False, ''

    def list_save_slots(self):
        """返回 (slots_list, auto_info)"""
        try:
            import save_manager
            return save_manager.list_slots()
        except Exception:
            return [None] * SAVE_SLOT_COUNT, None

    def set_save_notification(self, text, color=(100, 255, 100), duration_ms=2200):
        """屏幕顶部浮层通知（"存档成功"/"读档成功"等）"""
        self.save_notification_text = text
        self.save_notification_color = color
        self.save_notification_timer = duration_ms

    def add_save_notification(self, text, color=(100, 255, 100), duration_ms=2200):
        """ set_save_notification 的别名，与 add_log 风格一致 """
        self.set_save_notification(text, color, duration_ms)

    def tick_save_notification(self, dt_ms):
        if self.save_notification_timer > 0:
            self.save_notification_timer -= dt_ms
            if self.save_notification_timer <= 0:
                self.save_notification_text = ''
