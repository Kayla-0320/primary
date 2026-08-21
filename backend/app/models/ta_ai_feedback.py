"""AI 输出反馈数据模型：教师对 AI 生成内容的评分与改进意见。"""

import uuid
from datetime import datetime, timezone

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class TaAiFeedback(Base):
    """教师对 AI 输出的评分反馈，用于后续 RLHF 训练和系统持续优化。

    字段说明：
        - ai_output_id: 关联的 AI 输出标识（教案ID、批改记录ID等）
        - ai_output_type: 输出类型标记（lesson_plan / grading / diagnosis）
        - rating: 1-5 星评分
        - comment: 可选的文字改进意见
    """

    __tablename__ = "ta_ai_feedback"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4,
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"),
        index=True, comment="提交反馈的教师用户ID",
    )
    ai_output_id: Mapped[str] = mapped_column(
        String(120), index=True, comment="AI 输出的关联标识（教案ID、批改记录ID等）",
    )
    ai_output_type: Mapped[str] = mapped_column(
        String(64), index=True,
        comment="AI 输出类型：lesson_plan / grading / diagnosis / recommendation",
    )
    rating: Mapped[int] = mapped_column(
        Integer, comment="1-5 星评分",
    )
    comment: Mapped[str | None] = mapped_column(
        Text, nullable=True, comment="文字改进意见",
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc),
    )
