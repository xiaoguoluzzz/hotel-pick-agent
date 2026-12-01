"""运行路径解析：区分只读内置资源目录（兼容 PyInstaller _MEIPASS）与用户可写数据目录。"""
import os
import sys
from pathlib import Path


def is_frozen() -> bool:
    """判断当前是否处于 PyInstaller 打包运行态。"""
    return bool(getattr(sys, "frozen", False))


def bundle_dir() -> Path:
    """只读内置资源根目录：打包态为 sys._MEIPASS，源码态为 backend/ 目录。"""
    if is_frozen():
        return Path(getattr(sys, "_MEIPASS"))
    return Path(__file__).resolve().parents[2]


def user_data_dir() -> Path:
    """用户可写数据目录（存放 SQLite 数据库与 llm_config.json），返回前确保目录已存在。"""
    env_override = (os.environ.get("HOTELPICK_DATA_DIR") or "").strip()
    if env_override:
        target = Path(env_override).resolve()
    elif is_frozen():
        target = Path(sys.executable).resolve().parent / "data"
    else:
        target = Path(__file__).resolve().parents[2] / "data"
    target.mkdir(parents=True, exist_ok=True)
    return target
