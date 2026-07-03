# ui.py
import pygame
import os
from settings import *
from utils import get_font, draw_health_bar, wrap_text
from resources import resource_manager
from character import CLASSES

_image_cache = {}

class UIRenderer:
    """UI渲染器"""
    
    def __init__(self, screen):
        self.screen = screen
        self.width, self.height = screen.get_size()
        
        self.buttons = []
        
        self.main_menu_bg = None
        bg_path = os.path.join(PATHS['BACKGROUNDS'], 'parallax-mountain.png')
        if os.path.exists(bg_path):
            try:
                self.main_menu_bg = pygame.image.load(bg_path).convert_alpha()
            except Exception as e:
                print(f"加载背景图失败: {e}")
        
        self.button_bg = None
        button_path = os.path.join(PATHS['IMAGES'], 'ui', 'button.png')
        if os.path.exists(button_path):
            try:
                self.button_bg = pygame.image.load(button_path).convert_alpha()
            except Exception as e:
                print(f"加载按钮图失败: {e}")
        
        self.gold_icon = None
        gold_path = os.path.join(PATHS['IMAGES'], 'items', 'gold.png')
        if os.path.exists(gold_path):
            try:
                self.gold_icon = pygame.image.load(gold_path).convert_alpha()
            except Exception as e:
                print(f"加载金币图失败: {e}")
        
        self.slot_bg = None
        slot_path = os.path.join(PATHS['IMAGES'], 'items', '00542.BMP')
        if os.path.exists(slot_path):
            try:
                self.slot_bg = pygame.image.load(slot_path)
            except Exception as e:
                print(f"加载格子背景图失败: {e}")
        
        # 装备界面图片缓存（避免每帧重复加载导致内存溢出）
        self.equip_bg = None
        equip_bg_path = os.path.join(PATHS['IMAGES'], 'ui', '00032.BMP')
        if os.path.exists(equip_bg_path):
            try:
                self.equip_bg = pygame.image.load(equip_bg_path).convert_alpha()
            except Exception as e:
                print(f"加载装备界面背景图失败: {e}")
        
        self.equip_slot_bg = None
        equip_slot_path = os.path.join(PATHS['IMAGES'], 'ui', '00542.BMP')
        if os.path.exists(equip_slot_path):
            try:
                self.equip_slot_bg = pygame.image.load(equip_slot_path)
            except Exception as e:
                print(f"加载装备格子背景图失败: {e}")
        
        self.equip_close_btn = None
        equip_close_path = os.path.join(PATHS['IMAGES'], 'ui', '00814.BMP')
        if os.path.exists(equip_close_path):
            try:
                self.equip_close_btn = pygame.image.load(equip_close_path).convert_alpha()
            except Exception as e:
                print(f"加载装备界面关闭按钮图失败: {e}")
        
        self.equip_border = None
        equip_border_path = os.path.join(PATHS['IMAGES'], 'ui', '00483.BMP')
        if os.path.exists(equip_border_path):
            try:
                self.equip_border = pygame.image.load(equip_border_path)
            except Exception as e:
                print(f"加载装备界面边框图失败: {e}")
        
        self.equip_dialog_bg = None
        equip_dialog_path = os.path.join(PATHS['IMAGES'], 'ui', '弹窗.BMP')
        if os.path.exists(equip_dialog_path):
            try:
                self.equip_dialog_bg = pygame.image.load(equip_dialog_path)
            except Exception as e:
                print(f"加载装备弹窗背景图失败: {e}")
        
        self.equip_dialog_btn = None
        equip_dialog_btn_path = os.path.join(PATHS['IMAGES'], 'ui', '02754.BMP')
        if os.path.exists(equip_dialog_btn_path):
            try:
                self.equip_dialog_btn = pygame.image.load(equip_dialog_btn_path)
            except Exception as e:
                print(f"加载装备弹窗按钮图失败: {e}")
        
        self.status_bg_clean = None
        status_bg_path = os.path.join(PATHS['IMAGES'], 'ui', 'status_bg_clean.png')
        if os.path.exists(status_bg_path):
            try:
                self.status_bg_clean = pygame.image.load(status_bg_path).convert_alpha()
            except Exception as e:
                print(f"加载属性面板背景图失败: {e}")
        
        self.attr_bg = None
        attr_bg_path = os.path.join(PATHS['IMAGES'], 'ui', '01613.BMP')
        if os.path.exists(attr_bg_path):
            try:
                self.attr_bg = pygame.image.load(attr_bg_path).convert()
            except Exception as e:
                print(f"加载属性文本框背景图失败: {e}")
        
        self.status_equip_bg = None
        status_equip_bg_path = os.path.join(PATHS['IMAGES'], 'ui', '01732.BMP')
        if os.path.exists(status_equip_bg_path):
            try:
                self.status_equip_bg = pygame.image.load(status_equip_bg_path).convert_alpha()
            except Exception as e:
                print(f"加载装备属性文本框背景图失败: {e}")
        
        self.pause_bg = None
        pause_bg_path = os.path.join(PATHS['IMAGES'], 'ui', '00032.BMP')
        if os.path.exists(pause_bg_path):
            try:
                self.pause_bg = pygame.image.load(pause_bg_path).convert_alpha()
            except Exception as e:
                print(f"加载暂停菜单背景图失败: {e}")
        
        self.pause_slot_bg = None
        pause_slot_path = os.path.join(PATHS['IMAGES'], 'ui', '00542.BMP')
        if os.path.exists(pause_slot_path):
            try:
                self.pause_slot_bg = pygame.image.load(pause_slot_path)
            except Exception as e:
                print(f"加载暂停菜单格子图失败: {e}")
        
        self.inv_filter_bg = None
        inv_filter_path = os.path.join(PATHS['IMAGES'], 'ui', '03181.BMP')
        if os.path.exists(inv_filter_path):
            try:
                self.inv_filter_bg = pygame.image.load(inv_filter_path)
            except Exception as e:
                print(f"加载背包筛选按钮图失败: {e}")
        
        self.inv_slot_bg = None
        inv_slot_path = os.path.join(PATHS['IMAGES'], 'ui', '00542.BMP')
        if os.path.exists(inv_slot_path):
            try:
                self.inv_slot_bg = pygame.image.load(inv_slot_path)
            except Exception as e:
                print(f"加载背包格子图失败: {e}")
        
        self.inv_detail_bg = None
        inv_detail_path = os.path.join(PATHS['IMAGES'], 'ui', '03182.BMP')
        if os.path.exists(inv_detail_path):
            try:
                self.inv_detail_bg = pygame.image.load(inv_detail_path)
            except Exception as e:
                print(f"加载背包详情面板图失败: {e}")
        
        self.inv_btn_left = None
        inv_btn_left_path = os.path.join(PATHS['IMAGES'], 'ui', '03192.BMP')
        if os.path.exists(inv_btn_left_path):
            try:
                self.inv_btn_left = pygame.image.load(inv_btn_left_path).convert_alpha()
            except Exception as e:
                print(f"加载背包左侧按钮图失败: {e}")
        
        self.inv_btn_right = None
        inv_btn_right_path = os.path.join(PATHS['IMAGES'], 'ui', '03193.BMP')
        if os.path.exists(inv_btn_right_path):
            try:
                self.inv_btn_right = pygame.image.load(inv_btn_right_path).convert_alpha()
            except Exception as e:
                print(f"加载背包右侧按钮图失败: {e}")
        
        self.gameover_panel_bg = None
        gameover_panel_path = os.path.join(PATHS['IMAGES'], 'ui', '00235.BMP')
        if os.path.exists(gameover_panel_path):
            try:
                self.gameover_panel_bg = pygame.image.load(gameover_panel_path)
            except Exception as e:
                print(f"加载游戏结束面板图失败: {e}")
        
        self.gameover_btn_bg = None
        gameover_btn_path = os.path.join(PATHS['IMAGES'], 'ui', '03192.BMP')
        if os.path.exists(gameover_btn_path):
            try:
                self.gameover_btn_bg = pygame.image.load(gameover_btn_path)
            except Exception as e:
                print(f"加载游戏结束按钮图失败: {e}")
        
        self.class_btn_bg = None
        class_btn_path = os.path.join(PATHS['IMAGES'], 'ui', '00814.BMP')
        if os.path.exists(class_btn_path):
            try:
                self.class_btn_bg = pygame.image.load(class_btn_path).convert_alpha()
            except Exception as e:
                print(f"加载职业选择按钮图失败: {e}")
        
        self.class_card_bg = None
        class_card_path = os.path.join(PATHS['IMAGES'], 'ui', '00380.BMP')
        if os.path.exists(class_card_path):
            try:
                self.class_card_bg = pygame.image.load(class_card_path).convert_alpha()
            except Exception as e:
                print(f"加载职业卡片背景图失败: {e}")
        
        self.class_attr_bg = None
        class_attr_path = os.path.join(PATHS['IMAGES'], 'ui', '03182.BMP')
        if os.path.exists(class_attr_path):
            try:
                self.class_attr_bg = pygame.image.load(class_attr_path).convert_alpha()
            except Exception as e:
                print(f"加载职业属性背景图失败: {e}")
        
        self.resize(self.width, self.height)
    
    def resize(self, width, height):
        """重新计算布局"""
        self.width = width
        self.height = height
        self.buttons = []
        
        self.top_bar_height = int(self.height * UI_RATIOS['TOP_BAR_HEIGHT'])
        self.battle_top = int(self.height * UI_RATIOS['BATTLE_AREA_TOP'])
        self.battle_bottom = int(self.height * UI_RATIOS['BATTLE_AREA_BOTTOM'])
        self.log_height = int(self.height * UI_RATIOS['LOG_AREA_HEIGHT'])
        self.action_height = int(self.height * UI_RATIOS['ACTION_BAR_HEIGHT'])
        
        self.battle_area_height = self.battle_bottom - self.battle_top
        self.log_top = self.battle_bottom
        self.action_top = self.height - self.action_height
        
        self.overlay = pygame.Surface((self.width, self.height))
        
        if self.main_menu_bg:
            self.main_menu_bg_scaled = pygame.transform.scale(self.main_menu_bg, (self.width, self.height))
    
    def draw_background(self):
        """绘制背景"""
        self.screen.fill(COLORS['BG_COLOR'])
        
        pygame.draw.line(self.screen, COLORS['DARK_GRAY'], 
                        (0, self.top_bar_height), (self.width, self.top_bar_height), 2)
        pygame.draw.line(self.screen, COLORS['DARK_GRAY'], 
                        (0, self.log_top), (self.width, self.log_top), 2)
        pygame.draw.line(self.screen, COLORS['DARK_GRAY'], 
                        (0, self.action_top), (self.width, self.action_top), 2)
    
    def draw_top_bar(self, player, enemy=None, game_state=None):
        """绘制顶部状态栏"""
        y = int(self.height * 0.01)
        font = get_font('MEDIUM')
        small_font = get_font('SMALL')
        
        player_name = f"{player.name} Lv.{player.level}"
        name_surf = font.render(player_name, True, COLORS['WHITE'])
        self.screen.blit(name_surf, (int(self.width * 0.01), y))
        
        hp_y = y + int(self.height * 0.04)
        hp_bar_width = int(self.width * 0.25)
        hp_bar_height = int(self.height * 0.022)
        draw_health_bar(self.screen, int(self.width * 0.01), hp_y, hp_bar_width, hp_bar_height, 
                       player.hp, player.max_hp, COLORS['HP_GREEN'], COLORS['HP_RED'])
        
        mp_y = hp_y + int(self.height * 0.025)
        mp_bar_width = int(self.width * 0.25)
        mp_bar_height = int(self.height * 0.018)
        draw_health_bar(self.screen, int(self.width * 0.01), mp_y, mp_bar_width, mp_bar_height, 
                       player.mp, player.max_mp, COLORS['MP_BLUE'], COLORS['DARK_BLUE'])
        
        exp_y = mp_y + int(self.height * 0.022)
        exp_ratio = player.exp / player.exp_to_next if player.exp_to_next > 0 else 0
        exp_width = int(self.width * 0.25 * min(1, exp_ratio))
        pygame.draw.rect(self.screen, (40, 40, 40), (int(self.width * 0.01), exp_y, int(self.width * 0.25), int(self.height * 0.014)))
        pygame.draw.rect(self.screen, (100, 100, 200), (int(self.width * 0.01), exp_y, exp_width, int(self.height * 0.014)))
        pygame.draw.rect(self.screen, COLORS['DARK_GRAY'], (int(self.width * 0.01), exp_y, int(self.width * 0.25), int(self.height * 0.014)), 1)
        exp_text = small_font.render(f"EXP {player.exp}/{player.exp_to_next}", True, COLORS['WHITE'])
        self.screen.blit(exp_text, (int(self.width * 0.01), exp_y - 2))
        
        gold_x = int(self.width * 0.28)
        gold_y = y + int(self.height * 0.005)
        gold_icon_size = int(self.height * 0.04)
        
        if self.gold_icon:
            gold_icon_scaled = pygame.transform.scale(self.gold_icon, (gold_icon_size, gold_icon_size))
            self.screen.blit(gold_icon_scaled, (gold_x, gold_y))
            gold_text = font.render(str(player.gold), True, COLORS['GOLD'])
            self.screen.blit(gold_text, (gold_x + gold_icon_size + 4, gold_y + 1))
        else:
            gold_text = font.render(f"💰 {player.gold}", True, COLORS['GOLD'])
            self.screen.blit(gold_text, (gold_x, gold_y))
        
        if game_state:
            floor_text = small_font.render(f"第 {game_state.dungeon_floor} 层", True, (200, 200, 200))
            self.screen.blit(floor_text, (int(self.width * 0.28), y + int(self.height * 0.04)))
        
        if enemy and enemy.is_alive:
            enemy_x = self.width - int(self.width * 0.3)
            
            enemy_name = f"⚔ {enemy.name} Lv.{enemy.level}"
            enemy_name_surf = font.render(enemy_name, True, (255, 200, 150))
            self.screen.blit(enemy_name_surf, (enemy_x, y))
            
            enemy_hp_y = y + int(self.height * 0.04)
            enemy_hp_bar_width = int(self.width * 0.28)
            enemy_hp_bar_height = int(self.height * 0.022)
            draw_health_bar(self.screen, enemy_x, enemy_hp_y, enemy_hp_bar_width, enemy_hp_bar_height,
                           enemy.hp, enemy.max_hp, COLORS['HP_RED'], COLORS['HP_RED'])
            
            if enemy.max_mp > 0:
                enemy_mp_y = enemy_hp_y + int(self.height * 0.025)
                enemy_mp_bar_width = int(self.width * 0.28)
                enemy_mp_bar_height = int(self.height * 0.016)
                draw_health_bar(self.screen, enemy_x, enemy_mp_y, enemy_mp_bar_width, enemy_mp_bar_height,
                               enemy.mp, enemy.max_mp, COLORS['MP_BLUE'], COLORS['DARK_BLUE'])
    
    def draw_battle_area(self, player, enemy, game_state, delta_time=0):
        """绘制战斗区域"""
        font = get_font('LARGE')
        small_font = get_font('SMALL')
        
        center_x = self.width // 2
        center_y = (self.battle_top + self.battle_bottom) // 2
        
        player_x = int(self.width * 0.15)
        player_y = center_y
        
        player_image = resource_manager.get_player_frame(delta_time, player.char_class)
        if player_image:
            base_size = int(min(self.width, self.height) * 0.18)
            orig_width, orig_height = player_image.get_size()
            aspect_ratio = orig_width / orig_height
            scaled_width = base_size
            scaled_height = int(base_size / aspect_ratio)
            scaled_image = pygame.transform.scale(player_image, (scaled_width, scaled_height))
            image_rect = scaled_image.get_rect(center=(player_x, player_y))
            self.screen.blit(scaled_image, image_rect)
            image_bottom = image_rect.bottom
        else:
            circle_radius = int(min(self.width, self.height) * 0.06)
            pygame.draw.circle(self.screen, COLORS['BLUE'], (player_x, player_y), circle_radius)
            pygame.draw.circle(self.screen, COLORS['LIGHT_GRAY'], (player_x, player_y), circle_radius, 2)
            image_bottom = player_y + circle_radius
        
        name_surf = small_font.render(f"🧙 {player.name}", True, COLORS['WHITE'])
        name_rect = name_surf.get_rect(center=(player_x, image_bottom + int(self.height * 0.02)))
        self.screen.blit(name_surf, name_rect)
        
        hp_text = small_font.render(f"HP: {player.hp}/{player.max_hp}", True, COLORS['HP_GREEN'])
        hp_rect = hp_text.get_rect(center=(player_x, image_bottom + int(self.height * 0.04)))
        self.screen.blit(hp_text, hp_rect)
        
        if enemy and enemy.is_alive:
            enemy_x = self.width - int(self.width * 0.15)
            enemy_y = center_y
            
            enemy_image = resource_manager.get_enemy_frame(enemy.image_name) if hasattr(enemy, 'image_name') and enemy.image_name else None
            
            if enemy_image:
                base_size = int(min(self.width, self.height) * 0.18)
                orig_width, orig_height = enemy_image.get_size()
                aspect_ratio = orig_width / orig_height
                scaled_width = base_size
                scaled_height = int(base_size / aspect_ratio)
                scaled_image = pygame.transform.scale(enemy_image, (scaled_width, scaled_height))
                image_rect = scaled_image.get_rect(center=(enemy_x, enemy_y))
                self.screen.blit(scaled_image, image_rect)
                enemy_bottom = image_rect.bottom
            else:
                if "魔王" in enemy.name or "龙" in enemy.name:
                    color = (200, 50, 50)
                elif "狼" in enemy.name or "蝙蝠" in enemy.name:
                    color = (150, 150, 150)
                elif "哥布林" in enemy.name:
                    color = (50, 200, 80)
                elif "骷髅" in enemy.name or "亡灵" in enemy.name:
                    color = (200, 200, 200)
                else:
                    color = (100, 200, 100)
                
                circle_radius = int(min(self.width, self.height) * 0.06)
                pygame.draw.circle(self.screen, color, (enemy_x, enemy_y), circle_radius)
                pygame.draw.circle(self.screen, COLORS['LIGHT_GRAY'], (enemy_x, enemy_y), circle_radius, 2)
                enemy_bottom = enemy_y + circle_radius
            
            name_surf = small_font.render(f"👹 {enemy.name}", True, COLORS['WHITE'])
            name_rect = name_surf.get_rect(center=(enemy_x, enemy_bottom + int(self.height * 0.02)))
            self.screen.blit(name_surf, name_rect)
            
            hp_text = small_font.render(f"HP: {enemy.hp}/{enemy.max_hp}", True, COLORS['HP_RED'])
            hp_rect = hp_text.get_rect(center=(enemy_x, enemy_bottom + int(self.height * 0.04)))
            self.screen.blit(hp_text, hp_rect)
        
        if game_state.battle_active:
            turn_text = "⚡ 玩家回合" if game_state.player_turn else "🤖 敌人回合"
            turn_color = COLORS['GREEN'] if game_state.player_turn else COLORS['RED']
            turn_surf = font.render(turn_text, True, turn_color)
            self.screen.blit(turn_surf, (center_x - int(self.width * 0.08), self.battle_top + int(self.height * 0.01)))
        
        if enemy and enemy.is_alive:
            vs_font = get_font('TITLE')
            vs_surf = vs_font.render("⚔ VS ⚔", True, COLORS['GOLD'])
            self.screen.blit(vs_surf, (center_x - int(self.width * 0.06), center_y - int(self.height * 0.02)))
    
    def draw_log_area(self, game_state):
        """绘制日志区域"""
        log_top = self.log_top + 5
        font = get_font('SMALL')
        
        log_bg = pygame.Surface((self.width, self.log_height - 5))
        log_bg.set_alpha(180)
        log_bg.fill((20, 20, 30))
        self.screen.blit(log_bg, (0, self.log_top + 2))
        
        y = log_top + 2
        max_lines = (self.log_height - 10) // 18
        
        messages = game_state.log_messages[-max_lines:] if game_state.log_messages else []
        
        for msg, color in messages:
            if len(msg) > int(self.width / 8):
                msg = msg[:int(self.width / 8) - 3] + "..."
            text_surf = font.render(msg, True, color)
            self.screen.blit(text_surf, (10, y))
            y += 18
    
    def draw_action_bar(self, game_state):
        """绘制操作栏"""
        action_top = self.action_top + 5
        font = get_font('MEDIUM')
        small_font = get_font('SMALL')
        
        bar_bg = pygame.Surface((self.width, self.action_height - 5))
        bar_bg.set_alpha(200)
        bar_bg.fill((30, 30, 50))
        self.screen.blit(bar_bg, (0, self.action_top + 2))
        
        if not game_state.battle_active:
            player = game_state.player
            
            if game_state.active_menu == 'player_status':
                
                self.overlay.set_alpha(200)
                self.overlay.fill((10, 10, 20))
                self.screen.blit(self.overlay, (0, 0))
                
                left_bg = self.status_bg_clean
                attr_bg = self.attr_bg
                equip_bg = self.status_equip_bg
                
                left_width, left_height = (232, 362)
                attr_width, attr_height = (116, 20)
                equip_width, equip_height = (200, 110)
                
                if left_bg:
                    left_width, left_height = left_bg.get_size()
                if attr_bg:
                    attr_width, attr_height = attr_bg.get_size()
                if equip_bg:
                    equip_width, equip_height = equip_bg.get_size()
                
                scale_factor = 1.2
                left_width = int(left_width * scale_factor)
                left_height = int(left_height * scale_factor)
                attr_width = int(attr_width * scale_factor)
                attr_height = int(attr_height * scale_factor)
                equip_width = int(equip_width * scale_factor)
                equip_height = int(equip_height * scale_factor)
                
                right_width = attr_width * 2
                total_width = left_width + right_width
                total_height = left_height + equip_height
                
                panel_x = self.width // 2 - total_width // 2
                panel_y = self.height // 2 - total_height // 2
                
                left_x = panel_x
                left_y = panel_y
                right_x = left_x + left_width
                right_y = panel_y + 40
                equip_x = panel_x
                equip_y = panel_y + left_height
                
                if left_bg:
                    left_scaled = pygame.transform.scale(left_bg, (left_width, left_height))
                    self.screen.blit(left_scaled, (left_x, left_y))
                else:
                    pygame.draw.rect(self.screen, (50, 50, 70), (left_x, left_y, left_width, left_height))
                
                char_image = get_char_image(player)
                if char_image:
                    char_size = int(left_width * 0.65)
                    char_scaled = pygame.transform.scale(char_image, (char_size, char_size))
                    char_x = left_x + (left_width - char_size) // 2 + 8
                    char_y = left_y + int(left_height * 0.18)
                    self.screen.blit(char_scaled, (char_x, char_y))
                
                name_surf = small_font.render(player.name, True, COLORS['GOLD'])
                name_rect = name_surf.get_rect(center=(left_x + left_width // 2 + 8, left_y + left_height - int(left_height * 0.08)))
                self.screen.blit(name_surf, name_rect)
                
                attr_lines = [
                    (f"等级: {player.level}", COLORS['GOLD']),
                    (f"HP: {player.hp}/{player.max_hp}", COLORS['HP_GREEN']),
                    (f"MP: {player.mp}/{player.max_mp}", COLORS['MP_BLUE']),
                    (f"攻击: {player.attack}", COLORS['RED']),
                    (f"防御: {player.defense}", COLORS['GREEN']),
                    (f"速度: {player.speed}", COLORS['BLUE']),
                    (f"经验: {player.exp}/{player.exp_to_next}", COLORS['LIGHT_GRAY']),
                    (f"金币: {player.gold}", COLORS['GOLD']),
                ]
                
                col1_x = right_x
                col2_x = right_x + attr_width
                
                for i, (text, color) in enumerate(attr_lines):
                    row = i // 2
                    col = i % 2
                    y = right_y + row * (attr_height + 4)
                    x = col1_x if col == 0 else col2_x
                    
                    if attr_bg:
                        attr_scaled = pygame.transform.scale(attr_bg, (attr_width, attr_height))
                        self.screen.blit(attr_scaled, (x, y))
                    else:
                        pygame.draw.rect(self.screen, (40, 40, 50), (x, y, attr_width, attr_height))
                    
                    text_surf = small_font.render(text, True, color)
                    text_x = x + 4
                    text_y = y + (attr_height - text_surf.get_height()) // 2
                    self.screen.blit(text_surf, (text_x, text_y))
                
                if equip_bg:
                    equip_scaled = pygame.transform.scale(equip_bg, (total_width, equip_height))
                    self.screen.blit(equip_scaled, (equip_x, equip_y))
                else:
                    pygame.draw.rect(self.screen, (40, 40, 50), (equip_x, equip_y, total_width, equip_height))
                    pygame.draw.rect(self.screen, COLORS['DARK_GRAY'], (equip_x, equip_y, total_width, equip_height), 2)
                
                equip_title_surf = small_font.render("装备属性:", True, COLORS['GOLD'])
                self.screen.blit(equip_title_surf, (equip_x + 20, equip_y + 15))
                
                equip_lines = []
                if hasattr(player, 'equipped_weapon') and player.equipped_weapon:
                    equip_lines.append((f"武器: {player.equipped_weapon['name']}", COLORS['WHITE']))
                    for attr, value in player.equipped_weapon.get('attributes', {}).items():
                        attr_name = get_attribute_name(attr)
                        equip_lines.append((f"  +{attr_name}: {value}", COLORS['GREEN']))
                
                if hasattr(player, 'equipped_armor') and player.equipped_armor:
                    equip_lines.append((f"护甲: {player.equipped_armor['name']}", COLORS['WHITE']))
                    for attr, value in player.equipped_armor.get('attributes', {}).items():
                        attr_name = get_attribute_name(attr)
                        equip_lines.append((f"  +{attr_name}: {value}", COLORS['GREEN']))
                
                if not equip_lines:
                    equip_lines.append(("无装备", COLORS['GRAY']))
                
                equip_y_offset = equip_y + 35
                for text, color in equip_lines:
                    surf = small_font.render(text, True, color)
                    self.screen.blit(surf, (equip_x + 20, equip_y_offset))
                    equip_y_offset += small_font.get_height()
                
                close_btn_img = self.equip_close_btn
                
                btn_width, btn_height = 100, 30
                if close_btn_img:
                    close_btn_img = pygame.transform.scale(close_btn_img, (btn_width, btn_height))
                
                btn_x = self.width // 2 - btn_width // 2
                btn_y = panel_y + total_height + 15
                
                self.buttons.append({
                    'action': 'close_player_status',
                    'rect': pygame.Rect(btn_x, btn_y, btn_width, btn_height),
                })
                
                if close_btn_img:
                    self.screen.blit(close_btn_img, (btn_x, btn_y))
                
                close_surf = small_font.render("关闭", True, COLORS['WHITE'])
                close_rect = close_surf.get_rect(center=(btn_x + btn_width // 2, btn_y + btn_height // 2))
                self.screen.blit(close_surf, close_rect)
                return
        
        if game_state.active_menu == 'equipment':
            self.overlay.set_alpha(200)
            self.overlay.fill((10, 10, 20))
            self.screen.blit(self.overlay, (0, 0))
            
            player = game_state.player
            if player:
                bg_image = self.pause_bg
                slot_bg = self.pause_slot_bg
                
                panel_width = 500
                panel_height = 450
                
                if bg_image:
                    panel_width, panel_height = bg_image.get_size()
                    panel_width = int(panel_width * 1.5)
                    panel_height = int(panel_height * 1.5)
                
                panel_x = self.width // 2 - panel_width // 2
                panel_y = self.height // 2 - panel_height // 2
                
                if bg_image:
                    bg_scaled = pygame.transform.scale(bg_image, (panel_width, panel_height))
                    self.screen.blit(bg_scaled, (panel_x, panel_y))
                else:
                    pygame.draw.rect(self.screen, (50, 50, 70), (panel_x, panel_y, panel_width, panel_height))
                    pygame.draw.rect(self.screen, COLORS['DARK_GRAY'], (panel_x, panel_y, panel_width, panel_height), 2)
                
                slot_size = 60
                icon_size = int(slot_size * 0.8)
                
                player_image_size = 140
                player_x = panel_x + (panel_width - player_image_size) // 2
                player_y = panel_y + 50
                
                char_image = get_char_image(player)
                if char_image:
                    player_scaled = pygame.transform.scale(char_image, (player_image_size, player_image_size))
                    self.screen.blit(player_scaled, (player_x, player_y))
                
                left_col_x = panel_x + 10
                right_col_x = panel_x + panel_width - slot_size - 20
                bottom_row_y = panel_y + panel_height - slot_size - 15
                
                equipment_slots = [
                    {'slot': 'helmet', 'name': '头盔', 'x': left_col_x, 'y': player_y},
                    {'slot': 'armor', 'name': '护甲', 'x': left_col_x, 'y': player_y + slot_size + 8},
                    {'slot': 'legs', 'name': '护腿', 'x': left_col_x, 'y': player_y + (slot_size + 8) * 2},
                    {'slot': 'boots', 'name': '鞋子', 'x': left_col_x, 'y': player_y + (slot_size + 8) * 3},
                    {'slot': 'weapon', 'name': '武器', 'x': panel_x + 30, 'y': bottom_row_y},
                    {'slot': 'necklace', 'name': '项链', 'x': panel_x + panel_width // 2 - slot_size // 2, 'y': bottom_row_y},
                    {'slot': 'ring', 'name': '戒指', 'x': panel_x + panel_width - slot_size - 30, 'y': bottom_row_y},
                ]
                
                for equip in equipment_slots:
                    slot_x = equip['x']
                    slot_y = equip['y']
                    slot_rect = pygame.Rect(slot_x, slot_y, slot_size, slot_size)
                    
                    if slot_bg:
                        slot_scaled = pygame.transform.scale(slot_bg, (slot_size, slot_size))
                        self.screen.blit(slot_scaled, (slot_x, slot_y))
                    else:
                        pygame.draw.rect(self.screen, (40, 40, 60), slot_rect)
                        pygame.draw.rect(self.screen, COLORS['DARK_GRAY'], slot_rect, 2)
                    
                    item = player.equipped_items.get(equip['slot'])
                    if item:
                        if item.get('icon_type') == 'image':
                            icon_image = resource_manager.get_item_image(item.get('icon'), icon_size, icon_size)
                            if icon_image:
                                icon_x = slot_x + (slot_size - icon_size) // 2
                                icon_y = slot_y + (slot_size - icon_size) // 2
                                self.screen.blit(icon_image, (icon_x, icon_y))
                        else:
                            icon_font = get_font('MEDIUM')
                            icon_surf = icon_font.render(item.get('icon', '?'), True, COLORS['WHITE'])
                            icon_x = slot_x + (slot_size - icon_surf.get_width()) // 2
                            icon_y = slot_y + (slot_size - icon_surf.get_height()) // 2
                            self.screen.blit(icon_surf, (icon_x, icon_y))
                    
                    name_font = get_font('SMALL')
                    name_surf = name_font.render(equip['name'], True, COLORS['WHITE'])
                    name_x = slot_x + (slot_size - name_surf.get_width()) // 2
                    name_y = slot_y + slot_size + 3
                    self.screen.blit(name_surf, (name_x, name_y))
                
                close_btn_img = self.equip_close_btn
                
                btn_width, btn_height = 100, 30
                if close_btn_img:
                    close_btn_img = pygame.transform.scale(close_btn_img, (btn_width, btn_height))
                
                btn_x = self.width // 2 - btn_width // 2
                btn_y = panel_y + panel_height + 15
                
                self.buttons.append({
                    'action': 'close_equipment',
                    'rect': pygame.Rect(btn_x, btn_y, btn_width, btn_height),
                })
                
                if close_btn_img:
                    self.screen.blit(close_btn_img, (btn_x, btn_y))
                
                close_surf = small_font.render("关闭", True, COLORS['WHITE'])
                close_rect = close_surf.get_rect(center=(btn_x + btn_width // 2, btn_y + btn_height // 2))
                self.screen.blit(close_surf, close_rect)
                return
        
        if not game_state.battle_active and game_state.active_menu is None:
            btn_texts = [
                ("[H] 商店", (255, 190, 80), 'shop'),
                ("[空格] 探索", COLORS['GREEN'], 'explore'),
                ("[I] 背包", COLORS['GOLD'], 'inventory'),
                ("[E] 装备", (150, 80, 200), 'equipment'),
                ("[S] 状态", COLORS['BLUE'], 'status'),
            ]
            x = int(self.width * 0.02)
            spacing = int(self.width * 0.15)
            btn_height = int(self.height * 0.04)
            for text, color, action in btn_texts:
                surf = font.render(text, True, color)
                btn_y = action_top + int(self.height * 0.01)
                btn_width = surf.get_width() + 10
                
                self.buttons.append({
                    'action': f'explore_{action}',
                    'rect': pygame.Rect(x - 5, btn_y - 2, btn_width, btn_height),
                })
                
                self.screen.blit(surf, (x, btn_y))
                x += spacing
            return
        
        if game_state.active_menu == 'action':
            actions = [
                ("[A] 攻击", COLORS['RED']),
                ("[S] 技能", COLORS['BLUE']),
                ("[D] 防御", COLORS['GREEN']),
                ("[E] 逃跑", COLORS['GRAY']),
                ("[I] 查看敌人", COLORS['GOLD']),
                ("[B] 背包", (200, 180, 100)),
                ("[Q] 状态", (100, 180, 220)),
            ]
            x = int(self.width * 0.015)
            y = action_top + int(self.height * 0.005)
            btn_width = int(self.width * 0.13)
            btn_height = int(self.height * 0.035)
            spacing_x = int(self.width * 0.135)
            spacing_y = int(self.height * 0.04)
            
            for idx, (text, color) in enumerate(actions):
                if idx == game_state.selected_action:
                    pygame.draw.rect(self.screen, (80, 80, 120), (x - 5, y - 2, btn_width, btn_height), 2)
                surf = font.render(text, True, color)
                self.screen.blit(surf, (x, y + 2))
                x += spacing_x
                
                if (idx + 1) % 4 == 0:
                    x = int(self.width * 0.015)
                    y += spacing_y
        
        elif game_state.active_menu == 'skills':
            y = action_top + int(self.height * 0.005)
            x = int(self.width * 0.015)
            spacing_x = int(self.width * 0.2)
            spacing_y = int(self.height * 0.035)
            
            for idx, skill in enumerate(game_state.player.skills):
                cost_text = f"(MP:{skill['cost']})" if skill['cost'] > 0 else "(无消耗)"
                can_use = game_state.player.mp >= skill['cost'] if skill['cost'] > 0 else True
                color = COLORS['GREEN'] if can_use else COLORS['GRAY']
                text = f"[{idx+1}] {skill['name']} {cost_text}"
                surf = small_font.render(text, True, color)
                self.screen.blit(surf, (x, y))
                x += spacing_x
                if (idx + 1) % 2 == 0:
                    x = int(self.width * 0.015)
                    y += spacing_y
            
            back_surf = small_font.render("[ESC/Backspace] 返回", True, COLORS['GRAY'])
            self.screen.blit(back_surf, (self.width - int(self.width * 0.18), action_top + int(self.height * 0.01)))
        
        elif game_state.active_menu == 'escape_confirm':
            font = get_font('LARGE')
            confirm_text = "确认要逃跑吗？"
            surf = font.render(confirm_text, True, COLORS['GOLD'])
            self.screen.blit(surf, (self.width // 2 - int(self.width * 0.12), action_top + int(self.height * 0.01)))
            
            confirm_btn = small_font.render("[Y] 是", True, COLORS['RED'])
            cancel_btn = small_font.render("[N] 否", True, COLORS['GREEN'])
            self.screen.blit(confirm_btn, (self.width // 2 - int(self.width * 0.08), action_top + int(self.height * 0.05)))
            self.screen.blit(cancel_btn, (self.width // 2 + int(self.width * 0.02), action_top + int(self.height * 0.05)))
        
        elif game_state.active_menu == 'enemy_info':
            enemy = game_state.current_enemy
            y = action_top + int(self.height * 0.005)
            x = int(self.width * 0.015)
            
            if enemy:
                info_lines = [
                    f"名称: {enemy.name}",
                    f"等级: {enemy.level}",
                    f"HP: {enemy.hp}/{enemy.max_hp}",
                    f"攻击: {enemy.attack}",
                    f"防御: {enemy.defense}",
                    f"速度: {enemy.speed}",
                    f"经验奖励: {enemy.exp_reward}",
                    f"金币奖励: {enemy.gold_reward}",
                ]
                
                for line in info_lines:
                    surf = small_font.render(line, True, COLORS['WHITE'])
                    self.screen.blit(surf, (x, y))
                    y += int(self.height * 0.025)
            
            back_surf = small_font.render("[ESC] 返回", True, COLORS['GRAY'])
            self.screen.blit(back_surf, (self.width - int(self.width * 0.12), action_top + int(self.height * 0.01)))
        
        elif game_state.active_menu == 'player_status':
            player = game_state.player
            
            self.overlay.set_alpha(200)
            self.overlay.fill((10, 10, 20))
            self.screen.blit(self.overlay, (0, 0))
            
            left_bg = self.status_bg_clean
            attr_bg = self.attr_bg
            equip_bg = self.status_equip_bg
            
            left_width, left_height = (232, 362)
            attr_width, attr_height = (116, 20)
            equip_width, equip_height = (200, 110)
            
            if left_bg:
                left_width, left_height = left_bg.get_size()
            if attr_bg:
                attr_width, attr_height = attr_bg.get_size()
            if equip_bg:
                equip_width, equip_height = equip_bg.get_size()
            
            scale_factor = 1.2
            left_width = int(left_width * scale_factor)
            left_height = int(left_height * scale_factor)
            attr_width = int(attr_width * scale_factor)
            attr_height = int(attr_height * scale_factor)
            equip_width = int(equip_width * scale_factor)
            equip_height = int(equip_height * scale_factor)
            
            right_width = attr_width * 2
            total_width = left_width + right_width
            total_height = left_height + equip_height
            
            panel_x = self.width // 2 - total_width // 2
            panel_y = self.height // 2 - total_height // 2
            
            left_x = panel_x
            left_y = panel_y
            right_x = left_x + left_width
            right_y = panel_y + 40
            equip_x = panel_x
            equip_y = panel_y + left_height
            
            if left_bg:
                left_scaled = pygame.transform.scale(left_bg, (left_width, left_height))
                self.screen.blit(left_scaled, (left_x, left_y))
            else:
                pygame.draw.rect(self.screen, (50, 50, 70), (left_x, left_y, left_width, left_height))
            
            char_image = get_char_image(player)
            if char_image:
                char_size = int(left_width * 0.65)
                char_scaled = pygame.transform.scale(char_image, (char_size, char_size))
                char_x = left_x + (left_width - char_size) // 2 + 8
                char_y = left_y + int(left_height * 0.18)
                self.screen.blit(char_scaled, (char_x, char_y))
            
            name_surf = small_font.render(player.name, True, COLORS['GOLD'])
            name_rect = name_surf.get_rect(center=(left_x + left_width // 2 + 8, left_y + left_height - int(left_height * 0.08)))
            self.screen.blit(name_surf, name_rect)
            
            from items import ITEMS
            
            equip_bonus = {}
            if hasattr(player, 'equipped_items'):
                for slot_name, item in player.equipped_items.items():
                    if item:
                        item_data = ITEMS.get(item['id'])
                        if item_data:
                            for stat_name, stat_value in item_data.get('stats', {}).items():
                                if stat_name in equip_bonus:
                                    equip_bonus[stat_name] += stat_value
                                else:
                                    equip_bonus[stat_name] = stat_value
            
            def format_attr_with_bonus(name, value, bonus_key):
                bonus = equip_bonus.get(bonus_key, 0)
                if bonus > 0:
                    return f"{name}: {value} (+{bonus})"
                return f"{name}: {value}"
            
            attr_lines = [
                (f"等级: {player.level}", COLORS['GOLD']),
                (f"HP: {player.hp}/{player.max_hp}", COLORS['HP_GREEN']),
                (f"MP: {player.mp}/{player.max_mp}", COLORS['MP_BLUE']),
                (format_attr_with_bonus("攻击", player.attack, 'attack'), COLORS['RED']),
                (format_attr_with_bonus("防御", player.defense, 'defense'), COLORS['GREEN']),
                (format_attr_with_bonus("速度", player.speed, 'speed'), COLORS['BLUE']),
                (f"经验: {player.exp}/{player.exp_to_next}", COLORS['LIGHT_GRAY']),
                (f"金币: {player.gold}", COLORS['GOLD']),
            ]
            
            col1_x = right_x
            col2_x = right_x + attr_width
            
            for i, (text, color) in enumerate(attr_lines):
                row = i // 2
                col = i % 2
                y = right_y + row * (attr_height + 4)
                x = col1_x if col == 0 else col2_x
                
                if attr_bg:
                    attr_scaled = pygame.transform.scale(attr_bg, (attr_width, attr_height))
                    self.screen.blit(attr_scaled, (x, y))
                else:
                    pygame.draw.rect(self.screen, (40, 40, 50), (x, y, attr_width, attr_height))
                
                text_surf = small_font.render(text, True, color)
                text_x = x + 4
                text_y = y + (attr_height - text_surf.get_height()) // 2
                self.screen.blit(text_surf, (text_x, text_y))
            
            if equip_bg:
                equip_scaled = pygame.transform.scale(equip_bg, (total_width, equip_height))
                self.screen.blit(equip_scaled, (equip_x, equip_y))
            else:
                pygame.draw.rect(self.screen, (40, 40, 50), (equip_x, equip_y, total_width, equip_height))
                pygame.draw.rect(self.screen, COLORS['DARK_GRAY'], (equip_x, equip_y, total_width, equip_height), 2)
            
            equip_title_surf = small_font.render("装备属性:", True, COLORS['GOLD'])
            self.screen.blit(equip_title_surf, (equip_x + 20, equip_y + 15))
            
            slot_display_names = {
                'helmet': '头盔',
                'armor': '护甲',
                'legs': '护腿',
                'boots': '鞋子',
                'weapon': '武器',
                'necklace': '项链',
                'ring': '戒指',
            }
            
            equip_lines = []
            if hasattr(player, 'equipped_items'):
                for slot_name, item in player.equipped_items.items():
                    if item:
                        display_name = slot_display_names.get(slot_name, slot_name)
                        equip_lines.append((f"{display_name}: {item['name']}", COLORS['WHITE']))
                        item_data = ITEMS.get(item['id'])
                        if item_data:
                            for stat_name, stat_value in item_data.get('stats', {}).items():
                                attr_name = get_attribute_name(stat_name)
                                equip_lines.append((f"  +{attr_name}: {stat_value}", COLORS['GREEN']))
            
            if not equip_lines:
                equip_lines.append(("无装备", COLORS['GRAY']))
            
            equip_y_offset = equip_y + 35
            for text, color in equip_lines:
                surf = small_font.render(text, True, color)
                self.screen.blit(surf, (equip_x + 20, equip_y_offset))
                equip_y_offset += small_font.get_height()
            
            back_surf = small_font.render("[ESC] 返回", True, COLORS['GRAY'])
            back_rect = back_surf.get_rect(center=(self.width // 2, panel_y + total_height + 20))
            self.screen.blit(back_surf, back_rect)
    
    def draw_game_over(self, game_state):
        """绘制游戏结束画面"""
        self.overlay.set_alpha(240)
        self.overlay.fill((10, 10, 20))
        self.screen.blit(self.overlay, (0, 0))
        
        panel_width = int(self.width * 0.35)
        panel_height = int(self.height * 0.45)
        panel_x = self.width // 2 - panel_width // 2
        panel_y = self.height // 2 - panel_height // 2
        
        panel_bg = self.gameover_panel_bg
        
        if panel_bg:
            panel_bg_scaled = pygame.transform.scale(panel_bg, (panel_width, panel_height))
            self.screen.blit(panel_bg_scaled, (panel_x, panel_y))
        else:
            pygame.draw.rect(self.screen, (50, 50, 70), (panel_x, panel_y, panel_width, panel_height))
        
        pygame.draw.rect(self.screen, COLORS['DARK_GRAY'], (panel_x, panel_y, panel_width, panel_height), 2)
        
        title_font = get_font('TITLE')
        title_surf = title_font.render("游戏结束", True, COLORS['RED'])
        title_rect = title_surf.get_rect(center=(self.width // 2, panel_y + int(panel_height * 0.08)))
        self.screen.blit(title_surf, title_rect)
        
        font = get_font('MEDIUM')
        small_font = get_font('SMALL')
        
        stats_y = panel_y + int(panel_height * 0.25)
        stat_items = [
            ('击败敌人', str(game_state.total_kills), COLORS['WHITE']),
            ('获得金币', str(game_state.total_gold), COLORS['GOLD']),
            ('到达层数', str(game_state.dungeon_floor), COLORS['MP_BLUE']),
            ('角色等级', str(game_state.player.level), COLORS['HP_GREEN']),
        ]
        
        for label, value, color in stat_items:
            label_surf = small_font.render(label, True, COLORS['LIGHT_GRAY'])
            value_surf = font.render(value, True, color)
            
            label_x = panel_x + int(panel_width * 0.15)
            value_x = panel_x + panel_width - int(panel_width * 0.15) - value_surf.get_width()
            
            self.screen.blit(label_surf, (label_x, stats_y))
            self.screen.blit(value_surf, (value_x, stats_y))
            
            stats_y += int(panel_height * 0.12)
        
        btn_y = panel_y + panel_height - int(panel_height * 0.16)
        btn_width = int(panel_width * 0.55)
        btn_height = int(self.height * 0.06)
        btn_x = self.width // 2 - btn_width // 2
        
        btn_bg = self.gameover_btn_bg
        
        if btn_bg:
            btn_bg_scaled = pygame.transform.scale(btn_bg, (btn_width, btn_height))
            self.screen.blit(btn_bg_scaled, (btn_x, btn_y))
        else:
            pygame.draw.rect(self.screen, (80, 80, 130), (btn_x, btn_y, btn_width, btn_height))
        
        pygame.draw.rect(self.screen, COLORS['GOLD'], (btn_x, btn_y, btn_width, btn_height), 2)
        
        restart_surf = font.render("[R] 重新开始", True, COLORS['WHITE'])
        restart_rect = restart_surf.get_rect(center=(self.width // 2, btn_y + btn_height // 2))
        self.screen.blit(restart_surf, restart_rect)
    
    def draw_class_select(self, selected_index):
        """绘制职业选择界面"""
        self.screen.fill(COLORS['BG_COLOR'])
        
        title_font = get_font('TITLE')
        font = get_font('MEDIUM')
        small_font = get_font('SMALL')
        
        title_surf = title_font.render("选择你的职业", True, COLORS['GOLD'])
        title_rect = title_surf.get_rect(center=(self.width // 2, int(self.height * 0.07)))
        self.screen.blit(title_surf, title_rect)
        
        btn_bg = self.class_btn_bg
        card_bg = self.class_card_bg
        attr_bg = self.class_attr_bg
        
        left_width = int(self.width * 0.12)
        middle_width = int(self.width * 0.35)
        right_width = int(self.width * 0.45)
        total_height = int(self.height * 0.75)
        
        panel_y = self.height // 2 - total_height // 2
        
        left_x = int(self.width * 0.02)
        middle_x = left_x + left_width + int(self.width * 0.02)
        right_x = middle_x + middle_width + int(self.width * 0.02)
        
        class_keys = list(CLASSES.keys())
        
        btn_height = int(total_height / len(class_keys)) - 10
        btn_spacing = 10
        
        for i, key in enumerate(class_keys):
            class_data = CLASSES[key]
            btn_y = panel_y + i * (btn_height + btn_spacing)
            
            is_selected = (i == selected_index)
            
            self.buttons.append({
                'action': f'class_select_{key}',
                'rect': pygame.Rect(left_x, btn_y, left_width, btn_height),
            })
            
            if btn_bg:
                btn_scaled = pygame.transform.scale(btn_bg, (left_width, btn_height))
                if is_selected:
                    btn_scaled.set_alpha(255)
                else:
                    btn_scaled.set_alpha(180)
                self.screen.blit(btn_scaled, (left_x, btn_y))
            else:
                bg_color = (60, 60, 100) if is_selected else (40, 40, 60)
                pygame.draw.rect(self.screen, bg_color, (left_x, btn_y, left_width, btn_height))
            
            name_surf = font.render(class_data['name'], True, COLORS['GOLD'] if is_selected else COLORS['WHITE'])
            name_rect = name_surf.get_rect(center=(left_x + left_width // 2, btn_y + btn_height // 2))
            self.screen.blit(name_surf, name_rect)
        
        if card_bg:
            card_scaled = pygame.transform.scale(card_bg, (middle_width, total_height))
            self.screen.blit(card_scaled, (middle_x, panel_y))
        else:
            pygame.draw.rect(self.screen, (50, 50, 70), (middle_x, panel_y, middle_width, total_height))
            pygame.draw.rect(self.screen, COLORS['DARK_GRAY'], (middle_x, panel_y, middle_width, total_height), 2)
        
        if selected_index >= 0 and selected_index < len(class_keys):
            selected_key = class_keys[selected_index]
            char_image = get_class_image(selected_key)
            if char_image:
                char_size = int(middle_width * 0.7)
                char_scaled = pygame.transform.scale(char_image, (char_size, char_size))
                char_x = middle_x + (middle_width - char_size) // 2
                char_y = panel_y + (total_height - char_size) // 2
                self.screen.blit(char_scaled, (char_x, char_y))
        
        if attr_bg:
            attr_scaled = pygame.transform.scale(attr_bg, (right_width, total_height))
            self.screen.blit(attr_scaled, (right_x, panel_y))
        else:
            pygame.draw.rect(self.screen, (50, 50, 70), (right_x, panel_y, right_width, total_height))
            pygame.draw.rect(self.screen, COLORS['DARK_GRAY'], (right_x, panel_y, right_width, total_height), 2)
        
        if selected_index >= 0 and selected_index < len(class_keys):
            selected_key = class_keys[selected_index]
            class_data = CLASSES[selected_key]
            
            name_surf = title_font.render(class_data['name'], True, COLORS['GOLD'])
            self.screen.blit(name_surf, (right_x + 20, panel_y + 20))
            
            desc_lines = wrap_text(class_data['description'], small_font, right_width - 40)
            desc_y = panel_y + 70
            for line in desc_lines:
                desc_surf = small_font.render(line, True, COLORS['WHITE'])
                self.screen.blit(desc_surf, (right_x + 20, desc_y))
                desc_y += small_font.get_height() + 4
            
            stats = class_data['stats']
            stats_text = [
                (f"最大生命: {stats['max_hp']}", COLORS['HP_GREEN']),
                (f"最大魔力: {stats['max_mp']}", COLORS['MP_BLUE']),
                (f"攻击力: {stats['attack']}", COLORS['RED']),
                (f"防御力: {stats['defense']}", COLORS['GREEN']),
                (f"速度: {stats['speed']}", COLORS['BLUE']),
            ]
            
            stats_y = desc_y + 20
            for text, color in stats_text:
                stat_surf = small_font.render(text, True, color)
                self.screen.blit(stat_surf, (right_x + 20, stats_y))
                stats_y += small_font.get_height() + 4
        
        hint_surf = font.render("[↑↓] 选择职业  [Enter] 确认", True, COLORS['WHITE'])
        hint_rect = hint_surf.get_rect(center=(self.width // 2, self.height - int(self.height * 0.06)))
        self.screen.blit(hint_surf, hint_rect)
    
    def draw_pause_menu(self, game_state):
        """绘制ESC暂停菜单"""
        self.overlay.set_alpha(180)
        self.overlay.fill((20, 20, 30))
        self.screen.blit(self.overlay, (0, 0))
        
        title_font = get_font('TITLE')
        title_surf = title_font.render("游戏暂停", True, COLORS['GOLD'])
        title_rect = title_surf.get_rect(center=(self.width // 2, int(self.height * 0.14)))
        self.screen.blit(title_surf, title_rect)
        
        font = get_font('LARGE')
        small_font = get_font('MEDIUM')
        
        menu_options = [
            ('继续游戏', 'continue'),
            ('玩家状态', 'status'),
            ('游戏设置', 'settings'),
            ('返回主菜单', 'main_menu'),
            ('退出游戏', 'quit'),
        ]
        
        menu_width = int(self.width * 0.3)
        menu_height = int(self.height * 0.07)
        menu_x = self.width // 2 - menu_width // 2
        start_y = int(self.height * 0.25)
        
        for i, (option_text, option_key) in enumerate(menu_options):
            y = start_y + i * (menu_height + int(self.height * 0.015))
            is_selected = (i == game_state.pause_menu_selection)
            
            option_rect = pygame.Rect(menu_x, y, menu_width, menu_height)
            self.buttons.append({
                'action': f'pause_menu_{option_key}',
                'rect': option_rect,
            })
            
            bg_color = (80, 80, 120) if is_selected else (50, 50, 70)
            border_color = COLORS['GOLD'] if is_selected else (100, 100, 130)
            
            pygame.draw.rect(self.screen, bg_color, (menu_x, y, menu_width, menu_height))
            pygame.draw.rect(self.screen, border_color, (menu_x, y, menu_width, menu_height), 2)
            
            text_surf = font.render(option_text, True, COLORS['WHITE'])
            text_rect = text_surf.get_rect(center=(self.width // 2, y + menu_height // 2))
            self.screen.blit(text_surf, text_rect)
        
        hint_y = start_y + len(menu_options) * (menu_height + int(self.height * 0.015)) + int(self.height * 0.04)
        
        if game_state.player:
            info_text = f"玩家: {game_state.player.name} Lv.{game_state.player.level}"
            info_surf = small_font.render(info_text, True, COLORS['LIGHT_GRAY'])
            info_rect = info_surf.get_rect(center=(self.width // 2, hint_y))
            self.screen.blit(info_surf, info_rect)
            
            hint_y += int(self.height * 0.03)
            hp_text = f"HP: {game_state.player.hp}/{game_state.player.max_hp}"
            mp_text = f"MP: {game_state.player.mp}/{game_state.player.max_mp}"
            gold_text = f"金币: {game_state.player.gold}"
            
            hp_surf = small_font.render(hp_text, True, COLORS['HP_GREEN'])
            mp_surf = small_font.render(mp_text, True, COLORS['MP_BLUE'])
            gold_surf = small_font.render(gold_text, True, COLORS['GOLD'])
            
            self.screen.blit(hp_surf, (self.width // 2 - int(self.width * 0.15), hint_y))
            self.screen.blit(mp_surf, (self.width // 2, hint_y))
            self.screen.blit(gold_surf, (self.width // 2 + int(self.width * 0.1), hint_y))
            
            hint_y += int(self.height * 0.04)
        
        hint_surf = small_font.render("[↑↓] 选择  [Enter] 确认  [ESC] 返回", True, COLORS['WHITE'])
        hint_rect = hint_surf.get_rect(center=(self.width // 2, self.height - int(self.height * 0.11)))
        self.screen.blit(hint_surf, hint_rect)
    
    def draw_main_menu(self, selected_index):
        """绘制游戏主菜单"""
        if self.main_menu_bg and hasattr(self, 'main_menu_bg_scaled'):
            self.screen.blit(self.main_menu_bg_scaled, (0, 0))
        else:
            self.screen.fill(COLORS['BG_COLOR'])
        
        self.overlay.set_alpha(100)
        self.overlay.fill((20, 20, 30))
        self.screen.blit(self.overlay, (0, 0))
        
        pygame.draw.rect(self.screen, COLORS['DARK_GRAY'], (int(self.width * 0.03), int(self.height * 0.04), self.width - int(self.width * 0.06), self.height - int(self.height * 0.08)), 3)
        
        title_font = get_font('TITLE')
        title_surf = title_font.render("肉鸽RPG", True, (223, 200, 119))
        title_rect = title_surf.get_rect(center=(self.width // 2, int(self.height * 0.17)))
        self.screen.blit(title_surf, title_rect)
        
        subtitle_font = get_font('MEDIUM')
        subtitle_surf = subtitle_font.render("Roguelike Adventure", True, COLORS['LIGHT_GRAY'])
        subtitle_rect = subtitle_surf.get_rect(center=(self.width // 2, int(self.height * 0.24)))
        self.screen.blit(subtitle_surf, subtitle_rect)
        
        font = get_font('LARGE')
        
        menu_options = [
            ('开始游戏', 'start'),
            ('游戏设置', 'settings'),
            ('退出游戏', 'quit'),
        ]
        
        menu_width = int(self.width * 0.28)
        menu_height = int(self.height * 0.08)
        menu_x = self.width // 2 - menu_width // 2
        start_y = int(self.height * 0.35)
        
        for i, (option_text, option_key) in enumerate(menu_options):
            y = start_y + i * (menu_height + int(self.height * 0.02))
            is_selected = (i == selected_index)
            
            self.buttons.append({
                'action': f'main_menu_{option_key}',
                'rect': pygame.Rect(menu_x, y, menu_width, menu_height),
            })
            
            if self.button_bg:
                button_scaled = pygame.transform.scale(self.button_bg, (menu_width, menu_height))
                if is_selected:
                    button_scaled.set_alpha(255)
                else:
                    button_scaled.set_alpha(180)
                self.screen.blit(button_scaled, (menu_x, y))
            else:
                bg_color = (70, 70, 110) if is_selected else (40, 40, 60)
                border_color = COLORS['GOLD'] if is_selected else (100, 100, 130)
                pygame.draw.rect(self.screen, bg_color, (menu_x, y, menu_width, menu_height))
                pygame.draw.rect(self.screen, border_color, (menu_x, y, menu_width, menu_height), 2)
            
            text_color = COLORS['GOLD'] if is_selected else COLORS['WHITE']
            text_surf = font.render(option_text, True, text_color)
            text_rect = text_surf.get_rect(center=(self.width // 2, y + menu_height // 2))
            self.screen.blit(text_surf, text_rect)
        
        version_font = get_font('SMALL')
        version_surf = version_font.render("v1.0.0", True, COLORS['LIGHT_GRAY'])
        version_rect = version_surf.get_rect(center=(self.width // 2, self.height - int(self.height * 0.14)))
        self.screen.blit(version_surf, version_rect)
        
        hint_surf = font.render("[↑↓] 选择  [Enter] 确认", True, COLORS['WHITE'])
        hint_rect = hint_surf.get_rect(center=(self.width // 2, self.height - int(self.height * 0.08)))
        self.screen.blit(hint_surf, hint_rect)
    
    def draw_settings(self, game_state):
        """绘制设置界面"""
        self.screen.fill(COLORS['BG_COLOR'])
        
        pygame.draw.rect(self.screen, COLORS['DARK_GRAY'], (int(self.width * 0.03), int(self.height * 0.04), self.width - int(self.width * 0.06), self.height - int(self.height * 0.08)), 3)
        
        title_font = get_font('TITLE')
        title_surf = title_font.render("游戏设置", True, COLORS['GOLD'])
        title_rect = title_surf.get_rect(center=(self.width // 2, int(self.height * 0.1)))
        self.screen.blit(title_surf, title_rect)
        
        font = get_font('MEDIUM')
        small_font = get_font('SMALL')
        
        settings_items = [
            {'name': '音乐音量', 'key': 'music_volume', 'type': 'slider', 'min': 0, 'max': 100},
            {'name': '音效音量', 'key': 'sound_volume', 'type': 'slider', 'min': 0, 'max': 100},
            {'name': '文字速度', 'key': 'text_speed', 'type': 'choice', 'options': ['慢速', '正常', '快速']},
            {'name': '难度', 'key': 'difficulty', 'type': 'choice', 'options': ['简单', '正常', '困难']},
            {'name': '界面大小', 'key': 'screen_size', 'type': 'screen_size'},
            {'name': '显示帧率', 'key': 'show_fps', 'type': 'toggle'},
            {'name': '战斗动画', 'key': 'battle_animation', 'type': 'toggle'},
            {'name': '自动保存', 'key': 'auto_save', 'type': 'toggle'},
            {'name': '显示提示', 'key': 'show_tips', 'type': 'toggle'},
        ]
        
        item_width = int(self.width * 0.4)
        item_height = int(self.height * 0.06)
        item_spacing = int(self.height * 0.02)
        item_x = self.width // 2 - item_width // 2
        start_y = int(self.height * 0.18)
        
        total_items_height = len(settings_items) * (item_height + item_spacing)
        visible_area_top = start_y
        visible_area_bottom = self.height - int(self.height * 0.25)
        
        visible_height = visible_area_bottom - visible_area_top
        content_height = total_items_height
        
        scroll_enabled = content_height > visible_height
        scroll_ratio = visible_height / content_height if content_height > 0 else 1
        
        if not hasattr(game_state, 'settings_scroll'):
            game_state.settings_scroll = 0
        
        max_scroll = max(0, content_height - visible_height)
        game_state.settings_scroll = max(0, min(max_scroll, game_state.settings_scroll))
        
        viewport_y = game_state.settings_scroll
        
        for i, item in enumerate(settings_items):
            y = start_y + i * (item_height + item_spacing) - viewport_y
            is_selected = (i == game_state.settings_selection)
            
            if y + item_height < visible_area_top or y > visible_area_bottom:
                continue
            
            item_rect = pygame.Rect(item_x, y, item_width, item_height)
            self.buttons.append({
                'action': f'settings_item_{i}',
                'rect': item_rect,
            })
            
            bg_color = (60, 60, 90) if is_selected else (40, 40, 60)
            border_color = COLORS['GOLD'] if is_selected else (100, 100, 130)
            
            pygame.draw.rect(self.screen, bg_color, (item_x, y, item_width, item_height))
            pygame.draw.rect(self.screen, border_color, (item_x, y, item_width, item_height), 2)
            
            name_surf = font.render(item['name'], True, COLORS['WHITE'])
            self.screen.blit(name_surf, (item_x + int(self.width * 0.02), y + int(self.height * 0.015)))
            
            value = game_state.settings.get(item['key'])
            
            if item['type'] == 'slider':
                slider_x = item_x + int(self.width * 0.2)
                slider_width = int(self.width * 0.15)
                slider_height = int(self.height * 0.025)
                slider_y = y + int(self.height * 0.015)
                
                pygame.draw.rect(self.screen, COLORS['DARK_GRAY'], (slider_x, slider_y, slider_width, slider_height))
                fill_width = int(slider_width * value / 100)
                pygame.draw.rect(self.screen, COLORS['GOLD'], (slider_x, slider_y, fill_width, slider_height))
                pygame.draw.rect(self.screen, COLORS['WHITE'], (slider_x, slider_y, slider_width, slider_height), 1)
                
                value_surf = small_font.render(f"{value}%", True, COLORS['WHITE'])
                self.screen.blit(value_surf, (slider_x + slider_width + int(self.width * 0.01), y + int(self.height * 0.015)))
                
            elif item['type'] == 'choice':
                options = item['options']
                option_values = ['slow', 'normal', 'fast'] if item['key'] == 'text_speed' else ['easy', 'normal', 'hard']
                current_idx = option_values.index(value) if value in option_values else 1
                
                choice_text = options[current_idx]
                choice_surf = font.render(choice_text, True, COLORS['GOLD'])
                self.screen.blit(choice_surf, (item_x + int(self.width * 0.2), y + int(self.height * 0.015)))
                
            elif item['type'] == 'screen_size':
                from settings import SCREEN_SIZES
                size_info = SCREEN_SIZES[value] if value < len(SCREEN_SIZES) else SCREEN_SIZES[1]
                if size_info['width'] == 0 and size_info['height'] == 0:
                    size_text = size_info['name']
                else:
                    size_text = f"{size_info['name']} ({size_info['width']}x{size_info['height']})"
                size_surf = font.render(size_text, True, COLORS['GOLD'])
                self.screen.blit(size_surf, (item_x + int(self.width * 0.2), y + int(self.height * 0.015)))
                
            elif item['type'] == 'window_mode':
                from settings import WINDOW_MODES
                mode_info = WINDOW_MODES[value] if value < len(WINDOW_MODES) else WINDOW_MODES[0]
                mode_surf = font.render(mode_info['name'], True, COLORS['GOLD'])
                self.screen.blit(mode_surf, (item_x + int(self.width * 0.2), y + int(self.height * 0.015)))
                
            elif item['type'] == 'toggle':
                toggle_text = "开启" if value else "关闭"
                toggle_color = COLORS['HP_GREEN'] if value else COLORS['RED']
                toggle_surf = font.render(toggle_text, True, toggle_color)
                self.screen.blit(toggle_surf, (item_x + int(self.width * 0.2), y + int(self.height * 0.015)))
        
        if scroll_enabled:
            scrollbar_width = int(self.width * 0.01)
            scrollbar_x = item_x + item_width + int(self.width * 0.015)
            scrollbar_y = visible_area_top
            scrollbar_height = visible_height
            
            pygame.draw.rect(self.screen, COLORS['DARK_GRAY'], (scrollbar_x, scrollbar_y, scrollbar_width, scrollbar_height))
            
            handle_height = max(int(self.height * 0.04), int(scrollbar_height * scroll_ratio))
            handle_y = scrollbar_y + int(game_state.settings_scroll / max_scroll * (scrollbar_height - handle_height))
            
            pygame.draw.rect(self.screen, COLORS['GOLD'], (scrollbar_x + 2, handle_y, scrollbar_width - 4, handle_height))
        
        button_y = self.height - int(self.height * 0.16)
        
        save_rect = pygame.Rect(self.width // 2 - int(self.width * 0.2), button_y, int(self.width * 0.1), int(self.height * 0.055))
        self.buttons.append({
            'action': 'settings_save',
            'rect': save_rect,
        })
        save_color = (70, 70, 110) if game_state.settings_selection == len(settings_items) else (50, 50, 70)
        pygame.draw.rect(self.screen, save_color, save_rect)
        pygame.draw.rect(self.screen, COLORS['GOLD'] if game_state.settings_selection == len(settings_items) else (100, 100, 130), save_rect, 2)
        save_surf = font.render("保存", True, COLORS['WHITE'])
        save_text_rect = save_surf.get_rect(center=save_rect.center)
        self.screen.blit(save_surf, save_text_rect)
        
        reset_rect = pygame.Rect(self.width // 2 - int(self.width * 0.05), button_y, int(self.width * 0.1), int(self.height * 0.055))
        self.buttons.append({
            'action': 'settings_reset',
            'rect': reset_rect,
        })
        reset_color = (70, 70, 110) if game_state.settings_selection == len(settings_items) + 1 else (50, 50, 70)
        pygame.draw.rect(self.screen, reset_color, reset_rect)
        pygame.draw.rect(self.screen, COLORS['GOLD'] if game_state.settings_selection == len(settings_items) + 1 else (100, 100, 130), reset_rect, 2)
        reset_surf = font.render("重置", True, COLORS['WHITE'])
        reset_text_rect = reset_surf.get_rect(center=reset_rect.center)
        self.screen.blit(reset_surf, reset_text_rect)
        
        back_rect = pygame.Rect(self.width // 2 + int(self.width * 0.1), button_y, int(self.width * 0.1), int(self.height * 0.055))
        self.buttons.append({
            'action': 'settings_back',
            'rect': back_rect,
        })
        back_color = (70, 70, 110) if game_state.settings_selection == len(settings_items) + 2 else (50, 50, 70)
        pygame.draw.rect(self.screen, back_color, back_rect)
        pygame.draw.rect(self.screen, COLORS['GOLD'] if game_state.settings_selection == len(settings_items) + 2 else (100, 100, 130), back_rect, 2)
        back_surf = font.render("返回", True, COLORS['WHITE'])
        back_text_rect = back_surf.get_rect(center=back_rect.center)
        self.screen.blit(back_surf, back_text_rect)
        
        hint_surf = small_font.render("[↑↓] 选择  [←→] 调整  [Enter] 确认  [ESC] 返回", True, COLORS['WHITE'])
        hint_rect = hint_surf.get_rect(center=(self.width // 2, self.height - int(self.height * 0.07)))
        self.screen.blit(hint_surf, hint_rect)
        
        if game_state.show_save_notification:
            notification_font = get_font('MEDIUM')
            notification_surf = notification_font.render("设置已保存！", True, COLORS['HP_GREEN'])
            notification_y = max(int(self.height * 0.5), self.height - int(self.height * 0.2))
            notification_rect = notification_surf.get_rect(center=(self.width // 2, notification_y))
            self.screen.blit(notification_surf, notification_rect)
        
        if game_state.reset_confirm:
            self.overlay.set_alpha(200)
            self.overlay.fill((0, 0, 0))
            self.screen.blit(self.overlay, (0, 0))
            
            confirm_width = int(self.width * 0.35)
            confirm_height = int(self.height * 0.25)
            confirm_x = self.width // 2 - confirm_width // 2
            confirm_y = self.height // 2 - confirm_height // 2
            
            pygame.draw.rect(self.screen, (50, 50, 70), (confirm_x, confirm_y, confirm_width, confirm_height))
            pygame.draw.rect(self.screen, COLORS['GOLD'], (confirm_x, confirm_y, confirm_width, confirm_height), 2)
            
            title_surf = font.render("确认重置设置？", True, COLORS['GOLD'])
            title_rect = title_surf.get_rect(center=(self.width // 2, confirm_y + int(self.height * 0.05)))
            self.screen.blit(title_surf, title_rect)
            
            desc_surf = small_font.render("所有设置将恢复为默认值", True, COLORS['WHITE'])
            desc_rect = desc_surf.get_rect(center=(self.width // 2, confirm_y + int(self.height * 0.11)))
            self.screen.blit(desc_surf, desc_rect)
            
            yes_rect = pygame.Rect(self.width // 2 - int(self.width * 0.12), confirm_y + int(self.height * 0.16), int(self.width * 0.08), int(self.height * 0.05))
            no_rect = pygame.Rect(self.width // 2 + int(self.width * 0.04), confirm_y + int(self.height * 0.16), int(self.width * 0.08), int(self.height * 0.05))
            
            pygame.draw.rect(self.screen, COLORS['HP_GREEN'], yes_rect)
            pygame.draw.rect(self.screen, COLORS['WHITE'], yes_rect, 1)
            yes_surf = small_font.render("是", True, COLORS['WHITE'])
            self.screen.blit(yes_surf, yes_surf.get_rect(center=yes_rect.center))
            
            pygame.draw.rect(self.screen, COLORS['RED'], no_rect)
            pygame.draw.rect(self.screen, COLORS['WHITE'], no_rect, 1)
            no_surf = small_font.render("否", True, COLORS['WHITE'])
            self.screen.blit(no_surf, no_surf.get_rect(center=no_rect.center))
        
        if game_state.unsaved_changes_confirm:
            self.overlay.set_alpha(200)
            self.overlay.fill((0, 0, 0))
            self.screen.blit(self.overlay, (0, 0))
            
            confirm_width = min(int(self.width * 0.45), 400)
            confirm_height = min(int(self.height * 0.35), 220)
            confirm_x = self.width // 2 - confirm_width // 2
            confirm_y = self.height // 2 - confirm_height // 2
            
            confirm_width = max(confirm_width, 250)
            confirm_height = max(confirm_height, 150)
            
            pygame.draw.rect(self.screen, (50, 50, 70), (confirm_x, confirm_y, confirm_width, confirm_height))
            pygame.draw.rect(self.screen, COLORS['GOLD'], (confirm_x, confirm_y, confirm_width, confirm_height), 2)
            
            title_surf = font.render("设置已更改", True, COLORS['GOLD'])
            title_rect = title_surf.get_rect(center=(self.width // 2, confirm_y + int(confirm_height * 0.18)))
            self.screen.blit(title_surf, title_rect)
            
            desc_surf = small_font.render("是否保存更改后再退出？", True, COLORS['WHITE'])
            desc_rect = desc_surf.get_rect(center=(self.width // 2, confirm_y + int(confirm_height * 0.38)))
            self.screen.blit(desc_surf, desc_rect)
            
            btn_width = min(int(self.width * 0.08), 70)
            btn_height = min(int(self.height * 0.05), 35)
            btn_y = confirm_y + int(confirm_height * 0.65)
            btn_spacing = min(int(self.width * 0.05), 30)
            
            total_btn_width = btn_width * 3 + btn_spacing * 2
            start_x = self.width // 2 - total_btn_width // 2
            
            yes_rect = pygame.Rect(start_x, btn_y, btn_width, btn_height)
            no_rect = pygame.Rect(start_x + btn_width + btn_spacing, btn_y, btn_width, btn_height)
            cancel_rect = pygame.Rect(start_x + btn_width * 2 + btn_spacing * 2, btn_y, btn_width, btn_height)
            
            pygame.draw.rect(self.screen, COLORS['HP_GREEN'], yes_rect)
            pygame.draw.rect(self.screen, COLORS['WHITE'], yes_rect, 1)
            yes_surf = small_font.render("保存", True, COLORS['WHITE'])
            self.screen.blit(yes_surf, yes_surf.get_rect(center=yes_rect.center))
            
            pygame.draw.rect(self.screen, COLORS['RED'], no_rect)
            pygame.draw.rect(self.screen, COLORS['WHITE'], no_rect, 1)
            no_surf = small_font.render("不保存", True, COLORS['WHITE'])
            self.screen.blit(no_surf, no_surf.get_rect(center=no_rect.center))
            
            pygame.draw.rect(self.screen, COLORS['GRAY'], cancel_rect)
            pygame.draw.rect(self.screen, COLORS['WHITE'], cancel_rect, 1)
            cancel_surf = small_font.render("取消", True, COLORS['WHITE'])
            self.screen.blit(cancel_surf, cancel_surf.get_rect(center=cancel_rect.center))
    
    def draw_fps(self, fps):
        font = get_font('SMALL')
        fps_text = font.render(f"FPS: {int(fps)}", True, COLORS['WHITE'])
        self.screen.blit(fps_text, (self.width - int(self.width * 0.08), int(self.height * 0.01)))
    
    def draw_equipment_screen(self, game_state):
        self.overlay.set_alpha(200)
        self.overlay.fill((10, 10, 20))
        self.screen.blit(self.overlay, (0, 0))
        
        bg_image = self.equip_bg
        slot_bg = self.equip_slot_bg
        
        panel_width = 650
        panel_height = 550
        
        if bg_image:
            panel_width, panel_height = bg_image.get_size()
            panel_width = int(panel_width * 1.8)
            panel_height = int(panel_height * 1.8)
        
        panel_x = self.width // 2 - panel_width // 2
        panel_y = self.height // 2 - panel_height // 2
        
        if bg_image:
            bg_scaled = pygame.transform.scale(bg_image, (panel_width, panel_height))
            self.screen.blit(bg_scaled, (panel_x, panel_y))
        else:
            pygame.draw.rect(self.screen, (50, 50, 70), (panel_x, panel_y, panel_width, panel_height))
        
        border_image = self.equip_border
        if border_image:
            border_padding = 15
            border_tile_size = border_image.get_width()
            border_height = border_image.get_height()
            
            top_border_x = panel_x - border_padding
            top_border_y = panel_y - border_padding
            top_border_width = panel_width + border_padding * 2
            
            bottom_border_x = panel_x - border_padding
            bottom_border_y = panel_y + panel_height
            
            left_border_x = panel_x - border_padding
            left_border_y = panel_y
            left_border_height = panel_height
            
            right_border_x = panel_x + panel_width
            right_border_y = panel_y
            
            border_image_rotated = pygame.transform.rotate(border_image, 90)
            rotated_width = border_image_rotated.get_width()
            rotated_height = border_image_rotated.get_height()
            
            for x in range(top_border_x, top_border_x + top_border_width, rotated_width):
                draw_width = min(rotated_width, top_border_x + top_border_width - x)
                self.screen.blit(pygame.transform.scale(border_image_rotated, (draw_width, rotated_height)), (x, top_border_y))
            
            for x in range(bottom_border_x, bottom_border_x + top_border_width, rotated_width):
                draw_width = min(rotated_width, bottom_border_x + top_border_width - x)
                self.screen.blit(pygame.transform.scale(border_image_rotated, (draw_width, rotated_height)), (x, bottom_border_y))
            
            for y in range(left_border_y, left_border_y + left_border_height, border_height):
                draw_height = min(border_height, left_border_y + left_border_height - y)
                self.screen.blit(pygame.transform.scale(border_image, (border_tile_size, draw_height)), (left_border_x, y))
            
            for y in range(right_border_y, right_border_y + left_border_height, border_height):
                draw_height = min(border_height, right_border_y + left_border_height - y)
                self.screen.blit(pygame.transform.scale(border_image, (border_tile_size, draw_height)), (right_border_x, y))
        
        slot_size = 60
        icon_size = int(slot_size * 0.8)
        
        player_image_size = 240
        player_x = panel_x + panel_width // 2 - player_image_size // 2 + 20
        player_y = panel_y + 90
        
        char_image = get_char_image(game_state.player)
        if char_image:
            player_scaled = pygame.transform.scale(char_image, (player_image_size, player_image_size))
            self.screen.blit(player_scaled, (player_x, player_y))
        
        left_col_x = panel_x + 15
        slot_gap = 25
        slot_start_y = panel_y + 15
        
        equipment_slots = [
            {'slot': 'helmet', 'name': '头盔', 'x': left_col_x-10, 'y': slot_start_y},
            {'slot': 'armor', 'name': '护甲', 'x': left_col_x-10, 'y': slot_start_y + slot_size + slot_gap},
            {'slot': 'legs', 'name': '护腿', 'x': left_col_x-10, 'y': slot_start_y + (slot_size + slot_gap) * 2},
            {'slot': 'boots', 'name': '鞋子', 'x': left_col_x-10, 'y': slot_start_y + (slot_size + slot_gap) * 3},
        ]
        
        bottom_row_y = panel_y + panel_height - slot_size - 25
        
        equipment_slots.extend([
            {'slot': 'weapon', 'name': '武器', 'x': panel_x + 80, 'y': bottom_row_y},
            {'slot': 'necklace', 'name': '项链', 'x': panel_x + panel_width // 2 - slot_size // 2 + 25, 'y': bottom_row_y},
            {'slot': 'ring', 'name': '戒指', 'x': panel_x + panel_width - slot_size - 30, 'y': bottom_row_y},
        ])
        
        for equip in equipment_slots:
            slot_x = equip['x']
            slot_y = equip['y']
            slot_rect = pygame.Rect(slot_x, slot_y, slot_size, slot_size)
            
            if slot_bg:
                slot_scaled = pygame.transform.scale(slot_bg, (slot_size, slot_size))
                self.screen.blit(slot_scaled, (slot_x, slot_y))
            else:
                pygame.draw.rect(self.screen, (40, 40, 60), slot_rect)
                pygame.draw.rect(self.screen, COLORS['DARK_GRAY'], slot_rect, 2)
            
            item = game_state.player.equipped_items.get(equip['slot'])
            if item:
                if item.get('icon_type') == 'image':
                    icon_image = resource_manager.get_item_image(item.get('icon'), icon_size, icon_size)
                    if icon_image:
                        icon_x = slot_x + (slot_size - icon_size) // 2
                        icon_y = slot_y + (slot_size - icon_size) // 2
                        self.screen.blit(icon_image, (icon_x, icon_y))
                else:
                    icon_font = get_font('MEDIUM')
                    icon_surf = icon_font.render(item.get('icon', '?'), True, COLORS['WHITE'])
                    icon_x = slot_x + (slot_size - icon_surf.get_width()) // 2
                    icon_y = slot_y + (slot_size - icon_surf.get_height()) // 2
                    self.screen.blit(icon_surf, (icon_x, icon_y))
                
                self.buttons.append({
                    'action': f'equip_unequip_{equip["slot"]}',
                    'rect': slot_rect,
                })
            
            name_font = get_font('SMALL')
            name_surf = name_font.render(equip['name'], True, COLORS['WHITE'])
            name_x = slot_x + (slot_size - name_surf.get_width()) // 2
            name_y = slot_y + slot_size + 3
            self.screen.blit(name_surf, (name_x, name_y))
        
        close_btn_img = self.equip_close_btn
        
        btn_width, btn_height = 100, 30
        if close_btn_img:
            close_btn_img = pygame.transform.scale(close_btn_img, (btn_width, btn_height))
        
        btn_x = self.width // 2 - btn_width // 2
        btn_y = panel_y + panel_height 
        
        self.buttons.append({
            'action': 'close_equipment',
            'rect': pygame.Rect(btn_x, btn_y, btn_width, btn_height),
        })
        
        if close_btn_img:
            self.screen.blit(close_btn_img, (btn_x, btn_y))
        
        close_font = get_font('SMALL')
        close_surf = close_font.render("关闭", True, COLORS['WHITE'])
        close_rect = close_surf.get_rect(center=(btn_x + btn_width // 2, btn_y + btn_height // 2))
        self.screen.blit(close_surf, close_rect)
        
        if game_state.equip_confirm_dialog:
            dialog_bg = self.equip_dialog_bg
            dialog_btn_img = self.equip_dialog_btn
            
            dialog_width = 280
            dialog_height = 320
            
            if dialog_bg:
                dialog_width, dialog_height = dialog_bg.get_size()
            
            dialog_x = panel_x + panel_width + 20
            dialog_y = panel_y
            
            if dialog_x + dialog_width > self.width:
                dialog_x = self.width - dialog_width - 20
            
            if dialog_bg:
                dialog_bg_scaled = pygame.transform.scale(dialog_bg, (dialog_width, dialog_height))
                self.screen.blit(dialog_bg_scaled, (dialog_x, dialog_y))
            else:
                pygame.draw.rect(self.screen, (50, 50, 70), (dialog_x, dialog_y, dialog_width, dialog_height))
                pygame.draw.rect(self.screen, COLORS['DARK_GRAY'], (dialog_x, dialog_y, dialog_width, dialog_height), 2)
            
            slot_name_map = {
                'helmet': '头盔',
                'armor': '护甲',
                'legs': '护腿',
                'boots': '鞋子',
                'weapon': '武器',
                'necklace': '项链',
                'ring': '戒指',
            }
            
            slot_display_name = slot_name_map.get(game_state.equip_confirm_dialog, game_state.equip_confirm_dialog)
            
            dialog_font = get_font('MEDIUM')
            small_font = get_font('SMALL')
            
            title_surf = dialog_font.render("装备详情", True, COLORS['GOLD'])
            title_rect = title_surf.get_rect(center=(dialog_x + dialog_width // 2, dialog_y + 30))
            self.screen.blit(title_surf, title_rect)
            
            slot_title_surf = small_font.render(f"[{slot_display_name}]", True, COLORS['WHITE'])
            slot_title_rect = slot_title_surf.get_rect(center=(dialog_x + dialog_width // 2, dialog_y + 55))
            self.screen.blit(slot_title_surf, slot_title_rect)
            
            item = game_state.player.equipped_items.get(game_state.equip_confirm_dialog)
            
            y_offset = 120
            
            if item:
                name_surf = dialog_font.render(item.get('name', '未知装备'), True, COLORS['WHITE'])
                name_rect = name_surf.get_rect(center=(dialog_x + dialog_width // 2, dialog_y + y_offset))
                self.screen.blit(name_surf, name_rect)
                y_offset += 30
                
                stats = item.get('stats', {})
                stat_display = [
                    ('attack', '攻击力', '+'),
                    ('defense', '防御力', '+'),
                    ('speed', '速度', '+'),
                    ('max_hp', '最大生命', '+'),
                    ('max_mp', '最大魔力', '+'),
                ]
                
                for stat_key, stat_name, prefix in stat_display:
                    if stat_key in stats:
                        value = stats[stat_key]
                        stat_surf = small_font.render(f"{stat_name}: {prefix}{value}", True, COLORS['BLUE'])
                        self.screen.blit(stat_surf, (dialog_x + 20, dialog_y + y_offset))
                        y_offset += 25
            
            btn_width, btn_height = 100, 30
            if dialog_btn_img:
                dialog_btn_img = pygame.transform.scale(dialog_btn_img, (btn_width, btn_height))
            
            unequip_btn_x = dialog_x + dialog_width // 2 - btn_width - 15
            unequip_btn_y = dialog_y + dialog_height - btn_height - 25
            
            cancel_btn_x = dialog_x + dialog_width // 2 + 15
            cancel_btn_y = dialog_y + dialog_height - btn_height - 25
            
            self.buttons.append({
                'action': 'confirm_unequip',
                'rect': pygame.Rect(unequip_btn_x, unequip_btn_y, btn_width, btn_height),
            })
            
            self.buttons.append({
                'action': 'cancel_unequip',
                'rect': pygame.Rect(cancel_btn_x, cancel_btn_y, btn_width, btn_height),
            })
            
            if dialog_btn_img:
                self.screen.blit(dialog_btn_img, (unequip_btn_x, unequip_btn_y))
                self.screen.blit(dialog_btn_img, (cancel_btn_x, cancel_btn_y))
            
            btn_font = get_font('SMALL')
            unequip_surf = btn_font.render("卸下装备", True, COLORS['WHITE'])
            unequip_rect = unequip_surf.get_rect(center=(unequip_btn_x + btn_width // 2, unequip_btn_y + btn_height // 2))
            self.screen.blit(unequip_surf, unequip_rect)
            
            cancel_surf = btn_font.render("取消", True, COLORS['WHITE'])
            cancel_rect = cancel_surf.get_rect(center=(cancel_btn_x + btn_width // 2, cancel_btn_y + btn_height // 2))
            self.screen.blit(cancel_surf, cancel_rect)
    
    def draw_shop_screen(self, game_state):
        from items import ITEM_TYPES, ITEM_RARITY, EQUIPMENT_SLOTS
        if not game_state.shop_inventory:
            game_state.refresh_shop()
        self.overlay.set_alpha(220)
        self.overlay.fill((24, 20, 18))
        self.screen.blit(self.overlay, (0, 0))
        title_font = get_font('TITLE')
        font = get_font('MEDIUM')
        small_font = get_font('SMALL')
        title_surf = title_font.render("商店", True, COLORS['GOLD'])
        self.screen.blit(title_surf, title_surf.get_rect(center=(self.width // 2, int(self.height * 0.06))))
        gold_text = font.render(f"金币: {game_state.player.gold}", True, COLORS['GOLD'])
        self.screen.blit(gold_text, (int(self.width * 0.02), int(self.height * 0.05)))
        cols = 8
        rows = 3
        total_slots = cols * rows
        total_items = len(game_state.shop_inventory)
        total_pages = max(1, (total_items + total_slots - 1) // total_slots)
        game_state.shop_page = max(0, min(total_pages - 1, game_state.shop_page))
        start_idx = game_state.shop_page * total_slots
        page_items = game_state.shop_inventory[start_idx:start_idx + total_slots]
        detail_width = int(self.width * 0.32)
        grid_left = int(self.width * 0.04)
        grid_top = int(self.height * 0.20)
        max_grid_width = self.width - detail_width - int(self.width * 0.10)
        grid_height = int(self.height * 0.45)
        slot_size = min(max_grid_width // cols, grid_height // rows)
        slot_size = max(slot_size, 36)
        icon_size = int(slot_size * 0.70)
        for slot_idx in range(total_slots):
            col = slot_idx % cols
            row = slot_idx // cols
            slot_x = grid_left + col * slot_size
            slot_y = grid_top + row * slot_size
            slot_rect = pygame.Rect(slot_x, slot_y, slot_size, slot_size)
            pygame.draw.rect(self.screen, (55, 45, 35), slot_rect)
            pygame.draw.rect(self.screen, (180, 150, 80), slot_rect, 2)
            if slot_idx < len(page_items):
                global_idx = start_idx + slot_idx
                self.buttons.append({'action': f'shop_select_{global_idx}', 'rect': slot_rect})
                item = page_items[slot_idx]
                rarity_data = ITEM_RARITY.get(item.get('rarity', 'common'), ITEM_RARITY['common'])
                if game_state.selected_shop_index == global_idx:
                    pygame.draw.rect(self.screen, rarity_data['color'], slot_rect, 3)
                icon_image = resource_manager.get_item_image(item.get('icon'), icon_size, icon_size) if item.get('icon_type') == 'image' else None
                if icon_image:
                    self.screen.blit(icon_image, (slot_x + (slot_size - icon_size) // 2, slot_y + (slot_size - icon_size) // 2))
                price_surf = small_font.render(str(item.get('buy_price', 0)), True, COLORS['GOLD'])
                self.screen.blit(price_surf, (slot_x + 3, slot_y + slot_size - price_surf.get_height() - 2))
        detail_x = grid_left + cols * slot_size + int(self.width * 0.04)
        detail_y = grid_top
        detail_height = int(self.height * 0.55)
        pygame.draw.rect(self.screen, (48, 42, 34), (detail_x, detail_y, detail_width, detail_height))
        pygame.draw.rect(self.screen, (180, 150, 80), (detail_x, detail_y, detail_width, detail_height), 2)
        if 0 <= game_state.selected_shop_index < total_items:
            item = game_state.shop_inventory[game_state.selected_shop_index]
            rarity_data = ITEM_RARITY.get(item.get('rarity', 'common'), ITEM_RARITY['common'])
            padding = int(self.width * 0.015)
            current_y = detail_y + padding
            name_surf = font.render(item.get('name', 'item'), True, rarity_data['color'])
            self.screen.blit(name_surf, (detail_x + padding, current_y))
            current_y += int(self.height * 0.04)
            lines = [
                f"类型: {ITEM_TYPES.get(item.get('type'), item.get('type'))}",
                f"稀有度: {rarity_data['name']}",
                f"价格: {item.get('buy_price', 0)}",
            ]
            if item.get('type') == 'equipment':
                lines.append(f"槽位: {EQUIPMENT_SLOTS.get(item.get('slot', ''), item.get('slot', ''))}")
            if item.get('ai_category'):
                lines.append(f"AI: {item.get('ai_category')} {item.get('ai_confidence')}")
            for line in lines:
                surf = small_font.render(line, True, COLORS['WHITE'])
                self.screen.blit(surf, (detail_x + padding, current_y))
                current_y += int(self.height * 0.028)
            if item.get('stats'):
                stats_text = ', '.join([f"{k}+{v}" for k, v in item['stats'].items()])
                surf = small_font.render(stats_text, True, COLORS['HP_GREEN'])
                self.screen.blit(surf, (detail_x + padding, current_y))
                current_y += int(self.height * 0.028)
            desc_lines = wrap_text(item.get('description', ''), small_font, detail_width - padding * 2)
            for line in desc_lines[:5]:
                surf = small_font.render(line, True, COLORS['LIGHT_GRAY'])
                self.screen.blit(surf, (detail_x + padding, current_y))
                current_y += int(self.height * 0.024)
            buy_rect = pygame.Rect(detail_x + padding, detail_y + detail_height - int(self.height * 0.08), int(detail_width * 0.42), int(self.height * 0.05))
            self.buttons.append({'action': 'shop_buy', 'rect': buy_rect})
            pygame.draw.rect(self.screen, COLORS['GOLD'], buy_rect)
            pygame.draw.rect(self.screen, COLORS['WHITE'], buy_rect, 1)
            buy_surf = font.render("购买", True, COLORS['WHITE'])
            self.screen.blit(buy_surf, buy_surf.get_rect(center=buy_rect.center))
        page_surf = small_font.render(f"第 {game_state.shop_page + 1}/{total_pages} 页", True, COLORS['WHITE'])
        self.screen.blit(page_surf, page_surf.get_rect(center=(grid_left + cols * slot_size // 2, grid_top + rows * slot_size + 28)))
        hint_surf = small_font.render("[方向键] 选择  [Enter/1] 购买  [R] 刷新  [ESC] 返回", True, COLORS['WHITE'])
        self.screen.blit(hint_surf, hint_surf.get_rect(center=(self.width // 2, self.height - int(self.height * 0.05))))

    def draw_inventory_screen(self, game_state):
        """绘制全屏背包界面"""
        from items import ITEM_TYPES, ITEM_RARITY, EQUIPMENT_SLOTS
        
        self.overlay.set_alpha(220)
        self.overlay.fill((20, 20, 30))
        self.screen.blit(self.overlay, (0, 0))
        
        title_font = get_font('TITLE')
        font = get_font('MEDIUM')
        small_font = get_font('SMALL')
        
        title_surf = title_font.render("背包", True, COLORS['GOLD'])
        title_rect = title_surf.get_rect(center=(self.width // 2, int(self.height * 0.06)))
        self.screen.blit(title_surf, title_rect)
        
        gold_x = int(self.width * 0.02)
        gold_y = int(self.height * 0.05)
        gold_icon_size = int(self.height * 0.05)
        
        if self.gold_icon:
            gold_icon_scaled = pygame.transform.scale(self.gold_icon, (gold_icon_size, gold_icon_size))
            self.screen.blit(gold_icon_scaled, (gold_x, gold_y))
            gold_text = font.render(str(game_state.player.gold), True, COLORS['GOLD'])
            self.screen.blit(gold_text, (gold_x + gold_icon_size + 6, gold_y + 2))
        else:
            gold_text = font.render(f"💰 {game_state.player.gold}", True, COLORS['GOLD'])
            self.screen.blit(gold_text, (gold_x, gold_y))
        
        filter_buttons = [
            ('全部', 'all'),
            ('消耗品', 'consumable'),
            ('装备', 'equipment'),
            ('材料', 'material'),
        ]
        
        filter_x = int(self.width * 0.02)
        filter_y = int(self.height * 0.12)
        filter_width = int(self.width * 0.18)
        filter_height = int(self.height * 0.05)
        filter_spacing = int(self.width * 0.02)
        
        filter_bg = self.inv_filter_bg
        
        for idx, (text, key) in enumerate(filter_buttons):
            btn_x = filter_x + idx * (filter_width + filter_spacing)
            is_selected = (game_state.inventory_filter == key)
            border_color = COLORS['GOLD'] if is_selected else (100, 100, 130)
            
            if filter_bg:
                filter_bg_scaled = pygame.transform.scale(filter_bg, (filter_width, filter_height))
                self.screen.blit(filter_bg_scaled, (btn_x, filter_y))
            else:
                bg_color = (80, 80, 130) if is_selected else (50, 50, 70)
                pygame.draw.rect(self.screen, bg_color, (btn_x, filter_y, filter_width, filter_height))
            
            pygame.draw.rect(self.screen, border_color, (btn_x, filter_y, filter_width, filter_height), 2)
            
            text_surf = font.render(text, True, COLORS['WHITE'])
            text_rect = text_surf.get_rect(center=(btn_x + filter_width // 2, filter_y + filter_height // 2))
            self.screen.blit(text_surf, text_rect)
        
        inventory = game_state.player.inventory
        
        filtered_inventory = []
        for item in inventory:
            if game_state.inventory_filter == 'all' or item.get('type') == game_state.inventory_filter:
                filtered_inventory.append(item)
        
        total_items = len(filtered_inventory)
        total_pages = max(1, (total_items + game_state.items_per_page - 1) // game_state.items_per_page)
        game_state.inventory_page = max(0, min(total_pages - 1, game_state.inventory_page))
        
        start_idx = game_state.inventory_page * game_state.items_per_page
        page_items = filtered_inventory[start_idx:start_idx + game_state.items_per_page]
        
        cols = 10
        rows = 6
        
        detail_width = int(self.width * 0.30)
        detail_x = self.width - detail_width - int(self.width * 0.02)
        
        max_grid_width = detail_x - int(self.width * 0.02) - 10
        grid_height = int(self.height * 0.65)
        
        slot_size = min(max_grid_width // cols, grid_height // rows)
        slot_size = max(slot_size, 28)
        
        item_width = slot_size
        item_height = slot_size
        
        grid_width = item_width * cols
        grid_height = item_height * rows
        
        grid_left = int(self.width * 0.02)
        grid_top = int(self.height * 0.2)
        
        pygame.draw.rect(self.screen, (40, 40, 60), (grid_left, grid_top, grid_width, grid_height))
        pygame.draw.rect(self.screen, COLORS['DARK_GRAY'], (grid_left, grid_top, grid_width, grid_height), 2)
        
        total_slots = cols * rows
        
        slot_bg = self.inv_slot_bg
        
        for slot_idx in range(total_slots):
            col = slot_idx % cols
            row = slot_idx // cols
            slot_x = grid_left + col * item_width
            slot_y = grid_top + row * item_height
            
            slot_rect = pygame.Rect(slot_x, slot_y, item_width, item_height)
            
            if slot_idx < len(page_items):
                global_idx = start_idx + slot_idx
                self.buttons.append({
                    'action': f'inventory_select_{global_idx}',
                    'rect': slot_rect,
                })
            
            if slot_bg:
                slot_scaled = pygame.transform.scale(slot_bg, (item_width, item_height))
                self.screen.blit(slot_scaled, (slot_x, slot_y))
            else:
                pygame.draw.rect(self.screen, (55, 50, 45), (slot_x, slot_y, item_width, item_height))
                border_width = 2
                pygame.draw.rect(self.screen, (180, 160, 100), (slot_x, slot_y, item_width, border_width))
                pygame.draw.rect(self.screen, (180, 160, 100), (slot_x, slot_y, border_width, item_height))
                pygame.draw.rect(self.screen, (180, 160, 100), (slot_x, slot_y + item_height - border_width, item_width, border_width))
                pygame.draw.rect(self.screen, (180, 160, 100), (slot_x + item_width - border_width, slot_y, border_width, item_height))
                pygame.draw.rect(self.screen, (220, 200, 140), (slot_x + 1, slot_y + 1, item_width - 2, border_width))
                pygame.draw.rect(self.screen, (220, 200, 140), (slot_x + 1, slot_y + 1, border_width, item_height - 2))
            
            if slot_idx < len(page_items):
                item = page_items[slot_idx]
                global_idx = start_idx + slot_idx
                is_selected = (game_state.selected_item_index == global_idx)
                
                rarity_data = ITEM_RARITY.get(item.get('rarity', 'common'), ITEM_RARITY['common'])
                
                icon_size = int(item_width * 0.70)
                
                if is_selected:
                    pygame.draw.rect(self.screen, rarity_data['color'], (slot_x, slot_y, item_width, item_height), 2)
                
                if item.get('icon_type') == 'image':
                    icon_image = resource_manager.get_item_image(item.get('icon'), icon_size, icon_size)
                    if icon_image:
                        icon_x = slot_x + (item_width - icon_size) // 2
                        icon_y = slot_y + (item_height - icon_size) // 2
                        self.screen.blit(icon_image, (icon_x, icon_y))
                    else:
                        icon_font = get_font('LARGE')
                        icon_surf = icon_font.render(item.get('icon', '📦'), True, COLORS['WHITE'])
                        icon_rect = icon_surf.get_rect(center=(slot_x + item_width // 2, slot_y + item_height // 2))
                        self.screen.blit(icon_surf, icon_rect)
                else:
                    icon_font = get_font('LARGE')
                    icon_surf = icon_font.render(item.get('icon', '📦'), True, COLORS['WHITE'])
                    icon_rect = icon_surf.get_rect(center=(slot_x + item_width // 2, slot_y + item_height // 2))
                    self.screen.blit(icon_surf, icon_rect)
                
                if item.get('quantity', 1) > 1:
                    qty_surf = font.render(f"x{item['quantity']}", True, COLORS['GOLD'])
                    qty_rect = qty_surf.get_rect(right=slot_x + item_width - 3, bottom=slot_y + item_height - 3)
                    self.screen.blit(qty_surf, qty_rect)
        
        if total_pages > 1:
            page_info_surf = small_font.render(f"第 {game_state.inventory_page + 1}/{total_pages} 页", True, COLORS['WHITE'])
            page_info_rect = page_info_surf.get_rect(center=(grid_left + grid_width // 2, grid_top + grid_height + int(self.height * 0.015)))
            self.screen.blit(page_info_surf, page_info_rect)
            
            prev_btn = pygame.Rect(grid_left + grid_width // 2 - int(self.width * 0.08), grid_top + grid_height + int(self.height * 0.015) + 20, int(self.width * 0.06), int(self.height * 0.04))
            next_btn = pygame.Rect(grid_left + grid_width // 2 + int(self.width * 0.02), grid_top + grid_height + int(self.height * 0.015) + 20, int(self.width * 0.06), int(self.height * 0.04))
            
            pygame.draw.rect(self.screen, (60, 60, 90), prev_btn)
            pygame.draw.rect(self.screen, COLORS['WHITE'], prev_btn, 1)
            prev_surf = small_font.render("上一页", True, COLORS['WHITE'])
            self.screen.blit(prev_surf, prev_surf.get_rect(center=prev_btn.center))
            
            pygame.draw.rect(self.screen, (60, 60, 90), next_btn)
            pygame.draw.rect(self.screen, COLORS['WHITE'], next_btn, 1)
            next_surf = small_font.render("下一页", True, COLORS['WHITE'])
            self.screen.blit(next_surf, next_surf.get_rect(center=next_btn.center))
        
        detail_width = int(self.width * 0.30)
        detail_height = int(self.height * 0.65)
        detail_x = grid_left + grid_width + int(self.width * 0.02)
        detail_y = int(self.height * 0.2)
        
        detail_bg = self.inv_detail_bg
        
        if detail_bg:
            detail_bg_scaled = pygame.transform.scale(detail_bg, (detail_width, detail_height))
            self.screen.blit(detail_bg_scaled, (detail_x, detail_y))
        else:
            pygame.draw.rect(self.screen, (50, 50, 70), (detail_x, detail_y, detail_width, detail_height))
            pygame.draw.rect(self.screen, COLORS['DARK_GRAY'], (detail_x, detail_y, detail_width, detail_height), 2)
        
        if game_state.selected_item_index >= 0 and game_state.selected_item_index < len(filtered_inventory):
            item = filtered_inventory[game_state.selected_item_index]
            rarity_data = ITEM_RARITY.get(item.get('rarity', 'common'), ITEM_RARITY['common'])
            
            padding = int(self.width * 0.015)
            icon_width = int(self.width * 0.08)
            icon_height = int(self.height * 0.1)
            text_start_x = detail_x + icon_width + padding * 2
            
            if item.get('icon_type') == 'image':
                icon_image = resource_manager.get_item_image(item.get('icon'), icon_width, icon_height)
                if icon_image:
                    self.screen.blit(icon_image, (detail_x + padding, detail_y + padding))
                else:
                    icon_font = get_font('TITLE')
                    icon_surf = icon_font.render(item.get('icon', '📦'), True, COLORS['WHITE'])
                    self.screen.blit(icon_surf, (detail_x + padding, detail_y + padding))
            else:
                icon_font = get_font('TITLE')
                icon_surf = icon_font.render(item.get('icon', '📦'), True, COLORS['WHITE'])
                self.screen.blit(icon_surf, (detail_x + padding, detail_y + padding))
            
            current_y = detail_y + padding
            
            name_surf = font.render(item.get('name', '未知物品'), True, rarity_data['color'])
            self.screen.blit(name_surf, (text_start_x, current_y + 5))
            current_y += int(self.height * 0.03)
            
            info_start_y = detail_y + icon_height + padding * 2
            current_info_y = info_start_y
            
            rarity_surf = small_font.render(f"稀有度: {rarity_data['name']}", True, rarity_data['color'])
            self.screen.blit(rarity_surf, (detail_x + padding, current_info_y))
            current_info_y += int(self.height * 0.025)
            
            type_name = ITEM_TYPES.get(item.get('type', 'consumable'), '未知')
            type_surf = small_font.render(f"类型: {type_name}", True, COLORS['LIGHT_GRAY'])
            self.screen.blit(type_surf, (detail_x + padding, current_info_y))
            current_info_y += int(self.height * 0.025)
            
            if item.get('type') == 'equipment':
                slot_name = EQUIPMENT_SLOTS.get(item.get('slot', ''), '未知槽位')
                slot_surf = small_font.render(f"槽位: {slot_name}", True, COLORS['LIGHT_GRAY'])
                self.screen.blit(slot_surf, (detail_x + padding, current_info_y))
                current_info_y += int(self.height * 0.025)
            
            desc_y = current_info_y + int(self.height * 0.01)
            desc_lines = wrap_text(item.get('description', ''), small_font, detail_width - padding * 2)
            for line in desc_lines:
                desc_surf = small_font.render(line, True, COLORS['WHITE'])
                self.screen.blit(desc_surf, (detail_x + padding, desc_y))
                desc_y += int(self.height * 0.025)
            
            if item.get('stats'):
                stats_y = desc_y + int(self.height * 0.01)
                stat_name_map = {
                    'attack': '攻击力',
                    'defense': '防御力',
                    'max_hp': '最大生命',
                    'max_mp': '最大魔力',
                    'speed': '速度',
                }
                stats_text = ", ".join([f"{stat_name_map.get(k, k)}+{v}" for k, v in item['stats'].items()])
                stats_surf = small_font.render(f"属性: {stats_text}", True, COLORS['HP_GREEN'])
                self.screen.blit(stats_surf, (detail_x + padding, stats_y))
                stats_y += int(self.height * 0.025)
            else:
                stats_y = desc_y
            
            if item.get('buy_price') and item['buy_price'] > 0:
                price_icon_size = int(self.height * 0.02)
                
                buy_x = detail_x + padding
                sell_x = detail_x + padding
                
                if self.gold_icon:
                    buy_text = small_font.render(f"购买价: {item['buy_price']}", True, COLORS['GOLD'])
                    buy_icon_scaled = pygame.transform.scale(self.gold_icon, (price_icon_size, price_icon_size))
                    self.screen.blit(buy_text, (buy_x, stats_y))
                    icon_buy_x = buy_x + buy_text.get_width() + 4
                    self.screen.blit(buy_icon_scaled, (icon_buy_x, stats_y))
                    
                    sell_text = small_font.render(f"出售价: {item['sell_price']}", True, COLORS['LIGHT_GRAY'])
                    sell_icon_scaled = pygame.transform.scale(self.gold_icon, (price_icon_size, price_icon_size))
                    self.screen.blit(sell_text, (sell_x, stats_y + int(self.height * 0.025)))
                    icon_sell_x = sell_x + sell_text.get_width() + 4
                    self.screen.blit(sell_icon_scaled, (icon_sell_x, stats_y + int(self.height * 0.025)))
                else:
                    buy_surf = small_font.render(f"购买价: {item['buy_price']} 💰", True, COLORS['GOLD'])
                    sell_surf = small_font.render(f"出售价: {item['sell_price']} 💰", True, COLORS['LIGHT_GRAY'])
                    self.screen.blit(buy_surf, (buy_x, stats_y))
                    self.screen.blit(sell_surf, (sell_x, stats_y + int(self.height * 0.025)))
            
            btn_y = detail_y + detail_height - int(self.height * 0.18)
            btn_width = int(detail_width * 0.42)
            btn_height = int(self.height * 0.05)
            btn_spacing = int(detail_width * 0.08)
            
            total_btn_width = btn_width * 2 + btn_spacing
            btn_start_x = detail_x + (detail_width - total_btn_width) // 2
            
            btn_left_bg = self.inv_btn_left
            btn_right_bg = self.inv_btn_right
            
            if item.get('type') == 'consumable':
                use_rect = pygame.Rect(btn_start_x, btn_y, btn_width, btn_height)
                self.buttons.append({
                    'action': 'inventory_use',
                    'rect': use_rect,
                })
                if btn_left_bg:
                    btn_left_scaled = pygame.transform.scale(btn_left_bg, (btn_width, btn_height))
                    self.screen.blit(btn_left_scaled, (btn_start_x, btn_y))
                else:
                    pygame.draw.rect(self.screen, COLORS['HP_GREEN'], use_rect)
                pygame.draw.rect(self.screen, COLORS['WHITE'], use_rect, 1)
                use_surf = font.render("使用", True, COLORS['WHITE'])
                self.screen.blit(use_surf, use_surf.get_rect(center=use_rect.center))
            
            if item.get('type') == 'equipment':
                equip_rect = pygame.Rect(btn_start_x, btn_y, btn_width, btn_height)
                self.buttons.append({
                    'action': 'inventory_equip',
                    'rect': equip_rect,
                })
                if btn_left_bg:
                    btn_left_scaled = pygame.transform.scale(btn_left_bg, (btn_width, btn_height))
                    self.screen.blit(btn_left_scaled, (btn_start_x, btn_y))
                else:
                    pygame.draw.rect(self.screen, COLORS['BLUE'], equip_rect)
                pygame.draw.rect(self.screen, COLORS['WHITE'], equip_rect, 1)
                equip_surf = font.render("装备", True, COLORS['WHITE'])
                self.screen.blit(equip_surf, equip_surf.get_rect(center=equip_rect.center))
            
            discard_rect = pygame.Rect(btn_start_x + btn_width + btn_spacing, btn_y, btn_width, btn_height)
            self.buttons.append({
                'action': 'inventory_discard',
                'rect': discard_rect,
            })
            if btn_right_bg:
                btn_right_scaled = pygame.transform.scale(btn_right_bg, (btn_width, btn_height))
                self.screen.blit(btn_right_scaled, (btn_start_x + btn_width + btn_spacing, btn_y))
            else:
                pygame.draw.rect(self.screen, COLORS['RED'], discard_rect)
            pygame.draw.rect(self.screen, COLORS['WHITE'], discard_rect, 1)
            discard_surf = font.render("丢弃", True, COLORS['WHITE'])
            self.screen.blit(discard_surf, discard_surf.get_rect(center=discard_rect.center))
        else:
            empty_surf = font.render("请选择物品", True, COLORS['GRAY'])
            empty_rect = empty_surf.get_rect(center=(detail_x + detail_width // 2, detail_y + detail_height // 2))
            self.screen.blit(empty_surf, empty_rect)
        
        if total_items == 0:
            empty_surf = font.render("背包为空", True, COLORS['GRAY'])
            empty_rect = empty_surf.get_rect(center=(grid_left + grid_width // 2, grid_top + grid_height // 2))
            self.screen.blit(empty_surf, empty_rect)
        
        hint_surf = small_font.render("[↑↓←→] 选择  [1] 使用/装备  [D] 丢弃  [F] 筛选  [ESC] 返回", True, COLORS['WHITE'])
        hint_rect = hint_surf.get_rect(center=(self.width // 2, self.height - int(self.height * 0.05)))
        self.screen.blit(hint_surf, hint_rect)

    def render(self, game_state, delta_time=0, fps=0):
        """完整渲染一帧"""
        self.buttons = []
        if game_state.state == 'main_menu':
            self.draw_main_menu(game_state.main_menu_selection)
            return
        
        if game_state.state == 'settings':
            self.draw_settings(game_state)
            return
        
        if game_state.state == 'class_select':
            self.draw_class_select(game_state.selected_class)
            return
        
        if game_state.state == 'pause_menu':
            self.draw_background()
            if game_state.player:
                self.draw_top_bar(game_state.player, game_state.current_enemy, game_state)
                self.draw_battle_area(game_state.player, game_state.current_enemy, game_state, delta_time)
                self.draw_log_area(game_state)
                self.draw_action_bar(game_state)
            self.draw_pause_menu(game_state)
            return
        
        if game_state.active_menu == 'equipment':
            self.draw_equipment_screen(game_state)
            return
        
        if game_state.state == 'inventory':
            self.draw_background()
            if game_state.player:
                self.draw_top_bar(game_state.player, game_state.current_enemy, game_state)
                self.draw_battle_area(game_state.player, game_state.current_enemy, game_state, delta_time)
                self.draw_log_area(game_state)
            self.draw_inventory_screen(game_state)
            return
        
        if game_state.state == 'shop':
            self.draw_background()
            if game_state.player:
                self.draw_top_bar(game_state.player, None, game_state)
                self.draw_log_area(game_state)
            self.draw_shop_screen(game_state)
            return
        
        self.draw_background()
        self.draw_top_bar(game_state.player, game_state.current_enemy, game_state)
        self.draw_battle_area(game_state.player, game_state.current_enemy, game_state, delta_time)
        self.draw_log_area(game_state)
        self.draw_action_bar(game_state)
        
        if game_state.settings.get('show_fps', False):
            self.draw_fps(fps)
        
        if game_state.game_over:
            self.draw_game_over(game_state)

def get_char_image(player):
    char_class = player.char_class.lower()
    class_image_map = {
        'warrior': '008_card_0.png',
        'mage': '042_card_0.png',
        'archer': '076_card_1.png',
        'priest': '106_card_1.png',
    }
    class_filename = class_image_map.get(char_class, f'{char_class}.png')
    search_paths = [
        os.path.join(PATHS['CHARACTERS'], class_filename),
        os.path.join(PATHS['CHARACTERS'], 'frames', class_filename),
        os.path.join(PATHS['CHARACTERS'], char_class, class_filename),
        os.path.join(PATHS['CHARACTERS'], 'player', class_filename),
    ]
    
    for class_image_path in search_paths:
        if os.path.exists(class_image_path):
            try:
                return pygame.image.load(class_image_path).convert_alpha()
            except:
                pass
    return None

def get_attribute_name(attr):
    attr_map = {
        'attack': '攻击力',
        'defense': '防御力',
        'max_hp': '最大生命',
        'max_mp': '最大魔力',
        'speed': '速度',
    }
    return attr_map.get(attr, attr)

def get_class_image(char_class):
    char_class = char_class.lower()
    if char_class in _image_cache:
        return _image_cache[char_class]
    
    class_image_map = {
        'warrior': '008_card_0.png',
        'mage': '042_card_0.png',
        'archer': '076_card_1.png',
        'priest': '106_card_1.png',
    }
    class_filename = class_image_map.get(char_class, f'{char_class}.png')
    search_paths = [
        os.path.join(PATHS['CHARACTERS'], class_filename),
        os.path.join(PATHS['CHARACTERS'], 'frames', class_filename),
        os.path.join(PATHS['CHARACTERS'], char_class, class_filename),
        os.path.join(PATHS['CHARACTERS'], 'player', class_filename),
    ]
    
    for class_image_path in search_paths:
        if os.path.exists(class_image_path):
            try:
                img = pygame.image.load(class_image_path).convert_alpha()
                _image_cache[char_class] = img
                return img
            except:
                pass
    _image_cache[char_class] = None
    return None
