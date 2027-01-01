# ui/map_ui.py
"""世界地图界面：到达第15层后解锁，可前往不同地区刷怪。"""
import pygame
from settings import COLORS
from utils import get_font, get_ui_scale, wrap_text
from . import theme


class MapUIMixin:
    def draw_world_map(self, game_state):
        """绘制世界地图/地区选择界面。"""
        from world_map import (REGION_ORDER, MAP_UNLOCK_FLOOR, get_region,
                               get_active_region_id, is_map_unlocked,
                               get_region_milestone_info, get_region_boss_progress,
                               get_region_reputation, get_region_rank,
                               REGION_BLESSINGS, REGION_BLESSING_MAX_LEVEL,
                               get_region_blessing_level)
        from items import ELEMENT_DISPLAY_NAMES

        scale = get_ui_scale()
        theme.draw_page_backdrop(self.screen, self.overlay, self.width, self.height,
                                 tint=(23, 18, 13), alpha=212, glow=theme.INFO, glow_alpha=30)

        title_font = get_font('TITLE')
        med_font = get_font('MEDIUM')
        small_font = get_font('SMALL')
        tiny_font = get_font('TINY')

        floor = int(getattr(game_state, 'dungeon_floor', 1) or 1)
        active_id = get_active_region_id(game_state)
        unlocked = is_map_unlocked(game_state)
        active_region = get_region(active_id)

        title_surf = title_font.render("世界地图", True, theme.FOREGROUND)
        title_rect = theme.draw_title(self.screen, title_surf, (self.width // 2, int(self.height * 0.065)),
                                      icon=getattr(self, 'explore_icons', {}).get('map'), scale=scale)
        line_rect = pygame.Rect(0, 0, max(int(54 * scale), title_rect.width // 3), max(2, int(3 * scale)))
        line_rect.center = (self.width // 2, title_rect.bottom + int(6 * scale))
        pygame.draw.rect(self.screen, theme.INFO, line_rect, border_radius=line_rect.height // 2)

        info_text = f"当前位置：{active_region['name']}    主塔层数：第 {floor} 层"
        if active_id != 'main':
            kills, boss_remain = get_region_boss_progress(game_state)
            rep = get_region_reputation(game_state.player, active_id)
            rank_name, _, _ = get_region_rank(rep)
            boss_txt = "首领已现身" if boss_remain <= 0 else f"距首领还需 {boss_remain}"
            bless_lv = get_region_blessing_level(game_state.player, active_id)
            info_text += f"    本地区击杀：{kills}（{boss_txt}）    声望：{rep}({rank_name})    赐福 Lv.{bless_lv}"
        theme.draw_badge(self.screen, (self.width // 2, int(self.height * 0.125)), info_text,
                         variant='secondary', font=small_font, anchor='center', padding=12)

        if not unlocked:
            empty_rect = pygame.Rect(int(self.width * 0.2), int(self.height * 0.28),
                                     int(self.width * 0.6), int(self.height * 0.44))
            theme.draw_card(self.screen, empty_rect, radius_px=theme.RADIUS_XL)
            theme.draw_empty_state(self.screen, empty_rect, "世界地图尚未解锁",
                                   f"到达第 {MAP_UNLOCK_FLOOR} 层后自动解锁，可前往不同地区刷怪",
                                   med_font, small_font, glyph='锁', accent=theme.WARNING)
            self.draw_footer_hint("[ESC] 关闭", COLORS['WHITE'])
            return

        notice = getattr(game_state, 'map_notice_text', '')
        if notice:
            notice_color = getattr(game_state, 'map_notice_color', COLORS['WHITE'])
            variant = 'success' if notice_color[1] > notice_color[0] else 'warning'
            theme.draw_badge(self.screen, (self.width // 2, int(self.height * 0.163)), notice,
                             variant=variant, font=small_font, anchor='center', padding=12)

        # 3 列 × 动态行数地区卡片(主塔 + 8 个地区 = 3×3 九宫格)
        cols = 3
        rows = max(1, (len(REGION_ORDER) + cols - 1) // cols)
        margin_x = int(self.width * 0.06)
        gap_x = int(self.width * 0.02)
        gap_y = int(self.height * 0.02)
        top = int(self.height * 0.195)
        footer_top = self.get_footer_top()
        note_h = int(self.height * 0.035)
        card_w = (self.width - margin_x * 2 - gap_x * (cols - 1)) // cols
        avail_h = footer_top - note_h - int(self.height * 0.015) - top - gap_y * (rows - 1)
        card_h = avail_h // rows
        if rows <= 2:
            card_h = max(int(self.height * 0.26), card_h)
        mouse_pos = pygame.mouse.get_pos()

        for idx, rid in enumerate(REGION_ORDER):
            region = get_region(rid)
            row, col = divmod(idx, cols)
            x = margin_x + col * (card_w + gap_x)
            y = top + row * (card_h + gap_y)
            rect = pygame.Rect(x, y, card_w, card_h)
            region_unlocked = region.get('unlock_floor', 1) <= floor
            is_active = (rid == active_id)
            region_color = region.get('color', (220, 220, 220))
            clickable = region_unlocked and not is_active
            hover = clickable and rect.collidepoint(mouse_pos)

            if is_active:
                theme.draw_card(self.screen, rect, radius_px=theme.RADIUS_LG, fill=(28, 48, 42),
                                selected=True, accent=theme.SUCCESS, scale=scale)
            elif not region_unlocked:
                theme.draw_card(self.screen, rect, radius_px=theme.RADIUS_LG, fill=(32, 24, 18),
                                border=(75, 59, 46), shadow=False, scale=scale)
            else:
                theme.draw_card(self.screen, rect, radius_px=theme.RADIUS_LG, fill=theme.CARD,
                                hover=hover, accent=region_color if hover else None,
                                selected=False, scale=scale)

            # 图标底座
            icon_size = int(card_h * 0.22)
            icon_rect = pygame.Rect(rect.x + int(16 * scale), rect.y + int(14 * scale),
                                    icon_size, icon_size)
            glyph_color = region_color if region_unlocked else (110, 112, 130)
            theme.draw_icon_badge(self.screen, icon_rect, region.get('icon', '?'),
                                  bg=(32, 24, 18) if region_unlocked else (38, 30, 23),
                                  fg=glyph_color, font=med_font, radius_px=theme.RADIUS_MD)

            # 名称与状态徽标
            name_color = region_color if region_unlocked else (128, 128, 145)
            name_surf = med_font.render(theme.truncate_text(region.get('name', '地区'), med_font,
                                                            card_w - icon_size - int(46 * scale)),
                                        True, name_color)
            self.screen.blit(name_surf, (icon_rect.right + int(12 * scale), rect.y + int(12 * scale)))

            if is_active:
                tag_text, tag_variant = "当前所在", 'success'
            elif not region_unlocked:
                tag_text, tag_variant = f"第 {region.get('unlock_floor', 1)} 层解锁", 'destructive'
            elif rid == 'main':
                tag_text, tag_variant = "返回主塔", 'gold'
            else:
                tag_text, tag_variant = "可前往", 'info'
            tag_rect = theme.draw_badge(self.screen,
                                        (icon_rect.right + int(12 * scale),
                                         rect.y + int(14 * scale) + name_surf.get_height() + int(4 * scale)),
                                        tag_text, variant=tag_variant, font=tiny_font)

            # 描述(紧凑卡片下从头部下沿开始排, 避免与徽标重叠或溢出卡片)
            desc_color = theme.MUTED_FG if region_unlocked else (112, 114, 130)
            header_bottom = max(icon_rect.bottom, tag_rect.bottom)
            ty = max(rect.y + int(card_h * 0.42), header_bottom + int(4 * scale))
            desc_lines = wrap_text(region.get('desc', ''), small_font, card_w - int(32 * scale))
            for line in desc_lines[:2]:
                line_surf = small_font.render(line, True, desc_color)
                if ty + line_surf.get_height() > rect.bottom - int(6 * scale):
                    break
                self.screen.blit(line_surf, (rect.x + int(16 * scale), ty))
                ty += line_surf.get_height() + 1
            ty += int(6 * scale)
            if region_unlocked:
                pygame.draw.line(self.screen, theme.BORDER, (rect.x + int(16 * scale), ty),
                                 (rect.right - int(16 * scale), ty), 1)
                ty += int(6 * scale)

            # 地区主题元素 + 地区赐福层数
            region_elems = region.get('elements') or []
            if region_unlocked and region_elems and ty + small_font.get_height() <= rect.bottom - 6:
                elem_names = [ELEMENT_DISPLAY_NAMES.get(e, e) for e in region_elems]
                elem_text = f"元素：{'/'.join(elem_names)}"
                if rid in REGION_BLESSINGS:
                    bless_lv = get_region_blessing_level(game_state.player, rid)
                    elem_text += f"  ·  赐福 Lv.{bless_lv}/{REGION_BLESSING_MAX_LEVEL}"
                elem_surf = small_font.render(
                    theme.truncate_text(elem_text, small_font, card_w - int(32 * scale)),
                    True, (255, 180, 120))
                self.screen.blit(elem_surf, (rect.x + int(16 * scale), ty))
                ty += elem_surf.get_height() + 2

            # 地区效果
            for eff in region.get('effects') or []:
                if ty + small_font.get_height() > rect.bottom - 6:
                    break
                eff_color = region_color if region_unlocked else (108, 110, 126)
                dot = pygame.Rect(rect.x + int(16 * scale), ty + small_font.get_height() // 2 - 2, 4, 4)
                pygame.draw.rect(self.screen, eff_color, dot, border_radius=2)
                eff_surf = small_font.render(
                    theme.truncate_text(eff, small_font, card_w - int(40 * scale)), True, eff_color)
                self.screen.blit(eff_surf, (rect.x + int(28 * scale), ty))
                ty += eff_surf.get_height() + 1

            # 可前往/返回时注册点击
            if clickable:
                self.buttons.append({'action': f'map_travel_{rid}', 'rect': rect})

        # 里程碑说明（提示条）
        note_surf = small_font.render(
            "地区击杀每 5 只触发里程碑；声望升档与首次击败地区首领提升地区赐福，永久增强战力",
            True, theme.WARNING)
        note_rect = note_surf.get_rect(center=(self.width // 2, footer_top - note_h // 2))
        pill = note_rect.inflate(int(24 * scale), int(8 * scale))
        pygame.draw.rect(self.screen, theme.WARNING_SOFT, pill, border_radius=pill.height // 2)
        pygame.draw.rect(self.screen, (128, 96, 42), pill, 1, border_radius=pill.height // 2)
        self.screen.blit(note_surf, note_rect)

        # 地区兑换入口（仅当前位于地区时可用）
        if active_id != 'main':
            ex_w = int(self.width * 0.15)
            ex_h = int(self.height * 0.05)
            ex_rect = pygame.Rect(self.width - margin_x - ex_w, int(self.height * 0.04), ex_w, ex_h)
            ex_hover = ex_rect.collidepoint(mouse_pos)
            theme.draw_card(self.screen, ex_rect, radius_px=theme.RADIUS_MD, fill=theme.CARD,
                            hover=ex_hover, accent=theme.INFO if ex_hover else None, scale=scale)
            ex_label = tiny_font.render("地区兑换 [R]", True, theme.INFO)
            self.screen.blit(ex_label, ex_label.get_rect(center=ex_rect.center))
            self.buttons.append({'action': 'map_open_exchange', 'rect': ex_rect})

        self.draw_footer_hint("[鼠标] 选择地区前往  [R] 地区兑换  [G/ESC] 关闭", COLORS['WHITE'])

    def draw_region_exchange(self, game_state):
        """地区声望/材料兑换界面：地区套装装备、地区符文、补给。"""
        from world_map import (get_active_region_id, get_region, get_region_reputation,
                               get_region_rank, get_region_exchange_offers,
                               get_region_material_count, get_region_boss_progress,
                               REGION_BLESSINGS, REGION_BLESSING_MAX_LEVEL,
                               get_region_blessing_level, get_region_blessing_bonus,
                               format_region_blessing_bonus, get_region_blessing_progress_text)
        from items import ELEMENT_DISPLAY_NAMES

        scale = get_ui_scale()
        theme.draw_page_backdrop(self.screen, self.overlay, self.width, self.height,
                                 tint=(23, 18, 13), alpha=212, glow=theme.INFO, glow_alpha=30)
        title_font = get_font('TITLE')
        med_font = get_font('MEDIUM')
        small_font = get_font('SMALL')
        tiny_font = get_font('TINY')

        rid = get_active_region_id(game_state)
        region = get_region(rid)
        if not region or rid == 'main':
            game_state.active_menu = 'world_map'
            return
        player = game_state.player
        rep = get_region_reputation(player, rid)
        rank_name, _, next_threshold = get_region_rank(rep)
        mat_id = region.get('material_id')
        mat_count = get_region_material_count(player, mat_id)
        offers = get_region_exchange_offers(rid)

        title_surf = title_font.render(f"{region.get('name', '地区')} · 地区兑换", True, theme.FOREGROUND)
        title_rect = theme.draw_title(self.screen, title_surf, (self.width // 2, int(self.height * 0.065)),
                                      icon=getattr(self, 'explore_icons', {}).get('map'), scale=scale)
        line_rect = pygame.Rect(0, 0, max(int(54 * scale), title_rect.width // 3), max(2, int(3 * scale)))
        line_rect.center = (self.width // 2, title_rect.bottom + int(6 * scale))
        pygame.draw.rect(self.screen, theme.INFO, line_rect, border_radius=line_rect.height // 2)

        elem_names = '/'.join(ELEMENT_DISPLAY_NAMES.get(e, e) for e in (region.get('elements') or []))
        kills, boss_remain = get_region_boss_progress(game_state)
        boss_state = "已现身" if boss_remain <= 0 else f"还需击杀 {boss_remain} 只"
        defeated = int((getattr(player, 'region_boss_defeated', {}) or {}).get(rid, 0) or 0)
        next_txt = f"下一等级还需 {next_threshold - rep} 声望" if next_threshold else "已达最高等级"
        info_text = (f"地区元素：{elem_names or '无'}    声望：{rep}（{rank_name}，{next_txt}）    "
                     f"地区首领：已击败 {defeated} 次（{boss_state}）    材料：{mat_count}")
        info_surf = tiny_font.render(
            theme.truncate_text(info_text, tiny_font, self.width - int(80 * scale)), True, theme.MUTED_FG)
        self.screen.blit(info_surf, info_surf.get_rect(
            center=(self.width // 2, int(self.height * 0.132))))

        # 地区赐福：刷地区直接提升战力的永久加成
        if rid in REGION_BLESSINGS:
            bless_lv = get_region_blessing_level(player, rid)
            bless_bonus = get_region_blessing_bonus(player, rid)
            bless_conf = REGION_BLESSINGS[rid]
            bless_text = f"地区赐福 Lv.{bless_lv}/{REGION_BLESSING_MAX_LEVEL}【{bless_conf.get('name', '赐福')}】"
            if bless_bonus:
                bless_text += f"：{format_region_blessing_bonus(bless_bonus)}"
            else:
                bless_text += "：尚未激活（累计声望升档或首次击败地区首领解锁）"
            progress_txt = get_region_blessing_progress_text(player, rid)
            if progress_txt:
                bless_text += f"    {progress_txt}"
            bless_surf = tiny_font.render(
                theme.truncate_text(bless_text, tiny_font, self.width - int(80 * scale)),
                True, theme.SUCCESS if bless_lv > 0 else theme.WARNING)
            self.screen.blit(bless_surf, bless_surf.get_rect(
                center=(self.width // 2, int(self.height * 0.156))))

        notice = getattr(game_state, 'map_notice_text', '')
        if notice:
            notice_color = getattr(game_state, 'map_notice_color', COLORS['WHITE'])
            variant = 'success' if notice_color[1] >= notice_color[0] else 'warning'
            theme.draw_badge(self.screen, (self.width // 2, int(self.height * 0.205)), notice,
                             variant=variant, font=small_font, anchor='center', padding=12)

        margin_x = int(self.width * 0.10)
        top = int(self.height * 0.248)
        footer_top = self.get_footer_top()
        gap = int(self.height * 0.025)
        card_h = max(int(self.height * 0.15),
                     (footer_top - int(self.height * 0.05) - top - gap * (len(offers) - 1)) // max(1, len(offers)))
        card_w = self.width - margin_x * 2
        mouse_pos = pygame.mouse.get_pos()

        for idx, offer in enumerate(offers):
            y = top + idx * (card_h + gap)
            rect = pygame.Rect(margin_x, y, card_w, card_h)
            theme.draw_card(self.screen, rect, radius_px=theme.RADIUS_LG, fill=theme.CARD, scale=scale)
            name_surf = med_font.render(f"{idx + 1}. {offer.get('name', '兑换')}", True, theme.FOREGROUND)
            self.screen.blit(name_surf, (rect.x + int(20 * scale), rect.y + int(14 * scale)))
            desc_surf = small_font.render(
                theme.truncate_text(offer.get('desc', ''), small_font, card_w - int(280 * scale)),
                True, theme.MUTED_FG)
            self.screen.blit(desc_surf, (rect.x + int(20 * scale), rect.y + int(14 * scale) + name_surf.get_height() + int(8 * scale)))

            cost_parts = [f"声望 {offer.get('cost_rep', 0)}"]
            if offer.get('cost_material', 0) > 0:
                cost_parts.append(f"{offer.get('material_name', '材料')} ×{offer.get('cost_material', 0)}")
            cost_surf = small_font.render("消耗：" + "  ".join(cost_parts), True, theme.WARNING)
            self.screen.blit(cost_surf, (rect.x + int(20 * scale), rect.bottom - cost_surf.get_height() - int(12 * scale)))

            btn_w = int(self.width * 0.13)
            btn_h = int(self.height * 0.065)
            btn_rect = pygame.Rect(rect.right - btn_w - int(20 * scale),
                                   rect.centery - btn_h // 2, btn_w, btn_h)
            btn_hover = btn_rect.collidepoint(mouse_pos)
            theme.draw_card(self.screen, btn_rect, radius_px=theme.RADIUS_MD, fill=(28, 48, 42),
                            hover=btn_hover, selected=True, accent=theme.SUCCESS if btn_hover else None,
                            scale=scale)
            btn_label = small_font.render("兑换", True, theme.SUCCESS)
            self.screen.blit(btn_label, btn_label.get_rect(center=btn_rect.center))
            self.buttons.append({'action': f'region_exchange_offer_{idx}', 'rect': btn_rect})

        self.draw_footer_hint("[1-3] 兑换  [ESC] 返回世界地图", COLORS['WHITE'])
