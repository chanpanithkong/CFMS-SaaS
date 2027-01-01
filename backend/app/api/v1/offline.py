"""M22 Offline trading: limits per outlet, leases of the tablets, uploads and the differences they leave."""
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from typing import Any
import uuid

from fastapi import APIRouter, Body, Depends, Header, Query
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.billing_pay_fin import _resolve_fx_conversion
from app.api.v1.crud_helpers import apply_outlet_scope, check_row_version, target_outlet_id
from app.core.database import get_db
from app.core.deps import CurrentUserContext, require_permission
from app.core.exceptions import AppError
from app.core.tenancy import utc
from app.models.bil_pay_fin import Receipt, Shift
from app.models.iam_mnu_prc import Notification, Outlet, Terminal, User
from app.models.offline import OfflineBatch, OfflineEvent, OfflineLease, OfflinePolicy, SyncConflict
from app.models.rec_inv_pur_cnt_crm_dlv_rpt import Adjustment, Count
from app.schemas.common import ok, page_response, serialize_model
from app.services.common import check_idempotency, record_audit_event, save_idempotency
from app.services.entitlements import OFFLINE, in_plan
from app.services.offline import OPEN_BATCH, SILENT, change_policy, end_lease, policy_of, process_batch, renew_lease, store_batch, take_lease

router = APIRouter(prefix="/offline", tags=["M22 Offline trading"])

SUGGESTED = {"negative_stock": "stock_recount", "closed_table": "accept_sale", "price_changed": "linked_adjustment", "cash_over_limit": "accept_sale", "time_over_limit": "accept_sale", "closed_shift": "accept_sale"}


async def _one(db: AsyncSession, model: Any, record_id: uuid.UUID, lock: bool = False) -> Any:
    stmt = select(model).where(model.id == record_id)
    row = (await db.execute(stmt.with_for_update() if lock else stmt)).scalar_one_or_none()
    if row is None:
        raise AppError(404, "NOT_FOUND", "Record not found.")
    return row


def _count_of(payload: dict[str, Any]) -> int:
    try:
        return max(0, int(payload.get("pending_events") or 0))
    except (TypeError, ValueError):
        raise AppError(422, "INVALID_VALUE", "pending_events is not a number.")


def _device(payload: dict[str, Any]) -> str:
    device = str(payload.get("device_id") or "")
    if not 16 <= len(device) <= 128:
        raise AppError(422, "DEVICE_REQUIRED", "The tablet must name itself.")
    return device


# ─── Limits (FR-187) ───────────────────────────────────────────────────────

def _show_policy(policy: OfflinePolicy | None, outlet: Outlet, names: dict[uuid.UUID, str]) -> dict[str, Any]:
    shown = policy or OfflinePolicy(is_enabled=False, max_offline_hours=8, max_offline_cash=Decimal("500.00"), receipt_block_size=200)
    return {
        "id": policy.id if policy else None, "row_version": policy.row_version if policy else None, "outlet_id": outlet.id, "outlet_code": outlet.code, "outlet_name": outlet.name,
        "currency": outlet.base_currency, "is_enabled": shown.is_enabled, "max_offline_hours": shown.max_offline_hours, "max_offline_cash": str(shown.max_offline_cash),
        "receipt_block_size": shown.receipt_block_size, "risk_accepted_at": utc(shown.risk_accepted_at) if shown.risk_accepted_at else None, "risk_accepted_by": names.get(shown.risk_accepted_by),
    }


@router.get("/policies")
async def list_policies(ctx: CurrentUserContext = Depends(require_permission("off.policies:V")), db: AsyncSession = Depends(get_db)):
    """Every outlet of the caller; one that nobody set up yet is shown with the standard limits, switched off."""
    outlets = (await db.execute(select(Outlet).where(Outlet.id.in_(ctx.scope_outlet_ids)).order_by(Outlet.code))).scalars().all()
    policies = {p.outlet_id: p for p in (await db.execute(select(OfflinePolicy))).scalars()}
    names = dict((await db.execute(select(User.id, User.full_name).where(User.id.in_([p.risk_accepted_by for p in policies.values() if p.risk_accepted_by])))).tuples().all())
    return ok([_show_policy(policies.get(o.id), o, names) for o in outlets], {"in_plan": await in_plan(db, ctx.tenant_id, OFFLINE)})


