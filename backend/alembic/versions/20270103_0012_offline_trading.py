"""Offline trading: policies, leases, price snapshots, uploaded sales and differences

Revision ID: 20270103_0012
Revises: 20270102_0011
Create Date: 2027-01-03 09:00:00+07:00
"""
from typing import Sequence, Union

from alembic import op

from app.core.database import Base
import app.models  # noqa: F401

revision: str = "20270103_0012"
down_revision: Union[str, None] = "20270102_0011"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

TABLES = ("offline_policies", "offline_snapshots", "offline_leases", "offline_batches", "offline_events", "sync_conflicts")


def upgrade() -> None:
    # Skips what a new database already has from the baseline
    Base.metadata.create_all(op.get_bind(), tables=[Base.metadata.tables[t] for t in TABLES])


def downgrade() -> None:
    Base.metadata.drop_all(op.get_bind(), tables=[Base.metadata.tables[t] for t in TABLES])
