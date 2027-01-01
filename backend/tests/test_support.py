"""M21: tickets and support access (AC-178 to AC-182). Support works only with the approval of the company."""
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
import uuid

import pyotp
import pytest_asyncio
from sqlalchemy import func, select

from app.core.support_mask import mask_phone, masked
from app.models.iam_mnu_prc import Notification
from app.models.platform import PlatformAuditEvent, PlatformUser, SupportFile, SupportGrant, SupportTicket
from app.models.rec_inv_pur_cnt_crm_dlv_rpt import AuditEvent
from app.platform_admin import save_platform_admin
from app.services.operations import control_checks
from app.services.support import response_due
from tests.staff import Team
from tests.test_companies import OWN_PASSWORD, PLATFORM, site, two  # noqa: F401


async def agent_of(two, email: str) -> dict:  # noqa: F811
    """A platform user with the support role, signed in with a second factor."""
    async with two.sessions() as db:
        await save_platform_admin(db, email, email.split("@")[0].title(), OWN_PASSWORD)
        user = (await db.execute(select(PlatformUser).where(PlatformUser.email == email))).scalar_one()
        user.role_code = "PSUP"
        await db.commit()
    first = (await two.client.post(f"{PLATFORM}/auth/login", json={"email": email, "password": OWN_PASSWORD})).json()["data"]
    done = await two.client.post(f"{PLATFORM}/auth/setup", json={"setup_token": first["setup_token"], "code": pyotp.TOTP(first["secret"]).now()})
    assert done.status_code == 200, done.text
    return {"Authorization": f"Bearer {done.json()['data']['access_token']}"}


@pytest_asyncio.fixture
async def desk(two):  # noqa: F811
    agent = await agent_of(two, "dara@operator.example")
    team = Team(two.client, two.owner["base"], two.owner["headers"])

    async def console(method: str, path: str, status: int = 200, refused: str | None = None, headers: dict | None = None, **body):
        r = await two.client.request(method, f"{PLATFORM}{path}", headers=headers or agent, json=body or None)
        assert r.status_code == status, f"{method} {path}: {r.status_code} {r.text}"
        if refused:
            assert r.json()["code"] == refused, r.text
        return r.json() if status >= 400 else r.json()["data"]

    return SimpleNamespace(two=two, team=team, agent=agent, console=console, sessions=two.sessions, client=two.client, base=two.owner["base"])


async def ticket_of(desk, severity: str = "high") -> dict:
    return await desk.team.post("/support/tickets", "owner", subject="Report is empty", body="Call me on 012 345 678", severity=severity, screen="/reports")


async def approved(desk, hours: float = 1) -> tuple[dict, dict]:
    ticket = await ticket_of(desk)
    asked = await desk.console("POST", f"/support/tickets/{ticket['id']}/access-requests", 201, reason="Look at the report", hours=hours)
    return ticket, await desk.team.post(f"/support/access-grants/{asked['grants'][0]['id']}/approve", "owner")


async def enter(desk, grant: dict) -> dict:
    started = await desk.console("POST", f"/support/access-grants/{grant['id']}/start")
    assert started["entry_url"].startswith("http://lotus.localhost/support-session#"), started["entry_url"]
    code = started["entry_url"].split("#")[1]
    opened = await desk.client.post(f"{desk.base}/support/sessions/open", json={"code": code})
    assert opened.status_code == 200, opened.text
    assert (await desk.client.post(f"{desk.base}/support/sessions/open", json={"code": code})).status_code == 401, "the code works once"
    return {"Authorization": f"Bearer {opened.json()['data']['access_token']}"}


async def test_nothing_without_approval(desk):
    """AC-179."""
    ticket = await ticket_of(desk)
    asked = (await desk.console("POST", f"/support/tickets/{ticket['id']}/access-requests", 201, reason="Look at the report", hours=1))["grants"][0]
    assert asked["status"] == "requested"
    await desk.console("POST", f"/support/access-grants/{asked['id']}/start", 403, "SUPPORT_NOT_APPROVED")
    await desk.console("POST", f"/support/tickets/{ticket['id']}/access-requests", 409, "DUPLICATE_REQUEST", reason="Again", hours=1)
    async with desk.sessions() as db:
        assert (await db.execute(select(func.count()).select_from(Notification).where(Notification.category == "support", Notification.href == "/help/access"))).scalar_one() == 1
    before = datetime.now(timezone.utc)
    answer = await desk.team.post(f"/support/access-grants/{asked['id']}/approve", "owner")
    shown = next(g for g in await desk.team.get("/support/access-grants", "owner") if g["id"] == asked["id"])
    assert (shown["agent_name"], shown["ticket_no"], answer["status"]) == ("Dara", ticket["doc_no"], "approved")
    end = datetime.fromisoformat(answer["expires_at"].replace("Z", "+00:00"))
    assert timedelta(minutes=59) < end - before < timedelta(minutes=61)
    other = await agent_of(desk.two, "vanna@operator.example")
    await desk.console("POST", f"/support/access-grants/{asked['id']}/start", 403, "SUPPORT_NOT_APPROVED", headers=other)


