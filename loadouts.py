# loadouts.py — 整套配装预设：装备 + 符文 + 技能 + 天赋一键切换
import copy

LOADOUT_PRESET_COUNT = 2


def _ensure_loadout_presets(player):
    presets = getattr(player, 'loadout_presets', None)
    if not isinstance(presets, list) or len(presets) < LOADOUT_PRESET_COUNT:
        presets = list(presets or [])
        while len(presets) < LOADOUT_PRESET_COUNT:
            presets.append(None)
        player.loadout_presets = presets[:LOADOUT_PRESET_COUNT]
    return player.loadout_presets


def _build_snapshot(player):
    equipped = getattr(player, 'equipped_items', None) or {}
    return {
        'equipment': {slot: (copy.deepcopy(it) if it else None) for slot, it in equipped.items()},
        'runes': [copy.deepcopy(r) for r in (getattr(player, 'equipped_runes', None) or [])],
        'skill_levels': list(getattr(player, 'skill_levels', None) or []),
        'skill_awakenings': list(getattr(player, 'skill_awakenings', None) or []),
        'learned_talents': dict(getattr(player, 'learned_talents', None) or {}),
    }


def save_loadout_preset(player, preset_index):
    """保存当前整套配装(装备/符文/技能/天赋)到指定预设。"""
    presets = _ensure_loadout_presets(player)
    if not (0 <= preset_index < len(presets)):
        return False, "配装预设编号无效"
    snapshot = _build_snapshot(player)
    has_equipment = any(v for v in snapshot['equipment'].values())
    has_runes = bool(snapshot['runes'])
    has_skills = any(int(lvl or 1) > 1 for lvl in snapshot['skill_levels'])
    has_talents = bool(snapshot['learned_talents'])
    if not (has_equipment or has_runes or has_skills or has_talents):
        return False, "当前没有可保存的配装内容"
    presets[preset_index] = snapshot
    return True, f"已保存配装预设 {preset_index + 1}（装备/符文/技能/天赋）"


def _spent_skill_points(player):
    return sum(max(0, int(lvl or 1) - 1) for lvl in (getattr(player, 'skill_levels', None) or []))


def _spent_talent_points(player):
    return sum(max(0, int(lvl or 0)) for lvl in (getattr(player, 'learned_talents', None) or {}).values())


def _apply_skills_and_talents(player, preset):
    from talents import get_talent_by_id

    skill_levels = list(preset.get('skill_levels') or [])
    skill_awakenings = list(preset.get('skill_awakenings') or [])
    learned_talents = {str(k): int(v or 0) for k, v in (preset.get('learned_talents') or {}).items()}

    total_skill_points = int(getattr(player, 'skill_points', 0) or 0) + _spent_skill_points(player)
    needed_skill_points = sum(max(0, int(lvl or 1) - 1) for lvl in skill_levels)
    if needed_skill_points > total_skill_points:
        return False, "技能点不足，无法切换该配装预设"

    total_talent_points = int(getattr(player, 'talent_points', 0) or 0) + _spent_talent_points(player)
    needed_talent_points = sum(learned_talents.values())
    if needed_talent_points > total_talent_points:
        return False, "天赋点不足，无法切换该配装预设"

    # 先重置当前技能/天赋并返还点数，再按预设重新投入
    try:
        player.reset_skills()
    except Exception:
        player.skill_levels = [1] * len(getattr(player, 'skills', []) or [])
        player.skill_awakenings = [None] * len(getattr(player, 'skills', []) or [])
    try:
        player.reset_talents()
    except Exception:
        for tid, lvl in list((getattr(player, 'learned_talents', None) or {}).items()):
            talent = get_talent_by_id(tid)
            if talent:
                player._apply_talent_stat(talent, 0, lvl)
        player.learned_talents = {}

    skill_count = len(getattr(player, 'skills', []) or [])
    if skill_levels:
        fixed_levels = [1] * skill_count
        for i in range(min(skill_count, len(skill_levels))):
            max_lvl = player.get_skill_max_level() if hasattr(player, 'get_skill_max_level') else 5
            fixed_levels[i] = max(1, min(max_lvl, int(skill_levels[i] or 1)))
        player.skill_levels = fixed_levels
    if skill_awakenings:
        fixed_awakenings = [None] * skill_count
        for i in range(min(skill_count, len(skill_awakenings))):
            fixed_awakenings[i] = skill_awakenings[i]
        player.skill_awakenings = fixed_awakenings

    player.learned_talents = {}
    for tid, lvl in learned_talents.items():
        if lvl <= 0:
            continue
        talent = get_talent_by_id(tid)
        if not talent:
            continue
        player.learned_talents[tid] = lvl
        try:
            player._apply_talent_stat(talent, lvl, 0)
        except Exception:
            pass

    player.skill_points = max(0, total_skill_points - needed_skill_points)
    player.talent_points = max(0, total_talent_points - needed_talent_points)
    return True, ""


def load_loadout_preset(player, preset_index):
    """一键切换整套配装：装备、符文、技能与天赋同步生效。"""
    presets = _ensure_loadout_presets(player)
    if not (0 <= preset_index < len(presets)):
        return False, "配装预设编号无效"
    preset = presets[preset_index]
    if not isinstance(preset, dict):
        return False, f"配装预设 {preset_index + 1} 为空，请先保存"

    # 先校验技能/天赋点数是否足够，避免部分切换
    skill_levels = list(preset.get('skill_levels') or [])
    learned_talents = preset.get('learned_talents') or {}
    total_skill = int(getattr(player, 'skill_points', 0) or 0) + _spent_skill_points(player)
    if sum(max(0, int(lvl or 1) - 1) for lvl in skill_levels) > total_skill:
        return False, "技能点不足，无法切换该配装预设"
    total_talent = int(getattr(player, 'talent_points', 0) or 0) + _spent_talent_points(player)
    if sum(max(0, int(v or 0)) for v in learned_talents.values()) > total_talent:
        return False, "天赋点不足，无法切换该配装预设"

    from items import apply_equipment_snapshot
    from runes import apply_rune_snapshot

    equipment = preset.get('equipment') or {}
    if any(equipment.values()):
        ok, msg = apply_equipment_snapshot(player, equipment)
        if not ok:
            return False, msg
    runes = preset.get('runes')
    if isinstance(runes, list):
        ok, msg = apply_rune_snapshot(player, runes)
        if not ok:
            return False, msg
    ok, msg = _apply_skills_and_talents(player, preset)
    if not ok:
        return False, msg
    return True, f"已切换配装预设 {preset_index + 1}（装备/符文/技能/天赋）"
