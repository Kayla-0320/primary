"""反思器模块：分析 Agent 调用日志，识别性能偏差并输出权重调整建议。

核心职责：
    1. 读取 AgentTraceEvent 调用日志
    2. 统计各 Agent 在一段时间内的成功/失败率和表现偏差
    3. 根据偏差程度输出结构化调整建议（JSON 格式）
    4. 建议可被编排引擎消费，动态调整 Agent 调度权重

设计原则：
    - 反思器是纯读取+分析服务，不直接修改 Agent 配置
    - 调整建议通过日志记录，由编排层决定是否采纳
    - 连续失败超过阈值时才触发调整，避免噪声导致的误判
"""

from __future__ import annotations

import logging
import uuid
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from typing import Any

from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.conversation import AgentTraceEvent

logger = logging.getLogger(__name__)

# 分析窗口（天）
DEFAULT_ANALYSIS_WINDOW_DAYS = 7
# 触发调整的最小调用次数（避免样本量过小导致误判）
MIN_CALLS_FOR_ADJUSTMENT = 3
# 连续失败次数阈值，达到后触发降权
CONSECUTIVE_FAILURE_THRESHOLD = 3
# 失败率阈值，超过后触发调整
FAILURE_RATE_THRESHOLD = 0.5
# 单次调整幅度上限
MAX_WEIGHT_DELTA = 0.2


class AgentAdjustmentSuggestion(BaseModel):
    """反思器输出的单条 Agent 调整建议。"""

    agent_name: str = Field(description="Agent 名称")
    adjustment_type: str = Field(
        description="调整类型：decrease_weight / increase_weight / flag_for_review",
    )
    reason: str = Field(description="调整原因")
    current_weight: float | None = Field(default=None, description="当前权重")
    suggested_weight: float | None = Field(default=None, description="建议权重")
    new_weight: float | None = Field(default=None, description="调整后的新权重值")
    failure_count: int = Field(default=0, description="分析窗口内失败次数")
    total_calls: int = Field(default=0, description="分析窗口内总调用次数")
    failure_rate: float = Field(default=0.0, description="失败率 0-1")
    confidence: float = Field(default=0.0, description="调整建议的置信度 0-1")
    analyzed_at: str = Field(default="", description="分析时间戳")


class ReflectorAnalysisResult(BaseModel):
    """反思器分析结果汇总。"""

    analysis_window_days: int
    total_agents_analyzed: int
    adjustments: list[AgentAdjustmentSuggestion] = Field(default_factory=list)
    healthy_agents: list[str] = Field(default_factory=list)
    analyzed_at: str = ""


