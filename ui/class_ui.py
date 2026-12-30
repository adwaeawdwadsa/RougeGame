# -*- coding: utf-8 -*-
"""职业进阶界面：展示进阶条件、属性/被动强化与确认操作。"""
import pygame

from settings import COLORS
from utils import get_font, wrap_text, get_ui_scale
from . import get_class_image


class ClassUIMixin:
    def draw_class_advance_screen(self, game_state):
        """绘制职业进阶界面（等级 + 楼层双条件，达成后可确认进阶）。"""
        from data.classes import (ADVANCED_PCT_STATS, ADVANCED_STAT_LABELS)

        self.overlay.set_alpha(205)
        self.overlay.fill((14, 12, 26))
        self.screen.blit(self.overlay, (0, 0))

        player = getattr(game_state, 'player', None)
        if player is None:
            return

        scale = get_ui_scale()
        title_font = get_font('TITLE')
        med_font = get_font('MEDIUM')
        small_font = get_font('SMALL')
        tiny_font = get_font('TINY')

        status = player.get_class_advancement_status(game_state)
        info = status.get('info') or {}
        base_name = status.get('base_name', '')
        advanced_name = status.get('advanced_name', '')

        footer_top = self.get_footer_top()
        panel_w = int(self.width * 0.88)
        panel_h = min(int(self.height * 0.86),
                      max(int(self.height * 0.62), footer_top - int(self.height * 0.03) - int(14 * scale)))
        panel_x = (self.width - panel_w) // 2
        panel_y = max(int(self.height * 0.025), (footer_top - panel_h) // 2)

        pygame.draw.rect(self.screen, (24, 22, 42), (panel_x, panel_y, panel_w, panel_h), border_radius=8)
        pygame.draw.rect(self.screen, COLORS['GOLD'], (panel_x, panel_y, panel_w, panel_h), 2, border_radius=8)

        # 标题与副标题
        title_surf = title_font.render("职业进阶", True, COLORS['GOLD'])
        self.screen.blit(title_surf, title_surf.get_rect(center=(self.width // 2, panel_y + int(panel_h * 0.055))))

        if status.get('advanced'):
            subtitle = f"{base_name} → {advanced_name}（已完成进阶）"
            subtitle_color = (130, 230, 180)
        else:
            subtitle = f"{base_name} → {advanced_name or '???'}"
            subtitle_color = COLORS['WHITE']
        subtitle_surf = med_font.render(subtitle, True, subtitle_color)
        self.screen.blit(subtitle_surf, subtitle_surf.get_rect(center=(self.width // 2, panel_y + int(panel_h * 0.125))))

        content_top = panel_y + int(panel_h * 0.175)
        content_bottom = panel_y + int(panel_h * 0.755)
        content_h = max(40, content_bottom - content_top)
        pad = int(panel_w * 0.025)
        gap = int(panel_w * 0.02)
        left_w = int(panel_w * 0.34)
        left_x = panel_x + pad
        right_x = left_x + left_w + gap
        right_w = panel_x + panel_w - pad - right_x

        # 左侧职业立绘卡片
        left_rect = pygame.Rect(left_x, content_top, left_w, content_h)
        pygame.draw.rect(self.screen, (32, 28, 50), left_rect, border_radius=6)
        pygame.draw.rect(self.screen, (100, 88, 140), left_rect, 1, border_radius=6)
        current_label = f"当前：{advanced_name if status.get('advanced') else base_name}"
        cur_surf = small_font.render(current_label, True, COLORS['GOLD'])
        tier_label = "已进阶" if status.get('advanced') else "基础职业"
        tier_surf = tiny_font.render(tier_label, True, (160, 160, 180))
        name_area_h = cur_surf.get_height() + tier_surf.get_height() + int(18 * scale)
        image_rect = pygame.Rect(left_rect.x + int(8 * scale), left_rect.y + int(8 * scale),
                                 left_rect.width - int(16 * scale),
                                 left_rect.height - name_area_h - int(8 * scale))
        char_image = get_class_image(getattr(player, 'char_class', ''))
        if char_image:
            self.blit_contained(char_image, image_rect, smooth=True)
        else:
            fallback = med_font.render(base_name, True, COLORS['GOLD'])
            self.screen.blit(fallback, fallback.get_rect(center=image_rect.center))

        tier_y = left_rect.bottom - int(6 * scale) - tier_surf.get_height()
        cur_y = tier_y - int(3 * scale) - cur_surf.get_height()
        self.screen.blit(cur_surf, cur_surf.get_rect(centerx=left_rect.centerx, top=cur_y))
        self.screen.blit(tier_surf, tier_surf.get_rect(centerx=left_rect.centerx, top=tier_y))

        # 右侧信息卡片
        right_rect = pygame.Rect(right_x, content_top, right_w, content_h)
        pygame.draw.rect(self.screen, (20, 19, 34), right_rect, border_radius=6)
        pygame.draw.rect(self.screen, (90, 82, 130), right_rect, 1, border_radius=6)

        def build_lines(font):
            lines = []
            if status.get('available'):
                if status.get('advanced'):
                    lines.append((f"当前职业：{advanced_name}", COLORS['GOLD']))
                else:
                    lines.append(("进阶条件", COLORS['GOLD']))
                    level_color = (130, 230, 150) if status.get('level_ok') else (255, 140, 120)
                    floor_color = (130, 230, 150) if status.get('floor_ok') else (255, 140, 120)
                    lines.append((f"角色等级达到 Lv.{status['required_level']}（当前 Lv.{status['current_level']}）"
                                  f" {'已达成' if status.get('level_ok') else '未达成'}", level_color))
                    lines.append((f"抵达第 {status['required_floor']} 层（当前第 {status['current_floor']} 层）"
                                  f" {'已达成' if status.get('floor_ok') else '未达成'}", floor_color))
                lines.append(("", COLORS['WHITE']))
                lines.append(("进阶奖励", COLORS['GOLD']))
                stat_bonus = info.get('stat_bonus') or {}
                if stat_bonus:
                    parts = []
                    for key, val in stat_bonus.items():
                        label = ADVANCED_STAT_LABELS.get(key, key)
                        parts.append(f"{label}+{int(val)}")
                    wrapped = wrap_text("属性加成：" + "  ".join(parts), font, right_rect.width - int(24 * scale))
                    for w in wrapped:
                        lines.append((w, (180, 220, 255)))
                passive_bonus = info.get('passive_bonus') or {}
                if passive_bonus:
                    parts = []
                    for key, val in passive_bonus.items():
                        label = ADVANCED_STAT_LABELS.get(key, key)
                        suffix = '%' if key in ADVANCED_PCT_STATS else ''
                        parts.append(f"{label}+{int(val)}{suffix}")
                    wrapped = wrap_text("被动强化：" + "  ".join(parts), font, right_rect.width - int(24 * scale))
                    for w in wrapped:
                        lines.append((w, (255, 210, 140)))
                reward = info.get('reward') or {}
                reward_parts = []
                if reward.get('skill_points'):
                    reward_parts.append(f"技能点+{int(reward['skill_points'])}")
                if reward.get('talent_points'):
                    reward_parts.append(f"天赋点+{int(reward['talent_points'])}")
                if reward_parts:
                    lines.append(("额外奖励：" + "  ".join(reward_parts), (150, 255, 180)))
                desc = info.get('description', '')
                if desc:
                    for w in wrap_text(desc, font, right_rect.width - int(24 * scale)):
                        lines.append((w, (175, 175, 195)))
            else:
                lines.append(("该职业暂未开放进阶", (255, 140, 120)))
            return lines

        inner_pad_x = int(14 * scale)
        inner_top = right_rect.y + int(10 * scale)
        avail_h = right_rect.height - int(20 * scale)
        text_font = small_font
        line_step = small_font.get_height() + int(5 * scale)
        lines = build_lines(text_font)
        if len(lines) * line_step > avail_h:
            text_font = tiny_font
            line_step = tiny_font.get_height() + int(4 * scale)
            lines = build_lines(text_font)

        y = inner_top
        max_bottom = right_rect.bottom - int(6 * scale)
        for text, color in lines:
            if not text:
                y += max(2, line_step // 3)
                continue
            if y + text_font.get_height() > max_bottom:
                break
            surf = text_font.render(text, True, color)
            max_w = right_rect.width - inner_pad_x * 2
            if surf.get_width() > max_w:
                # 极端分辨率下按字符截断，避免溢出卡片
                trunc = text
                while trunc and text_font.size(trunc + '…')[0] > max_w:
                    trunc = trunc[:-1]
                surf = text_font.render((trunc + '…') if trunc else '…', True, color)
            self.screen.blit(surf, (right_rect.x + inner_pad_x, y))
            y += line_step

        # 提示信息
        notice = getattr(game_state, 'class_notice_text', '')
        notice_y = panel_y + int(panel_h * 0.785)
        if notice:
            notice_color = getattr(game_state, 'class_notice_color', COLORS['WHITE'])
            notice_surf = small_font.render(notice, True, notice_color)
            self.screen.blit(notice_surf, notice_surf.get_rect(center=(self.width // 2, notice_y)))

        # 进阶按钮
        btn_w = max(int(220 * scale), int(panel_w * 0.34))
        btn_h = max(int(38 * scale), med_font.get_height() + int(14 * scale))
        btn_rect = pygame.Rect(self.width // 2 - btn_w // 2,
                               panel_y + int(panel_h * 0.82),
                               btn_w, btn_h)
        if status.get('advanced'):
            btn_text = "已完成进阶"
            enabled = False
            btn_color = (110, 110, 125)
            border_color = (80, 80, 95)
        elif status.get('can_advance'):
            confirm = bool(getattr(game_state, 'class_advance_confirm', False))
            btn_text = "再次点击确认进阶 [Enter]" if confirm else "职业进阶 [Enter]"
            enabled = True
            btn_color = (255, 220, 150) if confirm else (130, 240, 160)
            border_color = (255, 150, 80) if confirm else (120, 220, 140)
        else:
            btn_text = "尚未满足进阶条件"
            enabled = False
            btn_color = (120, 120, 135)
            border_color = (80, 80, 95)

        pygame.draw.rect(self.screen, (42, 38, 64) if enabled else (30, 28, 42), btn_rect, border_radius=5)
        pygame.draw.rect(self.screen, border_color, btn_rect, 2, border_radius=5)
        btn_surf = med_font.render(btn_text, True, btn_color)
        self.screen.blit(btn_surf, btn_surf.get_rect(center=btn_rect.center))
        if enabled:
            self.buttons.append({'action': 'class_advance_confirm', 'rect': btn_rect})

        self.draw_footer_hint("[Enter] 确认进阶  [ESC] 返回")
        self.draw_close_button('close_class_advance')
