"""M21: tickets of the companies and the approvals for support access."""
from datetime import datetime, timedelta, timezone
from typing import Any
import uuid
from zoneinfo import ZoneInfo

from fastapi import Response, UploadFile
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.exceptions import AppError
from app.core.tenancy import enter_tenant, utc
from app.models.iam_mnu_prc import Notification, Tenant, User
from app.models.platform import PlatformUser, SupportAccessEvent, SupportFile, SupportGrant, SupportMessage, SupportTicket
from app.services.common import next_document_number, record_audit_event
from app.services.entitlements import owners
from app.services.storage_service import content_disposition, read_object_bytes, store_object, validate_upload_bytes

SEVERITIES = ("critical", "high", "normal", "low")
# NFR-64, proposed: hours round the clock for the first two, then business days (Monday to Friday)
RESPONSE = {"critical": timedelta(hours=1), "high": timedelta(hours=4), "normal": 1, "low": 3}
OPEN = ("open", "in_progress", "waiting_client")
TICKET_WAYS: dict[str, set[str]] = {
    "open": {"in_progress", "resolved"}, "in_progress": {"waiting_client", "resolved"}, "waiting_client": {"in_progress", "resolved"},
    "resolved": {"in_progress", "closed"}, "closed": set(),
}
# A request nobody answers does not stay open for ever
REQUEST_LIFE = timedelta(hours=24)
# Files of one ticket: a screenshot or a PDF, not an archive
FILE_BYTES = 5 * 1024 * 1024
FILES_PER_TICKET = 20


def response_due(severity: str, start: datetime, zone: str) -> datetime:
    target = RESPONSE[severity]
    if isinstance(target, timedelta):
        return start + target
    at = start.astimezone(ZoneInfo(zone))
    while target or at.weekday() >= 5:
        at += timedelta(days=1)
        if at.weekday() < 5 and target:
            target -= 1
    return at.astimezone(timezone.utc)


def move(ticket: SupportTicket, to: str) -> None:
    if to not in TICKET_WAYS[ticket.status]:
        raise AppError(409, "INVALID_STATE", f"A ticket that is {ticket.status} cannot become {to}.", details={"status": ticket.status})
    ticket.status = to
    ticket.resolved_at = datetime.now(timezone.utc) if to == "resolved" else None if to == "in_progress" else ticket.resolved_at
    ticket.row_version += 1


def clean(value: Any, field: str, limit: int) -> str:
    text = str(value or "").strip()
    if not text or len(text) > limit:
        raise AppError(422, "VALIDATION_ERROR", f"Enter a text with at most {limit} characters.", details={"field": field})
    return text


async def new_ticket(db: AsyncSession, tenant: Tenant, user: User, payload: dict[str, Any]) -> SupportTicket:
    severity = str(payload.get("severity") or "normal")
    if severity not in SEVERITIES:
        raise AppError(422, "VALIDATION_ERROR", "Choose a severity.", details={"field": "severity"})
    subject, body = clean(payload.get("subject"), "subject", 200), clean(payload.get("body"), "body", 4000)
    now = datetime.now(timezone.utc)
    ticket = SupportTicket(
        tenant_id=tenant.id, created_by=user.id, created_at=now, doc_no=await next_document_number(db, tenant.id, tenant.code[:12], "TKT"), status="open", requester_id=user.id,
        requester_name=user.full_name or user.login_name, severity=severity, subject=subject, screen=str(payload.get("screen") or "").strip()[:200],
        first_response_due_at=response_due(severity, now, tenant.default_zone),
    )
    db.add(ticket)
    await db.flush()
    db.add(SupportMessage(tenant_id=tenant.id, ticket_id=ticket.id, created_by=user.id, from_support=False, author_name=ticket.requester_name, body=body))
    await db.flush()
    return ticket


def grant_status(grant: SupportGrant, now: datetime | None = None) -> str:
    """The end counts from its moment on, also before the job has written it down."""
    if grant.status in {"requested", "approved", "active"} and (now or datetime.now(timezone.utc)) >= utc(grant.expires_at):
        return "expired"
    return grant.status


def show_grant(grant: SupportGrant, ticket: SupportTicket | None = None) -> dict[str, Any]:
    status = grant_status(grant)
    return {
        "id": grant.id, "doc_no": grant.doc_no, "ticket_id": grant.ticket_id, "ticket_no": ticket.doc_no if ticket else None, "ticket_subject": ticket.subject if ticket else None,
        "agent_id": grant.platform_user_id, "agent_name": grant.agent_name, "reason": grant.reason, "access_level": grant.access_level, "minutes": grant.minutes, "status": status,
        "requested_at": utc(grant.created_at), "approved_by": grant.approved_by_name, "approved_at": grant.approved_at, "starts_at": grant.starts_at, "expires_at": utc(grant.expires_at),
        "ended_at": grant.ended_at or (utc(grant.expires_at) if status == "expired" else None), "ended_by": grant.ended_by, "row_version": grant.row_version,
    }


