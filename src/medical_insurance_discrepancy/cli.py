# CLI 模块
# 医保差异归因台账工具 - 命令行接口

import logging
import os
from pathlib import Path

import click

from .data_loader import DataLoaderFacade
from .attribution_engine import AttributionEngine
from .ledger_generator import LedgerGenerator
from .logger import setup_logger
from .models import DiscrepancyType

__version__ = "0.1.0"

# 初始化日志系统
_log_level = os.environ.get("LOG_LEVEL", "INFO")
setup_logger(log_level=_log_level)
_logger = logging.getLogger("medical_insurance_discrepancy")


@click.group()
@click.version_option(version=__version__, prog_name="medical-insurance-discrepancy")
def main():
    """医保差异归因台账工具

    对接HIS结算明细和医保平台回盘数据，用确定性规则引擎做差异金额归因，
    直接输出「差异台账表」（金额、分类、原因、科室），支持CLI查询和Excel导出。
    """
    pass


@main.command()
@click.option(
    "--his",
    "-h",
    required=True,
    type=click.Path(exists=True),
    help="HIS结算数据文件路径（支持 CSV/Excel/JSON）",
)
@click.option(
    "--insurance",
    "-i",
    required=True,
    type=click.Path(exists=True),
    help="医保回盘数据文件路径（支持 CSV/Excel/JSON）",
)
@click.option(
    "--output",
    "-o",
    default="output/ledger.csv",
    type=click.Path(),
    help="输出台账文件路径（默认为 output/ledger.csv）",
)
@click.option(
    "--format",
    "-f",
    "output_format",
    type=click.Choice(["csv", "excel"], case_sensitive=False),
    default="csv",
    help="输出格式：csv 或 excel（默认为 csv）",
)
@click.option(
    "--department",
    "-d",
    type=str,
    default=None,
    help="按科室筛选（可选）",
)
@click.option(
    "--type",
    "-t",
    "discrepancy_type",
    type=click.Choice(
        ["ITEM_MISMATCH", "QUANTITY_DIFF", "PRICE_DIFF", "OUT_OF_SCOPE", "DUPLICATE", "POLICY_CHANGE"],
        case_sensitive=False,
    ),
    default=None,
    help="按差异类型筛选（可选）",
)
@click.option(
    "--error-report",
    "-e",
    type=str,
    default=None,
    help="错误报告输出路径（可选，如 output/error_report.csv）",
)
def analyze(
    his: str,
    insurance: str,
    output: str,
    output_format: str,
    department: str | None,
    discrepancy_type: str | None,
    error_report: str | None,
):
    """执行差异归因分析

    对接HIS结算明细和医保平台回盘数据，执行归因分析并输出台账文件。
    """
    # 确保输出目录存在
    output_path = Path(output)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    print("=" * 60)
    print("医保差异归因台账工具 - 分析任务")
    print("=" * 60)
    print(f"HIS数据: {his}")
    print(f"医保数据: {insurance}")
    print(f"输出格式: {output_format.upper()}")
    if department:
        print(f"科室筛选: {department}")
    if discrepancy_type:
        print(f"类型筛选: {discrepancy_type}")
    print("-" * 60)

    _logger.info(f"分析任务开始: HIS={his}, 医保={insurance}, 格式={output_format}")

    # 步骤1: 加载数据
    print("\n[1/4] 加载数据...")
    loader = DataLoaderFacade(show_progress=True)
    try:
        his_records, insurance_records = loader.load_pair(his, insurance)
    except Exception as e:
        print(f"\n错误: 数据加载失败 - {e}")
        raise click.Abort()

    if not his_records:
        print("\n错误: HIS数据为空")
        raise click.Abort()
    if not insurance_records:
        print("\n错误: 医保数据为空")
        raise click.Abort()

    # 步骤2: 执行归因分析
    print("\n[2/4] 执行归因分析...")
    engine = AttributionEngine()
    result = engine.run_batch(his_records, insurance_records, show_progress=True)

    discrepancy_records = result["discrepancy_records"]
    print(f"\n  归因完成: 发现 {len(discrepancy_records)} 条差异记录")

    # 步骤3: 筛选（如需要）
    print("\n[3/4] 筛选数据...")
    filtered_records = discrepancy_records

    if department:
        filtered_records = [r for r in filtered_records if r.department == department]
        print(f"  科室筛选后: {len(filtered_records)} 条记录")

    if discrepancy_type:
        try:
            disc_type = DiscrepancyType[discrepancy_type.upper()]
            filtered_records = [r for r in filtered_records if r.discrepancy_type == disc_type]
            print(f"  类型筛选后: {len(filtered_records)} 条记录")
        except KeyError:
            print(f"  警告: 未知的差异类型 {discrepancy_type}")

    # 步骤4: 生成台账
    print("\n[4/4] 生成台账...")
    generator = LedgerGenerator(output_dir=str(output_path.parent))

    if output_format.lower() == "excel":
        actual_output = generator.generate_excel(
            filtered_records,
            output_path=output if output.endswith(".xlsx") else output.replace(".csv", ".xlsx"),
            include_summary=True,
        )
    else:
        actual_output = generator.generate_csv(
            filtered_records,
            output_path=output,
        )

    # 步骤5: 生成错误报告（如需要）
    if error_report:
        print("\n[5/5] 生成错误报告...")
        # 获取匹配失败错误
        match_failure_errors = engine.get_match_failure_errors()
        # 生成错误报告
        error_output = loader.generate_error_report(
            output_path=error_report,
            include_system_errors=True,
            system_errors=match_failure_errors,
        )
        print(f"  错误报告已生成: {error_output}")
        print(f"  加载错误: {len(loader.get_loading_errors())} 条")
        print(f"  匹配失败: {len(match_failure_errors)} 条")

    print(f"\n{'=' * 60}")
    print("分析完成!")
    print(f"输出文件: {actual_output}")
    print(f"差异记录: {len(filtered_records)} 条")
    if filtered_records:
        total_amount = sum(r.discrepancy_amount for r in filtered_records)
        print(f"差异总金额: {total_amount:.2f} 元")
    print("=" * 60)

    _logger.info(f"分析任务完成: 输出={actual_output}, 差异记录={len(filtered_records)} 条")


