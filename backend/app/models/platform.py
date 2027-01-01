"""M17, M19, M21: workspaces and the people of the operator. The application role of companies has no access to the global ones."""
from datetime import date, datetime
from decimal import Decimal
import uuid

from sqlalchemy import JSON, Boolean, CheckConstraint, Date, DateTime, ForeignKey, Index, Integer, Numeric, String, Text, UniqueConstraint, Uuid, text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.base import DocMixin, LedgerMixin, MasterMixin, utcnow


class TenantDomain(Base, MasterMixin):
    """The address of a workspace. The request is matched with it before anybody signs in."""

    __tablename__ = "tenant_domains"
    __table_args__ = (
        Index("uq_primary_domain", "tenant_id", unique=True, postgresql_where=text("is_primary"), sqlite_where=text("is_primary")),
    )

    hostname: Mapped[str] = mapped_column(String(253), nullable=False, unique=True)
    domain_type: Mapped[str] = mapped_column(String(16), nullable=False, default="subdomain")  # subdomain | custom
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    is_primary: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    # BR-TEN-04: after closure nobody else gets the address for 12 months
    released_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class LifecycleEvent(Base, LedgerMixin):
    """Append-only history of the status of a company."""

    __tablename__ = "lifecycle_events"

    from_status: Mapped[str | None] = mapped_column(String(20), nullable=True)
    to_status: Mapped[str] = mapped_column(String(20), nullable=False)
    reason_code: Mapped[str] = mapped_column(String(40), nullable=False)
    note: Mapped[str] = mapped_column(String(300), nullable=False, default="")
    platform_user_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    effective_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)


class OnboardingTask(Base, MasterMixin):
    __tablename__ = "onboarding_tasks"
    __table_args__ = (UniqueConstraint("tenant_id", "task_code", name="uq_onboarding_task"),)

    task_code: Mapped[str] = mapped_column(String(40), nullable=False)
    is_mandatory: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_by: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)


class StaffInvitation(Base, MasterMixin):
    """One address, one company, one role, for seven days (BR-AUT-04). Only the hash of the link is kept."""

    __tablename__ = "staff_invitations"

    email: Mapped[str] = mapped_column(String(254), nullable=False)
    role_code: Mapped[str] = mapped_column(String(16), nullable=False)
    outlet_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    token_hash: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    accepted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    accepted_user_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)


class Plan(Base):
    __tablename__ = "plans"
    __table_args__ = (UniqueConstraint("code", "version", name="uq_plan_version"),)

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    code: Mapped[str] = mapped_column(String(24), nullable=False)
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    monthly_price: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    annual_price: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="USD")
    included_outlets: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    extra_outlet_price: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False, default=Decimal("0"))
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    retired_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    row_version: Mapped[int] = mapped_column(Integer, nullable=False, default=1, server_default="1")


class Subscription(Base, MasterMixin):
    """One subscription per company. The price list, the renewal and every change of it are in services/billing.py."""

    __tablename__ = "subscriptions"
    __table_args__ = (UniqueConstraint("tenant_id", name="uq_subscription_tenant"),)

    plan_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("plans.id"), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="trialing")
    billing_cycle: Mapped[str] = mapped_column(String(8), nullable=False, default="monthly")
    outlet_quantity: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    trial_ends_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    period_start: Mapped[date] = mapped_column(Date, nullable=False)
    # The first day that is not paid for any more
    period_end: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    # The day of the month on which a period begins. A period from the 31st ends on 28 February and then on 31 March.
    billing_day: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    # What applies from the next period on (BR-SUB-03). Empty = as it is
    pending_plan_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), ForeignKey("plans.id"), nullable=True)
    pending_cycle: Mapped[str | None] = mapped_column(String(8), nullable=True)
    pending_outlets: Mapped[int | None] = mapped_column(Integer, nullable=True)
    # The last notice before the end of the trial: 7, 3 or 1 days
    trial_notice: Mapped[int | None] = mapped_column(Integer, nullable=True)