def show_ticket(ticket: SupportTicket, agent: str | None = None) -> dict[str, Any]:
    now = datetime.now(timezone.utc)
    waiting = ticket.first_responded_at is None and ticket.status in OPEN
    answered_late = ticket.first_responded_at is not None and utc(ticket.first_responded_at) > utc(ticket.first_response_due_at)
    return {
        "id": ticket.id, "doc_no": ticket.doc_no, "status": ticket.status, "severity": ticket.severity, "subject": ticket.subject, "screen": ticket.screen,
        "requester_name": ticket.requester_name, "assigned_to": ticket.assigned_to, "agent_name": agent, "created_at": utc(ticket.created_at),
        "first_response_due_at": utc(ticket.first_response_due_at), "first_responded_at": ticket.first_responded_at, "resolved_at": ticket.resolved_at,
        "missed": answered_late or (waiting and now > utc(ticket.first_response_due_at)), "row_version": ticket.row_version,
    }


async def conversation(db: AsyncSession, ticket_id: uuid.UUID) -> list[dict[str, Any]]:
    rows = (await db.execute(select(SupportMessage).where(SupportMessage.ticket_id == ticket_id).order_by(SupportMessage.created_at, SupportMessage.id))).scalars().all()
    files: dict[uuid.UUID, list[dict[str, Any]]] = {}
    for f in (await db.execute(select(SupportFile).where(SupportFile.ticket_id == ticket_id).order_by(SupportFile.created_at))).scalars():
        files.setdefault(f.message_id, []).append({"id": f.id, "filename": f.filename, "content_type": f.content_type, "size_bytes": f.size_bytes})
    return [{"id": m.id, "from_support": m.from_support, "author_name": m.author_name, "body": m.body, "files": files.get(m.id, []), "created_at": utc(m.created_at)} for m in rows]


async def read_file(file: UploadFile) -> tuple[str, str, bytes]:
    """The name, the type and the content of a file that is what it says it is."""
    raw = await file.read(FILE_BYTES + 1)
    if len(raw) > FILE_BYTES:
        raise AppError(413, "ERR_FILE_TOO_LARGE", "A file can have at most 5 MB.")
    name = (file.filename or "file").replace("\\", "/").rsplit("/", 1)[-1][-200:]
    _, content_type, _ = validate_upload_bytes(name, raw)
    return name, content_type, raw


async def add_file(db: AsyncSession, ticket: SupportTicket, file: UploadFile, author_id: uuid.UUID, author_name: str, from_support: bool) -> SupportFile:
    """FR-182: stored under the folder of the company, whoever sends it."""
    if ticket.status not in OPEN:
        raise AppError(409, "INVALID_STATE", "This ticket is finished.")
    if (await db.execute(select(func.count()).select_from(SupportFile).where(SupportFile.ticket_id == ticket.id))).scalar_one() >= FILES_PER_TICKET:
        raise AppError(409, "TOO_MANY_FILES", f"A ticket can have at most {FILES_PER_TICKET} files.")
    name, content_type, raw = await read_file(file)
    message = SupportMessage(tenant_id=ticket.tenant_id, ticket_id=ticket.id, created_by=author_id, from_support=from_support, author_name=author_name, body="")
    db.add(message)
    await db.flush()
    row = SupportFile(
        tenant_id=ticket.tenant_id, ticket_id=ticket.id, message_id=message.id, created_by=author_id, filename=name, content_type=content_type,
        object_key=store_object(ticket.tenant_id, "support", name, content_type, raw)[0], size_bytes=len(raw),
    )
    db.add(row)
    await db.flush()
    return row


def send_file(object_key: str, filename: str, content_type: str) -> Response:
    return Response(content=read_object_bytes(object_key), media_type=content_type, headers={"Content-Disposition": content_disposition(filename), "X-Content-Type-Options": "nosniff", "Cache-Control": "private, no-store"})


