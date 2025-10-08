# pyright: reportUnknownMemberType=none
# pyright: reportUnknownVariableType=none
# pyright: reportUnknownParameterType=none

from typing import Literal

from langgraph.graph import END, StateGraph
from langgraph.graph.state import CompiledStateGraph

from src.workflow.nodes import analyzer_node, executor_node, generator_node
from src.workflow.state import WorkflowState


def create_workflow() -> CompiledStateGraph[WorkflowState, None, WorkflowState, WorkflowState]:
    """创建LangGraph工作流"""
    workflow: StateGraph[WorkflowState] = StateGraph(WorkflowState)

    # 添加节点
    workflow.add_node("analyzer_node", analyzer_node)
    workflow.add_node("generator_node", generator_node)
    workflow.add_node("executor_node", executor_node)

    # 添加边
    workflow.set_entry_point("analyzer_node")
    workflow.add_edge("analyzer_node", "generator_node")
    workflow.add_edge("generator_node", "executor_node")

    # 添加条件边
    workflow.add_conditional_edges(
        "executor_node",
        should_retry,
        {
            "success": END,
            "retry": "generator_node",
            "failed": END,
        },
    )

    return workflow.compile()


def should_retry(state: WorkflowState) -> Literal["success", "retry", "failed"]:
    """
    条件边: 判断是否需要重试

    Returns:
        "success": 执行成功,结束流程
        "retry": 需要重试,回到generate_code
        "failed": 失败且不再重试,结束流程
    """
    if state.get("execution_success", False):
        return "success"

    retry_count = state.get("retry_count", 0)
    max_retries = state.get("max_retries", 3)

    if retry_count >= max_retries:
        return "failed"

    # 检查是否是致命错误(不应重试)
    error_msg = state.get("execution_error", "")
    fatal_errors = ["MemoryError", "SystemExit", "Docker镜像", "Docker未启动"]

    if any(fatal in error_msg for fatal in fatal_errors):
        return "failed"

    return "retry"
