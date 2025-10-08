import re
from pathlib import Path
from typing import cast

from chainlit import Step
from openai import AsyncOpenAI

from src.config import settings
from src.logger import app_logger
from src.workflow.nodes.generator.generator_prompts import build_generate_prompt
from src.workflow.state import WorkflowState

openai_client = AsyncOpenAI(
    base_url=settings.openai_base_url,
    api_key=settings.openai_api_key.get_secret_value(),
)


async def generator_node(state: WorkflowState) -> WorkflowState:
    """
    代码生成节点: 生成可执行的Python可视化代码

    输入: analysis_result, data_info, data_sample, user_request, execution_error(可选)
    输出: generated_code
    """
    input_state = state

    # 提取输入
    error_feedback = input_state["execution_error"]
    previous_code = input_state["generated_code"]
    retry_count = input_state["retry_count"]

    # 确定step名称
    step_name = f"生成代码(重试{retry_count})" if retry_count > 0 else "生成代码"

    async with Step(name=step_name, type="llm") as step:
        # 记录重试日志
        if error_feedback and previous_code:
            app_logger.info("上次代码执行出错,现在再次生成代码")

        # 设置step输入
        chart_type = input_state["analysis_result"].get("chart_type", "未知")
        if error_feedback:
            error_preview = error_feedback[:200] + "..." if len(error_feedback) > 200 else error_feedback
            step.input = f"图表类型: {chart_type}\n上次执行错误: {error_preview}"
        else:
            step.input = f"图表类型: {chart_type}\n用户需求: {input_state['user_request']}"

        # 构建prompt
        prompt = build_generate_prompt(
            input_state["analysis_result"],
            input_state["data_info"],
            input_state["data_sample"],
            input_state["user_request"],
            error_feedback if error_feedback else None,
            previous_code if error_feedback else None,
        )

        _log_prompt(prompt)

        # 调用LLM生成代码
        app_logger.info("调用LLM生成可视化代码(模型: gpt-5-codex)")
        response = await openai_client.responses.create(
            model="gpt-5-codex",
            input=[{"role": "user", "content": prompt}],
        )
        code = _clean_code(response.output_text)

        _log_generated_code(code)

        # 设置step输出
        code_preview = code[:200] + "..." if len(code) > 200 else code
        step.output = f"生成代码({len(code)}字符):\n```python\n{code_preview}\n```"

    # 构建输出状态
    output_state = cast(WorkflowState, input_state | {"generated_code": code})

    # 保存debug信息
    if input_state["debug_dir"]:
        _save_generator_debug(input_state, output_state)

    return output_state


def _log_prompt(prompt: str) -> None:
    """打印prompt摘要"""
    if len(prompt) > 700:
        prompt_preview = prompt[:500] + "\n...[中间省略]...\n" + prompt[-200:]
    else:
        prompt_preview = prompt
    app_logger.debug(f"代码生成节点输入(Prompt):\n{prompt_preview}")


def _clean_code(code: str) -> str:
    """清理markdown代码块标记"""
    code = re.sub(r"```python\s*", "", code)
    code = re.sub(r"```\s*", "", code)
    return code.strip()


def _log_generated_code(code: str) -> None:
    """打印生成代码摘要"""
    code_lines = code.split("\n")
    first_line = code_lines[0] if code_lines else ""
    last_line = code_lines[-1] if code_lines else ""

    app_logger.debug(
        f"生成代码: 共{len(code_lines)}行, {len(code)}字符 | 首行: {first_line[:50]}... | 末行: ...{last_line[-50:]}"
    )


def _save_generator_debug(input_state: WorkflowState, output_state: WorkflowState) -> None:
    """保存代码生成节点的调试信息"""
    try:
        debug_dir = Path(input_state["debug_dir"])
        retry_count = input_state["retry_count"]
        retry_suffix = f"_retry{retry_count}" if retry_count > 0 else ""

        # 保存生成的代码
        generated_code = output_state["generated_code"]
        code_file = debug_dir / f"02_generated_code{retry_suffix}.py"
        code_file.write_text(generated_code, encoding="utf-8")
        app_logger.debug(f"创建调试文件: {code_file}")

        # 保存错误反馈(如果是重试)
        error_feedback = input_state["execution_error"]
        if error_feedback:
            error_file = debug_dir / f"02_error_feedback{retry_suffix}.txt"
            error_file.write_text(error_feedback, encoding="utf-8")
            app_logger.debug(f"创建调试文件: {error_file}")

        # 保存上次代码(如果有错误且有上次代码)
        previous_code = input_state["generated_code"]
        if error_feedback and previous_code:
            previous_file = debug_dir / f"02_previous_code{retry_suffix}.txt"
            previous_file.write_text(previous_code, encoding="utf-8")
            app_logger.debug(f"创建调试文件: {previous_file}")
    except Exception as e:
        app_logger.warning(f"保存调试文件失败: {e}")
