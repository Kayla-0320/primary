"""错误案例与 AI 反馈的 Pydantic Schema。"""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field


# ========== 错误案例 ==========

class ErrorPatternCreate(BaseModel):
    """创建错误案例请求体。"""

    knowledge_point: str = Field(max_length=200, description="所属知识点名称")
    error_description: str = Field(description="错误描述")
    wrong_answer: str | None = Field(default=None, description="学生的错误答案")
    correct_answer: str | None = Field(default=None, description="正确答案")
    error_type: str = Field(default="conceptual", description="错误类型")
    source: str = Field(default="sandbox", description="错误来源")
    user_id: str | None = Field(default=None, description="用户ID")
    course_id: str | None = Field(default=None, description="课程ID")
    cohort: str | None = Field(default=None, description="届次标识")
    meta_json: dict = Field(default_factory=dict, description="扩展元数据")


class ErrorPatternDTO(BaseModel):
    """错误案例返回结构。"""

    id: str
    knowledge_point: str
    error_description: str
    wrong_answer: str | None = None
    correct_answer: str | None = None
    error_type: str
    source: str
    user_id: str | None = None
    course_id: str | None = None
    frequency: int = 1
    cohort: str | None = None
    created_at: str | None = None


class HistoricalErrorTop(BaseModel):
    """智能备课中检索到的历史易错点。"""

    id: str
    knowledge_point: str
    error_description: str
    correct_answer: str | None = None
    frequency: int = 1


# ========== 遗忘风险 ==========

class ForgettingRiskItem(BaseModel):
    """遗忘风险知识点项。"""

    concept_id: str | None = None
    concept_title: str
    last_learned_at: str | None = None
    days_since_last: int = 0
    forgetting_probability: float = Field(ge=0.0, le=1.0, description="遗忘概率 0-1")
    risk_level: str = Field(description="风险等级：high / medium / low")


class ForgettingRiskResponse(BaseModel):
    """遗忘风险列表响应。"""

    items: list[ForgettingRiskItem] = Field(default_factory=list)
    total: int = 0


# ========== AI 反馈 ==========

class AiFeedbackCreate(BaseModel):
    """提交 AI 输出评分反馈请求体。"""

    ai_output_id: str = Field(max_length=120, description="AI 输出关联标识")
    ai_output_type: str = Field(
        max_length=64,
        description="输出类型：lesson_plan / grading / diagnosis / recommendation",
    )
    rating: int = Field(ge=1, le=5, description="1-5 星评分")
    comment: str | None = Field(default=None, max_length=2000, description="文字改进意见")


class AiFeedbackDTO(BaseModel):
    """AI 反馈返回结构。"""

    id: str
    user_id: str
    ai_output_id: str
    ai_output_type: str
    rating: int
    comment: str | None = None
    created_at: str | None = None


# ========== 画像演化趋势 ==========

class DimensionTrendItem(BaseModel):
    """单个维度的按周变化趋势。"""

    dimension_key: str
    dimension_name: str
    weekly_changes: list[dict] = Field(
        default_factory=list,
        description="按周聚合的变化值，如 [{'week': 1, 'score': 65, 'delta': +5}]",
    )


class ProfileTrendResponse(BaseModel):
    """画像演化趋势响应。"""

    user_id: str
    trends: dict[str, int] = Field(
        default_factory=dict,
        description="各维度最新周的变化百分比，如 {'algebra': +5, 'geometry': -2}",
    )
    weekly_data: list[DimensionTrendItem] = Field(default_factory=list)


# ========== 系统进化日志 ==========

class EvolutionLogEntry(BaseModel):
    """系统进化日志条目。"""

    date: str
    event_type: str = Field(description="事件类型：error_pattern_added / reflector_adjustment / feedback_received")
    description: str
    count: int = 1


class EvolutionLogResponse(BaseModel):
    """系统进化日志响应。"""

    entries: list[EvolutionLogEntry] = Field(default_factory=list)
    summary: dict = Field(
        default_factory=dict,
        description="汇总统计，如 {'new_error_patterns': 12, 'reflector_adjustments': 3, 'feedback_count': 8}",
    )
