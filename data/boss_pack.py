"""Wen-M 战斗人物素材包（爱给网）的 BOSS 配置。

素材位于 assets/images/enemies/BOSS/，每张图对应一名 BOSS。
"""

from data.monster_pack import TIER_SETTINGS

# 素材名(去掉 .png) -> (BOSS 名称, 等阶, 流派)
BOSS_PACK_DATA = {
    '20060220100228-1': ('螳刃虫皇', 4, 'generic'),
    '20060220100228-10': ('千手赤魔后', 4, 'demon'),
    '20060220100228-11': ('白枭巨魔', 4, 'giant'),
    '20060220100228-14': ('赤角魔将', 4, 'demon'),
    '20060220100228-17': ('赤翼炎龙', 4, 'dragon'),
    '20060220100228-19': ('黑翼堕骑士', 4, 'demon'),
    '20060220100228-9': ('白骨龙人', 4, 'dragon'),
    '20060220101131-0': ('紫魅魔导师', 4, 'demon'),
    '20060220101131-1': ('炎羽雷鸟', 4, 'dragon'),
    '20060220101131-2': ('蔷薇魔女', 3, 'generic'),
    '20060220101131-4': ('白夜魔女', 3, 'generic'),
    '20060220101131-5': ('渊蛛女皇', 5, 'demon'),
    '20060220101131-7': ('黑铁巨斧魔像', 4, 'giant'),
    '20060220101131-8': ('骸骨魔龙', 5, 'dragon'),
    '20060220101131-9': ('紫翼女武神', 4, 'generic'),
    '20060220101826-0': ('翡翠地龙', 4, 'dragon'),
    '20060220101826-1': ('黄金圣王', 5, 'king'),
    '20060220101826-2': ('紫渊古神', 6, 'demon'),
    '20060220101826-3': ('暗夜魔骑', 4, 'demon'),
    '20060220101826-5': ('棘背巨蜥', 4, 'dragon'),
    '20060220101826-6': ('赤金堕天使', 4, 'demon'),
    '20060220101826-7': ('赤翼魔姬', 4, 'demon'),
    '20060220101826-8': ('圣光炽天使', 5, 'generic'),
    '20060220102522-0': ('紫渊水母神', 5, 'demon'),
    '20060220102522-2': ('幽影死神', 4, 'demon'),
    '20060220102522-4': ('星月魔女', 3, 'generic'),
    '20060220102522-5': ('炎狱魔神', 5, 'demon'),
    '20060220102522-6': ('金甲魔将', 4, 'demon'),
    '20060220102522-7': ('苍翼圣骑士', 4, 'generic'),
}


def normalize_boss_stem(image_name):
    """去掉扩展名，得到 BOSS 配置键。"""
    stem = str(image_name or '')
    if stem.lower().endswith(('.png', '.jpg', '.jpeg', '.bmp')):
        stem = stem.rsplit('.', 1)[0]
    return stem


def get_boss_pack_archetype(image_name):
    entry = BOSS_PACK_DATA.get(normalize_boss_stem(image_name))
    if entry is None:
        return None
    return entry[2]


def build_boss_pack_config(image_name):
    """若素材属于 BOSS 素材包，返回对应 BOSS 配置；否则返回 None。"""
    stem = normalize_boss_stem(image_name)
    entry = BOSS_PACK_DATA.get(stem)
    if entry is None:
        return None
    name, tier, _archetype = entry
    setting = TIER_SETTINGS.get(tier, TIER_SETTINGS[1])
    diff = setting['difficulty']
    return {
        'name': name,
        'max_hp': int(45 + diff * 85),
        'attack': int(7 + diff * 15),
        'defense': int(4 + diff * 8),
        'speed': int(5 + diff * 3),
        'exp_reward': int(38 + diff * 55),
        'gold_reward': int(15 + diff * 30),
        'floor_min': setting['floor_min'],
        'floor_max': 20,
    }
