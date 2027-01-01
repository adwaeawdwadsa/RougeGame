# -*- coding: utf-8 -*-
"""技能管理独立界面：技能升级、满级觉醒分支与技能洗点。"""

import pygame

from settings import COLORS
from utils import get_font, wrap_text, get_ui_scale
from . import theme
from .battle_ui import get_skill_icon


class SkillUIMixin:
    def _draw_skill_button(self, rect, text, action, font, enabled=True, color=(120, 220, 140),
                           variant=None):
        hover = enabled and rect.collidepoint(pygame.mouse.get_pos())
        if variant is None:
            variant = 'secondary' if enabled else 'secondary'
        theme.draw_button(self.screen, rect, text, font, variant=variant, hover=hover,
                          enabled=enabled, accent=color, radius_px=theme.RADIUS_SM)
        if enabled:
            self.buttons.append({'action': action, 'rect': rect})

    def draw_skill_manage_screen(self, game_state):
        """绘制技能管理界面：10 个技能卡片(2列x5行)、升级/觉醒/洗点。"""
        from data.classes import ELEMENT_CONFIG, ADVANCED_SKILL_LEVEL_CAP

        scale = get_ui_scale()
        theme.draw_page_backdrop(self.screen, self.overlay, self.width, self.height,
                                 tint=(24, 18, 13), alpha=210, glow=theme.PRIMARY, glow_alpha=34)

        title_font = get_font('TITLE')
        med_font = get_font('MEDIUM')
        small_font = get_font('SMALL')
        tiny_font = get_font('TINY')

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

        title_surf = title_font.render("技能管理", True, theme.FOREGROUND)
        title_rect = theme.draw_title(self.screen, title_surf, (self.width // 2, int(self.height * 0.065)),
                                      icon=getattr(self, 'explore_icons', {}).get('skills'))

        # 信息徽标行
        info_y = int(self.height * 0.12)
        info_font = med_font
        class_surf = info_font.render(class_name, True, theme.PURPLE)
        gold_surf = info_font.render(f"金币 {gold}", True, theme.GOLD)
        total_w = class_surf.get_width() + gold_surf.get_width() + int(120 * scale)
        x = self.width // 2 - total_w // 2
        self.screen.blit(class_surf, class_surf.get_rect(midleft=(x, info_y)))
        theme.draw_badge(self.screen, (x + class_surf.get_width() + int(16 * scale), info_y),
                         f"可用技能点 {skill_points}", variant='success' if skill_points > 0 else 'secondary',
                         font=small_font, anchor='midleft', padding=11)
        self.screen.blit(gold_surf, gold_surf.get_rect(midleft=(x + class_surf.get_width() + int(140 * scale), info_y)))

        notice = getattr(game_state, 'skill_notice_text', '')
        if notice:
            color = getattr(game_state, 'skill_notice_color', COLORS['WHITE'])
            variant = 'success' if color[1] > color[0] else 'warning'
            theme.draw_badge(self.screen, (self.width // 2, int(self.height * 0.155)), notice,
                             variant=variant, font=small_font, anchor='center', padding=11)

        # 洗点费用与二次确认
        reset_cost = 100 + max(0, int(getattr(game_state, 'dungeon_floor', 1) or 1)) * 30
        total_spent = sum(max(0, lv - 1) for lv in getattr(player, 'skill_levels', []))
        confirm_reset = bool(getattr(game_state, 'skill_reset_confirm', False))
        can_reset = (total_spent > 0 or any(getattr(player, 'skill_awakenings', []) or [])) and gold >= reset_cost
        if confirm_reset:
            reset_text = f"[确认] 再次点击重置技能（花费 {reset_cost} 金币）"
        else:
            reset_text = f"重置技能（花费 {reset_cost} 金币）"
        reset_font = small_font
        reset_surf = reset_font.render(reset_text, True, (255, 200, 190) if can_reset else theme.MUTED_FG)
        reset_rect = reset_surf.get_rect(center=(self.width // 2, int(self.height * 0.176)))
        # 宽高留足九宫格按钮端帽空间, 避免文字超宽回退纯色样式
        reset_rect = reset_rect.inflate(int(54 * scale), int(14 * scale))
        reset_hover = can_reset and reset_rect.collidepoint(mouse_pos)
        theme.draw_button(self.screen, reset_rect, reset_text, reset_font,
                          variant='destructive' if (confirm_reset and can_reset) else 'outline',
                          hover=reset_hover, enabled=can_reset, radius_px=theme.RADIUS_SM)
        if can_reset:
            self.buttons.append({'action': 'skill_reset', 'rect': reset_rect})

        # 卡片网格 2 列 x 5 行(顶部避开重置按钮, 底部多利用一些空间)
        top_y = int(self.height * 0.202)
        bottom_y = int(self.height * 0.925)
        grid_h = max(100, bottom_y - top_y)
        rows = max(1, (len(skills) + 1) // 2)
        gap_x = int(self.width * 0.015)
        gap_y = max(4, int(self.height * 0.008))
        col_w = (int(self.width * 0.94) - gap_x) // 2
        row_h = max(42, (grid_h - gap_y * (rows - 1)) // rows)
        start_x = (self.width - (col_w * 2 + gap_x)) // 2
        btn_h = max(int(small_font.get_height() * 1.5), int(28 * scale))

        elem_names = {'physical': '物理', 'fire': '火焰', 'ice': '冰霜', 'lightning': '雷电',
                      'poison': '毒素', 'shadow': '暗影'}
        elem_colors = {'physical': theme.GOLD, 'fire': (255, 128, 90), 'ice': theme.INFO,
                       'lightning': (255, 232, 120), 'poison': theme.SUCCESS, 'shadow': theme.PURPLE}
        elem_variants = {'physical': 'gold', 'fire': 'destructive', 'ice': 'info',
                         'lightning': 'warning', 'poison': 'success', 'shadow': 'purple'}
        awakening_names = {'power': '威力觉醒', 'swift': '迅捷觉醒'}
        hovered = None
        char_class = getattr(player, 'char_class', '')

        for idx, skill in enumerate(skills):
            row, col = divmod(idx, 2)
            rect = pygame.Rect(start_x + col * (col_w + gap_x), top_y + row * (row_h + gap_y),
                               col_w, row_h - 2)
            lvl = player.skill_levels[idx] if idx < len(player.skill_levels) else 1
            max_lvl = player.get_skill_max_level() if hasattr(player, 'get_skill_max_level') else 5
            unlocked = player.is_skill_unlocked(idx)
            awakening = player.get_skill_awakening(idx)
            unlocked_at = player.get_skill_unlock_level(idx)
            hover = rect.collidepoint(mouse_pos)
            accent = None
            if unlocked:
                if lvl >= max_lvl:
                    accent = theme.GOLD if awakening is None else theme.SUCCESS
                else:
                    accent = theme.PRIMARY
            theme.draw_card(self.screen, rect, radius_px=theme.RADIUS_MD,
                            fill=theme.CARD if unlocked else (32, 24, 18),
                            hover=hover and unlocked, border=None if unlocked else (71, 56, 43),
                            accent=accent if hover else None, shadow=False, scale=scale)

            # 左侧技能图标
            icon_size = min(int(row_h * 0.62), int(44 * scale))
            icon_rect = pygame.Rect(rect.x + int(10 * scale),
                                    rect.y + (rect.height - int(btn_h) - int(6 * scale) - icon_size) // 2,
                                    icon_size, icon_size)
            icon_img = get_skill_icon(char_class, idx, icon_size) if unlocked else None
            if icon_img:
                self.screen.blit(icon_img, icon_img.get_rect(center=icon_rect.center))
            else:
                glyph = '锁' if not unlocked else str(idx + 1)
                theme.draw_icon_badge(self.screen, icon_rect, glyph,
                                      bg=theme.MUTED if unlocked else (36, 27, 21),
                                      fg=theme.PURPLE if unlocked else theme.MUTED_FG,
                                      font=small_font, radius_px=theme.RADIUS_SM)

            content_x = icon_rect.right + int(10 * scale)
            content_w = rect.right - content_x - int(10 * scale)

            # 标题行
            title_color = theme.FOREGROUND if unlocked else (132, 132, 148)
            title = f"{idx + 1}. {skill.get('name', '技能')}  Lv.{lvl}/{max_lvl}"
            title_surf = small_font.render(theme.truncate_text(title, small_font, content_w - int(78 * scale)),
                                           True, title_color)
            self.screen.blit(title_surf, (content_x, rect.y + int(5 * scale)))

            if not unlocked:
                status_text, status_variant = f"Lv.{unlocked_at} 解锁", 'secondary'
            elif awakening:
                status_text, status_variant = f"已觉醒·{awakening_names.get(awakening, awakening)}", 'success'
            elif lvl >= 5 and awakening is None:
                status_text, status_variant = "可觉醒", 'warning'
            elif lvl >= max_lvl:
                status_text, status_variant = "已满级", 'gold'
            else:
                status_text, status_variant = "已解锁", 'info'
            theme.draw_badge(self.screen, (rect.right - int(8 * scale), rect.y + int(6 * scale)),
                             status_text, variant=status_variant, font=tiny_font, anchor='midright')

            # 信息行 + 等级进度条
            skill_type = skill.get('type', 'physical')
            type_label = elem_names.get(skill_type, skill_type)
            mp_cost = player.get_skill_cost(idx)
            cd = player.get_skill_cooldown(idx)
            info = f"类型:{type_label}  MP:{mp_cost}  冷却:{cd}回合"
            if skill.get('hits'):
                info += f"  {skill['hits']}连击"
            info_y_pos = rect.y + int(5 * scale) + small_font.get_height() + int(1 * scale)
            info_surf = tiny_font.render(theme.truncate_text(info, tiny_font, content_w - int(70 * scale)),
                                         True, theme.MUTED_FG)
            self.screen.blit(info_surf, (content_x, info_y_pos + int(1 * scale)))
            bar_w = min(int(56 * scale), max(int(30 * scale), content_w // 4))
            bar_rect = pygame.Rect(rect.right - int(10 * scale) - bar_w,
                                   info_y_pos + tiny_font.get_height() // 2 + int(1 * scale),
                                   bar_w, max(4, int(5 * scale)))
            theme.draw_progress(self.screen, bar_rect, lvl / float(max_lvl),
                                color=elem_colors.get(skill_type, theme.PRIMARY), scale=scale)

            # 底部按钮区(先算按钮位置, 描述行数按按钮上方剩余高度收缩, 避免压住按钮)
            btn_y = rect.bottom - btn_h - int(4 * scale)
            # 描述摘要(最多两行, 空间不足时自动收为一行, 完整说明见悬停弹窗)
            desc_lines = player.get_skill_description(idx)
            summary = '；'.join(desc_lines[:2]) if desc_lines else skill.get('desc', '')
            desc_y = info_y_pos + max(small_font.get_height(), tiny_font.get_height()) + int(2 * scale)
            desc_line_h = tiny_font.get_height() - 1
            desc_avail = btn_y - int(2 * scale) - desc_y
            max_desc_lines = max(0, min(2, desc_avail // max(1, desc_line_h)))
            if unlocked and lvl >= 5 and awakening is None and max_desc_lines > 1:
                max_desc_lines = 1
            elif unlocked and lvl >= max_lvl and max_desc_lines > 1:
                max_desc_lines = 1
            all_desc = wrap_text(summary, tiny_font, content_w)
            wrapped = all_desc[:max_desc_lines]
            if len(all_desc) > len(wrapped) and wrapped:
                # 被截断时补省略号, 提示悬停可查看完整说明
                wrapped[-1] = theme.truncate_text(wrapped[-1] + '…', tiny_font, content_w)
            for li, line in enumerate(wrapped):
                ly = desc_y + li * desc_line_h
                if ly + tiny_font.get_height() > btn_y:
                    break
                self.screen.blit(tiny_font.render(line, True, (168, 170, 192)), (content_x, ly))
            if unlocked:
                if lvl < 5:
                    can_up = skill_points > 0
                    btn_rect = pygame.Rect(content_x, btn_y, min(int(120 * scale), content_w), btn_h)
                    self._draw_skill_button(btn_rect, "升级 (1点)", f'skill_manage_upgrade_{idx}',
                                            tiny_font, enabled=can_up, color=theme.SUCCESS,
                                            variant='secondary')
                elif lvl >= max_lvl and awakening is not None:
                    max_text = "已觉醒 · 技能满级"
                    max_surf = tiny_font.render(max_text, True, theme.GOLD)
                    self.screen.blit(max_surf, (content_x, btn_y + max(0, (btn_h - max_surf.get_height()) // 2)))
                elif awakening is None:
                    half_w = (content_w - int(6 * scale)) // 2
                    r1 = pygame.Rect(content_x, btn_y, half_w, btn_h)
                    r2 = pygame.Rect(r1.right + int(6 * scale), btn_y, half_w, btn_h)
                    self._draw_skill_button(r1, "威力觉醒", f'skill_awaken_{idx}_power',
                                            tiny_font, enabled=True, color=theme.WARNING, variant='secondary')
                    self._draw_skill_button(r2, "迅捷觉醒", f'skill_awaken_{idx}_swift',
                                            tiny_font, enabled=True, color=theme.INFO, variant='secondary')
                else:
                    # 已觉醒且未满上限（进阶后 6~7 级）：继续升级
                    can_up = skill_points > 0
                    btn_rect = pygame.Rect(content_x, btn_y, min(int(150 * scale), content_w), btn_h)
                    self._draw_skill_button(btn_rect, "突破升级 (1点)", f'skill_manage_upgrade_{idx}',
                                            tiny_font, enabled=can_up, color=theme.GOLD,
                                            variant='secondary')
            else:
                lock_surf = tiny_font.render(f"角色达到 {unlocked_at} 级后解锁", True, (148, 136, 112))
                self.screen.blit(lock_surf, (content_x, btn_y + max(0, (btn_h - lock_surf.get_height()) // 2)))

            if hover:
                hovered = (rect, idx, skill, lvl, unlocked, awakening, unlocked_at)

        # 悬停完整详情弹窗
        if hovered and getattr(game_state, 'settings', {}).get('show_tips', True):
            rect, idx, skill, lvl, unlocked, awakening, unlocked_at = hovered
            max_lvl = player.get_skill_max_level() if hasattr(player, 'get_skill_max_level') else 5
            tip_lines = []
            tip_lines.append((f"{skill.get('name', '技能')}  Lv.{lvl}/{max_lvl}", theme.GOLD))
            if not unlocked:
                tip_lines.append((f"未解锁：角色达到 Lv.{unlocked_at} 解锁", theme.DESTRUCTIVE))
            elif lvl >= max_lvl:
                if awakening:
                    tip_lines.append((f"已觉醒：{awakening_names.get(awakening, awakening)}（技能已满级）", theme.SUCCESS))
                else:
                    tip_lines.append(("已满级：可在卡片下方选择觉醒分支", theme.WARNING))
            elif lvl >= 5 and awakening is None:
                tip_lines.append(("可在卡片下方选择觉醒分支", theme.WARNING))
                tip_lines.append((f"升级：消耗 1 技能点（当前可用 {skill_points} 点）", theme.MUTED_FG))
            elif awakening:
                tip_lines.append((f"已觉醒：{awakening_names.get(awakening, awakening)}", theme.SUCCESS))
                tip_lines.append((f"突破升级：消耗 1 技能点（当前可用 {skill_points} 点）", theme.MUTED_FG))
            else:
                tip_lines.append((f"升级：消耗 1 技能点（当前可用 {skill_points} 点）", theme.MUTED_FG))
            for line in player.get_skill_description(idx):
                tip_lines.append((line, theme.MUTED_FG))
            if unlocked and lvl < 5:
                tip_lines.append(("5级后可选择：威力觉醒(+25%倍率) 或 迅捷觉醒(冷却-1/MP-20%)",
                                  theme.INFO))
            if unlocked and lvl >= 5 and max_lvl < ADVANCED_SKILL_LEVEL_CAP:
                tip_lines.append((f"职业进阶后技能上限由 5 级提升至 {ADVANCED_SKILL_LEVEL_CAP} 级",
                                  theme.INFO))
            game_state.skill_tooltip_lines = [line for line, _ in tip_lines]
            tip_w = max(int(self.width * 0.26), min(int(self.width * 0.40), int(380 * scale)))
            pad = int(10 * scale)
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
            tip_rect = pygame.Rect(tip_x, tip_y, tip_w, tip_h)
            theme.draw_dialog(self.screen, tip_rect, accent=theme.GOLD, scale=scale)
            dy = tip_y + pad
            for wl, color in wrapped_tip:
                self.screen.blit(small_font.render(wl, True, color), (tip_x + pad, dy))
                dy += line_h

        self.draw_footer_hint("[鼠标] 升级技能/选择觉醒  [重置技能] 返还技能点  [K/ESC] 关闭", COLORS['WHITE'])
