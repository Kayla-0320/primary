"""错误案例数据模型：用于沉淀学生历史易错点，支撑持续学习闭环。"""

import uuid
from datetime import datetime, timezone

from sqlalchemy import DateTime, Integer, String, Text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class ErrorPattern(Base):
    """错误案例：记录学生在各知识点上的典型错误，用于后续智能备课检索和遗忘曲线计算。

    关联说明：
        - knowledge_point 对应知识点名称（非外键，便于跨课程检索）
        - cohort 标记届次或时间范围，支持按届次聚合分析
        - embedding 字段暂由向量数据库（pgvector）单独管理，该表仅存结构化元数据
    """

    __tablename__ = "error_patterns"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4,
    )
    knowledge_point: Mapped[str] = mapped_column(
        String(200), index=True, comment="所属知识点名称",
    )
    error_description: Mapped[str] = mapped_column(
        Text, comment="错误描述：学生犯了什么错",
    )
    wrong_answer: Mapped[str | None] = mapped_column(
        Text, nullable=True, comment="学生的错误答案",
    )
    correct_answer: Mapped[str | None] = mapped_column(
        Text, nullable=True, comment="正确答案",
    )
    error_type: Mapped[str] = mapped_column(
        String(64), default="conceptual", index=True,
        comment="错误类型：conceptual(概念理解) / computational(计算) / logical(逻辑) / syntax(语法)",
    )
    source: Mapped[str] = mapped_column(
        String(64), default="sandbox", index=True,
        comment="错误来源：sandbox(代码沙箱) / quiz(测验) / dialogue(AI对话)",
    )
    user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), nullable=True, index=True, comment="触发该错误的用户ID",
    )
    course_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), nullable=True, index=True, comment="关联课程ID",
    )
    frequency: Mapped[int] = mapped_column(
        Integer, default=1, comment="该错误模式出现频次",
    )
    cohort: Mapped[str | None] = mapped_column(
        String(64), nullable=True, index=True, comment="届次或时间范围标识",
    )
    meta_json: Mapped[dict] = mapped_column(
        JSONB, default=dict, comment="扩展元数据，如错误上下文、对话片段等",
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc),
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )
