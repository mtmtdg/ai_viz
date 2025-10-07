# AI数据可视化系统 - 技术设计文档

> 基于Chainlit + LangGraph + Docker的智能数据分析与可视化平台

## 📋 项目概述

用户通过Chainlit界面上传CSV文件并描述需求,系统使用LangGraph工作流自动分析数据、生成Python可视化代码、在Docker沙盒中执行并返回图表。

**核心设计理念**: 简单、实用、可靠,避免过度工程化。

## 🏗️ 1. LangGraph工作流设计

### 1.1 图结构

```
用户上传CSV + 描述需求
       ↓
   analyze_data (数据分析)
       ↓
   generate_code (代码生成) ←─┐
       ↓                      │
   execute_code (沙盒执行)    │
       ↓                      │
   [条件边判断]               │
       ├─ 成功 → END          │
       ├─ 失败且未达重试上限 ─┘
       └─ 失败且达重试上限 → END
```

**设计原则**:
- **3个节点完成核心功能**: 避免节点碎片化
- **错误处理通过Prompt实现**: 无需handle_error独立节点
- **基础验证内置于execute_code**: 只检查output.png存在性,无需独立节点做复杂质量验证
- **条件边控制重试**: 简化流程控制逻辑

### 1.2 节点职责分工

#### analyze_data节点

**职责**: 理解数据特征,推断可视化意图

**为什么需要**:
- 用户描述往往简短模糊(如"可视化这个文件")
- LLM无法"记住"数据内容,需要结构化信息
- 提前发现数据质量问题(缺失值/类型错误)

**输入输出**:
```
输入:
- csv_path: CSV文件路径
- user_request: 用户需求描述

输出:
- data_info: 数据基本信息(形状/列名/类型/缺失值)
- data_sample: 前几行样本数据
- analysis_result: LLM分析结果(推荐图表类型/关键列/预处理建议)
```

**设计要点**:
- 提取结构化数据信息(不依赖LLM记忆)
- 要求LLM输出JSON格式(便于程序化处理)
- 提供样本数据让LLM理解实际内容

#### generate_code节点

**职责**: 生成可执行的Python可视化代码

**核心设计**: Prompt工程 + 错误反馈循环

**Prompt策略**:
1. **结构化输入**: 明确告知数据特征(列名/类型/样本)
2. **约束条件**: 预装库列表、输出文件名、禁用操作
3. **代码模板**: 提供标准格式引导生成
4. **错误注入**: 重试时将上次错误和诊断提示加入Prompt

**重试机制**:
```
首次生成: 基础Prompt
   ↓ 执行失败
重试生成: 基础Prompt + 错误信息 + 诊断提示
   ↓ 再次失败
再次重试: 累积错误历史
   ↓ 3次后
放弃
```

**设计要点**:
- 明确列出可用资源(预装库),减少ImportError
- 提供具体数据列名,减少KeyError
- 错误时给出针对性诊断(检查列名/类型转换/缺失值处理)
- 自动清理markdown代码块标记

#### execute_code节点

**职责**: 在Docker沙盒中安全执行代码

**执行流程**:
```
1. 创建临时工作目录
2. 写入生成的代码和CSV文件
3. AST静态扫描(检测危险函数调用)
4. 启动Docker容器执行
5. 检查output.png是否生成
6. 返回执行结果或错误信息
7. 清理临时文件
```

**安全机制**:
- **代码静态扫描**: 执行前使用AST分析检测危险调用(os.system/eval/exec/subprocess等)
- 网络禁用(防止恶意网络请求)
- 内存限制(512MB)
- CPU限制(50%)
- 超时机制(30秒)
- 容器自动删除(防止资源泄漏)

**设计要点**:
- 临时容器模式(每次执行独立隔离)
- 通过Volume挂载文件(避免Base64编码)
- 失败时捕获stderr作为错误信息

### 1.3 条件边逻辑

**should_retry判断**:
```
执行成功? → success → 结束
   ↓ 否
达到重试上限(3次)? → failed → 结束
   ↓ 否
致命错误(MemoryError/SystemExit)? → failed → 结束
   ↓ 否
retry → 回到generate_code
```

**设计原则**: 快速失败,避免无意义重试