async def test_only_owner_or_administrator_decides(desk):
    ticket = await ticket_of(desk)
    asked = (await desk.console("POST", f"/support/tickets/{ticket['id']}/access-requests", 201, reason="Look", hours=1))["grants"][0]
    for role in ("LEAD", "CASH"):
        await desk.team.hire(role)
        await desk.team.refuse("POST", f"/support/access-grants/{asked['id']}/approve", role.lower(), 403, "PERMISSION_DENIED")
    await desk.team.post(f"/support/access-grants/{asked['id']}/reject", "owner")
    await desk.console("POST", f"/support/access-grants/{asked['id']}/start", 403, "SUPPORT_NOT_APPROVED")
    await desk.team.refuse("POST", f"/support/access-grants/{asked['id']}/approve", "owner", 409, "INVALID_STATE")


async def test_at_most_four_hours(desk):
    ticket = await ticket_of(desk)
    await desk.console("POST", f"/support/tickets/{ticket['id']}/access-requests", 422, "GRANT_TOO_LONG", reason="x", hours=4.5)
    # An administrator of the platform runs the desk but never looks into a company
    await desk.console("POST", f"/support/tickets/{ticket['id']}/access-requests", 403, headers=desk.two.ops, reason="x", hours=1)


async def test_access_only_looks_and_hides_contacts(desk):
    """AC-180."""
    _, grant = await approved(desk)
    h = await enter(desk, grant)
    me = (await desk.client.get(f"{desk.base}/auth/me", headers=h)).json()["data"]
    assert me["support"]["agent"] == "Dara" and me["support"]["expires_at"] and me["roles"] == ["SUPPORT"]
    assert not any(v for m in me["permissions"].values() for a, v in m.items() if a != "view")
    before = await desk.team.get("/outlets", "owner")
    for method, path, body in (("POST", "/outlets", {"code": "X", "name": "X"}), ("PATCH", f"/outlets/{before[0]['id']}", {"name": "Taken"}), ("PATCH", "/settings/profile", {"phone": "1"}), ("POST", "/auth/password", {}),
                               ("POST", f"/support/access-grants/{grant['id']}/approve", {})):
        r = await desk.client.request(method, f"{desk.base}{path}", headers=h, json=body)
        assert (r.status_code, r.json()["code"]) == (403, "SUPPORT_READ_ONLY"), (path, r.text)
    assert await desk.team.get("/outlets", "owner") == before
    await desk.team.call("PATCH", "/settings/profile", "owner", body={"legal_name": "Lotus", "phone": "012 345 678", "address": "House 7", "receipt_footer_en": "Bye", "tax_status": "not_registered"})
    seen = await desk.client.get(f"{desk.base}/settings/profile", headers=h)
    assert seen.json()["data"]["phone"] == "012 *** 678" and "House 7" not in seen.text
    words = await desk.client.get(f"{desk.base}/support/tickets/{grant['ticket_id']}", headers=h)
    assert "345" not in words.text and "012 *** 678" in words.text
    assert (await desk.client.get(f"{site('ictbmc')}/outlets", headers=h)).status_code == 401, "one company only"
    assert (await desk.client.get(f"{PLATFORM}/tenants", headers=h)).status_code == 401


async def test_access_ends_at_the_stated_time(desk):
    """AC-180: by the clock, by the client and by the agent."""
    _, grant = await approved(desk)
    h = await enter(desk, grant)
    look = lambda: desk.client.get(f"{desk.base}/outlets", headers=h)  # noqa: E731
    assert (await look()).status_code == 200
    async with desk.sessions() as db:
        (await db.execute(select(SupportGrant).where(SupportGrant.id == uuid.UUID(grant["id"])))).scalar_one().expires_at = datetime.now(timezone.utc) - timedelta(seconds=1)
        await db.commit()
    assert (await look()).json()["code"] == "SUPPORT_ENDED"
    assert (await desk.team.get(f"/support/access-grants/{grant['id']}", "owner"))["status"] == "expired"
    async with desk.sessions() as db:
        await control_checks(db, datetime.now(timezone.utc))
        await db.commit()
        assert (await db.execute(select(PlatformAuditEvent).where(PlatformAuditEvent.action_code == "SUPPORT_ACCESS_EXPIRED"))).scalar_one()

    _, second = await approved(desk)
    h = await enter(desk, second)
    await desk.team.post(f"/support/access-grants/{second['id']}/revoke", "owner")
    assert (await look()).json()["code"] == "SUPPORT_ENDED"

    _, third = await approved(desk)
    h = await enter(desk, third)
    assert (await desk.client.post(f"{desk.base}/support/sessions/end", headers=h)).status_code == 200
    assert (await look()).json()["code"] == "SUPPORT_ENDED"
    assert (await desk.client.post(f"{desk.base}/support/sessions/end", headers=desk.two.owner["headers"])).status_code == 401


