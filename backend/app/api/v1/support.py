"""M21 for one company: its tickets, its decisions about support access, and the entrance of the agent."""
from datetime import datetime, timedelta, timezone
from typing import Any
import uuid

from fastapi import APIRouter, Body, Depends, File, Request, UploadFile
from fastapi.security import HTTPAuthorizationCredentials
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.deps import CurrentUserContext, bearer_scheme, require_permission
from app.core.exceptions import AppError
from app.core.rate_limit import limit
from app.core.security import create_support_token, decode_token
from app.core.tenancy import utc, workspace
from app.models.platform import SupportFile, SupportGrant, SupportMessage, SupportTicket
from app.schemas.common import ok
from app.services.common import record_audit_event
from app.services.provisioning import hash_token
from app.services.support import SEVERITIES, add_file, clean, conversation, decide, finish, history, move, new_ticket, send_file, show_grant, show_ticket
from app.services.support_session import open_grant

router = APIRouter(prefix="/support", tags=["M21 Help and support access"])


async def _ticket(db: AsyncSession, ticket_id: uuid.UUID) -> SupportTicket:
    row = (await db.execute(select(SupportTicket).where(SupportTicket.id == ticket_id).with_for_update())).scalar_one_or_none()
    if row is None:
        raise AppError(404, "NOT_FOUND", "Ticket not found.")
    return row


async def _grant(db: AsyncSession, grant_id: uuid.UUID) -> SupportGrant:
    row = (await db.execute(select(SupportGrant).where(SupportGrant.id == grant_id).with_for_update())).scalar_one_or_none()
    if row is None:
        raise AppError(404, "NOT_FOUND", "Request not found.")
    return row


async def _agents(db: AsyncSession, ticket_ids: list[uuid.UUID]) -> dict[uuid.UUID, str]:
    """The last person of the support who wrote. A company cannot read the list of platform users."""
    rows = await db.execute(select(SupportMessage.ticket_id, SupportMessage.author_name).where(SupportMessage.ticket_id.in_(ticket_ids), SupportMessage.from_support.is_(True)).order_by(SupportMessage.created_at))
    return dict(rows.tuples().all())


@router.get("/tickets")
async def list_tickets(status: str = "", ctx: CurrentUserContext = Depends(require_permission("pad.support_tickets:V")), db: AsyncSession = Depends(get_db)):
    stmt = select(SupportTicket).order_by(SupportTicket.created_at.desc()).limit(200)
    rows = (await db.execute(stmt.where(SupportTicket.status == status) if status else stmt)).scalars().all()
    agents = await _agents(db, [t.id for t in rows])
    return ok([show_ticket(t, agents.get(t.id)) for t in rows], {"severities": SEVERITIES})


@router.post("/tickets", status_code=201)
async def create_ticket(payload: dict[str, Any] = Body(...), ctx: CurrentUserContext = Depends(require_permission("pad.support_tickets:C")), db: AsyncSession = Depends(get_db)):
    ticket = await new_ticket(db, workspace(db), ctx.user, payload)
    await record_audit_event(db, ctx.tenant_id, ctx.user.login_name, "SUPPORT_TICKET_CREATED", str(ticket.id), {"no": ticket.doc_no, "severity": ticket.severity}, created_by=ctx.user.id)
    await db.commit()
    return ok(show_ticket(ticket))


@router.get("/tickets/{ticket_id}")
async def show_one_ticket(ticket_id: uuid.UUID, ctx: CurrentUserContext = Depends(require_permission("pad.support_tickets:V")), db: AsyncSession = Depends(get_db)):
    ticket = await _ticket(db, ticket_id)
    return ok({**show_ticket(ticket, (await _agents(db, [ticket.id])).get(ticket.id)), "messages": await conversation(db, ticket.id)})


@router.post("/tickets/{ticket_id}/files", status_code=201)
async def upload_file(ticket_id: uuid.UUID, file: UploadFile = File(...), ctx: CurrentUserContext = Depends(require_permission("pad.support_tickets:C")), db: AsyncSession = Depends(get_db)):
    ticket = await _ticket(db, ticket_id)
    await add_file(db, ticket, file, ctx.user.id, ctx.user.full_name or ctx.user.login_name, from_support=False)
    if ticket.status == "waiting_client":
        move(ticket, "in_progress")
    await db.commit()
    return ok({**show_ticket(ticket), "messages": await conversation(db, ticket.id)})


@router.get("/files/{file_id}")
async def open_file(file_id: uuid.UUID, ctx: CurrentUserContext = Depends(require_permission("pad.support_tickets:V")), db: AsyncSession = Depends(get_db)):
    row = (await db.execute(select(SupportFile).where(SupportFile.id == file_id))).scalar_one_or_none()
    if row is None:
        raise AppError(404, "NOT_FOUND", "File not found.")
    return send_file(row.object_key, row.filename, row.content_type)


