# 🎮 肉鸽RPG (RogueGame)

> 基于 Python + Pygame 开发的回合制 Roguelike 角色扮演游戏

<div align="center">

![Python](https://img.shields.io/badge/Python-3.8+-blue)
![Pygame](https://img.shields.io/badge/Pygame-2.x-green)
![License](https://img.shields.io/badge/License-MIT-yellow)
![Status](https://img.shields.io/badge/Status-Active-success)

**穿越危险地牢 · 收集传奇装备 · 解锁永久强化 · 挑战无尽轮回**

[游戏Wiki](https://github.com/adwaeawdwadsa/RougeGame/wiki) · [报告Bug](https://github.com/adwaeawdwadsa/RougeGame/issues)

</div>

---

## ✨ 游戏特色

### 🎯 6 大职业系统

| 职业 | 图标 | 定位 | 核心机制 |
|:----:|:----:|:----:|:--------:|
| **战士** | ⚔ | 近战坦克 | 高血量、高防御、连击爆发 |
| **法师** | 🧙 | 元素输出 | 四系元素魔法、范围伤害 |
| **弓箭手** | 🏹 | 敏捷射手 | 高速度、暴击流、多段射击 |
| **牧师** | ✝ | 元素治疗 | 圣光雷电/火焰/冰霜技能、护盾、治疗、净化 |
| **死灵法师** | 💀 | 召唤控制 | 持续毒伤、吸血、减益 |
| **刺客** | 🗡 | 爆发刺杀 | 高暴击、高暴击伤害、高闪避（需 2 次转生解锁） |

每个职业拥有 **10 个专属技能**，包含普通攻击、连击终结技、Buff/Debuff、护盾、治疗等多种类型。开局仅解锁前 4 个技能，其余 6 个技能随角色升级自动解锁（分别在 2/4/6/8/10/12 级解锁）。
武器只能装备当前职业可用的类型（护甲与饰品不限职业），法典仅限法师/牧师/死灵法师使用。

### ⚔️ 回合制战斗系统

- **连击系统**：连续攻击叠加伤害倍率（最高 2.0x，15 连击）
- **元素伤害**：🔥火焰 / ❄️冰霜 / ⚡雷电 / ☠️剧毒，触发特定效果
- **状态效果**：中毒掉血、眩晕跳过回合、护盾吸收伤害、Buff/Debuff
- **暴击机制**：暴击率 + 暴击伤害倍率
- **吸血 & 反伤**：造成伤害回复 HP，受击反弹伤害

### 🏰 16 种房间类型

```
⚔ 战斗房间  💀 精英战斗  🛒 商店房间  ❓ 事件房间
🛏 休息室    🎁 宝箱房间  🔨 锻造室    📚 图书馆
🏠 旅馆     🏟 竞技场    ⛩ 祭坛     🗝 隐秘房间
🎯 训练场   🧪 隐藏实验室 👑 王者宝库 👹 BOSS房间
```

### 🛡️ 装备与词缀系统

- **7 种装备槽位**：头盔、护甲、护腿、鞋子、武器、项链、戒指
- **5 档稀有度**：普通 → 优秀 → 稀有 → 史诗 → 传说
- **随机词缀**：装备类型专属词条 + 稀有度限制的高级词条
- **套装效果**：集齐套装触发额外加成
- **装备对比**：实时显示属性增减，颜色区分

### 🌳 天赋树

4 系天赋分支（攻击 / 防御 / 元素 / 辅助），每个普通天赋可升级 5 级，永久生效。
每系另设 1 个**终极天赋**（快捷键 `9` 或点击卡片）：需在该系普通天赋累计投入 8 点后方可解锁，提供强力的多属性加成，形成专精路线取舍。

### 🔄 转生系统

通关后可转生重置等级，获得 **转生点** 购买 10 种永久增益：
永恒之力、永恒之盾、永恒生命、永恒魔力、永恒迅捷、永恒财富、永恒智慧、永恒锋锐、永恒汲取、传承遗产。

转生次数还会解锁新内容：
- **1 次转生**：设置中解锁「困难」难度
- **2 次转生**：职业选择解锁「刺客」
- **3 次转生**：击败第 15 层及以上 BOSS 触发「真结局」
- **5 次转生**：主菜单解锁「混沌模式」（每层随机事件 + 敌人随机词缀）

### 🎮 游戏模式

- **普通模式**：标准地牢冒险，第 15 层击败 BOSS 触发结局
- **无尽模式**：敌人无限增强，挑战最高层数
- **每日挑战**：每日固定种子，与同日玩家使用相同地图与敌人
- **混沌模式**：5 次转生解锁，每层先触发随机事件，敌人附带随机词缀（更高经验/金币）

### 🎲 随机事件

事件房间触发多种随机事件，提供多选项择，影响角色成长。

### 🏆 成就系统

跨存档全局成就追踪，记录击杀、探索、装备、战斗与转生里程碑。

### 📖 新手引导

首次启动自动进入 9 步交互式教程，随时按 `H` 查看帮助文档。

---

## 🎮 操作说明

| 按键 | 功能 |
|:----:|:----:|
| `空格` | 探索地牢 / 选择行动 |
| `1`-`4` | 战斗中选择 攻击/技能/道具/逃跑 |
| `E` | 装备界面（ESC 关闭） |
| `I` | 背包界面 |
| `T` | 天赋界面 |
| `H` | 帮助 |
| `M` | 商店 |
| `C` | 锻造界面 |
| `S` | 玩家状态 |
| `B` | 图鉴界面 |
| `A` | 成就界面 |
| `V` | 转生系统 |
| `F5` / `F9` | 保存 / 读取存档 |
| `Tab` | 切换分类 |
| `R` | 刷新商店 |
| `ESC` | 暂停菜单 |
| `滚轮` | 滚动列表 |

---

## 🚀 快速开始

### 环境要求

- Python 3.8+
- Pygame 2.x

### 安装运行

```bash
# 克隆仓库
git clone https://github.com/adwaeawdwadsa/RougeGame.git
cd RougeGame

# 安装依赖
pip install -r requirements.txt

# 运行游戏
python main.py
```

### 运行测试

测试使用标准库 `unittest`，无需额外依赖；`tests/helpers.py` 会自动设置 `SDL_VIDEODRIVER=dummy` 与 `SDL_AUDIODRIVER=dummy` 进入无头模式：

```bash
py -m unittest discover -s tests -v
```

### 打包发行

```bash
# 使用 PyInstaller 打包
pyinstaller 肉鸽RPG.spec

# 使用一键构建脚本（Windows）
do_build.bat
```

---

## 📁 项目结构

```
RougeGame/
├── main.py              # 游戏入口
├── settings.py          # 全局配置
├── game_state.py        # 游戏状态管理
├── character.py         # 敌人生成与难度曲线
├── combat.py            # 战斗系统
├── combat_loop.py       # 战斗循环
├── items.py             # 物品与装备定义
├── affixes.py           # 词缀系统
├── talents.py           # 天赋系统
├── events.py            # 事件系统
├── room_system.py       # 房间生成系统
├── crafting.py          # 锻造合成
├── auction.py           # 拍卖行
├── rebirth.py           # 转生系统（解锁内容与真结局判定）
├── game_modes.py        # 游戏模式（普通/无尽/每日/混沌）与模式记录
├── achievements.py      # 成就系统
├── bestiary.py          # 图鉴系统
├── tutorial.py          # 新手引导
├── random_events.py     # 随机事件
├── action_dispatch.py   # 事件分发
├── save_manager.py      # 存档管理
├── resources.py         # 资源加载
├── set_effects.py       # 套装效果
├── utils.py             # 工具函数
├── data/
│   ├── classes.py       # 职业数据
│   ├── enemies.py       # 敌人数据
│   └── talents_data.py  # 天赋数据
├── ui/
│   ├── menu_ui.py       # 主菜单界面
│   ├── game_ui.py       # 游戏主界面
│   ├── battle_ui.py     # 战斗界面
│   ├── inventory_ui.py  # 背包/装备界面
│   └── progress_ui.py   # 状态/天赋界面
├── config/              # 配置文件
├── saves/               # 存档目录
├── assets/              # 资源文件
├── tests/               # 无头自动化测试（unittest）
├── docs/                # 文档
├── wiki/                # Wiki 文档
└── requirements.txt     # 依赖声明
```

---

## 🛠️ 技术架构

```
┌─────────────────────────────────────────────────┐
│                   UI Layer                       │
│  menu_ui · game_ui · battle_ui · inventory_ui    │
├─────────────────────────────────────────────────┤
│              Game Logic Layer                    │
│  combat · items · talents · affixes · crafting   │
│  rebirth · achievements · events · room_system   │
├─────────────────────────────────────────────────┤
│              Data & State Layer                  │
│  game_state · save_manager · tutorial            │
├─────────────────────────────────────────────────┤
│              Resource Layer                      │
│  resources · settings · utils                    │
└─────────────────────────────────────────────────┘
```

---

## 📊 核心数据

- **职业数量**：6 个（刺客需 2 次转生解锁）
- **技能总数**：60 个（每职业 10 个）
- **房间类型**：16 种
- **装备槽位**：7 种
- **稀有度等级**：5 档
- **游戏模式**：普通 / 无尽 / 每日挑战 / 混沌
- **转生增益**：10 种；转生解锁内容：4 项
- **天赋分支**：4 系（攻击 / 防御 / 元素 / 辅助）
- **成就数量**：持续更新中

---

## 🤝 贡献指南

1. Fork 本仓库
2. 创建特性分支 (`git checkout -b feature/amazing-feature`)
3. 提交更改 (`git commit -m 'feat: add amazing feature'`)
4. 推送到分支 (`git push origin feature/amazing-feature`)
5. 创建 Pull Request

---

## 📝 版本历史

### 近期更新
- 新增第 6 职业「刺客」（2 次转生解锁）与职业专属装备
- 转生解锁体系：1 转困难难度、3 转真结局（15 层 BOSS）、5 转混沌模式
- 混沌模式：每层随机事件 + 敌人随机词缀
- 职业武器限制与掉落偏向当前职业；开局按职业发放初始装备
- 牧师技能组重做：加入雷电/火焰/冰霜元素技能
- 怪物成长曲线、类型修正与 BOSS 强度重做，并二次强化基础属性/楼层倍率/精英与困难难度，提升整体挑战性
- 平衡性优化：技能伤害接入暴击/斩杀乘区，怪物防御改用独立缓成长曲线，调整 BOSS 攻击基准与各职业技能倍率
- 新增暗影元素：死灵法师全技能/初始武器/职业专属装备接入暗影伤害，配套暗影精通天赋、暗影词条与暗影套装

### v1.0.0
- 完整的回合制 Roguelike 游戏框架
- 装备词缀系统
- 转生 & 成就系统
- 新手引导教程

---

## 📄 开源协议

本项目基于 [MIT License](LICENSE) 开源。

---

<div align="center">

**Made with ❤️ using Python & Pygame**

[⬆ 返回顶部](#-肉鸽rpg-rougegame)

</div>
