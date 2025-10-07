# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

AI数据可视化系统,基于LangGraph + Chainlit构建,使用OpenAI的gpt-5和gpt-5-codex自动分析CSV数据并生成可视化图表。核心是一个三节点工作流:数据分析(gpt-5) → 代码生成(gpt-5-codex) → Docker沙盒执行,支持失败重试机制。

## Development Commands

```bash
# 安装依赖
uv sync

# 构建Docker沙盒镜像(必需)
docker build -t dataviz-sandbox:latest ./docker

# 运行应用
uv run chainlit run app.py

# 代码质量检查(修改代码后必须运行)
uv run ruff check --fix && uv run ruff format
uv run pyright

# 拼写检查
typos
```

## Architecture

### LangGraph Workflow

工作流在`src/workflow/graph.py`中定义,状态为`WorkflowState` TypedDict:

```
analyze_data (gpt-5) → generate_code (gpt-5-codex) → execute_code (Docker)
                                ↑                           ↓
                                └─────── retry (最多3次) ────┘
```

**重试机制**: `execute_code`执行失败后,通过`should_retry()`条件边判断:
- 成功 → END
- 失败且retry_count < max_retries → 回到`generate_code`,传递`execution_error`和`generated_code`
- 失败且达到最大重试次数或遇到致命错误 → END

### Node Structure

每个节点独立文件在`src/workflow/nodes/`:

- **analyze.py**: 分析CSV数据结构、维度、指标,推荐图表类型(使用gpt-5)
- **generate.py**: 根据分析结果生成Python可视化代码(使用gpt-5-codex via Responses API)
- **execute.py**: 在Docker沙盒中执行生成的代码,返回图片或错误
- **context.py**: 共享上下文(debug_dir的ContextVar)

**关键实现细节**:
- `generate_code`使用OpenAI Responses API (`client.responses.create`)而非Chat Completions API
- 重试时`previous_code`和`error_feedback`同时传递给LLM,prompt在`src/prompts/generate.py`
- CSV文件备份到`/tmp/ai_dataviz/`而非debug_outputs(避免依赖调试输出)

### Docker Sandbox

- 镜像: `dataviz-sandbox:latest` (需先构建)
- 预装库: pandas, numpy, matplotlib, seaborn, plotly
- 字体: WenQuanYi Zen Hei (支持中文)
- 资源限制: 512MB内存, 50% CPU, 30秒超时, 无网络
- 安全扫描: `src/sandbox/code_scanner.py`黑名单检查(os.system, subprocess等)

生成的代码必须:
1. 从`data.csv`读取数据到变量`df`
2. 保存图片为`output.png`
3. 设置中文字体: `plt.rcParams['font.sans-serif'] = ['WenQuanYi Zen Hei']`
4. 不使用`plt.show()`

### Configuration

配置在`src/config.py`,从`.env`读取:

```python
openai_api_key: SecretStr          # OpenAI API密钥
openai_base_url: str = "https://api.openai.com/v1"
openai_temperature: float = 0.1
log_level_terminal: str = "DEBUG"  # 终端日志级别
log_level_file: str = "INFO"       # 文件日志级别
enable_debug_output: bool = False  # 是否保存中间文件到debug_outputs
```

### Logging

使用Loguru,配置在`src/logger.py`:
- 终端和文件使用独立日志级别
- 文件日志为JSON格式,保存到`logs/app_YYYY-MM-DD.log`
- 链路追踪上下文(user_id, thread_id, trace_id)通过ContextVar传递

**日志级别使用原则**:
- INFO: 工作流节点状态、成功/失败消息
- DEBUG: 详细的中间输出(分析结果JSON、生成代码摘要、容器输出)
- ERROR: 失败错误信息、失败代码摘要(包含模型名称)

### Debug Output

当`enable_debug_output=true`时,保存到`debug_outputs/时间戳/`:
- `01_analyze_result.json`: 分析节点完整输出
- `02_generated_code.py`, `02_generated_code_retryN.py`: 生成的代码
- `02_previous_code_retryN.txt`: 重试时传递的上次代码
- `02_error_feedback_retryN.txt`: 重试时传递的错误信息
- `03_execution_error.txt`, `03_execution_error_retryN.txt`: 执行错误
- `container_output.log`: Docker容器完整输出
- `input.csv`, `output.png`: 输入数据和输出图片

## Code Style Requirements

**严格禁止**:
- 动态import(所有import必须在文件顶部)
- 使用`dict`, `list`等内置类型作为类型提示,必须用`typing.Dict`, `typing.List`
- 在代码和注释中使用emoji
- 过度嵌套if语句(使用early return)

**必须遵守**:
- 类型提示使用`typing`模块(如`Dict[str, Any]`而非`dict[str, any]`)
- Python现代风格,所有函数添加类型提示
- 注释使用中文
- 修改代码后运行`ruff check --fix && ruff format`

**Pyright配置**:
- `typeCheckingMode = "strict"`
- 文件级别忽略使用`# pyright: reportUnknownMemberType=none`等
- pandas/langchain相关类型问题已在文件头部忽略

## Prompt Engineering

Prompts在`src/prompts/`:
- **analyze.py**: 数据分析prompt,包含维度分析要求、输出JSON schema、示例
- **generate.py**: 代码生成prompt,包含约束条件、错误反馈section(重试时)

**重要约束**:
- 生成代码必须完整可运行,不能是片段
- 必须设置中文字体配置(2行)
- 禁止使用`plt.show()`
- 只能使用预装的5个库

修改prompt时注意保持JSON schema和示例的一致性。

## Testing Workflow

手动测试流程:
1. 准备CSV测试数据(参考`TEST_DATA_README.md`)
2. 启动应用: `uv run chainlit run app.py`
3. 上传CSV并描述需求
4. 检查生成的图表
5. 如果失败,设置`ENABLE_DEBUG_OUTPUT=true`重新运行,检查`debug_outputs/`

测试重试机制:
1. 故意使用错误的列名或数据类型
2. 观察是否触发重试
3. 检查`02_previous_code_retryN.txt`确认代码传递
4. 检查日志确认错误反馈传递

## Common Issues

**中文显示为方框**: 检查生成代码是否包含字体设置,或Docker镜像是否正确构建

**gpt-5-codex调用失败**: 确认使用Responses API而非Chat Completions API

**重试生成相同代码**: 检查`previous_code`和`error_feedback`是否正确传递(查看debug文件和日志)

**Docker容器启动失败**: 运行`docker images`确认镜像存在,`docker ps`确认Docker运行

## Environment Setup

最小`.env`配置:
```
OPENAI_API_KEY=sk-xxx
OPENAI_BASE_URL=https://api.openai.com/v1
```

开发时推荐:
```
OPENAI_API_KEY=sk-xxx
LOG_LEVEL_TERMINAL=DEBUG
LOG_LEVEL_FILE=INFO
ENABLE_DEBUG_OUTPUT=true
```
