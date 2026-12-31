"""FR-186: the append-only, hash-chained trail of everything the operator's team does."""
from datetime import datetime, timezone
import hashlib
import json
from typing import Any
import uuid

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.tenancy import utc
from app.models.platform import PlatformAuditEvent, PlatformUser
from app.services.common import sanitize_audit_payload

START = "0" * 64


def _hash(row: PlatformAuditEvent) -> str:
    content = [
        row.seq, utc(row.occurred_at).astimezone(timezone.utc).isoformat(), str(row.platform_user_id), row.actor_ref, str(row.tenant_id), row.action_code, row.detail, row.previous_hash,
    ]
    return hashlib.sha256(json.dumps(content, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


async def record_platform_event(db: AsyncSession, actor: PlatformUser | None, action: str, tenant_id: uuid.UUID | None = None, detail: dict[str, Any] | None = None) -> None:
    if db.get_bind().dialect.name == "postgresql":
        # One writer at a time, otherwise two rows could follow the same one
        await db.execute(text("SELECT pg_advisory_xact_lock(7201186)"))
    last = (await db.execute(select(PlatformAuditEvent).order_by(PlatformAuditEvent.seq.desc()).limit(1))).scalar_one_or_none()
    row = PlatformAuditEvent(
        seq=last.seq + 1 if last else 1, occurred_at=datetime.now(timezone.utc), platform_user_id=actor.id if actor else None,
        actor_ref=actor.email if actor else "system", tenant_id=tenant_id, action_code=action,
        detail=json.loads(json.dumps(sanitize_audit_payload(detail or {}), default=str)), previous_hash=last.row_hash if last else START,
    )
    row.row_hash = _hash(row)
    db.add(row)
    await db.flush()


async def first_broken_row(db: AsyncSession) -> tuple[int, int | None]:
    """How many rows were checked, and the number of the first one that was changed or follows a missing one."""
    previous, checked = START, 0
    for row in (await db.execute(select(PlatformAuditEvent).order_by(PlatformAuditEvent.seq).execution_options(populate_existing=True))).scalars():
        checked += 1
        if row.seq != checked or row.previous_hash != previous or row.row_hash != _hash(row):
            return checked, row.seq
        previous = row.row_hash
    return checked, None