class ProvisioningRun(Base):
    """BR-TEN-01: one run per operation key. A retry goes on at the step that failed."""

    __tablename__ = "provisioning_runs"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    # Empty until the first step has made the company
    tenant_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True, index=True)
    operation_key: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="queued", index=True)  # queued | running | completed | failed
    current_step: Mapped[str] = mapped_column(String(40), nullable=False, default="tenant")
    template_code: Mapped[str] = mapped_column(String(32), nullable=False, default="blank")
    attempt_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    last_error_code: Mapped[str | None] = mapped_column(String(40), nullable=True)
    request: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
    created_by: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    row_version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)


class PlatformUser(Base):
    """A member of the operator's own team. Never a row in users (FR-178)."""

    __tablename__ = "platform_users"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    email: Mapped[str] = mapped_column(String(254), nullable=False, unique=True)
    full_name: Mapped[str] = mapped_column(String(160), nullable=False)
    role_code: Mapped[str] = mapped_column(String(8), nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    must_change_password: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    totp_secret: Mapped[str | None] = mapped_column(String(64), nullable=True)
    mfa_enrolled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    failed_attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    locked_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_sign_in_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    # Raised to end every open session of this person
    session_version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
    row_version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)


class PlatformAuditEvent(Base):
    """FR-186: append-only. Every row carries the hash of the one before, so a changed row is found."""

    __tablename__ = "platform_audit_events"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    seq: Mapped[int] = mapped_column(Integer, nullable=False, unique=True)
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    platform_user_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True, index=True)
    actor_ref: Mapped[str] = mapped_column(String(254), nullable=False)
    tenant_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True, index=True)
    action_code: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    detail: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    previous_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    row_hash: Mapped[str] = mapped_column(String(64), nullable=False)


# ─── Plans and entitlements (M18) ──────────────────────────────────────────

class PlanFeature(Base):
    """One limit or switch of one plan version. A feature without a row is not in the plan (FR-148)."""

    __tablename__ = "plan_features"
    __table_args__ = (UniqueConstraint("plan_id", "feature_code", name="uq_plan_feature"),)

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    plan_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("plans.id"), nullable=False, index=True)
    feature_code: Mapped[str] = mapped_column(String(48), nullable=False)
    # Empty = no limit
    limit_value: Mapped[int | None] = mapped_column(Integer, nullable=True)
    is_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)


class Addon(Base):
    __tablename__ = "addons"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    code: Mapped[str] = mapped_column(String(32), nullable=False, unique=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    name_km: Mapped[str] = mapped_column(String(120), nullable=False, default="")
    monthly_price: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="USD")
    feature_code: Mapped[str] = mapped_column(String(48), nullable=False)
    quantity_step: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    retired_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    row_version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)


class SubscriptionAddon(Base, MasterMixin):
    __tablename__ = "subscription_addons"

    subscription_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("subscriptions.id"), nullable=False, index=True)
    addon_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("addons.id"), nullable=False)
    quantity: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    # Set = removed; it counts no more from this moment on
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class EntitlementOverride(Base, MasterMixin):
    """BR-PLN-04: another limit for one company until a date, proposed by one platform user and approved by a second one."""

    __tablename__ = "entitlement_overrides"

    feature_code: Mapped[str] = mapped_column(String(48), nullable=False, index=True)
    limit_value: Mapped[int] = mapped_column(Integer, nullable=False)
    ends_on: Mapped[date] = mapped_column(Date, nullable=False)
    # The first moment after ends_on in the time zone of the company
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    reason: Mapped[str] = mapped_column(String(300), nullable=False)
    status: Mapped[str] = mapped_column(String(12), nullable=False, default="proposed")  # proposed | approved | revoked
    approved_by: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class UsageCounter(Base, MasterMixin):
    """Use of one limit in one period. Its row is also the lock that lets only one request take the last place (FR-149)."""

    __tablename__ = "usage_counters"
    __table_args__ = (UniqueConstraint("tenant_id", "feature_code", "period_start", name="uq_usage_counter"),)

    feature_code: Mapped[str] = mapped_column(String(48), nullable=False)
    period_start: Mapped[date] = mapped_column(Date, nullable=False)
    used_value: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    peak_value: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    # The highest warning the owner got in this period: 0, 80 or 100
    warned_percent: Mapped[int] = mapped_column(Integer, nullable=False, default=0)


