from contextvars import ContextVar
from pathlib import Path
from typing import Optional

debug_dir_context: ContextVar[Optional[Path]] = ContextVar("debug_dir", default=None)


def set_debug_dir(debug_dir: Path) -> None:
    """设置当前执行的debug目录"""
    debug_dir_context.set(debug_dir)


def get_debug_dir() -> Optional[Path]:
    """获取当前执行的debug目录"""
    return debug_dir_context.get()
