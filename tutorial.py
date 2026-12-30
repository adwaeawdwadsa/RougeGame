# tutorial.py
"""新手引导系统 - 首次启动时的交互式教程

功能：
1. 首次启动游戏时显示引导教程
2. 分步介绍游戏的核心玩法
3. 支持随时查看帮助文档
"""

import os
import json
from settings import DATA_DIR

# 教程进度保存路径
TUTORIAL_SAVE_PATH = os.path.join(DATA_DIR, 'saves', 'tutorial_progress.json')

# 教程步骤定义
TUTORIAL_STEPS = [
    {
        'id': 'welcome',
        'title': '欢迎来到肉鸽RPG',
        'content': '这是一款回合制RPG游戏。你将扮演勇者，穿越危险的地牢，击败敌人，收集装备，不断变强！',
        'highlight': None,
        'next_text': '开始探索',
    },
    {
        'id': 'explore',
        'title': '探索地牢',
        'content': '使用 [空格键] 探索地牢，每次探索会遇到不同的房间类型：\n• 战斗房间：与敌人战斗\n• 商店房间：购买装备和物品\n• 事件房间：触发随机事件\n• 休息室：恢复HP和MP',
        'highlight': 'explore',
        'next_text': '了解战斗',
    },
    {
        'id': 'battle',
        'title': '战斗系统',
        'content': '战斗是回合制的，行动栏可选择：\n• [S] 技能：普通攻击与职业技能（消耗MP）\n• [D] 防御：回复HP/MP、获得护盾，下次受击减伤并反击，稳住连击\n• [E] 逃跑：确认后逃离战斗（可能失败）\n• [I] 查看敌人  [B] 背包  [Q] 状态\n• 鼠标悬停行动项可高亮，点击直接执行\n\n提示：开局仅解锁4个技能，其余技能随角色升级自动解锁。\n提示：连续攻击积累连击，终结技会消耗连击层数造成高倍伤害。\n提示：战斗中按 [H] 可快速喝药；使用物品/换装会消耗一个回合。',
        'highlight': 'battle',
        'next_text': '了解装备',
    },
    {
        'id': 'equipment',
        'title': '装备系统',
        'content': '击败敌人可以获得装备，按 [E] 打开装备界面：\n• 装备分为：头盔、护甲、护腿、鞋子、武器、项链、戒指\n• 武器只能装备当前职业可用的类型，护甲与饰品不限职业\n• 每件装备有不同的稀有度：普通、优秀、稀有、史诗、传说、神品（红色）\n• 神品武器需在锻造工坊消耗 BOSS 掉落的神品锻造图纸打造\n• 稀有度越高，装备属性越强，词条越多\n• 套装装备可以触发额外效果',
        'highlight': 'equipment',
        'next_text': '了解天赋',
    },
    {
        'id': 'talent',
        'title': '天赋系统',
        'content': '升级可以获得天赋点，按 [T] 打开天赋界面：\n• 天赋分为四个系别：攻击、防御、元素、辅助\n• 每个普通天赋可以升级5级\n• 每系有1个终极天赋（按9或点击卡片），需本系累计投入8点解锁\n• 天赋永久生效，提升你的战斗能力\n• 天赋点有限，请谨慎选择',
        'highlight': 'talent',
        'next_text': '了解商店',
    },
    {
        'id': 'shop',
        'title': '商店系统',
        'content': '按 [M] 打开商店：\n• 普通商店出售武器、防具、饰品、消耗品\n• 按 [Tab] 可切换 普通商店 / 拍卖行 / 黑市商人\n• 拍卖行物品限时上架（剩余战斗次数归零后下架），可竞拍并按回收价出售\n• 黑市商人以HP或MP为代价提供稀有道具与永久强化\n• 按 [R] 刷新商店（消耗金币）',
        'highlight': 'shop',
        'next_text': '了解锻造',
    },
    {
        'id': 'crafting',
        'title': '锻造系统',
        'content': '按 [C] 打开锻造界面：\n• 消耗材料和金币合成新物品\n• 可以强化装备属性\n• 6层以上BOSS低概率掉落神品锻造图纸\n• 击败BOSS必定掉落BOSS精魄，可在锻造工坊打造首领级装备与饰品\n• 在背包按 [G] 可分解非神品装备获得神铸精粹\n• 在锻造工坊「材料合成」中可用神铸精粹合成神品锻造图纸\n• 在锻造工坊消耗图纸、神铸精粹与金币，可打造红色神品武器、护甲或饰品\n• 合成的物品可能附带稀有词条',
        'highlight': 'crafting',
        'next_text': '了解存档',
    },
    {
        'id': 'runes',
        'title': '符文系统',
        'content': '击败怪物有概率掉落符文，BOSS掉率更高，按 [R] 打开符文界面：\n• 符文槽共6个，符文分为6种，对应不同属性加成\n• 装备2/3种不同符文可激活异名共鸣\n• 装备2枚或4枚同名符文可激活该符文的独特共鸣（4枚保留2枚效果并追加进阶效果）\n• 3枚同名同品阶符文可合成更高品阶\n• 多余符文可分解为符文碎片与符文经验：碎片可消耗30个合成新符文，经验可强化符文（最高10级）\n• 史诗/传说/神品符文带有未解锁词条，强化至3/5/7/9级会随机解锁词条',
        'highlight': 'runes',
        'next_text': '了解世界地图',
    },
    {
        'id': 'world_map',
        'title': '世界地图与模式',
        'content': '到达第15层后解锁世界地图，探索时按 [G] 前往各地区刷怪：\n• 不同地区拥有独立敌人、抗性与掉落加成\n• 地区击杀可累积里程碑，获得金币、符文经验与必掉符文\n• 主菜单可选择 无尽模式（无限层数）、每日挑战（固定种子）与混沌模式（敌人附带随机词缀）',
        'highlight': 'world_map',
        'next_text': '了解存档',
    },
    {
        'id': 'save',
        'title': '存档系统',
        'content': '按 [F5] 保存游戏，[F9] 读取存档：\n• 游戏会自动保存\n• 可以保存3个存档位\n• 死亡后可以读取存档重新开始\n• 按 [ESC] 可以打开暂停菜单\n• 无尽/每日/混沌成绩会在战败、通关、返回主菜单或退出时自动记录',
        'highlight': 'save',
        'next_text': '开始冒险',
    },
    {
        'id': 'tips',
        'title': '游戏小贴士',
        'content': '• 低血量时可以选择休息室恢复，或在战斗中按 [H] 快速喝药\n• 收集套装装备触发强力效果\n• 击败BOSS获得丰厚奖励\n• 达成成就记录你的冒险里程碑\n• 转生可以获得永久属性加成，并解锁困难难度、刺客职业、真结局与混沌模式\n\n祝你冒险愉快！',
        'highlight': None,
        'next_text': '开始冒险',
    },
]