### 1.4 异常路径处理

**analyze_data失败场景**:
- CSV格式错误/文件损坏 → 直接返回错误给用户,不进入后续流程
- 编码问题 → 尝试常见编码(UTF-8/GBK),失败后返回错误
- 文件过大(>100MB) → 直接拒绝,提示用户

**execute_code失败场景**:
- Docker镜像不存在 → 提示用户先构建镜像
- Docker daemon未运行 → 提示用户启动Docker
- 超时/资源超限 → 计入重试次数,重新生成代码

## 🗃️ 2. 状态设计(WorkflowState)

### 2.1 状态字段定义

```python
class WorkflowState(TypedDict, total=False):
    # === 输入阶段 ===
    csv_path: str                      # CSV文件路径
    user_request: str                  # 用户需求描述

    # === 数据分析阶段 ===
    data_info: dict                    # 数据基本信息
    data_sample: str                   # 数据样本
    analysis_result: dict              # LLM分析结果

    # === 代码生成阶段 ===
    generated_code: str                # 生成的Python代码

    # === 代码执行阶段 ===
    execution_success: bool            # 执行是否成功
    output_image_path: str             # 输出图片路径
    execution_error: str               # 执行错误信息

    # === 重试控制 ===
    retry_count: int                   # 当前重试次数
    max_retries: int                   # 最大重试次数(默认3)
```

### 2.2 设计原则

**最小化原则**: 只保留必要的状态字段

**阶段隔离**: 每个节点只读取和修改自己相关的字段

**TypedDict vs Dataclass**:
- 选择TypedDict理由: LangGraph官方推荐,JSON序列化友好
- `total=False`: 允许渐进式填充状态

### 2.3 状态流转

```
初始状态:
  csv_path, user_request, retry_count=0, max_retries=3

analyze_data后:
  + data_info, data_sample, analysis_result

generate_code后:
  + generated_code

execute_code后(成功):
  + execution_success=True, output_image_path

execute_code后(失败):
  + execution_success=False, execution_error, retry_count+=1
```

## 🐳 3. Docker沙盒方案设计

### 3.1 架构选择: 临时容器模式

**方案对比**:

| 模式 | 优点 | 缺点 | 选择 |
|------|------|------|------|
| 持久容器+exec | 启动快,环境持久 | 状态污染,并发冲突 | ❌ |
| 临时容器+预装镜像 | 完全隔离,无污染 | 每次启动1-2秒 | ✅ |

**选择理由**:
- 数据可视化场景对1-2秒启动延迟可接受
- 完全隔离避免安全风险
- 无状态设计便于扩展

### 3.2 镜像设计

**预装策略**: 固定版本,禁止运行时安装

**预装库清单**:
- 数据处理: pandas, numpy
- 可视化: matplotlib, seaborn, plotly
- 系统依赖: 中文字体(文泉驿正黑)

**为什么不允许动态安装**:
- 避免pip安装耗时(10-30秒)
- 避免网络依赖和失败风险
- 版本可控,便于调试

**镜像大小优化**:
- 基于python:3.11-slim
- 清理apt/pip缓存
- 预期大小: ~500MB

### 3.3 文件交互设计

**Volume挂载方案**:
```
宿主机临时目录        容器内路径
/tmp/sandbox_xxx/ <-> /workspace/
  ├─ main.py            ├─ main.py
  ├─ data.csv           ├─ data.csv  (只读)
  └─ output.png         └─ output.png (生成)
```

**vs Base64方案对比**:
- Volume: 直接文件系统访问,简单直接
- Base64: 需要编码/解码,增加33%数据量,复杂度高

### 3.4 资源限制策略

```
内存: 512MB     (防止内存炸弹)
CPU: 50%        (防止CPU占用过高)
网络: 禁用       (防止恶意请求)
超时: 30秒      (防止死循环)
```

### 3.5 代码安全扫描设计

**目标**: 在Docker执行前检测LLM生成代码中的危险函数调用

**技术方案**: 基于AST(抽象语法树)的静态分析

