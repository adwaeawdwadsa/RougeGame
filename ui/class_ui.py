# -*- coding: utf-8 -*-
"""职业进阶界面：展示进阶条件、属性/被动强化与确认操作。"""
import pygame

from settings import COLORS
from utils import get_font, wrap_text, get_ui_scale
from . import get_class_image
from . import theme


class ClassUIMixin:
    def draw_class_advance_screen(self, game_state):
        """绘制职业进阶界面（等级 + 楼层双条件，达成后可确认进阶）。"""
        from data.classes import (ADVANCED_PCT_STATS, ADVANCED_STAT_LABELS,
                                  BASE_SKILL_LEVEL_CAP, ADVANCED_SKILL_LEVEL_CAP)

        theme.draw_page_backdrop(self.screen, self.overlay, self.width, self.height,
                                 tint=(24, 18, 13), alpha=212, glow=theme.PURPLE, glow_alpha=34)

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
        panel_rect = pygame.Rect(panel_x, panel_y, panel_w, panel_h)
        theme.draw_card(self.screen, panel_rect, accent=theme.PURPLE, radius_px=theme.RADIUS_XL,
                        fill=(34, 26, 20), shadow=True, scale=scale)

        # 标题与副标题
        title_surf = title_font.render("职业进阶", True, theme.FOREGROUND)
        theme.draw_title(self.screen, title_surf, (self.width // 2, panel_y + int(panel_h * 0.055)),
                         icon=getattr(self, 'explore_icons', {}).get('class_advance'))
        theme.draw_badge(self.screen,
                         (panel_x + int(panel_w * 0.035), panel_y + int(panel_h * 0.045)),
                         "进阶不可逆" if not status.get('advanced') else "已进阶",
                         variant='purple' if not status.get('advanced') else 'success',
                         font=tiny_font)

        if status.get('advanced'):
            subtitle = f"{base_name} → {advanced_name}（已完成进阶）"
            subtitle_color = theme.SUCCESS
        else:
            subtitle = f"{base_name} → {advanced_name or '???'}"
            subtitle_color = theme.FOREGROUND
        subtitle_surf = med_font.render(subtitle, True, subtitle_color)
        self.screen.blit(subtitle_surf, subtitle_surf.get_rect(
            center=(self.width // 2, panel_y + int(panel_h * 0.125))))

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
        theme.draw_card(self.screen, left_rect, radius_px=theme.RADIUS_LG, fill=theme.CARD,
                        shadow=False, accent=theme.GOLD if status.get('advanced') else None)
        current_label = f"当前：{advanced_name if status.get('advanced') else base_name}"
        cur_surf = small_font.render(current_label, True, theme.GOLD)
        tier_label = "已进阶" if status.get('advanced') else "基础职业"
        tier_surf = tiny_font.render(tier_label, True, theme.MUTED_FG)
        name_area_h = cur_surf.get_height() + tier_surf.get_height() + int(18 * scale)
        image_rect = pygame.Rect(left_rect.x + int(8 * scale), left_rect.y + int(10 * scale),
                                 left_rect.width - int(16 * scale),
                                 left_rect.height - name_area_h - int(10 * scale))
        char_image = get_class_image(getattr(player, 'char_class', ''))
        if char_image:
            self.blit_contained(char_image, image_rect, smooth=True)
        else:
            fallback = med_font.render(base_name, True, theme.GOLD)
            self.screen.blit(fallback, fallback.get_rect(center=image_rect.center))

        tier_y = left_rect.bottom - int(8 * scale) - tier_surf.get_height()
        cur_y = tier_y - int(3 * scale) - cur_surf.get_height()
        self.screen.blit(cur_surf, cur_surf.get_rect(centerx=left_rect.centerx, top=cur_y))
        self.screen.blit(tier_surf, tier_surf.get_rect(centerx=left_rect.centerx, top=tier_y))

        # 右侧信息卡片
        right_rect = pygame.Rect(right_x, content_top, right_w, content_h)
        theme.draw_card(self.screen, right_rect, radius_px=theme.RADIUS_LG, fill=(30, 23, 17),
                        shadow=False)

        inner_pad_x = int(16 * scale)
        inner_top = right_rect.y + int(12 * scale)
        content_w = right_rect.width - inner_pad_x * 2

        def render_lines(font, line_step):
            """返回需要绘制的 (text, color, kind) 列表；kind 用于特殊排版。"""
            rows = []
            if status.get('available'):
                if status.get('advanced'):
                    rows.append((f"当前职业：{advanced_name}", theme.GOLD, 'text'))
                    growth_bonus = info.get('growth_bonus') or {}
                    if growth_bonus:
                        parts = []
                        for key, val in growth_bonus.items():
                            label = ADVANCED_STAT_LABELS.get(key, key)
                            parts.append(f"{label}+{int(val)}")
                        for w in wrap_text("成长加成（每级）：" + "  ".join(parts), font, content_w):
                            rows.append((w, theme.SUCCESS, 'text'))
                    rows.append((f"技能等级上限：{ADVANCED_SKILL_LEVEL_CAP} 级（已生效）", theme.GOLD, 'text'))
                else:
                    rows.append(("进阶条件", theme.GOLD, 'section'))
                    level_color = theme.SUCCESS if status.get('level_ok') else theme.DESTRUCTIVE
                    floor_color = theme.SUCCESS if status.get('floor_ok') else theme.DESTRUCTIVE
                    rows.append((f"角色等级达到 Lv.{status['required_level']}（当前 Lv.{status['current_level']}）"
                                 f" {'已达成' if status.get('level_ok') else '未达成'}", level_color, 'text'))
                    rows.append((f"抵达第 {status['required_floor']} 层（当前第 {status['current_floor']} 层）"
                                 f" {'已达成' if status.get('floor_ok') else '未达成'}", floor_color, 'text'))
                rows.append(("", theme.FOREGROUND, 'spacer'))
                rows.append(("进阶奖励", theme.GOLD, 'section'))
                stat_bonus = info.get('stat_bonus') or {}
                if stat_bonus:
                    parts = []
                    for key, val in stat_bonus.items():
                        label = ADVANCED_STAT_LABELS.get(key, key)
                        parts.append(f"{label}+{int(val)}")
                    for w in wrap_text("属性加成：" + "  ".join(parts), font, content_w):
                        rows.append((w, theme.INFO, 'text'))
                passive_bonus = info.get('passive_bonus') or {}
                if passive_bonus:
                    parts = []
                    for key, val in passive_bonus.items():
                        label = ADVANCED_STAT_LABELS.get(key, key)
                        suffix = '%' if key in ADVANCED_PCT_STATS else ''
                        parts.append(f"{label}+{int(val)}{suffix}")
                    for w in wrap_text("被动强化：" + "  ".join(parts), font, content_w):
                        rows.append((w, theme.WARNING, 'text'))
                growth_bonus = info.get('growth_bonus') or {}
                if growth_bonus:
                    parts = []
                    for key, val in growth_bonus.items():
                        label = ADVANCED_STAT_LABELS.get(key, key)
                        parts.append(f"{label}+{int(val)}")
                    for w in wrap_text("成长加成（进阶后每级）：" + "  ".join(parts), font, content_w):
                        rows.append((w, theme.SUCCESS, 'text'))
                reward = info.get('reward') or {}
                reward_parts = []
                if reward.get('skill_points'):
                    reward_parts.append(f"技能点+{int(reward['skill_points'])}")
                if reward.get('talent_points'):
                    reward_parts.append(f"天赋点+{int(reward['talent_points'])}")
                if reward_parts:
                    rows.append(("额外奖励：" + "  ".join(reward_parts), theme.SUCCESS, 'text'))
                rows.append((f"进阶特权：技能等级上限 {BASE_SKILL_LEVEL_CAP} → {ADVANCED_SKILL_LEVEL_CAP} 级",
                             theme.GOLD, 'text'))
                desc = info.get('description', '')
                if desc:
                    for w in wrap_text(desc, font, content_w):
                        rows.append((w, theme.MUTED_FG, 'text'))
            else:
                rows.append(("该职业暂未开放进阶", theme.DESTRUCTIVE, 'text'))
            return rows

        avail_h = right_rect.height - int(24 * scale)
        text_font = small_font
        line_step = small_font.get_height() + int(5 * scale)
        rows = render_lines(text_font, line_step)
        total_h = sum((max(2, line_step // 3) if kind == 'spacer' else line_step) for _, _, kind in rows)
        if total_h > avail_h:
            text_font = tiny_font
            line_step = tiny_font.get_height() + int(4 * scale)
            rows = render_lines(text_font, line_step)

        y = inner_top
        max_bottom = right_rect.bottom - int(8 * scale)
        for text, color, kind in rows:
            if kind == 'spacer':
                y += max(2, line_step // 3)
                continue
            if kind == 'section':
                y += int(2 * scale)
                y = theme.draw_section_header(self.screen, right_rect.x + inner_pad_x, y, text,
                                              text_font, accent=color,
                                              divider_width=content_w) + int(2 * scale)
                continue
            if y + text_font.get_height() > max_bottom:
                break
            shown = theme.truncate_text(text, text_font, content_w)
            surf = text_font.render(shown, True, color)
            self.screen.blit(surf, (right_rect.x + inner_pad_x, y))
            y += line_step

        # 提示信息
        notice = getattr(game_state, 'class_notice_text', '')
        notice_y = panel_y + int(panel_h * 0.785)
        if notice:
            notice_color = getattr(game_state, 'class_notice_color', theme.FOREGROUND)
            variant = 'success' if notice_color[1] > notice_color[0] else 'warning'
            theme.draw_badge(self.screen, (self.width // 2, notice_y), notice, variant=variant,
                             font=small_font, anchor='center', padding=12)

        # 进阶按钮
        btn_w = max(int(220 * scale), int(panel_w * 0.34))
        btn_h = max(int(38 * scale), med_font.get_height() + int(14 * scale))
        btn_rect = pygame.Rect(self.width // 2 - btn_w // 2,
                               panel_y + int(panel_h * 0.82),
                               btn_w, btn_h)
        confirm = bool(getattr(game_state, 'class_advance_confirm', False))
        if status.get('advanced'):
            btn_text, enabled, variant, selected = "已完成进阶", False, 'secondary', False
        elif status.get('can_advance'):
            btn_text = "再次点击确认进阶 [Enter]" if confirm else "职业进阶 [Enter]"
            enabled, variant, selected = True, ('destructive' if confirm else 'default'), True
        else:
            btn_text, enabled, variant, selected = "尚未满足进阶条件", False, 'secondary', False
        hover = enabled and btn_rect.collidepoint(pygame.mouse.get_pos())
        theme.draw_button(self.screen, btn_rect, btn_text, med_font, variant=variant,
                          selected=selected, hover=hover, enabled=enabled, accent=theme.PURPLE)
        if enabled:
            self.buttons.append({'action': 'class_advance_confirm', 'rect': btn_rect})

        self.draw_footer_hint("[Enter] 确认进阶  [ESC] 返回")
