"""Creates the first platform administrator, or gives one a new password and a new authenticator, from the computer that runs the system.

    docker compose exec backend python -m app.platform_admin <e-mail address> "<full name>"
"""
import asyncio
from getpass import getpass
import sys

from sqlalchemy import select

from app.api.v1.auth import check_password_strength
from app.core.database import ControlSessionLocal
from app.core.exceptions import AppError
from app.core.security import hash_password
from app.models.platform import PlatformUser
from app.services.platform_audit import record_platform_event


async def save_platform_admin(db, email: str, full_name: str, password: str) -> PlatformUser:
    check_password_strength(password)
    email = email.strip().lower()
    user = (await db.execute(select(PlatformUser).where(PlatformUser.email == email))).scalar_one_or_none()
    if user is None:
        user = PlatformUser(email=email, full_name=full_name, role_code="PADM", session_version=0)
        db.add(user)
    user.password_hash, user.must_change_password, user.is_active = hash_password(password), False, True
    user.totp_secret, user.mfa_enrolled_at, user.failed_attempts, user.locked_until = None, None, 0, None
    user.session_version += 1
    await db.flush()
    await record_platform_event(db, None, "PLATFORM_ADMIN_SET", detail={"user": email, "source": "server console"})
    await db.commit()
    return user


async def main() -> int:
    if len(sys.argv) != 3 or "@" not in sys.argv[1]:
        print('Use: python -m app.platform_admin <e-mail address> "<full name>"')
        return 2
    print("Password: at least 12 characters, with letters and digits. Nothing shows while you type.")
    password = getpass("New password: ")
    if password != getpass("Again: "):
        print("The two are not the same. Nothing was changed.")
        return 1
    try:
        async with ControlSessionLocal() as db:
            await save_platform_admin(db, sys.argv[1], sys.argv[2], password)
    except AppError as err:
        print(f"{err.message} Nothing was changed.")
        return 1
    print("Done. At the first sign-in the authenticator app is set up.")
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
