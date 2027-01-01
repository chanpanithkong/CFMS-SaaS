"""SaaS SRS phase 1: two companies on one installation. PostgreSQL itself is checked in test_postgres_isolation.py."""
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
import uuid

import pyotp
import pytest
import pytest_asyncio
from sqlalchemy import select

from app.core import security
from app.core.config import Settings, settings
from app.core.tenancy import enter_tenant
from app.models.iam_mnu_prc import MenuItem, Outlet, Tenant, User
from app.models.platform import LifecycleEvent, PlatformAuditEvent, ProvisioningRun, StaffInvitation, TenantDomain
from app.models.rec_inv_pur_cnt_crm_dlv_rpt import AuditEvent
from app.platform_admin import save_platform_admin
from app.services import provisioning
from app.services.company import change_status, next_cutoff

PLATFORM = "http://platform.localhost/api/v1/platform"
OWN_PASSWORD = "lotus-river-2027"
ORDER = {
    "operation_key": "order-form-001", "company_name": "Lotus Coffee", "workspace_address": "lotus", "owner_email": "owner@lotus.example",
    "outlet_code": "BKK", "outlet_name": "Lotus BKK", "plan_code": "STARTER",
}


def site(name: str) -> str:
    return f"http://{name}.localhost/api/v1"


async def console(client, sessions, email: str = "ops@operator.example") -> dict:
    """A platform administrator who is signed in with a second factor."""
    async with sessions() as db:
        await save_platform_admin(db, email, "Operator One", OWN_PASSWORD)
    first = (await client.post(f"{PLATFORM}/auth/login", json={"email": email, "password": OWN_PASSWORD})).json()["data"]
    assert first["setup_required"] and "access_token" not in first
    done = await client.post(f"{PLATFORM}/auth/setup", json={"setup_token": first["setup_token"], "code": pyotp.TOTP(first["secret"]).now()})
    assert done.status_code == 200, done.text
    return {"Authorization": f"Bearer {done.json()['data']['access_token']}"}


async def new_company(client, headers: dict, **changes) -> dict:
    r = await client.post(f"{PLATFORM}/provisioning-runs", json=ORDER | changes, headers=headers)
    assert r.status_code == 201, r.text
    return r.json()["data"]


async def owner_of(client, run: dict, login_name: str = "owner") -> dict:
    """Accepts the invitation and sets up the authenticator app."""
    base = run["invitation_url"].split("/invitation#")[0] + "/api/v1"
    token = run["invitation_url"].split("#")[1]
    r = await client.post(f"{base}/security/invitations/accept", json={"token": token, "full_name": "Sok Dara", "login_name": login_name, "password": OWN_PASSWORD})
    assert r.status_code == 200, r.text
    h = {"Authorization": f"Bearer {r.json()['data']['access_token']}"}
    secret = (await client.post(f"{base}/auth/2fa/setup", headers=h)).json()["data"]["secret"]
    enabled = await client.post(f"{base}/auth/2fa/enable", headers=h, json={"code": pyotp.TOTP(secret).now()})
    assert enabled.status_code == 200, enabled.text
    return {"base": base, "headers": {"Authorization": f"Bearer {enabled.json()['data']['access_token']}"}, "user": r.json()["data"]["user"]}


@pytest_asyncio.fixture
async def two(client_and_db):
    client, sessions = client_and_db
    ops = await console(client, sessions)
    run = await new_company(client, ops)
    return SimpleNamespace(client=client, sessions=sessions, ops=ops, run=run, owner=await owner_of(client, run))


async def test_unknown_addresses_get_one_neutral_answer(client_and_db):
    client, _ = client_and_db
    answers = [await client.post(f"http://{h}/api/v1/workspace-lookup/lookup") for h in ("nobody.localhost", "localhost", "platform.localhost", "10.0.0.5", "ictbmc.localhost.evil.example")]
    assert {r.status_code for r in answers} == {404}
    assert {(r.json()["code"], r.json()["detail"]["message"] if isinstance(r.json()["detail"], dict) else r.json()["detail"]) for r in answers} == {
        ("WORKSPACE_NOT_FOUND", "There is no page at this address. Check the address with your manager.")
    }
    assert (await client.post(f"{site('ictbmc')}/workspace-lookup/lookup")).json()["data"]["name"].startswith("ICT BMC")


