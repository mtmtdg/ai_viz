"""调试文件写入工具"""

import json
import shutil
from pathlib import Path
from typing import Any, Dict

from src.logger import app_logger


class DebugWriter:
    """
    统一的调试文件写入服务

    负责将工作流各节点的调试信息保存到指定目录,支持重试计数后缀
    """

    def __init__(self, debug_dir: str, retry_count: int = 0):
        """
        初始化调试文件写入器

        Args:
            debug_dir: 调试文件目录路径
            retry_count: 当前重试次数,用于生成文件名后缀
        """
        self.debug_dir = Path(debug_dir)
        self.retry_count = retry_count
        self.retry_suffix = f"_retry{retry_count}" if retry_count > 0 else ""

    def save_json(self, filename: str, data: Dict[str, Any]) -> None:
        """
        保存JSON调试文件

        Args:
            filename: 文件名(不含后缀)
            data: 要保存的JSON数据
        """
        try:
            file_path = self.debug_dir / f"{filename}.json"
            content = json.dumps(data, ensure_ascii=False, indent=2)
            file_path.write_text(content, encoding="utf-8")
            app_logger.debug(f"创建调试文件: {file_path}")
        except Exception as e:
            app_logger.warning(f"保存调试文件失败: {e}")

    def save_text(self, filename: str, content: str, use_retry_suffix: bool = True) -> None:
        """
        保存文本调试文件

        Args:
            filename: 文件名(含扩展名)
            content: 文本内容
            use_retry_suffix: 是否在文件名中添加重试后缀
        """
        try:
            if use_retry_suffix:
                name_parts = filename.rsplit(".", 1)
                if len(name_parts) == 2:
                    filename = f"{name_parts[0]}{self.retry_suffix}.{name_parts[1]}"
                else:
                    filename = f"{filename}{self.retry_suffix}"

            file_path = self.debug_dir / filename
            file_path.write_text(content, encoding="utf-8")
            app_logger.debug(f"创建调试文件: {file_path}")
        except Exception as e:
            app_logger.warning(f"保存调试文件失败: {e}")

    def save_code(self, filename: str, code: str, use_retry_suffix: bool = True) -> None:
        """
        保存代码调试文件

        Args:
            filename: 文件名(含.py扩展名)
            code: 代码内容
            use_retry_suffix: 是否在文件名中添加重试后缀
        """
        self.save_text(filename, code, use_retry_suffix)

    def copy_file(self, src_path: str, dst_filename: str) -> None:
        """
        复制文件到调试目录

        Args:
            src_path: 源文件路径
            dst_filename: 目标文件名
        """
        try:
            dst_path = self.debug_dir / dst_filename
            shutil.copy(src_path, dst_path)
            app_logger.debug(f"复制输出图片: {dst_path}")
        except Exception as e:
            app_logger.warning(f"保存调试文件失败: {e}")
