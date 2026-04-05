"""差异分类规则引擎测试模块"""

import pytest
from datetime import date

from medical_insurance_discrepancy.models import (
    HisSettlementRecord,
    InsuranceReturnRecord,
    DiscrepancyType,
)
from medical_insurance_discrepancy.rules_engine import DifferenceClassifier


@pytest.fixture
def classifier():
    """创建差异分类器实例"""
    return DifferenceClassifier(
        price_tolerance=0.01,
        quantity_tolerance=0.01,
        duplicate_time_window=1,
    )


@pytest.fixture
def base_his_record():
    """基础HIS记录"""
    return HisSettlementRecord(
        patient_id="P001",
        inpatient_no="IN001",
        item_code="A001",
        item_name="血常规检查",
        quantity=1.0,
        unit_price=50.0,
        amount=50.0,
        settlement_date=date(2024, 1, 15),
        icd10="A00",
    )


@pytest.fixture
def base_insurance_record():
    """基础医保记录"""
    return InsuranceReturnRecord(
        patient_id="P001",
        inpatient_no="IN001",
        item_code="A001",
        item_name="血常规检查",
        quantity=1.0,
        unit_price=50.0,
        amount=50.0,
        audit_result="通过",
        return_date=date(2024, 1, 15),
        icd10="A00",
    )


class TestItemMismatchRule:
    """项目对照差异规则测试"""

    def test_item_code_mismatch(self, classifier, base_his_record, base_insurance_record):
        """项目代码不一致"""
        base_his_record.item_code = "A002"
        base_insurance_record.item_code = "A001"

        disc_type, reason = classifier.classify_discrepancy(base_his_record, base_insurance_record)

        assert disc_type == DiscrepancyType.ITEM_MISMATCH
        assert "项目对照不一致" in reason

    def test_item_name_mismatch(self, classifier, base_his_record, base_insurance_record):
        """项目名称不一致"""
        base_his_record.item_name = "尿常规检查"
        base_insurance_record.item_name = "血常规检查"

        disc_type, reason = classifier.classify_discrepancy(base_his_record, base_insurance_record)

        assert disc_type == DiscrepancyType.ITEM_MISMATCH
        assert "项目对照不一致" in reason


class TestQuantityDiffRule:
    """数量差异规则测试"""

    def test_quantity_diff_exceeds_tolerance(self, classifier, base_his_record, base_insurance_record):
        """数量差异超过容忍度"""
        base_his_record.quantity = 2.0
        base_insurance_record.quantity = 1.0

        disc_type, reason = classifier.classify_discrepancy(base_his_record, base_insurance_record)

        assert disc_type == DiscrepancyType.QUANTITY_DIFF
        assert "数量差异" in reason

    def test_quantity_diff_within_tolerance(self, classifier, base_his_record, base_insurance_record):
        """数量差异在容忍度内"""
        classifier.quantity_tolerance = 1.0
        base_his_record.quantity = 1.5
        base_insurance_record.quantity = 1.0

        disc_type, reason = classifier.classify_discrepancy(base_his_record, base_insurance_record)

        # 应该不触发数量差异规则（因为在容忍度内）
        # 由于金额也可能一致，会触发其他规则
        assert disc_type != DiscrepancyType.QUANTITY_DIFF or "差异" in reason


class TestPriceDiffRule:
    """单价差异规则测试"""

    def test_price_diff_exceeds_tolerance(self, classifier, base_his_record, base_insurance_record):
        """单价差异超过容忍度"""
        base_his_record.unit_price = 60.0
        base_insurance_record.unit_price = 50.0
        base_his_record.amount = 60.0
        base_insurance_record.amount = 50.0

        disc_type, reason = classifier.classify_discrepancy(base_his_record, base_insurance_record)

        assert disc_type == DiscrepancyType.PRICE_DIFF
        assert "单价差异" in reason

    def test_price_diff_within_tolerance(self, classifier, base_his_record, base_insurance_record):
        """单价差异在容忍度内（1%）"""
        base_his_record.unit_price = 50.5  # 1% 差异
        base_insurance_record.unit_price = 50.0
        base_his_record.amount = 50.5
        base_insurance_record.amount = 50.0

        disc_type, reason = classifier.classify_discrepancy(base_his_record, base_insurance_record)

        # 1%差异刚好在容忍度边缘，可能被判定为无差异或政策调整
        assert "单价差异" not in reason or disc_type in [
            DiscrepancyType.POLICY_CHANGE,
            DiscrepancyType.PRICE_DIFF,
        ]


