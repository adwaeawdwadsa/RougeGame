# -*- coding: utf-8 -*-
"""星轨先知 NPC 对话与星辉占卜界面。"""
import pygame

from settings import COLORS
from utils import get_font, wrap_text, get_ui_scale
from . import get_npc_image


def _build_star_field():
    """生成确定性的星点分布（屏幕比例坐标 + 半径）。"""
    stars = []
    x = 0.137
    y = 0.231
    for i in range(72):
        x = (x * 9301 + 49297) % 233280 / 233280.0
        y = (y * 49297 + 9301) % 233280 / 233280.0
        stars.append((x, y, 2 if i % 7 == 0 else 1))
    return stars


_STAR_FIELD = _build_star_field()


class NpcUIMixin:
    def _draw_npc_choice_button(self, rect, text, action, font, color=(180, 210, 255),
                                enabled=True, filled=False):
        mouse = pygame.mouse.get_pos()
        hover = enabled and rect.collidepoint(mouse)
        bg = (54, 46, 92) if enabled else (30, 28, 44)
        if filled and enabled:
            bg = (74, 62, 122) if hover else (56, 48, 96)
        elif hover:
            bg = (62, 54, 104)
        border = color if enabled else (80, 80, 96)
        if hover and enabled:
            border = (255, 230, 170)
        pygame.draw.rect(self.screen, bg, rect, border_radius=5)
        pygame.draw.rect(self.screen, border, rect, 2 if hover and enabled else 1, border_radius=5)
        txt_color = color if enabled else (120, 120, 132)
        surf = font.render(text, True, txt_color)
        max_w = rect.width - 16
        if surf.get_width() > max_w:
            trunc = text
            while trunc and font.size(trunc + '…')[0] > max_w:
                trunc = trunc[:-1]
            surf = font.render((trunc + '…') if trunc else '…', True, txt_color)
        self.screen.blit(surf, surf.get_rect(center=rect.center))
        if enabled:
            self.buttons.append({'action': action, 'rect': rect})

    def _draw_star_card_back(self, rect, index, hover, font):
        bg = (48, 40, 88) if hover else (28, 24, 58)
        border = (255, 224, 150) if hover else (170, 140, 230)
        pygame.draw.rect(self.screen, bg, rect, border_radius=8)
        pygame.draw.rect(self.screen, border, rect, 2, border_radius=8)
        inner = rect.inflate(-12, -12)
        pygame.draw.rect(self.screen, (90, 76, 150), inner, 1, border_radius=5)
        # 星牌背面的星芒图案
        cx, cy = rect.centerx, rect.centery - int(rect.height * 0.06)
        r = max(10, min(rect.width, rect.height) // 5)
        pygame.draw.circle(self.screen, (220, 205, 255), (cx, cy), max(3, r // 4))
        for dx, dy in ((0, -r), (0, r), (-r, 0), (r, 0)):
            pygame.draw.line(self.screen, (180, 160, 240), (cx, cy), (cx + dx, cy + dy), 2)
        for dx, dy in ((-r // 2, -r // 2), (r // 2, -r // 2), (-r // 2, r // 2), (r // 2, r // 2)):
            pygame.draw.line(self.screen, (130, 115, 200), (cx, cy), (cx + dx, cy + dy), 1)
        label = f"星牌 {index + 1}"
        surf = font.render(label, True, (230, 220, 255))
        self.screen.blit(surf, surf.get_rect(center=(rect.centerx, rect.bottom - int(18 * get_ui_scale()))))

    def draw_npc_dialogue_screen(self, game_state):
        from npc_system import (DIVINATION_BATTLES, NPC_NAME, NPC_PORTRAIT, NPC_TITLE,
                                format_blessing_bonus_lines, get_divination_cost,
                                get_greeting_text, get_prophecy)

        scale = get_ui_scale()
        med_font = get_font('MEDIUM')
        small_font = get_font('SMALL')
        tiny_font = get_font('TINY')

        player = getattr(game_state, 'player', None)
        if player is None:
            return

        # 星空背景
        self.overlay.set_alpha(232)
        self.overlay.fill((8, 10, 26))
        self.screen.blit(self.overlay, (0, 0))
        for fx, fy, radius in _STAR_FIELD:
            color = (210, 218, 255) if radius == 1 else (255, 240, 200)
            pygame.draw.circle(self.screen, color, (int(self.width * fx), int(self.height * fy)), radius)

        footer_top = self.get_footer_top()
        panel_x = int(self.width * 0.03)
        panel_y = int(self.height * 0.035)
        panel_w = int(self.width * 0.94)
        panel_h = min(int(self.height * 0.86),
                      max(int(self.height * 0.62), footer_top - panel_y - int(10 * scale)))
        pygame.draw.rect(self.screen, (18, 18, 38), (panel_x, panel_y, panel_w, panel_h), border_radius=10)
        pygame.draw.rect(self.screen, (210, 180, 110), (panel_x, panel_y, panel_w, panel_h), 2, border_radius=10)

        pad = int(panel_w * 0.02)
        gap = int(panel_w * 0.018)
        left_w = int(panel_w * 0.30)
        left_x = panel_x + pad
        left_y = panel_y + pad
        left_h = panel_h - pad * 2
        right_x = left_x + left_w + gap
        right_y = left_y
        right_w = panel_x + panel_w - pad - right_x
        right_h = left_h

        # 左侧立绘区
        pygame.draw.rect(self.screen, (24, 22, 48), (left_x, left_y, left_w, left_h), border_radius=8)
        pygame.draw.rect(self.screen, (120, 104, 180), (left_x, left_y, left_w, left_h), 1, border_radius=8)
        name_plate_h = small_font.get_height() + tiny_font.get_height() + int(20 * scale)
        portrait_rect = pygame.Rect(left_x + int(8 * scale), left_y + int(8 * scale),
                                    left_w - int(16 * scale), left_h - name_plate_h - int(16 * scale))
        portrait = get_npc_image(NPC_PORTRAIT)
        if portrait:
            self.blit_contained(portrait, portrait_rect, smooth=True)
        else:
            fallback = med_font.render("星轨先知", True, COLORS['GOLD'])
            self.screen.blit(fallback, fallback.get_rect(center=portrait_rect.center))

        # 名牌
        plate_y = left_y + left_h - name_plate_h
        pygame.draw.line(self.screen, (90, 78, 140), (left_x + 12, plate_y), (left_x + left_w - 12, plate_y), 1)
        name_surf = small_font.render(NPC_NAME, True, COLORS['GOLD'])
        self.screen.blit(name_surf, name_surf.get_rect(center=(left_x + left_w // 2,
                                                               plate_y + int(10 * scale) + name_surf.get_height() // 2)))
        title_surf = tiny_font.render(NPC_TITLE, True, (165, 165, 195))
        self.screen.blit(title_surf, title_surf.get_rect(center=(left_x + left_w // 2,
                                                                 plate_y + int(14 * scale) + name_surf.get_height() + title_surf.get_height() // 2)))

        # 右侧对话区
        pygame.draw.rect(self.screen, (15, 15, 32), (right_x, right_y, right_w, right_h), border_radius=8)
        pygame.draw.rect(self.screen, (100, 90, 150), (right_x, right_y, right_w, right_h), 1, border_radius=8)
        inner_pad = int(16 * scale)
        header_x = right_x + inner_pad
        header_y = right_y + int(12 * scale)
        header_surf = med_font.render(NPC_NAME, True, COLORS['GOLD'])
        self.screen.blit(header_surf, (header_x, header_y))
        sub_surf = tiny_font.render(NPC_TITLE, True, (150, 150, 180))
        self.screen.blit(sub_surf, (header_x, header_y + header_surf.get_height() + int(2 * scale)))
        divider_y = header_y + header_surf.get_height() + sub_surf.get_height() + int(10 * scale)
        pygame.draw.line(self.screen, (80, 72, 125), (header_x, divider_y),
                         (right_x + right_w - inner_pad, divider_y), 1)
        body_top = divider_y + int(12 * scale)
        body_bottom = right_y + right_h - int(12 * scale)
        body_w = right_w - inner_pad * 2

        stage = getattr(game_state, 'npc_dialogue_stage', 'greeting')
        cost = get_divination_cost(game_state)
        active_blessing = getattr(player, 'npc_blessing', None)
        notice = getattr(game_state, 'npc_notice_text', '')
        notice_color = getattr(game_state, 'npc_notice_color', COLORS['WHITE'])

        def draw_text_block(text, top_y, color=(225, 225, 238), max_lines=6):
            lines = wrap_text(text, small_font, body_w)
            y = top_y
            step = small_font.get_height() + int(4 * scale)
            for line in lines[:max_lines]:
                if y + small_font.get_height() > body_bottom:
                    break
                surf = small_font.render(line, True, color)
                self.screen.blit(surf, (header_x, y))
                y += step
            return y

        if stage == 'prophecy':
            text = get_prophecy(game_state)
            text_bottom = draw_text_block(text, body_top, (200, 215, 255))
            choices = [("继续聆听", 'npc_back_greeting', (190, 210, 255)),
                       ("离开", 'close_npc_dialogue', (200, 200, 210))]
            self._draw_npc_bottom_choices(choices, small_font, header_x, right_x + right_w - inner_pad,
                                          body_bottom, notice, notice_color, scale)

        elif stage == 'divination':
            cards = list(getattr(game_state, 'npc_divination_cards', None) or [])
            text = (f"凝神静气，从三张星牌中选出一张与你共鸣的星牌。"
                    f"占卜需 {cost} 金币，星辉将持续 {DIVINATION_BATTLES} 场战斗。")
            text_bottom = draw_text_block(text, body_top, (225, 225, 238), max_lines=3)
            btn_h = max(int(32 * scale), small_font.get_height() + int(12 * scale))
            bottom_btn_rect = pygame.Rect(header_x, body_bottom - btn_h, min(int(150 * scale), body_w), btn_h)
            if notice:
                notice_surf = small_font.render(notice, True, notice_color)
                self.screen.blit(notice_surf, (header_x, bottom_btn_rect.y - notice_surf.get_height() - int(6 * scale)))
            self._draw_npc_choice_button(bottom_btn_rect, "再想想", 'npc_back_greeting', small_font,
                                         color=(190, 190, 210))
            cards_top = text_bottom + int(8 * scale)
            cards_bottom = bottom_btn_rect.y - int(26 * scale)
            if notice:
                cards_bottom -= small_font.get_height()
            card_gap = int(12 * scale)
            card_w = max(60, (body_w - card_gap * 2) // 3)
            card_h = max(70, min(int(card_w * 1.28), cards_bottom - cards_top))
            cards_top = cards_top + max(0, (cards_bottom - cards_top - card_h) // 2)
            mouse = pygame.mouse.get_pos()
            for i in range(3):
                rect = pygame.Rect(header_x + i * (card_w + card_gap), cards_top, card_w, card_h)
                hover = rect.collidepoint(mouse)
                self._draw_star_card_back(rect, i, hover, small_font)
                if i < len(cards):
                    self.buttons.append({'action': f'npc_pick_{i}', 'rect': rect})

        elif stage == 'result':
            pending = getattr(game_state, 'npc_pending_blessing', None) or {}
            color = pending.get('color', (220, 190, 255))
            top_surf = small_font.render("星轨回应了你——", True, (230, 220, 255))
            self.screen.blit(top_surf, top_surf.get_rect(center=(right_x + right_w // 2, body_top + top_surf.get_height() // 2)))
            card_w = min(int(body_w * 0.66), int(310 * scale))
            card_h = min(int(right_h * 0.50), int(200 * scale))
            card_rect = pygame.Rect(right_x + (right_w - card_w) // 2, body_top + top_surf.get_height() + int(8 * scale),
                                    card_w, card_h)
            pygame.draw.rect(self.screen, (30, 26, 56), card_rect, border_radius=10)
            pygame.draw.rect(self.screen, color, card_rect, 2, border_radius=10)
            name_surf = med_font.render(pending.get('name', '星辉'), True, color)
            self.screen.blit(name_surf, name_surf.get_rect(center=(card_rect.centerx, card_rect.y + int(26 * scale))))
            desc_lines = wrap_text(pending.get('desc', ''), small_font, card_rect.width - int(24 * scale))
            y = card_rect.y + int(26 * scale) + name_surf.get_height() + int(4 * scale)
            for line in desc_lines[:2]:
                surf = small_font.render(line, True, (205, 205, 225))
                self.screen.blit(surf, surf.get_rect(center=(card_rect.centerx, y + small_font.get_height() // 2)))
                y += small_font.get_height() + int(2 * scale)
            bonus_parts = format_blessing_bonus_lines(pending)
            if bonus_parts:
                bonus_text = "  ".join(bonus_parts)
                for line in wrap_text(bonus_text, small_font, card_rect.width - int(24 * scale))[:2]:
                    surf = small_font.render(line, True, (255, 220, 150))
                    self.screen.blit(surf, surf.get_rect(center=(card_rect.centerx, y + small_font.get_height() // 2)))
                    y += small_font.get_height() + int(2 * scale)
            dur_surf = tiny_font.render(f"持续 {DIVINATION_BATTLES} 场战斗", True, (180, 180, 210))
            self.screen.blit(dur_surf, dur_surf.get_rect(center=(card_rect.centerx, card_rect.bottom - int(14 * scale))))
            choices = [("收下星辉", 'npc_back_greeting', (140, 235, 180)),
                       ("离开", 'close_npc_dialogue', (200, 200, 210))]
            self._draw_npc_bottom_choices(choices, small_font, header_x, right_x + right_w - inner_pad,
                                          body_bottom, notice, notice_color, scale)

        else:
            text = get_greeting_text(game_state)
            text_bottom = draw_text_block(text, body_top, (225, 225, 238))
            choices = [("聆听星轨预言", 'npc_talk_prophecy', (170, 210, 255))]
            if isinstance(active_blessing, dict):
                left = int(active_blessing.get('battles_left', 0) or 0)
                choices.append((f"星辉生效中（剩余 {left} 场）", 'npc_open_divination', (130, 130, 150)))
            else:
                choices.append((f"星轨占卜（{cost} 金币）", 'npc_open_divination', (220, 180, 255)))
            choices.append(("离开", 'close_npc_dialogue', (200, 200, 210)))
            self._draw_npc_bottom_choices(choices, small_font, header_x, right_x + right_w - inner_pad,
                                          body_bottom, notice, notice_color, scale)

        self.draw_footer_hint("[鼠标] 选择对话选项  [ESC] 返回村庄")
        self.draw_close_button('close_npc_dialogue')

    def _draw_npc_bottom_choices(self, choices, font, left_x, right_x, bottom_y,
                                 notice, notice_color, scale):
        """在右侧面板底部竖向绘制对话选项按钮。"""
        gap = int(8 * scale)
        btn_h = max(int(34 * scale), font.get_height() + int(12 * scale))
        total_h = len(choices) * btn_h + max(0, len(choices) - 1) * gap
        y = bottom_y - total_h
        if notice:
            notice_surf = font.render(notice, True, notice_color)
            max_w = right_x - left_x
            if notice_surf.get_width() > max_w:
                trunc = notice
                while trunc and font.size(trunc + '…')[0] > max_w:
                    trunc = trunc[:-1]
                notice_surf = font.render((trunc + '…') if trunc else '…', True, notice_color)
            self.screen.blit(notice_surf, (left_x, max(0, y - notice_surf.get_height() - int(6 * scale))))
        btn_w = min(int((right_x - left_x) * 0.78), int(330 * scale))
        for idx, (label, action, color) in enumerate(choices):
            rect = pygame.Rect(left_x, y + idx * (btn_h + gap), btn_w, btn_h)
            self._draw_npc_choice_button(rect, label, action, font, color=color)
