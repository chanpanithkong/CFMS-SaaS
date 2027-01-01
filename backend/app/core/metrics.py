"""FR-183: requests and failures per company and minute. Counted in memory and handed to the database by the health job."""
from datetime import datetime, timezone
import uuid

_counts: dict[tuple[uuid.UUID, datetime], list[int]] = {}


def count(tenant_id: uuid.UUID, failed: bool, now: datetime | None = None) -> None:
    minute = (now or datetime.now(timezone.utc)).replace(second=0, microsecond=0)
    entry = _counts.setdefault((tenant_id, minute), [0, 0])
    entry[0] += 1
    entry[1] += failed


def take() -> list[tuple[uuid.UUID, datetime, int, int]]:
    """What was counted since the last call."""
    global _counts
    taken, _counts = _counts, {}
    return [(tenant_id, minute, requests, failed) for (tenant_id, minute), (requests, failed) in taken.items()]