async def test_platform_console_exists_only_at_its_own_address(two):
    assert (await two.client.post(f"{site('lotus')}/platform/auth/login", json={"email": "x", "password": "y"})).status_code == 404
    assert (await two.client.get(f"{PLATFORM}/tenants", headers=two.owner["headers"])).status_code == 401, "a company sign-in is nothing here"
    assert (await two.client.get(f"{site('lotus')}/auth/me", headers=two.ops)).status_code == 401, "a platform sign-in is nothing in a company"


async def test_new_workspace_is_complete_and_empty(two):
    """BR-TEN-01, BR-TEN-02, AC: no vendor data appears in a new workspace."""
    assert two.run["status"] == "completed" and all(s["done"] for s in two.run["steps"]) and len(two.run["steps"]) == 7
    get = lambda path: two.client.get(f"{two.owner['base']}{path}", headers=two.owner["headers"])  # noqa: E731
    profile = (await get("/settings/profile")).json()["data"]
    assert profile["name"] == "Lotus Coffee"
    for field in ("legal_name", "name_km", "tax_id", "phone", "email", "address", "receipt_footer_en", "receipt_footer_km", "tax_status"):
        assert profile[field] == "", field
    assert [o["code"] for o in (await get("/outlets")).json()["data"]] == ["BKK"]
    assert (await get("/menu-items")).json()["data"] == []
    assert [u["login_name"] for u in (await get("/users")).json()["data"]] == ["owner"]
    current = (await get("/workspace/current")).json()["data"]
    assert current["status"] == "trial" and current["live_at"] is None and "tax_status" in current["missing_profile_fields"]
    async with two.sessions() as db:
        for table in reversed(MenuItem.metadata.sorted_tables):
            if "tenant_id" not in table.c or table.name in ("tenant_domains",):
                continue
            for row in (await db.execute(select(table).where(table.c.tenant_id == uuid.UUID(two.run["tenant_id"])))).all():
                assert "ictbmc" not in str(tuple(row)).lower().replace(" ", ""), (table.name, row)


async def test_token_of_one_company_is_refused_at_the_other(two):
    """FR-169: 401 and a security event at the company that was asked."""
    r = await two.client.get(f"{site('ictbmc')}/outlets", headers=two.owner["headers"])
    assert r.status_code == 401
    assert "lotus" not in r.text.lower()
    async with two.sessions() as db:
        event = (await db.execute(select(AuditEvent).where(AuditEvent.action_code == "TOKEN_OF_OTHER_WORKSPACE"))).scalar_one()
        assert event.tenant_id != uuid.UUID(two.run["tenant_id"])


async def test_refresh_and_invitation_work_only_at_their_own_company(two):
    login = (await two.client.post(f"{site('ictbmc')}/auth/login", json={"login_name": "admin", "password": security.DEMO_PASSWORD})).json()["data"]
    assert (await two.client.post(f"{site('lotus')}/auth/refresh", json={"refresh_token": login["refresh_token"]})).status_code == 401
    assert (await two.client.post(f"{site('ictbmc')}/auth/refresh", json={"refresh_token": login["refresh_token"]})).status_code == 200
    other = await new_company(two.client, two.ops, operation_key="k2", workspace_address="jasmine", company_name="Jasmine")
    token = other["invitation_url"].split("#")[1]
    assert (await two.client.post(f"{site('lotus')}/security/invitations/check", json={"token": token})).status_code == 404
    assert (await two.client.post(f"{site('jasmine')}/security/invitations/check", json={"token": token})).json()["data"]["company"] == "Jasmine"


