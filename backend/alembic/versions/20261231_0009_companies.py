"""Many companies on one installation: workspaces, their status, platform users and provisioning

Row-level security, roles and rights follow in `python -m app.db_roles`, which runs after every migration.

Revision ID: 20261231_0009
Revises: 20261226_0008
Create Date: 2026-12-31 10:00:00+07:00
"""
from datetime import datetime, timezone
from typing import Sequence, Union
import uuid

from alembic import op
import sqlalchemy as sa

from app.core.config import settings
from app.core.database import Base
import app.models  # noqa: F401

revision: str = "20261231_0009"
down_revision: Union[str, None] = "20261226_0008"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

TABLES = ("tenant_domains", "lifecycle_events", "onboarding_tasks", "staff_invitations", "plans", "subscriptions", "provisioning_runs", "platform_users", "platform_audit_events")


def upgrade() -> None:
    bind = op.get_bind()
    # A new database already has all of it from the baseline.
    have = {c["name"] for c in sa.inspect(bind).get_columns("tenants")}
    when = sa.DateTime(timezone=True)
    for column in (
        sa.Column("legal_name", sa.String(200), nullable=False, server_default=""),
        sa.Column("tax_status", sa.String(20), nullable=False, server_default=""),
        sa.Column("status", sa.String(20), nullable=False, server_default="active", index=True),
        sa.Column("status_effective_at", when, nullable=False, server_default=sa.func.now()),
        sa.Column("pending_status", sa.String(20), nullable=True),
        sa.Column("pending_effective_at", when, nullable=True),
        sa.Column("deployment_mode", sa.String(16), nullable=False, server_default="shared"),
        sa.Column("live_at", when, nullable=True),
        sa.Column("row_version", sa.Integer(), nullable=False, server_default="1"),
    ):
        if column.name not in have:
            op.add_column("tenants", column)
    Base.metadata.create_all(bind, tables=[Base.metadata.tables[t] for t in TABLES])

    # The company that was here before stays open, with its own details, and gets an address and an owner.
    now = datetime.now(timezone.utc)
    bind.execute(sa.text("UPDATE tenants SET legal_name = name, live_at = created_at WHERE legal_name = ''"))
    bind.execute(sa.text("UPDATE tenants SET tax_status = 'registered' WHERE tax_status = '' AND tax_id <> ''"))
    for tenant_id, code in bind.execute(sa.text("SELECT id, code FROM tenants")).all():
        if not bind.execute(sa.text("SELECT 1 FROM tenant_domains WHERE tenant_id = :t"), {"t": tenant_id}).first():
            bind.execute(
                Base.metadata.tables["tenant_domains"].insert(),
                {"id": uuid.uuid4(), "tenant_id": tenant_id, "hostname": f"{code.lower()}.{settings.BASE_DOMAIN}", "domain_type": "subdomain", "verified_at": now, "is_primary": True},
            )
        # The first administrator owned the system so far
        bind.execute(
            sa.text("""
                INSERT INTO grants (id, tenant_id, created_at, updated_at, row_version, user_id, outlet_id, role_code, valid_from, active)
                SELECT gen_random_uuid(), g.tenant_id, :now, :now, 1, g.user_id, g.outlet_id, 'OWN', :now, true
                FROM grants g
                WHERE g.tenant_id = :t AND g.role_code = 'ADM' AND g.active AND (g.valid_until IS NULL OR g.valid_until > :now)
                  AND g.user_id = (SELECT u.id FROM users u JOIN grants a ON a.user_id = u.id AND a.role_code = 'ADM' AND a.active
                                   WHERE u.tenant_id = :t AND u.enabled ORDER BY u.created_at LIMIT 1)
                  AND NOT EXISTS (SELECT 1 FROM grants o WHERE o.tenant_id = :t AND o.role_code = 'OWN')
            """),
            {"t": tenant_id, "now": now},
        )


def downgrade() -> None:
    raise RuntimeError("Restore the backup from before this version. Going back would mix the data of several companies.")
