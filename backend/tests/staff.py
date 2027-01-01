"""The people of a company that the console made. Everything they do goes through the API, like in real life."""
from typing import Any

import pyotp

from tests.test_companies import OWN_PASSWORD

STAFF_PASSWORD = "mekong-boat-2027"


class Team:
    def __init__(self, client: Any, base: str, owner: dict) -> None:
        self.client, self.base = client, base
        self.headers = {"owner": owner}

    async def hire(self, role: str, name: str = "") -> str:
        """The owner makes the account; the person chooses an own password at the first sign-in."""
        name = name or role.lower()
        outlet = (await self.get("/outlets", "owner"))[0]["id"]
        await self.post("/users", "owner", login_name=name, full_name=name.title(), password=OWN_PASSWORD, outlet_id=outlet, role_code=role)
        r = await self.client.post(f"{self.base}/auth/login", json={"login_name": name, "password": OWN_PASSWORD})
        done = await self.client.post(f"{self.base}/auth/first-password", json={"change_token": r.json()["data"]["change_token"], "new_password": STAFF_PASSWORD})
        assert done.status_code == 200, done.text
        self.headers[name] = {"Authorization": f"Bearer {done.json()['data']['access_token']}"}
        if role in {"OWN", "ADM", "FIN"}:
            secret = (await self.post("/auth/2fa/setup", name))["secret"]
            self.headers[name] = {"Authorization": f"Bearer {(await self.post('/auth/2fa/enable', name, code=pyotp.TOTP(secret).now()))['access_token']}"}
        return name

    async def call(self, method: str, path: str, who: str, status: int | None = None, refused: str | None = None, body: dict | None = None) -> Any:
        r = await self.client.request(method, f"{self.base}{path}", headers=self.headers[who], json=body)
        assert r.status_code == status if status else r.status_code < 300, f"{method} {path} as {who}: {r.status_code} {r.text}"
        if refused:
            assert r.json()["code"] == refused, r.text
        return r.json() if r.status_code >= 400 else r.json().get("items", r.json().get("data"))

    async def get(self, path: str, who: str) -> Any:
        return await self.call("GET", path, who)

    async def post(self, path: str, who: str, **body: Any) -> Any:
        return await self.call("POST", path, who, body=body)

    async def refuse(self, method: str, path: str, who: str, status: int, code: str, **body: Any) -> Any:
        return await self.call(method, path, who, status, code, body)
