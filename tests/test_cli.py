"""CLI命令单元测试"""

import os
import tempfile
from pathlib import Path

import pytest
from click.testing import CliRunner

from medical_insurance_discrepancy.cli import main


@pytest.fixture
def cli_runner():
    """创建 CLI Runner"""
    return CliRunner()


@pytest.fixture
def sample_data_dir():
    """获取示例数据目录"""
    project_root = Path(__file__).parent.parent
    data_dir = project_root / "data"
    return str(data_dir)


@pytest.fixture
def temp_output_dir():
    """创建临时输出目录"""
    with tempfile.TemporaryDirectory() as tmpdir:
        yield tmpdir


class TestCliVersion:
    """测试 CLI 版本信息"""

    def test_version_option(self, cli_runner):
        """测试 --version 参数"""
        result = cli_runner.invoke(main, ["--version"])
        assert result.exit_code == 0
        assert "0.1.0" in result.output

    def test_help_option(self, cli_runner):
        """测试 --help 参数"""
        result = cli_runner.invoke(main, ["--help"])
        assert result.exit_code == 0
        assert "医保差异归因台账工具" in result.output


class TestAnalyzeCommand:
    """测试 analyze 命令"""

    def test_analyze_missing_required_params(self, cli_runner, sample_data_dir):
        """测试缺少必填参数时报错"""
        # 缺少 --his 和 --insurance
        result = cli_runner.invoke(main, ["analyze"])
        assert result.exit_code != 0
        assert "Missing option" in result.output or "Error" in result.output

    def test_analyze_missing_his_param(self, cli_runner, sample_data_dir):
        """测试缺少 HIS 数据文件时报错"""
        result = cli_runner.invoke(
            main,
            [
                "analyze",
                "--insurance",
                os.path.join(sample_data_dir, "sample_insurance.json"),
            ],
        )
        assert result.exit_code != 0
        assert "Missing option" in result.output

    def test_analyze_missing_insurance_param(self, cli_runner, sample_data_dir):
        """测试缺少医保数据文件时报错"""
        result = cli_runner.invoke(
            main,
            [
                "analyze",
                "--his",
                os.path.join(sample_data_dir, "sample_his.csv"),
            ],
        )
        assert result.exit_code != 0
        assert "Missing option" in result.output

    def test_analyze_with_valid_files(
        self, cli_runner, sample_data_dir, temp_output_dir
    ):
        """测试使用有效数据文件执行分析"""
        output_path = os.path.join(temp_output_dir, "test_ledger.csv")
        result = cli_runner.invoke(
            main,
            [
                "analyze",
                "--his",
                os.path.join(sample_data_dir, "sample_his.csv"),
                "--insurance",
                os.path.join(sample_data_dir, "sample_insurance.json"),
                "--output",
                output_path,
            ],
        )
        assert result.exit_code == 0
        assert "分析完成" in result.output or "完成" in result.output

    def test_analyze_with_department_filter(
        self, cli_runner, sample_data_dir, temp_output_dir
    ):
        """测试按科室筛选"""
        output_path = os.path.join(temp_output_dir, "test_ledger_dept.csv")
        result = cli_runner.invoke(
            main,
            [
                "analyze",
                "--his",
                os.path.join(sample_data_dir, "sample_his.csv"),
                "--insurance",
                os.path.join(sample_data_dir, "sample_insurance.json"),
                "--output",
                output_path,
                "--department",
                "内科",
            ],
        )
        assert result.exit_code == 0

    def test_analyze_with_type_filter(
        self, cli_runner, sample_data_dir, temp_output_dir
    ):
        """测试按差异类型筛选"""
        output_path = os.path.join(temp_output_dir, "test_ledger_type.csv")
        result = cli_runner.invoke(
            main,
            [
                "analyze",
                "--his",
                os.path.join(sample_data_dir, "sample_his.csv"),
                "--insurance",
                os.path.join(sample_data_dir, "sample_insurance.json"),
                "--output",
                output_path,
                "--type",
                "PRICE_DIFF",
            ],
        )
        assert result.exit_code == 0

    def test_analyze_with_excel_format(
        self, cli_runner, sample_data_dir, temp_output_dir
    ):
        """测试 Excel 格式输出"""
        output_path = os.path.join(temp_output_dir, "test_ledger.xlsx")
        result = cli_runner.invoke(
            main,
            [
                "analyze",
                "--his",
                os.path.join(sample_data_dir, "sample_his.csv"),
                "--insurance",
                os.path.join(sample_data_dir, "sample_insurance.json"),
                "--output",
                output_path,
                "--format",
                "excel",
            ],
        )
        assert result.exit_code == 0
        assert output_path.endswith(".xlsx") or "xlsx" in result.output

    def test_analyze_nonexistent_his_file(self, cli_runner, sample_data_dir):
        """测试 HIS 文件不存在时报错"""
        result = cli_runner.invoke(
            main,
            [
                "analyze",
                "--his",
                "/nonexistent/file.csv",
                "--insurance",
                os.path.join(sample_data_dir, "sample_insurance.json"),
            ],
        )
        assert result.exit_code != 0


