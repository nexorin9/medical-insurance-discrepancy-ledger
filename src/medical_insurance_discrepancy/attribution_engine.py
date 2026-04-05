"""差异归因核心引擎模块

实现 AttributionEngine 类，将 HIS 结算与医保回盘按患者ID+住院号+项目级别进行配对，
检测差异并归因。
"""

import logging
from typing import Optional
from tqdm import tqdm

from .models import (
    HisSettlementRecord,
    InsuranceReturnRecord,
    DiscrepancyRecord,
    DiscrepancyType,
    ErrorRecord,
)
from .config_loader import get_config

# 获取日志器
logger = logging.getLogger("medical_insurance_discrepancy")


class AttributionEngine:
    """差异归因引擎

    核心功能：
    1. 将 HIS 结算与医保回盘按患者ID+住院号+项目代码进行配对
    2. 检测金额差异
    3. 归因差异类型
    4. 处理未匹配记录（HIS有但医保无 / 医保有但HIS无）

    Attributes:
        price_tolerance: 单价差异容忍度（百分比），默认 0.01 (1%)
        quantity_tolerance: 数量差异容忍度（绝对值），默认 0.01
    """

    def __init__(
        self,
        price_tolerance: Optional[float] = None,
        quantity_tolerance: Optional[float] = None,
        use_config: bool = True,
    ):
        """初始化归因引擎

        Args:
            price_tolerance: 单价差异容忍度（百分比）。None时从配置读取
            quantity_tolerance: 数量差异容忍度（绝对值）。None时从配置读取
            use_config: 是否使用配置文件中的阈值，默认True
        """
        self._use_config = use_config

        # 从配置读取默认值（仅当参数为None时）
        if use_config:
            try:
                config = get_config()
                if price_tolerance is None:
                    price_tolerance = config.get_price_tolerance()
                if quantity_tolerance is None:
                    quantity_tolerance = config.get_quantity_tolerance()
            except Exception:
                pass

        # 使用提供的值或默认值
        self.price_tolerance = price_tolerance if price_tolerance is not None else 0.01
        self.quantity_tolerance = quantity_tolerance if quantity_tolerance is not None else 0.01

        self._his_unmatched: list[HisSettlementRecord] = []
        self._insurance_unmatched: list[InsuranceReturnRecord] = []
        self._matched_pairs: list[tuple[HisSettlementRecord, InsuranceReturnRecord]] = []

    def _create_record_key(
        self,
        patient_id: str,
        inpatient_no: str,
        item_code: str,
    ) -> str:
        """生成记录唯一键

        用于匹配 HIS 与医保记录，基于患者ID+住院号+项目代码。

        Args:
            patient_id: 患者ID
            inpatient_no: 住院号
            item_code: 收费项目代码

        Returns:
            唯一键字符串
        """
        return f"{patient_id}_{inpatient_no}_{item_code}"

    def _match_records(
        self,
        his_records: list[HisSettlementRecord],
        insurance_records: list[InsuranceReturnRecord],
    ) -> tuple[
        list[tuple[HisSettlementRecord, InsuranceReturnRecord]],
        list[HisSettlementRecord],
        list[InsuranceReturnRecord],
    ]:
        """按唯一键匹配 HIS 与医保记录

        Args:
            his_records: HIS结算记录列表
            insurance_records: 医保回盘记录列表

        Returns:
            tuple: (匹配列表, HIS未匹配列表, 医保未匹配列表)
        """
        # 构建医保记录的索引
        insurance_index: dict[str, InsuranceReturnRecord] = {}
        for ins_record in insurance_records:
            key = self._create_record_key(
                ins_record.patient_id,
                ins_record.inpatient_no,
                ins_record.item_code,
            )
            # 如果有多个相同键，保留第一个（后续可扩展为处理重复）
            if key not in insurance_index:
                insurance_index[key] = ins_record

        matched_pairs: list[tuple[HisSettlementRecord, InsuranceReturnRecord]] = []
        his_unmatched: list[HisSettlementRecord] = []
        insurance_unmatched_keys: set[str] = set(insurance_index.keys())

        # 遍历HIS记录进行匹配
        for his_record in his_records:
            key = self._create_record_key(
                his_record.patient_id,
                his_record.inpatient_no,
                his_record.item_code,
            )

            if key in insurance_index:
                matched_pairs.append((his_record, insurance_index[key]))
                insurance_unmatched_keys.discard(key)
            else:
                his_unmatched.append(his_record)

        # 医保未匹配的记录
        insurance_unmatched: list[InsuranceReturnRecord] = [
            insurance_index[key] for key in insurance_unmatched_keys
        ]

        return matched_pairs, his_unmatched, insurance_unmatched

    def _detect_amount_diff(
        self,
        his_record: HisSettlementRecord,
        insurance_record: InsuranceReturnRecord,
    ) -> float:
        """检测金额差异

        Args:
            his_record: HIS结算记录
            insurance_record: 医保回盘记录

        Returns:
            差异金额（HIS金额 - 医保金额）
        """
        return his_record.amount - insurance_record.amount

    def _classify_discrepancy(
        self,
        his_record: HisSettlementRecord,
        insurance_record: InsuranceReturnRecord,
    ) -> tuple[DiscrepancyType, str]:
        """对差异进行分类

        按照优先级依次检查各规则，返回第一个匹配的规则类型和原因描述。

        Args:
            his_record: HIS结算记录
            insurance_record: 医保回盘记录

        Returns:
            tuple[DiscrepancyType, str]: 差异类型和原因描述
        """
        # 1. 超出支付范围检查
        audit_result = insurance_record.audit_result.lower()
        out_of_scope_keywords = [
            '不在目录', '超出范围', '不符合', '违规', '自付',
            '全自费', '不予支付', '项目不存在', '目录外',
            'out_of_scope', 'not_in_list',
        ]
        for keyword in out_of_scope_keywords:
            if keyword in audit_result:
                return DiscrepancyType.OUT_OF_SCOPE, (
                    f"项目【{his_record.item_name}】(代码:{his_record.item_code}) "
                    f"审核结果为【{insurance_record.audit_result}】，属于超出医保支付范围"
                )

        # 2. 项目对照差异检查
        if his_record.item_code != insurance_record.item_code:
            return DiscrepancyType.ITEM_MISMATCH, (
                f"项目对照不一致：HIS项目【{his_record.item_name}】(代码:{his_record.item_code})，"
                f"医保返回【{insurance_record.item_name}】(代码:{insurance_record.item_code})"
            )

        # 项目名称差异
        his_name = his_record.item_name.lower().strip()
        ins_name = insurance_record.item_name.lower().strip()
        if his_name and ins_name and his_name != ins_name:
            if his_name not in ins_name and ins_name not in his_name:
                return DiscrepancyType.ITEM_MISMATCH, (
                    f"项目对照不一致：HIS项目【{his_record.item_name}】，"
                    f"医保返回【{insurance_record.item_name}】"
                )

        # 3. 数量差异检查
        quantity_diff = abs(his_record.quantity - insurance_record.quantity)
        if quantity_diff > self.quantity_tolerance:
            return DiscrepancyType.QUANTITY_DIFF, (
                f"数量差异：HIS记录数量{his_record.quantity}，"
                f"医保返回{insurance_record.quantity}，差异{quantity_diff:.2f}"
            )

        # 4. 单价差异检查
        if insurance_record.unit_price > 0:
            price_ratio = abs(
                his_record.unit_price - insurance_record.unit_price
            ) / insurance_record.unit_price
            if price_ratio > self.price_tolerance:
                price_diff = his_record.unit_price - insurance_record.unit_price
                return DiscrepancyType.PRICE_DIFF, (
                    f"单价差异：HIS单价{his_record.unit_price:.4f}元，"
                    f"医保单价{insurance_record.unit_price:.4f}元，差异{price_diff:.4f}元"
                )
        elif his_record.unit_price != 0:
            return DiscrepancyType.PRICE_DIFF, (
                f"单价差异：HIS单价{his_record.unit_price:.4f}元，医保单价为0"
            )

        # 5. 政策调整差异检查（金额比例异常）
        if insurance_record.amount > 0:
            ratio = his_record.amount / insurance_record.amount
            policy_ratios = [0.85, 0.9, 0.95, 1.05, 1.1, 1.15, 1.2, 1.25, 1.3]
            for pr in policy_ratios:
                tolerance = max(0.02, pr * 0.05)
                if abs(ratio - pr) < tolerance:
                    return DiscrepancyType.POLICY_CHANGE, (
                        f"可能因政策调整导致差异：HIS金额{his_record.amount:.2f}元，"
                        f"医保金额{insurance_record.amount:.2f}元，比例{ratio:.2f}"
                    )

        # 默认：金额差异但无法精确归类
        return DiscrepancyType.PRICE_DIFF, (
            f"金额存在差异但无法精确归类：HIS金额{his_record.amount:.2f}元，"
            f"医保金额{insurance_record.amount:.2f}元"
        )

    def _build_discrepancy_record(
        self,
        discrepancy_id: str,
        his_record: HisSettlementRecord,
        insurance_record: InsuranceReturnRecord,
        discrepancy_type: DiscrepancyType,
        reason: str,
    ) -> DiscrepancyRecord:
        """构建差异记录

        Args:
            discrepancy_id: 差异ID
            his_record: HIS结算记录
            insurance_record: 医保回盘记录
            discrepancy_type: 差异类型
            reason: 原因描述

        Returns:
            DiscrepancyRecord对象
        """
        discrepancy_amount = self._detect_amount_diff(his_record, insurance_record)

        # 从HIS记录中提取科室信息（如果存在）
        department = getattr(his_record, 'department', None)

        return DiscrepancyRecord(
            discrepancy_id=discrepancy_id,
            patient_id=his_record.patient_id,
            inpatient_no=his_record.inpatient_no,
            discrepancy_type=discrepancy_type,
            discrepancy_amount=discrepancy_amount,
            his_record=his_record,
            insurance_record=insurance_record,
            department=department,
            reason_description=reason,
        )

    def run(
        self,
        his_records: list[HisSettlementRecord],
        insurance_records: list[InsuranceReturnRecord],
        show_progress: bool = False,
    ) -> tuple[list[DiscrepancyRecord], list[HisSettlementRecord], list[InsuranceReturnRecord]]:
        """执行完整归因流程

        Args:
            his_records: HIS结算记录列表
            insurance_records: 医保回盘记录列表
            show_progress: 是否显示进度条

        Returns:
            tuple: (差异记录列表, HIS未匹配列表, 医保未匹配列表)
        """
        logger.info(f"归因分析开始: HIS {len(his_records)} 条 vs 医保 {len(insurance_records)} 条")

        # 匹配记录
        matched_pairs, his_unmatched, insurance_unmatched = self._match_records(
            his_records, insurance_records
        )

        self._matched_pairs = matched_pairs
        self._his_unmatched = his_unmatched
        self._insurance_unmatched = insurance_unmatched

        logger.info(f"记录匹配完成: 匹配 {len(matched_pairs)} 对, HIS未匹配 {len(his_unmatched)} 条, 医保未匹配 {len(insurance_unmatched)} 条")

        # 归因处理
        discrepancy_records: list[DiscrepancyRecord] = []
        record_count = len(matched_pairs)

        iterator = enumerate(matched_pairs)
        if show_progress:
            iterator = tqdm(iterator, total=record_count, desc="归因分析")

        for idx, (his_record, insurance_record) in iterator:
            discrepancy_id = f"DISC_{idx + 1:06d}"
            discrepancy_type, reason = self._classify_discrepancy(his_record, insurance_record)

            discrepancy_record = self._build_discrepancy_record(
                discrepancy_id,
                his_record,
                insurance_record,
                discrepancy_type,
                reason,
            )
            discrepancy_records.append(discrepancy_record)

        total_amount = sum(r.discrepancy_amount for r in discrepancy_records)
        logger.info(f"归因分析完成: 发现 {len(discrepancy_records)} 条差异, 差异总金额 {total_amount:.2f} 元")

        return discrepancy_records, his_unmatched, insurance_unmatched

    def run_batch(
        self,
        his_records: list[HisSettlementRecord],
        insurance_records: list[InsuranceReturnRecord],
        show_progress: bool = False,
    ) -> dict:
        """批量处理归因

        与 run 方法类似，但返回更详细的结果统计。

        Args:
            his_records: HIS结算记录列表
            insurance_records: 医保回盘记录列表
            show_progress: 是否显示进度条

        Returns:
            dict: 包含以下键的字典
                - discrepancy_records: 差异记录列表
                - his_unmatched: HIS未匹配列表
                - insurance_unmatched: 医保未匹配列表
                - summary: 统计摘要
        """
        discrepancy_records, his_unmatched, insurance_unmatched = self.run(
            his_records, insurance_records, show_progress
        )

        # 统计各类型差异数量
        type_count: dict[DiscrepancyType, int] = {}
        type_amount: dict[DiscrepancyType, float] = {}

        for record in discrepancy_records:
            disc_type = record.discrepancy_type
            type_count[disc_type] = type_count.get(disc_type, 0) + 1
            type_amount[disc_type] = type_amount.get(disc_type, 0.0) + abs(record.discrepancy_amount)

        # 按金额排序的类型统计
        type_summary = sorted(
            [
                {
                    'type': disc_type.value,
                    'count': type_count.get(disc_type, 0),
                    'total_amount': type_amount.get(disc_type, 0.0),
                }
                for disc_type in DiscrepancyType
            ],
            key=lambda x: x['total_amount'],
            reverse=True,
        )

        summary = {
            'total_discrepancy': len(discrepancy_records),
            'total_discrepancy_amount': sum(r.discrepancy_amount for r in discrepancy_records),
            'his_unmatched_count': len(his_unmatched),
            'insurance_unmatched_count': len(insurance_unmatched),
            'matched_count': len(self._matched_pairs),
            'by_type': type_summary,
        }

        return {
            'discrepancy_records': discrepancy_records,
            'his_unmatched': his_unmatched,
            'insurance_unmatched': insurance_unmatched,
            'summary': summary,
        }

    def get_matched_pairs(self) -> list[tuple[HisSettlementRecord, InsuranceReturnRecord]]:
        """获取已匹配的记录对

        Returns:
            匹配记录对列表
        """
        return self._matched_pairs

    def get_his_unmatched(self) -> list[HisSettlementRecord]:
        """获取HIS中未匹配到医保的记录

        Returns:
            HIS未匹配记录列表
        """
        return self._his_unmatched

    def get_insurance_unmatched(self) -> list[InsuranceReturnRecord]:
        """获取医保中未匹配到HIS的记录

        Returns:
            医保未匹配记录列表
        """
        return self._insurance_unmatched

    def get_match_failure_errors(self) -> list[ErrorRecord]:
        """获取匹配失败错误列表

        将未匹配的HIS记录和医保记录转换为错误记录。

        Returns:
            ErrorRecord列表
        """
        errors: list[ErrorRecord] = []
        error_count = len(errors)

        # HIS未匹配记录
        for his_record in self._his_unmatched:
            error_count += 1
            errors.append(ErrorRecord(
                error_id=f"ERR_MATCH_{error_count:06d}",
                error_type="MATCH_FAILURE",
                source="HIS",
                patient_id=his_record.patient_id,
                inpatient_no=his_record.inpatient_no,
                raw_data=f"项目:{his_record.item_name}({his_record.item_code}), 金额:{his_record.amount}",
                error_description=(
                    f"HIS记录在医保数据中未找到匹配项: "
                    f"患者ID={his_record.patient_id}, 住院号={his_record.inpatient_no}, "
                    f"项目={his_record.item_name}({his_record.item_code})"
                ),
            ))

        # 医保未匹配记录
        for ins_record in self._insurance_unmatched:
            error_count += 1
            errors.append(ErrorRecord(
                error_id=f"ERR_MATCH_{error_count:06d}",
                error_type="MATCH_FAILURE",
                source="INSURANCE",
                patient_id=ins_record.patient_id,
                inpatient_no=ins_record.inpatient_no,
                raw_data=f"项目:{ins_record.item_name}({ins_record.item_code}), 金额:{ins_record.amount}",
                error_description=(
                    f"医保记录在HIS数据中未找到匹配项: "
                    f"患者ID={ins_record.patient_id}, 住院号={ins_record.inpatient_no}, "
                    f"项目={ins_record.item_name}({ins_record.item_code})"
                ),
            ))

        return errors