async def _save_policy(db: AsyncSession, ctx: CurrentUserContext, policy: OfflinePolicy, payload: dict[str, Any]) -> dict[str, Any]:
    if payload.get("is_enabled") and not await in_plan(db, ctx.tenant_id, OFFLINE):
        raise AppError(403, "FEATURE_NOT_IN_PLAN", "Selling without internet is not in the plan of your company.")
    change_policy(policy, payload, ctx.user.id)
    db.add(policy)
    await db.commit()
    outlet = (await db.execute(select(Outlet).where(Outlet.id == policy.outlet_id))).scalar_one()
    return ok(_show_policy(policy, outlet, {ctx.user.id: ctx.user.full_name}))


@router.post("/policies", status_code=201)
async def create_policy(payload: dict[str, Any] = Body(...), ctx: CurrentUserContext = Depends(require_permission("off.policies:C")), db: AsyncSession = Depends(get_db)):
    outlet_id = target_outlet_id(ctx, payload)
    if await policy_of(db, outlet_id) is not None:
        raise AppError(409, "DUPLICATE_POLICY", "This outlet already has offline limits. Reload the page.")
    policy = OfflinePolicy(tenant_id=ctx.tenant_id, created_by=ctx.user.id, outlet_id=outlet_id, is_enabled=False, max_offline_hours=8, max_offline_cash=Decimal("500.00"), receipt_block_size=200)
    return await _save_policy(db, ctx, policy, payload)


@router.get("/policies/{policy_id}")
async def get_policy(policy_id: uuid.UUID, ctx: CurrentUserContext = Depends(require_permission("off.policies:V")), db: AsyncSession = Depends(get_db)):
    policy = await _one(db, OfflinePolicy, policy_id)
    return ok(_show_policy(policy, await _one(db, Outlet, policy.outlet_id), {}))


@router.patch("/policies/{policy_id}")
async def update_policy(policy_id: uuid.UUID, payload: dict[str, Any] = Body(...), ctx: CurrentUserContext = Depends(require_permission("off.policies:U")), db: AsyncSession = Depends(get_db)):
    policy = await _one(db, OfflinePolicy, policy_id, lock=True)
    check_row_version(policy, payload)
    policy.row_version += 1
    return await _save_policy(db, ctx, policy, payload)


# ─── Leases (FR-188) ───────────────────────────────────────────────────────

async def _khr(db: AsyncSession, ctx: CurrentUserContext, outlet: Outlet) -> Decimal | None:
    try:
        return (await _resolve_fx_conversion(db, ctx.tenant_id, "KHR", outlet.base_currency))[1]
    except AppError:
        return None


def _handed_out(result: dict[str, Any], payload: dict[str, Any]) -> dict[str, Any]:
    """The menu goes along only when the tablet does not have this version yet."""
    snapshot = result.pop("snapshot")
    return ok({**result, "snapshot_version": snapshot.version, "snapshot": None if payload.get("have_version") == snapshot.version else snapshot.content})


async def _names(db: AsyncSession, model: Any, column: Any, ids: set) -> dict[uuid.UUID, str]:
    return dict((await db.execute(select(model.id, column).where(model.id.in_(ids)))).tuples().all()) if ids else {}


