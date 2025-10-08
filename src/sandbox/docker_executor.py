# pyright: reportUnknownMemberType=none
# pyright: reportUnknownVariableType=none

import shutil
import tempfile
from pathlib import Path
from typing import NamedTuple

from docker.errors import APIError, DockerException, ImageNotFound

import docker
from src.logger import app_logger
from src.sandbox.code_scanner import scan_generated_code


class ExecutionResult(NamedTuple):
    """代码执行结果(POSIX风格)"""

    exit_code: int  # 退出码: 0=成功, 非0=失败
    stdout: bytes  # 标准输出(保留但暂不使用)
    stderr: bytes  # 标准错误(保留但暂不使用)
    combined_output: bytes  # 混合输出(stdout+stderr,保留时序)
    workspace_dir: Path  # 执行完成后的工作目录路径


def execute_in_docker(code: str, csv_path: str, docker_image: str = "dataviz-sandbox:latest") -> ExecutionResult:
    """
    在Docker沙盒中执行代码

    Args:
        code: 生成的Python代码
        csv_path: CSV文件路径
        docker_image: Docker镜像名称

    Returns:
        ExecutionResult:
            成功: ExecutionResult(0, stdout, stderr, workspace_dir)
            失败: ExecutionResult(非0, stdout, stderr, workspace_dir)
    """

    # 1. 安全扫描
    is_safe, dangerous_calls = scan_generated_code(code)
    if not is_safe:
        app_logger.warning(f"代码安全检查失败: {dangerous_calls}")
        error_msg = f"代码安全检查失败: 检测到危险调用 {dangerous_calls}".encode("utf-8")
        return ExecutionResult(1, b"", error_msg, error_msg, Path())

    # 2. 连接Docker
    try:
        client = docker.from_env()
    except DockerException as e:
        raise RuntimeError(f"无法连接到Docker,请确保Docker已启动: {e}") from e

    # 3. 创建临时工作目录
    workspace_dir = Path(tempfile.mkdtemp(prefix="sandbox_"))
    app_logger.debug(f"创建工作目录: {workspace_dir}")

    try:
        # 4. 写入代码和CSV文件
        (workspace_dir / "main.py").write_text(code, encoding="utf-8")
        shutil.copy(csv_path, workspace_dir / "data.csv")

        # 5. 启动Docker容器执行
        app_logger.debug(f"启动Docker容器, 镜像: {docker_image}")
        try:
            # 创建容器
            container = client.containers.create(
                docker_image,
                command="python main.py",
                volumes={str(workspace_dir): {"bind": "/workspace", "mode": "rw"}},
                working_dir="/workspace",
                network_mode="none",  # 禁用网络
                mem_limit="512m",  # 内存限制
                cpu_period=100000,
                cpu_quota=50000,  # CPU限制50%
                detach=False,
            )

            # 启动容器并等待完成(30秒超时)
            container.start()
            result = container.wait(timeout=30)

            # 获取混合输出(保留stdout和stderr的时序)
            combined_output: bytes = container.logs(stdout=True, stderr=True)

            # 分别获取stdout和stderr(保留但暂不使用)
            stdout_bytes: bytes = container.logs(stdout=True, stderr=False)
            stderr_bytes: bytes = container.logs(stdout=False, stderr=True)

            # 删除容器
            container.remove()

            # 6. 返回执行结果
            exit_code = result.get("StatusCode", 0)

            return ExecutionResult(exit_code, stdout_bytes, stderr_bytes, combined_output, workspace_dir)

        except ImageNotFound as e:
            raise RuntimeError(
                f"Docker镜像 {docker_image} 不存在,请先运行: docker build -t {docker_image} ./docker"
            ) from e
        except APIError as e:
            raise RuntimeError(f"Docker API错误: {e}") from e
        except Exception as e:
            raise RuntimeError(f"执行失败: {e}") from e

    finally:
        # 临时目录由调用方(executor_node)管理
        pass