**危险调用黑名单**:
```python
DANGEROUS_CALLS = {
    'os.system',           # 系统命令执行
    'os.popen',            # 管道命令执行
    'subprocess.run',      # 子进程执行
    'subprocess.call',
    'subprocess.Popen',
    'eval',                # 动态代码执行
    'exec',
    '__import__',          # 动态导入
    'compile',             # 代码编译
    'open',                # 文件I/O(防止读写非预期文件)
}
```

**实现逻辑**:
```python
import ast

def scan_generated_code(code: str) -> tuple[bool, list[str]]:
    """
    扫描生成的代码

    Returns:
        (is_safe, dangerous_calls):
            is_safe为False表示检测到危险调用
            dangerous_calls为检测到的危险函数列表
    """
    try:
        tree = ast.parse(code)
    except SyntaxError:
        return (False, ["语法错误"])

    dangerous_found = []

    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            # 检测函数调用: func()
            if isinstance(node.func, ast.Name):
                if node.func.id in {'eval', 'exec', 'compile', '__import__'}:
                    dangerous_found.append(node.func.id)

            # 检测方法调用: module.func()
            elif isinstance(node.func, ast.Attribute):
                try:
                    if isinstance(node.func.value, ast.Name):
                        call_name = f"{node.func.value.id}.{node.func.attr}"
                        if call_name in DANGEROUS_CALLS:
                            dangerous_found.append(call_name)
                except AttributeError:
                    pass

        # 检测open()函数(特殊处理,只允许读取data.csv)
        if isinstance(node, ast.Call):
            if isinstance(node.func, ast.Name) and node.func.id == 'open':
                # 检查是否只读取data.csv
                if node.args:
                    arg = node.args[0]
                    if isinstance(arg, ast.Constant):
                        if arg.value != 'data.csv':
                            dangerous_found.append(f"open('{arg.value}')")

    return (len(dangerous_found) == 0, dangerous_found)
```

**集成到execute_code节点**:
```python
def execute_code(state: WorkflowState) -> WorkflowState:
    code = state["generated_code"]

    # 安全扫描
    is_safe, dangerous_calls = scan_generated_code(code)
    if not is_safe:
        return {
            **state,
            "execution_success": False,
            "execution_error": f"代码安全检查失败: 检测到危险调用 {dangerous_calls}",
            "retry_count": state["retry_count"] + 1
        }

    # 继续Docker执行...
```

**设计要点**:
- **AST分析**: 比正则表达式更准确,能理解代码结构
- **白名单策略**: open()只允许读取data.csv
- **失败处理**: 检测到危险调用后进入重试流程,Prompt会包含安全错误信息引导LLM修正
- **性能**: AST解析耗时<10ms,对整体流程影响可忽略

**误报处理**:
- 如遇到合理使用但被误判的场景,通过Prompt明确告知LLM避免使用这些函数
- 例如: 数据加载统一使用pandas,不需要open()

## 🤖 4. LLM集成配置

### 4.1 模型选择

**推荐配置**:
- **主模型**: Claude 3.5 Sonnet (代码生成质量高)
- **备选**: GPT-4 Turbo (速度更快)
- **不推荐**: GPT-3.5 (代码生成成功率低)

**参数配置**:
```python
# 数据分析节点
temperature = 0.3  # 较低,保证输出稳定的JSON
max_tokens = 1000  # 分析结果通常不长

# 代码生成节点
temperature = 0.1  # 更低,保证代码准确性
max_tokens = 2000  # 代码可能较长
```

### 4.2 Prompt设计策略

#### 数据分析Prompt

**核心策略**: 结构化输入 + JSON Schema约束

**关键要素**:
1. 明确角色定位: "你是数据分析专家"
2. 提供完整数据信息: 形状/列名/类型/样本
3. 用户需求原文: 不要改写
4. JSON Schema: 明确输出格式,包含必填字段
5. Few-shot示例: 提供1-2个标准输出案例

**输出格式约束**:
```json
{
  "data_understanding": "string (必填)",
  "visualization_intent": "string (必填)",
  "recommended_chart_type": "折线图|柱状图|散点图|热力图 (必填)",
  "key_columns": ["array of strings (必填)"],
  "preprocessing_needed": ["array of strings (可选)"],
  "potential_issues": ["array of strings (可选)"]
}
```

#### 代码生成Prompt

