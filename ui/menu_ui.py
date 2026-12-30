# menu_ui.py
import pygame
import os
import math
from settings import *
from utils import get_font, draw_health_bar, wrap_text, get_ui_scale
from resources import resource_manager, scale_contain
from character import CLASSES
from . import get_class_image


class MenuUIMixin:
    def draw_game_over(self, game_state):
        """绘制游戏结束画面"""
        self.overlay.set_alpha(240)
        self.overlay.fill(COLORS['OVERLAY'])
        self.screen.blit(self.overlay, (0, 0))

        panel_width = int(self.width * 0.35)
        panel_height = int(self.height * 0.50)
        panel_x = self.width // 2 - panel_width // 2
        panel_y = self.height // 2 - panel_height // 2

        panel_bg = self.gameover_panel_bg

        if panel_bg:
            panel_bg_scaled = pygame.transform.scale(panel_bg, (panel_width, panel_height))
            self.screen.blit(panel_bg_scaled, (panel_x, panel_y))
        else:
            pygame.draw.rect(self.screen, COLORS['PANEL_LIGHT'], (panel_x, panel_y, panel_width, panel_height))

        pygame.draw.rect(self.screen, COLORS['DARK_GRAY'], (panel_x, panel_y, panel_width, panel_height), 2)

        title_font = get_font('TITLE')
        title_surf = title_font.render("游戏结束", True, COLORS['RED'])
        title_rect = title_surf.get_rect(center=(self.width // 2, panel_y + int(panel_height * 0.08)))
        self.screen.blit(title_surf, title_rect)

        font = get_font('MEDIUM')
        small_font = get_font('SMALL')

        row_spacing = max(font.get_height(), small_font.get_height()) + 8
        stats_y = panel_y + int(panel_height * 0.20)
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

            stats_y += row_spacing

        try:
            from rebirth import can_rebirth, calculate_rebirth_points
            if can_rebirth(game_state):
                points = calculate_rebirth_points(game_state)
                rebirth_surf = small_font.render(f"[T] 转生（获得 {points} 转生点）", True, COLORS['ATK_UP'])
                self.screen.blit(rebirth_surf, (panel_x + int(panel_width * 0.15), stats_y))
                stats_y += small_font.get_height() + 6
        except Exception:
            pass

        if game_state.game_mode != 'normal':
            try:
                from game_modes import GameRecordManager, calculate_score
                rm = GameRecordManager.get()
                if game_state.game_mode == 'endless':
                    rec = rm.get_endless_records()
                    rec_surf = small_font.render(f"无尽记录: 最高{rec.get('max_floor', 0)}层 | 最高击杀{rec.get('max_kills', 0)}", True, (255, 215, 0))
                    self.screen.blit(rec_surf, (panel_x + int(panel_width * 0.15), stats_y))
                    stats_y += small_font.get_height() + 6
                elif game_state.game_mode == 'daily':
                    score = calculate_score(game_state)
                    dc = rm.get_daily_challenge()
                    score_surf = small_font.render(f"本次分数: {score} | 最佳: {dc.get('best_score', 0)}", True, COLORS['DEF_UP'])
                    self.screen.blit(score_surf, (panel_x + int(panel_width * 0.15), stats_y))
                    stats_y += small_font.get_height() + 6
                elif game_state.game_mode == 'chaos':
                    rec = rm.get_chaos_records()
                    rec_surf = small_font.render(f"混沌记录: 最高{rec.get('max_floor', 0)}层 | 本次到达{game_state.dungeon_floor}层", True, (200, 140, 255))
                    self.screen.blit(rec_surf, (panel_x + int(panel_width * 0.15), stats_y))
                    stats_y += small_font.get_height() + 6
            except Exception:
                pass

        btn_height = int(self.height * 0.06)
        btn_y = max(stats_y + 12, panel_y + panel_height - int(panel_height * 0.16))
        btn_width = int(panel_width * 0.55)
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
        self.buttons.append({
            'action': 'game_restart',
            'rect': pygame.Rect(btn_x, btn_y, btn_width, btn_height),
        })

    def draw_class_select(self, selected_index, game_state=None):
        """绘制职业选择界面(未解锁职业灰显并标注, 不可选择)"""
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

        from rebirth import is_class_unlocked, get_class_unlock_info
        btn_height = int(total_height / len(class_keys)) - 10
        btn_spacing = 10

        for i, key in enumerate(class_keys):
            class_data = CLASSES[key]
            btn_y = panel_y + i * (btn_height + btn_spacing)

            unlocked = is_class_unlocked(game_state, key) if game_state is not None else True
            is_selected = (i == selected_index) and unlocked

            # 未解锁职业不注册点击按钮, 避免鼠标选中
            if unlocked:
                self.buttons.append({
                    'action': f'class_select_{key}',
                    'rect': pygame.Rect(left_x, btn_y, left_width, btn_height),
                })

            if btn_bg and unlocked:
                btn_scaled = pygame.transform.scale(btn_bg, (left_width, btn_height))
                if is_selected:
                    btn_scaled.set_alpha(255)
                else:
                    btn_scaled.set_alpha(180)
                self.screen.blit(btn_scaled, (left_x, btn_y))
            else:
                if unlocked:
                    bg_color = COLORS['SELECTED_BG'] if is_selected else COLORS['SLOT_BG_ALT']
                else:
                    bg_color = (42, 42, 52)
                pygame.draw.rect(self.screen, bg_color, (left_x, btn_y, left_width, btn_height))

            if unlocked:
                name_surf = font.render(class_data['name'], True, COLORS['GOLD'] if is_selected else COLORS['WHITE'])
                name_rect = name_surf.get_rect(center=(left_x + left_width // 2, btn_y + btn_height // 2))
                self.screen.blit(name_surf, name_rect)
            else:
                # 未解锁职业: 名称灰显, 下方标注未解锁
                name_surf = font.render(class_data['name'], True, (120, 120, 132))
                name_rect = name_surf.get_rect(center=(left_x + left_width // 2, btn_y + btn_height // 2 - small_font.get_height() // 2 - 2))
                self.screen.blit(name_surf, name_rect)
                lock_surf = small_font.render("未解锁", True, (200, 110, 110))
                lock_rect = lock_surf.get_rect(center=(left_x + left_width // 2, name_rect.bottom + small_font.get_height() // 2 + 2))
                self.screen.blit(lock_surf, lock_rect)

        if card_bg:
            card_scaled = pygame.transform.scale(card_bg, (middle_width, total_height))
            self.screen.blit(card_scaled, (middle_x, panel_y))
        else:
            pygame.draw.rect(self.screen, COLORS['PANEL_LIGHT'], (middle_x, panel_y, middle_width, total_height))
            pygame.draw.rect(self.screen, COLORS['DARK_GRAY'], (middle_x, panel_y, middle_width, total_height), 2)

        if selected_index >= 0 and selected_index < len(class_keys):
            selected_key = class_keys[selected_index]
            char_image = get_class_image(selected_key)
            if char_image:
                char_box = pygame.Rect(
                    middle_x + int(middle_width * 0.12), panel_y + int(total_height * 0.10),
                    int(middle_width * 0.76), int(total_height * 0.80))
                self.blit_contained(char_image, char_box, smooth=True)

        if attr_bg:
            attr_scaled = pygame.transform.scale(attr_bg, (right_width, total_height))
            self.screen.blit(attr_scaled, (right_x, panel_y))
        else:
            pygame.draw.rect(self.screen, COLORS['PANEL_LIGHT'], (right_x, panel_y, right_width, total_height))
            pygame.draw.rect(self.screen, COLORS['DARK_GRAY'], (right_x, panel_y, right_width, total_height), 2)

        if selected_index >= 0 and selected_index < len(class_keys):
            selected_key = class_keys[selected_index]
            class_data = CLASSES[selected_key]
            selected_unlocked = is_class_unlocked(game_state, selected_key) if game_state is not None else True
            if not selected_unlocked:
                # 选中未解锁职业时右侧只显示解锁条件
                unlock = get_class_unlock_info(selected_key)
                need = unlock['count'] if unlock else 2
                lock_name = title_font.render(class_data['name'], True, (150, 150, 162))
                self.screen.blit(lock_name, (right_x + 20, panel_y + 20))
                lock_y = panel_y + 20 + lock_name.get_height() + 12
                for line in (f"该职业尚未解锁", f"需要完成 {need} 次转生后解锁"):
                    lock_surf = small_font.render(line, True, (220, 140, 140))
                    self.screen.blit(lock_surf, (right_x + 20, lock_y))
                    lock_y += small_font.get_height() + 6
                hint_surf = font.render("[↑↓] 选择职业  [Enter] 确认", True, COLORS['WHITE'])
                hint_rect = hint_surf.get_rect(center=(self.width // 2, self.height - int(self.height * 0.06)))
                self.screen.blit(hint_surf, hint_rect)
                return

            name_surf = title_font.render(class_data['name'], True, COLORS['GOLD'])
            name_y = panel_y + 20
            self.screen.blit(name_surf, (right_x + 20, name_y))

            desc_lines = wrap_text(class_data['description'], small_font, right_width - 40)
            desc_y = name_y + name_surf.get_height() + 6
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

            stats_y = desc_y + 10
            for text, color in stats_text:
                stat_surf = small_font.render(text, True, color)
                self.screen.blit(stat_surf, (right_x + 20, stats_y))
                stats_y += small_font.get_height() + 4

        hint_surf = font.render("[↑↓] 选择职业  [Enter] 确认", True, COLORS['WHITE'])
        hint_rect = hint_surf.get_rect(center=(self.width // 2, self.height - int(self.height * 0.06)))
        self.screen.blit(hint_surf, hint_rect)

    def draw_ending(self, game_state):
        """绘制通关结局/真结局界面"""
        from data.classes import CLASSES

        is_true = (getattr(game_state, 'ending_type', None) == 'true')
        self.screen.fill((16, 10, 32) if is_true else COLORS['BG_COLOR'])
        self.overlay.set_alpha(200 if is_true else 170)
        self.overlay.fill((10, 10, 20))
        self.screen.blit(self.overlay, (0, 0))

        border_color = (255, 215, 120) if is_true else COLORS['GOLD']
        pygame.draw.rect(self.screen, border_color,
                         (int(self.width * 0.06), int(self.height * 0.06),
                          self.width - int(self.width * 0.12), self.height - int(self.height * 0.12)), 3)

        title_font = get_font('TITLE')
        font = get_font('MEDIUM')
        small_font = get_font('SMALL')

        title_text = "真结局 · 轮回的终章" if is_true else "通关结局 · 黎明之前"
        title_color = (255, 230, 150) if is_true else COLORS['GOLD']
        title_surf = title_font.render(title_text, True, title_color)
        title_rect = title_surf.get_rect(center=(self.width // 2, int(self.height * 0.15)))
        self.screen.blit(title_surf, title_rect)

        subtitle_text = "★ 真结局达成 ★" if is_true else "守关者已倒下，冒险暂告一段落"
        subtitle_surf = font.render(subtitle_text, True, (220, 200, 255) if is_true else COLORS['LIGHT_GRAY'])
        subtitle_rect = subtitle_surf.get_rect(center=(self.width // 2, int(self.height * 0.22)))
        self.screen.blit(subtitle_surf, subtitle_rect)

        if is_true:
            story = [
                "当守关者倒下的那一刻，你听见了来自灵魂深处的回响——",
                "三度轮回的记忆如潮水般涌来：每一次倒下、每一次重生，都是你亲手写下的命运。",
                "地牢的尽头并非终点，而是轮回的起点。你终于明白，束缚这个世界的是古老的契约。",
                "你举起武器，将前世的执念化作光芒，斩断了循环的锁链。",
                "黎明破晓，地牢崩塌。这一次，你终于走出了轮回，迎向没有终点的自由。",
            ]
        else:
            story = [
                "你击败了盘踞地牢深处的守关者，地牢的阴霾暂时散去。",
                "勇者的名字被吟游诗人传唱，但关于地牢最深处的秘密，仍无人知晓……",
                "（据说，经历 3 次转生轮回的勇者，将窥见命运的真相。）",
            ]

        panel_width = int(self.width * 0.78)
        story_y = int(self.height * 0.29)
        max_lines = max(1, int(self.height * 0.42) // (font.get_height() + 8))
        drawn = 0
        line_color = (240, 230, 255) if is_true else COLORS['WHITE']
        for para in story:
            for line in wrap_text(para, font, panel_width):
                if drawn >= max_lines:
                    break
                line_surf = font.render(line, True, line_color)
                line_rect = line_surf.get_rect(center=(self.width // 2, story_y))
                self.screen.blit(line_surf, line_rect)
                story_y += font.get_height() + 8
                drawn += 1
            story_y += 6
            if drawn >= max_lines:
                break

        # 通关信息
        player = game_state.player
        class_key = getattr(player, 'char_class', 'warrior') if player else 'warrior'
        class_name = (player.get_class_display_name() if player is not None and hasattr(player, 'get_class_display_name')
                      else CLASSES.get(class_key, {}).get('name', class_key))
        info = f"通关层数: 第{game_state.dungeon_floor}层   职业: {class_name}   转生次数: {getattr(game_state, 'rebirth_count', 0)}"
        info_surf = small_font.render(info, True, COLORS['LIGHT_GRAY'])
        info_rect = info_surf.get_rect(center=(self.width // 2, int(self.height * 0.73)))
        self.screen.blit(info_surf, info_rect)

        # 继续按钮
        btn_width = int(self.width * 0.24)
        btn_height = int(self.height * 0.07)
        btn_x = self.width // 2 - btn_width // 2
        btn_y = int(self.height * 0.78)
        btn_rect = pygame.Rect(btn_x, btn_y, btn_width, btn_height)
        self.buttons.append({'action': 'ending_continue', 'rect': btn_rect})
        if self.button_bg:
            btn_scaled = pygame.transform.scale(self.button_bg, (btn_width, btn_height))
            btn_scaled.set_alpha(255)
            self.screen.blit(btn_scaled, (btn_x, btn_y))
        else:
            pygame.draw.rect(self.screen, (70, 70, 110), btn_rect)
            pygame.draw.rect(self.screen, border_color, btn_rect, 2)
        btn_text = font.render("继续冒险", True, COLORS['GOLD'])
        btn_text_rect = btn_text.get_rect(center=btn_rect.center)
        self.screen.blit(btn_text, btn_text_rect)

        hint_surf = small_font.render("[Enter / 空格] 继续冒险", True, COLORS['LIGHT_GRAY'])
        hint_rect = hint_surf.get_rect(center=(self.width // 2, int(self.height * 0.90)))
        self.screen.blit(hint_surf, hint_rect)

    def draw_pause_menu(self, game_state):
        """绘制ESC暂停菜单（按字体与窗口高度自适应布局，避免底部溢出）"""
        scale = get_ui_scale()
        self.overlay.set_alpha(190)
        self.overlay.fill(COLORS['PANEL_DARK'])
        self.screen.blit(self.overlay, (0, 0))

        title_font = get_font('TITLE')
        option_font = get_font('LARGE')
        info_font = get_font('MEDIUM')
        small_font = get_font('SMALL')

        title_surf = title_font.render("游戏暂停", True, COLORS['GOLD'])
        title_rect = title_surf.get_rect(center=(self.width // 2, int(self.height * 0.075)))
        self.screen.blit(title_surf, title_rect)

        menu_options = [
            ('继续游戏', 'continue'),
            ('保存游戏', 'save'),
            ('读取游戏', 'load'),
            ('成就列表', 'achievement'),
            ('玩家状态', 'status'),
            ('游戏设置', 'settings'),
            ('返回主菜单', 'main_menu'),
            ('退出游戏', 'quit'),
        ]

        menu_width = int(self.width * 0.3)
        menu_x = self.width // 2 - menu_width // 2
        menu_height = max(int(self.height * 0.058), option_font.get_height() + int(12 * scale))
        menu_gap = max(int(self.height * 0.011), int(6 * scale))

        # 底部区域: 提示行 + 信息面板, 自下而上定位, 保证不超出屏幕
        hint_text = "[↑↓] 选择  [Enter] 确认  [ESC] 返回"
        hint_h = small_font.get_height()
        hint_center_y = self.height - int(14 * scale) - hint_h // 2

        panel_width = int(self.width * 0.4)
        panel_height = max(int(self.height * 0.10),
                           info_font.get_height() + small_font.get_height() + int(24 * scale))
        panel_x = self.width // 2 - panel_width // 2
        panel_y = hint_center_y - hint_h // 2 - int(12 * scale) - panel_height

        # 菜单整体在标题与信息面板之间居中
        menu_total_h = len(menu_options) * menu_height + (len(menu_options) - 1) * menu_gap
        area_top = title_rect.bottom + int(10 * scale)
        area_bottom = panel_y - int(10 * scale)
        start_y = max(area_top, area_top + (area_bottom - area_top - menu_total_h) // 2)

        for i, (option_text, option_key) in enumerate(menu_options):
            y = start_y + i * (menu_height + menu_gap)
            is_selected = (i == game_state.pause_menu_selection)

            option_rect = pygame.Rect(menu_x, y, menu_width, menu_height)
            self.buttons.append({
                'action': f'pause_menu_{option_key}',
                'rect': option_rect,
            })

            bg_color = COLORS['HIGHLIGHT_BORDER'] if is_selected else COLORS['PANEL_LIGHT']
            border_color = COLORS['GOLD'] if is_selected else (100, 100, 130)

            pygame.draw.rect(self.screen, bg_color, option_rect)
            pygame.draw.rect(self.screen, border_color, option_rect, 2)

            text_surf = option_font.render(option_text, True, COLORS['WHITE'])
            self.screen.blit(text_surf, text_surf.get_rect(center=option_rect.center))

        if game_state.player:
            panel_surf = pygame.Surface((panel_width, panel_height), pygame.SRCALPHA)
            panel_surf.fill((30, 28, 55, 180))
            self.screen.blit(panel_surf, (panel_x, panel_y))
            pygame.draw.rect(self.screen, (100, 100, 130), (panel_x, panel_y, panel_width, panel_height), 1)

            info_text = f"玩家: {game_state.player.name} Lv.{game_state.player.level}"
            info_surf = info_font.render(info_text, True, COLORS['LIGHT_GRAY'])
            info_y = panel_y + int(panel_height * 0.30)
            self.screen.blit(info_surf, info_surf.get_rect(center=(self.width // 2, info_y)))

            stat_parts = [
                (f"HP: {game_state.player.hp}/{game_state.player.max_hp}", COLORS['HP_GREEN']),
                (f"MP: {game_state.player.mp}/{game_state.player.max_mp}", COLORS['MP_BLUE']),
                (f"金币: {game_state.player.gold}", COLORS['GOLD']),
            ]
            stat_surfs = [small_font.render(t, True, c) for t, c in stat_parts]
            gap = int(24 * scale)
            total_w = sum(s.get_width() for s in stat_surfs) + gap * (len(stat_surfs) - 1)
            sx = self.width // 2 - total_w // 2
            stats_y = panel_y + int(panel_height * 0.68)
            for s in stat_surfs:
                self.screen.blit(s, s.get_rect(midleft=(sx, stats_y)))
                sx += s.get_width() + gap

        hint_surf = small_font.render(hint_text, True, COLORS['WHITE'])
        self.screen.blit(hint_surf, hint_surf.get_rect(center=(self.width // 2, hint_center_y)))

    def _draw_main_menu_records(self, game_state, font, small_font):
        """主菜单右侧: 展示无尽/混沌/每日挑战最佳与近期记录。"""
        try:
            from game_modes import (GameRecordManager, MODE_DISPLAY_NAMES,
                                    RESULT_DISPLAY_NAMES)
            rm = GameRecordManager.get()
            endless = rm.get_endless_records()
            chaos = rm.get_chaos_records()
            daily_all = rm.records.get('daily', {})
            lifetime = rm.get_lifetime_records()
            history = rm.get_run_history(3)
        except Exception:
            return
        today = rm.get_today_str()
        today_data = daily_all.get(today, {}) if daily_all else {}
        recent = sorted(daily_all.items(), key=lambda kv: kv[0], reverse=True)[:3]

        panel_w = int(self.width * 0.28)
        panel_x = self.width - panel_w - int(self.width * 0.04)
        panel_y = int(self.height * 0.30)
        line_h = small_font.get_height() + int(6 * get_ui_scale())

        lines = []
        # 生涯累计统计
        lines.append((
            f"生涯: 击杀{lifetime.get('kills', 0)} BOSS{lifetime.get('bosses', 0)} "
            f"最深层{lifetime.get('max_floor', 0)}", (255, 230, 160)))
        lines.append((
            f"  连击{lifetime.get('max_combo', 0)} 无伤{lifetime.get('best_no_hit_streak', 0)} "
            f"对局{lifetime.get('runs', 0)}", (230, 210, 170)))
        # 各模式最佳
        if endless.get('runs', 0) > 0 or endless.get('max_floor', 0) > 0:
            lines.append((f"无尽: {endless.get('max_floor', 0)}层 / 击杀{endless.get('max_kills', 0)}", (255, 180, 80)))
        else:
            lines.append(("无尽: 暂无记录", COLORS['GRAY']))
        if chaos.get('runs', 0) > 0 or chaos.get('max_floor', 0) > 0:
            lines.append((f"混沌: 最高{chaos.get('max_floor', 0)}层", (200, 140, 255)))
        else:
            lines.append(("混沌: 暂无记录", COLORS['GRAY']))
        if today_data:
            lines.append((f"今日每日: {today_data.get('score', 0)}分 / {today_data.get('floor', 0)}层", (100, 200, 255)))
        else:
            lines.append(("今日每日: 未挑战", COLORS['GRAY']))
        lines.append(("近期每日挑战:", COLORS['LIGHT_GRAY']))
        if recent:
            for day, rec in recent:
                lines.append((f"  {day[5:]}: {rec.get('score', 0)}分 ({rec.get('floor', 0)}层)", COLORS['LIGHT_GRAY']))
        else:
            lines.append(("  暂无记录", COLORS['GRAY']))
        lines.append(("近期对局:", COLORS['LIGHT_GRAY']))
        if history:
            for entry in history:
                mode_name = MODE_DISPLAY_NAMES.get(entry.get('mode'), entry.get('mode', ''))
                result_name = RESULT_DISPLAY_NAMES.get(entry.get('result'), entry.get('result', ''))
                lines.append((
                    f"  {mode_name} {entry.get('floor', 0)}层 {entry.get('kills', 0)}杀 {result_name}",
                    (190, 200, 220)))
        else:
            lines.append(("  暂无记录", COLORS['GRAY']))

        panel_h = int(self.height * 0.06) + line_h * len(lines) + int(self.height * 0.02)
        panel = pygame.Surface((panel_w, panel_h), pygame.SRCALPHA)
        panel.fill((20, 20, 38, 185))
        self.screen.blit(panel, (panel_x, panel_y))
        pygame.draw.rect(self.screen, (110, 100, 150), (panel_x, panel_y, panel_w, panel_h), 1)

        title = font.render("最佳记录", True, COLORS['GOLD'])
        self.screen.blit(title, title.get_rect(midtop=(panel_x + panel_w // 2, panel_y + int(8 * get_ui_scale()))))

        y = panel_y + int(self.height * 0.055)
        pad = int(14 * get_ui_scale())
        for text, color in lines:
            surf = small_font.render(text, True, color)
            self.screen.blit(surf, (panel_x + pad, y))
            y += line_h

    def draw_main_menu(self, selected_index, game_state=None):
        """绘制游戏主菜单(混沌模式按转生解锁状态动态显示)"""
        if self.main_menu_bg and hasattr(self, 'main_menu_bg_scaled'):
            self.screen.blit(self.main_menu_bg_scaled, (0, 0))
        else:
            self.screen.fill(COLORS['BG_COLOR'])

        self.overlay.set_alpha(140)
        self.overlay.fill((10, 10, 20))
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

        try:
            from game_modes import get_main_menu_options
            menu_options = get_main_menu_options(game_state)
        except Exception:
            menu_options = [
                ('开始游戏', 'start'),
                ('无尽模式', 'endless'),
                ('每日挑战', 'daily'),
                ('新手教程', 'tutorial'),
                ('游戏设置', 'settings'),
                ('退出游戏', 'quit'),
            ]

        menu_width = int(self.width * 0.22)
        # 7项(解锁混沌模式)时压缩行高与间距, 避免与底部版本号/提示重叠
        if len(menu_options) > 6:
            menu_height = int(self.height * 0.064)
            menu_gap = int(self.height * 0.014)
            start_y = int(self.height * 0.28)
        else:
            menu_height = int(self.height * 0.072)
            menu_gap = int(self.height * 0.018)
            start_y = int(self.height * 0.30)
        menu_x = self.width // 2 - menu_width // 2

        for i, (option_text, option_key) in enumerate(menu_options):
            y = start_y + i * (menu_height + menu_gap)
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
                bg_color = (70, 70, 110) if is_selected else COLORS['SLOT_BG_ALT']
                border_color = COLORS['GOLD'] if is_selected else (100, 100, 130)
                pygame.draw.rect(self.screen, bg_color, (menu_x, y, menu_width, menu_height))
                pygame.draw.rect(self.screen, border_color, (menu_x, y, menu_width, menu_height), 2)

            text_color = COLORS['GOLD'] if is_selected else COLORS['WHITE']
            text_surf = font.render(option_text, True, text_color)
            text_rect = text_surf.get_rect(center=(self.width // 2, y + menu_height // 2))
            self.screen.blit(text_surf, text_rect)

        if game_state is not None:
            self._draw_main_menu_records(game_state, get_font('MEDIUM'), get_font('SMALL'))

        version_font = get_font('SMALL')
        version_surf = version_font.render("v1.0.0", True, COLORS['LIGHT_GRAY'])
        version_rect = version_surf.get_rect(center=(self.width // 2, self.height - int(self.height * 0.14)))
        self.screen.blit(version_surf, version_rect)

        hint_surf = font.render("[↑↓] 选择  [Enter] 确认", True, COLORS['WHITE'])
        hint_rect = hint_surf.get_rect(center=(self.width // 2, self.height - int(self.height * 0.08)))
        self.screen.blit(hint_surf, hint_rect)

    def draw_tutorial(self, game_state):
        """绘制新手教程界面（分步引导）"""
        from tutorial import get_tutorial_step, get_total_steps
        self.screen.fill(COLORS['BG_COLOR'])

        total = get_total_steps()
        step_idx = getattr(game_state, 'tutorial_step', 0)
        step = get_tutorial_step(step_idx)
        if step is None:
            game_state.state = 'main_menu'
            return

        # 绘制装饰边框
        pygame.draw.rect(self.screen, COLORS['DARK_GRAY'], (int(self.width * 0.08), int(self.height * 0.1),
            self.width - int(self.width * 0.16), self.height - int(self.height * 0.2)), 3)

        # 进度条
        progress_width = self.width - int(self.width * 0.16)
        progress_x = int(self.width * 0.08)
        progress_y = int(self.height * 0.13)
        pygame.draw.rect(self.screen, COLORS['DARK_GRAY'],
                         (progress_x, progress_y, progress_width, 8))
        fill_w = int(progress_width * (step_idx + 1) / total)
        pygame.draw.rect(self.screen, COLORS['GOLD'],
                         (progress_x, progress_y, fill_w, 8))

        title_font = get_font('TITLE')
        title_surf = title_font.render(step['title'], True, COLORS['GOLD'])
        title_rect = title_surf.get_rect(center=(self.width // 2, int(self.height * 0.22)))
        self.screen.blit(title_surf, title_rect)

        # 教程正文
        font = get_font('MEDIUM')
        content_lines = step['content'].split('\n')
        start_y = int(self.height * 0.32)
        for line in content_lines:
            line_surf = font.render(line, True, COLORS['WHITE'])
            line_rect = line_surf.get_rect(x=int(self.width * 0.15), y=start_y)
            self.screen.blit(line_surf, line_rect)
            start_y += font.get_height() + 6

        # 步骤计数
        step_font = get_font('SMALL')
        step_surf = step_font.render(f"第 {step_idx + 1} / {total} 步", True, COLORS['LIGHT_GRAY'])
        self.screen.blit(step_surf, (int(self.width * 0.08), int(self.height * 0.16)))

        # 底部按钮(上移避免与底部提示行重叠, 并保持在装饰边框内)
        bottom_y = self.height - int(self.height * 0.20)
        btn_w = int(self.width * 0.18)
        btn_h = int(self.height * 0.06)
        btn_gap = int(self.width * 0.03)
        total_btn_w = btn_w * 3 + btn_gap * 2
        start_x = self.width // 2 - total_btn_w // 2

        # 跳过
        skip_x = start_x
        skip_rect = pygame.Rect(skip_x, bottom_y, btn_w, btn_h)
        pygame.draw.rect(self.screen, COLORS['SLOT_BG_ALT'], skip_rect)
        pygame.draw.rect(self.screen, COLORS['DARK_GRAY'], skip_rect, 2)
        skip_surf = font.render("跳过教程", True, COLORS['LIGHT_GRAY'])
        skip_rect_text = skip_surf.get_rect(center=skip_rect.center)
        self.screen.blit(skip_surf, skip_rect_text)
        self.buttons.append({'action': 'tutorial_skip', 'rect': skip_rect})

        # 上一步
        prev_x = start_x + btn_w + btn_gap
        prev_rect = pygame.Rect(prev_x, bottom_y, btn_w, btn_h)
        prev_disabled = step_idx == 0
        prev_bg = (60, 60, 60) if prev_disabled else COLORS['SLOT_BG_ALT']
        prev_fg = COLORS['GRAY'] if prev_disabled else COLORS['WHITE']
        pygame.draw.rect(self.screen, prev_bg, prev_rect)
        pygame.draw.rect(self.screen, COLORS['DARK_GRAY'], prev_rect, 2)
        prev_surf = font.render("上一步", True, prev_fg)
        prev_rect_text = prev_surf.get_rect(center=prev_rect.center)
        self.screen.blit(prev_surf, prev_rect_text)
        if not prev_disabled:
            self.buttons.append({'action': 'tutorial_prev', 'rect': prev_rect})

        # 下一步
        next_x = start_x + (btn_w + btn_gap) * 2
        next_rect = pygame.Rect(next_x, bottom_y, btn_w, btn_h)
        pygame.draw.rect(self.screen, COLORS['SLOT_BG_ALT'], next_rect)
        pygame.draw.rect(self.screen, COLORS['GOLD'], next_rect, 2)
        next_text = "开始冒险" if step_idx == total - 1 else step.get('next_text', '下一步')
        next_surf = font.render(next_text, True, COLORS['GOLD'])
        next_rect_text = next_surf.get_rect(center=next_rect.center)
        self.screen.blit(next_surf, next_rect_text)
        self.buttons.append({'action': 'tutorial_next', 'rect': next_rect})

        # 提示
        hint_font = get_font('SMALL')
        hint_surf = hint_font.render("[←] 上一步  [→/Enter] 下一步  [ESC] 返回", True, COLORS['WHITE'])
        hint_rect = hint_surf.get_rect(center=(self.width // 2, self.height - int(self.height * 0.08)))
        self.screen.blit(hint_surf, hint_rect)

    def draw_help(self, game_state):
        """绘制帮助文档界面"""
        from tutorial import get_help_document, get_all_help_sections
        self.screen.fill(COLORS['BG_COLOR'])

        pygame.draw.rect(self.screen, COLORS['DARK_GRAY'], (int(self.width * 0.03), int(self.height * 0.04),
            self.width - int(self.width * 0.06), self.height - int(self.height * 0.08)), 3)

        title_font = get_font('TITLE')
        title_surf = title_font.render("帮助文档", True, COLORS['GOLD'])
        title_rect = title_surf.get_rect(center=(self.width // 2, int(self.height * 0.08)))
        self.screen.blit(title_surf, title_rect)

        sections = get_all_help_sections()
        current_section = getattr(game_state, 'help_section', 'game_controls')

        # 左侧目录
        menu_x = int(self.width * 0.06)
        menu_y = int(self.height * 0.15)
        menu_w = int(self.width * 0.22)
        item_h = int(self.height * 0.06)
        for i, (key, name) in enumerate(sections):
            rect = pygame.Rect(menu_x, menu_y + i * (item_h + 6), menu_w, item_h)
            selected = key == current_section
            bg = (70, 70, 110) if selected else COLORS['SLOT_BG_ALT']
            fg = COLORS['GOLD'] if selected else COLORS['WHITE']
            pygame.draw.rect(self.screen, bg, rect)
            pygame.draw.rect(self.screen, COLORS['GOLD'] if selected else (100, 100, 130), rect, 2)
            font = get_font('MEDIUM')
            surf = font.render(name, True, fg)
            self.screen.blit(surf, (rect.x + 10, rect.y + item_h // 2 - surf.get_height() // 2))
            self.buttons.append({'action': f'help_section_{key}', 'rect': rect})

        # 右侧内容
        content_x = int(self.width * 0.32)
        content_y = int(self.height * 0.15)
        content_w = self.width - content_x - int(self.width * 0.06)
        content_h = self.height - content_y - int(self.height * 0.15)
        content_rect = pygame.Rect(content_x, content_y, content_w, content_h)
        pygame.draw.rect(self.screen, (30, 30, 50), content_rect)
        pygame.draw.rect(self.screen, COLORS['DARK_GRAY'], content_rect, 2)

        doc = get_help_document(current_section)
        if doc:
            font = get_font('MEDIUM')
            small_font = get_font('SMALL')
            scale = get_ui_scale()
            heading_y = content_y + int(15 * scale)
            heading = font.render(doc['title'], True, COLORS['GOLD'])
            self.screen.blit(heading, (content_x + 15, heading_y))
            sep_y = heading_y + font.get_height() + int(8 * scale)
            pygame.draw.line(self.screen, COLORS['DARK_GRAY'],
                             (content_x + 15, sep_y),
                             (content_x + content_w - 15, sep_y), 1)
            body_lines = doc['content'].strip().split('\n')
            cy = sep_y + int(12 * scale)
            line_step = font.get_height() + 4
            max_text_w = content_w - 30
            body_bottom = content_y + content_h - int(24 * scale)
            for raw_line in body_lines:
                wrapped = wrap_text(raw_line, font, max_text_w) if raw_line else ['']
                for line in wrapped:
                    if cy + font.get_height() > body_bottom:
                        break
                    surf = font.render(line, True, COLORS['WHITE'])
                    self.screen.blit(surf, (content_x + 15, cy))
                    cy += line_step
                if cy + font.get_height() > body_bottom:
                    break

        hint_font = get_font('SMALL')
        hint_surf = hint_font.render("[↑↓] 选择章节  [Enter] 切换  [ESC/B] 返回", True, COLORS['WHITE'])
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

        # 记录音量滑块的可点击区域, 供鼠标直接定位音量
        self.settings_slider_rect = None
        self.settings_slider_track = None

        # 裁剪到可视区域, 滚动时条目不会越过上下边界压住标题/按钮
        old_clip = self.screen.get_clip()
        self.screen.set_clip(pygame.Rect(0, visible_area_top, self.width, visible_height))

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

            bg_color = (60, 60, 90) if is_selected else COLORS['SLOT_BG_ALT']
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

                try:
                    numeric_value = int(value) if value is not None else 50
                except (ValueError, TypeError):
                    numeric_value = 50

                pygame.draw.rect(self.screen, COLORS['DARK_GRAY'], (slider_x, slider_y, slider_width, slider_height))
                fill_width = int(slider_width * numeric_value / 100)
                pygame.draw.rect(self.screen, COLORS['GOLD'], (slider_x, slider_y, fill_width, slider_height))
                pygame.draw.rect(self.screen, COLORS['WHITE'], (slider_x, slider_y, slider_width, slider_height), 1)

                value_surf = small_font.render(f"{numeric_value}%", True, COLORS['WHITE'])
                self.screen.blit(value_surf, (slider_x + slider_width + int(self.width * 0.01), y + int(self.height * 0.015)))

                if item['key'] == 'sound_volume':
                    self.settings_slider_rect = pygame.Rect(slider_x, y, slider_width, item_height)
                    self.settings_slider_track = (slider_x, slider_width)

            elif item['type'] == 'choice':
                options = item['options']
                if item['key'] == 'text_speed':
                    option_values = ['slow', 'normal', 'fast']
                    current_idx = option_values.index(value) if value in option_values else 1
                    choice_surf = font.render(options[current_idx], True, COLORS['GOLD'])
                elif item['key'] == 'difficulty':
                    # 困难难度需1次转生解锁: 未解锁时显示普通并标注解锁条件
                    from rebirth import is_hard_unlocked
                    hard_unlocked = is_hard_unlocked(game_state)
                    label_map = {'easy': '简单', 'normal': '正常', 'hard': '困难'}
                    shown = value if (value in label_map and (value != 'hard' or hard_unlocked)) else 'normal'
                    choice_text = label_map[shown]
                    if not hard_unlocked:
                        choice_text += " (困难需1次转生)"
                        choice_surf = small_font.render(choice_text, True, COLORS['GOLD'])
                    else:
                        choice_surf = font.render(choice_text, True, COLORS['GOLD'])
                else:
                    option_values = ['easy', 'normal', 'hard']
                    current_idx = option_values.index(value) if value in option_values else 1
                    choice_surf = font.render(options[current_idx], True, COLORS['GOLD'])
                self.screen.blit(choice_surf, (item_x + int(self.width * 0.2), y + int(self.height * 0.015)))

            elif item['type'] == 'screen_size':
                from settings import SCREEN_SIZES
                try:
                    size_idx = int(value) if value is not None else 1
                except (ValueError, TypeError):
                    size_idx = 1
                size_info = SCREEN_SIZES[size_idx] if size_idx < len(SCREEN_SIZES) else SCREEN_SIZES[1]
                if size_info['width'] == 0 and size_info['height'] == 0:
                    size_text = size_info['name']
                else:
                    size_text = f"{size_info['name']} ({size_info['width']}x{size_info['height']})"
                size_surf = font.render(size_text, True, COLORS['GOLD'])
                max_value_w = item_width - int(self.width * 0.2) - int(self.width * 0.025)
                if size_surf.get_width() > max_value_w:
                    # 小分辨率下长文本(如 1080p (1920x1080))改用小号字体, 避免溢出条目框
                    size_surf = small_font.render(size_text, True, COLORS['GOLD'])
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

        self.screen.set_clip(old_clip)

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
        save_color = (70, 70, 110) if game_state.settings_selection == len(settings_items) else COLORS['PANEL_LIGHT']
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
        reset_color = (70, 70, 110) if game_state.settings_selection == len(settings_items) + 1 else COLORS['PANEL_LIGHT']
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
        back_color = (70, 70, 110) if game_state.settings_selection == len(settings_items) + 2 else COLORS['PANEL_LIGHT']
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

            pygame.draw.rect(self.screen, COLORS['PANEL_LIGHT'], (confirm_x, confirm_y, confirm_width, confirm_height))
            pygame.draw.rect(self.screen, COLORS['GOLD'], (confirm_x, confirm_y, confirm_width, confirm_height), 2)

            title_surf = font.render("确认重置设置？", True, COLORS['GOLD'])
            title_rect = title_surf.get_rect(center=(self.width // 2, confirm_y + int(self.height * 0.05)))
            self.screen.blit(title_surf, title_rect)

            desc_surf = small_font.render("所有设置将恢复为默认值", True, COLORS['WHITE'])
            desc_rect = desc_surf.get_rect(center=(self.width // 2, confirm_y + int(self.height * 0.11)))
            self.screen.blit(desc_surf, desc_rect)

            yes_rect = pygame.Rect(self.width // 2 - int(self.width * 0.12), confirm_y + int(self.height * 0.16), int(self.width * 0.08), int(self.height * 0.05))
            no_rect = pygame.Rect(self.width // 2 + int(self.width * 0.04), confirm_y + int(self.height * 0.16), int(self.width * 0.08), int(self.height * 0.05))

            self.buttons.insert(0, {'action': 'reset_confirm_no', 'rect': no_rect})
            self.buttons.insert(0, {'action': 'reset_confirm_yes', 'rect': yes_rect})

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

            pygame.draw.rect(self.screen, COLORS['PANEL_LIGHT'], (confirm_x, confirm_y, confirm_width, confirm_height))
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

            self.buttons.insert(0, {'action': 'unsaved_confirm_cancel', 'rect': cancel_rect})
            self.buttons.insert(0, {'action': 'unsaved_confirm_discard', 'rect': no_rect})
            self.buttons.insert(0, {'action': 'unsaved_confirm_save', 'rect': yes_rect})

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

        # 设置确认弹窗为模态：只保留弹窗自身按钮，禁止点击穿透到底层设置项
        if game_state.reset_confirm:
            self.buttons = [b for b in self.buttons if b['action'].startswith('reset_confirm_')]
        elif game_state.unsaved_changes_confirm:
            self.buttons = [b for b in self.buttons if b['action'].startswith('unsaved_confirm_')]