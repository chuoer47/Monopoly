# 托管式大富翁

项目现在包含两套入口：

- `run_web.bat`：原有单机托管版 Streamlit UI，端口 `8501`
- `run_realtime.bat`：真正多人实时联机版 FastAPI + WebSocket UI，端口 `8601`

两套入口都使用同一个核心规则引擎，支持纯托管、内置策略、自定义 Python 策略、暂停/继续、按棋子动画完成后再推进下一回合。

## 快速开始

1. 双击或执行 `create_env.bat`
2. 单机托管版执行 `run_web.bat`
3. 多人实时联机版执行 `run_realtime.bat`

多人实时联机版默认访问地址：

- 本机：`http://localhost:8601`
- 同校园网其他设备：`http://你的IPv4:8601`

## 多人实时联机

`run_realtime.bat` 会直接使用目标环境中的 Python 启动 `uvicorn`，不再依赖 `conda run`，避免 Windows 临时文件占用导致的启动失败。

当前多人联机能力包括：

- 房主创建房间，其他玩家通过 6 位房间号加入
- 每个玩家先在大厅策略库里命名并保存自定义 Python 托管策略，进入房间后只做选择
- 开局后自动进入独立对局页，不再在大厅页实时重绘棋盘
- 房主统一控制开始、暂停、继续、动画配速、解散房间
- 服务端权威推进，所有客户端通过 WebSocket 实时同步棋盘、日志、资产榜和回合状态

当前限制：

- 房间状态保存在内存中，服务端重启后房间会消失
- 自定义策略是轻量受限执行，不是完全隔离沙箱

## 校园网内访问

两个入口都监听 `0.0.0.0`，局域网设备可以直接访问你的电脑。

1. 启动对应服务
2. 执行 `ipconfig` 查看本机 IPv4
3. 让其他人访问：
   - Streamlit 单机托管版：`http://你的IPv4:8501`
   - 实时联机版：`http://你的IPv4:8601`
4. 如果别人打不开，先检查：
   - 你们是否真的在同一个可互通网段
   - Windows 防火墙是否放行了 TCP `8501` 或 `8601`
   - 校园网是否启用了终端隔离 / AP isolation

## 已实现规则

- 掷骰子、移动、路过起点领薪水
- 地产购买、简化拍卖、房屋/酒店投资
- 过路费缴纳、税费、破产淘汰
- 监狱、出狱卡、双骰额外回合、三次双骰进监狱
- 抵押、解押
- 机会 / 命运卡
- 最终资产排名

## 预置策略

- `1` 激进型：尽量买地、积极拍卖、积极盖房、优先解押
- `2` 稳健型：只买相对便宜的地块，保留更多现金，再谨慎建房
- `3` 保守型：只吃工资，不买地、不拍卖、不建房

## 自定义策略

单机托管版：

- 编辑 [strategies/custom_strategies.py](/f:/Monopoly/strategies/custom_strategies.py)
- 或在 Streamlit 侧边栏页面 [1_策略工坊.py](/f:/Monopoly/pages/1_策略工坊.py) 中直接编写并热加载

实时联机版：

- 每个玩家在自己的房间页面内单独保存内置策略或自定义 Python 策略
- 自定义策略函数入口固定为 `def decide(ctx): ...`

## Git 管理

仓库已经初始化 Git。常用命令：

```powershell
git status
git add -A
git commit -m "your message"
```

## 冒烟测试

单机托管核心规则：

```powershell
D:\software\anaconda\envs\monopoly_hosted\python.exe .\scripts\smoke_test.py
```

多人实时联机 API + WebSocket：

```powershell
D:\software\anaconda\envs\monopoly_hosted\python.exe .\scripts\realtime_smoke_test.py
```