# ─── Support (M21) ─────────────────────────────────────────────────────────

class SupportTicket(Base, DocMixin):
    __tablename__ = "support_tickets"

    requester_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("users.id"), nullable=False)
    requester_name: Mapped[str] = mapped_column(String(160), nullable=False)
    assigned_to: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True, index=True)
    severity: Mapped[str] = mapped_column(String(8), nullable=False, default="normal", index=True)
    subject: Mapped[str] = mapped_column(String(200), nullable=False)
    # The screen on which the problem was seen
    screen: Mapped[str] = mapped_column(String(200), nullable=False, default="")
    first_response_due_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    first_responded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    missed_noted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class SupportMessage(Base, LedgerMixin):
    __tablename__ = "support_messages"

    ticket_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("support_tickets.id"), nullable=False, index=True)
    from_support: Mapped[bool] = mapped_column(Boolean, nullable=False)
    author_name: Mapped[str] = mapped_column(String(160), nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)


class SupportFile(Base, LedgerMixin):
    """A picture or PDF that belongs to one message of a ticket."""

    __tablename__ = "support_files"

    ticket_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("support_tickets.id"), nullable=False, index=True)
    message_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("support_messages.id"), nullable=False, index=True)
    filename: Mapped[str] = mapped_column(String(200), nullable=False)
    content_type: Mapped[str] = mapped_column(String(100), nullable=False)
    object_key: Mapped[str] = mapped_column(String(300), nullable=False)
    size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)


class SupportGrant(Base, DocMixin):
    """BR-PAD-02: one agent, one ticket, read-only, at most four hours, only after the client said yes."""

    __tablename__ = "support_grants"

    ticket_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("support_tickets.id"), nullable=False, index=True)
    platform_user_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False, index=True)
    agent_name: Mapped[str] = mapped_column(String(160), nullable=False)
    reason: Mapped[str] = mapped_column(String(300), nullable=False)
    access_level: Mapped[str] = mapped_column(String(12), nullable=False, default="read_only")
    minutes: Mapped[int] = mapped_column(Integer, nullable=False)
    approved_by_user_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    approved_by_name: Mapped[str] = mapped_column(String(160), nullable=False, default="")
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    starts_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    # While requested: until when it can be approved. After approval: the end of the access
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    ended_by: Mapped[str] = mapped_column(String(160), nullable=False, default="")
    # One-time code that carries the agent from the console to the address of the company; only its hash
    entry_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    entry_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class SupportAccessEvent(Base, LedgerMixin):
    """FR-181: what the agent opened, one row per page, request and minute, and every refused action."""

    __tablename__ = "support_access_events"
    __table_args__ = (UniqueConstraint("grant_id", "page", "request", "minute", name="uq_support_access_event"),)

    grant_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("support_grants.id"), nullable=False, index=True)
    # The page as the browser names it, and the request as the server saw it
    page: Mapped[str] = mapped_column(String(160), nullable=False, default="")
    request: Mapped[str] = mapped_column(String(200), nullable=False)
    refused: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    minute: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


# ─── Operation of the platform (M21) ───────────────────────────────────────

class RequestCount(Base):
    """Requests of one company in one minute, from which its error rate is taken. Operator data."""

    __tablename__ = "request_counts"

    tenant_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True)
    minute: Mapped[datetime] = mapped_column(DateTime(timezone=True), primary_key=True, index=True)
    requests: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    failed: Mapped[int] = mapped_column(Integer, nullable=False, default=0)