async def test_records_of_another_company_are_not_found(two):
    """BR-TEN-05: the id is right, the company is not."""
    async with two.sessions() as db:
        demo = (await db.execute(select(Tenant).where(Tenant.code == "ICTBMC"))).scalar_one()
        ids = {m: (await db.execute(select(m.id).where(m.tenant_id == demo.id).limit(1))).scalar_one() for m in (Outlet, User, MenuItem)}
    call = lambda method, path, **kw: two.client.request(method, f"{two.owner['base']}{path}", headers=two.owner["headers"], **kw)  # noqa: E731
    for method, path, body in (
        ("GET", f"/outlets/{ids[Outlet]}", None), ("PATCH", f"/outlets/{ids[Outlet]}", {"name": "Taken"}), ("GET", f"/users/{ids[User]}", None),
        ("PATCH", f"/users/{ids[User]}", {"full_name": "Taken"}), ("GET", f"/menu-items/{ids[MenuItem]}", None),
    ):
        r = await call(method, path, json=body)
        assert r.status_code == 404 and r.json()["code"] == "NOT_FOUND", (method, path, r.text)
    # Nor may a role point to the outlet of another company
    r = await call("POST", "/grants", json={"user_id": two.owner["user"]["id"], "outlet_id": str(ids[Outlet]), "role_code": "CASH"})
    assert r.status_code == 404, r.text


async def test_background_work_needs_a_company(two):
    from app.services.housekeeping import run_checks

    async with two.sessions() as db:
        with pytest.raises(RuntimeError, match="no company"):
            await run_checks(db)
    async with two.sessions() as db:
        await enter_tenant(db, uuid.UUID(two.run["tenant_id"]))
        assert [o.code for o in (await db.execute(select(Outlet))).scalars()] == ["BKK"]


async def test_owner_without_second_factor_reaches_only_the_enrolment(client_and_db):
    """AC-172"""
    client, sessions = client_and_db
    run = await new_company(client, await console(client, sessions))
    token = run["invitation_url"].split("#")[1]
    weak = {"token": token, "full_name": "Sok Dara", "login_name": "owner", "password": "short-1"}
    assert (await client.post(f"{site('lotus')}/security/invitations/accept", json=weak)).json()["code"] == "WEAK_PASSWORD"
    done = await client.post(f"{site('lotus')}/security/invitations/accept", json=weak | {"password": OWN_PASSWORD})
    h = {"Authorization": f"Bearer {done.json()['data']['access_token']}"}
    refused = await client.get(f"{site('lotus')}/outlets", headers=h)
    assert refused.status_code == 403 and refused.json()["code"] == "MFA_ENROLMENT_REQUIRED"
    assert (await client.get(f"{site('lotus')}/auth/me", headers=h)).status_code == 200
    again = await client.post(f"{site('lotus')}/security/invitations/accept", json=weak | {"password": OWN_PASSWORD, "login_name": "second"})
    assert again.status_code == 404, "an invitation works once"


async def test_sign_in_failures_do_not_tell_whether_the_account_exists(two):
    """FR-170, SEC-37"""
    answers = [await two.client.post(f"{site('lotus')}/auth/login", json={"login_name": n, "password": "wrong-password-1"}) for n in ["nobody"] + ["owner"] * 10]
    locked = await two.client.post(f"{site('lotus')}/auth/login", json={"login_name": "owner", "password": OWN_PASSWORD})
    assert {(r.status_code, r.json()["code"], str(r.json()["detail"]).split("correlation_id")[0]) for r in [*answers, locked]} == {(401, "INVALID_CREDENTIALS", str(locked.json()["detail"]).split("correlation_id")[0])}


async def test_same_order_twice_makes_one_company(two):
    """BR-TEN-01 and the address rules (VR-01, BR-TEN-04)"""
    again = await new_company(two.client, two.ops)
    assert again["id"] == two.run["id"] and again["invitation_url"] is None
    post = lambda **kw: two.client.post(f"{PLATFORM}/provisioning-runs", json=ORDER | kw, headers=two.ops)  # noqa: E731
    assert (await post(company_name="Another")).json()["code"] == "IDEMPOTENCY_CONFLICT"
    assert (await post(operation_key="k3", company_code="L3")).json()["code"] == "WORKSPACE_ADDRESS_TAKEN"
    for bad in ("ab", "-lotus", "lotus-", "Lo tus", "x" * 41, "lotus.x"):
        assert (await post(operation_key="k4", workspace_address=bad)).json()["code"] == "WORKSPACE_ADDRESS_INVALID", bad
    for reserved in ("admin", "api", "www", "platform"):
        assert (await post(operation_key="k5", workspace_address=reserved)).json()["code"] == "WORKSPACE_ADDRESS_RESERVED"


