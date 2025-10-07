import uuid
from contextvars import ContextVar
from typing import Dict

# 定义四个层级的上下文变量
trace_id_context: ContextVar[str] = ContextVar("trace_id", default="-")
session_id_context: ContextVar[str] = ContextVar("session_id", default="-")
thread_id_context: ContextVar[str] = ContextVar("thread_id", default="-")
user_id_context: ContextVar[str] = ContextVar("user_id", default="-")


def generate_trace_id() -> str:
    """生成唯一的跟踪ID"""
    return f"req_{uuid.uuid4().hex[:8]}"


def set_trace_context(
    user_id: str = "-",
    thread_id: str = "-",
    session_id: str = "-",
    trace_id: str = "",
) -> None:
    """设置完整的跟踪上下文

    Args:
        user_id: 用户ID (默认 "-")
        thread_id: 对话线程ID (默认 "-")
        session_id: 物理连接ID (默认 "-")
        trace_id: 请求跟踪ID (空字符串时自动生成)
    """
    user_id_context.set(user_id)
    thread_id_context.set(thread_id)
    session_id_context.set(session_id)
    trace_id_context.set(trace_id or generate_trace_id())


def get_trace_context() -> Dict[str, str]:
    """获取当前的跟踪上下文"""
    return {
        "trace_id": trace_id_context.get("-"),
        "session_id": session_id_context.get("-"),
        "thread_id": thread_id_context.get("-"),
        "user_id": user_id_context.get("-"),
    }


def clear_trace_context() -> None:
    """清除跟踪上下文"""
    trace_id_context.set("-")
    session_id_context.set("-")
    thread_id_context.set("-")
    user_id_context.set("-")


def get_trace_id() -> str:
    """获取当前trace_id"""
    return trace_id_context.get("-")


def get_session_id() -> str:
    """获取当前session_id"""
    return session_id_context.get("-")


def get_thread_id() -> str:
    """获取当前thread_id"""
    return thread_id_context.get("-")


def get_user_id() -> str:
    """获取当前user_id"""
    return user_id_context.get("-")