class TestSummaryCommand:
    """测试 summary 命令"""

    def test_summary_missing_input_param(self, cli_runner):
        """测试缺少 --input 参数时报错"""
        result = cli_runner.invoke(main, ["summary"])
        assert result.exit_code != 0
        assert "Missing option" in result.output

    def test_summary_with_nonexistent_file(self, cli_runner):
        """测试台账文件不存在时报错"""
        result = cli_runner.invoke(
            main,
            [
                "summary",
                "--input",
                "/nonexistent/ledger.csv",
            ],
        )
        assert result.exit_code != 0

    def test_summary_with_csv_ledger(
        self, cli_runner, sample_data_dir, temp_output_dir
    ):
        """测试加载 CSV 台账文件"""
        # 首先生成台账
        ledger_path = os.path.join(temp_output_dir, "summary_test.csv")
        cli_runner.invoke(
            main,
            [
                "analyze",
                "--his",
                os.path.join(sample_data_dir, "sample_his.csv"),
                "--insurance",
                os.path.join(sample_data_dir, "sample_insurance.json"),
                "--output",
                ledger_path,
            ],
        )

        # 执行 summary 命令
        result = cli_runner.invoke(
            main,
            [
                "summary",
                "--input",
                ledger_path,
            ],
        )
        assert result.exit_code == 0
        assert "汇总统计" in result.output or "总计" in result.output

    def test_summary_by_department(self, cli_runner, sample_data_dir, temp_output_dir):
        """测试按科室统计"""
        ledger_path = os.path.join(temp_output_dir, "summary_dept_test.csv")
        cli_runner.invoke(
            main,
            [
                "analyze",
                "--his",
                os.path.join(sample_data_dir, "sample_his.csv"),
                "--insurance",
                os.path.join(sample_data_dir, "sample_insurance.json"),
                "--output",
                ledger_path,
            ],
        )

        result = cli_runner.invoke(
            main,
            [
                "summary",
                "--input",
                ledger_path,
                "--by-department",
            ],
        )
        assert result.exit_code == 0

    def test_summary_by_type(self, cli_runner, sample_data_dir, temp_output_dir):
        """测试按类型统计"""
        ledger_path = os.path.join(temp_output_dir, "summary_type_test.csv")
        cli_runner.invoke(
            main,
            [
                "analyze",
                "--his",
                os.path.join(sample_data_dir, "sample_his.csv"),
                "--insurance",
                os.path.join(sample_data_dir, "sample_insurance.json"),
                "--output",
                ledger_path,
            ],
        )

        result = cli_runner.invoke(
            main,
            [
                "summary",
                "--input",
                ledger_path,
                "--by-type",
            ],
        )
        assert result.exit_code == 0