async def test_failed_run_goes_on_where_it_stopped(client_and_db, monkeypatch):
    client, sessions = client_and_db
    ops = await console(client, sessions)
    real = provisioning._run_step

    async def broken(db, run, actor_id):
        if run.current_step == "owner":
            raise ConnectionError("test")
        return await real(db, run, actor_id)

    monkeypatch.setattr(provisioning, "_run_step", broken)
    run = await new_company(client, ops)
    assert (run["status"], run["current_step"], run["last_error_code"], run["invitation_url"]) == ("failed", "owner", "ConnectionError", None)
    assert (await client.post(f"{site('lotus')}/workspace-lookup/lookup")).status_code == 404, "a half created workspace is closed"
    monkeypatch.setattr(provisioning, "_run_step", real)
    done = (await client.post(f"{PLATFORM}/provisioning-runs/{run['id']}/retry", headers=ops)).json()["data"]
    assert done["status"] == "completed" and done["attempt_count"] == 2 and done["invitation_url"]
    async with sessions() as db:
        assert len((await db.execute(select(Outlet).where(Outlet.tenant_id == uuid.UUID(done["tenant_id"])))).scalars().all()) == 1
        stored = (await db.execute(select(StaffInvitation))).scalar_one()
        assert stored.token_hash not in done["invitation_url"]
        assert done["invitation_url"].split("#")[1] not in str((await db.execute(select(ProvisioningRun.request))).all())


async def test_no_receipt_before_the_profile_is_complete(api):
    """VR-02 / FR-139: refused before the money is taken."""
    order = await api.sandwich_order()
    check = await api.check(order)
    async with api.sessions() as db:
        tenant = (await db.execute(select(Tenant).where(Tenant.code == "ICTBMC"))).scalar_one()
        tenant.phone = ""
        await db.commit()
    body = await api.refuse("POST", "/tenders", 409, "PROFILE_INCOMPLETE", "cashier", {"check_id": check["id"], "method": "cash", "currency": "USD", "received": 50, "auto_post": True})
    assert "phone" in str(body)
    async with api.sessions() as db:
        (await db.execute(select(Tenant).where(Tenant.code == "ICTBMC"))).scalar_one().phone = "012 000 000"
        await db.commit()
    await api.cash(check["id"], check["balance_due"])


async def test_profile_and_go_live(two):
    call = lambda method, path, **kw: two.client.request(method, f"{two.owner['base']}{path}", headers=two.owner["headers"], **kw)  # noqa: E731
    tasks = (await call("GET", "/workspace/onboarding-tasks")).json()["data"]
    assert [t["task_code"] for t in tasks] == ["company_profile", "first_menu", "pair_terminal", "test_order", "first_close"]
    first = tasks[0]
    assert (await call("POST", f"/workspace/onboarding-tasks/{first['id']}/complete")).json()["code"] == "TASK_NOT_DONE"
    assert (await call("POST", "/workspace/go-live")).json()["code"] == "ONBOARDING_INCOMPLETE"
    filled = {"legal_name": "Lotus Coffee Co., Ltd.", "phone": "012 000 111", "address": "Phnom Penh", "receipt_footer_en": "Thank you", "tax_status": "not_registered"}
    r = await call("PATCH", "/settings/profile", json=filled)
    assert r.status_code == 200, r.text
    assert (await call("PATCH", "/settings/profile", json={"phone": ""})).json()["code"] == "PROFILE_INCOMPLETE"
    assert (await call("PATCH", "/settings/profile", json={"require_admin_2fa": False})).json()["code"] == "SECURITY_MINIMUM"
    assert (await call("POST", f"/workspace/onboarding-tasks/{first['id']}/complete")).status_code == 200


