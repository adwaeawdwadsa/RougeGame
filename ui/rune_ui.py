# ui/rune_ui.py
"""符文系统独立界面：已装备符文槽、符文共鸣、符文背包、合成与强化/分解。"""
import pygame
from settings import COLORS
from utils import get_font, get_ui_scale, wrap_text
from resources import resource_manager
from . import theme

RUNES_PER_PAGE = 12
RUNE_GRID_COLS = 6


class RuneUIMixin:
    def _draw_rune_card(self, rune, rect, name_font, small_font, icon_size,
                        reserve_bottom=0, empty_text='空符文槽'):
        """绘制单张符文卡片（空槽 / 符文实例）；reserve_bottom 为底部按钮区预留高度。"""
        from runes import format_rune_effects, get_rune_display_name, get_rune_level
        from items import ITEM_RARITY

        content_rect = pygame.Rect(rect.x, rect.y, rect.width, rect.height - reserve_bottom)
        if rune is None:
            # 空槽复用主题槽位贴图, 与背包/装备格子保持一致
            theme.draw_slot(self.screen, rect, radius_px=theme.RADIUS_MD)
            empty_surf = small_font.render(empty_text, True, theme.MUTED_FG)
            self.screen.blit(empty_surf, empty_surf.get_rect(center=content_rect.center))
            return

        rarity_key = rune.get('rarity', 'common')
        rarity_info = ITEM_RARITY.get(rarity_key, ITEM_RARITY['common'])
        border = rarity_info['color']
        theme.draw_card(self.screen, rect, fill=(54, 42, 33), border=border,
                        radius_px=theme.RADIUS_MD, shadow=False)

        icon_img = resource_manager.get_item_image(rune.get('icon'), icon_size, icon_size)
        icon_x = rect.x + (rect.width - icon_size) // 2
        icon_y = rect.y + max(5, int(content_rect.height * 0.045))
        if icon_img:
            self.screen.blit(icon_img, icon_img.get_rect(center=(icon_x + icon_size // 2, icon_y + icon_size // 2)))
        else:
            pygame.draw.rect(self.screen, (78, 62, 48), (icon_x, icon_y, icon_size, icon_size),
                             border_radius=theme.radius(theme.RADIUS_SM))

        # 左上角强化等级标记
        level_surf = small_font.render(f"Lv.{get_rune_level(rune)}", True, (255, 220, 130))
        self.screen.blit(level_surf, (rect.x + 5, rect.y + 3))

        y = icon_y + icon_size + 3
        display_name = get_rune_display_name(rune)
        name_surf = name_font.render(display_name, True, border)
        if name_surf.get_width() > rect.width - 4:
            # 6 槽布局较窄时截断过长名称, 避免溢出卡片
            while len(display_name) > 1 and name_font.size(display_name + '..')[0] > rect.width - 4:
                display_name = display_name[:-1]
            name_surf = name_font.render(display_name + '..', True, border)
        self.screen.blit(name_surf, name_surf.get_rect(center=(rect.centerx, y + name_surf.get_height() // 2)))
        y += name_surf.get_height() + 1

        bottom_limit = rect.bottom - reserve_bottom - 2
        for line in format_rune_effects(rune):
            line_surf = small_font.render(line, True, COLORS['WHITE'])
            if y + line_surf.get_height() > bottom_limit:
                break
            self.screen.blit(line_surf, line_surf.get_rect(center=(rect.centerx, y + line_surf.get_height() // 2)))
            y += line_surf.get_height() + 1

    def _draw_rune_small_button(self, rect, label, action, small_font,
                                enabled=True, color=(190, 140, 255)):
        """绘制符文卡片底部的小按钮，并注册点击动作。"""
        hover = enabled and rect.collidepoint(pygame.mouse.get_pos())
        theme.draw_button(self.screen, rect, label, small_font, variant='secondary',
                          hover=hover, enabled=enabled, accent=color,
                          radius_px=theme.RADIUS_SM)
        if enabled:
            self.buttons.append({'action': action, 'rect': rect})

    def _draw_rune_resonance_strip(self, equipped, rect, small_font):
        """绘制符文共鸣条: 异名套装共鸣 + 同名2/4件独特共鸣。"""
        from runes import (RUNE_SLOTS, RUNE_SET_BONUSES, RUNE_SET_DESCS,
                           RUNE_SAME_DESCS, RUNE_TEMPLATES,
                           get_equipped_distinct_types, get_equipped_type_counts)
        theme.draw_card(self.screen, rect, fill=(40, 32, 25), border=theme.BORDER_STRONG,
                        radius_px=theme.RADIUS_MD, shadow=False)

        distinct = len(get_equipped_distinct_types(equipped))
        counts = get_equipped_type_counts(equipped)
        pad = 10
        top_pad = 8
        col_gap = 10
        inner_w = rect.width - pad * 2 - col_gap * 2
        # 左列内容最多，分配更宽空间，避免长描述频繁换行与重叠
        col1_w = int(inner_w * 0.42)
        col2_w = (inner_w - col1_w) // 2
        col3_w = inner_w - col1_w - col2_w
        col_ws = [col1_w, col2_w, col3_w]
        col_xs = [rect.x + pad, rect.x + pad + col1_w + col_gap,
                  rect.x + pad + col1_w + col_gap + col2_w + col_gap]
        for i in range(1, 3):
            line_x = col_xs[i] - col_gap // 2
            pygame.draw.line(self.screen, (92, 74, 58),
                             (line_x, rect.y + top_pad), (line_x, rect.bottom - top_pad), 1)

        # 先收集三列文本, 再根据可用高度自动选择字号, 避免长文本被静默裁切
        col1_items = []
        for count in sorted(RUNE_SET_BONUSES):
            active = distinct >= count
            color = (120, 230, 140) if active else (145, 145, 165)
            mark = '激活' if active else '未激活'
            col1_items.append((f"异{count}件({mark}): {RUNE_SET_DESCS.get(count, '')}", color))

        col2_items = []
        for rtype in RUNE_TEMPLATES:
            if counts.get(rtype, 0) < 2:
                continue
            short = RUNE_TEMPLATES[rtype]['name'].replace('符文', '')
            desc = RUNE_SAME_DESCS.get(rtype, {}).get(2, '')
            col2_items.append((f"{short}×2: {desc}", (120, 230, 140)))
        if not col2_items:
            col2_items = [("装备2枚同名符文激活独特效果", (140, 140, 160))]

        col3_items = []
        for rtype in RUNE_TEMPLATES:
            if counts.get(rtype, 0) < 4:
                continue
            short = RUNE_TEMPLATES[rtype]['name'].replace('符文', '')
            desc = RUNE_SAME_DESCS.get(rtype, {}).get(4, '')
            col3_items.append((f"{short}×4: {desc}", (255, 215, 120)))
        if not col3_items:
            col3_items = [("装备4枚同名符文激活进阶独特效果", (140, 140, 160))]

        def _count_lines(items, font, width):
            total = 1
            for text, _ in items:
                total += max(1, len(wrap_text(text, font, width)))
            return total

        def _line_height(font):
            return font.get_height() + max(3, int(4 * get_ui_scale()))

        tiny_font = get_font('TINY')
        font = small_font
        line_h = _line_height(font)
        avail_h = rect.height - top_pad * 2 - 2
        if max(_count_lines(col1_items, small_font, col1_w),
               _count_lines(col2_items, small_font, col2_w),
               _count_lines(col3_items, small_font, col3_w)) * line_h > avail_h:
            font = tiny_font
            line_h = _line_height(font)
        bottom = rect.bottom - top_pad + 1

        def draw_lines(items, x, y, width):
            for text, color in items:
                for seg in wrap_text(text, font, width):
                    if y + line_h > bottom:
                        # 空间仍不足时在最后一行补省略号, 明确提示还有未展示内容
                        if y - line_h >= rect.y + 4:
                            ell = font.render('…', True, color)
                            self.screen.blit(ell, (x + width - ell.get_width(), y - line_h))
                        return y
                    surf = font.render(seg, True, color)
                    self.screen.blit(surf, (x, y))
                    y += line_h
            return y

        # 第1列: 异名套装共鸣
        y = rect.y + top_pad
        self.screen.blit(font.render(
            f"符文共鸣  不同符文 {distinct}/{RUNE_SLOTS}", True, COLORS['GOLD']), (col_xs[0], y))
        y += line_h + 1
        draw_lines(col1_items, col_xs[0], y, col1_w)

        # 第2列: 同名2件共鸣
        y = rect.y + top_pad
        self.screen.blit(font.render("同名2件共鸣", True, COLORS['GOLD']), (col_xs[1], y))
        y += line_h + 1
        draw_lines(col2_items, col_xs[1], y, col2_w)

        # 第3列: 同名4件共鸣
        y = rect.y + top_pad
        self.screen.blit(font.render("同名4件共鸣", True, COLORS['GOLD']), (col_xs[2], y))
        y += line_h + 1
        draw_lines(col3_items, col_xs[2], y, col3_w)

    def _build_rune_tooltip_lines(self, rune, max_text_width, small_font):
        """构建符文悬浮弹窗内容: 返回 [(文本, 颜色)]，颜色为 None 表示分隔线。"""
        from runes import (RUNE_SAME_DESCS, _RUNE_STAT_SHORT_NAMES,
                           format_rune_affix, get_rune_display_name, get_rune_level,
                           get_rune_affix_reroll_cost, get_rune_salvage_exp,
                           get_rune_salvage_shards, get_rune_upgrade_cost, RUNE_MAX_LEVEL)
        from items import ELEMENT_DISPLAY_NAMES, ITEM_RARITY, PCT_STAT_KEYS

        rarity_key = rune.get('rarity', 'common')
        rarity_info = ITEM_RARITY.get(rarity_key, ITEM_RARITY['common'])
        header_color = (255, 220, 130)
        lines = []

        title = f"{get_rune_display_name(rune)}  Lv.{get_rune_level(rune)}"
        lines.append((title, rarity_info['color']))
        meta = f"品阶：{rarity_info.get('name', '')}    层数：{rune.get('floor', 1)}"
        lines.append((meta, COLORS['LIGHT_GRAY']))
        desc = rune.get('description')
        if desc:
            for seg in wrap_text(desc, small_font, max_text_width):
                lines.append((seg, (170, 170, 190)))

        stats = rune.get('stats') or {}
        if stats:
            lines.append(('', None))
            lines.append(('基础属性', header_color))
            for stat, value in stats.items():
                if not isinstance(value, (int, float)):
                    continue
                name = _RUNE_STAT_SHORT_NAMES.get(stat, stat)
                suffix = '%' if stat in PCT_STAT_KEYS else ''
                lines.append((f"{name} +{value}{suffix}", COLORS['WHITE']))

        elem = rune.get('element_dmg') or {}
        if elem:
            lines.append(('', None))
            lines.append(('元素伤害', header_color))
            for elem_key, value in elem.items():
                if not isinstance(value, (int, float)):
                    continue
                name = ELEMENT_DISPLAY_NAMES.get(elem_key, elem_key)
                lines.append((f"{name}伤害 +{value}", COLORS['WHITE']))

        affixes = rune.get('affixes') or []
        if affixes:
            lines.append(('', None))
            lines.append(('符文词条', header_color))
            for affix in affixes:
                if not isinstance(affix, dict):
                    continue
                if affix.get('unlocked'):
                    text = format_rune_affix(affix)
                    if text:
                        lines.append((f"词条·{text}", (120, 230, 140)))
                else:
                    lvl = int(affix.get('unlock_level', 0) or 0)
                    lines.append((f"未解锁词条（强化至 Lv.{lvl} 随机解锁）", (145, 145, 165)))

        same_desc = RUNE_SAME_DESCS.get(rune.get('rune_type'))
        if same_desc:
            lines.append(('', None))
            lines.append(('同名共鸣', header_color))
            for tier in (2, 4):
                text = same_desc.get(tier, '')
                if not text:
                    continue
                for seg in wrap_text(f"{tier}件：{text}", small_font, max_text_width):
                    lines.append((seg, (200, 190, 230)))

        lines.append(('', None))
        level = get_rune_level(rune)
        if level < RUNE_MAX_LEVEL:
            lines.append((f"强化至 Lv.{level + 1} 需 {get_rune_upgrade_cost(rune)} 符文经验",
                          (170, 220, 190)))
        reroll_cost = get_rune_affix_reroll_cost(rune)
        if reroll_cost > 0:
            lines.append((f"重铸词条需 {reroll_cost} 金币（随机重置已解锁词条）",
                          (255, 200, 120)))
        lines.append((f"分解可得：{get_rune_salvage_shards(rune)} 碎片 / "
                      f"{get_rune_salvage_exp(rune)} 经验", (200, 170, 230)))
        return lines

    def _draw_rune_tooltip(self, hover_cards, game_state, small_font):
        """鼠标悬停在符文卡片上时，在最上层绘制该符文的完整加成弹窗。"""
        self.rune_tooltip_rect = None
        self.rune_tooltip_lines = []
        if not hover_cards or not game_state.settings.get('show_tips', True):
            return
        mouse_pos = getattr(self, 'mouse_pos', None)
        if mouse_pos is None:
            mouse_pos = pygame.mouse.get_pos()
        rune = None
        for rect, candidate in hover_cards:
            if candidate and rect.collidepoint(mouse_pos):
                rune = candidate
                break
        if rune is None:
            return

        max_text_width = max(int(180 * get_ui_scale()), int(self.width * 0.30))
        lines = self._build_rune_tooltip_lines(rune, max_text_width, small_font)
        if not lines:
            return
        pad_x, pad_y = 10, 8
        line_h = small_font.get_height() + 2
        sep_h = 7
        content_w = 0
        for text, color in lines:
            if color is not None:
                content_w = max(content_w, small_font.size(text)[0])
        tip_w = min(self.width - 12, max(content_w, 150) + pad_x * 2)
        tip_h = pad_y * 2
        for text, color in lines:
            tip_h += sep_h if color is None else line_h

        tip_x = mouse_pos[0] + 18
        tip_y = mouse_pos[1] + 18
        if tip_x + tip_w > self.width - 6:
            tip_x = mouse_pos[0] - tip_w - 18
        if tip_y + tip_h > self.height - 6:
            tip_y = mouse_pos[1] - tip_h - 18
        tip_x = max(6, min(tip_x, max(6, self.width - tip_w - 6)))
        tip_y = max(6, min(tip_y, max(6, self.height - tip_h - 6)))
        tip_rect = pygame.Rect(tip_x, tip_y, tip_w, tip_h)

        from items import ITEM_RARITY
        rarity_info = ITEM_RARITY.get(rune.get('rarity', 'common'), ITEM_RARITY['common'])
        tip_surf = pygame.Surface((tip_w, tip_h), pygame.SRCALPHA)
        tip_surf.fill((*theme.POPOVER, 248))
        pygame.draw.rect(tip_surf, rarity_info['color'], (0, 0, tip_w - 1, tip_h - 1), 2,
                         border_radius=theme.radius(theme.RADIUS_MD))
        y = pad_y
        for text, color in lines:
            if color is None:
                pygame.draw.line(tip_surf, (80, 72, 110),
                                 (pad_x, y + sep_h // 2), (tip_w - pad_x, y + sep_h // 2), 1)
                y += sep_h
                continue
            surf = small_font.render(text, True, color)
            tip_surf.blit(surf, (pad_x, y))
            y += line_h
        self.screen.blit(tip_surf, (tip_x, tip_y))
        self.rune_tooltip_rect = tip_rect
        self.rune_tooltip_lines = [text for text, color in lines if color is not None]

    def draw_rune_screen(self, game_state):
        """绘制符文系统独立界面。"""
        from runes import (RUNE_SLOTS, RUNE_MAX_LEVEL, RUNE_SYNTHESIS_COST,
                           get_equipped_distinct_types,
                           get_rune_level, get_rune_quality_rank,
                           get_rune_affix_reroll_cost, get_rune_salvage_shards,
                           get_rune_upgrade_cost)

        self.rune_tooltip_rect = None
        self.rune_tooltip_lines = []
        hover_cards = []

        scale = get_ui_scale()
        theme.draw_page_backdrop(self.screen, self.overlay, self.width, self.height,
                                 tint=(26, 19, 14), alpha=214, glow=(120, 84, 190), glow_alpha=34)

        title_font = get_font('TITLE')
        med_font = get_font('MEDIUM')
        small_font = get_font('SMALL')

        player = game_state.player
        if player is None:
            return
        runes = list(getattr(player, 'runes', None) or [])
        equipped = list(getattr(player, 'equipped_runes', None) or [])
        rune_exp = int(getattr(player, 'rune_exp', 0) or 0)
        rune_shards = int(getattr(player, 'rune_shards', 0) or 0)

        title_surf = title_font.render("符文系统", True, theme.FOREGROUND)
        title_rect = theme.draw_title(self.screen, title_surf, (self.width // 2, int(self.height * 0.065)),
                                      icon=getattr(self, 'explore_icons', {}).get('runes'), scale=scale)
        line_w = max(int(54 * scale), title_rect.width // 3)
        line_rect = pygame.Rect(0, 0, line_w, max(2, int(3 * scale)))
        line_rect.center = (self.width // 2, title_rect.bottom + int(6 * scale))
        pygame.draw.rect(self.screen, theme.PURPLE, line_rect, border_radius=line_rect.height // 2)

        distinct = len(get_equipped_distinct_types(equipped))
        status_rect = theme.draw_badge(
            self.screen,
            (self.width // 2, line_rect.bottom + int(10 * scale) + (med_font.get_height() + int(6 * scale)) // 2),
            f"已装备符文 {len(equipped)}/{RUNE_SLOTS}    不同符文 {distinct}    符文经验 {rune_exp}    符文碎片 {rune_shards}    背包 {len(runes)}",
            variant='secondary', font=med_font, anchor='center', padding=12)

        header_bottom = status_rect.bottom
        notice = getattr(game_state, 'rune_notice_text', '')
        if notice:
            notice_color = getattr(game_state, 'rune_notice_color', COLORS['WHITE'])
            variant = 'success' if notice_color[1] > notice_color[0] else 'warning'
            notice_rect = theme.draw_badge(self.screen, (self.width // 2, status_rect.bottom + int(18 * scale)),
                                           notice, variant=variant, font=small_font,
                                           anchor='center', padding=11)
            header_bottom = notice_rect.bottom

        # ===== 符文预设（左上角紧凑工具栏 2x2：保存/切换两套符文配装） =====
        # 宽度需覆盖九宫格按钮端帽 + 文字, 否则会回退纯色样式
        preset_btn_w = max(int(92 * scale), small_font.size("存预设1")[0] + int(44 * scale))
        preset_btn_h = max(int(28 * scale), small_font.get_height() + int(10 * scale))
        preset_gap = max(4, int(5 * scale))
        preset_pad = max(4, int(5 * scale))
        preset_x0 = max(int(10 * scale), int(self.width * 0.018))
        preset_y0 = max(int(4 * scale), int(self.height * 0.008))
        preset_defs = [
            ("存预设1", 'rune_preset_save_0', (38, 68, 52), (96, 178, 126)),
            ("读预设1", 'rune_preset_load_0', (40, 56, 92), (112, 148, 224)),
            ("存预设2", 'rune_preset_save_1', (38, 68, 52), (96, 178, 126)),
            ("读预设2", 'rune_preset_load_1', (40, 56, 92), (112, 148, 224)),
        ]
        tool_w = preset_btn_w * 2 + preset_gap + preset_pad * 2
        tool_h = preset_btn_h * 2 + preset_gap + preset_pad * 2
        theme.draw_card(self.screen, pygame.Rect(preset_x0, preset_y0, tool_w, tool_h),
                        fill=(32, 24, 18), border=theme.BORDER,
                        radius_px=theme.RADIUS_MD, shadow=False)
        mouse_pos = pygame.mouse.get_pos()
        for idx, (label, action_name, bg_color, border_color) in enumerate(preset_defs):
            row, col = divmod(idx, 2)
            rect = pygame.Rect(
                preset_x0 + preset_pad + col * (preset_btn_w + preset_gap),
                preset_y0 + preset_pad + row * (preset_btn_h + preset_gap),
                preset_btn_w, preset_btn_h)
            theme.draw_button(self.screen, rect, label, small_font, variant='secondary',
                              hover=rect.collidepoint(mouse_pos), accent=border_color,
                              radius_px=theme.RADIUS_SM)
            self.buttons.append({'action': action_name, 'rect': rect})

        # ===== 已装备符文槽（6 槽单行） =====
        card_w = int(self.width * 0.145)
        card_h = int(self.height * 0.20)
        gap = int(self.width * 0.012)
        total_w = RUNE_SLOTS * card_w + (RUNE_SLOTS - 1) * gap
        start_x = max(int(self.width * 0.02), (self.width - total_w) // 2)
        card_y = max(int(self.height * 0.178), header_bottom + int(10 * scale))
        icon_size = int(min(card_w, card_h) * 0.30)

        btn_h = max(int(small_font.get_height() * 0.95), int(18 * scale))
        reserve_bottom = btn_h + 4
        btn_gap = 3

        for i in range(RUNE_SLOTS):
            rect = pygame.Rect(start_x + i * (card_w + gap), card_y, card_w, card_h)
            rune = equipped[i] if i < len(equipped) else None
            self._draw_rune_card(rune, rect, small_font, small_font, icon_size,
                                 reserve_bottom=reserve_bottom if rune else 0,
                                 empty_text=f'空符文槽 {i + 1}')
            if rune:
                hover_cards.append((rect, rune))
                strip_y = rect.bottom - btn_h - 2
                third_w = (rect.width - 8 - btn_gap * 2) // 3
                up_rect = pygame.Rect(rect.x + 4, strip_y, third_w, btn_h)
                rr_rect = pygame.Rect(up_rect.right + btn_gap, strip_y, third_w, btn_h)
                un_rect = pygame.Rect(rr_rect.right + btn_gap, strip_y, third_w, btn_h)
                maxed = get_rune_level(rune) >= RUNE_MAX_LEVEL
                reroll_cost = get_rune_affix_reroll_cost(rune)
                self._draw_rune_small_button(
                    up_rect, "满级" if maxed else "强化",
                    f'rune_upgrade_eq_{i}', small_font,
                    enabled=not maxed, color=(120, 220, 140))
                self._draw_rune_small_button(
                    rr_rect, "重铸", f'rune_reroll_eq_{i}', small_font,
                    enabled=reroll_cost > 0, color=(240, 190, 110))
                self._draw_rune_small_button(
                    un_rect, "卸下", f'rune_unequip_{i}', small_font,
                    enabled=True, color=(220, 160, 120))
                body_rect = pygame.Rect(rect.x, rect.y, rect.width, rect.height - reserve_bottom)
                self.buttons.append({'action': f'rune_unequip_{i}', 'rect': body_rect})

        # 符文共鸣条（异名套装 + 同名2/4件独特效果）
        strip_x = int(self.width * 0.02)
        strip_y = card_y + card_h + int(self.height * 0.01)
        strip_w = self.width - strip_x * 2
        strip_h = int(self.height * 0.16)
        self._draw_rune_resonance_strip(
            equipped, pygame.Rect(strip_x, strip_y, strip_w, strip_h), small_font)

        # ===== 符文背包标题 / 合成 / 分页 =====
        inv_title_y = strip_y + strip_h + int(self.height * 0.01)
        inv_title = med_font.render("符文背包", True, COLORS['GOLD'])
        self.screen.blit(inv_title, (int(self.width * 0.05), inv_title_y))

        total_pages = max(1, (len(runes) + RUNES_PER_PAGE - 1) // RUNES_PER_PAGE)
        page = max(0, min(total_pages - 1, getattr(game_state, 'rune_page', 0)))
        game_state.rune_page = page

        pager_h = max(int(med_font.get_height() * 1.25), int(30 * scale))

        # 合成升阶按钮
        merge_w = int(self.width * 0.105)
        merge_rect = pygame.Rect(int(self.width * 0.05) + inv_title.get_width() + int(16 * scale),
                                 inv_title_y, merge_w, pager_h)
        theme.draw_button(self.screen, merge_rect, "合成升阶", small_font, variant='default',
                          hover=merge_rect.collidepoint(mouse_pos),
                          radius_px=theme.RADIUS_MD)
        self.buttons.append({'action': 'rune_merge_all', 'rect': merge_rect})

        # 碎片合成按钮
        synth_w = int(self.width * 0.145)
        synth_rect = pygame.Rect(merge_rect.right + int(8 * scale),
                                 inv_title_y, synth_w, pager_h)
        synth_enabled = rune_shards >= RUNE_SYNTHESIS_COST
        theme.draw_button(self.screen, synth_rect, f"碎片合成({RUNE_SYNTHESIS_COST})", small_font,
                          variant='secondary', enabled=synth_enabled,
                          hover=synth_rect.collidepoint(mouse_pos), accent=theme.INFO,
                          radius_px=theme.RADIUS_MD)
        if synth_enabled:
            self.buttons.append({'action': 'rune_synthesize', 'rect': synth_rect})

        if total_pages > 1:
            btn_w = int(self.width * 0.07)
            next_rect = pygame.Rect(self.width - int(self.width * 0.05) - btn_w, inv_title_y, btn_w, pager_h)
            prev_rect = pygame.Rect(next_rect.x - btn_w - 8, inv_title_y, btn_w, pager_h)
            page_surf = small_font.render(f"第 {page + 1}/{total_pages} 页", True, COLORS['LIGHT_GRAY'])
            self.screen.blit(page_surf, page_surf.get_rect(midright=(prev_rect.x - 10, prev_rect.centery)))

            for rect, label, action, enabled in (
                (prev_rect, "上一页", 'rune_page_prev', page > 0),
                (next_rect, "下一页", 'rune_page_next', page < total_pages - 1),
            ):
                theme.draw_button(self.screen, rect, label, small_font, variant='secondary',
                                  enabled=enabled, hover=rect.collidepoint(mouse_pos),
                                  accent=theme.PURPLE, radius_px=theme.RADIUS_SM)
                if enabled:
                    self.buttons.append({'action': action, 'rect': rect})

        # ===== 符文背包网格（按品阶从高到低排序展示） =====
        grid_top = inv_title_y + pager_h + int(8 * scale)
        footer_top = self.get_footer_top()
        grid_bottom = footer_top - int(8 * scale)
        grid_x = int(self.width * 0.05)
        grid_w = self.width - grid_x * 2
        cell_gap_x = int(self.width * 0.012)
        cell_gap_y = int(self.height * 0.015)
        cell_w = (grid_w - cell_gap_x * (RUNE_GRID_COLS - 1)) // RUNE_GRID_COLS
        cell_h = max(int(self.height * 0.14), (grid_bottom - grid_top - cell_gap_y) // 2)

        indexed = sorted(
            enumerate(runes),
            key=lambda pair: (-get_rune_quality_rank(pair[1].get('rarity', 'common')),
                              str(pair[1].get('rune_type', ''))),
        )
        page_items = indexed[page * RUNES_PER_PAGE:(page + 1) * RUNES_PER_PAGE]
        if not page_items:
            empty_rect = pygame.Rect(grid_x, grid_top, grid_w, max(40, grid_bottom - grid_top))
            theme.draw_card(self.screen, empty_rect, fill=(32, 25, 20), border=theme.BORDER,
                            radius_px=theme.RADIUS_LG, shadow=False)
            theme.draw_empty_state(self.screen, empty_rect,
                                   "暂无符文", "击败普通怪物或 BOSS 有几率掉落", med_font, small_font,
                                   glyph='符', accent=theme.PURPLE)
        else:
            cell_icon = int(min(cell_w, cell_h) * 0.28)
            coop = len(getattr(game_state, 'players', {}) or {}) > 1
            bag_btn_count = 4 if coop else 3
            for local_idx, (orig_idx, rune) in enumerate(page_items):
                row, col = divmod(local_idx, RUNE_GRID_COLS)
                x = grid_x + col * (cell_w + cell_gap_x)
                y = grid_top + row * (cell_h + cell_gap_y)
                if y + cell_h > grid_bottom + 2:
                    break
                rect = pygame.Rect(x, y, cell_w, cell_h)
                self._draw_rune_card(rune, rect, small_font, small_font, cell_icon,
                                     reserve_bottom=reserve_bottom)
                hover_cards.append((rect, rune))
                body_rect = pygame.Rect(rect.x, rect.y, rect.width, rect.height - reserve_bottom)
                self.buttons.append({'action': f'rune_equip_{orig_idx}', 'rect': body_rect})

                strip_y = rect.bottom - btn_h - 2
                third_w = (rect.width - 8 - btn_gap * (bag_btn_count - 1)) // bag_btn_count
                up_rect = pygame.Rect(rect.x + 4, strip_y, third_w, btn_h)
                rr_rect = pygame.Rect(up_rect.right + btn_gap, strip_y, third_w, btn_h)
                sal_rect = pygame.Rect(rr_rect.right + btn_gap, strip_y, third_w, btn_h)
                maxed = get_rune_level(rune) >= RUNE_MAX_LEVEL
                reroll_cost = get_rune_affix_reroll_cost(rune)
                self._draw_rune_small_button(
                    up_rect, "满级" if maxed else "强化",
                    f'rune_upgrade_bag_{orig_idx}', small_font,
                    enabled=not maxed, color=(120, 220, 140))
                self._draw_rune_small_button(
                    rr_rect, "重铸", f'rune_reroll_bag_{orig_idx}', small_font,
                    enabled=reroll_cost > 0, color=(240, 190, 110))
                self._draw_rune_small_button(
                    sal_rect, "分解", f'rune_salvage_{orig_idx}', small_font,
                    enabled=True, color=(220, 130, 130))
                if coop:
                    gift_rect = pygame.Rect(sal_rect.right + btn_gap, strip_y, third_w, btn_h)
                    self._draw_rune_small_button(
                        gift_rect, "赠送", f'rune_gift_bag_{orig_idx}', small_font,
                        enabled=True, color=(120, 210, 255))

        coop = len(getattr(game_state, 'players', {}) or {}) > 1
        hint = ("[鼠标] 装备/卸下/悬停查看加成  [强化/重铸/分解/赠送] 符文操作  [预设] 保存/切换配装  [R/ESC] 关闭"
                if coop else
                "[鼠标] 装备/卸下/悬停查看加成  [强化/重铸/分解] 符文操作  [预设] 保存/切换配装  [R/ESC] 关闭")
        self.draw_footer_hint(hint, theme.MUTED_FG)
        self.draw_close_button('close_runes')
        self._draw_rune_tooltip(hover_cards, game_state, small_font)

        # ===== 联机赠送符文: 选择目标队友(模态) =====
        pending_gift = getattr(game_state, 'rune_gift_pending_index', -1)
        if pending_gift >= 0:
            targets = game_state.get_gift_targets()
            if not targets or pending_gift >= len(runes):
                game_state.rune_gift_pending_index = -1
            else:
                from runes import get_rune_display_name
                rune = runes[pending_gift]
                sel_idx = max(0, min(int(getattr(game_state, 'rune_gift_target_index', 0) or 0),
                                     len(targets) - 1))
                dlg_w = int(self.width * 0.52)
                row_h = max(int(34 * scale), small_font.get_height() + int(12 * scale))
                dlg_h = min(int(self.height * 0.24) + row_h * len(targets), int(self.height * 0.82))
                dlg_x = (self.width - dlg_w) // 2
                dlg_y = (self.height - dlg_h) // 2
                dim = pygame.Surface((self.width, self.height), pygame.SRCALPHA)
                dim.fill((0, 0, 0, 160))
                self.screen.blit(dim, (0, 0))
                theme.draw_dialog(self.screen, pygame.Rect(dlg_x, dlg_y, dlg_w, dlg_h),
                                  accent=theme.PURPLE)
                title_surf = med_font.render("赠送符文给队友", True, theme.PURPLE)
                self.screen.blit(title_surf, title_surf.get_rect(
                    center=(self.width // 2, dlg_y + int(22 * scale))))
                item_surf = small_font.render(f"将赠送：{get_rune_display_name(rune)}",
                                              True, COLORS['WHITE'])
                self.screen.blit(item_surf, item_surf.get_rect(
                    center=(self.width // 2, dlg_y + int(48 * scale))))
                list_top = dlg_y + int(68 * scale)
                row_w = dlg_w - int(28 * scale)
                row_x = dlg_x + int(14 * scale)
                for ti, (tid, member) in enumerate(targets):
                    r_rect = pygame.Rect(row_x, list_top + ti * row_h, row_w,
                                         row_h - int(4 * scale))
                    selected = (ti == sel_idx)
                    theme.draw_card(self.screen, r_rect, selected=selected,
                                    fill=(84, 66, 51) if selected else (50, 39, 30),
                                    accent=theme.INFO, radius_px=theme.RADIUS_SM, shadow=False)
                    name = getattr(member, 'name', '队友')
                    text = (f"{ti + 1}. {name}  HP {member.hp}/{member.max_hp}"
                            f"  MP {member.mp}/{member.max_mp}")
                    t_color = COLORS['WHITE'] if selected else COLORS['LIGHT_GRAY']
                    max_w = r_rect.width - int(16 * scale)
                    t_surf = small_font.render(text, True, t_color)
                    if t_surf.get_width() > max_w:
                        short = text
                        while short and small_font.size(short + "…")[0] > max_w:
                            short = short[:-1]
                        t_surf = small_font.render((short + "…") if short else "…", True, t_color)
                    self.screen.blit(t_surf, t_surf.get_rect(
                        midleft=(r_rect.x + int(8 * scale), r_rect.centery)))
                    self.buttons.append({'action': f'rune_gift_select_{ti}', 'rect': r_rect})
                cbtn_w = int(self.width * 0.13)
                cbtn_h = max(int(30 * scale), small_font.get_height() + int(10 * scale))
                cbtn_y = dlg_y + dlg_h - cbtn_h - int(10 * scale)
                yes_rect = pygame.Rect(self.width // 2 - cbtn_w - int(self.width * 0.015),
                                       cbtn_y, cbtn_w, cbtn_h)
                no_rect = pygame.Rect(self.width // 2 + int(self.width * 0.015),
                                      cbtn_y, cbtn_w, cbtn_h)
                for rect, label, action_name, variant_name, accent_color in (
                    (yes_rect, "赠送", 'rune_gift_confirm', 'default', theme.INFO),
                    (no_rect, "取消", 'rune_gift_cancel', 'secondary', None),
                ):
                    theme.draw_button(self.screen, rect, label, small_font, variant=variant_name,
                                      hover=rect.collidepoint(mouse_pos), accent=accent_color,
                                      radius_px=theme.RADIUS_MD)
                    self.buttons.append({'action': action_name, 'rect': rect})
                allowed = {f'rune_gift_select_{i}' for i in range(len(targets))}
                allowed.update(('rune_gift_confirm', 'rune_gift_cancel'))
                self.buttons = [b for b in self.buttons if b['action'] in allowed]
