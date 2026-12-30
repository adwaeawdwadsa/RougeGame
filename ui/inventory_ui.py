# inventory_ui.py
import pygame
import os
import math
from settings import *
from utils import get_font, draw_health_bar, wrap_text, get_ui_scale
from resources import resource_manager
from . import get_char_image


def _render_outline_text(font, text, color, outline_color=(0, 0, 0)):
    """渲染带描边的文字，使文字在任何背景上都清晰可见"""
    text_surf = font.render(text, True, color)
    outline_surf = pygame.Surface((text_surf.get_width() + 2, text_surf.get_height() + 2), pygame.SRCALPHA)
    outline = font.render(text, True, outline_color)
    for dx, dy in [(-1, 0), (1, 0), (0, -1), (0, 1), (-1, -1), (1, -1), (-1, 1), (1, 1)]:
        outline_surf.blit(outline, (dx + 1, dy + 1))
    outline_surf.blit(text_surf, (1, 1))
    return outline_surf


def _truncate_text(font, text, max_width):
    """按像素宽度截断文字并追加省略号，避免长文本溢出容器"""
    if not text or max_width <= 0:
        return ''
    if font.size(text)[0] <= max_width:
        return text
    ellipsis = '…'
    out = ''
    for ch in text:
        if font.size(out + ch + ellipsis)[0] > max_width:
            break
        out += ch
    return (out + ellipsis) if out else ellipsis


def _blend_color(color, other, ratio):
    """按比例混合两种颜色，用于悬停/底色等语义化派生色"""
    return tuple(int(color[i] * (1 - ratio) + other[i] * ratio) for i in range(3))


def format_consumable_effect_lines(effect):
    """把消耗品的 effect 字典转成 (文本, 颜色) 行, 供背包详情面板展示。

    与 items.use_item 支持的效果键保持一致, 避免出现"效果未知"的展示;
    buff_duration 是附属键, 不单独成行。
    """
    if not effect:
        return []
    lines = []
    if 'heal' in effect:
        lines.append((f"恢复生命: +{effect['heal']}", COLORS['HP_GREEN']))
    mana = effect.get('restore_mp', effect.get('mana'))
    if mana:
        lines.append((f"恢复魔力: +{mana}", COLORS['MP_BLUE']))
    if 'buff_atk' in effect:
        dur = effect.get('buff_duration', 3)
        lines.append((f"攻击提升: +{effect['buff_atk']}% ({dur}回合)", COLORS['ATK_UP']))
    if 'buff_def' in effect:
        dur = effect.get('buff_duration', 3)
        lines.append((f"防御提升: +{effect['buff_def']}% ({dur}回合)", COLORS['DEF_UP']))
    if 'exp' in effect:
        lines.append((f"获得经验: +{effect['exp']}", COLORS['YELLOW']))
    if 'gold' in effect:
        lo, hi = effect['gold']
        lines.append((f"获得金币: {lo}~{hi}", COLORS['GOLD']))
    return lines


# 属性中文名/百分比键集已上移 items.py 作为唯一权威来源, 此处引入供本模块及
# 其他 UI(from .inventory_ui import ...)继续使用
from items import (
    EQUIP_STAT_DISPLAY_NAMES, PCT_STAT_KEYS,
    format_class_requirement, get_required_classes, can_equip_by_class,
    get_item_display_description, resolve_equipment_slot,
)


def iter_equip_stat_rows(item):
    """汇总装备实例的全部有效属性行。

    词条(affixes)已不再合并进 stats,展示/对比装备时必须把
    stats、element_dmg、affixes 三部分合并,否则词条与元素附魔不可见。
    返回: [(key, value, is_pct, is_affix), ...]
    """
    rows = []
    for k, v in (item.get('stats') or {}).items():
        if isinstance(v, (int, float)):
            rows.append((k, v, k in PCT_STAT_KEYS, False))
    for k, v in (item.get('element_dmg') or {}).items():
        if isinstance(v, (int, float)):
            rows.append((f'{k}_dmg', v, False, False))
    for a in (item.get('affixes') or []):
        atype = a.get('type')
        val = a.get('value', 0)
        if atype == 'element':
            rows.append((f"{a.get('element')}_dmg", val, False, True))
        elif atype in ('stat', 'stat_pct') and a.get('stat'):
            key = a['stat']
            is_pct = (atype == 'stat_pct') or (key in PCT_STAT_KEYS)
            rows.append((key, val, is_pct, True))
    # 神品装备被动提供的属性加成
    for key, val in ((item.get('divine_passive') or {}).get('stats') or {}).items():
        if isinstance(val, (int, float)):
            rows.append((key, val, key in PCT_STAT_KEYS, True))
    return rows


def get_stat_comparison(new_item, current_item):
    """计算两件装备的属性对比，返回差异列表
    
    Args:
        new_item: 新装备物品字典
        current_item: 当前装备物品字典（可以为None）
    
    Returns:
        list of dict: [{'stat': 'attack', 'name': '攻击力', 'new': 10, 'old': 5, 'diff': 5, 'better': True}, ...]
    """
    # 以"基础属性+元素+词条"的有效总和对比,词条独立后仍能反映装备真实差距
    def _summed(item):
        totals = {}
        for key, val, _is_pct, _is_affix in iter_equip_stat_rows(item):
            totals[key] = totals.get(key, 0) + val
        return totals

    new_stats = _summed(new_item) if new_item else {}
    old_stats = _summed(current_item) if current_item else {}

    comparison = []
    all_stats = set(list(new_stats.keys()) + list(old_stats.keys()))

    for stat in all_stats:
        new_val = new_stats.get(stat, 0)
        old_val = old_stats.get(stat, 0)
        diff = new_val - old_val
        if diff != 0 or stat in new_stats:
            comparison.append({
                'stat': stat,
                'name': EQUIP_STAT_DISPLAY_NAMES.get(stat, stat),
                'new': new_val,
                'old': old_val,
                'diff': diff,
                'better': diff > 0,
            })

    stat_order = ['attack', 'defense', 'max_hp', 'max_mp', 'speed',
                  'hp_regen', 'mp_regen', 'crit_rate', 'crit_damage', 'lifesteal',
                  'dodge_rate', 'thorns', 'dmg_reduction', 'gold_bonus', 'exp_bonus',
                  'double_strike_chance', 'execute_threshold', 'shield_per_battle',
                  'cooldown_reduction', 'elem_damage_mult', 'damage_reflect',
                  'fire_dmg', 'ice_dmg', 'lightning_dmg', 'poison_dmg', 'shadow_dmg']
    comparison.sort(key=lambda x: stat_order.index(x['stat']) if x['stat'] in stat_order else 999)

    return comparison


