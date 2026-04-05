#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
医保差异归因台账工具 - 便捷运行脚本

提供简化的命令行接口，自动创建 output 目录，
直接调用 CLI 的 analyze 命令执行差异归因分析。

使用方法:
    python run.py --his data/sample_his.csv --insurance data/sample_insurance.json
    python run.py --his data/sample_his.csv --insurance data/sample_insurance.json --output output/my_ledger.csv
    python run.py --his data/sample_his.csv --insurance data/sample_insurance.json --format excel
    python run.py --his data/sample_his.csv --insurance data/sample_insurance.json --department 内科
"""

import os
import sys
from pathlib import Path

# 确保项目根目录在 Python 路径中
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root / "src"))

from medical_insurance_discrepancy.cli import main as cli_main
from medical_insurance_discrepancy.cli import analyze


def ensure_output_dir():
    """自动创建 output 目录"""
    output_dir = project_root / "output"
    if not output_dir.exists():
        output_dir.mkdir(parents=True, exist_ok=True)
        print(f"已创建输出目录: {output_dir}")


def main():
    """便捷运行入口"""
    # 自动创建 output 目录
    ensure_output_dir()

    # 调用 CLI 主命令
    cli_main()


if __name__ == "__main__":
    main()