async def test_the_company_sees_every_page(desk):
    """AC-181."""
    _, grant = await approved(desk)
    h = await enter(desk, grant)
    for page, path in (("/menu", "/menu-items"), ("/outlets", "/outlets"), ("/menu", "/variants")):
        await desk.client.get(f"{desk.base}{path}", headers=h | {"X-Page": page})
    await desk.client.post(f"{desk.base}/outlets", headers=h | {"X-Page": "/outlets"}, json={})
    await desk.client.post(f"{desk.base}/support/sessions/end", headers=h)
    entries = [g for g in await desk.team.get("/support/access-grants", "owner") if g["id"] == grant["id"]]
    assert len(entries) == 1
    seen = await desk.team.get(f"/support/access-grants/{grant['id']}", "owner")
    assert (seen["agent_name"], seen["reason"], seen["status"]) == ("Dara", "Look at the report", "ended") and seen["starts_at"] and seen["ended_at"]
    assert [p["page"] for p in seen["pages"] if not p["refused"]] == ["/menu", "/outlets"]
    assert sorted(seen["pages"][0]["requests"]) == ["GET /menu-items", "GET /variants"]
    assert [p["page"] for p in seen["pages"] if p["refused"]] == ["POST /outlets"]
    async with desk.sessions() as db:
        tid = uuid.UUID(desk.two.run["tenant_id"])
        actions = set((await db.execute(select(AuditEvent.action_code).where(AuditEvent.tenant_id == tid))).scalars())
        assert {"SUPPORT_ACCESS_APPROVED", "SUPPORT_ACCESS_STARTED", "SUPPORT_ACCESS_ENDED"} <= actions


async def test_ticket_runs_its_course(desk):
    """AC-182 and the states of section 13."""
    ticket = await ticket_of(desk, "critical")
    due = datetime.fromisoformat(ticket["first_response_due_at"].replace("Z", "+00:00")) - datetime.fromisoformat(ticket["created_at"].replace("Z", "+00:00"))
    assert due == timedelta(hours=1)
    queue = await desk.console("GET", "/support/tickets")
    assert (queue[0]["company"], queue[0]["severity"], queue[0]["plan_code"]) == ("Lotus Coffee", "critical", "STARTER")
    url = f"/support/tickets/{ticket['id']}"
    assert (await desk.console("POST", f"{url}/assign"))["status"] == "in_progress"
    asked = await desk.console("POST", f"{url}/reply", body="Which day?", wait_for_client=True)
    assert asked["status"] == "waiting_client" and asked["first_responded_at"]
    assert (await desk.team.post(f"{url}/reply", "owner", body="Monday"))["status"] == "in_progress"
    await desk.console("POST", f"{url}/close", 409, "INVALID_STATE")
    assert (await desk.console("POST", f"{url}/resolve", body="Fixed"))["status"] == "resolved"
    assert (await desk.team.post(f"{url}/reopen", "owner", body="Not yet"))["status"] == "in_progress"
    await desk.console("POST", f"{url}/resolve", body="Now it is")
    assert (await desk.console("POST", f"{url}/close"))["status"] == "closed"
    await desk.team.refuse("POST", f"{url}/reply", "owner", 409, "INVALID_STATE", body="Thanks")
    assert [m["from_support"] for m in (await desk.team.get(url, "owner"))["messages"]] == [False, True, False, True, False, True]


async def test_missed_target_is_told_once(desk):
    ticket = await ticket_of(desk, "critical")
    async with desk.sessions() as db:
        (await db.execute(select(SupportTicket).where(SupportTicket.id == uuid.UUID(ticket["id"])))).scalar_one().first_response_due_at = datetime.now(timezone.utc) - timedelta(minutes=1)
        await db.commit()
        for _ in range(2):
            await control_checks(db, datetime.now(timezone.utc))
            await db.commit()
        assert (await db.execute(select(func.count()).select_from(PlatformAuditEvent).where(PlatformAuditEvent.action_code == "TICKET_TARGET_MISSED"))).scalar_one() == 1
    assert (await desk.console("GET", "/support/tickets"))[0]["missed"]
    r = await desk.client.get(f"{PLATFORM}/tenant-health", headers=desk.agent)
    assert r.json()["meta"]["missed_tickets"] == 1


