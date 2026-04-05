"""Excel格式化工具有样式模块

为医保差异台账Excel文件添加专业格式，包括：
- 表头样式（加粗、背景色）
- 差异金额颜色标注
- 按科室分组
- 自动调整列宽
- 汇总页添加
"""

from pathlib import Path
from typing import Optional

import pandas as pd


class ExcelFormatter:
    """Excel格式化器

    专门处理Excel格式化的类，提供以下功能：
    1. 表头样式：加粗、浅蓝背景色、居中对齐
    2. 差异金额颜色：正数蓝色、负数红色
    3. 按科室分组显示
    4. 自动调整列宽
    5. 汇总页添加

    Attributes:
        header_bg_color: 表头背景色，默认为 DCE6F1（浅蓝）
        positive_color: 正数颜色，默认为 0070C0（蓝色）
        negative_color: 负数颜色，默认为 FF0000（红色）
    """

    def __init__(
        self,
        header_bg_color: str = "DCE6F1",
        positive_color: str = "0070C0",
        negative_color: str = "FF0000",
    ):
        """初始化Excel格式化器

        Args:
            header_bg_color: 表头背景色（十六进制）
            positive_color: 正数颜色（十六进制）
            negative_color: 负数颜色（十六进制）
        """
        self.header_bg_color = header_bg_color
        self.positive_color = positive_color
        self.negative_color = negative_color

    def apply_header_style(self, worksheet, df: pd.DataFrame) -> None:
        """应用表头样式

        表头加粗、浅蓝背景色、居中对齐。

        Args:
            worksheet: openpyxl worksheet 对象
            df: 台账 DataFrame
        """
        try:
            from openpyxl.styles import Font, PatternFill, Alignment, Border, Side

            # 表头样式定义
            header_font = Font(bold=True, size=11)
            header_fill = PatternFill(
                start_color=self.header_bg_color,
                end_color=self.header_bg_color,
                fill_type="solid",
            )
            header_alignment = Alignment(horizontal="center", vertical="center")

            # 边框样式
            thin_border = Border(
                left=Side(style="thin"),
                right=Side(style="thin"),
                top=Side(style="thin"),
                bottom=Side(style="thin"),
            )

            # 应用表头样式
            for col_idx, col_name in enumerate(df.columns, start=1):
                cell = worksheet.cell(row=1, column=col_idx)
                cell.font = header_font
                cell.fill = header_fill
                cell.alignment = header_alignment
                cell.border = thin_border

            # 设置行高
            worksheet.row_dimensions[1].height = 25

        except ImportError:
            # openpyxl 未安装，跳过格式化
            raise ImportError("openpyxl 未安装，请运行 pip install openpyxl")

    def highlight_discrepancy_amount(
        self,
        worksheet,
        df: pd.DataFrame,
        amount_column_index: int = 7,
    ) -> None:
        """高亮差异金额列

        正数显示蓝色，负数显示红色。

        Args:
            worksheet: openpyxl worksheet 对象
            df: 台账 DataFrame
            amount_column_index: 差异金额列索引（从1开始），默认为7
        """
        try:
            from openpyxl.styles import Font, Border, Side

            # 边框样式
            thin_border = Border(
                left=Side(style="thin"),
                right=Side(style="thin"),
                top=Side(style="thin"),
                bottom=Side(style="thin"),
            )

            # 遍历数据行（跳过表头行1，数据从行2开始）
            for row_idx in range(2, len(df) + 2):
                amount_cell = worksheet.cell(row=row_idx, column=amount_column_index)
                try:
                    amount = float(amount_cell.value)
                    if amount > 0:
                        amount_cell.font = Font(color=self.positive_color, bold=True)
                    elif amount < 0:
                        amount_cell.font = Font(color=self.negative_color, bold=True)
                    amount_cell.border = thin_border
                except (ValueError, TypeError):
                    pass

        except ImportError:
            raise ImportError("openpyxl 未安装，请运行 pip install openpyxl")

    def group_by_department(
        self,
        worksheet,
        df: pd.DataFrame,
        department_column_index: int = 5,
    ) -> None:
        """按科室分组显示

        在每个科室组之间插入空行进行分隔。

        Args:
            worksheet: openpyxl worksheet 对象
            df: 台账 DataFrame
            department_column_index: 科室列索引（从1开始），默认为5
        """
        try:
            from openpyxl.styles import Font, PatternFill, Alignment

            # 科室分组样式
            group_font = Font(bold=True, size=10, color="FFFFFF")
            group_fill = PatternFill(
                start_color="366092",
                end_color="366092",
                fill_type="solid",
            )
            group_alignment = Alignment(horizontal="left", vertical="center")

            current_department = None
            insert_offset = 0

            for idx, row_idx in enumerate(range(2, len(df) + 2)):
                department = worksheet.cell(
                    row=row_idx + insert_offset, column=department_column_index
                ).value

                if department != current_department:
                    # 遇到新科室，插入分组行
                    if current_department is not None:
                        # 在上一科室组后插入分隔行
                        worksheet.insert_rows(row_idx + insert_offset)
                        insert_offset += 1
                        group_cell = worksheet.cell(
                            row=row_idx + insert_offset - 1,
                            column=department_column_index,
                        )
                        group_cell.value = f"▼ {current_department}"
                        group_cell.font = group_font
                        group_cell.fill = group_fill
                        group_cell.alignment = group_alignment

                    current_department = department

            # 最后一组添加分组标识
            if current_department is not None:
                # 找到最后一行的科室值
                last_row_idx = len(df) + 1 + insert_offset
                last_dept_cell = worksheet.cell(
                    row=last_row_idx, column=department_column_index
                )

        except ImportError:
            raise ImportError("openpyxl 未安装，请运行 pip install openpyxl")

    def auto_adjust_column_width(
        self,
        worksheet,
        df: pd.DataFrame,
        max_width: int = 50,
    ) -> None:
        """自动调整列宽

        根据内容长度自动调整每列宽度。

        Args:
            worksheet: openpyxl worksheet 对象
            df: 台账 DataFrame
            max_width: 列最大宽度，默认为50
        """
        try:
            from openpyxl.utils import get_column_letter

            for col_idx, col_name in enumerate(df.columns, start=1):
                # 计算表头长度
                max_length = len(str(col_name))

                # 遍历数据行找出最大长度
                for row_idx in range(2, len(df) + 2):
                    cell_value = worksheet.cell(row=row_idx, column=col_idx).value
                    if cell_value:
                        # 中文字符宽度按1.5倍计算，英文按1倍
                        cell_length = self._estimate_display_width(str(cell_value))
                        max_length = max(max_length, cell_length)

                # 设置列宽（留出适当边距）
                adjusted_width = min(max_length + 4, max_width)
                worksheet.column_dimensions[get_column_letter(col_idx)].width = adjusted_width

        except ImportError:
            raise ImportError("openpyxl 未安装，请运行 pip install openpyxl")

    def _estimate_display_width(self, text: str) -> int:
        """估算文本显示宽度

        中文字符宽度约为英文的2倍。

        Args:
            text: 输入文本

        Returns:
            估算的显示宽度
        """
        width = 0
        for char in text:
            if ord(char) > 127:  # 中文字符
                width += 2
            else:
                width += 1
        return width

    def add_summary_sheet(
        self,
        writer: pd.ExcelWriter,
        summary_data: dict,
        sheet_name: str = "汇总统计",
    ) -> None:
        """添加汇总页

        在Excel文件中添加汇总统计工作表。

        Args:
            writer: pandas ExcelWriter 对象
            summary_data: 汇总数据字典，包含 by_type 和 by_department
            sheet_name: 工作表名称，默认为"汇总统计"
        """
        try:
            from openpyxl.styles import Font, PatternFill, Alignment, Border, Side

            # 构建汇总数据
            rows = []

            # 标题行
            rows.append({"汇总维度": "差异类型", "类别": "", "差异条数": "", "差异金额": ""})

            # 按类型统计
            by_type = summary_data.get("by_type", {})
            for type_name, stats in sorted(
                by_type.items(), key=lambda x: x[1].get("amount", 0), reverse=True
            ):
                rows.append(
                    {
                        "汇总维度": "",
                        "类别": type_name,
                        "差异条数": stats.get("count", 0),
                        "差异金额": f"{stats.get('amount', 0):.2f}",
                    }
                )

            rows.append({"汇总维度": "", "类别": "", "差异条数": "", "差异金额": ""})

            # 按科室统计
            rows.append({"汇总维度": "科室", "类别": "", "差异条数": "", "差异金额": ""})

            by_department = summary_data.get("by_department", {})
            for dept, stats in sorted(
                by_department.items(), key=lambda x: x[1].get("amount", 0), reverse=True
            ):
                rows.append(
                    {
                        "汇总维度": "",
                        "类别": dept,
                        "差异条数": stats.get("count", 0),
                        "差异金额": f"{stats.get('amount', 0):.2f}",
                    }
                )

            rows.append({"汇总维度": "", "类别": "", "差异条数": "", "差异金额": ""})

            # 总计行
            total_count = summary_data.get("total_count", 0)
            total_amount = summary_data.get("total_amount", 0)
            rows.append(
                {
                    "汇总维度": "总计",
                    "类别": "",
                    "差异条数": total_count,
                    "差异金额": f"{total_amount:.2f}",
                }
            )

            summary_df = pd.DataFrame(rows)

            # 写入汇总页
            summary_df.to_excel(writer, sheet_name=sheet_name, index=False)
            worksheet = writer.sheets[sheet_name]

            # 汇总页样式
            header_font = Font(bold=True, size=11)
            header_fill = PatternFill(
                start_color="E2EFDA",
                end_color="E2EFDA",
                fill_type="solid",
            )
            header_alignment = Alignment(horizontal="center", vertical="center")
            thin_border = Border(
                left=Side(style="thin"),
                right=Side(style="thin"),
                top=Side(style="thin"),
                bottom=Side(style="thin"),
            )

            # 应用表头样式
            for col_idx in range(1, len(summary_df.columns) + 1):
                cell = worksheet.cell(row=1, column=col_idx)
                cell.font = header_font
                cell.fill = header_fill
                cell.alignment = header_alignment
                cell.border = thin_border

            # 高亮总计行
            total_row_idx = len(summary_df) + 1
            for col_idx in range(1, len(summary_df.columns) + 1):
                cell = worksheet.cell(row=total_row_idx, column=col_idx)
                cell.font = Font(bold=True)
                cell.fill = PatternFill(
                    start_color="FFF2CC",
                    end_color="FFF2CC",
                    fill_type="solid",
                )
                cell.border = thin_border

            # 自动调整列宽
            self._adjust_summary_column_width(worksheet, summary_df)

        except ImportError:
            raise ImportError("openpyxl 未安装，请运行 pip install openpyxl")

    def _adjust_summary_column_width(
        self,
        worksheet,
        df: pd.DataFrame,
        max_width: int = 30,
    ) -> None:
        """调整汇总页列宽

        Args:
            worksheet: openpyxl worksheet 对象
            df: 汇总 DataFrame
            max_width: 列最大宽度
        """
        from openpyxl.utils import get_column_letter

        for col_idx in range(1, len(df.columns) + 1):
            max_length = len(str(df.columns[col_idx - 1]))
            for row_idx in range(2, len(df) + 2):
                cell_value = worksheet.cell(row=row_idx, column=col_idx).value
                if cell_value:
                    max_length = max(max_length, self._estimate_display_width(str(cell_value)))
            adjusted_width = min(max_length + 4, max_width)
            worksheet.column_dimensions[get_column_letter(col_idx)].width = adjusted_width

    def format_ledger(
        self,
        df: pd.DataFrame,
        output_path: str,
        include_grouping: bool = False,
        include_summary: bool = True,
        summary_data: Optional[dict] = None,
    ) -> str:
        """完整格式化流程

        将DataFrame格式化为专业的Excel台账。

        Args:
            df: 台账 DataFrame
            output_path: 输出文件路径
            include_grouping: 是否按科室分组，默认为False
            include_summary: 是否包含汇总页，默认为True
            summary_data: 汇总数据（如果include_summary为True）

        Returns:
            输出文件路径
        """
        try:
            from openpyxl import load_workbook
            from openpyxl.styles import Font, PatternFill, Alignment, Border, Side

            # 确保输出目录存在
            Path(output_path).parent.mkdir(parents=True, exist_ok=True)

            # 先用pandas写入Excel
            with pd.ExcelWriter(output_path, engine="openpyxl") as writer:
                df.to_excel(writer, sheet_name="差异台账", index=False)
                worksheet = writer.sheets["差异台账"]

                # 应用表头样式
                self.apply_header_style(worksheet, df)

                # 高亮差异金额
                self.highlight_discrepancy_amount(worksheet, df)

                # 自动调整列宽
                self.auto_adjust_column_width(worksheet, df)

                # 按科室分组（可选）
                if include_grouping:
                    self.group_by_department(worksheet, df)

                # 添加汇总页（可选）
                if include_summary and summary_data:
                    self.add_summary_sheet(writer, summary_data)

            return output_path

        except ImportError:
            raise ImportError("openpyxl 未安装，请运行 pip install openpyxl")

    def format_existing_ledger(
        self,
        ledger_path: str,
        output_path: Optional[str] = None,
        include_summary: bool = True,
        summary_data: Optional[dict] = None,
    ) -> str:
        """格式化已存在的台账文件

        读取现有台账文件并应用格式化。

        Args:
            ledger_path: 现有台账文件路径
            output_path: 输出文件路径，默认为覆盖原文件
            include_summary: 是否包含汇总页
            summary_data: 汇总数据

        Returns:
            输出文件路径
        """
        # 读取现有台账
        path = Path(ledger_path)
        if path.suffix == ".csv":
            df = pd.read_csv(ledger_path)
        elif path.suffix in (".xlsx", ".xls"):
            df = pd.read_excel(ledger_path)
        else:
            raise ValueError(f"不支持的文件格式: {path.suffix}")

        # 确定输出路径
        if output_path is None:
            output_path = str(path)

        # 应用格式化
        return self.format_ledger(
            df=df,
            output_path=output_path,
            include_summary=include_summary,
            summary_data=summary_data,
        )