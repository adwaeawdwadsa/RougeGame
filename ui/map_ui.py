# ui/map_ui.py
"""世界地图界面：到达第15层后解锁，可前往不同地区刷怪。"""
import pygame
from settings import COLORS
from utils import get_font, get_ui_scale, wrap_text
from . import theme


class MapUIMixin:
    def draw_world_map(self, game_state):
        """绘制世界地图/地区选择界面。"""
        from world_map import (REGION_ORDER, MAP_UNLOCK_FLOOR, get_region,
                               get_active_region_id, is_map_unlocked,
                               get_region_milestone_info)

        scale = get_ui_scale()
        theme.draw_page_backdrop(self.screen, self.overlay, self.width, self.height,
                                 tint=(11, 15, 24), alpha=212, glow=theme.INFO, glow_alpha=30)

        title_font = get_font('TITLE')
        med_font = get_font('MEDIUM')
        small_font = get_font('SMALL')
        tiny_font = get_font('TINY')

        floor = int(getattr(game_state, 'dungeon_floor', 1) or 1)
        active_id = get_active_region_id(game_state)
        unlocked = is_map_unlocked(game_state)
        active_region = get_region(active_id)

        title_surf = title_font.render("世界地图", True, theme.FOREGROUND)
        title_rect = title_surf.get_rect(center=(self.width // 2, int(self.height * 0.065)))
        self.screen.blit(title_surf, title_rect)
        line_rect = pygame.Rect(0, 0, max(int(54 * scale), title_rect.width // 3), max(2, int(3 * scale)))
        line_rect.center = (self.width // 2, title_rect.bottom + int(6 * scale))
        pygame.draw.rect(self.screen, theme.INFO, line_rect, border_radius=line_rect.height // 2)

        info_text = f"当前位置：{active_region['name']}    主塔层数：第 {floor} 层"
        if active_id != 'main':
            kills, remain, _next = get_region_milestone_info(game_state)
            info_text += f"    本地区击杀：{kills}（距里程碑还需 {remain}）"
        info_surf = small_font.render(info_text, True, theme.MUTED_FG)
        self.screen.blit(info_surf, info_surf.get_rect(
            center=(self.width // 2, int(self.height * 0.125))))

        if not unlocked:
            empty_rect = pygame.Rect(int(self.width * 0.2), int(self.height * 0.28),
                                     int(self.width * 0.6), int(self.height * 0.44))
            theme.draw_card(self.screen, empty_rect, radius_px=theme.RADIUS_XL, fill=theme.CARD)
            theme.draw_empty_state(self.screen, empty_rect, "世界地图尚未解锁",
                                   f"到达第 {MAP_UNLOCK_FLOOR} 层后自动解锁，可前往不同地区刷怪",
                                   med_font, small_font, glyph='锁', accent=theme.WARNING)
            self.draw_footer_hint("[ESC] 关闭", COLORS['WHITE'])
            self.draw_close_button('close_map')
            return

        notice = getattr(game_state, 'map_notice_text', '')
        if notice:
            notice_color = getattr(game_state, 'map_notice_color', COLORS['WHITE'])
            variant = 'success' if notice_color[1] > notice_color[0] else 'warning'
            theme.draw_badge(self.screen, (self.width // 2, int(self.height * 0.163)), notice,
                             variant=variant, font=small_font, anchor='center', padding=12)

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
        mouse_pos = pygame.mouse.get_pos()

        for idx, rid in enumerate(REGION_ORDER):
            region = get_region(rid)
            row, col = divmod(idx, cols)
            x = margin_x + col * (card_w + gap_x)
            y = top + row * (card_h + gap_y)
            rect = pygame.Rect(x, y, card_w, card_h)
            region_unlocked = region.get('unlock_floor', 1) <= floor
            is_active = (rid == active_id)
            region_color = region.get('color', (220, 220, 220))
            clickable = region_unlocked and not is_active
            hover = clickable and rect.collidepoint(mouse_pos)

            if is_active:
                theme.draw_card(self.screen, rect, radius_px=theme.RADIUS_LG, fill=(28, 48, 42),
                                selected=True, accent=theme.SUCCESS, scale=scale)
            elif not region_unlocked:
                theme.draw_card(self.screen, rect, radius_px=theme.RADIUS_LG, fill=(19, 20, 30),
                                border=(52, 54, 72), shadow=False, scale=scale)
            else:
                theme.draw_card(self.screen, rect, radius_px=theme.RADIUS_LG, fill=theme.CARD,
                                hover=hover, accent=region_color if hover else None,
                                selected=False, scale=scale)

            # 图标底座
            icon_size = int(card_h * 0.22)
            icon_rect = pygame.Rect(rect.x + int(16 * scale), rect.y + int(14 * scale),
                                    icon_size, icon_size)
            glyph_color = region_color if region_unlocked else (110, 112, 130)
            theme.draw_icon_badge(self.screen, icon_rect, region.get('icon', '?'),
                                  bg=(18, 20, 34) if region_unlocked else (24, 24, 34),
                                  fg=glyph_color, font=med_font, radius_px=theme.RADIUS_MD)

            # 名称与状态徽标
            name_color = region_color if region_unlocked else (128, 128, 145)
            name_surf = med_font.render(theme.truncate_text(region.get('name', '地区'), med_font,
                                                            card_w - icon_size - int(46 * scale)),
                                        True, name_color)
            self.screen.blit(name_surf, (icon_rect.right + int(12 * scale), rect.y + int(12 * scale)))

            if is_active:
                tag_text, tag_variant = "当前所在", 'success'
            elif not region_unlocked:
                tag_text, tag_variant = f"第 {region.get('unlock_floor', 1)} 层解锁", 'destructive'
            elif rid == 'main':
                tag_text, tag_variant = "返回主塔", 'gold'
            else:
                tag_text, tag_variant = "可前往", 'info'
            theme.draw_badge(self.screen,
                             (icon_rect.right + int(12 * scale),
                              rect.y + int(14 * scale) + name_surf.get_height() + int(4 * scale)),
                             tag_text, variant=tag_variant, font=tiny_font)

            # 描述
            desc_color = theme.MUTED_FG if region_unlocked else (112, 114, 130)
            ty = rect.y + int(card_h * 0.42)
            desc_lines = wrap_text(region.get('desc', ''), small_font, card_w - int(32 * scale))
            for line in desc_lines[:2]:
                line_surf = small_font.render(line, True, desc_color)
                self.screen.blit(line_surf, (rect.x + int(16 * scale), ty))
                ty += line_surf.get_height() + 1
            ty += int(6 * scale)
            if region_unlocked:
                pygame.draw.line(self.screen, theme.BORDER, (rect.x + int(16 * scale), ty),
                                 (rect.right - int(16 * scale), ty), 1)
                ty += int(6 * scale)

            # 地区效果
            for eff in region.get('effects') or []:
                if ty + small_font.get_height() > rect.bottom - 6:
                    break
                eff_color = region_color if region_unlocked else (108, 110, 126)
                dot = pygame.Rect(rect.x + int(16 * scale), ty + small_font.get_height() // 2 - 2, 4, 4)
                pygame.draw.rect(self.screen, eff_color, dot, border_radius=2)
                eff_surf = small_font.render(
                    theme.truncate_text(eff, small_font, card_w - int(40 * scale)), True, eff_color)
                self.screen.blit(eff_surf, (rect.x + int(28 * scale), ty))
                ty += eff_surf.get_height() + 1

            # 可前往/返回时注册点击
            if clickable:
                self.buttons.append({'action': f'map_travel_{rid}', 'rect': rect})

        # 里程碑说明（提示条）
        note_surf = small_font.render(
            "地区累计击杀每 5 只触发里程碑奖励（金币+符文经验），每 10 只额外必得符文",
            True, theme.WARNING)
        note_rect = note_surf.get_rect(center=(self.width // 2, footer_top - note_h // 2))
        pill = note_rect.inflate(int(24 * scale), int(8 * scale))
        pygame.draw.rect(self.screen, theme.WARNING_SOFT, pill, border_radius=pill.height // 2)
        pygame.draw.rect(self.screen, (128, 96, 42), pill, 1, border_radius=pill.height // 2)
        self.screen.blit(note_surf, note_rect)

        self.draw_footer_hint("[鼠标] 选择地区前往  [G/ESC] 关闭", COLORS['WHITE'])
        self.draw_close_button('close_map')
