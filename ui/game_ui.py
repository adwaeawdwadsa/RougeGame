# game_ui.py
import pygame
import math

from settings import *
from utils import get_font, wrap_text, get_ui_scale
from . import theme


_DESC_CLOSING_PUNCT = '，。！？；：、）》」』】…'


def _wrap_room_desc(text, font, max_w):
    """房间描述换行：避免行首出现孤立标点（如「！」单独一行），必要时把上一行末字一起带下来。"""
    lines = wrap_text(text, font, max_w)
    for i in range(1, len(lines)):
        while lines[i] and lines[i][0] in _DESC_CLOSING_PUNCT and len(lines[i - 1]) > 1:
            lines[i] = lines[i - 1][-1] + lines[i]
            lines[i - 1] = lines[i - 1][:-1]
    return lines


class GameUIMixin:
    def draw_room_select(self, game_state):
        """绘制房间选择界面"""
        theme.draw_page_backdrop(self.screen, self.overlay, self.width, self.height,
                                 tint=(25, 19, 14), alpha=210, glow=(96, 78, 190), glow_alpha=32)

        title_font = get_font('TITLE')
        med_font = get_font('MEDIUM')
        small_font = get_font('SMALL')
        scale = get_ui_scale()

        title = title_font.render("选择房间", True, theme.FOREGROUND)
        title_rect = title.get_rect(center=(self.width // 2, int(self.height * 0.065)))
        self.screen.blit(title, title_rect)
        line_w = max(int(54 * scale), title_rect.width // 3)
        line_rect = pygame.Rect(0, 0, line_w, max(2, int(3 * scale)))
        line_rect.center = (self.width // 2, title_rect.bottom + int(6 * scale))
        pygame.draw.rect(self.screen, theme.PRIMARY, line_rect, border_radius=line_rect.height // 2)

        subtitle = small_font.render(f"第 {game_state.dungeon_floor} 层 — 选择你要前往的房间", True, theme.MUTED_FG)
        subtitle_rect = subtitle.get_rect(center=(self.width // 2,
                                                  line_rect.bottom + int(16 * scale) + small_font.get_height() // 2))
        self.screen.blit(subtitle, subtitle_rect)

        rooms = game_state.room_choices
        if not rooms:
            return

        card_w = int(self.width * 0.24)
        gap = int(self.width * 0.02)
        pad_x = int(14 * scale)
        top_pad = int(24 * scale)
        # 所有卡片都预留顶部标签行, 稀有房间标签出现时图标/名称仍与其他卡片对齐
        badge_h = small_font.get_height() + int(6 * scale)
        header_gap = int(10 * scale)
        box_size = int(card_w * 0.40)
        name_gap = int(16 * scale)
        desc_gap = int(12 * scale)
        line_h = small_font.get_height() + int(3 * scale)
        bottom_pad = int(24 * scale)

        wrapped_descs = [_wrap_room_desc(room.desc, small_font, card_w - pad_x * 2)[:4] for room in rooms]
        max_lines = max(1, max(len(lines) for lines in wrapped_descs))
        card_h = (top_pad + badge_h + header_gap + box_size + name_gap + med_font.get_height()
                  + desc_gap + line_h * max_lines + bottom_pad)
        card_h = min(card_h, int(self.height * 0.60))

        total_w = len(rooms) * card_w + (len(rooms) - 1) * gap
        start_x = (self.width - total_w) // 2
        # 卡片组在副标题与底部提示之间垂直居中, 避免整体偏上
        footer_top = self.get_footer_top()
        area_top = subtitle_rect.bottom + int(16 * scale)
        area_bottom = footer_top - int(12 * scale)
        card_y = area_top + max(0, (area_bottom - area_top - card_h) // 2)
        mouse = pygame.mouse.get_pos()

        for idx, room in enumerate(rooms):
            x = start_x + idx * (card_w + gap)
            is_selected = (idx == game_state.selected_room_index)
            is_hidden = getattr(room, 'hidden', False)
            card_rect = pygame.Rect(x, card_y, card_w, card_h)
            hover = card_rect.collidepoint(mouse)

            theme.draw_card(self.screen, card_rect, selected=is_selected, hover=hover,
                            accent=room.color if is_selected else None,
                            radius_px=theme.RADIUS_LG, accent_bar=is_selected)

            # 隐藏房间闪烁效果(开启"减少闪烁"时使用静态光晕)
            if is_hidden:
                if game_state.settings.get('reduce_flash', False):
                    glow_alpha = 58
                else:
                    pulse = 0.5 + 0.5 * math.sin(pygame.time.get_ticks() / 200.0)
                    glow_alpha = int(36 + 44 * pulse)
                # 只在卡片外沿绘制光环, 避免整卡叠加高亮盖住文字
                glow_pad = int(8 * scale)
                glow_rect = pygame.Rect(0, 0, card_w + glow_pad * 2, card_h + glow_pad * 2)
                glow = pygame.Surface(glow_rect.size, pygame.SRCALPHA)
                pygame.draw.rect(glow, (room.color[0], room.color[1], room.color[2], glow_alpha), glow.get_rect(),
                                 border_radius=theme.radius(theme.RADIUS_LG) + glow_pad)
                pygame.draw.rect(glow, (0, 0, 0, 0),
                                 pygame.Rect(glow_pad, glow_pad, card_w, card_h),
                                 border_radius=theme.radius(theme.RADIUS_LG))
                self.screen.blit(glow, (x - glow_pad, card_y - glow_pad), special_flags=pygame.BLEND_RGBA_ADD)
                theme.draw_badge(self.screen, (x + card_w // 2, card_y + top_pad + badge_h // 2),
                                 "★ 稀有房间 ★", variant='gold', font=small_font, anchor='center')

            self.buttons.append({
                'action': f'room_select_{idx}',
                'rect': card_rect,
            })

            # 内容自上而下排布: 图标框 → 房间名 → 描述, 全部水平居中
            cursor_y = card_y + top_pad + badge_h + header_gap
            icon_rect = pygame.Rect(0, 0, box_size, box_size)
            icon_rect.midtop = (x + card_w // 2, cursor_y)
            theme.draw_icon_badge(self.screen, icon_rect, room.icon,
                                  bg=theme.MUTED, fg=room.color, font=title_font,
                                  radius_px=theme.RADIUS_LG)

            cursor_y = icon_rect.bottom + name_gap
            name_surf = med_font.render(room.name, True, room.color)
            name_rect = name_surf.get_rect(midtop=(x + card_w // 2, cursor_y))
            self.screen.blit(name_surf, name_rect)

            cursor_y = name_rect.bottom + desc_gap
            for di, line in enumerate(wrapped_descs[idx]):
                ds = small_font.render(line, True, theme.MUTED_FG)
                self.screen.blit(ds, ds.get_rect(midtop=(x + card_w // 2, cursor_y + di * line_h)))

            if is_selected:
                arrow = med_font.render("◀", True, theme.GOLD)
                self.screen.blit(arrow, (x - int(22 * scale), card_y + card_h // 2 - arrow.get_height() // 2))
                arrow2 = med_font.render("▶", True, theme.GOLD)
                self.screen.blit(arrow2, (x + card_w + int(8 * scale), card_y + card_h // 2 - arrow2.get_height() // 2))

        self.draw_footer_hint("[←→] 选择  [Enter/鼠标] 确认", theme.MUTED_FG, reserve_right=False)

    def draw_random_event(self, game_state):
        """绘制随机事件界面"""
        theme.draw_page_backdrop(self.screen, self.overlay, self.width, self.height,
                                 tint=(24, 17, 13), alpha=214, glow=(150, 118, 60), glow_alpha=30)

        title_font = get_font('TITLE')
        med_font = get_font('MEDIUM')
        small_font = get_font('SMALL')
        scale = get_ui_scale()

        event = game_state.pending_random_event
        if not event:
            return

        panel_w = int(self.width * 0.5)
        panel_h = int(self.height * 0.65)
        panel_x = (self.width - panel_w) // 2
        panel_y = (self.height - panel_h) // 2
        theme.draw_dialog(self.screen, pygame.Rect(panel_x, panel_y, panel_w, panel_h), accent=theme.GOLD)

        # 事件图标徽章 + 地区标签(卡牌式表现)
        glyph = '事'
        for kw, g in (('宝箱', '宝'), ('藏宝', '宝'), ('商', '商'), ('贩', '商'), ('祭', '祭'),
                      ('神', '祭'), ('怪', '战'), ('战', '战'), ('袭', '战'), ('泉', '泉'),
                      ('休', '泉'), ('书', '书'), ('图', '图'), ('王', '王')):
            if kw in event.title:
                glyph = g
                break
        icon_size = int(panel_h * 0.14)
        icon_rect = pygame.Rect(panel_x + int(panel_w * 0.08),
                                panel_y + int(panel_h * 0.11) - icon_size // 2,
                                icon_size, icon_size)
        theme.draw_icon_badge(self.screen, icon_rect, glyph, bg=theme.MUTED,
                              fg=theme.GOLD, font=med_font, radius_px=theme.RADIUS_LG)
        region_id = getattr(event, 'region_id', None)
        if region_id:
            try:
                from world_map import get_region
                region_name = get_region(region_id).get('name', region_id)
            except Exception:
                region_name = str(region_id)
            theme.draw_badge(self.screen, (icon_rect.right + int(8 * scale), icon_rect.centery),
                             region_name, variant='info', font=small_font, anchor='midleft')

        title = title_font.render(f"【{event.title}】", True, theme.GOLD)
        theme.draw_title(self.screen, title, (self.width // 2, panel_y + int(panel_h * 0.11)),
                         icon=getattr(self, 'explore_icons', {}).get('event'), scale=scale)

        desc_lines = wrap_text(event.desc, med_font, panel_w - int(48 * scale))
        desc_line_h = med_font.get_height() + int(4 * scale)
        for di, line in enumerate(desc_lines):
            ds = med_font.render(line, True, theme.MUTED_FG)
            self.screen.blit(ds, ds.get_rect(center=(self.width // 2, panel_y + int(panel_h * 0.25) + di * desc_line_h)))

        choice_y = panel_y + int(panel_h * 0.45)
        choice_h = int(panel_h * 0.1)
        choice_w = panel_w - int(48 * scale)
        choice_x = panel_x + int(24 * scale)
        mouse = pygame.mouse.get_pos()
        for ci, choice in enumerate(event.choices):
            cy = choice_y + ci * (choice_h + int(10 * scale))
            is_sel = (ci == game_state.selected_room_index)
            choice_rect = pygame.Rect(choice_x, cy, choice_w, choice_h)
            hover = choice_rect.collidepoint(mouse)
            theme.draw_button(self.screen, choice_rect, f"{ci + 1}. {choice['text']}", med_font,
                              variant='default' if is_sel else 'secondary',
                              selected=is_sel, hover=hover, radius_px=theme.RADIUS_MD)

            self.buttons.append({
                'action': f'event_choice_{ci}',
                'rect': choice_rect,
            })

        hint = small_font.render("[↑↓/数字键] 选择  [Enter/鼠标] 确认", True, theme.MUTED_FG)
        hint_y = panel_y + panel_h - small_font.get_height() - int(10 * scale)
        self.screen.blit(hint, hint.get_rect(center=(self.width // 2, hint_y + small_font.get_height() // 2)))

    def draw_random_event_result(self, game_state):
        """绘制随机事件结果确认界面（选择生效后停留，避免结果一闪而过）"""
        theme.draw_page_backdrop(self.screen, self.overlay, self.width, self.height,
                                 tint=(26, 19, 14), alpha=214, glow=(70, 140, 110), glow_alpha=28)

        title_font = get_font('TITLE')
        med_font = get_font('MEDIUM')
        small_font = get_font('SMALL')

        panel_w = int(self.width * 0.5)
        panel_h = int(self.height * 0.45)
        panel_x = (self.width - panel_w) // 2
        panel_y = (self.height - panel_h) // 2
        theme.draw_dialog(self.screen, pygame.Rect(panel_x, panel_y, panel_w, panel_h), accent=theme.SUCCESS)

        title = title_font.render(f"【{game_state.event_result_title or '事件结果'}】", True, theme.SUCCESS)
        title_rect = theme.draw_title(self.screen, title, (self.width // 2, panel_y + int(panel_h * 0.15)),
                                      icon=getattr(self, 'explore_icons', {}).get('event_result'))

        # 底部提示行与按钮自下而上排布，避免缩放后重叠/裁切
        scale = get_ui_scale()
        hint_text = "[Enter/空格/ESC/鼠标] 继续"
        hint_h = small_font.get_height()
        hint_center_y = panel_y + panel_h - int(12 * scale) - hint_h // 2
        btn_w, btn_h = int(panel_w * 0.35), max(int(panel_h * 0.14), med_font.get_height() + int(16 * scale))
        btn_x = (self.width - btn_w) // 2
        btn_y = hint_center_y - hint_h // 2 - int(8 * scale) - btn_h

        result_text = game_state.event_result_text or ''
        result_lines = wrap_text(result_text, med_font, panel_w - int(60 * scale))
        result_line_h = med_font.get_height() + int(6 * scale)
        area_top = title_rect.bottom + int(10 * scale)
        area_bottom = btn_y - int(10 * scale)
        max_lines = max(1, (area_bottom - area_top) // result_line_h)
        if len(result_lines) > max_lines:
            result_lines = result_lines[:max_lines]
            result_lines[-1] = result_lines[-1][:max(1, len(result_lines[-1]) - 1)] + '…'
        total_h = len(result_lines) * result_line_h
        start_y = area_top + max(0, (area_bottom - area_top - total_h) // 2) + result_line_h // 2
        for li, line in enumerate(result_lines):
            rs = med_font.render(line, True, theme.FOREGROUND)
            self.screen.blit(rs, rs.get_rect(center=(self.width // 2, start_y + li * result_line_h)))

        btn_rect = pygame.Rect(btn_x, btn_y, btn_w, btn_h)
        theme.draw_button(self.screen, btn_rect, "继 续", med_font, variant='default',
                          hover=btn_rect.collidepoint(pygame.mouse.get_pos()),
                          accent=theme.SUCCESS, radius_px=theme.RADIUS_MD, shadow=True)
        self.buttons.append({'action': 'event_result_close', 'rect': btn_rect})

        hint = small_font.render(hint_text, True, theme.MUTED_FG)
        self.screen.blit(hint, hint.get_rect(center=(self.width // 2, hint_center_y)))

    def draw_save_load_screen(self, game_state):
        """绘制存档/读档界面"""
        theme.draw_page_backdrop(self.screen, self.overlay, self.width, self.height,
                                 tint=(24, 18, 13), alpha=212, glow=(96, 78, 190), glow_alpha=32)

        import save_manager

        title_font = get_font('TITLE')
        med_font = get_font('MEDIUM')
        small_font = get_font('SMALL')
        scale = get_ui_scale()

        from action_dispatch import is_in_multiplayer
        if is_in_multiplayer(game_state):
            self._draw_mp_save_load_screen(game_state, save_manager, title_font, med_font, small_font, scale)
            return

        is_save = (game_state.active_menu == 'save_slot')
        title_text = "存档" if is_save else "读档"
        accent = theme.GOLD if is_save else theme.INFO

        title = title_font.render(title_text, True, theme.FOREGROUND)
        title_rect = theme.draw_title(self.screen, title, (self.width // 2, int(self.height * 0.08)),
                                      icon=getattr(self, 'explore_icons', {}).get('save' if is_save else 'load'), scale=scale)
        line_w = max(int(54 * scale), title_rect.width // 3)
        line_rect = pygame.Rect(0, 0, line_w, max(2, int(3 * scale)))
        line_rect.center = (self.width // 2, title_rect.bottom + int(6 * scale))
        pygame.draw.rect(self.screen, accent, line_rect, border_radius=line_rect.height // 2)

        slots, auto_info = save_manager.list_slots()
        selected = getattr(game_state, 'selected_save_slot', 0)

        panel_w = int(self.width * 0.6)
        panel_h = int(self.height * 0.7)
        panel_x = (self.width - panel_w) // 2
        panel_y = int(self.height * 0.15)
        panel_rect = pygame.Rect(panel_x, panel_y, panel_w, panel_h)
        theme.draw_card(self.screen, panel_rect, accent=accent, radius_px=theme.RADIUS_LG)
        # 内容内缩九宫格边框厚度, 避免存档行/底部按钮压在雕花边框上
        edge_pad = theme.texture_pad(panel_rect, 'panel')
        inner_x = panel_x + edge_pad
        inner_y = panel_y + edge_pad
        inner_w = panel_w - edge_pad * 2
        inner_h = panel_h - edge_pad * 2

        btn_h = max(int(34 * scale), med_font.get_height() + int(12 * scale))
        btn_gap = int(12 * scale)
        rows_top = inner_y + int(4 * scale)
        rows_bottom = inner_y + inner_h - btn_h - btn_gap - int(4 * scale)
        gap = int(8 * scale)
        slot_h = max(int(56 * scale), (rows_bottom - rows_top - gap * 3) // 4)

        all_slots = [auto_info] + list(slots)
        slot_labels = ['自动存档', '槽位1', '槽位2', '槽位3']
        mouse = pygame.mouse.get_pos()

        for si, (slot_info, label) in enumerate(zip(all_slots, slot_labels)):
            sy = rows_top + si * (slot_h + gap)
            is_sel = (selected == -1 and si == 0) or (selected == si - 1 and si > 0)
            slot_rect = pygame.Rect(inner_x + int(4 * scale), sy, inner_w - int(8 * scale), slot_h)
            hover = slot_rect.collidepoint(mouse)

            # 存档行用纯色卡片(面板贴图端帽会压住 70px 行高上的文字)
            theme.draw_card(self.screen, slot_rect, selected=is_sel, hover=hover, accent=accent,
                            fill=(54, 44, 35) if is_sel else theme.CARD,
                            border=accent if is_sel else (theme.BORDER_STRONG if hover else theme.BORDER),
                            radius_px=theme.RADIUS_MD, shadow=False)

            self.buttons.append({
                'action': f'slot_select_{-1 if si == 0 else si - 1}',
                'rect': slot_rect,
            })

            label_color = accent if is_sel else theme.FOREGROUND
            label_s = med_font.render(f"{'● ' if is_sel else ''}{label}", True, label_color)
            label_y = sy + int(5 * scale)
            text_x = slot_rect.x + int(12 * scale)
            self.screen.blit(label_s, (text_x, label_y))

            if slot_info:
                info_text = (f"等级 {slot_info['level']}  |  "
                             f"{slot_info.get('class_display_name') or slot_info['class_name']}  |  "
                             f"第{slot_info['floor']}层  |  "
                             f"金币{slot_info['gold']}  |  "
                             f"击杀{slot_info['kills']}")
                info_y = label_y + med_font.get_height() + int(1 * scale)
                info_s = small_font.render(info_text, True, theme.MUTED_FG)
                self.screen.blit(info_s, (text_x, info_y))

                time_text = f"保存于 {slot_info.get('saved_at', '未知时间')}"
                time_y = info_y + small_font.get_height() + int(1 * scale)
                time_s = small_font.render(time_text, True, theme.MUTED_FG)
                self.screen.blit(time_s, (text_x, time_y))
            else:
                theme.draw_badge(self.screen, (slot_rect.right - int(12 * scale), slot_rect.centery),
                                 "空槽位", variant='secondary', font=small_font, anchor='midright')

        btn_y = inner_y + inner_h - btn_h - int(2 * scale)
        btn_w = int(panel_w * 0.3)
        btn_x = panel_x + (panel_w - btn_w) // 2
        btn_rect = pygame.Rect(btn_x, btn_y, btn_w, btn_h)
        theme.draw_button(self.screen, btn_rect, f"[Enter] {'保存' if is_save else '读取'}", med_font,
                          variant='gold' if is_save else 'default',
                          hover=btn_rect.collidepoint(mouse), radius_px=theme.RADIUS_MD, shadow=True)
        btn_action = 'slot_save_auto' if (selected == -1) else f'slot_save_{selected}' if is_save else f'slot_load_{selected}'
        self.buttons.append({
            'action': btn_action,
            'rect': btn_rect,
        })

        self.draw_footer_hint("[↑↓] 选择槽位  [Enter] 确认  [ESC] 关闭", theme.MUTED_FG)
        self.draw_close_button('close_save_slot' if is_save else 'close_load_slot')

    def _draw_mp_save_load_screen(self, game_state, save_manager, title_font, med_font, small_font, scale):
        """联机独立存档/读档界面：仅使用联机槽位，与单机存档隔离。"""
        is_save = (game_state.active_menu == 'save_slot')
        in_lobby = (game_state.state == 'multiplayer_lobby')
        title_text = "联机存档" if is_save else "联机读档"
        accent = theme.GOLD if is_save else theme.INFO

        title = title_font.render(title_text, True, theme.FOREGROUND)
        title_rect = theme.draw_title(self.screen, title, (self.width // 2, int(self.height * 0.08)),
                                      icon=getattr(self, 'explore_icons', {}).get('save' if is_save else 'load'), scale=scale)
        line_w = max(int(54 * scale), title_rect.width // 3)
        line_rect = pygame.Rect(0, 0, line_w, max(2, int(3 * scale)))
        line_rect.center = (self.width // 2, title_rect.bottom + int(6 * scale))
        pygame.draw.rect(self.screen, accent, line_rect, border_radius=line_rect.height // 2)

        # 联机存档独立说明
        sub_text = "仅房主可操作 · 保存队伍全员与共享进度 · 独立于单机存档"
        if is_save and getattr(game_state, 'battle_active', False):
            sub_text = "战斗中无法存档，请先结束战斗"
        sub_surf = small_font.render(sub_text, True, theme.MUTED_FG)
        self.screen.blit(sub_surf, sub_surf.get_rect(center=(self.width // 2, title_rect.bottom + int(26 * scale))))

        if bool(getattr(game_state, 'mp_dedicated', False)):
            # 无头专用服务端：槽位列表来自服务端快照，存档文件保存在服务器磁盘上
            raw_slots = list(getattr(game_state, 'mp_save_slots', None) or [])
            slots = (raw_slots + [None, None, None])[:3]
        else:
            slots = save_manager.list_mp_slots()
        selected = int(getattr(game_state, 'selected_save_slot', 0) or 0)
        selected = max(0, min(len(slots) - 1, selected))

        panel_w = int(self.width * 0.62)
        panel_h = int(self.height * 0.68)
        panel_x = (self.width - panel_w) // 2
        panel_y = int(self.height * 0.17)
        panel_rect = pygame.Rect(panel_x, panel_y, panel_w, panel_h)
        theme.draw_card(self.screen, panel_rect, accent=accent, radius_px=theme.RADIUS_LG)
        # 内容内缩九宫格边框厚度, 避免存档行/底部按钮压在雕花边框上
        edge_pad = theme.texture_pad(panel_rect, 'panel')
        inner_x = panel_x + edge_pad
        inner_y = panel_y + edge_pad
        inner_w = panel_w - edge_pad * 2
        inner_h = panel_h - edge_pad * 2

        btn_h = max(int(34 * scale), med_font.get_height() + int(12 * scale))
        btn_gap = int(12 * scale)
        rows_top = inner_y + int(4 * scale)
        rows_bottom = inner_y + inner_h - btn_h - btn_gap - int(4 * scale)
        gap = int(8 * scale)
        slot_h = max(int(56 * scale), (rows_bottom - rows_top - gap * 2) // 3)
        mouse = pygame.mouse.get_pos()
        slot_labels = ['联机槽位1', '联机槽位2', '联机槽位3']
        for si, slot_info in enumerate(slots):
            sy = rows_top + si * (slot_h + gap)
            is_sel = (selected == si)
            slot_rect = pygame.Rect(inner_x + int(4 * scale), sy, inner_w - int(8 * scale), slot_h)
            hover = slot_rect.collidepoint(mouse)
            theme.draw_card(self.screen, slot_rect, selected=is_sel, hover=hover, accent=accent,
                            fill=(54, 44, 35) if is_sel else theme.CARD,
                            border=accent if is_sel else (theme.BORDER_STRONG if hover else theme.BORDER),
                            radius_px=theme.RADIUS_MD, shadow=False)
            self.buttons.append({'action': f'slot_select_{si}', 'rect': slot_rect})
            label_color = accent if is_sel else theme.FOREGROUND
            label_s = med_font.render(f"{'● ' if is_sel else ''}{slot_labels[si]}", True, label_color)
            label_y = sy + int(5 * scale)
            text_x = slot_rect.x + int(12 * scale)
            self.screen.blit(label_s, (text_x, label_y))
            theme.draw_badge(self.screen, (slot_rect.right - int(12 * scale), label_y + label_s.get_height() // 2),
                             "联机", variant='info', font=small_font, anchor='midright')
            if slot_info:
                info_text = (f"队伍{slot_info['player_count']}人  |  房主 {slot_info['host_name']} "
                             f"Lv.{slot_info['level']} {slot_info.get('class_display_name') or slot_info['class_name']}  |  "
                             f"第{slot_info['floor']}层  |  金币{slot_info['gold']}  |  击杀{slot_info['kills']}")
                info_y = label_y + med_font.get_height() + int(1 * scale)
                info_s = small_font.render(
                    theme.truncate_text(info_text, small_font, slot_rect.width - int(24 * scale)),
                    True, theme.MUTED_FG)
                self.screen.blit(info_s, (text_x, info_y))
                time_text = f"保存于 {slot_info.get('saved_at', '未知时间')}"
                if slot_info.get('recovered_from_backup'):
                    time_text += "（已从备份恢复）"
                time_y = info_y + small_font.get_height() + int(1 * scale)
                time_s = small_font.render(time_text, True, theme.MUTED_FG)
                self.screen.blit(time_s, (text_x, time_y))
            else:
                theme.draw_badge(self.screen, (slot_rect.right - int(12 * scale), slot_rect.centery),
                                 "空槽位", variant='secondary', font=small_font, anchor='midright')

        current_slot = slots[selected] if 0 <= selected < len(slots) else None
        save_blocked = is_save and getattr(game_state, 'battle_active', False)
        load_empty = (not is_save) and current_slot is None
        enabled = not save_blocked and not load_empty
        btn_y = inner_y + inner_h - btn_h - int(2 * scale)
        btn_w = int(panel_w * 0.38)
        btn_x = panel_x + (panel_w - btn_w) // 2
        btn_rect = pygame.Rect(btn_x, btn_y, btn_w, btn_h)
        theme.draw_button(self.screen, btn_rect, f"[Enter] {'保存' if is_save else '读取'}", med_font,
                          variant='gold' if is_save else 'default', enabled=enabled,
                          hover=enabled and btn_rect.collidepoint(mouse),
                          radius_px=theme.RADIUS_MD, shadow=enabled)
        if enabled:
            btn_action = f'slot_save_{selected}' if is_save else f'slot_load_{selected}'
            self.buttons.append({'action': btn_action, 'rect': btn_rect})
        elif save_blocked:
            tip = small_font.render("战斗中无法存档", True, theme.WARNING)
            self.screen.blit(tip, tip.get_rect(center=(self.width // 2, btn_y - int(14 * scale))))
        elif load_empty:
            tip = small_font.render("该联机槽位为空", True, theme.MUTED_FG)
            self.screen.blit(tip, tip.get_rect(center=(self.width // 2, btn_y - int(14 * scale))))

        footer = ("[↑↓] 选择槽位  [Enter] 读取  [ESC] 返回大厅" if in_lobby
                  else "[↑↓] 选择槽位  [Enter] 确认  [ESC] 关闭")
        self.draw_footer_hint(footer, theme.MUTED_FG)
        self.draw_close_button('close_save_slot' if is_save else 'close_load_slot')
