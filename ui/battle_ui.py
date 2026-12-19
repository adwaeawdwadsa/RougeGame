import pygame
import os
import math
from settings import *
from utils import get_font, draw_health_bar, wrap_text, get_ui_scale
from resources import resource_manager
from . import get_attribute_name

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
    scaled = pygame.transform.smoothscale(raw, (size, size))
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
    }

    def draw_top_bar(self, player, enemy=None, game_state=None):
        """绘制顶部状态栏（玩家块 / 楼层 / 敌人块 分层排列，避免 HP/MP/EXP 文字互相挤压）"""
        bar_h = self.top_bar_height
        strip = pygame.Surface((self.width, bar_h), pygame.SRCALPHA)
        strip.fill((16, 16, 28, 205))
        self.screen.blit(strip, (0, 0))
        pygame.draw.line(self.screen, COLORS['GOLD'], (0, bar_h - 2), (self.width, bar_h - 2), 1)

        pad_x = int(self.width * 0.012)
        gap = int(self.height * 0.004)
        font = get_font('MEDIUM')
        small_font = get_font('SMALL')
        block_w = int(self.width * 0.30)
        y0 = int(self.height * 0.008)
        bar_h_px = small_font.get_height() + 4
        exp_h = small_font.get_height() + 2

        if game_state and game_state.active_menu != 'equipment':
            x = pad_x
            name_row_h = font.get_height()
            name_surf = font.render(f"{player.name} Lv.{player.level}", True, COLORS['WHITE'])
            self.screen.blit(name_surf, (x, y0))
            # 状态效果紧跟名字显示在同一行
            self._draw_status_effects(player, x + name_surf.get_width() + 10,
                                      y0 + (name_row_h - small_font.get_height()) // 2,
                                      small_font, 'horizontal')

            # 金币右对齐到玩家信息块右缘
            gold_right = x + block_w
            if self.gold_icon:
                icon_sz = small_font.get_height() + 2
                icon_scaled = pygame.transform.scale(self.gold_icon, (icon_sz, icon_sz))
                gold_surf = font.render(str(player.gold), True, COLORS['GOLD'])
                gx = gold_right - gold_surf.get_width()
                self.screen.blit(gold_surf, (gx, y0))
                self.screen.blit(icon_scaled, (gx - icon_sz - 4, y0 + (name_row_h - icon_sz) // 2))
            else:
                gold_surf = font.render(f"金币 {player.gold}", True, COLORS['GOLD'])
                self.screen.blit(gold_surf, (gold_right - gold_surf.get_width(), y0))

            y = y0 + name_row_h + gap
            draw_health_bar(self.screen, x, y, block_w, bar_h_px,
                           player.hp, player.max_hp, COLORS['HP_GREEN'], COLORS['HP_RED'])
            y += bar_h_px + gap
            draw_health_bar(self.screen, x, y, block_w, bar_h_px,
                           player.mp, player.max_mp, COLORS['MP_BLUE'], COLORS['DARK_BLUE'])
            y += bar_h_px + gap
            exp_ratio = player.exp / player.exp_to_next if player.exp_to_next > 0 else 0
            exp_ratio = max(0.0, min(1.0, exp_ratio))
            pygame.draw.rect(self.screen, (40, 40, 50), (x, y, block_w, exp_h))
            pygame.draw.rect(self.screen, COLORS['EXP_BAR'], (x, y, int(block_w * exp_ratio), exp_h))
            pygame.draw.rect(self.screen, COLORS['DARK_GRAY'], (x, y, block_w, exp_h), 1)
            exp_text = small_font.render(f"EXP {player.exp}/{player.exp_to_next}", True, COLORS['WHITE'])
            self.screen.blit(exp_text, exp_text.get_rect(center=(x + block_w // 2, y + exp_h // 2)))

        # 中间楼层信息
        if game_state:
            floor_surf = font.render(f"第 {game_state.dungeon_floor} 层", True, COLORS['FLOOR_GRAY'])
            self.screen.blit(floor_surf, floor_surf.get_rect(center=(self.width // 2, y0 + font.get_height() // 2)))

        if enemy and enemy.is_alive:
            ex = self.width - pad_x - block_w
            enemy_name = f"◆ {enemy.name} Lv.{enemy.level}"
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
            self._draw_status_effects(enemy, ex, y, small_font, 'horizontal')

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
            base_size = int(min(self.width, self.height) * 0.18)
            orig_width, orig_height = player_image.get_size()
            aspect_ratio = orig_width / orig_height
            scaled_width = base_size
            scaled_height = int(base_size / aspect_ratio)
            scaled_image = pygame.transform.scale(player_image, (scaled_width, scaled_height))
            image_rect = scaled_image.get_rect(center=(player_x, player_y))
            self.screen.blit(scaled_image, image_rect)
            image_bottom = image_rect.bottom
        else:
            circle_radius = int(min(self.width, self.height) * 0.06)
            pygame.draw.circle(self.screen, COLORS['BLUE'], (player_x, player_y), circle_radius)
            pygame.draw.circle(self.screen, COLORS['LIGHT_GRAY'], (player_x, player_y), circle_radius, 2)
            image_bottom = player_y + circle_radius

        name_surf = small_font.render(player.name, True, COLORS['WHITE'])
        hp_text = small_font.render(f"HP: {player.hp}/{player.max_hp}", True, COLORS['HP_GREEN'])
        self._draw_battle_label(player_x, image_bottom + 2, name_surf, hp_text, small_font)

        if enemy and enemy.is_alive:
            enemy_x = self.width - int(self.width * 0.15)
            enemy_y = center_y

            enemy_image = resource_manager.get_enemy_frame(enemy.image_name) if hasattr(enemy, 'image_name') and enemy.image_name else None

            if enemy_image:
                base_size = int(min(self.width, self.height) * 0.18)
                orig_width, orig_height = enemy_image.get_size()
                aspect_ratio = orig_width / orig_height
                scaled_width = base_size
                scaled_height = int(base_size / aspect_ratio)
                scaled_image = pygame.transform.scale(enemy_image, (scaled_width, scaled_height))
                image_rect = scaled_image.get_rect(center=(enemy_x, enemy_y))
                self.screen.blit(scaled_image, image_rect)
                enemy_bottom = image_rect.bottom
            else:
                if "魔王" in enemy.name or "龙" in enemy.name:
                    color = COLORS['RED']
                elif "狼" in enemy.name or "蝙蝠" in enemy.name:
                    color = (150, 150, 150)
                elif "哥布林" in enemy.name:
                    color = (50, 200, 80)
                elif "骷髅" in enemy.name or "亡灵" in enemy.name:
                    color = COLORS['FLOOR_GRAY']
                else:
                    color = (100, 200, 100)

                circle_radius = int(min(self.width, self.height) * 0.06)
                pygame.draw.circle(self.screen, color, (enemy_x, enemy_y), circle_radius)
                pygame.draw.circle(self.screen, COLORS['LIGHT_GRAY'], (enemy_x, enemy_y), circle_radius, 2)
                enemy_bottom = enemy_y + circle_radius

            name_surf = small_font.render(enemy.name, True, COLORS['WHITE'])
            hp_text = small_font.render(f"HP: {enemy.hp}/{enemy.max_hp}", True, COLORS['HP_RED'])
            self._draw_battle_label(enemy_x, enemy_bottom + 2, name_surf, hp_text, small_font)

        if game_state.battle_active:
            turn_text = "◆ 玩家回合" if game_state.player_turn else "◆ 敌人回合"
            turn_color = COLORS['GREEN'] if game_state.player_turn else COLORS['RED']
            turn_surf = font.render(turn_text, True, turn_color)
            self.screen.blit(turn_surf, turn_surf.get_rect(
                center=(center_x, self.battle_top + font.get_height() // 2 + 4)))

        if enemy and enemy.is_alive:
            vs_font = get_font('TITLE')
            vs_surf = vs_font.render("VS", True, COLORS['GOLD'])
            self.screen.blit(vs_surf, vs_surf.get_rect(center=(center_x, center_y)))

        self._draw_floating_texts(game_state)

    def _draw_floating_texts(self, game_state):
        """渲染战斗伤害飘字: 向上漂移+渐隐, 约 800ms 生命周期, 过期条目在此清理。"""
        texts = getattr(game_state, 'battle_floating_texts', None)
        if not texts:
            return
        now = pygame.time.get_ticks()
        duration = 800
        alive = []
        for t in texts:
            elapsed = now - t.get('start_time', now)
            if elapsed >= duration:
                continue
            alive.append(t)
            progress = elapsed / duration
            x = int(t['x'] * self.width)
            # 水平钳制, 长文本(如 暴击!-1200)不越出屏幕
            x = max(int(self.width * 0.08), min(x, int(self.width * 0.92)))
            y = int(t['y'] * self.height) - int(progress * self.height * 0.10)
            alpha = max(0, int(255 * (1 - progress)))
            font = get_font('LARGE') if t.get('big') else get_font('MEDIUM')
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

        self.log_bg.set_alpha(180)
        self.log_bg.fill(COLORS['PANEL_DARK'])
        self.screen.blit(self.log_bg, (0, self.log_top + 2))

        y = log_top + 2
        line_h = font.get_height() + 2
        max_lines = max(1, (self.log_height - 10) // line_h)

        messages = game_state.log_messages[-max_lines:] if game_state.log_messages else []

        for msg, color in messages:
            max_text_w = int(self.width) - 20
            if font.size(msg)[0] > max_text_w:
                ellipsis = "..."
                msg_text = msg
                while msg_text and font.size(msg_text + ellipsis)[0] > max_text_w:
                    msg_text = msg_text[:-1]
                msg = msg_text + ellipsis
            text_surf = font.render(msg, True, color)
            self.screen.blit(text_surf, (10, y))
            y += line_h

    def _draw_status_effects(self, entity, x, y, font, layout='vertical'):
        """通用状态效果渲染：支持垂直/水平布局"""
        offset = 0
        step = max(int(self.height * 0.022), font.get_height() + 2) if layout == 'vertical' else 0
        if hasattr(entity, 'shield') and entity.shield > 0:
            sh_surf = font.render(f"盾{entity.shield}", True, COLORS['SHIELD_BLUE'])
            self.screen.blit(sh_surf, (x + offset, y))
            if layout == 'vertical':
                y += step
            else:
                offset += sh_surf.get_width() + 10
        for b in getattr(entity, 'buffs', []):
            icon_info = self.STATUS_ICONS.get(b['type'])
            if icon_info:
                txt = f"{icon_info[0]}({b['duration']})"
                b_surf = font.render(txt, True, icon_info[1])
                self.screen.blit(b_surf, (x + offset, y))
                if layout == 'vertical':
                    y += step
                else:
                    offset += b_surf.get_width() + 10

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
        unlocked = player.is_skill_unlocked(idx) if hasattr(player, 'is_skill_unlocked') else True
        unlock_level = player.get_skill_unlock_level(idx) if hasattr(player, 'get_skill_unlock_level') else 1

        scale = get_ui_scale()
        panel_h = int(self.height * 0.17)
        panel_y = self.log_top - panel_h
        panel_w = self.width
        panel_x = 0

        panel_surf = pygame.Surface((panel_w, panel_h), pygame.SRCALPHA)
        panel_surf.fill((15, 15, 30, 215))
        self.screen.blit(panel_surf, (panel_x, panel_y))
        pygame.draw.line(self.screen, COLORS['GOLD'], (0, panel_y), (panel_w, panel_y), 2)

        y = panel_y + int(self.height * 0.008)
        x = int(self.width * 0.02)

        # 技能图标(位于面板左侧)
        icon_size = max(16, panel_h - int(16 * scale))
        icon = get_skill_icon(getattr(player, 'char_class', ''), idx, icon_size)
        if icon:
            icon_x = x
            icon_y = panel_y + (panel_h - icon_size) // 2
            self.screen.blit(icon, (icon_x, icon_y))
            pygame.draw.rect(self.screen, type_color, (icon_x, icon_y, icon_size, icon_size), 2, border_radius=4)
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
            lvl_text = small_font.render(f"Lv.{skill_lvl}/5", True, COLORS['GOLD'] if skill_lvl < 5 else COLORS['ERROR_RED'])
            lvl_rect = lvl_text.get_rect(midleft=(lvl_x, type_bg_rect.centery))
            self.screen.blit(lvl_text, lvl_rect)

            bar_x = lvl_rect.right + 8
            bar_width = int(80 * scale)
            bar_height = max(6, int(8 * scale))
            bar_y = type_bg_rect.centery - bar_height // 2
            pygame.draw.rect(self.screen, COLORS['DARK_GRAY'], (bar_x, bar_y, bar_width, bar_height))
            fill_w = int(bar_width * skill_lvl / 5)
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

        # 右侧信息列: 预计伤害 + 下级预览
        info_x = int(self.width * 0.62)
        info_y = y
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
            est_surf = small_font.render(f"预计伤害: {est}", True, (255, 220, 130))
            self.screen.blit(est_surf, (info_x, info_y))
            info_y += line_h

        # 下级预览(有技能点且未满级时显示主效果行对比)
        if unlocked and hasattr(player, 'skill_points') and player.skill_points > 0 and skill_lvl < 5:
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
        self.screen.blit(small_font.render(floor_text, True, COLORS['FLOOR_GRAY']), (x, current_y))

    def draw_action_bar(self, game_state):
        """绘制操作栏"""
        action_top = self.action_top + 5
        font = get_font('MEDIUM')
        small_font = get_font('SMALL')

        self.action_bar_bg.set_alpha(200)
        self.action_bar_bg.fill(COLORS['PANEL_MID'])
        self.screen.blit(self.action_bar_bg, (0, self.action_top + 2))

        if not game_state.battle_active and game_state.active_menu is None:
            btn_texts = [
                ("[空格] 探索",     COLORS['GREEN'],       'explore'),
                ("[M] 商店",        (255, 190, 80),        'shop'),
                ("[H] 帮助",        COLORS['WHITE'],       'help'),
                ("[I] 背包",        COLORS['GOLD'],        'inventory'),
                ("[E] 装备",        (150, 80, 200),        'equipment'),
                ("[T] 天赋",        (180, 255, 100),       'talent'),
                ("[S] 状态",        COLORS['BLUE'],        'status'),
                ("[C] 锻造",        (200, 150, 80),        'crafting'),
                ("[B] 图鉴",        (150, 100, 255),       'bestiary'),
                ("[F5] 存档",       COLORS['DEF_UP'],       'save'),
                ("[F9] 读档",       (100, 160, 255),       'load'),
                ("[A] 成就",        COLORS['ATK_UP'],       'achievement'),
                ("[V] 转生",        (255, 150, 200),       'rebirth'),
            ]
            # 13 个入口按 7 列 × 2 行排布, 保证全部落在底部行动栏内(原 6 列会令第 13 项换到第 3 行并掉出屏幕)
            cols = 7
            x0 = int(self.width * 0.02)
            spacing_x = (self.width - x0 * 2) // cols
            row_step = font.get_height() + max(2, int(self.height * 0.006))
            btn_height = font.get_height() + 2
            y0 = action_top + int(self.height * 0.008)
            for idx, (text, color, action) in enumerate(btn_texts):
                r, c = divmod(idx, cols)
                surf = font.render(text, True, color)
                btn_y = y0 + r * row_step
                btn_width = surf.get_width() + 10
                px = x0 + c * spacing_x

                self.buttons.append({
                    'action': f'explore_{action}',
                    'rect': pygame.Rect(px - 5, btn_y - 2, btn_width, btn_height),
                })

                self.screen.blit(surf, (px, btn_y))
            return

        # active_menu 为 None 属于异常状态(如暂停菜单子界面返回时丢失),
        # 兜底按行动菜单渲染,避免底部只有空面板、玩家不知如何操作
        if game_state.battle_active and game_state.active_menu in ('action', None):
            actions = [
                ("[S] 技能", COLORS['BLUE']),
                ("[E] 逃跑", COLORS['GRAY']),
                ("[I] 查看敌人", COLORS['GOLD']),
                ("[B] 背包", (200, 180, 100)),
                ("[Q] 状态", (100, 180, 220)),
            ]
            x = int(self.width * 0.015)
            y = action_top + int(self.height * 0.005)
            btn_width = int(self.width * 0.13)
            btn_height = max(int(self.height * 0.035), font.get_height() + 8)
            spacing_x = int(self.width * 0.135)
            spacing_y = int(self.height * 0.04)

            for idx, (text, color) in enumerate(actions):
                if idx == game_state.selected_action:
                    pygame.draw.rect(self.screen, COLORS['HIGHLIGHT_BORDER'], (x - 5, y - 2, btn_width, btn_height), 2)
                surf = font.render(text, True, color)
                self.screen.blit(surf, (x, y + 2))
                x += spacing_x

                # 5 个行动项单行排布, 避免第 5 项换行后贴住屏幕底边
                if (idx + 1) % 5 == 0:
                    x = int(self.width * 0.015)
                    y += spacing_y

            # 伤害预估提示（使用稳定区间，避免每帧随机跳动）
            enemy = game_state.current_enemy
            player = game_state.player
            if enemy and enemy.is_alive and player:
                atk_min, atk_max = player.get_attack_power_range()
                defense = enemy.get_defense() if hasattr(enemy, 'get_defense') else enemy.defense
                est_min = max(1, int(atk_min * (100.0 / (100.0 + defense))))
                est_max = max(1, int(atk_max * (100.0 / (100.0 + defense))))
                tip = small_font.render(f"预计伤害: {est_min}~{est_max}", True, (255, 220, 130))
                self.screen.blit(tip, (int(self.width * 0.7), action_top + int(self.height * 0.005)))

        elif game_state.battle_active and game_state.active_menu == 'skills':
            scale = get_ui_scale()
            margin_x = int(self.width * 0.015)
            col_gap = int(self.width * 0.01)
            card_w = (self.width - margin_x * 2 - col_gap * 3) // 4
            header_h = small_font.get_height() + int(8 * scale)
            footer_h = small_font.get_height() + int(8 * scale)
            zone_top = self.log_top
            zone_h = self.height - zone_top

            # 技能面板区域使用不透明底板, 与日志区/战斗区彻底分离
            zone_surf = pygame.Surface((self.width, zone_h))
            zone_surf.fill(COLORS['PANEL_DARK'])
            self.screen.blit(zone_surf, (0, zone_top))
            pygame.draw.line(self.screen, COLORS['GOLD'], (0, zone_top), (self.width, zone_top), 2)

            # 标题行
            header_mid_y = zone_top + header_h // 2
            header_text = font.render("选择技能", True, COLORS['GOLD'])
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

            selected_idx = getattr(game_state.player, 'selected_skill_index', 0)
            mouse_pos = pygame.mouse.get_pos()
            hovered_skill = -1
            card_rects = []  # 注册给 combat_loop 做鼠标点击命中
            char_class = getattr(game_state.player, 'char_class', '')

            for idx, skill in enumerate(skills):
                row, col = divmod(idx, 4)
                x = margin_x + col * (card_w + col_gap)
                y = grid_top + row * (card_h + row_gap)
                skill_type = skill.get('type', 'physical')
                type_color = self.SKILL_TYPE_COLORS.get(skill_type, COLORS['FLOOR_GRAY'])
                cost = game_state.player.get_skill_cost(idx) if hasattr(game_state.player, 'get_skill_cost') else skill.get('cost', 0)
                unlocked = game_state.player.is_skill_unlocked(idx) if hasattr(game_state.player, 'is_skill_unlocked') else True
                unlock_level = game_state.player.get_skill_unlock_level(idx) if hasattr(game_state.player, 'get_skill_unlock_level') else 1
                can_use = (game_state.player.mp >= cost if cost > 0 else True) and unlocked
                skill_lvl = game_state.player.skill_levels[idx] if hasattr(game_state.player, 'skill_levels') else 1
                selected = (idx == selected_idx)

                skill_rect = pygame.Rect(x, y, card_w, card_h)
                card_rects.append((idx, skill_rect))
                is_hovered = skill_rect.collidepoint(mouse_pos)
                if is_hovered and not selected:
                    hovered_skill = idx

                if selected:
                    pygame.draw.rect(self.screen, COLORS['SELECTED_BG'], skill_rect, border_radius=4)
                    pygame.draw.rect(self.screen, COLORS['GOLD'], skill_rect, 2, border_radius=4)
                elif is_hovered:
                    pygame.draw.rect(self.screen, COLORS['PANEL_LIGHT'], skill_rect, border_radius=4)
                    pygame.draw.rect(self.screen, COLORS['HIGHLIGHT_BORDER'], skill_rect, 1, border_radius=4)
                else:
                    pygame.draw.rect(self.screen, COLORS['SLOT_BG'], skill_rect, border_radius=4)
                pygame.draw.rect(self.screen, type_color if unlocked else COLORS['GRAY'], (x, y, 3, card_h))

                # 左侧技能图标
                icon_pad = max(2, int(4 * scale))
                icon_size = max(12, card_h - icon_pad * 2)
                icon = get_skill_icon(char_class, idx, icon_size)
                text_x = x + int(8 * scale)
                if icon:
                    icon_x = x + int(6 * scale)
                    icon_y = y + (card_h - icon_size) // 2
                    icon_img = icon
                    if not can_use:
                        icon_img = icon.copy()
                        icon_img.set_alpha(110)
                    self.screen.blit(icon_img, (icon_x, icon_y))
                    pygame.draw.rect(self.screen, type_color if can_use else COLORS['GRAY'],
                                     (icon_x, icon_y, icon_size, icon_size), 1)
                    text_x = icon_x + icon_size + int(6 * scale)

                # 第1行: [n] 技能名 …… MP
                line1_y = y + max(1, int(3 * scale))
                num_color = COLORS['GOLD'] if selected else COLORS['GRAY']
                num_surf = small_font.render(f"{idx+1}", True, num_color)
                self.screen.blit(num_surf, (text_x, line1_y))

                if not unlocked:
                    name_color = COLORS['GRAY']
                else:
                    name_color = COLORS['GOLD'] if selected else (COLORS['GREEN'] if can_use else COLORS['GRAY'])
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
                line2_y = line1_y + small_font.get_height() + int(1 * scale)
                type_name = self.SKILL_TYPE_NAMES.get(skill_type, skill_type)
                type_surf = small_font.render(type_name, True, type_color if can_use else COLORS['GRAY'])
                self.screen.blit(type_surf, (text_x, line2_y))

                if not unlocked:
                    star_text = "未解锁"
                    star_color = (200, 110, 110)
                else:
                    star_text = "★" * skill_lvl + "☆" * (5 - skill_lvl)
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
            foot_hint = small_font.render("[数字键] 使用  [U] 升级  [←→↑↓] 切换  [点击] 选中/使用", True, COLORS['GRAY'])
            self.screen.blit(foot_hint, foot_hint.get_rect(midright=(self.width - margin_x, footer_mid_y)))

            if hovered_skill >= 0:
                h_skill = game_state.player.skills[hovered_skill]
                h_cost = game_state.player.get_skill_cost(hovered_skill) if hasattr(game_state.player, 'get_skill_cost') else h_skill.get('cost', 0)
                h_lvl = game_state.player.skill_levels[hovered_skill] if hasattr(game_state.player, 'skill_levels') else 1
                h_type = self.SKILL_TYPE_NAMES.get(h_skill.get('type', 'physical'), '物理')
                h_desc_lines = game_state.player.get_skill_description(hovered_skill) if hasattr(game_state.player, 'get_skill_description') else []
                h_unlocked = game_state.player.is_skill_unlocked(hovered_skill) if hasattr(game_state.player, 'is_skill_unlocked') else True
                h_unlock_level = game_state.player.get_skill_unlock_level(hovered_skill) if hasattr(game_state.player, 'get_skill_unlock_level') else 1

                if h_unlocked:
                    tip_lines = [f"{h_skill['name']} Lv.{h_lvl}", f"类型: {h_type}  MP: {h_cost}"]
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
                tip_surf.fill((30, 25, 40, 235))
                pygame.draw.rect(tip_surf, COLORS['GOLD'], (0, 0, tip_width - 1, tip_height - 1), 1)
                for ti, line in enumerate(tip_lines):
                    line_color = COLORS['GOLD'] if ti == 0 else (COLORS['WHITE'] if ti < 2 else COLORS['LIGHT_GRAY'])
                    tip_text = tip_font.render(line, True, line_color)
                    tip_surf.blit(tip_text, (10, 5 + ti * tip_line_h))
                self.screen.blit(tip_surf, (tip_x, tip_y))

        elif game_state.battle_active and game_state.active_menu == 'escape_confirm':
            font = get_font('LARGE')
            confirm_text = "确认要逃跑吗？"
            surf = font.render(confirm_text, True, COLORS['GOLD'])
            self.screen.blit(surf, (self.width // 2 - int(self.width * 0.12), action_top + int(self.height * 0.01)))

            confirm_btn = small_font.render("[Y] 是", True, COLORS['RED'])
            cancel_btn = small_font.render("[N] 否", True, COLORS['GREEN'])
            self.screen.blit(confirm_btn, (self.width // 2 - int(self.width * 0.08), action_top + int(self.height * 0.05)))
            self.screen.blit(cancel_btn, (self.width // 2 + int(self.width * 0.02), action_top + int(self.height * 0.05)))

        elif game_state.battle_active and game_state.active_menu == 'enemy_info':
            enemy = game_state.current_enemy
            is_boss = getattr(enemy, 'is_boss', False) if enemy else False

            self.overlay.set_alpha(180)
            self.overlay.fill(COLORS['OVERLAY'])
            self.screen.blit(self.overlay, (0, 0))

            title_text = "⚠ BOSS信息 ⚠" if is_boss else "敌人信息"
            title_color = COLORS['RED'] if is_boss else COLORS['GOLD']

            info_lines = []
            if enemy:
                info_lines = [
                    (f"名称: {enemy.name}", COLORS['WHITE']),
                    (f"等级: {enemy.level}", COLORS['GOLD']),
                    (f"生命: {enemy.hp}/{enemy.max_hp}", COLORS['GREEN']),
                    (f"攻击: {enemy.attack}", COLORS['RED']),
                    (f"防御: {enemy.defense}", COLORS['BLUE']),
                    (f"速度: {enemy.speed}", COLORS['WHITE']),
                    (f"经验奖励: {enemy.exp_reward}", COLORS['GOLD']),
                    (f"金币奖励: {enemy.gold_reward}", COLORS['GOLD']),
                ]
                if is_boss:
                    info_lines.append(("", COLORS['WHITE']))
                    info_lines.append(("【BOSS技能】", COLORS['RED']))
                    boss_skills = [
                        "狂暴打击: 高伤害单体攻击",
                        "暗影诅咒: 降低玩家攻击力",
                        "生命汲取: 伤害并恢复自身HP",
                        "护盾壁垒: 获得护盾提升防御(血<50%)",
                        "狂暴模式: 大幅提升攻击(血<30%)",
                        "中毒吐息: 使玩家中毒",
                    ]
                    for sk in boss_skills:
                        info_lines.append((f"  • {sk}", COLORS['WHITE']))
            else:
                info_lines.append(("暂无敌人信息", COLORS['GRAY']))

            line_height = int(self.height * 0.028)
            panel_width = int(self.width * 0.32)
            panel_height = line_height * (len(info_lines) + 3) + int(self.height * 0.02)
            panel_x = self.width // 2 - panel_width // 2
            panel_y = self.height // 2 - panel_height // 2

            panel_surface = pygame.Surface((panel_width, panel_height), pygame.SRCALPHA)
            panel_surface.fill((30, 30, 50, 230))
            self.screen.blit(panel_surface, (panel_x, panel_y))
            pygame.draw.rect(self.screen, title_color, (panel_x, panel_y, panel_width, panel_height), 3)
            header_h = int(self.height * 0.04)
            pygame.draw.rect(self.screen, title_color, (panel_x, panel_y, panel_width, header_h))

            title_surf = font.render(title_text, True, COLORS['WHITE'])
            title_rect = title_surf.get_rect(center=(panel_x + panel_width // 2, panel_y + header_h // 2))
            self.screen.blit(title_surf, title_rect)

            y = panel_y + header_h + int(self.height * 0.015)
            for line_text, line_color in info_lines:
                if line_text:
                    line_surf = small_font.render(line_text, True, line_color)
                    self.screen.blit(line_surf, (panel_x + int(self.width * 0.02), y))
                y += line_height

            close_surf = small_font.render("[ESC] 关闭", True, COLORS['GRAY'])
            close_rect = close_surf.get_rect(center=(panel_x + panel_width // 2, panel_y + panel_height - int(self.height * 0.018)))
            self.screen.blit(close_surf, close_rect)