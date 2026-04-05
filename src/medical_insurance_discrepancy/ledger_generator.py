"""台账生成器模块

将差异记录输出为 CSV/Excel 格式的台账表，支持按科室/差异类型筛选和汇总统计。
"""

import csv
import logging
from pathlib import Path
from typing import Optional

import pandas as pd

from .models import (
    DiscrepancyRecord,
    DiscrepancyType,
    LedgerSummary,
)

# 获取日志器
logger = logging.getLogger("medical_insurance_discrepancy")


class LedgerGenerator:
    """台账生成器

    核心功能：
    1. 将差异记录转换为 pandas DataFrame
    2. 生成 CSV 台账文件
    3. 生成 Excel 台账文件（带格式）
    4. 生成汇总统计（按科室、按类型）
    5. 按科室或类型筛选

    Attributes:
        output_dir: 输出目录路径
    """

    # 台账列定义
    LEDGER_COLUMNS = [
        "序号",
        "差异ID",
        "患者ID",
        "住院号",
        "科室",
        "差异类型",
        "差异金额",
        "HIS金额",
        "医保金额",
        "原因描述",
    ]

    def __init__(self, output_dir: Optional[str] = None):
        """初始化台账生成器

        Args:
            output_dir: 输出目录路径，默认为 output/
        """
        self.output_dir = Path(output_dir) if output_dir else Path("output")
        self._dataframe: Optional[pd.DataFrame] = None

    def _build_dataframe(
        self,
        records: list[DiscrepancyRecord],
    ) -> pd.DataFrame:
        """将差异记录转为 DataFrame

        Args:
            records: 差异记录列表

        Returns:
            pandas DataFrame
        """
        rows = []
        for idx, record in enumerate(records, start=1):
            his_amount = record.his_record.amount if record.his_record else 0.0
            insurance_amount = (
                record.insurance_record.amount if record.insurance_record else 0.0
            )

            row = {
                "序号": idx,
                "差异ID": record.discrepancy_id,
                "患者ID": record.patient_id,
                "住院号": record.inpatient_no,
                "科室": record.department or "未知",
                "差异类型": record.discrepancy_type.value,
                "差异金额": record.discrepancy_amount,
                "HIS金额": his_amount,
                "医保金额": insurance_amount,
                "原因描述": record.reason_description or "",
            }
            rows.append(row)

        df = pd.DataFrame(rows, columns=self.LEDGER_COLUMNS)
        self._dataframe = df
        return df

    def add_column(
        self,
        df: pd.DataFrame,
        column_name: str,
        values: list,
    ) -> pd.DataFrame:
        """添加台账列

        Args:
            df: 原始 DataFrame
            column_name: 列名
            values: 列值列表

        Returns:
            添加列后的 DataFrame
        """
        if len(values) != len(df):
            raise ValueError("values 长度与 DataFrame 行数不匹配")
        df = df.copy()
        df[column_name] = values
        return df

    def generate_csv(
        self,
        records: list[DiscrepancyRecord],
        output_path: Optional[str] = None,
        encoding: str = "utf-8-sig",
    ) -> str:
        """输出 CSV 台账

        Args:
            records: 差异记录列表
            output_path: 输出文件路径，默认为 output/ledger_YYYYMMDD_HHMMSS.csv
            encoding: 文件编码，默认 utf-8-sig（Excel 可正确显示中文）

        Returns:
            输出文件路径
        """
        df = self._build_dataframe(records)

        if output_path is None:
            from datetime import datetime

            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            output_path = str(self.output_dir / f"ledger_{timestamp}.csv")

        # 确保输出目录存在
        self.output_dir.mkdir(parents=True, exist_ok=True)

        df.to_csv(output_path, index=False, encoding=encoding)
        logger.info(f"CSV台账生成完成: {output_path}, {len(records)} 条记录")
        return output_path

    def generate_excel(
        self,
        records: list[DiscrepancyRecord],
        output_path: Optional[str] = None,
        include_summary: bool = True,
    ) -> str:
        """输出 Excel 台账

        Args:
            records: 差异记录列表
            output_path: 输出文件路径，默认为 output/ledger_YYYYMMDD_HHMMSS.xlsx
            include_summary: 是否包含汇总页

        Returns:
            输出文件路径
        """
        df = self._build_dataframe(records)

        if output_path is None:
            from datetime import datetime

            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            output_path = str(self.output_dir / f"ledger_{timestamp}.xlsx")

        # 确保输出目录存在
        self.output_dir.mkdir(parents=True, exist_ok=True)

        with pd.ExcelWriter(output_path, engine="openpyxl") as writer:
            df.to_excel(writer, sheet_name="差异台账", index=False)

            # 格式化工作表
            self._format_ledger_sheet(writer.sheets["差异台账"], df)

            # 添加汇总页
            if include_summary:
                summary_df = self._generate_summary_dataframe(records)
                summary_df.to_excel(
                    writer, sheet_name="汇总统计", index=False
                )
                self._format_summary_sheet(writer.sheets["汇总统计"], summary_df)

        logger.info(f"Excel台账生成完成: {output_path}, {len(records)} 条记录")
        return output_path

    def _format_ledger_sheet(self, worksheet, df: pd.DataFrame):
        """格式化台账工作表

        Args:
            worksheet: openpyxl worksheet 对象
            df: 台账 DataFrame
        """
        try:
            from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
            from openpyxl.utils import get_column_letter

            # 表头样式
            header_font = Font(bold=True, size=11)
            header_fill = PatternFill(start_color="DCE6F1", end_color="DCE6F1", fill_type="solid")
            header_alignment = Alignment(horizontal="center", vertical="center")

            # 设置表头样式
            for col_idx, col_name in enumerate(df.columns, start=1):
                cell = worksheet.cell(row=1, column=col_idx)
                cell.font = header_font
                cell.fill = header_fill
                cell.alignment = header_alignment

            # 设置差异金额列的颜色标注
            for row_idx in range(2, len(df) + 2):
                amount_cell = worksheet.cell(row=row_idx, column=7)  # 差异金额列
                try:
                    amount = float(amount_cell.value)
                    if amount > 0:
                        amount_cell.font = Font(color="0070C0")  # 正数蓝色
                    elif amount < 0:
                        amount_cell.font = Font(color="FF0000")  # 负数红色
                except (ValueError, TypeError):
                    pass

            # 自动调整列宽
            for col_idx, col_name in enumerate(df.columns, start=1):
                max_length = len(str(col_name))
                for row_idx in range(2, len(df) + 2):
                    cell_value = worksheet.cell(row=row_idx, column=col_idx).value
                    if cell_value:
                        max_length = max(max_length, len(str(cell_value)))
                adjusted_width = min(max_length + 2, 50)
                worksheet.column_dimensions[get_column_letter(col_idx)].width = adjusted_width

        except ImportError:
            # openpyxl 未安装，跳过格式化
            pass

    def _format_summary_sheet(self, worksheet, df: pd.DataFrame):
        """格式化汇总统计工作表

        Args:
            worksheet: openpyxl worksheet 对象
            df: 汇总 DataFrame
        """
        try:
            from openpyxl.styles import Font, PatternFill, Alignment
            from openpyxl.utils import get_column_letter

            # 表头样式
            header_font = Font(bold=True, size=11)
            header_fill = PatternFill(start_color="E2EFDA", end_color="E2EFDA", fill_type="solid")
            header_alignment = Alignment(horizontal="center", vertical="center")

            for col_idx in range(1, len(df.columns) + 1):
                cell = worksheet.cell(row=1, column=col_idx)
                cell.font = header_font
                cell.fill = header_fill
                cell.alignment = header_alignment

            # 自动调整列宽
            for col_idx in range(1, len(df.columns) + 1):
                max_length = len(str(df.columns[col_idx - 1]))
                for row_idx in range(2, len(df) + 2):
                    cell_value = worksheet.cell(row=row_idx, column=col_idx).value
                    if cell_value:
                        max_length = max(max_length, len(str(cell_value)))
                adjusted_width = min(max_length + 2, 30)
                worksheet.column_dimensions[get_column_letter(col_idx)].width = adjusted_width

        except ImportError:
            pass

    def generate_summary(
        self,
        records: list[DiscrepancyRecord],
    ) -> LedgerSummary:
        """生成汇总统计

        Args:
            records: 差异记录列表

        Returns:
            LedgerSummary 对象
        """
        summary = LedgerSummary()

        if not records:
            return summary

        # 计算总差异金额
        summary.total_discrepancy_count = len(records)
        summary.total_discrepancy_amount = sum(r.discrepancy_amount for r in records)

        # 按类型统计
        type_stats: dict[str, dict[str, float]] = {}
        for record in records:
            type_name = record.discrepancy_type.value
            if type_name not in type_stats:
                type_stats[type_name] = {"count": 0, "amount": 0.0}
            type_stats[type_name]["count"] += 1
            type_stats[type_name]["amount"] += abs(record.discrepancy_amount)

        summary.by_type = type_stats

        # 按科室统计
        dept_stats: dict[str, dict[str, float]] = {}
        for record in records:
            dept = record.department or "未知"
            if dept not in dept_stats:
                dept_stats[dept] = {"count": 0, "amount": 0.0}
            dept_stats[dept]["count"] += 1
            dept_stats[dept]["amount"] += abs(record.discrepancy_amount)

        summary.by_department = dept_stats

        return summary

    def _generate_summary_dataframe(
        self,
        records: list[DiscrepancyRecord],
    ) -> pd.DataFrame:
        """生成汇总统计 DataFrame

        Args:
            records: 差异记录列表

        Returns:
            汇总 DataFrame
        """
        summary = self.generate_summary(records)

        rows = []

        # 按类型汇总
        rows.append({"汇总维度": "差异类型", "类别": "", "差异条数": "", "差异金额": ""})
        for type_name, stats in sorted(
            summary.by_type.items(), key=lambda x: x[1]["amount"], reverse=True
        ):
            rows.append(
                {
                    "汇总维度": "",
                    "类别": type_name,
                    "差异条数": stats["count"],
                    "差异金额": f"{stats['amount']:.2f}",
                }
            )

        rows.append({"汇总维度": "", "类别": "", "差异条数": "", "差异金额": ""})

        # 按科室汇总
        rows.append({"汇总维度": "科室", "类别": "", "差异条数": "", "差异金额": ""})
        for dept, stats in sorted(
            summary.by_department.items(), key=lambda x: x[1]["amount"], reverse=True
        ):
            rows.append(
                {
                    "汇总维度": "",
                    "类别": dept,
                    "差异条数": stats["count"],
                    "差异金额": f"{stats['amount']:.2f}",
                }
            )

        rows.append({"汇总维度": "", "类别": "", "差异条数": "", "差异金额": ""})

        # 总计
        rows.append(
            {
                "汇总维度": "总计",
                "类别": "",
                "差异条数": summary.total_discrepancy_count,
                "差异金额": f"{summary.total_discrepancy_amount:.2f}",
            }
        )

        return pd.DataFrame(rows)

    def filter_by_department(
        self,
        records: list[DiscrepancyRecord],
        department: str,
    ) -> list[DiscrepancyRecord]:
        """按科室筛选

        Args:
            records: 差异记录列表
            department: 科室名称

        Returns:
            筛选后的差异记录列表
        """
        return [r for r in records if r.department == department]

    def filter_by_type(
        self,
        records: list[DiscrepancyRecord],
        discrepancy_type: DiscrepancyType,
    ) -> list[DiscrepancyRecord]:
        """按差异类型筛选

        Args:
            records: 差异记录列表
            discrepancy_type: 差异类型

        Returns:
            筛选后的差异记录列表
        """
        return [r for r in records if r.discrepancy_type == discrepancy_type]

    def load_ledger(self, ledger_path: str) -> pd.DataFrame:
        """加载已生成的台账文件

        Args:
            ledger_path: 台账文件路径

        Returns:
            台账 DataFrame
        """
        path = Path(ledger_path)
        if path.suffix == ".csv":
            return pd.read_csv(ledger_path)
        elif path.suffix in (".xlsx", ".xls"):
            return pd.read_excel(ledger_path)
        else:
            raise ValueError(f"不支持的文件格式: {path.suffix}")
