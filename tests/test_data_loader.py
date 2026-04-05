"""数据加载器集成测试模块

测试 DataLoaderFacade 类的功能。
"""

import json
import tempfile
from pathlib import Path

import pytest

from medical_insurance_discrepancy.data_loader import DataLoaderFacade
from medical_insurance_discrepancy.models import HisSettlementRecord, InsuranceReturnRecord


class TestDataLoaderFacade:
    """DataLoaderFacade 测试类"""

    @pytest.fixture
    def sample_his_csv(self, tmp_path):
        """创建临时HIS CSV测试文件"""
        csv_content = """patient_id,inpatient_no,item_code,item_name,quantity,unit_price,amount,settlement_date,icd10,department
P001,IN001,A001,血常规检查,1,35.00,35.00,2024-01-15,J06.901,内科
P002,IN002,B001,CT头部平扫,1,350.00,350.00,2024-01-16,I10.x00,外科"""
        file_path = tmp_path / "test_his.csv"
        file_path.write_text(csv_content, encoding='utf-8')
        return str(file_path)

    @pytest.fixture
    def sample_insurance_json(self, tmp_path):
        """创建临时医保JSON测试文件"""
        insurance_data = [
            {
                "patient_id": "P001",
                "inpatient_no": "IN001",
                "item_code": "A001",
                "item_name": "血常规检查",
                "quantity": 1,
                "unit_price": 35.00,
                "amount": 35.00,
                "audit_result": "通过",
                "return_date": "2024-01-15",
                "icd10": "J06.901"
            },
            {
                "patient_id": "P002",
                "inpatient_no": "IN002",
                "item_code": "B001",
                "item_name": "CT头部平扫",
                "quantity": 1,
                "unit_price": 350.00,
                "amount": 350.00,
                "audit_result": "通过",
                "return_date": "2024-01-16",
                "icd10": "I10.x00"
            }
        ]
        file_path = tmp_path / "test_insurance.json"
        with open(file_path, 'w', encoding='utf-8') as f:
            json.dump(insurance_data, f, ensure_ascii=False, indent=2)
        return str(file_path)

    def test_initialization(self):
        """测试初始化"""
        facade = DataLoaderFacade()
        assert facade.his_loader is not None
        assert facade.insurance_loader is not None
        assert facade.show_progress is True

    def test_initialization_with_progress_false(self):
        """测试关闭进度显示初始化"""
        facade = DataLoaderFacade(show_progress=False)
        assert facade.show_progress is False

    def test_load_his_data_from_csv(self, sample_his_csv):
        """测试从CSV加载HIS数据"""
        facade = DataLoaderFacade(show_progress=False)
        records = facade.load_his_data(sample_his_csv)

        assert len(records) == 2
        assert all(isinstance(r, HisSettlementRecord) for r in records)
        assert records[0].patient_id == "P001"
        assert records[0].item_code == "A001"

    def test_load_insurance_data_from_json(self, sample_insurance_json):
        """测试从JSON加载医保数据"""
        facade = DataLoaderFacade(show_progress=False)
        records = facade.load_insurance_data(sample_insurance_json)

        assert len(records) == 2
        assert all(isinstance(r, InsuranceReturnRecord) for r in records)
        assert records[0].patient_id == "P001"
        assert records[0].audit_result == "通过"

    def test_load_pair(self, sample_his_csv, sample_insurance_json):
        """测试同时加载两个数据源"""
        facade = DataLoaderFacade(show_progress=False)
        his_records, insurance_records = facade.load_pair(
            sample_his_csv,
            sample_insurance_json
        )

        assert len(his_records) == 2
        assert len(insurance_records) == 2
        assert all(isinstance(r, HisSettlementRecord) for r in his_records)
        assert all(isinstance(r, InsuranceReturnRecord) for r in insurance_records)

    def test_load_his_file_not_found(self):
        """测试HIS文件不存在"""
        facade = DataLoaderFacade(show_progress=False)
        with pytest.raises(FileNotFoundError):
            facade.load_his_data("nonexistent_file.csv")

    def test_load_insurance_file_not_found(self):
        """测试医保文件不存在"""
        facade = DataLoaderFacade(show_progress=False)
        with pytest.raises(FileNotFoundError):
            facade.load_insurance_data("nonexistent_file.json")

    def test_get_his_data_after_load(self, sample_his_csv):
        """测试加载后获取HIS数据"""
        facade = DataLoaderFacade(show_progress=False)
        records = facade.load_his_data(sample_his_csv)

        cached_records = facade.get_his_data()
        assert cached_records is records  # 应该是同一个对象

    def test_get_insurance_data_after_load(self, sample_insurance_json):
        """测试加载后获取医保数据"""
        facade = DataLoaderFacade(show_progress=False)
        records = facade.load_insurance_data(sample_insurance_json)

        cached_records = facade.get_insurance_data()
        assert cached_records is records  # 应该是同一个对象

    def test_get_his_data_before_load(self):
        """测试未加载时获取HIS数据返回None"""
        facade = DataLoaderFacade(show_progress=False)
        assert facade.get_his_data() is None

    def test_get_insurance_data_before_load(self):
        """测试未加载时获取医保数据返回None"""
        facade = DataLoaderFacade(show_progress=False)
        assert facade.get_insurance_data() is None

    def test_get_loading_summary_before_load(self):
        """测试未加载时的摘要信息"""
        facade = DataLoaderFacade(show_progress=False)
        summary = facade.get_loading_summary()

        assert summary['his_loaded'] is False
        assert summary['insurance_loaded'] is False
        assert summary['his_count'] == 0
        assert summary['insurance_count'] == 0

    def test_get_loading_summary_after_load(self, sample_his_csv, sample_insurance_json):
        """测试加载后的摘要信息"""
        facade = DataLoaderFacade(show_progress=False)
        facade.load_pair(sample_his_csv, sample_insurance_json)

        summary = facade.get_loading_summary()

        assert summary['his_loaded'] is True
        assert summary['his_count'] == 2
        assert summary['insurance_loaded'] is True
        assert summary['insurance_count'] == 2

    def test_auto_detect_file_format_from_extension(self, tmp_path):
        """测试根据扩展名自动推断文件格式"""
        # 创建CSV文件
        csv_content = """patient_id,inpatient_no,item_code,item_name,quantity,unit_price,amount,settlement_date,icd10
P001,IN001,A001,测试项目,1,10.00,10.00,2024-01-15,J06.901"""
        csv_file = tmp_path / "test.csv"
        csv_file.write_text(csv_content, encoding='utf-8')

        facade = DataLoaderFacade(show_progress=False)
        records = facade.load_his_data(str(csv_file))

        assert len(records) == 1

    def test_load_insurance_data_from_csv(self, tmp_path):
        """测试从CSV加载医保数据"""
        csv_content = """patient_id,inpatient_no,item_code,item_name,quantity,unit_price,amount,audit_result,return_date
P001,IN001,A001,血常规检查,1,35.00,35.00,通过,2024-01-15"""
        csv_file = tmp_path / "test_insurance.csv"
        csv_file.write_text(csv_content, encoding='utf-8')

        facade = DataLoaderFacade(show_progress=False)
        records = facade.load_insurance_data(str(csv_file))

        assert len(records) == 1
        assert isinstance(records[0], InsuranceReturnRecord)

    def test_load_insurance_data_from_excel(self, tmp_path):
        """测试从Excel加载医保数据"""
        import pandas as pd

        df = pd.DataFrame({
            'patient_id': ['P001'],
            'inpatient_no': ['IN001'],
            'item_code': ['A001'],
            'item_name': ['血常规检查'],
            'quantity': [1],
            'unit_price': [35.00],
            'amount': [35.00],
            'audit_result': ['通过'],
            'return_date': ['2024-01-15']
        })

        excel_file = tmp_path / "test_insurance.xlsx"
        df.to_excel(excel_file, index=False)

        facade = DataLoaderFacade(show_progress=False)
        records = facade.load_insurance_data(str(excel_file))

        assert len(records) == 1
        assert isinstance(records[0], InsuranceReturnRecord)

    def test_load_his_data_from_excel(self, tmp_path):
        """测试从Excel加载HIS数据"""
        import pandas as pd

        df = pd.DataFrame({
            'patient_id': ['P001'],
            'inpatient_no': ['IN001'],
            'item_code': ['A001'],
            'item_name': ['血常规检查'],
            'quantity': [1],
            'unit_price': [35.00],
            'amount': [35.00],
            'settlement_date': ['2024-01-15'],
            'icd10': ['J06.901']
        })

        excel_file = tmp_path / "test_his.xlsx"
        df.to_excel(excel_file, index=False)

        facade = DataLoaderFacade(show_progress=False)
        records = facade.load_his_data(str(excel_file))

        assert len(records) == 1
        assert isinstance(records[0], HisSettlementRecord)
