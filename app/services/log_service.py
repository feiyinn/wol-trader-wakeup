from __future__ import annotations

import logging
from logging.handlers import RotatingFileHandler

from app.config import settings


def setup_logging() -> None:
    """初始化应用日志。

    用途：
        同时将日志输出到容器标准输出和持久化日志文件，便于群晖查看与排障。
    参数：
        无。
    返回值：
        无。
    异常/边界：
        若根日志器已有处理器，则直接复用，避免重复注册。
    """
    settings.ensure_dirs()
    root = logging.getLogger()
    if root.handlers:
        return

    level = getattr(logging, settings.log_level.upper(), logging.INFO)
    root.setLevel(level)

    fmt = logging.Formatter("%(asctime)s [%(levelname)s] %(message)s")

    stream_handler = logging.StreamHandler()
    stream_handler.setFormatter(fmt)
    root.addHandler(stream_handler)

    file_handler = RotatingFileHandler(settings.run_log_file, maxBytes=1_000_000, backupCount=3)
    file_handler.setFormatter(fmt)
    root.addHandler(file_handler)
