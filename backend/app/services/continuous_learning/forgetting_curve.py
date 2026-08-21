"""遗忘曲线计算工具：基于艾宾浩斯指数衰减公式计算知识点遗忘概率。

公式：R = e^(-t/S)
其中：
    - R：记忆保留率（0-1）
    - t：距上次学习的天数
    - S：记忆强度因子（默认 30 天，可通过复习增强）

遗忘概率 = 1 - R
"""

from __future__ import annotations

import logging
import math
import uuid
from datetime import datetime, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import ConceptMastery, CourseConcept, LearningEvent
from app.schemas.continuous_learning import ForgettingRiskItem

logger = logging.getLogger(__name__)

# 记忆强度因子（天），表示经过多少次复习后的平均保持强度
DEFAULT_STABILITY_FACTOR = 30.0


def calculate_forgetting_probability(
    last_learned_at: datetime | None,
    *,
    stability_factor: float = DEFAULT_STABILITY_FACTOR,
    now: datetime | None = None,
) -> float:
    """根据距上次学习的天数计算遗忘概率。

    参数:
        last_learned_at: 上次学习该知识点的时间戳
        stability_factor: 记忆强度因子（天），默认30天
        now: 当前时间，默认使用 UTC 时间

    返回值:
        遗忘概率（0.0-1.0），0 表示刚学过不会忘，1 表示完全遗忘

    说明:
        使用艾宾浩斯指数衰减公式 R = e^(-t/S)，遗忘概率 = 1 - R。
        若 last_learned_at 为 None（从未学习），返回 1.0（完全遗忘）。
    """
    if last_learned_at is None:
        return 1.0

    current = now or datetime.now(timezone.utc)
    # 统一时区处理
    if last_learned_at.tzinfo is None:
        last_learned_at = last_learned_at.replace(tzinfo=timezone.utc)
    if current.tzinfo is None:
        current = current.replace(tzinfo=timezone.utc)

    days_elapsed = max(0.0, (current - last_learned_at).total_seconds() / 86400.0)
    # 艾宾浩斯衰减公式
    retention = math.exp(-days_elapsed / stability_factor)
    forgetting_prob = 1.0 - retention
    return round(min(1.0, max(0.0, forgetting_prob)), 4)


def _risk_level(probability: float) -> str:
    """根据遗忘概率划分风险等级。"""
    if probability >= 0.7:
        return "high"
    if probability >= 0.4:
        return "medium"
    return "low"


class ForgettingRiskCalculator:
    """遗忘风险计算器：结合学习事件和掌握度数据，计算各知识点的遗忘风险。

    使用方法:
        calculator = ForgettingRiskCalculator(db)
        risks = calculator.get_forgetting_risks(user_id=user_uuid, course_id=course_id)
    """

    def __init__(self, db: Session) -> None:
        self.db = db

    def get_forgetting_risks(
        self,
        *,
        user_id: uuid.UUID,
        course_id: str | None = None,
        limit: int = 5,
        min_probability: float = 0.3,
    ) -> list[ForgettingRiskItem]:
        """计算用户各知识点的遗忘风险，按风险降序返回。

        参数:
            user_id: 用户 UUID
            course_id: 可选课程ID，为空时跨课程计算
            limit: 返回数量上限
            min_probability: 最低遗忘概率阈值，低于此值的不返回

        返回值:
            按遗忘概率降序排列的风险列表
        """
        # 查询用户有学习记录的知识点
        mastery_records = self.db.execute(
            select(ConceptMastery).where(ConceptMastery.user_id == user_id)
        ).scalars().all()

        risk_items: list[ForgettingRiskItem] = []
        for record in mastery_records:
            if course_id and str(record.course_id) != course_id:
                continue

            concept = self.db.get(CourseConcept, record.concept_id) if record.concept_id else None
            if concept is None:
                continue

            # 查找该用户在该知识点上的最近学习事件时间
            last_learned = self._last_learned_at(
                user_id=user_id,
                course_id=record.course_id,
                concept_id=record.concept_id,
            )

            prob = calculate_forgetting_probability(last_learned)
            if prob < min_probability:
                continue

            risk_items.append(
                ForgettingRiskItem(
                    concept_id=str(concept.id),
                    concept_title=concept.title,
                    last_learned_at=last_learned.isoformat() if last_learned else None,
                    days_since_last=self._days_since(last_learned),
                    forgetting_probability=prob,
                    risk_level=_risk_level(prob),
                )
            )

        # 按遗忘概率降序
        risk_items.sort(key=lambda item: -item.forgetting_probability)
        return risk_items[:limit]

    def _last_learned_at(
        self,
        *,
        user_id: uuid.UUID,
        course_id: uuid.UUID,
        concept_id: uuid.UUID,
    ) -> datetime | None:
        """查询用户在特定知识点上的最近学习时间。"""
        result = self.db.execute(
            select(func.max(LearningEvent.created_at)).where(
                LearningEvent.user_id == user_id,
                LearningEvent.course_id == course_id,
                LearningEvent.concept_id == concept_id,
            )
        ).scalar_one_or_none()
        return result

    def _days_since(self, dt: datetime | None) -> int:
        """计算距今天数。"""
        if dt is None:
            return 999
        now = datetime.now(timezone.utc)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return max(0, int((now - dt).total_seconds() / 86400))