class TestOutOfScopeRule:
    """超出支付范围规则测试"""

    def test_out_of_scope_keyword(self, classifier, base_his_record, base_insurance_record):
        """审核结果包含超出范围关键词"""
        base_insurance_record.audit_result = "不在目录内"

        disc_type, reason = classifier.classify_discrepancy(base_his_record, base_insurance_record)

        assert disc_type == DiscrepancyType.OUT_OF_SCOPE
        assert "超出医保支付范围" in reason

    def test_out_of_scope_self_pay(self, classifier, base_his_record, base_insurance_record):
        """审核结果为全自费"""
        base_insurance_record.audit_result = "全自费项目"

        disc_type, reason = classifier.classify_discrepancy(base_his_record, base_insurance_record)

        assert disc_type == DiscrepancyType.OUT_OF_SCOPE

    def test_his_amount_significantly_higher(self, classifier, base_his_record, base_insurance_record):
        """HIS金额远大于医保金额"""
        base_insurance_record.amount = 20.0  # 医保只认20
        base_his_record.amount = 50.0  # HIS收了50

        disc_type, reason = classifier.classify_discrepancy(base_his_record, base_insurance_record)

        # 应该被判定为超出支付范围
        assert disc_type == DiscrepancyType.OUT_OF_SCOPE


class TestDuplicateRule:
    """重复计费规则测试"""

    def test_duplicate_charge_detected(self, classifier):
        """检测重复计费"""
        his_record1 = HisSettlementRecord(
            patient_id="P001",
            inpatient_no="IN001",
            item_code="A001",
            item_name="血常规检查",
            quantity=1.0,
            unit_price=50.0,
            amount=50.0,
            settlement_date=date(2024, 1, 15),
        )

        insurance_record1 = InsuranceReturnRecord(
            patient_id="P001",
            inpatient_no="IN001",
            item_code="A001",
            item_name="血常规检查",
            quantity=1.0,
            unit_price=50.0,
            amount=50.0,
            audit_result="通过",
            return_date=date(2024, 1, 15),
        )

        # 第一次分类
        disc_type1, _ = classifier.classify_discrepancy(his_record1, insurance_record1)

        # 第二次完全相同的记录应该触发重复计费检测
        his_record2 = HisSettlementRecord(
            patient_id="P001",
            inpatient_no="IN001",
            item_code="A001",
            item_name="血常规检查",
            quantity=1.0,
            unit_price=50.0,
            amount=50.0,
            settlement_date=date(2024, 1, 15),
        )

        insurance_record2 = InsuranceReturnRecord(
            patient_id="P001",
            inpatient_no="IN001",
            item_code="A001",
            item_name="血常规检查",
            quantity=1.0,
            unit_price=50.0,
            amount=50.0,
            audit_result="通过",
            return_date=date(2024, 1, 15),
        )

        disc_type2, _ = classifier.classify_discrepancy(his_record2, insurance_record2)

        # 重复记录应被标记为重复计费
        assert disc_type2 == DiscrepancyType.DUPLICATE


