# game_ui.py
import pygame
import os
import math
from settings import *
from utils import get_font, draw_health_bar, wrap_text, get_ui_scale
from resources import resource_manager


class GameUIMixin:
    def draw_room_select(self, game_state):
        """绘制房间选择界面"""
        self.overlay.set_alpha(200)
        self.overlay.fill(COLORS['OVERLAY'])
        self.screen.blit(self.overlay, (0, 0))

        title_font = get_font('TITLE')
        med_font = get_font('MEDIUM')
        small_font = get_font('SMALL')

        title = title_font.render("选择房间", True, COLORS['GOLD'])
        self.screen.blit(title, title.get_rect(center=(self.width // 2, int(self.height * 0.12))))

        subtitle = small_font.render(f"第 {game_state.dungeon_floor} 层 — 选择你要前往的房间", True, COLORS['LIGHT_GRAY'])
        self.screen.blit(subtitle, subtitle.get_rect(center=(self.width // 2, int(self.height * 0.18))))

        rooms = game_state.room_choices
        if not rooms:
            return

        card_w = int(self.width * 0.22)
        card_h = int(self.height * 0.45)
        gap = int(self.width * 0.02)
        total_w = len(rooms) * card_w + (len(rooms) - 1) * gap
        start_x = (self.width - total_w) // 2
        card_y = int(self.height * 0.25)

        for idx, room in enumerate(rooms):
            x = start_x + idx * (card_w + gap)
            is_selected = (idx == game_state.selected_room_index)
            is_hidden = getattr(room, 'hidden', False)

            bg_color = (50, 50, 80) if is_selected else COLORS['PANEL_MID']
            border_color = room.color if is_selected else (80, 80, 100)
            pygame.draw.rect(self.screen, bg_color, (x, card_y, card_w, card_h))
            pygame.draw.rect(self.screen, border_color, (x, card_y, card_w, card_h), 3 if is_selected else 1)

            # 隐藏房间闪烁效果
            if is_hidden:
                import math
                pulse = 0.5 + 0.5 * math.sin(pygame.time.get_ticks() / 200.0)
                glow_alpha = int(60 + 60 * pulse)
                glow = pygame.Surface((card_w, card_h), pygame.SRCALPHA)
                glow.fill((room.color[0], room.color[1], room.color[2], glow_alpha))
                self.screen.blit(glow, (x, card_y), special_flags=pygame.BLEND_RGBA_ADD)
                lock_font = get_font('SMALL')
                lock_surf = lock_font.render("★ 稀有房间 ★", True, room.color)
                self.screen.blit(lock_surf, lock_surf.get_rect(center=(x + card_w // 2, card_y + 18)))

            self.buttons.append({
                'action': f'room_select_{idx}',
                'rect': pygame.Rect(x, card_y, card_w, card_h),
            })

            icon_surf = title_font.render(room.icon, True, room.color)
            icon_y = card_y + (int(card_h * 0.25) if is_hidden else int(card_h * 0.18))
            self.screen.blit(icon_surf, icon_surf.get_rect(center=(x + card_w // 2, icon_y)))

            name_surf = med_font.render(room.name, True, room.color)
            self.screen.blit(name_surf, name_surf.get_rect(center=(x + card_w // 2, card_y + int(card_h * 0.42) if is_hidden else card_y + int(card_h * 0.35))))

            desc_lines = wrap_text(room.desc, small_font, card_w - 20)
            desc_start = int(card_h * 0.55) if is_hidden else int(card_h * 0.5)
            desc_line_h = small_font.get_height() + 3
            for di, line in enumerate(desc_lines):
                ds = small_font.render(line, True, COLORS['LIGHT_GRAY'])
                self.screen.blit(ds, (x + 10, card_y + desc_start + di * desc_line_h))

            if is_selected:
                arrow = med_font.render("◀", True, COLORS['GOLD'])
                self.screen.blit(arrow, (x - 25, card_y + card_h // 2 - 12))
                arrow2 = med_font.render("▶", True, COLORS['GOLD'])
                self.screen.blit(arrow2, (x + card_w + 10, card_y + card_h // 2 - 12))

        self.draw_footer_hint("[←→] 选择  [Enter/鼠标] 确认", COLORS['WHITE'], reserve_right=False)

    def draw_random_event(self, game_state):
        """绘制随机事件界面"""
        self.overlay.set_alpha(210)
        self.overlay.fill(COLORS['OVERLAY'])
        self.screen.blit(self.overlay, (0, 0))

        title_font = get_font('TITLE')
        med_font = get_font('MEDIUM')
        small_font = get_font('SMALL')

        event = game_state.pending_random_event
        if not event:
            return

        panel_w = int(self.width * 0.5)
        panel_h = int(self.height * 0.65)
        panel_x = (self.width - panel_w) // 2
        panel_y = (self.height - panel_h) // 2

        pygame.draw.rect(self.screen, (40, 35, 60), (panel_x, panel_y, panel_w, panel_h))
        pygame.draw.rect(self.screen, COLORS['GOLD'], (panel_x, panel_y, panel_w, panel_h), 3)

        title = title_font.render(f"【{event.title}】", True, COLORS['GOLD'])
        self.screen.blit(title, title.get_rect(center=(self.width // 2, panel_y + int(panel_h * 0.1))))

        desc_lines = wrap_text(event.desc, med_font, panel_w - 40)
        desc_line_h = med_font.get_height() + 4
        for di, line in enumerate(desc_lines):
            ds = med_font.render(line, True, COLORS['LIGHT_GRAY'])
            self.screen.blit(ds, ds.get_rect(center=(self.width // 2, panel_y + int(panel_h * 0.25) + di * desc_line_h)))

        choice_y = panel_y + int(panel_h * 0.45)
        choice_h = int(panel_h * 0.1)
        choice_w = panel_w - 40
        choice_x = panel_x + 20
        for ci, choice in enumerate(event.choices):
            cy = choice_y + ci * (choice_h + 10)
            is_sel = (ci == game_state.selected_room_index)
            bg = COLORS['SELECTED_BG_ALT'] if is_sel else (50, 45, 70)
            bc = COLORS['GOLD'] if is_sel else (100, 90, 130)
            pygame.draw.rect(self.screen, bg, (choice_x, cy, choice_w, choice_h))
            pygame.draw.rect(self.screen, bc, (choice_x, cy, choice_w, choice_h), 2)

            self.buttons.append({
                'action': f'event_choice_{ci}',
                'rect': pygame.Rect(choice_x, cy, choice_w, choice_h),
            })

            cs = med_font.render(f"{ci + 1}. {choice['text']}", True, COLORS['WHITE'] if is_sel else COLORS['LIGHT_GRAY'])
            self.screen.blit(cs, cs.get_rect(center=(choice_x + choice_w // 2, cy + choice_h // 2)))

        hint = small_font.render("[↑↓/数字键] 选择  [Enter/鼠标] 确认", True, COLORS['GRAY'])
        hint_y = panel_y + panel_h - small_font.get_height() - 6
        self.screen.blit(hint, hint.get_rect(center=(self.width // 2, hint_y + small_font.get_height() // 2)))

    def draw_random_event_result(self, game_state):
        """绘制随机事件结果确认界面（选择生效后停留，避免结果一闪而过）"""
        self.overlay.set_alpha(210)
        self.overlay.fill(COLORS['OVERLAY'])
        self.screen.blit(self.overlay, (0, 0))

        title_font = get_font('TITLE')
        med_font = get_font('MEDIUM')
        small_font = get_font('SMALL')

        panel_w = int(self.width * 0.5)
        panel_h = int(self.height * 0.45)
        panel_x = (self.width - panel_w) // 2
        panel_y = (self.height - panel_h) // 2

        pygame.draw.rect(self.screen, (40, 35, 60), (panel_x, panel_y, panel_w, panel_h))
        pygame.draw.rect(self.screen, (120, 220, 150), (panel_x, panel_y, panel_w, panel_h), 3)

        title = title_font.render(f"【{game_state.event_result_title or '事件结果'}】", True, (120, 220, 150))
        title_rect = title.get_rect(center=(self.width // 2, panel_y + int(panel_h * 0.15)))
        self.screen.blit(title, title_rect)

        # 底部提示行与按钮自下而上排布，避免缩放后重叠/裁切
        scale = get_ui_scale()
        hint_text = "[Enter/空格/ESC/鼠标] 继续"
        hint_h = small_font.get_height()
        hint_center_y = panel_y + panel_h - int(12 * scale) - hint_h // 2
        btn_w, btn_h = int(panel_w * 0.35), max(int(panel_h * 0.14), med_font.get_height() + int(16 * scale))
        btn_x = (self.width - btn_w) // 2
        btn_y = hint_center_y - hint_h // 2 - int(8 * scale) - btn_h

        result_text = game_state.event_result_text or ''
        result_lines = wrap_text(result_text, med_font, panel_w - 60)
        result_line_h = med_font.get_height() + 6
        area_top = title_rect.bottom + int(10 * scale)
        area_bottom = btn_y - int(10 * scale)
        max_lines = max(1, (area_bottom - area_top) // result_line_h)
        if len(result_lines) > max_lines:
            result_lines = result_lines[:max_lines]
            result_lines[-1] = result_lines[-1][:max(1, len(result_lines[-1]) - 1)] + '…'
        total_h = len(result_lines) * result_line_h
        start_y = area_top + max(0, (area_bottom - area_top - total_h) // 2) + result_line_h // 2
        for li, line in enumerate(result_lines):
            rs = med_font.render(line, True, COLORS['WHITE'])
            self.screen.blit(rs, rs.get_rect(center=(self.width // 2, start_y + li * result_line_h)))

        btn_rect = pygame.Rect(btn_x, btn_y, btn_w, btn_h)
        pygame.draw.rect(self.screen, (50, 70, 60), btn_rect, border_radius=6)
        pygame.draw.rect(self.screen, (120, 220, 150), btn_rect, 2, border_radius=6)
        bs = med_font.render("继 续", True, COLORS['WHITE'])
        self.screen.blit(bs, bs.get_rect(center=btn_rect.center))
        self.buttons.append({'action': 'event_result_close', 'rect': btn_rect})

        hint = small_font.render(hint_text, True, COLORS['GRAY'])
        self.screen.blit(hint, hint.get_rect(center=(self.width // 2, hint_center_y)))

    def draw_save_load_screen(self, game_state):
        """绘制存档/读档界面"""
        self.overlay.set_alpha(200)
        self.overlay.fill(COLORS['OVERLAY'])
        self.screen.blit(self.overlay, (0, 0))

        import save_manager

        title_font = get_font('TITLE')
        med_font = get_font('MEDIUM')
        small_font = get_font('SMALL')
        scale = get_ui_scale()

        is_save = (game_state.active_menu == 'save_slot')
        title_text = "存档" if is_save else "读档"
        title_color = COLORS['GOLD'] if is_save else (100, 200, 255)

        title = title_font.render(title_text, True, title_color)
        self.screen.blit(title, title.get_rect(center=(self.width // 2, int(self.height * 0.08))))

        slots, auto_info = save_manager.list_slots()
        selected = getattr(game_state, 'selected_save_slot', 0)

        panel_w = int(self.width * 0.6)
        panel_h = int(self.height * 0.7)
        panel_x = (self.width - panel_w) // 2
        panel_y = int(self.height * 0.15)

        pygame.draw.rect(self.screen, (30, 25, 45), (panel_x, panel_y, panel_w, panel_h))
        pygame.draw.rect(self.screen, title_color, (panel_x, panel_y, panel_w, panel_h), 2)

        slot_h = int(panel_h * 0.18)
        gap = int(panel_h * 0.02)

        all_slots = [auto_info] + list(slots)
        slot_labels = ['自动存档', '槽位1', '槽位2', '槽位3']

        for si, (slot_info, label) in enumerate(zip(all_slots, slot_labels)):
            sy = panel_y + gap + si * (slot_h + gap)
            is_sel = (selected == -1 and si == 0) or (selected == si - 1 and si > 0)

            if is_sel:
                pygame.draw.rect(self.screen, (50, 60, 90), (panel_x + 10, sy, panel_w - 20, slot_h))
                pygame.draw.rect(self.screen, title_color, (panel_x + 10, sy, panel_w - 20, slot_h), 2)
            else:
                pygame.draw.rect(self.screen, COLORS['PANEL_MID'], (panel_x + 10, sy, panel_w - 20, slot_h))
                pygame.draw.rect(self.screen, (80, 80, 100), (panel_x + 10, sy, panel_w - 20, slot_h), 1)

            self.buttons.append({
                'action': f'slot_select_{-1 if si == 0 else si - 1}',
                'rect': pygame.Rect(panel_x + 10, sy, panel_w - 20, slot_h),
            })

            label_color = title_color if is_sel else COLORS['WHITE']
            label_s = med_font.render(f"{'● ' if is_sel else ''}{label}", True, label_color)
            label_y = sy + int(6 * scale)
            self.screen.blit(label_s, (panel_x + 25, label_y))

            if slot_info:
                info_text = (f"等级 {slot_info['level']}  |  "
                             f"{slot_info.get('class_display_name') or slot_info['class_name']}  |  "
                             f"第{slot_info['floor']}层  |  "
                             f"金币{slot_info['gold']}  |  "
                             f"击杀{slot_info['kills']}")
                info_y = label_y + med_font.get_height() + int(2 * scale)
                info_s = small_font.render(info_text, True, COLORS['LIGHT_GRAY'])
                self.screen.blit(info_s, (panel_x + 25, info_y))

                time_text = f"保存于 {slot_info.get('saved_at', '未知时间')}"
                time_y = info_y + small_font.get_height() + int(2 * scale)
                time_s = small_font.render(time_text, True, COLORS['GRAY'])
                self.screen.blit(time_s, (panel_x + 25, time_y))
            else:
                empty_s = small_font.render("（空槽位）", True, COLORS['GRAY'])
                self.screen.blit(empty_s, (panel_x + 25, sy + slot_h - small_font.get_height() - int(10 * scale)))

        btn_y = panel_y + panel_h - int(panel_h * 0.12)
        btn_w = int(panel_w * 0.3)
        btn_h = int(panel_h * 0.08)
        btn_x = panel_x + (panel_w - btn_w) // 2
        pygame.draw.rect(self.screen, (80, 60, 30) if is_save else (30, 50, 80), (btn_x, btn_y, btn_w, btn_h))
        pygame.draw.rect(self.screen, title_color, (btn_x, btn_y, btn_w, btn_h), 2)
        btn_action = 'slot_save_auto' if (selected == -1) else f'slot_save_{selected}' if is_save else f'slot_load_{selected}'
        self.buttons.append({
            'action': btn_action,
            'rect': pygame.Rect(btn_x, btn_y, btn_w, btn_h),
        })
        btn_text = "保存" if is_save else "读取"
        btn_s = med_font.render(f"[Enter] {btn_text}", True, title_color)
        self.screen.blit(btn_s, btn_s.get_rect(center=(btn_x + btn_w // 2, btn_y + btn_h // 2)))

        hint = small_font.render("[↑↓] 选择槽位  [Enter] 确认  [ESC] 关闭", True, COLORS['GRAY'])
        self.screen.blit(hint, hint.get_rect(center=(self.width // 2, self.height - int(self.height * 0.05))))
        self.draw_close_button('close_save_slot' if is_save else 'close_load_slot')