class InventoryUIMixin:
    def draw_shop_screen(self, game_state):
        from items import ITEM_TYPES, ITEM_RARITY, EQUIPMENT_SLOTS, CATEGORY_NAMES, SHOP_CATEGORY_GROUPS
        if not game_state.shop_inventory:
            game_state.refresh_shop()
        self.overlay.set_alpha(220)
        self.overlay.fill((24, 20, 18))
        self.screen.blit(self.overlay, (0, 0))
        title_font = get_font('TITLE')
        font = get_font('MEDIUM')
        small_font = get_font('SMALL')
        title_surf = title_font.render("商店", True, COLORS['GOLD'])
        self.screen.blit(title_surf, title_surf.get_rect(center=(self.width // 2, int(self.height * 0.06))))
        gold_text = font.render(f"金币: {game_state.player.gold}", True, COLORS['GOLD'])
        self.screen.blit(gold_text, (int(self.width * 0.02), int(self.height * 0.05)))

        current_tab = getattr(game_state, 'shop_tab', 'normal')
        tab_y = int(self.height * 0.095)
        tab_w = int(self.width * 0.10)
        tab_h = int(self.height * 0.035)
        tab_x = int(self.width * 0.30)
        tab_labels = [('普通商店', 'normal'), ('拍卖行', 'auction'), ('黑市', 'blackmarket')]
        for label, tkey in tab_labels:
            trect = pygame.Rect(tab_x, tab_y, tab_w, tab_h)
            is_active = (current_tab == tkey)
            bg = COLORS['GOLD'] if is_active else (30, 25, 22)
            tc = COLORS['WHITE'] if is_active else (100, 90, 80)
            border_c = (200, 170, 90) if is_active else (80, 70, 55)
            pygame.draw.rect(self.screen, bg, trect)
            pygame.draw.rect(self.screen, border_c, trect, 1)
            ls = small_font.render(label, True, tc)
            self.screen.blit(ls, ls.get_rect(center=trect.center))
            self.buttons.append({'action': f'shop_tab_{tkey}', 'rect': trect})
            tab_x += tab_w + int(self.width * 0.01)

        if current_tab == 'auction':
            self._draw_auction_tab(game_state, font, small_font)
            return

        if current_tab == 'blackmarket':
            self._draw_blackmarket_tab(game_state, font, small_font)
            return

        filter_y = int(self.height * 0.145)
        filter_x = int(self.width * 0.04)
        filter_btn_w = int(self.width * 0.07)
        filter_btn_h = int(self.height * 0.035)
        filter_gap = int(filter_btn_w * 0.15)
        for fkey, fdata in SHOP_CATEGORY_GROUPS.items():
            frect = pygame.Rect(filter_x, filter_y, filter_btn_w, filter_btn_h)
            is_active = (game_state.shop_category_filter == fkey)
            bg_color = COLORS['GOLD'] if is_active else (60, 50, 40)
            txt_color = COLORS['WHITE'] if is_active else COLORS['LIGHT_GRAY']
            pygame.draw.rect(self.screen, bg_color, frect)
            pygame.draw.rect(self.screen, (180, 150, 80), frect, 1)
            label_surf = small_font.render(fdata['label'], True, txt_color)
            self.screen.blit(label_surf, label_surf.get_rect(center=frect.center))
            self.buttons.append({'action': f'shop_filter_{fkey}', 'rect': frect})
            filter_x += filter_btn_w + filter_gap

        cols = 8
        rows = 3
        total_slots = cols * rows
        total_items = len(game_state.shop_inventory)
        total_pages = max(1, (total_items + total_slots - 1) // total_slots)
        game_state.shop_page = max(0, min(total_pages - 1, game_state.shop_page))
        start_idx = game_state.shop_page * total_slots
        page_items = game_state.shop_inventory[start_idx:start_idx + total_slots]
        detail_width = int(self.width * 0.32)
        grid_left = int(self.width * 0.04)
        grid_top = int(self.height * 0.20)
        max_grid_width = self.width - detail_width - int(self.width * 0.10)
        grid_height = int(self.height * 0.45)
        slot_size = min(max_grid_width // cols, grid_height // rows)
        slot_size = max(slot_size, 36)
        icon_size = int(slot_size * 0.70)
        for slot_idx in range(total_slots):
            col = slot_idx % cols
            row = slot_idx // cols
            slot_x = grid_left + col * slot_size
            slot_y = grid_top + row * slot_size
            slot_rect = pygame.Rect(slot_x, slot_y, slot_size, slot_size)
            pygame.draw.rect(self.screen, (55, 45, 35), slot_rect)
            pygame.draw.rect(self.screen, (180, 150, 80), slot_rect, 2)
            if slot_idx < len(page_items):
                global_idx = start_idx + slot_idx
                self.buttons.append({'action': f'shop_select_{global_idx}', 'rect': slot_rect})
                item = page_items[slot_idx]
                rarity_data = ITEM_RARITY.get(item.get('rarity', 'common'), ITEM_RARITY['common'])
                if game_state.selected_shop_index == global_idx:
                    pygame.draw.rect(self.screen, rarity_data['color'], slot_rect, 3)
                icon_image = resource_manager.get_item_image(item.get('icon'), icon_size, icon_size) if item.get('icon_type') == 'image' else None
                if icon_image:
                    self.screen.blit(icon_image, icon_image.get_rect(center=slot_rect.center))
                price_surf = small_font.render(str(item.get('buy_price', 0)), True, COLORS['GOLD'])
                self.screen.blit(price_surf, (slot_x + 3, slot_y + slot_size - price_surf.get_height() - 4))
        detail_x = grid_left + cols * slot_size + int(self.width * 0.04)
        detail_y = grid_top
        detail_height = int(self.height * 0.55)
        pygame.draw.rect(self.screen, (48, 42, 34), (detail_x, detail_y, detail_width, detail_height))
        pygame.draw.rect(self.screen, (180, 150, 80), (detail_x, detail_y, detail_width, detail_height), 2)
        if 0 <= game_state.selected_shop_index < total_items:
            item = game_state.shop_inventory[game_state.selected_shop_index]
            rarity_data = ITEM_RARITY.get(item.get('rarity', 'common'), ITEM_RARITY['common'])
            padding = int(self.width * 0.015)
            current_y = detail_y + padding
            name_surf = font.render(item.get('name', 'item'), True, rarity_data['color'])
            self.screen.blit(name_surf, (detail_x + padding, current_y))
            current_y += int(self.height * 0.04)

            cat = item.get('category', '')
            cat_name = CATEGORY_NAMES.get(cat, '')
            type_name = ITEM_TYPES.get(item.get('type'), item.get('type'))
            type_line = f"类型: {type_name}"
            if cat_name:
                type_line += f"  |  {cat_name}"
            lines = [
                type_line,
                f"稀有度: {rarity_data['name']}",
                f"价格: {item.get('buy_price', 0)}",
            ]
            if item.get('type') == 'equipment':
                slot_name = resolve_equipment_slot(item) or ''
                if item.get('is_legendary_tome'):
                    slot_display = '传说法典'
                elif item.get('is_tome'):
                    slot_display = '法典'
                else:
                    slot_display = EQUIPMENT_SLOTS.get(slot_name, slot_name)
                lines.append(f"槽位: {slot_display}")
                class_req_text = format_class_requirement(item)
                if class_req_text:
                    lines.append(f"职业限制: {class_req_text}")
                from items import get_dismantle_essence
                dismantle_essence = get_dismantle_essence(item)
                if dismantle_essence > 0:
                    lines.append(f"分解可得: 神铸精粹 x{dismantle_essence}")

            weapon_sub = item.get('weapon_subtype_name')
            if weapon_sub:
                lines.append(f"武器类型: {weapon_sub}")
            acc_sub = item.get('accessory_subtype_name')
            if acc_sub:
                lines.append(f"饰品类型: {acc_sub}")

            for line in lines:
                surf = small_font.render(line, True, COLORS['WHITE'])
                self.screen.blit(surf, (detail_x + padding, current_y))
                current_y += int(self.height * 0.028)

            if item.get('stats'):
                stat_entries = []
                for k, v, is_pct, is_affix in iter_equip_stat_rows(item):
                    name = EQUIP_STAT_DISPLAY_NAMES.get(k, k)
                    suffix = '%' if is_pct else ''
                    row_color = COLORS['YELLOW'] if is_affix else COLORS['HP_GREEN']
                    stat_entries.append((f"{name}: +{v}{suffix}", row_color))

                avail_h = detail_y + detail_height - current_y - int(self.height * 0.08)
                line_h = int(self.height * 0.028)
                max_lines = avail_h // line_h if avail_h > 0 else 3

                col_gap = int(detail_width * 0.03)
                col_width = (detail_width - padding * 2 - col_gap) // 2
                right_col_x = detail_x + padding + col_width + col_gap

                col1_stats = []
                col2_stats = []
                for idx, (text, color) in enumerate(stat_entries):
                    if idx < max_lines:
                        col1_stats.append((text, color))
                    else:
                        col2_stats.append((text, color))

                for text, color in col1_stats:
                    if current_y + line_h > detail_y + detail_height - int(self.height * 0.08):
                        break
                    surf = small_font.render(text, True, color)
                    self.screen.blit(surf, (detail_x + padding, current_y))
                    current_y += line_h

                if col2_stats:
                    right_col_y = current_y - len(col1_stats) * line_h
                    if right_col_y < detail_y + padding:
                        right_col_y = detail_y + padding
                    for text, color in col2_stats:
                        wrapped = wrap_text(text, small_font, col_width)
                        for wi, wline in enumerate(wrapped):
                            wline_h = line_h if wi == 0 else int(self.height * 0.020)
                            if right_col_y + wline_h > detail_y + detail_height - int(self.height * 0.08):
                                break
                            surf = small_font.render(wline, True, color)
                            self.screen.blit(surf, (right_col_x, right_col_y))
                            right_col_y += wline_h
                    current_y = max(current_y, right_col_y)
            buy_y = detail_y + detail_height - int(self.height * 0.08)
            desc_lines = wrap_text(get_item_display_description(item), small_font, detail_width - padding * 2)
            desc_step = int(self.height * 0.024)
            # 描述只绘制在购买按钮上方, 避免长描述压到按钮上; 超出部分以省略号收尾
            desc_avail = buy_y - int(self.height * 0.006) - current_y
            max_desc = min(5, max(0, int(desc_avail / desc_step))) if desc_step > 0 else 0
            truncated = len(desc_lines) > max_desc
            for i, line in enumerate(desc_lines[:max_desc]):
                if i == max_desc - 1 and truncated and line:
                    line = line[:-1] + '…'
                surf = small_font.render(line, True, COLORS['LIGHT_GRAY'])
                self.screen.blit(surf, (detail_x + padding, current_y))
                current_y += desc_step
            buy_rect = pygame.Rect(detail_x + padding, buy_y, int(detail_width * 0.42), int(self.height * 0.05))
            self.buttons.append({'action': 'shop_buy', 'rect': buy_rect})
            pygame.draw.rect(self.screen, COLORS['GOLD'], buy_rect)
            pygame.draw.rect(self.screen, COLORS['WHITE'], buy_rect, 1)
            buy_surf = font.render("购买", True, COLORS['WHITE'])
            self.screen.blit(buy_surf, buy_surf.get_rect(center=buy_rect.center))
        page_surf = small_font.render(f"第 {game_state.shop_page + 1}/{total_pages} 页", True, COLORS['WHITE'])
        self.screen.blit(page_surf, page_surf.get_rect(center=(grid_left + cols * slot_size // 2, grid_top + rows * slot_size + 28)))
        hint_surf = small_font.render("[方向键] 选择  [Enter/1] 购买  [R] 刷新(500金)  [Tab] 切换  [ESC] 返回", True, COLORS['WHITE'])
        self.screen.blit(hint_surf, hint_surf.get_rect(center=(self.width // 2, self.height - int(self.height * 0.05))))

    def _draw_auction_tab(self, game_state, font, small_font):
        """渲染拍卖行界面"""
        from auction import get_price_trend_text
        scale = get_ui_scale()
        title_font = get_font('TITLE')
        title_surf = title_font.render("拍卖行", True, (255, 180, 50))
        self.screen.blit(title_surf, title_surf.get_rect(center=(self.width // 2, int(self.height * 0.16))))

        items = game_state.auction_items
        if not items:
            hint = font.render("暂无拍卖物品，刷新商店后再来", True, COLORS['GRAY'])
            self.screen.blit(hint, hint.get_rect(center=(self.width // 2, int(self.height * 0.4))))
        else:
            list_y = int(self.height * 0.22)
            # 行高随字体缩放, 避免名称与词条两行重叠
            row_h = max(int(self.height * 0.08), font.get_height() + small_font.get_height() + 8)
            from items import ITEM_RARITY
            for i, entry in enumerate(items):
                item = entry['item']
                is_sel = (i == game_state.selected_auction_index)
                y = list_y + i * row_h

                row_rect = pygame.Rect(int(self.width * 0.08), y, int(self.width * 0.84), row_h - 4)
                self.buttons.append({'action': f'auction_select_{i}', 'rect': row_rect})
                bg = (60, 50, 30) if is_sel else (30, 30, 40)
                pygame.draw.rect(self.screen, bg, row_rect)
                if is_sel:
                    pygame.draw.rect(self.screen, (255, 180, 50), row_rect, 2)

                rc = ITEM_RARITY.get(item.get('rarity', 'common'), ITEM_RARITY['common'])['color']
                from items import item_text_label
                name_s = font.render(item_text_label(item, '?'), True, rc)
                self.screen.blit(name_s, (int(self.width * 0.10), y + int(4 * scale)))

                trend = entry.get('price_trend', 'stable')
                trend_s = small_font.render(get_price_trend_text(trend), True,
                    (100,255,100) if trend == 'down' else (255,100,100) if trend == 'up' else COLORS['GRAY'])
                self.screen.blit(trend_s, (int(self.width * 0.53), y + int(4 * scale)))

                # 限时: 剩余战斗次数, 到期自动下架
                remain = int(entry.get('time_limit', 0) or 0)
                remain_color = COLORS['ERROR_RED'] if remain <= 1 else COLORS['LIGHT_GRAY']
                remain_s = small_font.render(f"剩余{remain}战", True, remain_color)
                self.screen.blit(remain_s, (int(self.width * 0.63), y + int(4 * scale)))

                price_s = font.render(f"{entry['auction_price']} G", True, COLORS['GOLD'])
                self.screen.blit(price_s, (int(self.width * 0.76), y + int(4 * scale)))

                affixes = item.get('affixes', [])
                if affixes:
                    from affixes import format_affixes
                    af_s = small_font.render(format_affixes(affixes), True, (180, 180, 220))
                    self.screen.blit(af_s, (int(self.width * 0.10),
                                            y + row_h - small_font.get_height() - 6))

        if items:
            buy_rect = pygame.Rect(int(self.width * 0.42), self.height - int(self.height * 0.115), int(self.width * 0.16), int(self.height * 0.05))
            self.buttons.append({'action': 'auction_buy', 'rect': buy_rect})
            pygame.draw.rect(self.screen, (180, 130, 30), buy_rect)
            pygame.draw.rect(self.screen, (255, 180, 50), buy_rect, 2)
            buy_surf = font.render("竞拍", True, COLORS['WHITE'])
            self.screen.blit(buy_surf, buy_surf.get_rect(center=buy_rect.center))
            sel_idx = game_state.selected_auction_index
            if 0 <= sel_idx < len(items):
                sellback = int(items[sel_idx].get('sellback_price', 0) or 0)
                if sellback > 0:
                    sb_surf = small_font.render(f"回收价: {sellback} G", True, COLORS['LIGHT_GRAY'])
                    self.screen.blit(sb_surf, sb_surf.get_rect(midleft=(buy_rect.right + 12, buy_rect.centery)))

        hint = small_font.render("[上下/鼠标] 选择  [Enter/点击竞拍] 购买  [Tab] 切换  [ESC] 返回", True, COLORS['WHITE'])
        self.screen.blit(hint, hint.get_rect(center=(self.width // 2, self.height - int(self.height * 0.05))))

    def _draw_blackmarket_tab(self, game_state, font, small_font):
        """渲染黑市商人界面"""
        from auction import get_black_market_items
        scale = get_ui_scale()
        title_font = get_font('TITLE')
        title_surf = title_font.render("黑市商人", True, COLORS['RED'])
        self.screen.blit(title_surf, title_surf.get_rect(center=(self.width // 2, int(self.height * 0.16))))

        warn = small_font.render("⚠ 与黑暗交易需付出HP或MP代价 ⚠", True, COLORS['ERROR_RED'])
        self.screen.blit(warn, warn.get_rect(center=(self.width // 2, int(self.height * 0.21))))

        bm_items = get_black_market_items()
        list_y = int(self.height * 0.27)
        # 行高随字体缩放, 保证名称与描述两行文字不重叠
        row_h = max(int(self.height * 0.10), font.get_height() + small_font.get_height() + 10)
        for i, bmi in enumerate(bm_items):
            is_sel = (i == game_state.selected_bm_index)
            y = list_y + i * row_h

            row_rect = pygame.Rect(int(self.width * 0.08), y, int(self.width * 0.84), row_h - 4)
            self.buttons.append({'action': f'bm_select_{i}', 'rect': row_rect})
            bg = (50, 20, 20) if is_sel else (30, 25, 30)
            pygame.draw.rect(self.screen, bg, row_rect)
            if is_sel:
                pygame.draw.rect(self.screen, (255, 80, 80), row_rect, 2)

            name_y = y + int(4 * scale)
            name_s = font.render(bmi['name'], True, (255, 120, 120))
            self.screen.blit(name_s, (int(self.width * 0.10), name_y))

            desc_y = name_y + font.get_height() + int(2 * scale)
            desc_s = small_font.render(bmi['desc'], True, COLORS['LIGHT_GRAY'])
            self.screen.blit(desc_s, (int(self.width * 0.10), desc_y))

            cost_text = f"代价: {bmi['cost_value']}%{'HP' if bmi['cost_type'] == 'hp_pct' else 'MP'}"
            cost_s = small_font.render(cost_text, True, (255, 180, 100))
            self.screen.blit(cost_s, cost_s.get_rect(midleft=(int(self.width * 0.72), y + row_h // 2)))

        hp_s = font.render(f"HP: {game_state.player.hp}/{game_state.player.max_hp}", True, COLORS['HP_GREEN'])
        self.screen.blit(hp_s, (int(self.width * 0.08), self.height - int(self.height * 0.10)))
        mp_s = font.render(f"MP: {game_state.player.mp}/{game_state.player.max_mp}", True, COLORS['MP_BLUE'])
        self.screen.blit(mp_s, (int(self.width * 0.25), self.height - int(self.height * 0.10)))

        trade_rect = pygame.Rect(int(self.width * 0.72), self.height - int(self.height * 0.115), int(self.width * 0.16), int(self.height * 0.05))
        self.buttons.append({'action': 'bm_trade', 'rect': trade_rect})
        pygame.draw.rect(self.screen, (120, 30, 30), trade_rect)
        pygame.draw.rect(self.screen, (255, 80, 80), trade_rect, 2)
        trade_surf = font.render("交易", True, COLORS['WHITE'])
        self.screen.blit(trade_surf, trade_surf.get_rect(center=trade_rect.center))

        hint = small_font.render("[上下/鼠标] 选择  [Enter/点击交易] 确认  [Tab] 切换  [ESC] 返回", True, COLORS['WHITE'])
        self.screen.blit(hint, hint.get_rect(center=(self.width // 2, self.height - int(self.height * 0.03))))

    def _draw_set_bonus_overview(self, game_state, panel_x, panel_y, panel_w, panel_h):
        """套装总览：当前各套装穿戴件数、已激活档位与下一挡进度。

        优先绘制在装备面板外侧(右/左留白),分辨率不足时退回面板内右上。
        """
        from set_effects import (EQUIPMENT_SETS, get_set_piece_counts,
                                 describe_set_bonus, get_next_threshold)

        # 卸下确认弹窗打开时让位给弹窗, 避免右侧区域重叠
        if getattr(game_state, 'equip_confirm_dialog', None):
            return

        font = get_font('SMALL')
        title_font = get_font('MEDIUM')
        scale = get_ui_scale()
        inner_pad = int(10 * scale)
        border_gap = int(23 * scale)  # 面板外框 + 间距

        # 选择放置位置: 面板外右侧 -> 面板外左侧 -> 面板内右上
        right_room = self.width - (panel_x + panel_w + border_gap) - int(10 * scale)
        left_room = (panel_x - border_gap) - int(10 * scale)
        if right_room >= int(190 * scale):
            box_w = min(int(240 * scale), right_room)
            box_x = panel_x + panel_w + border_gap
            inside = False
        elif left_room >= int(190 * scale):
            box_w = min(int(240 * scale), left_room)
            box_x = panel_x - border_gap - box_w
            inside = False
        else:
            box_w = min(int(212 * scale), panel_w - int(36 * scale))
            box_x = panel_x + panel_w - box_w - int(18 * scale)
            inside = True
        box_y = panel_y
        box_h_limit = self.height - box_y - int(12 * scale)

        counts = get_set_piece_counts(game_state.player)
        worn = sorted(((sid, n) for sid, n in counts.items() if n > 0),
                      key=lambda kv: (-kv[1], kv[0]))

        # 每行: (文本, 颜色, 行后额外间距)
        lines = []
        for sid, count in worn:
            sd = EQUIPMENT_SETS[sid]
            lines.append((f"◆ {sd['name']}套装 {count}/{len(sd['slots'])}件",
                          sd.get('color', COLORS['GOLD']), 1))
            for threshold in sorted(sd['bonuses']):
                active = count >= threshold
                color = COLORS['GREEN'] if active else COLORS['GRAY']
                text = f"{'√' if active else '×'} {threshold}件 {describe_set_bonus(sd['bonuses'][threshold])}"
                wrapped = wrap_text(text, font, box_w - inner_pad * 2)
                for j, wl in enumerate(wrapped):
                    lines.append((wl, color, 0))
                lines[-1] = (wrapped[-1], color, 1)
            nxt = get_next_threshold(sid, count)
            if nxt is not None:
                lines.append((f"再穿 {nxt - count} 件激活{nxt}件效果", COLORS['LIGHT_GRAY'], 3))
        if not lines:
            lines.append(("穿戴同系列装备", COLORS['GRAY'], 0))
            lines.append(("可激活套装加成", COLORS['GRAY'], 0))

        line_h = font.get_height() + int(3 * scale)
        title_h = title_font.get_height() + int(8 * scale)
        content_h = sum(line_h + gap for _, _, gap in lines)
        box_h = min(title_h + content_h + 10, box_h_limit)

        bg = pygame.Surface((box_w, box_h), pygame.SRCALPHA)
        bg.fill((16, 16, 26, 245))
        self.screen.blit(bg, (box_x, box_y))
        pygame.draw.rect(self.screen, COLORS['GOLD'], (box_x, box_y, box_w, box_h), 2, border_radius=6)
        self.screen.blit(title_font.render("套装加成", True, COLORS['GOLD']),
                         (box_x + inner_pad, box_y + 5))

        y = box_y + title_h
        max_y = box_y + box_h - line_h
        truncated = False
        for i, (text, color, gap) in enumerate(lines):
            if y > max_y:
                truncated = i > 0
                break
            self.screen.blit(font.render(text, True, color), (box_x + inner_pad, y))
            y += line_h + gap
        if truncated:
            self.screen.blit(font.render("…", True, COLORS['LIGHT_GRAY']),
                             (box_x + inner_pad, max_y))

    def draw_equipment_screen(self, game_state):
        # 卸下确认框打开时套装总览会隐藏, 先用不透明底色清屏, 避免上一帧的套装总览残留成"幽灵"
        if getattr(game_state, 'equip_confirm_dialog', None):
            self.screen.fill((18, 16, 28))
        self.overlay.set_alpha(200)
        self.overlay.fill(COLORS['OVERLAY'])
        self.screen.blit(self.overlay, (0, 0))

        bg_image = self.equip_bg
        slot_bg = self.equip_slot_bg

        base_w, base_h = 650, 550
        if bg_image:
            base_w, base_h = bg_image.get_size()
            base_w, base_h = int(base_w * 1.8), int(base_h * 1.8)

        # 界面整体随字体缩放, 同时保证面板+底部按钮/边框不超出窗口
        scale = get_ui_scale()
        k = min(scale, (self.height - 40) / max(1, base_h + 90), (self.width - 40) / max(1, base_w + 60))
        k = max(0.6, k)
        panel_width = int(base_w * k)
        panel_height = int(base_h * k)

        # 卸下确认框打开时, 面板+对话框作为整体水平居中, 避免互相遮挡/超出屏幕
        # 槽位为空时自动关闭确认框, 避免出现空白对话框
        dialog_slot = getattr(game_state, 'equip_confirm_dialog', None)
        if dialog_slot and not game_state.player.equipped_items.get(dialog_slot):
            game_state.equip_confirm_dialog = None
        dialog_open = bool(getattr(game_state, 'equip_confirm_dialog', None))
        dialog_gap = int(20 * k)
        # 详情面板适当加宽，并保证与装备面板一起完整落在窗口内
        dialog_width = int(460 * k)
        max_dialog_w = max(int(280 * k), self.width - panel_width - dialog_gap - int(40 * k))
        dialog_width = min(dialog_width, max_dialog_w)
        if dialog_open:
            group_w = panel_width + dialog_gap + dialog_width
            panel_x = max(int(16 * k), (self.width - group_w) // 2)
        else:
            group_w = panel_width
            panel_x = self.width // 2 - panel_width // 2
        panel_y = self.height // 2 - panel_height // 2

        if bg_image:
            bg_scaled = pygame.transform.scale(bg_image, (panel_width, panel_height))
            self.screen.blit(bg_scaled, (panel_x, panel_y))
        else:
            pygame.draw.rect(self.screen, COLORS['PANEL_LIGHT'], (panel_x, panel_y, panel_width, panel_height))

        border_image = self.equip_border
        if border_image:
            border_padding = int(15 * k)
            border_tile_size = border_image.get_width()
            border_height = border_image.get_height()

            top_border_x = panel_x - border_padding
            top_border_y = panel_y - border_padding
            top_border_width = panel_width + border_padding * 2

            bottom_border_x = panel_x - border_padding
            bottom_border_y = panel_y + panel_height

            left_border_x = panel_x - border_padding
            left_border_y = panel_y
            left_border_height = panel_height

            right_border_x = panel_x + panel_width
            right_border_y = panel_y

            border_image_rotated = pygame.transform.rotate(border_image, 90)
            rotated_width = border_image_rotated.get_width()
            rotated_height = border_image_rotated.get_height()

            for x in range(top_border_x, top_border_x + top_border_width, rotated_width):
                draw_width = min(rotated_width, top_border_x + top_border_width - x)
                self.screen.blit(pygame.transform.scale(border_image_rotated, (draw_width, rotated_height)), (x, top_border_y))

            for x in range(bottom_border_x, bottom_border_x + top_border_width, rotated_width):
                draw_width = min(rotated_width, bottom_border_x + top_border_width - x)
                self.screen.blit(pygame.transform.scale(border_image_rotated, (draw_width, rotated_height)), (x, bottom_border_y))

            for y in range(left_border_y, left_border_y + left_border_height, border_height):
                draw_height = min(border_height, left_border_y + left_border_height - y)
                self.screen.blit(pygame.transform.scale(border_image, (border_tile_size, draw_height)), (left_border_x, y))

            for y in range(right_border_y, right_border_y + left_border_height, border_height):
                draw_height = min(border_height, right_border_y + left_border_height - y)
                self.screen.blit(pygame.transform.scale(border_image, (border_tile_size, draw_height)), (right_border_x, y))

        slot_size = int(min(58 * k, panel_width * 0.22))
        icon_size = int(slot_size * 0.8)

        left_col_x = panel_x + int(18 * k)
        slot_gap = int(18 * k)
        slot_start_y = panel_y + int(16 * k)

        # 角色立绘放在左侧槽位列与面板右边框之间, 避免遮挡槽位与标签
        player_area_left = left_col_x + slot_size + int(10 * k)
        player_area_right = panel_x + panel_width - int(10 * k)
        player_area_w = max(int(80 * k), player_area_right - player_area_left)
        player_image_size = int(min(210 * k, player_area_w))
        player_x = player_area_left + (player_area_w - player_image_size) // 2
        player_y = panel_y + int(96 * k)

        char_image = get_char_image(game_state.player)
        if char_image:
            char_box = pygame.Rect(player_area_left, panel_y + int(76 * k),
                                   player_area_w, int(panel_height * 0.56))
            self.blit_contained(char_image, char_box, smooth=True)

        equipment_slots = [
            {'slot': 'helmet', 'name': '头盔', 'x': left_col_x, 'y': slot_start_y},
            {'slot': 'armor', 'name': '护甲', 'x': left_col_x, 'y': slot_start_y + slot_size + slot_gap},
            {'slot': 'legs', 'name': '护腿', 'x': left_col_x, 'y': slot_start_y + (slot_size + slot_gap) * 2},
            {'slot': 'boots', 'name': '鞋子', 'x': left_col_x, 'y': slot_start_y + (slot_size + slot_gap) * 3},
        ]

        bottom_row_y = panel_y + panel_height - slot_size - int(28 * k)

        # 底部三个槽位左右对称分布
        equipment_slots.extend([
            {'slot': 'weapon', 'name': '武器', 'x': panel_x + int(56 * k), 'y': bottom_row_y},
            {'slot': 'necklace', 'name': '项链', 'x': panel_x + panel_width // 2 - slot_size // 2, 'y': bottom_row_y},
            {'slot': 'ring', 'name': '戒指', 'x': panel_x + panel_width - int(56 * k) - slot_size, 'y': bottom_row_y},
        ])

        for equip in equipment_slots:
            slot_x = equip['x']
            slot_y = equip['y']
            slot_rect = pygame.Rect(slot_x, slot_y, slot_size, slot_size)

            if slot_bg:
                slot_scaled = pygame.transform.scale(slot_bg, (slot_size, slot_size))
                self.screen.blit(slot_scaled, (slot_x, slot_y))
            else:
                pygame.draw.rect(self.screen, COLORS['SLOT_BG_ALT'], slot_rect)
                pygame.draw.rect(self.screen, COLORS['DARK_GRAY'], slot_rect, 2)

            item = game_state.player.equipped_items.get(equip['slot'])
            if item:
                if item.get('icon_type') == 'image':
                    icon_image = resource_manager.get_item_image(item.get('icon'), icon_size, icon_size)
                    if icon_image:
                        self.screen.blit(icon_image, icon_image.get_rect(center=slot_rect.center))
                else:
                    icon_font = get_font('MEDIUM')
                    icon_surf = icon_font.render(item.get('icon', '?'), True, COLORS['WHITE'])
                    icon_x = slot_x + (slot_size - icon_surf.get_width()) // 2
                    icon_y = slot_y + (slot_size - icon_surf.get_height()) // 2
                    self.screen.blit(icon_surf, (icon_x, icon_y))

                self.buttons.append({
                    'action': f'equip_unequip_{equip["slot"]}',
                    'rect': slot_rect,
                })

            name_font = get_font('SMALL')
            name_surf = name_font.render(equip['name'], True, COLORS['WHITE'])
            name_x = slot_x + (slot_size - name_surf.get_width()) // 2
            name_y = slot_y + slot_size + int(3 * k)
            self.screen.blit(name_surf, (name_x, name_y))

        # ===== 套装加成总览(面板右侧) =====
        self._draw_set_bonus_overview(game_state, panel_x, panel_y, panel_width, panel_height)

        # ===== 顶部配装工具栏(预设保存/读取 + 一键最优) =====
        tool_font = get_font('SMALL')
        tool_btn_h = max(int(28 * k), tool_font.get_height() + int(10 * k))
        tool_pad_x = int(10 * k)
        tool_gap = int(6 * k)
        tool_defs = [
            ("存预设1", 'equip_preset_save_0', (38, 68, 52), (96, 178, 126)),
            ("读预设1", 'equip_preset_load_0', (40, 56, 92), (112, 148, 224)),
            ("存预设2", 'equip_preset_save_1', (38, 68, 52), (96, 178, 126)),
            ("读预设2", 'equip_preset_load_1', (40, 56, 92), (112, 148, 224)),
            ("一键最优装备", 'equip_auto_best', (86, 64, 28), (222, 174, 92)),
        ]
        tool_btn_ws = [tool_font.size(label)[0] + int(22 * k) for label, _, _, _ in tool_defs]
        total_tool_w = sum(tool_btn_ws) + tool_gap * (len(tool_defs) - 1) + tool_pad_x * 2
        max_tool_w = self.width - int(24 * k)
        if total_tool_w > max_tool_w:
            overflow = total_tool_w - max_tool_w
            shrink = overflow // len(tool_btn_ws) + 1
            tool_btn_ws = [max(int(44 * k), w - shrink) for w in tool_btn_ws]
            total_tool_w = sum(tool_btn_ws) + tool_gap * (len(tool_defs) - 1) + tool_pad_x * 2
        tool_h = tool_btn_h + int(12 * k)
        content_center_x = panel_x + group_w // 2
        tool_x = max(int(12 * k), min(self.width - total_tool_w - int(12 * k),
                                     content_center_x - total_tool_w // 2))
        tool_y = max(int(8 * k), panel_y - tool_h - int(10 * k))
        tool_bg = pygame.Surface((total_tool_w, tool_h), pygame.SRCALPHA)
        pygame.draw.rect(tool_bg, (18, 20, 32, 232), tool_bg.get_rect(), border_radius=10)
        self.screen.blit(tool_bg, (tool_x, tool_y))
        pygame.draw.rect(self.screen, (72, 78, 108),
                         (tool_x, tool_y, total_tool_w, tool_h), 1, border_radius=10)
        mouse_pos = pygame.mouse.get_pos()
        tool_cx = tool_x + tool_pad_x
        tool_btn_y = tool_y + (tool_h - tool_btn_h) // 2
        for (label, action_name, bg_color, border_color), bw in zip(tool_defs, tool_btn_ws):
            btn_rect = pygame.Rect(tool_cx, tool_btn_y, bw, tool_btn_h)
            hovered = btn_rect.collidepoint(mouse_pos)
            fill = _blend_color(bg_color, (255, 255, 255), 0.10) if hovered else bg_color
            pygame.draw.rect(self.screen, fill, btn_rect, border_radius=6)
            pygame.draw.rect(self.screen, border_color, btn_rect, 2 if hovered else 1, border_radius=6)
            btn_label = _truncate_text(tool_font, label, bw - int(8 * k))
            btn_surf = tool_font.render(btn_label, True, COLORS['WHITE'])
            self.screen.blit(btn_surf, btn_surf.get_rect(center=btn_rect.center))
            self.buttons.append({'action': action_name, 'rect': btn_rect})
            tool_cx += bw + tool_gap

        # ===== 操作提示(面板下方, 居中胶囊样式) =====
        equip_notice = getattr(game_state, 'equip_notice_text', '')
        if equip_notice:
            notice_color = getattr(game_state, 'equip_notice_color', COLORS['LIGHT_GRAY'])
            notice_font = get_font('SMALL')
            notice_max_w = max(int(120 * k), panel_width - int(20 * k))
            notice_lines = wrap_text(equip_notice, notice_font, notice_max_w)[-2:]
            notice_line_h = notice_font.get_height() + int(2 * k)
            notice_h = len(notice_lines) * notice_line_h + int(8 * k)
            notice_y = panel_y + panel_height + int(10 * k)
            if notice_y + notice_h > self.height - int(6 * k):
                notice_y = max(int(6 * k), self.height - notice_h - int(6 * k))
            rendered_notice = [notice_font.render(line, True, notice_color) for line in notice_lines]
            box_w = max(s.get_width() for s in rendered_notice) + int(20 * k)
            box_x = panel_x + panel_width // 2 - box_w // 2
            box_x = max(int(8 * k), min(self.width - box_w - int(8 * k), box_x))
            notice_bg = pygame.Surface((box_w, notice_h), pygame.SRCALPHA)
            pygame.draw.rect(notice_bg, (18, 20, 32, 220), notice_bg.get_rect(), border_radius=8)
            self.screen.blit(notice_bg, (box_x, notice_y))
            pygame.draw.rect(self.screen, (72, 78, 108),
                             (box_x, notice_y, box_w, notice_h), 1, border_radius=8)
            for i, line_surf in enumerate(rendered_notice):
                self.screen.blit(line_surf, (box_x + (box_w - line_surf.get_width()) // 2,
                                             notice_y + int(4 * k) + i * notice_line_h))

        if game_state.equip_confirm_dialog:
            from items import ITEM_RARITY, ELEMENT_DISPLAY_NAMES
            from items import SLOT_DISPLAY_NAMES as slot_name_map
            from affixes import get_item_reforge_cost
            from set_effects import EQUIPMENT_SETS, get_active_set_bonuses, describe_set_bonus

            dialog_slot = game_state.equip_confirm_dialog
            item = game_state.player.equipped_items.get(dialog_slot)
            # 详情内容较多时允许卡片比装备面板略高(上限不超出窗口), 避免词条/套装被截断
            dialog_height = min(
                self.height - panel_y - int(10 * k),
                max(panel_height, int(panel_height * 1.35)),
            )
            dialog_x = panel_x + panel_width + dialog_gap
            dialog_y = panel_y
            if dialog_x + dialog_width > self.width - int(10 * k):
                dialog_x = max(int(10 * k), self.width - dialog_width - int(10 * k))
            if dialog_y + dialog_height > self.height - int(10 * k):
                dialog_y = max(int(10 * k), self.height - dialog_height - int(10 * k))

            slot_display_name = slot_name_map.get(dialog_slot, dialog_slot)
            if item and item.get('is_legendary_tome'):
                slot_display_name = '传说法典'
            elif item and item.get('is_tome'):
                slot_display_name = '法典'

            body_font = get_font('SMALL')
            name_font = get_font('LARGE')
            equip_name = '未知装备'
            rarity_name = ''
            accent_color = COLORS['GOLD']
            reforge_cost = 0
            if item:
                rarity_key = item.get('rarity', 'common')
                rarity_info = ITEM_RARITY.get(rarity_key, ITEM_RARITY['common'])
                accent_color = rarity_info['color']
                equip_name = item.get('name', '未知装备')
                rarity_name = rarity_info['name']
                reforge_cost = get_item_reforge_cost(item, getattr(game_state, 'dungeon_floor', 1))

            # 卡片: 深色半透明面板 + 稀有度描边
            card = pygame.Surface((dialog_width, dialog_height), pygame.SRCALPHA)
            pygame.draw.rect(card, (22, 24, 36, 248), card.get_rect(), border_radius=12)
            self.screen.blit(card, (dialog_x, dialog_y))
            pygame.draw.rect(self.screen, accent_color,
                             (dialog_x, dialog_y, dialog_width, dialog_height), 2, border_radius=12)

            pad_x = int(18 * k)
            text_left = dialog_x + pad_x
            inner_w = dialog_width - pad_x * 2
            center_x = dialog_x + dialog_width // 2

            # ===== 头部: 槽位标签 / 稀有度徽章 / 装备名称 =====
            badge_font = get_font('SMALL')
            badge_h = badge_font.get_height() + int(6 * k)
            header_top = dialog_y + int(14 * k)

            slot_text = badge_font.render(slot_display_name, True, COLORS['LIGHT_GRAY'])
            slot_badge_w = slot_text.get_width() + int(16 * k)
            slot_badge_rect = pygame.Rect(text_left, header_top, slot_badge_w, badge_h)
            pygame.draw.rect(self.screen, (40, 44, 64), slot_badge_rect, border_radius=6)
            pygame.draw.rect(self.screen, (84, 90, 122), slot_badge_rect, 1, border_radius=6)
            self.screen.blit(slot_text, slot_text.get_rect(center=slot_badge_rect.center))

            if rarity_name:
                rarity_text = badge_font.render(rarity_name, True, accent_color)
                rarity_badge_w = rarity_text.get_width() + int(16 * k)
                rarity_rect = pygame.Rect(text_left + inner_w - rarity_badge_w, header_top,
                                          rarity_badge_w, badge_h)
                rarity_fill = _blend_color(accent_color, (16, 18, 28), 0.78)
                pygame.draw.rect(self.screen, rarity_fill, rarity_rect, border_radius=6)
                pygame.draw.rect(self.screen, accent_color, rarity_rect, 1, border_radius=6)
                self.screen.blit(rarity_text, rarity_text.get_rect(center=rarity_rect.center))

            # 名称过长时逐级缩小/截断, 避免溢出卡片
            for candidate_font in (get_font('LARGE'), get_font('MEDIUM'), body_font):
                if candidate_font.size(equip_name)[0] <= inner_w:
                    name_font = candidate_font
                    break
            else:
                name_font = body_font
            name_text = _truncate_text(name_font, equip_name, inner_w)
            name_y = header_top + badge_h + int(6 * k)
            self.screen.blit(name_font.render(name_text, True, accent_color), (text_left, name_y))
            header_bottom = name_y + name_font.get_height() + int(10 * k)
            pygame.draw.line(self.screen, (66, 70, 96),
                             (text_left, header_bottom), (text_left + inner_w, header_bottom), 1)

            # ===== 内容区: 分区 + 双列自适应排版 =====
            sections = []
            if item:
                stat_lines = []
                for stat_key, stat_val in (item.get('stats') or {}).items():
                    stat_name = EQUIP_STAT_DISPLAY_NAMES.get(stat_key, stat_key)
                    suffix = '%' if stat_key in PCT_STAT_KEYS else ''
                    stat_lines.append(('row', stat_name, f"+{stat_val}{suffix}", COLORS['BLUE']))
                if stat_lines:
                    sections.append({'title': '基础属性', 'color': COLORS['GOLD'], 'lines': stat_lines})

                elem_lines = []
                for elem_key, elem_val in (item.get('element_dmg') or {}).items():
                    elem_name = ELEMENT_DISPLAY_NAMES.get(elem_key, elem_key)
                    elem_lines.append(('row', f"{elem_name}伤害", f"+{elem_val}", (255, 180, 60)))
                if elem_lines:
                    sections.append({'title': '元素伤害', 'color': (255, 180, 60), 'lines': elem_lines})

                class_req_text = format_class_requirement(item)
                if class_req_text:
                    sections.append({'title': '职业限制', 'color': COLORS['GOLD'],
                                     'lines': [('text', class_req_text, COLORS['GOLD'], 0)]})

                affixes = item.get('affixes') or []
                if affixes:
                    affix_lines = []
                    elem_map = {'fire': '火', 'ice': '冰', 'lightning': '雷', 'poison': '毒', 'shadow': '影'}
                    for affix in affixes:
                        affix_name = affix.get('name', '')
                        affix_val = affix.get('value', 0)
                        affix_type = affix.get('type', 'stat')
                        if affix_type == 'stat_pct':
                            affix_text = f"{affix_name} +{affix_val}%"
                        elif affix_type == 'element':
                            affix_text = f"{affix_name} {elem_map.get(affix.get('element', ''), '')}+{affix_val}"
                        else:
                            affix_text = f"{affix_name} +{affix_val}"
                        affix_lines.append(('text', affix_text, COLORS['YELLOW'], 1))
                    sections.append({'title': '词条', 'color': COLORS['GOLD'], 'lines': affix_lines})

                set_id = item.get('set_id')
                if set_id:
                    set_def = EQUIPMENT_SETS.get(set_id)
                    if set_def:
                        set_color = set_def.get('color', COLORS['GOLD'])
                        active_sets = get_active_set_bonuses(game_state.player)
                        active_info = active_sets.get(set_id)
                        current_count = active_info['count'] if active_info else 0
                        total_slots = len(set_def['slots'])
                        set_lines = [('text', f"已装备 {current_count}/{total_slots} 件",
                                      COLORS['GREEN'] if current_count >= 2 else COLORS['GRAY'], 0)]
                        for threshold, bonus in sorted(set_def['bonuses'].items()):
                            is_active = current_count >= threshold
                            desc = describe_set_bonus(bonus)
                            prefix = "✓ " if is_active else "· "
                            set_lines.append(('text', f"{prefix}{threshold}件: {desc}",
                                              COLORS['GREEN'] if is_active else COLORS['GRAY'], 1))
                        sections.append({'title': f"{set_def['name']}套装",
                                         'color': set_color, 'lines': set_lines})

                if reforge_cost > 0:
                    sections.append({'title': '词条重铸', 'color': (255, 200, 120),
                                     'lines': [('text', f"消耗 {reforge_cost} 金币，随机重置全部词条",
                                                 (255, 200, 120), 0)]})
            if not sections:
                sections.append({'title': '装备信息', 'color': COLORS['GRAY'],
                                 'lines': [('text', '暂无属性信息', COLORS['GRAY'], 0)]})

            # 底部按钮区高度固定, 内容区在其上方, 互不重叠
            btn_h = int(34 * k)
            footer_pad = int(14 * k)
            btn_y = dialog_y + dialog_height - footer_pad - btn_h
            footer_line_y = btn_y - int(10 * k)
            body_top = header_bottom + int(10 * k)
            body_bottom = footer_line_y - int(8 * k)

            sec_title_h = body_font.get_height() + int(4 * k)
            sec_gap = int(8 * k)
            row_h = body_font.get_height() + int(3 * k)
            line_h = body_font.get_height() + int(2 * k)
            col_gap = int(16 * k)
            col_w = max(int(60 * k), (inner_w - col_gap) // 2)

            def measure_section(sec):
                height = sec_title_h
                for line in sec['lines']:
                    if line[0] == 'row':
                        height += row_h
                    else:
                        _, text, _, indent = line
                        avail_w = max(int(30 * k), col_w - indent * int(10 * k))
                        height += len(wrap_text(text, body_font, avail_w)) * line_h
                return height + sec_gap

            sec_heights = [measure_section(s) for s in sections]
            if len(sections) <= 1:
                left_secs, right_secs = sections, []
            else:
                best_split, best_max = 1, None
                for split in range(1, len(sections)):
                    max_h = max(sum(sec_heights[:split]), sum(sec_heights[split:]))
                    if best_max is None or max_h < best_max:
                        best_max, best_split = max_h, split
                left_secs, right_secs = sections[:best_split], sections[best_split:]

            def draw_sections(secs, x, width):
                y = body_top
                clipped = False
                for sec in secs:
                    if y + sec_title_h > body_bottom:
                        clipped = True
                        break
                    bar_w = max(2, int(3 * k))
                    bar_h = max(8, body_font.get_height() - int(4 * k))
                    pygame.draw.rect(self.screen, sec['color'],
                                     (x, y + int(2 * k), bar_w, bar_h), border_radius=2)
                    self.screen.blit(body_font.render(sec['title'], True, sec['color']),
                                     (x + int(8 * k), y))
                    y += sec_title_h
                    for line in sec['lines']:
                        if line[0] == 'row':
                            if y + row_h > body_bottom:
                                clipped = True
                                break
                            _, label, value, value_color = line
                            val_surf = body_font.render(value, True, value_color)
                            max_label_w = width - val_surf.get_width() - int(8 * k)
                            label_surf = body_font.render(
                                _truncate_text(body_font, label, max_label_w), True, COLORS['LIGHT_GRAY'])
                            self.screen.blit(label_surf, (x, y))
                            self.screen.blit(val_surf, (x + width - val_surf.get_width(), y))
                            y += row_h
                        else:
                            _, text, color, indent = line
                            indent_w = indent * int(10 * k)
                            avail_w = max(int(30 * k), width - indent_w)
                            wrapped_lines = wrap_text(text, body_font, avail_w)
                            for wi, wline in enumerate(wrapped_lines):
                                if y + line_h > body_bottom:
                                    clipped = True
                                    break
                                if indent and wi == 0:
                                    dot_y = y + body_font.get_height() // 2
                                    pygame.draw.circle(self.screen, color,
                                                       (x + int(4 * k), dot_y), max(1, int(2 * k)))
                                self.screen.blit(body_font.render(wline, True, color),
                                                 (x + indent_w, y))
                                y += line_h
                            if clipped:
                                break
                    if clipped:
                        break
                    y += sec_gap
                if clipped:
                    self.screen.blit(body_font.render("…", True, COLORS['GRAY']),
                                     (x, body_bottom - line_h))
                return clipped

            if right_secs:
                divider_x = text_left + col_w + col_gap // 2
                pygame.draw.line(self.screen, (58, 62, 88),
                                 (divider_x, body_top), (divider_x, body_bottom), 1)
            draw_sections(left_secs, text_left, col_w)
            if right_secs:
                draw_sections(right_secs, text_left + col_w + col_gap, col_w)

            # ===== 底部操作按钮 =====
            pygame.draw.line(self.screen, (66, 70, 96),
                             (text_left, footer_line_y), (text_left + inner_w, footer_line_y), 1)
            btn_entries = [('confirm_unequip', "卸下装备", (92, 42, 46), (225, 115, 120))]
            if reforge_cost > 0:
                btn_entries.append(('equip_reforge', "重铸词条", (92, 68, 30), (235, 185, 100)))
            btn_entries.append(('cancel_unequip', "取消", (42, 46, 66), (105, 112, 148)))

            btn_gap_dlg = int(10 * k)
            btn_count = len(btn_entries)
            btn_w = min(int(150 * k), (inner_w - btn_gap_dlg * (btn_count - 1)) // btn_count)
            total_btn_w = btn_count * btn_w + (btn_count - 1) * btn_gap_dlg
            start_btn_x = center_x - total_btn_w // 2
            mouse_pos = pygame.mouse.get_pos()
            for i, (action_name, label, bg_color, border_color) in enumerate(btn_entries):
                bx = start_btn_x + i * (btn_w + btn_gap_dlg)
                btn_rect = pygame.Rect(bx, btn_y, btn_w, btn_h)
                hovered = btn_rect.collidepoint(mouse_pos)
                fill = _blend_color(bg_color, (255, 255, 255), 0.10) if hovered else bg_color
                pygame.draw.rect(self.screen, fill, btn_rect, border_radius=8)
                pygame.draw.rect(self.screen, border_color, btn_rect,
                                 2 if hovered else 1, border_radius=8)
                btn_surf = body_font.render(label, True, COLORS['WHITE'])
                self.screen.blit(btn_surf, btn_surf.get_rect(center=btn_rect.center))
                self.buttons.append({'action': action_name, 'rect': btn_rect})

            # 卸下确认框为模态，禁止底层装备槽和关闭按钮响应
            allowed_modal = {'confirm_unequip', 'cancel_unequip', 'equip_reforge'}
            self.buttons = [b for b in self.buttons if b['action'] in allowed_modal]

    def draw_inventory_screen(self, game_state):
        """绘制全屏背包界面"""
        from items import ITEM_TYPES, ITEM_RARITY, EQUIPMENT_SLOTS

        self.overlay.set_alpha(220)
        self.overlay.fill(COLORS['PANEL_DARK'])
        self.screen.blit(self.overlay, (0, 0))

        title_font = get_font('TITLE')
        font = get_font('MEDIUM')
        small_font = get_font('SMALL')

        title_surf = title_font.render("背包", True, COLORS['GOLD'])
        title_rect = title_surf.get_rect(center=(self.width // 2, int(self.height * 0.06)))
        self.screen.blit(title_surf, title_rect)

        gold_x = int(self.width * 0.02)
        gold_y = int(self.height * 0.05)
        gold_icon_size = int(self.height * 0.05)

        if self.gold_icon:
            gold_icon_scaled = pygame.transform.scale(self.gold_icon, (gold_icon_size, gold_icon_size))
            self.screen.blit(gold_icon_scaled, (gold_x, gold_y))
            gold_text = font.render(str(game_state.player.gold), True, COLORS['GOLD'])
            self.screen.blit(gold_text, (gold_x + gold_icon_size + 6, gold_y + 2))
        else:
            gold_text = font.render(f"金币 {game_state.player.gold}", True, COLORS['GOLD'])
            self.screen.blit(gold_text, (gold_x, gold_y))

        filter_buttons = [
            ('全部', 'all'),
            ('消耗品', 'consumable'),
            ('装备', 'equipment'),
            ('材料', 'material'),
        ]

        filter_x = int(self.width * 0.02)
        filter_y = int(self.height * 0.12)
        filter_width = int(self.width * 0.135)
        filter_height = int(self.height * 0.05)
        filter_spacing = int(self.width * 0.012)

        filter_bg = self.inv_filter_bg

        for idx, (text, key) in enumerate(filter_buttons):
            btn_x = filter_x + idx * (filter_width + filter_spacing)
            is_selected = (game_state.inventory_filter == key)
            border_color = COLORS['GOLD'] if is_selected else (100, 100, 130)

            if filter_bg:
                filter_bg_scaled = pygame.transform.scale(filter_bg, (filter_width, filter_height))
                self.screen.blit(filter_bg_scaled, (btn_x, filter_y))
            else:
                bg_color = (80, 80, 130) if is_selected else COLORS['PANEL_LIGHT']
                pygame.draw.rect(self.screen, bg_color, (btn_x, filter_y, filter_width, filter_height))

            pygame.draw.rect(self.screen, border_color, (btn_x, filter_y, filter_width, filter_height), 2)

            text_surf = font.render(text, True, COLORS['WHITE'])
            text_rect = text_surf.get_rect(center=(btn_x + filter_width // 2, filter_y + filter_height // 2))
            self.screen.blit(text_surf, text_rect)
            self.buttons.append({
                'action': f'inventory_filter_{key}',
                'rect': pygame.Rect(btn_x, filter_y, filter_width, filter_height),
            })

        # 排序按钮（点击在 默认→稀有度→类型→价格 之间循环）
        sort_labels = {
            'default': '排序:默认',
            'rarity': '排序:稀有度',
            'type': '排序:类型',
            'price': '排序:价格',
        }
        sort_mode = getattr(game_state, 'inventory_sort', 'default')
        sort_text = sort_labels.get(sort_mode, sort_labels['default'])
        sort_btn_x = filter_x + len(filter_buttons) * (filter_width + filter_spacing)
        sort_bg_color = (70, 90, 120)
        pygame.draw.rect(self.screen, sort_bg_color, (sort_btn_x, filter_y, filter_width, filter_height))
        pygame.draw.rect(self.screen, (120, 150, 200), (sort_btn_x, filter_y, filter_width, filter_height), 2)
        sort_surf = font.render(sort_text, True, COLORS['WHITE'])
        sort_rect = sort_surf.get_rect(center=(sort_btn_x + filter_width // 2, filter_y + filter_height // 2))
        self.screen.blit(sort_surf, sort_rect)
        self.buttons.append({'action': 'inventory_sort_cycle', 'rect': pygame.Rect(sort_btn_x, filter_y, filter_width, filter_height)})

        # 筛选+排序必须与操作处理器共用同一套逻辑，否则索引错位
        filtered_inventory = game_state.get_display_inventory()

        total_items = len(filtered_inventory)
        total_pages = max(1, (total_items + game_state.items_per_page - 1) // game_state.items_per_page)
        game_state.inventory_page = max(0, min(total_pages - 1, game_state.inventory_page))

        start_idx = game_state.inventory_page * game_state.items_per_page
        page_items = filtered_inventory[start_idx:start_idx + game_state.items_per_page]

        cols = 10
        rows = 6

        detail_width = int(self.width * 0.30)
        detail_x = self.width - detail_width - int(self.width * 0.02)

        max_grid_width = detail_x - int(self.width * 0.02) - 10
        grid_height = int(self.height * 0.65)

        slot_size = min(max_grid_width // cols, grid_height // rows)
        slot_size = max(slot_size, 28)

        item_width = slot_size
        item_height = slot_size

        grid_width = item_width * cols
        grid_height = item_height * rows

        grid_left = int(self.width * 0.02)
        grid_top = int(self.height * 0.2)

        pygame.draw.rect(self.screen, COLORS['SLOT_BG_ALT'], (grid_left, grid_top, grid_width, grid_height))
        pygame.draw.rect(self.screen, COLORS['DARK_GRAY'], (grid_left, grid_top, grid_width, grid_height), 2)

        total_slots = cols * rows

        slot_bg = self.inv_slot_bg

        for slot_idx in range(total_slots):
            col = slot_idx % cols
            row = slot_idx // cols
            slot_x = grid_left + col * item_width
            slot_y = grid_top + row * item_height

            slot_rect = pygame.Rect(slot_x, slot_y, item_width, item_height)

            if slot_idx < len(page_items):
                global_idx = start_idx + slot_idx
                self.buttons.append({
                    'action': f'inventory_select_{global_idx}',
                    'rect': slot_rect,
                })

            if slot_bg:
                slot_scaled = pygame.transform.scale(slot_bg, (item_width, item_height))
                self.screen.blit(slot_scaled, (slot_x, slot_y))
            else:
                pygame.draw.rect(self.screen, (55, 50, 45), (slot_x, slot_y, item_width, item_height))
                border_width = 2
                pygame.draw.rect(self.screen, (180, 160, 100), (slot_x, slot_y, item_width, border_width))
                pygame.draw.rect(self.screen, (180, 160, 100), (slot_x, slot_y, border_width, item_height))
                pygame.draw.rect(self.screen, (180, 160, 100), (slot_x, slot_y + item_height - border_width, item_width, border_width))
                pygame.draw.rect(self.screen, (180, 160, 100), (slot_x + item_width - border_width, slot_y, border_width, item_height))
                pygame.draw.rect(self.screen, (220, 200, 140), (slot_x + 1, slot_y + 1, item_width - 2, border_width))
                pygame.draw.rect(self.screen, (220, 200, 140), (slot_x + 1, slot_y + 1, border_width, item_height - 2))

            if slot_idx < len(page_items):
                item = page_items[slot_idx]
                global_idx = start_idx + slot_idx
                is_selected = (game_state.selected_item_index == global_idx)

                rarity_data = ITEM_RARITY.get(item.get('rarity', 'common'), ITEM_RARITY['common'])

                icon_size = int(item_width * 0.70)

                if is_selected:
                    pygame.draw.rect(self.screen, rarity_data['color'], (slot_x, slot_y, item_width, item_height), 2)

                if item.get('icon_type') == 'image':
                    icon_image = resource_manager.get_item_image(item.get('icon'), icon_size, icon_size)
                    if icon_image:
                        slot_rect = pygame.Rect(slot_x, slot_y, item_width, item_height)
                        self.screen.blit(icon_image, icon_image.get_rect(center=slot_rect.center))
                    else:
                        icon_font_l = get_font('LARGE')
                        icon_surf = icon_font_l.render(item.get('icon', '◆'), True, COLORS['WHITE'])
                        icon_rect = icon_surf.get_rect(center=(slot_x + item_width // 2, slot_y + item_height // 2))
                        self.screen.blit(icon_surf, icon_rect)
                else:
                    icon_font_l = get_font('LARGE')
                    icon_surf = icon_font_l.render(item.get('icon', '◆'), True, COLORS['WHITE'])
                    icon_rect = icon_surf.get_rect(center=(slot_x + item_width // 2, slot_y + item_height // 2))
                    self.screen.blit(icon_surf, icon_rect)

                if item.get('quantity', 1) > 1:
                    qty_surf = font.render(f"x{item['quantity']}", True, COLORS['GOLD'])
                    qty_rect = qty_surf.get_rect(right=slot_x + item_width - 3, bottom=slot_y + item_height - 3)
                    self.screen.blit(qty_surf, qty_rect)

        if total_items == 0:
            empty_font = get_font('MEDIUM')
            empty_surf = empty_font.render("背包空空如也，去探索获取装备吧！", True, COLORS['LIGHT_GRAY'])
            empty_rect = empty_surf.get_rect(center=(grid_left + grid_width // 2, grid_top + grid_height // 2))
            self.screen.blit(empty_surf, empty_rect)

        if total_pages > 1:
            page_info_surf = small_font.render(f"第 {game_state.inventory_page + 1}/{total_pages} 页", True, COLORS['WHITE'])
            page_info_rect = page_info_surf.get_rect(center=(grid_left + grid_width // 2, grid_top + grid_height + int(self.height * 0.015)))
            self.screen.blit(page_info_surf, page_info_rect)

            prev_btn = pygame.Rect(grid_left + grid_width // 2 - int(self.width * 0.08), grid_top + grid_height + int(self.height * 0.015) + 20, int(self.width * 0.06), int(self.height * 0.04))
            next_btn = pygame.Rect(grid_left + grid_width // 2 + int(self.width * 0.02), grid_top + grid_height + int(self.height * 0.015) + 20, int(self.width * 0.06), int(self.height * 0.04))

            pygame.draw.rect(self.screen, (60, 60, 90), prev_btn)
            pygame.draw.rect(self.screen, COLORS['WHITE'], prev_btn, 1)
            prev_surf = small_font.render("上一页", True, COLORS['WHITE'])
            self.screen.blit(prev_surf, prev_surf.get_rect(center=prev_btn.center))

            pygame.draw.rect(self.screen, (60, 60, 90), next_btn)
            pygame.draw.rect(self.screen, COLORS['WHITE'], next_btn, 1)
            next_surf = small_font.render("下一页", True, COLORS['WHITE'])
            self.screen.blit(next_surf, next_surf.get_rect(center=next_btn.center))
            self.buttons.append({'action': 'inventory_page_prev', 'rect': prev_btn})
            self.buttons.append({'action': 'inventory_page_next', 'rect': next_btn})

        # ===== 批量出售/分解普通、精良装备（与当前筛选列表一致） =====
        scale = get_ui_scale()
        bulk_w = max(int(84 * scale), small_font.size("批量出售")[0] + int(14 * scale))
        bulk_h = max(int(24 * scale), small_font.get_height() + int(6 * scale))
        bulk_gap = max(4, int(8 * scale))
        bulk_y = min(grid_top + grid_height + int(self.height * 0.012),
                     self.height - bulk_h - int(self.height * 0.075))
        bulk_targets = game_state.get_bulk_equipment_targets()
        bulk_enabled = bool(bulk_targets)
        bulk_defs = [
            ("批量出售", 'inventory_bulk_sell', (95, 72, 40), (230, 190, 110)),
            ("批量分解", 'inventory_bulk_dismantle', (72, 52, 95), (190, 140, 255)),
        ]
        for i, (label, action_name, bg_color, border_color) in enumerate(bulk_defs):
            bulk_x = grid_left + i * (bulk_w + bulk_gap)
            bulk_rect = pygame.Rect(bulk_x, bulk_y, bulk_w, bulk_h)
            if bulk_enabled:
                pygame.draw.rect(self.screen, bg_color, bulk_rect)
                pygame.draw.rect(self.screen, border_color, bulk_rect, 2)
                bulk_text_color = COLORS['WHITE']
            else:
                pygame.draw.rect(self.screen, (40, 40, 52), bulk_rect)
                pygame.draw.rect(self.screen, (85, 85, 100), bulk_rect, 2)
                bulk_text_color = (120, 120, 135)
            bulk_surf = small_font.render(label, True, bulk_text_color)
            self.screen.blit(bulk_surf, bulk_surf.get_rect(center=bulk_rect.center))
            self.buttons.append({'action': action_name, 'rect': bulk_rect})

        detail_width = int(self.width * 0.30)
        detail_height = int(self.height * 0.65)
        detail_x = grid_left + grid_width + int(self.width * 0.02)
        detail_y = int(self.height * 0.2)

        detail_bg = self.inv_detail_bg

        if detail_bg:
            detail_bg_scaled = pygame.transform.scale(detail_bg, (detail_width, detail_height))
            self.screen.blit(detail_bg_scaled, (detail_x, detail_y))
        else:
            pygame.draw.rect(self.screen, COLORS['PANEL_LIGHT'], (detail_x, detail_y, detail_width, detail_height))
            pygame.draw.rect(self.screen, COLORS['DARK_GRAY'], (detail_x, detail_y, detail_width, detail_height), 2)

        if game_state.selected_item_index >= 0 and game_state.selected_item_index < len(filtered_inventory):
            item = filtered_inventory[game_state.selected_item_index]
            rarity_data = ITEM_RARITY.get(item.get('rarity', 'common'), ITEM_RARITY['common'])

            padding = int(self.width * 0.015)
            icon_width = int(self.width * 0.08)
            icon_height = int(self.height * 0.1)
            text_start_x = detail_x + icon_width + padding * 2

            if item.get('icon_type') == 'image':
                icon_image = resource_manager.get_item_image(item.get('icon'), icon_width, icon_height)
                if icon_image:
                    icon_box = pygame.Rect(detail_x + padding, detail_y + padding, icon_width, icon_height)
                    self.screen.blit(icon_image, icon_image.get_rect(center=icon_box.center))
                else:
                    icon_font_title = get_font('TITLE')
                    icon_surf = icon_font_title.render(item.get('icon', '◆'), True, COLORS['WHITE'])
                    self.screen.blit(icon_surf, (detail_x + padding, detail_y + padding))
            else:
                icon_font_title = get_font('TITLE')
                icon_surf = icon_font_title.render(item.get('icon', '◆'), True, COLORS['WHITE'])
                self.screen.blit(icon_surf, (detail_x + padding, detail_y + padding))

            current_y = detail_y + padding

            name_surf = font.render(item.get('name', '未知物品'), True, rarity_data['color'])
            self.screen.blit(name_surf, (text_start_x, current_y + 5))
            current_y += int(self.height * 0.03)

            info_start_y = detail_y + icon_height + padding * 2
            current_info_y = info_start_y

            rarity_surf = small_font.render(f"稀有度: {rarity_data['name']}", True, rarity_data['color'])
            self.screen.blit(rarity_surf, (detail_x + padding, current_info_y))
            current_info_y += int(self.height * 0.025)

            type_name = ITEM_TYPES.get(item.get('type', 'consumable'), '未知')
            type_surf = small_font.render(f"类型: {type_name}", True, COLORS['LIGHT_GRAY'])
            self.screen.blit(type_surf, (detail_x + padding, current_info_y))
            current_info_y += int(self.height * 0.025)

            if item.get('type') == 'equipment':
                if item.get('is_legendary_tome'):
                    slot_name = '传说法典'
                elif item.get('is_tome'):
                    slot_name = '法典'
                else:
                    slot_name = EQUIPMENT_SLOTS.get(resolve_equipment_slot(item) or '', '未知槽位')
                slot_surf = small_font.render(f"槽位: {slot_name}", True, COLORS['LIGHT_GRAY'])
                self.screen.blit(slot_surf, (detail_x + padding, current_info_y))
                current_info_y += int(self.height * 0.025)

                # 职业专属装备: 显示职业限制, 非本职业时红字提示
                class_req_text = format_class_requirement(item)
                if class_req_text:
                    class_ok = game_state.player.char_class in get_required_classes(item)
                    req_color = COLORS['LIGHT_GRAY'] if class_ok else COLORS['ERROR_RED']
                    req_line = f"职业限制: {class_req_text}" + ("" if class_ok else " (不可用)")
                    req_surf = small_font.render(req_line, True, req_color)
                    self.screen.blit(req_surf, (detail_x + padding, current_info_y))
                    current_info_y += int(self.height * 0.025)

                from items import get_dismantle_essence
                dismantle_essence = get_dismantle_essence(item)
                if dismantle_essence > 0:
                    dis_surf = small_font.render(f"分解可得: 神铸精粹 x{dismantle_essence}", True, (200, 150, 255))
                    self.screen.blit(dis_surf, (detail_x + padding, current_info_y))
                    current_info_y += int(self.height * 0.025)

            desc_y = current_info_y + int(self.height * 0.01)
            desc_lines = wrap_text(get_item_display_description(item), small_font, detail_width - padding * 2)
            desc_step = int(self.height * 0.025)
            # 描述区上限: 给下方属性/价格/按钮留出空间, 超长描述截断并加省略号
            desc_bottom = detail_y + detail_height - int(self.height * 0.16)
            max_desc = max(1, int((desc_bottom - desc_y) / desc_step)) if desc_step > 0 else 1
            truncated = len(desc_lines) > max_desc
            for i, line in enumerate(desc_lines[:max_desc]):
                if i == max_desc - 1 and truncated and line:
                    line = line[:-1] + '…'
                desc_surf = small_font.render(line, True, COLORS['WHITE'])
                self.screen.blit(desc_surf, (detail_x + padding, desc_y))
                desc_y += desc_step

            if item.get('type') == 'equipment':
                stats_y = desc_y + int(self.height * 0.01)
                stat_entries = []
                for k, v, is_pct, is_affix in iter_equip_stat_rows(item):
                    name = EQUIP_STAT_DISPLAY_NAMES.get(k, k)
                    suffix = '%' if is_pct else ''
                    row_color = COLORS['YELLOW'] if is_affix else COLORS['HP_GREEN']
                    stat_entries.append((f"{name}: +{v}{suffix}", row_color))

                avail_h = detail_y + detail_height - stats_y - int(self.height * 0.18)
                line_h = int(self.height * 0.025)
                max_lines = avail_h // line_h if avail_h > 0 else 3

                col_gap = int(detail_width * 0.03)
                col_width = (detail_width - padding * 2 - col_gap) // 2
                right_col_x = detail_x + padding + col_width + col_gap

                col1_stats = []
                col2_stats = []
                for idx, (text, color) in enumerate(stat_entries):
                    if idx < max_lines:
                        col1_stats.append((text, color))
                    else:
                        col2_stats.append((text, color))

                col1_y = stats_y
                for text, color in col1_stats:
                    if col1_y + line_h > stats_y + avail_h:
                        break
                    stats_surf = small_font.render(text, True, color)
                    self.screen.blit(stats_surf, (detail_x + padding, col1_y))
                    col1_y += line_h

                if col2_stats:
                    col2_y = stats_y
                    for text, color in col2_stats:
                        wrapped = wrap_text(text, small_font, col_width)
                        for wi, wline in enumerate(wrapped):
                            wline_h = line_h if wi == 0 else int(self.height * 0.020)
                            if col2_y + wline_h > stats_y + avail_h:
                                break
                            stats_surf = small_font.render(wline, True, color)
                            self.screen.blit(stats_surf, (right_col_x, col2_y))
                            col2_y += wline_h

                stats_y = col1_y if not col2_stats else max(col1_y, col2_y)
            else:
                stats_y = desc_y
                # 消耗品: 在描述下方显示具体效果行, 避免"效果强大"无数值可看
                effect_lines = format_consumable_effect_lines(item.get('effect', {}))
                if effect_lines:
                    effect_y = stats_y + int(self.height * 0.008)
                    line_h = int(self.height * 0.025)
                    for text, color in effect_lines:
                        if effect_y + line_h > detail_y + detail_height - int(self.height * 0.20):
                            break
                        eff_surf = small_font.render(text, True, color)
                        self.screen.blit(eff_surf, (detail_x + padding, effect_y))
                        effect_y += line_h
                    stats_y = effect_y

            # 元素伤害已随 iter_equip_stat_rows 并入上方双列,不再单独渲染

            if item.get('buy_price') and item['buy_price'] > 0:
                price_icon_size = int(self.height * 0.02)

                buy_x = detail_x + padding
                sell_x = detail_x + padding

                if self.gold_icon:
                    buy_text = small_font.render(f"购买价: {item['buy_price']}", True, COLORS['GOLD'])
                    buy_icon_scaled = pygame.transform.scale(self.gold_icon, (price_icon_size, price_icon_size))
                    self.screen.blit(buy_text, (buy_x, stats_y))
                    icon_buy_x = buy_x + buy_text.get_width() + 4
                    self.screen.blit(buy_icon_scaled, (icon_buy_x, stats_y))

                    sell_text = small_font.render(f"出售价: {item['sell_price']}", True, COLORS['LIGHT_GRAY'])
                    sell_icon_scaled = pygame.transform.scale(self.gold_icon, (price_icon_size, price_icon_size))
                    self.screen.blit(sell_text, (sell_x, stats_y + int(self.height * 0.025)))
                    icon_sell_x = sell_x + sell_text.get_width() + 4
                    self.screen.blit(sell_icon_scaled, (icon_sell_x, stats_y + int(self.height * 0.025)))
                else:
                    buy_surf = small_font.render(f"购买价: {item['buy_price']} 金币", True, COLORS['GOLD'])
                    sell_surf = small_font.render(f"出售价: {item['sell_price']} 金币", True, COLORS['LIGHT_GRAY'])
                    self.screen.blit(buy_surf, (buy_x, stats_y))
                    self.screen.blit(sell_surf, (sell_x, stats_y + int(self.height * 0.025)))

            btn_y = detail_y + detail_height - int(self.height * 0.11)
            from items import get_dismantle_essence
            can_dismantle = (item.get('type') == 'equipment' and get_dismantle_essence(item) > 0)
            btn_count = 4 if can_dismantle else 3
            if can_dismantle:
                btn_width = int(detail_width * 0.21)
                btn_spacing = int(detail_width * 0.03)
            else:
                btn_width = int(detail_width * 0.28)
                btn_spacing = int(detail_width * 0.05)
            btn_height = int(self.height * 0.05)

            total_btn_width = btn_width * btn_count + btn_spacing * (btn_count - 1)
            btn_start_x = detail_x + (detail_width - total_btn_width) // 2

            btn_left_bg = self.inv_btn_left
            btn_right_bg = self.inv_btn_right

            btn_idx = 0

            if item.get('type') == 'consumable':
                use_rect = pygame.Rect(btn_start_x + btn_idx * (btn_width + btn_spacing), btn_y, btn_width, btn_height)
                btn_idx += 1
                self.buttons.append({
                    'action': 'inventory_use',
                    'rect': use_rect,
                })
                if btn_left_bg:
                    btn_left_scaled = pygame.transform.scale(btn_left_bg, (btn_width, btn_height))
                    self.screen.blit(btn_left_scaled, (use_rect.x, btn_y))
                else:
                    pygame.draw.rect(self.screen, COLORS['HP_GREEN'], use_rect)
                pygame.draw.rect(self.screen, COLORS['WHITE'], use_rect, 1)
                use_surf = font.render("使用", True, COLORS['WHITE'])
                self.screen.blit(use_surf, use_surf.get_rect(center=use_rect.center))

            if item.get('type') == 'equipment':
                can_class, _ = can_equip_by_class(game_state.player, item)
                equip_rect = pygame.Rect(btn_start_x + btn_idx * (btn_width + btn_spacing), btn_y, btn_width, btn_height)
                btn_idx += 1
                self.buttons.append({
                    'action': 'inventory_equip',
                    'rect': equip_rect,
                })
                if can_class and btn_left_bg:
                    btn_left_scaled = pygame.transform.scale(btn_left_bg, (btn_width, btn_height))
                    self.screen.blit(btn_left_scaled, (equip_rect.x, btn_y))
                elif can_class:
                    pygame.draw.rect(self.screen, COLORS['BLUE'], equip_rect)
                else:
                    # 职业不符: 按钮变暗, 点击后仍会给出失败原因
                    pygame.draw.rect(self.screen, (70, 50, 50), equip_rect)
                border_color = COLORS['WHITE'] if can_class else COLORS['ERROR_RED']
                pygame.draw.rect(self.screen, border_color, equip_rect, 1)
                equip_text = "装备" if can_class else "职业不符"
                equip_color = COLORS['WHITE'] if can_class else (255, 170, 170)
                equip_surf = font.render(equip_text, True, equip_color)
                self.screen.blit(equip_surf, equip_surf.get_rect(center=equip_rect.center))

            if can_dismantle:
                dismantle_rect = pygame.Rect(btn_start_x + btn_idx * (btn_width + btn_spacing), btn_y, btn_width, btn_height)
                btn_idx += 1
                self.buttons.append({
                    'action': 'inventory_dismantle',
                    'rect': dismantle_rect,
                })
                if btn_left_bg:
                    btn_left_scaled = pygame.transform.scale(btn_left_bg, (btn_width, btn_height))
                    self.screen.blit(btn_left_scaled, (dismantle_rect.x, btn_y))
                else:
                    pygame.draw.rect(self.screen, COLORS['GOLD'], dismantle_rect)
                pygame.draw.rect(self.screen, COLORS['WHITE'], dismantle_rect, 1)
                dismantle_surf = font.render("分解", True, COLORS['WHITE'])
                self.screen.blit(dismantle_surf, dismantle_surf.get_rect(center=dismantle_rect.center))

            sell_rect = pygame.Rect(btn_start_x + btn_idx * (btn_width + btn_spacing), btn_y, btn_width, btn_height)
            btn_idx += 1
            self.buttons.append({
                'action': 'inventory_sell',
                'rect': sell_rect,
            })
            if btn_left_bg:
                sell_bg_scaled = pygame.transform.scale(btn_left_bg, (btn_width, btn_height))
                self.screen.blit(sell_bg_scaled, (sell_rect.x, btn_y))
            else:
                pygame.draw.rect(self.screen, COLORS['GOLD'], sell_rect)
            pygame.draw.rect(self.screen, COLORS['WHITE'], sell_rect, 1)
            sell_surf = font.render("出售", True, COLORS['WHITE'])
            self.screen.blit(sell_surf, sell_surf.get_rect(center=sell_rect.center))

            discard_rect = pygame.Rect(btn_start_x + btn_idx * (btn_width + btn_spacing), btn_y, btn_width, btn_height)
            self.buttons.append({
                'action': 'inventory_discard',
                'rect': discard_rect,
            })
            if btn_right_bg:
                btn_right_scaled = pygame.transform.scale(btn_right_bg, (btn_width, btn_height))
                self.screen.blit(btn_right_scaled, (discard_rect.x, btn_y))
            else:
                pygame.draw.rect(self.screen, COLORS['RED'], discard_rect)
            pygame.draw.rect(self.screen, COLORS['WHITE'], discard_rect, 1)
            discard_surf = font.render("丢弃", True, COLORS['WHITE'])
            self.screen.blit(discard_surf, discard_surf.get_rect(center=discard_rect.center))
        else:
            empty_surf = font.render("请选择物品", True, COLORS['GRAY'])
            empty_rect = empty_surf.get_rect(center=(detail_x + detail_width // 2, detail_y + detail_height // 2))
            self.screen.blit(empty_surf, empty_rect)

        if total_items == 0:
            empty_surf = font.render("背包为空", True, COLORS['GRAY'])
            empty_rect = empty_surf.get_rect(center=(grid_left + grid_width // 2, grid_top + grid_height // 2))
            self.screen.blit(empty_surf, empty_rect)

        hint_surf = small_font.render("[↑↓←→] 选择  [1] 使用/装备  [G] 分解  [D] 丢弃  [F] 筛选  [ESC] 返回", True, COLORS['WHITE'])
        hint_rect = hint_surf.get_rect(center=(self.width // 2, self.height - int(self.height * 0.05)))
        self.screen.blit(hint_surf, hint_rect)

        # ===== 批量出售/分解二次确认框(模态) =====
        bulk_confirm = getattr(game_state, 'inventory_bulk_confirm', None)
        if bulk_confirm in ('sell', 'dismantle'):
            targets = game_state.get_bulk_equipment_targets()
            if not targets:
                game_state.inventory_bulk_confirm = None
                return
            if bulk_confirm == 'sell':
                total_gain = sum(
                    it.get('sell_price', it.get('buy_price', 0) // 2) for it in targets)
                title_text = "确认批量出售"
                desc_text = f"将出售 {len(targets)} 件普通/精良装备，获得 {total_gain} 金币"
                gain_text = f"预计获得：{total_gain} 金币"
                title_color = (255, 210, 120)
            else:
                from items import get_dismantle_essence
                total_gain = sum(get_dismantle_essence(it) for it in targets)
                title_text = "确认批量分解"
                desc_text = f"将分解 {len(targets)} 件普通/精良装备"
                gain_text = f"预计获得：神铸精粹 x{total_gain}"
                title_color = (200, 150, 255)

            dlg_w = int(self.width * 0.46)
            dlg_h = int(self.height * 0.30)
            dlg_x = (self.width - dlg_w) // 2
            dlg_y = (self.height - dlg_h) // 2
            pygame.draw.rect(self.screen, (24, 22, 38), (dlg_x, dlg_y, dlg_w, dlg_h))
            pygame.draw.rect(self.screen, title_color, (dlg_x, dlg_y, dlg_w, dlg_h), 2)

            dlg_title_surf = font.render(title_text, True, title_color)
            self.screen.blit(dlg_title_surf, dlg_title_surf.get_rect(
                center=(self.width // 2, dlg_y + int(dlg_h * 0.22))))
            desc_surf = small_font.render(desc_text, True, COLORS['WHITE'])
            self.screen.blit(desc_surf, desc_surf.get_rect(
                center=(self.width // 2, dlg_y + int(dlg_h * 0.45))))
            gain_surf = small_font.render(gain_text, True, COLORS['GOLD'])
            self.screen.blit(gain_surf, gain_surf.get_rect(
                center=(self.width // 2, dlg_y + int(dlg_h * 0.62))))

            cbtn_w = int(self.width * 0.13)
            cbtn_h = max(int(30 * scale), small_font.get_height() + int(10 * scale))
            cbtn_y = dlg_y + dlg_h - cbtn_h - int(dlg_h * 0.12)
            yes_rect = pygame.Rect(self.width // 2 - cbtn_w - int(self.width * 0.015), cbtn_y, cbtn_w, cbtn_h)
            no_rect = pygame.Rect(self.width // 2 + int(self.width * 0.015), cbtn_y, cbtn_w, cbtn_h)
            for rect, label, action_name, bg_color, border_color in (
                (yes_rect, "确认", 'inventory_bulk_confirm_yes', (60, 95, 65), (130, 220, 150)),
                (no_rect, "取消", 'inventory_bulk_confirm_cancel', (70, 60, 85), (180, 170, 210)),
            ):
                pygame.draw.rect(self.screen, bg_color, rect)
                pygame.draw.rect(self.screen, border_color, rect, 2)
                label_surf = small_font.render(label, True, COLORS['WHITE'])
                self.screen.blit(label_surf, label_surf.get_rect(center=rect.center))
                self.buttons.append({'action': action_name, 'rect': rect})

            # 确认框为模态，禁止底层按钮响应
            self.buttons = [b for b in self.buttons
                            if b['action'] in ('inventory_bulk_confirm_yes',
                                               'inventory_bulk_confirm_cancel')]