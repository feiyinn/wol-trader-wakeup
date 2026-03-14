from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import akshare as ak

from app.config import settings

logger = logging.getLogger(__name__)


@dataclass(slots=True)
class CalendarData:
    year: int
    updated_at: str
    trading_days: list[str]

    def to_dict(self) -> dict:
        """将交易日历对象转换为可序列化字典。

        用途：
            统一生成写入 JSON 文件所需的数据结构。
        参数：
            无。
        返回值：
            包含年份、更新时间和交易日列表的字典。
        异常/边界：
            无特殊边界条件。
        """
        return {
            "year": self.year,
            "updated_at": self.updated_at,
            "trading_days": self.trading_days,
        }


def _today() -> datetime:
    """获取当前时区下的当前时间。

    用途：
        统一所有交易日与状态时间的时区来源。
    参数：
        无。
    返回值：
        带时区信息的当前时间。
    异常/边界：
        若时区配置非法，会由 ZoneInfo 抛出异常。
    """
    return datetime.now(ZoneInfo(settings.timezone))


def _normalize_trade_date(value: object) -> str:
    """将交易日字段标准化为日期字符串。

    用途：
        把 akshare 返回的日期值统一转换为 `YYYY-MM-DD` 字符串。
    参数：
        value: akshare 返回的单个日期值，可能是字符串、时间戳或日期对象。
    返回值：
        标准化后的日期字符串。
    异常/边界：
        无法解析为日期时抛出 ValueError。
    """
    text = str(value).strip()
    if not text:
        raise ValueError("交易日字段为空，无法解析")

    for candidate in (text, text[:10]):
        try:
            return datetime.fromisoformat(candidate.replace("Z", "+00:00")).strftime("%Y-%m-%d")
        except ValueError:
            continue

    try:
        return datetime.strptime(text[:10], "%Y-%m-%d").strftime("%Y-%m-%d")
    except ValueError as exc:
        raise ValueError(f"无法解析交易日字段：{value!r}") from exc


def load_calendar(path: Path | None = None) -> CalendarData:
    """从本地 JSON 文件读取交易日历。

    用途：
        为每日交易日判断和刷新逻辑提供本地缓存读取能力。
    参数：
        path: 可选的目标文件路径，未提供时使用配置中的默认路径。
    返回值：
        解析后的 CalendarData 对象。
    异常/边界：
        文件不存在、内容缺字段或 JSON 非法时会抛出异常。
    """
    target = path or settings.calendar_file
    with target.open("r", encoding="utf-8") as file:
        data = json.load(file)
    return CalendarData(
        year=int(data["year"]),
        updated_at=data["updated_at"],
        trading_days=list(data["trading_days"]),
    )


def save_calendar(calendar: CalendarData, path: Path | None = None) -> None:
    """将交易日历写入本地 JSON 文件。

    用途：
        持久化下载结果，供后续每日任务快速读取。
    参数：
        calendar: 待保存的交易日历对象。
        path: 可选的目标文件路径，未提供时使用默认路径。
    返回值：
        无。
    异常/边界：
        父目录不存在时会自动创建。
    """
    target = path or settings.calendar_file
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("w", encoding="utf-8") as file:
        json.dump(calendar.to_dict(), file, ensure_ascii=False, indent=2)
        file.write("\n")


def download_calendar(year: int) -> CalendarData:
    """下载指定年份的真实交易日历。

    用途：
        使用 akshare 的新浪交易日日历数据源，抓取并提取目标年份的交易日列表。
    参数：
        year: 目标年份。
    返回值：
        标准化后的 CalendarData。
    异常/边界：
        数据源无返回、字段缺失或目标年份无数据时抛出异常。
    """
    logger.info("🔍 正在通过 akshare 获取交易日历：source=tool_trade_date_hist_sina year=%s", year)
    trade_dates_df = ak.tool_trade_date_hist_sina()
    if trade_dates_df is None or trade_dates_df.empty:
        raise RuntimeError("akshare 未返回任何交易日数据")
    if "trade_date" not in trade_dates_df.columns:
        raise ValueError("akshare 返回结果缺少 trade_date 字段")

    trading_days = sorted(
        {
            normalized_date
            for normalized_date in (_normalize_trade_date(value) for value in trade_dates_df["trade_date"].tolist())
            if normalized_date.startswith(f"{year}-")
        }
    )
    if not trading_days:
        raise RuntimeError(f"akshare 未返回 {year} 年的交易日数据")

    return CalendarData(
        year=year,
        updated_at=_today().isoformat(),
        trading_days=trading_days,
    )


def ensure_calendar_ready(force: bool = False) -> CalendarData:
    """确保本地交易日历已准备就绪。

    用途：
        在容器启动或每日任务执行前，自动处理初始化、缺失文件和跨年刷新。
    参数：
        force: 是否忽略现有文件并强制刷新。
    返回值：
        可直接使用的 CalendarData。
    异常/边界：
        当自动初始化被关闭且本地文件缺失时，会抛出 FileNotFoundError。
    """
    settings.ensure_dirs()
    current_year = _today().year
    target = settings.calendar_file

    if force:
        calendar = download_calendar(current_year)
        save_calendar(calendar)
        return calendar

    if not target.exists():
        if not settings.calendar_auto_init:
            raise FileNotFoundError(f"交易日历文件不存在，且已关闭自动初始化：{target}")
        logger.info("⏳ 本地交易日历不存在，开始自动初始化：path=%s", target)
        calendar = download_calendar(current_year)
        save_calendar(calendar)
        return calendar

    calendar = load_calendar(target)
    if settings.calendar_auto_refresh_yearly and calendar.year != current_year:
        logger.info("⏳ 交易日历年份已过期，准备刷新：old_year=%s new_year=%s", calendar.year, current_year)
        calendar = download_calendar(current_year)
        save_calendar(calendar)
    return calendar


def is_today_trading_day() -> bool:
    """判断今天是否为交易日。

    用途：
        为每日定时任务提供核心判断逻辑。
    参数：
        无。
    返回值：
        今天在交易日列表中返回 True，否则返回 False。
    异常/边界：
        当本地日历缺失且无法自动初始化时会抛出异常。
    """
    calendar = ensure_calendar_ready(force=False)
    today = _today().strftime("%Y-%m-%d")
    return today in set(calendar.trading_days)