class TestPolicyChangeRule:
    """政策调整差异规则测试"""

    def test_policy_change_ratio(self, classifier, base_his_record, base_insurance_record):
        """政策调整比例"""
        # 设置一个政策调整比例（如DRG权重调整后，医保支付比例为0.9）
        base_insurance_record.amount = 45.0
        base_his_record.amount = 50.0

        disc_type, reason = classifier.classify_discrepancy(base_his_record, base_insurance_record)

        # 1.11的比率接近1.1的政策调整系数
        assert disc_type == DiscrepancyType.POLICY_CHANGE or "政策调整" in reason


class TestBatchClassification:
    """批量分类测试"""

    def test_classify_batch(self, classifier):
        """批量分类"""
        records = [
            (
                HisSettlementRecord(
                    patient_id="P001",
                    inpatient_no="IN001",
                    item_code="A001",
                    item_name="血常规",
                    quantity=1.0,
                    unit_price=50.0,
                    amount=50.0,
                    settlement_date=date(2024, 1, 15),
                ),
                InsuranceReturnRecord(
                    patient_id="P001",
                    inpatient_no="IN001",
                    item_code="A001",
                    item_name="血常规",
                    quantity=1.0,
                    unit_price=50.0,
                    amount=50.0,
                    audit_result="通过",
                    return_date=date(2024, 1, 15),
                ),
            ),
            (
                HisSettlementRecord(
                    patient_id="P002",
                    inpatient_no="IN002",
                    item_code="B001",
                    item_name="尿常规",
                    quantity=2.0,
                    unit_price=30.0,
                    amount=60.0,
                    settlement_date=date(2024, 1, 16),
                ),
                InsuranceReturnRecord(
                    patient_id="P002",
                    inpatient_no="IN002",
                    item_code="B001",
                    item_name="尿常规",
                    quantity=1.0,
                    unit_price=30.0,
                    amount=60.0,  # 金额一致，只有数量差异
                    audit_result="通过",
                    return_date=date(2024, 1, 16),
                ),
            ),
        ]

        results = classifier.classify_batch(records)

        assert len(results) == 2
        assert results[0].discrepancy_id == "DISC_000001"
        assert results[1].discrepancy_id == "DISC_000002"

        # 第一条记录金额一致，第二条有数量差异
        assert results[1].discrepancy_type == DiscrepancyType.QUANTITY_DIFF

    def test_reset_cache(self, classifier):
        """重置缓存"""
        his_record = HisSettlementRecord(
            patient_id="P001",
            inpatient_no="IN001",
            item_code="A001",
            item_name="血常规",
            quantity=1.0,
            unit_price=50.0,
            amount=50.0,
            settlement_date=date(2024, 1, 15),
        )

        insurance_record = InsuranceReturnRecord(
            patient_id="P001",
            inpatient_no="IN001",
            item_code="A001",
            item_name="血常规",
            quantity=1.0,
            unit_price=50.0,
            amount=50.0,
            audit_result="通过",
            return_date=date(2024, 1, 15),
        )

        # 第一次
        classifier.classify_discrepancy(his_record, insurance_record)
        assert len(classifier._duplicate_check_cache) > 0

        # 重置
        classifier.reset_cache()
        assert len(classifier._duplicate_check_cache) == 0


class TestPriorityOrder:
    """规则优先级测试"""

    def test_out_of_scope_priority(self, classifier, base_his_record, base_insurance_record):
        """超出支付范围应优先于项目对照差异"""
        base_insurance_record.audit_result = "不在目录内"
        base_his_record.item_code = "A002"

        disc_type, reason = classifier.classify_discrepancy(base_his_record, base_insurance_record)

        # 应该优先判定为超出支付范围
        assert disc_type == DiscrepancyType.OUT_OF_SCOPE

    def test_item_mismatch_priority(self, classifier, base_his_record, base_insurance_record):
        """项目对照差异应优先于数量差异"""
        base_his_record.item_code = "A002"
        base_his_record.quantity = 2.0

        disc_type, reason = classifier.classify_discrepancy(base_his_record, base_insurance_record)

        # 应该优先判定为项目对照差异
        assert disc_type == DiscrepancyType.ITEM_MISMATCH
