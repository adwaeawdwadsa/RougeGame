# menu_ui.py
import pygame
import os
import math
from settings import *
from utils import get_font, draw_health_bar, wrap_text, get_ui_scale
from resources import resource_manager, scale_contain
from character import CLASSES
from . import get_class_image
from . import theme

_class_select_art_cache = {}


def _get_class_select_art():
    """职业选择界面旧版素材兜底(懒加载并缓存): 立绘卡片底图、竖向装饰条。"""
    if _class_select_art_cache:
        return _class_select_art_cache
    ui_dir = os.path.join(PATHS['IMAGES'], 'ui')

    def _load(rel):
        path = os.path.join(ui_dir, rel)
        if not os.path.exists(path):
            return None
        try:
            return pygame.image.load(path).convert_alpha()
        except Exception:
            return None

    _class_select_art_cache['card_bg'] = _load(os.path.join('panels', '00380.BMP'))
    _class_select_art_cache['divider'] = _load(os.path.join('frames', '00500.png'))
    return _class_select_art_cache


class MenuUIMixin:
    def draw_game_over(self, game_state):
        """绘制游戏结束画面"""
        theme.draw_page_backdrop(self.screen, self.overlay, self.width, self.height,
                                 tint=(18, 10, 14), alpha=234, glow=(150, 60, 70), glow_alpha=30)

        scale = get_ui_scale()
        panel_width = int(self.width * 0.35)
        panel_height = int(self.height * 0.50)
        panel_x = self.width // 2 - panel_width // 2
        panel_y = self.height // 2 - panel_height // 2
        panel_rect = pygame.Rect(panel_x, panel_y, panel_width, panel_height)
        theme.draw_dialog(self.screen, panel_rect, accent=theme.DESTRUCTIVE, scale=scale)

        title_font = get_font('TITLE')
        title_surf = title_font.render("游戏结束", True, theme.DESTRUCTIVE)
        theme.draw_title(self.screen, title_surf, (self.width // 2, panel_y + int(panel_height * 0.10)),
                         icon=getattr(self, 'explore_icons', {}).get('gameover'), scale=scale)

        font = get_font('MEDIUM')
        small_font = get_font('SMALL')
        tiny_font = get_font('TINY')

        # 2x2 统计卡片，与主题组件保持一致
        stats_y = panel_y + int(panel_height * 0.20)
        tile_pad_x = int(panel_width * 0.07)
        tile_gap = int(12 * scale)
        tile_w = (panel_width - tile_pad_x * 2 - tile_gap) // 2
        tile_h = int(50 * scale)
        stat_items = [
            ('击败敌人', str(game_state.total_kills), theme.FOREGROUND),
            ('获得金币', str(game_state.total_gold), theme.GOLD),
            ('到达层数', str(game_state.dungeon_floor), theme.INFO),
            ('角色等级', str(game_state.player.level), theme.SUCCESS),
        ]
        for idx, (label, value, color) in enumerate(stat_items):
            col, row = idx % 2, idx // 2
            tile_rect = pygame.Rect(panel_x + tile_pad_x + col * (tile_w + tile_gap),
                                    stats_y + row * (tile_h + tile_gap), tile_w, tile_h)
            theme.draw_card(self.screen, tile_rect, fill=theme.CARD_ELEVATED, border=theme.BORDER,
                            radius_px=theme.RADIUS_MD, shadow=False, scale=scale)
            label_surf = tiny_font.render(label, True, theme.MUTED_FG)
            value_surf = font.render(value, True, color)
            self.screen.blit(label_surf, label_surf.get_rect(
                midleft=(tile_rect.x + int(12 * scale), tile_rect.centery)))
            self.screen.blit(value_surf, value_surf.get_rect(
                midright=(tile_rect.right - int(12 * scale), tile_rect.centery)))
        stats_y += 2 * tile_h + tile_gap + int(8 * scale)
        text_x = panel_x + int(panel_width * 0.12)
        line_step = small_font.get_height() + 6

        try:
            from rebirth import can_rebirth, calculate_rebirth_points
            if can_rebirth(game_state):
                points = calculate_rebirth_points(game_state)
                rebirth_surf = small_font.render(f"[T] 转生（获得 {points} 转生点）", True, theme.WARNING)
                self.screen.blit(rebirth_surf, (text_x, stats_y))
                stats_y += line_step
        except Exception:
            pass

        if game_state.game_mode != 'normal':
            try:
                from game_modes import GameRecordManager, calculate_score
                rm = GameRecordManager.get()
                if game_state.game_mode == 'endless':
                    rec = rm.get_endless_records()
                    rec_surf = small_font.render(f"无尽记录: 最高{rec.get('max_floor', 0)}层 | 最高击杀{rec.get('max_kills', 0)}", True, theme.GOLD)
                    self.screen.blit(rec_surf, (text_x, stats_y))
                    stats_y += line_step
                elif game_state.game_mode == 'daily':
                    score = calculate_score(game_state)
                    dc = rm.get_daily_challenge()
                    score_surf = small_font.render(f"本次分数: {score} | 最佳: {dc.get('best_score', 0)}", True, theme.INFO)
                    self.screen.blit(score_surf, (text_x, stats_y))
                    stats_y += line_step
                elif game_state.game_mode == 'chaos':
                    rec = rm.get_chaos_records()
                    rec_surf = small_font.render(f"混沌记录: 最高{rec.get('max_floor', 0)}层 | 本次到达{game_state.dungeon_floor}层", True, theme.PURPLE)
                    self.screen.blit(rec_surf, (text_x, stats_y))
                    stats_y += line_step
                elif game_state.game_mode == 'weekly':
                    wc = rm.get_weekly_challenge()
                    score = calculate_score(game_state)
                    rec_surf = small_font.render(f"本周分数: {score} | 最佳: {wc.get('best_score', 0)}", True, theme.INFO)
                    self.screen.blit(rec_surf, (text_x, stats_y))
                    stats_y += line_step
                elif game_state.game_mode == 'boss_rush':
                    from endgame import format_boss_rush_time, get_boss_rush_elapsed
                    br = rm.get_boss_rush_records()
                    rec_surf = small_font.render(
                        f"试炼塔: 击败{game_state.boss_rush_clears}位 | 用时{format_boss_rush_time(get_boss_rush_elapsed(game_state))}"
                        f" | 最佳{br.get('best_score', 0)}", True, theme.GOLD)
                    self.screen.blit(rec_surf, (text_x, stats_y))
                    stats_y += line_step
            except Exception:
                pass

        btn_height = int(self.height * 0.06)
        btn_y = max(stats_y + int(12 * scale), panel_y + panel_height - int(panel_height * 0.16))
        btn_width = int(panel_width * 0.55)
        btn_x = self.width // 2 - btn_width // 2
        restart_rect_box = pygame.Rect(btn_x, btn_y, btn_width, btn_height)
        theme.draw_button(self.screen, restart_rect_box, "[R] 重新开始", font,
                          variant='default', hover=restart_rect_box.collidepoint(pygame.mouse.get_pos()),
                          radius_px=theme.RADIUS_MD, scale=scale, shadow=True)
        self.buttons.append({
            'action': 'game_restart',
            'rect': restart_rect_box,
        })

    def draw_class_select(self, selected_index, game_state=None):
        """绘制职业选择界面(未解锁职业灰显并标注, 不可选择)"""
        theme.draw_page_backdrop(self.screen, self.overlay, self.width, self.height,
                                 tint=(24, 18, 13), alpha=236, glow=(96, 78, 190), glow_alpha=32)

        title_font = get_font('TITLE')
        font = get_font('MEDIUM')
        small_font = get_font('SMALL')
        scale = get_ui_scale()

        title_surf = title_font.render("选择你的职业", True, theme.FOREGROUND)
        title_rect = theme.draw_title(self.screen, title_surf, (self.width // 2, int(self.height * 0.07)),
                                      icon=getattr(self, 'explore_icons', {}).get('class_advance'), scale=scale)
        line_w = max(int(54 * scale), title_rect.width // 3)
        line_rect = pygame.Rect(0, 0, line_w, max(2, int(3 * scale)))
        line_rect.center = (self.width // 2, title_rect.bottom + int(5 * scale))
        pygame.draw.rect(self.screen, theme.PRIMARY, line_rect, border_radius=line_rect.height // 2)

        # 左列宽度按最长职业名自适应(含按钮端帽与内边距), 避免长职业名按钮回退纯色
        max_name_w = max(font.size(c['name'])[0] for c in CLASSES.values())
        left_width = max(int(self.width * 0.16), max_name_w + int(80 * scale))
        middle_width = int(self.width * 0.33)
        total_height = int(self.height * 0.75)

        panel_y = self.height // 2 - total_height // 2

        left_x = int(self.width * 0.02)
        gap_x = int(self.width * 0.02)
        middle_x = left_x + left_width + gap_x
        right_x = middle_x + middle_width + gap_x
        right_width = int(self.width * 0.98) - right_x

        class_keys = list(CLASSES.keys())
        art = _get_class_select_art()

        from rebirth import is_class_unlocked, get_class_unlock_info
        btn_height = int(total_height / len(class_keys)) - 10
        btn_spacing = 10

        for i, key in enumerate(class_keys):
            class_data = CLASSES[key]
            btn_y = panel_y + i * (btn_height + btn_spacing)

            unlocked = is_class_unlocked(game_state, key) if game_state is not None else True
            is_selected = (i == selected_index) and unlocked

            # 未解锁职业不注册点击按钮, 避免鼠标选中
            if unlocked:
                self.buttons.append({
                    'action': f'class_select_{key}',
                    'rect': pygame.Rect(left_x, btn_y, left_width, btn_height),
                })

            btn_rect = pygame.Rect(left_x, btn_y, left_width, btn_height)
            if unlocked:
                # 统一使用主题贴图按钮: 选中为橙金主按钮+选中环, 未选中为灰铜次按钮
                theme.draw_button(self.screen, btn_rect, class_data['name'], font,
                                  variant='default' if is_selected else 'secondary',
                                  selected=is_selected,
                                  hover=btn_rect.collidepoint(pygame.mouse.get_pos()),
                                  radius_px=theme.RADIUS_MD, scale=scale, shadow=is_selected)
            else:
                # 未解锁职业: 禁用态贴图按钮 + 灰显名称 + 未解锁徽标
                theme.draw_button(self.screen, btn_rect, '', font, variant='secondary',
                                  enabled=False, radius_px=theme.RADIUS_MD, scale=scale)
                name_surf = font.render(class_data['name'], True, theme.MUTED_FG)
                name_rect = name_surf.get_rect(center=(left_x + left_width // 2,
                                                       btn_y + btn_height // 2 - small_font.get_height() // 2 - 2))
                self.screen.blit(name_surf, name_rect)
                theme.draw_badge(self.screen,
                                 (left_x + left_width // 2,
                                  name_rect.bottom + small_font.get_height() // 2 + 2),
                                 "未解锁", variant='destructive', font=small_font,
                                 anchor='center', padding=6)

        middle_rect = pygame.Rect(middle_x, panel_y, middle_width, total_height)
        card_edge = theme.texture_pad(middle_rect, 'dialog')
        if not theme.draw_texture(self.screen, middle_rect, 'dialog'):
            card_bg = art.get('card_bg')
            if card_bg is not None:
                card_surf = pygame.transform.smoothscale(card_bg, (middle_width, total_height))
                self.screen.blit(card_surf, middle_rect.topleft)
                card_edge = int(middle_width * 0.08)
            else:
                theme.draw_card(self.screen, middle_rect, accent=theme.PRIMARY, radius_px=theme.RADIUS_LG)
                card_edge = int(12 * scale)

        if selected_index >= 0 and selected_index < len(class_keys):
            selected_key = class_keys[selected_index]
            class_data = CLASSES[selected_key]
            char_image = get_class_image(selected_key)
            # 底部名牌: 与左侧选中按钮呼应的橙金主题按钮贴图, 内容避开雕花边框
            # 高度需大于九宫格上下端帽之和并给标题留边距, 否则贴图被压扁成细条
            plate_w = int(middle_width * 0.70)
            plate_h = title_font.get_height() + int(24 * scale)
            plate_rect = pygame.Rect(0, 0, plate_w, plate_h)
            plate_rect.center = (middle_x + middle_width // 2,
                                 panel_y + total_height - card_edge - plate_h // 2 - int(8 * scale))
            if char_image:
                inset = max(card_edge, int(10 * scale)) + int(6 * scale)
                char_top = panel_y + inset
                char_bottom = plate_rect.top - int(10 * scale)
                char_box = pygame.Rect(middle_x + inset, char_top,
                                       max(40, middle_width - inset * 2),
                                       max(40, char_bottom - char_top))
                self.blit_contained(char_image, char_box, smooth=True)
            theme.draw_button(self.screen, plate_rect, class_data['name'], title_font,
                              variant='default', radius_px=theme.RADIUS_MD, scale=scale, shadow=True)

        # 列间竖向装饰条(UI 素材边框条)
        divider = art.get('divider')
        if divider is not None:
            div_w = max(8, int(12 * scale))
            div_h = int(total_height * 0.78)
            div_y = panel_y + (total_height - div_h) // 2
            div_surf = pygame.transform.scale(divider, (div_w, div_h))
            for gap_center in (left_x + left_width + int(self.width * 0.01),
                               middle_x + middle_width + int(self.width * 0.01)):
                self.screen.blit(div_surf, (gap_center - div_w // 2, div_y))

        right_rect = pygame.Rect(right_x, panel_y, right_width, total_height)
        theme.draw_card(self.screen, right_rect, accent=theme.GOLD, radius_px=theme.RADIUS_LG)
        # 内边距叠加贴图面板的九宫格边框厚度, 避免徽记/文本/属性卡压在雕花边框上
        pad = int(24 * scale) + theme.texture_pad(right_rect, 'panel')

        if selected_index >= 0 and selected_index < len(class_keys):
            selected_key = class_keys[selected_index]
            class_data = CLASSES[selected_key]
            selected_unlocked = is_class_unlocked(game_state, selected_key) if game_state is not None else True
            if not selected_unlocked:
                # 选中未解锁职业时右侧只显示解锁条件
                unlock = get_class_unlock_info(selected_key)
                need = unlock['count'] if unlock else 2
                emblem_d = int(46 * scale)
                emblem_center = (right_x + pad + emblem_d // 2, panel_y + pad + emblem_d // 2)
                pygame.draw.circle(self.screen, theme.CARD_ELEVATED, emblem_center, emblem_d // 2)
                pygame.draw.circle(self.screen, theme.MUTED_FG, emblem_center, emblem_d // 2, max(2, int(2 * scale)))
                emblem_surf = title_font.render(class_data.get('icon', '?'), True, theme.MUTED_FG)
                self.screen.blit(emblem_surf, emblem_surf.get_rect(center=emblem_center))
                lock_name = title_font.render(class_data['name'], True, theme.MUTED_FG)
                lock_name_rect = lock_name.get_rect(
                    midleft=(right_x + pad + emblem_d + int(14 * scale), emblem_center[1]))
                self.screen.blit(lock_name, lock_name_rect)
                theme.draw_badge(self.screen, (lock_name_rect.right + int(10 * scale), emblem_center[1]),
                                 "未解锁", variant='destructive', font=small_font, anchor='midleft', padding=8)
                lock_y = emblem_center[1] + emblem_d // 2 + int(14 * scale)
                for line in ("该职业尚未解锁", f"需要完成 {need} 次转生后解锁"):
                    lock_surf = small_font.render(line, True, theme.MUTED_FG)
                    self.screen.blit(lock_surf, (right_x + pad, lock_y))
                    lock_y += small_font.get_height() + int(6 * scale)
                hint_surf = font.render("[↑↓] 选择职业  [Enter] 确认", True, theme.MUTED_FG)
                hint_rect = hint_surf.get_rect(center=(self.width // 2, self.height - int(self.height * 0.06)))
                self.screen.blit(hint_surf, hint_rect)
                return

            # 职业徽记 + 名称
            emblem_d = int(46 * scale)
            emblem_center = (right_x + pad + emblem_d // 2, panel_y + pad + emblem_d // 2)
            pygame.draw.circle(self.screen, theme.CARD_ELEVATED, emblem_center, emblem_d // 2)
            pygame.draw.circle(self.screen, theme.GOLD, emblem_center, emblem_d // 2, max(2, int(2 * scale)))
            emblem_surf = title_font.render(class_data.get('icon', '战'), True, theme.GOLD)
            self.screen.blit(emblem_surf, emblem_surf.get_rect(center=emblem_center))
            name_surf = title_font.render(class_data['name'], True, theme.GOLD)
            name_rect = name_surf.get_rect(
                midleft=(right_x + pad + emblem_d + int(14 * scale), emblem_center[1]))
            self.screen.blit(name_surf, name_rect)

            desc_lines = wrap_text(class_data['description'], small_font, right_width - pad * 2)
            desc_y = emblem_center[1] + emblem_d // 2 + int(12 * scale)
            for line in desc_lines:
                desc_surf = small_font.render(line, True, theme.FOREGROUND)
                self.screen.blit(desc_surf, (right_x + pad, desc_y))
                desc_y += small_font.get_height() + int(4 * scale)

            # 基础属性: 2 列统计卡片
            stats_y = theme.draw_section_header(
                self.screen, right_x + pad, desc_y + int(10 * scale), "基础属性", font,
                accent=theme.GOLD, divider_width=right_width - pad * 2)
            stats_y += int(10 * scale)
            stats = class_data['stats']
            stats_items = [
                ('最大生命', str(stats['max_hp']), theme.SUCCESS),
                ('最大魔力', str(stats['max_mp']), theme.INFO),
                ('攻击力', str(stats['attack']), theme.DESTRUCTIVE),
                ('防御力', str(stats['defense']), theme.WARNING),
                ('速度', str(stats['speed']), theme.RING),
            ]
            tile_gap = int(10 * scale)
            tile_w = (right_width - pad * 2 - tile_gap) // 2
            tile_h = int(44 * scale)
            for i, (label, value, color) in enumerate(stats_items):
                col, row = i % 2, i // 2
                tile_rect = pygame.Rect(right_x + pad + col * (tile_w + tile_gap),
                                        stats_y + row * (tile_h + tile_gap), tile_w, tile_h)
                theme.draw_card(self.screen, tile_rect, fill=theme.CARD_ELEVATED, border=theme.BORDER,
                                radius_px=theme.RADIUS_MD, shadow=False, scale=scale)
                label_surf = small_font.render(label, True, theme.MUTED_FG)
                value_surf = font.render(value, True, color)
                self.screen.blit(label_surf, label_surf.get_rect(
                    midleft=(tile_rect.x + int(12 * scale), tile_rect.centery)))
                self.screen.blit(value_surf, value_surf.get_rect(
                    midright=(tile_rect.right - int(12 * scale), tile_rect.centery)))

        hint_surf = font.render("[↑↓] 选择职业  [Enter] 确认", True, theme.MUTED_FG)
        hint_rect = hint_surf.get_rect(center=(self.width // 2, self.height - int(self.height * 0.06)))
        self.screen.blit(hint_surf, hint_rect)

    def _draw_boss_rush_result(self, game_state):
        """绘制试炼塔（BOSS Rush）通关结算界面"""
        from endgame import (BOSS_RUSH_TOTAL, calculate_boss_rush_score,
                             format_boss_rush_time, get_boss_rush_elapsed)
        scale = get_ui_scale()
        theme.draw_page_backdrop(self.screen, self.overlay, self.width, self.height,
                                 tint=(24, 14, 10), alpha=230, glow=(210, 140, 60), glow_alpha=34)
        panel_rect = pygame.Rect(int(self.width * 0.10), int(self.height * 0.08),
                                 int(self.width * 0.80), int(self.height * 0.84))
        theme.draw_card(self.screen, panel_rect, accent=theme.GOLD, radius_px=theme.RADIUS_XL)
        title_font = get_font('TITLE')
        font = get_font('MEDIUM')
        small_font = get_font('SMALL')

        title_surf = title_font.render("试炼塔 · 全首领制霸", True, (255, 220, 140))
        self.screen.blit(title_surf, title_surf.get_rect(center=(self.width // 2, int(self.height * 0.175))))
        theme.draw_badge(self.screen, (self.width // 2, int(self.height * 0.24)),
                         "★ 试炼塔通关 ★", variant='gold', font=font, anchor='center', padding=13)

        elapsed = getattr(game_state, '_boss_rush_finish_time', None)
        if elapsed is None:
            elapsed = get_boss_rush_elapsed(game_state)
        clears = int(getattr(game_state, 'boss_rush_clears', 0) or 0)
        damage = int(getattr(game_state, 'boss_rush_damage_taken', 0) or 0)
        score = int(getattr(game_state, '_boss_rush_score', 0) or 0)
        if not score:
            score = calculate_boss_rush_score(clears, elapsed, damage)
        try:
            from game_modes import GameRecordManager
            best = GameRecordManager.get().get_boss_rush_records().get('best_score', 0)
        except Exception:
            best = 0
        lines = [
            f"击败首领：{clears} / {BOSS_RUSH_TOTAL}",
            f"挑战用时：{format_boss_rush_time(elapsed)}",
            f"累计承伤：{damage}",
            f"本次评分：{score}",
            f"历史最佳：{best}",
        ]
        y = int(self.height * 0.34)
        for text in lines:
            surf = font.render(text, True, (255, 235, 190))
            self.screen.blit(surf, surf.get_rect(center=(self.width // 2, y)))
            y += int(self.height * 0.075)

        btn_width = int(self.width * 0.24)
        btn_height = int(self.height * 0.07)
        btn_rect = pygame.Rect(self.width // 2 - btn_width // 2, int(self.height * 0.74), btn_width, btn_height)
        self.buttons.append({'action': 'ending_continue', 'rect': btn_rect})
        theme.draw_button(self.screen, btn_rect, "返回冒险", font, variant='default',
                          hover=btn_rect.collidepoint(pygame.mouse.get_pos()),
                          radius_px=theme.RADIUS_MD, shadow=True)
        # 提示行放在面板内框底部, 避免压住雕花下边框
        edge_pad = theme.texture_pad(panel_rect, 'panel')
        hint_surf = small_font.render("[Enter / 空格] 返回冒险", True, theme.MUTED_FG)
        self.screen.blit(hint_surf, hint_surf.get_rect(
            center=(self.width // 2, panel_rect.bottom - edge_pad - int(12 * scale))))

    def draw_ending(self, game_state):
        """绘制通关结局/真结局/深渊结局/试炼塔结算界面"""
        from data.classes import CLASSES
        scale = get_ui_scale()

        ending_type = getattr(game_state, 'ending_type', None)
        is_true = (ending_type == 'true')
        is_abyss = (ending_type == 'abyss')
        is_boss_rush = (ending_type == 'boss_rush')
        if is_boss_rush:
            self._draw_boss_rush_result(game_state)
            return
        theme.draw_page_backdrop(self.screen, self.overlay, self.width, self.height,
                                 tint=(40, 26, 12) if is_true else ((38, 18, 14) if is_abyss else (24, 18, 13)),
                                 alpha=226,
                                 glow=(180, 140, 70) if is_true else ((190, 80, 220) if is_abyss else (96, 78, 190)),
                                 glow_alpha=36)

        border_color = theme.GOLD if is_true else ((200, 110, 240) if is_abyss else theme.PRIMARY)
        panel_rect = pygame.Rect(int(self.width * 0.06), int(self.height * 0.06),
                                 self.width - int(self.width * 0.12), self.height - int(self.height * 0.12))
        theme.draw_card(self.screen, panel_rect, accent=border_color, radius_px=theme.RADIUS_XL)

        title_font = get_font('TITLE')
        font = get_font('MEDIUM')
        small_font = get_font('SMALL')

        if is_abyss:
            title_text = "深渊结局 · 奈落之底"
            title_color = (255, 170, 230)
        elif is_true:
            title_text = "真结局 · 轮回的终章"
            title_color = (255, 230, 150)
        else:
            title_text = "通关结局 · 黎明之前"
            title_color = theme.GOLD
        title_surf = title_font.render(title_text, True, title_color)
        title_rect = theme.draw_title(self.screen, title_surf, (self.width // 2, int(self.height * 0.15)),
                                      icon=getattr(self, 'explore_icons', {}).get('ending'))

        if is_abyss:
            subtitle_text = "★ 深渊回廊已征服 ★"
        elif is_true:
            subtitle_text = "★ 真结局达成 ★"
        else:
            subtitle_text = "守关者已倒下，冒险暂告一段落"
        theme.draw_badge(self.screen, (self.width // 2, int(self.height * 0.22)), subtitle_text,
                         variant='gold' if (is_true or is_abyss) else 'secondary',
                         font=font, anchor='center', padding=13)

        if is_abyss:
            story = [
                "深渊主宰·奈落倒下的瞬间，回廊中回荡千年的低语终于停息。",
                "那些刻在墙上的名字逐一亮起微光，像是终于等到了有人替他们走完这条路。",
                "黑曜石巨门崩解，深渊的阴影褪去，你回头望向来时的阶梯。",
                "塔顶的晨光第一次照进回廊，你带着所有前人的记忆，继续向前。",
            ]
        elif is_true:
            story = [
                "当守关者倒下的那一刻，你听见了来自灵魂深处的回响——",
                "三度轮回的记忆如潮水般涌来：每一次倒下、每一次重生，都是你亲手写下的命运。",
                "地牢的尽头并非终点，而是轮回的起点。你终于明白，束缚这个世界的是古老的契约。",
                "你举起武器，将前世的执念化作光芒，斩断了循环的锁链。",
                "黎明破晓，地牢崩塌。这一次，你终于走出了轮回，迎向没有终点的自由。",
            ]
        else:
            story = [
                "你击败了盘踞地牢深处的守关者，地牢的阴霾暂时散去。",
                "勇者的名字被吟游诗人传唱，但关于地牢最深处的秘密，仍无人知晓……",
                "（据说，经历 3 次转生轮回的勇者，将窥见命运的真相。）",
            ]

        panel_width = int(self.width * 0.78)
        story_y = int(self.height * 0.29)
        max_lines = max(1, int(self.height * 0.42) // (font.get_height() + 8))
        drawn = 0
        line_color = (240, 230, 255) if (is_true or is_abyss) else COLORS['WHITE']
        for para in story:
            for line in wrap_text(para, font, panel_width):
                if drawn >= max_lines:
                    break
                line_surf = font.render(line, True, line_color)
                line_rect = line_surf.get_rect(center=(self.width // 2, story_y))
                self.screen.blit(line_surf, line_rect)
                story_y += font.get_height() + 8
                drawn += 1
            story_y += 6
            if drawn >= max_lines:
                break

        # 通关信息
        player = game_state.player
        class_key = getattr(player, 'char_class', 'warrior') if player else 'warrior'
        class_name = (player.get_class_display_name() if player is not None and hasattr(player, 'get_class_display_name')
                      else CLASSES.get(class_key, {}).get('name', class_key))
        info = f"通关层数: 第{game_state.dungeon_floor}层   职业: {class_name}   转生次数: {getattr(game_state, 'rebirth_count', 0)}"
        theme.draw_badge(self.screen, (self.width // 2, int(self.height * 0.73)), info,
                         variant='secondary', font=small_font, anchor='center', padding=12)

        # 继续按钮
        btn_width = int(self.width * 0.24)
        btn_height = int(self.height * 0.07)
        btn_x = self.width // 2 - btn_width // 2
        btn_y = int(self.height * 0.78)
        btn_rect = pygame.Rect(btn_x, btn_y, btn_width, btn_height)
        self.buttons.append({'action': 'ending_continue', 'rect': btn_rect})
        if self.button_bg:
            btn_scaled = pygame.transform.scale(self.button_bg, (btn_width, btn_height))
            btn_scaled.set_alpha(255)
            self.screen.blit(btn_scaled, (btn_x, btn_y))
            if btn_rect.collidepoint(pygame.mouse.get_pos()):
                hl = pygame.Surface((btn_width, btn_height), pygame.SRCALPHA)
                hl.fill((255, 236, 190, 36))
                self.screen.blit(hl, (btn_x, btn_y))
                pygame.draw.rect(self.screen, (255, 236, 180), btn_rect, 2,
                                 border_radius=theme.radius(theme.RADIUS_MD))
            btn_text = font.render("继续冒险", True, COLORS['GOLD'])
            self.screen.blit(btn_text, btn_text.get_rect(center=btn_rect.center))
        else:
            theme.draw_button(self.screen, btn_rect, "继续冒险", font, variant='default',
                              hover=btn_rect.collidepoint(pygame.mouse.get_pos()),
                              radius_px=theme.RADIUS_MD, shadow=True)

        # 提示行放在面板内框底部, 避免压住雕花下边框
        edge_pad = theme.texture_pad(panel_rect, 'panel')
        hint_surf = small_font.render("[Enter / 空格] 继续冒险", True, theme.MUTED_FG)
        hint_rect = hint_surf.get_rect(
            center=(self.width // 2, panel_rect.bottom - edge_pad - int(10 * scale)))
        self.screen.blit(hint_surf, hint_rect)

    def draw_pause_menu(self, game_state):
        """绘制ESC暂停菜单（按字体与窗口高度自适应布局，避免底部溢出）"""
        scale = get_ui_scale()
        theme.draw_page_backdrop(self.screen, self.overlay, self.width, self.height,
                                 tint=(24, 18, 13), alpha=206, glow=(96, 78, 190), glow_alpha=30)

        title_font = get_font('TITLE')
        option_font = get_font('LARGE')
        info_font = get_font('MEDIUM')
        small_font = get_font('SMALL')

        title_surf = title_font.render("游戏暂停", True, theme.FOREGROUND)
        title_rect = theme.draw_title(self.screen, title_surf, (self.width // 2, int(self.height * 0.075)),
                                      icon=getattr(self, 'explore_icons', {}).get('pause'), scale=scale)
        line_w = max(int(54 * scale), title_rect.width // 3)
        line_rect = pygame.Rect(0, 0, line_w, max(2, int(3 * scale)))
        line_rect.center = (self.width // 2, title_rect.bottom + int(6 * scale))
        pygame.draw.rect(self.screen, theme.GOLD, line_rect, border_radius=line_rect.height // 2)

        menu_options = [
            ('继续游戏', 'continue'),
            ('保存游戏', 'save'),
            ('读取游戏', 'load'),
            ('成就列表', 'achievement'),
            ('玩家状态', 'status'),
            ('玩家列表', 'player_list'),
            ('游戏设置', 'settings'),
            ('返回主菜单', 'main_menu'),
            ('退出游戏', 'quit'),
        ]

        menu_width = int(self.width * 0.3)
        menu_x = self.width // 2 - menu_width // 2
        menu_height = max(int(self.height * 0.058), option_font.get_height() + int(12 * scale))
        menu_gap = max(int(self.height * 0.011), int(6 * scale))

        # 底部区域: 提示行 + 信息面板, 自下而上定位, 保证不超出屏幕
        hint_text = "[↑↓] 选择  [Enter] 确认  [ESC] 返回"
        hint_h = small_font.get_height()
        hint_center_y = self.height - int(14 * scale) - hint_h // 2

        panel_width = int(self.width * 0.4)
        panel_height = max(int(self.height * 0.10),
                           info_font.get_height() + small_font.get_height() + int(24 * scale))
        panel_x = self.width // 2 - panel_width // 2
        panel_y = hint_center_y - hint_h // 2 - int(12 * scale) - panel_height

        # 菜单整体在标题与信息面板之间居中
        menu_total_h = len(menu_options) * menu_height + (len(menu_options) - 1) * menu_gap
        area_top = title_rect.bottom + int(10 * scale)
        area_bottom = panel_y - int(10 * scale)
        start_y = max(area_top, area_top + (area_bottom - area_top - menu_total_h) // 2)

        explore_icons = getattr(self, 'explore_icons', {})
        menu_icons = getattr(self, 'menu_icons', {})
        pause_icon_map = {
            'continue': explore_icons.get('explore'),
            'save': explore_icons.get('save'),
            'load': explore_icons.get('load'),
            'achievement': explore_icons.get('achievement'),
            'status': explore_icons.get('status'),
            'player_list': explore_icons.get('class_advance'),
            'settings': menu_icons.get('settings'),
            'main_menu': explore_icons.get('village'),
            'quit': menu_icons.get('endless'),
        }
        for i, (option_text, option_key) in enumerate(menu_options):
            y = start_y + i * (menu_height + menu_gap)
            is_selected = (i == game_state.pause_menu_selection)

            option_rect = pygame.Rect(menu_x, y, menu_width, menu_height)
            self.buttons.append({
                'action': f'pause_menu_{option_key}',
                'rect': option_rect,
            })

            theme.draw_button(self.screen, option_rect, option_text, option_font,
                              variant='default' if is_selected else 'secondary',
                              selected=is_selected,
                              hover=option_rect.collidepoint(pygame.mouse.get_pos()),
                              accent=theme.GOLD if is_selected else None,
                              radius_px=theme.RADIUS_MD, shadow=is_selected,
                              icon=pause_icon_map.get(option_key))

        if game_state.player:
            theme.draw_card(self.screen, pygame.Rect(panel_x, panel_y, panel_width, panel_height),
                            fill=theme.CARD, border=theme.BORDER_STRONG,
                            radius_px=theme.RADIUS_MD, shadow=False)

            info_text = f"玩家: {game_state.player.name} Lv.{game_state.player.level}"
            info_surf = info_font.render(info_text, True, theme.MUTED_FG)
            info_y = panel_y + int(panel_height * 0.30)
            self.screen.blit(info_surf, info_surf.get_rect(center=(self.width // 2, info_y)))

            stat_parts = [
                (f"HP: {game_state.player.hp}/{game_state.player.max_hp}", COLORS['HP_GREEN']),
                (f"MP: {game_state.player.mp}/{game_state.player.max_mp}", COLORS['MP_BLUE']),
                (f"金币: {game_state.player.gold}", COLORS['GOLD']),
            ]
            stat_surfs = [small_font.render(t, True, c) for t, c in stat_parts]
            gap = int(24 * scale)
            total_w = sum(s.get_width() for s in stat_surfs) + gap * (len(stat_surfs) - 1)
            sx = self.width // 2 - total_w // 2
            stats_y = panel_y + int(panel_height * 0.68)
            for s in stat_surfs:
                self.screen.blit(s, s.get_rect(midleft=(sx, stats_y)))
                sx += s.get_width() + gap

        hint_surf = small_font.render(hint_text, True, theme.MUTED_FG)
        self.screen.blit(hint_surf, hint_surf.get_rect(center=(self.width // 2, hint_center_y)))

    def draw_player_list_screen(self, game_state):
        """玩家列表界面（暂停菜单进入）：展示当前对局全部玩家信息。"""
        scale = get_ui_scale()
        theme.draw_page_backdrop(self.screen, self.overlay, self.width, self.height,
                                 tint=(24, 18, 13), alpha=212, glow=(96, 78, 190), glow_alpha=30)

        title_font = get_font('TITLE')
        med_font = get_font('MEDIUM')
        small_font = get_font('SMALL')

        players_map = getattr(game_state, 'players', None) or {}
        if not players_map and game_state.player:
            players_map = {getattr(game_state.player, 'actor_id', 'player'): game_state.player}
        entries = [(aid, member) for aid, member in players_map.items() if member is not None]
        if not entries:
            return
        is_coop = len(entries) > 1
        local_id = getattr(game_state, 'local_player_id', None) or \
            getattr(game_state.player, 'actor_id', 'player')

        panel_w = int(self.width * 0.68)
        panel_x = (self.width - panel_w) // 2
        pad_v = int(12 * scale)
        title_h = title_font.get_height()
        badge_h = small_font.get_height() + int(16 * scale)
        header_block_h = title_h + int(8 * scale) + badge_h + int(10 * scale)
        n = len(entries)
        gap = max(int(8 * scale), 6)
        # 联机时底部预留互赠金币操作栏
        gift_bar_h = max(int(42 * scale), small_font.get_height() + int(18 * scale)) if is_coop else 0
        gift_bar_gap = int(8 * scale) if is_coop else 0
        close_btn_h = max(int(35 * scale), med_font.get_height() + int(10 * scale))
        # 面板高度按内容自适应并垂直居中, 避免大面积留白与背景被拉伸
        row_h = max(med_font.get_height() + small_font.get_height() + int(32 * scale), int(self.height * 0.115))
        avail_top = int(self.height * 0.04)
        avail_bottom = self.height - close_btn_h - int(14 * scale)
        max_panel_h = max(80, avail_bottom - avail_top)
        fixed_h = pad_v * 2 + header_block_h + (gift_bar_gap + gift_bar_h if is_coop else 0)
        max_rows_h = max_panel_h - fixed_h - gap * (n - 1)
        row_min_h = med_font.get_height() + small_font.get_height() + int(18 * scale)
        row_h = max(row_min_h, min(row_h, max_rows_h // max(1, n)))
        panel_h = min(fixed_h + n * row_h + gap * (n - 1), max_panel_h)
        panel_y = avail_top + max(0, (max_panel_h - panel_h) // 2)

        panel_rect = pygame.Rect(panel_x, panel_y, panel_w, panel_h)
        theme.draw_card(self.screen, panel_rect, accent=theme.PRIMARY, radius_px=theme.RADIUS_LG)

        title_surf = title_font.render("玩家列表", True, theme.FOREGROUND)
        theme.draw_title(self.screen, title_surf,
                         (self.width // 2, panel_y + pad_v + title_h // 2),
                         icon=getattr(self, 'explore_icons', {}).get('players'))
        sub_text = f"联机合作 · {len(entries)} 人" if is_coop else "单人游戏"
        badge_cy = panel_y + pad_v + title_h + int(8 * scale) + badge_h // 2
        theme.draw_badge(self.screen, (self.width // 2, badge_cy), sub_text,
                         variant='info' if is_coop else 'secondary', font=small_font, anchor='center', padding=10)

        content_top = panel_y + pad_v + header_block_h
        content_bottom = panel_y + panel_h - pad_v - gift_bar_h - gift_bar_gap
        margin_x = int(16 * scale)
        list_x = panel_x + margin_x
        list_w = panel_w - margin_x * 2

        from . import get_char_image
        current_actor = getattr(game_state, 'current_actor_id', None) if game_state.battle_active else None

        gift_targets = game_state.get_gift_targets() if is_coop else []
        gift_target_ids = [aid for aid, _ in gift_targets]
        gift_selected_id = getattr(game_state, 'gift_target_actor_id', None)
        if gift_selected_id not in gift_target_ids and gift_target_ids:
            gift_selected_id = gift_target_ids[0]
        gift_target_name = next((getattr(m, 'name', '队友') for aid, m in gift_targets
                                 if aid == gift_selected_id), '')

        for i, (actor_id, member) in enumerate(entries):
            row_rect = pygame.Rect(list_x, content_top + i * (row_h + gap), list_w, row_h)
            is_local = (actor_id == local_id)
            alive = (not member.is_dead()) and getattr(member, 'hp', 1) > 0
            is_current = bool(current_actor and actor_id == current_actor)
            is_gift_target = bool(is_coop and not is_local and actor_id == gift_selected_id)

            bg = (66, 52, 40) if is_local else ((58, 46, 36) if is_gift_target else theme.CARD)
            if is_gift_target:
                border_color = theme.INFO
            elif is_local:
                border_color = theme.GOLD
            else:
                border_color = theme.BORDER_STRONG
            theme.draw_card(self.screen, row_rect, selected=is_local or is_gift_target,
                            fill=bg, border=border_color,
                            accent=border_color if (is_local or is_gift_target) else None,
                            radius_px=theme.RADIUS_MD, shadow=False)
            if is_coop and not is_local and alive:
                self.buttons.append({
                    'action': f'player_list_select_{actor_id}',
                    'rect': row_rect,
                })

            pad = int(10 * scale)
            avatar_size = max(24, row_h - pad * 2)
            ax = row_rect.x + pad
            ay = row_rect.centery - avatar_size // 2
            avatar = get_char_image(member)
            if avatar:
                self.blit_contained(avatar, pygame.Rect(ax, ay, avatar_size, avatar_size), smooth=True)
            else:
                pygame.draw.circle(self.screen, (70, 110, 190),
                                   (ax + avatar_size // 2, row_rect.centery), avatar_size // 2)

            text_x = ax + avatar_size + int(12 * scale)
            right_edge = row_rect.right - pad
            line1_y = row_rect.y + pad

            hp_surf = small_font.render(f"HP {member.hp}/{member.max_hp}", True, COLORS['HP_GREEN'])
            mp_surf = small_font.render(f"MP {member.mp}/{member.max_mp}", True, COLORS['MP_BLUE'])
            stat_gap = int(12 * scale)
            right_x = right_edge - hp_surf.get_width() - stat_gap - mp_surf.get_width()
            self.screen.blit(hp_surf, (right_x, line1_y))
            self.screen.blit(mp_surf, (right_x + hp_surf.get_width() + stat_gap, line1_y))

            name = getattr(member, 'name', '玩家')
            tags = []
            if is_coop:
                if is_local:
                    tags.append("你")
                if actor_id == 'player':
                    tags.append("主机")
                if is_gift_target:
                    tags.append("赠送目标")
            display_name = f"{i + 1}. {name}"
            if tags:
                display_name += f"（{'/'.join(tags)}）"
            name_color = COLORS['GOLD'] if is_local else COLORS['WHITE']
            name_max_w = max(20, right_x - text_x - int(8 * scale))
            name_surf = med_font.render(display_name, True, name_color)
            if name_surf.get_width() > name_max_w:
                short = display_name
                while short and med_font.size(short + "…")[0] > name_max_w:
                    short = short[:-1]
                name_surf = med_font.render((short + "…") if short else "…", True, name_color)
            self.screen.blit(name_surf, (text_x, line1_y))

            class_name = member.get_class_display_name() if hasattr(member, 'get_class_display_name') \
                else CLASSES.get(getattr(member, 'char_class', ''), {}).get('name', '')
            parts = []
            if class_name:
                parts.append(class_name)
            parts.append(f"Lv.{getattr(member, 'level', 1)}")
            parts.append("存活" if alive else "已倒下")
            if is_current:
                parts.append("▶ 当前行动")
            info_text = " · ".join(parts)
            info_color = COLORS['GOLD'] if is_current else (COLORS['HP_GREEN'] if alive else (255, 120, 120))
            line2_y = line1_y + med_font.get_height() + int(2 * scale)

            extras = []
            if getattr(member, 'shield', 0) > 0:
                extras.append(f"护盾 {member.shield}")
            if getattr(member, 'gold', None) is not None:
                extras.append(f"金币 {member.gold}")
            extra_surf = small_font.render("  ".join(extras), True, COLORS['LIGHT_GRAY']) if extras else None
            info_max_w = max(20, right_edge - text_x)
            if extra_surf is not None:
                info_max_w = max(20, right_edge - extra_surf.get_width() - int(12 * scale) - text_x)
            info_surf = small_font.render(info_text, True, info_color)
            if info_surf.get_width() > info_max_w:
                short = info_text
                while short and small_font.size(short + "…")[0] > info_max_w:
                    short = short[:-1]
                info_surf = small_font.render((short + "…") if short else "…", True, info_color)
            self.screen.blit(info_surf, (text_x, line2_y))
            if extra_surf is not None:
                self.screen.blit(extra_surf, extra_surf.get_rect(topright=(right_edge, line2_y)))

            bar_y = line2_y + small_font.get_height() + int(4 * scale)
            bar_h = max(5, min(int(7 * scale), row_rect.bottom - pad - bar_y))
            if bar_y + bar_h <= row_rect.bottom - pad + 1:
                bar_w = right_edge - text_x
                ratio = max(0.0, min(1.0, member.hp / max(1, member.max_hp)))
                pygame.draw.rect(self.screen, (61, 47, 37), (text_x, bar_y, bar_w, bar_h))
                if ratio > 0:
                    pygame.draw.rect(self.screen, COLORS['HP_GREEN'], (text_x, bar_y, int(bar_w * ratio), bar_h))
                pygame.draw.rect(self.screen, (114, 90, 70), (text_x, bar_y, bar_w, bar_h), 1)

        # 联机互赠金币操作栏
        if is_coop:
            bar_rect = pygame.Rect(list_x, content_bottom + gift_bar_gap, list_w, gift_bar_h)
            pygame.draw.rect(self.screen, (46, 35, 27), bar_rect, border_radius=6)
            pygame.draw.rect(self.screen, (90, 110, 140), bar_rect, 1, border_radius=6)
            pad = int(8 * scale)
            inner_h = max(int(24 * scale), gift_bar_h - pad * 2)
            btn_y = bar_rect.centery - inner_h // 2
            small_sq = inner_h
            if gift_targets:
                amount = int(getattr(game_state, 'gift_gold_amount', 100) or 100)
                # ◀ 按钮
                dec_rect = pygame.Rect(bar_rect.x + pad, btn_y, small_sq, inner_h)
                # 数量显示
                amount_text = f"{amount} 金币"
                amount_surf = small_font.render(amount_text, True, COLORS['GOLD'])
                amount_w = max(int(72 * scale), amount_surf.get_width() + int(12 * scale))
                amount_rect = pygame.Rect(dec_rect.right + int(4 * scale), btn_y, amount_w, inner_h)
                inc_rect = pygame.Rect(amount_rect.right + int(4 * scale), btn_y, small_sq, inner_h)
                # 目标提示
                target_text = f"赠给 {gift_target_name}"
                target_surf = small_font.render(target_text, True, (170, 220, 255))
                # 确认按钮
                confirm_text = "赠送金币"
                confirm_w = small_font.size(confirm_text)[0] + int(22 * scale)
                confirm_rect = pygame.Rect(bar_rect.right - pad - confirm_w, btn_y, confirm_w, inner_h)
                for rect, label, action_name, bg_color, border_color in (
                    (dec_rect, "◀", 'gift_gold_dec', (75, 59, 46), (150, 140, 200)),
                    (inc_rect, "▶", 'gift_gold_inc', (75, 59, 46), (150, 140, 200)),
                    (confirm_rect, confirm_text, 'gift_gold_confirm', (90, 70, 25), COLORS['GOLD']),
                ):
                    hovered = rect.collidepoint(pygame.mouse.get_pos())
                    if hovered:
                        bg_color = tuple(min(255, c + 30) for c in bg_color)
                        border_color = (255, 238, 190)
                    pygame.draw.rect(self.screen, bg_color, rect, border_radius=4)
                    pygame.draw.rect(self.screen, border_color, rect, 2 if hovered else 1, border_radius=4)
                    label_surf = small_font.render(label, True, COLORS['WHITE'])
                    self.screen.blit(label_surf, label_surf.get_rect(center=rect.center))
                    self.buttons.append({'action': action_name, 'rect': rect})
                self.screen.blit(amount_surf, amount_surf.get_rect(center=amount_rect.center))
                target_max_w = max(20, confirm_rect.x - inc_rect.right - int(10 * scale))
                if target_surf.get_width() > target_max_w:
                    short = target_text
                    while short and small_font.size(short + "…")[0] > target_max_w:
                        short = short[:-1]
                    target_surf = small_font.render((short + "…") if short else "…", True, (170, 220, 255))
                self.screen.blit(target_surf, target_surf.get_rect(
                    midleft=(inc_rect.right + int(8 * scale), bar_rect.centery)))
            else:
                no_target_surf = small_font.render("没有可赠送的存活队友", True, COLORS['LIGHT_GRAY'])
                self.screen.blit(no_target_surf, no_target_surf.get_rect(center=bar_rect.center))

        # 底部关闭按钮 + 页脚提示（提示自动避让按钮）
        close_btn_w = max(int(120 * scale), med_font.size("关闭 [ESC]")[0] + int(24 * scale))
        close_btn_h = max(int(35 * scale), med_font.get_height() + int(10 * scale))
        close_btn_x = self.width // 2 - close_btn_w // 2
        close_btn_y = min(panel_y + panel_h + int(6 * scale), self.height - close_btn_h - int(6 * scale))
        close_rect = pygame.Rect(close_btn_x, close_btn_y, close_btn_w, close_btn_h)
        close_img = getattr(self, 'equip_close_btn', None)
        close_hover = close_rect.collidepoint(pygame.mouse.get_pos())
        if close_img:
            close_img = pygame.transform.scale(close_img, (close_btn_w, close_btn_h))
            self.screen.blit(close_img, (close_btn_x, close_btn_y))
            if close_hover:
                hl = pygame.Surface((close_btn_w, close_btn_h), pygame.SRCALPHA)
                hl.fill((255, 236, 190, 36))
                self.screen.blit(hl, (close_btn_x, close_btn_y))
                pygame.draw.rect(self.screen, (255, 232, 170), close_rect, 2,
                                 border_radius=theme.radius(theme.RADIUS_MD, scale))
        else:
            pygame.draw.rect(self.screen, (110, 84, 44) if close_hover else (80, 60, 30), close_rect)
            pygame.draw.rect(self.screen, (255, 232, 170) if close_hover else COLORS['GOLD'], close_rect, 2)
        self.buttons.append({'action': 'close_player_list', 'rect': close_rect})
        close_s = med_font.render("关闭 [ESC]", True, COLORS['WHITE'])
        self.screen.blit(close_s, close_s.get_rect(center=close_rect.center))

        hint_text = ("[点击队友/1-4] 选目标 [←→] 调金币 [Enter] 赠送金币 [ESC] 返回"
                     if is_coop else "[ESC] 返回暂停菜单")
        hint_x = int(self.width * 0.04)
        hint_max_w = max(20, close_btn_x - hint_x - int(10 * scale))
        hint_surf = small_font.render(hint_text, True, COLORS['LIGHT_GRAY'])
        if hint_surf.get_width() > hint_max_w:
            short = hint_text
            while short and small_font.size(short + "…")[0] > hint_max_w:
                short = short[:-1]
            hint_surf = small_font.render((short + "…") if short else "…", True, COLORS['LIGHT_GRAY'])
        self.screen.blit(hint_surf, hint_surf.get_rect(midleft=(hint_x, close_rect.centery)))

    def _draw_main_menu_records(self, game_state, font, small_font):
        """主菜单右侧: 展示无尽/混沌/每日挑战最佳与近期记录。"""
        try:
            from game_modes import (GameRecordManager, MODE_DISPLAY_NAMES,
                                    RESULT_DISPLAY_NAMES)
            rm = GameRecordManager.get()
            endless = rm.get_endless_records()
            chaos = rm.get_chaos_records()
            daily_all = rm.records.get('daily', {})
            weekly = rm.get_weekly_challenge()
            boss_rush = rm.get_boss_rush_records()
            lifetime = rm.get_lifetime_records()
            history = rm.get_run_history(3)
        except Exception:
            return
        today = rm.get_today_str()
        today_data = daily_all.get(today, {}) if daily_all else {}
        recent = sorted(daily_all.items(), key=lambda kv: kv[0], reverse=True)[:3]

        panel_w = int(self.width * 0.28)
        panel_x = self.width - panel_w - int(self.width * 0.04)
        panel_y = int(self.height * 0.30)
        line_h = small_font.get_height() + int(6 * get_ui_scale())

        lines = []
        # 生涯累计统计
        lines.append((
            f"生涯: 击杀{lifetime.get('kills', 0)} BOSS{lifetime.get('bosses', 0)} "
            f"最深层{lifetime.get('max_floor', 0)}", (255, 230, 160)))
        lines.append((
            f"  连击{lifetime.get('max_combo', 0)} 无伤{lifetime.get('best_no_hit_streak', 0)} "
            f"对局{lifetime.get('runs', 0)}", (230, 210, 170)))
        # 各模式最佳
        if endless.get('runs', 0) > 0 or endless.get('max_floor', 0) > 0:
            lines.append((f"无尽: {endless.get('max_floor', 0)}层 / 击杀{endless.get('max_kills', 0)}", (255, 180, 80)))
        else:
            lines.append(("无尽: 暂无记录", COLORS['GRAY']))
        if chaos.get('runs', 0) > 0 or chaos.get('max_floor', 0) > 0:
            lines.append((f"混沌: 最高{chaos.get('max_floor', 0)}层", (200, 140, 255)))
        else:
            lines.append(("混沌: 暂无记录", COLORS['GRAY']))
        if today_data:
            lines.append((f"今日每日: {today_data.get('score', 0)}分 / {today_data.get('floor', 0)}层", (100, 200, 255)))
        else:
            lines.append(("今日每日: 未挑战", COLORS['GRAY']))
        if weekly.get('best_score', 0) > 0:
            affix_name = (weekly.get('affix') or {}).get('name', '')
            lines.append((f"本周挑战({affix_name}): {weekly.get('best_score', 0)}分", (120, 220, 255)))
            for rank, entry in enumerate((weekly.get('leaderboard') or [])[:3], 1):
                lines.append((f"  #{rank} {entry.get('score', 0)}分 {entry.get('floor', 0)}层", (150, 200, 230)))
        else:
            lines.append(("本周挑战: 未挑战", COLORS['GRAY']))
        if boss_rush.get('runs', 0) > 0:
            lines.append((f"试炼塔: 最佳{boss_rush.get('best_score', 0)}分 / 击败{boss_rush.get('best_clears', 0)}位", (255, 190, 100)))
        else:
            lines.append(("试炼塔: 暂无记录", COLORS['GRAY']))
        lines.append(("近期每日挑战:", COLORS['LIGHT_GRAY']))
        if recent:
            for day, rec in recent:
                lines.append((f"  {day[5:]}: {rec.get('score', 0)}分 ({rec.get('floor', 0)}层)", COLORS['LIGHT_GRAY']))
        else:
            lines.append(("  暂无记录", COLORS['GRAY']))
        lines.append(("近期对局:", COLORS['LIGHT_GRAY']))
        if history:
            for entry in history:
                mode_name = MODE_DISPLAY_NAMES.get(entry.get('mode'), entry.get('mode', ''))
                result_name = RESULT_DISPLAY_NAMES.get(entry.get('result'), entry.get('result', ''))
                lines.append((
                    f"  {mode_name} {entry.get('floor', 0)}层 {entry.get('kills', 0)}杀 {result_name}",
                    (190, 200, 220)))
        else:
            lines.append(("  暂无记录", COLORS['GRAY']))

        # 贴图面板四边有雕花边框，文字需内缩到边框以内并相应加高面板
        border_pad = int(28 * get_ui_scale())
        if theme.get_texture('panel'):
            title_y = panel_y + border_pad + int(2 * get_ui_scale())
            lines_y = title_y + font.get_height() + int(8 * get_ui_scale())
            panel_h = (lines_y - panel_y) + line_h * len(lines) + border_pad - int(4 * get_ui_scale())
        else:
            panel_h = int(self.height * 0.06) + line_h * len(lines) + int(self.height * 0.02)
            title_y = panel_y + int(8 * get_ui_scale())
            lines_y = panel_y + int(self.height * 0.055)
        panel_rect = pygame.Rect(panel_x, panel_y, panel_w, panel_h)
        textured = theme.draw_texture(self.screen, panel_rect, 'panel')
        if not textured:
            panel = pygame.Surface((panel_w, panel_h), pygame.SRCALPHA)
            panel.fill((20, 20, 38, 185))
            self.screen.blit(panel, (panel_x, panel_y))
            pygame.draw.rect(self.screen, (110, 100, 150), panel_rect, 1)

        title = font.render("最佳记录", True, COLORS['GOLD'])
        self.screen.blit(title, title.get_rect(midtop=(panel_x + panel_w // 2, title_y)))

        y = lines_y
        pad = border_pad + int(4 * get_ui_scale()) if textured else int(14 * get_ui_scale())
        for text, color in lines:
            surf = small_font.render(text, True, color)
            self.screen.blit(surf, (panel_x + pad, y))
            y += line_h

    def draw_main_menu(self, selected_index, game_state=None):
        """绘制游戏主菜单(混沌模式按转生解锁状态动态显示)"""
        if self.main_menu_bg and hasattr(self, 'main_menu_bg_scaled'):
            self.screen.blit(self.main_menu_bg_scaled, (0, 0))
        else:
            self.screen.fill(COLORS['BG_COLOR'])

        scale = get_ui_scale()
        self.overlay.set_alpha(150)
        self.overlay.fill((10, 8, 6))
        self.screen.blit(self.overlay, (0, 0))
        # 顶部柔光 + 居中菜单玻璃面板
        glow_surf = pygame.Surface((self.width, int(self.height * 0.5)), pygame.SRCALPHA)
        pygame.draw.ellipse(glow_surf, (255, 176, 96, 22),
                            (int(self.width * 0.18), int(-self.height * 0.55), int(self.width * 0.64), int(self.height * 1.2)))
        self.screen.blit(glow_surf, (0, 0))
        frame_rect = pygame.Rect(int(self.width * 0.03), int(self.height * 0.04),
                                 self.width - int(self.width * 0.06), self.height - int(self.height * 0.08))
        if not theme.draw_texture(self.screen, frame_rect, 'window_full'):
            pygame.draw.rect(self.screen, (76, 60, 46), frame_rect, 1, border_radius=theme.radius(theme.RADIUS_XL, scale))

        title_font = get_font('TITLE')
        title_surf = title_font.render("肉鸽RPG", True, theme.GOLD)
        title_rect = title_surf.get_rect(center=(self.width // 2, int(self.height * 0.17)))
        self.screen.blit(title_surf, title_rect)
        line_rect = pygame.Rect(0, 0, max(int(60 * scale), title_rect.width // 3), max(2, int(3 * scale)))
        line_rect.center = (self.width // 2, title_rect.bottom + int(8 * scale))
        pygame.draw.rect(self.screen, theme.PRIMARY, line_rect, border_radius=line_rect.height // 2)

        subtitle_font = get_font('MEDIUM')
        subtitle_surf = subtitle_font.render("Roguelike Adventure", True, theme.MUTED_FG)
        subtitle_rect = subtitle_surf.get_rect(center=(self.width // 2, int(self.height * 0.24)))
        self.screen.blit(subtitle_surf, subtitle_rect)

        font = get_font('LARGE')

        try:
            from game_modes import get_main_menu_options
            menu_options = get_main_menu_options(game_state)
        except Exception:
            menu_options = [
                ('开始游戏', 'start'),
                ('无尽模式', 'endless'),
                ('每日挑战', 'daily'),
                ('新手教程', 'tutorial'),
                ('游戏设置', 'settings'),
                ('退出游戏', 'quit'),
            ]

        menu_width = int(self.width * 0.22)
        # 选项较多(含混沌/试炼塔/每周/联机)时进一步压缩行高与间距, 避免与底部版本号/提示重叠
        if len(menu_options) > 8:
            menu_height = int(self.height * 0.044)
            menu_gap = int(self.height * 0.006)
            start_y = int(self.height * 0.245)
        elif len(menu_options) > 7:
            menu_height = int(self.height * 0.052)
            menu_gap = int(self.height * 0.008)
            start_y = int(self.height * 0.255)
        elif len(menu_options) > 6:
            menu_height = int(self.height * 0.064)
            menu_gap = int(self.height * 0.014)
            start_y = int(self.height * 0.28)
        else:
            menu_height = int(self.height * 0.072)
            menu_gap = int(self.height * 0.018)
            start_y = int(self.height * 0.30)
        # 菜单整体下移, 保证首项按钮不压住副标题
        start_y = max(start_y, subtitle_rect.bottom + int(10 * scale))
        menu_x = self.width // 2 - menu_width // 2

        mouse_pos = pygame.mouse.get_pos()
        for i, (option_text, option_key) in enumerate(menu_options):
            y = start_y + i * (menu_height + menu_gap)
            is_selected = (i == selected_index)
            rect = pygame.Rect(menu_x, y, menu_width, menu_height)
            self.buttons.append({'action': f'main_menu_{option_key}', 'rect': rect})
            hover = rect.collidepoint(mouse_pos)
            # 主菜单优先使用棕金贴图按钮，素材缺失时回退 shadcn 风格按钮
            drawn = theme.draw_textured_button(
                self.screen, rect, option_text, font, getattr(self, 'btn_gold_rect', None),
                selected=is_selected, hover=hover,
                icon=getattr(self, 'menu_icons', {}).get(option_key), scale=scale)
            if not drawn:
                theme.draw_button(self.screen, rect, option_text, font,
                                  variant='default' if is_selected else 'outline',
                                  selected=is_selected, hover=hover,
                                  radius_px=theme.RADIUS_MD, scale=scale,
                                  shadow=is_selected)

        if game_state is not None:
            self._draw_main_menu_records(game_state, get_font('MEDIUM'), get_font('SMALL'))

        version_font = get_font('SMALL')
        theme.draw_badge(self.screen, (self.width // 2, self.height - int(self.height * 0.14)),
                         f"v{GAME_VERSION}", variant='secondary', font=version_font, anchor='center', padding=10)

        hint_font = get_font('SMALL')
        hint_text = "[↑↓] 选择   [Enter] 确认"
        hint_surf = hint_font.render(hint_text, True, theme.MUTED_FG)
        hint_rect = hint_surf.get_rect(center=(self.width // 2, self.height - int(self.height * 0.08)))
        pill = hint_rect.inflate(int(28 * scale), int(10 * scale))
        pygame.draw.rect(self.screen, (30, 24, 20), pill, border_radius=pill.height // 2)
        pygame.draw.rect(self.screen, theme.BORDER_STRONG, pill, 1, border_radius=pill.height // 2)
        self.screen.blit(hint_surf, hint_rect)

    def draw_tutorial(self, game_state):
        """绘制新手教程界面（分步引导）"""
        from tutorial import get_tutorial_step, get_total_steps
        theme.draw_page_backdrop(self.screen, self.overlay, self.width, self.height,
                                 tint=(24, 18, 13), alpha=236, glow=(96, 78, 190), glow_alpha=34)

        total = get_total_steps()
        step_idx = getattr(game_state, 'tutorial_step', 0)
        step = get_tutorial_step(step_idx)
        if step is None:
            game_state.state = 'main_menu'
            return

        scale = get_ui_scale()
        # 主卡片容器
        panel_rect = pygame.Rect(int(self.width * 0.08), int(self.height * 0.1),
                                 self.width - int(self.width * 0.16), self.height - int(self.height * 0.2))
        theme.draw_card(self.screen, panel_rect, accent=theme.PRIMARY, radius_px=theme.RADIUS_LG)
        # 内容内缩九宫格边框厚度, 避免进度条/步骤徽标/按钮压在雕花边框上
        edge_pad = theme.texture_pad(panel_rect, 'panel')
        inner_pad = edge_pad + int(8 * scale)

        # 进度条
        progress_width = panel_rect.width - inner_pad * 2
        progress_x = panel_rect.x + inner_pad
        progress_y = panel_rect.y + edge_pad + int(10 * scale)
        theme.draw_progress(self.screen, pygame.Rect(progress_x, progress_y, progress_width, max(6, int(8 * scale))),
                            (step_idx + 1) / max(1, total), color=theme.PRIMARY)

        title_font = get_font('TITLE')
        title_surf = title_font.render(step['title'], True, theme.FOREGROUND)
        title_rect = title_surf.get_rect(center=(self.width // 2, int(self.height * 0.22)))
        self.screen.blit(title_surf, title_rect)
        line_w = max(int(54 * scale), title_rect.width // 3)
        line_rect = pygame.Rect(0, 0, line_w, max(2, int(3 * scale)))
        line_rect.center = (self.width // 2, title_rect.bottom + int(6 * scale))
        pygame.draw.rect(self.screen, theme.PRIMARY, line_rect, border_radius=line_rect.height // 2)

        # 底部按钮(上移避免与底部提示行重叠, 并保持在装饰边框内)
        bottom_y = panel_rect.bottom - edge_pad - int(self.height * 0.06) - int(8 * scale)

        # 教程正文: 按面板内框宽度自动换行, 并限制在按钮上方区域, 避免文字超出边框
        font = get_font('MEDIUM')
        text_x = panel_rect.x + inner_pad
        max_text_w = panel_rect.width - inner_pad * 2
        content_bottom = bottom_y - int(14 * scale)
        start_y = int(self.height * 0.32)
        for raw_line in step['content'].split('\n'):
            for line in (wrap_text(raw_line, font, max_text_w) if raw_line else ['']):
                if start_y + font.get_height() > content_bottom:
                    break
                self.screen.blit(font.render(line, True, theme.FOREGROUND), (text_x, start_y))
                start_y += font.get_height() + int(6 * scale)
            if start_y + font.get_height() > content_bottom:
                break

        # 步骤计数
        step_font = get_font('SMALL')
        theme.draw_badge(self.screen, (progress_x, progress_y + max(6, int(8 * scale)) + int(8 * scale)),
                         f"第 {step_idx + 1} / {total} 步", variant='default', font=step_font)

        btn_w = int(self.width * 0.18)
        btn_h = int(self.height * 0.06)
        btn_gap = int(self.width * 0.03)
        total_btn_w = btn_w * 3 + btn_gap * 2
        start_x = self.width // 2 - total_btn_w // 2
        mouse = pygame.mouse.get_pos()

        # 跳过(与其他按钮同款外观, 避免看起来像无边框纯文字)
        skip_rect = pygame.Rect(start_x, bottom_y, btn_w, btn_h)
        theme.draw_button(self.screen, skip_rect, "跳过教程", font, variant='secondary',
                          hover=skip_rect.collidepoint(mouse), radius_px=theme.RADIUS_MD)
        self.buttons.append({'action': 'tutorial_skip', 'rect': skip_rect})

        # 上一步
        prev_rect = pygame.Rect(start_x + btn_w + btn_gap, bottom_y, btn_w, btn_h)
        prev_disabled = step_idx == 0
        theme.draw_button(self.screen, prev_rect, "上一步", font, variant='secondary',
                          hover=prev_rect.collidepoint(mouse), enabled=not prev_disabled,
                          radius_px=theme.RADIUS_MD)
        if not prev_disabled:
            self.buttons.append({'action': 'tutorial_prev', 'rect': prev_rect})

        # 下一步
        next_rect = pygame.Rect(start_x + (btn_w + btn_gap) * 2, bottom_y, btn_w, btn_h)
        next_text = "开始冒险" if step_idx == total - 1 else step.get('next_text', '下一步')
        theme.draw_button(self.screen, next_rect, next_text, font, variant='default',
                          hover=next_rect.collidepoint(mouse), radius_px=theme.RADIUS_MD, shadow=True)
        self.buttons.append({'action': 'tutorial_next', 'rect': next_rect})

        # 提示
        hint_font = get_font('SMALL')
        hint_surf = hint_font.render("[←] 上一步  [→/Enter] 下一步  [ESC] 返回", True, theme.MUTED_FG)
        hint_rect = hint_surf.get_rect(center=(self.width // 2, self.height - int(self.height * 0.08)))
        self.screen.blit(hint_surf, hint_rect)

    def draw_help(self, game_state):
        """绘制帮助文档界面"""
        from tutorial import get_help_document, get_all_help_sections
        theme.draw_page_backdrop(self.screen, self.overlay, self.width, self.height,
                                 tint=(24, 18, 13), alpha=236, glow=(96, 78, 190), glow_alpha=32)

        scale = get_ui_scale()
        title_font = get_font('TITLE')
        title_surf = title_font.render("帮助文档", True, theme.FOREGROUND)
        title_rect = theme.draw_title(self.screen, title_surf, (self.width // 2, int(self.height * 0.08)),
                                      icon=getattr(self, 'explore_icons', {}).get('help'), scale=scale)
        line_w = max(int(54 * scale), title_rect.width // 3)
        line_rect = pygame.Rect(0, 0, line_w, max(2, int(3 * scale)))
        line_rect.center = (self.width // 2, title_rect.bottom + int(6 * scale))
        pygame.draw.rect(self.screen, theme.GOLD, line_rect, border_radius=line_rect.height // 2)

        sections = get_all_help_sections()
        current_section = getattr(game_state, 'help_section', 'game_controls')

        # 左侧目录
        menu_x = int(self.width * 0.06)
        menu_y = int(self.height * 0.15)
        menu_w = int(self.width * 0.22)
        item_h = int(self.height * 0.06)
        mouse = pygame.mouse.get_pos()
        font = get_font('MEDIUM')
        for i, (key, name) in enumerate(sections):
            rect = pygame.Rect(menu_x, menu_y + i * (item_h + 6), menu_w, item_h)
            selected = key == current_section
            theme.draw_button(self.screen, rect, name, font,
                              variant='default' if selected else 'secondary',
                              selected=selected, hover=rect.collidepoint(mouse),
                              radius_px=theme.RADIUS_MD)
            self.buttons.append({'action': f'help_section_{key}', 'rect': rect})

        # 右侧内容
        content_x = int(self.width * 0.32)
        content_y = int(self.height * 0.15)
        content_w = self.width - content_x - int(self.width * 0.06)
        content_h = self.height - content_y - int(self.height * 0.15)
        content_rect = pygame.Rect(content_x, content_y, content_w, content_h)
        theme.draw_card(self.screen, content_rect, radius_px=theme.RADIUS_LG)
        # 内容内缩九宫格边框厚度, 避免标题/正文压在面板雕花边框上
        edge_pad = theme.texture_pad(content_rect, 'panel')
        pad = edge_pad + int(12 * scale)

        doc = get_help_document(current_section)
        if doc:
            small_font = get_font('SMALL')
            heading_y = content_rect.y + edge_pad + int(4 * scale)
            heading = font.render(doc['title'], True, theme.GOLD)
            self.screen.blit(heading, (content_rect.x + pad, heading_y))
            sep_y = heading_y + font.get_height() + int(6 * scale)
            pygame.draw.line(self.screen, theme.BORDER,
                             (content_rect.x + pad, sep_y),
                             (content_rect.right - pad, sep_y), 1)
            body_lines = doc['content'].strip().split('\n')
            cy = sep_y + int(10 * scale)
            line_step = font.get_height() + 4
            max_text_w = content_w - pad * 2
            body_bottom = content_rect.bottom - edge_pad - int(8 * scale)
            for raw_line in body_lines:
                wrapped = wrap_text(raw_line, font, max_text_w) if raw_line else ['']
                for line in wrapped:
                    if cy + font.get_height() > body_bottom:
                        break
                    surf = font.render(line, True, theme.FOREGROUND)
                    self.screen.blit(surf, (content_rect.x + pad, cy))
                    cy += line_step
                if cy + font.get_height() > body_bottom:
                    break

        hint_font = get_font('SMALL')
        hint_surf = hint_font.render("[↑↓] 选择章节  [Enter] 切换  [ESC/B] 返回", True, theme.MUTED_FG)
        hint_rect = hint_surf.get_rect(center=(self.width // 2, self.height - int(self.height * 0.08)))
        self.screen.blit(hint_surf, hint_rect)

    def draw_settings(self, game_state):
        """绘制设置界面"""
        theme.draw_page_backdrop(self.screen, self.overlay, self.width, self.height,
                                 tint=(24, 18, 13), alpha=236, glow=(96, 78, 190), glow_alpha=32)

        scale = get_ui_scale()
        title_font = get_font('TITLE')
        title_surf = title_font.render("游戏设置", True, theme.FOREGROUND)
        title_rect = theme.draw_title(self.screen, title_surf, (self.width // 2, int(self.height * 0.1)),
                                      icon=getattr(self, 'menu_icons', {}).get('settings'), scale=scale)
        line_w = max(int(54 * scale), title_rect.width // 3)
        line_rect = pygame.Rect(0, 0, line_w, max(2, int(3 * scale)))
        line_rect.center = (self.width // 2, title_rect.bottom + int(6 * scale))
        pygame.draw.rect(self.screen, theme.PRIMARY, line_rect, border_radius=line_rect.height // 2)

        font = get_font('MEDIUM')
        small_font = get_font('SMALL')

        settings_items = [
            {'name': '音效音量', 'key': 'sound_volume', 'type': 'slider', 'min': 0, 'max': 100},
            {'name': '音乐来源', 'key': 'music_source', 'type': 'choice', 'options': ['游戏配乐', '关闭', '本地音乐库', '外部播放器']},
            {'name': '音乐音量', 'key': 'music_volume', 'type': 'slider', 'min': 0, 'max': 100},
            {'name': '音乐文件夹', 'key': 'music_folder', 'type': 'music_folder'},
            {'name': '播放控制', 'key': 'music_controls', 'type': 'music_controls'},
            {'name': '文字速度', 'key': 'text_speed', 'type': 'choice', 'options': ['慢速', '正常', '快速']},
            {'name': '难度', 'key': 'difficulty', 'type': 'choice', 'options': ['简单', '正常', '困难']},
            {'name': '界面大小', 'key': 'screen_size', 'type': 'screen_size'},
            {'name': '显示帧率', 'key': 'show_fps', 'type': 'toggle'},
            {'name': '战斗动画', 'key': 'battle_animation', 'type': 'toggle'},
            {'name': '战斗速度', 'key': 'battle_speed', 'type': 'choice', 'options': ['1x', '2x', '3x']},
            {'name': '减少闪烁', 'key': 'reduce_flash', 'type': 'toggle'},
            {'name': '高对比度', 'key': 'high_contrast', 'type': 'toggle'},
            {'name': '自动保存', 'key': 'auto_save', 'type': 'toggle'},
            {'name': '显示提示', 'key': 'show_tips', 'type': 'toggle'},
        ]

        from utils import get_settings_scroll_metrics
        metrics = get_settings_scroll_metrics(self.height, len(settings_items))
        item_width = int(self.width * 0.4)
        item_height = metrics['item_height']
        item_spacing = metrics['item_spacing']
        item_x = self.width // 2 - item_width // 2
        start_y = metrics['start_y']

        visible_area_top = start_y
        visible_area_bottom = metrics['visible_bottom']
        visible_height = metrics['visible_height']
        content_height = metrics['content_height']

        scroll_enabled = content_height > visible_height
        scroll_ratio = visible_height / content_height if content_height > 0 else 1

        if not hasattr(game_state, 'settings_scroll'):
            game_state.settings_scroll = 0

        max_scroll = metrics['max_scroll']
        game_state.settings_scroll = max(0, min(max_scroll, game_state.settings_scroll))

        viewport_y = game_state.settings_scroll

        # 记录音量滑块的可点击区域, 供鼠标直接定位音量
        self.settings_slider_rect = None
        self.settings_slider_track = None
        self.settings_slider_rects = {}
        from music_manager import get_music_manager
        music_status = get_music_manager().get_status()

        # 裁剪到可视区域, 滚动时条目不会越过上下边界压住标题/按钮
        old_clip = self.screen.get_clip()
        self.screen.set_clip(pygame.Rect(0, visible_area_top, self.width, visible_height))

        for i, item in enumerate(settings_items):
            y = start_y + i * (item_height + item_spacing) - viewport_y
            is_selected = (i == game_state.settings_selection)

            if y + item_height < visible_area_top or y > visible_area_bottom:
                continue

            item_rect = pygame.Rect(item_x, y, item_width, item_height)
            if item['type'] != 'music_controls':
                self.buttons.append({
                    'action': f'settings_item_{i}',
                    'rect': item_rect,
                })
            # 设置行用纯色暖调卡片(面板贴图端帽会压住 36px 行高上的文字与滑块)
            theme.draw_card(self.screen, item_rect, selected=is_selected,
                            hover=item_rect.collidepoint(pygame.mouse.get_pos()),
                            accent=theme.PRIMARY if is_selected else None,
                            fill=(60, 46, 33) if is_selected else theme.CARD,
                            border=theme.PRIMARY if is_selected else theme.BORDER,
                            radius_px=theme.RADIUS_MD, shadow=False)

            item_name = item['name']
            if item.get('key') == 'music_folder' and game_state.settings.get('music_source') == 'netease':
                item_name = '网易云登录'
            name_surf = font.render(item_name, True, theme.FOREGROUND)
            row_mid_y = y + item_height // 2
            name_pad_x = int(self.width * 0.02)
            self.screen.blit(name_surf, name_surf.get_rect(midleft=(item_x + name_pad_x, row_mid_y)))

            value = game_state.settings.get(item['key'])

            if item['type'] == 'slider':
                slider_x = item_x + int(self.width * 0.2)
                slider_width = int(self.width * 0.15)
                slider_height = int(self.height * 0.025)
                slider_y = y + (item_height - slider_height) // 2

                try:
                    numeric_value = int(value) if value is not None else 50
                except (ValueError, TypeError):
                    numeric_value = 50

                theme.draw_progress(self.screen, pygame.Rect(slider_x, slider_y, slider_width, slider_height),
                                    numeric_value / 100.0, color=theme.PRIMARY)

                value_surf = small_font.render(f"{numeric_value}%", True, theme.FOREGROUND)
                self.screen.blit(value_surf, value_surf.get_rect(
                    midleft=(slider_x + slider_width + int(self.width * 0.01), row_mid_y)))

                slider_rect = pygame.Rect(slider_x, y, slider_width, item_height)
                self.settings_slider_rects[item['key']] = (slider_rect, (slider_x, slider_width))
                if item['key'] == 'sound_volume':
                    self.settings_slider_rect = slider_rect
                    self.settings_slider_track = (slider_x, slider_width)

            elif item['type'] == 'choice':
                options = item['options']
                if item['key'] == 'text_speed':
                    option_values = ['slow', 'normal', 'fast']
                    current_idx = option_values.index(value) if value in option_values else 1
                    choice_surf = font.render(options[current_idx], True, COLORS['GOLD'])
                elif item['key'] == 'battle_speed':
                    from utils import get_battle_speed
                    speed = get_battle_speed(game_state.settings)
                    choice_surf = font.render(f"{speed}x", True, COLORS['GOLD'])
                elif item['key'] == 'music_source':
                    label_map = {'bgm': '游戏配乐', 'off': '关闭', 'local': '本地音乐库',
                                 'netease': '网易云音乐(登录)', 'external': '外部控制(仅外部客户端)'}
                    choice_surf = font.render(label_map.get(value, '游戏配乐'), True, COLORS['GOLD'])
                elif item['key'] == 'difficulty':
                    # 高难度需转生解锁: 未解锁时显示普通并标注解锁条件
                    from rebirth import get_available_difficulties
                    from endgame import DIFFICULTY_LABELS
                    available = get_available_difficulties(game_state)
                    shown = value if value in available else 'normal'
                    choice_text = DIFFICULTY_LABELS.get(shown, shown)
                    if len(available) < 5:
                        next_hint = '梦魇需8次转生' if len(available) == 3 else (
                            '折磨需10次转生' if len(available) == 4 else '困难需1次转生')
                        choice_text += f" ({next_hint})"
                        choice_surf = small_font.render(choice_text, True, COLORS['GOLD'])
                    else:
                        choice_surf = font.render(choice_text, True, COLORS['GOLD'])
                else:
                    from endgame import DIFFICULTY_LABELS
                    choice_surf = font.render(DIFFICULTY_LABELS.get(value, '普通'), True, COLORS['GOLD'])
                self.screen.blit(choice_surf, choice_surf.get_rect(
                    midleft=(item_x + int(self.width * 0.2), row_mid_y)))

            elif item['type'] == 'screen_size':
                from settings import SCREEN_SIZES
                try:
                    size_idx = int(value) if value is not None else 0
                except (ValueError, TypeError):
                    size_idx = 0
                size_info = SCREEN_SIZES[size_idx] if 0 <= size_idx < len(SCREEN_SIZES) else SCREEN_SIZES[0]
                if size_info['width'] == 0 and size_info['height'] == 0:
                    size_text = size_info['name']
                else:
                    size_text = f"{size_info['name']} ({size_info['width']}x{size_info['height']})"
                size_surf = font.render(size_text, True, COLORS['GOLD'])
                max_value_w = item_width - int(self.width * 0.2) - int(self.width * 0.025)
                if size_surf.get_width() > max_value_w:
                    # 小分辨率下长文本(如 1080p (1920x1080))改用小号字体, 避免溢出条目框
                    size_surf = small_font.render(size_text, True, COLORS['GOLD'])
                self.screen.blit(size_surf, size_surf.get_rect(
                    midleft=(item_x + int(self.width * 0.2), row_mid_y)))

            elif item['type'] == 'window_mode':
                from settings import WINDOW_MODES
                mode_info = WINDOW_MODES[value] if value < len(WINDOW_MODES) else WINDOW_MODES[0]
                mode_surf = font.render(mode_info['name'], True, COLORS['GOLD'])
                self.screen.blit(mode_surf, mode_surf.get_rect(
                    midleft=(item_x + int(self.width * 0.2), row_mid_y)))

            elif item['type'] == 'music_folder':
                if music_status.get('source') == 'netease':
                    if music_status.get('login_active'):
                        folder_text = '请扫码登录（见弹窗）'
                    elif music_status.get('logged_in'):
                        nickname = music_status.get('nickname') or '网易云用户'
                        folder_text = f"已登录：{nickname}（{music_status.get('track_count', 0)} 首）"
                    elif music_status.get('detail'):
                        folder_text = music_status.get('detail')
                    else:
                        folder_text = '未登录，点击扫码登录'
                elif music_status.get('source') == 'bgm':
                    folder_text = '内置配乐（随场景自动切换）'
                else:
                    folder_text = music_status.get('folder') or value or '未选择（点击选择文件夹）'
                max_folder_w = item_width - int(self.width * 0.2) - int(self.width * 0.02)
                folder_text = theme.truncate_text(folder_text, small_font, max_folder_w)
                folder_surf = small_font.render(folder_text, True, COLORS['GOLD'])
                self.screen.blit(folder_surf, folder_surf.get_rect(
                    midleft=(item_x + int(self.width * 0.2), row_mid_y)))

            elif item['type'] == 'music_controls':
                ctrl_x = item_x + int(self.width * 0.2)
                avail_w = item_x + item_width - int(self.width * 0.015) - ctrl_x
                gap = max(4, int(self.width * 0.006))
                btn_w = max(1, (avail_w - gap * 2) // 3)
                btn_h = max(int(26 * scale), item_height - int(10 * scale))
                btn_y = y + (item_height - btn_h) // 2
                ctrl_mouse = pygame.mouse.get_pos()
                toggle_label = '暂停' if music_status.get('playing') else '播放'
                controls = [
                    ('music_prev', '上一首'),
                    ('music_toggle', toggle_label),
                    ('music_next', '下一首'),
                ]
                for j, (action, label) in enumerate(controls):
                    btn_rect = pygame.Rect(ctrl_x + j * (btn_w + gap), btn_y, btn_w, btn_h)
                    self.buttons.append({'action': action, 'rect': btn_rect})
                    theme.draw_button(self.screen, btn_rect, label, small_font,
                                      variant='default' if action == 'music_toggle' else 'secondary',
                                      hover=btn_rect.collidepoint(ctrl_mouse),
                                      radius_px=theme.RADIUS_SM)

            elif item['type'] == 'toggle':
                theme.draw_badge(self.screen, (item_x + int(self.width * 0.2), y + item_height // 2),
                                 "开启" if value else "关闭",
                                 variant='success' if value else 'destructive',
                                 font=font, anchor='midleft')

        self.screen.set_clip(old_clip)

        if scroll_enabled:
            scrollbar_width = int(self.width * 0.01)
            scrollbar_x = item_x + item_width + int(self.width * 0.015)
            scrollbar_y = visible_area_top
            scrollbar_height = visible_height

            pygame.draw.rect(self.screen, COLORS['DARK_GRAY'], (scrollbar_x, scrollbar_y, scrollbar_width, scrollbar_height))

            handle_height = max(int(self.height * 0.04), int(scrollbar_height * scroll_ratio))
            handle_y = scrollbar_y + int(game_state.settings_scroll / max_scroll * (scrollbar_height - handle_height))

            pygame.draw.rect(self.screen, COLORS['GOLD'], (scrollbar_x + 2, handle_y, scrollbar_width - 4, handle_height))

        if music_status.get('source') != 'off':
            if music_status.get('title'):
                track_text = music_status['title']
                if music_status.get('artist'):
                    track_text += f" - {music_status['artist']}"
                status_text = f"音乐[{music_status.get('state_text', '')}]: {track_text}"
            else:
                status_text = f"音乐: {music_status.get('detail') or music_status.get('state_text', '')}"
            if music_status.get('in_game_audio') is False:
                status_text += "（仅控制外部客户端，游戏内无声音）"
            status_text = theme.truncate_text(status_text, small_font, int(self.width * 0.8))
            status_surf = small_font.render(status_text, True, theme.MUTED_FG)
            status_rect = status_surf.get_rect(center=(self.width // 2, self.height - int(self.height * 0.205)))
            self.screen.blit(status_surf, status_rect)

        button_y = self.height - int(self.height * 0.16)

        save_rect = pygame.Rect(self.width // 2 - int(self.width * 0.2), button_y, int(self.width * 0.1), int(self.height * 0.055))
        self.buttons.append({
            'action': 'settings_save',
            'rect': save_rect,
        })
        mouse = pygame.mouse.get_pos()
        save_selected = game_state.settings_selection == len(settings_items)
        theme.draw_button(self.screen, save_rect, "保存", font, variant='default',
                          selected=save_selected, hover=save_rect.collidepoint(mouse),
                          radius_px=theme.RADIUS_MD, shadow=True)

        reset_rect = pygame.Rect(self.width // 2 - int(self.width * 0.05), button_y, int(self.width * 0.1), int(self.height * 0.055))
        self.buttons.append({
            'action': 'settings_reset',
            'rect': reset_rect,
        })
        reset_selected = game_state.settings_selection == len(settings_items) + 1
        theme.draw_button(self.screen, reset_rect, "重置", font, variant='destructive',
                          selected=reset_selected, hover=reset_rect.collidepoint(mouse),
                          radius_px=theme.RADIUS_MD)

        back_rect = pygame.Rect(self.width // 2 + int(self.width * 0.1), button_y, int(self.width * 0.1), int(self.height * 0.055))
        self.buttons.append({
            'action': 'settings_back',
            'rect': back_rect,
        })
        back_selected = game_state.settings_selection == len(settings_items) + 2
        theme.draw_button(self.screen, back_rect, "返回", font, variant='secondary',
                          selected=back_selected, hover=back_rect.collidepoint(mouse),
                          radius_px=theme.RADIUS_MD)

        hint_surf = small_font.render("[↑↓] 选择  [←→] 调整  [Enter] 确认  [ESC] 返回", True, theme.MUTED_FG)
        hint_rect = hint_surf.get_rect(center=(self.width // 2, self.height - int(self.height * 0.07)))
        self.screen.blit(hint_surf, hint_rect)

        if game_state.show_save_notification:
            notification_y = max(int(self.height * 0.5), self.height - int(self.height * 0.2))
            theme.draw_badge(self.screen, (self.width // 2, notification_y), "设置已保存！",
                             variant='success', font=get_font('MEDIUM'), anchor='center', padding=14)

        if game_state.reset_confirm:
            self.overlay.set_alpha(200)
            self.overlay.fill((0, 0, 0))
            self.screen.blit(self.overlay, (0, 0))

            confirm_width = int(self.width * 0.35)
            confirm_height = int(self.height * 0.25)
            confirm_x = self.width // 2 - confirm_width // 2
            confirm_y = self.height // 2 - confirm_height // 2

            theme.draw_dialog(self.screen, pygame.Rect(confirm_x, confirm_y, confirm_width, confirm_height),
                              accent=theme.WARNING)

            title_surf = font.render("确认重置设置？", True, theme.WARNING)
            title_rect = title_surf.get_rect(center=(self.width // 2, confirm_y + int(self.height * 0.05)))
            self.screen.blit(title_surf, title_rect)

            desc_surf = small_font.render("所有设置将恢复为默认值", True, theme.MUTED_FG)
            desc_rect = desc_surf.get_rect(center=(self.width // 2, confirm_y + int(self.height * 0.11)))
            self.screen.blit(desc_surf, desc_rect)

            yes_rect = pygame.Rect(self.width // 2 - int(self.width * 0.12), confirm_y + int(self.height * 0.16), int(self.width * 0.08), int(self.height * 0.05))
            no_rect = pygame.Rect(self.width // 2 + int(self.width * 0.04), confirm_y + int(self.height * 0.16), int(self.width * 0.08), int(self.height * 0.05))

            self.buttons.insert(0, {'action': 'reset_confirm_no', 'rect': no_rect})
            self.buttons.insert(0, {'action': 'reset_confirm_yes', 'rect': yes_rect})

            theme.draw_button(self.screen, yes_rect, "是", small_font, variant='default',
                              hover=yes_rect.collidepoint(mouse), radius_px=theme.RADIUS_MD)
            theme.draw_button(self.screen, no_rect, "否", small_font, variant='destructive',
                              hover=no_rect.collidepoint(mouse), radius_px=theme.RADIUS_MD)

        if game_state.unsaved_changes_confirm:
            self.overlay.set_alpha(200)
            self.overlay.fill((0, 0, 0))
            self.screen.blit(self.overlay, (0, 0))

            confirm_width = min(int(self.width * 0.45), 400)
            confirm_height = min(int(self.height * 0.35), 220)
            confirm_x = self.width // 2 - confirm_width // 2
            confirm_y = self.height // 2 - confirm_height // 2

            confirm_width = max(confirm_width, 250)
            confirm_height = max(confirm_height, 150)

            theme.draw_dialog(self.screen, pygame.Rect(confirm_x, confirm_y, confirm_width, confirm_height),
                              accent=theme.PRIMARY)

            title_surf = font.render("设置已更改", True, theme.GOLD)
            title_rect = title_surf.get_rect(center=(self.width // 2, confirm_y + int(confirm_height * 0.18)))
            self.screen.blit(title_surf, title_rect)

            desc_surf = small_font.render("是否保存更改后再退出？", True, theme.MUTED_FG)
            desc_rect = desc_surf.get_rect(center=(self.width // 2, confirm_y + int(confirm_height * 0.38)))
            self.screen.blit(desc_surf, desc_rect)

            btn_width = min(int(self.width * 0.08), 70)
            btn_height = min(int(self.height * 0.05), 35)
            btn_y = confirm_y + int(confirm_height * 0.65)
            btn_spacing = min(int(self.width * 0.05), 30)

            total_btn_width = btn_width * 3 + btn_spacing * 2
            start_x = self.width // 2 - total_btn_width // 2

            yes_rect = pygame.Rect(start_x, btn_y, btn_width, btn_height)
            no_rect = pygame.Rect(start_x + btn_width + btn_spacing, btn_y, btn_width, btn_height)
            cancel_rect = pygame.Rect(start_x + btn_width * 2 + btn_spacing * 2, btn_y, btn_width, btn_height)

            self.buttons.insert(0, {'action': 'unsaved_confirm_cancel', 'rect': cancel_rect})
            self.buttons.insert(0, {'action': 'unsaved_confirm_discard', 'rect': no_rect})
            self.buttons.insert(0, {'action': 'unsaved_confirm_save', 'rect': yes_rect})

            theme.draw_button(self.screen, yes_rect, "保存", small_font, variant='default',
                              hover=yes_rect.collidepoint(mouse), radius_px=theme.RADIUS_SM)
            theme.draw_button(self.screen, no_rect, "不保存", small_font, variant='destructive',
                              hover=no_rect.collidepoint(mouse), radius_px=theme.RADIUS_SM)
            theme.draw_button(self.screen, cancel_rect, "取消", small_font, variant='secondary',
                              hover=cancel_rect.collidepoint(mouse), radius_px=theme.RADIUS_SM)

        if music_status.get('source') == 'netease' and music_status.get('login_active'):
            self.overlay.set_alpha(220)
            self.overlay.fill((0, 0, 0))
            self.screen.blit(self.overlay, (0, 0))
            modal_w = min(int(self.width * 0.42), 520)
            modal_h = min(int(self.height * 0.8), 560)
            modal_x = self.width // 2 - modal_w // 2
            modal_y = self.height // 2 - modal_h // 2
            theme.draw_dialog(self.screen, pygame.Rect(modal_x, modal_y, modal_w, modal_h),
                              accent=theme.PRIMARY)
            title_surf = font.render("网易云音乐扫码登录", True, theme.FOREGROUND)
            self.screen.blit(title_surf, title_surf.get_rect(center=(self.width // 2, modal_y + int(modal_h * 0.1))))
            qr_surf = get_music_manager().netease.qr_surface
            if qr_surf is not None:
                qr_size = min(int(modal_w * 0.62), int(modal_h * 0.55))
                qr_img = pygame.transform.smoothscale(qr_surf, (qr_size, qr_size))
                qr_rect = qr_img.get_rect(center=(self.width // 2, modal_y + int(modal_h * 0.44)))
                self.screen.blit(qr_img, qr_rect)
            else:
                fail_surf = small_font.render("二维码生成失败，请关闭后重试", True, theme.DESTRUCTIVE)
                self.screen.blit(fail_surf, fail_surf.get_rect(
                    center=(self.width // 2, modal_y + int(modal_h * 0.44))))
            status_text = music_status.get('login_status') or '请使用网易云音乐 App 扫码登录'
            status_surf = small_font.render(status_text, True, theme.MUTED_FG)
            self.screen.blit(status_surf, status_surf.get_rect(
                center=(self.width // 2, modal_y + int(modal_h * 0.78))))
            cancel_rect = pygame.Rect(self.width // 2 - int(self.width * 0.07),
                                      modal_y + int(modal_h * 0.86),
                                      int(self.width * 0.14), int(self.height * 0.055))
            self.buttons.append({'action': 'music_login_cancel', 'rect': cancel_rect})
            theme.draw_button(self.screen, cancel_rect, "取消", small_font, variant='secondary',
                              hover=cancel_rect.collidepoint(mouse), radius_px=theme.RADIUS_MD)

        # 设置确认弹窗为模态：只保留弹窗自身按钮，禁止点击穿透到底层设置项
        if game_state.reset_confirm:
            self.buttons = [b for b in self.buttons if b['action'].startswith('reset_confirm_')]
        elif game_state.unsaved_changes_confirm:
            self.buttons = [b for b in self.buttons if b['action'].startswith('unsaved_confirm_')]
        elif music_status.get('source') == 'netease' and music_status.get('login_active'):
            self.buttons = [b for b in self.buttons if b['action'].startswith('music_login_')]