@router.get("/leases")
async def list_leases(
    page: int = Query(1, ge=1), page_size: int = Query(50, ge=1, le=200), outlet_id: str | None = None, active: bool | None = None,
    ctx: CurrentUserContext = Depends(require_permission("off.leases:V")), db: AsyncSession = Depends(get_db),
):
    """UI-OFF-02: one line per register with what its tablet may still do and what still has to arrive."""
    stmt = apply_outlet_scope(select(OfflineLease), OfflineLease, ctx, outlet_id).order_by(OfflineLease.revoked_at.is_not(None), OfflineLease.created_at.desc())
    if active is not None:
        stmt = stmt.where(OfflineLease.revoked_at.is_(None) if active else OfflineLease.revoked_at.is_not(None))
    total = (await db.execute(select(func.count()).select_from(stmt.order_by(None).subquery()))).scalar_one()
    rows = (await db.execute(stmt.offset((page - 1) * page_size).limit(page_size))).scalars().all()
    return page_response([await _show_lease(db, row) for row in rows], total, page, page_size)


async def _show_lease(db: AsyncSession, lease: OfflineLease) -> dict[str, Any]:
    terminal = (await db.execute(select(Terminal).where(Terminal.id == lease.terminal_id))).scalar_one()
    shift = (await db.execute(select(Shift).where(Shift.id == lease.shift_id))).scalar_one()
    uploaded = (await db.execute(select(func.max(OfflineBatch.created_at)).where(OfflineBatch.lease_id == lease.id))).scalar_one()
    unposted = (await db.execute(select(func.count()).select_from(OfflineEvent).where(OfflineEvent.lease_id == lease.id, OfflineEvent.receipt_id.is_(None)))).scalar_one()
    used = (await db.execute(select(func.count()).select_from(OfflineEvent).where(OfflineEvent.lease_id == lease.id))).scalar_one()
    now, ended = datetime.now(timezone.utc), lease.revoked_at is not None
    state = "ended" if ended else "expired" if now >= utc(lease.expires_at) else "silent" if now - utc(lease.last_seen_at) > SILENT else "ready"
    return {
        "id": lease.id, "row_version": lease.row_version, "outlet_id": lease.outlet_id, "terminal_code": terminal.terminal_code, "shift_no": shift.doc_no, "state": state,
        "receipt_from": lease.receipt_from, "receipt_to": lease.receipt_to, "receipts_used": used, "receipts_left": 0 if ended else lease.receipt_to - lease.last_number,
        "expires_at": utc(lease.expires_at), "last_seen_at": utc(lease.last_seen_at), "pending_events": lease.pending_events, "unposted": unposted,
        "last_upload_at": utc(uploaded) if uploaded else None, "ended_at": utc(lease.revoked_at) if ended else None, "end_reason": lease.end_reason,
    }


@router.post("/leases", status_code=201)
async def create_lease(payload: dict[str, Any] = Body(...), ctx: CurrentUserContext = Depends(require_permission("off.leases:C")), db: AsyncSession = Depends(get_db)):
    """The tablet of the person whose drawer is open gets its lease. Asking again from the same tablet renews it."""
    try:
        terminal_id = uuid.UUID(str(payload.get("terminal_id")))
    except ValueError:
        raise AppError(422, "TERMINAL_REQUIRED", "Name the register.")
    terminal = (await db.execute(select(Terminal).where(Terminal.id == terminal_id).with_for_update())).scalar_one_or_none()
    if terminal is None or terminal.outlet_id not in ctx.scope_outlet_ids:
        raise AppError(404, "NOT_FOUND", "Register not found.")
    outlet = await _one(db, Outlet, terminal.outlet_id)
    result = await take_lease(db, terminal, outlet, ctx.user, _device(payload), _count_of(payload), await _khr(db, ctx, outlet))
    await db.commit()
    return _handed_out(result, payload)


@router.get("/leases/{lease_id}")
async def get_lease(lease_id: uuid.UUID, ctx: CurrentUserContext = Depends(require_permission("off.leases:V")), db: AsyncSession = Depends(get_db)):
    return ok(await _show_lease(db, await _one(db, OfflineLease, lease_id)))


