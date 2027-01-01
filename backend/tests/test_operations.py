"""M21: health, notices, incidents, the status page and feature releases (AC-183 to AC-186)."""
from datetime import datetime, timedelta, timezone
from decimal import Decimal
import json
import uuid

from app.core import metrics
from app.core.config import settings
from app.models.platform import FeatureFlag, Incident
from app.services.operations import control_checks, in_rollout, in_trouble, last_activity, save_health, save_request_counts, status_now
from tests.test_companies import PLATFORM, site, two  # noqa: F401
from tests.test_plans import ask, desk, tenant_of

NOTHING = {"active_terminals": 0, "last_order_at": None, "unsynced": 2}


async def test_company_in_trouble_comes_first(two):  # noqa: F811
    """AC-183: above 2% for ten minutes, not for one bad minute."""
    tid, start = tenant_of(two), datetime.now(timezone.utc) - timedelta(minutes=12)
    metrics.take()
    async with two.sessions() as db:
        for minute in range(13):
            now = start + timedelta(minutes=minute)
            for n in range(100):
                metrics.count(tid, failed=n < 3, now=now)
            await save_request_counts(db, now)
            row = await save_health(db, tid, NOTHING, now)
            assert in_trouble(row, now) == (minute >= 10), minute
        await db.commit()
    assert row.error_rate == Decimal("0.0300") and row.unsynced_batches == 2
    r = (await two.client.get(f"{PLATFORM}/tenant-health", headers=two.ops)).json()
    assert r["data"][0]["company"] == "Lotus Coffee" and r["data"][0]["in_trouble"] and r["data"][0]["error_rate"] == "3.00"
    assert r["meta"]["in_trouble"] == 1 and not r["data"][1]["in_trouble"]
    async with two.sessions() as db:
        later = datetime.now(timezone.utc) + timedelta(minutes=7)
        row = await save_health(db, tid, NOTHING, later)
        assert not in_trouble(row, later) and row.above_since is None, "good again as soon as the failures stop"


async def test_requests_are_counted_for_their_company(two):  # noqa: F811
    metrics.take()
    await ask(two, "GET", "/outlets")
    await two.client.get(f"{PLATFORM}/tenants", headers=two.ops)
    counted = metrics.take()
    assert [(t, r, f) for t, _, r, f in counted] == [(tenant_of(two), 1, 0)]


async def test_activity_of_a_company(api):
    await api.sandwich_order()
    async with (await api.company())() as db:
        activity = await last_activity(db, datetime.now(timezone.utc))
    assert activity["active_terminals"] >= 1 and datetime.now(timezone.utc) - activity["last_order_at"] < timedelta(minutes=1)


def notice(**changes) -> dict:
    now = datetime.now(timezone.utc)
    return {"title_en": "Maintenance", "title_km": "ថែទាំ", "body_en": "Sunday 02:00", "body_km": "ថ្ងៃអាទិត្យ ០២:០០", "audience": {"all": True}, "ends_at": (now + timedelta(days=1)).isoformat()} | changes


async def titles(two) -> list[str]:  # noqa: F811
    return [a["title_en"] for a in (await ask(two, "GET", "/workspace/bulletin"))["announcements"]]


async def test_notice_reaches_its_audience(two):  # noqa: F811
    """AC-184, first half."""
    await desk(two, "POST", "/announcements", 422, "VALIDATION_ERROR", **notice(title_km=""))
    row = await desk(two, "POST", "/announcements", 201, **notice(audience={"plans": ["STARTER"]}))
    assert await titles(two) == [], "a draft is not shown"
    shown = await desk(two, "POST", f"/announcements/{row['id']}/publish", row_version=row["row_version"])
    assert await titles(two) == ["Maintenance"]
    login = (await two.client.post(f"{site('ictbmc')}/auth/login", json={"login_name": "cashier", "password": "Admin@2026!"})).json()["data"]
    other = await two.client.get(f"{site('ictbmc')}/workspace/bulletin", headers={"Authorization": f"Bearer {login['access_token']}"})
    assert other.json()["data"]["announcements"] == [], "another plan"
    await desk(two, "PATCH", f"/announcements/{row['id']}", 409, "INVALID_STATE", **notice(row_version=shown["row_version"]))
    await desk(two, "POST", f"/announcements/{row['id']}/retire", row_version=shown["row_version"])
    assert await titles(two) == []
    later = (datetime.now(timezone.utc) + timedelta(hours=3)).isoformat()
    planned = await desk(two, "POST", "/announcements", 201, **notice(starts_at=later))
    await desk(two, "POST", f"/announcements/{planned['id']}/publish", row_version=1)
    assert await titles(two) == []


