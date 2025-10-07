# pyright: reportUnknownMemberType=none

import json
import re
import shutil
from pathlib import Path
from typing import Any, Dict

import pandas as pd
from langchain_openai import ChatOpenAI

from src.config import settings
from src.logger import app_logger
from src.prompts.analyze import get_analyze_prompt
from src.sandbox.docker_executor import get_debug_dir
from src.utils.temp_files import create_temp_csv
from src.workflow.nodes.context import set_debug_dir
from src.workflow.state import WorkflowState

llm_analyze = ChatOpenAI(
    model="gpt-5",
    temperature=settings.openai_temperature,
    base_url=settings.openai_base_url,
    api_key=settings.openai_api_key,
)


async def analyze_data(state: WorkflowState) -> WorkflowState:
    """
    数据分析节点: 理解数据特征,推断可视化意图

    输入: csv_path, user_request
    输出: data_info, data_sample, analysis_result
    """
    debug_dir = _initialize_debug_dir(state)
    csv_path_to_use = _backup_csv(state, debug_dir)
    user_request = state["user_request"]

    app_logger.info("开始分析数据")

    df = _read_csv(csv_path_to_use)
    data_info = _extract_data_info(df)
    data_sample = df.head(5).to_string()

    analysis_result = await _call_llm_analyze(data_info, data_sample, user_request)

    _save_debug_output(debug_dir, user_request, data_info, data_sample, analysis_result)

    return WorkflowState(
        csv_path=csv_path_to_use,
        user_request=state["user_request"],
        data_info=data_info,
        data_sample=data_sample,
        analysis_result=analysis_result,
        generated_code="",
        execution_success=False,
        output_image_path="",
        execution_error="",
        retry_count=state["retry_count"],
        max_retries=state["max_retries"],
        debug_dir=str(debug_dir),
    )


def _initialize_debug_dir(state: WorkflowState) -> Path:
    """初始化或获取debug目录"""
    if not state.get("debug_dir"):
        debug_dir = get_debug_dir()
        set_debug_dir(debug_dir)
        return debug_dir

    debug_dir = Path(state["debug_dir"])
    set_debug_dir(debug_dir)
    return debug_dir


def _backup_csv(state: WorkflowState, debug_dir: Path) -> str:
    """备份CSV文件"""
    if not state.get("debug_dir"):
        csv_path = state["csv_path"]
        temp_csv = create_temp_csv(csv_path)

        if settings.enable_debug_output:
            csv_backup = debug_dir / "input.csv"
            shutil.copy(csv_path, csv_backup)

        return str(temp_csv)

    return str(debug_dir / "input.csv") if state.get("debug_dir") else state["csv_path"]


def _read_csv(csv_path: str) -> pd.DataFrame:
    """读取CSV文件"""
    try:
        df = pd.read_csv(csv_path)
        app_logger.debug(f"CSV文件读取成功, 形状: {df.shape}")
        return df
    except Exception as e:
        app_logger.error(f"读取CSV文件失败: {e}")
        raise ValueError(f"无法读取CSV文件: {e}") from e


def _extract_data_info(df: pd.DataFrame) -> Dict[str, Any]:
    """提取数据基本信息"""
    return {
        "shape": df.shape,
        "columns": df.columns.tolist(),
        "dtypes": {col: str(dtype) for col, dtype in df.dtypes.items()},
        "missing_values": df.isnull().sum().to_dict(),
    }


async def _call_llm_analyze(data_info: Dict[str, Any], data_sample: str, user_request: str) -> Dict[str, Any]:
    """调用LLM进行数据分析"""
    prompt = get_analyze_prompt(data_info, data_sample, user_request)

    app_logger.info("调用LLM进行数据分析(模型: gpt-5)")
    response = await llm_analyze.ainvoke(prompt)
    content = response.text()

    content = _clean_markdown(content)
    analysis_result = _parse_json(content)

    app_logger.info(f"数据分析完成: {analysis_result.get('chart_type', 'unknown')}")

    analysis_json = json.dumps(analysis_result, ensure_ascii=False, indent=2)
    app_logger.debug(f"分析节点输出:\n{analysis_json}")

    return analysis_result


def _clean_markdown(content: str) -> str:
    """清理markdown代码块标记"""
    content = re.sub(r"```json\s*", "", content)
    content = re.sub(r"```\s*", "", content)
    return content.strip()


def _parse_json(content: str) -> Dict[str, Any]:
    """解析JSON内容"""
    try:
        return json.loads(content)
    except json.JSONDecodeError as e:
        app_logger.error(f"LLM返回的JSON格式错误: {content[:200]}")
        raise ValueError(f"LLM返回的JSON格式错误: {e}\n原始响应: {content}") from e


def _save_debug_output(
    debug_dir: Path,
    user_request: str,
    data_info: Dict[str, Any],
    data_sample: str,
    analysis_result: Dict[str, Any],
) -> None:
    """保存分析结果到debug目录"""
    if not settings.enable_debug_output or not debug_dir:
        return

    debug_output = {
        "user_request": user_request,
        "data_info": data_info,
        "data_sample": data_sample,
        "analysis_result": analysis_result,
    }
    (debug_dir / "01_analyze_result.json").write_text(
        json.dumps(debug_output, ensure_ascii=False, indent=2), encoding="utf-8"
    )
