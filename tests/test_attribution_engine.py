"""差异归因引擎单元测试"""

from datetime import date

import pytest

from medical_insurance_discrepancy.models import (
    HisSettlementRecord,
    InsuranceReturnRecord,
    DiscrepancyType,
)
from medical_insurance_discrepancy.attribution_engine import AttributionEngine


class TestAttributionEngine:
    """AttributionEngine 测试类"""

    @pytest.fixture
    def engine(self):
        """创建归因引擎实例"""
        return AttributionEngine(
            price_tolerance=0.01,
            quantity_tolerance=0.01,
        )

    @pytest.fixture
    def sample_his_records(self):
        """示例HIS记录"""
        return [
            HisSettlementRecord(
                patient_id="P001",
                inpatient_no="IN001",
                item_code="A001",
                item_name="血常规检查",
                quantity=1,
                unit_price=35.00,
                amount=35.00,
                settlement_date=date(2024, 1, 15),
            ),
            HisSettlementRecord(
                patient_id="P001",
                inpatient_no="IN001",
                item_code="A002",
                item_name="静脉注射",
                quantity=1,
                unit_price=15.00,
                amount=15.00,
                settlement_date=date(2024, 1, 15),
            ),
            HisSettlementRecord(
                patient_id="P002",
                inpatient_no="IN002",
                item_code="B001",
                item_name="CT头部平扫",
                quantity=1,
                unit_price=350.00,
                amount=350.00,
                settlement_date=date(2024, 1, 16),
            ),
        ]

    @pytest.fixture
    def sample_insurance_records(self):
        """示例医保记录"""
        return [
            InsuranceReturnRecord(
                patient_id="P001",
                inpatient_no="IN001",
                item_code="A001",
                item_name="血常规检查",
                quantity=1,
                unit_price=35.00,
                amount=35.00,
                audit_result="通过",
                return_date=date(2024, 1, 15),
            ),
            InsuranceReturnRecord(
                patient_id="P001",
                inpatient_no="IN001",
                item_code="A002",
                item_name="静脉注射",
                quantity=1,
                unit_price=12.00,  # 单价差异
                amount=12.00,
                audit_result="扣减",
                return_date=date(2024, 1, 15),
            ),
            # P002 B001 没有对应的医保记录（会形成HIS未匹配）
        ]

    def test_create_record_key(self, engine):
        """测试生成记录唯一键"""
        key = engine._create_record_key("P001", "IN001", "A001")
        assert key == "P001_IN001_A001"

    def test_match_records_all_matched(self, engine):
        """测试完全匹配的情况"""
        his_records = [
            HisSettlementRecord(
                patient_id="P001",
                inpatient_no="IN001",
                item_code="A001",
                item_name="检查",
                quantity=1,
                unit_price=10.0,
                amount=10.0,
                settlement_date=date(2024, 1, 15),
            ),
        ]
        insurance_records = [
            InsuranceReturnRecord(
                patient_id="P001",
                inpatient_no="IN001",
                item_code="A001",
                item_name="检查",
                quantity=1,
                unit_price=10.0,
                amount=10.0,
                audit_result="通过",
                return_date=date(2024, 1, 15),
            ),
        ]

        matched, his_unmatched, ins_unmatched = engine._match_records(
            his_records, insurance_records
        )

        assert len(matched) == 1
        assert len(his_unmatched) == 0
        assert len(ins_unmatched) == 0

    def test_match_records_partial_matched(self, engine, sample_his_records, sample_insurance_records):
        """测试部分匹配的情况"""
        matched, his_unmatched, ins_unmatched = engine._match_records(
            sample_his_records, sample_insurance_records
        )

        # A001 匹配
        assert len(matched) == 2
        # P002 B001 HIS有但医保无
        assert len(his_unmatched) == 1
        assert his_unmatched[0].patient_id == "P002"
        # 无医保有HIS无的情况
        assert len(ins_unmatched) == 0

    def test_detect_amount_diff(self, engine, sample_his_records, sample_insurance_records):
        """测试金额差异检测"""
        his_record = sample_his_records[1]  # A002, amount=15.00
        ins_record = sample_insurance_records[1]  # A002, amount=12.00

        diff = engine._detect_amount_diff(his_record, ins_record)
        assert diff == 3.00  # 15.00 - 12.00

    def test_classify_discrepancy_price_diff(self, engine):
        """测试单价差异分类"""
        his_record = HisSettlementRecord(
            patient_id="P001",
            inpatient_no="IN001",
            item_code="A001",
            item_name="检查",
            quantity=1,
            unit_price=15.00,
            amount=15.00,
            settlement_date=date(2024, 1, 15),
        )
        ins_record = InsuranceReturnRecord(
            patient_id="P001",
            inpatient_no="IN001",
            item_code="A001",
            item_name="检查",
            quantity=1,
            unit_price=12.00,  # 单价不同
            amount=12.00,
            audit_result="通过",
            return_date=date(2024, 1, 15),
        )

        disc_type, reason = engine._classify_discrepancy(his_record, ins_record)
        assert disc_type == DiscrepancyType.PRICE_DIFF

    def test_classify_discrepancy_out_of_scope(self, engine):
        """测试超出支付范围分类"""
        his_record = HisSettlementRecord(
            patient_id="P001",
            inpatient_no="IN001",
            item_code="A001",
            item_name="自费项目",
            quantity=1,
            unit_price=100.00,
            amount=100.00,
            settlement_date=date(2024, 1, 15),
        )
        ins_record = InsuranceReturnRecord(
            patient_id="P001",
            inpatient_no="IN001",
            item_code="A001",
            item_name="自费项目",
            quantity=1,
            unit_price=0.00,
            amount=0.00,
            audit_result="全自费",
            return_date=date(2024, 1, 15),
        )

        disc_type, reason = engine._classify_discrepancy(his_record, ins_record)
        assert disc_type == DiscrepancyType.OUT_OF_SCOPE
        assert "超出医保支付范围" in reason

    def test_classify_discrepancy_item_mismatch(self, engine):
        """测试项目对照差异分类"""
        his_record = HisSettlementRecord(
            patient_id="P001",
            inpatient_no="IN001",
            item_code="A001",
            item_name="血常规检查",
            quantity=1,
            unit_price=35.00,
            amount=35.00,
            settlement_date=date(2024, 1, 15),
        )
        ins_record = InsuranceReturnRecord(
            patient_id="P001",
            inpatient_no="IN001",
            item_code="A002",  # 项目代码不同
            item_name="血常规检查",
            quantity=1,
            unit_price=35.00,
            amount=35.00,
            audit_result="通过",
            return_date=date(2024, 1, 15),
        )

        disc_type, reason = engine._classify_discrepancy(his_record, ins_record)
        assert disc_type == DiscrepancyType.ITEM_MISMATCH

    def test_classify_discrepancy_quantity_diff(self, engine):
        """测试数量差异分类"""
        his_record = HisSettlementRecord(
            patient_id="P001",
            inpatient_no="IN001",
            item_code="A001",
            item_name="检查",
            quantity=2,
            unit_price=10.00,
            amount=20.00,
            settlement_date=date(2024, 1, 15),
        )
        ins_record = InsuranceReturnRecord(
            patient_id="P001",
            inpatient_no="IN001",
            item_code="A001",
            item_name="检查",
            quantity=1,  # 数量不同
            unit_price=10.00,
            amount=10.00,
            audit_result="通过",
            return_date=date(2024, 1, 15),
        )

        disc_type, reason = engine._classify_discrepancy(his_record, ins_record)
        assert disc_type == DiscrepancyType.QUANTITY_DIFF

    def test_run_with_matched_records(self, engine, sample_his_records, sample_insurance_records):
        """测试完整归因流程"""
        disc_records, his_unmatched, ins_unmatched = engine.run(
            sample_his_records, sample_insurance_records
        )

        assert len(disc_records) == 2
        assert len(his_unmatched) == 1
        assert len(ins_unmatched) == 0

        # 第一个记录金额一致，应该归类为 PRICE_DIFF（无法精确归类的情况）
        assert disc_records[0].discrepancy_amount == 0.0

        # 第二个记录单价差异
        assert disc_records[1].discrepancy_amount == 3.0  # 15 - 12

    def test_run_batch_with_summary(self, engine, sample_his_records, sample_insurance_records):
        """测试批量处理返回统计"""
        result = engine.run_batch(sample_his_records, sample_insurance_records)

        assert 'discrepancy_records' in result
        assert 'his_unmatched' in result
        assert 'insurance_unmatched' in result
        assert 'summary' in result

        summary = result['summary']
        assert summary['total_discrepancy'] == 2
        assert summary['his_unmatched_count'] == 1
        assert summary['insurance_unmatched_count'] == 0
        assert summary['matched_count'] == 2

    def test_run_batch_by_type_summary(self, engine, sample_his_records, sample_insurance_records):
        """测试按类型统计"""
        result = engine.run_batch(sample_his_records, sample_insurance_records)
        summary = result['summary']

        assert 'by_type' in summary
        assert len(summary['by_type']) > 0

        # 检查是否有按金额排序
        amounts = [t['total_amount'] for t in summary['by_type']]
        assert amounts == sorted(amounts, reverse=True)

    def test_empty_records(self, engine):
        """测试空记录列表"""
        disc_records, his_unmatched, ins_unmatched = engine.run([], [])
        assert len(disc_records) == 0
        assert len(his_unmatched) == 0
        assert len(ins_unmatched) == 0

    def test_no_matched_records(self, engine):
        """测试没有匹配记录的情况"""
        his_records = [
            HisSettlementRecord(
                patient_id="P001",
                inpatient_no="IN001",
                item_code="A001",
                item_name="检查",
                quantity=1,
                unit_price=10.0,
                amount=10.0,
                settlement_date=date(2024, 1, 15),
            ),
        ]
        ins_records = [
            InsuranceReturnRecord(
                patient_id="P002",  # 不同的患者
                inpatient_no="IN002",
                item_code="B001",
                item_name="其他检查",
                quantity=1,
                unit_price=10.0,
                amount=10.0,
                audit_result="通过",
                return_date=date(2024, 1, 15),
            ),
        ]

        disc_records, his_unmatched, ins_unmatched = engine.run(his_records, ins_records)

        assert len(disc_records) == 0
        assert len(his_unmatched) == 1
        assert len(ins_unmatched) == 1

    def test_getter_methods(self, engine, sample_his_records, sample_insurance_records):
        """测试 getter 方法"""
        engine.run(sample_his_records, sample_insurance_records)

        matched = engine.get_matched_pairs()
        assert len(matched) == 2

        his_unmatched = engine.get_his_unmatched()
        assert len(his_unmatched) == 1

        ins_unmatched = engine.get_insurance_unmatched()
        assert len(ins_unmatched) == 0