class TenantHealth(Base):
    __tablename__ = "tenant_health"
    __table_args__ = (UniqueConstraint("tenant_id", "measured_at", name="uq_tenant_health"),)

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False, index=True)
    # The hour of the snapshot; the present hour is written again every minute
    measured_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
    active_terminals: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    error_rate: Mapped[Decimal] = mapped_column(Numeric(6, 4), nullable=False, default=Decimal("0"))
    # Since when the error rate has been above 2% without a break
    above_since: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    unsynced_batches: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    last_order_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class Announcement(Base):
    __tablename__ = "announcements"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    title_en: Mapped[str] = mapped_column(String(160), nullable=False)
    title_km: Mapped[str] = mapped_column(String(160), nullable=False)
    body_en: Mapped[str] = mapped_column(Text, nullable=False, default="")
    body_km: Mapped[str] = mapped_column(Text, nullable=False, default="")
    # {"all": true} | {"plans": ["GROWTH"]} | {"tenants": ["<id>"]}
    audience: Mapped[dict] = mapped_column(JSON, nullable=False, default=lambda: {"all": True})
    starts_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    ends_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    retired_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
    created_by: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    row_version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)


class Incident(Base):
    __tablename__ = "incidents"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="investigating", index=True)
    severity: Mapped[str] = mapped_column(String(8), nullable=False)
    component: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    public_message_en: Mapped[str] = mapped_column(Text, nullable=False)
    public_message_km: Mapped[str] = mapped_column(Text, nullable=False)
    # What was said before: [{"at", "status", "en", "km"}]
    timeline: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
    created_by: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    row_version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)


class FeatureFlag(Base):
    __tablename__ = "feature_flags"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    code: Mapped[str] = mapped_column(String(48), nullable=False, unique=True)
    note: Mapped[str] = mapped_column(String(300), nullable=False, default="")
    rollout_percent: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    tenant_allowlist: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    removal_due_on: Mapped[date] = mapped_column(Date, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
    row_version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)


# ─── M19: what the companies pay the operator. Apart from the checks and payments of their guests. ─────────────────────

class BillingProfile(Base, MasterMixin):
    __tablename__ = "billing_profiles"
    __table_args__ = (UniqueConstraint("tenant_id", name="uq_billing_profile_tenant"),)

    billing_name: Mapped[str] = mapped_column(String(200), nullable=False)
    billing_email: Mapped[str] = mapped_column(String(254), nullable=False, default="")
    tax_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    preferred_method: Mapped[str] = mapped_column(String(16), nullable=False, default="bank_transfer")  # bank_transfer | khqr | card
    # Given by a hosted payment provider. Card data is never stored
    provider_customer_ref: Mapped[str | None] = mapped_column(String(120), nullable=True)


class PlatformInvoice(Base, DocMixin):
    """draft, issued, partially_paid, overdue, paid, voided. Once issued, its amounts never change (BR-SUB-06)."""

    __tablename__ = "platform_invoices"
    __table_args__ = (
        # BR-SUB-02: one renewal invoice for each period, however often the job runs
        Index(
            "uq_renewal_period", "subscription_id", "period_start", unique=True,
            postgresql_where=text("invoice_type = 'renewal' AND status <> 'voided'"), sqlite_where=text("invoice_type = 'renewal' AND status <> 'voided'"),
        ),
        Index("uq_platform_invoice_no", "doc_no", unique=True),
    )

    subscription_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("subscriptions.id"), nullable=False, index=True)
    period_start: Mapped[date] = mapped_column(Date, nullable=False)
    period_end: Mapped[date] = mapped_column(Date, nullable=False)
    invoice_type: Mapped[str] = mapped_column(String(12), nullable=False, default="renewal")  # renewal | change | manual
    # What was ordered. The first invoice of a client switches it on when it is paid
    plan_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("plans.id"), nullable=False)
    billing_cycle: Mapped[str] = mapped_column(String(8), nullable=False, default="monthly")
    outlet_quantity: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="USD")
    subtotal: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False, default=Decimal("0"))
    tax_rate: Mapped[Decimal] = mapped_column(Numeric(6, 4), nullable=False)
    tax_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False, default=Decimal("0"))
    total: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False, default=Decimal("0"))
    # Confirmed payments and applied credits
    amount_paid: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False, default=Decimal("0"))
    issued_on: Mapped[date | None] = mapped_column(Date, nullable=True)
    due_on: Mapped[date | None] = mapped_column(Date, nullable=True, index=True)
    paid_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    # Names, addresses and the riel rate as they were on the day of issue
    printed: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    void_reason: Mapped[str] = mapped_column(String(300), nullable=False, default="")
    # A pause of the overdue schedule. Days of a pause do not count
    pause_from: Mapped[date | None] = mapped_column(Date, nullable=True)
    pause_until: Mapped[date | None] = mapped_column(Date, nullable=True)
    pause_reason: Mapped[str] = mapped_column(String(300), nullable=False, default="")
    paused_days: Mapped[int] = mapped_column(Integer, nullable=False, default=0)