**核心策略**: 约束条件前置 + 代码模板引导 + 错误反馈

**Prompt结构**:
```
[角色定位]
你是Python数据可视化专家

[数据上下文]
- 分析结果: {analysis_result}
- 列名: {columns}
- 数据类型: {dtypes}
- 样本数据: {sample}

[用户需求]
{user_request}

[约束条件] (重要!)
1. DataFrame变量名固定为df,已加载好
2. 必须保存为output.png
3. 禁止使用plt.show()
4. 只能使用预装库: pandas, matplotlib, seaborn, plotly
5. 必须处理缺失值

[代码模板]
import pandas as pd
import matplotlib.pyplot as plt
# 配置中文
plt.rcParams['font.sans-serif'] = ['WenQuanYi Zen Hei']
# 你的代码
plt.savefig('output.png')

[错误反馈] (重试时添加)
上次执行失败: {error}
诊断提示: {suggestions}

[输出要求]
只返回Python代码,不要markdown标记
```

**错误诊断策略**:

| 错误类型 | 检测模式 | 诊断提示 |
|---------|---------|---------|
| KeyError | `KeyError: 'xxx'` | 检查列名,使用: {columns} |
| ImportError | `ModuleNotFoundError` | 只能用预装库: {available_libs} |
| ValueError | `cannot convert` | 检查数据类型: {dtypes},可能需要类型转换 |
| 空图表 | 无output.png | 确保调用plt.savefig()且路径正确 |

### 4.3 成本估算

**单次请求Token消耗**:
- 数据分析: 输入~500, 输出~300 = 800 tokens
- 代码生成: 输入~1500, 输出~800 = 2300 tokens
- 重试(平均0.5次): +1150 tokens
- **总计**: ~4250 tokens/次

**成本**(以Claude 3.5 Sonnet为例):
- 输入: $3/M tokens
- 输出: $15/M tokens
- 单次成本: ~$0.02
- 1000次: ~$20

## 📁 5. 项目结构设计

```
ai_viz/
├── src/
│   ├── workflow/
│   │   ├── __init__.py
│   │   ├── graph.py           # LangGraph工作流定义
│   │   ├── nodes.py           # 节点实现
│   │   └── state.py           # WorkflowState定义
│   │
│   ├── sandbox/
│   │   ├── __init__.py
│   │   ├── docker_executor.py # Docker沙盒执行器
│   │   └── code_scanner.py    # AST静态代码扫描器
│   │
│   ├── prompts/
│   │   ├── __init__.py
│   │   ├── analyze.py         # 数据分析Prompt
│   │   └── generate.py        # 代码生成Prompt
│   │
│   └── app.py                 # Chainlit应用入口
│
├── docker/
│   └── Dockerfile             # 沙盒镜像定义
│
├── tests/
│   ├── test_workflow.py
│   ├── test_sandbox.py
│   └── fixtures/              # 测试用CSV文件
│
├── pyproject.toml             # 项目配置
└── README.md
```

**设计说明**:

