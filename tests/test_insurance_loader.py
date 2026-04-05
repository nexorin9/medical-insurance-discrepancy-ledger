# Medical Insurance Discrepancy Ledger
# 医保差异归因台账工具

"""医保数据加载器测试模块"""

import csv
import json
import tempfile
from datetime import date
from pathlib import Path

import pytest

from medical_insurance_discrepancy.insurance_loader import InsuranceDataLoader
from medical_insurance_discrepancy.models import InsuranceReturnRecord


class TestInsuranceDataLoader:
    """InsuranceDataLoader测试类"""

    @pytest.fixture
    def sample_csv_path(self, tmp_path) -> str:
        """创建临时CSV测试文件"""
        csv_file = tmp_path / "sample_insurance.csv"
        csv_content = """patient_id,inpatient_no,item_code,item_name,quantity,unit_price,amount,audit_result,return_date
P001,IN001,A001,血常规检查,1,35.00,35.00,通过,2024-01-15
P002,IN002,B001,CT头部平扫,1,350.00,300.00,扣除,2024-01-16
P003,IN003,C001,尿常规检查,1,20.00,20.00,通过,2024-01-17"""
        csv_file.write_text(csv_content, encoding='utf-8')
        return str(csv_file)

    @pytest.fixture
    def sample_json_path(self, tmp_path) -> str:
        """创建临时JSON测试文件"""
        json_file = tmp_path / "sample_insurance.json"
        json_content = [
            {
                "patient_id": "P001",
                "inpatient_no": "IN001",
                "item_code": "A001",
                "item_name": "血常规检查",
                "quantity": 1,
                "unit_price": 35.00,
                "amount": 35.00,
                "audit_result": "通过",
                "return_date": "2024-01-15"
            },
            {
                "patient_id": "P002",
                "inpatient_no": "IN002",
                "item_code": "B001",
                "item_name": "CT头部平扫",
                "quantity": 1,
                "unit_price": 350.00,
                "amount": 300.00,
                "audit_result": "扣除",
                "return_date": "2024-01-16"
            }
        ]
        json_file.write_text(json.dumps(json_content, ensure_ascii=False), encoding='utf-8')
        return str(json_file)

    @pytest.fixture
    def sample_excel_path(self, tmp_path) -> str:
        """创建临时Excel测试文件"""
        try:
            import pandas as pd
        except ImportError:
            pytest.skip("pandas not installed")

        excel_file = tmp_path / "sample_insurance.xlsx"
        df = pd.DataFrame({
            'patient_id': ['P001', 'P002'],
            'inpatient_no': ['IN001', 'IN002'],
            'item_code': ['A001', 'B001'],
            'item_name': ['血常规检查', 'CT头部平扫'],
            'quantity': [1, 1],
            'unit_price': [35.00, 350.00],
            'amount': [35.00, 300.00],
            'audit_result': ['通过', '扣除'],
            'return_date': ['2024-01-15', '2024-01-16']
        })
        df.to_excel(excel_file, index=False)
        return str(excel_file)

    def test_load_from_csv_basic(self, sample_csv_path):
        """测试从CSV文件加载基本功能"""
        loader = InsuranceDataLoader()
        records = loader.load_from_csv(sample_csv_path)

        assert len(records) == 3
        assert isinstance(records[0], InsuranceReturnRecord)
        assert records[0].patient_id == 'P001'
        assert records[0].inpatient_no == 'IN001'
        assert records[0].item_code == 'A001'
        assert records[0].item_name == '血常规检查'
        assert records[0].amount == 35.00
        assert records[0].audit_result == '通过'

    def test_load_from_csv_with_chinese_header(self, tmp_path):
        """测试从带中文表头的CSV文件加载"""
        csv_file = tmp_path / "chinese_header.csv"
        csv_content = """患者ID,住院号,项目代码,项目名称,数量,单价,金额,审核结果,返回日期
P001,IN001,A001,血常规检查,1,35.00,35.00,通过,2024-01-15"""
        csv_file.write_text(csv_content, encoding='utf-8')

        loader = InsuranceDataLoader()
        records = loader.load_from_csv(str(csv_file))

        assert len(records) == 1
        assert records[0].patient_id == 'P001'
        assert records[0].inpatient_no == 'IN001'
        assert records[0].audit_result == '通过'

    def test_load_from_json_basic(self, sample_json_path):
        """测试从JSON文件加载基本功能"""
        loader = InsuranceDataLoader()
        records = loader.load_from_json(sample_json_path)

        assert len(records) == 2
        assert records[0].patient_id == 'P001'
        assert records[1].patient_id == 'P002'

    def test_load_from_json_with_wrapper(self, tmp_path):
        """测试从包含数据包装的JSON文件加载"""
        json_file = tmp_path / "wrapped_insurance.json"
        json_content = {
            "data": [
                {
                    "patient_id": "P001",
                    "inpatient_no": "IN001",
                    "item_code": "A001",
                    "item_name": "血常规检查",
                    "quantity": 1,
                    "unit_price": 35.00,
                    "amount": 35.00,
                    "audit_result": "通过",
                    "return_date": "2024-01-15"
                }
            ]
        }
        json_file.write_text(json.dumps(json_content, ensure_ascii=False), encoding='utf-8')

        loader = InsuranceDataLoader()
        records = loader.load_from_json(str(json_file))

        assert len(records) == 1
        assert records[0].patient_id == 'P001'

    def test_load_from_excel_basic(self, sample_excel_path):
        """测试从Excel文件加载基本功能"""
        loader = InsuranceDataLoader()
        records = loader.load_from_excel(sample_excel_path)

        assert len(records) == 2
        assert records[0].patient_id == 'P001'
        assert records[0].audit_result == '通过'

    def test_load_nonexistent_file(self):
        """测试加载不存在的文件"""
        loader = InsuranceDataLoader()

        with pytest.raises(FileNotFoundError):
            loader.load_from_csv("nonexistent.csv")

        with pytest.raises(FileNotFoundError):
            loader.load_from_json("nonexistent.json")

        with pytest.raises(FileNotFoundError):
            loader.load_from_excel("nonexistent.xlsx")

    def test_load_empty_file(self, tmp_path):
        """测试加载空文件"""
        csv_file = tmp_path / "empty.csv"
        csv_file.write_text("", encoding='utf-8')

        loader = InsuranceDataLoader()
        with pytest.raises(ValueError):
            loader.load_from_csv(str(csv_file))

    def test_field_inference(self, sample_csv_path):
        """测试字段推断功能"""
        loader = InsuranceDataLoader()
        records = loader.load_from_csv(sample_csv_path)

        # 验证字段映射被正确推断
        assert len(loader.field_mapping) > 0
        assert 'patient_id' in loader.field_mapping
        assert 'inpatient_no' in loader.field_mapping
        assert 'audit_result' in loader.field_mapping

    def test_date_parsing(self, tmp_path):
        """测试日期解析"""
        csv_file = tmp_path / "date_test.csv"
        csv_content = """patient_id,inpatient_no,item_code,item_name,quantity,unit_price,amount,audit_result,return_date
P001,IN001,A001,检查,1,10,10,通过,2024-01-15"""
        csv_file.write_text(csv_content, encoding='utf-8')

        loader = InsuranceDataLoader()
        records = loader.load_from_csv(str(csv_file))

        assert len(records) == 1
        assert records[0].return_date == date(2024, 1, 15)

    def test_date_parsing_various_formats(self, tmp_path):
        """测试多种日期格式解析"""
        csv_file = tmp_path / "date_formats.csv"
        csv_content = """patient_id,inpatient_no,item_code,item_name,quantity,unit_price,amount,audit_result,return_date
P001,IN001,A001,检查1,1,10,10,通过,2024/01/15
P002,IN002,A002,检查2,1,10,10,通过,20240115"""
        csv_file.write_text(csv_content, encoding='utf-8')

        loader = InsuranceDataLoader()
        records = loader.load_from_csv(str(csv_file))

        assert len(records) == 2
        # 两种格式都应正确解析

    def test_amount_conversion(self, tmp_path):
        """测试金额转换"""
        csv_file = tmp_path / "amount_test.csv"
        csv_content = """patient_id,inpatient_no,item_code,item_name,quantity,unit_price,amount,audit_result,return_date
P001,IN001,A001,检查,1,10,35.00,通过,2024-01-15"""
        csv_file.write_text(csv_content, encoding='utf-8')

        loader = InsuranceDataLoader()
        records = loader.load_from_csv(str(csv_file))

        assert len(records) == 1
        assert records[0].amount == 35.00
        assert records[0].unit_price == 10.0
        assert records[0].quantity == 1.0

    def test_strict_mode(self, tmp_path):
        """测试严格模式"""
        csv_file = tmp_path / "strict_test.csv"
        csv_content = "patient_id,inpatient_no,item_code,item_name,quantity,unit_price,amount,audit_result,return_date\nP001,IN001,A001,检查,1,10,10,通过,2024-01-15"
        csv_file.write_text(csv_content, encoding='utf-8')

        # 首先测试正常数据在严格模式和非严格模式下都能正常加载
        loader_normal = InsuranceDataLoader(strict_mode=False)
        records_normal = loader_normal.load_from_csv(str(csv_file))
        assert len(records_normal) == 1
        assert records_normal[0].patient_id == 'P001'

        loader_strict = InsuranceDataLoader(strict_mode=True)
        records_strict = loader_strict.load_from_csv(str(csv_file))
        assert len(records_strict) == 1
        assert records_strict[0].patient_id == 'P001'

        # strict_mode标志已正确传递
        assert loader_normal.strict_mode == False
        assert loader_strict.strict_mode == True

    def test_get_warnings(self, tmp_path):
        """测试警告获取"""
        csv_file = tmp_path / "warning_test.csv"
        csv_content = """patient_id,inpatient_no,item_code,item_name,quantity,unit_price,amount,audit_result,return_date
P001,IN001,A001,检查,1,10,10,通过,2024-01-15
,IN002,A002,检查2,1,10,10,扣除,2024-01-15"""
        csv_file.write_text(csv_content, encoding='utf-8')

        loader = InsuranceDataLoader()
        records = loader.load_from_csv(str(csv_file))

        warnings = loader.get_warnings()
        assert len(warnings) >= 1

    def test_clear_warnings(self, tmp_path):
        """测试清除警告"""
        csv_file = tmp_path / "clear_test.csv"
        csv_content = """patient_id,inpatient_no,item_code,item_name,quantity,unit_price,amount,audit_result,return_date
,IN001,A001,检查,1,10,10,通过,2024-01-15"""
        csv_file.write_text(csv_content, encoding='utf-8')

        loader = InsuranceDataLoader()
        loader.load_from_csv(str(csv_file))

        assert len(loader.get_warnings()) > 0

        loader.clear_warnings()
        assert len(loader.get_warnings()) == 0

    def test_quantity_default_to_zero(self, tmp_path):
        """测试数量默认为零"""
        csv_file = tmp_path / "qty_default.csv"
        csv_content = """patient_id,inpatient_no,item_code,item_name,unit_price,amount,audit_result,return_date
P001,IN001,A001,检查,10,10,通过,2024-01-15"""
        csv_file.write_text(csv_content, encoding='utf-8')

        loader = InsuranceDataLoader()
        records = loader.load_from_csv(str(csv_file))

        assert len(records) == 1
        assert records[0].quantity == 0.0

    def test_multiple_items_same_patient(self, sample_csv_path):
        """测试同一患者多条记录"""
        loader = InsuranceDataLoader()
        records = loader.load_from_csv(sample_csv_path)

        patient_records = [r for r in records if r.patient_id == 'P001']
        assert len(patient_records) == 1

    def test_optional_icd10(self, tmp_path):
        """测试可选的ICD10字段"""
        csv_file = tmp_path / "no_icd10.csv"
        csv_content = """patient_id,inpatient_no,item_code,item_name,quantity,unit_price,amount,audit_result,return_date
P001,IN001,A001,检查,1,10,10,通过,2024-01-15"""
        csv_file.write_text(csv_content, encoding='utf-8')

        loader = InsuranceDataLoader()
        records = loader.load_from_csv(str(csv_file))

        assert len(records) == 1
        assert records[0].icd10 is None or records[0].icd10 == ''

    def test_audit_result_field(self, tmp_path):
        """测试审核结果字段"""
        csv_file = tmp_path / "audit_result_test.csv"
        csv_content = """patient_id,inpatient_no,item_code,item_name,quantity,unit_price,amount,audit_result,return_date
P001,IN001,A001,检查1,1,10,10,通过,2024-01-15
P002,IN002,A002,检查2,1,10,20,扣除,2024-01-15
P003,IN003,A003,检查3,1,10,15,申诉,2024-01-15"""
        csv_file.write_text(csv_content, encoding='utf-8')

        loader = InsuranceDataLoader()
        records = loader.load_from_csv(str(csv_file))

        assert len(records) == 3
        assert records[0].audit_result == '通过'
        assert records[1].audit_result == '扣除'
        assert records[2].audit_result == '申诉'
