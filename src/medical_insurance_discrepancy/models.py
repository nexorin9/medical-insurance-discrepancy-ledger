"""数据模型定义模块

定义医保差异归因台账工具的核心数据模型：
- HisSettlementRecord: HIS结算记录
- InsuranceReturnRecord: 医保回盘记录
- DiscrepancyRecord: 差异记录
- DiscrepancyType: 差异类型枚举
"""

from dataclasses import dataclass, field
from datetime import date, datetime
from enum import Enum
from typing import Optional


class DiscrepancyType(Enum):
    """差异类型枚举

    六种差异类型：
    - ITEM_MISMATCH: 项目对照差异（HIS项目代码/名称与医保返回不一致）
    - QUANTITY_DIFF: 数量差异（同一项目数量不一致）
    - PRICE_DIFF: 单价差异（同一项目单价不一致）
    - OUT_OF_SCOPE: 超出支付范围（项目不在医保目录内）
    - DUPLICATE: 重复计费（同一费用在相近时间点重复出现）
    - POLICY_CHANGE: 政策调整差异（DRG权重变化等）
    """
    ITEM_MISMATCH = "项目对照差异"
    QUANTITY_DIFF = "数量差异"
    PRICE_DIFF = "单价差异"
    OUT_OF_SCOPE = "超出支付范围"
    DUPLICATE = "重复计费"
    POLICY_CHANGE = "政策调整差异"


@dataclass
class HisSettlementRecord:
    """HIS结算记录数据类

    Attributes:
        patient_id: 患者ID
        inpatient_no: 住院号
        icd10: ICD10诊断编码
        item_code: 收费项目代码
        item_name: 收费项目名称
        quantity: 数量
        unit_price: 单价
        amount: 金额
        settlement_date: 结算日期
    """
    patient_id: str
    inpatient_no: str
    item_code: str
    item_name: str
    quantity: float
    unit_price: float
    amount: float
    settlement_date: date
    icd10: Optional[str] = None


@dataclass
class InsuranceReturnRecord:
    """医保回盘记录数据类

    Attributes:
        patient_id: 患者ID
        inpatient_no: 住院号
        icd10: ICD10诊断编码
        item_code: 收费项目代码
        item_name: 收费项目名称
        quantity: 数量
        unit_price: 单价
        amount: 金额
        audit_result: 审核结果
        return_date: 返回日期
    """
    patient_id: str
    inpatient_no: str
    item_code: str
    item_name: str
    quantity: float
    unit_price: float
    amount: float
    audit_result: str
    return_date: date
    icd10: Optional[str] = None


@dataclass
class DiscrepancyRecord:
    """差异记录数据类

    Attributes:
        discrepancy_id: 差异ID
        patient_id: 患者ID
        inpatient_no: 住院号
        discrepancy_type: 差异类型
        discrepancy_amount: 差异金额
        his_record: HIS记录
        insurance_record: 医保记录
        department: 科室
        reason_description: 原因描述
    """
    discrepancy_id: str
    patient_id: str
    inpatient_no: str
    discrepancy_type: DiscrepancyType
    discrepancy_amount: float
    his_record: Optional[HisSettlementRecord] = None
    insurance_record: Optional[InsuranceReturnRecord] = None
    department: Optional[str] = None
    reason_description: Optional[str] = None
    created_at: datetime = field(default_factory=datetime.now)


@dataclass
class ErrorRecord:
    """错误记录数据类

    Attributes:
        error_id: 错误ID
        error_type: 错误类型（LOADING_ERROR/MATCH_FAILURE）
        source: 数据来源（HIS/INSURANCE）
        patient_id: 患者ID（如有）
        inpatient_no: 住院号（如有）
        raw_data: 原始数据
        error_description: 错误描述
        occurred_at: 发生时间
    """
    error_id: str
    error_type: str  # LOADING_ERROR / MATCH_FAILURE
    source: str  # HIS / INSURANCE / SYSTEM
    patient_id: Optional[str] = None
    inpatient_no: Optional[str] = None
    raw_data: Optional[str] = None
    error_description: str = ""
    occurred_at: datetime = field(default_factory=datetime.now)


@dataclass
class LedgerSummary:
    """台账汇总数据类

    Attributes:
        total_discrepancy_count: 差异总条数
        total_discrepancy_amount: 差异总金额
        by_type: 按类型统计的差异金额
        by_department: 按科室统计的差异金额
    """
    total_discrepancy_count: int = 0
    total_discrepancy_amount: float = 0.0
    by_type: dict = field(default_factory=dict)
    by_department: dict = field(default_factory=dict)