@router.post("/tickets/{ticket_id}/{action}")
async def work_on_ticket(
    ticket_id: uuid.UUID, action: str, payload: dict[str, Any] = Body(default={}), ctx: CurrentUserContext = Depends(require_permission("pad.support_tickets:C")), db: AsyncSession = Depends(get_db)
):
    if action not in {"reply", "reopen"}:
        raise AppError(404, "NOT_FOUND", "Unknown action.")
    ticket = await _ticket(db, ticket_id)
    if action == "reopen" and ticket.status != "resolved":
        raise AppError(409, "INVALID_STATE", "Only a resolved ticket can be opened again.")
    if action == "reply" and ticket.status in {"resolved", "closed"}:
        raise AppError(409, "INVALID_STATE", "Open the ticket again before you answer.")
    body = clean(payload.get("body"), "body", 4000)
    if ticket.status in {"resolved", "waiting_client"}:
        move(ticket, "in_progress")
    db.add(SupportMessage(tenant_id=ctx.tenant_id, ticket_id=ticket.id, created_by=ctx.user.id, from_support=False, author_name=ctx.user.full_name or ctx.user.login_name, body=body))
    await db.commit()
    return ok({**show_ticket(ticket), "messages": await conversation(db, ticket.id)})


# ─── Support access (FR-179 to FR-181) ─────────────────────────────────────

@router.get("/access-grants")
async def list_grants(ctx: CurrentUserContext = Depends(require_permission("pad.support_grants:V")), db: AsyncSession = Depends(get_db)):
    rows = (await db.execute(select(SupportGrant, SupportTicket).join(SupportTicket, SupportTicket.id == SupportGrant.ticket_id).order_by(SupportGrant.created_at.desc()).limit(200))).tuples()
    return ok([show_grant(g, t) for g, t in rows])


@router.get("/access-grants/{grant_id}")
@router.get("/access-grants/{grant_id}/history")
async def grant_history(grant_id: uuid.UUID, ctx: CurrentUserContext = Depends(require_permission("pad.support_grants:V")), db: AsyncSession = Depends(get_db)):
    grant = await _grant(db, grant_id)
    ticket = (await db.execute(select(SupportTicket).where(SupportTicket.id == grant.ticket_id))).scalar_one()
    return ok({**show_grant(grant, ticket), "pages": await history(db, grant.id)})


@router.post("/access-grants/{grant_id}/{action}")
async def decide_about_access(
    grant_id: uuid.UUID, action: str, ctx: CurrentUserContext = Depends(require_permission("pad.support_grants:M", require_2fa=True)), db: AsyncSession = Depends(get_db)
):
    if action not in {"approve", "reject", "revoke"}:
        raise AppError(404, "NOT_FOUND", "Unknown action.")
    grant = await _grant(db, grant_id)
    if action == "revoke":
        await finish(db, grant, ctx.user.full_name or ctx.user.login_name, revoked=True)
    else:
        await decide(db, grant, ctx.user, ctx.role_codes, approve=action == "approve")
    await db.commit()
    return ok(show_grant(grant))


@router.post("/sessions/open", dependencies=[Depends(limit("support-entry", 20))])
async def open_session(payload: dict[str, Any] = Body(...), db: AsyncSession = Depends(get_db)):
    """The agent arrives from the console with a code that works once and for two minutes."""
    now = datetime.now(timezone.utc)
    grant = (await db.execute(select(SupportGrant).where(SupportGrant.entry_hash == hash_token(str(payload.get("code") or ""))).with_for_update())).scalar_one_or_none()
    if grant is None or grant.status != "active" or grant.entry_expires_at is None or now >= utc(grant.entry_expires_at) or now >= utc(grant.expires_at):
        raise AppError(401, "SUPPORT_ENDED", "This support access has ended. Ask the company for a new approval.")
    grant.entry_hash, grant.entry_expires_at = None, None
    await db.commit()
    return ok({"access_token": create_support_token(grant.platform_user_id, grant.tenant_id, grant.id, utc(grant.expires_at) + timedelta(seconds=30)), "expires_at": utc(grant.expires_at)})


@router.post("/sessions/end")
async def end_session(request: Request, credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme), db: AsyncSession = Depends(get_db)):
    """The only thing a support session may change: its own end."""
    try:
        claims = decode_token(credentials.credentials if credentials else "")
    except ValueError:
        claims = {}
    if claims.get("type") != "support" or claims.get("tid") != str(workspace(db).id):
        raise AppError(401, "INVALID_TOKEN", "Sign in again.")
    grant = await open_grant(db, claims, lock=True)
    await finish(db, grant, f"support:{grant.agent_name}", revoked=False)
    await db.commit()
    return ok({"ended": True})
