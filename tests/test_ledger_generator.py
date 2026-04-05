"""台账生成器单元测试"""

from datetime import date
from pathlib import Path
import tempfile
import os

import pytest

from medical_insurance_discrepancy.models import (
    HisSettlementRecord,
    InsuranceReturnRecord,
    DiscrepancyRecord,
    DiscrepancyType,
)
from medical_insurance_discrepancy.ledger_generator import LedgerGenerator


@pytest.fixture
def sample_discrepancy_records():
    """创建示例差异记录"""
    his_records = [
        HisSettlementRecord(
            patient_id="P001",
            inpatient_no="IN001",
            item_code="C001",
            item_name="血常规",
            quantity=1.0,
            unit_price=25.0,
            amount=25.0,
            settlement_date=date(2024, 1, 15),
        ),
        HisSettlementRecord(
            patient_id="P002",
            inpatient_no="IN002",
            item_code="C002",
            item_name="肝功能检查",
            quantity=1.0,
            unit_price=80.0,
            amount=80.0,
            settlement_date=date(2024, 1, 16),
        ),
        HisSettlementRecord(
            patient_id="P003",
            inpatient_no="IN003",
            item_code="C003",
            item_name="CT检查",
            quantity=1.0,
            unit_price=300.0,
            amount=300.0,
            settlement_date=date(2024, 1, 17),
        ),
    ]

    insurance_records = [
        InsuranceReturnRecord(
            patient_id="P001",
            inpatient_no="IN001",
            item_code="C001",
            item_name="血常规",
            quantity=1.0,
            unit_price=20.0,
            amount=20.0,
            audit_result="正常",
            return_date=date(2024, 1, 20),
        ),
        InsuranceReturnRecord(
            patient_id="P002",
            inpatient_no="IN002",
            item_code="C002",
            item_name="肝功能检查",
            quantity=1.0,
            unit_price=75.0,
            amount=75.0,
            audit_result="正常",
            return_date=date(2024, 1, 21),
        ),
        InsuranceReturnRecord(
            patient_id="P003",
            inpatient_no="IN003",
            item_code="C003",
            item_name="CT检查",
            quantity=1.0,
            unit_price=0.0,
            amount=0.0,
            audit_result="不在目录",
            return_date=date(2024, 1, 22),
        ),
    ]

    discrepancy_records = [
        DiscrepancyRecord(
            discrepancy_id="DISC_000001",
            patient_id="P001",
            inpatient_no="IN001",
            discrepancy_type=DiscrepancyType.PRICE_DIFF,
            discrepancy_amount=5.0,
            his_record=his_records[0],
            insurance_record=insurance_records[0],
            department="内科",
            reason_description="单价差异：HIS单价25.00元，医保单价20.00元，差异5.00元",
        ),
        DiscrepancyRecord(
            discrepancy_id="DISC_000002",
            patient_id="P002",
            inpatient_no="IN002",
            discrepancy_type=DiscrepancyType.PRICE_DIFF,
            discrepancy_amount=5.0,
            his_record=his_records[1],
            insurance_record=insurance_records[1],
            department="内科",
            reason_description="单价差异：HIS单价80.00元，医保单价75.00元，差异5.00元",
        ),
        DiscrepancyRecord(
            discrepancy_id="DISC_000003",
            patient_id="P003",
            inpatient_no="IN003",
            discrepancy_type=DiscrepancyType.OUT_OF_SCOPE,
            discrepancy_amount=300.0,
            his_record=his_records[2],
            insurance_record=insurance_records[2],
            department="放射科",
            reason_description="项目【CT检查】审核结果为【不在目录】，属于超出医保支付范围",
        ),
    ]

    return discrepancy_records