class TestQueryCommand:
    """测试 query 命令"""

    def test_query_missing_input_param(self, cli_runner):
        """测试缺少 --input 参数时报错"""
        result = cli_runner.invoke(main, ["query"])
        assert result.exit_code != 0
        assert "Missing option" in result.output

    def test_query_with_nonexistent_file(self, cli_runner):
        """测试台账文件不存在时报错"""
        result = cli_runner.invoke(
            main,
            [
                "query",
                "--input",
                "/nonexistent/ledger.csv",
            ],
        )
        assert result.exit_code != 0

    def test_query_with_csv_ledger(
        self, cli_runner, sample_data_dir, temp_output_dir
    ):
        """测试加载 CSV 台账文件"""
        # 首先生成台账
        ledger_path = os.path.join(temp_output_dir, "query_test.csv")
        cli_runner.invoke(
            main,
            [
                "analyze",
                "--his",
                os.path.join(sample_data_dir, "sample_his.csv"),
                "--insurance",
                os.path.join(sample_data_dir, "sample_insurance.json"),
                "--output",
                ledger_path,
            ],
        )

        # 执行 query 命令
        result = cli_runner.invoke(
            main,
            [
                "query",
                "--input",
                ledger_path,
            ],
        )
        assert result.exit_code == 0
        assert "查询结果" in result.output or "台账查询" in result.output

    def test_query_by_department(self, cli_runner, sample_data_dir, temp_output_dir):
        """测试按科室查询"""
        ledger_path = os.path.join(temp_output_dir, "query_dept_test.csv")
        cli_runner.invoke(
            main,
            [
                "analyze",
                "--his",
                os.path.join(sample_data_dir, "sample_his.csv"),
                "--insurance",
                os.path.join(sample_data_dir, "sample_insurance.json"),
                "--output",
                ledger_path,
            ],
        )

        result = cli_runner.invoke(
            main,
            [
                "query",
                "--input",
                ledger_path,
                "--department",
                "内科",
            ],
        )
        assert result.exit_code == 0

    def test_query_by_patient_id(self, cli_runner, sample_data_dir, temp_output_dir):
        """测试按患者ID查询"""
        ledger_path = os.path.join(temp_output_dir, "query_patient_test.csv")
        cli_runner.invoke(
            main,
            [
                "analyze",
                "--his",
                os.path.join(sample_data_dir, "sample_his.csv"),
                "--insurance",
                os.path.join(sample_data_dir, "sample_insurance.json"),
                "--output",
                ledger_path,
            ],
        )

        result = cli_runner.invoke(
            main,
            [
                "query",
                "--input",
                ledger_path,
                "--patient-id",
                "P001",
            ],
        )
        assert result.exit_code == 0

    def test_query_by_amount_range(
        self, cli_runner, sample_data_dir, temp_output_dir
    ):
        """测试按金额范围查询"""
        ledger_path = os.path.join(temp_output_dir, "query_amount_test.csv")
        cli_runner.invoke(
            main,
            [
                "analyze",
                "--his",
                os.path.join(sample_data_dir, "sample_his.csv"),
                "--insurance",
                os.path.join(sample_data_dir, "sample_insurance.json"),
                "--output",
                ledger_path,
            ],
        )

        result = cli_runner.invoke(
            main,
            [
                "query",
                "--input",
                ledger_path,
                "--min-amount",
                "0",
                "--max-amount",
                "100",
            ],
        )
        assert result.exit_code == 0

    def test_query_no_results(
        self, cli_runner, sample_data_dir, temp_output_dir
    ):
        """测试查询无结果"""
        ledger_path = os.path.join(temp_output_dir, "query_empty_test.csv")
        cli_runner.invoke(
            main,
            [
                "analyze",
                "--his",
                os.path.join(sample_data_dir, "sample_his.csv"),
                "--insurance",
                os.path.join(sample_data_dir, "sample_insurance.json"),
                "--output",
                ledger_path,
            ],
        )

        result = cli_runner.invoke(
            main,
            [
                "query",
                "--input",
                ledger_path,
                "--patient-id",
                "NONEXISTENT",
            ],
        )
        assert result.exit_code == 0
        assert "未找到" in result.output or "0" in result.output


class TestCliIntegration:
    """CLI 集成测试"""

    def test_full_workflow(
        self, cli_runner, sample_data_dir, temp_output_dir
    ):
        """测试完整工作流：分析 -> 汇总 -> 查询"""
        # 1. 执行分析
        ledger_path = os.path.join(temp_output_dir, "workflow_test.csv")
        result = cli_runner.invoke(
            main,
            [
                "analyze",
                "--his",
                os.path.join(sample_data_dir, "sample_his.csv"),
                "--insurance",
                os.path.join(sample_data_dir, "sample_insurance.json"),
                "--output",
                ledger_path,
            ],
        )
        assert result.exit_code == 0

        # 2. 执行汇总
        result = cli_runner.invoke(
            main,
            [
                "summary",
                "--input",
                ledger_path,
            ],
        )
        assert result.exit_code == 0

        # 3. 执行查询
        result = cli_runner.invoke(
            main,
            [
                "query",
                "--input",
                ledger_path,
            ],
        )
        assert result.exit_code == 0

    def test_cli_entry_point(self, cli_runner, sample_data_dir):
        """测试 CLI 入口点"""
        # 测试 main.py --help
        result = cli_runner.invoke(main, ["--help"])
        assert result.exit_code == 0
        assert "analyze" in result.output
        assert "summary" in result.output
        assert "query" in result.output