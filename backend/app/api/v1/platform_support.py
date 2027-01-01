"""M21, control plane: the support desk. It shows the ticket and nothing else of the company until the company says yes."""
from datetime import datetime, timedelta, timezone
from typing import Any
import uuid

from fastapi import APIRouter, Body, Depends, File, Request, UploadFile
from sqlalchemy import case, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.platform import PlatformContext, _only_here, require_platform
from app.core.exceptions import AppError
from app.core.tenancy import UNREACHABLE, enter_tenant, request_host, utc
from app.models.iam_mnu_prc import Notification, Tenant
from app.models.platform import Plan, PlatformUser, Subscription, SupportFile, SupportGrant, SupportMessage, SupportTicket, TenantDomain
from app.schemas.common import ok
from app.services.common import record_audit_event
from app.services.platform_audit import record_platform_event
from app.services.provisioning import new_token, workspace_url
from app.services.support import OPEN, SEVERITIES, add_file, clean, conversation, finish, grant_status, move, request_access, response_due, send_file, show_grant, show_ticket

router = APIRouter(prefix="/platform/support", tags=["M21 Support desk"], dependencies=[Depends(_only_here)])
ENTRY_LIFE = timedelta(minutes=2)


async def _names(db: AsyncSession, tenant_ids: set[uuid.UUID]) -> tuple[dict, dict, dict]:
    companies = dict((await db.execute(select(Tenant.id, Tenant.name).where(Tenant.id.in_(tenant_ids)))).tuples().all())
    plans = dict((await db.execute(select(Subscription.tenant_id, Plan.code).join(Plan, Plan.id == Subscription.plan_id).where(Subscription.tenant_id.in_(tenant_ids)))).tuples().all())
    people = dict((await db.execute(select(PlatformUser.id, PlatformUser.full_name))).tuples().all())
    return companies, plans, people


async def _show(db: AsyncSession, tickets: list[SupportTicket]) -> list[dict[str, Any]]:
    companies, plans, people = await _names(db, {t.tenant_id for t in tickets})
    return [{**show_ticket(t, people.get(t.assigned_to)), "tenant_id": t.tenant_id, "company": companies.get(t.tenant_id, ""), "plan_code": plans.get(t.tenant_id)} for t in tickets]


async def _ticket(ctx: PlatformContext, ticket_id: uuid.UUID) -> SupportTicket:
    row = (await ctx.db.execute(select(SupportTicket).where(SupportTicket.id == ticket_id).with_for_update())).scalar_one_or_none()
    if row is None:
        raise AppError(404, "NOT_FOUND", "Ticket not found.")
    return row


@router.get("/tickets")
async def ticket_queue(status: str = "open", mine: bool = False, ctx: PlatformContext = Depends(require_platform("TCK:V"))):
    """API-PAD-016: unanswered tickets first, by the end of their response time; then by severity."""
    rank = case({s: i for i, s in enumerate(SEVERITIES)}, value=SupportTicket.severity, else_=9)
    stmt = select(SupportTicket)
    if status == "open":
        stmt = stmt.where(SupportTicket.status.in_(OPEN))
    elif status:
        stmt = stmt.where(SupportTicket.status == status)
    if mine:
        stmt = stmt.where(SupportTicket.assigned_to == ctx.user.id)
    unanswered = case((SupportTicket.first_responded_at.is_(None), 0), else_=1)
    first_due = case((SupportTicket.first_responded_at.is_(None), SupportTicket.first_response_due_at), else_=None)
    rows = (await ctx.db.execute(stmt.order_by(unanswered, first_due, rank, SupportTicket.created_at).limit(200))).scalars().all()
    return ok(await _show(ctx.db, list(rows)))


@router.get("/agents")
async def list_agents(ctx: PlatformContext = Depends(require_platform("TCK:V"))):
    rows = (await ctx.db.execute(select(PlatformUser).where(PlatformUser.role_code == "PSUP", PlatformUser.is_active.is_(True)).order_by(PlatformUser.full_name))).scalars()
    return ok([{"id": u.id, "full_name": u.full_name} for u in rows])