@router.post("/leases/{lease_id}/renew")
async def renew(lease_id: uuid.UUID, payload: dict[str, Any] = Body(default={}), ctx: CurrentUserContext = Depends(require_permission("off.leases:M")), db: AsyncSession = Depends(get_db)):
    """Called every two minutes while the tablet is online. With sales still to upload it only reports them."""
    lease = await _one(db, OfflineLease, lease_id, lock=True)
    terminal, outlet = await _one(db, Terminal, lease.terminal_id), await _one(db, Outlet, lease.outlet_id)
    result = await renew_lease(db, lease, terminal, outlet, ctx.user, _device(payload), _count_of(payload), await _khr(db, ctx, outlet))
    await db.commit()
    return ok({"upload_first": True}) if result is None else _handed_out(result, payload)


@router.post("/leases/{lease_id}/revoke")
async def revoke(lease_id: uuid.UUID, payload: dict[str, Any] = Body(default={}), ctx: CurrentUserContext = Depends(require_permission("off.leases:M")), db: AsyncSession = Depends(get_db)):
    """Ends the lease, for example of a lost tablet. Sales that still arrive later are posted all the same."""
    lease = await _one(db, OfflineLease, lease_id, lock=True)
    check_row_version(lease, payload)
    if lease.revoked_at is not None:
        raise AppError(409, "INVALID_STATE", "This lease has already ended.")
    reason = str(payload.get("reason") or "").strip()
    if not reason:
        raise AppError(422, "REASON_REQUIRED", "Enter the reason.")
    unsure = lease.pending_events > 0 or datetime.now(timezone.utc) - utc(lease.last_seen_at) > SILENT
    shift = (await db.execute(select(Shift).where(Shift.id == lease.shift_id))).scalar_one()
    if unsure and (ctx.user.id == shift.cashier_id or not (ctx.can("OFF", "update") or ctx.can("FIN", "approve"))):
        raise AppError(403, "SUPERVISOR_REQUIRED", "This tablet may still hold receipts. A supervisor who did not run this drawer must end its lease.")
    end_lease(lease, reason, ctx.user.id)
    await record_audit_event(db, ctx.tenant_id, ctx.user.login_name, "OFFLINE_LEASE_ENDED", str(lease.id), {"reason": reason, "pending_events": lease.pending_events, "last_seen_at": lease.last_seen_at}, outlet_id=lease.outlet_id, created_by=ctx.user.id)
    await db.commit()
    return ok(await _show_lease(db, lease))


# ─── Uploads (FR-191) ──────────────────────────────────────────────────────

async def _show_batch(db: AsyncSession, batch: OfflineBatch, full: bool = False) -> dict[str, Any]:
    shown = serialize_model(batch, {"tenant_id", "payload_hash"})
    shown["terminal_code"] = (await db.execute(select(Terminal.terminal_code).where(Terminal.id == batch.terminal_id))).scalar_one()
    shown["posted"] = (await db.execute(select(func.count()).select_from(OfflineEvent).where(OfflineEvent.batch_id == batch.id, OfflineEvent.receipt_id.is_not(None)))).scalar_one()
    if full:
        events = (await db.execute(select(OfflineEvent).where(OfflineEvent.batch_id == batch.id).order_by(OfflineEvent.device_sequence))).scalars().all()
        shown["events"] = await _show_events(db, list(events))
    return shown


async def _show_events(db: AsyncSession, events: list[OfflineEvent]) -> list[dict[str, Any]]:
    numbers = await _names(db, Receipt, Receipt.receipt_no, {e.receipt_id for e in events if e.receipt_id})
    return [
        {
            "id": e.id, "batch_id": e.batch_id, "device_sequence": e.device_sequence, "event_type": e.event_type, "occurred_at": utc(e.occurred_at), "device_time": e.payload.get("occurred_at"),
            "total": str(e.total), "receipt_id": e.receipt_id, "receipt_no": numbers.get(e.receipt_id), "applied_at": utc(e.applied_at) if e.applied_at else None, "last_error": e.last_error,
        }
        for e in events
    ]


