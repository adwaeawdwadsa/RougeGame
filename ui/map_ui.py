# ui/map_ui.py
"""世界地图界面：到达第15层后解锁，可前往不同地区刷怪。"""
import pygame
from settings import COLORS
from utils import get_font, get_ui_scale, wrap_text


class MapUIMixin:
    def draw_world_map(self, game_state):
        """绘制世界地图/地区选择界面。"""
        from world_map import (REGION_ORDER, MAP_UNLOCK_FLOOR, get_region,
                               get_active_region_id, is_map_unlocked,
                               get_region_milestone_info)

        scale = get_ui_scale()
        self.overlay.set_alpha(205)
        self.overlay.fill((12, 14, 24))
        self.screen.blit(self.overlay, (0, 0))

        title_font = get_font('TITLE')
        med_font = get_font('MEDIUM')
        small_font = get_font('SMALL')

        floor = int(getattr(game_state, 'dungeon_floor', 1) or 1)
        active_id = get_active_region_id(game_state)
        unlocked = is_map_unlocked(game_state)
        active_region = get_region(active_id)

        title_surf = title_font.render("世界地图", True, (255, 215, 100))
        title_rect = title_surf.get_rect(center=(self.width // 2, int(self.height * 0.065)))
        self.screen.blit(title_surf, title_rect)

        info_text = f"当前位置：{active_region['name']}    主塔层数：第 {floor} 层"
        if active_id != 'main':
            kills, remain, _next = get_region_milestone_info(game_state)
            info_text += f"    本地区击杀：{kills}（距里程碑还需 {remain}）"
        info_surf = med_font.render(info_text, True, COLORS['LIGHT_GRAY'])
        self.screen.blit(info_surf, info_surf.get_rect(center=(self.width // 2, int(self.height * 0.125))))

        if not unlocked:
            lock_surf = med_font.render(f"到达第 {MAP_UNLOCK_FLOOR} 层后解锁世界地图", True, (255, 150, 150))
            self.screen.blit(lock_surf, lock_surf.get_rect(center=(self.width // 2, self.height // 2)))
            self.draw_footer_hint("[ESC] 关闭", COLORS['WHITE'])
            self.draw_close_button('close_map')
            return

        notice = getattr(game_state, 'map_notice_text', '')
        if notice:
            notice_color = getattr(game_state, 'map_notice_color', COLORS['WHITE'])
            notice_surf = small_font.render(notice, True, notice_color)
            self.screen.blit(notice_surf, notice_surf.get_rect(
                center=(self.width // 2, int(self.height * 0.16))))

        # 3 列 × 2 行地区卡片
        cols, rows = 3, 2
        margin_x = int(self.width * 0.06)
        gap_x = int(self.width * 0.02)
        gap_y = int(self.height * 0.028)
        top = int(self.height * 0.195)
        footer_top = self.get_footer_top()
        note_h = int(self.height * 0.035)
        card_w = (self.width - margin_x * 2 - gap_x * (cols - 1)) // cols
        card_h = max(int(self.height * 0.26),
                     (footer_top - note_h - int(self.height * 0.015) - top - gap_y * (rows - 1)) // rows)

        for idx, rid in enumerate(REGION_ORDER):
            region = get_region(rid)
            row, col = divmod(idx, cols)
            x = margin_x + col * (card_w + gap_x)
            y = top + row * (card_h + gap_y)
            rect = pygame.Rect(x, y, card_w, card_h)
            region_unlocked = region.get('unlock_floor', 1) <= floor
            is_active = (rid == active_id)
            region_color = region.get('color', (220, 220, 220))

            if is_active:
                bg = (40, 54, 46)
                border = region_color
                border_w = 3
            elif region_unlocked:
                bg = (32, 30, 52)
                border = region_color
                border_w = 2
            else:
                bg = (22, 22, 30)
                border = (80, 80, 95)
                border_w = 2
            pygame.draw.rect(self.screen, bg, rect)
            pygame.draw.rect(self.screen, border, rect, border_w)

            # 图标框
            icon_size = int(card_h * 0.22)
            icon_rect = pygame.Rect(rect.x + int(16 * scale), rect.y + int(12 * scale),
                                    icon_size, icon_size)
            pygame.draw.rect(self.screen, (20, 20, 32), icon_rect)
            pygame.draw.rect(self.screen, border, icon_rect, 2)
            icon_surf = med_font.render(region.get('icon', '?'), True,
                                        region_color if region_unlocked else (120, 120, 135))
            self.screen.blit(icon_surf, icon_surf.get_rect(center=icon_rect.center))

            # 名称与状态
            name_color = region_color if region_unlocked else (130, 130, 145)
            name_surf = med_font.render(region.get('name', '地区'), True, name_color)
            self.screen.blit(name_surf, (icon_rect.right + int(12 * scale), rect.y + int(10 * scale)))

            if is_active:
                tag_text, tag_color = "当前所在", (150, 255, 170)
            elif not region_unlocked:
                tag_text, tag_color = f"第 {region.get('unlock_floor', 1)} 层解锁", (255, 140, 140)
            elif rid == 'main':
                tag_text, tag_color = "返回主塔", (230, 220, 190)
            else:
                tag_text, tag_color = "可前往", (150, 220, 255)
            tag_surf = small_font.render(tag_text, True, tag_color)
            self.screen.blit(tag_surf, (icon_rect.right + int(12 * scale),
                                        rect.y + int(12 * scale) + name_surf.get_height() + 2))

            # 描述
            desc_color = COLORS['LIGHT_GRAY'] if region_unlocked else (115, 115, 130)
            ty = rect.y + int(card_h * 0.40)
            desc_lines = wrap_text(region.get('desc', ''), small_font, card_w - int(32 * scale))
            for line in desc_lines[:2]:
                line_surf = small_font.render(line, True, desc_color)
                self.screen.blit(line_surf, (rect.x + int(16 * scale), ty))
                ty += line_surf.get_height() + 1
            ty += int(4 * scale)

            # 地区效果
            for eff in region.get('effects') or []:
                if ty + small_font.get_height() > rect.bottom - 6:
                    break
                eff_color = region_color if region_unlocked else (110, 110, 125)
                eff_surf = small_font.render(f"· {eff}", True, eff_color)
                self.screen.blit(eff_surf, (rect.x + int(16 * scale), ty))
                ty += eff_surf.get_height() + 1

            # 可前往/返回时注册点击
            if region_unlocked and not is_active:
                self.buttons.append({'action': f'map_travel_{rid}', 'rect': rect})

        # 里程碑说明
        note_surf = small_font.render(
            "地区累计击杀每 5 只触发里程碑奖励（金币+符文经验），每 10 只额外必得符文",
            True, (255, 220, 140))
        self.screen.blit(note_surf, note_surf.get_rect(
            center=(self.width // 2, footer_top - note_h // 2)))

        self.draw_footer_hint("[鼠标] 选择地区前往  [G/ESC] 关闭", COLORS['WHITE'])
        self.draw_close_button('close_map')
