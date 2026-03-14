from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from zoneinfo import ZoneInfo


def _bool(name: str, default: bool) -> bool:
    """解析布尔环境变量。

    用途：
        将环境变量转换为布尔值，统一兼容常见真值写法。
    参数：
        name: 环境变量名称。
        default: 未设置时的默认值。
    返回值：
        解析后的布尔值。
    异常/边界：
        未设置环境变量时直接返回默认值。
    """
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "y", "on"}


def _wol_active_mode(name: str, default: str) -> str:
    """解析 WOL 激活模式环境变量。

    用途：
        将环境变量统一规范为程序内部使用的模式名称，兼容常见大小写和连接符写法。
    参数：
        name: 环境变量名称。
        default: 未设置时的默认模式。
    返回值：
        规范化后的模式字符串，仅可能为 `Daily` 或 `Trade_Calendar`。
    异常/边界：
        未设置环境变量时直接返回默认值；非法值会原样返回，由后续校验统一报错。
    """
    value = os.getenv(name)
    if value is None:
        return default

    normalized = value.strip().lower().replace("-", "_")
    if normalized == "daily":
        return "Daily"
    if normalized == "trade_calendar":
        return "Trade_Calendar"
    return value.strip()


@dataclass(slots=True)
class Settings:
    timezone: str = os.getenv("TZ", "Asia/Shanghai")
    calendar_file: Path = Path(os.getenv("CALENDAR_FILE", "/app/data/market_calendar.json"))
    calendar_auto_init: bool = _bool("CALENDAR_AUTO_INIT", True)
    calendar_auto_refresh_yearly: bool = _bool("CALENDAR_AUTO_REFRESH_YEARLY", True)
    wol_active_mode: str = _wol_active_mode("WOL_ACTIVE_MODE", "Trade_Calendar")
    mac_address: str = os.getenv("MAC_ADDRESS", "")
    broadcast_ip: str = os.getenv("BROADCAST_IP", "255.255.255.255")
    wol_port: int = int(os.getenv("WOL_PORT", "9"))
    wol_repeat_count: int = int(os.getenv("WOL_REPEAT_COUNT", "3"))
    cooldown_minutes: int = int(os.getenv("WAKE_COOLDOWN_MINUTES", "30"))
    ping_before_wake: bool = _bool("PING_BEFORE_WAKE", False)
    target_host: str = os.getenv("TARGET_HOST", "")
    state_file: Path = Path(os.getenv("STATE_FILE", "/app/data/state.json"))
    log_level: str = os.getenv("LOG_LEVEL", "INFO")
    cron_schedule: str = os.getenv("CRON_SCHEDULE", "15 8 * * *")
    run_log_file: Path = Path(os.getenv("RUN_LOG_FILE", "/app/data/logs/run.log"))

    def ensure_dirs(self) -> None:
        """确保运行所需目录存在。

        用途：
            为日历、状态文件和日志文件创建父目录，保证容器启动后可以落盘。
        参数：
            无。
        返回值：
            无。
        异常/边界：
            若目录已存在则不会报错。
        """
        self.calendar_file.parent.mkdir(parents=True, exist_ok=True)
        self.state_file.parent.mkdir(parents=True, exist_ok=True)
        self.run_log_file.parent.mkdir(parents=True, exist_ok=True)

    def validate_common(self) -> None:
        """校验通用运行配置。

        用途：
            在命令执行前检查时区、端口、重复次数和冷却时间等基础配置是否有效。
        参数：
            无。
        返回值：
            无。
        异常/边界：
            遇到非法配置时抛出 ValueError，供上层快速失败。
        """
        ZoneInfo(self.timezone)

        if not 1 <= self.wol_port <= 65535:
            raise ValueError("WOL_PORT 必须在 1 到 65535 之间")
        if self.wol_repeat_count <= 0:
            raise ValueError("WOL_REPEAT_COUNT 必须大于 0")
        if self.cooldown_minutes < 0:
            raise ValueError("WAKE_COOLDOWN_MINUTES 不能小于 0")
        if self.wol_active_mode not in {"Daily", "Trade_Calendar"}:
            raise ValueError("WOL_ACTIVE_MODE 仅支持 Daily 或 Trade_Calendar")

    def validate_for_calendar_init(self) -> None:
        """校验交易日历初始化配置。

        用途：
            在初始化或刷新交易日历前校验目标文件路径及通用配置。
        参数：
            无。
        返回值：
            无。
        异常/边界：
            通用配置非法时抛出 ValueError。
        """
        self.validate_common()

    def validate_for_wake(self) -> None:
        """校验唤醒任务配置。

        用途：
            在执行 WOL 链路前确保关键配置已具备。
        参数：
            无。
        返回值：
            无。
        异常/边界：
            必填字段缺失时抛出 ValueError。
        """
        self.validate_common()
        if not self.mac_address.strip():
            raise ValueError("MAC_ADDRESS 不能为空")
        if self.ping_before_wake and not self.target_host.strip():
            raise ValueError("启用 PING_BEFORE_WAKE 时必须提供 TARGET_HOST")


settings = Settings()
