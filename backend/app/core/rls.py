"""
SEC-31..33, NFR-56: company separation inside PostgreSQL.

`secure(connection)` runs as the owner of the tables after every migration (app/db_roles.py). It reads the real catalogue,
so a new table with a tenant_id is protected without anybody remembering it. `problems(connection)` looks at the result;
the server does not start while it finds one.
"""
from sqlalchemy import text
from sqlalchemy.engine import Connection

# Operator data. Companies' requests have no right to it at all.
OPERATOR_TABLES = {"plans", "plan_features", "addons", "announcements", "incidents", "feature_flags", "tenant_health", "request_counts", "platform_users", "platform_numbers", "provisioning_runs"}
GLOBAL_TABLES = OPERATOR_TABLES | {"platform_audit_events"}
# The price list is the same for everybody, so a company may read its own plan from it
PRICE_LIST = ("plans", "plan_features", "addons")
# Company tables that the control plane lists across companies. All others it can only open one company at a time.
CONTROL_TABLES = {
    "tenant_domains", "lifecycle_events", "onboarding_tasks", "subscriptions", "staff_invitations", "subscription_addons", "entitlement_overrides", "usage_counters",
    "support_tickets", "support_messages", "support_files", "support_grants", "support_access_events",
    "billing_profiles", "platform_invoices", "platform_invoice_lines", "platform_payments", "credit_notes", "dunning_events",
}
# What a company may do with them
APP_RIGHTS = {
    "tenant_domains": "SELECT",
    "lifecycle_events": "SELECT",
    "subscriptions": "SELECT",
    "onboarding_tasks": "SELECT, UPDATE",
    "staff_invitations": "SELECT, UPDATE",
    "audit_events": "SELECT, INSERT",
    "entitlement_overrides": "SELECT",
    "subscription_addons": "SELECT, INSERT, UPDATE",
    "usage_counters": "SELECT, INSERT, UPDATE",
    "support_tickets": "SELECT, INSERT, UPDATE",
    "support_messages": "SELECT, INSERT",
    "support_files": "SELECT, INSERT",
    # A company answers a request; only the platform can make one
    "support_grants": "SELECT, UPDATE",
    "support_access_events": "SELECT, INSERT",
    # A company reads what it owes. Its own steps (order, pay, billing details) go through services/billing.py on the control plane
    **{t: "SELECT" for t in ("billing_profiles", "platform_invoices", "platform_invoice_lines", "platform_payments", "credit_notes", "dunning_events")},
}
# A company edits its profile, never its code, its status or its deployment
PROFILE_COLUMNS = (
    "name", "name_km", "legal_name", "tax_status", "tax_id", "phone", "email", "address", "default_zone", "trading_cutoff", "base_currency",
    "secondary_currency", "usd_to_khr_rate", "cashier_discount_ceiling", "idle_lock_minutes", "receipt_footer_en", "receipt_footer_km",
    "require_admin_2fa", "live_at", "updated_at",
)
MINE = "NULLIF(current_setting('app.tenant_id', true), '')::uuid"


def _tables(conn: Connection) -> dict[str, bool]:
    """Every table, and whether it carries a tenant_id."""
    rows = conn.execute(text("""
        SELECT c.relname, EXISTS (SELECT 1 FROM pg_attribute a WHERE a.attrelid = c.oid AND a.attname = 'tenant_id' AND NOT a.attisdropped)
        FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
        WHERE n.nspname = 'public' AND c.relkind IN ('r', 'p') AND c.relname <> 'alembic_version'
    """))
    return {name: has for name, has in rows}


def tenant_tables(conn: Connection) -> list[str]:
    return sorted(name for name, has in _tables(conn).items() if has and name not in GLOBAL_TABLES)


def _policies(conn: Connection) -> set[tuple[str, str]]:
    return set(conn.execute(text("SELECT tablename, policyname FROM pg_policies WHERE schemaname = 'public'")).tuples())


def _company_foreign_keys(conn: Connection, company: list[str]) -> None:
    """SEC-33: a row can only point to a row of the same company. PostgreSQL checks references without row policies."""
    links = conn.execute(text("""
        SELECT DISTINCT child.relname, a.attname, parent.relname
        FROM pg_constraint k
        JOIN pg_class child ON child.oid = k.conrelid JOIN pg_class parent ON parent.oid = k.confrelid
        JOIN pg_attribute a ON a.attrelid = k.conrelid AND a.attnum = k.conkey[1]
        WHERE k.contype = 'f' AND cardinality(k.conkey) = 1 AND k.connamespace = 'public'::regnamespace
          AND child.relname = ANY(:t) AND parent.relname = ANY(:t)
    """), {"t": company}).all()
    known = set(conn.execute(text("SELECT conname FROM pg_constraint WHERE connamespace = 'public'::regnamespace")).scalars())
    for parent in sorted({p for _, _, p in links}):
        name = f"uq_{parent}_company"[:63]
        if name not in known:
            conn.execute(text(f'ALTER TABLE "{parent}" ADD CONSTRAINT "{name}" UNIQUE (tenant_id, id)'))
    for child, column, parent in links:
        name = f"cfk_{child}_{column}"[:63]
        if name not in known:
            conn.execute(text(f'ALTER TABLE "{child}" ADD CONSTRAINT "{name}" FOREIGN KEY (tenant_id, "{column}") REFERENCES "{parent}" (tenant_id, id)'))