class TestLedgerGenerator:
    """台账生成器测试类"""

    def test_build_dataframe(self, sample_discrepancy_records):
        """测试 DataFrame 构建"""
        generator = LedgerGenerator()
        df = generator._build_dataframe(sample_discrepancy_records)

        assert len(df) == 3
        assert "序号" in df.columns
        assert "差异ID" in df.columns
        assert "差异金额" in df.columns
        assert df.iloc[0]["差异金额"] == 5.0
        assert df.iloc[1]["差异金额"] == 5.0
        assert df.iloc[2]["差异金额"] == 300.0

    def test_generate_csv(self, sample_discrepancy_records):
        """测试 CSV 输出"""
        with tempfile.TemporaryDirectory() as tmpdir:
            generator = LedgerGenerator(output_dir=tmpdir)
            output_path = generator.generate_csv(
                sample_discrepancy_records, output_path=os.path.join(tmpdir, "test_ledger.csv")
            )

            assert os.path.exists(output_path)
            assert output_path.endswith(".csv")

            # 验证文件内容
            import pandas as pd

            df = pd.read_csv(output_path)
            assert len(df) == 3

    def test_generate_excel(self, sample_discrepancy_records):
        """测试 Excel 输出"""
        with tempfile.TemporaryDirectory() as tmpdir:
            generator = LedgerGenerator(output_dir=tmpdir)
            output_path = generator.generate_excel(
                sample_discrepancy_records,
                output_path=os.path.join(tmpdir, "test_ledger.xlsx"),
                include_summary=True,
            )

            assert os.path.exists(output_path)
            assert output_path.endswith(".xlsx")

    def test_generate_summary(self, sample_discrepancy_records):
        """测试汇总统计"""
        generator = LedgerGenerator()
        summary = generator.generate_summary(sample_discrepancy_records)

        assert summary.total_discrepancy_count == 3
        assert summary.total_discrepancy_amount == 310.0
        assert "单价差异" in summary.by_type
        assert summary.by_type["单价差异"]["count"] == 2
        assert "内科" in summary.by_department
        assert summary.by_department["内科"]["count"] == 2

    def test_filter_by_department(self, sample_discrepancy_records):
        """测试按科室筛选"""
        generator = LedgerGenerator()
        filtered = generator.filter_by_department(
            sample_discrepancy_records, "内科"
        )

        assert len(filtered) == 2
        assert all(r.department == "内科" for r in filtered)

    def test_filter_by_type(self, sample_discrepancy_records):
        """测试按类型筛选"""
        generator = LedgerGenerator()
        filtered = generator.filter_by_type(
            sample_discrepancy_records, DiscrepancyType.PRICE_DIFF
        )

        assert len(filtered) == 2
        assert all(r.discrepancy_type == DiscrepancyType.PRICE_DIFF for r in filtered)

    def test_add_column(self, sample_discrepancy_records):
        """测试添加自定义列"""
        generator = LedgerGenerator()
        df = generator._build_dataframe(sample_discrepancy_records)

        new_df = generator.add_column(df, "测试列", ["A", "B", "C"])
        assert "测试列" in new_df.columns
        assert list(new_df["测试列"]) == ["A", "B", "C"]

    def test_load_ledger_csv(self, sample_discrepancy_records):
        """测试加载 CSV 台账"""
        with tempfile.TemporaryDirectory() as tmpdir:
            generator = LedgerGenerator(output_dir=tmpdir)
            output_path = generator.generate_csv(
                sample_discrepancy_records, output_path=os.path.join(tmpdir, "test.csv")
            )

            loaded_df = generator.load_ledger(output_path)
            assert len(loaded_df) == 3
            assert "差异ID" in loaded_df.columns

    def test_load_ledger_excel(self, sample_discrepancy_records):
        """测试加载 Excel 台账"""
        with tempfile.TemporaryDirectory() as tmpdir:
            generator = LedgerGenerator(output_dir=tmpdir)
            output_path = generator.generate_excel(
                sample_discrepancy_records,
                output_path=os.path.join(tmpdir, "test.xlsx"),
                include_summary=False,
            )

            loaded_df = generator.load_ledger(output_path)
            assert len(loaded_df) == 3
            assert "差异ID" in loaded_df.columns

    def test_empty_records(self):
        """测试空记录列表"""
        generator = LedgerGenerator()
        summary = generator.generate_summary([])

        assert summary.total_discrepancy_count == 0
        assert summary.total_discrepancy_amount == 0.0
        assert summary.by_type == {}
        assert summary.by_department == {}

    def test_csv_default_path(self, sample_discrepancy_records):
        """测试默认 CSV 输出路径"""
        with tempfile.TemporaryDirectory() as tmpdir:
            generator = LedgerGenerator(output_dir=tmpdir)
            output_path = generator.generate_csv(sample_discrepancy_records)

            assert os.path.exists(output_path)
            assert output_path.endswith(".csv")

    def test_excel_default_path(self, sample_discrepancy_records):
        """测试默认 Excel 输出路径"""
        with tempfile.TemporaryDirectory() as tmpdir:
            generator = LedgerGenerator(output_dir=tmpdir)
            output_path = generator.generate_excel(sample_discrepancy_records)

            assert os.path.exists(output_path)
            assert output_path.endswith(".xlsx")