async def _detail(ctx: PlatformContext, ticket: SupportTicket) -> dict[str, Any]:
    grants = (await ctx.db.execute(select(SupportGrant).where(SupportGrant.ticket_id == ticket.id).order_by(SupportGrant.created_at.desc()))).scalars()
    return {**(await _show(ctx.db, [ticket]))[0], "messages": await conversation(ctx.db, ticket.id), "grants": [show_grant(g, ticket) for g in grants]}


@router.get("/tickets/{ticket_id}")
async def ticket_detail(ticket_id: uuid.UUID, ctx: PlatformContext = Depends(require_platform("TCK:V"))):
    return ok(await _detail(ctx, await _ticket(ctx, ticket_id)))


@router.post("/tickets/{ticket_id}/access-requests", status_code=201)
async def ask_for_access(ticket_id: uuid.UUID, payload: dict[str, Any] = Body(...), ctx: PlatformContext = Depends(require_platform("TCK:C"))):
    """FR-179. Only a support agent asks, for this ticket and for themself."""
    ticket = await _ticket(ctx, ticket_id)
    grant = await request_access(ctx.db, ctx.user, ticket, payload.get("reason"), payload.get("hours"))
    await record_platform_event(ctx.db, ctx.user, "SUPPORT_ACCESS_REQUESTED", ticket.tenant_id, {"ticket": ticket.doc_no, "minutes": grant.minutes, "reason": grant.reason})
    await ctx.db.commit()
    return ok(await _detail(ctx, ticket))


@router.post("/tickets/{ticket_id}/files", status_code=201)
async def upload_file(ticket_id: uuid.UUID, file: UploadFile = File(...), ctx: PlatformContext = Depends(require_platform("TCK:M"))):
    ticket = await _ticket(ctx, ticket_id)
    await enter_tenant(ctx.db, ticket.tenant_id)
    row = await add_file(ctx.db, ticket, file, ctx.user.id, ctx.user.full_name, from_support=True)
    await record_platform_event(ctx.db, ctx.user, "TICKET_FILE_ADDED", ticket.tenant_id, {"ticket": ticket.doc_no, "file": row.filename})
    await ctx.db.commit()
    return ok(await _detail(ctx, ticket))


@router.get("/files/{file_id}")
async def open_file(file_id: uuid.UUID, ctx: PlatformContext = Depends(require_platform("TCK:V"))):
    row = (await ctx.db.execute(select(SupportFile).where(SupportFile.id == file_id))).scalar_one_or_none()
    if row is None:
        raise AppError(404, "NOT_FOUND", "File not found.")
    return send_file(row.object_key, row.filename, row.content_type)


@router.post("/tickets/{ticket_id}/{action}")
async def work_on_ticket(ticket_id: uuid.UUID, action: str, payload: dict[str, Any] = Body(default={}), ctx: PlatformContext = Depends(require_platform("TCK:M"))):
    ticket = await _ticket(ctx, ticket_id)
    await enter_tenant(ctx.db, ticket.tenant_id)
    now = datetime.now(timezone.utc)
    detail: dict[str, Any] = {"ticket": ticket.doc_no}
    if action == "assign":
        agent_id = uuid.UUID(str(payload.get("agent_id") or ctx.user.id))
        agent = (await ctx.db.execute(select(PlatformUser).where(PlatformUser.id == agent_id, PlatformUser.is_active.is_(True)))).scalar_one_or_none()
        if agent is None or agent.role_code not in {"PSUP", "PADM"}:
            raise AppError(422, "VALIDATION_ERROR", "Choose a support agent.", details={"field": "agent_id"})
        if ticket.status not in OPEN:
            raise AppError(409, "INVALID_STATE", "This ticket is finished.")
        ticket.assigned_to = agent.id
        ticket.row_version += 1
        if ticket.status == "open":
            move(ticket, "in_progress")
        detail["agent"] = agent.email
    elif action == "severity":
        if payload.get("severity") not in SEVERITIES or ticket.status not in OPEN:
            raise AppError(422, "VALIDATION_ERROR", "Choose a severity.", details={"field": "severity"})
        detail |= {"from": ticket.severity, "to": payload["severity"]}
        zone = (await ctx.db.execute(select(Tenant.default_zone).where(Tenant.id == ticket.tenant_id))).scalar_one()
        ticket.severity, ticket.first_response_due_at = payload["severity"], response_due(payload["severity"], utc(ticket.created_at), zone)
        ticket.row_version += 1
    elif action in {"reply", "resolve"}:
        if ticket.status not in OPEN:
            raise AppError(409, "INVALID_STATE", "This ticket is finished.")
        ctx.db.add(SupportMessage(tenant_id=ticket.tenant_id, ticket_id=ticket.id, created_by=ctx.user.id, from_support=True, author_name=ctx.user.full_name, body=clean(payload.get("body"), "body", 4000)))
        ticket.assigned_to = ticket.assigned_to or ctx.user.id
        ticket.first_responded_at = ticket.first_responded_at or now
        if ticket.status == "open":
            move(ticket, "in_progress")
        if action == "resolve":
            move(ticket, "resolved")
        elif payload.get("wait_for_client") and ticket.status == "in_progress":
            move(ticket, "waiting_client")
        ctx.db.add(Notification(
            tenant_id=ticket.tenant_id, user_id=ticket.requester_id, severity="info", category="support", title=f"Answer to {ticket.doc_no}",
            message=f"{ctx.user.full_name}: {ticket.subject}", href="/help/tickets",
        ))
    elif action == "close":
        move(ticket, "closed")
    else:
        raise AppError(404, "NOT_FOUND", "Unknown action.")
    await record_platform_event(ctx.db, ctx.user, f"TICKET_{action.upper()}", ticket.tenant_id, detail)
    await ctx.db.commit()
    return ok(await _detail(ctx, ticket))