@main.command()
@click.option(
    "--input",
    "-i",
    required=True,
    type=click.Path(exists=True),
    help="台账文件路径（支持 CSV/Excel）",
)
@click.option(
    "--by-department",
    "-d",
    is_flag=True,
    default=False,
    help="按科室统计",
)
@click.option(
    "--by-type",
    "-t",
    is_flag=True,
    default=False,
    help="按类型统计",
)
def summary(
    input: str,
    by_department: bool,
    by_type: bool,
):
    """显示台账汇总统计

    加载已生成的台账文件，输出汇总统计信息。
    """
    import pandas as pd
    from tabulate import tabulate

    print("=" * 60)
    print("医保差异归因台账工具 - 汇总统计")
    print("=" * 60)
    print(f"台账文件: {input}")
    print("-" * 60)

    # 加载台账
    path = Path(input)
    try:
        if path.suffix == ".csv":
            df = pd.read_csv(input)
        elif path.suffix in (".xlsx", ".xls"):
            df = pd.read_excel(input)
        else:
            print(f"\n错误: 不支持的文件格式: {path.suffix}")
            raise click.Abort()
    except Exception as e:
        print(f"\n错误: 台账加载失败 - {e}")
        raise click.Abort()

    if df.empty:
        print("\n错误: 台账文件为空")
        raise click.Abort()

    print(f"\n总计: {len(df)} 条差异记录")

    # 计算总金额
    if "差异金额" in df.columns:
        total_amount = df["差异金额"].sum()
        print(f"差异总金额: {total_amount:.2f} 元")

    # 按类型统计
    if by_type or (not by_department and not by_type):
        print("\n" + "-" * 60)
        print("按差异类型统计:")
        print("-" * 60)

        if "差异类型" in df.columns and "差异金额" in df.columns:
            type_stats = df.groupby("差异类型").agg(
                条数=("差异类型", "count"),
                金额=("差异金额", lambda x: abs(x).sum())
            ).reset_index()
            type_stats = type_stats.sort_values("金额", ascending=False)

            # 格式化输出
            table_data = []
            for _, row in type_stats.iterrows():
                table_data.append([row["差异类型"], row["条数"], f"{row['金额']:.2f} 元"])

            print(tabulate(table_data, headers=["差异类型", "条数", "金额"], tablefmt="grid"))
        else:
            print("  无法进行类型统计：缺少必要列")

    # 按科室统计
    if by_department or (not by_department and not by_type):
        print("\n" + "-" * 60)
        print("按科室统计:")
        print("-" * 60)

        if "科室" in df.columns and "差异金额" in df.columns:
            dept_stats = df.groupby("科室").agg(
                条数=("科室", "count"),
                金额=("差异金额", lambda x: abs(x).sum())
            ).reset_index()
            dept_stats = dept_stats.sort_values("金额", ascending=False)

            # 格式化输出
            table_data = []
            for _, row in dept_stats.iterrows():
                table_data.append([row["科室"], row["条数"], f"{row['金额']:.2f} 元"])

            print(tabulate(table_data, headers=["科室", "条数", "金额"], tablefmt="grid"))
        else:
            print("  无法进行科室统计：缺少必要列")

    print("\n" + "=" * 60)


