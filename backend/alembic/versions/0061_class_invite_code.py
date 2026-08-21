"""增加班级邀请码字段，支持学生凭码入班。

Revision ID: 0061_class_invite_code
Revises: 0060_ta_quiz
"""
import secrets

import sqlalchemy as sa
from alembic import op

revision = "0061_class_invite_code"
down_revision = "0060_ta_quiz"
branch_labels = None
depends_on = None

# 邀请码字符集：去掉易混淆的 0/O/1/I/L
_CODE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"


def _generate_code() -> str:
    """生成 8 位随机邀请码。"""
    return "".join(secrets.choice(_CODE_ALPHABET) for _ in range(8))


def upgrade() -> None:
    conn = op.get_bind()
    # 检查 invite_code 列是否已存在（create_all 可能已创建）
    col_exists = conn.execute(
        sa.text(
            "SELECT 1 FROM information_schema.columns "
            "WHERE table_name = 'ta_classes' AND column_name = 'invite_code'"
        )
    ).fetchone()
    if not col_exists:
        # 先加可空列，回填存量班级，再收紧为唯一非空。
        op.add_column("ta_classes", sa.Column("invite_code", sa.String(length=16), nullable=True))
    # 回填 invite_code 为空的行
    rows = conn.execute(sa.text("SELECT id, invite_code FROM ta_classes")).fetchall()
    for row in rows:
        if row[1]:
            continue
        conn.execute(
            sa.text("UPDATE ta_classes SET invite_code = :code WHERE id = :id"),
            {"code": _generate_code(), "id": row[0]},
        )
    # 收紧为非空（如果还不是）
    col_nullable = conn.execute(
        sa.text(
            "SELECT is_nullable FROM information_schema.columns "
            "WHERE table_name = 'ta_classes' AND column_name = 'invite_code'"
        )
    ).scalar()
    if col_nullable == "YES":
        op.alter_column("ta_classes", "invite_code", existing_type=sa.String(length=16), nullable=False)
    # 创建唯一约束（如果不存在）
    constraint_exists = conn.execute(
        sa.text("SELECT 1 FROM pg_constraint WHERE conname = 'uq_ta_classes_invite_code'")
    ).fetchone()
    if not constraint_exists:
        op.create_unique_constraint("uq_ta_classes_invite_code", "ta_classes", ["invite_code"])


def downgrade() -> None:
    op.drop_constraint("uq_ta_classes_invite_code", "ta_classes", type_="unique")
    op.drop_column("ta_classes", "invite_code")
