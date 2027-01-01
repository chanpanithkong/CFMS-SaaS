"""
FR-180: what a support agent sees. Every answer to a support session passes here, whichever endpoint made it:
telephone numbers, e-mail and postal addresses are shortened, and files are refused because nobody can shorten those.
"""
import json
import re
from typing import Any

from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.core import metrics

_PHONE_KEYS = {"phone", "contact_phone", "recipient_phone", "mobile", "telephone"}
_EMAIL_KEYS = {"email", "owner_email"}
_HIDDEN_KEYS = {"address", "delivery_address", "recipient_ref", "guest_note", "delivery_meta", "ip_address", "contact", "contact_name"}
# Numbers in free text: +855 or 0, then 8 or 9 digits, however they are grouped
_PHONE = re.compile(r"(?<![\w.,-])(?:\+?855[ -]?|0)\d{1,2}(?:[ -]?\d){6,7}(?![\w-])")
_EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")


def mask_phone(value: str) -> str:
    """012 345 678 becomes 012 *** 678."""
    digits = re.sub(r"\D", "", value)
    if len(digits) < 6:
        return "***" if digits else value
    return f"{'+' if value.strip().startswith('+') else ''}{digits[:3]} *** {digits[-3:]}"


def mask_email(value: str) -> str:
    name, _, domain = value.partition("@")
    return f"{name[:1]}***@{domain}" if domain else "***"


def _text(value: str) -> str:
    if "@" in value:
        value = _EMAIL.sub(lambda m: mask_email(m.group()), value)
    return _PHONE.sub(lambda m: mask_phone(m.group()), value) if any(c.isdigit() for c in value) else value


def masked(value: Any, key: str = "") -> Any:
    if isinstance(value, dict):
        return "***" if key in _HIDDEN_KEYS and value else {k: masked(v, k) for k, v in value.items()}
    if isinstance(value, list):
        return "***" if key in _HIDDEN_KEYS and value else [masked(v, key) for v in value]
    if not isinstance(value, str) or not value:
        return value
    if key in _HIDDEN_KEYS:
        return "***"
    if key in _PHONE_KEYS:
        return mask_phone(value)
    if key in _EMAIL_KEYS:
        return mask_email(value)
    return _text(value)


class CompanyResponses:
    """Shortens the answers of support sessions, and counts every request of a company."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        state = scope.setdefault("state", {})
        start: Message | None = None
        parts: list[bytes] = []
        status = 500

        async def forward(message: Message) -> None:
            nonlocal start, status
            if message["type"] == "http.response.start":
                status = message["status"]
                if state.get("support"):
                    start = message
                    return
            elif start is not None and message["type"] == "http.response.body":
                parts.append(message.get("body", b""))
                if not message.get("more_body"):
                    await self._answer(start, b"".join(parts), send)
                return
            await send(message)

        try:
            await self.app(scope, receive, forward)
        finally:
            if state.get("tenant_id"):
                metrics.count(state["tenant_id"], status >= 500)

    @staticmethod
    async def _answer(start: Message, body: bytes, send: Send) -> None:
        headers = [(k, v) for k, v in start["headers"] if k.lower() not in (b"content-length", b"content-disposition")]
        kind = next((v for k, v in headers if k.lower() == b"content-type"), b"")
        status = start["status"]
        if kind.startswith(b"application/json"):
            body = json.dumps(masked(json.loads(body)), ensure_ascii=False).encode()
        elif not kind.startswith(b"image/"):
            status, message = 403, "Files cannot be opened during support access."
            headers = [(b"content-type", b"application/json")]
            body = json.dumps({"ok": False, "code": "SUPPORT_READ_ONLY", "detail": message, "error": {"code": "SUPPORT_READ_ONLY", "message": message}}).encode()
        await send({**start, "status": status, "headers": [*headers, (b"content-length", str(len(body)).encode())]})
        await send({"type": "http.response.body", "body": body})
