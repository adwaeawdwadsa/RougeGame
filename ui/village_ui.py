# -*- coding: utf-8 -*-
"""村庄/据点系统界面：旅店休息、悬赏任务、仓库与设施快捷入口。"""

import pygame

from settings import COLORS
from utils import get_font, wrap_text, get_ui_scale
from . import get_npc_image


RARITY_COLORS = {
    'common': (200, 200, 200),
    'uncommon': (120, 220, 120),
    'rare': (100, 160, 255),
    'epic': (200, 120, 255),
    'legendary': (255, 180, 60),
    'divine': (255, 90, 90),
}


class VillageUIMixin:
    def _draw_village_button(self, rect, text, action, font, enabled=True, color=(140, 220, 160)):
        mouse = pygame.mouse.get_pos()
        hover = enabled and rect.collidepoint(mouse)
        bg = (48, 44, 72) if enabled else (30, 28, 42)
        border = color if enabled else (80, 80, 92)
        if hover:
            bg = (70, 64, 102)
        pygame.draw.rect(self.screen, bg, rect, border_radius=5)
        pygame.draw.rect(self.screen, border, rect, 1, border_radius=5)
        txt_color = color if enabled else (120, 120, 130)
        surf = font.render(text, True, txt_color)
        self.screen.blit(surf, surf.get_rect(center=rect.center))
        if enabled:
            self.buttons.append({'action': action, 'rect': rect})

    def draw_village_screen(self, game_state):
        """村庄据点主界面: 2列x3行设施卡片。"""
        self.overlay.set_alpha(205)
        self.overlay.fill((14, 16, 26))
        self.screen.blit(self.overlay, (0, 0))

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

        title_surf = title_font.render("村庄据点", True, COLORS['GOLD'])
        self.screen.blit(title_surf, title_surf.get_rect(center=(self.width // 2, int(self.height * 0.06))))

        info = (f"第 {floor} 层    金币 {gold}    HP {player.hp}/{player.max_hp}    "
                f"MP {player.mp}/{player.max_mp}    仓库 {len(storage)} 件")
        info_surf = med_font.render(info, True, COLORS['LIGHT_GRAY'])
        self.screen.blit(info_surf, info_surf.get_rect(center=(self.width // 2, int(self.height * 0.108))))

        notice = getattr(game_state, 'village_notice_text', '')
        if notice:
            color = getattr(game_state, 'village_notice_color', COLORS['WHITE'])
            notice_surf = small_font.render(notice, True, color)
            self.screen.blit(notice_surf, notice_surf.get_rect(center=(self.width // 2, int(self.height * 0.14))))

        q_target = max(1, int(quest.get('target_kills', 5) or 5))
        q_kills = int(quest.get('kills', 0) or 0)
        q_ready = q_kills >= q_target
        q_desc = f"击杀任意敌人 {min(q_kills, q_target)}/{q_target}，奖励 {quest.get('reward_gold', 0)} 金币 + {quest.get('reward_shards', 0)} 符文碎片"
        if q_ready:
            q_desc = f"悬赏已完成！奖励 {quest.get('reward_gold', 0)} 金币 + {quest.get('reward_shards', 0)} 符文碎片"

        facilities = [
            {
                'title': '旅店休息', 'color': (120, 220, 160),
                'desc': f"花费 {rest_cost} 金币，恢复全部 HP/MP 并清除负面状态",
                'btn': f"休息 ({rest_cost}金)", 'action': 'village_rest',
                'enabled': gold >= rest_cost,
            },
            {
                'title': '悬赏任务', 'color': (255, 200, 100),
                'desc': q_desc,
                'btn': '领取奖励' if q_ready else f"进行中 {q_kills}/{q_target}",
                'action': 'village_claim_quest', 'enabled': q_ready,
            },
            {
                'title': '村庄仓库', 'color': (150, 180, 255),
                'desc': f"背包 {len(inventory)} 件，仓库 {len(storage)} 件；可存入或取出物品",
                'btn': '打开仓库', 'action': 'village_open_storage', 'enabled': True,
            },
            {
                'title': '杂货商店', 'color': (255, 180, 80),
                'desc': "购买装备、药水与消耗品，或查看拍卖行与黑市",
                'btn': '前往商店', 'action': 'village_goto_shop', 'enabled': True,
            },
            {
                'title': '铁匠铺', 'color': (220, 150, 100),
                'desc': "锻造、强化装备，或使用神铸精粹打造神品装备",
                'btn': '前往锻造', 'action': 'village_goto_crafting', 'enabled': True,
            },
            {
                'title': '符文工坊', 'color': (190, 140, 255),
                'desc': "强化、分解、合成符文，配置 6 个符文槽与共鸣",
                'btn': '前往符文', 'action': 'village_goto_runes', 'enabled': True,
            },
        ]

        # 星轨先知 NPC 横幅（位于设施网格上方）
        scale = get_ui_scale()
        npc_bar_x = int(self.width * 0.04)
        npc_bar_w = int(self.width * 0.92)
        npc_bar_y = int(self.height * 0.158)
        npc_bar_h = max(int(46 * scale), int(self.height * 0.078))
        npc_rect = pygame.Rect(npc_bar_x, npc_bar_y, npc_bar_w, npc_bar_h)
        npc_hover = npc_rect.collidepoint(pygame.mouse.get_pos())
        pygame.draw.rect(self.screen, (28, 24, 52), npc_rect, border_radius=8)
        pygame.draw.rect(self.screen, (210, 180, 255) if npc_hover else (130, 110, 190), npc_rect,
                         2 if npc_hover else 1, border_radius=8)
        portrait_size = npc_bar_h - int(8 * scale)
        portrait_rect = pygame.Rect(npc_rect.x + int(8 * scale), npc_rect.y + int(4 * scale),
                                    portrait_size, portrait_size)
        npc_img = get_npc_image('063_card_0.png')
        if npc_img:
            self.blit_contained(npc_img, portrait_rect, smooth=True)
        text_x = portrait_rect.right + int(10 * scale)
        npc_name_surf = med_font.render("星轨先知 · 奥瑞恩", True, (220, 195, 255))
        self.screen.blit(npc_name_surf, (text_x, npc_rect.y + int(5 * scale)))
        blessing = getattr(player, 'npc_blessing', None)
        if isinstance(blessing, dict):
            left = int(blessing.get('battles_left', 0) or 0)
            npc_desc = f"星辉祝福：{blessing.get('name', '星辉')}（剩余 {left} 场战斗）"
            desc_color = (255, 220, 150)
        else:
            npc_desc = "星轨的低语者，可聆听预言或进行星轨占卜，获得持续 3 场战斗的星辉祝福。"
            desc_color = (190, 190, 215)
        npc_btn_w = max(int(96 * scale), small_font.size("对话")[0] + int(32 * scale))
        npc_btn_h = max(int(30 * scale), small_font.get_height() + int(10 * scale))
        npc_btn_rect = pygame.Rect(npc_rect.right - npc_btn_w - int(10 * scale),
                                   npc_rect.centery - npc_btn_h // 2, npc_btn_w, npc_btn_h)
        desc_max_w = npc_btn_rect.x - text_x - int(10 * scale)
        npc_desc_surf = small_font.render(npc_desc, True, desc_color)
        if npc_desc_surf.get_width() > desc_max_w:
            trunc = npc_desc
            while trunc and small_font.size(trunc + '…')[0] > desc_max_w:
                trunc = trunc[:-1]
            npc_desc_surf = small_font.render((trunc + '…') if trunc else '…', True, desc_color)
        self.screen.blit(npc_desc_surf, (text_x, npc_rect.y + int(7 * scale) + npc_name_surf.get_height()))
        self._draw_village_button(npc_btn_rect, "对话", 'npc_open_dialogue', small_font,
                                  enabled=True, color=(210, 180, 255))

        top_y = npc_rect.bottom + int(self.height * 0.018)
        bottom_y = int(self.height * 0.895)
        gap_x = int(self.width * 0.025)
        gap_y = int(self.height * 0.02)
        card_w = (int(self.width * 0.92) - gap_x) // 2
        card_h = (bottom_y - top_y - gap_y * 2) // 3
        start_x = (self.width - (card_w * 2 + gap_x)) // 2
        btn_h = max(int(small_font.get_height() * 1.35), int(24 * get_ui_scale()))

        for idx, fac in enumerate(facilities):
            row, col = divmod(idx, 2)
            rect = pygame.Rect(start_x + col * (card_w + gap_x), top_y + row * (card_h + gap_y),
                               card_w, card_h)
            hover = rect.collidepoint(pygame.mouse.get_pos())
            pygame.draw.rect(self.screen, (30, 28, 46), rect, border_radius=8)
            pygame.draw.rect(self.screen, fac['color'] if hover else (90, 86, 120), rect,
                             2 if hover else 1, border_radius=8)
            # 标题
            title_s = med_font.render(fac['title'], True, fac['color'])
            self.screen.blit(title_s, (rect.x + 12, rect.y + 8))
            # 描述(最多两行)
            desc_lines = wrap_text(fac['desc'], small_font, rect.width - 24)[:2]
            for li, line in enumerate(desc_lines):
                self.screen.blit(small_font.render(line, True, COLORS['LIGHT_GRAY']),
                                 (rect.x + 12, rect.y + 12 + med_font.get_height() + li * (small_font.get_height() - 1)))
            # 操作按钮
            btn_rect = pygame.Rect(rect.x + 12, rect.bottom - btn_h - 10,
                                   min(int(rect.width * 0.5), 180), btn_h)
            self._draw_village_button(btn_rect, fac['btn'], fac['action'], small_font,
                                      enabled=fac['enabled'], color=fac['color'])

        self.draw_footer_hint("[鼠标] 选择设施  [N/ESC] 返回探索", COLORS['WHITE'])
        self.draw_close_button('close_village')

    def _draw_storage_panel(self, game_state, title, entries, page, page_attr,
                            button_text, action_prefix, font, small_font, rect, accent):
        """绘制单侧仓库面板: 物品列表 + 翻页。entries 为 [(原索引, item)]。"""
        pygame.draw.rect(self.screen, (24, 22, 38), rect, border_radius=8)
        pygame.draw.rect(self.screen, (90, 86, 120), rect, 1, border_radius=8)
        self.screen.blit(font.render(title, True, accent), (rect.x + 10, rect.y + 6))

        per_page = 6
        total = len(entries)
        total_pages = max(1, (total + per_page - 1) // per_page)
        page = max(0, min(total_pages - 1, int(page or 0)))
        setattr(game_state, page_attr, page)

        list_top = rect.y + 8 + font.get_height() + 4
        pager_h = small_font.get_height() + 8
        list_bottom = rect.bottom - pager_h - 8
        row_h = max(24, (list_bottom - list_top) // per_page)
        btn_w = max(int(small_font.size(button_text)[0]) + 16, int(58 * get_ui_scale()))
        btn_h = min(row_h - 4, small_font.get_height() + 8)

        if total == 0:
            empty = small_font.render("暂无物品", True, (140, 140, 155))
            self.screen.blit(empty, empty.get_rect(center=(rect.centerx, (list_top + list_bottom) // 2)))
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

        # 翻页控件
        pager_y = rect.bottom - pager_h - 2
        page_surf = small_font.render(f"第 {page + 1}/{total_pages} 页", True, COLORS['LIGHT_GRAY'])
        self.screen.blit(page_surf, page_surf.get_rect(center=(rect.centerx, pager_y + pager_h // 2 - 2)))
        prev_rect = pygame.Rect(rect.x + 10, pager_y, max(56, small_font.size("上一页")[0] + 16), pager_h - 2)
        next_rect = pygame.Rect(rect.right - prev_rect.width - 10, pager_y, prev_rect.width, pager_h - 2)
        self._draw_village_button(prev_rect, "上一页", f"{page_attr}_prev", small_font,
                                  enabled=page > 0, color=(150, 180, 255))
        self._draw_village_button(next_rect, "下一页", f"{page_attr}_next", small_font,
                                  enabled=page < total_pages - 1, color=(150, 180, 255))

    def draw_village_storage_screen(self, game_state):
        """村庄仓库界面: 左侧背包存入, 右侧仓库取出。"""
        self.overlay.set_alpha(205)
        self.overlay.fill((14, 16, 26))
        self.screen.blit(self.overlay, (0, 0))

        title_font = get_font('TITLE')
        med_font = get_font('MEDIUM')
        small_font = get_font('SMALL')
        player = game_state.player
        if player is None:
            return
        inventory = list(getattr(player, 'inventory', None) or [])
        storage = list(getattr(player, 'storage', None) or [])

        title_surf = title_font.render("村庄仓库", True, COLORS['GOLD'])
        self.screen.blit(title_surf, title_surf.get_rect(center=(self.width // 2, int(self.height * 0.055))))
        info_surf = med_font.render(
            f"背包 {len(inventory)} 件    仓库 {len(storage)} 件    金币 {player.gold}",
            True, COLORS['LIGHT_GRAY'])
        self.screen.blit(info_surf, info_surf.get_rect(center=(self.width // 2, int(self.height * 0.10))))

        notice = getattr(game_state, 'village_notice_text', '')
        if notice:
            color = getattr(game_state, 'village_notice_color', COLORS['WHITE'])
            notice_surf = small_font.render(notice, True, color)
            self.screen.blit(notice_surf, notice_surf.get_rect(center=(self.width // 2, int(self.height * 0.132))))

        top_y = int(self.height * 0.155)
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

        self.draw_footer_hint("[鼠标] 存入/取出物品  [ESC] 返回村庄", COLORS['WHITE'])
        self.draw_close_button('close_village_storage')
