"""add user_telegram table

Revision ID: 002
Revises: 001
Create Date: 2026-04-10 00:00:00.000000

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

from task_notification.core.config import settings

revision: str = "002"
down_revision: Union[str, None] = "001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Create user_telegram table."""
    op.create_table(
        "user_telegram",
        sa.Column("email", sa.String(255), primary_key=True),
        sa.Column("telegram_id", sa.BigInteger(), nullable=False, unique=True),
        sa.Column("telegram_username", sa.String(255), nullable=True),
        sa.Column(
            "registered_at",
            sa.DateTime(),
            server_default=sa.text("timezone('UTC', CURRENT_TIMESTAMP)"),
            nullable=False,
        ),
        schema=settings.POSTGRES_SCHEMA,
    )

    op.create_index(
        "ix_user_telegram_telegram_id",
        "user_telegram",
        ["telegram_id"],
        schema=settings.POSTGRES_SCHEMA,
    )


def downgrade() -> None:
    """Drop user_telegram table."""
    op.drop_index(
        "ix_user_telegram_telegram_id",
        table_name="user_telegram",
        schema=settings.POSTGRES_SCHEMA,
    )
    op.drop_table("user_telegram", schema=settings.POSTGRES_SCHEMA)
