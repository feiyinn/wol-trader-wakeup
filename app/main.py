from __future__ import annotations

import argparse
import logging
from datetime import datetime
from zoneinfo import ZoneInfo

from app.config import settings
from app.services.calendar_service import ensure_calendar_ready, is_today_trading_day
from app.services.log_service import setup_logging
from app.services.state_service import record_wake, should_skip_due_to_cooldown
from app.services.wol_service import is_host_online, send_wol

logger = logging.getLogger(__name__)


def cmd_init_calendar(force: bool) -> int:
    """初始化或刷新交易日历。

    用途：
        为容器首次启动或手工维护准备本地交易日历 JSON。
    参数：
        force: 是否强制重新下载并覆盖本地文件。
    返回值：
        成功时返回 0。
    异常/边界：
        当配置非法或下载失败时，由调用方统一捕获异常并记录日志。
    """
    settings.validate_for_calendar_init()
    calendar = ensure_calendar_ready(force=force)
    logger.info("✅ 交易日历已就绪：year=%s days=%s", calendar.year, len(calendar.trading_days))
    return 0


def cmd_check_trading_day() -> int:
    """检查今天是否交易日。

    用途：
        供容器内调试或定时任务前置验证使用。
    参数：
        无。
    返回值：
        交易日返回 0，非交易日返回 1。
    异常/边界：
        当时区或日历配置异常时，由调用方统一处理。
    """
    settings.validate_for_calendar_init()
    today = datetime.now(ZoneInfo(settings.timezone)).strftime("%Y-%m-%d")
    trading = is_today_trading_day()
    logger.info("🔍 今日交易日检查：date=%s trading_day=%s", today, trading)
    return 0 if trading else 1


def cmd_check_and_wake() -> int:
    """检查交易日并按需发送 WOL。

    用途：
        供 cron 在容器内定时调用，完成交易日判断、冷却保护与网络唤醒。
    参数：
        无。
    返回值：
        正常执行返回 0，配置错误返回 2。
    异常/边界：
        配置非法或运行时异常由主入口捕获并转为非零退出码。
    """
    settings.validate_for_wake()
    if not _should_wake_today():
        return 0

    if should_skip_due_to_cooldown():
        logger.info("⏳ 冷却时间未结束，跳过本次 WOL")
        return 0

    if settings.ping_before_wake and settings.target_host and is_host_online():
        logger.info("✅ 目标主机已在线，跳过 WOL：host=%s", settings.target_host)
        return 0

    send_wol()
    record_wake()
    logger.info("🚀 WOL 执行完成")
    return 0


def _should_wake_today() -> bool:
    """判断今天是否应该执行唤醒。

    用途：
        根据 `WOL_ACTIVE_MODE` 决定是每天执行，还是仅在交易日执行。
    参数：
        无。
    返回值：
        今日需要继续执行 WOL 返回 True，否则返回 False。
    异常/边界：
        当模式为 `Trade_Calendar` 时，会依赖本地交易日历并可能触发自动初始化。
    """
    if settings.wol_active_mode == "Daily":
        logger.info("📅 当前 WOL 模式为 Daily，跳过交易日判断")
        return True

    trading = is_today_trading_day()
    if not trading:
        logger.info("⏭️ 当前 WOL 模式为 Trade_Calendar，今日不是交易日，跳过 WOL")
        return False
    return True


def build_parser() -> argparse.ArgumentParser:
    """构建命令行参数解析器。

    用途：
        为容器内管理命令提供统一的子命令入口。
    参数：
        无。
    返回值：
        已配置完成的 ArgumentParser。
    异常/边界：
        无特殊边界条件。
    """
    parser = argparse.ArgumentParser(prog="wol-trader-wakeup")
    sub = parser.add_subparsers(dest="command", required=True)

    init_parser = sub.add_parser("init-calendar", help="初始化或刷新本地交易日历")
    init_parser.add_argument("--force", action="store_true", help="即使本地文件存在也强制刷新")

    sub.add_parser("check-trading-day", help="检查今天是否交易日")
    sub.add_parser("check-and-wake", help="检查交易日并在需要时发送 WOL")
    return parser


def main() -> None:
    """主程序入口。

    用途：
        初始化日志、解析命令并分发到对应业务逻辑。
    参数：
        无。
    返回值：
        无，函数通过 SystemExit 返回退出码。
    异常/边界：
        捕获所有未处理异常并输出日志，避免容器任务静默失败。
    """
    parser = build_parser()
    try:
        args = parser.parse_args()
        setup_logging()

        if args.command == "init-calendar":
            code = cmd_init_calendar(force=args.force)
        elif args.command == "check-trading-day":
            code = cmd_check_trading_day()
        elif args.command == "check-and-wake":
            code = cmd_check_and_wake()
        else:
            parser.print_help()
            code = 2
    except Exception as exc:
        logger.exception("❌ 程序执行失败：%s", exc)
        code = 2
    raise SystemExit(code)


if __name__ == "__main__":
    main()
