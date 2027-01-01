# 肉鸽RPG - Code Wiki 文档

## 目录

1. [项目概述](#项目概述)
2. [项目架构](#项目架构)
3. [主要模块说明](#主要模块说明)
4. [关键类与函数](#关键类与函数)
5. [游戏状态机](#游戏状态机)
6. [UI系统](#ui系统)
7. [战斗系统](#战斗系统)
8. [物品与装备系统](#物品与装备系统)
9. [角色系统](#角色系统)
10. [资源管理](#资源管理)
11. [配置与设置](#配置与设置)
12. [依赖关系图](#依赖关系图)
13. [项目运行方式](#项目运行方式)
14. [开发规范与注意事项](#开发规范与注意事项)

---

## 项目概述

**项目名称**: 肉鸽RPG (Roguelike RPG)

**开发语言**: Python

**游戏引擎**: Pygame

**项目类型**: 2D 回合制肉鸽RPG游戏

**核心功能**:
- 多职业选择系统（战士、法师、弓箭手、牧师、死灵法师、刺客）与职业进阶系统
- 回合制战斗系统
- 星轨先知 NPC 对话与星辉占卜系统
- 装备系统（头盔、护甲、护腿、鞋子、武器、项链、戒指；武器受职业限制）
- 背包与物品系统
- 商店、锻造、拍卖行与随机事件
- 地下城层级探索（16 种房间）与多种游戏模式（普通 / 无尽 / 每日挑战 / 混沌）
- 敌人自动生成与 AI 系统（类型修正、特殊技能、BOSS 专属 AI、混沌词缀）
- 转生系统（永久增益 + 1/2/3/5 次转生解锁内容）与多结局（普通 / 真结局）
- 属性面板、装备界面、图鉴、成就与新手引导
- 联机合作（最多 4 人）、主机权威服务器、回合倒计时与断线重连、无头专用服务端
- 玩家战力评估系统（敌人按队伍战力与层数预期动态缩放）

> 文档同步日期：2027-01-01。新增系统详见下方“近期系统更新”与 [Wiki 更新日志](wiki/更新日志.md)。

---

## 近期系统更新（2026-12-31 ~ 2027-01-01）

- **联机完整化**（`net/protocol.py` / `net/sync.py` / `net/server.py` / `net/client.py` / `multiplayer_session.py` / `ui/multiplayer_ui.py` / `game_commands.py` / `action_dispatch.py`）：主机权威命令通道覆盖探索、房间、事件、战斗、背包、商店、锻造、符文、占卜、转生与结局；独立多玩家角色（`GameState.players`、`actor_id` 隔离）与合作回合制战斗；宝箱/事件共享奖励发放全队；牧师治疗可选队友；本地界面状态与客机隔离；成就/图鉴随快照同步。
- **大厅与社交**：房主踢人、房间密码、复制房间码、成员延迟/准备状态、大厅聊天与快捷短语；联机聊天框（探索 `Enter`/`T`、战斗 `T`，支持输入法候选栏）；暂停菜单玩家列表与金币/装备/符文赠送。
- **回合倒计时与断线重连**：`GameServer` 新增 `turn_time_limit`（默认 30s）、超时自动普攻/残血防御与连续超时计数，`mp_turn_deadline/mp_turn_actor_id` 随快照同步；`GameClient` 断线后 60 秒退避重连并恢复状态。
- **增量同步**（`net/sync.py` / `net/server.py` / `net/client.py`）：递归快照差异补丁、`zlib+base64` 压缩、20ms 合并节流、无变化 `unchanged` 消息；客户端自动应用补丁并在基础序号不一致时请求完整快照。
- **无头专用服务端**（`dedicated_server.py`）：`--host/--port/--room-code/--password/--max-players/--turn-time-limit/--no-auto-start`；无 pygame 运行；房主掉线转移、踢人、改密码、重连令牌、最后一人离开自动重置大厅；联机存档 `mp_save`/`mp_load` 写入服务端 `saves/multiplayer/` 3 槽位，读档按 `actor_id` 重绑定存档角色并清理未接管角色。
- **保存服务器**（`mp_servers.py`）：加入房间表单「保存服务器」（`F5`）最多保存 5 条记录到 `config/mp_servers.json`，进入表单自动填充，大厅提供「快速加入（上次服务器）」。
- **玩家战力评估系统**（`character.py` / `game_state.py`）：`calculate_player_combat_power`、`calculate_party_combat_power`、`get_expected_power_for_floor`、`get_player_power_scale`、`get_power_rating`；预期战力按实测中位数拟合 `1300×层数^0.75`；`create_enemy_by_config`/`get_boss_enemy` 接收 `party`，按 `战力比^0.7` 缩放敌人（生命 ×s、攻击 ×s^0.8、防御 ×s^0.4、速度 ×s^0.3，奖励 ×1+(s-1)×0.5 上限 +120%；普通封顶 ×3.0、BOSS ×2.6，下限 ×0.88）；新增 `calculate_enemy_combat_power()` 计算敌方战力；`game_state._log_power_evaluation()` 输出「我方战力 / 敌方战力」日志，角色详细属性新增「战力评估」。
- **联机合作阵亡规则**（`game_state.py` / `combat.py` / `game_commands.py` / `net/server.py` / `ui/battle_ui.py`）：`ensure_alive_current_actor()` 在敌人回合结束、战斗命令校验前、回合倒计时刷新/超时检查时兜底推进回合；`revive_fallen_allies(0.3)` 在战斗胜利与逃跑后扶起阵亡队友（恢复 30% 最大生命、清除负面状态）；阵亡玩家顶栏提示等待扶起。
- **其他修复**：专用服单人房背包/商店命令因 `_is_multiplayer` 判定失效；`craft_execute` 未携带客户端分类/索引导致首领锻造错给药品；读档后房主重连令牌失效与离开不移除角色；玩家离开后重新加入提示「游戏已经开始」。
- **元素反应统一结算**（`character.py`）：`_skill_element_hits` 返回逐元素实际伤害，覆盖元素技能、`physical`、`multi_hit`、`drain`、`debuff_damage`、`poison_damage`；`_build_skill_reaction_hits`/`_skill_reaction_bonus` 汇总技能主元素、显式 `element` 与装备元素附伤；`_apply_element_procs` 在反应结算后统一触发冰冻/麻痹/暗蚀，避免同一次攻击自触发反应；普攻与全部技能分支统一走「元素附伤 → 元素反应 → 元素状态触发」。
- **怪物元素系统**（`character.py` / `game_state.py` / `ui/battle_ui.py`）：`ENEMY_ELEMENTS` 定义五元素，`ENEMY_ELEMENT_ATTACK_RATIO=0.15`；`assign_enemy_elements` 为普通怪随机分配 1 个、精英 2 个、BOSS 2-3 个互不重复元素；`Enemy._deal_attack_damage` 在物理伤害后按每个元素附加 15% 攻击伤害的元素附伤，受玩家 `get_element_resist` 减免；普通/特殊/BOSS 技能统一走该入口；战斗日志与敌人信息面板展示敌人元素，联机快照随 `Enemy.__dict__` 自动同步 `elements`。
- **地区专属内容**（`world_map.py` / `random_events.py` / `items.py` / `game_state.py` / `ui/map_ui.py`）：每个地区 3-5 种专属普通怪与地区主题元素绑定（精英为地区双元素），每地区 6 个地区专属事件（探索 30% 概率触发），累计击杀每 10 只触发地区首领（掉落地区史诗套装部件/主题符文/材料）；新增地区声望（击杀/事件/首领获取）、地区材料与地区兑换界面（世界地图按 R 或点击「地区兑换」，消耗声望+材料兑换套装装备/符文/补给）；玩家地区声望与首领击败记录、地区首领待挑战状态随存档与联机快照同步。
- **局内遗物 / 深渊契约**（`relics.py` / `character.py` / `combat.py` / `items.py` / `game_state.py` / `random_events.py` / `save_manager.py` / `ui/progress_ui.py`）：新增 30 件仅在当前局生效的遗物/契约，每局最多携带 5 件（`MAX_RELICS`），已拥有不可重复获取、栏位已满时掉落自动转化为金币；效果以规则改变为主，包括连击上限 +3 与回合扣血、每场首次致命免死、元素反应 +40%/受元素伤 +15%、药水强化/低血自动药水、商店 -30% 但无法逃跑、玻璃大炮、吸血/治疗取舍、荆棘/闪避、暴击/斩杀、MP 消耗、技能/普攻、元素专精、毒伤、目标类型、金币/经验/掉落/符文掉率、攻击/防御、主塔/地区、战后回复等；精英 25% 概率、BOSS 必定掉落，随机事件「遗物祭坛」与地区探索事件也可获得；`player.relics` 随存档与联机快照同步，详细属性面板新增「遗物/契约」总览列。
- **测试**：新增联机大厅/聊天/赠送/存档/同步/重连/专用服、战力评估、元素反应、怪物元素、联机快照元素兼容、地区专属内容、局内遗物/契约、合作阵亡回合、锻造与背包等测试，全量 **504 项全部通过**。

---

## 近期系统更新（2026-12-30）

- **职业进阶**（`data/classes.py` / `character.py` / `ui/class_ui.py`）：新增 `ADVANCED_CLASSES`、`CLASS_ADVANCEMENT_MIN_LEVEL/FLOOR`；角色 Lv.10 且抵达第 10 层后可按 `J` 进阶为专属高阶职业，获得五维加成、`_class_` 被动强化、技能点/天赋点奖励；`class_advanced` / `class_display_name` 随存档保存，旧存档默认未进阶。
- **星轨先知 NPC**（`npc_system.py` / `ui/npc_ui.py`）：村庄顶部 NPC 使用 `063_card_0.png`，提供动态星轨预言与三牌星辉占卜；6 种祝福通过 Player 的 `_blessing_` 百分比通道生效，持续 3 场战斗，胜利后 `tick_npc_blessing()` 递减并对称清除；`npc_blessing` 随存档保存。
- **成就重置**（`achievements.py` / `game_state.py`）：`select_class()` 开始新游戏时调用 `AchievementManager.reset()`，清空进度/解锁/待弹通知并删除旧 `.bak`；成就改为每局独立。
- **UI 与素材适配**（`resources.py` / `ui/__init__.py` 等）：`scale_contain()` + `blit_contained()` 统一立绘/图标等比缩放；`_scale_cover()` 统一背景 cover；清理未使用角色/技能素材与废弃 UI 加载，装备/背包槽共享纹理；13 张物品图标补边为正方形画布。
- **装备/符文便捷操作**（`items.py` / `runes.py` / `ui/inventory_ui.py` / `ui/rune_ui.py`）：装备/符文词条重铸、各 2 套预设、背包批量出售/分解及二次确认，状态完整持久化。
- **联机前置解耦**（`game_commands.py` / `game_clock.py` / `game_state.py`）：新增 `CommandResult` 与 `apply_command(game_state, command, actor_id)` 纯逻辑命令层，`action_dispatch` 核心玩法处理器改为生成命令并播放表现；`GameState` 支持注入独立 `EventSystem`/随机源，`Player`/`Enemy` 绑定对局上下文，解除全局单例硬依赖；核心模块支持无 pygame 导入。
- **网络同步层**（`net/protocol.py` / `net/sync.py` / `net/server.py` / `net/client.py`）：实现 TCP 长度前缀 JSON 帧、`GameServer` 主机权威命令执行与快照广播、`GameClient` 命令等待/快照应用/心跳/重连；当前远程命令默认共享 `player` 行动者，独立多人角色模型待下一步。
- **独立多玩家角色与联机入口**（`game_state.py` / `game_commands.py` / `combat.py` / `multiplayer_session.py` / `ui/multiplayer_ui.py`）：`GameState.players` 多角色隔离、actor_id 命令切换、合作回合顺序与敌人选目标；主菜单新增联机大厅/加入表单/等待大厅，服务器为每个客户端创建独立角色并同步。
- **全队战利品与战斗队伍面板**（`game_state.py` / `ui/battle_ui.py`）：`_loot_recipients/_next_loot_recipient/_grant_item_to_party` 实现全队经验金币共享、装备/符文轮询分配；`draw_party_panel()` 在战斗底部绘制所有队友头像/HP 条并高亮当前行动者。
- **测试**：新增素材适配、职业进阶、NPC 系统、成就重置、核心解耦、网络同步、多玩家角色、全队战利品与 UI 布局回归测试，全量 337 项通过。

---

## 近期系统更新（2026-12 前期）

- **职业数据**：`data/classes.py` 现包含 6 个职业（含 `assassin`，2 次转生解锁）与 `ELEMENT_CONFIG` / `SKILL_ICON_IDS`；牧师技能组已改为元素输出+治疗辅助（雷电/火焰/冰霜）；技能伤害统一接入暴击/斩杀乘区，并按职业平衡调整倍率（补强牧师/死灵，收敛刺客多段与部分终结技）。新增**暗影元素**（`shadow`，伤害 ×1.10 + 30% 概率暗蚀降防 20% 2 回合），死灵法师全技能/初始武器/职业专属装备接入暗影，元素池、词条、暗影套装、暗影精通天赋、抗性宝石、商店/掉落偏好与 UI 均支持暗影。
- **转生解锁**（`rebirth.py`）：1 次困难难度、2 次刺客、3 次真结局、5 次混沌模式；`REBIRTH_MIN_FLOOR = 15`，`ENDING_FLOOR = 15`。
- **游戏模式**（`game_modes.py`）：`normal / endless / daily / chaos`；混沌模式每层随机事件 + 敌人随机词缀（狂暴/巨躯/铁壁/迅捷/再生/嗜血/剧毒），未解锁自动回退普通模式。
- **装备**（`items.py`）：`CLASS_WEAPON_SUBTYPES` 职业武器限制、`get_equip_allowed_classes`、`generate_starter_equipment` 初始装备、掉落偏向当前职业、刺客职业专属装备。
- **怪物**（`character.py`）：基础属性公式强化（`HP 45+85d / 攻击 7+15d / 防御 4+8d`）、线性楼层倍率（`1 + 0.72×(层数-1)`，20 层后 +0.40）、防御独立缓成长曲线（`1 + 0.18×(层数-1)`，20 层后 +0.10）、奖励独立倍率（`1 + 0.20×(层数-1)`）、类型修正真正生效、BOSS 属性基准/软上限（HP 330~500、攻击 44~58、防御 30~36；BOSS 防御走独立倍率 ×1.15）、等级压制补偿、普通敌人特殊技能（1.6 倍重击）、普通敌人池排除 BOSS 模板；精英怪属性 ×1.6/×1.45/×1.35，困难难度敌人倍率 1.40。
- **结局**：`game_state._trigger_ending()` / `ui/menu_ui.py draw_ending()`，触发 `EventType.ENDING_REACHED`。

---

## 项目架构

### 整体架构图

```
main.py (入口)
    │
    ├── game_state.py (游戏状态管理)
    │       ├── character.py (角色系统)
    │       ├── items.py (物品系统)
    │       └── combat.py (战斗系统)
    │
    ├── ui/ (UI渲染包)
    │       ├── resources.py (资源管理)
    │       └── utils.py (工具函数)
    │
    ├── settings.py (配置常量)
    └── events.py (事件系统)
```

### 目录结构

```
e:\pygame\
├── main.py                  # 游戏主入口，事件循环与主逻辑
├── game_state.py            # 游戏全局状态管理
├── character.py             # 角色类（玩家、敌人、职业配置）
├── items.py                 # 物品系统（道具、装备、商店）
├── combat.py                # 战斗系统
├── relics.py                # 局内遗物 / 深渊契约系统
├── world_map.py             # 世界地图与地区专属内容
├── random_events.py         # 随机事件系统
├── rebirth.py               # 转生系统
├── game_modes.py            # 游戏模式（普通/无尽/每日/混沌）
├── ui/                      # UI渲染包（__init__/menu/game/battle/inventory/progress）
├── resources.py             # 资源管理器（图片、动画）
├── settings.py              # 游戏配置常量
├── utils.py                 # 工具函数库
├── events.py                # 事件系统
├── tests/                   # 无头自动化测试（unittest）
├── config/
│   └── settings.json        # 用户设置配置文件
└── assets/
    └── images/
        ├── characters/      # 角色图片资源
        ├── enemies/         # 敌人图片资源
        ├── items/           # 物品图标资源（BMP/PNG）
        └── ui/              # UI界面资源（按用途分类存放）
            ├── buttons/     # 按钮贴图（旧版棕金按钮、btn_gold_rect 三态等）
            ├── cursors/     # 鼠标指针素材（1_爱给网_aigei_com.tga）
            ├── frames/      # 边框贴图（旧版，已归档）
            ├── icons/       # 标题/入口/菜单图标与程序图标（icon.png/icon.ico）
            ├── panels/      # 面板背景贴图（旧版，已归档）
            ├── skills/      # 技能图标（{id}.png）
            └── slots/       # 格位背景贴图（旧版，已归档）
```

---

## 主要模块说明

### 1. main.py - 主入口模块

**文件路径**: [main.py](file:///f:/pygame/main.py)

**职责**:
- 游戏程序入口，初始化Pygame
- 主事件循环处理
- 输入事件分发（键盘、鼠标）
- 游戏状态切换控制
- 帧率控制与渲染调用

**关键函数**:
- `main()` - 主函数，游戏入口
- `create_screen()` - 根据设置创建游戏窗口
- `apply_volume_settings()` - 应用音量设置

### 2. game_state.py - 游戏状态模块

**文件路径**: [game_state.py](file:///f:/pygame/game_state.py)

**职责**:
- 管理游戏全局状态
- 玩家数据、战斗状态、UI状态的集中管理
- 战斗开始/结束逻辑
- 商店与背包状态管理
- 日志系统

**关键类**: `GameState`

### 3. character.py - 角色系统模块

**文件路径**: [character.py](file:///f:/pygame/character.py)

**职责**:
- 角色基类定义
- 玩家类与敌人类实现
- 职业配置数据（CLASSES字典）
- 敌人配置自动发现与生成
- 技能系统
- 升级与经验系统

**关键类**: `Character`, `Player`, `Enemy`

### 4. items.py - 物品系统模块

**文件路径**: [items.py](file:///f:/pygame/items.py)

**职责**:
- 物品数据定义（ITEMS字典）
- 物品类型与稀有度配置
- 装备槽位定义
- 物品使用、装备、卸下功能
- 随机物品生成
- 商店物品生成
- 战斗掉落系统
- 物品图标自动发现（`data/` 与 `assets/` 目录扫描）

**关键函数**: `use_item()`, `equip_item()`, `unequip_item()`, `create_item_instance()`, `generate_shop_inventory()`, `drop_random_item()`

### 5. ui/ - UI渲染包

**文件路径**: [ui/__init__.py](file:///e:/pygame/ui/__init__.py)

**职责**:
- 所有游戏界面的绘制渲染
- UI元素布局与计算
- 按钮碰撞检测与注册
- 响应式布局（窗口大小自适应）

**关键类**: `UIRenderer`（拆分为 `menu_ui.py` / `game_ui.py` / `battle_ui.py` / `inventory_ui.py` / `progress_ui.py`）

### 6. combat.py - 战斗系统模块

**文件路径**: [combat.py](file:///f:/pygame/combat.py)

**职责**:
- 回合制战斗逻辑
- 玩家行动处理
- 敌人AI行动处理
- 战斗结果判定

**关键类**: `CombatSystem`

### 7. resources.py - 资源管理模块

**文件路径**: [resources.py](file:///f:/pygame/resources.py)

**职责**:
- 图片资源加载与缓存
- 角色动画帧管理
- 敌人图片加载
- 物品图标加载
- 智能图片分割（轮廓检测）

**关键类**: `ResourceManager`

### 8. settings.py - 配置常量模块

**文件路径**: [settings.py](file:///f:/pygame/settings.py)

**职责**:
- 游戏常量定义
- 窗口设置
- 颜色配置
- UI布局比例
- 字体配置
- 资源路径定义
- 默认游戏设置

### 9. utils.py - 工具函数模块

**文件路径**: [utils.py](file:///f:/pygame/utils.py)

**职责**:
- 中文字体加载
- 文本换行处理
- 血条/蓝条绘制
- 随机数工具
- 数值范围限制
- 设置保存/加载/重置

### 10. events.py - 事件系统模块

**文件路径**: [events.py](file:///f:/pygame/events.py)

**职责**:
- 游戏事件类型定义
- 事件监听与触发机制
- 事件历史记录
- 日志格式化

**关键类**: `EventType`, `GameEvent`, `EventSystem`, `LogFormatter`

---

## 关键类与函数

### GameState 类

**位置**: [game_state.py#L5-L195](file:///f:/pygame/game_state.py#L5-L195)

**核心属性**:

| 属性 | 类型 | 说明 |
|------|------|------|
| `player` | Player | 玩家对象 |
| `current_enemy` | Enemy | 当前敌人 |
| `battle_active` | bool | 战斗是否进行中 |
| `state` | str | 游戏主状态 |
| `active_menu` | str | 当前活动子菜单 |
| `log_messages` | list | 日志消息列表 |
| `inventory` | list | 玩家背包 |
| `shop_inventory` | list | 商店物品列表 |
| `dungeon_floor` | int | 当前地下城层数 |

**核心方法**:

| 方法 | 说明 |
|------|------|
| `select_class(class_index)` | 选择职业并开始游戏 |
| `add_log(message, color)` | 添加游戏日志 |
| `start_battle()` | 开始战斗 |
| `end_battle(victory)` | 结束战斗 |
| `escape_battle()` | 尝试逃跑 |
| `refresh_shop()` | 刷新商店货物 |
| `buy_shop_item(index)` | 购买商店物品 |

### Player 类

**位置**: [character.py#L150-L202](file:///f:/pygame/character.py#L150-L202)

**继承自**: `Character`

**核心属性**:

| 属性 | 类型 | 说明 |
|------|------|------|
| `gold` | int | 金币数量 |
| `inventory` | list | 背包物品列表 |
| `skills` | list | 技能列表 |
| `char_class` | str | 职业标识 |
| `equipped_items` | dict | 已装备物品字典 |

**装备槽位**:
- `helmet` - 头盔
- `armor` - 护甲
- `legs` - 护腿
- `boots` - 鞋子
- `weapon` - 武器
- `necklace` - 项链
- `ring` - 戒指

**核心方法**:

| 方法 | 说明 |
|------|------|
| `use_skill(skill_index, target)` | 使用技能 |

### Enemy 类

**位置**: [character.py#L205-L252](file:///f:/pygame/character.py#L205-L252)

**继承自**: `Character`

**核心属性**:

| 属性 | 类型 | 说明 |
|------|------|------|
| `exp_reward` | int | 击杀经验奖励 |
| `gold_reward` | int | 击杀金币奖励 |
| `ai_behavior` | str | AI行为模式 |
| `image_name` | str | 敌人图片文件名 |
| `floor_min` | int | 出现最小层数 |
| `floor_max` | int | 出现最大层数 |

**核心方法**:

| 方法 | 说明 |
|------|------|
| `ai_action(player)` | AI决策，返回行动类型 |

### UIRenderer 类

**位置**: [ui/__init__.py](file:///e:/pygame/ui/__init__.py)

**核心属性**:

| 属性 | 类型 | 说明 |
|------|------|------|
| `screen` | Surface | Pygame屏幕表面 |
| `width`, `height` | int | 窗口尺寸 |
| `buttons` | list | 当前帧可点击按钮列表 |

**核心渲染方法**:

| 方法 | 说明 |
|------|------|
| `render(game_state, delta_time, fps)` | 完整渲染一帧 |
| `draw_main_menu()` | 绘制主菜单 |
| `draw_class_select()` | 绘制职业选择界面 |
| `draw_background()` | 绘制背景 |
| `draw_top_bar()` | 绘制顶部状态栏 |
| `draw_battle_area()` | 绘制战斗区域 |
| `draw_log_area()` | 绘制日志区域 |
| `draw_action_bar()` | 绘制操作栏 |
| `draw_inventory_screen()` | 绘制背包界面 |
| `draw_equipment_screen()` | 绘制装备界面 |
| `draw_shop_screen()` | 绘制商店界面 |
| `draw_pause_menu()` | 绘制暂停菜单 |
| `draw_settings()` | 绘制设置界面 |
| `draw_game_over()` | 绘制游戏结束界面 |

### CombatSystem 类

**位置**: [combat.py#L6-L96](file:///f:/pygame/combat.py#L6-L96)

**所有方法均为静态方法**

| 方法 | 说明 |
|------|------|
| `perform_turn(game_state, action_type, skill_index)` | 执行完整回合 |
| `process_player_action(game_state, action_type, skill_index)` | 处理玩家行动 |
| `process_enemy_turn(game_state)` | 处理敌人回合 |

### ResourceManager 类

**位置**: [resources.py#L5-L331](file:///f:/pygame/resources.py#L5-L331)

**核心属性**:

| 属性 | 类型 | 说明 |
|------|------|------|
| `images` | dict | 图片缓存 |
| `player_frames` | dict | 玩家动画帧 |
| `enemy_frames` | dict | 敌人图片缓存 |
| `item_frames` | dict | 物品图标缓存 |

**核心方法**:

| 方法 | 说明 |
|------|------|
| `load_class_image(char_class)` | 加载职业图片 |
| `get_player_frame(delta_time, char_class)` | 获取玩家帧（带动画） |
| `load_enemy_image(image_name)` | 加载敌人图片 |
| `get_enemy_frame(image_name)` | 获取敌人图片 |
| `get_item_image(image_name, width, height)` | 获取物品图标 |

---

## 游戏状态机

### 主状态 (state)

| 状态值 | 说明 |
|--------|------|
| `main_menu` | 主菜单 |
| `class_select` | 职业选择 |
| `game` | 游戏进行中（探索/战斗） |
| `pause_menu` | ESC暂停菜单 |
| `settings` | 设置界面 |
| `inventory` | 背包界面 |
| `shop` | 商店界面 |

### 子菜单状态 (active_menu)

| 状态值 | 说明 |
|--------|------|
| `None` | 无活动菜单 |
| `action` | 战斗行动选择 |
| `skills` | 技能选择 |
| `escape_confirm` | 逃跑确认 |
| `enemy_info` | 敌人信息 |
| `player_status` | 玩家属性面板 |
| `equipment` | 装备界面 |

### 状态转换流程图

```
main_menu
    │
    ▼
class_select ──选择职业──▶ game
    │                         │
    │                         ├── 战斗中 ──▶ action ──▶ skills
    │                         │                │           │
    │                         │                │           ◀───┘
    │                         │                ├──▶ escape_confirm
    │                         │                ├──▶ enemy_info
    │                         │                ├──▶ player_status
    │                         │                └──▶ inventory
    │                         │
    │                         ├── 非战斗 ──▶ inventory
    │                         │              ├──▶ shop
    │                         │              ├──▶ equipment
    │                         │              └──▶ player_status
    │                         │
    │                         └── ESC ──▶ pause_menu
    │                                       ├── continue ──▶ game
    │                                       ├── status ──▶ player_status
    │                                       ├── settings
    │                                       ├── main_menu
    │                                       └── quit
    │
    └── settings ◀───────────────────────────┘
```

---

## UI系统

### UI布局比例

基于窗口尺寸动态计算（定义在 [settings.py#L41-L47](file:///f:/pygame/settings.py#L41-L47)）:

| 区域 | 比例 | 说明 |
|------|------|------|
| 顶部状态栏 | 12% | 显示玩家HP/MP/等级/金币 |
| 战斗区域 | 12%-72% | 玩家与敌人展示区 |
| 日志区域 | 18% | 战斗日志显示 |
| 操作栏 | 10% | 战斗/探索操作按钮 |

### 装备界面布局

**文件**: [ui/inventory_ui.py](file:///e:/pygame/ui/inventory_ui.py)

布局规格（已改用 theme 组件绘制，不再加载旧版棕金贴图）:
- 旧贴图 `00032.BMP` / `00483.BMP` / `00500.png` / `00542.BMP` / `00814.BMP` 已归档至 `assets/images/ui/{panels,frames,slots,buttons}/`
- 面板/槽位使用 `theme.draw_card` / `theme.draw_button` 绘制，标题使用 `theme.draw_title`
- 左侧垂直排列4个装备槽（头盔、护甲、护腿、鞋子），间距25像素
- 底部水平排列3个装备槽（武器、项链、戒指）
- 中间显示玩家职业贴图（180x180像素）

### 背包界面布局

**文件**: [ui/inventory_ui.py](file:///e:/pygame/ui/inventory_ui.py)

布局规格:
- 10列 × 6行网格布局
- 旧贴图 `00542.BMP` / `03181.BMP` / `03182.BMP` / `03192.BMP` / `03193.BMP` 已归档至 `assets/images/ui/{slots,buttons,panels}/`，界面改用 theme 组件绘制

### 属性面板布局

- 旧贴图 `status_bg_clean.png` / `01613.BMP` / `01732.BMP` / `00814.BMP` 已归档至 `assets/images/ui/{panels,buttons}/`，界面改用 theme 组件绘制
- 左侧区域: 玩家职业贴图 + 玩家名称
- 右侧属性条 + 底部装备属性框（按内容自适应高度）

### 按钮系统

UIRenderer在每帧渲染时会清空并重建`self.buttons`列表，每个按钮包含:
- `action`: 动作标识字符串
- `rect`: pygame.Rect碰撞区域

鼠标点击事件在`main.py`中统一处理，通过`button['action']`分发。

---

## 战斗系统

### 战斗流程

```
开始战斗
    │
    ▼
玩家回合 (active_menu = 'action')
    │
    ├─ 技能 [S] ──▶ 选择技能 ──▶ 执行(技能0普通攻击走完整普攻结算: 连击增伤/暴击/斩杀/元素/连击几率/生命汲取)
    ├─ 防御 [D] ──▶ 回复5%HP/8%MP + 8%护盾 + 守护(下次受击减伤45%) + 反击(80%攻击力) + 稳住连击
    ├─ 逃跑 [E] ──▶ 确认 ──▶ 成功/失败
    ├─ 敌人信息 [I] (也可点击敌人立绘打开, 点击关闭按钮/面板外/ESC关闭)
    ├─ 背包 [B]
    └─ 玩家状态 [Q] (也可点击角色立绘打开)
    ※ 行动栏支持鼠标悬停同步选中 + 点击直接执行; 技能菜单悬停同步选中、点击/回车使用、右键返回, MP不足不消耗回合
    │
    ▼
敌人回合 (AI决策)
    │
    ├─ 中毒先于敌人行动结算(致命毒伤可阻止敌人本回合行动)
    ├─ 普通敌人: 攻击 + 概率触发特殊技能
    └─ BOSS: 按类型专属权重选择普通/技能
    │
    ▼
检查战斗结果
    ├─ 敌人死亡 ──▶ 胜利 ──▶ 获得奖励
    ├─ 玩家死亡 ──▶ 失败 ──▶ 游戏结束
    └─ 继续 ──▶ 下一回合
```

### 伤害计算公式

```
减伤后伤害 = max(1, int(伤害 × 100 / (100 + 防御)))
元素伤害   = int(元素值 × (1 - 元素抗性 / 100))   (元素抗性上限 80%)
速度减伤   = int(伤害 × (1 - min(15%, 速度 × 0.1%)))  (仅玩家)
天赋减伤   = int(伤害 × (1 - 减伤率))              (上限 80%)
护盾优先于防御吸收伤害
```

### 连击机制

- 每次造成伤害的行动计 1 次连击（多段技能按一次行动计 1 次），被敌人命中后清零，连续 3 回合不造成伤害后清零
- 连击终结技按当前连击档位增伤，并在释放时**消耗当前连击**

### 逃跑成功率

```
基础成功率 = 0.5 + (玩家速度 - 敌人速度) * 0.02
限制范围: 0.2 ~ 0.9
```

### 敌人AI行为

**位置**: [character.py#L216-L252](file:///f:/pygame/character.py#L216-L252)

- 血量 > 30%: 主要攻击
- 血量 ≤ 30%: 40%攻击，60%防御恢复
- 20%概率使用特殊技能（如果有）

---

## 物品与装备系统

### 物品类型 (ITEM_TYPES)

| 类型 | 中文名 | 说明 |
|------|--------|------|
| `consumable` | 消耗品 | 药水、食物等一次性物品 |
| `equipment` | 装备 | 可装备的武器、护甲等 |
| `material` | 材料 | 制作材料（暂未使用） |

### 物品稀有度 (ITEM_RARITY)

| 稀有度 | 中文名 | 颜色 | 掉落率 |
|--------|--------|------|--------|
| `common` | 普通 | 白色 | 60% |
| `uncommon` | 优秀 | 绿色 | 25% |
| `rare` | 稀有 | 蓝色 | 10% |
| `epic` | 史诗 | 紫色 | 4% |
| `legendary` | 传说 | 金色 | 1% |

### 装备槽位

| 槽位 | 中文名 | 说明 |
|------|--------|------|
| `helmet` | 头盔 | 头部装备 |
| `armor` | 护甲 | 身体装备 |
| `legs` | 护腿 | 腿部装备 |
| `boots` | 鞋子 | 脚部装备 |
| `weapon` | 武器 | 手持武器 |
| `necklace` | 项链 | 颈部饰品 |
| `ring` | 戒指 | 手指饰品 |

### 装备属性加成

装备可加成的属性:
- `attack` - 攻击力
- `defense` - 防御力
- `speed` - 速度
- `max_hp` - 最大生命值
- `max_mp` - 最大魔力值

### 自动物品发现

**位置**: [items.py#L673-L688](file:///f:/pygame/items.py#L673-L688)

启动时自动扫描`assets/images/items/`目录下的所有BMP/PNG文件:
1. 按文件名编号规则分类
2. 自动生成随机属性与名称

### 商店系统

- 每层自动刷新商店货物
- 24件商品，75%装备，25%消耗品
- 价格随层数递增（每层+8%）
- 可使用[R]键手动刷新

---

## 角色系统

### 职业配置 (CLASSES)

**位置**: [data/classes.py](file:///e:/pygame/data/classes.py)

| 职业 | 标识 | 特点 |
|------|------|------|
| 战士 | `warrior` | 高血量高防御，近战物理 |
| 法师 | `mage` | 高伤害高魔力，四系元素魔法 |
| 弓箭手 | `archer` | 高速度高暴击，远程物理 |
| 牧师 | `priest` | 雷电/火焰/冰霜元素技能 + 治疗护盾辅助 |
| 死灵法师 | `necromancer` | 暗影伤害、持续腐蚀、吸血与减益（全技能接入暗影元素） |
| 刺客 | `assassin` | 高暴击/暴击伤害/闪避（2 次转生解锁） |

### 职业基础属性

| 属性 | 战士 | 法师 | 弓箭手 | 牧师 | 死灵法师 | 刺客 |
|------|------|------|--------|------|----------|------|
| 最大HP | 150 | 80 | 100 | 90 | 85 | 90 |
| 最大MP | 30 | 100 | 40 | 120 | 90 | 50 |
| 攻击力 | 15 | 20 | 16 | 12 | 18 | 19 |
| 防御力 | 8 | 3 | 4 | 5 | 4 | 4 |
| 速度 | 8 | 10 | 15 | 7 | 9 | 20 |

> 刺客额外拥有职业被动：暴击率 +15%、暴击伤害 +30%、闪避率 +8%。
> 所有伤害技能与普通攻击共用进攻乘区：可触发暴击（暴击率/暴击伤害）与斩杀（残血目标伤害翻倍）。

### 升级系统

- 经验阈值: `100 × 1.28^(等级-1)`
- HP增加: +24 点
- MP增加: +9 点
- 攻击增加: +4 点
- 防御增加: +3 点
- 速度增加: +1.5 点
- 升级时满血满蓝

### 敌人系统

**位置**: [character.py#L257-L554](file:///f:/pygame/character.py#L257-L554)

#### 敌人自动发现
- 扫描`assets/images/enemies/`目录
- 支持.png和.bmp格式
- 根据文件名自动生成中文名（ENEMY_NAME_MAP）
- 根据文件名关键词计算属性（TYPE_KEYWORDS）

#### 敌人属性修正系数
- 龙类: HP+80%, 攻击+50%, 防御+30%
- 恶魔: HP+40%, 攻击+40%
- 法师: 攻击+50%, 防御-40%
- 骑士: 防御+60%, 速度-30%
- 巨人: HP+60%, 防御+40%, 速度-40%
- 王/领主: 全属性大幅提升

---

## 资源管理

### ResourceManager

**单例模式**: `resource_manager` 全局实例

### 资源缓存策略

1. **玩家图片**: 按职业缓存，支持多帧动画
2. **敌人图片**: 按image_name缓存，单帧
3. **物品图标**: 按"文件名_宽_高"缓存不同尺寸

### 职业图片加载路径

支持多路径搜索（优先级从高到低）:
1. `characters/{职业}.png`
2. `characters/frames/{职业}.png`
3. `characters/{职业}/{职业}.png`
4. `characters/player/{职业}.png`

如果目录下有多个PNG文件，则作为动画帧加载。

### 智能图片分割

**位置**: [resources.py#L55-L153](file:///f:/pygame/resources.py#L55-L153)

使用洪水填充算法（flood fill）检测透明背景上的独立轮廓，自动分割精灵图。

---

## 配置与设置

### 默认设置 (GAME_SETTINGS)

**位置**: [settings.py#L78-L89](file:///f:/pygame/settings.py#L78-L89)

| 设置项 | 默认值 | 说明 |
|--------|--------|------|
| `sound_volume` | 100 | 音效音量 (0-100) |
| `text_speed` | `normal` | 文字速度(日志打字机速度与界面过渡时长) |
| `auto_save` | True | 自动保存 |
| `show_tips` | True | 显示提示(战斗悬停/技能/药水提示等) |
| `difficulty` | `normal` | 游戏难度 |
| `screen_size` | 1 | 界面大小索引 |
| `show_fps` | False | 显示帧率 |
| `battle_animation` | True | 战斗动画(伤害飘字等) |

### 预设分辨率

| 索引 | 名称 | 分辨率 |
|------|------|--------|
| 0 | 720p | 1280x720 |
| 1 | 1080p | 1920x1080 |
| 2 | 2K | 2560x1440 |
| 3 | 800x600 | 800x600 |
| 4 | 全屏 | 全屏模式 |

### 中文字体优先级

1. SimHei (黑体)
2. Microsoft YaHei (微软雅黑)
3. SimSun (宋体)
4. KaiTi (楷体)
5. 系统默认字体

---

## 依赖关系图

### 模块依赖

```
main.py
├── settings.py (常量导入)
├── game_state.py (GameState类)
├── ui/ (UIRenderer 包)
├── combat.py (CombatSystem类)
├── utils.py (工具函数)
└── character.py (职业数据)

game_state.py
├── character.py (Player, Enemy, CLASSES)
└── items.py (物品函数)

ui/ (__init__.py 及 menu_ui / game_ui / battle_ui / inventory_ui / progress_ui)
├── settings.py (常量导入)
├── utils.py (字体、绘制工具)
├── resources.py (ResourceManager)
└── character.py (CLASSES)

character.py
└── utils.py (工具函数)

items.py
└── settings.py (路径配置)

resources.py
└── settings.py (PATHS)

combat.py
├── game_state.py (GameState)
└── utils.py (随机函数)

events.py
（独立模块，暂未深度集成）
```

---

## 项目运行方式

### 环境要求

- **Python**: 3.7+
- **Pygame**: 2.0+
- **操作系统**: Windows（推荐）

### 安装依赖

```bash
pip install pygame
```

### 可选依赖（AI分类功能）

```bash
pip install torch transformers pillow
```

### 运行游戏

```bash
python main.py
```

### 运行内存检测版本（调试用）

```bash
python main_mem_check.py
```

### 操作说明

#### 主菜单/职业选择
- **↑/↓**: 上下选择
- **回车**: 确认选择
- **ESC**: 返回/退出

#### 探索状态
- **空格**: 开始战斗
- **I**: 打开背包
- **E**: 打开装备界面
- **S**: 打开属性面板
- **H**: 打开商店
- **ESC**: 打开暂停菜单

#### 战斗状态
- **A**: 普通攻击
- **S**: 技能菜单
- **D**: 防御
- **E**: 逃跑
- **Q**: 玩家状态
- **I**: 查看敌人信息
- **B**: 打开背包
- **1-4**: 使用对应技能
- **ESC/退格**: 返回上级菜单

#### 背包界面
- **方向键**: 移动选择
- **1**: 使用/装备物品
- **D**: 丢弃物品
- **F**: 切换筛选分类
- **ESC**: 关闭背包

#### 设置界面
- **↑/↓**: 上下选择
- **←/→**: 调整数值
- **回车**: 确认/切换
- **鼠标滚轮**: 滚动列表
- **ESC**: 返回

---

## 开发规范与注意事项

### 硬约束规则

1. **职业图片命名**: 必须为`{职业}.png`（如`warrior.png`）
2. **敌人图片加载**: 禁止使用`convert()`和`convert_alpha()`，直接加载后缩放
3. **UI 素材目录**: 已绑定素材统一放在 `assets/images/ui/` 子目录（`buttons/`、`cursors/`、`frames/`、`icons/`、`panels/`、`skills/`、`slots/`），不要直接散放在 `ui/` 根目录
4. **道具图标大小**: 格子宽度的85%，居中显示
5. **程序图标**: 使用 `assets/images/ui/icons/icon.png` 与 `icon.ico`（`肉鸽RPG.spec`、`setup.iss`、`convert_icon.py`、`build_installer.py` 均引用 `icons/` 路径）
6. **技能图标**: 使用 `assets/images/ui/skills/{id}.png`（映射见 `data/classes.py`）
7. **鼠标指针**: 使用 `assets/images/ui/cursors/1_爱给网_aigei_com.tga`（`main.py` 通过 SDL2 彩色指针加载）
8. **界面绘制**: 统一使用 `theme` 组件（`draw_card`/`draw_button`/`draw_dialog`/`draw_title`），旧版棕金贴图仅归档保留不再加载

### 工程规范

1. **对CLASSES的访问**: 必须使用`character.CLASSES`而非直接引用
2. **中文显示**: 必须使用`get_font()`函数，禁止使用`pygame.font.Font(None, size)`
3. **UI文本**: 属性名使用中文（攻击、防御、速度等）
4. **按钮交互**: 所有可交互元素必须实现鼠标点击功能
5. **菜单选择框**: 所有菜单需实现鼠标悬停时选择框跟随

### 常见问题

1. **BMP文件加载**: 旧版BMP贴图已归档且不再加载；如确需加载，不应使用`convert()`方法，否则显示异常
2. **Python缓存**: 修改代码后删除`__pycache__`目录强制重新编译
3. **作用域问题**: 函数内局部导入会导致全局导入失效
4. **背景图比例**: 232:362 ≈ 0.64，按比例计算避免变形

---

## 版本历史

- 当前版本: v1.6.0（文档同步于 2027-01-01）
- 主要功能: 战斗系统、装备系统、背包系统、商店系统、多职业、职业进阶、星轨先知 NPC、符文与成就系统、联机合作与无头专用服务端、玩家战力评估系统、元素反应与怪物元素系统、地区专属内容、局内遗物/深渊契约系统、战斗速度/战后统计/地区连续挑战、整套配装预设（`loadouts.py`）、细化音效与辅助设置、图鉴地区筛选、村庄 NPC 支线与服务（`village_npcs.py`）、多样化悬赏、剧情演出与结局回廊（`story.py`）
- 完整更新记录见 [Wiki 更新日志](wiki/更新日志.md)
