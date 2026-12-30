# -*- coding: utf-8 -*-
"""技能管理独立界面：技能升级、满级觉醒分支与技能洗点。"""

import pygame

from settings import COLORS
from utils import get_font, wrap_text, get_ui_scale


class SkillUIMixin:
    def _draw_skill_button(self, rect, text, action, font, enabled=True, color=(120, 220, 140)):
        mouse = pygame.mouse.get_pos()
        hover = enabled and rect.collidepoint(mouse)
        bg = (45, 42, 68) if enabled else (30, 28, 42)
        border = color if enabled else (80, 80, 90)
        if hover:
            bg = (65, 60, 95)
        pygame.draw.rect(self.screen, bg, rect, border_radius=4)
        pygame.draw.rect(self.screen, border, rect, 1, border_radius=4)
        txt_color = color if enabled else (120, 120, 130)
        surf = font.render(text, True, txt_color)
        self.screen.blit(surf, surf.get_rect(center=rect.center))
        if enabled:
            self.buttons.append({'action': action, 'rect': rect})

    def draw_skill_manage_screen(self, game_state):
        """绘制技能管理界面：10 个技能卡片(2列x5行)、升级/觉醒/洗点。"""
        from data.classes import ELEMENT_CONFIG

        scale = get_ui_scale()
        self.overlay.set_alpha(205)
        self.overlay.fill((14, 12, 26))
        self.screen.blit(self.overlay, (0, 0))

        title_font = get_font('TITLE')
        med_font = get_font('MEDIUM')
        small_font = get_font('SMALL')

        player = game_state.player
        if player is None:
            return
        skills = list(getattr(player, 'skills', None) or [])
        skill_points = int(getattr(player, 'skill_points', 0) or 0)
        gold = int(getattr(player, 'gold', 0) or 0)
        mouse_pos = pygame.mouse.get_pos()
        game_state.skill_tooltip_lines = []

        class_name = player.__class__.__name__
        try:
            class_name = player.get_class_display_name()
        except Exception:
            from character import CLASSES
            class_name = CLASSES.get(getattr(player, 'char_class', ''), {}).get('name', getattr(player, 'char_class', ''))

        title_surf = title_font.render("技能管理", True, COLORS['GOLD'])
        self.screen.blit(title_surf, title_surf.get_rect(center=(self.width // 2, int(self.height * 0.055))))

        info_surf = med_font.render(
            f"{class_name}    可用技能点: {skill_points}    金币: {gold}",
            True, COLORS['LIGHT_GRAY'])
        self.screen.blit(info_surf, info_surf.get_rect(center=(self.width // 2, int(self.height * 0.105))))

        notice = getattr(game_state, 'skill_notice_text', '')
        if notice:
            color = getattr(game_state, 'skill_notice_color', COLORS['WHITE'])
            notice_surf = small_font.render(notice, True, color)
            self.screen.blit(notice_surf, notice_surf.get_rect(center=(self.width // 2, int(self.height * 0.138))))

        # 洗点费用与二次确认
        reset_cost = 100 + max(0, int(getattr(game_state, 'dungeon_floor', 1) or 1)) * 30
        total_spent = sum(max(0, lv - 1) for lv in getattr(player, 'skill_levels', []))
        confirm_reset = bool(getattr(game_state, 'skill_reset_confirm', False))
        can_reset = (total_spent > 0 or any(getattr(player, 'skill_awakenings', []) or [])) and gold >= reset_cost
        if confirm_reset:
            reset_text = f"[确认] 再次点击重置技能（花费 {reset_cost} 金币）"
            reset_color = (255, 130, 100) if can_reset else (120, 120, 130)
        else:
            reset_text = f"[重置技能] 返还技能点（花费 {reset_cost} 金币）"
            reset_color = (200, 160, 90) if can_reset else (120, 120, 130)
        reset_surf = small_font.render(reset_text, True, reset_color)
        reset_rect = reset_surf.get_rect(center=(self.width // 2, int(self.height * 0.166)))
        self.screen.blit(reset_surf, reset_rect)
        if can_reset:
            self.buttons.append({'action': 'skill_reset', 'rect': reset_rect.inflate(12, 8)})

        # 卡片网格 2 列 x 5 行
        top_y = int(self.height * 0.185)
        bottom_y = int(self.height * 0.905)
        grid_h = max(100, bottom_y - top_y)
        rows = max(1, (len(skills) + 1) // 2)
        gap_x = int(self.width * 0.015)
        gap_y = max(4, int(self.height * 0.008))
        col_w = (int(self.width * 0.94) - gap_x) // 2
        row_h = max(42, (grid_h - gap_y * (rows - 1)) // rows)
        start_x = (self.width - (col_w * 2 + gap_x)) // 2
        btn_h = max(int(small_font.get_height() * 1.15), int(20 * scale))

        elem_names = {'physical': '物理', 'fire': '火焰', 'ice': '冰霜', 'lightning': '雷电',
                      'poison': '毒素', 'shadow': '暗影'}
        awakening_names = {'power': '威力觉醒', 'swift': '迅捷觉醒'}
        hovered = None

        for idx, skill in enumerate(skills):
            row, col = divmod(idx, 2)
            rect = pygame.Rect(start_x + col * (col_w + gap_x), top_y + row * (row_h + gap_y),
                               col_w, row_h - 2)
            lvl = player.skill_levels[idx] if idx < len(player.skill_levels) else 1
            unlocked = player.is_skill_unlocked(idx)
            awakening = player.get_skill_awakening(idx)
            unlocked_at = player.get_skill_unlock_level(idx)
            card_bg = (26, 24, 42) if unlocked else (20, 19, 30)
            border = (90, 110, 160) if unlocked else (60, 60, 72)
            if unlocked and lvl >= 5:
                border = (220, 180, 90) if awakening is None else (130, 220, 180)
            pygame.draw.rect(self.screen, card_bg, rect, border_radius=6)
            pygame.draw.rect(self.screen, border, rect, 2 if rect.collidepoint(mouse_pos) else 1, border_radius=6)

            # 标题行
            title_color = COLORS['WHITE'] if unlocked else (130, 130, 145)
            title = f"[{idx + 1}] {skill.get('name', '技能')}  Lv.{lvl}/5"
            self.screen.blit(small_font.render(title, True, title_color), (rect.x + 8, rect.y + 4))
            if not unlocked:
                status_text = f"Lv.{unlocked_at} 解锁"
                status_color = (170, 150, 110)
            elif awakening:
                status_text = f"已觉醒·{awakening_names.get(awakening, awakening)}"
                status_color = (130, 230, 180)
            elif lvl >= 5:
                status_text = "可觉醒"
                status_color = (255, 210, 100)
            else:
                status_text = "已解锁"
                status_color = (130, 200, 140)
            status_surf = small_font.render(status_text, True, status_color)
            self.screen.blit(status_surf, (rect.right - status_surf.get_width() - 8, rect.y + 4))

            # 信息行
            skill_type = skill.get('type', 'physical')
            type_label = elem_names.get(skill_type, skill_type)
            mp_cost = player.get_skill_cost(idx)
            cd = player.get_skill_cooldown(idx)
            info = f"类型:{type_label}  MP:{mp_cost}  冷却:{cd}回合"
            if skill.get('hits'):
                info += f"  {skill['hits']}连击"
            self.screen.blit(small_font.render(info, True, COLORS['LIGHT_GRAY']), (rect.x + 8, rect.y + 4 + small_font.get_height() + 1))

            # 描述摘要（两行内）
            desc_lines = player.get_skill_description(idx)
            summary = '；'.join(desc_lines[:2]) if desc_lines else skill.get('desc', '')
            desc_area_w = rect.width - 16
            desc_y = rect.y + 4 + (small_font.get_height() + 1) * 2
            max_desc_lines = 2
            if unlocked and lvl >= 5 and awakening is None:
                max_desc_lines = 1
            wrapped = wrap_text(summary, small_font, desc_area_w)[:max_desc_lines]
            for li, line in enumerate(wrapped):
                self.screen.blit(small_font.render(line, True, (175, 175, 195)),
                                 (rect.x + 8, desc_y + li * (small_font.get_height() - 1)))

            # 底部按钮区
            btn_y = rect.bottom - btn_h - 4
            if unlocked:
                if lvl < 5:
                    can_up = skill_points > 0
                    btn_rect = pygame.Rect(rect.x + 8, btn_y, min(140, rect.width - 16), btn_h)
                    self._draw_skill_button(btn_rect, f"升级 (1点)", f'skill_manage_upgrade_{idx}',
                                            small_font, enabled=can_up, color=(120, 220, 140))
                elif awakening is None:
                    half_w = (rect.width - 20) // 2
                    r1 = pygame.Rect(rect.x + 8, btn_y, half_w, btn_h)
                    r2 = pygame.Rect(r1.right + 4, btn_y, half_w, btn_h)
                    self._draw_skill_button(r1, "威力觉醒", f'skill_awaken_{idx}_power',
                                            small_font, enabled=True, color=(255, 200, 100))
                    self._draw_skill_button(r2, "迅捷觉醒", f'skill_awaken_{idx}_swift',
                                            small_font, enabled=True, color=(120, 210, 255))
                else:
                    aw_surf = small_font.render(
                        f"觉醒效果: {'技能倍率 +25%' if awakening == 'power' else '冷却-1, MP-20%'}",
                        True, (130, 230, 180))
                    self.screen.blit(aw_surf, (rect.x + 8, btn_y + max(0, (btn_h - aw_surf.get_height()) // 2)))
            else:
                lock_surf = small_font.render(f"角色达到 {unlocked_at} 级后解锁", True, (150, 140, 120))
                self.screen.blit(lock_surf, (rect.x + 8, btn_y + max(0, (btn_h - lock_surf.get_height()) // 2)))

            if rect.collidepoint(mouse_pos):
                hovered = (rect, idx, skill, lvl, unlocked, awakening, unlocked_at)

        # 悬停完整详情弹窗
        if hovered and getattr(game_state, 'settings', {}).get('show_tips', True):
            rect, idx, skill, lvl, unlocked, awakening, unlocked_at = hovered
            tip_lines = []
            tip_lines.append((f"{skill.get('name', '技能')}  Lv.{lvl}/5", COLORS['GOLD']))
            if not unlocked:
                tip_lines.append((f"未解锁：角色达到 Lv.{unlocked_at} 解锁", (255, 130, 130)))
            elif awakening:
                tip_lines.append((f"已觉醒：{awakening_names.get(awakening, awakening)}", (130, 230, 180)))
            elif lvl >= 5:
                tip_lines.append(("已满级：可在卡片下方选择觉醒分支", (255, 210, 100)))
            else:
                tip_lines.append((f"升级：消耗 1 技能点（当前可用 {skill_points} 点）", COLORS['LIGHT_GRAY']))
            for line in player.get_skill_description(idx):
                tip_lines.append((line, COLORS['LIGHT_GRAY']))
            if unlocked and lvl < 5:
                tip_lines.append(("满级后可选择：威力觉醒(+25%倍率) 或 迅捷觉醒(冷却-1/MP-20%)",
                                  (170, 190, 255)))
            game_state.skill_tooltip_lines = [line for line, _ in tip_lines]
            tip_w = max(int(self.width * 0.26), min(int(self.width * 0.40), int(380 * scale)))
            pad = int(8 * scale)
            line_h = small_font.get_height() + 2
            wrapped_tip = []
            for line, color in tip_lines:
                for wl in wrap_text(line, small_font, tip_w - pad * 2):
                    wrapped_tip.append((wl, color))
            tip_h = pad * 2 + len(wrapped_tip) * line_h
            tip_x = mouse_pos[0] + 16
            tip_y = mouse_pos[1] + 16
            if tip_x + tip_w > self.width - 4:
                tip_x = mouse_pos[0] - tip_w - 16
            if tip_y + tip_h > self.height - 4:
                tip_y = mouse_pos[1] - tip_h - 16
            tip_x = max(4, min(tip_x, self.width - tip_w - 4))
            tip_y = max(4, min(tip_y, self.height - tip_h - 4))
            tip_bg = pygame.Surface((tip_w, tip_h), pygame.SRCALPHA)
            tip_bg.fill((18, 16, 28, 238))
            self.screen.blit(tip_bg, (tip_x, tip_y))
            pygame.draw.rect(self.screen, COLORS['GOLD'], (tip_x, tip_y, tip_w, tip_h), 2, border_radius=6)
            dy = tip_y + pad
            for wl, color in wrapped_tip:
                self.screen.blit(small_font.render(wl, True, color), (tip_x + pad, dy))
                dy += line_h

        self.draw_footer_hint("[鼠标] 升级技能/选择觉醒  [重置技能] 返还技能点  [K/ESC] 关闭", COLORS['WHITE'])
        self.draw_close_button('close_skill_manage')
