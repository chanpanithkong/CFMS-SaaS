"""Subscription billing: invoices, payments, credit notes and the overdue schedule; files of support tickets

Revision ID: 20270102_0011
Revises: 20270101_0010
Create Date: 2027-01-02 09:00:00+07:00
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

from app.core.database import Base
import app.models  # noqa: F401

revision: str = "20270102_0011"
down_revision: Union[str, None] = "20270101_0010"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

TABLES = ("support_files", "billing_profiles", "platform_invoices", "platform_invoice_lines", "platform_payments", "credit_notes", "dunning_events", "platform_numbers")


def _columns() -> list[sa.Column]:
    return [
        sa.Column("billing_day", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("pending_plan_id", sa.Uuid(), sa.ForeignKey("plans.id"), nullable=True),
        sa.Column("pending_cycle", sa.String(8), nullable=True),
        sa.Column("pending_outlets", sa.Integer(), nullable=True),
        sa.Column("trial_notice", sa.Integer(), nullable=True),
    ]


def upgrade() -> None:
    bind = op.get_bind()
    # A new database already has all of it from the baseline.
    have = {c["name"] for c in sa.inspect(bind).get_columns("subscriptions")}
    for column in _columns():
        if column.name not in have:
            op.add_column("subscriptions", column)
    Base.metadata.create_all(bind, tables=[Base.metadata.tables[t] for t in TABLES])


def downgrade() -> None:
    bind = op.get_bind()
    Base.metadata.drop_all(bind, tables=[Base.metadata.tables[t] for t in TABLES])
    for column in reversed(_columns()):
        op.drop_column("subscriptions", column.name)
