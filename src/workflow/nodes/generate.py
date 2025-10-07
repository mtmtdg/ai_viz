import re
from pathlib import Path

from openai import AsyncOpenAI

from src.config import settings
from src.logger import app_logger
from src.prompts.generate import get_generate_prompt
from src.workflow.nodes.context import debug_dir_context, set_debug_dir
from src.workflow.state import WorkflowState

openai_client = AsyncOpenAI(
    base_url=settings.openai_base_url,
    api_key=settings.openai_api_key.get_secret_value(),
)


async def generate_code(state: WorkflowState) -> WorkflowState:
    """
    代码生成节点: 生成可执行的Python可视化代码

    输入: analysis_result, data_info, data_sample, user_request, execution_error(可选)
    输出: generated_code
    """
    _set_debug_context(state)

    error_feedback = state.get("execution_error", "")
    previous_code = state.get("generated_code", "")
    previous_code_to_pass = _determine_previous_code(error_feedback, previous_code)

    prompt = get_generate_prompt(
        state["analysis_result"],
        state["data_info"],
        state["data_sample"],
        state["user_request"],
        error_feedback if error_feedback else None,
        previous_code_to_pass,
    )

    _log_prompt(prompt)

    app_logger.info("调用LLM生成可视化代码(模型: gpt-5-codex)")
    response = await openai_client.responses.create(
        model="gpt-5-codex",
        input=[{"role": "user", "content": prompt}],
    )
    code = _clean_code(response.output_text)

    _log_generated_code(code)
    _save_debug_files(state, code, error_feedback, previous_code_to_pass)

    return WorkflowState(
        csv_path=state["csv_path"],
        user_request=state["user_request"],
        data_info=state["data_info"],
        data_sample=state["data_sample"],
        analysis_result=state["analysis_result"],
        generated_code=code,
        execution_success=False,
        output_image_path="",
        execution_error="",
        retry_count=state["retry_count"],
        max_retries=state["max_retries"],
        debug_dir=state.get("debug_dir", ""),
    )


def _set_debug_context(state: WorkflowState) -> None:
    """设置debug目录上下文"""
    if state.get("debug_dir"):
        set_debug_dir(Path(state["debug_dir"]))


def _determine_previous_code(error_feedback: str, previous_code: str) -> str | None:
    """判断是否需要传递previous_code"""
    if not error_feedback:
        return None

    if not previous_code:
        app_logger.warning("重试生成代码(无上次代码)")
        return None

    app_logger.warning("重试生成代码")
    return previous_code


def _clean_code(code: str) -> str:
    """清理markdown代码块标记"""
    code = re.sub(r"```python\s*", "", code)
    code = re.sub(r"```\s*", "", code)
    return code.strip()


def _log_prompt(prompt: str) -> None:
    """打印prompt摘要"""
    if len(prompt) > 700:
        prompt_preview = prompt[:500] + "\n...[中间省略]...\n" + prompt[-200:]
    else:
        prompt_preview = prompt
    app_logger.debug(f"代码生成节点输入(Prompt):\n{prompt_preview}")


def _log_generated_code(code: str) -> None:
    """打印生成代码摘要"""
    code_lines = code.split("\n")
    first_line = code_lines[0] if code_lines else ""
    last_line = code_lines[-1] if code_lines else ""

    app_logger.debug(
        f"生成代码: 共{len(code_lines)}行, {len(code)}字符 | 首行: {first_line[:50]}... | 末行: ...{last_line[-50:]}"
    )


def _save_debug_files(state: WorkflowState, code: str, error_feedback: str, previous_code: str | None) -> None:
    """保存生成的代码到debug目录"""
    if not settings.enable_debug_output:
        return

    debug_dir = debug_dir_context.get()
    if not debug_dir:
        return

    retry_suffix = f"_retry{state['retry_count']}" if state["retry_count"] > 0 else ""
    (debug_dir / f"02_generated_code{retry_suffix}.py").write_text(code, encoding="utf-8")

    if error_feedback:
        (debug_dir / f"02_error_feedback{retry_suffix}.txt").write_text(error_feedback, encoding="utf-8")

    if previous_code:
        (debug_dir / f"02_previous_code{retry_suffix}.txt").write_text(previous_code, encoding="utf-8")
