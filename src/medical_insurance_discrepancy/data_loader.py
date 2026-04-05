"""数据加载器集成模块

提供统一的 DataLoaderFacade 类，同时管理 HIS 和医保两个数据源，
支持同时加载两个数据源并返回配对数据。
"""

import logging
from pathlib import Path
from typing import Optional

from tqdm import tqdm

from .his_loader import HisDataLoader
from .insurance_loader import InsuranceDataLoader
from .models import HisSettlementRecord, InsuranceReturnRecord, ErrorRecord

# 获取日志器
logger = logging.getLogger("medical_insurance_discrepancy")


class DataLoaderFacade:
    """数据加载器门面类

    统一管理 HIS 和医保两个数据源的加载，提供单一的入口点。

    Attributes:
        his_loader: HIS数据加载器实例
        insurance_loader: 医保数据加载器实例
        show_progress: 是否显示加载进度
    """

    def __init__(self, show_progress: bool = True):
        """初始化数据加载器门面

        Args:
            show_progress: 是否显示加载进度条，默认True
        """
        self.his_loader = HisDataLoader()
        self.insurance_loader = InsuranceDataLoader()
        self.show_progress = show_progress
        self._his_data: Optional[list[HisSettlementRecord]] = None
        self._insurance_data: Optional[list[InsuranceReturnRecord]] = None
        self._loading_errors: list[ErrorRecord] = []

    def load_his_data(
        self,
        file_path: str,
        file_format: Optional[str] = None
    ) -> list[HisSettlementRecord]:
        """加载HIS结算数据

        根据文件扩展名自动推断文件格式并加载数据。

        Args:
            file_path: HIS数据文件路径（支持 CSV/Excel/JSON）
            file_format: 文件格式（csv/excel/json），如果为None则根据扩展名推断

        Returns:
            HisSettlementRecord列表

        Raises:
            FileNotFoundError: 文件不存在
            ValueError: 文件格式不支持或数据格式错误
        """
        path = Path(file_path)
        if not path.exists():
            raise FileNotFoundError(f"HIS数据文件不存在: {file_path}")

        # 自动推断文件格式
        if file_format is None:
            suffix = path.suffix.lower()
            if suffix in ['.csv']:
                file_format = 'csv'
            elif suffix in ['.xlsx', '.xls']:
                file_format = 'excel'
            elif suffix in ['.json']:
                file_format = 'json'
            else:
                raise ValueError(f"不支持的文件格式: {suffix}")

        # 根据格式加载数据
        try:
            if file_format == 'csv':
                records = self.his_loader.load_from_csv(file_path)
            elif file_format == 'excel':
                records = self.his_loader.load_from_excel(file_path)
            elif file_format == 'json':
                records = self.his_loader.load_from_json(file_path)
            else:
                raise ValueError(f"不支持的文件格式: {file_format}")
        except Exception as e:
            # 记录加载错误
            error_record = ErrorRecord(
                error_id=f"ERR_HIS_{len(self._loading_errors) + 1:06d}",
                error_type="LOADING_ERROR",
                source="HIS",
                raw_data=str(file_path),
                error_description=f"数据加载失败: {str(e)}",
            )
            self._loading_errors.append(error_record)
            logger.error(f"HIS数据加载错误: {e}")
            raise

        # 显示进度
        if self.show_progress:
            print(f"  HIS数据加载完成: {len(records)} 条记录")

        # 记录日志
        warnings = self.his_loader.get_warnings()
        logger.info(f"HIS数据加载完成: {len(records)} 条记录")
        if warnings:
            logger.warning(f"HIS数据加载警告: {len(warnings)} 条")
            for w in warnings[:5]:
                logger.warning(f"  - {w}")
            if len(warnings) > 5:
                logger.warning(f"  ... 还有 {len(warnings) - 5} 条警告")

        self._his_data = records
        return records

    def load_insurance_data(
        self,
        file_path: str,
        file_format: Optional[str] = None
    ) -> list[InsuranceReturnRecord]:
        """加载医保回盘数据

        根据文件扩展名自动推断文件格式并加载数据。

        Args:
            file_path: 医保数据文件路径（支持 CSV/Excel/JSON）
            file_format: 文件格式（csv/excel/json），如果为None则根据扩展名推断

        Returns:
            InsuranceReturnRecord列表

        Raises:
            FileNotFoundError: 文件不存在
            ValueError: 文件格式不支持或数据格式错误
        """
        path = Path(file_path)
        if not path.exists():
            raise FileNotFoundError(f"医保数据文件不存在: {file_path}")

        # 自动推断文件格式
        if file_format is None:
            suffix = path.suffix.lower()
            if suffix in ['.csv']:
                file_format = 'csv'
            elif suffix in ['.xlsx', '.xls']:
                file_format = 'excel'
            elif suffix in ['.json']:
                file_format = 'json'
            else:
                raise ValueError(f"不支持的文件格式: {suffix}")

        # 根据格式加载数据
        try:
            if file_format == 'csv':
                records = self.insurance_loader.load_from_csv(file_path)
            elif file_format == 'excel':
                records = self.insurance_loader.load_from_excel(file_path)
            elif file_format == 'json':
                records = self.insurance_loader.load_from_json(file_path)
            else:
                raise ValueError(f"不支持的文件格式: {file_format}")
        except Exception as e:
            # 记录加载错误
            error_record = ErrorRecord(
                error_id=f"ERR_INS_{len(self._loading_errors) + 1:06d}",
                error_type="LOADING_ERROR",
                source="INSURANCE",
                raw_data=str(file_path),
                error_description=f"数据加载失败: {str(e)}",
            )
            self._loading_errors.append(error_record)
            logger.error(f"医保数据加载错误: {e}")
            raise

        # 显示进度
        if self.show_progress:
            print(f"  医保数据加载完成: {len(records)} 条记录")

        # 记录日志
        warnings = self.insurance_loader.get_warnings()
        logger.info(f"医保数据加载完成: {len(records)} 条记录")
        if warnings:
            logger.warning(f"医保数据加载警告: {len(warnings)} 条")
            for w in warnings[:5]:
                logger.warning(f"  - {w}")
            if len(warnings) > 5:
                logger.warning(f"  ... 还有 {len(warnings) - 5} 条警告")

        self._insurance_data = records
        return records

    def load_pair(
        self,
        his_file_path: str,
        insurance_file_path: str,
        his_file_format: Optional[str] = None,
        insurance_file_format: Optional[str] = None
    ) -> tuple[list[HisSettlementRecord], list[InsuranceReturnRecord]]:
        """同时加载HIS和医保两个数据源

        Args:
            his_file_path: HIS数据文件路径
            insurance_file_path: 医保数据文件路径
            his_file_format: HIS文件格式（可选）
            insurance_file_format: 医保文件格式（可选）

        Returns:
            tuple: (HisSettlementRecord列表, InsuranceReturnRecord列表)

        Raises:
            FileNotFoundError: 文件不存在
            ValueError: 文件格式不支持或数据格式错误
        """
        logger.info("开始加载数据...")
        if self.show_progress:
            print("开始加载数据...")
            print("=" * 50)

        # 先加载医保数据（通常数据量较小，先加载可以提前发现问题）
        try:
            insurance_records = self.load_insurance_data(
                insurance_file_path,
                insurance_file_format
            )
        except Exception as e:
            raise ValueError(f"医保数据加载失败: {e}") from e

        # 再加载HIS数据
        try:
            his_records = self.load_his_data(
                his_file_path,
                his_file_format
            )
        except Exception as e:
            raise ValueError(f"HIS数据加载失败: {e}") from e

        if self.show_progress:
            print("=" * 50)
            print(f"数据加载完成: HIS {len(his_records)} 条, 医保 {len(insurance_records)} 条")

        return his_records, insurance_records

    def get_his_data(self) -> Optional[list[HisSettlementRecord]]:
        """获取已加载的HIS数据

        Returns:
            HisSettlementRecord列表，如果尚未加载则返回None
        """
        return self._his_data

    def get_insurance_data(self) -> Optional[list[InsuranceReturnRecord]]:
        """获取已加载的医保数据

        Returns:
            InsuranceReturnRecord列表，如果尚未加载则返回None
        """
        return self._insurance_data

    def get_loading_summary(self) -> dict:
        """获取数据加载摘要信息

        Returns:
            包含加载状态的字典
        """
        return {
            'his_loaded': self._his_data is not None,
            'his_count': len(self._his_data) if self._his_data else 0,
            'insurance_loaded': self._insurance_data is not None,
            'insurance_count': len(self._insurance_data) if self._insurance_data else 0,
            'his_warnings': len(self.his_loader.get_warnings()) if self._his_data else 0,
            'insurance_warnings': len(self.insurance_loader.get_warnings()) if self._insurance_data else 0,
        }

    def get_loading_errors(self) -> list[ErrorRecord]:
        """获取数据加载错误列表

        Returns:
            ErrorRecord列表
        """
        return self._loading_errors

    def generate_error_report(
        self,
        output_path: str,
        include_system_errors: bool = False,
        system_errors: list[ErrorRecord] = None,
    ) -> str:
        """生成错误报告

        Args:
            output_path: 输出文件路径
            include_system_errors: 是否包含系统级错误（如匹配失败）
            system_errors: 系统错误列表

        Returns:
            输出文件路径
        """
        import pandas as pd
        from datetime import datetime

        all_errors = list(self._loading_errors)

        # 添加系统错误（如匹配失败）
        if include_system_errors and system_errors:
            all_errors.extend(system_errors)

        if not all_errors:
            # 如果没有错误，创建空的错误报告
            df = pd.DataFrame(columns=[
                '错误ID', '错误类型', '数据来源', '患者ID', '住院号', '原始数据', '错误描述', '发生时间'
            ])
        else:
            error_data = []
            for err in all_errors:
                error_data.append({
                    '错误ID': err.error_id,
                    '错误类型': err.error_type,
                    '数据来源': err.source,
                    '患者ID': err.patient_id or '',
                    '住院号': err.inpatient_no or '',
                    '原始数据': err.raw_data or '',
                    '错误描述': err.error_description,
                    '发生时间': err.occurred_at.strftime('%Y-%m-%d %H:%M:%S'),
                })
            df = pd.DataFrame(error_data)

        # 确保输出目录存在
        Path(output_path).parent.mkdir(parents=True, exist_ok=True)

        # 根据文件扩展名决定输出格式
        if output_path.endswith('.xlsx'):
            df.to_excel(output_path, index=False, engine='openpyxl')
        else:
            df.to_csv(output_path, index=False, encoding='utf-8-sig')

        logger.info(f"错误报告已生成: {output_path}, 共 {len(all_errors)} 条错误")
        return output_path
