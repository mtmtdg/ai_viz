import shutil
from pathlib import Path
from typing import cast

from chainlit import Step, make_async

from src.logger import app_logger
from src.sandbox.docker_executor import execute_in_docker
from src.workflow.state import WorkflowState


async def executor_node(state: WorkflowState) -> WorkflowState:
    """
    代码执行节点: 在Docker沙盒中执行生成的代码

    职责:
    1. 调用sandbox执行代码
    2. 从sandbox获取生成的文件(output.png)
    3. 更新workflow状态

    输入: generated_code, csv_path
    输出: execution_success, output_image_path(成功时), execution_error(失败时)
    """
    input_state = state

    code = input_state["generated_code"]
    csv_path = input_state["csv_path"]
    retry_count = input_state["retry_count"]

    # 确定step名称
    step_name = f"执行代码(重试{retry_count})" if retry_count > 0 else "执行代码"

    async with Step(name=step_name, type="tool") as step:
        # 设置step输入
        code_lines = len(code.split("\n"))
        step.input = f"执行{code_lines}行Python代码"

        # 1. 调用sandbox执行代码
        app_logger.info("在Docker沙盒中执行代码")
        result = await make_async(execute_in_docker)(code, csv_path)

        # 失败路径: early return
        if result.exit_code != 0:
            app_logger.error(f"代码执行失败(退出码{result.exit_code})")
            combined_output_str = result.combined_output.decode("utf-8")
            app_logger.debug(f"容器输出:\n{combined_output_str}")

            # 设置step输出(失败)
            error_preview = combined_output_str[:300] + "..." if len(combined_output_str) > 300 else combined_output_str
            step.output = f"执行失败(退出码{result.exit_code}):\n{error_preview}"

            output_state = cast(
                WorkflowState,
                input_state
                | {
                    "execution_success": False,
                    "output_image_path": "",
                    "execution_error": combined_output_str,
                    "retry_count": input_state["retry_count"] + 1,
                },
            )

            if input_state["debug_dir"]:
                _save_failure_debug(input_state, output_state)

            return output_state

        # 2. 从sandbox获取生成的文件(output.png)
        output_png = result.workspace_dir / "output.png"
        if not output_png.exists():
            app_logger.error("未生成output.png")
            combined_output_str = result.combined_output.decode("utf-8")
            app_logger.debug(f"容器输出:\n{combined_output_str}")

            # 设置step输出(失败)
            step.output = f"未生成output.png\n容器输出: {combined_output_str[:200]}..."

            output_state = cast(
                WorkflowState,
                input_state
                | {
                    "execution_success": False,
                    "output_image_path": "",
                    "execution_error": f"未生成output.png\n容器输出:\n{combined_output_str}",
                    "retry_count": input_state["retry_count"] + 1,
                },
            )

            if input_state["debug_dir"]:
                _save_failure_debug(input_state, output_state)

            return output_state

        # 成功路径
        app_logger.info("代码执行成功,已生成图片")

        # 设置step输出(成功)
        step.output = f"成功生成图片: {output_png.name}"

        output_state = cast(
            WorkflowState,
            input_state
            | {
                "execution_success": True,
                "output_image_path": str(output_png),
                "execution_error": "",
            },
        )

        if input_state["debug_dir"]:
            _save_success_debug(input_state, output_state)

        return output_state


def _save_success_debug(input_state: WorkflowState, output_state: WorkflowState) -> None:
    """保存执行成功的调试信息"""
    try:
        debug_dir = Path(input_state["debug_dir"])
        output_path = output_state["output_image_path"]

        image_file = debug_dir / "output.png"
        shutil.copy(output_path, image_file)
        app_logger.debug(f"复制输出图片: {image_file}")

        success_file = debug_dir / "03_execution_success.txt"
        success_file.write_text(f"执行成功\n输出图片: {output_path}", encoding="utf-8")
        app_logger.debug(f"创建调试文件: {success_file}")
    except Exception as e:
        app_logger.warning(f"保存调试文件失败: {e}")


def _save_failure_debug(input_state: WorkflowState, output_state: WorkflowState) -> None:
    """保存执行失败的调试信息"""
    try:
        debug_dir = Path(input_state["debug_dir"])
        retry_count = input_state["retry_count"]
        retry_suffix = f"_retry{retry_count}" if retry_count > 0 else ""

        error_msg = output_state["execution_error"]
        error_file = debug_dir / f"03_execution_error{retry_suffix}.txt"
        error_file.write_text(error_msg, encoding="utf-8")
        app_logger.debug(f"创建调试文件: {error_file}")
    except Exception as e:
        app_logger.warning(f"保存调试文件失败: {e}")
