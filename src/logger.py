# pyright: reportUnknownMemberType=none, reportUnknownVariableType=none

import logging
import sys
from typing import Any, Dict

from loguru import logger

from src.config import settings
from src.utils.trace_context import get_thread_id, get_trace_id, get_user_id

# 配置第三方库的日志级别(在配置logger之前)
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("chainlit").setLevel(logging.WARNING)
logging.getLogger("openai").setLevel(logging.WARNING)
logging.getLogger("docker").setLevel(logging.WARNING)


def add_context_filter(record: Dict[str, Any]) -> bool:
    """添加上下文信息到日志记录,确保总是有默认值"""
    record["extra"]["trace_id"] = get_trace_id() or "-"
    record["extra"]["thread_id"] = get_thread_id() or "-"
    record["extra"]["user_id"] = get_user_id() or "-"
    return True


# 控制台日志格式(彩色)
terminal_format = (
    "<green>{time:YYYY-MM-DD HH:mm:ss.SSS}</green> | "
    "<level>{level: <8}</level> | "
    "<blue>user:{extra[user_id]}</blue>|"
    "<cyan>thread:{extra[thread_id]}</cyan>|"
    "<yellow>trace:{extra[trace_id]}</yellow> | "
    "<cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> - "
    "<level>{message}</level>\n"
    "{exception}"
)

# 移除默认的handler
logger.remove()

# 添加控制台handler
logger.add(
    sys.stderr,
    format=terminal_format,
    level=settings.log_level_terminal.upper(),
    colorize=True,
    backtrace=True,
    diagnose=True,
    filter=add_context_filter,  # type:ignore
)

# 添加文件handler (JSON格式)
logger.add(
    "logs/app_{time:YYYY-MM-DD}.log",
    serialize=True,
    level=settings.log_level_file.upper(),
    rotation="00:00",
    retention="7 days",
    compression="gz",
    backtrace=False,
    diagnose=False,
    filter=add_context_filter,  # type:ignore
)

# 导出别名
app_logger = logger
