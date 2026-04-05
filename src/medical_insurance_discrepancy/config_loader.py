"""配置加载模块

从 config.yaml 加载配置，提供统一的配置访问接口。
"""

import os
from pathlib import Path
from typing import Any, Optional

import yaml


class ConfigLoader:
    """配置加载器

    单例模式，确保配置只加载一次。

    Attributes:
        _instance: 单例实例
        _config: 配置字典
        _config_path: 配置文件路径
    """

    _instance: Optional['ConfigLoader'] = None
    _config: Optional[dict] = None
    _config_path: Optional[Path] = None

    def __new__(cls) -> 'ConfigLoader':
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(self) -> None:
        if self._config is None:
            self._load_config()

    def _find_config_file(self) -> Path:
        """查找配置文件路径

        优先级：
        1. 环境变量 CONFIG_PATH 指定的路径
        2. 项目根目录下的 config.yaml
        3. 当前工作目录下的 config.yaml

        Returns:
            配置文件路径

        Raises:
            FileNotFoundError: 配置文件不存在
        """
        # 1. 环境变量
        env_path = os.environ.get('CONFIG_PATH')
        if env_path and Path(env_path).exists():
            return Path(env_path)

        # 2. 项目根目录（相对于此文件的父目录的父目录）
        current_file = Path(__file__)
        project_root = current_file.parent.parent.parent
        config_in_root = project_root / 'config.yaml'
        if config_in_root.exists():
            self._config_path = config_in_root
            return config_in_root

        # 3. 当前工作目录
        cwd_config = Path.cwd() / 'config.yaml'
        if cwd_config.exists():
            return cwd_config

        raise FileNotFoundError(
            "配置文件 config.yaml 未找到。"
            "请在项目根目录创建 config.yaml，或设置 CONFIG_PATH 环境变量。"
        )

    def _load_config(self) -> None:
        """加载配置文件"""
        try:
            config_path = self._find_config_file()
            with open(config_path, 'r', encoding='utf-8') as f:
                self._config = yaml.safe_load(f)
        except FileNotFoundError:
            # 配置文件不存在时使用默认配置
            self._config = self._get_default_config()
        except yaml.YAMLError as e:
            raise ValueError(f"配置文件解析失败: {e}")

    def _get_default_config(self) -> dict:
        """获取默认配置

        当配置文件不存在时使用。

        Returns:
            默认配置字典
        """
        return {
            'his_field_mapping': {
                'patient_id': ['patient_id', 'patientid', '患者id', '患者ID'],
                'inpatient_no': ['inpatient_no', 'inpatientno', '住院号'],
                'item_code': ['item_code', 'itemcode', '项目代码'],
                'item_name': ['item_name', 'itemname', '项目名称'],
                'quantity': ['quantity', 'qty', '数量'],
                'unit_price': ['unit_price', 'unitprice', '单价'],
                'amount': ['amount', 'amt', '金额'],
                'settlement_date': ['settlement_date', '结算日期'],
                'department': ['department', 'dept', '科室'],
            },
            'insurance_field_mapping': {
                'patient_id': ['patient_id', 'patientid', '患者id', '患者ID'],
                'inpatient_no': ['inpatient_no', 'inpatientno', '住院号'],
                'item_code': ['item_code', 'itemcode', '项目代码'],
                'item_name': ['item_name', 'itemname', '项目名称'],
                'quantity': ['quantity', 'qty', '数量'],
                'unit_price': ['unit_price', 'unitprice', '单价'],
                'amount': ['amount', 'amt', '金额'],
                'return_date': ['return_date', '返回日期', '审核日期'],
                'audit_result': ['audit_result', '审核结果'],
                'department': ['department', 'dept', '科室'],
            },
            'discrepancy_thresholds': {
                'price_tolerance': 0.01,
                'quantity_tolerance': 0.01,
                'duplicate_time_window': 1,
                'out_of_scope_ratio': 1.5,
                'policy_ratios': [0.85, 0.9, 0.95, 1.05, 1.1, 1.15, 1.2, 1.25, 1.3],
                'policy_tolerance': 0.05,
            },
            'department_list': [
                '内科', '外科', '儿科', '妇产科', '骨科', '神经科', '心内科',
                '呼吸科', '消化科', '肾内科', '内分泌科', '血液科', '肿瘤科',
                '眼科', '耳鼻喉科', '口腔科', '皮肤科', '感染科', '急诊科',
                '重症医学科', '中医科', '康复科', '麻醉科', '放射科', '超声科',
                '检验科', '病理科', '药剂科', '营养科', '其他',
            ],
            'out_of_scope_keywords': [
                '不在目录', '超出范围', '不符合', '违规', '自付',
                '全自费', '不予支付', '项目不存在', '目录外',
            ],
            'data_loading': {
                'strict_mode': False,
                'default_encoding': 'utf-8-sig',
                'date_formats': [
                    '%Y-%m-%d', '%Y/%m/%d', '%Y%m%d',
                    '%d/%m/%Y', '%m/%d/%Y',
                    '%Y-%m-%d %H:%M:%S', '%Y/%m/%d %H:%M:%S',
                ],
            },
            'ledger_output': {
                'default_format': 'csv',
                'default_output_dir': 'output',
                'excel': {
                    'header_bg_color': 'D9E1F2',
                    'positive_amount_color': '0000FF',
                    'negative_amount_color': 'FF0000',
                    'auto_adjust_width': True,
                },
            },
        }

    def get(self, key: str, default: Any = None) -> Any:
        """获取配置项

        支持点号分隔的嵌套键，如 'discrepancy_thresholds.price_tolerance'

        Args:
            key: 配置键（支持嵌套，如 'section.subsection.key'）
            default: 默认值

        Returns:
            配置值，不存在则返回默认值
        """
        keys = key.split('.')
        value = self._config

        for k in keys:
            if isinstance(value, dict) and k in value:
                value = value[k]
            else:
                return default

        return value

    def get_his_field_mapping(self) -> dict:
        """获取HIS字段映射配置

        Returns:
            HIS字段映射字典
        """
        return self._config.get('his_field_mapping', {})

    def get_insurance_field_mapping(self) -> dict:
        """获取医保字段映射配置

        Returns:
            医保字段映射字典
        """
        return self._config.get('insurance_field_mapping', {})

    def get_discrepancy_thresholds(self) -> dict:
        """获取差异分类阈值配置

        Returns:
            差异分类阈值字典
        """
        return self._config.get('discrepancy_thresholds', {})

    def get_department_list(self) -> list:
        """获取科室列表配置

        Returns:
            科室列表
        """
        return self._config.get('department_list', [])

    def get_out_of_scope_keywords(self) -> list:
        """获取超出支付范围关键词列表

        Returns:
            超出支付范围关键词列表
        """
        return self._config.get('out_of_scope_keywords', [])

    def get_data_loading_config(self) -> dict:
        """获取数据加载配置

        Returns:
            数据加载配置字典
        """
        return self._config.get('data_loading', {})

    def get_ledger_output_config(self) -> dict:
        """获取台账输出配置

        Returns:
            台账输出配置字典
        """
        return self._config.get('ledger_output', {})

    def get_price_tolerance(self) -> float:
        """获取单价差异容忍度

        Returns:
            单价差异容忍度（百分比）
        """
        return self.get('discrepancy_thresholds.price_tolerance', 0.01)

    def get_quantity_tolerance(self) -> float:
        """获取数量差异容忍度

        Returns:
            数量差异容忍度（绝对值）
        """
        return self.get('discrepancy_thresholds.quantity_tolerance', 0.01)

    def get_duplicate_time_window(self) -> int:
        """获取重复计费判定时间窗口

        Returns:
            时间窗口天数
        """
        return self.get('discrepancy_thresholds.duplicate_time_window', 1)

    def get_policy_ratios(self) -> list:
        """获取政策调整比例列表

        Returns:
            政策调整比例列表
        """
        return self.get('discrepancy_thresholds.policy_ratios', [
            0.85, 0.9, 0.95, 1.05, 1.1, 1.15, 1.2, 1.25, 1.3
        ])

    def get_policy_tolerance(self) -> float:
        """获取政策调整比例容忍度

        Returns:
            政策调整比例容忍度（百分比）
        """
        return self.get('discrepancy_thresholds.policy_tolerance', 0.05)

    def reload(self) -> None:
        """重新加载配置"""
        self._config = None
        self._load_config()


# 全局配置实例
_config_loader: Optional[ConfigLoader] = None


def get_config() -> ConfigLoader:
    """获取配置加载器单例

    Returns:
        ConfigLoader 实例
    """
    global _config_loader
    if _config_loader is None:
        _config_loader = ConfigLoader()
    return _config_loader


def reload_config() -> ConfigLoader:
    """重新加载配置并返回配置加载器

    Returns:
        新的 ConfigLoader 实例
    """
    global _config_loader
    _config_loader = ConfigLoader()
    return _config_loader