@main.command()
@click.option(
    "--input",
    "-i",
    required=True,
    type=click.Path(exists=True),
    help="台账文件路径（支持 CSV/Excel）",
)
@click.option(
    "--patient-id",
    "-p",
    type=str,
    default=None,
    help="按患者ID查询",
)
@click.option(
    "--department",
    "-d",
    type=str,
    default=None,
    help="按科室查询",
)
@click.option(
    "--type",
    "-t",
    "discrepancy_type",
    type=str,
    default=None,
    help="按差异类型查询",
)
@click.option(
    "--min-amount",
    "-m",
    type=float,
    default=None,
    help="按最小差异金额筛选",
)
@click.option(
    "--max-amount",
    "-M",
    type=float,
    default=None,
    help="按最大差异金额筛选",
)
def query(
    input: str,
    patient_id: str | None,
    department: str | None,
    discrepancy_type: str | None,
    min_amount: float | None,
    max_amount: float | None,
):
    """查询台账中的特定记录

    加载已生成的台账文件，按多种条件查询差异记录。
    """
    import pandas as pd
    from tabulate import tabulate

    print("=" * 60)
    print("医保差异归因台账工具 - 台账查询")
    print("=" * 60)
    print(f"台账文件: {input}")
    print("-" * 60)

    # 加载台账
    path = Path(input)
    try:
        if path.suffix == ".csv":
            df = pd.read_csv(input)
        elif path.suffix in (".xlsx", ".xls"):
            df = pd.read_excel(input)
        else:
            print(f"\n错误: 不支持的文件格式: {path.suffix}")
            raise click.Abort()
    except Exception as e:
        print(f"\n错误: 台账加载失败 - {e}")
        raise click.Abort()

    if df.empty:
        print("\n错误: 台账文件为空")
        raise click.Abort()

    original_count = len(df)

    # 筛选条件
    if patient_id:
        if "患者ID" in df.columns:
            df = df[df["患者ID"].astype(str).str.contains(str(patient_id), na=False)]
            print(f"  患者ID筛选: {patient_id}")
        else:
            print(f"  警告: 台账中无患者ID列")

    if department:
        if "科室" in df.columns:
            df = df[df["科室"].astype(str).str.contains(str(department), na=False)]
            print(f"  科室筛选: {department}")
        else:
            print(f"  警告: 台账中无科室列")

    if discrepancy_type:
        if "差异类型" in df.columns:
            df = df[df["差异类型"].astype(str).str.upper() == str(discrepancy_type).upper()]
            print(f"  类型筛选: {discrepancy_type}")
        else:
            print(f"  警告: 台账中无差异类型列")

    if min_amount is not None:
        if "差异金额" in df.columns:
            df = df[df["差异金额"].abs() >= abs(min_amount)]
            print(f"  最小金额筛选: {min_amount}")
        else:
            print(f"  警告: 台账中无差异金额列")

    if max_amount is not None:
        if "差异金额" in df.columns:
            df = df[df["差异金额"].abs() <= abs(max_amount)]
            print(f"  最大金额筛选: {max_amount}")
        else:
            print(f"  警告: 台账中无差异金额列")

    print(f"\n查询结果: {len(df)} 条记录 (共 {original_count} 条)")
    print("-" * 60)

    if df.empty:
        print("\n未找到匹配的记录")
    else:
        # 准备输出表格
        display_columns = []
        if "差异ID" in df.columns:
            display_columns.append("差异ID")
        if "患者ID" in df.columns:
            display_columns.append("患者ID")
        if "住院号" in df.columns:
            display_columns.append("住院号")
        if "科室" in df.columns:
            display_columns.append("科室")
        if "差异类型" in df.columns:
            display_columns.append("差异类型")
        if "差异金额" in df.columns:
            display_columns.append("差异金额")
        if "原因描述" in df.columns:
            display_columns.append("原因描述")

        if display_columns:
            # 截断过长的列
            for col in display_columns:
                if df[col].dtype == object:
                    df[col] = df[col].astype(str).str[:30]

            table_data = df[display_columns].values.tolist()
            print(tabulate(table_data, headers=display_columns, tablefmt="grid"))
        else:
            # fallback: 直接打印前几行
            print(df.head(10).to_string())

    print("\n" + "=" * 60)


if __name__ == "__main__":
    main()
