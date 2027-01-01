import pygame
import os
import math
from settings import *
from utils import get_font, get_pixel_font, draw_health_bar, wrap_text, get_ui_scale
from resources import resource_manager, scale_contain
from . import get_attribute_name
from . import theme

_skill_icon_raw = {}
_skill_icon_scaled = {}


def get_skill_icon(char_class, skill_index, size):
    """按职业+技能序号加载 ui/skills 图标并缓存缩放结果, 无映射时返回 None。"""
    from data.classes import SKILL_ICON_IDS
    ids = SKILL_ICON_IDS.get(str(char_class).lower())
    if not ids or skill_index < 0 or skill_index >= len(ids):
        return None
    icon_id = ids[skill_index]
    size = max(8, int(size))
    key = (icon_id, size)
    if key in _skill_icon_scaled:
        return _skill_icon_scaled[key]
    raw = _skill_icon_raw.get(icon_id)
    if raw is None:
        path = os.path.join(PATHS['UI'], 'skills', f'{icon_id}.png')
        raw = False
        if os.path.exists(path):
            try:
                raw = pygame.image.load(path).convert_alpha()
            except Exception:
                raw = False
        _skill_icon_raw[icon_id] = raw
    if raw is False:
        _skill_icon_scaled[key] = None
        return None
    scaled = scale_contain(raw, size, size, smooth=True)
    _skill_icon_scaled[key] = scaled
    return scaled


