from datetime import datetime, timedelta, timezone
import hashlib
import secrets
from typing import Any
import bcrypt
from jose import JWTError, jwt
import pyotp
from app.core.config import settings


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


# The password of the seeded accounts. It is in the public documentation, so it protects nothing.
DEMO_PASSWORD = "Admin@2026!"


def is_demo_password(password: str) -> bool:
    return not settings.ALLOW_DEMO_LOGINS and password == DEMO_PASSWORD


# Checked when the login name is unknown, so that answer takes as long as a wrong password (FR-170)
_NOBODY = hash_password(secrets.token_urlsafe(24))


def verify_password_of(user: Any, plain: str) -> bool:
    known = verify_password(plain, user.password_hash if user is not None else _NOBODY)
    return known and user is not None


def verify_password(plain: str, hashed: str) -> bool:
    try:
        return bcrypt.checkpw(plain.encode("utf-8"), hashed.encode("utf-8"))
    except Exception:
        return False


def temporary_password() -> str:
    """Easy to read out: no letters or digits that look alike. About 57 bits, for one sign-in."""
    signs = "abcdefghjkmnpqrstuvwxyz23456789"
    while True:
        text = "".join(secrets.choice(signs) for _ in range(12))
        if not text.isalpha() and not text.isdigit():
            return f"{text[:4]}-{text[4:8]}-{text[8:]}"


# SEC-36: companies and the platform use different issuers, audiences and keys
TENANT_REALM = {"iss": "cfms-tenant", "aud": "tenant", "realm": "tenant"}
PLATFORM_REALM = {"iss": "cfms-platform", "aud": "platform", "realm": "platform"}


def _encode(payload: dict[str, Any], tenant_id: Any) -> str:
    """BR-AUT-02: every token carries one realm and one company."""
    return jwt.encode({**payload, **TENANT_REALM, "tid": str(tenant_id)}, settings.JWT_SECRET_KEY, algorithm=settings.JWT_ALGORITHM)


def create_access_token(
    subject: str,
    tenant_id: Any,
    extra_claims: dict[str, Any] | None = None,
    expires_minutes: int | None = None,
) -> str:
    now = datetime.now(timezone.utc)
    exp = now + timedelta(minutes=expires_minutes or settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    payload: dict[str, Any] = {
        "sub": subject,
        "iat": int(now.timestamp()),
        "exp": int(exp.timestamp()),
        "type": "access",
    }
    if extra_claims:
        payload.update(extra_claims)
    return _encode(payload, tenant_id)


def create_support_token(agent_id: Any, tenant_id: Any, grant_id: Any, expires_at: datetime) -> str:
    """For one approved support access. The grant in the database is asked again at every request."""
    return _encode({"sub": str(agent_id), "gid": str(grant_id), "type": "support", "iat": int(datetime.now(timezone.utc).timestamp()), "exp": int(expires_at.timestamp())}, tenant_id)


def create_mfa_challenge_token(user_id: str, tenant_id: Any, outlet_id: str | None = None) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "sub": user_id,
        "outlet_id": outlet_id,
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(minutes=10)).timestamp()),
        "type": "mfa_challenge",
    }
    return _encode(payload, tenant_id)


def create_password_change_token(user_id: str, tenant_id: Any, password_hash: str, mfa_verified: bool, outlet_id: str | None = None) -> str:
    """Lets a person who knows a temporary password choose their own, and nothing else. It stops working once the password changed."""
    now = datetime.now(timezone.utc)
    payload = {
        "sub": user_id,
        "outlet_id": outlet_id,
        "mfa_verified": mfa_verified,
        "pw": hashlib.sha256(password_hash.encode()).hexdigest()[:24],
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(minutes=10)).timestamp()),
        "type": "password_change",
    }
    return _encode(payload, tenant_id)


def create_refresh_token() -> tuple[str, str]:
    raw = secrets.token_urlsafe(48)
    digest = hashlib.sha256(raw.encode("utf-8")).hexdigest()
    return raw, digest


def hash_refresh_token(raw: str) -> str:
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def decode_token(token: str) -> dict[str, Any]:
    try:
        return jwt.decode(
            token, settings.JWT_SECRET_KEY, algorithms=[settings.JWT_ALGORITHM], audience=TENANT_REALM["aud"], issuer=TENANT_REALM["iss"]
        )
    except JWTError as exc:
        raise ValueError("Invalid or expired token") from exc


def create_platform_token(user_id: Any, kind: str, minutes: int, **claims: Any) -> str:
    now = datetime.now(timezone.utc)
    payload = {**claims, **PLATFORM_REALM, "sub": str(user_id), "type": kind, "iat": int(now.timestamp()), "exp": int((now + timedelta(minutes=minutes)).timestamp())}
    return jwt.encode(payload, settings.PLATFORM_JWT_SECRET_KEY, algorithm=settings.JWT_ALGORITHM)


def decode_platform_token(token: str) -> dict[str, Any]:
    if not settings.PLATFORM_JWT_SECRET_KEY:
        raise ValueError("The platform console is closed")
    try:
        return jwt.decode(
            token, settings.PLATFORM_JWT_SECRET_KEY, algorithms=[settings.JWT_ALGORITHM], audience=PLATFORM_REALM["aud"], issuer=PLATFORM_REALM["iss"]
        )
    except JWTError as exc:
        raise ValueError("Invalid or expired token") from exc


def generate_totp_secret() -> str:
    return pyotp.random_base32()


def get_totp_uri(secret: str, username: str, issuer: str) -> str:
    return pyotp.totp.TOTP(secret).provisioning_uri(
        name=username,
        issuer_name=issuer,
    )


def verify_totp_code(secret: str, code: str) -> bool:
    if not secret or not code:
        return False
    totp = pyotp.TOTP(secret)
    return bool(totp.verify(code.strip(), valid_window=1))
