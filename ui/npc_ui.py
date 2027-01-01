# -*- coding: utf-8 -*-
"""星轨先知 NPC 对话与星辉占卜界面。"""
import pygame

from settings import COLORS
from utils import get_font, wrap_text, get_ui_scale
from . import get_npc_image
from . import theme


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
        theme.draw_button(self.screen, rect, text, font,
                          variant='default' if filled else 'secondary',
                          hover=hover, enabled=enabled, accent=color,
                          radius_px=theme.RADIUS_MD, shadow=False)
        if enabled:
            self.buttons.append({'action': action, 'rect': rect})

    def _draw_star_card_back(self, rect, index, hover, font):
        theme.draw_card(self.screen, rect, hover=hover, accent=theme.GOLD if hover else None,
                        fill=(62, 48, 37) if hover else (39, 30, 23),
                        border=theme.GOLD if hover else (120, 104, 180),
                        radius_px=theme.RADIUS_MD)
        inner = rect.inflate(-12, -12)
        pygame.draw.rect(self.screen, (90, 76, 150), inner, 1, border_radius=theme.radius(theme.RADIUS_SM))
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
        from npc_system import (DIVINATION_BATTLES,
                                format_blessing_bonus_lines, get_divination_cost,
                                get_prophecy, get_greeting_text as get_seer_greeting)
        from village_npcs import (get_npc, get_greeting_text as get_npc_greeting,
                                  get_npc_choices, get_sidequest, ensure_npc_state,
                                  format_service_buff_lines)

        scale = get_ui_scale()
        med_font = get_font('MEDIUM')
        small_font = get_font('SMALL')
        tiny_font = get_font('TINY')

        player = getattr(game_state, 'player', None)
        if player is None:
            return
        ensure_npc_state(player)

        target_id = getattr(game_state, 'npc_dialogue_target', 'astral_seer') or 'astral_seer'
        npc = get_npc(target_id)
        is_seer = target_id == 'astral_seer'
        NPC_NAME = npc['name']
        NPC_TITLE = npc['title']
        NPC_PORTRAIT = npc['portrait']
        NPC_COLOR = npc.get('color', COLORS['GOLD'])

        # 背景：星轨先知保留星空主题，其余 NPC 使用对应色调的暗色背景
        if is_seer:
            theme.draw_page_backdrop(self.screen, self.overlay, self.width, self.height,
                                     tint=(18, 13, 11), alpha=232, glow=(70, 62, 150), glow_alpha=34)
            for fx, fy, radius in _STAR_FIELD:
                color = (210, 218, 255) if radius == 1 else (255, 240, 200)
                pygame.draw.circle(self.screen, color, (int(self.width * fx), int(self.height * fy)), radius)
        else:
            theme.draw_page_backdrop(self.screen, self.overlay, self.width, self.height,
                                     tint=(24, 18, 13), alpha=230,
                                     glow=NPC_COLOR, glow_alpha=26)

        footer_top = self.get_footer_top()
        panel_x = int(self.width * 0.03)
        panel_w = int(self.width * 0.94)
        panel_h = min(int(self.height * 0.86),
                      max(int(self.height * 0.62), footer_top - int(self.height * 0.03) - int(14 * scale)))
        # 面板在顶部与底部提示区之间垂直居中, 避免整体偏上
        panel_y = max(int(self.height * 0.03), (footer_top - panel_h) // 2)
        theme.draw_card(self.screen, pygame.Rect(panel_x, panel_y, panel_w, panel_h),
                        accent=theme.GOLD, fill=(33, 25, 19), radius_px=theme.RADIUS_LG)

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
        theme.draw_card(self.screen, pygame.Rect(left_x, left_y, left_w, left_h),
                        fill=(38, 29, 22), border=(120, 104, 180),
                        radius_px=theme.RADIUS_MD, shadow=False)
        name_plate_h = small_font.get_height() + tiny_font.get_height() + int(20 * scale)
        portrait_rect = pygame.Rect(left_x + int(8 * scale), left_y + int(8 * scale),
                                    left_w - int(16 * scale), left_h - name_plate_h - int(16 * scale))
        portrait = get_npc_image(NPC_PORTRAIT)
        if portrait:
            self.blit_contained(portrait, portrait_rect, smooth=True)
        else:
            fallback = med_font.render(NPC_NAME, True, NPC_COLOR)
            self.screen.blit(fallback, fallback.get_rect(center=portrait_rect.center))

        # 名牌
        plate_y = left_y + left_h - name_plate_h
        pygame.draw.line(self.screen, (90, 78, 140), (left_x + 12, plate_y), (left_x + left_w - 12, plate_y), 1)
        name_surf = small_font.render(NPC_NAME, True, NPC_COLOR)
        self.screen.blit(name_surf, name_surf.get_rect(center=(left_x + left_w // 2,
                                                               plate_y + int(10 * scale) + name_surf.get_height() // 2)))
        title_surf = tiny_font.render(NPC_TITLE, True, (165, 165, 195))
        self.screen.blit(title_surf, title_surf.get_rect(center=(left_x + left_w // 2,
                                                                 plate_y + int(14 * scale) + name_surf.get_height() + title_surf.get_height() // 2)))

        # 右侧对话区
        theme.draw_card(self.screen, pygame.Rect(right_x, right_y, right_w, right_h),
                        fill=(28, 21, 16), border=(100, 90, 150),
                        radius_px=theme.RADIUS_MD, shadow=False)
        inner_pad = int(16 * scale)
        header_x = right_x + inner_pad
        header_y = right_y + int(12 * scale)
        header_surf = med_font.render(NPC_NAME, True, NPC_COLOR)
        npc_icon = getattr(self, 'explore_icons', {}).get('npc')
        if npc_icon is not None:
            # 标题(图标+NPC名称)左对齐于对话区顶部
            box = max(16, int(header_surf.get_height() * 0.9))
            iw, ih = npc_icon.get_size()
            ik = min(box / max(iw, 1), box / max(ih, 1))
            gap = max(6, int(12 * scale))
            total_w = max(1, int(iw * ik)) + gap + header_surf.get_width()
            theme.draw_title(self.screen, header_surf,
                             (header_x + total_w // 2, header_y + header_surf.get_height() // 2),
                             icon=npc_icon, scale=scale)
        else:
            self.screen.blit(header_surf, (header_x, header_y))
        sub_surf = tiny_font.render(NPC_TITLE, True, (150, 150, 180))
        self.screen.blit(sub_surf, (header_x, header_y + header_surf.get_height() + int(2 * scale)))
        divider_y = header_y + header_surf.get_height() + sub_surf.get_height() + int(10 * scale)
        pygame.draw.line(self.screen, (80, 72, 125), (header_x, divider_y),
                         (right_x + right_w - inner_pad, divider_y), 1)
        body_top = divider_y + int(12 * scale)
        body_bottom = right_y + right_h - int(12 * scale)
        body_w = right_w - inner_pad * 2

        stage = getattr(game_state, 'npc_dialogue_stage', 'greeting') if is_seer else 'greeting'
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
            theme.draw_card(self.screen, card_rect, accent=color, fill=(45, 34, 26),
                            radius_px=theme.RADIUS_MD)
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

        elif is_seer:
            text = get_seer_greeting(game_state)
            text_bottom = draw_text_block(text, body_top, (225, 225, 238))
            choices = [("聆听星轨预言", 'npc_talk_prophecy', (170, 210, 255))]
            if isinstance(active_blessing, dict):
                left = int(active_blessing.get('battles_left', 0) or 0)
                choices.append((f"星辉生效中（剩余 {left} 场）", 'npc_open_divination', (130, 130, 150)))
            else:
                choices.append((f"星轨占卜（{cost} 金币）", 'npc_open_divination', (220, 180, 255)))
            seer_q = get_sidequest(player, 'astral_seer')
            if seer_q and seer_q.get('done') and not seer_q.get('claimed'):
                choices.append(("领取支线奖励", 'npc_claim_sidequest', (255, 215, 120)))
            choices.append(("离开", 'close_npc_dialogue', (200, 200, 210)))
            self._draw_npc_bottom_choices(choices, small_font, header_x, right_x + right_w - inner_pad,
                                          body_bottom, notice, notice_color, scale)

        else:
            # 铁匠 / 炼金师 / 酒馆老板：问候 + 支线卡片 + 服务增益 + 服务选项
            text = get_npc_greeting(game_state, target_id)
            y = draw_text_block(text, body_top, (225, 225, 238), max_lines=3)
            q = get_sidequest(player, target_id)
            if q:
                card_y = y + int(6 * scale)
                card_h = small_font.get_height() * 2 + int(16 * scale)
                card_rect = pygame.Rect(header_x, card_y, body_w, card_h)
                done = bool(q.get('done'))
                theme.draw_card(self.screen, card_rect,
                                accent=theme.SUCCESS if done else NPC_COLOR,
                                fill=(43, 33, 25), radius_px=theme.RADIUS_MD, shadow=False)
                status = "已完成" if done else f"{q.get('progress', 0)}/{q.get('target', 1)}"
                q_title = f"支线【{q.get('name', '')}】{status}"
                self.screen.blit(small_font.render(q_title, True, (255, 220, 150) if done else NPC_COLOR),
                                 (card_rect.x + int(10 * scale), card_rect.y + int(6 * scale)))
                q_sub = q.get('desc', '')
                if done and target_id in ('blacksmith', 'alchemist', 'tavern'):
                    from village_npcs import SIDEQUEST_DEFS
                    q_sub = "已解锁：" + SIDEQUEST_DEFS[target_id]['unlock_desc']
                q_sub = theme.truncate_text(q_sub, tiny_font, card_rect.width - int(20 * scale))
                self.screen.blit(tiny_font.render(q_sub, True, (190, 196, 220)),
                                 (card_rect.x + int(10 * scale),
                                  card_rect.y + int(10 * scale) + small_font.get_height()))
                y = card_rect.bottom + int(8 * scale)
            # 生效中的服务增益
            buffs = getattr(player, 'service_buffs', None) or {}
            for buff in list(buffs.values())[:2]:
                if not isinstance(buff, dict):
                    continue
                if y + small_font.get_height() > body_bottom - int(60 * scale):
                    break
                parts = format_service_buff_lines(buff)
                buff_text = (f"{buff.get('name', '增益')}（剩 {int(buff.get('battles_left', 0) or 0)} 场）："
                             + " ".join(parts))
                buff_text = theme.truncate_text(buff_text, tiny_font, body_w)
                self.screen.blit(tiny_font.render(buff_text, True, (255, 210, 150)), (header_x, y))
                y += tiny_font.get_height() + int(2 * scale)
            choices = get_npc_choices(game_state, target_id)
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
            notice_lines = wrap_text(notice, font, right_x - left_x)[:2]
            notice_y = y - len(notice_lines) * (font.get_height() + 2) - int(4 * scale)
            for line in notice_lines:
                self.screen.blit(font.render(line, True, notice_color), (left_x, max(0, notice_y)))
                notice_y += font.get_height() + int(2 * scale)
        btn_w = min(int((right_x - left_x) * 0.78), int(330 * scale))
        for idx, (label, action, color) in enumerate(choices):
            rect = pygame.Rect(left_x, y + idx * (btn_h + gap), btn_w, btn_h)
            self._draw_npc_choice_button(rect, label, action, font, color=color)
