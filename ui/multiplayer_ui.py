# -*- coding: utf-8 -*-
"""联机大厅界面：主菜单联机入口、加入房间表单与大厅等待界面。"""
import pygame

from settings import COLORS
from utils import get_font, get_ui_scale
from . import theme


class MultiplayerUIMixin:
    def _mp_panel(self, panel_w_ratio=0.56, panel_h_ratio=0.72):
        """联机页面统一背景 + 居中玻璃卡片面板。"""
        if getattr(self, 'main_menu_bg_scaled', None) is not None:
            self.screen.blit(self.main_menu_bg_scaled, (0, 0))
        else:
            self.draw_background(None)
        theme.draw_page_backdrop(self.screen, self.overlay, self.width, self.height,
                                 tint=(18, 13, 10), alpha=178, glow=theme.PRIMARY, glow_alpha=42)
        scale = get_ui_scale()
        panel_w = int(self.width * panel_w_ratio)
        panel_h = int(self.height * panel_h_ratio)
        panel_x = (self.width - panel_w) // 2
        panel_y = (self.height - panel_h) // 2
        panel_rect = pygame.Rect(panel_x, panel_y, panel_w, panel_h)
        theme.draw_card(self.screen, panel_rect, accent=theme.PRIMARY,
                        radius_px=theme.RADIUS_XL, fill=(37, 28, 22), shadow=True, scale=scale)
        return panel_rect

    def _mp_button(self, rect, text, action, selected=False, variant=None):
        self.buttons.append({'action': action, 'rect': rect})
        font = get_font('MEDIUM')
        hover = rect.collidepoint(pygame.mouse.get_pos())
        if variant is None:
            variant = 'default' if selected else 'outline'
        theme.draw_button(self.screen, rect, text, font, variant=variant,
                          selected=selected, hover=hover)

    def _mp_header(self, panel, title_text, subtitle_text=None, badge_text=None):
        """联机页面统一标题区：标题 + 副标题 + 可选徽标。"""
        scale = get_ui_scale()
        title_font = get_font('TITLE')
        small_font = get_font('SMALL')
        title_y = panel.y + int(panel.height * 0.085)
        title_surf = title_font.render(title_text, True, theme.FOREGROUND)
        title_rect = theme.draw_title(self.screen, title_surf, (self.width // 2, title_y),
                                      icon=getattr(self, 'menu_icons', {}).get('multiplayer'), scale=scale)
        # 标题下方主题色短线，增加视觉重心
        line_w = max(int(54 * scale), title_rect.width // 3)
        line_rect = pygame.Rect(0, 0, line_w, max(2, int(3 * scale)))
        line_rect.center = (self.width // 2, title_rect.bottom + int(7 * scale))
        pygame.draw.rect(self.screen, theme.PRIMARY, line_rect, border_radius=line_rect.height // 2)
        if subtitle_text:
            sub_surf = small_font.render(subtitle_text, True, theme.MUTED_FG)
            self.screen.blit(sub_surf, sub_surf.get_rect(
                center=(self.width // 2, line_rect.bottom + int(14 * scale) + sub_surf.get_height() // 2)))
        if badge_text:
            theme.draw_badge(self.screen, (panel.x + int(panel.width * 0.045), panel.y + int(16 * scale)),
                             badge_text, variant='purple', font=get_font('TINY'))

    def _mp_notice(self, game_state, center_y):
        notice = getattr(game_state, 'mp_notice_text', '')
        if not notice:
            return
        color = getattr(game_state, 'mp_notice_color', (255, 255, 255))
        small_font = get_font('SMALL')
        variant = 'success' if color[1] > color[0] else ('destructive' if color[0] > 200 and color[1] < 160 else 'warning')
        theme.draw_badge(self.screen, (self.width // 2, center_y), notice, variant=variant,
                         font=small_font, anchor='center', padding=12)

    def _mp_hint(self, text):
        small_font = get_font('SMALL')
        scale = get_ui_scale()
        surf = small_font.render(text, True, theme.MUTED_FG)
        rect = surf.get_rect(center=(self.width // 2, self.height - int(self.height * 0.055)))
        pill = rect.inflate(int(28 * scale), int(10 * scale))
        pygame.draw.rect(self.screen, (33, 25, 19), pill, border_radius=pill.height // 2)
        pygame.draw.rect(self.screen, theme.BORDER, pill, 1, border_radius=pill.height // 2)
        self.screen.blit(surf, rect)

    def draw_multiplayer_menu(self, game_state):
        panel = self._mp_panel(0.50, 0.66)
        scale = get_ui_scale()
        self._mp_header(panel, "联机大厅", "主机权威同步 · 支持 1~3 名好友共同冒险", "CO-OP")

        from action_dispatch import get_multiplayer_menu_options
        options = get_multiplayer_menu_options(game_state)
        selected = int(getattr(game_state, 'multiplayer_menu_selection', 0) or 0) % len(options)
        btn_w = int(panel.width * 0.58)
        btn_h = int(self.height * 0.072)
        gap = int(self.height * 0.022)
        start_y = panel.y + int(panel.height * 0.36)
        for i, (label, action, variant) in enumerate(options):
            rect = pygame.Rect(panel.centerx - btn_w // 2, start_y + i * (btn_h + gap), btn_w, btn_h)
            self._mp_button(rect, label, action, selected=(i == selected), variant=variant)

        self._mp_notice(game_state, panel.bottom - int(panel.height * 0.12))
        self._mp_hint("[↑↓] 选择   [Enter] 确认   [ESC] 返回")

    def draw_multiplayer_join(self, game_state):
        import character
        panel = self._mp_panel(0.66, 0.82)
        scale = get_ui_scale()
        self._mp_header(panel, "加入房间", "填写主机信息后连接到好友房间", "JOIN")

        font = get_font('MEDIUM')
        small = get_font('SMALL')
        password_value = str(getattr(game_state, 'mp_room_password_input', '') or '')
        fields = [
            ('主机地址', getattr(game_state, 'mp_host_address', '127.0.0.1')),
            ('端口', str(getattr(game_state, 'mp_port', '7777'))),
            ('房间码', getattr(game_state, 'mp_room_input', '')),
            ('玩家名', getattr(game_state, 'mp_player_name', '冒险者')),
            ('房间密码', '*' * len(password_value)),
        ]
        active = int(getattr(game_state, 'mp_join_field', 0) or 0)
        field_h = int(self.height * 0.060)
        gap = int(self.height * 0.012)
        # 起始位置下移, 避免首个输入框(含聚焦光环)压住副标题
        start_y = panel.y + int(panel.height * 0.235)
        field_x = panel.x + int(panel.width * 0.09)
        field_w = int(panel.width * 0.82)
        join_ime_text = str(getattr(game_state, 'mp_join_ime_text', '') or '')
        self.mp_join_field_rect = None
        for i, (label, value) in enumerate(fields):
            rect = pygame.Rect(field_x, start_y + i * (field_h + gap), field_w, field_h)
            self.buttons.append({'action': f'mp_field_{i}', 'rect': rect})
            if i == active:
                self.mp_join_field_rect = rect
            theme.draw_input(self.screen, rect, '', font, active=(i == active))
            label_surf = font.render(label, True, theme.MUTED_FG if i != active else theme.FOREGROUND)
            self.screen.blit(label_surf, label_surf.get_rect(midleft=(rect.x + int(14 * scale), rect.centery)))
            ime_part = join_ime_text if (i == active and i != 4) else ''
            value_text = str(value) + ime_part + ('|' if i == active else '')
            max_w = rect.width - int(150 * scale)
            shown = theme.truncate_text(value_text, font, max_w)
            value_surf = font.render(shown, True, theme.FOREGROUND)
            self.screen.blit(value_surf, value_surf.get_rect(
                midleft=(rect.x + int(132 * scale), rect.centery)))

        class_key = getattr(game_state, 'mp_client_class', 'warrior') or 'warrior'
        class_name = character.CLASSES.get(class_key, {}).get('name', class_key)
        class_y = start_y + 5 * (field_h + gap) + int(self.height * 0.006)
        class_row = pygame.Rect(field_x, class_y, field_w, int(self.height * 0.060))
        theme.draw_card(self.screen, class_row, radius_px=theme.RADIUS_MD, fill=theme.CARD, shadow=False)
        badge_rect = pygame.Rect(class_row.x + int(10 * scale), class_row.centery - int(16 * scale),
                                 int(32 * scale), int(32 * scale))
        theme.draw_icon_badge(self.screen, badge_rect, "职", bg=theme.PRIMARY_SOFT,
                              fg=theme.PURPLE, font=small)
        class_label = small.render(f"职业：{class_name}", True, theme.FOREGROUND)
        self.screen.blit(class_label, class_label.get_rect(midleft=(badge_rect.right + int(10 * scale),
                                                                     class_row.centery)))
        cycle_rect = pygame.Rect(class_row.right - int(field_w * 0.30) - int(8 * scale),
                                 class_row.centery - int(self.height * 0.026),
                                 int(field_w * 0.30), int(self.height * 0.052))
        self._mp_button(cycle_rect, "切换职业", 'mp_cycle_class', variant='secondary')

        btn_y = panel.bottom - int(panel.height * 0.145)
        btn_h = int(self.height * 0.064)
        btn_gap = int(8 * scale)
        btn_w = (int(panel.width * 0.82) - 2 * btn_gap) // 3
        btn_x0 = panel.centerx - (3 * btn_w + 2 * btn_gap) // 2
        self._mp_button(pygame.Rect(btn_x0, btn_y, btn_w, btn_h),
                        "连接房间", 'mp_connect', selected=True, variant='default')
        self._mp_button(pygame.Rect(btn_x0 + btn_w + btn_gap, btn_y, btn_w, btn_h),
                        "保存服务器", 'mp_save_server', variant='secondary')
        self._mp_button(pygame.Rect(btn_x0 + 2 * (btn_w + btn_gap), btn_y, btn_w, btn_h),
                        "返回", 'mp_back', variant='outline')

        self._mp_notice(game_state, btn_y - int(self.height * 0.05))
        self._mp_hint("[Tab] 切换输入框   [Enter] 连接   [F5] 保存服务器   [ESC] 返回")

    def _draw_lobby_chat_modal(self, game_state, scale, small, tiny, font):
        """大厅聊天模态框：消息记录 + 快捷短语 + 输入框。"""
        dim = pygame.Surface((self.width, self.height), pygame.SRCALPHA)
        dim.fill((4, 6, 14, 150))
        self.screen.blit(dim, (0, 0))
        dlg_w = max(int(self.width * 0.48), int(380 * scale))
        dlg_h = int(self.height * 0.64)
        dlg = pygame.Rect((self.width - dlg_w) // 2, (self.height - dlg_h) // 2, dlg_w, dlg_h)
        theme.draw_dialog(self.screen, dlg, accent=theme.INFO)

        title_surf = font.render("大厅聊天", True, theme.FOREGROUND)
        self.screen.blit(title_surf, (dlg.x + int(16 * scale), dlg.y + int(12 * scale)))
        hint_close = tiny.render("[ESC] 关闭", True, theme.MUTED_FG)
        self.screen.blit(hint_close, hint_close.get_rect(
            topright=(dlg.right - int(16 * scale), dlg.y + int(16 * scale))))

        messages = list(getattr(game_state, 'chat_messages', None) or [])
        input_h = max(int(34 * scale), small.get_height() + int(12 * scale))
        quick_h = max(int(28 * scale), tiny.get_height() + int(10 * scale))
        hint_h = tiny.get_height() + int(6 * scale)
        input_rect = pygame.Rect(dlg.x + int(14 * scale),
                                 dlg.bottom - int(10 * scale) - hint_h - input_h,
                                 dlg.width - int(28 * scale), input_h)
        quick_y = input_rect.y - int(8 * scale) - quick_h
        msg_top = dlg.y + int(12 * scale) + title_surf.get_height() + int(10 * scale)
        msg_bottom = quick_y - int(8 * scale)
        line_h = small.get_height() + int(4 * scale)
        max_lines = max(1, (msg_bottom - msg_top) // line_h)
        recent = messages[-max_lines:]
        if not recent:
            empty_surf = small.render("还没有聊天消息，发送第一条吧", True, theme.MUTED_FG)
            self.screen.blit(empty_surf, empty_surf.get_rect(
                center=(dlg.centerx, (msg_top + msg_bottom) // 2)))
        else:
            y = msg_top
            for msg in recent:
                sender = str(msg.get('name') or msg.get('player_id') or '玩家')
                text = str(msg.get('text') or '')
                line = f"{sender}: {text}"
                shown = theme.truncate_text(line, small, dlg.width - int(28 * scale))
                surf = small.render(shown, True, theme.FOREGROUND)
                self.screen.blit(surf, (dlg.x + int(14 * scale), y))
                y += line_h

        # 快捷短语
        phrases = ('大家好', '我准备好了', '开始吧', '小心一点', '我来治疗')
        qx = dlg.x + int(14 * scale)
        for idx, phrase in enumerate(phrases):
            qw = tiny.size(phrase)[0] + int(16 * scale)
            qrect = pygame.Rect(qx, quick_y, qw, quick_h)
            if qrect.right > dlg.right - int(12 * scale):
                break
            self.buttons.append({'action': f'mp_quick_chat_{idx}', 'rect': qrect})
            theme.draw_button(self.screen, qrect, phrase, tiny, variant='secondary',
                              hover=qrect.collidepoint(pygame.mouse.get_pos()),
                              radius_px=theme.RADIUS_SM)
            qx = qrect.right + int(6 * scale)

        # 输入框（含输入法组合预览）
        chat_text = str(getattr(game_state, 'chat_input_text', '') or '')
        ime_text = str(getattr(game_state, 'chat_ime_text', '') or '')
        cursor = '|' if (pygame.time.get_ticks() // 500) % 2 == 0 else ''
        display = theme.truncate_text("聊天: " + chat_text + ime_text + cursor, small,
                                      input_rect.width - int(24 * scale))
        theme.draw_input(self.screen, input_rect, display, small, active=True, scale=scale)
        self.mp_modal_input_rect = input_rect

        hint_surf = tiny.render("[Enter] 发送   [ESC] 关闭   [T] 打开聊天", True, theme.MUTED_FG)
        self.screen.blit(hint_surf, hint_surf.get_rect(
            center=(dlg.centerx, dlg.bottom - int(10 * scale) - hint_h // 2)))

    def _draw_password_modal(self, game_state, scale, small, tiny, font):
        """房主设置/清除房间密码的模态框。"""
        dim = pygame.Surface((self.width, self.height), pygame.SRCALPHA)
        dim.fill((4, 6, 14, 150))
        self.screen.blit(dim, (0, 0))
        dlg_w = max(int(self.width * 0.44), int(360 * scale))
        dlg_h = int(self.height * 0.38)
        dlg = pygame.Rect((self.width - dlg_w) // 2, (self.height - dlg_h) // 2, dlg_w, dlg_h)
        theme.draw_dialog(self.screen, dlg, accent=theme.GOLD)

        title_surf = font.render("设置房间密码", True, theme.FOREGROUND)
        self.screen.blit(title_surf, (dlg.x + int(16 * scale), dlg.y + int(14 * scale)))
        desc = tiny.render("输入 1~16 位密码；留空保存则清除密码", True, theme.MUTED_FG)
        self.screen.blit(desc, (dlg.x + int(16 * scale), dlg.y + int(14 * scale) + title_surf.get_height() + int(6 * scale)))

        input_rect = pygame.Rect(dlg.x + int(16 * scale), dlg.y + int(dlg_h * 0.42),
                                 dlg.width - int(32 * scale), max(int(38 * scale), small.get_height() + int(14 * scale)))
        pw_text = str(getattr(game_state, 'mp_password_input', '') or '')
        pw_ime = str(getattr(game_state, 'mp_password_ime_text', '') or '')
        cursor = '|' if (pygame.time.get_ticks() // 500) % 2 == 0 else ''
        display = theme.truncate_text("*" * len(pw_text) + pw_ime + cursor, small,
                                      input_rect.width - int(24 * scale))
        theme.draw_input(self.screen, input_rect, display, small, active=True,
                         placeholder="输入房间密码", scale=scale)
        self.mp_modal_input_rect = input_rect

        btn_y = input_rect.bottom + int(16 * scale)
        btn_h = max(int(34 * scale), small.get_height() + int(14 * scale))
        gap = int(10 * scale)
        btn_w = (dlg.width - int(32 * scale) - gap) // 2
        confirm_rect = pygame.Rect(dlg.x + int(16 * scale), btn_y, btn_w, btn_h)
        cancel_rect = pygame.Rect(confirm_rect.right + gap, btn_y, btn_w, btn_h)
        for rect, label, action_name, variant in (
            (confirm_rect, "确认", 'mp_password_confirm', 'default'),
            (cancel_rect, "取消", 'mp_password_cancel', 'secondary'),
        ):
            self.buttons.append({'action': action_name, 'rect': rect})
            theme.draw_button(self.screen, rect, label, small, variant=variant,
                              hover=rect.collidepoint(pygame.mouse.get_pos()),
                              radius_px=theme.RADIUS_SM)
        hint = tiny.render("[Enter] 确认   [ESC] 取消", True, theme.MUTED_FG)
        self.screen.blit(hint, hint.get_rect(center=(dlg.centerx, dlg.bottom - int(10 * scale))))

    def draw_multiplayer_lobby(self, game_state):
        import character
        # 房主在大厅中打开联机读档界面时，直接复用联机独立读档屏
        if getattr(game_state, 'active_menu', None) in ('load_slot', 'save_slot'):
            self.draw_save_load_screen(game_state)
            return
        panel = self._mp_panel(0.66, 0.82)
        scale = get_ui_scale()
        role = getattr(game_state, 'multiplayer_role', None)
        title_text = "联机大厅 · 主机" if role == 'host' else "联机大厅 · 客户端"
        self._mp_header(panel, title_text, "等待成员加入并准备，房主可随时开始冒险",
                        "HOST" if role == 'host' else "CLIENT")

        font = get_font('MEDIUM')
        small = get_font('SMALL')
        tiny = get_font('TINY')
        mouse = pygame.mouse.get_pos()
        room_code = getattr(game_state, 'mp_room_code', '') or '-'
        info_x = panel.x + int(panel.width * 0.085)
        # 房间信息卡下移, 与副标题留出间距
        info_y = panel.y + int(panel.height * 0.225)
        info_w = int(panel.width * 0.83)

        # 房间码 + 复制 + 密码 + 本地角色信息卡
        info_h = max(int(self.height * 0.105), int(58 * scale))
        info_row = pygame.Rect(info_x, info_y, info_w, info_h)
        theme.draw_card(self.screen, info_row, radius_px=theme.RADIUS_MD, fill=theme.CARD, shadow=False)
        code_label = tiny.render("房间码", True, theme.MUTED_FG)
        self.screen.blit(code_label, (info_row.x + int(12 * scale), info_row.y + int(6 * scale)))
        code_surf = font.render(room_code, True, theme.GOLD)
        code_y = info_row.y + int(6 * scale) + code_label.get_height() + int(1 * scale)
        self.screen.blit(code_surf, (info_row.x + int(12 * scale), code_y))

        copy_w = max(int(56 * scale), tiny.size("复制")[0] + int(18 * scale))
        copy_h = max(int(26 * scale), tiny.get_height() + int(10 * scale))
        copy_rect = pygame.Rect(info_row.x + int(12 * scale) + max(code_surf.get_width(), int(54 * scale)) + int(10 * scale),
                                code_y + (code_surf.get_height() - copy_h) // 2, copy_w, copy_h)
        self.buttons.append({'action': 'mp_copy_code', 'rect': copy_rect})
        theme.draw_button(self.screen, copy_rect, "复制", tiny, variant='secondary',
                          hover=copy_rect.collidepoint(mouse), radius_px=theme.RADIUS_SM)
        owner_view = role == 'host' or (
            role == 'client' and bool(getattr(game_state, 'mp_is_room_owner', False)))
        if owner_view:
            load_w = max(int(76 * scale), tiny.size("读取存档")[0] + int(18 * scale))
            load_rect = pygame.Rect(copy_rect.right + int(8 * scale), copy_rect.y, load_w, copy_rect.height)
            self.buttons.append({'action': 'mp_load_open', 'rect': load_rect})
            theme.draw_button(self.screen, load_rect, "读取存档", tiny, variant='secondary',
                              hover=load_rect.collidepoint(mouse), radius_px=theme.RADIUS_SM)

        local_player = getattr(game_state, 'player', None)
        class_key = getattr(local_player, 'char_class', 'warrior') if local_player else 'warrior'
        class_name = character.CLASSES.get(class_key, {}).get('name', class_key)
        local_name = getattr(local_player, 'name', '冒险者') if local_player else '冒险者'
        local_level = getattr(local_player, 'level', 1) if local_player else 1
        if role == 'host':
            net_text = "本地主机"
        else:
            latency = getattr(game_state, 'mp_latency_ms', None)
            net_text = f"延迟 {latency}ms" if latency is not None else "已连接"
        local_surf = tiny.render(
            f"本地：{local_name} · {class_name} Lv.{local_level} · {net_text}",
            True, theme.FOREGROUND)
        self.screen.blit(local_surf, local_surf.get_rect(
            topright=(info_row.right - int(12 * scale), info_row.y + int(7 * scale))))

        has_password = bool(getattr(game_state, 'mp_room_password', '')) if role == 'host' \
            else bool(getattr(game_state, 'mp_room_has_password', False))
        pw_badge_x = info_row.right - int(12 * scale)
        if owner_view:
            pw_btn_w = max(int(66 * scale), tiny.size("修改密码")[0] + int(18 * scale))
            pw_btn_h = max(int(26 * scale), tiny.get_height() + int(10 * scale))
            pw_rect = pygame.Rect(info_row.right - int(12 * scale) - pw_btn_w,
                                  info_row.bottom - int(8 * scale) - pw_btn_h, pw_btn_w, pw_btn_h)
            self.buttons.append({'action': 'mp_password_open', 'rect': pw_rect})
            theme.draw_button(self.screen, pw_rect, "修改密码" if has_password else "设置密码",
                              tiny, variant='secondary', hover=pw_rect.collidepoint(mouse),
                              radius_px=theme.RADIUS_SM)
            pw_badge_x = pw_rect.x - int(8 * scale)
        theme.draw_badge(self.screen, (pw_badge_x, info_row.bottom - int(8 * scale) - max(int(26 * scale), tiny.get_height() + int(10 * scale)) // 2),
                         "密码：已设置" if has_password else "密码：无",
                         variant='success' if has_password else 'secondary',
                         font=tiny, anchor='midright')

        list_title_y = info_row.bottom + int(10 * scale)
        theme.draw_section_header(self.screen, info_x, list_title_y, "房间成员", small,
                                  accent=theme.INFO, divider_width=info_w)

        players = list(getattr(game_state, 'mp_players', None) or [])
        if not players:
            players = [{'player_id': 'player', 'name': local_name, 'ready': True,
                        'host': role == 'host', 'class_name': class_key, 'level': local_level}]
        row_h = max(int(32 * scale), int(self.height * 0.050))
        row_gap = int(6 * scale)
        list_y = list_title_y + small.get_height() + int(14 * scale)
        max_rows = 4
        local_actor_id = getattr(game_state, 'local_player_id', 'player')
        mp_client = getattr(game_state, 'mp_client', None)
        local_pid = getattr(mp_client, 'player_id', None) if mp_client is not None else None
        for i, info in enumerate(players[:max_rows]):
            row = pygame.Rect(info_x, list_y + i * (row_h + row_gap), info_w, row_h)
            is_host = bool(info.get('host'))
            is_ready = bool(info.get('ready'))
            is_local = bool(info.get('actor_id') == local_actor_id) \
                or (local_pid is not None and info.get('player_id') == local_pid) \
                or (role == 'host' and is_host)
            theme.draw_card(self.screen, row, radius_px=theme.RADIUS_MD, fill=theme.CARD, shadow=False,
                            accent=theme.GOLD if is_host else None)
            avatar_size = row_h - int(10 * scale)
            avatar_rect = pygame.Rect(row.x + int(8 * scale), row.y + int(5 * scale),
                                      avatar_size, avatar_size)
            name = info.get('name') or info.get('player_id') or '玩家'
            display_name = name + ("（你）" if is_local else "")
            theme.draw_icon_badge(self.screen, avatar_rect, name[:1],
                                  bg=theme.GOLD_SOFT if is_host else theme.PRIMARY_SOFT,
                                  fg=theme.GOLD if is_host else theme.PURPLE, font=small)

            kick_rect = None
            if owner_view and not is_host and not is_local and info.get('player_id'):
                kick_w = max(int(50 * scale), tiny.size("踢出")[0] + int(16 * scale))
                kick_h = row_h - int(8 * scale)
                kick_rect = pygame.Rect(row.right - int(8 * scale) - kick_w,
                                        row.y + (row_h - kick_h) // 2, kick_w, kick_h)
                self.buttons.append({'action': f"mp_kick_{info.get('player_id')}", 'rect': kick_rect})
                theme.draw_button(self.screen, kick_rect, "踢出", tiny, variant='destructive',
                                  hover=kick_rect.collidepoint(mouse), radius_px=theme.RADIUS_SM)

            badge_x = (kick_rect.x - int(8 * scale)) if kick_rect is not None \
                else (row.right - int(10 * scale))
            if is_host:
                theme.draw_badge(self.screen, (badge_x, row.centery), "房主",
                                 variant='gold', font=tiny, anchor='midright')
            elif is_ready:
                theme.draw_badge(self.screen, (badge_x, row.centery), "已准备",
                                 variant='success', font=tiny, anchor='midright')
            else:
                theme.draw_badge(self.screen, (badge_x, row.centery), "未准备",
                                 variant='warning', font=tiny, anchor='midright')

            badge_left = badge_x - int(54 * scale) - int(8 * scale)
            class_key_info = info.get('class_name') or 'warrior'
            class_label = character.CLASSES.get(class_key_info, {}).get('name', class_key_info)
            level_info = info.get('level', 1)
            info_text = f"Lv.{level_info} · {class_label}"
            info_surf = tiny.render(info_text, True, theme.MUTED_FG)
            info_x_pos = badge_left - info_surf.get_width()
            self.screen.blit(info_surf, info_surf.get_rect(midleft=(info_x_pos, row.centery)))
            name_x = avatar_rect.right + int(10 * scale)
            name_max_w = max(int(40 * scale), info_x_pos - name_x - int(8 * scale))
            name_surf = font.render(theme.truncate_text(display_name, font, name_max_w),
                                    True, theme.FOREGROUND)
            self.screen.blit(name_surf, name_surf.get_rect(midleft=(name_x, row.centery)))

        btn_y = panel.bottom - int(panel.height * 0.145)
        btn_gap = int(8 * scale)
        btn_w = (info_w - 2 * btn_gap) // 3
        btn_h = int(self.height * 0.064)
        chat_rect = pygame.Rect(info_x + btn_w + btn_gap, btn_y, btn_w, btn_h)
        if owner_view:
            self._mp_button(pygame.Rect(info_x, btn_y, btn_w, btn_h),
                            "开始冒险", 'mp_start', selected=True, variant='default')
            self._mp_button(chat_rect, "大厅聊天 [T]", 'chat_open', variant='outline')
            self._mp_button(pygame.Rect(info_x + 2 * (btn_w + btn_gap), btn_y, btn_w, btn_h),
                            "关闭房间" if role == 'host' else "离开房间",
                            'mp_leave', variant='destructive')
        else:
            ready = bool(getattr(game_state, 'mp_local_ready', False))
            self._mp_button(pygame.Rect(info_x, btn_y, btn_w, btn_h),
                            "取消准备" if ready else "准备", 'mp_ready', not ready,
                            variant='secondary' if ready else 'default')
            self._mp_button(chat_rect, "大厅聊天 [T]", 'chat_open', variant='outline')
            self._mp_button(pygame.Rect(info_x + 2 * (btn_w + btn_gap), btn_y, btn_w, btn_h),
                            "离开房间", 'mp_leave', variant='outline')

        # 最新聊天预览（未打开聊天框时显示）
        messages = list(getattr(game_state, 'chat_messages', None) or [])
        if messages and not getattr(game_state, 'chat_input_active', False):
            last_msg = messages[-1]
            preview = f"聊天 · {last_msg.get('name', '玩家')}: {last_msg.get('text', '')}"
            preview_surf = small.render(theme.truncate_text(preview, small, info_w),
                                        True, theme.MUTED_FG)
            self.screen.blit(preview_surf, (info_x, btn_y - int(self.height * 0.095)))

        self._mp_notice(game_state, btn_y - int(self.height * 0.05))
        if role == 'host':
            hint_text = "[Enter] 开始冒险   [T] 聊天   [ESC] 关闭房间"
        elif owner_view:
            hint_text = "[Enter] 开始冒险   [T] 聊天   [ESC] 离开房间"
        else:
            hint_text = "[Enter] 准备/取消   [T] 聊天   [ESC] 离开房间"
        self._mp_hint(hint_text)

        # 模态层：拦截底层按钮，避免点击穿透
        if getattr(game_state, 'mp_password_modal_active', False):
            self.buttons = []
            self._draw_password_modal(game_state, scale, small, tiny, font)
        elif getattr(game_state, 'chat_input_active', False):
            self.buttons = []
            self._draw_lobby_chat_modal(game_state, scale, small, tiny, font)