@router.get("/batches")
async def list_batches(
    page: int = Query(1, ge=1), page_size: int = Query(50, ge=1, le=200), outlet_id: str | None = None, status: str | None = None,
    ctx: CurrentUserContext = Depends(require_permission("off.batches:V")), db: AsyncSession = Depends(get_db),
):
    stmt = apply_outlet_scope(select(OfflineBatch), OfflineBatch, ctx, outlet_id).order_by(OfflineBatch.created_at.desc())
    if status:
        stmt = stmt.where(OfflineBatch.status.in_(OPEN_BATCH) if status == "waiting" else OfflineBatch.status == status)
    total = (await db.execute(select(func.count()).select_from(stmt.order_by(None).subquery()))).scalar_one()
    rows = (await db.execute(stmt.offset((page - 1) * page_size).limit(page_size))).scalars().all()
    return page_response([await _show_batch(db, b) for b in rows], total, page, page_size)


@router.get("/batches/status")
async def upload_status(ctx: CurrentUserContext = Depends(require_permission("off.batches:V")), db: AsyncSession = Depends(get_db)):
    """API-OFF-015: what still has to arrive or be decided at this outlet."""
    oid = target_outlet_id(ctx, {})
    unposted = (await db.execute(select(func.count()).select_from(OfflineEvent).join(OfflineBatch, OfflineBatch.id == OfflineEvent.batch_id).where(OfflineEvent.outlet_id == oid, OfflineEvent.receipt_id.is_(None), OfflineBatch.status.in_(OPEN_BATCH)))).scalar_one()
    on_tablets = (await db.execute(select(func.coalesce(func.sum(OfflineLease.pending_events), 0)).where(OfflineLease.outlet_id == oid, OfflineLease.revoked_at.is_(None)))).scalar_one()
    conflicts = (await db.execute(select(func.count()).select_from(SyncConflict).where(SyncConflict.outlet_id == oid, SyncConflict.status != "resolved"))).scalar_one()
    last = (await db.execute(select(func.max(OfflineBatch.created_at)).where(OfflineBatch.outlet_id == oid))).scalar_one()
    return ok({"on_tablets": int(on_tablets), "unposted": unposted, "open_conflicts": conflicts, "last_upload_at": utc(last) if last else None})


@router.post("/batches/submit", status_code=202)
async def submit_batch(payload: dict[str, Any] = Body(...), ctx: CurrentUserContext = Depends(require_permission("off.batches:M")), db: AsyncSession = Depends(get_db)):
    """
    API-OFF-014: first stored for good, then posted. After this answer the tablet may erase its copy up to accepted_through_sequence.

    The reserved receipt number of each sale is its identity, so an upload can be repeated as often as needed, with or without an Idempotency-Key.
    """
    try:
        lease_id = uuid.UUID(str(payload.get("lease_id")))
    except ValueError:
        raise AppError(422, "INVALID_BATCH", "Name the lease of this upload.")
    lease = await _one(db, OfflineLease, lease_id, lock=True)
    outlet = await _one(db, Outlet, lease.outlet_id)
    batch = await store_batch(db, lease, outlet, payload, ctx.user)
    through = lease.last_number
    await db.commit()
    if batch is not None:
        batch = await process_batch(db, batch.id)
        await db.commit()
    return ok({
        "batch_id": batch.id if batch else None, "batch_status": batch.status if batch else "applied", "accepted_through_sequence": min(through, payload["last_sequence"]), "new_events": batch.event_count if batch else 0,
    })


@router.get("/batches/{batch_id}")
async def get_batch(batch_id: uuid.UUID, ctx: CurrentUserContext = Depends(require_permission("off.batches:V")), db: AsyncSession = Depends(get_db)):
    return ok(await _show_batch(db, await _one(db, OfflineBatch, batch_id), full=True))


