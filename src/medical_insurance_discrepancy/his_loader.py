# Medical Insurance Discrepancy Ledger
# 医保差异归因台账工具

"""HIS结算数据加载器模块

支持从CSV/Excel/JSON文件加载HIS结算数据，自动推断字段映射。
"""

import csv
import json
import warnings
from datetime import date, datetime
from pathlib import Path
from typing import Optional

import pandas as pd
from tqdm import tqdm

from .models import HisSettlementRecord
from .config_loader import get_config


class HisDataLoader:
    """HIS结算数据加载器

    支持从CSV/Excel/JSON文件加载HIS结算数据，自动推断字段映射。

    Attributes:
        field_mapping: 字段映射字典
        strict_mode: 严格模式，遇到错误记录时抛出异常而非仅警告
    """

    def __init__(self, strict_mode: bool = False, use_config: bool = True):
        """初始化HIS数据加载器

        Args:
            strict_mode: 严格模式，True时遇到错误记录抛出异常，False时仅记录警告
            use_config: 是否使用配置文件中的字段映射，默认True
        """
        self.field_mapping: dict = {}
        self.strict_mode = strict_mode
        self._warnings: list = []
        self._use_config = use_config

    def _get_field_candidates(self) -> dict:
        """获取字段候选映射表

        优先从配置文件读取，配置文件不存在时使用硬编码默认值。

        Returns:
            字段候选映射字典
        """
        if self._use_config:
            try:
                config = get_config()
                mapping = config.get_his_field_mapping()
                if mapping:
                    return mapping
            except Exception:
                pass

        # 默认硬编码值
        return {
            'patient_id': ['patient_id', 'patientid', '患者id', '患者ID', 'patient_no'],
            'inpatient_no': ['inpatient_no', 'inpatientno', '住院号', 'hospitalization_no'],
            'icd10': ['icd10', 'icd_10', 'ICD10', 'diagnostic_code', '诊断编码'],
            'item_code': ['item_code', 'itemcode', '项目代码', 'charge_code', '收费代码'],
            'item_name': ['item_name', 'itemname', '项目名称', 'charge_name', '收费名称', 'item'],
            'quantity': ['quantity', 'qty', '数量', 'num'],
            'unit_price': ['unit_price', 'unitprice', '单价', 'price', 'price_per_unit'],
            'amount': ['amount', 'amt', '金额', 'total', 'total_amount'],
            'settlement_date': ['settlement_date', 'settlementdate', '结算日期', 'date', '结算时间'],
            'department': ['department', 'dept', '科室', 'department_name'],
        }

    def _infer_field_mapping(self, df: pd.DataFrame) -> dict:
        """根据DataFrame列名自动推断字段映射

        Args:
            df: 原始DataFrame

        Returns:
            推断出的字段映射字典
        """
        mapping = {}
        df_columns_lower = {col.lower().strip(): col for col in df.columns}
        field_candidates = self._get_field_candidates()

        for standard_field, candidates in field_candidates.items():
            for candidate in candidates:
                if candidate.lower() in df_columns_lower:
                    mapping[standard_field] = df_columns_lower[candidate.lower()]
                    break
        return mapping

    def _parse_date(self, date_value) -> Optional[date]:
        """解析日期值

        Args:
            date_value: 日期值（字符串或date对象）

        Returns:
            date对象，解析失败返回None
        """
        if date_value is None or (isinstance(date_value, str) and not date_value.strip()):
            return None

        if isinstance(date_value, date):
            return date_value

        if isinstance(date_value, datetime):
            return date_value.date()

        # 尝试多种日期格式
        date_formats = [
            '%Y-%m-%d',
            '%Y/%m/%d',
            '%Y%m%d',
            '%d/%m/%Y',
            '%m/%d/%Y',
            '%Y-%m-%d %H:%M:%S',
            '%Y/%m/%d %H:%M:%S',
        ]

        date_str = str(date_value).strip()
        for fmt in date_formats:
            try:
                return datetime.strptime(date_str, fmt).date()
            except ValueError:
                continue

        return None

    def _to_float(self, value) -> Optional[float]:
        """转换为浮点数

        Args:
            value: 待转换的值

        Returns:
            浮点数，转换失败返回None
        """
        if value is None:
            return None
        try:
            # 处理字符串中的常见格式
            str_val = str(value).strip().replace(',', '').replace('¥', '').replace('元', '')
            return float(str_val)
        except (ValueError, AttributeError):
            return None

    def _to_str(self, value) -> str:
        """转换为字符串

        Args:
            value: 待转换的值

        Returns:
            字符串
        """
        if value is None:
            return ''
        # 处理pandas的NaN和float('nan')
        if isinstance(value, float) and value != value:  # NaN check
            return ''
        return str(value).strip()

    def _is_empty_value(self, value) -> bool:
        """检查值是否为空（包括None、空字符串、NaN）

        Args:
            value: 待检查的值

        Returns:
            是否为空值
        """
        if value is None:
            return True
        # 处理pandas的NaN
        if isinstance(value, float) and value != value:  # NaN check
            return True
        str_val = str(value).strip().lower()
        return str_val == '' or str_val == 'nan' or str_val == 'none'

    def validate_record(self, record: dict, mapping: dict) -> bool:
        """验证必填字段

        Args:
            record: 原始记录字典
            mapping: 字段映射

        Returns:
            验证是否通过
        """
        required_fields = ['patient_id', 'inpatient_no', 'item_code', 'item_name', 'amount']
        for field in required_fields:
            if field not in mapping:
                return False
            value = record.get(field)
            if self._is_empty_value(value):
                return False
        return True

    def _convert_record(self, row: pd.Series, mapping: dict) -> Optional[HisSettlementRecord]:
        """将DataFrame行转换为HisSettlementRecord

        Args:
            row: DataFrame行
            mapping: 字段映射

        Returns:
            HisSettlementRecord对象，转换失败返回None
        """
        try:
            record_dict = {field: row[mapping[field]] for field in mapping if mapping[field] in row.index}

            if not self.validate_record(record_dict, mapping):
                self._warnings.append(f"记录必填字段缺失: {record_dict.get('patient_id', 'UNKNOWN')}")
                return None

            return HisSettlementRecord(
                patient_id=self._to_str(record_dict.get('patient_id')),
                inpatient_no=self._to_str(record_dict.get('inpatient_no')),
                item_code=self._to_str(record_dict.get('item_code')),
                item_name=self._to_str(record_dict.get('item_name')),
                quantity=self._to_float(record_dict.get('quantity')) or 0.0,
                unit_price=self._to_float(record_dict.get('unit_price')) or 0.0,
                amount=self._to_float(record_dict.get('amount')) or 0.0,
                settlement_date=self._parse_date(record_dict.get('settlement_date')) or date.today(),
                icd10=self._to_str(record_dict.get('icd10')) or None,
            )
        except Exception as e:
            warning_msg = f"记录转换失败: {str(e)}"
            if self.strict_mode:
                raise ValueError(warning_msg) from e
            self._warnings.append(warning_msg)
            return None

    def load_from_csv(self, file_path: str, encoding: str = 'utf-8-sig') -> list[HisSettlementRecord]:
        """从CSV文件加载HIS结算数据

        Args:
            file_path: CSV文件路径
            encoding: 文件编码，默认utf-8-sig（支持带BOM的UTF-8）

        Returns:
            HisSettlementRecord列表

        Raises:
            FileNotFoundError: 文件不存在
            ValueError: 数据格式错误
        """
        path = Path(file_path)
        if not path.exists():
            raise FileNotFoundError(f"文件不存在: {file_path}")

        self._warnings = []

        try:
            df = pd.read_csv(file_path, encoding=encoding)
        except UnicodeDecodeError:
            # 尝试其他编码
            for enc in ['gbk', 'gb2312', 'gb18030']:
                try:
                    df = pd.read_csv(file_path, encoding=enc)
                    break
                except UnicodeDecodeError:
                    continue
            else:
                raise ValueError(f"无法识别的文件编码: {file_path}")

        if df.empty:
            raise ValueError("CSV文件为空")

        self.field_mapping = self._infer_field_mapping(df)

        records = []
        for idx, row in tqdm(df.iterrows(), total=len(df), desc="加载HIS数据"):
            record = self._convert_record(row, self.field_mapping)
            if record is not None:
                records.append(record)

        return records

    def load_from_excel(self, file_path: str, sheet_name: Optional[str] = None, show_progress: bool = True) -> list[HisSettlementRecord]:
        """从Excel文件加载HIS结算数据

        Args:
            file_path: Excel文件路径
            sheet_name: 工作表名称，默认为第一个工作表

        Returns:
            HisSettlementRecord列表

        Raises:
            FileNotFoundError: 文件不存在
            ValueError: 数据格式错误
        """
        path = Path(file_path)
        if not path.exists():
            raise FileNotFoundError(f"文件不存在: {file_path}")

        self._warnings = []

        try:
            if sheet_name:
                df = pd.read_excel(file_path, sheet_name=sheet_name)
            else:
                df = pd.read_excel(file_path)
        except Exception as e:
            raise ValueError(f"Excel文件读取失败: {str(e)}") from e

        if df.empty:
            raise ValueError("Excel文件为空")

        self.field_mapping = self._infer_field_mapping(df)

        records = []
        for idx, row in tqdm(df.iterrows(), total=len(df), desc="加载HIS数据(Excel)"):
            record = self._convert_record(row, self.field_mapping)
            if record is not None:
                records.append(record)

        return records

    def load_from_json(self, file_path: str, show_progress: bool = True) -> list[HisSettlementRecord]:
        """从JSON文件加载HIS结算数据

        Args:
            file_path: JSON文件路径

        Returns:
            HisSettlementRecord列表

        Raises:
            FileNotFoundError: 文件不存在
            ValueError: 数据格式错误
        """
        path = Path(file_path)
        if not path.exists():
            raise FileNotFoundError(f"文件不存在: {file_path}")

        self._warnings = []

        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
        except json.JSONDecodeError as e:
            raise ValueError(f"JSON文件解析失败: {str(e)}") from e

        # 支持JSON数组或包含数组的对象
        if isinstance(data, list):
            records_data = data
        elif isinstance(data, dict):
            # 尝试找到数组字段
            for key in ['data', 'records', 'his_data', 'settlements']:
                if key in data and isinstance(data[key], list):
                    records_data = data[key]
                    break
            else:
                raise ValueError("JSON格式错误：未找到数据数组")
        else:
            raise ValueError("JSON格式错误：根对象应为数组或包含数据数组的对象")

        records = []
        for idx, record_dict in enumerate(records_data):
            try:
                # JSON数据使用标准字段名
                record = HisSettlementRecord(
                    patient_id=self._to_str(record_dict.get('patient_id')),
                    inpatient_no=self._to_str(record_dict.get('inpatient_no')),
                    item_code=self._to_str(record_dict.get('item_code')),
                    item_name=self._to_str(record_dict.get('item_name')),
                    quantity=self._to_float(record_dict.get('quantity')) or 0.0,
                    unit_price=self._to_float(record_dict.get('unit_price')) or 0.0,
                    amount=self._to_float(record_dict.get('amount')) or 0.0,
                    settlement_date=self._parse_date(record_dict.get('settlement_date')) or date.today(),
                    icd10=self._to_str(record_dict.get('icd10')) or None,
                )

                if self.validate_record(record_dict, {k: k for k in record_dict.keys()}):
                    records.append(record)
                else:
                    self._warnings.append(f"第{idx+1}条记录必填字段缺失")
            except Exception as e:
                warning_msg = f"第{idx+1}条记录转换失败: {str(e)}"
                if self.strict_mode:
                    raise ValueError(warning_msg) from e
                self._warnings.append(warning_msg)

        return records

    def get_warnings(self) -> list[str]:
        """获取加载过程中的警告信息

        Returns:
            警告信息列表
        """
        return self._warnings.copy()

    def clear_warnings(self) -> None:
        """清除警告信息"""
        self._warnings = []
