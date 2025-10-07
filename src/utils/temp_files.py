import tempfile
from pathlib import Path


def create_temp_csv(source_path: str) -> Path:
    """创建临时CSV文件副本"""
    temp_dir = Path(tempfile.gettempdir()) / "ai_dataviz"
    temp_dir.mkdir(exist_ok=True)

    temp_file = temp_dir / f"{Path(source_path).stem}_{id(source_path)}.csv"

    import shutil

    shutil.copy(source_path, temp_file)
    return temp_file
