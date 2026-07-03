# game_state.py
from character import Player, get_random_enemy
import random

class GameState:
    """游戏全局状态"""
    def __init__(self):
        self.player = None
        self.current_enemy = None
        self.battle_active = False
        self.player_turn = True
        self.turn_count = 0
        self.in_battle = False
        self.game_over = False
        self.running = True
        
        # 游戏状态
        self.state = 'main_menu'  # main_menu, class_select, game, pause_menu, settings
        self.selected_class = 0
        self.pause_menu_selection = 0  # ESC菜单选项索引
        self.main_menu_selection = 0   # 主菜单选项索引
        self.settings_selection = 0    # 设置选项索引
        
        # 游戏设置（从默认值复制）
        from settings import GAME_SETTINGS
        self.settings = GAME_SETTINGS.copy()
        
        # UI状态
        self.active_menu = None  # action, skills, inventory, escape_confirm
        self.selected_action = 0
        self.log_messages = []
        self.show_save_notification = False
        self.save_notification_time = 0
        self.reset_confirm = False
        self.unsaved_changes_confirm = False
        self.equip_confirm_dialog = None  # 装备卸下确认弹窗，值为槽位名称如 'weapon'
        
        # 背包状态
        self.selected_item_index = -1
        self.show_item_details = False
        self.inventory_filter = 'all'  # all, consumable, equipment, material
        self.inventory_page = 0
        self.items_per_page = 60
        self.shop_inventory = []
        self.selected_shop_index = 0
        self.shop_page = 0
        self.shop_items_per_page = 24
        
        # 战斗统计
        self.total_kills = 0
        self.total_gold = 0
        
        # 新手村状态
        self.in_village = True
        self.dungeon_floor = 1
        self.enemies_defeated_floor = 0
        self.enemies_per_floor = 3  # 每层需要击败的敌人数
    
    def select_class(self, class_index):
        """选择职业开始游戏"""
        from character import CLASSES
        from items import create_item_instance
        class_keys = list(CLASSES.keys())
        if 0 <= class_index < len(class_keys):
            class_key = class_keys[class_index]
            self.player = Player(char_class=class_key)
            self.player.equipment = {}
            
            self.player.inventory.append(create_item_instance('small_health_potion', 3))
            self.player.inventory.append(create_item_instance('small_mp_potion', 2))
            self.player.inventory.append(create_item_instance('iron_sword'))
            
            self.state = 'game'
            self.refresh_shop()
            self.add_log(f"欢迎来到肉鸽RPG！你选择了 {CLASSES[class_key]['name']} 职业")
            self.add_log("按 [空格] 开始战斗")
            self.add_log("你获得了初始物品：小型治疗药水x3、小型魔力药水x2、铁剑")
        
    def add_log(self, message, color=(255, 255, 255)):
        """添加日志"""
        self.log_messages.append((message, color))
        if len(self.log_messages) > 50:
            self.log_messages.pop(0)
    
    def start_battle(self):
        """开始战斗"""
        if not self.battle_active:
            self.current_enemy = get_random_enemy(self.dungeon_floor)
            self.battle_active = True
            self.player_turn = True
            self.turn_count = 0
            self.in_battle = True
            self.active_menu = 'action'
            self.selected_action = 0
            self.add_log(f"遭遇了 {self.current_enemy.name}！", (255, 200, 100))
            self.add_log(f"等级 {self.current_enemy.level} 的敌人")
    
    def end_battle(self, victory=True):
        """结束战斗"""
        self.battle_active = False
        self.in_battle = False
        self.active_menu = None
        
        if victory:
            enemy = self.current_enemy
            self.player.gain_exp(enemy.exp_reward)
            self.player.gold += enemy.gold_reward
            self.total_kills += 1
            self.total_gold += enemy.gold_reward
            self.enemies_defeated_floor += 1
            self.add_log(f"胜利！获得 {enemy.exp_reward} 经验和 {enemy.gold_reward} 金币", (100, 255, 100))
            
            from items import drop_random_item
            dropped_item = drop_random_item(self.dungeon_floor)
            if dropped_item:
                self.player.inventory.append(dropped_item)
                self.add_log(f"获得物品：{dropped_item['icon']} {dropped_item['name']}", (100, 200, 255))
            
            # 检查是否完成当前层
            if self.enemies_defeated_floor >= self.enemies_per_floor:
                self.dungeon_floor += 1
                self.enemies_defeated_floor = 0
                self.refresh_shop()
                self.add_log(f"=== 进入第 {self.dungeon_floor} 层 ===", (255, 215, 0))
                # 奖励
                bonus_gold = 20 * self.dungeon_floor
                self.player.gold += bonus_gold
                self.add_log(f"层数奖励：{bonus_gold} 金币", (255, 215, 0))
                # 恢复少量HP/MP
                self.player.heal(15)
                self.player.restore_mp(10)
                self.add_log("恢复了一些状态", (100, 200, 255))
        else:
            self.add_log("战斗失败...", (255, 50, 50))
            self.game_over = True
        
        self.current_enemy = None
    
    def escape_battle(self):
        """逃离战斗"""
        if self.battle_active:
            success_rate = 0.5 + (self.player.speed - self.current_enemy.speed) * 0.02
            success_rate = min(0.9, max(0.2, success_rate))
            
            if random.random() < success_rate:
                self.add_log("成功逃离战斗！", (100, 255, 255))
                self.battle_active = False
                self.in_battle = False
                self.active_menu = None
                self.current_enemy = None
                return True
            else:
                self.add_log("逃离失败！", (255, 100, 100))
                return False
        return False
    
    def refresh_shop(self):
        from items import generate_shop_inventory
        self.shop_inventory = generate_shop_inventory(self.dungeon_floor)
        self.selected_shop_index = 0
        self.shop_page = 0
    
    def buy_shop_item(self, index):
        if not self.shop_inventory:
            self.refresh_shop()
        if index < 0 or index >= len(self.shop_inventory):
            return False, "商品不存在"
        item = self.shop_inventory[index]
        price = item.get('buy_price', 0)
        if self.player.gold < price:
            return False, "金币不足"
        from items import create_item_instance
        bought_item = create_item_instance(item['id'])
        if not bought_item:
            return False, "商品数据异常"
        bought_item['buy_price'] = price
        self.player.gold -= price
        self.player.inventory.append(bought_item)
        self.add_log(f"购买了 {bought_item['icon']} {bought_item['name']}，花费 {price} 金币", (255, 215, 0))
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
            }
        return None