def load_tutorial_progress():
    """加载教程进度"""
    if os.path.exists(TUTORIAL_SAVE_PATH):
        try:
            with open(TUTORIAL_SAVE_PATH, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception:
            pass
    return {
        'completed': False,
        'current_step': 0,
        'completed_steps': [],
        'last_time': None,
    }


def save_tutorial_progress(progress):
    """保存教程进度"""
    os.makedirs(os.path.dirname(TUTORIAL_SAVE_PATH), exist_ok=True)
    try:
        with open(TUTORIAL_SAVE_PATH, 'w', encoding='utf-8') as f:
            json.dump(progress, f, ensure_ascii=False, indent=2)
    except Exception:
        pass


def is_first_launch():
    """检查是否是首次启动"""
    progress = load_tutorial_progress()
    return not progress.get('completed', False)


def mark_tutorial_completed():
    """标记教程已完成"""
    import time
    progress = load_tutorial_progress()
    progress['completed'] = True
    progress['completed_steps'] = list(range(len(TUTORIAL_STEPS)))
    progress['last_time'] = time.time()
    save_tutorial_progress(progress)


def get_tutorial_step(step_index):
    """获取指定索引的教程步骤"""
    if 0 <= step_index < len(TUTORIAL_STEPS):
        return TUTORIAL_STEPS[step_index]
    return None


def get_total_steps():
    """获取教程总步骤数"""
    return len(TUTORIAL_STEPS)


# 帮助文档（可随时查看）
HELP_DOCUMENT = {
    'game_controls': {
        'title': '游戏操作',
        'content': '''
[空格键] 探索地牢 / 开始战斗
[1-4] 选择战斗行动
[↑↓←→] 移动光标 / 选择
[Enter] 确认选择
[ESC] 打开菜单 / 返回
[Tab] 切换标签页''',
    },
    'quick_keys': {
        'title': '快捷功能键',
        'content': '''
[E] 装备界面
[I] 背包界面
[T] 天赋界面
[S] 角色状态
[C] 锻造界面
[M] 商店界面
[G] 世界地图(15层解锁)
[R] 符文界面(探索中) / 刷新商店(商店中)
[H] 帮助文档(探索中) / 快捷喝药(战斗中)
[B] 图鉴界面
[A] 成就界面
[F5] 保存游戏
[F9] 读取游戏
[V] 转生系统''',
    },
    'battle_guide': {
        'title': '战斗指南',
        'content': '''
• 行动栏：[S]技能 [D]防御 [E]逃跑 [I]敌人信息 [B]背包 [Q]状态
• 操作：键盘方向键+回车，或鼠标悬停高亮、点击直接执行
• 连击系统：连续攻击积累连击，终结技会消耗连击造成高倍伤害
• 暴击/斩杀：所有伤害技能均可触发暴击与斩杀
• 元素伤害：火/冰/雷/毒/暗影五种元素各有特色（暗影可侵蚀敌人防御）
• 防御：回复5%HP与8%MP，获得8%最大生命护盾、下次受击减伤45%并反击80%攻击力，同时稳住连击不中断
• 快捷喝药：按 [H] 自动使用恢复药水（消耗回合）
• 物品与换装：战斗中在背包使用物品或更换装备会消耗一个回合
• MP不足时无法释放技能且不会浪费回合''',
    },
    'runes_guide': {
        'title': '符文指南',
        'content': '''
• 普通/精英/BOSS均有概率掉落符文，BOSS掉率最高
• 符文槽共6个；符文共6种：赤焰、霜寒、疾风、磐石、灵泉、暗影
• 装备2种不同符文激活2件套共鸣，3种激活3件套共鸣
• 装备2枚同名符文激活该符文的2件独特共鸣；装备4枚同名符文同时激活2件与4件进阶独特共鸣
• 3枚同名同品阶符文可合成更高品阶
• 多余符文可分解为符文碎片与符文经验：碎片可消耗30个合成随机品阶的新符文，经验用于强化已装备或背包中的符文（最高10级）
• 符文共分普通/优秀/稀有/史诗/传说/神品6档，高层与BOSS更易掉高品质
• 史诗/传说/神品符文分别带有2/3/4个未解锁词条槽，强化到3/5/7/9级时随机解锁一个词条并计入属性''',
    },
    'world_map_guide': {
        'title': '世界地图与模式',
        'content': '''
• 到达第15层解锁世界地图，探索时按 [G] 打开
• 地区刷怪不推进主塔层数，可获得额外经验、金币、掉落与符文经验
• 不同地区有独立敌人抗性、元素偏向与精英出现率
• 地区每5次击杀发放金币+符文经验，每10次必掉一枚符文
• 无尽模式：不设层数上限，记录最高层数与最高击杀
• 每日挑战：每日固定种子，比拼分数
• 混沌模式：每层触发随机事件，敌人附带随机词缀，奖励更高''',
    },
    'equipment_guide': {
        'title': '装备指南',
        'content': '''
• 稀有度：普通(白) → 优秀(绿) → 稀有(蓝) → 史诗(紫) → 传说(金) → 神品(红)
• 武器限制：只能装备当前职业可用的武器，护甲与饰品不限职业
• 词条：稀有度越高，词条数量越多
• 套装：集齐套装件数触发额外效果
• 对比：装备时会显示与当前装备的属性对比''',
    },
    'rebirth_guide': {
        'title': '转生系统',
        'content': '''
• 到达第9层后可转生（按 [V] 打开转生界面）
• 转生会重置本局进度，但保留累计转生次数与转生点数
• 转生点可购买永久增益（生命/攻击/防御/金币/经验等）
• 1次转生解锁困难难度
• 2次转生解锁刺客职业
• 3次转生解锁真结局（击败15层及以上BOSS触发）
• 5次转生解锁混沌模式''',
    },
    'tips': {
        'title': '游戏技巧',
        'content': '''
• 低血量时优先选择休息室，战斗中可按 [H] 快速喝药
• 收集同套装装备触发强力效果
• 升级获得天赋点，谨慎分配
• 商店有稀有装备，多刷新几次；拍卖行物品限时下架
• 符文槽共6个，可合成、强化与分解；分解获得碎片与经验，30碎片可合成新符文；2/3种不同符文激活异名共鸣，2/4枚同名符文激活独特共鸣；史诗以上符文强化可随机解锁词条
• 15层后可在世界地图刷地区获取符文与稀有掉落
• 击败BOSS获得丰厚奖励
• 达成成就记录你的冒险里程碑
• 转生可解锁困难难度、刺客职业、真结局与混沌模式''',
    },
}


def get_help_document(section):
    """获取帮助文档的指定部分"""
    return HELP_DOCUMENT.get(section, None)


def get_all_help_sections():
    """获取所有帮助文档章节"""
    return [(key, doc['title']) for key, doc in HELP_DOCUMENT.items()]