def secure(conn: Connection, app_role: str, control_role: str) -> None:
    tables, company, have = _tables(conn), tenant_tables(conn), _policies(conn)
    everything = ", ".join(f'"{t}"' for t in sorted(tables))
    conn.execute(text(f'REVOKE ALL ON {everything} FROM PUBLIC, "{app_role}", "{control_role}"'))
    conn.execute(text(f'GRANT USAGE ON SCHEMA public TO "{app_role}", "{control_role}"'))

    def policy(table: str, name: str, rest: str) -> None:
        if (table, name) not in have:
            conn.execute(text(f'CREATE POLICY {name} ON "{table}" {rest}'))

    for table in [*company, "tenants"]:
        conn.execute(text(f'ALTER TABLE "{table}" ENABLE ROW LEVEL SECURITY'))
        conn.execute(text(f'ALTER TABLE "{table}" FORCE ROW LEVEL SECURITY'))
        key = "id" if table == "tenants" else "tenant_id"
        policy(table, "tenant_only", f"USING ({key} = {MINE}) WITH CHECK ({key} = {MINE})")
        if table in CONTROL_TABLES or table == "tenants":
            policy(table, "control_plane", f'TO "{control_role}" USING (true) WITH CHECK (true)')
    for table in company:
        conn.execute(text(f'GRANT {APP_RIGHTS.get(table, "SELECT, INSERT, UPDATE, DELETE")} ON "{table}" TO "{app_role}"'))
        conn.execute(text(f'GRANT {"SELECT, INSERT, UPDATE, DELETE" if table in CONTROL_TABLES else "SELECT, INSERT, UPDATE"} ON "{table}" TO "{control_role}"'))
    conn.execute(text(f'GRANT SELECT, UPDATE ({", ".join(PROFILE_COLUMNS)}) ON tenants TO "{app_role}"'))
    conn.execute(text(f'GRANT SELECT ON {", ".join(PRICE_LIST)} TO "{app_role}"'))
    conn.execute(text(f'GRANT SELECT, INSERT, UPDATE ON tenants, {", ".join(sorted(OPERATOR_TABLES))} TO "{control_role}"'))
    conn.execute(text(f'GRANT DELETE ON plan_features, feature_flags, request_counts, tenant_health TO "{control_role}"'))
    # Append-only: no role of the running server can change or remove an entry (FR-186)
    conn.execute(text(f'GRANT SELECT, INSERT ON platform_audit_events TO "{control_role}"'))
    _company_foreign_keys(conn, company)

    # The one question a request may ask before its company is known: which company has exactly this address?
    conn.execute(text("""
        CREATE OR REPLACE FUNCTION resolve_workspace(p_host text, p_code text) RETURNS uuid
        LANGUAGE sql STABLE SECURITY DEFINER SET search_path = public, pg_temp AS $$
          SELECT t.id FROM tenants t
          WHERE t.status NOT IN ('provisioning', 'closed', 'erased')
            AND CASE WHEN p_code <> '' THEN upper(t.code) = upper(p_code)
                ELSE EXISTS (SELECT 1 FROM tenant_domains d
                             WHERE d.tenant_id = t.id AND d.hostname = p_host AND d.verified_at IS NOT NULL AND d.released_at IS NULL) END
        $$
    """))
    # CREATE on the schema is only needed for the moment in which the function changes hands
    conn.execute(text(f'GRANT CREATE ON SCHEMA public TO "{control_role}"'))
    conn.execute(text(f'ALTER FUNCTION resolve_workspace(text, text) OWNER TO "{control_role}"'))
    conn.execute(text(f'REVOKE CREATE ON SCHEMA public FROM "{control_role}"'))
    conn.execute(text("REVOKE ALL ON FUNCTION resolve_workspace(text, text) FROM PUBLIC"))
    conn.execute(text(f'GRANT EXECUTE ON FUNCTION resolve_workspace(text, text) TO "{app_role}"'))


def report(conn: Connection) -> list[dict]:
    """One line per company table (API-DGV-024)."""
    rows = conn.execute(text("""
        SELECT c.relname, c.relrowsecurity, c.relforcerowsecurity,
               EXISTS (SELECT 1 FROM pg_policies p WHERE p.schemaname = 'public' AND p.tablename = c.relname AND p.policyname = 'tenant_only'),
               EXISTS (SELECT 1 FROM pg_policies p WHERE p.schemaname = 'public' AND p.tablename = c.relname AND p.policyname <> 'tenant_only'
                       AND NOT (p.policyname = 'control_plane' AND c.relname = ANY(:control)))
        FROM pg_class c WHERE c.relnamespace = 'public'::regnamespace AND c.relname = ANY(:t) ORDER BY 1
    """), {"t": [*tenant_tables(conn), "tenants"], "control": [*CONTROL_TABLES, "tenants"]})
    return [{"table": t, "ok": bool(on and forced and mine and not extra)} for t, on, forced, mine, extra in rows]


def problems(conn: Connection) -> list[str]:
    """Reasons why the role of this connection must not serve companies. Empty = safe."""
    role, unsafe, owned = conn.execute(text("""
        SELECT current_user, r.rolsuper OR r.rolbypassrls,
               (SELECT count(*) FROM pg_class c WHERE c.relnamespace = 'public'::regnamespace AND c.relkind IN ('r', 'p') AND c.relowner = r.oid)
        FROM pg_roles r WHERE r.rolname = current_user
    """)).one()
    found = []
    if unsafe:
        found.append(f"The database role {role} can switch row-level security off.")
    if owned:
        found.append(f"The database role {role} owns {owned} tables.")
    open_tables = [r["table"] for r in report(conn) if not r["ok"]]
    if open_tables:
        found.append(f"Tables without a forced company policy: {', '.join(open_tables)}.")
    return found
