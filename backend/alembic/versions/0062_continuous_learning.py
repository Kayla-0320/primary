"""持续学习创新功能：新增错误案例表、AI反馈表，教案表增加历史易错点字段

Revision ID: 0062_continuous_learning
Revises: 0061_class_invite_code
Create Date: 2026-08-21
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB, UUID

revision = "0062_continuous_learning"
down_revision = "0061_class_invite_code"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()

    def table_exists(name: str) -> bool:
        return bool(bind.execute(
            sa.text("SELECT 1 FROM information_schema.tables WHERE table_name = :n"),
            {"n": name},
        ).fetchone())

    def column_exists(table: str, col: str) -> bool:
        return bool(bind.execute(
            sa.text(
                "SELECT 1 FROM information_schema.columns "
                "WHERE table_name = :t AND column_name = :c"
            ),
            {"t": table, "c": col},
        ).fetchone())

    # 1. 新增错误案例表
    if not table_exists("error_patterns"):
        op.create_table(
            "error_patterns",
            sa.Column("id", UUID(as_uuid=True), primary_key=True),
            sa.Column("knowledge_point", sa.String(200), nullable=False, index=True, comment="所属知识点名称"),
            sa.Column("error_description", sa.Text(), nullable=False, comment="错误描述"),
            sa.Column("wrong_answer", sa.Text(), nullable=True, comment="学生的错误答案"),
            sa.Column("correct_answer", sa.Text(), nullable=True, comment="正确答案"),
            sa.Column("error_type", sa.String(64), nullable=False, server_default="conceptual", index=True, comment="错误类型"),
            sa.Column("source", sa.String(64), nullable=False, server_default="sandbox", index=True, comment="错误来源"),
            sa.Column("user_id", UUID(as_uuid=True), nullable=True, index=True, comment="触发该错误的用户ID"),
            sa.Column("course_id", UUID(as_uuid=True), nullable=True, index=True, comment="关联课程ID"),
            sa.Column("frequency", sa.Integer(), nullable=False, server_default="1", comment="出现频次"),
            sa.Column("cohort", sa.String(64), nullable=True, index=True, comment="届次标识"),
            sa.Column("meta_json", JSONB(), nullable=False, server_default=sa.text("'{}'::jsonb"), comment="扩展元数据"),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        )

    # 2. 新增 AI 反馈表
    if not table_exists("ta_ai_feedback"):
        op.create_table(
            "ta_ai_feedback",
            sa.Column("id", UUID(as_uuid=True), primary_key=True),
            sa.Column("user_id", UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True, comment="提交反馈的教师用户ID"),
            sa.Column("ai_output_id", sa.String(120), nullable=False, index=True, comment="AI 输出关联标识"),
            sa.Column("ai_output_type", sa.String(64), nullable=False, index=True, comment="AI 输出类型"),
            sa.Column("rating", sa.Integer(), nullable=False, comment="1-5 星评分"),
            sa.Column("comment", sa.Text(), nullable=True, comment="文字改进意见"),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        )

    # 3. 教案表增加历史易错点引用字段
    if not column_exists("ta_lesson_plans", "historical_errors_ref"):
        op.add_column("ta_lesson_plans", sa.Column(
            "historical_errors_ref", JSONB(), nullable=False, server_default=sa.text("'[]'::jsonb"),
            comment="引用的历史错误案例ID列表",
        ))
    if not column_exists("ta_lesson_plans", "top_historical_errors"):
        op.add_column("ta_lesson_plans", sa.Column(
            "top_historical_errors", JSONB(), nullable=True,
            comment="生成时检索到的往届易错点TOP3",
        ))


def downgrade() -> None:
    op.drop_column("ta_lesson_plans", "top_historical_errors")
    op.drop_column("ta_lesson_plans", "historical_errors_ref")
    op.drop_table("ta_ai_feedback")
    op.drop_table("error_patterns")
