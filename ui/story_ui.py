# -*- coding: utf-8 -*-
"""剧情章节弹窗与结局回廊界面。"""
import pygame

from utils import get_font, wrap_text, get_ui_scale
from . import theme


class StoryUIMixin:
    def draw_story_screen(self, game_state):
        chapter = getattr(game_state, 'story_chapter', None) or {}
        scale = get_ui_scale()
        title_font = get_font('TITLE')
        med_font = get_font('MEDIUM')
        small_font = get_font('SMALL')

        theme.draw_page_backdrop(self.screen, self.overlay, self.width, self.height,
                                 tint=(18, 13, 10), alpha=228, glow=(120, 96, 210), glow_alpha=30)
        footer_top = self.get_footer_top()
        panel_w = int(self.width * 0.78)
        panel_h = min(int(self.height * 0.68), max(int(self.height * 0.50), footer_top - int(self.height * 0.12)))
        # 面板在顶部与底部提示区之间垂直居中, 避免整体偏上
        panel_y = max(int(self.height * 0.04), (footer_top - panel_h) // 2)
        panel_rect = pygame.Rect((self.width - panel_w) // 2, panel_y, panel_w, panel_h)
        theme.draw_card(self.screen, panel_rect, accent=theme.PURPLE, fill=(33, 25, 19),
                        radius_px=theme.RADIUS_LG, shadow=True, scale=scale)
        pad = int(panel_w * 0.06)
        title = chapter.get('title', '剧情')
        title_surf = title_font.render(title, True, (226, 208, 255))
        theme.draw_title(self.screen, title_surf, (panel_rect.centerx, panel_rect.y + int(34 * scale)),
                         icon=getattr(self, 'explore_icons', {}).get('story'))
        line_rect = pygame.Rect(0, 0, max(int(80 * scale), title_surf.get_width() // 2), max(2, int(3 * scale)))
        line_rect.center = (panel_rect.centerx, panel_rect.y + int(52 * scale))
        pygame.draw.rect(self.screen, theme.PURPLE, line_rect, border_radius=line_rect.height // 2)

        lines = chapter.get('lines') or []
        y = panel_rect.y + int(72 * scale)
        step = small_font.get_height() + int(8 * scale)
        text_w = panel_w - pad * 2
        for raw in lines:
            for line in wrap_text(str(raw), small_font, text_w):
                if y + small_font.get_height() > panel_rect.bottom - int(74 * scale):
                    break
                surf = small_font.render(line, True, (222, 222, 238))
                self.screen.blit(surf, (panel_rect.x + pad, y))
                y += step

        btn_w = max(int(120 * scale), med_font.size("继续")[0] + int(48 * scale))
        btn_h = max(int(36 * scale), med_font.get_height() + int(12 * scale))
        btn_rect = pygame.Rect(panel_rect.centerx - btn_w // 2,
                               panel_rect.bottom - btn_h - int(18 * scale), btn_w, btn_h)
        hover = btn_rect.collidepoint(pygame.mouse.get_pos())
        theme.draw_button(self.screen, btn_rect, "继续", med_font, variant='default', hover=hover,
                          accent=theme.PURPLE, radius_px=theme.RADIUS_MD)
        self.buttons.append({'action': 'story_continue', 'rect': btn_rect})
        self.draw_footer_hint("[点击/Enter] 继续")
        self.draw_close_button('story_continue')

    def draw_ending_gallery_screen(self, game_state):
        from story import ENDING_GALLERY, ENDING_ORDER, load_unlocked_endings, check_true_ending_conditions
        scale = get_ui_scale()
        title_font = get_font('TITLE')
        med_font = get_font('MEDIUM')
        small_font = get_font('SMALL')
        tiny_font = get_font('TINY')

        theme.draw_page_backdrop(self.screen, self.overlay, self.width, self.height,
                                 tint=(18, 13, 11), alpha=232, glow=(150, 120, 90), glow_alpha=28)
        title_surf = title_font.render("结局回廊", True, (240, 220, 180))
        theme.draw_title(self.screen, title_surf, (self.width // 2, int(self.height * 0.08)),
                         icon=getattr(self, 'explore_icons', {}).get('ending'))
        unlocked = set(load_unlocked_endings())

        footer_top = self.get_footer_top()
        margin_x = int(self.width * 0.06)
        gap = int(self.width * 0.025)
        cols = max(1, len(ENDING_ORDER))
        card_w = (self.width - margin_x * 2 - gap * (cols - 1)) // cols
        top_y = int(self.height * 0.16)
        card_h = max(int(self.height * 0.50), footer_top - top_y - int(24 * scale))
        for idx, ending_id in enumerate(ENDING_ORDER):
            info = ENDING_GALLERY[ending_id]
            rect = pygame.Rect(margin_x + idx * (card_w + gap), top_y, card_w, card_h)
            is_unlocked = ending_id in unlocked
            accent = theme.GOLD if is_unlocked else theme.MUTED
            theme.draw_card(self.screen, rect, accent=accent,
                            fill=(38, 30, 24) if is_unlocked else (32, 24, 18),
                            radius_px=theme.RADIUS_LG, shadow=False, scale=scale)
            pad = int(14 * scale)
            name_color = (255, 220, 150) if is_unlocked else (160, 160, 180)
            title_line = theme.truncate_text(info['title'], med_font, rect.width - pad * 2)
            self.screen.blit(med_font.render(title_line, True, name_color), (rect.x + pad, rect.y + pad))
            badge_text = "已解锁" if is_unlocked else "未解锁"
            badge_color = theme.SUCCESS if is_unlocked else theme.MUTED_FG
            badge_surf = tiny_font.render(badge_text, True, badge_color)
            self.screen.blit(badge_surf, (rect.right - pad - badge_surf.get_width(), rect.y + pad + int(4 * scale)))

            y = rect.y + pad + med_font.get_height() + int(8 * scale)
            cond_lines = wrap_text("条件：" + info['condition'], tiny_font, rect.width - pad * 2)[:3]
            for line in cond_lines:
                self.screen.blit(tiny_font.render(line, True, (255, 210, 140)), (rect.x + pad, y))
                y += tiny_font.get_height() + int(2 * scale)
            y += int(4 * scale)
            desc_lines = wrap_text(info['desc'], small_font, rect.width - pad * 2)[:4]
            for line in desc_lines:
                self.screen.blit(small_font.render(line, True, (210, 210, 228)), (rect.x + pad, y))
                y += small_font.get_height() + int(3 * scale)
            y += int(6 * scale)
            if is_unlocked:
                lines = info.get('lines') or []
                for raw in lines:
                    for line in wrap_text(str(raw), tiny_font, rect.width - pad * 2):
                        if y + tiny_font.get_height() > rect.bottom - int(12 * scale):
                            break
                        self.screen.blit(tiny_font.render(line, True, (190, 196, 220)), (rect.x + pad, y))
                        y += tiny_font.get_height() + int(2 * scale)
            else:
                if ending_id == 'true':
                    try:
                        _, missing = check_true_ending_conditions(game_state)
                    except Exception:
                        missing = []
                    if missing:
                        hint = "当前进度未满足：" + "、".join(missing)
                        for line in wrap_text(hint, tiny_font, rect.width - pad * 2)[:4]:
                            if y + tiny_font.get_height() > rect.bottom - int(12 * scale):
                                break
                            self.screen.blit(tiny_font.render(line, True, (200, 160, 160)), (rect.x + pad, y))
                            y += tiny_font.get_height() + int(2 * scale)
        self.draw_footer_hint("[ESC] 返回村庄")
        self.draw_close_button('close_ending_gallery')
