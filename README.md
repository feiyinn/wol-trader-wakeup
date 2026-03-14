# wol-trader-wakeup

一个面向群晖 NAS 和常见 Linux Docker 环境的自动唤醒服务。

它可以按设定时间运行，并根据配置决定：

- 仅在交易日发送 Wake-on-LAN
- 或每天都发送 Wake-on-LAN

## 前置条件

使用前请先确认：

- 已安装 Docker，或群晖已安装 `Container Manager`
- 目标设备已在 BIOS / UEFI 和网卡设置中启用 Wake-on-LAN
- NAS 与目标设备位于可互通的局域网环境
- 已知道目标设备的 MAC 地址
- 已确认广播地址，例如 `192.168.1.255`

## 配置说明

复制 `.env.example` 为 `.env`，至少修改以下内容：

- `MAC_ADDRESS`：目标设备的 MAC 地址
- `BROADCAST_IP`：局域网广播地址
- `CRON_SCHEDULE`：每天执行时间
- `WOL_ACTIVE_MODE`：执行模式

常用配置示例：

```env
TZ=Asia/Shanghai

CALENDAR_FILE=/app/data/market_calendar.json
CALENDAR_AUTO_INIT=true
CALENDAR_AUTO_REFRESH_YEARLY=true
WOL_ACTIVE_MODE=Trade_Calendar

MAC_ADDRESS=AA:BB:CC:DD:EE:FF
BROADCAST_IP=192.168.1.255
WOL_PORT=9
WOL_REPEAT_COUNT=3

WAKE_COOLDOWN_MINUTES=30
PING_BEFORE_WAKE=false
TARGET_HOST=192.168.1.100
STATE_FILE=/app/data/state.json

CRON_SCHEDULE=15 8 * * *
LOG_LEVEL=INFO
RUN_LOG_FILE=/app/data/logs/run.log
```

模式说明：

- `WOL_ACTIVE_MODE=Trade_Calendar`：仅在交易日执行唤醒
- `WOL_ACTIVE_MODE=Daily`：每天都执行唤醒，不判断交易日

定时说明：

- `CRON_SCHEDULE=15 8 * * *` 表示每天 `08:15` 执行
- 这里最常需要修改的是前两位：
- 第 1 位是分钟
- 第 2 位是小时
- 例如 `30 7 * * *` 表示每天 `07:30` 执行

可选配置：

- `PING_BEFORE_WAKE=true`：先检测目标主机是否在线，在线则跳过唤醒
- `TARGET_HOST`：启用在线检测时需要填写，例如目标机器 IP
- `WAKE_COOLDOWN_MINUTES`：冷却时间，避免短时间重复发送 WOL

## 部署方式

使用 `docker compose`：

```bash
docker compose up -d --build
```

使用纯 `docker` 命令：

```bash
docker build -t wol-trader-wakeup .
docker run -d \
  --name wol-trader-wakeup \
  --restart unless-stopped \
  --env-file .env \
  -v "$(pwd)/data:/app/data" \
  wol-trader-wakeup
```

## 群晖部署建议

- 推荐把项目目录中的 `data/` 挂载到持久化卷
- 推荐保留 `restart: unless-stopped`
- 推荐先用 `Trade_Calendar` 模式运行，确认稳定后再调整

说明：

- 不挂载 `data/` 也可以运行
- 但容器重建后，交易日历、状态文件和日志会丢失

## 如何确认已成功运行

第一次启动后，建议检查以下几点：

1. 容器状态为运行中
2. 容器日志中出现“交易日历已就绪”
3. `data/market_calendar.json` 已生成
4. 到达计划时间后，日志中出现以下任一结果：

- “今日不是交易日，跳过 WOL”
- “目标主机已在线，跳过 WOL”
- “WOL 执行完成”

## 升级或重建

使用 `docker compose`：

```bash
docker compose down
docker compose up -d --build
```

使用纯 `docker` 命令：

```bash
docker rm -f wol-trader-wakeup
docker build -t wol-trader-wakeup .
docker run -d \
  --name wol-trader-wakeup \
  --restart unless-stopped \
  --env-file .env \
  -v "$(pwd)/data:/app/data" \
  wol-trader-wakeup
```

## 常见问题

`容器启动了，但目标机器没有被唤醒`

- 检查目标机器是否真的支持 WOL
- 检查 BIOS / UEFI 和网卡设置是否已启用 WOL
- 检查 `MAC_ADDRESS` 是否填写正确
- 检查 `BROADCAST_IP` 是否填写正确
- 检查 NAS 与目标机器是否处于可广播的同一局域网

`为什么今天没有发送 WOL`

- 如果是 `Trade_Calendar` 模式，非交易日会自动跳过
- 如果启用了 `PING_BEFORE_WAKE=true`，目标主机在线时会自动跳过
- 如果仍在冷却时间内，也会自动跳过

`为什么建议挂载 data 目录`

- 用于保存交易日历缓存
- 用于保存冷却状态
- 用于保留日志
- 容器重建后不会丢失这些数据
