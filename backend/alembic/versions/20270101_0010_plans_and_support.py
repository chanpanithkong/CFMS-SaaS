"""Plan limits, add-ons, exceptions and usage; support tickets and access; health, notices, incidents and feature flags

Revision ID: 20270101_0010
Revises: 20261231_0009
Create Date: 2027-01-01 09:00:00+07:00
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

from app.core.database import Base
import app.models  # noqa: F401

revision: str = "20270101_0010"
down_revision: Union[str, None] = "20261231_0009"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

TABLES = (
    "plan_features", "addons", "subscription_addons", "entitlement_overrides", "usage_counters", "support_tickets", "support_messages", "support_grants",
    "support_access_events", "request_counts", "tenant_health", "announcements", "incidents", "feature_flags",
)


def upgrade() -> None:
    bind = op.get_bind()
    # A new database already has all of it from the baseline.
    if "row_version" not in {c["name"] for c in sa.inspect(bind).get_columns("plans")}:
        op.add_column("plans", sa.Column("row_version", sa.Integer(), nullable=False, server_default="1"))
    Base.metadata.create_all(bind, tables=[Base.metadata.tables[t] for t in TABLES])


def downgrade() -> None:
    bind = op.get_bind()
    Base.metadata.drop_all(bind, tables=[Base.metadata.tables[t] for t in TABLES])
    op.drop_column("plans", "row_version")
