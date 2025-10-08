# AI Data Visualization

基于LangGraph + Chainlit的智能数据可视化系统,使用gpt-5和gpt-5-codex自动分析数据并生成可视化图表。

## 核心特性

- **智能分析**: 使用gpt-5分析数据维度和可视化需求
- **代码生成**: 使用gpt-5-codex生成Python可视化代码
- **安全执行**: Docker沙盒隔离执行,资源限制(512MB内存,50%CPU,30s超时)
- **自动重试**: 执行失败时自动重试(最多3次)
- **完整日志**: 支持终端和文件分离的日志级别配置
- **调试支持**: 可选的中间过程保存到debug_outputs

## 工作流架构

```mermaid
graph LR
    Start([CSV上传]) --> A["分析数据<br/>gpt-5<br/><i><small>分析数据类型并建议合适的呈现方案</small></i>"]
    A --> G[生成代码<br/>gpt-5-codex]
    G --> E["执行代码<br/>Docker沙盒<br/><i><small>执行代码并完成附件的获取</small></i>"]

    E -->|成功| End([返回图表])
    E -->|失败| Retry{重试<3次?}
    Retry -->|是| G
    Retry -->|否| Fail([返回错误])

    style A fill:#e1f5ff,stroke:#0366d6,stroke-width:2px
    style G fill:#fff4e1,stroke:#d73a49,stroke-width:2px
    style E fill:#ffe1e1,stroke:#28a745,stroke-width:2px
```

## 项目架构

```
ai_viz/
├── app.py                                # Chainlit应用入口
├── docker/
│   └── Dockerfile                        # Python沙盒环境镜像
├── src/
│   ├── config.py                         # 配置管理
│   ├── logger.py                         # 日志配置
│   ├── sandbox/
│   │   ├── code_scanner.py               # 代码安全扫描
│   │   └── docker_executor.py            # Docker沙盒执行器
│   ├── utils/
│   │   ├── debug.py                      # 调试目录管理
│   │   ├── debug_writer.py               # 调试文件写入工具
│   │   └── trace_context.py              # 链路追踪上下文
│   └── workflow/
│       ├── graph.py                      # LangGraph工作流定义
│       ├── state.py                      # 工作流状态定义
│       └── nodes/                        # 工作流节点
│           ├── analyzer/
│           │   ├── analyzer.py           # 数据分析节点(gpt-5)
│           │   └── analyzer_prompts.py   # 分析节点prompt
│           ├── generator/
│           │   ├── generator.py          # 代码生成节点(gpt-5-codex)
│           │   └── generator_prompts.py  # 生成节点prompt
│           └── executor.py               # 代码执行节点(Docker)
├── pyproject.toml                        # 项目配置和依赖
└── logs/                                 # 日志文件目录
```

## 快速开始

### 1. 环境准备

```bash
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

## 技术栈

- **LangGraph** - 工作流编排
- **Chainlit** - Web UI
- **OpenAI** - gpt-5 + gpt-5-codex
- **Docker** - 沙盒隔离
