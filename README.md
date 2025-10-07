# AI Data Visualization

基于LangGraph + Chainlit的智能数据可视化系统,使用gpt-5和gpt-5-codex自动分析数据并生成可视化图表。

## 项目架构

```
ai_viz/
├── app.py                      # Chainlit应用入口
├── docker/
│   └── Dockerfile             # Python沙盒环境镜像
├── src/
│   ├── config.py              # 配置管理
│   ├── logger.py              # 日志配置
│   ├── prompts/
│   │   ├── analyze.py         # 分析节点prompt
│   │   └── generate.py        # 代码生成节点prompt
│   ├── sandbox/
│   │   ├── code_scanner.py    # 代码安全扫描
│   │   └── docker_executor.py # Docker沙盒执行器
│   ├── utils/
│   │   ├── temp_files.py      # 临时文件管理
│   │   └── trace_context.py   # 链路追踪上下文
│   └── workflow/
│       ├── graph.py           # LangGraph工作流
│       ├── state.py           # 状态定义
│       └── nodes/             # 工作流节点
│           ├── analyze.py     # 数据分析节点(gpt-5)
│           ├── generate.py    # 代码生成节点(gpt-5-codex)
│           ├── execute.py     # 代码执行节点
│           └── context.py     # 共享上下文
├── pyproject.toml             # 项目配置和依赖
└── .chainlit/                 # Chainlit配置
```

## 核心特性

- **智能分析**: 使用gpt-5分析数据维度和可视化需求
- **代码生成**: 使用gpt-5-codex生成Python可视化代码
- **安全执行**: Docker沙盒隔离执行,资源限制(512MB内存,50%CPU,30s超时)
- **自动重试**: 执行失败时自动重试(最多3次)
- **完整日志**: 支持终端和文件分离的日志级别配置
- **调试支持**: 可选的中间过程保存到debug_outputs

## 快速开始

### 1. 环境准备

```bash
# 安装uv包管理器
curl -LsSf https://astral.sh/uv/install.sh | sh

# 安装依赖
uv sync

# 构建Docker沙盒镜像
docker build -t dataviz-sandbox:latest ./docker
```

### 2. 配置环境变量

创建`.env`文件:

```bash
OPENAI_API_KEY=your_api_key
OPENAI_BASE_URL=https://api.openai.com/v1
OPENAI_TEMPERATURE=0.1

# 日志级别配置
LOG_LEVEL_TERMINAL=DEBUG    # 终端日志级别
LOG_LEVEL_FILE=INFO         # 文件日志级别

# 调试输出控制
ENABLE_DEBUG_OUTPUT=false   # 是否保存中间文件到debug_outputs
```

### 3. 运行应用

```bash
# 启动Chainlit应用
uv run chainlit run app.py

# 或激活虚拟环境后运行
source .venv/bin/activate
chainlit run app.py
```

访问 http://localhost:8000 使用应用。

## 工作流程

```
1. analyze_data (gpt-5)
   ↓
2. generate_code (gpt-5-codex)
   ↓
3. execute_code (Docker)
   ↓
4. 成功 → 返回图表
   失败 → 重试(带错误反馈) → 回到步骤2
```

## 开发工具

```bash
# 代码检查和格式化
uv run ruff check --fix
uv run ruff format

# 类型检查
uv run pyright

# 拼写检查
typos

# 运行所有检查
pre-commit run --all-files
```

## 日志说明

- 终端日志默认DEBUG级别,显示详细的执行过程
- 文件日志默认INFO级别,保存在`logs/app_YYYY-MM-DD.log`
- 支持JSON格式的结构化日志,包含链路追踪信息(user_id, thread_id, trace_id)

## 配置说明

| 配置项 | 默认值 | 说明 |
|-------|--------|------|
| `OPENAI_API_KEY` | 无 | OpenAI API密钥 |
| `OPENAI_BASE_URL` | https://api.openai.com/v1 | API基础URL |
| `OPENAI_TEMPERATURE` | 0.1 | 模型温度参数 |
| `LOG_LEVEL_TERMINAL` | DEBUG | 终端日志级别 |
| `LOG_LEVEL_FILE` | INFO | 文件日志级别 |
| `ENABLE_DEBUG_OUTPUT` | false | 是否保存调试文件 |

## 技术栈

- **Python 3.13**
- **LangGraph** - 工作流编排
- **Chainlit** - Web UI
- **OpenAI** - gpt-5 + gpt-5-codex
- **Docker** - 沙盒隔离
- **Loguru** - 日志管理
- **uv** - 包管理器

## 许可

MIT