class PlatformInvoiceLine(Base, LedgerMixin):
    __tablename__ = "platform_invoice_lines"
    __table_args__ = (UniqueConstraint("parent_id", "line_no", name="uq_platform_invoice_line"),)

    parent_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("platform_invoices.id"), nullable=False, index=True)
    line_no: Mapped[int] = mapped_column(Integer, nullable=False)
    description: Mapped[str] = mapped_column(String(200), nullable=False)
    quantity: Mapped[Decimal] = mapped_column(Numeric(12, 4), nullable=False, default=Decimal("1"))
    unit_price: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    # Negative for time that was paid and is not used
    line_total: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)


class PlatformPayment(Base, DocMixin):
    """pending, review, confirmed, rejected. Only a confirmed one counts (BR-SUB-04)."""

    __tablename__ = "platform_payments"
    __table_args__ = (CheckConstraint("amount > 0", name="ck_platform_payment_amount"), Index("uq_platform_payment_no", "doc_no", unique=True))

    invoice_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("platform_invoices.id"), nullable=False, index=True)
    method: Mapped[str] = mapped_column(String(16), nullable=False)  # bank_transfer | khqr | card
    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="USD")
    # The number that the bank printed on the transfer
    reference: Mapped[str] = mapped_column(String(120), nullable=False, default="")
    provider_event_key: Mapped[str | None] = mapped_column(String(120), nullable=True, unique=True)
    evidence_ref: Mapped[str | None] = mapped_column(String(300), nullable=True)
    confirmed_by: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    note: Mapped[str] = mapped_column(String(300), nullable=False, default="")


class CreditNote(Base, DocMixin):
    """draft, approved, issued. One person asks, another one approves."""

    __tablename__ = "credit_notes"
    __table_args__ = (Index("uq_credit_note_no", "doc_no", unique=True),)

    invoice_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("platform_invoices.id"), nullable=False, index=True)
    reason_code: Mapped[str] = mapped_column(String(32), nullable=False)  # service_credit | billing_error | goodwill
    note: Mapped[str] = mapped_column(String(300), nullable=False, default="")
    net_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    tax_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    # How much of it has paid for something. The rest waits for the next invoice
    applied: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False, default=Decimal("0"))
    approved_by: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    issued_on: Mapped[date | None] = mapped_column(Date, nullable=True)


class DunningEvent(Base, LedgerMixin):
    __tablename__ = "dunning_events"
    __table_args__ = (UniqueConstraint("invoice_id", "step_code", name="uq_dunning_step"),)

    invoice_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("platform_invoices.id"), nullable=False, index=True)
    step_code: Mapped[str] = mapped_column(String(20), nullable=False)  # remind_1 | remind_3 | remind_7 | restrict | suspend | close
    days_overdue: Mapped[int] = mapped_column(Integer, nullable=False)
    delivery_status: Mapped[str] = mapped_column(String(16), nullable=False, default="queued")


class PlatformNumber(Base):
    """The last number of each series of the operator, for example INV-2027."""

    __tablename__ = "platform_numbers"

    series: Mapped[str] = mapped_column(String(16), primary_key=True)
    last_value: Mapped[int] = mapped_column(Integer, nullable=False)
