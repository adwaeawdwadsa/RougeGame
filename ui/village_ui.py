# -*- coding: utf-8 -*-
"""村庄/据点系统界面：旅店休息、悬赏任务、仓库与设施快捷入口。"""

import pygame

from settings import COLORS
from utils import get_font, wrap_text, get_ui_scale
from . import get_npc_image
from . import theme


RARITY_COLORS = {
    'common': (200, 200, 200),
    'uncommon': (120, 220, 120),
    'rare': (100, 160, 255),
    'epic': (200, 120, 255),
    'legendary': (255, 180, 60),
    'divine': (255, 90, 90),
}


class VillageUIMixin:
    def _draw_village_button(self, rect, text, action, font, enabled=True, color=(140, 220, 160),
                             variant='secondary'):
        mouse = pygame.mouse.get_pos()
        hover = enabled and rect.collidepoint(mouse)
        theme.draw_button(self.screen, rect, text, font, variant=variant, hover=hover,
                          enabled=enabled, accent=color, radius_px=theme.RADIUS_SM)
        if enabled:
            self.buttons.append({'action': action, 'rect': rect})

    def draw_village_screen(self, game_state):
        """村庄据点主界面: 2列x3行设施卡片。"""
        theme.draw_page_backdrop(self.screen, self.overlay, self.width, self.height,
                                 tint=(25, 19, 14), alpha=212, glow=(70, 130, 120), glow_alpha=30)

        title_font = get_font('TITLE')
        med_font = get_font('MEDIUM')
        small_font = get_font('SMALL')
        player = game_state.player
        if player is None:
            return
        quest = game_state.ensure_village_quest()
        floor = max(1, int(getattr(game_state, 'dungeon_floor', 1) or 1))
        gold = int(getattr(player, 'gold', 0) or 0)
        storage = list(getattr(player, 'storage', None) or [])
        inventory = list(getattr(player, 'inventory', None) or [])
        rest_cost = game_state.get_village_rest_cost()

        title_surf = title_font.render("村庄据点", True, theme.FOREGROUND)
        title_rect = theme.draw_title(self.screen, title_surf, (self.width // 2, int(self.height * 0.065)),
                                      icon=getattr(self, 'explore_icons', {}).get('village'))
        scale = get_ui_scale()
        line_rect = pygame.Rect(0, 0, max(int(54 * scale), title_rect.width // 3), max(2, int(3 * scale)))
        line_rect.center = (self.width // 2, title_rect.bottom + int(6 * scale))
        pygame.draw.rect(self.screen, theme.SUCCESS, line_rect, border_radius=line_rect.height // 2)

        info = (f"第 {floor} 层    金币 {gold}    HP {player.hp}/{player.max_hp}    "
                f"MP {player.mp}/{player.max_mp}    仓库 {len(storage)} 件")
        theme.draw_badge(self.screen, (self.width // 2, int(self.height * 0.118)), info,
                         variant='secondary', font=small_font, anchor='center', padding=12)

        notice = getattr(game_state, 'village_notice_text', '')
        if notice:
            color = getattr(game_state, 'village_notice_color', COLORS['WHITE'])
            variant = 'success' if color[1] > color[0] else 'warning'
            theme.draw_badge(self.screen, (self.width // 2, int(self.height * 0.155)), notice,
                             variant=variant, font=small_font, anchor='center', padding=11)

        q_target = max(1, int(quest.get('target_kills', 5) or 5))
        q_kills = int(quest.get('kills', 0) or 0)
        q_ready = q_kills >= q_target
        q_title = quest.get('desc') or f"击杀任意敌人 {q_target} 只"
        q_desc = f"{q_title}（{min(q_kills, q_target)}/{q_target}），奖励 {quest.get('reward_gold', 0)} 金币 + {quest.get('reward_shards', 0)} 符文碎片"
        if quest.get('type') == 'timed':
            q_desc = (f"{q_title}（{min(q_kills, q_target)}/{q_target}，剩余 {max(0, int(quest.get('battles_left', 0) or 0))} 场），"
                      f"奖励 {quest.get('reward_gold', 0)} 金币 + {quest.get('reward_shards', 0)} 符文碎片")
        if q_ready:
            q_desc = f"悬赏已完成！奖励 {quest.get('reward_gold', 0)} 金币 + {quest.get('reward_shards', 0)} 符文碎片"

        facilities = [
            {
                'title': '旅店休息', 'color': (120, 220, 160), 'icon': 'inn',
                'desc': f"花费 {rest_cost} 金币，恢复全部 HP/MP 并清除负面状态",
                'btn': f"休息 ({rest_cost}金)", 'action': 'village_rest',
                'enabled': gold >= rest_cost,
            },
            {
                'title': '悬赏任务', 'color': (255, 200, 100), 'icon': 'bounty',
                'desc': q_desc,
                'btn': '领取奖励' if q_ready else f"进行中 {q_kills}/{q_target}",
                'action': 'village_claim_quest', 'enabled': q_ready,
            },
            {
                'title': '村庄仓库', 'color': (150, 180, 255), 'icon': 'storage',
                'desc': f"背包 {len(inventory)} 件，仓库 {len(storage)} 件；可存入或取出物品",
                'btn': '打开仓库', 'action': 'village_open_storage', 'enabled': True,
            },
            {
                'title': '杂货商店', 'color': (255, 180, 80), 'icon': 'shop',
                'desc': "购买装备、药水与消耗品，或查看拍卖行与黑市",
                'btn': '前往商店', 'action': 'village_goto_shop', 'enabled': True,
            },
            {
                'title': '铁匠铺', 'color': (220, 150, 100), 'icon': 'forge',
                'desc': "锻造、强化装备，或使用神铸精粹打造神品装备",
                'btn': '前往锻造', 'action': 'village_goto_crafting', 'enabled': True,
            },
            {
                'title': '符文工坊', 'color': (190, 140, 255), 'icon': 'runeforge',
                'desc': "强化、分解、合成符文，配置 6 个符文槽与共鸣",
                'btn': '前往符文', 'action': 'village_goto_runes', 'enabled': True,
            },
        ]

        # 结局回廊入口（右上角）
        scale = get_ui_scale()
        eg_label = "结局回廊"
        eg_w = max(int(92 * scale), small_font.size(eg_label)[0] + int(26 * scale))
        eg_h = max(int(28 * scale), small_font.get_height() + int(8 * scale))
        eg_rect = pygame.Rect(int(self.width * 0.96) - eg_w, int(self.height * 0.036), eg_w, eg_h)
        self._draw_village_button(eg_rect, eg_label, 'open_ending_gallery', small_font,
                                  enabled=True, color=(210, 190, 255))

        # 四位 NPC 卡片行（星轨先知 / 铁匠 / 炼金师 / 酒馆老板）
        from village_npcs import get_npc_list, get_sidequest, ensure_npc_state
        ensure_npc_state(player)
        npc_row_x = int(self.width * 0.04)
        npc_row_w = int(self.width * 0.92)
        npc_row_y = int(self.height * 0.175)
        npc_row_h = max(int(44 * scale), int(self.height * 0.082))
        npc_gap = int(self.width * 0.012)
        npc_w = (npc_row_w - npc_gap * 3) // 4
        for idx, npc in enumerate(get_npc_list()):
            rect = pygame.Rect(npc_row_x + idx * (npc_w + npc_gap), npc_row_y, npc_w, npc_row_h)
            hover = rect.collidepoint(pygame.mouse.get_pos())
            fill = (44, 34, 28) if npc['id'] == 'astral_seer' else (38, 30, 24)
            theme.draw_card(self.screen, rect, radius_px=theme.RADIUS_LG, fill=fill,
                            hover=hover, accent=npc['color'] if hover else None,
                            shadow=False, scale=scale)
            portrait_size = npc_row_h - int(8 * scale)
            portrait_rect = pygame.Rect(rect.x + int(6 * scale), rect.y + int(4 * scale),
                                        portrait_size, portrait_size)
            npc_img = get_npc_image(npc.get('portrait'))
            if npc_img:
                self.blit_contained(npc_img, portrait_rect, smooth=True)
            else:
                pygame.draw.rect(self.screen, theme.MUTED, portrait_rect,
                                 border_radius=theme.radius(theme.RADIUS_MD))
            text_x = portrait_rect.right + int(8 * scale)
            text_max_w = max(24, rect.right - text_x - int(8 * scale))
            name_text = theme.truncate_text(npc['name'], med_font, text_max_w)
            name_surf = med_font.render(name_text, True, npc['color'])
            self.screen.blit(name_surf, (text_x, rect.y + int(4 * scale)))
            # 状态行：星轨先知显示祝福剩余，其余显示支线进度
            if npc['id'] == 'astral_seer':
                blessing = getattr(player, 'npc_blessing', None)
                if isinstance(blessing, dict):
                    status = f"祝福：{blessing.get('name', '星辉')}（{int(blessing.get('battles_left', 0) or 0)} 场）"
                    status_color = (255, 220, 150)
                else:
                    status = npc.get('short', '')
                    status_color = (190, 190, 215)
            else:
                q = get_sidequest(player, npc['id'])
                if q and q.get('done'):
                    status = "支线已完成，可领奖" if not q.get('claimed') else "支线已完成"
                    status_color = (255, 215, 120)
                elif q:
                    status = f"{q.get('name', '支线')} {q.get('progress', 0)}/{q.get('target', 1)}"
                    status_color = (200, 200, 225)
                else:
                    status = npc.get('short', '')
                    status_color = (190, 190, 215)
            status = theme.truncate_text(status, small_font, text_max_w)
            status_surf = small_font.render(status, True, status_color)
            self.screen.blit(status_surf, (text_x, rect.y + int(8 * scale) + name_surf.get_height()))
            action = 'npc_open_dialogue' if npc['id'] == 'astral_seer' else f"npc_open_dialogue_{npc['id']}"
            self.buttons.append({'action': action, 'rect': rect})

        top_y = npc_row_y + npc_row_h + int(self.height * 0.018)
        bottom_y = int(self.height * 0.895)
        gap_x = int(self.width * 0.025)
        gap_y = int(self.height * 0.02)
        card_w = (int(self.width * 0.92) - gap_x) // 2
        card_h = (bottom_y - top_y - gap_y * 2) // 3
        start_x = (self.width - (card_w * 2 + gap_x)) // 2
        btn_h = max(int(small_font.get_height() + int(12 * scale)), int(32 * scale))

        for idx, fac in enumerate(facilities):
            row, col = divmod(idx, 2)
            rect = pygame.Rect(start_x + col * (card_w + gap_x), top_y + row * (card_h + gap_y),
                               card_w, card_h)
            hover = rect.collidepoint(pygame.mouse.get_pos())
            theme.draw_card(self.screen, rect, radius_px=theme.RADIUS_LG, fill=theme.CARD,
                            hover=hover, accent=fac['color'] if hover else None,
                            shadow=False, scale=scale)
            # 标题前图标（有贴图用贴图，缺失时回退主题色圆点）
            title_y = rect.y + int(8 * scale)
            title_center_y = title_y + med_font.get_height() // 2
            dot_r = max(4, int(5 * scale))
            fac_icon = getattr(self, 'village_icons', {}).get(fac.get('icon'))
            if fac_icon is not None:
                icon_sz = max(16, int(med_font.get_height() * 1.2))
                fac_icon_img = pygame.transform.smoothscale(fac_icon, (icon_sz, icon_sz))
                self.screen.blit(fac_icon_img, (rect.x + int(10 * scale), title_center_y - icon_sz // 2))
                title_x = rect.x + int(10 * scale) + icon_sz + int(8 * scale)
            else:
                pygame.draw.circle(self.screen, fac['color'],
                                   (rect.x + int(14 * scale) + dot_r, title_center_y), dot_r)
                title_x = rect.x + int(18 * scale) + dot_r * 2
            title_s = med_font.render(fac['title'], True, fac['color'])
            self.screen.blit(title_s, (title_x, title_y))
            # 描述(最多两行)
            desc_lines = wrap_text(fac['desc'], small_font, rect.width - int(28 * scale))[:2]
            desc_top = rect.y + int(12 * scale) + med_font.get_height()
            for li, line in enumerate(desc_lines):
                self.screen.blit(small_font.render(line, True, theme.MUTED_FG),
                                 (rect.x + int(14 * scale),
                                  desc_top + li * (small_font.get_height() - 1)))
            # 悬赏任务进度条
            if idx == 1:
                bar_w = min(int(rect.width * 0.44), int(190 * scale))
                bar_rect = pygame.Rect(rect.x + int(14 * scale), desc_top + int(2 * scale) + small_font.get_height() * 2,
                                       bar_w, max(4, int(6 * scale)))
                if bar_rect.bottom < rect.bottom - btn_h - int(12 * scale):
                    theme.draw_progress(self.screen, bar_rect, min(1.0, q_kills / max(1, q_target)),
                                        color=theme.SUCCESS if q_ready else theme.WARNING, scale=scale)
            # 操作按钮: 宽度控制在整图缩放阈值内, 避免端帽在矮按钮上呈细条状
            btn_w = min(int(rect.width * 0.5),
                        max(int(120 * scale), small_font.size(fac['btn'])[0] + int(36 * scale)),
                        int(156 * scale))
            btn_rect = pygame.Rect(rect.x + int(14 * scale), rect.bottom - btn_h - int(10 * scale),
                                   btn_w, btn_h)
            self._draw_village_button(btn_rect, fac['btn'], fac['action'], small_font,
                                      enabled=fac['enabled'], color=fac['color'],
                                      variant='default' if fac['enabled'] and idx in (0, 1) else 'secondary')

        self.draw_footer_hint("[鼠标] 选择设施  [N/ESC] 返回探索", COLORS['WHITE'])
        self.draw_close_button('close_village')

    def _draw_storage_panel(self, game_state, title, entries, page, page_attr,
                            button_text, action_prefix, font, small_font, rect, accent):
        """绘制单侧仓库面板: 物品列表 + 翻页。entries 为 [(原索引, item)]。"""
        theme.draw_card(self.screen, rect, fill=theme.CARD, border=theme.BORDER,
                        accent=accent, radius_px=theme.RADIUS_LG, shadow=False)
        self.screen.blit(font.render(title, True, accent), (rect.x + int(12 * get_ui_scale()), rect.y + 8))

        per_page = 6
        total = len(entries)
        total_pages = max(1, (total + per_page - 1) // per_page)
        page = max(0, min(total_pages - 1, int(page or 0)))
        setattr(game_state, page_attr, page)

        list_top = rect.y + 8 + font.get_height() + 4
        pager_h = small_font.get_height() + 12
        list_bottom = rect.bottom - pager_h - 12
        row_h = max(24, (list_bottom - list_top) // per_page)
        # 按钮宽高留足九宫格端帽空间, 避免窄按钮回退纯色样式
        btn_w = max(int(small_font.size(button_text)[0]) + int(44 * get_ui_scale()), int(72 * get_ui_scale()))
        btn_h = min(row_h - 4, small_font.get_height() + 12)

        if total == 0:
            theme.draw_empty_state(self.screen,
                                   pygame.Rect(rect.x, list_top, rect.width, max(30, list_bottom - list_top)),
                                   "暂无物品", "", font, small_font, glyph='空')
        else:
            page_entries = entries[page * per_page:(page + 1) * per_page]
            for row, (orig_idx, item) in enumerate(page_entries):
                ry = list_top + row * row_h
                name = str(item.get('name', '物品'))
                qty = item.get('quantity', 1)
                rarity = item.get('rarity', 'common')
                color = RARITY_COLORS.get(rarity, (220, 220, 220))
                max_name_w = rect.width - btn_w - 34
                label = name + (f" x{qty}" if qty and qty > 1 else '')
                wrapped = wrap_text(label, small_font, max_name_w)
                shown = wrapped[0] if wrapped else label
                self.screen.blit(small_font.render(shown, True, color),
                                 (rect.x + 10, ry + max(0, (row_h - small_font.get_height()) // 2)))
                btn_rect = pygame.Rect(rect.right - btn_w - 8, ry + max(0, (row_h - btn_h) // 2),
                                       btn_w, btn_h)
                self._draw_village_button(btn_rect, button_text, f"{action_prefix}{orig_idx}",
                                          small_font, enabled=True, color=accent)

        # 翻页控件(与面板底边留出间距)
        pager_y = rect.bottom - pager_h - 6
        page_surf = small_font.render(f"第 {page + 1}/{total_pages} 页", True, COLORS['LIGHT_GRAY'])
        self.screen.blit(page_surf, page_surf.get_rect(center=(rect.centerx, pager_y + pager_h // 2 - 2)))
        prev_rect = pygame.Rect(rect.x + 10, pager_y,
                                max(int(72 * get_ui_scale()), small_font.size("上一页")[0] + 40), pager_h - 2)
        next_rect = pygame.Rect(rect.right - prev_rect.width - 10, pager_y, prev_rect.width, pager_h - 2)
        self._draw_village_button(prev_rect, "上一页", f"{page_attr}_prev", small_font,
                                  enabled=page > 0, color=(150, 180, 255))
        self._draw_village_button(next_rect, "下一页", f"{page_attr}_next", small_font,
                                  enabled=page < total_pages - 1, color=(150, 180, 255))

    def draw_village_storage_screen(self, game_state):
        """村庄仓库界面: 左侧背包存入, 右侧仓库取出。"""
        theme.draw_page_backdrop(self.screen, self.overlay, self.width, self.height,
                                 tint=(25, 19, 14), alpha=212, glow=(70, 130, 120), glow_alpha=30)

        title_font = get_font('TITLE')
        med_font = get_font('MEDIUM')
        small_font = get_font('SMALL')
        scale = get_ui_scale()
        player = game_state.player
        if player is None:
            return
        inventory = list(getattr(player, 'inventory', None) or [])
        storage = list(getattr(player, 'storage', None) or [])

        title_surf = title_font.render("村庄仓库", True, theme.FOREGROUND)
        title_rect = theme.draw_title(self.screen, title_surf, (self.width // 2, int(self.height * 0.065)),
                                      icon=getattr(self, 'explore_icons', {}).get('inventory'))
        line_w = max(int(54 * scale), title_rect.width // 3)
        line_rect = pygame.Rect(0, 0, line_w, max(2, int(3 * scale)))
        line_rect.center = (self.width // 2, title_rect.bottom + int(5 * scale))
        pygame.draw.rect(self.screen, theme.SUCCESS, line_rect, border_radius=line_rect.height // 2)
        theme.draw_badge(self.screen, (self.width // 2, int(self.height * 0.135)),
                         f"背包 {len(inventory)} 件    仓库 {len(storage)} 件    金币 {player.gold}",
                         variant='secondary', font=med_font, anchor='center', padding=12)

        notice = getattr(game_state, 'village_notice_text', '')
        if notice:
            color = getattr(game_state, 'village_notice_color', COLORS['WHITE'])
            variant = 'success' if color[1] > color[0] else 'warning'
            theme.draw_badge(self.screen, (self.width // 2, int(self.height * 0.168)), notice,
                             variant=variant, font=small_font, anchor='center', padding=11)

        top_y = int(self.height * 0.185)
        bottom_y = int(self.height * 0.895)
        gap = int(self.width * 0.02)
        panel_w = (int(self.width * 0.94) - gap) // 2
        start_x = (self.width - (panel_w * 2 + gap)) // 2
        left_rect = pygame.Rect(start_x, top_y, panel_w, bottom_y - top_y)
        right_rect = pygame.Rect(start_x + panel_w + gap, top_y, panel_w, bottom_y - top_y)

        inv_entries = list(enumerate(inventory))
        storage_entries = list(enumerate(storage))
        self._draw_storage_panel(
            game_state, "背包物品", inv_entries, getattr(game_state, 'village_inv_page', 0),
            'village_inv_page', "存入", 'village_store_', med_font, small_font,
            left_rect, (150, 220, 160))
        self._draw_storage_panel(
            game_state, "仓库物品", storage_entries, getattr(game_state, 'village_storage_page', 0),
            'village_storage_page', "取出", 'village_take_', med_font, small_font,
            right_rect, (255, 200, 120))

        self.draw_footer_hint("[鼠标] 存入/取出物品  [ESC] 返回村庄", theme.MUTED_FG)
        self.draw_close_button('close_village_storage')
