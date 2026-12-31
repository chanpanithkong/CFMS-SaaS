"""Prepares the database after a migration, as the owner of the tables: roles, rights and row-level security.

    python -m app.db_roles

The names and passwords of the two roles come from DATABASE_URL and CONTROL_DATABASE_URL. It may run as often as you like.
"""
import sys

from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

from app.core.config import settings
from app.core.rls import report, secure


def prepare() -> int:
    app, control = make_url(settings.DATABASE_URL), make_url(settings.CONTROL_DATABASE_URL or settings.DATABASE_URL)
    owner = make_url(settings.SYNC_DATABASE_URL)
    if len({app.username, control.username, owner.username}) != 3:
        print("DATABASE_URL, CONTROL_DATABASE_URL and SYNC_DATABASE_URL must use three different database roles (SEC-31).")
        return 1
    engine = create_engine(owner)
    with engine.begin() as conn:
        for url in (app, control):
            exists = conn.execute(text("SELECT 1 FROM pg_roles WHERE rolname = :r"), {"r": url.username}).first()
            conn.execute(text(f'{"ALTER" if exists else "CREATE"} ROLE "{url.username}" LOGIN NOSUPERUSER NOBYPASSRLS NOCREATEDB NOCREATEROLE NOINHERIT'))
            if url.password:
                # A password cannot be a bound value in ALTER ROLE; PostgreSQL quotes it here
                conn.exec_driver_sql(
                    conn.execute(text("SELECT format('ALTER ROLE %I PASSWORD %L', CAST(:r AS text), CAST(:p AS text))"), {"r": url.username, "p": url.password})
                    .scalar_one().replace("%", "%%")
                )
        secure(conn, app.username, control.username)
        # After a move to another BASE_DOMAIN the workspaces keep their own part of the address
        conn.execute(
            text("UPDATE tenant_domains SET hostname = split_part(hostname, '.', 1) || '.' || :base WHERE domain_type = 'subdomain' AND hostname <> split_part(hostname, '.', 1) || '.' || :base"),
            {"base": settings.BASE_DOMAIN},
        )
        rows = report(conn)
    engine.dispose()
    failed = [r["table"] for r in rows if not r["ok"]]
    print(f"Company separation: {len(rows) - len(failed)} of {len(rows)} tables protected." + (f" NOT protected: {', '.join(failed)}" if failed else ""))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(prepare())