async def test_suspension_waits_for_the_end_of_the_day(two):
    """FR-143 / BR-TEN-03: decided at 19:30, in effect at 04:00."""
    evening = datetime(2027, 3, 1, 12, 30, tzinfo=timezone.utc)
    assert next_cutoff(evening, "Asia/Phnom_Penh", "04:00") == datetime(2027, 3, 1, 21, 0, tzinfo=timezone.utc)
    url = f"{PLATFORM}/tenants/{two.run['tenant_id']}"
    version = (await two.client.get(url, headers=two.ops)).json()["data"]["row_version"]
    assert (await two.client.post(f"{url}/suspend", headers=two.ops, json={"row_version": version})).json()["code"] == "REASON_REQUIRED"
    assert (await two.client.post(f"{url}/suspend", headers=two.ops, json={"row_version": version + 9, "reason": "payment"})).json()["code"] == "STALE_VERSION"
    planned = (await two.client.post(f"{url}/suspend", headers=two.ops, json={"row_version": version, "reason": "payment"})).json()["data"]
    assert planned["status"] == "trial" and planned["planned_status"] == "suspended"
    work = lambda: two.client.get(f"{two.owner['base']}/outlets", headers=two.owner["headers"])  # noqa: E731
    assert (await work()).status_code == 200
    async with two.sessions() as db:
        tenant = (await db.execute(select(Tenant).where(Tenant.id == uuid.UUID(two.run["tenant_id"])))).scalar_one()
        tenant.pending_effective_at = datetime.now(timezone.utc) - timedelta(seconds=1)
        await db.commit()
    # The owner still looks at the data and pays (BR-SUB-05); nothing can be changed
    assert (await work()).status_code == 200
    change = await two.client.patch(f"{two.owner['base']}/settings/profile", headers=two.owner["headers"], json={"phone": "1"})
    assert change.status_code == 403 and change.json()["code"] == "WORKSPACE_SUSPENDED"
    assert (await two.client.get(f"{site('ictbmc')}/auth/quick-login")).status_code == 200, "the other company goes on"
    back = await two.client.post(f"{url}/reactivate", headers=two.ops, json={"row_version": planned["row_version"], "reason": "payment"})
    assert back.status_code == 200, back.text
    assert (await work()).status_code == 200
    history = (await two.client.get(f"{url}/history", headers=two.ops)).json()["data"]
    assert [h["to_status"] for h in history] == ["active", "suspended", "trial", "provisioning"]


async def test_status_moves_only_along_the_allowed_ways(two):
    """FR-142; a restricted company sells on, its settings are read-only."""
    url = f"{PLATFORM}/tenants/{two.run['tenant_id']}"
    version = (await two.client.get(url, headers=two.ops)).json()["data"]["row_version"]
    r = await two.client.post(f"{url}/restrict", headers=two.ops, json={"row_version": version, "reason": "payment"})
    assert r.status_code == 409 and r.json()["code"] == "INVALID_STATE"
    async with two.sessions() as db:
        tenant = (await db.execute(select(Tenant).where(Tenant.id == uuid.UUID(two.run["tenant_id"])))).scalar_one()
        await change_status(db, tenant, "active", "client_request")
        await change_status(db, tenant, "past_due", "payment")
        await change_status(db, tenant, "restricted", "payment")
        tenant.pending_effective_at = datetime.now(timezone.utc) - timedelta(seconds=1)
        await db.commit()
    call = lambda method, path, **kw: two.client.request(method, f"{two.owner['base']}{path}", headers=two.owner["headers"], **kw)  # noqa: E731
    assert (await call("GET", "/outlets")).status_code == 200
    assert (await call("PATCH", "/settings/profile", json={"phone": "1"})).json()["code"] == "WORKSPACE_RESTRICTED"


async def test_closed_address_rests_for_a_year(two):
    async with two.sessions() as db:
        tenant = (await db.execute(select(Tenant).where(Tenant.id == uuid.UUID(two.run["tenant_id"])))).scalar_one()
        await change_status(db, tenant, "active", "client_request")
        await change_status(db, tenant, "closing", "client_request")
        # The last trading day ends first
        tenant.pending_effective_at = datetime.now(timezone.utc) - timedelta(seconds=1)
        await change_status(db, tenant, "closed", "client_request")
        await db.commit()
    assert (await two.client.post(f"{site('lotus')}/workspace-lookup/lookup")).status_code == 404
    body = ORDER | {"operation_key": "k9", "company_code": "NEW1"}
    assert (await two.client.post(f"{PLATFORM}/provisioning-runs", json=body, headers=two.ops)).json()["code"] == "WORKSPACE_ADDRESS_TAKEN"
    async with two.sessions() as db:
        domain = (await db.execute(select(TenantDomain).where(TenantDomain.hostname == "lotus.localhost"))).scalar_one()
        domain.released_at -= timedelta(days=366)
        await db.commit()
    assert (await two.client.post(f"{PLATFORM}/provisioning-runs", json=body, headers=two.ops)).json()["data"]["status"] == "completed"


