# 托管式大富翁

一个可本地部署的 Python 大富翁项目，包含两套入口：

- `run_web.bat`：单机托管版，基于 Streamlit，端口 `8501`
- `run_realtime.bat`：多人实时联机版，基于 FastAPI + WebSocket，端口 `8601`

两套入口共用同一套规则引擎，支持纯托管、内置策略、自定义 Python 策略、暂停/继续、动画配速、破产结算和最终排名。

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

如果只想检查脚本会调用什么命令，可使用：

```bat
create_env.bat --dry-run
run_web.bat --dry-run
run_realtime.bat --dry-run
```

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