@router.post("/batches/{batch_id}/process")
async def process(
    batch_id: uuid.UUID, payload: dict[str, Any] = Body(default={}), idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    ctx: CurrentUserContext = Depends(require_permission("off.batches:M")), db: AsyncSession = Depends(get_db),
):
    """API-OFF-012: tries again what could not be posted, for example because no drawer was open."""
    operation = f"offline_process:{batch_id}"
    cached = await check_idempotency(db, ctx.tenant_id, operation, idempotency_key, payload)
    if cached is not None:
        return cached
    batch = await _one(db, OfflineBatch, batch_id)
    check_row_version(batch, payload)
    if batch.status not in OPEN_BATCH:
        raise AppError(409, "INVALID_STATE", "This upload is finished.")
    batch = await process_batch(db, batch.id)
    result = ok(await _show_batch(db, batch, full=True))
    await save_idempotency(db, ctx.tenant_id, ctx.user.id, operation, idempotency_key, payload, result)
    await db.commit()
    return result


@router.post("/batches/{batch_id}/reject")
async def reject(batch_id: uuid.UUID, payload: dict[str, Any] = Body(default={}), ctx: CurrentUserContext = Depends(require_permission("off.batches:M")), db: AsyncSession = Depends(get_db)):
    """Only for an upload that is not business of this outlet, such as a training run. Nothing of it may be posted yet."""
    batch = await _one(db, OfflineBatch, batch_id, lock=True)
    check_row_version(batch, payload)
    reason = str(payload.get("reason") or "").strip()
    if not reason:
        raise AppError(422, "REASON_REQUIRED", "Enter the reason.")
    if not (ctx.can("OFF", "update") or ctx.can("FIN", "approve")) or batch.created_by == ctx.user.id:
        raise AppError(403, "SUPERVISOR_REQUIRED", "A supervisor who did not upload these sales must decide this.")
    posted = (await db.execute(select(func.count()).select_from(OfflineEvent).where(OfflineEvent.batch_id == batch.id, OfflineEvent.receipt_id.is_not(None)))).scalar_one()
    if batch.status not in OPEN_BATCH or posted:
        raise AppError(409, "INVALID_STATE", "Sales that are posted cannot be rejected. Refund them instead.")
    batch.status, batch.reject_reason, batch.updated_by = "rejected", reason, ctx.user.id
    batch.row_version += 1
    await record_audit_event(db, ctx.tenant_id, ctx.user.login_name, "OFFLINE_BATCH_REJECTED", str(batch.id), {"reason": reason, "events": batch.event_count, "cash_total": batch.cash_total}, outlet_id=batch.outlet_id, created_by=ctx.user.id)
    await db.commit()
    return ok(await _show_batch(db, batch))


@router.get("/events")
async def list_events(
    page: int = Query(1, ge=1), page_size: int = Query(50, ge=1, le=200), outlet_id: str | None = None, batch_id: uuid.UUID | None = None,
    ctx: CurrentUserContext = Depends(require_permission("off.events:V")), db: AsyncSession = Depends(get_db),
):
    stmt = apply_outlet_scope(select(OfflineEvent), OfflineEvent, ctx, outlet_id).order_by(OfflineEvent.occurred_at.desc())
    if batch_id:
        stmt = stmt.where(OfflineEvent.batch_id == batch_id)
    total = (await db.execute(select(func.count()).select_from(stmt.order_by(None).subquery()))).scalar_one()
    rows = (await db.execute(stmt.offset((page - 1) * page_size).limit(page_size))).scalars().all()
    return page_response(await _show_events(db, list(rows)), total, page, page_size)


@router.get("/events/{event_id}")
async def get_event(event_id: uuid.UUID, ctx: CurrentUserContext = Depends(require_permission("off.events:V")), db: AsyncSession = Depends(get_db)):
    event = await _one(db, OfflineEvent, event_id)
    # The signed grant stays inside: with it a sale could be forged
    return ok({**(await _show_events(db, [event]))[0], "sale": {k: v for k, v in event.payload.items() if k != "grant"}})


