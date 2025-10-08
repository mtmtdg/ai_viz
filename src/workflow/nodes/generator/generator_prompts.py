from typing import Any, Dict, Optional


def build_generate_prompt(
    analysis_result: Dict[str, Any],
    data_info: Dict[str, Any],
    data_sample: str,
    user_request: str,
    error_feedback: Optional[str] = None,
    previous_code: Optional[str] = None,
) -> str:
    """
    构建代码生成Prompt

    Args:
        analysis_result: 数据分析结果
        data_info: 数据基本信息
        data_sample: 数据样本
        user_request: 用户需求描述
        error_feedback: 错误反馈(重试时使用)
        previous_code: 上次生成的代码(重试时使用)

    Returns:
        格式化的Prompt字符串
    """
    error_section = ""
    if error_feedback and previous_code:
        error_section = f"""
## 上次执行失败

错误信息:
{error_feedback}

上次的代码:
```python
{previous_code}
```
"""
    elif error_feedback:
        error_section = f"""
## 上次执行失败
{error_feedback}
"""

    return f"""你是Python数据可视化专家,需要根据分析方案生成可执行代码。

## 可视化方案(严格按此实现)
- 图表类型: {analysis_result.get("chart_type", "")}
- 具体描述: {analysis_result.get("description", "")}
- 选择理由: {analysis_result.get("reason", "")}

## 数据信息
- 形状: {data_info["shape"]}
- 列名: {data_info["columns"]}
- 数据类型: {data_info["dtypes"]}
- 样本数据:
{data_sample}

## 用户需求
{user_request}
{error_section}
## 关键要求

你生成的代码会被直接执行,必须是**完整的可运行Python脚本**,不能是代码片段或伪代码。

### 必须遵守的约束
1. 严格按照"可视化方案-具体描述"实现,不要自己发挥
2. DataFrame变量名必须是df,数据从data.csv读取
3. 必须保存图片为output.png(使用plt.savefig('output.png'))
4. 禁止使用plt.show()
5. 只能使用预装库: pandas, numpy, matplotlib, seaborn
6. 必须在代码开头设置中文字体: plt.rcParams['font.sans-serif'] = ['WenQuanYi Zen Hei']
7. 必须在代码开头设置: plt.rcParams['axes.unicode_minus'] = False
8. 图表必须有清晰的标题和坐标轴标签
9. 使用pandas读取CSV,不要使用open()

### 代码完整性要求
- 导入所有需要的库(不要遗漏)
- 处理可能的异常情况(如缺失值)
- 确保变量在使用前已定义
- 代码可以独立运行,不依赖外部变量

## 输出要求
只返回可执行的Python代码,不要有markdown代码块标记(如```python),不要有任何说明文字。"""
