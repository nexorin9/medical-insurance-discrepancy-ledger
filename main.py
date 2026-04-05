#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
医保差异归因台账工具 - CLI 入口脚本

使用方法:
    python main.py --help
    python main.py analyze --his data/sample_his.csv --insurance data/sample_insurance.json
    python main.py summary --input output/ledger.csv
    python main.py query --input output/ledger.csv --department 内科
"""

from medical_insurance_discrepancy.cli import main

if __name__ == "__main__":
    main()