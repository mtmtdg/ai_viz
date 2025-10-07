from pathlib import Path

from src.config import settings
from src.logger import app_logger
from src.sandbox.docker_executor import execute_in_docker, get_debug_dir
from src.workflow.nodes.context import set_debug_dir
from src.workflow.state import WorkflowState


def execute_code(state: WorkflowState) -> WorkflowState:
    """
    代码执行节点: 在Docker沙盒中执行生成的代码

    输入: generated_code, csv_path
    输出: execution_success, output_image_path(成功时), execution_error(失败时)
    """
    code = state.get("generated_code", "")
    csv_path = state.get("csv_path", "")

    debug_dir = _get_or_create_debug_dir(state)

    app_logger.info("在Docker沙盒中执行代码")
    success, output_path, error_msg = execute_in_docker(code, csv_path, debug_dir)

    _log_container_output(debug_dir)

    if success:
        return _handle_success(state, output_path, debug_dir)

    return _handle_failure(state, error_msg, debug_dir)


def _get_or_create_debug_dir(state: WorkflowState) -> Path:
    """获取或创建debug目录"""
    debug_dir_str = state.get("debug_dir", "")

    if not debug_dir_str:
        app_logger.warning("execute_code: debug_dir未设置,创建新目录")
        debug_dir = get_debug_dir()
        set_debug_dir(debug_dir)
        return debug_dir

    debug_dir = Path(debug_dir_str)
    set_debug_dir(debug_dir)
    return debug_dir


def _log_container_output(debug_dir: Path) -> None:
    """读取并打印完整的容器输出日志"""
    container_log_path = debug_dir / "container_output.log"

    if not container_log_path.exists():
        app_logger.warning("未找到container_output.log文件")
        return

    container_output = container_log_path.read_text(encoding="utf-8")
    app_logger.debug(f"Docker容器完整输出:\n{container_output}")


def _handle_success(state: WorkflowState, output_path: str, debug_dir: Path) -> WorkflowState:
    """处理执行成功的情况"""
    app_logger.info("代码执行成功")

    if settings.enable_debug_output and debug_dir:
        (debug_dir / "03_execution_success.txt").write_text(f"执行成功\n输出图片: {output_path}", encoding="utf-8")

    return WorkflowState(
        csv_path=state["csv_path"],
        user_request=state["user_request"],
        data_info=state["data_info"],
        data_sample=state["data_sample"],
        analysis_result=state["analysis_result"],
        generated_code=state["generated_code"],
        execution_success=True,
        output_image_path=output_path,
        execution_error="",
        retry_count=state["retry_count"],
        max_retries=state["max_retries"],
        debug_dir=str(debug_dir),
    )


def _handle_failure(state: WorkflowState, error_msg: str, debug_dir: Path) -> WorkflowState:
    """处理执行失败的情况"""
    app_logger.error(f"代码执行失败:\n{error_msg}")

    previous_code = state.get("generated_code", "")
    if previous_code:
        code_lines = previous_code.split("\n")
        app_logger.error(
            f"失败代码(gpt-5-codex生成): 共{len(code_lines)}行, {len(previous_code)}字符 | "
            f"首行: {code_lines[0][:50] if code_lines else ''}... | "
            f"末行: ...{code_lines[-1][-50:] if code_lines else ''}"
        )

    if settings.enable_debug_output and debug_dir:
        retry_suffix = f"_retry{state['retry_count']}" if state["retry_count"] > 0 else ""
        (debug_dir / f"03_execution_error{retry_suffix}.txt").write_text(error_msg, encoding="utf-8")

    return WorkflowState(
        csv_path=state["csv_path"],
        user_request=state["user_request"],
        data_info=state["data_info"],
        data_sample=state["data_sample"],
        analysis_result=state["analysis_result"],
        generated_code=state["generated_code"],
        execution_success=False,
        output_image_path="",
        execution_error=error_msg,
        retry_count=state["retry_count"] + 1,
        max_retries=state["max_retries"],
        debug_dir=str(debug_dir),
    )