class BattleUIMixin:
    """战斗界面相关渲染方法"""

    SKILL_TYPE_COLORS = {
        'physical': COLORS['SKILL_PHYSICAL'],
        'fire': COLORS['SKILL_FIRE'],
        'ice': COLORS['SKILL_ICE'],
        'lightning': COLORS['SKILL_LIGHTNING'],
        'heal': COLORS['SKILL_HEAL'],
        'shield': COLORS['SHIELD_BLUE'],
        'buff': COLORS['ATK_UP'],
        'poison': COLORS['SKILL_POISON'],
        'shadow': COLORS['SKILL_SHADOW'],
        'poison_damage': COLORS['SKILL_POISON'],
        'debuff_damage': COLORS['DEF_DOWN'],
        'multi_hit': COLORS['SKILL_MULTI'],
        'drain': COLORS['SKILL_DRAIN'],
        'cleanse': COLORS['SKILL_CLEANSE'],
        'shield_heal': COLORS['SHIELD_BLUE'],
    }
    SKILL_TYPE_NAMES = {
        'physical': '物理', 'fire': '火焰', 'ice': '冰霜', 'lightning': '雷电', 'shadow': '暗影',
        'heal': '治疗', 'shield': '护盾', 'buff': '增益', 'poison': '中毒',
        'poison_damage': '毒伤', 'debuff_damage': '减益', 'multi_hit': '连击',
        'drain': '吸血', 'cleanse': '净化', 'shield_heal': '护盾治疗',
    }

    STATUS_ICONS = {
        'poison': ('毒', COLORS['POISON_GREEN']),
        'atk_up': ('攻↑', COLORS['ATK_UP']),
        'atk_down': ('攻↓', COLORS['ATK_DOWN']),
        'def_up': ('防↑', COLORS['DEF_UP']),
        'def_down': ('防↓', COLORS['DEF_DOWN']),
        'stun': ('晕', COLORS['STUN_YELLOW']),
        'guard': ('守', COLORS['SHIELD_BLUE']),
        'counter': ('反', COLORS['HIGHLIGHT_BORDER']),
    }

    def _wrap_topbar_text(self, text, font, max_width, max_lines=2):
        """按像素宽度换行，超出最大行数时在末行追加省略号。"""
        text = str(text or '')
        if not text or max_width <= 0:
            return ['']
        lines = []
        remaining = text
        while remaining and len(lines) < max_lines:
            if font.size(remaining)[0] <= max_width:
                lines.append(remaining)
                remaining = ''
                break
            lo, hi = 1, len(remaining)
            while lo < hi:
                mid = (lo + hi + 1) // 2
                if font.size(remaining[:mid])[0] <= max_width:
                    lo = mid
                else:
                    hi = mid - 1
            cut = max(1, lo)
            lines.append(remaining[:cut])
            remaining = remaining[cut:]
        if remaining and lines:
            last = lines[-1]
            while last and font.size(last + '…')[0] > max_width:
                last = last[:-1]
            lines[-1] = last + '…'
        return lines or ['']

    def draw_top_bar(self, player, enemy=None, game_state=None):
        """绘制顶部状态栏（左玩家 / 中战况信息 / 右敌人 三栏布局，互不遮挡）"""
        bar_h = self.top_bar_height
        strip = pygame.Surface((self.width, bar_h), pygame.SRCALPHA)
        strip.fill((*theme.CARD, 224))
        self.screen.blit(strip, (0, 0))
        pygame.draw.line(self.screen, theme.PRIMARY, (0, bar_h - 2), (self.width, bar_h - 2), 1)

        pad_x = int(self.width * 0.012)
        gap = int(self.height * 0.004)
        gap_x = max(8, int(self.width * 0.010))
        font = get_font('MEDIUM')
        small_font = get_font('SMALL')
        block_w = int(self.width * 0.30)
        y0 = int(self.height * 0.008)
        bar_h_px = small_font.get_height() + 4
        exp_h = small_font.get_height() + 2

        # 中央信息栏独立面板，避免楼层/台词/意图与左右状态块文字重叠
        center_left = pad_x + block_w + gap_x
        center_right = self.width - pad_x - block_w - gap_x
        center_w = max(120, center_right - center_left)
        center_panel = pygame.Rect(center_left, max(2, y0 - 2), center_w,
                                   max(24, bar_h - max(4, y0 * 2 - 2)))
        pygame.draw.rect(self.screen, theme.CARD_ELEVATED, center_panel,
                         border_radius=theme.radius(theme.RADIUS_SM))
        pygame.draw.rect(self.screen, theme.BORDER_STRONG, center_panel, 1,
                         border_radius=theme.radius(theme.RADIUS_SM))

        if game_state and game_state.active_menu != 'equipment':
            x = pad_x
            name_row_h = font.get_height()
            name_text = f"{player.name} Lv.{player.level}"
            name_surf = font.render(theme.truncate_text(name_text, font, int(block_w * 0.5)),
                                    True, COLORS['WHITE'])
            self.screen.blit(name_surf, (x, y0))

            # 金币右对齐到玩家信息块右缘
            gold_right = x + block_w
            if self.gold_icon:
                icon_sz = small_font.get_height() + 2
                icon_scaled = pygame.transform.scale(self.gold_icon, (icon_sz, icon_sz))
                gold_surf = font.render(str(player.gold), True, COLORS['GOLD'])
                gx = gold_right - gold_surf.get_width()
                gold_left = gx - icon_sz - 4
                self.screen.blit(gold_surf, (gx, y0))
                self.screen.blit(icon_scaled, (gold_left, y0 + (name_row_h - icon_sz) // 2))
            else:
                gold_surf = font.render(f"金币 {player.gold}", True, COLORS['GOLD'])
                gx = gold_right - gold_surf.get_width()
                gold_left = gx
                self.screen.blit(gold_surf, (gx, y0))

            # 状态效果紧跟名字显示在同一行，超出可用宽度时自动折叠
            status_x = x + name_surf.get_width() + 8
            status_max_w = max(0, gold_left - 6 - status_x)
            self._draw_status_effects(player, status_x,
                                      y0 + (name_row_h - small_font.get_height()) // 2,
                                      small_font, 'horizontal', max_width=status_max_w)

            y = y0 + name_row_h + gap
            draw_health_bar(self.screen, x, y, block_w, bar_h_px,
                           player.hp, player.max_hp, COLORS['HP_GREEN'], COLORS['HP_RED'])
            y += bar_h_px + gap
            draw_health_bar(self.screen, x, y, block_w, bar_h_px,
                           player.mp, player.max_mp, COLORS['MP_BLUE'], COLORS['DARK_BLUE'])
            y += bar_h_px + gap
            exp_ratio = player.exp / player.exp_to_next if player.exp_to_next > 0 else 0
            exp_ratio = max(0.0, min(1.0, exp_ratio))
            pygame.draw.rect(self.screen, (40, 32, 26), (x, y, block_w, exp_h))
            pygame.draw.rect(self.screen, COLORS['EXP_BAR'], (x, y, int(block_w * exp_ratio), exp_h))
            pygame.draw.rect(self.screen, COLORS['DARK_GRAY'], (x, y, block_w, exp_h), 1)
            exp_text = small_font.render(f"EXP {player.exp}/{player.exp_to_next}", True, COLORS['WHITE'])
            self.screen.blit(exp_text, exp_text.get_rect(center=(x + block_w // 2, y + exp_h // 2)))

        # 中央信息栏：楼层+速度 / BOSS 登场台词 / 敌方意图 / 上场统计
        if game_state:
            battle_active = getattr(game_state, 'battle_active', False)
            floor_label = f"第 {game_state.dungeon_floor} 层"
            try:
                from world_map import get_active_region_id, get_region
                rid = get_active_region_id(game_state)
                if rid != 'main':
                    floor_label += f" · {get_region(rid)['name']}"
            except Exception:
                pass
            speed_surf = None
            if battle_active:
                from utils import get_battle_speed
                speed = get_battle_speed(game_state.settings)
                speed_surf = small_font.render(f"速度 {speed}x", True, COLORS['CYAN'])
            speed_pill_w = (speed_surf.get_width() + 10) if speed_surf else 0
            floor_max_w = max(40, center_w - 20 - (speed_pill_w + 8 if speed_surf else 0))
            floor_surf = font.render(theme.truncate_text(floor_label, font, floor_max_w),
                                     True, COLORS['FLOOR_GRAY'])
            total_w = floor_surf.get_width() + ((speed_pill_w + 8) if speed_surf else 0)
            start_x = center_left + max(6, (center_w - total_w) // 2)
            floor_rect = floor_surf.get_rect(midleft=(start_x, y0 + font.get_height() // 2))
            self.screen.blit(floor_surf, floor_rect)
            # 战斗速度快捷切换(1x/2x/3x), 战斗中点击即可循环切换
            if speed_surf:
                speed_rect = speed_surf.get_rect(midleft=(floor_rect.right + 8, floor_rect.centery))
                speed_rect.inflate_ip(10, 4)
                speed_rect.clamp_ip(center_panel.inflate(-4, -2))
                game_state.ui_battle_speed_rect = speed_rect
                pygame.draw.rect(self.screen, theme.CARD, speed_rect,
                                 border_radius=theme.radius(theme.RADIUS_SM))
                pygame.draw.rect(self.screen, theme.BORDER_STRONG, speed_rect, 1,
                                 border_radius=theme.radius(theme.RADIUS_SM))
                self.screen.blit(speed_surf, speed_surf.get_rect(center=speed_rect.center))
            else:
                game_state.ui_battle_speed_rect = None
            row_y = y0 + font.get_height() + 4
            # BOSS 战前登场台词（前 2 回合展示）：独立卡片 + 最多两行换行
            boss_line = getattr(game_state, 'boss_dialogue', None)
            show_dialogue = bool(boss_line and battle_active
                                 and getattr(game_state, 'turn_count', 0) <= 2)
            if show_dialogue:
                speaker = str(boss_line.get('speaker', 'BOSS') or 'BOSS')
                line_text = str(boss_line.get('text', '') or '')
                # 台词已包含说话者名字时去除重复前缀
                if line_text.startswith(speaker):
                    line_text = line_text[len(speaker):].lstrip(' ：:，,')
                display_text = f"{speaker}：{line_text}" if line_text else speaker
                lines = self._wrap_topbar_text(display_text, small_font,
                                               max(40, center_w - 28), max_lines=2)
                line_h = small_font.get_height() + 1
                box_h = len(lines) * line_h + 5
                box_rect = pygame.Rect(center_left + 6, row_y, center_w - 12, box_h)
                pygame.draw.rect(self.screen, (46, 30, 28), box_rect, border_radius=4)
                pygame.draw.rect(self.screen, (190, 120, 95), box_rect, 1, border_radius=4)
                pygame.draw.rect(self.screen, (255, 170, 90),
                                 (box_rect.x + 2, box_rect.y + 3, 3, box_rect.height - 6),
                                 border_radius=2)
                for i, line in enumerate(lines):
                    line_surf = small_font.render(line, True, (255, 218, 170))
                    self.screen.blit(line_surf, (box_rect.x + 10, box_rect.y + 2 + i * line_h))
                row_y = box_rect.bottom + 3

            # 敌方意图预告(普通/精英为下回合实际行动, BOSS为阶段与技能预告)
            intent = None
            if (enemy and enemy.is_alive and battle_active
                    and hasattr(enemy, 'get_intent_label')):
                intent = enemy.get_intent_label()
            if intent:
                danger = any(k in intent for k in ('BOSS', '狂暴', '重击'))
                intent_color = (255, 140, 110) if danger else (255, 220, 150)
                prefix = "⚠ 敌方意图: " if danger else "敌方意图: "
                intent_text = theme.truncate_text(prefix + intent, small_font,
                                                  max(40, center_w - 26))
                intent_surf = small_font.render(intent_text, True, intent_color)
                pill_w = min(center_w - 12, intent_surf.get_width() + 14)
                pill_h = small_font.get_height() + 4
                pill_y = min(row_y, max(center_panel.top + 2,
                                        center_panel.bottom - pill_h - 2))
                pill_rect = pygame.Rect(center_left + (center_w - pill_w) // 2,
                                        pill_y, pill_w, pill_h)
                pygame.draw.rect(self.screen, (48, 38, 30), pill_rect, border_radius=4)
                pygame.draw.rect(self.screen, intent_color, pill_rect, 1, border_radius=4)
                self.screen.blit(intent_surf, intent_surf.get_rect(center=pill_rect.center))
            elif not battle_active:
                # 非战斗状态展示上一场战斗统计(总伤害/承伤/治疗/最高连击)
                last_stats = getattr(game_state, 'last_battle_stats', None) or {}
                if last_stats:
                    stat_text = (f"上场统计：伤害 {last_stats.get('damage_dealt', 0)} · "
                                 f"承伤 {last_stats.get('damage_taken', 0)} · "
                                 f"治疗 {last_stats.get('healing_done', 0)} · "
                                 f"最高连击 {last_stats.get('max_combo', 0)}")
                    stat_text = theme.truncate_text(stat_text, small_font,
                                                    max(40, center_w - 16))
                    stat_surf = small_font.render(stat_text, True, (150, 220, 255))
                    self.screen.blit(stat_surf, stat_surf.get_rect(
                        midtop=(center_left + center_w // 2, row_y)))

        if enemy and enemy.is_alive:
            ex = self.width - pad_x - block_w
            enemy_name = theme.truncate_text(f"◆ {enemy.name} Lv.{enemy.level}", font, block_w)
            enemy_name_surf = font.render(enemy_name, True, COLORS['ENEMY_NAME'])
            self.screen.blit(enemy_name_surf, (ex, y0))

            y = y0 + font.get_height() + gap
            draw_health_bar(self.screen, ex, y, block_w, bar_h_px,
                           enemy.hp, enemy.max_hp, COLORS['HP_RED'], COLORS['HP_RED'])
            y += bar_h_px + gap
            if enemy.max_mp > 0:
                draw_health_bar(self.screen, ex, y, block_w, bar_h_px,
                               enemy.mp, enemy.max_mp, COLORS['MP_BLUE'], COLORS['DARK_BLUE'])
                y += bar_h_px + gap
            self._draw_status_effects(enemy, ex, y, small_font, 'horizontal',
                                      max_width=block_w)

    def draw_battle_area(self, player, enemy, game_state, delta_time=0):
        """绘制战斗区域"""
        font = get_font('LARGE')
        small_font = get_font('SMALL')

        center_x = self.width // 2
        center_y = (self.battle_top + self.battle_bottom) // 2

        player_x = int(self.width * 0.15)
        player_y = center_y

        player_image = resource_manager.get_player_frame(delta_time, player.char_class)
        if player_image:
            max_w = int(min(self.width, self.height) * 0.22)
            max_h = max(int((self.battle_bottom - self.battle_top) * 0.72), int(min(self.width, self.height) * 0.18))
            scaled_image = scale_contain(player_image, max_w, max_h, smooth=True)
            image_rect = scaled_image.get_rect(center=(player_x, player_y))
            self.screen.blit(scaled_image, image_rect)
            image_bottom = image_rect.bottom
            player_rect = image_rect
        else:
            circle_radius = int(min(self.width, self.height) * 0.06)
            pygame.draw.circle(self.screen, COLORS['BLUE'], (player_x, player_y), circle_radius)
            pygame.draw.circle(self.screen, COLORS['LIGHT_GRAY'], (player_x, player_y), circle_radius, 2)
            image_bottom = player_y + circle_radius
            player_rect = pygame.Rect(player_x - circle_radius, player_y - circle_radius,
                                      circle_radius * 2, circle_radius * 2)
        game_state.ui_battle_player_rect = player_rect

        name_surf = small_font.render(player.name, True, COLORS['WHITE'])
        hp_text = small_font.render(f"HP: {player.hp}/{player.max_hp}", True, COLORS['HP_GREEN'])
        self._draw_battle_label(player_x, image_bottom + 2, name_surf, hp_text, small_font)

        if hasattr(game_state, 'get_enemies'):
            battle_enemies = game_state.get_enemies()
        else:
            battle_enemies = [enemy] if enemy is not None else []
        alive_enemies = [e for e in battle_enemies if e is not None and getattr(e, 'is_alive', False)]
        total_enemies = max(1, len(battle_enemies))
        enemy_rects = []
        selected_rect = None
        enemy_y = center_y
        for unit in battle_enemies:
            if unit is None or not getattr(unit, 'is_alive', False):
                continue
            enemy_x = int(self.width * float(getattr(unit, 'battle_x', 0.85)))
            enemy_image = (resource_manager.get_enemy_frame(unit.image_name)
                           if hasattr(unit, 'image_name') and unit.image_name else None)
            size_scale = 1.0 if total_enemies <= 1 else (0.78 if total_enemies == 2 else 0.62)
            if enemy_image:
                max_w = int(min(self.width, self.height) * 0.22 * size_scale)
                max_h = max(int((self.battle_bottom - self.battle_top) * 0.72 * size_scale),
                            int(min(self.width, self.height) * 0.18 * size_scale))
                scaled_image = scale_contain(enemy_image, max_w, max_h, smooth=False)
                image_rect = scaled_image.get_rect(center=(enemy_x, enemy_y))
                self.screen.blit(scaled_image, image_rect)
                enemy_bottom = image_rect.bottom
                unit_rect = image_rect
            else:
                if "魔王" in unit.name or "龙" in unit.name:
                    color = COLORS['RED']
                elif "狼" in unit.name or "蝙蝠" in unit.name:
                    color = (150, 150, 150)
                elif "哥布林" in unit.name:
                    color = (50, 200, 80)
                elif "骷髅" in unit.name or "亡灵" in unit.name:
                    color = COLORS['FLOOR_GRAY']
                else:
                    color = (100, 200, 100)

                circle_radius = int(min(self.width, self.height) * 0.06 * size_scale)
                pygame.draw.circle(self.screen, color, (enemy_x, enemy_y), circle_radius)
                pygame.draw.circle(self.screen, COLORS['LIGHT_GRAY'], (enemy_x, enemy_y), circle_radius, 2)
                enemy_bottom = enemy_y + circle_radius
                unit_rect = pygame.Rect(enemy_x - circle_radius, enemy_y - circle_radius,
                                        circle_radius * 2, circle_radius * 2)

            is_target = (unit is game_state.current_enemy)
            if is_target and len(alive_enemies) > 1:
                pygame.draw.rect(self.screen, COLORS['GOLD'], unit_rect.inflate(14, 14), 3, border_radius=8)
                target_surf = small_font.render("目标", True, COLORS['GOLD'])
                self.screen.blit(target_surf, target_surf.get_rect(
                    center=(unit_rect.centerx, unit_rect.top - 12)))
            enemy_rects.append((unit, unit_rect))
            if is_target:
                selected_rect = unit_rect

            name_surf = small_font.render(unit.name, True, COLORS['GOLD'] if is_target else COLORS['WHITE'])
            hp_text = small_font.render(f"HP: {unit.hp}/{unit.max_hp}", True, COLORS['HP_RED'])
            self._draw_battle_label(enemy_x, enemy_bottom + 2, name_surf, hp_text, small_font)
        enemy_rect = selected_rect
        game_state.ui_battle_enemy_rect = enemy_rect
        game_state.ui_battle_enemy_rects = enemy_rects

        # 行动菜单中鼠标悬停角色/敌人立绘: 高亮边框并提示可点击查看信息/切换目标
        if (game_state.battle_active and game_state.active_menu in ('action', None)
                and game_state.settings.get('show_tips', True)):
            mouse_pos = pygame.mouse.get_pos()
            hover_targets = [(player_rect, "点击查看角色状态")]
            for unit, rect in enemy_rects:
                if len(alive_enemies) > 1 and unit is not game_state.current_enemy:
                    hover_targets.append((rect, "点击切换攻击目标"))
                else:
                    hover_targets.append((rect, "点击查看敌人信息"))
            for rect, tip_text in hover_targets:
                if rect and rect.collidepoint(mouse_pos):
                    pygame.draw.rect(self.screen, COLORS['GOLD'], rect.inflate(12, 12), 2, border_radius=6)
                    tip_surf = small_font.render(tip_text, True, COLORS['GOLD'])
                    tip_rect = tip_surf.get_rect(center=(rect.centerx, rect.top - 16))
                    tip_rect.clamp_ip(pygame.Rect(4, 4, self.width - 8, self.height - 8))
                    bg_surf = pygame.Surface((tip_rect.width + 12, tip_rect.height + 6), pygame.SRCALPHA)
                    bg_surf.fill((15, 15, 30, 215))
                    self.screen.blit(bg_surf, (tip_rect.x - 6, tip_rect.y - 3))
                    self.screen.blit(tip_surf, tip_rect)

        if game_state.battle_active:
            time_left = None
            if getattr(game_state, 'is_coop_battle', lambda: False)():
                local_player = game_state.get_player(getattr(game_state, 'local_player_id', None))
                current = game_state.get_player(getattr(game_state, 'current_actor_id', None))
                if local_player is not None and local_player.is_dead():
                    turn_text = "◆ 你已阵亡 · 等待队友赢得战斗后自动扶起"
                elif current is not None:
                    is_local = getattr(current, 'actor_id', None) == getattr(game_state, 'local_player_id', None)
                    turn_text = f"◆ {current.name}{'（你）' if is_local else ''} 的回合"
                else:
                    turn_text = "◆ 队伍回合"
                getter = getattr(game_state, 'get_turn_time_left', None)
                if callable(getter):
                    time_left = getter()
                if time_left is not None:
                    turn_text += f" · 剩余 {int(time_left + 0.999)}s"
            else:
                turn_text = "◆ 玩家回合" if game_state.player_turn else "◆ 敌人回合"
            if time_left is not None and time_left <= 5:
                turn_color = COLORS['RED']
            else:
                turn_color = COLORS['GREEN'] if game_state.player_turn else COLORS['RED']
            turn_surf = font.render(turn_text, True, turn_color)
            self.screen.blit(turn_surf, turn_surf.get_rect(
                center=(center_x, self.battle_top + font.get_height() // 2 + 4)))

        if alive_enemies:
            vs_font = get_font('TITLE')
            vs_surf = vs_font.render("VS", True, COLORS['GOLD'])
            self.screen.blit(vs_surf, vs_surf.get_rect(center=(center_x, center_y)))

        # 多人合作时绘制全队头像与血条，高亮当前行动者
        if getattr(game_state, 'is_coop_battle', lambda: False)():
            self.draw_party_panel(game_state)

        self._draw_battle_effects(game_state)
        self._draw_floating_texts(game_state)

    def draw_party_panel(self, game_state):
        """在战斗区域底部居中绘制全部队友头像、名称与血条。"""
        players = [p for p in (getattr(game_state, 'players', None) or {}).values() if p is not None]
        if len(players) <= 1:
            return
        from . import get_char_image
        small_font = get_font('SMALL')
        card_h = max(int(self.height * 0.085), small_font.get_height() * 2 + 18)
        gap = max(4, int(self.width * 0.008))
        max_w = int(self.width * 0.54)
        card_w = max(96, min(int(self.width * 0.16), (max_w - gap * (len(players) - 1)) // len(players)))
        total_w = card_w * len(players) + gap * (len(players) - 1)
        x0 = (self.width - total_w) // 2
        y = self.battle_bottom - card_h - max(4, int(self.height * 0.008))
        current_id = getattr(game_state, 'current_actor_id', None)
        local_id = getattr(game_state, 'local_player_id', None)
        party_rects = []

        for i, member in enumerate(players):
            rect = pygame.Rect(x0 + i * (card_w + gap), y, card_w, card_h)
            party_rects.append(rect)
            dead = member.is_dead() if hasattr(member, 'is_dead') else member.hp <= 0
            actor_id = getattr(member, 'actor_id', None)
            active = (not dead) and actor_id == current_id
            bg = pygame.Surface(rect.size, pygame.SRCALPHA)
            bg.fill((18, 24, 42, 225))
            self.screen.blit(bg, rect.topleft)
            border = COLORS['GOLD'] if active else ((119, 94, 73) if dead else (152, 121, 94))
            pygame.draw.rect(self.screen, border, rect, 2 if active else 1, border_radius=6)

            avatar_size = card_h - 8
            avatar = get_char_image(member)
            ax = rect.x + 4
            ay = rect.centery - avatar_size // 2
            if avatar is not None:
                scaled = scale_contain(avatar, avatar_size, avatar_size, smooth=True)
                self.screen.blit(scaled, scaled.get_rect(center=(ax + avatar_size // 2, rect.centery)))
            else:
                pygame.draw.circle(self.screen, COLORS['BLUE'],
                                   (ax + avatar_size // 2, rect.centery), avatar_size // 2)
            if dead:
                veil = pygame.Surface((avatar_size, avatar_size), pygame.SRCALPHA)
                veil.fill((0, 0, 0, 130))
                self.screen.blit(veil, (ax, ay))

            text_x = ax + avatar_size + 6
            text_w = max(10, rect.right - text_x - 4)
            name = member.name + ("（你）" if actor_id == local_id else "")
            name_surf = small_font.render(name, True, (150, 150, 160) if dead else COLORS['WHITE'])
            if name_surf.get_width() > text_w:
                short = name
                while short and small_font.size(short + "…")[0] > text_w:
                    short = short[:-1]
                name_surf = small_font.render(short + "…", True, COLORS['WHITE'])
            self.screen.blit(name_surf, (text_x, rect.y + 3))

            hp_color = (120, 120, 130) if dead else COLORS['HP_GREEN']
            hp_text = "阵亡" if dead else f"HP {member.hp}/{member.max_hp}"
            hp_surf = small_font.render(hp_text, True, hp_color)
            hp_y = rect.y + 3 + small_font.get_height() + 1
            self.screen.blit(hp_surf, (text_x, hp_y))
            bar_y = hp_y + small_font.get_height() + 1
            bar_h = max(4, rect.bottom - bar_y - 3)
            ratio = 0.0 if dead else max(0.0, min(1.0, member.hp / max(1, member.max_hp)))
            pygame.draw.rect(self.screen, (40, 32, 26), (text_x, bar_y, text_w, bar_h))
            pygame.draw.rect(self.screen, hp_color, (text_x, bar_y, int(text_w * ratio), bar_h))
            pygame.draw.rect(self.screen, COLORS['DARK_GRAY'], (text_x, bar_y, text_w, bar_h), 1)
        game_state.ui_battle_party_rects = party_rects

    def _draw_battle_effects(self, game_state):
        """渲染战斗特效帧动画（火/冰/雷/毒/暴击/治疗等），按锚点对齐并清理过期条目。"""
        fx_list = getattr(game_state, 'battle_effects', None)
        if not fx_list:
            return
        if not game_state.settings.get('battle_animation', True):
            game_state.battle_effects = []
            return
        try:
            import effects as fx
        except Exception:
            return
        from game_clock import now_ms
        from utils import get_battle_speed
        speed = get_battle_speed(game_state.settings)
        now = now_ms()
        window_scale = max(0.5, self.height / 720.0)
        alive = []
        for entry in fx_list:
            name = entry.get('name')
            cfg = fx.get_effect_def(name)
            if not cfg:
                continue
            frames = fx.get_effect_frames(name)
            if not frames:
                continue
            fps = max(1, int(cfg.get('fps', 30)))
            elapsed = max(0, now - entry.get('start_time', now)) * speed
            if elapsed >= len(frames) * 1000.0 / fps:
                continue
            alive.append(entry)
            frame_idx = min(len(frames) - 1, int(elapsed * fps / 1000.0))
            scale = float(cfg.get('scale', 1.0)) * window_scale
            surf = fx.get_scaled_effect_frame(name, frame_idx, scale)
            if surf is None:
                continue
            origin = cfg.get('origin') or (frames[0].get_width() // 2, frames[0].get_height() // 2)
            ax = int(entry.get('x', 0.5) * self.width) - int(round(origin[0] * scale))
            ay = int(entry.get('y', 0.4) * self.height) - int(round(origin[1] * scale))
            self.screen.blit(surf, (ax, ay))
        if len(alive) != len(fx_list):
            game_state.battle_effects = alive

    def _draw_floating_texts(self, game_state):
        """渲染战斗伤害飘字: 向上漂移+渐隐, 约 800ms 生命周期, 过期条目在此清理。"""
        texts = getattr(game_state, 'battle_floating_texts', None)
        if not texts:
            return
        if not game_state.settings.get('battle_animation', True):
            # 关闭战斗动画时直接清理飘字, 不播放动画
            game_state.battle_floating_texts = []
            return
        from game_clock import now_ms
        from utils import get_battle_speed
        speed = get_battle_speed(game_state.settings)
        now = now_ms()
        duration = 800
        alive = []
        for t in texts:
            elapsed = (now - t.get('start_time', now)) * speed
            if elapsed >= duration:
                continue
            alive.append(t)
            progress = elapsed / duration
            x = int(t['x'] * self.width)
            # 水平钳制, 长文本(如 暴击!-1200)不越出屏幕
            x = max(int(self.width * 0.08), min(x, int(self.width * 0.92)))
            y = int(t['y'] * self.height) - int(progress * self.height * 0.10)
            alpha = max(0, int(255 * (1 - progress)))
            font = get_pixel_font(base_size=34) if t.get('big') else get_pixel_font(base_size=22)
            shadow = font.render(t['text'], True, COLORS['BLACK'])
            shadow.set_alpha(min(alpha, 200))
            surf = font.render(t['text'], True, t['color'])
            surf.set_alpha(alpha)
            rect = surf.get_rect(center=(x, y))
            self.screen.blit(shadow, rect.move(2, 2))
            self.screen.blit(surf, rect)
        if len(alive) != len(texts):
            game_state.battle_floating_texts = alive

    def _draw_battle_label(self, center_x, top_y, name_surf, hp_surf, font):
        """在角色脚下绘制带半透明深色底板的名称/HP 标签, 保证亮色背景上可读。"""
        pad_x = 8
        line_gap = 2
        label_w = max(name_surf.get_width(), hp_surf.get_width()) + pad_x * 2
        label_h = font.get_height() * 2 + line_gap + 6
        label_bg = pygame.Surface((label_w, label_h), pygame.SRCALPHA)
        label_bg.fill((12, 12, 22, 150))
        self.screen.blit(label_bg, (center_x - label_w // 2, top_y))
        name_rect = name_surf.get_rect(center=(center_x, top_y + 3 + font.get_height() // 2))
        hp_rect = hp_surf.get_rect(center=(center_x, top_y + 3 + font.get_height() + line_gap + font.get_height() // 2))
        self.screen.blit(name_surf, name_rect)
        self.screen.blit(hp_surf, hp_rect)

    def draw_log_area(self, game_state):
        """绘制日志区域"""
        log_top = self.log_top + 5
        font = get_font('SMALL')

        self.log_bg.set_alpha(196)
        self.log_bg.fill(theme.BG)
        self.screen.blit(self.log_bg, (0, self.log_top + 2))
        pygame.draw.line(self.screen, theme.BORDER, (0, self.log_top + 2), (self.width, self.log_top + 2), 1)

        y = log_top + 2
        line_h = font.get_height() + 2
        max_lines = max(1, (self.log_height - 10) // line_h)

        messages = game_state.log_messages[-max_lines:] if game_state.log_messages else []

        # 文字速度设置: 控制最新一条日志的打字机显示速度(fast 直接完整显示)
        text_speed = game_state.settings.get('text_speed', 'normal')
        chars_per_sec = {'slow': 22, 'normal': 60, 'fast': 0}.get(text_speed, 60)
        if chars_per_sec > 0:
            from utils import get_battle_speed
            chars_per_sec *= get_battle_speed(game_state.settings)
        if messages:
            anim_key = (len(messages), messages[-1][0], messages[-1][1])
            now = pygame.time.get_ticks()
            if anim_key != self._log_anim_key:
                self._log_anim_key = anim_key
                self._log_anim_start = now
            elapsed_ms = max(0, now - self._log_anim_start)
        else:
            elapsed_ms = 0

        for i, (msg, color) in enumerate(messages):
            max_text_w = int(self.width) - 20
            if font.size(msg)[0] > max_text_w:
                ellipsis = "..."
                msg_text = msg
                while msg_text and font.size(msg_text + ellipsis)[0] > max_text_w:
                    msg_text = msg_text[:-1]
                msg = msg_text + ellipsis
            # 仅最新一条日志使用打字机效果, 历史日志完整显示
            if chars_per_sec > 0 and i == len(messages) - 1:
                visible = int(elapsed_ms * chars_per_sec / 1000.0)
                if visible < len(msg):
                    msg = msg[:visible]
            if not msg:
                y += line_h
                continue
            text_surf = font.render(msg, True, color)
            self.screen.blit(text_surf, (10, y))
            y += line_h

    def _draw_status_effects(self, entity, x, y, font, layout='vertical', max_width=None):
        """通用状态效果渲染：支持垂直/水平布局；水平布局可限制宽度并折叠溢出项。"""
        step = max(int(self.height * 0.022), font.get_height() + 2) if layout == 'vertical' else 0
        items = []
        if hasattr(entity, 'shield') and entity.shield > 0:
            items.append((f"盾{entity.shield}", COLORS['SHIELD_BLUE']))
        for b in getattr(entity, 'buffs', []):
            icon_info = self.STATUS_ICONS.get(b['type'])
            if icon_info:
                items.append((f"{icon_info[0]}({b['duration']})", icon_info[1]))
        if layout == 'vertical':
            for i, (txt, color) in enumerate(items):
                self.screen.blit(font.render(txt, True, color), (x, y + i * step))
            return
        offset = 0
        gap = 6
        for i, (txt, color) in enumerate(items):
            surf = font.render(txt, True, color)
            remaining = None if max_width is None else max_width - offset
            if remaining is not None and surf.get_width() > remaining:
                more = len(items) - i
                more_surf = font.render(f"+{more}", True, COLORS['LIGHT_GRAY'])
                if more_surf.get_width() <= remaining:
                    self.screen.blit(more_surf, (x + offset, y))
                break
            self.screen.blit(surf, (x + offset, y))
            offset += surf.get_width() + gap

    def draw_skill_detail(self, game_state):
        """在战斗区域底部绘制半透明技能信息面板，不占用日志区域"""
        player = game_state.player
        idx = getattr(player, 'selected_skill_index', 0)
        if idx >= len(player.skills):
            return
        skill = player.skills[idx]
        small_font = get_font('SMALL')
        medium_font = get_font('MEDIUM')

        skill_type = skill.get('type', 'physical')
        type_color = self.SKILL_TYPE_COLORS.get(skill_type, COLORS['FLOOR_GRAY'])
        type_name = self.SKILL_TYPE_NAMES.get(skill_type, skill_type)
        skill_lvl = player.skill_levels[idx] if hasattr(player, 'skill_levels') else 1
        max_lvl = player.get_skill_max_level() if hasattr(player, 'get_skill_max_level') else 5
        unlocked = player.is_skill_unlocked(idx) if hasattr(player, 'is_skill_unlocked') else True
        unlock_level = player.get_skill_unlock_level(idx) if hasattr(player, 'get_skill_unlock_level') else 1

        scale = get_ui_scale()
        panel_h = int(self.height * 0.17)
        panel_y = self.log_top - panel_h
        panel_w = self.width
        panel_x = 0

        panel_surf = pygame.Surface((panel_w, panel_h), pygame.SRCALPHA)
        panel_surf.fill((*theme.POPOVER, 230))
        self.screen.blit(panel_surf, (panel_x, panel_y))
        pygame.draw.line(self.screen, type_color, (0, panel_y), (panel_w, panel_y), 2)

        y = panel_y + int(self.height * 0.008)
        x = int(self.width * 0.02)

        # 技能图标(位于面板左侧)
        icon_size = max(16, panel_h - int(16 * scale))
        icon = get_skill_icon(getattr(player, 'char_class', ''), idx, icon_size)
        if icon:
            icon_x = x
            icon_y = panel_y + (panel_h - icon_size) // 2
            self.blit_contained(icon, pygame.Rect(icon_x, icon_y, icon_size, icon_size), smooth=True)
            pygame.draw.rect(self.screen, type_color, (icon_x, icon_y, icon_size, icon_size), 2,
                             border_radius=theme.radius(theme.RADIUS_SM))
            x = icon_x + icon_size + int(12 * scale)

        name_surf = medium_font.render(f"[{idx+1}] {skill['name']}", True,
                                       COLORS['GOLD'] if unlocked else COLORS['GRAY'])
        self.screen.blit(name_surf, (x, y))

        type_text = small_font.render(f" {type_name} ", True, COLORS['BLACK'])
        type_bg_rect = pygame.Rect(x + name_surf.get_width() + 12,
                                   y + max(0, (medium_font.get_height() - type_text.get_height()) // 2),
                                   type_text.get_width() + 4, type_text.get_height() + 2)
        pygame.draw.rect(self.screen, type_color if unlocked else COLORS['GRAY'], type_bg_rect, border_radius=3)
        self.screen.blit(type_text, (type_bg_rect.x + 2, type_bg_rect.y + 1))

        lvl_x = type_bg_rect.right + 12
        if unlocked:
            lvl_text = small_font.render(f"Lv.{skill_lvl}/{max_lvl}", True, COLORS['GOLD'] if skill_lvl < max_lvl else COLORS['ERROR_RED'])
            lvl_rect = lvl_text.get_rect(midleft=(lvl_x, type_bg_rect.centery))
            self.screen.blit(lvl_text, lvl_rect)

            bar_x = lvl_rect.right + 8
            bar_width = int(80 * scale)
            bar_height = max(6, int(8 * scale))
            bar_y = type_bg_rect.centery - bar_height // 2
            pygame.draw.rect(self.screen, COLORS['DARK_GRAY'], (bar_x, bar_y, bar_width, bar_height))
            fill_w = int(bar_width * skill_lvl / max(1, max_lvl))
            pygame.draw.rect(self.screen, COLORS['GOLD'], (bar_x, bar_y, fill_w, bar_height))

            cost = player.get_skill_cost(idx) if hasattr(player, 'get_skill_cost') else skill.get('cost', 0)
            cost_color = COLORS['GREEN'] if player.mp >= cost else COLORS['ERROR_RED_ALT']
            cost_text = f"MP: {cost}" if cost > 0 else "MP: 无消耗"
            cost_surf = small_font.render(cost_text, True, cost_color)
            self.screen.blit(cost_surf, cost_surf.get_rect(midleft=(bar_x + bar_width + 15, type_bg_rect.centery)))
        else:
            lock_surf = small_font.render(f"未解锁（需要等级 {unlock_level}）", True, (200, 110, 110))
            self.screen.blit(lock_surf, lock_surf.get_rect(midleft=(lvl_x, type_bg_rect.centery)))

        y += medium_font.get_height() + int(4 * scale)

        # 提示行固定在面板最底部右侧, 描述/信息列都不得越过
        hint_y = panel_y + panel_h - small_font.get_height() - 6
        line_h = small_font.get_height() + 2
        max_desc_y = hint_y - line_h - 2

        # 由 get_skill_description 自动生成完整描述(含等级加成/元素/终结技/MP)
        desc_lines = player.get_skill_description(idx) if hasattr(player, 'get_skill_description') else []
        if not unlocked:
            desc_lines = [f"尚未解锁：角色达到 {unlock_level} 级后自动解锁"] + list(desc_lines)
        desc_y = y
        for line in desc_lines:
            if desc_y > max_desc_y:
                break
            desc_surf = small_font.render(line, True, COLORS['LIGHT_GRAY'])
            self.screen.blit(desc_surf, (x, desc_y))
            desc_y += line_h

        # 右侧信息列: 冷却 + 预计伤害 + 下级预览
        info_x = int(self.width * 0.62)
        info_y = y
        if unlocked and hasattr(player, 'get_skill_cooldown'):
            cd_max = player.get_skill_cooldown(idx)
            if cd_max > 0:
                cd_rem = player.get_skill_cooldown_remaining(idx) if hasattr(player, 'get_skill_cooldown_remaining') else 0
                cd_text = f"冷却: {cd_max}回合"
                if cd_rem > 0:
                    cd_text += f" (剩余{cd_rem}回合)"
                cd_color = (255, 160, 80) if cd_rem > 0 else COLORS['LIGHT_GRAY']
                self.screen.blit(small_font.render(cd_text, True, cd_color), (info_x, info_y))
                info_y += line_h
        enemy = getattr(game_state, 'current_enemy', None)
        damage_types = ('physical', 'fire', 'ice', 'lightning', 'shadow', 'poison_damage', 'debuff_damage', 'multi_hit', 'drain')
        if enemy and unlocked and skill_type in damage_types:
            from data.classes import ELEMENT_CONFIG
            atk = player.get_attack_power()
            lvl_mult = player.get_skill_multiplier(idx) if hasattr(player, 'get_skill_multiplier') else 1.0
            elem_mult = ELEMENT_CONFIG.get(skill_type, {}).get('mult', 1.0)
            raw = atk * skill.get('damage_mult', 1.0) * lvl_mult * elem_mult
            if skill_type == 'multi_hit':
                raw *= skill.get('hits', 2)
            est = max(1, int(raw * (100.0 / (100.0 + enemy.defense))))
            est_text = f"预计伤害: {est}"
            if skill.get('aoe'):
                alive_count = len(game_state.get_alive_enemies()) if hasattr(game_state, 'get_alive_enemies') else 1
                est_text += f" (群体 x{max(1, alive_count)})"
            est_surf = small_font.render(est_text, True, (255, 220, 130))
            self.screen.blit(est_surf, (info_x, info_y))
            info_y += line_h

        # 下级预览(有技能点且未满级时显示主效果行对比)
        if unlocked and hasattr(player, 'skill_points') and player.skill_points > 0 and skill_lvl < max_lvl:
            nxt_lines = player.get_skill_description(idx, level_override=skill_lvl + 1)
            has_flavor = bool(skill.get('desc'))
            cur_main = desc_lines[1] if has_flavor and len(desc_lines) > 1 else (desc_lines[0] if desc_lines else '')
            nxt_main = nxt_lines[1] if has_flavor and len(nxt_lines) > 1 else (nxt_lines[0] if nxt_lines else '')
            if nxt_main and nxt_main != cur_main:
                head_surf = small_font.render(f"下级 Lv.{skill_lvl + 1}:", True, COLORS['GREEN'])
                self.screen.blit(head_surf, (info_x, info_y))
                info_y += line_h
                prev_surf = small_font.render(nxt_main, True, COLORS['GREEN'])
                self.screen.blit(prev_surf, (info_x + 8, info_y))

        hints = [("数字键", "使用", COLORS['WHITE'])]
        if unlocked and hasattr(player, 'skill_points') and player.skill_points > 0:
            hints.append(("U", f"升级({player.skill_points}点)", COLORS['GOLD']))
        hints.append(("←→↑↓", "切换", COLORS['LIGHT_GRAY']))
        hints.append(("点击", "选中/使用", COLORS['LIGHT_GRAY']))
        hints.append(("ESC", "返回", COLORS['GRAY']))

        hint_surfs = []
        total_w = 0
        for key, action, color in reversed(hints):
            ks = small_font.render(f"[{key}]", True, color)
            as_ = small_font.render(action, True, COLORS['LIGHT_GRAY'])
            hint_surfs.append((ks, as_))
            total_w += ks.get_width() + as_.get_width() + 3 + 18
        hx = self.width - int(self.width * 0.02) - total_w
        for ks, as_ in hint_surfs:
            self.screen.blit(ks, (hx, hint_y))
            self.screen.blit(as_, (hx + ks.get_width() + 3, hint_y))
            hx += ks.get_width() + as_.get_width() + 3 + 18

    def draw_player_status_bar(self, game_state, player, x, y, width, height):
        """在探索界面绘制玩家的血量、蓝量、经验、金币、状态效果和当前层数"""
        small_font = get_font('SMALL')
        medium_font = get_font('MEDIUM')
        line_height_small = small_font.get_height() + 2
        line_height_medium = medium_font.get_height() + 2

        current_y = y

        player_name_text = f"{player.name} Lv.{player.level}"
        name_surf = medium_font.render(player_name_text, True, COLORS['WHITE'])
        self.screen.blit(name_surf, (x, current_y))
        current_y += line_height_medium + 5

        bar_width = width
        bar_height = 10

        hp_text = f"HP: {player.hp}/{player.max_hp}"
        hp_color = COLORS['HP_GREEN']
        hp_ratio = player.hp / player.max_hp

        self.screen.blit(small_font.render(hp_text, True, hp_color), (x, current_y))
        current_y += line_height_small
        pygame.draw.rect(self.screen, COLORS['DARK_GRAY'], (x, current_y, bar_width, bar_height))
        pygame.draw.rect(self.screen, hp_color, (x, current_y, bar_width * hp_ratio, bar_height))
        pygame.draw.rect(self.screen, COLORS['WHITE'], (x, current_y, bar_width, bar_height), 1)
        current_y += bar_height + 5

        mp_text = f"MP: {player.mp}/{player.max_mp}"
        mp_color = COLORS['MP_BLUE']
        mp_ratio = player.mp / player.max_mp

        self.screen.blit(small_font.render(mp_text, True, mp_color), (x, current_y))
        current_y += line_height_small
        pygame.draw.rect(self.screen, COLORS['DARK_GRAY'], (x, current_y, bar_width, bar_height))
        pygame.draw.rect(self.screen, mp_color, (x, current_y, bar_width * mp_ratio, bar_height))
        pygame.draw.rect(self.screen, COLORS['WHITE'], (x, current_y, bar_width, bar_height), 1)
        current_y += bar_height + 5

        exp_text = f"EXP: {player.exp}/{player.exp_to_next}"
        exp_color = COLORS['GOLD']
        exp_ratio = player.exp / player.exp_to_next if player.exp_to_next > 0 else 0

        self.screen.blit(small_font.render(exp_text, True, exp_color), (x, current_y))
        current_y += line_height_small
        pygame.draw.rect(self.screen, COLORS['DARK_GRAY'], (x, current_y, bar_width, bar_height))
        pygame.draw.rect(self.screen, exp_color, (x, current_y, bar_width * exp_ratio, bar_height))
        pygame.draw.rect(self.screen, COLORS['WHITE'], (x, current_y, bar_width, bar_height), 1)
        current_y += bar_height + 5

        status_x = x + 5
        status_y = current_y
        status_label = small_font.render("状态:", True, COLORS['LIGHT_GRAY'])
        self.screen.blit(status_label, (status_x, status_y))
        self._draw_status_effects(player, status_x + status_label.get_width() + 4, status_y, small_font, 'horizontal')
        current_y += line_height_small + 8

        gold_text = f"金币: {player.gold}"
        gold_color = COLORS['GOLD']
        self.screen.blit(small_font.render(gold_text, True, gold_color), (x, current_y))
        current_y += line_height_small + 5

        floor_text = f"第 {game_state.dungeon_floor} 层"
        try:
            from world_map import get_active_region_id, get_region
            region_id = get_active_region_id(game_state)
            if region_id != 'main':
                floor_text += f" · {get_region(region_id)['name']}"
        except Exception:
            pass
        self.screen.blit(small_font.render(floor_text, True, COLORS['FLOOR_GRAY']), (x, current_y))
        current_y += line_height_small + 3
        try:
            from world_map import get_active_region_id, get_region, get_region_milestone_info
            rid = get_active_region_id(game_state)
            if rid != 'main':
                kills, remain, _next = get_region_milestone_info(game_state)
                progress_text = f"地区击杀: {kills}（距里程碑还需 {remain}）"
                progress_color = get_region(rid).get('color', COLORS['LIGHT_GRAY'])
            else:
                progress_text = f"本层进度: {game_state.enemies_defeated_floor}/{game_state.enemies_per_floor}"
                progress_color = COLORS['LIGHT_GRAY']
            self.screen.blit(small_font.render(progress_text, True, progress_color), (x, current_y))
        except Exception:
            pass

    def draw_action_bar(self, game_state):
        """绘制操作栏"""
        action_top = self.action_top + 5
        font = get_font('MEDIUM')
        small_font = get_font('SMALL')

        # 每帧重置可点击热区, 避免切换菜单后命中上一帧的旧区域
        game_state.ui_battle_action_rects = []
        game_state.ui_escape_confirm_rects = {}
        game_state.ui_enemy_info_close_rect = None
        game_state.ui_enemy_info_panel_rect = None
        game_state.ui_battle_tip_rect = None
        game_state.ui_skill_card_rects = []
        game_state.ui_heal_target_rects = []

        action_rect = pygame.Rect(0, self.action_top + 2, self.width, self.height - (self.action_top + 2))
        if not theme.draw_texture(self.screen, action_rect, 'bar_actions'):
            self.action_bar_bg.set_alpha(226)
            self.action_bar_bg.fill(theme.CARD)
            self.screen.blit(self.action_bar_bg, (0, self.action_top + 2))
            pygame.draw.line(self.screen, theme.BORDER, (0, self.action_top + 2), (self.width, self.action_top + 2), 1)

        if not game_state.battle_active and game_state.active_menu is None:
            btn_texts = [
                ("[空格] 探索",     COLORS['GREEN'],       'explore'),
                ("[M] 商店",        (255, 190, 80),        'shop'),
                ("[H] 帮助",        COLORS['WHITE'],       'help'),
                ("[I] 背包",        COLORS['GOLD'],        'inventory'),
                ("[E] 装备",        (150, 80, 200),        'equipment'),
                ("[T] 天赋",        (180, 255, 100),       'talent'),
                ("[K] 技能",        (100, 210, 255),       'skills'),
                ("[J] 进阶",        (255, 150, 190),       'class_advance'),
                ("[N] 村庄",        (255, 220, 140),       'village'),
                ("[S] 状态",        COLORS['BLUE'],        'status'),
                ("[C] 锻造",        (200, 150, 80),        'crafting'),
                ("[R] 符文",        (190, 140, 255),       'runes'),
                ("[G] 地图",        (255, 215, 100),       'map'),
                ("[B] 图鉴",        (150, 100, 255),       'bestiary'),
                ("[F5] 存档",       COLORS['DEF_UP'],       'save'),
                ("[F9] 读档",       (100, 160, 255),       'load'),
                ("[A] 成就",        COLORS['ATK_UP'],       'achievement'),
                ("[V] 转生",        (255, 150, 200),       'rebirth'),
            ]
            # 地区战斗胜利后可一键"再来一场"继续刷怪
            if getattr(game_state, 'last_battle_was_region', False):
                try:
                    from world_map import get_active_region_id
                    if get_active_region_id(game_state) != 'main':
                        btn_texts.insert(1, ("[F] 再来一场", (255, 220, 120), 'again'))
                except Exception:
                    pass
            # 入口排布: >16 项时使用小字体 8 列 3 行, 保证全部落在底部行动栏内
            if len(btn_texts) > 16:
                font = small_font
                cols = 8
                row_step = font.get_height() + 1
                y0 = action_top + 1
            else:
                cols = 8 if len(btn_texts) > 14 else 7
                row_step = font.get_height() + max(2, int(self.height * 0.006))
                y0 = action_top + int(self.height * 0.008)
            x0 = int(self.width * 0.02)
            spacing_x = (self.width - x0 * 2) // cols
            btn_height = font.get_height() + 2
            explore_icons = getattr(self, 'explore_icons', {})
            icon_cache = self.__dict__.setdefault('_explore_icon_scaled', {})
            icon_size = max(10, font.get_height() - 2)
            icon_gap = max(2, int(3 * get_ui_scale()))
            for idx, (text, color, action) in enumerate(btn_texts):
                r, c = divmod(idx, cols)
                surf = font.render(text, True, color)
                btn_y = y0 + r * row_step
                px = x0 + c * spacing_x
                # 文字前小图标（缺失时只画文字，保持原有间距）
                icon_w = 0
                icon_img = explore_icons.get(action)
                if icon_img is not None:
                    cache_key = (action, icon_size)
                    scaled_icon = icon_cache.get(cache_key)
                    if scaled_icon is None:
                        scaled_icon = scale_contain(icon_img, icon_size, icon_size, smooth=True)
                        icon_cache[cache_key] = scaled_icon
                    self.screen.blit(scaled_icon, scaled_icon.get_rect(
                        midleft=(px, btn_y + font.get_height() // 2)))
                    icon_w = icon_size + icon_gap
                btn_width = surf.get_width() + 10 + icon_w

                self.buttons.append({
                    'action': f'explore_{action}',
                    'rect': pygame.Rect(px - 5, btn_y - 2, btn_width, btn_height),
                })

                self.screen.blit(surf, (px + icon_w, btn_y))
            return

        # active_menu 为 None 属于异常状态(如暂停菜单子界面返回时丢失),
        # 兜底按行动菜单渲染,避免底部只有空面板、玩家不知如何操作
        if game_state.battle_active and game_state.active_menu in ('action', None):
            actions = [
                ("[S] 技能", COLORS['BLUE']),
                ("[D] 防御", (120, 200, 255)),
                ("[E] 逃跑", COLORS['GRAY']),
                ("[I] 查看敌人", COLORS['GOLD']),
                ("[B] 背包", (200, 180, 100)),
                ("[Q] 状态", (100, 180, 220)),
            ]
            y = action_top + int(self.height * 0.005)
            left_x = int(self.width * 0.015)
            right_pad = int(self.width * 0.015)

            # 先计算伤害预估提示（使用稳定区间，避免每帧随机跳动），
            # 并为它预留右侧空间，行动按钮在剩余区域内排布，避免与[Q]状态重叠
            enemy = game_state.current_enemy
            player = game_state.player
            base_tip_text = None
            potion_count = 0
            if enemy and enemy.is_alive and player:
                atk_min, atk_max = player.get_attack_power_range()
                defense = enemy.get_defense() if hasattr(enemy, 'get_defense') else enemy.defense
                est_min = max(1, int(atk_min * (100.0 / (100.0 + defense))))
                est_max = max(1, int(atk_max * (100.0 / (100.0 + defense))))
                base_tip_text = f"预计伤害: {est_min}~{est_max}"
                if game_state.settings.get('show_tips', True):
                    for it in getattr(player, 'inventory', []) or []:
                        if it.get('type') != 'consumable' or it.get('category') == 'blueprint':
                            continue
                        eff = it.get('effect', {})
                        if 'heal' in eff or 'restore_mp' in eff or 'mana' in eff:
                            potion_count += it.get('quantity', 1)

            max_text_w = max(font.size(text)[0] for text, _ in actions)
            min_gap = max(4, int(self.width * 0.008))
            tip_gap = max(8, int(self.width * 0.012))
            # 行动按钮文字前的小图标（缺失时只显示文字）
            explore_icons = getattr(self, 'explore_icons', {})
            menu_icons = getattr(self, 'menu_icons', {})
            action_icons = [explore_icons.get('skills'), explore_icons.get('defend'),
                            menu_icons.get('endless'), menu_icons.get('daily'),
                            explore_icons.get('inventory'), explore_icons.get('status')]
            action_icons = (action_icons + [None] * len(actions))[:len(actions)]
            action_icon_size = max(12, font.get_height() - 2)
            action_icon_gap = max(3, int(4 * get_ui_scale()))
            icon_extra = (action_icon_size + action_icon_gap) if any(action_icons) else 0
            icon_cache = self.__dict__.setdefault('_action_icon_scaled', {})
            # 高亮框宽度为图标+文字宽度 + 10, 间距需覆盖该宽度再加视觉间隔, 否则窄屏下相邻按钮会重叠
            action_pad_w = 10
            min_spacing = max_text_w + action_pad_w + min_gap + icon_extra
            actions_min_w = (len(actions) - 1) * min_spacing + max_text_w + icon_extra
            # 窗口过窄、带图标会超出可用宽度时退回纯文字按钮
            if icon_extra > 0 and actions_min_w > self.width - left_x - right_pad:
                action_icons = [None] * len(actions)
                icon_extra = 0
                min_spacing = max_text_w + action_pad_w + min_gap
                actions_min_w = (len(actions) - 1) * min_spacing + max_text_w
            tip_surf = None
            if base_tip_text:
                candidates = []
                if potion_count > 0:
                    candidates.append(f"{base_tip_text}  [H]药水x{potion_count}")
                candidates.append(base_tip_text)
                for candidate in candidates:
                    surf = small_font.render(candidate, True, (255, 220, 130))
                    reserved = surf.get_width() + tip_gap
                    # 仅当按钮与提示都能完整放下时才显示该候选文本, 窄窗口下自动省略药水提示
                    if self.width - left_x - right_pad - reserved >= actions_min_w:
                        tip_surf = surf
                        break
                # 窄屏下若加图标会把预计伤害提示挤掉, 则退回纯文字按钮以保留提示
                if tip_surf is None and icon_extra > 0:
                    text_min_spacing = max_text_w + action_pad_w + min_gap
                    text_min_w = (len(actions) - 1) * text_min_spacing + max_text_w
                    for candidate in candidates:
                        surf = small_font.render(candidate, True, (255, 220, 130))
                        reserved = surf.get_width() + tip_gap
                        if self.width - left_x - right_pad - reserved >= text_min_w:
                            tip_surf = surf
                            action_icons = [None] * len(actions)
                            icon_extra = 0
                            min_spacing = text_min_spacing
                            actions_min_w = text_min_w
                            break

            tip_reserved = (tip_surf.get_width() + tip_gap) if tip_surf else 0
            avail_w = self.width - left_x - right_pad - tip_reserved
            # 优先按原比例间距排布; 空间不足时以 min_spacing 为下限, 同时不超过右侧可用宽度
            max_spacing_fit = max(1, (avail_w - max_text_w) // max(1, len(actions) - 1))
            spacing_x = min(max(int(self.width * 0.135), min_spacing), max_spacing_fit)
            spacing_x = max(spacing_x, min_spacing)

            x = left_x
            for idx, (text, color) in enumerate(actions):
                surf = font.render(text, True, color)
                icon_img = action_icons[idx]
                slot_w = icon_extra if icon_img is not None else 0
                hl_rect = pygame.Rect(x - 5, y - 2, surf.get_width() + 10 + slot_w, surf.get_height() + 6)
                game_state.ui_battle_action_rects.append((idx, hl_rect))
                if idx == game_state.selected_action:
                    pygame.draw.rect(self.screen, theme.PRIMARY_SOFT, hl_rect,
                                     border_radius=theme.radius(theme.RADIUS_SM))
                    pygame.draw.rect(self.screen, theme.RING, hl_rect, 2,
                                     border_radius=theme.radius(theme.RADIUS_SM))
                if icon_img is not None:
                    cache_key = (idx, action_icon_size)
                    scaled_icon = icon_cache.get(cache_key)
                    if scaled_icon is None:
                        scaled_icon = scale_contain(icon_img, action_icon_size, action_icon_size, smooth=True)
                        icon_cache[cache_key] = scaled_icon
                    self.screen.blit(scaled_icon, scaled_icon.get_rect(
                        midleft=(x, y + 2 + font.get_height() // 2)))
                self.screen.blit(surf, (x + slot_w, y + 2))
                x += spacing_x

            game_state.ui_battle_tip_rect = None
            if tip_surf:
                tip_x = self.width - right_pad - tip_surf.get_width()
                tip_y = y + 2 + max(0, (font.get_height() - small_font.get_height()) // 2)
                game_state.ui_battle_tip_rect = tip_surf.get_rect(topleft=(tip_x, tip_y))
                self.screen.blit(tip_surf, (tip_x, tip_y))

        elif game_state.battle_active and game_state.active_menu == 'skills':
            scale = get_ui_scale()
            margin_x = int(self.width * 0.03)
            col_gap = int(self.width * 0.014)
            card_w = (self.width - margin_x * 2 - col_gap * 3) // 4
            header_h = small_font.get_height() + int(8 * scale)
            footer_h = small_font.get_height() + int(8 * scale)
            zone_top = self.log_top
            zone_h = self.height - zone_top

            # 技能面板区域使用不透明底板, 与日志区/战斗区彻底分离
            zone_surf = pygame.Surface((self.width, zone_h))
            zone_surf.fill(theme.BG)
            self.screen.blit(zone_surf, (0, zone_top))
            pygame.draw.line(self.screen, theme.PRIMARY, (0, zone_top), (self.width, zone_top), 2)

            # 标题行
            header_mid_y = zone_top + header_h // 2
            header_text = font.render("选择技能", True, theme.FOREGROUND)
            self.screen.blit(header_text, header_text.get_rect(midleft=(margin_x, header_mid_y)))
            back_surf = small_font.render("[ESC] 返回", True, COLORS['GRAY'])
            self.screen.blit(back_surf, back_surf.get_rect(midright=(self.width - margin_x, header_mid_y)))

            skills = game_state.player.skills
            rows = max(1, (len(skills) + 3) // 4)
            grid_top = zone_top + header_h + int(2 * scale)
            grid_bottom = self.height - footer_h
            row_gap = max(int(4 * scale), 2)
            avail_h = grid_bottom - grid_top - int(4 * scale)
            pref_h = max(int(self.height * 0.06), small_font.get_height() * 2 + int(12 * scale))
            card_h = min(pref_h, max(20, (avail_h - (rows - 1) * row_gap) // rows))
            # 技能网格在可用区域内垂直居中, 与底部提示行留出呼吸空间
            grid_h = rows * card_h + (rows - 1) * row_gap
            grid_y0 = grid_top + max(0, (grid_bottom - grid_top - grid_h) // 2)

            selected_idx = getattr(game_state.player, 'selected_skill_index', 0)
            mouse_pos = pygame.mouse.get_pos()
            hovered_skill = -1
            card_rects = []  # 注册给 combat_loop 做鼠标点击命中
            char_class = getattr(game_state.player, 'char_class', '')

            for idx, skill in enumerate(skills):
                row, col = divmod(idx, 4)
                x = margin_x + col * (card_w + col_gap)
                y = grid_y0 + row * (card_h + row_gap)
                skill_type = skill.get('type', 'physical')
                type_color = self.SKILL_TYPE_COLORS.get(skill_type, COLORS['FLOOR_GRAY'])
                cost = game_state.player.get_skill_cost(idx) if hasattr(game_state.player, 'get_skill_cost') else skill.get('cost', 0)
                unlocked = game_state.player.is_skill_unlocked(idx) if hasattr(game_state.player, 'is_skill_unlocked') else True
                unlock_level = game_state.player.get_skill_unlock_level(idx) if hasattr(game_state.player, 'get_skill_unlock_level') else 1
                mp_ok = game_state.player.mp >= cost if cost > 0 else True
                cd_max = game_state.player.get_skill_cooldown(idx) if hasattr(game_state.player, 'get_skill_cooldown') else 0
                cd_rem = game_state.player.get_skill_cooldown_remaining(idx) if hasattr(game_state.player, 'get_skill_cooldown_remaining') else 0
                on_cd = cd_rem > 0
                can_use = mp_ok and unlocked and not on_cd
                skill_lvl = game_state.player.skill_levels[idx] if hasattr(game_state.player, 'skill_levels') else 1
                max_lvl = game_state.player.get_skill_max_level() if hasattr(game_state.player, 'get_skill_max_level') else 5
                selected = (idx == selected_idx)

                skill_rect = pygame.Rect(x, y, card_w, card_h)
                card_rects.append((idx, skill_rect))
                is_hovered = skill_rect.collidepoint(mouse_pos)
                if is_hovered:
                    hovered_skill = idx

                # 技能卡用纯色暖调卡片, 不叠加九宫格面板贴图(小卡片上贴图边框会压住图标和文字)
                rad = theme.radius(theme.RADIUS_MD, scale)
                if selected:
                    theme.draw_card(self.screen, skill_rect, fill=(60, 46, 33), border=type_color,
                                    radius_px=theme.RADIUS_MD, shadow=False, scale=scale)
                    pygame.draw.rect(self.screen, type_color, skill_rect.inflate(4, 4),
                                     max(1, int(2 * scale)), border_radius=rad + 2)
                elif is_hovered:
                    theme.draw_card(self.screen, skill_rect, fill=theme.CARD_HOVER, border=theme.BORDER_STRONG,
                                    radius_px=theme.RADIUS_MD, shadow=False, scale=scale)
                else:
                    theme.draw_card(self.screen, skill_rect, fill=theme.CARD, border=theme.BORDER,
                                    radius_px=theme.RADIUS_MD, shadow=False, scale=scale)
                # 左侧技能类型色条(内缩绘制, 不压卡片圆角描边)
                bar_w = max(2, int(3 * scale))
                bar_inset = max(2, int(4 * scale))
                pygame.draw.rect(self.screen, type_color if unlocked else COLORS['GRAY'],
                                 (x + bar_inset, y + bar_inset + 1, bar_w, max(4, card_h - (bar_inset + 1) * 2)),
                                 border_radius=max(1, bar_w // 2))

                # 左侧技能图标
                icon_pad = max(2, int(4 * scale))
                icon_size = max(12, card_h - icon_pad * 2)
                icon = get_skill_icon(char_class, idx, icon_size)
                text_x = x + bar_inset + bar_w + int(6 * scale)
                if icon:
                    icon_x = text_x
                    icon_y = y + (card_h - icon_size) // 2
                    icon_img = icon
                    if not can_use:
                        icon_img = icon.copy()
                        icon_img.set_alpha(110)
                    self.blit_contained(icon_img, pygame.Rect(icon_x, icon_y, icon_size, icon_size), smooth=True)
                    pygame.draw.rect(self.screen, type_color if can_use else COLORS['GRAY'],
                                     (icon_x, icon_y, icon_size, icon_size), 1)
                    text_x = icon_x + icon_size + int(6 * scale)

                # 两行文字在卡片高度内垂直居中
                line_h_small = small_font.get_height()
                text_block_h = line_h_small * 2 + int(1 * scale)
                line1_y = y + max(2, (card_h - text_block_h) // 2)
                num_color = COLORS['GOLD'] if selected else COLORS['GRAY']
                num_surf = small_font.render(f"{idx+1}", True, num_color)
                self.screen.blit(num_surf, (text_x, line1_y))

                if not unlocked:
                    name_color = COLORS['GRAY']
                else:
                    name_color = COLORS['GOLD'] if selected else (theme.FOREGROUND if can_use else COLORS['GRAY'])
                name_surf = small_font.render(skill['name'], True, name_color)
                self.screen.blit(name_surf, (text_x + num_surf.get_width() + int(4 * scale), line1_y))

                if not unlocked:
                    mp_color = (200, 110, 110)
                    mp_text = f"Lv.{unlock_level}解锁"
                else:
                    mp_color = COLORS['MP_BLUE'] if can_use else COLORS['ERROR_RED_ALT']
                    mp_text = f"{cost}MP" if cost > 0 else "无消耗"
                mp_surf = small_font.render(mp_text, True, mp_color)
                self.screen.blit(mp_surf, (x + card_w - mp_surf.get_width() - int(8 * scale), line1_y))

                # 第2行: 左侧类型小字 + 右侧星级(MP不足时星级同步变灰; 未解锁显示未解锁标记)
                line2_y = line1_y + line_h_small + int(1 * scale)
                type_name = self.SKILL_TYPE_NAMES.get(skill_type, skill_type)
                type_label = type_name if cd_max <= 0 else f"{type_name}·CD{cd_max}"
                type_surf = small_font.render(type_label, True, type_color if can_use else COLORS['GRAY'])
                self.screen.blit(type_surf, (text_x, line2_y))

                if not unlocked:
                    star_text = "未解锁"
                    star_color = (200, 110, 110)
                elif on_cd:
                    star_text = f"冷却中 {cd_rem}"
                    star_color = (255, 140, 70)
                else:
                    star_text = "★" * skill_lvl + "☆" * max(0, max_lvl - skill_lvl)
                    star_color = (COLORS['GOLD'] if skill_lvl > 1 else COLORS['DARK_GRAY']) if can_use else COLORS['DARK_GRAY']
                star_surf = small_font.render(star_text, True, star_color)
                self.screen.blit(star_surf, (x + card_w - star_surf.get_width() - int(8 * scale), line2_y))

            game_state.ui_skill_card_rects = card_rects

            # 底部提示行: 左侧技能点, 右侧操作提示
            footer_mid_y = grid_bottom + footer_h // 2
            sp = getattr(game_state.player, 'skill_points', 0)
            sp_color = COLORS['GOLD'] if sp > 0 else COLORS['GRAY']
            sp_surf = small_font.render(f"技能点: {sp}", True, sp_color)
            self.screen.blit(sp_surf, sp_surf.get_rect(midleft=(margin_x, footer_mid_y)))
            if game_state.settings.get('show_tips', True):
                foot_hint = small_font.render("[数字键/回车/点击] 使用  [U] 升级  [←→↑↓] 切换  [右键/ESC] 返回", True, COLORS['GRAY'])
                self.screen.blit(foot_hint, foot_hint.get_rect(midright=(self.width - margin_x, footer_mid_y)))

            if hovered_skill >= 0 and game_state.settings.get('show_tips', True):
                h_skill = game_state.player.skills[hovered_skill]
                h_cost = game_state.player.get_skill_cost(hovered_skill) if hasattr(game_state.player, 'get_skill_cost') else h_skill.get('cost', 0)
                h_lvl = game_state.player.skill_levels[hovered_skill] if hasattr(game_state.player, 'skill_levels') else 1
                h_type = self.SKILL_TYPE_NAMES.get(h_skill.get('type', 'physical'), '物理')
                h_desc_lines = game_state.player.get_skill_description(hovered_skill) if hasattr(game_state.player, 'get_skill_description') else []
                h_unlocked = game_state.player.is_skill_unlocked(hovered_skill) if hasattr(game_state.player, 'is_skill_unlocked') else True
                h_unlock_level = game_state.player.get_skill_unlock_level(hovered_skill) if hasattr(game_state.player, 'get_skill_unlock_level') else 1

                if h_unlocked:
                    h_cd_max = game_state.player.get_skill_cooldown(hovered_skill) if hasattr(game_state.player, 'get_skill_cooldown') else 0
                    h_cd_rem = game_state.player.get_skill_cooldown_remaining(hovered_skill) if hasattr(game_state.player, 'get_skill_cooldown_remaining') else 0
                    cd_part = f"  冷却: {h_cd_max}" if h_cd_max > 0 else ""
                    if h_cd_rem > 0:
                        cd_part += f"(剩余{h_cd_rem})"
                    tip_lines = [f"{h_skill['name']} Lv.{h_lvl}", f"类型: {h_type}  MP: {h_cost}{cd_part}"]
                else:
                    tip_lines = [f"{h_skill['name']} 未解锁", f"需要等级 {h_unlock_level} 自动解锁"]
                tip_lines.extend(h_desc_lines)
                tip_font = small_font
                tip_line_h = tip_font.get_height() + 2
                tip_width = max(tip_font.size(line)[0] for line in tip_lines) + 20
                tip_height = len(tip_lines) * tip_line_h + 10
                tip_x = mouse_pos[0] + 15
                tip_y = mouse_pos[1] - tip_height - 5
                if tip_x + tip_width > self.width:
                    tip_x = mouse_pos[0] - tip_width - 15
                if tip_y < 0:
                    tip_y = mouse_pos[1] + 15
                if tip_x < 0:
                    tip_x = 0

                tip_surf = pygame.Surface((tip_width, tip_height), pygame.SRCALPHA)
                tip_surf.fill((*theme.POPOVER, 246))
                pygame.draw.rect(tip_surf, theme.BORDER_STRONG, (0, 0, tip_width - 1, tip_height - 1), 1,
                                 border_radius=theme.radius(theme.RADIUS_SM))
                for ti, line in enumerate(tip_lines):
                    line_color = COLORS['GOLD'] if ti == 0 else (COLORS['WHITE'] if ti < 2 else COLORS['LIGHT_GRAY'])
                    tip_text = tip_font.render(line, True, line_color)
                    tip_surf.blit(tip_text, (10, 5 + ti * tip_line_h))
                self.screen.blit(tip_surf, (tip_x, tip_y))

        elif game_state.battle_active and game_state.active_menu == 'heal_target':
            scale = get_ui_scale()
            margin_x = int(self.width * 0.015)
            header_h = small_font.get_height() + int(8 * scale)
            footer_h = small_font.get_height() + int(8 * scale)
            zone_top = self.log_top
            zone_h = self.height - zone_top

            # 目标选择面板使用不透明底板, 与日志区彻底分离
            zone_surf = pygame.Surface((self.width, zone_h))
            zone_surf.fill(theme.BG)
            self.screen.blit(zone_surf, (0, zone_top))
            pygame.draw.line(self.screen, theme.PRIMARY, (0, zone_top), (self.width, zone_top), 2)

            header_mid_y = zone_top + header_h // 2
            skill_idx = getattr(game_state, 'heal_pending_skill_index', None)
            skill_name = ''
            if skill_idx is not None and game_state.player and 0 <= skill_idx < len(game_state.player.skills):
                skill_name = game_state.player.skills[skill_idx].get('name', '')
            title_text = f"选择生效目标 · {skill_name}" if skill_name else "选择生效目标"
            header_text = font.render(title_text, True, COLORS['GOLD'])
            self.screen.blit(header_text, header_text.get_rect(midleft=(margin_x, header_mid_y)))
            back_surf = small_font.render("[右键/ESC] 返回", True, COLORS['GRAY'])
            self.screen.blit(back_surf, back_surf.get_rect(midright=(self.width - margin_x, header_mid_y)))

            choices = list(getattr(game_state, 'heal_target_choices', []) or [])
            selected_idx = int(getattr(game_state, 'heal_target_index', 0) or 0)
            if choices:
                selected_idx %= len(choices)
            grid_top = zone_top + header_h + int(2 * scale)
            grid_bottom = self.height - footer_h
            avail_w = self.width - margin_x * 2
            card_gap = max(int(self.width * 0.012), 6)
            n = max(1, len(choices))
            card_w = max(60, min(int(self.width * 0.22), (avail_w - card_gap * (n - 1)) // n))
            total_w = card_w * n + card_gap * (n - 1)
            x0 = max(margin_x, (self.width - total_w) // 2)
            area_h = max(20, grid_bottom - grid_top - int(4 * scale))
            card_h = min(area_h, max(int(self.height * 0.16), small_font.get_height() * 4 + int(12 * scale)))
            y = grid_top + max(0, (grid_bottom - grid_top - card_h) // 2)
            mouse_pos = pygame.mouse.get_pos()
            local_id = getattr(game_state, 'local_player_id', None)
            target_rects = []
            from data.classes import CLASSES
            for i, actor_id in enumerate(choices):
                member = game_state.get_player(actor_id) if hasattr(game_state, 'get_player') else None
                if member is None:
                    continue
                rect = pygame.Rect(x0 + i * (card_w + card_gap), y, card_w, card_h)
                target_rects.append((actor_id, rect))
                selected = (i == selected_idx)
                hovered = rect.collidepoint(mouse_pos)
                theme.draw_card(self.screen, rect, selected=selected, hover=hovered,
                                accent=theme.INFO if selected else None,
                                fill=theme.CARD_ELEVATED if selected else None,
                                radius_px=theme.RADIUS_MD, shadow=False)

                num_surf = small_font.render(f"{i + 1}", True, COLORS['GOLD'] if selected else COLORS['GRAY'])
                self.screen.blit(num_surf, (rect.x + 5, rect.y + 3))

                from . import get_char_image
                avatar_size = max(16, min(card_h - 10, int(card_h * 0.82)))
                avatar = get_char_image(member)
                ax = rect.x + int(6 * scale)
                ay = rect.centery - avatar_size // 2
                if avatar is not None:
                    self.blit_contained(avatar, pygame.Rect(ax, ay, avatar_size, avatar_size), smooth=True)
                else:
                    pygame.draw.circle(self.screen, COLORS['BLUE'],
                                       (ax + avatar_size // 2, rect.centery), avatar_size // 2)

                text_x = ax + avatar_size + int(6 * scale)
                text_w = max(10, rect.right - text_x - 4)
                name = member.name + ("（你）" if actor_id == local_id else "")
                name_surf = small_font.render(name, True, COLORS['WHITE'])
                if name_surf.get_width() > text_w:
                    short = name
                    while short and small_font.size(short + "…")[0] > text_w:
                        short = short[:-1]
                    name_surf = small_font.render(short + "…", True, COLORS['WHITE'])
                line_y = rect.y + max(2, int(3 * scale))
                self.screen.blit(name_surf, (text_x, line_y))
                line_y += small_font.get_height() + int(1 * scale)

                class_name = CLASSES.get(getattr(member, 'char_class', ''), {}).get('name', '')
                sub_text = f"{class_name} Lv.{getattr(member, 'level', 1)}".strip()
                sub_surf = small_font.render(sub_text, True, COLORS['LIGHT_GRAY'])
                if sub_surf.get_width() > text_w:
                    sub_surf = small_font.render(class_name or f"Lv.{getattr(member, 'level', 1)}",
                                                 True, COLORS['LIGHT_GRAY'])
                self.screen.blit(sub_surf, (text_x, line_y))
                line_y += small_font.get_height() + int(1 * scale)

                hp_surf = small_font.render(f"HP {member.hp}/{member.max_hp}", True, COLORS['HP_GREEN'])
                if hp_surf.get_width() > text_w:
                    hp_surf = small_font.render(f"{member.hp}/{member.max_hp}", True, COLORS['HP_GREEN'])
                self.screen.blit(hp_surf, (text_x, line_y))
                line_y += small_font.get_height() + int(1 * scale)

                bar_h = max(4, min(int(7 * scale), rect.bottom - line_y - 2))
                ratio = max(0.0, min(1.0, member.hp / max(1, member.max_hp)))
                theme.draw_progress(self.screen, pygame.Rect(text_x, line_y, text_w, bar_h),
                                    ratio, color=theme.SUCCESS)

                info_y = line_y + bar_h + int(1 * scale)
                if info_y + small_font.get_height() <= rect.bottom - 2:
                    extra = f"MP {member.mp}/{member.max_mp}"
                    if getattr(member, 'shield', 0) > 0:
                        extra += f" 盾{member.shield}"
                    extra_surf = small_font.render(extra, True, COLORS['MP_BLUE'])
                    if extra_surf.get_width() > text_w:
                        extra_surf = small_font.render(f"{member.mp}/{member.max_mp}", True, COLORS['MP_BLUE'])
                    self.screen.blit(extra_surf, (text_x, info_y))
            game_state.ui_heal_target_rects = target_rects

            footer_mid_y = grid_bottom + footer_h // 2
            tip_surf = small_font.render("选择技能生效目标", True, COLORS['LIGHT_GRAY'])
            self.screen.blit(tip_surf, tip_surf.get_rect(midleft=(margin_x, footer_mid_y)))
            if game_state.settings.get('show_tips', True):
                foot_hint = small_font.render("[数字键/方向键] 选择  [回车/点击] 确认  [右键/ESC] 返回", True, COLORS['GRAY'])
                self.screen.blit(foot_hint, foot_hint.get_rect(midright=(self.width - margin_x, footer_mid_y)))

        elif game_state.battle_active and game_state.active_menu == 'enemy_target':
            scale = get_ui_scale()
            margin_x = int(self.width * 0.015)
            header_h = small_font.get_height() + int(8 * scale)
            footer_h = small_font.get_height() + int(8 * scale)
            zone_top = self.log_top
            zone_h = self.height - zone_top

            zone_surf = pygame.Surface((self.width, zone_h))
            zone_surf.fill(theme.BG)
            self.screen.blit(zone_surf, (0, zone_top))
            pygame.draw.line(self.screen, COLORS['RED'], (0, zone_top), (self.width, zone_top), 2)

            header_mid_y = zone_top + header_h // 2
            skill_idx = getattr(game_state, 'enemy_target_pending_skill_index', None)
            skill_name = ''
            if skill_idx is not None and game_state.player and 0 <= skill_idx < len(game_state.player.skills):
                skill_name = game_state.player.skills[skill_idx].get('name', '')
            title_text = f"选择技能释放目标 · {skill_name}" if skill_name else "选择技能释放目标"
            header_text = font.render(title_text, True, COLORS['GOLD'])
            self.screen.blit(header_text, header_text.get_rect(midleft=(margin_x, header_mid_y)))
            back_surf = small_font.render("[右键/ESC] 返回", True, COLORS['GRAY'])
            self.screen.blit(back_surf, back_surf.get_rect(midright=(self.width - margin_x, header_mid_y)))

            choices = list(getattr(game_state, 'enemy_target_choices', []) or [])
            selected_pos = int(getattr(game_state, 'enemy_target_index', 0) or 0)
            if choices:
                selected_pos %= len(choices)
            enemies = game_state.get_enemies() if hasattr(game_state, 'get_enemies') else []
            grid_top = zone_top + header_h + int(2 * scale)
            grid_bottom = self.height - footer_h
            avail_w = self.width - margin_x * 2
            card_gap = max(int(self.width * 0.012), 6)
            n = max(1, len(choices))
            card_w = max(120, min(int(self.width * 0.24), (avail_w - card_gap * (n - 1)) // n))
            total_w = card_w * n + card_gap * (n - 1)
            x0 = max(margin_x, (self.width - total_w) // 2)
            area_h = max(20, grid_bottom - grid_top - int(4 * scale))
            card_h = min(area_h, max(int(self.height * 0.17), small_font.get_height() * 5 + int(12 * scale)))
            y = grid_top + max(0, (grid_bottom - grid_top - card_h) // 2)
            mouse_pos = pygame.mouse.get_pos()
            target_rects = []
            for i, enemy_index in enumerate(choices):
                if enemy_index < 0 or enemy_index >= len(enemies):
                    continue
                enemy = enemies[enemy_index]
                if enemy is None:
                    continue
                rect = pygame.Rect(x0 + i * (card_w + card_gap), y, card_w, card_h)
                target_rects.append((enemy_index, rect))
                selected = (i == selected_pos)
                hovered = rect.collidepoint(mouse_pos)
                theme.draw_card(self.screen, rect, selected=selected, hover=hovered,
                                accent=COLORS['GOLD'] if selected else COLORS['RED'],
                                fill=theme.CARD_ELEVATED if selected else None,
                                radius_px=theme.RADIUS_MD, shadow=False)

                num_surf = small_font.render(f"{i + 1}", True, COLORS['GOLD'] if selected else COLORS['GRAY'])
                self.screen.blit(num_surf, (rect.x + 5, rect.y + 3))

                portrait_size = max(20, min(card_h - 10, int(card_h * 0.62)))
                ax = rect.x + int(6 * scale)
                ay = rect.centery - portrait_size // 2
                portrait_rect = pygame.Rect(ax, ay, portrait_size, portrait_size)
                enemy_img = (resource_manager.get_enemy_frame(enemy.image_name)
                             if hasattr(enemy, 'image_name') and enemy.image_name else None)
                if enemy_img is not None:
                    self.blit_contained(enemy_img, portrait_rect, smooth=False)
                else:
                    pygame.draw.circle(self.screen, COLORS['RED'],
                                       portrait_rect.center, portrait_size // 2)
                if selected:
                    pygame.draw.rect(self.screen, COLORS['GOLD'], portrait_rect.inflate(4, 4), 2, border_radius=4)

                text_x = ax + portrait_size + int(6 * scale)
                text_w = max(10, rect.right - text_x - 4)
                name = getattr(enemy, 'name', '敌人')
                name_surf = small_font.render(name, True, COLORS['GOLD'] if selected else COLORS['WHITE'])
                if name_surf.get_width() > text_w:
                    short = name
                    while short and small_font.size(short + "…")[0] > text_w:
                        short = short[:-1]
                    name_surf = small_font.render(short + "…", True, COLORS['GOLD'] if selected else COLORS['WHITE'])
                line_y = rect.y + max(2, int(3 * scale))
                self.screen.blit(name_surf, (text_x, line_y))
                line_y += small_font.get_height() + int(1 * scale)

                tag = 'BOSS' if getattr(enemy, 'is_boss', False) else (
                    '精英' if getattr(enemy, 'is_elite', False) or name.startswith('精英·') else '')
                sub_text = f"Lv.{getattr(enemy, 'level', 1)}" + (f" · {tag}" if tag else "")
                sub_surf = small_font.render(sub_text, True, COLORS['LIGHT_GRAY'])
                self.screen.blit(sub_surf, (text_x, line_y))
                line_y += small_font.get_height() + int(1 * scale)

                hp_surf = small_font.render(f"HP {enemy.hp}/{enemy.max_hp}", True, COLORS['HP_RED'])
                if hp_surf.get_width() > text_w:
                    hp_surf = small_font.render(f"{enemy.hp}/{enemy.max_hp}", True, COLORS['HP_RED'])
                self.screen.blit(hp_surf, (text_x, line_y))
                line_y += small_font.get_height() + int(1 * scale)

                bar_h = max(4, min(int(7 * scale), rect.bottom - line_y - 2))
                ratio = max(0.0, min(1.0, enemy.hp / max(1, enemy.max_hp)))
                theme.draw_progress(self.screen, pygame.Rect(text_x, line_y, text_w, bar_h),
                                    ratio, color=theme.DANGER if hasattr(theme, 'DANGER') else COLORS['RED'])

                info_y = line_y + bar_h + int(1 * scale)
                if info_y + small_font.get_height() <= rect.bottom - 2:
                    elem_names = enemy.get_element_names() if hasattr(enemy, 'get_element_names') else []
                    extra = f"元素：{'、'.join(elem_names)}" if elem_names else "无元素"
                    if selected:
                        extra = "当前目标"
                    extra_surf = small_font.render(extra, True, COLORS['GOLD'] if selected else COLORS['LIGHT_GRAY'])
                    if extra_surf.get_width() > text_w:
                        short = extra
                        while short and small_font.size(short + "…")[0] > text_w:
                            short = short[:-1]
                        extra_surf = small_font.render(short + "…", True, COLORS['GOLD'] if selected else COLORS['LIGHT_GRAY'])
                    self.screen.blit(extra_surf, (text_x, info_y))
            game_state.ui_enemy_target_rects = target_rects

            footer_mid_y = grid_bottom + footer_h // 2
            tip_surf = small_font.render("选择本回合技能的释放目标", True, COLORS['LIGHT_GRAY'])
            self.screen.blit(tip_surf, tip_surf.get_rect(midleft=(margin_x, footer_mid_y)))
            if game_state.settings.get('show_tips', True):
                foot_hint = small_font.render("[数字键/方向键] 选择  [回车/点击] 确认  [右键/ESC] 返回", True, COLORS['GRAY'])
                self.screen.blit(foot_hint, foot_hint.get_rect(midright=(self.width - margin_x, footer_mid_y)))

        elif game_state.battle_active and game_state.active_menu == 'escape_confirm':
            mouse_pos = pygame.mouse.get_pos()
            btn_w = max(int(self.width * 0.10), font.size("[Y] 是")[0] + int(24 * get_ui_scale()))
            btn_h = max(int(self.height * 0.045), small_font.get_height() + int(10 * get_ui_scale()))
            btn_y = action_top + max(0, (self.action_height - 5 - btn_h) // 2)
            gap = int(self.width * 0.02)
            yes_rect = pygame.Rect(self.width // 2 - gap // 2 - btn_w, btn_y, btn_w, btn_h)
            no_rect = pygame.Rect(self.width // 2 + gap // 2, btn_y, btn_w, btn_h)
            game_state.ui_escape_confirm_rects = {'yes': yes_rect, 'no': no_rect}

            confirm_surf = font.render("确认要逃跑吗？", True, COLORS['GOLD'])
            self.screen.blit(confirm_surf, confirm_surf.get_rect(
                midright=(yes_rect.left - int(self.width * 0.025), btn_y + btn_h // 2)))

            for key, rect, label, base_color in (
                    ('yes', yes_rect, "[Y] 是", COLORS['RED']),
                    ('no', no_rect, "[N] 否", COLORS['GREEN'])):
                hovered = rect.collidepoint(mouse_pos) or getattr(game_state, 'battle_escape_hover', None) == key
                theme.draw_button(self.screen, rect, label, font,
                                  variant='destructive' if key == 'yes' else 'default',
                                  hover=hovered, radius_px=theme.RADIUS_SM)

            hint_surf = small_font.render("点击或按 Y / N / ESC", True, COLORS['GRAY'])
            hint_x = no_rect.right + int(self.width * 0.02)
            if hint_x + hint_surf.get_width() < self.width - 8:
                self.screen.blit(hint_surf, hint_surf.get_rect(midleft=(hint_x, btn_y + btn_h // 2)))

        elif game_state.battle_active and game_state.active_menu == 'enemy_info':
            enemy = game_state.current_enemy
            is_boss = getattr(enemy, 'is_boss', False) if enemy else False

            self.overlay.set_alpha(180)
            self.overlay.fill(COLORS['OVERLAY'])
            self.screen.blit(self.overlay, (0, 0))

            title_text = "⚠ BOSS信息 ⚠" if is_boss else "敌人信息"
            title_color = theme.DESTRUCTIVE if is_boss else theme.GOLD

            info_lines = []
            if enemy:
                info_lines = [
                    (f"名称: {enemy.name}", theme.FOREGROUND),
                    (f"等级: {enemy.level}", theme.GOLD),
                    (f"生命: {enemy.hp}/{enemy.max_hp}", theme.SUCCESS),
                    (f"攻击: {enemy.attack}", theme.DESTRUCTIVE),
                    (f"防御: {enemy.defense}", theme.INFO),
                    (f"速度: {enemy.speed}", theme.FOREGROUND),
                    (f"经验奖励: {enemy.exp_reward}", theme.GOLD),
                    (f"金币奖励: {enemy.gold_reward}", theme.GOLD),
                ]
                elem_names = enemy.get_element_names() if hasattr(enemy, 'get_element_names') else []
                if elem_names:
                    info_lines.append((f"元素: {'、'.join(elem_names)}", theme.WARNING))
                if is_boss:
                    phase_label = enemy.get_boss_phase_label() if hasattr(enemy, 'get_boss_phase_label') else '第一阶段'
                    info_lines.append((f"当前阶段: {phase_label}", theme.WARNING))
                if hasattr(enemy, 'get_intent_label'):
                    intent = enemy.get_intent_label()
                    if intent:
                        info_lines.append((f"下回合意图: {intent}", theme.WARNING))
                if is_boss:
                    info_lines.append(("", theme.FOREGROUND))
                    info_lines.append(("【BOSS技能】", theme.DESTRUCTIVE))
                    boss_skills = [
                        "狂暴打击: 高伤害单体攻击",
                        "暗影诅咒: 降低玩家攻击力",
                        "生命汲取: 伤害并恢复自身HP",
                        "护盾壁垒: 获得护盾提升防御(血<50%)",
                        "狂暴模式: 大幅提升攻击(血<40%)",
                        "中毒吐息: 使玩家中毒",
                        "阶段转换: 血量66%/33%时强化技能与攻击",
                    ]
                    for sk in boss_skills:
                        info_lines.append((f"  • {sk}", theme.FOREGROUND))
                info_lines.append(("", theme.FOREGROUND))
                info_lines.append(("【元素反应】", theme.GOLD))
                info_lines.append(("  火+中毒=爆燃  火+冰冻=融化", theme.MUTED_FG))
                info_lines.append(("  雷+冰冻=超导  暗+负面=暗蚀", theme.MUTED_FG))
            else:
                info_lines.append(("暂无敌人信息", theme.MUTED_FG))

            line_height = int(self.height * 0.028)
            panel_width = int(self.width * 0.32)
            panel_height = line_height * (len(info_lines) + 3) + int(self.height * 0.032)
            panel_x = self.width // 2 - panel_width // 2
            panel_y = self.height // 2 - panel_height // 2

            panel_rect = pygame.Rect(panel_x, panel_y, panel_width, panel_height)
            theme.draw_dialog(self.screen, panel_rect,
                              accent=theme.DESTRUCTIVE if is_boss else theme.GOLD)

            # 标题直接置于对话框顶部(不填充亮色标题条, 保证文字对比度)
            title_surf = font.render(title_text, True, title_color)
            title_rect = title_surf.get_rect(
                center=(panel_x + panel_width // 2, panel_y + int(self.height * 0.034)))
            self.screen.blit(title_surf, title_rect)

            y = panel_y + int(self.height * 0.062)
            for line_text, line_color in info_lines:
                if line_text:
                    line_surf = small_font.render(line_text, True, line_color)
                    self.screen.blit(line_surf, (panel_x + int(self.width * 0.02), y))
                y += line_height

            # 可点击的关闭按钮(支持鼠标悬停高亮与点击, 点击面板外也可关闭)
            close_w = max(int(self.width * 0.09), small_font.size("[ESC] 关闭")[0] + int(20 * get_ui_scale()))
            close_h = max(int(self.height * 0.04), small_font.get_height() + int(10 * get_ui_scale()))
            close_rect = pygame.Rect(0, 0, close_w, close_h)
            close_rect.midbottom = (panel_x + panel_width // 2, panel_y + panel_height - int(self.height * 0.006))
            game_state.ui_enemy_info_close_rect = close_rect
            game_state.ui_enemy_info_panel_rect = pygame.Rect(panel_x, panel_y, panel_width, panel_height)
            close_hovered = close_rect.collidepoint(pygame.mouse.get_pos()) or getattr(
                game_state, 'battle_enemy_close_hover', False)
            theme.draw_button(self.screen, close_rect, "[ESC] 关闭", small_font,
                              variant='secondary', hover=close_hovered,
                              radius_px=theme.RADIUS_SM)