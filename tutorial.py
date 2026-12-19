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
        'content': '战斗是回合制的，你可以选择：\n• [1] 攻击：普通攻击敌人\n• [2] 技能：使用职业技能（消耗MP）\n• [3] 道具：使用消耗品\n• [4] 逃跑：逃离战斗（可能失败）\n\n提示：开局仅解锁4个技能，其余技能随角色升级自动解锁（2/4/6/8/10/12级）。\n提示：连击可以增加伤害！连续攻击3次以上会有伤害加成。',
        'highlight': 'battle',
        'next_text': '了解装备',
    },
    {
        'id': 'equipment',
        'title': '装备系统',
        'content': '击败敌人可以获得装备，按 [E] 打开装备界面：\n• 装备分为：头盔、护甲、护腿、鞋子、武器、项链、戒指\n• 武器只能装备当前职业可用的类型，护甲与饰品不限职业\n• 每件装备有不同的稀有度：普通、优秀、稀有、史诗、传说\n• 稀有度越高，装备属性越强，词条越多\n• 套装装备可以触发额外效果',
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
        'content': '按 [M] 打开商店：\n• 商店出售武器、防具、饰品、消耗品\n• 使用 [Tab] 切换分类筛选\n• 按 [R] 刷新商店（消耗500金币）\n• 商店会根据你的等级提供合适的商品',
        'highlight': 'shop',
        'next_text': '了解锻造',
    },
    {
        'id': 'crafting',
        'title': '锻造系统',
        'content': '按 [C] 打开锻造界面：\n• 消耗材料和金币合成新物品\n• 可以强化装备属性\n• 合成的物品可能附带稀有词条',
        'highlight': 'crafting',
        'next_text': '了解存档',
    },
    {
        'id': 'save',
        'title': '存档系统',
        'content': '按 [F5] 保存游戏，[F9] 读取存档：\n• 游戏会自动保存\n• 可以保存3个存档位\n• 死亡后可以读取存档重新开始\n• 按 [ESC] 可以打开暂停菜单',
        'highlight': 'save',
        'next_text': '开始冒险',
    },
    {
        'id': 'tips',
        'title': '游戏小贴士',
        'content': '• 低血量时可以选择休息室恢复\n• 收集套装装备触发强力效果\n• 击败BOSS获得丰厚奖励\n• 达成成就记录你的冒险里程碑\n• 转生可以获得永久属性加成，并解锁困难难度、刺客职业、真结局与混沌模式\n\n祝你冒险愉快！',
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
[H] 帮助文档
[B] 图鉴界面
[A] 成就界面
[F5] 保存游戏
[F9] 读取游戏
[R] 刷新商店
[V] 转生系统''',
    },
    'battle_guide': {
        'title': '战斗指南',
        'content': '''
• 连击系统：连续攻击3次以上有伤害加成
• 暴击机制：暴击造成1.5倍伤害（可通过天赋提升）
• 元素伤害：火/冰/雷/毒/暗影五种元素各有特色（暗影可侵蚀敌人防御）
• 逃跑：有几率成功逃离战斗
• 技能：每个职业有独特的技能''',
    },
    'equipment_guide': {
        'title': '装备指南',
        'content': '''
• 稀有度：普通(白) → 优秀(绿) → 稀有(蓝) → 史诗(紫) → 传说(金)
• 武器限制：只能装备当前职业可用的武器，护甲与饰品不限职业
• 词条：稀有度越高，词条数量越多
• 套装：集齐套装件数触发额外效果
• 对比：装备时会显示与当前装备的属性对比''',
    },
    'tips': {
        'title': '游戏技巧',
        'content': '''
• 低血量时优先选择休息室
• 收集同套装装备触发强力效果
• 升级获得天赋点，谨慎分配
• 商店有稀有装备，多刷新几次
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
