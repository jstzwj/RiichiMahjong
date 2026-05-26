# RiichiMahjong

日本立直麻将（Riichi Mahjong）Gymnasium 强化学习环境。

## 功能

- 完整的日本立直麻将规则实现（天凤规则）
- 多智能体支持（单智能体 / 自对弈）
- 标准 Gymnasium 接口（`reset` / `step`）
- 46 维离散动作空间 + 合法动作掩码
- 311 维浮点观测向量
- 内置规则 AI 和随机 AI
- 支持单局（kyoku）和半庄（hanchan）两种对局模式

## 安装

```bash
pip install -e .
```

开发依赖：

```bash
pip install -e ".[dev]"
```

Pygame 可视化（可选）：

```bash
pip install pygame>=2.5.0
```

## 快速开始

### 单智能体模式

```python
import riichi_mahjong

env = riichi_mahjong.make(episode_scope="kyoku")
obs, info = env.reset(seed=42)

done = False
while not done:
    legal = info["legal_actions"]
    action = legal[0]  # 选择第一个合法动作
    obs, reward, terminated, truncated, info = env.step(action)
    done = terminated or truncated
```

### 可视化观看对局

```python
import riichi_mahjong

# 自动运行一局并用终端彩色输出显示对局过程
riichi_mahjong.play(
    episode_scope="hanchan",   # 半庄
    viewer=0,                   # 以 P0 视角观看
    show_all_hands=True,        # 显示所有手牌（调试模式）
    seed=42,
    step_delay=0.3,             # 每步间隔秒数
)
```

也可以在 `step` 循环中手动调用渲染：

```python
env = riichi_mahjong.make(episode_scope="kyoku", render_mode="full")
obs, info = env.reset(seed=42)
env.render()  # 输出当前局面
```

### Pygame 图形界面

安装 pygame 后，可以使用图形界面观看对局：

```python
import riichi_mahjong

riichi_mahjong.play(
    episode_scope="hanchan",
    viewer=0,
    show_all_hands=True,
    gui=True,               # 启用 Pygame 图形界面
    step_delay=0.3,
    seed=42,
)
```

也可以通过 Gymnasium 的 `render_mode` 获取 RGB 数组（用于视频录制等）：

```python
env = riichi_mahjong.make(
    episode_scope="kyoku",
    render_mode="rgb_array",
    viewer=0,
    show_all_hands=True,
)
obs, info = env.reset(seed=42)
frame = env.render()  # numpy array, shape (800, 1280, 3), dtype uint8
```

渲染效果示例（ANSI 彩色终端）：

```
  東1局  残63枚  巡目6

  宝牌表示: 東

  東親 自 P0 25,000
    手牌: 7m 8m 3p 8p 9p 1s 2s 3s 4s 5s 6s 北 白
    河  : 4m 7m

▸ 西 対 P2 25,000
    手牌: [13枚]
    河  : 1m 5m
```

- 万子(m)、饼子(p)、条子(s) 用不同颜色区分
- 红宝牌（赤ドラ）加粗显示
- `▸` 标记当前行动玩家
- `show_all_hands=False` 时只显示观看者手牌，其余隐藏

### 多智能体模式（自对弈）

```python
from riichi_mahjong.envs.riichi_env import RiichiMahjongEnv

env = RiichiMahjongEnv(
    episode_scope="hanchan",
    agent_players=[0, 1, 2, 3],
)
results = env.reset_multi(seed=42)
```

## 动作空间

| 动作 ID | 含义 |
|---------|------|
| 0–33 | 打出对应牌型（34 种） |
| 34–36 | 吃（最多 3 种组合） |
| 37 | 碰 |
| 38 | 大明杠 |
| 39 | 暗杠 |
| 40 | 加杠 |
| 41 | 立直 |
| 42 | 自摸和 |
| 43 | 荣和 |
| 44 | 跳过 |
| 45 | 九种九牌（流局） |

## 观测空间

311 维 `float32` 向量，包含：

- 手牌（34 维计数 + 34 维二值）
- 四家弃牌（4 × 34 维）
- 宝牌（34 维）
- 副露数、分数、立直状态、门清状态、座位风
- 听牌、向听数、振听状态
- 剩余牌数、巡目、本场、供托

## 规则

采用天凤标准规则：

- 喰断（鸣牌断幺九）有効
- 赤ドラ有効（红五万、红五饼、红五条各一张）
- なし（无双倍役满）
- 数え役满切り上げ（累计役满切上）

## 项目结构

```
src/riichi_mahjong/
├── core/           # 游戏核心逻辑
│   ├── wall.py         # 牌山
│   ├── player.py       # 玩家状态
│   ├── game_state.py   # 全局状态
│   ├── action.py       # 合法动作计算
│   ├── turn_manager.py # 回合管理
│   ├── scoring.py      # 得点计算
│   ├── rules.py        # 规则判定
│   └── hand_analyzer.py # 向听/听牌/和牌判定
├── envs/           # Gymnasium 环境
│   └── riichi_env.py
├── agents/         # 内置 AI
│   ├── rule_based.py   # 规则 AI
│   └── random_agent.py # 随机 AI
├── observation/    # 观测编码
│   ├── encoder.py
│   ├── action_mask.py
│   ├── renderer.py         # 终端渲染
│   └── pygame_renderer.py  # Pygame 图形渲染
├── assets/         # 素材资源
│   └── tiles/              # 麻将牌 PNG 素材 (48×64)
└── utils/          # 工具函数
    ├── constants.py
    └── tile_utils.py
```

## 依赖

- Python >= 3.10
- gymnasium >= 0.29
- numpy >= 1.24
- [mahjong](https://github.com/MahjongRepository/mahjong) >= 1.2（和牌判定 / 得点计算）

## 测试

```bash
pytest tests/ -v
```

## License

MIT