# ─── Differences (FR-193) ──────────────────────────────────────────────────

async def _show_conflicts(db: AsyncSession, rows: list[SyncConflict]) -> list[dict[str, Any]]:
    events = {e.id: e for e in (await db.execute(select(OfflineEvent).where(OfflineEvent.id.in_([c.event_id for c in rows])))).scalars()} if rows else {}
    receipts = await _names(db, Receipt, Receipt.receipt_no, {e.receipt_id for e in events.values() if e.receipt_id})
    people = await _names(db, User, User.full_name, {c.resolved_by for c in rows if c.resolved_by})
    shifts = await _names(db, Shift, Shift.doc_no, {c.shift_id for c in rows})
    return [
        {
            "id": c.id, "row_version": c.row_version, "doc_no": c.doc_no, "status": c.status, "conflict_type": c.conflict_type, "details": c.details, "receipt_no": receipts.get(events[c.event_id].receipt_id),
            "total": str(events[c.event_id].total), "sold_at": utc(events[c.event_id].occurred_at), "created_at": utc(c.created_at), "shift_no": shifts.get(c.shift_id), "suggested": SUGGESTED[c.conflict_type],
            "resolution_code": c.resolution_code, "resolution_ref": c.resolution_ref, "resolution_note": c.resolution_note, "resolved_by": people.get(c.resolved_by), "resolved_at": utc(c.resolved_at) if c.resolved_at else None,
        }
        for c in rows
    ]


@router.get("/conflicts")
async def list_conflicts(
    page: int = Query(1, ge=1), page_size: int = Query(50, ge=1, le=200), outlet_id: str | None = None, status: str | None = None,
    ctx: CurrentUserContext = Depends(require_permission("off.conflicts:V")), db: AsyncSession = Depends(get_db),
):
    stmt = apply_outlet_scope(select(SyncConflict), SyncConflict, ctx, outlet_id).order_by(SyncConflict.created_at.desc())
    if status:
        stmt = stmt.where(SyncConflict.status != "resolved" if status == "unresolved" else SyncConflict.status == status)
    total = (await db.execute(select(func.count()).select_from(stmt.order_by(None).subquery()))).scalar_one()
    rows = (await db.execute(stmt.offset((page - 1) * page_size).limit(page_size))).scalars().all()
    return page_response(await _show_conflicts(db, list(rows)), total, page, page_size)


@router.get("/conflicts/{conflict_id}")
async def get_conflict(conflict_id: uuid.UUID, ctx: CurrentUserContext = Depends(require_permission("off.conflicts:V")), db: AsyncSession = Depends(get_db)):
    return ok((await _show_conflicts(db, [await _one(db, SyncConflict, conflict_id)]))[0])


async def _open_conflict(db: AsyncSession, ctx: CurrentUserContext, conflict_id: uuid.UUID, payload: dict[str, Any]) -> SyncConflict:
    conflict = await _one(db, SyncConflict, conflict_id, lock=True)
    check_row_version(conflict, payload)
    if conflict.status == "resolved":
        raise AppError(409, "INVALID_STATE", "This difference is already decided.")
    shift = (await db.execute(select(Shift).where(Shift.id == conflict.shift_id))).scalar_one()
    if ctx.user.id == shift.cashier_id or not (ctx.can("OFF", "update") or ctx.can("FIN", "approve")):
        raise AppError(403, "SUPERVISOR_REQUIRED", "A supervisor who did not run this drawer must decide this difference.")
    conflict.row_version += 1
    conflict.updated_by = ctx.user.id
    return conflict


async def _done(db: AsyncSession, ctx: CurrentUserContext, conflict: SyncConflict, action: str) -> dict[str, Any]:
    await record_audit_event(
        db, ctx.tenant_id, ctx.user.login_name, f"OFFLINE_CONFLICT_{action}", str(conflict.id),
        {"type": conflict.conflict_type, "details": conflict.details, "resolution": conflict.resolution_code, "reference": conflict.resolution_ref, "note": conflict.resolution_note}, outlet_id=conflict.outlet_id, created_by=ctx.user.id,
    )
    await db.commit()
    return ok((await _show_conflicts(db, [conflict]))[0])


