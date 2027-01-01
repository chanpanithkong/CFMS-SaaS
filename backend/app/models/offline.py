"""M22: selling for cash while the internet is down (offline_policies, offline_leases, offline_batches, offline_events, sync_conflicts)."""
from datetime import datetime
from decimal import Decimal
import uuid

from sqlalchemy import JSON, BigInteger, Boolean, CheckConstraint, DateTime, ForeignKey, Index, Integer, Numeric, SmallInteger, String, Text, UniqueConstraint, Uuid, text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.base import DocMixin, LedgerMixin, MasterMixin, utcnow


class OfflinePolicy(Base, MasterMixin):
    __tablename__ = "offline_policies"
    __table_args__ = (
        UniqueConstraint("outlet_id", name="uq_offline_policy_outlet"),
        CheckConstraint("max_offline_hours BETWEEN 1 AND 24", name="ck_offline_hours"),
        CheckConstraint("max_offline_cash >= 0", name="ck_offline_cash"),
        CheckConstraint("receipt_block_size BETWEEN 50 AND 1000", name="ck_offline_block"),
    )

    outlet_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("outlets.id"), nullable=False)
    is_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    max_offline_hours: Mapped[int] = mapped_column(SmallInteger, nullable=False, default=8)
    max_offline_cash: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False, default=Decimal("500.00"))
    receipt_block_size: Mapped[int] = mapped_column(Integer, nullable=False, default=200)
    # Who read the risk note, and when (BR-OFF-01)
    risk_accepted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    risk_accepted_by: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), ForeignKey("users.id"), nullable=True)


class OfflineSnapshot(Base, LedgerMixin):
    """Menu, prices, offers, charges and rate as a tablet got them. Kept here, so a sale is priced with what the server gave, not with what a tablet claims."""

    __tablename__ = "offline_snapshots"
    __table_args__ = (UniqueConstraint("outlet_id", "version", name="uq_offline_snapshot"),)

    outlet_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("outlets.id"), nullable=False)
    version: Mapped[str] = mapped_column(String(64), nullable=False)
    content: Mapped[dict] = mapped_column(JSON, nullable=False)


class OfflineLease(Base, MasterMixin):
    __tablename__ = "offline_leases"
    __table_args__ = (
        # One tablet at a time sells offline for a register
        Index("uq_open_offline_lease", "terminal_id", unique=True, postgresql_where=text("revoked_at IS NULL"), sqlite_where=text("revoked_at IS NULL")),
    )

    outlet_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("outlets.id"), nullable=False, index=True)
    terminal_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("terminals.id"), nullable=False, index=True)
    shift_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("shifts.id"), nullable=False, index=True)
    # A hash: the tablet alone knows its own number
    device_ref: Mapped[str] = mapped_column(String(64), nullable=False)
    receipt_from: Mapped[int] = mapped_column(Integer, nullable=False)
    receipt_to: Mapped[int] = mapped_column(Integer, nullable=False)
    # The highest number that arrived here; receipt_from - 1 while nothing was sold
    last_number: Mapped[int] = mapped_column(Integer, nullable=False)
    snapshot_version: Mapped[str] = mapped_column(String(64), nullable=False)
    max_cash: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    renewed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    last_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
    # What the tablet said at its last contact
    pending_events: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    end_reason: Mapped[str | None] = mapped_column(String(255), nullable=True)


class OfflineBatch(Base, DocMixin):
    __tablename__ = "offline_batches"
    __table_args__ = (UniqueConstraint("lease_id", "first_sequence", name="uq_offline_batch_first"),)

    outlet_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("outlets.id"), nullable=False, index=True)
    lease_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("offline_leases.id"), nullable=False, index=True)
    terminal_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("terminals.id"), nullable=False, index=True)
    first_sequence: Mapped[int] = mapped_column(BigInteger, nullable=False)
    last_sequence: Mapped[int] = mapped_column(BigInteger, nullable=False)
    event_count: Mapped[int] = mapped_column(Integer, nullable=False)
    cash_total: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    payload_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    reject_reason: Mapped[str | None] = mapped_column(Text, nullable=True)


class OfflineEvent(Base, LedgerMixin):
    """One completed sale. Order, payment and receipt arrive together, so there is never half a sale."""

    __tablename__ = "offline_events"
    __table_args__ = (UniqueConstraint("terminal_id", "device_sequence", name="uq_offline_event_sequence"),)

    outlet_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("outlets.id"), nullable=False, index=True)
    lease_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("offline_leases.id"), nullable=False, index=True)
    batch_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("offline_batches.id"), nullable=False, index=True)
    terminal_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("terminals.id"), nullable=False, index=True)
    # The reserved receipt number. Blocks of numbers never overlap, so it also is the order of the sales of a register
    device_sequence: Mapped[int] = mapped_column(BigInteger, nullable=False)
    event_type: Mapped[str] = mapped_column(String(24), nullable=False, default="sale")
    # The renewal this sale was made under; time and cash limits count per renewal
    grant_ref: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    payload: Mapped[dict] = mapped_column(JSON, nullable=False)
    payload_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    total: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    receipt_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), ForeignKey("receipts.id"), nullable=True, index=True)
    applied_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_error: Mapped[str | None] = mapped_column(String(255), nullable=True)


class SyncConflict(Base, DocMixin):
    __tablename__ = "sync_conflicts"

    outlet_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("outlets.id"), nullable=False, index=True)
    batch_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("offline_batches.id"), nullable=False, index=True)
    event_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("offline_events.id"), nullable=False, index=True)
    shift_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("shifts.id"), nullable=False, index=True)
    # negative_stock | closed_table | price_changed | cash_over_limit | time_over_limit | closed_shift
    # price_changed: the tablet printed another amount than its own price snapshot gives
    conflict_type: Mapped[str] = mapped_column(String(24), nullable=False)
    details: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    resolution_code: Mapped[str | None] = mapped_column(String(24), nullable=True)
    resolution_ref: Mapped[str | None] = mapped_column(String(64), nullable=True)
    resolution_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    resolved_by: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), ForeignKey("users.id"), nullable=True)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
