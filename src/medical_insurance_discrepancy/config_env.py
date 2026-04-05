"""
环境变量配置模块
从 .env 文件读取配置，支持 DATA_DIR、LOG_LEVEL、OUTPUT_DIR 等环境变量
"""
import os
from pathlib import Path
from typing import Optional

try:
    from dotenv import load_dotenv
except ImportError:
    load_dotenv = None  # type: ignore

# 项目根目录
PROJECT_ROOT = Path(__file__).parent.parent.parent


def get_env_path() -> Path:
    """获取 .env 文件路径"""
    return PROJECT_ROOT / ".env"


def load_env() -> None:
    """加载 .env 文件"""
    env_path = get_env_path()
    if load_dotenv is not None and env_path.exists():
        load_dotenv(env_path)
    else:
        # 如果 python-dotenv 未安装，直接从系统环境变量读取
        pass


def get_data_dir() -> Path:
    """获取数据目录，默认 data/"""
    load_env()
    data_dir = os.getenv("DATA_DIR", "data/")
    return PROJECT_ROOT / data_dir


def get_output_dir() -> Path:
    """获取输出目录，默认 output/"""
    load_env()
    output_dir = os.getenv("OUTPUT_DIR", "output/")
    return PROJECT_ROOT / output_dir


def get_log_level() -> str:
    """获取日志级别，默认 INFO"""
    load_env()
    return os.getenv("LOG_LEVEL", "INFO").upper()


def get_config_path() -> Path:
    """获取配置文件路径，默认 config.yaml"""
    load_env()
    config_path = os.getenv("CONFIG_PATH", "config.yaml")
    return PROJECT_ROOT / config_path


class EnvConfig:
    """环境配置类，提供统一的配置访问接口"""

    def __init__(self):
        load_env()
        self._data_dir: Optional[Path] = None
        self._output_dir: Optional[Path] = None
        self._log_level: Optional[str] = None
        self._config_path: Optional[Path] = None

    @property
    def data_dir(self) -> Path:
        """数据目录"""
        if self._data_dir is None:
            self._data_dir = get_data_dir()
        return self._data_dir

    @property
    def output_dir(self) -> Path:
        """输出目录"""
        if self._output_dir is None:
            self._output_dir = get_output_dir()
        return self._output_dir

    @property
    def log_level(self) -> str:
        """日志级别"""
        if self._log_level is None:
            self._log_level = get_log_level()
        return self._log_level

    @property
    def config_path(self) -> Path:
        """配置文件路径"""
        if self._config_path is None:
            self._config_path = get_config_path()
        return self._config_path


# 全局配置实例
_config: Optional[EnvConfig] = None


def get_config() -> EnvConfig:
    """获取全局配置实例"""
    global _config
    if _config is None:
        _config = EnvConfig()
    return _config