@router.post("/conflicts/{conflict_id}/review")
async def review_conflict(conflict_id: uuid.UUID, payload: dict[str, Any] = Body(default={}), ctx: CurrentUserContext = Depends(require_permission("off.conflicts:M")), db: AsyncSession = Depends(get_db)):
    conflict = await _open_conflict(db, ctx, conflict_id, payload)
    if conflict.status != "open":
        raise AppError(409, "INVALID_STATE", "Somebody is already looking at this difference.")
    conflict.status = "in_review"
    return await _done(db, ctx, conflict, "IN_REVIEW")


@router.post("/conflicts/{conflict_id}/escalate")
async def escalate_conflict(conflict_id: uuid.UUID, payload: dict[str, Any] = Body(default={}), ctx: CurrentUserContext = Depends(require_permission("off.conflicts:M")), db: AsyncSession = Depends(get_db)):
    conflict = await _open_conflict(db, ctx, conflict_id, payload)
    reason = str(payload.get("reason") or "").strip()
    if not reason:
        raise AppError(422, "REASON_REQUIRED", "Enter the reason.")
    if conflict.status == "escalated":
        raise AppError(409, "INVALID_STATE", "This difference is already with the administrator.")
    conflict.status, conflict.resolution_note = "escalated", reason
    db.add(Notification(
        tenant_id=ctx.tenant_id, outlet_id=conflict.outlet_id, severity="warning", category="cash", title=f"Offline difference {conflict.doc_no} needs a decision",
        message=reason[:1000], href="/offline/conflicts",
    ))
    return await _done(db, ctx, conflict, "ESCALATED")


@router.post("/conflicts/{conflict_id}/resolve")
async def resolve_conflict(conflict_id: uuid.UUID, payload: dict[str, Any] = Body(...), ctx: CurrentUserContext = Depends(require_permission("off.conflicts:M")), db: AsyncSession = Depends(get_db)):
    """API-OFF-021. A recount or adjustment is made on its own screen and named here, so the stock is never changed from two places."""
    conflict = await _open_conflict(db, ctx, conflict_id, payload)
    code, reference, note = str(payload.get("resolution_code") or ""), str(payload.get("reference") or "").strip(), str(payload.get("note") or "").strip()
    if code not in {"accept_sale", "stock_recount", "linked_adjustment"}:
        raise AppError(422, "INVALID_RESOLUTION", "Choose how the difference is settled.")
    if code == "stock_recount" and conflict.conflict_type != "negative_stock":
        raise AppError(422, "INVALID_RESOLUTION", "A recount only settles a stock difference.")
    if code == "accept_sale" and not note:
        raise AppError(422, "REASON_REQUIRED", "Enter the reason.")
    if code != "accept_sale":
        model, finished = (Count, ("reviewed",)) if code == "stock_recount" else (Adjustment, ("approved", "posted"))
        record = (await db.execute(select(model).where(model.doc_no == reference, model.outlet_id == conflict.outlet_id))).scalar_one_or_none()
        if record is None or utc(record.updated_at) < utc(conflict.created_at) - timedelta(seconds=1):
            raise AppError(422, "REFERENCE_NOT_FOUND", "Enter the number of a count or adjustment made after this sale arrived.")
        if record.status not in finished:
            raise AppError(409, "REFERENCE_NOT_FINISHED", "Finish and approve that count or adjustment first.")
    conflict.status, conflict.resolution_code, conflict.resolution_ref = "resolved", code, reference or None
    conflict.resolution_note, conflict.resolved_by, conflict.resolved_at = note or conflict.resolution_note, ctx.user.id, datetime.now(timezone.utc)
    return await _done(db, ctx, conflict, "RESOLVED")