async def test_platform_roles_and_audit_chain(two):
    """FR-178, FR-186"""
    made = (await two.client.post(f"{PLATFORM}/users", headers=two.ops, json={"email": "fin@operator.example", "full_name": "Fin", "role_code": "PFIN"})).json()["data"]
    assert (await two.client.post(f"{PLATFORM}/users", headers=two.ops, json={"email": "x@operator.example", "full_name": "X", "role_code": "OWN"})).json()["code"] == "INVALID_ROLE"
    first = (await two.client.post(f"{PLATFORM}/auth/login", json={"email": made["email"], "password": made["temporary_password"]})).json()["data"]
    assert first["needs_password"]
    done = await two.client.post(f"{PLATFORM}/auth/setup", json={"setup_token": first["setup_token"], "code": pyotp.TOTP(first["secret"]).now(), "new_password": "another-word-77"})
    fin = {"Authorization": f"Bearer {done.json()['data']['access_token']}"}
    assert (await two.client.get(f"{PLATFORM}/tenants", headers=fin)).status_code == 200
    assert (await two.client.post(f"{PLATFORM}/provisioning-runs", headers=fin, json=ORDER)).status_code == 403
    r = await two.client.post(f"{PLATFORM}/grants", headers=two.ops, json={"role_code": "PADM"})
    assert r.status_code == 404
    r = await two.client.post(f"{two.owner['base']}/users", headers=two.owner["headers"], json={"login_name": "p", "full_name": "P", "password": OWN_PASSWORD, "role_code": "PADM"})
    assert r.status_code == 422, r.text

    check = lambda: two.client.post(f"{PLATFORM}/audit-events/verify-chain", headers=two.ops)  # noqa: E731
    assert (await check()).json()["data"]["intact"]
    async with two.sessions() as db:
        row = (await db.execute(select(PlatformAuditEvent).where(PlatformAuditEvent.seq == 3))).scalar_one()
        row.detail = {"changed": True}
        await db.commit()
    assert (await check()).json()["data"] == {"checked": 3, "intact": False, "first_broken_seq": 3}


async def test_only_an_owner_appoints_an_owner(api):
    who = (await api.login("admin"))["user"]["id"]
    body = await api.call("POST", "/grants", status=403, json={"user_id": who, "outlet_id": api.outlet, "role_code": "OWN"})
    assert body["code"] == "OWNER_ROLE"


def test_demo_data_is_refused_on_a_shared_production_server():
    ready = {"JWT_SECRET_KEY": "j" * 40, "ALLOW_DEMO_LOGINS": False, "QUICK_LOGIN": False}
    with pytest.raises(ValueError, match="BR-TEN-02"):
        Settings(**ready, DEMO_DATA=True)
    with pytest.raises(ValueError, match="SEC-36"):
        Settings(**ready, PLATFORM_JWT_SECRET_KEY="j" * 40)


async def test_dedicated_server_opens_its_company_at_every_address(client_and_db, monkeypatch):
    client, _ = client_and_db
    monkeypatch.setattr(settings, "DEPLOYMENT_MODE", "dedicated")
    monkeypatch.setattr(settings, "DEDICATED_WORKSPACE", "ICTBMC")
    assert (await client.post("http://192.168.1.20:8443/api/v1/workspace-lookup/lookup")).status_code == 200


async def test_every_provisioned_status_has_one_event(two):
    async with two.sessions() as db:
        events = (await db.execute(select(LifecycleEvent).where(LifecycleEvent.tenant_id == uuid.UUID(two.run["tenant_id"])))).scalars().all()
    assert sorted(e.to_status for e in events) == ["provisioning", "trial"]
