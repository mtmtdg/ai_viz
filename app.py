# pyright: reportUnknownMemberType=none, reportUnknownVariableType=none, reportUnknownParameterType=none, reportUnknownArgumentType=none

from typing import Any, Callable, Dict, List

import chainlit as cl

from src.logger import app_logger
from src.utils.trace_context import set_trace_context
from src.workflow.graph import create_workflow


@cl.on_chat_start
async def start():
    """应用启动时的欢迎消息"""
    await cl.Message(content="欢迎使用AI数据可视化工具!\n\n请上传CSV文件并描述您的可视化需求。").send()


@cl.on_message
async def main(message: cl.Message):
    """处理用户消息"""
    # 获取Chainlit会话信息
    session = cl.context.session
    session_id = session.id if session else "-"
    thread_id = getattr(session, "thread_id", "-") if session else "-"
    user_id = session.user.identifier if (session and session.user) else "-"

    # 设置链路跟踪上下文
    set_trace_context(user_id=user_id, thread_id=thread_id, session_id=session_id)

    app_logger.info("收到用户请求")

    # 检查是否有文件上传
    if not message.elements:
        app_logger.warning("用户未上传文件")
        await cl.Message(content="请上传CSV文件").send()
        return

    # 获取上传的文件
    csv_file = message.elements[0]
    csv_path = csv_file.path

    # 验证文件路径
    if not csv_path:
        app_logger.error("文件路径无效")
        await cl.Message(content="上传的文件路径无效,请重新上传").send()
        return

    # 验证文件类型
    if not csv_path.endswith(".csv"):
        app_logger.warning(f"文件类型错误: {csv_path}")
        await cl.Message(content="只支持CSV文件,请上传.csv格式的文件").send()
        return

    user_request = message.content if message.content else "可视化这个数据"
    app_logger.info(f"处理CSV文件: {csv_path}, 用户需求: {user_request}")

    # 创建进度消息
    progress_msg = await cl.Message(content="正在分析数据...").send()

    try:
        # 创建工作流
        workflow = create_workflow()

        # 初始化状态
        from src.workflow.state import WorkflowState

        initial_state = WorkflowState(
            csv_path=csv_path,
            user_request=user_request,
            data_info={},
            data_sample="",
            analysis_result={},
            generated_code="",
            execution_success=False,
            output_image_path="",
            execution_error="",
            retry_count=0,
            max_retries=3,
            debug_dir="",
        )

        # 执行工作流
        app_logger.info("开始执行工作流")
        result = await workflow.ainvoke(initial_state)

        # 检查最终结果
        if not result.get("execution_success"):
            await _handle_failure(result, progress_msg)
            return

        await _handle_success(result, progress_msg)

    except Exception as e:
        app_logger.exception(f"处理请求时发生异常: {e}")
        progress_msg.content = f"处理失败: {str(e)}"
        await progress_msg.update()


async def _handle_success(result: Dict[str, Any], progress_msg: cl.Message) -> None:
    """处理执行成功的情况"""
    output_image_path = result["output_image_path"]
    analysis_result = result.get("analysis_result", {})

    app_logger.info("图表生成成功")
    app_logger.debug(f"图表保存位置: {output_image_path}")

    progress_msg.content = "图表生成成功!"
    await progress_msg.update()

    analysis_text = _build_analysis_text(analysis_result)
    await cl.Message(
        content=analysis_text + "生成的可视化图表:",
        elements=[cl.Image(path=output_image_path, name="output.png", display="inline")],
    ).send()


async def _handle_failure(result: Dict[str, Any], progress_msg: cl.Message) -> None:
    """处理执行失败的情况"""
    error_msg = result.get("execution_error", "未知错误")
    retry_count = result.get("retry_count", 0)
    app_logger.error(f"图表生成失败(重试{retry_count}次): {error_msg}")

    friendly_error = _make_error_friendly(error_msg)
    progress_msg.content = f"无法生成图表(已重试{retry_count}次)\n\n错误信息:\n{friendly_error}"
    await progress_msg.update()


def _build_analysis_text(analysis_result: Dict[str, Any]) -> str:
    """构建分析说明文本"""
    if not analysis_result:
        return ""

    parts = ["## 可视化分析\n\n"]

    chart_type = analysis_result.get("chart_type", "")
    if chart_type:
        parts.append(f"**图表类型**: {chart_type}\n\n")

    dimension_analysis = analysis_result.get("dimension_analysis", {})
    if dimension_analysis:
        parts.extend(_build_dimension_text(dimension_analysis))

    reason = analysis_result.get("reason", "")
    if reason:
        parts.append(f"**选择理由**: {reason}\n\n")

    return "".join(parts)


def _build_dimension_text(dimension_analysis: Dict[str, Any]) -> List[str]:
    """构建维度分析文本"""
    parts = []

    dims = dimension_analysis.get("dimensions", [])
    if dims:
        parts.append(f"**数据维度**: {', '.join(dims)}\n\n")

    selected = dimension_analysis.get("selected_dimensions", [])
    if selected:
        parts.append(f"**展示维度**: {', '.join(selected)}\n\n")

    strategy = dimension_analysis.get("aggregation_strategy", "")
    if strategy:
        parts.append(f"**处理策略**: {strategy}\n\n")

    return parts


def _make_error_friendly(error: str) -> str:
    """将技术错误转换为用户友好的提示"""
    error_mapping: Dict[str, Callable[[str], str]] = {
        "KeyError": lambda e: f"数据列名错误,请检查CSV文件的列名\n\n详细: {e}",
        "Docker镜像": lambda _: "Docker沙盒镜像未构建,请运行: docker build -t dataviz-sandbox:latest ./docker",
        "SyntaxError": lambda e: f"生成的代码有语法错误\n\n详细: {e}",
    }

    for key, handler in error_mapping.items():
        if key in error:
            return handler(error)

    if "Docker" in error and "连接" in error:
        return "无法连接到Docker,请确保Docker已启动"

    if "超时" in error or "timeout" in error.lower():
        return "代码执行时间过长,请简化需求或减少数据量"

    return error
