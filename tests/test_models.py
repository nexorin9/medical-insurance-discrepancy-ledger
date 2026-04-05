"""数据模型单元测试"""

from datetime import date, datetime
from medical_insurance_discrepancy.models import (
    DiscrepancyType,
    HisSettlementRecord,
    InsuranceReturnRecord,
    DiscrepancyRecord,
    LedgerSummary,
)


def test_discrepancy_type_enum():
    """测试差异类型枚举"""
    assert DiscrepancyType.ITEM_MISMATCH.value == "项目对照差异"
    assert DiscrepancyType.QUANTITY_DIFF.value == "数量差异"
    assert DiscrepancyType.PRICE_DIFF.value == "单价差异"
    assert DiscrepancyType.OUT_OF_SCOPE.value == "超出支付范围"
    assert DiscrepancyType.DUPLICATE.value == "重复计费"
    assert DiscrepancyType.POLICY_CHANGE.value == "政策调整差异"


def test_his_settlement_record():
    """测试HIS结算记录数据类"""
    record = HisSettlementRecord(
        patient_id="P001",
        inpatient_no="IN001",
        icd10="J18.9",
        item_code="001",
        item_name="血常规检查",
        quantity=1.0,
        unit_price=25.0,
        amount=25.0,
        settlement_date=date(2024, 1, 15)
    )
    assert record.patient_id == "P001"
    assert record.inpatient_no == "IN001"
    assert record.item_code == "001"
    assert record.item_name == "血常规检查"
    assert record.quantity == 1.0
    assert record.unit_price == 25.0
    assert record.amount == 25.0
    assert record.settlement_date == date(2024, 1, 15)


def test_insurance_return_record():
    """测试医保回盘记录数据类"""
    record = InsuranceReturnRecord(
        patient_id="P001",
        inpatient_no="IN001",
        icd10="J18.9",
        item_code="001",
        item_name="血常规检查",
        quantity=1.0,
        unit_price=25.0,
        amount=25.0,
        audit_result="审核通过",
        return_date=date(2024, 1, 16)
    )
    assert record.patient_id == "P001"
    assert record.inpatient_no == "IN001"
    assert record.audit_result == "审核通过"
    assert record.return_date == date(2024, 1, 16)


def test_discrepancy_record():
    """测试差异记录数据类"""
    his_record = HisSettlementRecord(
        patient_id="P001",
        inpatient_no="IN001",
        item_code="001",
        item_name="血常规检查",
        quantity=1.0,
        unit_price=25.0,
        amount=25.0,
        settlement_date=date(2024, 1, 15)
    )
    insurance_record = InsuranceReturnRecord(
        patient_id="P001",
        inpatient_no="IN001",
        item_code="001",
        item_name="血常规检查",
        quantity=1.0,
        unit_price=20.0,
        amount=20.0,
        audit_result="按80%返回",
        return_date=date(2024, 1, 16)
    )
    discrepancy = DiscrepancyRecord(
        discrepancy_id="D001",
        patient_id="P001",
        inpatient_no="IN001",
        discrepancy_type=DiscrepancyType.PRICE_DIFF,
        discrepancy_amount=5.0,
        his_record=his_record,
        insurance_record=insurance_record,
        department="内科",
        reason_description="单价差异：HIS单价25元，医保返回单价20元"
    )
    assert discrepancy.discrepancy_id == "D001"
    assert discrepancy.discrepancy_type == DiscrepancyType.PRICE_DIFF
    assert discrepancy.discrepancy_amount == 5.0
    assert discrepancy.department == "内科"
    assert discrepancy.created_at is not None


def test_ledger_summary():
    """测试台账汇总数据类"""
    summary = LedgerSummary(
        total_discrepancy_count=10,
        total_discrepancy_amount=1500.0,
        by_type={"数量差异": 500.0, "单价差异": 1000.0},
        by_department={"内科": 800.0, "外科": 700.0}
    )
    assert summary.total_discrepancy_count == 10
    assert summary.total_discrepancy_amount == 1500.0
    assert summary.by_type["数量差异"] == 500.0
    assert summary.by_department["内科"] == 800.0


def test_ledger_summary_default():
    """测试台账汇总数据类默认值"""
    summary = LedgerSummary()
    assert summary.total_discrepancy_count == 0
    assert summary.total_discrepancy_amount == 0.0
    assert summary.by_type == {}
    assert summary.by_department == {}


def test_his_record_optional_icd10():
    """测试HIS记录icd10为可选"""
    record = HisSettlementRecord(
        patient_id="P001",
        inpatient_no="IN001",
        item_code="001",
        item_name="血常规检查",
        quantity=1.0,
        unit_price=25.0,
        amount=25.0,
        settlement_date=date(2024, 1, 15)
    )
    assert record.icd10 is None


if __name__ == "__main__":
    import pytest
    pytest.main([__file__, "-v"])
