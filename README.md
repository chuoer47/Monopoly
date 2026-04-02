# 托管式大富翁

一个可本地部署的 Python 大富翁项目，包含两套入口：

- `run_web.bat`：单机托管版，基于 Streamlit，端口 `8501`
- `run_realtime.bat`：多人实时联机版，基于 FastAPI + WebSocket，端口 `8601`

两套入口共用同一套规则引擎，支持纯托管、内置策略、自定义 Python 策略、暂停/继续、动画配速、破产结算和最终排名。

## 开发原因

前几天和朋友、同门一起坐地铁回学校，路上无聊，我们打开了一款大富翁微信小程序玩。结果发现这款大富翁的规则是，只要经过对应地块，就可以直接盖房子，不需要考虑任何盖房策略。等到所有房地产都被买完之后，就没有任何可操作的空间了，只能选择托管，看着角色随机移动。这个过程其实还挺有意思的，有点像赛博斗蛐蛐。

后来我仔细想了想，这款游戏的整体逻辑其实非常简单，大部分规则大家都熟知，就算问 AI 或者上网搜，也能找到不少相关资源，它的实现逻辑大概率也不复杂。我最近正好沉迷 AI 开发，就花了两天时间，用 Vibe Coding 全程没有手写一行代码，在本地开发出了一个简单的网页端版本。这个版本可以自行编写游戏策略，程序能够自动运行，不用再手动决策买房、买地皮的时机，只需要设定好既定策略，就能看 “赛博斗蛐蛐” 了。

虽说这个小应用可能没什么人用，顶多也就让我自娱自乐几分钟，但对我来说已经足够了。做 AI 开发本就是开发能让自己开心的东西，这放在以前根本难以想象 —— 以前开发这类程序，至少要花小一周的时间，现在借助 AI，只要一两天、写点提示词（我提示词也整理好了一个文档），花些功夫就能完成，也算是留个纪念。

代码我没怎么细看，但整体逻辑还挺有意思的。我大致看了下它的数据结构和策略架构，发现其实很简单，大概大一、大二的学生就能写出这类游戏程序，只不过套了一个比较美观的 Web 界面就完成了。

总体来说，之后在工位无聊了就把它部署上线，说不定还能叫上几个同门一起玩，感觉还挺不错的。

（anyway————致2026研一下的“困”在工位干活的我，希望好运~来~）

## 功能概览

- 纯托管自动推进，无需玩家手动操作
- 掷骰、移动、过起点领薪、买地、拍卖、租金、税费、监狱、卡牌、抵押/解押、破产淘汰
- 三种内置策略：激进、稳健、保守
- 大厅内编写和保存自定义策略，房间中只选择策略
- 多人实时联机房间、房主控制开始/暂停/继续/解散
- 开局后切换独立对局页，棋盘持续渲染，避免频繁闪动

## 环境要求

- Windows
- 已安装 Conda，并满足以下任一条件：
  - `conda` 已加入 `PATH`
  - 或已设置环境变量 `CONDA_EXE`

项目默认使用名为 `monopoly_hosted` 的 conda 环境，依赖定义见 [environment.yml](environment.yml)。

## 快速开始

1. 创建或更新环境

```bat
create_env.bat
```

2. 启动单机版

```bat
run_web.bat
```

访问：`http://localhost:8501`

3. 启动多人实时版

```bat
run_realtime.bat
```

访问：`http://localhost:8601`

## 校园网 / 局域网访问

两个服务都监听 `0.0.0.0`。启动后，其他同网段设备可通过你的 IPv4 访问：

- 单机版：`http://你的IPv4:8501`
- 多人实时版：`http://你的IPv4:8601`

如果其他设备无法访问，优先检查：

- 双方是否在同一可互通网段
- Windows 防火墙是否放行对应端口
- 校园网是否启用了终端隔离

## 自定义策略

### 单机版

- 可在 Streamlit 页面 [pages/1_策略工坊.py](pages/1_策略工坊.py) 中编写
- 也可直接编辑 [strategies/custom_strategies.py](strategies/custom_strategies.py)

### 多人实时版

- 在大厅策略库中命名、编写并保存策略
- 进入房间后只选择策略，不在房间里写代码
- 自定义策略入口固定为：

```python
def decide(ctx):
    return {}
```

常用字段：

- `ctx["phase"]`: `land` / `auction` / `jail` / `invest` / `unmortgage`
- `ctx["player"]`: 当前玩家状态
- `ctx["space"]`: 当前地块信息
- `ctx["game"]`: 全局棋盘、玩家列表、日志、上回合信息

允许返回的键：

- `buy_property`
- `max_auction_bid`
- `pay_to_leave_jail`
- `use_jail_card`
- `build_budget`
- `unmortgage_budget`

## 测试

在已创建好的 conda 环境中执行：

```bat
conda run -n monopoly_hosted python scripts\smoke_test.py
conda run -n monopoly_hosted python scripts\realtime_smoke_test.py
```

## 目录说明

- [app.py](app.py)：单机 Streamlit 入口
- [realtime_server.py](realtime_server.py)：多人实时服务入口
- [monopoly/](monopoly/)：核心规则引擎、数据和策略接口
- [multiplayer/](multiplayer/)：房间服务与多人策略运行时
- [realtime_ui/](realtime_ui/)：多人实时前端页面
- [scripts/](scripts/)：冒烟测试与批处理辅助脚本
