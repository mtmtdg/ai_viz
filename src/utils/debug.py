from pathlib import Path

from src.config import settings
from src.utils.trace_context import get_trace_id

DEBUG_BASE_DIR = Path("debug_outputs")


def create_debug_dir_if_needed() -> str:
    """
    根据配置决定是否创建调试输出目录

    使用trace_id作为目录名

    Returns:
        如果enable_debug_output=true,返回调试目录路径
        否则返回空字符串
    """
    if not settings.enable_debug_output:
        return ""

    DEBUG_BASE_DIR.mkdir(exist_ok=True)
    trace_id = get_trace_id()
    debug_dir = DEBUG_BASE_DIR / trace_id
    debug_dir.mkdir(exist_ok=True)
    return str(debug_dir)