async def test_tickets_stay_in_their_company(desk):
    ticket = await ticket_of(desk)
    login = (await desk.client.post(f"{site('ictbmc')}/auth/login", json={"login_name": "admin", "password": "Admin@2026!"})).json()["data"]
    h = {"Authorization": f"Bearer {login['access_token']}"}
    assert (await desk.client.get(f"{site('ictbmc')}/support/tickets/{ticket['id']}", headers=h)).status_code == 404
    assert (await desk.client.get(f"{site('ictbmc')}/support/tickets", headers=h)).json()["data"] == []


def test_response_targets_skip_the_weekend():
    friday = datetime(2027, 1, 1, 9, tzinfo=timezone.utc)
    assert response_due("high", friday, "Asia/Phnom_Penh") == friday + timedelta(hours=4)
    assert response_due("normal", friday, "Asia/Phnom_Penh").date().isoformat() == "2027-01-04"
    assert response_due("low", friday, "Asia/Phnom_Penh").date().isoformat() == "2027-01-06"


def test_masking():
    assert mask_phone("012 345 678") == "012 *** 678"
    assert mask_phone("+85512345678") == "+855 *** 678"
    record = {"phone": "012345678", "email": "guest@mail.example", "address": "St. 63", "note": "call 093 555 1234 or a@b.example", "total": "12.50", "doc_no": "ORD-000012345", "at": "2027-01-01T10:00:00", "id": str(uuid.uuid4()),
              "meta": {"delivery_meta": {"phone": "012"}}, "count": 12345678}
    out = masked(record)
    assert out["phone"] == "012 *** 678" and out["email"] == "g***@mail.example" and out["address"] == "***" and out["meta"]["delivery_meta"] == "***"
    assert "555" not in out["note"] and "a@b" not in out["note"]
    for untouched in ("total", "doc_no", "at", "id", "count"):
        assert out[untouched] == record[untouched]


PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 64


async def test_files_of_a_ticket(desk):
    """FR-182: both sides add a picture or PDF and open it; nobody else does."""
    ticket = await ticket_of(desk)
    owner = desk.team.headers["owner"]

    async def upload(url: str, headers: dict, name: str = "screen.png", content: bytes = PNG):
        return await desk.client.post(url, headers=headers, files={"file": (name, content)})

    mine = f"{desk.base}/support/tickets/{ticket['id']}/files"
    assert (await upload(mine, owner, "a.exe")).json()["code"] == "ERR_UNSUPPORTED_FILE_TYPE"
    assert (await upload(mine, owner, "a.pdf")).json()["code"] == "ERR_INVALID_FILE_SIGNATURE"
    assert (await upload(mine, owner, content=PNG + b"0" * 5 * 1024 * 1024)).status_code == 413
    done = await upload(mine, owner, "C:\\photos\\screen.png")
    assert done.status_code == 201, done.text
    sent = done.json()["data"]["messages"][-1]
    assert sent["files"][0]["filename"] == "screen.png" and not sent["from_support"]
    answered = await upload(f"{PLATFORM}/support/tickets/{ticket['id']}/files", desk.agent)
    assert answered.status_code == 201 and answered.json()["data"]["messages"][-1]["from_support"]
    file_id = sent["files"][0]["id"]
    for url, headers in ((f"{desk.base}/support/files/{file_id}", owner), (f"{PLATFORM}/support/files/{file_id}", desk.agent)):
        opened = await desk.client.get(url, headers=headers)
        assert opened.content == PNG and opened.headers["content-type"] == "image/png" and opened.headers["x-content-type-options"] == "nosniff"
    login = await desk.client.post(f"{site('ictbmc')}/auth/quick-login", json={"login_name": "admin"})
    if login.status_code == 200:
        stranger = {"Authorization": f"Bearer {login.json()['data']['access_token']}"}
        assert (await desk.client.get(f"{site('ictbmc')}/support/files/{file_id}", headers=stranger)).status_code == 404
    async with desk.sessions() as db:
        assert (await db.execute(select(SupportFile.object_key))).scalars().first().startswith(f"{desk.two.run['tenant_id']}/support/")
    await desk.console("POST", f"/support/tickets/{ticket['id']}/resolve", body="Fixed")
    assert (await upload(mine, owner)).json()["code"] == "INVALID_STATE"