async def test_status_page_has_a_file_of_its_own(two, tmp_path, monkeypatch):  # noqa: F811
    """AC-184, second half: what nginx shows while the application is stopped."""
    monkeypatch.setattr(settings, "STATUS_DIR", str(tmp_path / "status"))
    row = await desk(two, "POST", "/incidents", 201, severity="major", component="payments", message_en="KHQR is slow", message_km="KHQR យឺត")
    file = tmp_path / "status" / "status.json"
    async with two.sessions() as db:
        await control_checks(db, datetime.now(timezone.utc))
        await db.commit()
    assert json.loads(file.read_text("utf-8"))["current"] == [], "not published yet"
    row = await desk(two, "POST", f"/incidents/{row['id']}/publish", row_version=row["row_version"])
    now = json.loads(file.read_text("utf-8"))
    assert now["current"][0]["message_km"] == "KHQR យឺត" and not next(c for c in now["components"] if c["code"] == "payments")["ok"]
    await desk(two, "POST", f"/incidents/{row['id']}/update", 409, "INVALID_STATE", row_version=row["row_version"], status="monitoring", message_en="a", message_km="b")
    for status in ("identified", "monitoring"):
        row = await desk(two, "POST", f"/incidents/{row['id']}/update", row_version=row["row_version"], status=status, message_en=status, message_km=status)
    row = await desk(two, "POST", f"/incidents/{row['id']}/resolve", row_version=row["row_version"], message_en="Works again", message_km="ដំណើរការវិញ")
    done = (await two.client.get("http://localhost/api/v1/platform/incidents/status")).json()["data"]
    assert done["current"] == [] and done["history"][0]["message_en"] == "Works again" and len(done["history"][0]["timeline"]) == 3
    assert not [p for p in (tmp_path / "status").iterdir() if p.suffix == ".tmp"]


async def test_availability_counts_overlapping_incidents_once(client_and_db):
    _, sessions = client_and_db
    now = datetime.now(timezone.utc)
    async with sessions() as db:
        for start, end, severity in ((90, 81, "major"), (85, 81, "critical"), (50, 40, "minor")):
            db.add(Incident(severity=severity, component="ordering", public_message_en="x", public_message_km="x", started_at=now - timedelta(days=start), resolved_at=now - timedelta(days=end), published_at=now, status="resolved"))
        await db.flush()
        page = await status_now(db, now)
    assert next(c for c in page["components"] if c["code"] == "ordering")["availability"] == "90.00"
    assert next(c for c in page["components"] if c["code"] == "kitchen")["availability"] == "100.00"


async def test_feature_release_is_stable(two):  # noqa: F811
    """AC-185."""
    row = await desk(two, "POST", "/feature-flags", 201, code="new_floor_map", note="", removal_due_on="2027-06-30")
    flag = FeatureFlag(code="new_floor_map", rollout_percent=10, tenant_allowlist=[])
    many = [uuid.uuid5(uuid.NAMESPACE_DNS, str(n)) for n in range(2000)]
    chosen = {t for t in many if in_rollout(flag, t)}
    assert 140 < len(chosen) < 260 and chosen == {t for t in many if in_rollout(flag, t)}
    flag.rollout_percent = 20
    assert chosen <= {t for t in many if in_rollout(flag, t)}, "more companies join, nobody leaves"

    async def flags() -> list[str]:
        return (await ask(two, "GET", "/workspace/bulletin"))["flags"]

    assert await flags() == []
    row = await desk(two, "POST", f"/feature-flags/{row['id']}/rollout", row_version=row["row_version"], rollout_percent=0, tenant_allowlist=[two.run["tenant_id"]])
    assert await flags() == ["new_floor_map"] and row["pilots"] == ["Lotus Coffee"] and row["enabled_for"] == 1
    await desk(two, "DELETE", f"/feature-flags/{row['id']}", 409, "IN_USE")
    row = await desk(two, "POST", f"/feature-flags/{row['id']}/rollout", row_version=row["row_version"], rollout_percent=100, tenant_allowlist=[])
    assert await flags() == ["new_floor_map"]
    row = await desk(two, "POST", f"/feature-flags/{row['id']}/rollout", row_version=row["row_version"], rollout_percent=0)
    assert await flags() == [], "off at the next question"
    await desk(two, "DELETE", f"/feature-flags/{row['id']}")


async def test_every_operator_change_is_in_the_chain(two):  # noqa: F811
    """AC-186 for the new actions."""
    await desk(two, "POST", "/feature-flags", 201, code="some_feature", removal_due_on="2027-06-30")
    await desk(two, "POST", "/plans", 201, code="GROWTH")
    actions = [e["action_code"] for e in (await two.client.get(f"{PLATFORM}/audit-events", headers=two.ops)).json()["data"]]
    assert {"FLAG_CREATED", "PLAN_DRAFTED"} <= set(actions)
    check = await desk(two, "POST", "/audit-events/verify-chain")
    assert check["intact"] and check["checked"] > 2, check
