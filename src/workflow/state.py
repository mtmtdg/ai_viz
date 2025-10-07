from typing import Any, Dict, TypedDict


class WorkflowState(TypedDict):
    """LangGraph工作流状态定义"""

    # === 输入阶段 ===
    csv_path: str  # CSV文件路径
    user_request: str  # 用户需求描述

    # === 数据分析阶段 ===
    data_info: Dict[str, Any]  # 数据基本信息(形状/列名/类型/缺失值)
    data_sample: str  # 数据样本
    analysis_result: Dict[str, Any]  # LLM分析结果

    # === 代码生成阶段 ===
    generated_code: str  # 生成的Python代码

    # === 代码执行阶段 ===
    execution_success: bool  # 执行是否成功
    output_image_path: str  # 输出图片路径
    execution_error: str  # 执行错误信息

    # === 重试控制 ===
    retry_count: int  # 当前重试次数
    max_retries: int  # 最大重试次数(默认3)

    # === 调试目录 ===
    debug_dir: str  # 调试输出目录