class ReflectorService:
    """反思器服务：定期分析 Agent 表现，输出调整建议。

    使用方法:
        reflector = ReflectorService(db)
        result = reflector.analyze_agents(window_days=7)
        for suggestion in result.adjustments:
            # 将建议传递给编排引擎或记录日志
            logger.info(f"调整建议: {suggestion.agent_name} -> {suggestion.adjustment_type}")
    """

    def __init__(self, db: Session) -> None:
        self.db = db

    def analyze_agents(
        self,
        *,
        window_days: int = DEFAULT_ANALYSIS_WINDOW_DAYS,
        current_weights: dict[str, float] | None = None,
    ) -> ReflectorAnalysisResult:
        """分析所有 Agent 在指定时间窗口内的表现，输出调整建议。

        参数:
            window_days: 分析时间窗口（天），默认7天
            current_weights: 各 Agent 的当前权重字典，可选

        返回值:
            包含调整建议和健康 Agent 列表的分析结果
        """
        cutoff = datetime.now(timezone.utc) - timedelta(days=window_days)
        current_weights = current_weights or {}

        # 查询时间窗口内的 Agent 调用日志
        events = self.db.execute(
            select(AgentTraceEvent).where(AgentTraceEvent.created_at >= cutoff)
        ).scalars().all()

        # 按 Agent 分组统计
        agent_stats: dict[str, dict[str, Any]] = defaultdict(
            lambda: {"total": 0, "success": 0, "failure": 0, "consecutive_failures": 0, "max_consecutive": 0}
        )

        for event in events:
            # AgentTraceEvent 模型用 step 字段标识步骤/Agent 名称
            agent_name = getattr(event, "step", None) or "unknown"
            stats = agent_stats[agent_name]
            stats["total"] += 1

            # 判断成功/失败（根据 status 字段或 error 字段）
            is_success = self._is_success_event(event)
            if is_success:
                stats["success"] += 1
                stats["consecutive_failures"] = 0
            else:
                stats["failure"] += 1
                stats["consecutive_failures"] += 1
                stats["max_consecutive"] = max(
                    stats["max_consecutive"], stats["consecutive_failures"]
                )

        adjustments: list[AgentAdjustmentSuggestion] = []
        healthy: list[str] = []
        now_iso = datetime.now(timezone.utc).isoformat()

        for agent_name, stats in agent_stats.items():
            total = stats["total"]
            if total < MIN_CALLS_FOR_ADJUSTMENT:
                continue

            failure_rate = stats["failure"] / total if total > 0 else 0.0
            max_consec = stats["max_consecutive"]
            current_weight = current_weights.get(agent_name, 1.0)

            # 判断是否需要调整
            needs_decrease = (
                failure_rate >= FAILURE_RATE_THRESHOLD
                or max_consec >= CONSECUTIVE_FAILURE_THRESHOLD
            )

            if needs_decrease:
                # 计算建议权重降幅
                delta = min(MAX_WEIGHT_DELTA, failure_rate * 0.3)
                suggested_weight = max(0.1, current_weight - delta)

                # 连续失败严重时标记为需人工审查
                if max_consec >= CONSECUTIVE_FAILURE_THRESHOLD * 2:
                    adj_type = "flag_for_review"
                else:
                    adj_type = "decrease_weight"

                adjustments.append(
                    AgentAdjustmentSuggestion(
                        agent_name=agent_name,
                        adjustment_type=adj_type,
                        reason=self._build_reason(failure_rate, max_consec, total),
                        current_weight=current_weight,
                        suggested_weight=suggested_weight,
                        new_weight=suggested_weight,
                        failure_count=stats["failure"],
                        total_calls=total,
                        failure_rate=round(failure_rate, 4),
                        confidence=round(min(1.0, total / 20.0), 2),
                        analyzed_at=now_iso,
                    )
                )
                logger.info(
                    "反思器建议：%s %s (失败率=%.2f, 最大连续失败=%d, 权重 %.2f->%.2f)",
                    agent_name, adj_type, failure_rate, max_consec, current_weight, suggested_weight,
                )
            else:
                healthy.append(agent_name)
                # 表现优异的 Agent 可适当提权
                if failure_rate < 0.1 and total >= MIN_CALLS_FOR_ADJUSTMENT * 2:
                    delta = min(MAX_WEIGHT_DELTA * 0.5, 0.1)
                    suggested_weight = min(2.0, current_weight + delta)
                    adjustments.append(
                        AgentAdjustmentSuggestion(
                            agent_name=agent_name,
                            adjustment_type="increase_weight",
                            reason=f"近 {window_days} 天内调用 {total} 次，失败率仅 {failure_rate:.1%}，表现优异",
                            current_weight=current_weight,
                            suggested_weight=suggested_weight,
                            new_weight=suggested_weight,
                            failure_count=stats["failure"],
                            total_calls=total,
                            failure_rate=round(failure_rate, 4),
                            confidence=round(min(1.0, total / 20.0), 2),
                            analyzed_at=now_iso,
                        )
                    )

        return ReflectorAnalysisResult(
            analysis_window_days=window_days,
            total_agents_analyzed=len(agent_stats),
            adjustments=adjustments,
            healthy_agents=healthy,
            analyzed_at=now_iso,
        )

    def _is_success_event(self, event: AgentTraceEvent) -> bool:
        """判断 Agent 调用事件是否成功。

        AgentTraceEvent 的 status 字段实际取值为：
        - running: 进行中（不视为失败，避免误判）
        - completed: 完成
        - skipped: 跳过（无需执行，不算失败）
        - failed: 失败
        """
        status = getattr(event, "status", None)
        if status:
            return str(status).lower() in ("completed", "skipped", "running")

        # detail 中包含失败关键字时视为失败
        detail = getattr(event, "detail", None) or ""
        if "失败" in detail or "error" in detail.lower():
            return False

        # 默认视为成功（保守策略：不误判成功事件为失败）
        return True

    def _build_reason(self, failure_rate: float, max_consecutive: int, total: int) -> str:
        """构建可读的调整原因描述。"""
        parts = []
        if failure_rate >= FAILURE_RATE_THRESHOLD:
            parts.append(f"失败率 {failure_rate:.1%} 超过阈值 {FAILURE_RATE_THRESHOLD:.0%}")
        if max_consecutive >= CONSECUTIVE_FAILURE_THRESHOLD:
            parts.append(f"最大连续失败 {max_consecutive} 次达到阈值")
        parts.append(f"总调用 {total} 次")
        return "；".join(parts)
