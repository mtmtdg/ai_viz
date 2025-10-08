# pyright: reportUnknownMemberType=none

import json
import re
from pathlib import Path
from typing import Any, Dict, cast

import pandas as pd
from chainlit import Step
from langchain_openai import ChatOpenAI

from src.config import settings
from src.logger import app_logger
from src.workflow.nodes.analyzer.analyzer_prompts import build_analysis_prompt
from src.workflow.state import WorkflowState

llm_analyze = ChatOpenAI(
    model="gpt-5",
    temperature=settings.openai_temperature,
    base_url=settings.openai_base_url,
    api_key=settings.openai_api_key,
)


async def analyzer_node(state: WorkflowState) -> WorkflowState:
    """
    数据分析节点: 理解数据特征,推断可视化意图

    输入: csv_path, user_request
    输出: data_info, data_sample, analysis_result
    """
    input_state = state

    csv_path = input_state["csv_path"]
    user_request = input_state["user_request"]

    async with Step(name="分析数据", type="llm") as step:
        app_logger.info("开始分析数据")

        # 验证CSV文件
        _validate_csv_data(csv_path)

        # 提取CSV数据特征
        data_info, data_sample = _extract_csv_features(csv_path)

        # 设置step输入
        step.input = f"CSV文件: {csv_path}\n用户需求: {user_request}\n数据列: {', '.join(data_info['columns'])}"

        # 构建分析prompt
        prompt = build_analysis_prompt(data_info, data_sample, user_request)

        # 调用LLM分析
        app_logger.info("调用LLM进行数据分析(模型: gpt-5)")
        response = await llm_analyze.ainvoke(prompt)
        content = response.text()

        # 解析LLM输出
        analysis_result = _parse_llm_json_output(content)

        app_logger.info(f"数据分析完成: {analysis_result['chart_type']}")
        app_logger.debug(f"分析结果: {json.dumps(analysis_result, ensure_ascii=False)}")

        # 设置step输出
        chart_type = analysis_result.get("chart_type", "未知")
        reason = analysis_result.get("reason", "")
        step.output = f"图表类型: {chart_type}\n选择理由: {reason}"

    output_state = cast(
        WorkflowState,
        input_state
        | {
            "data_info": data_info,
            "data_sample": data_sample,
            "analysis_result": analysis_result,
        },
    )

    if input_state["debug_dir"]:
        _save_analyzer_debug(input_state, output_state)

    return output_state


def _validate_csv_data(csv_path: str) -> None:
    """
    验证CSV数据是否有效

    Args:
        csv_path: CSV文件路径

    Raises:
        ValueError: CSV文件为空或无数据
    """
    df = pd.read_csv(csv_path)

    if df.empty:
        raise ValueError("CSV文件只有表头或无数据,无法生成可视化")

    if len(df.columns) == 0:
        raise ValueError("CSV文件没有列,无法生成可视化")


def _extract_csv_features(csv_path: str) -> tuple[Dict[str, Any], str]:
    """
    提取CSV数据特征

    Args:
        csv_path: CSV文件路径

    Returns:
        (data_info, data_sample): 数据基本信息和前5行样本
    """
    df = pd.read_csv(csv_path)

    data_info = {
        "shape": df.shape,
        "columns": df.columns.tolist(),
        "dtypes": {col: str(dtype) for col, dtype in df.dtypes.items()},
        "missing_values": {col: int(count) for col, count in df.isnull().sum().items() if count > 0},
    }

    data_sample = df.head(5).to_string(index=False)

    return data_info, data_sample


def _parse_llm_json_output(content: str) -> Dict[str, Any]:
    """
    解析LLM的JSON输出

    处理可能的markdown代码块包裹,然后解析JSON
    """
    # 清理markdown代码块标记
    cleaned = re.sub(r"```json\s*", "", content)
    cleaned = re.sub(r"```\s*", "", cleaned)
    cleaned = cleaned.strip()

    try:
        return json.loads(cleaned)
    except json.JSONDecodeError as e:
        app_logger.error(f"LLM返回的JSON格式错误: {cleaned[:200]}")
        raise ValueError(f"LLM返回的JSON格式错误: {e}\n原始响应: {cleaned}") from e


def _save_analyzer_debug(input_state: WorkflowState, output_state: WorkflowState) -> None:
    """保存分析节点的调试信息"""
    try:
        debug_output = {
            "user_request": input_state["user_request"],
            "data_info": output_state["data_info"],
            "data_sample": output_state["data_sample"],
            "analysis_result": output_state["analysis_result"],
        }

        debug_dir = Path(input_state["debug_dir"])
        debug_file = debug_dir / "01_analyze_result.json"
        debug_file.write_text(json.dumps(debug_output, ensure_ascii=False, indent=2), encoding="utf-8")
        app_logger.debug(f"创建调试文件: {debug_file}")
    except Exception as e:
        app_logger.warning(f"保存调试文件失败: {e}")
