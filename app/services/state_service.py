from __future__ import annotations

import json
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from app.config import settings


def _read_state() -> dict:
    """读取本地状态文件。

    用途：
        为冷却时间判断提供最近一次唤醒时间。
    参数：
        无。
    返回值：
        状态字典；文件不存在时返回空字典。
    异常/边界：
        JSON 非法时会抛出解析异常。
    """
    path = settings.state_file
    if not path.exists():
        return {}
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def _write_state(data: dict) -> None:
    """写入本地状态文件。

    用途：
        将最近一次唤醒时间持久化到数据目录。
    参数：
        data: 待写入的状态字典。
    返回值：
        无。
    异常/边界：
        父目录不存在时会自动创建。
    """
    settings.state_file.parent.mkdir(parents=True, exist_ok=True)
    with settings.state_file.open("w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
        f.write("\n")


def should_skip_due_to_cooldown() -> bool:
    """判断当前是否处于唤醒冷却期。

    用途：
        避免 cron 重复触发或容器重启后短时间内重复发送 WOL。
    参数：
        无。
    返回值：
        仍在冷却时间内返回 True，否则返回 False。
    异常/边界：
        状态文件缺失时视为不在冷却期。
    """
    state = _read_state()
    last = state.get("last_wake_at")
    if not last:
        return False
    last_dt = datetime.fromisoformat(last)
    now = datetime.now(ZoneInfo(settings.timezone))
    return now - last_dt < timedelta(minutes=settings.cooldown_minutes)


def record_wake() -> None:
    """记录本次唤醒时间。

    用途：
        在成功发送 WOL 后更新状态文件，为后续冷却判断提供依据。
    参数：
        无。
    返回值：
        无。
    异常/边界：
        写文件失败时会抛出异常。
    """
    now = datetime.now(ZoneInfo(settings.timezone))
    _write_state({"last_wake_at": now.isoformat()})
