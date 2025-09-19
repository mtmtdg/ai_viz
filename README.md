# ai viz

## 项目结构

```
ai_viz/
├── src/
│   └── main.py          # 主程序入口
├── pyproject.toml       # 项目配置和依赖
├── .pre-commit-config.yaml  # pre-commit 配置
├── .gitignore          # Git 忽略文件
└── README.md           # 项目说明
```

## 开发环境

本项目使用现代 Python 开发工具链：

- **Python 3.13**
- **uv** - 包管理器
- **ruff** - 代码检查和格式化
- **pyright** - 静态类型检查
- **typos** - 拼写检查
- **pre-commit** - Git 提交前检查

## 快速开始

### 运行项目

```bash
# 运行主程序
uv run [python可省略] src/main.py
# 或
uv run [python可省略] -m src.main

# 或者激活虚拟环境后运行
uv sync
source .venv/bin/activate
python src/main.py
# 或
python -m src.main
```

### 开发工具

```bash
# 代码检查
ruff check
ruff check --fix

# 代码格式化
ruff format --check
ruff format

# 类型检查
pyright

# 拼写检查
typos

# 运行pre-commit检查
pre-commit run --all-files
```

### 添加依赖

```bash
# 添加运行时依赖
uv add package_name

# 添加开发依赖
uv add --dev package_name
```