- **workflow/**: LangGraph核心逻辑,职责明确分离
- **sandbox/**: 沙盒隔离,便于替换实现(如切换到E2B)
- **prompts/**: Prompt独立管理,便于迭代优化
- **docker/**: 镜像定义独立,便于版本管理

## 📱 6. Chainlit集成设计

### 6.1 界面交互流程

```
用户打开应用
  ↓
显示欢迎消息: "请上传CSV文件并描述需求"
  ↓
用户上传文件 + 输入描述
  ↓
显示进度: "正在分析数据..."
  ↓
显示进度: "正在生成代码..."
  ↓
显示进度: "正在执行代码..."
  ↓
成功: 显示图表
失败: 显示错误信息(用户友好版本)
```

### 6.2 文件上传处理

**Chainlit API使用**:
```python
@cl.on_message
async def main(message: cl.Message):
    # 检查是否有文件上传
    if not message.elements:
        await cl.Message(content="请上传CSV文件").send()
        return

    # 获取上传的文件
    csv_file = message.elements[0]
    csv_path = csv_file.path  # Chainlit自动保存到临时路径
    user_request = message.content
```

**文件验证**:
- 检查文件扩展名(.csv)
- 检查文件大小(< 100MB)
- 尝试pandas读取验证格式

### 6.3 进度展示策略

**方案**: 分阶段发送消息

```python
# 数据分析阶段
msg = await cl.Message(content="🔍 正在分析数据...").send()

# 代码生成阶段
await msg.update(content="🔍 数据分析完成\n💻 正在生成代码...")

# 执行阶段
await msg.update(content="🔍 数据分析完成\n💻 代码生成完成\n⚙️ 正在执行...")

# 完成
await msg.update(content="✅ 图表生成成功!")
```

### 6.4 错误信息友好化

**技术错误 → 用户友好提示**:

| 技术错误 | 用户提示 |
|---------|---------|
| KeyError: 'sales' | 数据中没有找到'sales'列,请检查列名 |
| Docker镜像不存在 | 请先运行: docker build -t dataviz-sandbox . |
| 超时 | 代码执行时间过长,请简化需求或减少数据量 |
| 重试3次失败 | 无法生成符合需求的代码,请尝试更详细的描述 |

## 🎯 7. 关键设计决策

| 决策点 | 方案 | 理由 |
|--------|------|------|
| UI框架 | Chainlit | 专为LLM应用设计,开箱即用 |
| 工作流引擎 | LangGraph | 状态管理清晰,条件边原生支持 |
| 状态管理 | TypedDict | LangGraph推荐,JSON友好 |
| 沙盒方案 | Docker临时容器 | 文件I/O直接,完全隔离,可控 |
| 节点数量 | 3个核心节点 | 避免过度工程化,职责清晰 |
| 错误处理 | Prompt注入 | 无需独立节点,简化架构 |
| 库管理 | 预装固定版本 | MVP够用,避免动态安装复杂性 |
| 镜像策略 | 预编译镜像 | 避免首次执行等待,版本可控 |

## 🧪 8. 测试策略

### 8.1 单元测试

**workflow模块测试**:
- 测试状态初始化
- 测试条件边逻辑(should_retry)
- Mock LLM调用,验证节点逻辑

**sandbox模块测试**:
- 测试Docker执行器(使用真实镜像)
- 测试资源限制
- 测试超时机制

**示例**:
```python
def test_should_retry():
    # 成功场景
    state = {"execution_success": True}
    assert should_retry(state) == "success"

    # 重试场景
    state = {"execution_success": False, "retry_count": 1, "max_retries": 3}
    assert should_retry(state) == "retry"

    # 失败场景
    state = {"execution_success": False, "retry_count": 3, "max_retries": 3}
    assert should_retry(state) == "failed"
```

### 8.2 集成测试

**端到端测试**:
- 准备测试CSV文件(tests/fixtures/sales.csv)
- Mock LLM返回固定响应
- 验证完整流程能生成图片

**测试用例**:
1. 简单柱状图场景
2. 带缺失值的折线图场景
3. 代码执行失败需要重试的场景

### 8.3 Mock策略

**LLM调用Mock**:
```python
# 使用unittest.mock或pytest-mock
@patch('langchain.llms.ChatAnthropic.invoke')
def test_analyze_data_node(mock_llm):
    mock_llm.return_value.content = '''{
        "data_understanding": "销售数据",
        "recommended_chart_type": "柱状图",
        "key_columns": ["date", "sales"]
    }'''

    # 测试节点逻辑
```

## 🚀 9. Feature实现管理

### Phase 1: 核心MVP (优先级: P0)

**目标**: 端到端基础流程打通

**Feature列表**:
- [ ] F1.1: LangGraph工作流搭建(3个节点+条件边)
- [ ] F1.2: Docker沙盒镜像构建和执行器
- [ ] F1.3: Chainlit基础界面(文件上传+消息展示)
- [ ] F1.4: 数据分析节点实现(Prompt v1)
- [ ] F1.5: 代码生成节点实现(Prompt v1)
- [ ] F1.6: 端到端测试(简单CSV场景)

**验收标准**:
- 用户上传sales.csv说"画柱状图",能生成正确图表
- 代码执行失败能自动重试最多3次

**预计时间**: 1周

**开发顺序建议**:
1. 先搭建Docker沙盒(F1.2),可独立测试
2. 再实现LangGraph工作流框架(F1.1)
3. 实现节点逻辑(F1.4, F1.5),使用固定Prompt v1
4. 集成Chainlit界面(F1.3)
5. 端到端测试调试(F1.6)

### Phase 2: Prompt优化 (优先级: P1)

**目标**: 提高代码生成成功率和质量

**Feature列表**:
- [ ] F2.1: 数据分析Prompt优化(更准确的图表推荐)
- [ ] F2.2: 代码生成Prompt优化(更健壮的代码)
- [ ] F2.3: 错误诊断提示优化(针对性修复建议)
- [ ] F2.4: 支持更多图表类型(折线/散点/热力图)

**验收标准**:
- 10个典型场景成功率 > 80%
- 生成的图表有合适的标题和标签

**预计时间**: 1周

### Phase 3: 用户体验增强 (优先级: P2)

**目标**: 提升交互体验

**Feature列表**:
- [ ] F3.1: 流式输出(实时显示分析进度)
- [ ] F3.2: 错误信息友好化(用户可理解的提示)
- [ ] F3.3: 支持多种CSV编码(GBK/UTF-8)
- [ ] F3.4: 历史会话记录

**验收标准**:
- 用户能实时看到"正在分析数据...正在生成代码..."
- 失败时给出具体操作建议而非技术错误

**预计时间**: 1周

### Feature实现原则

**集中注意力**:
- 每个Phase只关注少量Feature(5-7个)
- Feature内聚相关,避免跨模块跳跃

**渐进式验证**:
- 每个Phase结束有明确验收标准
- 通过测试后再进入下个Phase

**灵活调整**:
- 根据实际困难动态调整优先级
- 必要时拆分Feature为更小粒度

## 📊 10. 非功能性设计

### 10.1 性能目标

**假设条件**:
- LLM: Claude 3.5 Sonnet (API延迟~2-3秒)
- 网络: 稳定的网络连接
- Docker: 本地运行,镜像已构建

**目标**:
- 数据分析: < 5秒 (LLM调用 + pandas处理)
- 代码生成: < 10秒 (LLM调用)
- 代码执行: < 30秒 (Docker启动1-2秒 + 代码运行)
- **端到端: < 50秒** (首次成功)

**超时策略**:
- 单个LLM调用: 30秒超时
- Docker执行: 30秒超时
- 整体流程: 2分钟超时(含3次重试)

### 10.2 安全性

- Docker沙盒隔离(网络禁用+资源限制)
- 临时文件自动清理
- 不执行用户直接输入的代码(仅执行LLM生成)

### 10.3 可扩展性

**未来可能的扩展方向**:
- 支持Excel/JSON等格式
- 支持自定义可视化库
- 导出生成的代码
- 多轮对话调整图表
- 部署为Web服务(多用户并发)

**当前设计的扩展友好性**:
- sandbox抽象层便于替换实现
- prompts独立便于A/B测试
- 无状态设计便于水平扩展

## 🔧 11. 技术栈总结

**核心框架**:
- LangGraph: 工作流编排
- Chainlit: 用户界面
- Docker: 代码沙盒
- LangChain: LLM集成

**数据处理**(沙盒内):
- pandas, numpy, matplotlib, seaborn, plotly

**开发工具**:
- Python 3.13
- uv: 包管理
- ruff: 代码检查
- pyright: 类型检查

**部署(MVP)**:
- 本地运行,Docker Desktop
- 生产环境考虑容器化整个应用

---

## 📝 附录: 快速启动指南

### 前置要求
- Python 3.13
- Docker Desktop已安装并运行
- Anthropic API Key (Claude 3.5 Sonnet)

### 步骤1: 构建Docker沙盒镜像
```bash
cd docker
docker build -t dataviz-sandbox:latest .
```

### 步骤2: 安装依赖
```bash
uv sync
uv add langchain langgraph langchain-anthropic chainlit pandas
```

### 步骤3: 配置环境变量
```bash
export ANTHROPIC_API_KEY="your-api-key"
```

### 步骤4: 运行应用
```bash
chainlit run src/app.py
```

### 测试
准备测试CSV文件(tests/fixtures/sales.csv),上传并输入"画柱状图"
