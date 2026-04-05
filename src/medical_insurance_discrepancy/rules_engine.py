"""差异分类规则引擎模块

定义六种差异分类规则，对应 models.py 中的 DiscrepancyType 枚举：
- ITEM_MISMATCH: 项目对照差异（HIS项目代码/名称与医保返回不一致）
- QUANTITY_DIFF: 数量差异（同一项目数量不一致）
- PRICE_DIFF: 单价差异（同一项目单价不一致）
- OUT_OF_SCOPE: 超出支付范围（项目不在医保目录内）
- DUPLICATE: 重复计费（同一费用在相近时间点重复出现）
- POLICY_CHANGE: 政策调整差异（DRG权重变化等）
"""

from typing import Optional, Tuple, List
from datetime import date, timedelta

from .models import (
    HisSettlementRecord,
    InsuranceReturnRecord,
    DiscrepancyType,
    DiscrepancyRecord,
)
from .config_loader import get_config


class DifferenceClassifier:
    """差异分类器

    根据HIS结算记录和医保回盘记录的对比结果，按照六种规则进行差异分类。

    分类优先级：
    1. 超出支付范围 (OUT_OF_SCOPE)
    2. 项目对照差异 (ITEM_MISMATCH)
    3. 重复计费 (DUPLICATE)
    4. 数量差异 (QUANTITY_DIFF)
    5. 单价差异 (PRICE_DIFF)
    6. 政策调整差异 (POLICY_CHANGE)

    Attributes:
        price_tolerance: 单价差异容忍度（百分比），默认 0.01 (1%)
        quantity_tolerance: 数量差异容忍度（绝对值），默认 0.01
        duplicate_time_window: 重复计费判定时间窗口（天数），默认 1 天
    """

    def __init__(
        self,
        price_tolerance: Optional[float] = None,
        quantity_tolerance: Optional[float] = None,
        duplicate_time_window: Optional[int] = None,
        use_config: bool = True,
    ):
        """初始化差异分类器

        Args:
            price_tolerance: 单价差异容忍度（百分比），如 0.01 表示 1%。None时从配置读取
            quantity_tolerance: 数量差异容忍度（绝对值）。None时从配置读取
            duplicate_time_window: 重复计费判定时间窗口（天数）。None时从配置读取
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
                if duplicate_time_window is None:
                    duplicate_time_window = config.get_duplicate_time_window()
            except Exception:
                pass

        # 使用提供的值或默认值
        self.price_tolerance = price_tolerance if price_tolerance is not None else 0.01
        self.quantity_tolerance = quantity_tolerance if quantity_tolerance is not None else 0.01
        self.duplicate_time_window = duplicate_time_window if duplicate_time_window is not None else 1

        self._duplicate_check_cache: dict = {}

    def _generate_record_key(
        self,
        his_record: HisSettlementRecord,
        insurance_record: InsuranceReturnRecord,
    ) -> str:
        """生成记录唯一键

        用于重复计费检测，基于患者ID+住院号+项目代码+日期。

        Args:
            his_record: HIS结算记录
            insurance_record: 医保回盘记录

        Returns:
            唯一键字符串
        """
        return (
            f"{his_record.patient_id}_"
            f"{his_record.inpatient_no}_"
            f"{his_record.item_code}_"
            f"{his_record.settlement_date}"
        )

    def _classify_item_mismatch_rule(
        self,
        his_record: HisSettlementRecord,
        insurance_record: InsuranceReturnRecord,
    ) -> bool:
        """项目对照差异规则

        判断条件：HIS项目代码或名称与医保返回不一致

        Args:
            his_record: HIS结算记录
            insurance_record: 医保回盘记录

        Returns:
            是否符合该规则
        """
        # 项目代码不一致
        if his_record.item_code != insurance_record.item_code:
            return True

        # 项目名称不一致（模糊匹配，允许部分相似）
        his_name = his_record.item_name.lower().strip()
        ins_name = insurance_record.item_name.lower().strip()

        if his_name and ins_name and his_name != ins_name:
            # 检查是否包含关系（用于处理名称略有差异的情况）
            if his_name not in ins_name and ins_name not in his_name:
                return True

        return False

    def _classify_quantity_diff_rule(
        self,
        his_record: HisSettlementRecord,
        insurance_record: InsuranceReturnRecord,
    ) -> bool:
        """数量差异规则

        判断条件：同一项目数量不一致，且差异超过容忍度

        Args:
            his_record: HIS结算记录
            insurance_record: 医保回盘记录

        Returns:
            是否符合该规则
        """
        diff = abs(his_record.quantity - insurance_record.quantity)
        return diff > self.quantity_tolerance

    def _classify_price_diff_rule(
        self,
        his_record: HisSettlementRecord,
        insurance_record: InsuranceReturnRecord,
    ) -> bool:
        """单价差异规则

        判断条件：同一项目单价不一致，且差异超过容忍度

        Args:
            his_record: HIS结算记录
            insurance_record: 医保回盘记录

        Returns:
            是否符合该规则
        """
        if insurance_record.unit_price == 0:
            return his_record.unit_price != 0

        price_ratio = abs(
            his_record.unit_price - insurance_record.unit_price
        ) / insurance_record.unit_price

        return price_ratio > self.price_tolerance

    def _classify_out_of_scope_rule(
        self,
        his_record: HisSettlementRecord,
        insurance_record: InsuranceReturnRecord,
    ) -> bool:
        """超出支付范围规则

        判断条件：医保返回的审核结果包含"不在目录"、"超出范围"等关键词，
        或HIS金额大于医保金额且无法被其他规则解释

        Args:
            his_record: HIS结算记录
            insurance_record: 医保回盘记录

        Returns:
            是否符合该规则
        """
        audit_result = insurance_record.audit_result.lower()

        # 常见的超出支付范围审核结果关键词
        out_of_scope_keywords = [
            '不在目录',
            '超出范围',
            '不符合',
            '违规',
            '自付',
            '全自费',
            '不予支付',
            '项目不存在',
            '目录外',
            'out_of_scope',
            'not_in_list',
        ]

        for keyword in out_of_scope_keywords:
            if keyword in audit_result:
                return True

        # 如果HIS金额远大于医保金额（超过50%），也可能是超出范围
        if insurance_record.amount > 0:
            ratio = his_record.amount / insurance_record.amount
            if ratio > 1.5:
                return True

        return False

    def _classify_duplicate_rule(
        self,
        his_record: HisSettlementRecord,
        insurance_record: InsuranceReturnRecord,
    ) -> bool:
        """重复计费规则

        判断条件：同一患者、同一住院号、同一项目在相近时间点重复出现

        Args:
            his_record: HIS结算记录
            insurance_record: 医保回盘记录

        Returns:
            是否符合该规则
        """
        key = self._generate_record_key(his_record, insurance_record)

        if key in self._duplicate_check_cache:
            # 之前见过相同记录，可能是重复计费
            return True

        # 记录当前键
        self._duplicate_check_cache[key] = True

        # 检查时间相近的记录（在同一住院号下，相同项目）
        # 这里是简化的实现，实际可能需要更复杂的时间窗口检测
        return False

    def _classify_policy_change_rule(
        self,
        his_record: HisSettlementRecord,
        insurance_record: InsuranceReturnRecord,
    ) -> bool:
        """政策调整差异规则

        判断条件：DRG权重变化、政策调整导致的金额差异，
        通常表现为HIS金额与医保金额有固定比例关系

        Args:
            his_record: HIS结算记录
            insurance_record: 医保回盘记录

        Returns:
            是否符合该规则
        """
        # 政策调整通常体现为HIS金额与医保金额有特定比例关系
        # 例如：DRG付费情况下，总费用与DRG点数的比例变化

        if insurance_record.amount == 0:
            return False

        ratio = his_record.amount / insurance_record.amount

        # 如果比例接近某个常见政策调整系数（如0.9, 1.1, 1.2等），可能是政策调整
        policy_ratios = [0.85, 0.9, 0.95, 1.05, 1.1, 1.15, 1.2, 1.25, 1.3]

        for pr in policy_ratios:
            # 允许一定范围的偏差（例如1.1附近 5%偏差）
            if pr > 0:
                tolerance = max(0.02, pr * 0.05)  # 至少2%或5%的容忍度
                if abs(ratio - pr) < tolerance:
                    return True

        return False

    def classify_discrepancy(
        self,
        his_record: HisSettlementRecord,
        insurance_record: InsuranceReturnRecord,
    ) -> Tuple[DiscrepancyType, str]:
        """对单条记录进行差异分类

        按照优先级依次检查各规则，返回第一个匹配的规则类型和原因描述。

        Args:
            his_record: HIS结算记录
            insurance_record: 医保回盘记录

        Returns:
            Tuple[DiscrepancyType, str]: 差异类型和原因描述
        """
        # 按优先级检查各规则

        # 1. 超出支付范围
        if self._classify_out_of_scope_rule(his_record, insurance_record):
            reason = (
                f"项目【{his_record.item_name}】(代码:{his_record.item_code}) "
                f"审核结果为【{insurance_record.audit_result}】，属于超出医保支付范围"
            )
            return DiscrepancyType.OUT_OF_SCOPE, reason

        # 2. 项目对照差异
        if self._classify_item_mismatch_rule(his_record, insurance_record):
            reason = (
                f"项目对照不一致：HIS项目【{his_record.item_name}】(代码:{his_record.item_code})，"
                f"医保返回【{insurance_record.item_name}】(代码:{insurance_record.item_code})"
            )
            return DiscrepancyType.ITEM_MISMATCH, reason

        # 3. 重复计费
        if self._classify_duplicate_rule(his_record, insurance_record):
            reason = (
                f"可能存在重复计费：患者{his_record.patient_id}在住院{his_record.inpatient_no}期间，"
                f"项目【{his_record.item_name}】(代码:{his_record.item_code})在相近时间点重复出现"
            )
            return DiscrepancyType.DUPLICATE, reason

        # 4. 数量差异
        if self._classify_quantity_diff_rule(his_record, insurance_record):
            diff = his_record.quantity - insurance_record.quantity
            reason = (
                f"数量差异：HIS记录数量{his_record.quantity}，"
                f"医保返回{insurance_record.quantity}，差异{diff:.2f}"
            )
            return DiscrepancyType.QUANTITY_DIFF, reason

        # 5. 单价差异
        if self._classify_price_diff_rule(his_record, insurance_record):
            diff = his_record.unit_price - insurance_record.unit_price
            reason = (
                f"单价差异：HIS单价{his_record.unit_price:.4f}元，"
                f"医保单价{insurance_record.unit_price:.4f}元，差异{diff:.4f}元"
            )
            return DiscrepancyType.PRICE_DIFF, reason

        # 6. 政策调整差异
        if self._classify_policy_change_rule(his_record, insurance_record):
            ratio = his_record.amount / insurance_record.amount if insurance_record.amount > 0 else 0
            reason = (
                f"可能因政策调整导致差异：HIS金额{his_record.amount:.2f}元，"
                f"医保金额{insurance_record.amount:.2f}元，比例{ratio:.2f}"
            )
            return DiscrepancyType.POLICY_CHANGE, reason

        # 默认：金额完全一致（不应该到达这里，如果到达说明没有差异）
        return DiscrepancyType.PRICE_DIFF, "金额存在差异但无法归类"

    def classify_batch(
        self,
        records: List[Tuple[HisSettlementRecord, InsuranceReturnRecord]],
    ) -> List[DiscrepancyRecord]:
        """批量分类差异记录

        Args:
            records: (HIS记录, 医保记录) 元组列表

        Returns:
            DiscrepancyRecord列表
        """
        # 清除重复检测缓存
        self._duplicate_check_cache.clear()

        results = []
        for idx, (his_record, insurance_record) in enumerate(records):
            disc_type, reason = self.classify_discrepancy(his_record, insurance_record)

            discrepancy_amount = his_record.amount - insurance_record.amount

            discrepancy_record = DiscrepancyRecord(
                discrepancy_id=f"DISC_{idx + 1:06d}",
                patient_id=his_record.patient_id,
                inpatient_no=his_record.inpatient_no,
                discrepancy_type=disc_type,
                discrepancy_amount=discrepancy_amount,
                his_record=his_record,
                insurance_record=insurance_record,
                reason_description=reason,
            )

            results.append(discrepancy_record)

        return results

    def reset_cache(self) -> None:
        """重置重复计费检测缓存"""
        self._duplicate_check_cache.clear()