# ─── The access itself (FR-179, FR-180) ────────────────────────────────────

@router.post("/access-grants/{grant_id}/{action}")
async def use_grant(grant_id: uuid.UUID, action: str, request: Request, ctx: PlatformContext = Depends(require_platform("TCK:C"))):
    if action not in {"start", "end"}:
        raise AppError(404, "NOT_FOUND", "Unknown action.")
    grant = (await ctx.db.execute(select(SupportGrant).where(SupportGrant.id == grant_id).with_for_update())).scalar_one_or_none()
    if grant is None or grant.platform_user_id != ctx.user.id:
        # BR-PAD-02: a grant is for one named agent
        raise AppError(403, "SUPPORT_NOT_APPROVED", "The company has not approved support access for you.")
    await enter_tenant(ctx.db, grant.tenant_id)
    if action == "end":
        await finish(ctx.db, grant, f"support:{grant.agent_name}", revoked=False)
        await record_platform_event(ctx.db, ctx.user, "SUPPORT_ACCESS_ENDED", grant.tenant_id, {"grant": grant.doc_no})
        await ctx.db.commit()
        return ok(show_grant(grant))
    if grant_status(grant) not in {"approved", "active"}:
        raise AppError(403, "SUPPORT_NOT_APPROVED", "The company has not approved support access for you, or it has ended.")
    tenant = (await ctx.db.execute(select(Tenant).where(Tenant.id == grant.tenant_id))).scalar_one()
    if tenant.status_now() in UNREACHABLE:
        raise AppError(409, "INVALID_STATE", "This workspace is closed.")
    now = datetime.now(timezone.utc)
    if grant.starts_at is None:
        grant.status, grant.starts_at = "active", now
        await record_audit_event(ctx.db, grant.tenant_id, f"support:{grant.agent_name}", "SUPPORT_ACCESS_STARTED", str(grant.id), {"agent": grant.agent_name, "until": utc(grant.expires_at).isoformat()})
    raw, grant.entry_hash = new_token()
    grant.entry_expires_at = now + ENTRY_LIFE
    grant.row_version += 1
    await record_platform_event(ctx.db, ctx.user, "SUPPORT_ACCESS_STARTED", grant.tenant_id, {"grant": grant.doc_no, "until": grant.expires_at})
    host = (await ctx.db.execute(select(TenantDomain.hostname).where(TenantDomain.tenant_id == grant.tenant_id, TenantDomain.is_primary.is_(True)))).scalar_one()
    await ctx.db.commit()
    # Behind '#', so the code never reaches a server log
    url = workspace_url(host, request_host(request), request.headers.get("x-forwarded-proto", request.url.scheme), f"/support-session#{raw}")
    return ok({**show_grant(grant), "entry_url": url})
