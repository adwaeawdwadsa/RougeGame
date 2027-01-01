# progress_ui.py
import pygame
import os
import math
from settings import *
from utils import get_font, draw_health_bar, wrap_text, get_ui_scale
from resources import resource_manager
from collections import OrderedDict
from . import get_char_image
from . import theme
from data.classes import CLASSES


class ProgressUIMixin:
    def draw_rebirth_screen(self, game_state):
        """绘制转生界面（内容按字体高度自适应排布，避免底部溢出）"""
        from rebirth import REBIRTH_PERKS, REBIRTH_MIN_FLOOR, can_rebirth, calculate_rebirth_points
        from rebirth import get_unlocked_content, get_next_unlock, REBIRTH_UNLOCKS

        scale = get_ui_scale()
        theme.draw_page_backdrop(self.screen, self.overlay, self.width, self.height,
                                 tint=(26, 18, 13), alpha=226, glow=(170, 90, 150), glow_alpha=34)

        title_font = get_font('TITLE')
        font = get_font('MEDIUM')
        small_font = get_font('SMALL')

        title_surf = title_font.render("转生系统", True, theme.PURPLE)
        title_rect = theme.draw_title(self.screen, title_surf, (self.width // 2, int(self.height * 0.06)),
                                      icon=getattr(self, 'explore_icons', {}).get('rebirth'), scale=scale)
        line_w = max(int(54 * scale), title_rect.width // 3)
        line_rect = pygame.Rect(0, 0, line_w, max(2, int(3 * scale)))
        line_rect.center = (self.width // 2, title_rect.bottom + int(6 * scale))
        pygame.draw.rect(self.screen, theme.PURPLE, line_rect, border_radius=line_rect.height // 2)

        # 深色内容底板: 提升说明/解锁条件/增益列表在场景背景上的对比度
        panel_rect = pygame.Rect(int(self.width * 0.06), title_rect.bottom + int(8 * scale),
                                 int(self.width * 0.88), self.get_footer_top() - title_rect.bottom - int(14 * scale))
        theme.draw_card(self.screen, panel_rect, radius_px=theme.RADIUS_LG, shadow=False)
        # 内容内缩九宫格边框厚度, 避免说明文字/列表压在雕花边框上
        edge_pad = theme.texture_pad(panel_rect, 'panel')

        rebirth_count = getattr(game_state, 'rebirth_count', 0)
        rebirth_points = getattr(game_state, 'rebirth_points', 0)
        perks = getattr(game_state, 'rebirth_perks', {})

        left_x = max(int(self.width * 0.10), panel_rect.x + edge_pad + int(8 * scale))
        info_y = panel_rect.y + edge_pad + int(4 * scale)
        info_lines = [
            f"转生次数: {rebirth_count}",
            f"可用转生点: {rebirth_points}",
            f"当前层数: {game_state.dungeon_floor} (需{REBIRTH_MIN_FLOOR}层可转生)",
        ]
        info_step = font.get_height() + int(1 * scale)
        for i, line in enumerate(info_lines):
            s = font.render(line, True, COLORS['WHITE'])
            self.screen.blit(s, (left_x, info_y + i * info_step))
        y_cursor = info_y + len(info_lines) * info_step + int(2 * scale)

        can_reb = can_rebirth(game_state)
        points = calculate_rebirth_points(game_state) if can_reb else 0
        reb_text = f"[R] 执行转生（获得 {points} 转生点）" if can_reb else f"[R] 需到达第{REBIRTH_MIN_FLOOR}层"
        reb_color = COLORS['ATK_UP'] if can_reb else COLORS['GRAY']
        reb_s = font.render(reb_text, True, reb_color)
        reb_rect = reb_s.get_rect(center=(self.width // 2, y_cursor + font.get_height() // 2))
        self.screen.blit(reb_s, reb_rect)
        y_cursor = reb_rect.bottom + int(6 * scale)

        # 转生解锁内容展示
        unlocked = get_unlocked_content(game_state)
        next_unlock = get_next_unlock(game_state)
        small_step = small_font.get_height() + 1
        if unlocked:
            unlock_title = small_font.render("已解锁内容:", True, (100, 255, 180))
            self.screen.blit(unlock_title, (left_x, y_cursor))
            y_cursor += small_step
            for u in unlocked:
                us = small_font.render(f"  ✓ {u['name']}: {u['desc']}", True, (100, 255, 180))
                self.screen.blit(us, (int(self.width * 0.12), y_cursor))
                y_cursor += small_step
        if next_unlock:
            nu = next_unlock
            nu_s = small_font.render(f"下次解锁({nu['count']}次转生): {nu['name']} - {nu['desc']}", True, (200, 180, 255))
            self.screen.blit(nu_s, (left_x, y_cursor))
            y_cursor += small_step + int(2 * scale)

        perk_title = font.render("永久增益（数字键购买）", True, (200, 200, 255))
        perk_title_y = y_cursor + int(4 * scale)
        self.screen.blit(perk_title, (left_x, perk_title_y))

        list_y = perk_title_y + font.get_height() + int(4 * scale)
        list_bottom = panel_rect.bottom - edge_pad - int(2 * scale)
        row_h = max(int(font.get_height() + 8 * scale),
                    min(int(self.height * 0.06), (list_bottom - list_y) // max(1, len(REBIRTH_PERKS))))
        row_bg_h = row_h - max(2, int(4 * scale))
        row_x = panel_rect.x + edge_pad + int(6 * scale)
        row_w = panel_rect.width - (edge_pad + int(6 * scale)) * 2
        for i, perk in enumerate(REBIRTH_PERKS):
            y = list_y + i * row_h
            if y + row_bg_h > list_bottom:
                break
            cy = y + row_bg_h // 2
            level = perks.get(perk['id'], 0)
            maxed = level >= perk['max_level']
            can_buy = not maxed and rebirth_points >= perk['cost']

            theme.draw_card(self.screen, pygame.Rect(row_x, y, row_w, row_bg_h),
                            fill=(51, 40, 31) if can_buy else theme.MUTED,
                            border=theme.PURPLE if can_buy else theme.BORDER,
                            radius_px=theme.RADIUS_MD, shadow=False)

            num_s = small_font.render(f"[{i+1}]", True, COLORS['GOLD'] if can_buy else COLORS['GRAY'])
            self.screen.blit(num_s, num_s.get_rect(midleft=(int(self.width * 0.09), cy)))

            name_color = (255, 220, 100) if can_buy else (150, 150, 150)
            name_s = font.render(perk['name'], True, name_color)
            self.screen.blit(name_s, name_s.get_rect(midleft=(int(self.width * 0.15), cy)))

            desc_s = small_font.render(perk['desc'], True, COLORS['LIGHT_GRAY'])
            self.screen.blit(desc_s, desc_s.get_rect(midleft=(int(self.width * 0.35), cy)))

            lv_s = font.render(f"Lv.{level}/{perk['max_level']}", True,
                (100, 255, 100) if maxed else COLORS['WHITE'])
            self.screen.blit(lv_s, lv_s.get_rect(midleft=(int(self.width * 0.70), cy)))

            cost_s = small_font.render(f"{perk['cost']}点", True,
                COLORS['ERROR_RED'] if maxed else (200, 200, 50))
            self.screen.blit(cost_s, cost_s.get_rect(midleft=(int(self.width * 0.83), cy)))

        self.draw_footer_hint("[数字键] 购买增益  [R] 转生  [ESC/空格] 返回", theme.MUTED_FG)
        self.draw_close_button('close_rebirth')

    def draw_bestiary_screen(self, game_state):
        """绘制图鉴界面"""
        scale = get_ui_scale()
        theme.draw_page_backdrop(self.screen, self.overlay, self.width, self.height,
                                 tint=(24, 18, 13), alpha=214, glow=(120, 84, 190), glow_alpha=34)

        from bestiary import BestiaryManager

        title_font = get_font('TITLE')
        med_font = get_font('MEDIUM')
        small_font = get_font('SMALL')

        bm = BestiaryManager.get()
        stats = bm.get_stats()
        from bestiary import (BESTIARY_FILTER_NAMES, BESTIARY_REWARDS,
                              BESTIARY_REGION_NAMES, format_bestiary_reward,
                              normalize_enemy_name, filter_bestiary_by_region,
                              get_enemy_regions, get_item_source_hint)

        title = title_font.render("图鉴", True, theme.FOREGROUND)
        title_rect = theme.draw_title(self.screen, title, (self.width // 2, int(self.height * 0.08)),
                                      icon=getattr(self, 'explore_icons', {}).get('bestiary'), scale=scale)
        line_w = max(int(54 * scale), title_rect.width // 3)
        line_rect = pygame.Rect(0, 0, line_w, max(2, int(3 * scale)))
        line_rect.center = (self.width // 2, title_rect.bottom + int(6 * scale))
        pygame.draw.rect(self.screen, theme.PURPLE, line_rect, border_radius=line_rect.height // 2)

        stat_text = (
            f"敌人: {stats['enemy_found']}/{stats['enemy_total']} | "
            f"BOSS: {stats['boss_found']}/{stats['boss_total']} | "
            f"物品: {stats['item_found']}/{stats['item_total']} | "
            f"收集度: {stats['completion_percent']}%"
        )
        next_reward = stats.get('next_reward')
        if next_reward:
            reward_text = format_bestiary_reward(next_reward)
            stat_text += f" | 下个奖励: {next_reward['percent']}% {reward_text}"
        elif len(stats.get('rewards_claimed', [])) >= len(BESTIARY_REWARDS):
            stat_text += " | 全部收集奖励已领取"
        theme.draw_badge(self.screen, (self.width // 2, int(self.height * 0.14)), stat_text,
                         variant='secondary', font=small_font, anchor='center', padding=12)

        # 收集度进度条 + 里程碑刻度
        bar_x = int(self.width * 0.15)
        bar_w = int(self.width * 0.70)
        bar_h = max(6, int(8 * scale))
        bar_y = int(self.height * 0.158)
        theme.draw_progress(self.screen, pygame.Rect(bar_x, bar_y, bar_w, bar_h),
                            stats['completion_percent'] / 100.0, color=theme.PURPLE)
        for milestone in BESTIARY_REWARDS:
            mx = bar_x + int(bar_w * milestone['percent'] / 100.0)
            pygame.draw.line(self.screen, (220, 200, 255),
                             (mx, bar_y - 2), (mx, bar_y + bar_h + 2), 1)

        tabs = [('enemy', '敌人图鉴'), ('boss', 'BOSS图鉴'), ('item', '物品图鉴')]
        tab_y = int(self.height * 0.18)
        tab_x = int(self.width * 0.15)
        mouse = pygame.mouse.get_pos()
        for ti, (tab_key, tab_name) in enumerate(tabs):
            tx = tab_x + ti * int(self.width * 0.2)
            is_active = (game_state.bestiary_tab == tab_key)
            tab_rect = pygame.Rect(tx, tab_y, int(self.width * 0.18), int(self.height * 0.04))
            theme.draw_button(self.screen, tab_rect, tab_name, small_font,
                              variant='default' if is_active else 'secondary',
                              selected=is_active, hover=tab_rect.collidepoint(mouse),
                              radius_px=theme.RADIUS_MD)
            self.buttons.append({'action': f'bestiary_tab_{tab_key}', 'rect': tab_rect})

        # 筛选按钮: 已记录 / 全部 / 未记录
        cur_filter = getattr(game_state, 'bestiary_filter', 'recorded')
        filter_x = int(self.width * 0.872)
        filter_w = int(self.width * 0.115)
        filter_h = int(self.height * 0.04)
        filter_label = f"筛选: {BESTIARY_FILTER_NAMES.get(cur_filter, '已记录')}"
        filter_label = theme.truncate_text(filter_label, small_font, filter_w - 8)
        filter_rect = pygame.Rect(filter_x, tab_y, filter_w, filter_h)
        theme.draw_button(self.screen, filter_rect, filter_label, small_font, variant='outline',
                          hover=filter_rect.collidepoint(mouse), accent=theme.PURPLE,
                          radius_px=theme.RADIUS_MD)
        self.buttons.append({'action': 'bestiary_filter_cycle', 'rect': filter_rect})

        # 地区筛选按钮(敌人/BOSS 图鉴): 全部地区 / 试炼主塔 / 各地区
        cur_region = getattr(game_state, 'bestiary_region', 'all')
        region_x = int(self.width * 0.74)
        region_w = int(self.width * 0.125)
        region_label = f"地区: {BESTIARY_REGION_NAMES.get(cur_region, '全部地区')}"
        region_label = theme.truncate_text(region_label, small_font, region_w - 8)
        region_rect = pygame.Rect(region_x, tab_y, region_w, filter_h)
        theme.draw_button(self.screen, region_rect, region_label, small_font, variant='outline',
                          hover=region_rect.collidepoint(mouse), accent=theme.INFO,
                          radius_px=theme.RADIUS_MD)
        self.buttons.append({'action': 'bestiary_region_cycle', 'rect': region_rect})

        filter_mode = cur_filter if cur_filter in BESTIARY_FILTER_NAMES else 'recorded'
        region_mode = cur_region if cur_region in BESTIARY_REGION_NAMES else 'all'
        info_max_w = int(self.width * 0.42)
        list_y = int(self.height * 0.26)
        list_h = max(int(self.height * 0.3), self.get_footer_top() - int(8 * scale) - list_y)
        item_h = int(self.height * 0.05)
        scroll = game_state.bestiary_scroll

        # 图鉴行左侧缩略图: 名称 -> 敌人图片名 / 物品模板 反查表
        enemy_img_map = {}
        try:
            from character import ENEMY_CONFIG
            enemy_img_map = {cfg.get('name', ''): img for img, cfg in ENEMY_CONFIG.items()}
        except Exception:
            pass
        item_tpl_map = {}
        try:
            from items import ITEMS
            item_tpl_map = {t.get('name', ''): t for t in ITEMS.values()}
        except Exception:
            pass

        thumb_size = max(16, item_h - 8)
        thumb_x = int(self.width * 0.1) + 4
        name_x = thumb_x + thumb_size + int(8 * scale)

        def draw_thumb_box(iy, color):
            pygame.draw.rect(self.screen, theme.INPUT_BG,
                             (thumb_x, iy + 4, thumb_size, thumb_size),
                             border_radius=theme.radius(theme.RADIUS_SM))
            pygame.draw.rect(self.screen, color,
                             (thumb_x, iy + 4, thumb_size, thumb_size), 1,
                             border_radius=theme.radius(theme.RADIUS_SM))

        if game_state.bestiary_tab == 'enemy':
            entries = filter_bestiary_by_region(bm.get_enemy_list(filter_mode), region_mode)
            if not entries:
                theme.draw_empty_state(self.screen, pygame.Rect(int(self.width * 0.1), list_y, int(self.width * 0.8), list_h),
                                       "暂无敌人记录", "继续探索吧！", med_font, small_font, glyph='敌')
            for ei, (name, data) in enumerate(entries):
                iy = list_y + (ei - scroll) * (item_h + 4)
                if iy < list_y or iy + item_h > list_y + list_h:
                    continue
                recorded = bool(data.get('recorded', True))
                row_bc = theme.BORDER if recorded else (90, 71, 55)
                theme.draw_card(self.screen, pygame.Rect(int(self.width * 0.1), iy, int(self.width * 0.8), item_h),
                                fill=theme.CARD if recorded else theme.MUTED, border=row_bc,
                                radius_px=theme.RADIUS_MD, shadow=False)
                draw_thumb_box(iy, row_bc)
                img_name = enemy_img_map.get(name) or enemy_img_map.get(normalize_enemy_name(name))
                frame = resource_manager.get_enemy_frame(img_name) if img_name else None
                if frame:
                    self.blit_contained(frame, pygame.Rect(thumb_x, iy + 4, thumb_size, thumb_size), smooth=False)
                ns = med_font.render(name, True, COLORS['WHITE'] if recorded else COLORS['GRAY'])
                self.screen.blit(ns, (name_x, iy + (item_h - ns.get_height()) // 2))
                if recorded:
                    info = (f"击杀: {data.get('count', 0)}  首次: 第{data.get('first_floor', 1)}层"
                            f"  最后: 第{data.get('last_floor', 1)}层")
                    elite_c = int(data.get('elite_count', 0) or 0)
                    chaos_c = int(data.get('chaos_count', 0) or 0)
                    if elite_c or chaos_c:
                        info += f"  精英: {elite_c} 混沌: {chaos_c}"
                    regions = get_enemy_regions(name)
                    info += "  地区: " + "/".join(BESTIARY_REGION_NAMES.get(r, r) for r in sorted(regions))
                    info = theme.truncate_text(info, small_font, info_max_w)
                    info_color = COLORS['LIGHT_GRAY']
                else:
                    info = "尚未遭遇（未记录）"
                    info_color = (130, 130, 150)
                is_ = small_font.render(info, True, info_color)
                self.screen.blit(is_, (int(self.width * 0.5), iy + (item_h - is_.get_height()) // 2))

        elif game_state.bestiary_tab == 'boss':
            entries = filter_bestiary_by_region(bm.get_boss_list(filter_mode), region_mode)
            if not entries:
                theme.draw_empty_state(self.screen, pygame.Rect(int(self.width * 0.1), list_y, int(self.width * 0.8), list_h),
                                       "暂无BOSS记录", "继续挑战吧！", med_font, small_font, glyph='王')
            for ei, (name, data) in enumerate(entries):
                iy = list_y + (ei - scroll) * (item_h + 4)
                if iy < list_y or iy + item_h > list_y + list_h:
                    continue
                recorded = bool(data.get('recorded', True))
                row_bg = (50, 30, 34) if recorded else theme.MUTED
                row_bc = (180, 70, 70) if recorded else (90, 60, 80)
                theme.draw_card(self.screen, pygame.Rect(int(self.width * 0.1), iy, int(self.width * 0.8), item_h),
                                fill=row_bg, border=row_bc, radius_px=theme.RADIUS_MD, shadow=False)
                draw_thumb_box(iy, row_bc)
                base_name = normalize_enemy_name(name)
                img_name = enemy_img_map.get(base_name) or enemy_img_map.get(name)
                frame = resource_manager.get_enemy_frame(img_name) if img_name else None
                if frame:
                    self.blit_contained(frame, pygame.Rect(thumb_x, iy + 4, thumb_size, thumb_size), smooth=False)
                name_color = (255, 150, 100) if recorded else COLORS['GRAY']
                ns = med_font.render(f"◆ {name}", True, name_color)
                self.screen.blit(ns, (name_x, iy + (item_h - ns.get_height()) // 2))
                if recorded:
                    info = f"击杀: {data.get('count', 0)}  首次击败: 第{data.get('floor', 1)}层"
                    regions = get_enemy_regions(name)
                    info += "  地区: " + "/".join(BESTIARY_REGION_NAMES.get(r, r) for r in sorted(regions))
                    info = theme.truncate_text(info, small_font, info_max_w)
                    info_color = COLORS['LIGHT_GRAY']
                else:
                    info = "尚未击败（未记录）"
                    info_color = (130, 130, 150)
                is_ = small_font.render(info, True, info_color)
                self.screen.blit(is_, (int(self.width * 0.5), iy + (item_h - is_.get_height()) // 2))

        elif game_state.bestiary_tab == 'item':
            entries = bm.get_item_list(filter_mode)
            if not entries:
                theme.draw_empty_state(self.screen, pygame.Rect(int(self.width * 0.1), list_y, int(self.width * 0.8), list_h),
                                       "暂无物品记录", "继续收集吧！", med_font, small_font, glyph='物')
            from items import ITEM_RARITY
            for ei, (name, data) in enumerate(entries):
                iy = list_y + (ei - scroll) * (item_h + 4)
                if iy < list_y or iy + item_h > list_y + list_h:
                    continue
                recorded = bool(data.get('recorded', True))
                rarity = data.get('rarity', 'common')
                rcolor = ITEM_RARITY.get(rarity, {}).get('color', (255, 255, 255))
                row_bc = rcolor if recorded else (90, 71, 55)
                theme.draw_card(self.screen, pygame.Rect(int(self.width * 0.1), iy, int(self.width * 0.8), item_h),
                                fill=theme.CARD if recorded else theme.MUTED, border=row_bc,
                                radius_px=theme.RADIUS_MD, shadow=False)
                draw_thumb_box(iy, row_bc)
                icon_surf = None
                icon_char = None
                rec_icon = data.get('icon')
                rec_icon_type = data.get('icon_type')
                if rec_icon and rec_icon_type == 'image':
                    icon_surf = resource_manager.get_item_image(rec_icon, thumb_size, thumb_size)
                if icon_surf is None:
                    tpl = item_tpl_map.get(name)
                    if tpl and tpl.get('icon_type') == 'image':
                        icon_surf = resource_manager.get_item_image(tpl.get('icon'), thumb_size, thumb_size)
                    if icon_surf is None:
                        icon_char = (rec_icon if rec_icon and rec_icon_type != 'image'
                                     else (tpl or {}).get('icon'))
                if icon_surf:
                    self.blit_contained(icon_surf, pygame.Rect(thumb_x, iy + 4, thumb_size, thumb_size), smooth=True)
                else:
                    icon_char = icon_char if (icon_char and ord(str(icon_char)[0]) > 0x80) else '物'
                    ic = med_font.render(icon_char[0], True, COLORS['WHITE'] if recorded else COLORS['GRAY'])
                    self.screen.blit(ic, ic.get_rect(center=(thumb_x + thumb_size // 2, iy + 4 + thumb_size // 2)))
                ns = med_font.render(name, True, rcolor if recorded else COLORS['GRAY'])
                self.screen.blit(ns, (name_x, iy + (item_h - ns.get_height()) // 2))
                rarity_name = ITEM_RARITY.get(rarity, {}).get('name', '普通')
                source_hint = get_item_source_hint(name)
                if recorded:
                    info = f"{rarity_name}  获得: {data.get('count', 0)}次  来源: {source_hint}"
                    info = theme.truncate_text(info, small_font, info_max_w)
                    info_color = COLORS['LIGHT_GRAY']
                else:
                    info = f"{rarity_name}  来源: {source_hint}"
                    info = theme.truncate_text(info, small_font, info_max_w)
                    info_color = (130, 130, 150)
                is_ = small_font.render(info, True, info_color)
                self.screen.blit(is_, (int(self.width * 0.5), iy + (item_h - is_.get_height()) // 2))

        self.draw_footer_hint("[Tab] 切换分类  [F] 切换筛选  [G] 切换地区  [↑↓] 滚动  [ESC] 关闭")
        self.draw_close_button('close_bestiary')

    def draw_crafting_screen(self, game_state):
        """绘制锻造/合成界面"""
        scale = get_ui_scale()
        theme.draw_page_backdrop(self.screen, self.overlay, self.width, self.height,
                                 tint=(26, 19, 13), alpha=214, glow=(150, 110, 60), glow_alpha=30)

        from crafting import get_recipes_by_category, CRAFTING_RECIPES

        title_font = get_font('TITLE')
        med_font = get_font('MEDIUM')
        small_font = get_font('SMALL')

        title = title_font.render("锻造工坊", True, theme.FOREGROUND)
        title_rect = theme.draw_title(self.screen, title, (self.width // 2, int(self.height * 0.08)),
                                      icon=getattr(self, 'explore_icons', {}).get('crafting'), scale=scale)
        line_w = max(int(54 * scale), title_rect.width // 3)
        line_rect = pygame.Rect(0, 0, line_w, max(2, int(3 * scale)))
        line_rect.center = (self.width // 2, title_rect.bottom + int(6 * scale))
        pygame.draw.rect(self.screen, theme.GOLD, line_rect, border_radius=line_rect.height // 2)

        theme.draw_badge(self.screen, (int(self.width * 0.04), int(self.height * 0.08)),
                         f"◆ {game_state.player.gold} 金币", variant='gold', font=med_font,
                         anchor='midleft', padding=12)

        cats = [('all', '全部'), ('consumable', '消耗品'), ('enhance', '装备强化'),
                ('forge', '装备锻造'), ('material', '材料合成')]
        tab_y = int(self.height * 0.14)
        tab_x = int(self.width * 0.04)
        mouse = pygame.mouse.get_pos()
        tab_h = max(int(30 * scale), small_font.get_height() + int(12 * scale))
        for ci, (cat_key, cat_name) in enumerate(cats):
            tx = tab_x + ci * int(self.width * 0.12)
            is_active = (game_state.crafting_category == cat_key)
            tab_rect = pygame.Rect(tx, tab_y, int(self.width * 0.11), tab_h)
            theme.draw_button(self.screen, tab_rect, cat_name, small_font,
                              variant='gold' if is_active else 'secondary',
                              selected=is_active, hover=tab_rect.collidepoint(mouse),
                              radius_px=theme.RADIUS_MD)
            self.buttons.append({'action': f'craft_cat_{cat_key}', 'rect': tab_rect})

        recipes = get_recipes_by_category(game_state.crafting_category)
        list_y = int(self.height * 0.22)
        btn_y = int(self.height * 0.88)
        list_h = max(int(self.height * 0.3), btn_y - int(8 * scale) - list_y)
        item_h = int(self.height * 0.08)

        from crafting import get_scaled_cost, can_craft, count_item_in_inventory
        from items import get_item
        floor = getattr(game_state, 'dungeon_floor', 1)
        max_visible = max(1, (list_h + 5) // (item_h + 5))
        start_row = max(0, min(game_state.selected_craft_index - max_visible + 1,
                               max(0, len(recipes) - max_visible)))
        if game_state.selected_craft_index < start_row:
            start_row = game_state.selected_craft_index
        desc_offset = med_font.get_height() + int(2 * scale)
        for ri, recipe in enumerate(recipes[start_row:], start=start_row):
            iy = list_y + (ri - start_row) * (item_h + 5)
            if iy + item_h > list_y + list_h:
                break
            is_sel = (ri == game_state.selected_craft_index)
            scaled_cost = get_scaled_cost(recipe, floor)
            craft_ok, _craft_reason = can_craft(recipe, game_state.player, floor)
            can_afford = craft_ok

            row_rect = pygame.Rect(int(self.width * 0.04), iy, int(self.width * 0.92), item_h)
            # 配方行用纯色暖调卡片(面板贴图端帽会压住 48px 行高上的标题/说明文字)
            if can_afford:
                row_fill = (60, 46, 33) if is_sel else theme.CARD
                row_border = theme.GOLD if is_sel else theme.BORDER
            else:
                row_fill = (54, 34, 36)
                row_border = theme.DESTRUCTIVE
            theme.draw_card(self.screen, row_rect, selected=is_sel,
                            hover=row_rect.collidepoint(mouse),
                            accent=theme.GOLD if is_sel else None,
                            fill=row_fill, border=row_border,
                            radius_px=theme.RADIUS_MD, shadow=False)

            self.buttons.append({'action': f'craft_select_{ri}', 'rect': row_rect})

            ns = med_font.render(recipe['name'], True, COLORS['WHITE'] if can_afford else (150, 100, 100))
            self.screen.blit(ns, (int(self.width * 0.06), iy + int(4 * scale)))
            ds = small_font.render(recipe['desc'], True, COLORS['LIGHT_GRAY'] if can_afford else (120, 80, 80))
            self.screen.blit(ds, (int(self.width * 0.06), iy + int(4 * scale) + desc_offset))

            cost_color = COLORS['GOLD'] if can_afford else COLORS['ERROR_RED']
            cost_s = med_font.render(f"◆ {scaled_cost}", True, cost_color)
            self.screen.blit(cost_s, (int(self.width * 0.85), iy + int(4 * scale)))

            materials = recipe.get('materials') or {}
            if materials:
                mat_parts = []
                all_mat_ok = True
                for mid, need in materials.items():
                    have = count_item_in_inventory(game_state.player, mid)
                    if have < need:
                        all_mat_ok = False
                    mname = (get_item(mid) or {}).get('name', mid)
                    mat_parts.append(f"{mname} {have}/{need}")
                mat_color = (120, 220, 120) if all_mat_ok else (255, 100, 100)
                mat_s = small_font.render("材料: " + "、".join(mat_parts), True, mat_color)
                self.screen.blit(mat_s, (int(self.width * 0.82) - mat_s.get_width(), iy + int(6 * scale)))

        btn_w = int(self.width * 0.15)
        btn_h = int(self.height * 0.05)
        btn_x = self.width // 2 - btn_w - 10
        craft_rect = pygame.Rect(btn_x, btn_y, btn_w, btn_h)
        theme.draw_button(self.screen, craft_rect, "锻造！", med_font, variant='gold',
                          hover=craft_rect.collidepoint(mouse), radius_px=theme.RADIUS_MD, shadow=True)
        self.buttons.append({'action': 'craft_execute', 'rect': craft_rect})

        close_btn_x = self.width // 2 + 10
        close_rect = pygame.Rect(close_btn_x, btn_y, btn_w, btn_h)
        theme.draw_button(self.screen, close_rect, "关闭", med_font, variant='destructive',
                          hover=close_rect.collidepoint(mouse), radius_px=theme.RADIUS_MD)
        self.buttons.append({'action': 'close_crafting', 'rect': close_rect})

        hidden_below = max(0, len(recipes) - (start_row + max_visible))
        scroll_hint = f"  ▼下方还有 {hidden_below} 项" if hidden_below > 0 else ""
        if start_row > 0:
            scroll_hint = f"  ▲上方 {start_row} 项" + scroll_hint
        self.draw_footer_hint(
            f"[↑↓/滚轮] 选择  [Enter/鼠标] 锻造  [Tab] 切换分类  [ESC] 关闭{scroll_hint}",
            theme.MUTED_FG, reserve_right=False)

    def draw_talent_screen(self, game_state):
        """绘制天赋界面"""
        scale = get_ui_scale()
        theme.draw_page_backdrop(self.screen, self.overlay, self.width, self.height,
                                 tint=(22, 17, 12), alpha=224, glow=(96, 78, 190), glow_alpha=32)

        from talents import (TALENT_TREES, TALENT_PCT_STATS, get_reset_cost,
                             get_talent_unlock_info, get_branch_invested_points,
                             format_talent_bonus_text)
        from utils import wrap_text

        title_font = get_font('TITLE')
        medium_font = get_font('MEDIUM')
        small_font = get_font('SMALL')

        player = game_state.player
        learned = getattr(player, 'learned_talents', {})
        tp = getattr(player, 'talent_points', 0)
        mouse_pos = pygame.mouse.get_pos()
        hovered_talent = None
        game_state.talent_tooltip_lines = []

        title_surf = title_font.render("天赋", True, theme.FOREGROUND)
        title_center_y = int(self.height * 0.065)
        title_rect = theme.draw_title(self.screen, title_surf, (self.width // 2, title_center_y),
                                      icon=getattr(self, 'explore_icons', {}).get('talent'), scale=scale)

        # 顶部横向信息栏: 左侧天赋点/总投入, 右侧重置提示, 与标题同排以腾出卡片说明空间
        total_spent = sum(learned.values())
        tp_text = f"可用天赋点: {tp}   总投入: {total_spent} 点"
        tp_color = COLORS['GOLD'] if tp > 0 else COLORS['GRAY']
        tp_surf = small_font.render(tp_text, True, tp_color)
        tp_x = max(int(12 * scale), int(self.width * 0.02))
        self.screen.blit(tp_surf, tp_surf.get_rect(midleft=(tp_x, title_center_y)))

        reset_cost = get_reset_cost(game_state.dungeon_floor)
        confirm_reset = bool(getattr(game_state, 'talent_reset_confirm', False))
        can_reset = total_spent > 0 and player.gold >= reset_cost
        if confirm_reset:
            reset_color = (255, 130, 100) if can_reset else COLORS['GRAY']
            reset_text = f"[确认] 再次按 R 或点击重置（花费 {reset_cost} 金币）"
        else:
            reset_color = (200, 150, 80) if can_reset else COLORS['GRAY']
            reset_text = f"[R] 重置天赋（花费 {reset_cost} 金币）"
        reset_surf = small_font.render(reset_text, True, reset_color)
        reset_x = self.width - max(int(12 * scale), int(self.width * 0.02)) - reset_surf.get_width()
        reset_rect = reset_surf.get_rect(midleft=(reset_x, title_center_y))
        self.screen.blit(reset_surf, reset_rect)
        if can_reset:
            self.buttons.append({'action': 'talent_reset', 'rect': reset_rect.inflate(18, 10)})

        # 天赋属性中按百分比计量的 stat（与 talents.TALENT_PCT_STATS 共用定义）
        pct_stats = set(TALENT_PCT_STATS)

        branch_keys = list(TALENT_TREES.keys())
        col_width = int(self.width * 0.22)
        col_gap = int(self.width * 0.02)
        total_w = col_width * 4 + col_gap * 3
        start_x = (self.width - total_w) // 2
        top_y = max(int(self.height * 0.08), title_rect.bottom + int(4 * scale))
        hint_y = self.height - int(12 * scale) - small_font.get_height()
        max_talents = max(len(v['talents']) + (1 if v.get('ultimate') else 0) for v in TALENT_TREES.values())
        branch_title_h = medium_font.get_height()
        cards_top = top_y + branch_title_h + int(4 * scale)
        card_gap = max(2, int(2 * scale))
        # 卡片高度按剩余空间动态计算, 优先保证每张卡可展示两行小字说明
        card_h = max(small_font.get_height() + 18,
                     (hint_y - int(6 * scale) - cards_top - card_gap * (max_talents - 1)) // max_talents)

        for ci, bkey in enumerate(branch_keys):
            branch = TALENT_TREES[bkey]
            bx = start_x + ci * (col_width + col_gap)
            bcolor = branch['color']
            is_selected = (ci == getattr(game_state, 'talent_branch_index', 0))

            num_talents = len(branch['talents'])
            branch_invested = get_branch_invested_points(learned, bkey)
            num_slots = num_talents + (1 if branch.get('ultimate') else 0)
            bg_h = (cards_top - top_y) + num_slots * card_h + (num_slots - 1) * card_gap + int(6 * scale)
            bg_rect = pygame.Rect(bx, top_y - int(2 * scale), col_width, bg_h)
            theme.draw_card(self.screen, bg_rect, selected=is_selected,
                            hover=bg_rect.collidepoint(mouse_pos),
                            fill=(bcolor[0] // 8, bcolor[1] // 8, bcolor[2] // 8),
                            border=bcolor, radius_px=theme.RADIUS_LG, shadow=False)

            # 系标题在列背景之后绘制, 避免被不透明列背景遮挡
            btitle = f"{branch['icon']} {branch['name']}"
            btitle_surf = medium_font.render(btitle, True, bcolor)
            if btitle_surf.get_width() > col_width:
                ratio = col_width / btitle_surf.get_width()
                btitle_surf = pygame.transform.smoothscale(btitle_surf,
                    (max(1, int(btitle_surf.get_width() * ratio)),
                     max(1, int(btitle_surf.get_height() * ratio))))
            self.screen.blit(btitle_surf, (bx + col_width // 2 - btitle_surf.get_width() // 2, top_y))
            # 点击系标题切换当前系
            self.buttons.append({
                'action': f'talent_branch_{ci}',
                'rect': pygame.Rect(bx, top_y - 4, col_width, int(self.height * 0.04)),
            })
            if is_selected:
                indicator = small_font.render("▼", True, COLORS['GOLD'])
                ind_y = top_y + (branch_title_h - indicator.get_height()) // 2
                self.screen.blit(indicator, (bx + col_width - indicator.get_width() - int(8 * scale), ind_y))

            slots = [(ti, t, False) for ti, t in enumerate(branch['talents'])]
            if branch.get('ultimate'):
                slots.append((len(branch['talents']), branch['ultimate'], True))
            for ti, talent, is_ultimate in slots:
                ty = cards_top + ti * (card_h + card_gap)
                lvl = learned.get(talent['id'], 0)
                maxed = lvl >= talent['max_level']
                if is_ultimate:
                    unlocked, req_pts, invested, branch_name = get_talent_unlock_info(talent, learned)
                else:
                    unlocked, req_pts, invested, branch_name = True, 0, 0, ''
                can_learn = unlocked and tp > 0 and not maxed

                card_rect = pygame.Rect(bx + 6, ty, col_width - 12, card_h)
                # 卡片整体可点击学习（普通天赋与数字键1-8等价，终极天赋使用键9）
                self.buttons.append({'action': f'talent_learn_{ci}_{ti}', 'rect': card_rect})
                if card_rect.collidepoint(mouse_pos):
                    hovered_talent = {
                        'talent': talent, 'lvl': lvl, 'maxed': maxed,
                        'unlocked': unlocked, 'req_pts': req_pts,
                        'invested': branch_invested, 'is_ultimate': is_ultimate,
                        'color': bcolor, 'branch_name': branch['name'],
                    }
                if is_ultimate:
                    if lvl > 0:
                        card_color = (80, 60, 20, 220)
                    elif unlocked:
                        card_color = (60, 45, 25, 210)
                    else:
                        card_color = (28, 28, 36, 210)
                else:
                    card_color = (bcolor[0]//4, bcolor[1]//4, bcolor[2]//4, 200) if lvl > 0 else (30, 30, 40, 200)
                if is_ultimate:
                    if lvl > 0:
                        border_color = theme.GOLD
                    elif unlocked:
                        border_color = theme.WARNING
                    else:
                        border_color = theme.MUTED_FG
                else:
                    border_color = theme.GOLD if can_learn else (bcolor[0] // 2, bcolor[1] // 2, bcolor[2] // 2)
                theme.draw_card(self.screen, card_rect,
                                fill=(card_color[0], card_color[1], card_color[2]),
                                border=border_color, radius_px=theme.RADIUS_SM, shadow=False)

                key_text = "[9]" if is_ultimate else f"[{ti+1}]"
                key_color = COLORS['GOLD'] if (can_learn or (is_ultimate and lvl > 0)) else COLORS['GRAY']
                key_surf = small_font.render(key_text, True, key_color)
                self.screen.blit(key_surf, (card_rect.x + 4, card_rect.y + 2))

                if is_ultimate:
                    if lvl > 0:
                        name_color = COLORS['GOLD']
                    elif unlocked:
                        name_color = COLORS['WHITE']
                    else:
                        name_color = COLORS['GRAY']
                else:
                    name_color = COLORS['WHITE'] if lvl > 0 else COLORS['GRAY']
                    if maxed:
                        name_color = COLORS['GOLD']
                max_name_w = card_rect.w - key_surf.get_width() - 16
                name_display = f"终极·{talent['name']}" if is_ultimate else talent['name']
                name_surf = small_font.render(name_display, True, name_color)
                if name_surf.get_width() > max_name_w:
                    trial = ''
                    for ch in name_display:
                        if small_font.size(trial + ch + '…')[0] <= max_name_w:
                            trial += ch
                        else:
                            break
                    name_display = trial + '…'
                    name_surf = small_font.render(name_display, True, name_color)
                self.screen.blit(name_surf, (card_rect.x + key_surf.get_width() + 8, card_rect.y + 2))

                bar_x = card_rect.x + 4
                bar_h = max(3, int(4 * scale))
                bar_y = card_rect.y + card_rect.h - bar_h - 2
                bar_w = card_rect.w - 8
                pygame.draw.rect(self.screen, COLORS['DARK_GRAY'], (bar_x, bar_y, bar_w, bar_h))
                fill_w = int(bar_w * lvl / talent['max_level'])
                fill_color = COLORS['GOLD'] if is_ultimate else bcolor
                pygame.draw.rect(self.screen, fill_color, (bar_x, bar_y, fill_w, bar_h))

                lvl_text = "已激活" if (is_ultimate and lvl > 0) else f"Lv.{lvl}/{talent['max_level']}"
                lvl_color = COLORS['GOLD'] if lvl > 0 else COLORS['GRAY']
                lvl_surf = small_font.render(lvl_text, True, lvl_color)
                lvl_x = card_rect.right - lvl_surf.get_width() - 4
                lvl_y = card_rect.y + 1
                self.screen.blit(lvl_surf, (lvl_x, lvl_y))

                # 说明使用 TINY 字体并优先展示两行; 普通天赋已满两行时不再挤占说明,
                # 终极天赋保留一行显示解锁条件/激活状态
                desc_font = get_font('TINY')
                desc_max_w = card_rect.w - 6
                desc_lines = wrap_text(talent['desc'], desc_font, desc_max_w)
                desc_area_top = card_rect.y + small_font.get_height() + 2
                desc_area_bottom = bar_y - 1
                desc_line_h = desc_font.get_height() + 1
                cur_text = ''
                cur_color = COLORS['GOLD']
                if is_ultimate:
                    if lvl > 0:
                        cur_text = "当前: 已激活"
                    elif unlocked:
                        cur_text = f"可解锁 (本系已投入{invested}点)"
                    else:
                        cur_text = f"需{branch_name}系投入{req_pts}点 (当前{invested})"
                        cur_color = (255, 130, 130) if tp > 0 else COLORS['LIGHT_GRAY']
                elif lvl > 0:
                    cur_text = "当前: " + format_talent_bonus_text(talent, lvl)
                avail_lines = max(1, (desc_area_bottom - desc_area_top) // desc_line_h)
                if is_ultimate and cur_text and avail_lines > 1:
                    max_desc_lines = avail_lines - 1
                else:
                    max_desc_lines = avail_lines
                if len(desc_lines) > max_desc_lines:
                    kept = desc_lines[:max_desc_lines]
                    last = kept[-1]
                    while last and desc_font.size(last + '…')[0] > desc_max_w:
                        last = last[:-1]
                    kept[-1] = last + '…'
                    desc_lines = kept
                old_clip = self.screen.get_clip()
                desc_rect_clip = pygame.Rect(card_rect.x + 2, desc_area_top,
                                             card_rect.w - 4, max(1, desc_area_bottom - desc_area_top))
                self.screen.set_clip(desc_rect_clip)
                draw_y = desc_area_top
                for line in desc_lines:
                    if draw_y + desc_line_h <= desc_area_bottom + 1:
                        self.screen.blit(desc_font.render(line, True, COLORS['LIGHT_GRAY']),
                                         (card_rect.x + 3, draw_y))
                    draw_y += desc_line_h
                if cur_text and draw_y + desc_line_h <= desc_area_bottom + 1:
                    self.screen.blit(desc_font.render(cur_text, True, cur_color),
                                     (card_rect.x + 3, draw_y))
                self.screen.set_clip(old_clip)

        # 天赋悬停详情弹窗: 展示完整说明、当前/下一级效果与终极解锁进度
        if hovered_talent and getattr(game_state, 'settings', {}).get('show_tips', True):
            h_talent = hovered_talent['talent']
            h_lvl = hovered_talent['lvl']
            h_ult = hovered_talent['is_ultimate']
            tip_lines = []
            title = h_talent['name']
            if h_ult:
                title += "  [终极天赋]"
            else:
                title += f"  Lv.{h_lvl}/{h_talent['max_level']}"
            tip_lines.append((title, COLORS['GOLD']))
            tip_lines.append((f"类型: {'终极天赋' if h_ult else '普通天赋'}   本系已投入: {hovered_talent['invested']} 点",
                              COLORS['LIGHT_GRAY']))
            if h_lvl > 0:
                tip_lines.append((f"当前效果: {format_talent_bonus_text(h_talent, h_lvl)}", (255, 215, 120)))
            else:
                tip_lines.append(("当前效果: 未学习", COLORS['GRAY']))
            if not hovered_talent['maxed']:
                if h_ult and not hovered_talent['unlocked']:
                    tip_lines.append((f"解锁条件: {hovered_talent['branch_name']}系投入 {hovered_talent['req_pts']} 点"
                                      f"（当前 {hovered_talent['invested']} 点）", (255, 130, 130)))
                else:
                    tip_lines.append((f"下一级: {format_talent_bonus_text(h_talent, h_lvl + 1)}", (150, 255, 150)))
            tip_lines.append((f"说明: {h_talent['desc']}", COLORS['LIGHT_GRAY']))
            game_state.talent_tooltip_lines = [line for line, _ in tip_lines]
            tip_w = max(int(self.width * 0.24), min(int(self.width * 0.36), int(340 * scale)))
            pad = int(8 * scale)
            line_h = small_font.get_height() + 2
            wrapped = []
            for line, color in tip_lines:
                for wl in wrap_text(line, small_font, tip_w - pad * 2):
                    wrapped.append((wl, color))
            tip_h = pad * 2 + len(wrapped) * line_h
            tip_x = mouse_pos[0] + 16
            tip_y = mouse_pos[1] + 16
            if tip_x + tip_w > self.width - 4:
                tip_x = mouse_pos[0] - tip_w - 16
            if tip_y + tip_h > self.height - 4:
                tip_y = mouse_pos[1] - tip_h - 16
            tip_x = max(4, min(tip_x, self.width - tip_w - 4))
            tip_y = max(4, min(tip_y, self.height - tip_h - 4))
            theme.draw_dialog(self.screen, pygame.Rect(tip_x, tip_y, tip_w, tip_h),
                              accent=hovered_talent['color'])
            draw_y = tip_y + pad
            for wl, color in wrapped:
                self.screen.blit(small_font.render(wl, True, color), (tip_x + pad, draw_y))
                draw_y += line_h

        hints = [
            ("数字键 1-9", "升级/解锁天赋", COLORS['GOLD']),
            ("Tab", "切换分支", COLORS['WHITE']),
            ("R", "重置天赋", (200, 150, 80)),
            ("空格", "返回", COLORS['GRAY']),
        ]
        hint_surfs = []
        total_w = 0
        for key, action, color in hints:
            ks = small_font.render(f"[{key}]", True, color)
            as_ = small_font.render(action, True, COLORS['LIGHT_GRAY'])
            gap = ks.get_width() + as_.get_width() + 25
            hint_surfs.append((ks, as_))
            total_w += gap
        hx = self.width // 2 - total_w // 2
        for ks, as_ in hint_surfs:
            self.screen.blit(ks, (hx, hint_y))
            self.screen.blit(as_, (hx + ks.get_width() + 3, hint_y))
            hx += ks.get_width() + as_.get_width() + 25

    def draw_achievement_screen(self, game_state):
        """绘制成就界面"""
        from achievements import AchievementManager
        from collections import OrderedDict

        scale = get_ui_scale()
        ACH_CARD_H_FRAC = 0.09
        ACH_CARD_SEP_Y = 8
        ACH_CARD_SEP_X = 15

        theme.draw_page_backdrop(self.screen, self.overlay, self.width, self.height,
                                 tint=(25, 18, 13), alpha=214, glow=(150, 118, 60), glow_alpha=30)

        title_font = get_font('TITLE')
        med_font = get_font('MEDIUM')
        small_font = get_font('SMALL')

        am = AchievementManager.get()
        all_ach = am.achievements_for_ui()

        groups = OrderedDict()
        for a in all_ach:
            cat = a.get('category', '其他')
            groups.setdefault(cat, []).append(a)

        tabs_list = ['ALL'] + list(groups.keys())
        cat_tab = getattr(game_state, 'ach_cat_tab', 0)
        rarity_tab = getattr(game_state, 'ach_rarity_tab', 0)

        title = title_font.render("成就", True, theme.FOREGROUND)
        title_rect = theme.draw_title(self.screen, title, (self.width // 2, int(self.height * 0.065)),
                                      icon=getattr(self, 'explore_icons', {}).get('achievement'), scale=scale)
        line_w = max(int(54 * scale), title_rect.width // 3)
        line_rect = pygame.Rect(0, 0, line_w, max(2, int(3 * scale)))
        line_rect.center = (self.width // 2, title_rect.bottom + int(4 * scale))
        pygame.draw.rect(self.screen, theme.GOLD, line_rect, border_radius=line_rect.height // 2)

        unlocked_count = sum(1 for a in all_ach if a['unlocked'])
        total_count = len(all_ach)
        stats_text = f"已解锁: {unlocked_count}/{total_count}"
        theme.draw_badge(self.screen, (self.width // 2, int(self.height * 0.13)), stats_text,
                         variant='gold', font=med_font, anchor='center', padding=12)

        tab_y = int(self.height * 0.17)
        tab_x = int(self.width * 0.05)
        tab_w = int(self.width * 0.1)
        tab_h = int(self.height * 0.04)
        gap = int(self.width * 0.005)
        mouse = pygame.mouse.get_pos()

        tab0_rect = pygame.Rect(tab_x, tab_y, tab_w, tab_h)
        self.buttons.append({'action': 'ach_cat_0', 'rect': tab0_rect})
        theme.draw_button(self.screen, tab0_rect, "全部分类", small_font,
                          variant='gold' if cat_tab == 0 else 'secondary',
                          selected=cat_tab == 0, hover=tab0_rect.collidepoint(mouse),
                          radius_px=theme.RADIUS_MD)

        for ci, cat_name in enumerate(tabs_list[1:], 1):
            tx = tab_x + ci * (tab_w + gap)
            tab_rect = pygame.Rect(tx, tab_y, tab_w, tab_h)
            self.buttons.append({'action': f'ach_cat_{ci}', 'rect': tab_rect})
            theme.draw_button(self.screen, tab_rect, cat_name, small_font,
                              variant='gold' if cat_tab == ci else 'secondary',
                              selected=cat_tab == ci, hover=tab_rect.collidepoint(mouse),
                              radius_px=theme.RADIUS_MD)

        rarity_y = tab_y + tab_h + int(self.height * 0.01)
        rarity_x = int(self.width * 0.05)
        rarity_w = int(self.width * 0.12)
        rarity_h = int(self.height * 0.035)
        rarity_gap = int(self.width * 0.01)
        rarity_labels = ['全部状态', '已解锁', '未解锁']

        for ri, rlabel in enumerate(rarity_labels):
            rx = rarity_x + ri * (rarity_w + rarity_gap)
            r_rect = pygame.Rect(rx, rarity_y, rarity_w, rarity_h)
            self.buttons.append({'action': f'ach_rarity_{ri}', 'rect': r_rect})
            theme.draw_button(self.screen, r_rect, rlabel, small_font,
                              variant='default' if rarity_tab == ri else 'outline',
                              selected=rarity_tab == ri, hover=r_rect.collidepoint(mouse),
                              radius_px=theme.RADIUS_SM)

        filter_cat = None if cat_tab == 0 else tabs_list[cat_tab]
        filtered = []
        for a in all_ach:
            if filter_cat and a.get('category', '其他') != filter_cat:
                continue
            if rarity_tab == 1 and not a['unlocked']:
                continue
            if rarity_tab == 2 and a['unlocked']:
                continue
            filtered.append(a)

        cols = 2
        list_y = rarity_y + rarity_h + int(self.height * 0.02)
        # 列表区域底部预留关闭按钮/提示行空间, 避免卡片压在底部控件下
        list_bottom = self.get_footer_top() - int(8 * scale)
        card_pad = int(6 * scale)
        card_gap_y = int(3 * scale)
        row1_h = max(med_font.get_height(), small_font.get_height())
        card_h = max(int(self.height * ACH_CARD_H_FRAC),
                     card_pad * 2 + row1_h + card_gap_y * 2 + small_font.get_height() * 2)
        list_h = max(card_h, list_bottom - list_y)
        sep_y = max(6, int(ACH_CARD_SEP_Y * scale))
        sep_x = max(12, int(ACH_CARD_SEP_X * scale))

        scroll = getattr(game_state, 'achievement_scroll', 0)
        selected_idx = getattr(game_state, 'achievement_index', 0)

        total_rows = (len(filtered) + cols - 1) // cols
        total_h = total_rows * (card_h + sep_y)

        viewport_y = list_y
        viewport_h = list_h

        list_left = int(self.width * 0.03)
        list_right = int(self.width * 0.97)
        viewport_rect = pygame.Rect(list_left, viewport_y, list_right - list_left, viewport_h)
        # 卡片宽度按视口均分, 保证右列卡片与裁剪区域右缘对齐, 不被裁掉右侧文字
        card_w = (list_right - list_left - sep_x * (cols - 1)) // cols
        old_clip = self.screen.get_clip()
        self.screen.set_clip(viewport_rect)

        for idx, ach in enumerate(filtered):
            row = idx // cols
            col = idx % cols
            cx = list_left + col * (card_w + sep_x)
            cy = list_y + row * (card_h + sep_y) - scroll

            if cy + card_h < list_y or cy > list_y + list_h:
                continue

            is_sel = (idx == selected_idx)
            is_unlocked = ach['unlocked']
            card_color = (44, 36, 24) if is_unlocked else theme.CARD
            border_color = theme.GOLD if is_unlocked else theme.BORDER
            if is_sel:
                border_color = theme.SUCCESS if is_unlocked else theme.RING

            card_rect = pygame.Rect(cx, cy, card_w, card_h)
            theme.draw_card(self.screen, card_rect, selected=is_sel,
                            hover=card_rect.collidepoint(mouse),
                            fill=card_color, border=border_color,
                            accent=theme.GOLD if is_unlocked else None,
                            radius_px=theme.RADIUS_MD, shadow=False)

            left_x = cx + int(10 * scale)
            top_y = cy + card_pad

            icon_text = "★" if is_unlocked else "☆"
            icon_color = COLORS['GOLD'] if is_unlocked else COLORS['GRAY']
            icon_surf = med_font.render(icon_text, True, icon_color)
            self.screen.blit(icon_surf, (left_x, top_y))

            name_x = left_x + icon_surf.get_width() + int(6 * scale)
            name_color = COLORS['GOLD'] if is_unlocked else COLORS['GRAY']
            name_surf = med_font.render(ach['name'], True, name_color)
            name_y = top_y + (row1_h - name_surf.get_height()) // 2
            self.screen.blit(name_surf, (name_x, name_y))

            cat_surf = small_font.render(f"[{ach.get('category', '')}]", True, COLORS['LIGHT_GRAY'])
            cat_y = top_y + (row1_h - cat_surf.get_height()) // 2
            self.screen.blit(cat_surf, (card_rect.right - cat_surf.get_width() - int(10 * scale), cat_y))

            desc_y = top_y + row1_h + card_gap_y
            desc_color = COLORS['WHITE'] if is_unlocked else COLORS['GRAY']
            reward_text = ach.get('reward_text', '')
            reward_w = 0
            if reward_text:
                reward_surf = small_font.render(reward_text, True, COLORS['GOLD'])
                reward_w = reward_surf.get_width() + int(8 * scale)
                self.screen.blit(reward_surf, reward_surf.get_rect(
                    midright=(card_rect.right - int(10 * scale),
                              desc_y + small_font.get_height() // 2)))
            max_desc_w = max(int(40 * scale), card_rect.width - int(20 * scale) - reward_w)
            desc_text = ach['desc']
            desc_surf = small_font.render(desc_text, True, desc_color)
            if desc_surf.get_width() > max_desc_w:
                trial = ''
                for ch in desc_text:
                    if small_font.size(trial + ch + '…')[0] <= max_desc_w:
                        trial += ch
                    else:
                        break
                desc_surf = small_font.render(trial + '…', True, desc_color)
            self.screen.blit(desc_surf, (left_x, desc_y))

            row_h = small_font.get_height()
            prog_row_y = desc_y + row_h + card_gap_y
            progress_w = card_rect.width - int(20 * scale)
            bar_w = int(progress_w * 0.58)
            bar_h = max(8, int(row_h * 0.55))
            bar_y = prog_row_y + (row_h - bar_h) // 2
            current = ach.get('current', 0)
            target = ach.get('target', '达成')
            if is_unlocked:
                theme.draw_progress(self.screen, pygame.Rect(left_x, bar_y, bar_w, bar_h),
                                    1.0, color=theme.SUCCESS)
                prog_text = small_font.render("✓ 已完成", True, theme.SUCCESS)
            elif isinstance(target, int) and target > 0:
                ratio = min(1.0, current / target) if target else 0
                theme.draw_progress(self.screen, pygame.Rect(left_x, bar_y, bar_w, bar_h),
                                    ratio, color=theme.INFO)
                prog_text = small_font.render(f"{current}/{target}", True, theme.FOREGROUND)
            else:
                theme.draw_progress(self.screen, pygame.Rect(left_x, bar_y, bar_w, bar_h),
                                    0.0)
                prog_text = small_font.render("条件未达成", True, theme.MUTED_FG)

            self.screen.blit(prog_text, prog_text.get_rect(
                midright=(left_x + progress_w, prog_row_y + row_h // 2)))

            hit_rect = card_rect.clip(viewport_rect)
            if hit_rect.width > 0 and hit_rect.height > 0:
                self.buttons.append({
                    'action': f'ach_card_{idx}',
                    'rect': hit_rect,
                })

        self.screen.set_clip(old_clip)

        self.draw_footer_hint("[Tab] 分类  [Q/W] 稀有度  [↑↓←→/鼠标] 选择  [ESC/A] 返回")
        self.draw_close_button('close_achievement')

    def _draw_player_status_detail(self, game_state, panel_x, panel_y, panel_w, panel_h,
                                   med_font, small_font, tiny_font, scale):
        """绘制详细属性视图: 三列分组展示基础/战斗/元素全部生效属性"""
        player = game_state.player
        if not player:
            return
        class_name = player.get_class_display_name() if hasattr(player, 'get_class_display_name') else getattr(player, 'char_class', '')
        edge_pad = theme.texture_pad(pygame.Rect(panel_x, panel_y, panel_w, panel_h), 'panel')
        inner_pad = edge_pad + int(8 * scale)
        header_h = med_font.get_height() + int(12 * scale)
        header = med_font.render(f"角色详细属性  -  {class_name}  Lv.{player.level}", True, theme.GOLD)
        self.screen.blit(header, (panel_x + inner_pad, panel_y + edge_pad + int(4 * scale)))
        sep_y = panel_y + edge_pad + header_h
        pygame.draw.line(self.screen, theme.BORDER,
                         (panel_x + inner_pad, sep_y), (panel_x + panel_w - inner_pad, sep_y), 1)

        groups = player.get_detailed_stat_groups() if hasattr(player, 'get_detailed_stat_groups') else []
        if not groups:
            return

        content_x = panel_x + inner_pad
        content_w = panel_w - inner_pad * 2
        content_top = sep_y + int(8 * scale)
        content_bottom = panel_y + panel_h - edge_pad - int(6 * scale)
        cols = len(groups)
        gap = int(14 * scale)
        col_w = (content_w - gap * (cols - 1)) // cols
        max_rows = max((len(rows) for _, rows in groups), default=1)
        group_title_h = med_font.get_height() + int(8 * scale)
        avail_rows_h = content_bottom - content_top - group_title_h
        row_h = min(small_font.get_height() + int(5 * scale), avail_rows_h // max(1, max_rows))
        row_font = small_font
        if row_h < small_font.get_height() + 2:
            row_font = tiny_font
            row_h = min(tiny_font.get_height() + int(4 * scale), avail_rows_h // max(1, max_rows))
        row_h = max(row_h, row_font.get_height())
        group_title_colors = [theme.GOLD, theme.WARNING, theme.INFO]

        for gi, (title, rows) in enumerate(groups):
            col_x = content_x + gi * (col_w + gap)
            col_h = content_bottom - content_top
            theme.draw_card(self.screen, pygame.Rect(col_x, content_top, col_w, col_h),
                            fill=theme.CARD_ELEVATED, border=theme.BORDER,
                            radius_px=theme.RADIUS_LG, shadow=False, scale=scale)
            title_color = group_title_colors[gi % len(group_title_colors)]
            theme.draw_section_header(self.screen, col_x + int(12 * scale), content_top + int(6 * scale),
                                      title, med_font, accent=title_color)

            y = content_top + group_title_h + int(4 * scale)
            for ri, (label, value) in enumerate(rows):
                if y + row_h > content_bottom + 1:
                    break
                if ri % 2 == 0:
                    row_bg = pygame.Surface((col_w - 2, max(1, row_h - 1)), pygame.SRCALPHA)
                    row_bg.fill((255, 255, 255, 12))
                    self.screen.blit(row_bg, (col_x + 1, y))
                value_text = str(value)
                value_max_w = max(1, int(col_w * 0.56))
                if row_font.size(value_text)[0] > value_max_w:
                    ell = '…'
                    while value_text and row_font.size(value_text + ell)[0] > value_max_w:
                        value_text = value_text[:-1]
                    value_text = (value_text + ell) if value_text else ell
                value_surf = row_font.render(value_text, True, theme.FOREGROUND)
                # 长标签在列宽不足时截断, 避免与右侧数值叠字
                label_max_w = max(1, col_w - int(20 * scale) - value_surf.get_width() - int(6 * scale))
                label_text = label
                if row_font.size(label_text)[0] > label_max_w:
                    ell = '…'
                    while label_text and row_font.size(label_text + ell)[0] > label_max_w:
                        label_text = label_text[:-1]
                    label_text = (label_text + ell) if label_text else ell
                label_surf = row_font.render(label_text, True, theme.MUTED_FG)
                cy = y + row_h // 2
                self.screen.blit(label_surf, label_surf.get_rect(midleft=(col_x + int(10 * scale), cy)))
                self.screen.blit(value_surf, value_surf.get_rect(midright=(col_x + col_w - int(10 * scale), cy)))
                y += row_h

    def _draw_status_footer_buttons(self, game_state, panel_y, panel_h, scale, med_font):
        """绘制状态界面底部按钮: 详细属性切换 + 遗物总览 + 关闭"""
        show_detail = bool(getattr(game_state, 'status_detail_view', False))
        toggle_text = "基础属性 [Tab]" if show_detail else "详细属性 [Tab]"
        relic_text = "遗物总览 [R]"
        gap = int(12 * scale)
        close_btn_w = max(int(120 * scale), med_font.size("关闭 [ESC]")[0] + int(24 * scale))
        toggle_w = max(int(140 * scale), med_font.size(toggle_text)[0] + int(24 * scale))
        relic_w = max(int(128 * scale), med_font.size(relic_text)[0] + int(24 * scale))
        close_btn_h = max(int(35 * scale), med_font.get_height() + int(10 * scale))

        # 三枚按钮作为整体水平居中排列：遗物总览 / 属性切换 / 关闭
        total_w = relic_w + gap + toggle_w + gap + close_btn_w
        start_x = max(int(8 * scale), (self.width - total_w) // 2)
        relic_x = start_x
        toggle_x = relic_x + relic_w + gap
        close_btn_x = toggle_x + toggle_w + gap
        close_btn_y = min(panel_y + panel_h + int(6 * scale), self.height - close_btn_h - int(6 * scale))

        relic_rect = pygame.Rect(relic_x, close_btn_y, relic_w, close_btn_h)
        theme.draw_button(self.screen, relic_rect, relic_text, med_font, variant='secondary',
                          hover=relic_rect.collidepoint(pygame.mouse.get_pos()),
                          accent=theme.PURPLE, radius_px=theme.RADIUS_MD)
        self.buttons.append({'action': 'open_relic_overview', 'rect': relic_rect})

        toggle_rect = pygame.Rect(toggle_x, close_btn_y, toggle_w, close_btn_h)
        theme.draw_button(self.screen, toggle_rect, toggle_text, med_font, variant='secondary',
                          hover=toggle_rect.collidepoint(pygame.mouse.get_pos()),
                          accent=theme.GOLD, radius_px=theme.RADIUS_MD)
        self.buttons.append({'action': 'toggle_status_detail', 'rect': toggle_rect})

        close_btn_rect = pygame.Rect(close_btn_x, close_btn_y, close_btn_w, close_btn_h)
        close_hover = close_btn_rect.collidepoint(pygame.mouse.get_pos())
        theme.draw_button(self.screen, close_btn_rect, "关闭 [ESC]", med_font, variant='gold',
                          hover=close_hover, radius_px=theme.RADIUS_MD, scale=scale)
        self.buttons.append({'action': 'close_player_status', 'rect': close_btn_rect})

    def _get_relic_icon_surface(self, path):
        """加载并缓存遗物图标，加载失败返回 None 由界面回退为符号占位。"""
        if not path:
            return None
        cache = getattr(self, '_relic_icon_cache', None)
        if cache is None:
            cache = {}
            self._relic_icon_cache = cache
        if path in cache:
            return cache[path]
        try:
            surf = pygame.image.load(path).convert_alpha()
        except Exception:
            surf = None
        cache[path] = surf
        return surf

    def _wrap_relic_text(self, text, font, max_w):
        """按像素宽度逐字换行，兼容中文与英文混排。"""
        lines, cur = [], ''
        for ch in str(text or ''):
            if ch == '\n':
                lines.append(cur)
                cur = ''
                continue
            test = cur + ch
            if font.size(test)[0] <= max_w or not cur:
                cur = test
            else:
                lines.append(cur)
                cur = ch
        if cur:
            lines.append(cur)
        return lines

    def draw_relic_overview(self, game_state):
        """全屏遗物/深渊契约总览：以图标卡片展示本局携带的 5 个遗物栏位。"""
        from relics import MAX_RELICS, get_relic_slots, get_active_resonances

        theme.draw_page_backdrop(self.screen, self.overlay, self.width, self.height,
                                 tint=(24, 17, 12), alpha=228, glow=(150, 110, 220), glow_alpha=32)
        title_font = get_font('TITLE')
        med_font = get_font('MEDIUM')
        small_font = get_font('SMALL')
        tiny_font = get_font('TINY')
        scale = get_ui_scale()

        player = getattr(game_state, 'player', None)
        slots = get_relic_slots(player) if player is not None else [None] * MAX_RELICS
        owned = sum(1 for slot in slots if slot)

        title_surf = title_font.render("遗物 / 深渊契约", True, theme.PURPLE)
        title_rect = theme.draw_title(self.screen, title_surf,
                                      (self.width // 2, int(self.height * 0.026) + title_surf.get_height() // 2),
                                      icon=getattr(self, 'explore_icons', {}).get('relic'))

        resonance_names = [r['name'] for r in get_active_resonances(player)] if player is not None else []
        resonance_text = f" · 共鸣：{'、'.join(resonance_names)}" if resonance_names else ""
        subtitle = (f"本局携带 {owned}/{MAX_RELICS} · 仅在当前这一局生效{resonance_text} · "
                    "BOSS 必定掉落 / 精英 25% 概率掉落 / 遗物祭坛")
        sub_surf = small_font.render(theme.truncate_text(subtitle, small_font, int(self.width * 0.86)),
                                     True, theme.MUTED_FG)
        sub_rect = sub_surf.get_rect(center=(self.width // 2, title_rect.bottom + int(8 * scale)))
        self.screen.blit(sub_surf, sub_rect)

        panel_x = int(self.width * 0.07)
        panel_w = self.width - panel_x * 2
        panel_top = sub_rect.bottom + int(10 * scale)
        footer_top = self.get_footer_top()
        panel_bottom = footer_top - int(10 * scale)
        panel_rect = pygame.Rect(panel_x, panel_top, panel_w, max(int(120 * scale), panel_bottom - panel_top))
        theme.draw_card(self.screen, panel_rect, fill=(35, 27, 20), radius_px=theme.RADIUS_LG, shadow=False)

        pad = max(8, int(14 * scale))
        gap = max(6, int(8 * scale))
        row_h = (panel_rect.height - pad * 2 - gap * (MAX_RELICS - 1)) // MAX_RELICS
        row_h = max(row_h, int(48 * scale))

        for idx, slot in enumerate(slots):
            y = panel_rect.y + pad + idx * (row_h + gap)
            row_rect = pygame.Rect(panel_rect.x + pad, y, panel_rect.width - pad * 2, row_h)
            icon_size = max(int(36 * scale), min(row_h - int(10 * scale), int(84 * scale)))
            icon_rect = pygame.Rect(row_rect.x + int(10 * scale),
                                    row_rect.y + (row_rect.height - icon_size) // 2,
                                    icon_size, icon_size)
            text_x = icon_rect.right + int(12 * scale)
            text_w = max(int(60 * scale), row_rect.right - text_x - int(10 * scale))

            if slot:
                rc = slot.get('rarity_color') or theme.GOLD
                theme.draw_card(self.screen, row_rect, fill=(44, 34, 26), border=rc,
                                radius_px=theme.RADIUS_MD, shadow=False, accent=rc)
                pygame.draw.rect(self.screen, (30, 22, 17), icon_rect,
                                 border_radius=theme.radius(theme.RADIUS_SM, scale))
                pygame.draw.rect(self.screen, rc, icon_rect, 1,
                                 border_radius=theme.radius(theme.RADIUS_SM, scale))
                icon_surf = self._get_relic_icon_surface(slot.get('icon_path'))
                if icon_surf is not None:
                    inner = icon_rect.inflate(-max(4, int(6 * scale)), -max(4, int(6 * scale)))
                    self.blit_contained(icon_surf, inner, smooth=False)
                else:
                    glyph = med_font.render("◆", True, rc)
                    self.screen.blit(glyph, glyph.get_rect(center=icon_rect.center))

                name_surf = med_font.render(slot.get('name', ''), True, theme.FOREGROUND)
                name_y = row_rect.y + int(8 * scale)
                self.screen.blit(name_surf, (text_x, name_y))
                tag_text = f"{slot.get('kind_label', '遗物')} · {slot.get('rarity_label', '普通')}"
                tag_surf = tiny_font.render(tag_text, True, rc)
                tag_x = text_x + name_surf.get_width() + int(10 * scale)
                if tag_x + tag_surf.get_width() > row_rect.right - int(10 * scale):
                    tag_x = text_x
                    tag_y = name_y + name_surf.get_height() + int(1 * scale)
                else:
                    tag_y = name_y + max(0, (name_surf.get_height() - tag_surf.get_height()) // 2)
                self.screen.blit(tag_surf, (tag_x, tag_y))

                desc_y = max(name_y + name_surf.get_height() + int(3 * scale),
                             tag_y + tag_surf.get_height() + int(2 * scale))
                line_h = max(1, tiny_font.get_height() + int(2 * scale))
                avail_h = row_rect.bottom - desc_y - int(4 * scale)
                max_lines = max(1, avail_h // line_h)
                desc_lines = self._wrap_relic_text(slot.get('desc', ''), tiny_font, text_w)
                if len(desc_lines) > max_lines:
                    desc_lines = desc_lines[:max_lines]
                    desc_lines[-1] = theme.truncate_text(desc_lines[-1] + '…', tiny_font, text_w)
                for li, line in enumerate(desc_lines):
                    line_surf = tiny_font.render(line, True, theme.MUTED_FG)
                    self.screen.blit(line_surf, (text_x, desc_y + li * line_h))
            else:
                theme.draw_card(self.screen, row_rect, fill=(32, 24, 18), border=theme.BORDER,
                                radius_px=theme.RADIUS_MD, shadow=False)
                pygame.draw.rect(self.screen, (30, 22, 17), icon_rect,
                                 border_radius=theme.radius(theme.RADIUS_SM, scale))
                pygame.draw.rect(self.screen, theme.BORDER, icon_rect, 1,
                                 border_radius=theme.radius(theme.RADIUS_SM, scale))
                glyph = med_font.render("◇", True, theme.MUTED_FG)
                self.screen.blit(glyph, glyph.get_rect(center=icon_rect.center))
                empty_title = small_font.render(f"空遗物栏位 {idx + 1}/{MAX_RELICS}", True, theme.MUTED_FG)
                self.screen.blit(empty_title, (text_x, row_rect.y + int(8 * scale)))
                hint = "击败 BOSS 必定掉落，精英 25% 概率掉落；也可通过遗物祭坛或地区事件获得。"
                hint_lines = self._wrap_relic_text(hint, tiny_font, text_w)
                hint_y = row_rect.y + int(8 * scale) + empty_title.get_height() + int(3 * scale)
                line_h = max(1, tiny_font.get_height() + int(2 * scale))
                max_lines = max(1, (row_rect.bottom - hint_y - int(4 * scale)) // line_h)
                if len(hint_lines) > max_lines:
                    hint_lines = hint_lines[:max_lines]
                    hint_lines[-1] = theme.truncate_text(hint_lines[-1] + '…', tiny_font, text_w)
                for li, line in enumerate(hint_lines):
                    self.screen.blit(tiny_font.render(line, True, theme.MUTED_FG),
                                     (text_x, hint_y + li * line_h))

        self.draw_footer_hint("[R/ESC] 返回状态界面 · 遗物与深渊契约仅在本局生效", theme.MUTED_FG)
        self.draw_close_button('close_relic_overview', label="返回 [ESC]")

    def draw_player_status_standalone(self, game_state):
        """独立绘制玩家状态界面（左侧头像 + 右侧属性 + 底部装备；Tab 可切换详细属性）"""
        theme.draw_page_backdrop(self.screen, self.overlay, self.width, self.height,
                                 tint=(24, 18, 13), alpha=212, glow=(96, 78, 190), glow_alpha=30)

        title_font = get_font('TITLE')
        med_font = get_font('MEDIUM')
        small_font = get_font('SMALL')
        tiny_font = get_font('TINY')
        scale = get_ui_scale()

        player = game_state.player
        if not player:
            return

        panel_w = int(self.width * 0.65)
        # 底部预留关闭按钮空间, 避免按钮超出屏幕被裁切
        panel_h = int(self.height * 0.86)
        panel_x = (self.width - panel_w) // 2
        panel_y = int(self.height * 0.03)

        panel_rect = pygame.Rect(panel_x, panel_y, panel_w, panel_h)
        theme.draw_card(self.screen, panel_rect,
                        accent=theme.PRIMARY, radius_px=theme.RADIUS_XL, scale=scale)
        # 内容内缩九宫格边框厚度, 避免立绘卡/属性条/装备框压住面板雕花边框
        edge_pad = theme.texture_pad(panel_rect, 'panel')
        inner_x = panel_x + edge_pad
        inner_y = panel_y + edge_pad
        inner_w = panel_w - edge_pad * 2
        inner_h = panel_h - edge_pad * 2

        # 详细属性视图: 复用同一面板/边框, 用三列展示全部生效属性
        if getattr(game_state, 'status_detail_view', False):
            self._draw_player_status_detail(game_state, panel_x, panel_y, panel_w, panel_h,
                                            med_font, small_font, tiny_font, scale)
            self._draw_status_footer_buttons(game_state, panel_y, panel_h, scale, med_font)
            return

        left_w = int(inner_w * 0.28)
        right_w = inner_w - left_w
        left_x = inner_x
        right_x = inner_x + left_w

        # 先估算底部"装备属性"框所需高度, 避免固定半屏高度导致大面积留白
        equip_margin = 4
        content_pad_x = 18
        col_gap = 10
        line_h = tiny_font.get_height()
        equip_bg_w = inner_w - 2 * equip_margin
        equipped = getattr(player, 'equipped_items', {})
        from items import SLOT_DISPLAY_NAMES as slot_names
        from .inventory_ui import iter_equip_stat_rows, EQUIP_STAT_DISPLAY_NAMES
        equip_blocks = []
        for slot, item_data in equipped.items():
            if item_data:
                slot_name = slot_names.get(slot, slot)
                if item_data.get('is_legendary_tome'):
                    slot_name = '传说法典'
                elif item_data.get('is_tome'):
                    slot_name = '法典'
                name = item_data.get('name', '未知')
                # 词条已独立于 stats,需经统一收集函数合并基础/元素/词条
                stat_entries = []
                for stat_key, stat_value, is_pct, _is_affix in iter_equip_stat_rows(item_data):
                    cn_name = EQUIP_STAT_DISPLAY_NAMES.get(stat_key, stat_key)
                    stat_entries.append((cn_name, stat_value, '%' if is_pct else ''))
                equip_blocks.append((slot_name, name, stat_entries))
        if not equip_blocks:
            equip_blocks.append(('', '无装备', []))

        items_count = len(equip_blocks)
        cols_count = 2 if items_count > 2 else 1
        total_col_gap = col_gap * (cols_count - 1)
        # 装备区列宽(与下方属性条列宽独立命名, 避免后续变量覆盖导致两列文字重叠)
        equip_col_w = (equip_bg_w - content_pad_x * 2 - total_col_gap) // cols_count
        item_layouts = []
        for slot_name, name, stat_entries in equip_blocks:
            name_line = f"[{slot_name}] {name}" if slot_name else name
            is_empty = (name == '无装备')
            stat_lines = []
            if stat_entries:
                stat_parts = [f"{cn}+{val}{suffix}" for cn, val, suffix in stat_entries]
                joined = "  ".join(stat_parts)
                wrapped = wrap_text(joined, tiny_font, equip_col_w - 2)
                stat_lines = wrapped if wrapped else ['']
            total_lines = 1 + len(stat_lines)
            item_layouts.append((name_line, stat_lines, is_empty, total_lines))
        rows_count = (items_count + cols_count - 1) // cols_count
        row_heights = []
        for r in range(rows_count):
            max_h = 0
            for c in range(cols_count):
                idx = r * cols_count + c
                if idx < len(item_layouts):
                    h = item_layouts[idx][3] * line_h + 4
                    if h > max_h:
                        max_h = h
            row_heights.append(max_h)
        equip_title_h = small_font.render("装备属性:", True, COLORS['GOLD']).get_height()
        needed_bottom_h = (equip_margin * 2 + 5 + equip_title_h + 6 + 5
                           + sum(row_heights) + (rows_count - 1) * 1 + int(10 * scale))
        bottom_area_h = max(needed_bottom_h, int(inner_h * 0.20))
        bottom_area_h = min(bottom_area_h, int(inner_h * 0.46), inner_h - int(inner_h * 0.36) - 10)
        top_area_h = inner_h - bottom_area_h - 10

        # 左侧立绘卡片: 统一主题卡片 + 职业名
        portrait_pad = int(8 * scale)
        portrait_rect = pygame.Rect(left_x + portrait_pad, inner_y + portrait_pad,
                                    left_w - portrait_pad * 2, top_area_h - portrait_pad * 2)
        theme.draw_card(self.screen, portrait_rect, fill=theme.CARD_ELEVATED, border=theme.BORDER,
                        radius_px=theme.RADIUS_LG, shadow=False, scale=scale)
        class_name = player.get_class_display_name() if hasattr(player, 'get_class_display_name') else CLASSES.get(player.char_class, {}).get('name', player.char_class)
        badge_h = med_font.get_height() + int(10 * scale)
        char_image = get_char_image(player)
        if char_image:
            char_box = pygame.Rect(portrait_rect.x + int(10 * scale), portrait_rect.y + int(10 * scale),
                                   portrait_rect.width - int(20 * scale),
                                   max(int(20 * scale), portrait_rect.height - badge_h - int(26 * scale)))
            self.blit_contained(char_image, char_box, smooth=True)
        class_s = med_font.render(class_name, True, theme.GOLD)
        class_rect = class_s.get_rect(center=(portrait_rect.centerx,
                                              portrait_rect.bottom - badge_h // 2 - int(6 * scale)))
        self.screen.blit(class_s, class_rect)

        crit_rate = player.get_talent_stat('crit_rate', 0)
        crit_damage = player.get_talent_stat('crit_damage', 0)
        skill_pts = getattr(player, 'skill_points', 0)
        talent_pts = getattr(player, 'talent_points', 0)
        elem_res = getattr(player, 'elemental_resistance', 0)
        elem_bonus_map = getattr(player, 'element_dmg', {}) or {}
        elem_labels = {'fire': '火焰', 'ice': '冰霜', 'lightning': '雷电', 'poison': '剧毒', 'shadow': '暗影'}
        elem_parts = [f"{elem_labels.get(k, k)}+{v}" for k, v in elem_bonus_map.items() if v]
        elem_bonus = '  '.join(elem_parts) if elem_parts else '无'

        attr_lines = [
            (f"等级: {player.level}", theme.GOLD),
            (f"HP: {player.hp}/{player.max_hp}", theme.SUCCESS),
            (f"MP: {player.mp}/{player.max_mp}", theme.INFO),
            (f"攻击: {player.attack}", theme.DESTRUCTIVE),
            (f"防御: {player.defense}", theme.WARNING),
            (f"速度: {player.speed}", theme.RING),
            (f"经验: {player.exp}/{player.exp_to_next}", theme.MUTED_FG),
            (f"金币: {player.gold}", theme.GOLD),
            (f"暴击: {crit_rate}%", theme.WARNING),
            (f"爆伤: {crit_damage + 150}%", theme.WARNING),
            (f"元素抗性: {elem_res}%", theme.INFO),
            (f"技能点: {skill_pts} 天赋点: {talent_pts}", theme.PURPLE),
            (f"元素加成: {elem_bonus}", theme.INFO),
        ]

        col1_x = right_x
        col_gap = 8
        col_pad = 5
        chip_col_w = (right_w - col_gap - 16) // 2
        col2_x = col1_x + chip_col_w + col_gap

        attr_count = len(attr_lines)
        attr_rows = (attr_count + 1) // 2
        attr_margin = 10
        attr_gap = 5
        avail_attr_h = top_area_h - 2 * attr_margin
        attr_height = max(12, (avail_attr_h - (attr_rows - 1) * attr_gap) // attr_rows)
        # 属性条高度封顶, 避免装备框收窄后属性行被拉得过高
        attr_height = min(attr_height, int(self.height * 0.062))

        attr_total_h = attr_rows * attr_height + (attr_rows - 1) * attr_gap
        attr_start_y = inner_y + (top_area_h - attr_total_h) // 2 + int(8 * scale)

        for i, (text, color) in enumerate(attr_lines):
            is_full_width = (i == attr_count - 1)
            if is_full_width:
                row = i // 2
                col = 0
                x = col1_x
                w = chip_col_w * 2 + col_gap
            else:
                row = i // 2
                col = i % 2
                x = col1_x if col == 0 else col2_x
                w = chip_col_w

            y = attr_start_y + row * (attr_height + attr_gap)
            chip_rect = pygame.Rect(x, y, w, attr_height)
            theme.draw_card(self.screen, chip_rect, fill=theme.CARD_ELEVATED, border=theme.BORDER,
                            radius_px=theme.RADIUS_MD, shadow=False, scale=scale)
            text_surf = small_font.render(text, True, color)
            self.screen.blit(text_surf, text_surf.get_rect(
                midleft=(x + int(12 * scale), chip_rect.centery)))

        equip_margin = 4
        equip_y = inner_y + top_area_h + 6
        equip_height = bottom_area_h
        equip_bg_x = inner_x + equip_margin
        equip_bg_y = equip_y + equip_margin
        equip_bg_h = equip_height - 2 * equip_margin

        equip_rect = pygame.Rect(equip_bg_x, equip_bg_y, equip_bg_w, equip_bg_h)
        theme.draw_card(self.screen, equip_rect, fill=theme.CARD_ELEVATED, border=theme.BORDER,
                        radius_px=theme.RADIUS_LG, shadow=False, scale=scale)

        equip_title = small_font.render("装备属性:", True, theme.GOLD)
        title_h = equip_title.get_height()
        title_y = equip_bg_y + 5
        self.screen.blit(equip_title, (equip_bg_x + 14, title_y))

        sep_y = title_y + title_h + 6
        pygame.draw.line(self.screen, theme.BORDER,
                         (equip_bg_x + 16, sep_y),
                         (equip_bg_x + equip_bg_w - 16, sep_y), 1)

        # 内容超出可视区时裁剪并支持滚轮滚动, 避免文字溢出装备框压住底部按钮
        view_top = sep_y + 5
        view_bottom = equip_rect.bottom - int(4 * scale)
        view_h = max(1, view_bottom - view_top)
        content_h = sum(row_heights) + max(0, rows_count - 1) * 1
        max_scroll = max(0, content_h - view_h)
        scroll = max(0, min(max_scroll, int(getattr(game_state, 'status_equip_scroll', 0) or 0)))
        game_state.status_equip_scroll = scroll
        game_state._status_equip_metrics = {'max_scroll': max_scroll, 'step': line_h * 2}

        prev_clip = self.screen.get_clip()
        self.screen.set_clip(pygame.Rect(equip_rect.x + 2, view_top, equip_rect.width - 4, view_h))
        y_cursor = view_top - scroll
        for r in range(rows_count):
            row_h = row_heights[r]
            for c in range(cols_count):
                idx = r * cols_count + c
                if idx >= len(item_layouts):
                    continue
                name_line, stat_lines, is_empty, _ = item_layouts[idx]
                block_x = equip_bg_x + content_pad_x + c * (equip_col_w + col_gap)

                name_y = y_cursor
                name_color = theme.MUTED_FG if is_empty else theme.FOREGROUND
                name_surf = tiny_font.render(name_line, True, name_color)
                self.screen.blit(name_surf, (block_x, name_y))

                stat_y = name_y + line_h + 1
                for sl in stat_lines:
                    stat_surf = tiny_font.render(sl, True, theme.SUCCESS)
                    self.screen.blit(stat_surf, (block_x + 3, stat_y))
                    stat_y += line_h

            y_cursor += row_h + 1
        self.screen.set_clip(prev_clip)

        if max_scroll > 0:
            # 滚动条 + 提示
            bar_x = equip_rect.right - int(9 * scale)
            bar_rect = pygame.Rect(bar_x, view_top, max(3, int(4 * scale)), view_h)
            pygame.draw.rect(self.screen, theme.MUTED, bar_rect, border_radius=2)
            thumb_h = max(int(16 * scale), int(view_h * view_h / max(1, content_h)))
            thumb_y = view_top + int((view_h - thumb_h) * scroll / max(1, max_scroll))
            pygame.draw.rect(self.screen, theme.GOLD,
                             pygame.Rect(bar_x, thumb_y, bar_rect.width, thumb_h), border_radius=2)
            hint_s = tiny_font.render("滚轮查看更多", True, theme.MUTED_FG)
            self.screen.blit(hint_s, hint_s.get_rect(midright=(equip_rect.right - int(16 * scale), equip_title.get_rect().centery + title_y)))

        self._draw_status_footer_buttons(game_state, panel_y, panel_h, scale, med_font)