async def request_access(db: AsyncSession, agent: PlatformUser, ticket: SupportTicket, reason: str, hours: Any) -> SupportGrant:
    minutes = round(float(hours or 1) * 60)
    if not 5 <= minutes <= settings.SUPPORT_GRANT_MAX_HOURS * 60:
        raise AppError(422, "GRANT_TOO_LONG", f"Support access lasts at most {settings.SUPPORT_GRANT_MAX_HOURS} hours.")
    if ticket.status not in OPEN:
        raise AppError(409, "INVALID_STATE", "Access can only be requested for an open ticket.")
    await enter_tenant(db, ticket.tenant_id)
    mine = (await db.execute(select(SupportGrant).where(SupportGrant.ticket_id == ticket.id, SupportGrant.platform_user_id == agent.id))).scalars()
    if any(grant_status(g) in {"requested", "approved", "active"} for g in mine):
        raise AppError(409, "DUPLICATE_REQUEST", "You have an open request or access for this ticket already.")
    tenant = (await db.execute(select(Tenant).where(Tenant.id == ticket.tenant_id))).scalar_one()
    now = datetime.now(timezone.utc)
    grant = SupportGrant(
        tenant_id=ticket.tenant_id, created_by=agent.id, created_at=now, doc_no=await next_document_number(db, ticket.tenant_id, tenant.code[:12], "SUP"), status="requested",
        ticket_id=ticket.id, platform_user_id=agent.id, agent_name=agent.full_name, reason=clean(reason, "reason", 300), minutes=minutes, expires_at=now + REQUEST_LIFE,
    )
    db.add(grant)
    for user_id in await owners(db, ticket.tenant_id, ("OWN", "ADM")):
        db.add(Notification(
            tenant_id=ticket.tenant_id, user_id=user_id, severity="warning", category="support", title=f"Support asks for access ({ticket.doc_no})",
            message=f"{agent.full_name} asks to look at your workspace: {grant.reason}", href="/help/access",
        ))
    await db.flush()
    return grant


async def decide(db: AsyncSession, grant: SupportGrant, user: User, role_codes: list[str], approve: bool) -> None:
    # Whatever the rights matrix of the company says, this decision stays with its owner and administrators (FR-179)
    if not {"OWN", "ADM"} & set(role_codes):
        raise AppError(403, "PERMISSION_DENIED", "Only the owner or an administrator decides about support access.")
    if grant_status(grant) != "requested":
        raise AppError(409, "INVALID_STATE", f"This request is {grant_status(grant)}.")
    now = datetime.now(timezone.utc)
    name = user.full_name or user.login_name
    if approve:
        grant.status, grant.approved_by_user_id, grant.approved_by_name, grant.approved_at = "approved", user.id, name, now
        grant.expires_at = now + timedelta(minutes=grant.minutes)
    else:
        grant.status, grant.ended_at, grant.ended_by = "rejected", now, name
    grant.row_version += 1
    await record_audit_event(
        db, grant.tenant_id, user.login_name, "SUPPORT_ACCESS_APPROVED" if approve else "SUPPORT_ACCESS_REJECTED", str(grant.id),
        {"agent": grant.agent_name, "until": utc(grant.expires_at).isoformat() if approve else None}, created_by=user.id,
    )


async def finish(db: AsyncSession, grant: SupportGrant, by: str, revoked: bool) -> None:
    status = grant_status(grant)
    if status not in ({"approved", "active"} if revoked else {"active"}):
        raise AppError(409, "INVALID_STATE", f"This access is {status}.")
    grant.status, grant.ended_at, grant.ended_by, grant.entry_hash = "revoked" if revoked else "ended", datetime.now(timezone.utc), by, None
    grant.row_version += 1
    await record_audit_event(db, grant.tenant_id, by, "SUPPORT_ACCESS_ENDED", str(grant.id), {"agent": grant.agent_name, "by_client": revoked})


async def history(db: AsyncSession, grant_id: uuid.UUID) -> list[dict[str, Any]]:
    """FR-181: every page with its requests, in the order in which it was first opened, and every refused action."""
    rows = (await db.execute(select(SupportAccessEvent).where(SupportAccessEvent.grant_id == grant_id).order_by(SupportAccessEvent.created_at))).scalars()
    pages: dict[tuple[str, bool], dict[str, Any]] = {}
    for e in rows:
        # A refused action stands alone; without a page name the request itself is shown
        key = (e.request if e.refused or not e.page else e.page, e.refused)
        entry = pages.setdefault(key, {"page": key[0], "refused": e.refused, "first_at": utc(e.created_at), "last_at": utc(e.created_at), "requests": []})
        entry["last_at"] = utc(e.created_at)
        if e.request not in entry["requests"]:
            entry["requests"].append(e.request)
    return list(pages.values())


async def write_down_ends(db: AsyncSession, now: datetime) -> list[SupportGrant]:
    """Housekeeping of the control plane: requests and accesses whose time is over."""
    rows = (await db.execute(select(SupportGrant).where(SupportGrant.status.in_(["requested", "approved", "active"]), SupportGrant.expires_at <= now))).scalars().all()
    for grant in rows:
        grant.status, grant.ended_at, grant.ended_by, grant.entry_hash = "expired", utc(grant.expires_at), "time limit", None
        grant.row_version += 1
    return list(rows)
