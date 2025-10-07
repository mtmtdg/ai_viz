# pyright: reportUnknownMemberType=none, reportUnknownVariableType=none

import shutil
import tempfile
from datetime import datetime
from pathlib import Path
from typing import Tuple

from docker.errors import APIError, DockerException, ImageNotFound

import docker
from src.logger import app_logger
from src.sandbox.code_scanner import scan_generated_code

# 调试输出目录
DEBUG_DIR = Path("debug_outputs")
DEBUG_DIR.mkdir(exist_ok=True)


def get_debug_dir() -> Path:
    """创建并返回本次执行的调试目录"""
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")[:-3]
    debug_run_dir = DEBUG_DIR / timestamp
    debug_run_dir.mkdir(exist_ok=True)
    return debug_run_dir


def execute_in_docker(
    code: str, csv_path: str, debug_run_dir: Path, image_name: str = "dataviz-sandbox:latest"
) -> Tuple[bool, str, str]:
    """
    在Docker沙盒中执行代码

    Args:
        code: 生成的Python代码
        csv_path: CSV文件路径
        debug_run_dir: 调试输出目录
        image_name: Docker镜像名称

    Returns:
        (success, output_image_path, error_message):
            success: 执行是否成功
            output_image_path: 生成的图片路径(成功时)
            error_message: 错误信息(失败时)
    """

    # 1. 安全扫描
    is_safe, dangerous_calls = scan_generated_code(code)
    if not is_safe:
        app_logger.warning(f"代码安全检查失败: {dangerous_calls}")
        # 保存失败的代码
        (debug_run_dir / "generated_code.py").write_text(code, encoding="utf-8")
        (debug_run_dir / "error.txt").write_text(f"安全检查失败: {dangerous_calls}", encoding="utf-8")
        return (False, "", f"代码安全检查失败: 检测到危险调用 {dangerous_calls}")

    # 2. 连接Docker
    try:
        client = docker.from_env()
    except DockerException as e:
        raise RuntimeError(f"无法连接到Docker,请确保Docker已启动: {e}") from e

    # 3. 创建临时工作目录
    temp_dir = Path(tempfile.mkdtemp(prefix="sandbox_"))
    app_logger.debug(f"创建临时目录: {temp_dir}")

    try:
        # 4. 写入代码和CSV文件
        main_py = temp_dir / "main.py"
        main_py.write_text(code, encoding="utf-8")

        data_csv = temp_dir / "data.csv"
        shutil.copy(csv_path, data_csv)

        # 5. 启动Docker容器执行
        app_logger.debug(f"启动Docker容器, 镜像: {image_name}")
        try:
            # 创建容器
            container = client.containers.create(
                image_name,
                command="python main.py",
                volumes={str(temp_dir): {"bind": "/workspace", "mode": "rw"}},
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

            # 获取输出
            output: bytes = container.logs(stdout=True, stderr=True)  # type: ignore[assignment]

            # 删除容器
            container.remove()

            # 6. 检查output.png是否生成
            output_png = temp_dir / "output.png"

            # 保存容器输出日志
            container_output = output.decode("utf-8")
            (debug_run_dir / "container_output.log").write_text(container_output, encoding="utf-8")

            # 检查容器退出状态
            exit_code = result.get("StatusCode", 0)
            if exit_code != 0:
                (debug_run_dir / "error.txt").write_text(
                    f"容器退出码: {exit_code}\n\n{container_output}", encoding="utf-8"
                )
                return (False, "", f"代码执行失败(退出码{exit_code}):\n{container_output}")

            if output_png.exists():
                debug_output = debug_run_dir / "output.png"
                shutil.copy(output_png, debug_output)
                return (True, str(debug_output), "")
            else:
                (debug_run_dir / "error.txt").write_text(
                    f"未生成output.png\n\n容器输出:\n{container_output}", encoding="utf-8"
                )
                return (False, "", f"未生成output.png,可能的原因:\n{container_output}")

        except ImageNotFound:
            error_msg = f"Docker镜像 {image_name} 不存在,请先运行: docker build -t {image_name} ./docker"
            (debug_run_dir / "error.txt").write_text(error_msg, encoding="utf-8")
            return (False, "", error_msg)
        except APIError as e:
            error_msg = f"Docker API错误: {e}"
            (debug_run_dir / "error.txt").write_text(error_msg, encoding="utf-8")
            return (False, "", error_msg)
        except Exception as e:
            error_msg = f"执行失败: {e}"
            (debug_run_dir / "error.txt").write_text(error_msg, encoding="utf-8")
            return (False, "", error_msg)

    finally:
        # 7. 清理临时文件(保留output.png)
        for file in temp_dir.iterdir():
            if file.name != "output.png":
                file.unlink()
