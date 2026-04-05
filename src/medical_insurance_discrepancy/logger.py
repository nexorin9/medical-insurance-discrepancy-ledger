"""日志系统模块

提供统一的日志配置和管理，支持按日期滚动记录到 logs/ 目录。
"""

import logging
import sys
from datetime import datetime
from logging.handlers import TimedRotatingFileHandler
from pathlib import Path
from typing import Optional


# 全局日志器字典，便于复用
_loggers: dict[str, logging.Logger] = {}


def get_log_dir() -> Path:
    """获取日志目录路径

    Returns:
        logs/ 目录的 Path 对象
    """
    # 尝试从项目根目录计算
    current_file = Path(__file__).resolve()
    project_root = current_file.parent.parent.parent  # src -> project -> round
    log_dir = project_root / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    return log_dir


def setup_logger(
    name: str = "medical_insurance_discrepancy",
    log_level: str = "INFO",
    log_dir: Optional[Path] = None,
    when: str = "midnight",
    interval: int = 1,
    backup_count: int = 30,
) -> logging.Logger:
    """设置日志系统

    Args:
        name: 日志器名称，默认 "medical_insurance_discrepancy"
        log_level: 日志级别（DEBUG/INFO/WARNING/ERROR/CRITICAL），默认 INFO
        log_dir: 日志目录路径，默认使用项目根目录的 logs/
        when: 滚动时间点，默认 midnight（每天午夜）
        interval: 滚动间隔，默认 1
        backup_count: 保留的旧日志文件数量，默认 30

    Returns:
        配置好的日志器对象
    """
    # 如果已存在该名称的日志器，直接返回
    if name in _loggers:
        return _loggers[name]

    logger = logging.getLogger(name)
    logger.setLevel(getattr(logging, log_level.upper(), logging.INFO))

    # 避免重复添加 handler
    if logger.handlers:
        return logger

    # 日志格式
    log_format = logging.Formatter(
        fmt="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    # 控制台 Handler
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(logging.INFO)
    console_handler.setFormatter(log_format)
    logger.addHandler(console_handler)

    # 文件 Handler（按日期滚动）
    if log_dir is None:
        log_dir = get_log_dir()

    log_file = log_dir / f"{name}.log"
    file_handler = TimedRotatingFileHandler(
        filename=str(log_file),
        when=when,
        interval=interval,
        backupCount=backup_count,
        encoding="utf-8",
    )
    file_handler.setLevel(logging.DEBUG)
    file_handler.setFormatter(log_format)
    logger.addHandler(file_handler)

    # 记录初始化信息
    logger.info(f"日志系统初始化完成，日志文件: {log_file}")

    # 保存到全局字典
    _loggers[name] = logger

    return logger


def get_logger(
    name: str = "medical_insurance_discrepancy",
) -> logging.Logger:
    """获取已配置的日志器

    如果日志器不存在，会创建一个默认配置的日志器。

    Args:
        name: 日志器名称

    Returns:
        日志器对象
    """
    if name not in _loggers:
        return setup_logger(name)
    return _loggers[name]


def log_data_loading(
    logger: logging.Logger,
    source: str,
    record_count: int,
    warning_count: int = 0,
) -> None:
    """记录数据加载日志

    Args:
        logger: 日志器对象
        source: 数据来源（如 "HIS"、"医保"）
        record_count: 加载的记录数
        warning_count: 警告数量
    """
    if warning_count > 0:
        logger.warning(
            f"数据加载完成 [{source}]: {record_count} 条记录, {warning_count} 条警告"
        )
    else:
        logger.info(f"数据加载完成 [{source}]: {record_count} 条记录")


def log_attribution_start(
    logger: logging.Logger,
    his_count: int,
    insurance_count: int,
) -> None:
    """记录归因分析开始

    Args:
        logger: 日志器对象
        his_count: HIS 记录数
        insurance_count: 医保记录数
    """
    logger.info(
        f"归因分析开始: HIS {his_count} 条 vs 医保 {insurance_count} 条"
    )


def log_attribution_result(
    logger: logging.Logger,
    discrepancy_count: int,
    his_unmatched: int,
    insurance_unmatched: int,
    total_amount: float,
) -> None:
    """记录归因分析结果

    Args:
        logger: 日志器对象
        discrepancy_count: 差异记录数
        his_unmatched: HIS 未匹配数
        insurance_unmatched: 医保未匹配数
        total_amount: 差异总金额
    """
    logger.info(
        f"归因分析完成: 发现 {discrepancy_count} 条差异, "
        f"HIS未匹配 {his_unmatched} 条, 医保未匹配 {insurance_unmatched} 条, "
        f"差异总金额 {total_amount:.2f} 元"
    )


def log_ledger_generation(
    logger: logging.Logger,
    output_path: str,
    record_count: int,
    output_format: str,
) -> None:
    """记录台账生成

    Args:
        logger: 日志器对象
        output_path: 输出文件路径
        record_count: 输出记录数
        output_format: 输出格式（csv/excel）
    """
    logger.info(
        f"台账生成完成: {output_format.upper()} 格式, "
        f"{record_count} 条记录, 路径: {output_path}"
    )


def log_error(
    logger: logging.Logger,
    error_type: str,
    error_message: str,
    context: Optional[str] = None,
) -> None:
    """记录错误日志

    Args:
        logger: 日志器对象
        error_type: 错误类型
        error_message: 错误消息
        context: 额外的上下文信息
    """
    msg = f"错误 [{error_type}]: {error_message}"
    if context:
        msg += f", 上下文: {context}"
    logger.error(msg)


def log_warning(
    logger: logging.Logger,
    warning_message: str,
    context: Optional[str] = None,
) -> None:
    """记录警告日志

    Args:
        logger: 日志器对象
        warning_message: 警告消息
        context: 额外的上下文信息
    """
    msg = f"警告: {warning_message}"
    if context:
        msg += f", 上下文: {context}"
    logger.warning(msg)
