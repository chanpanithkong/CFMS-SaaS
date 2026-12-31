"""Resource registry. M01-M16 come from the v1.0 baseline (pos_baseline.json); M17-M24 are the SaaS modules."""
import json, os
B = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'pos_baseline.json'), encoding='utf-8'))
ACTION_LETTER = dict(B['letters'])
R = []
def res(mod, key, path, table, crud='LCRUD', acts=(), cacts=(), gets=(), igets=(), name=None, idem=False):
    R.append(dict(mod=mod, key=key, path=path, table=table, crud=crud, acts=list(acts), cacts=list(cacts), gets=list(gets), igets=list(igets), name=name or key.replace('_', ' '), idem=idem))
for r in B['res']:
    res(r['mod'], r['key'], r['path'], 'auth_sessions' if r['key'] == 'auth' else r['key'], r['crud'], r['acts'], r['cacts'], r['gets'], r['igets'], 'staff session' if r['key'] == 'auth' else None, r['idem'])

res('TEN', 'tenants', 'platform/tenants', 'tenants', 'LCRU', ['activate', 'restrict', 'suspend', 'reactivate', 'close'], igets=['usage', 'history'], idem=True)
res('TEN', 'provisioning', 'platform/provisioning-runs', 'provisioning_runs', 'LCR', ['retry'], igets=['steps'], name='provisioning runs', idem=True)
res('TEN', 'signups', 'signups', 'signup_requests', 'LR', ['approve', 'reject'], ['register', 'confirm_email'], name='sign-up requests', idem=True)
res('TEN', 'domains', 'workspace/domains', 'tenant_domains', 'LCRUD', ['verify'], name='workspace addresses')
res('TEN', 'workspace', 'workspace', 'tenants', '', cacts=['configure'], gets=['current'], name='own company profile')
res('TEN', 'onboarding', 'workspace/onboarding-tasks', 'onboarding_tasks', 'LR', ['complete'], name='onboarding tasks')
res('TEN', 'lifecycle', 'platform/lifecycle-events', 'lifecycle_events', 'LR', name='lifecycle events')
res('PLN', 'plans', 'platform/plans', 'plans', 'LCRU', ['publish', 'retire'], gets=['catalogue'])
res('PLN', 'features', 'platform/plan-features', 'plan_features', 'LCRUD', name='plan features')
res('PLN', 'addons', 'platform/addons', 'addons', 'LCRU', ['retire'], name='add-ons')
res('PLN', 'overrides', 'platform/entitlement-overrides', 'entitlement_overrides', 'LCR', ['approve', 'revoke'], name='entitlement exceptions')
res('PLN', 'entitlements', 'workspace/entitlements', 'plan_features', '', gets=['current'], name='effective entitlements')
res('PLN', 'usage', 'workspace/usage', 'usage_counters', 'L', gets=['summary'], name='usage counters')
res('SUB', 'subscriptions', 'billing/subscriptions', 'subscriptions', 'LCR', ['activate', 'change_plan', 'cancel', 'resume'], igets=['preview', 'history'], idem=True)
res('SUB', 'subscription_addons', 'billing/subscription-addons', 'subscription_addons', 'LCR', ['cancel'], name='subscription add-ons', idem=True)
res('SUB', 'billing_profiles', 'billing/profiles', 'billing_profiles', 'LRU', name='billing profiles')
res('SUB', 'platform_invoices', 'billing/invoices', 'platform_invoices', 'LCRU', ['issue', 'void'], ['generate'], igets=['pdf'], name='platform invoices', idem=True)
res('SUB', 'platform_payments', 'billing/payments', 'platform_payments', 'LCR', ['confirm', 'reject'], ['ingest'], name='platform payments', idem=True)
res('SUB', 'credit_notes', 'billing/credit-notes', 'credit_notes', 'LCR', ['approve', 'issue'], igets=['pdf'], name='credit notes', idem=True)
res('SUB', 'dunning', 'billing/dunning-events', 'dunning_events', 'LR', ['pause'], ['run'], name='overdue follow-up events', idem=True)
res('AUT', 'workspaces', 'workspace-lookup', 'tenant_domains', '', cacts=['lookup'], name='workspace address')
res('AUT', 'sessions', 'security/sessions', 'auth_sessions', 'L', ['revoke'], ['revoke_all'], name='active sessions')
res('AUT', 'mfa', 'security/mfa-factors', 'mfa_factors', 'LC', ['verify', 'disable'], name='second factors')
res('AUT', 'passwords', 'security/passwords', 'password_resets', '', cacts=['forgot', 'reset', 'change'], name='passwords')
res('AUT', 'invitations', 'security/invitations', 'staff_invitations', 'LC', ['resend', 'revoke'], ['accept'], name='staff invitations')
res('AUT', 'access_policies', 'security/access-policies', 'access_policies', 'LRU', name='access policies')
res('AUT', 'identity_providers', 'security/identity-providers', 'identity_providers', 'LCRU', ['test', 'enable', 'disable'], name='identity providers')
res('AUT', 'sign_in_events', 'security/sign-in-events', 'sign_in_events', 'L', cacts=['export'], name='sign-in events')
res('PAD', 'platform_users', 'platform/users', 'platform_users', 'LCRU', ['suspend', 'reactivate'], name='platform users')
res('PAD', 'support_grants', 'support/access-grants', 'support_grants', 'LCR', ['approve', 'reject', 'start', 'end', 'revoke'], igets=['history'], name='support access grants', idem=True)
res('PAD', 'support_tickets', 'support/tickets', 'support_tickets', 'LCRU', ['assign', 'resolve', 'reopen', 'close'], igets=['history'], name='support tickets')
res('PAD', 'announcements', 'platform/announcements', 'announcements', 'LCRU', ['publish', 'retire'], gets=['active'])
res('PAD', 'feature_flags', 'platform/feature-flags', 'feature_flags', 'LCRUD', ['rollout'], name='feature flags')
res('PAD', 'incidents', 'platform/incidents', 'incidents', 'LCRU', ['publish', 'resolve'], gets=['status'])
res('PAD', 'tenant_health', 'platform/tenant-health', 'tenant_health', 'L', gets=['dashboard'], name='tenant health')
res('PAD', 'platform_audit', 'platform/audit-events', 'platform_audit_events', 'LR', cacts=['verify_chain', 'export'], name='platform audit events')
res('OFF', 'policies', 'offline/policies', 'offline_policies', 'LCRU', name='offline policies')
res('OFF', 'leases', 'offline/leases', 'offline_leases', 'LCR', ['renew', 'revoke'], name='offline leases', idem=True)
res('OFF', 'batches', 'offline/batches', 'offline_batches', 'LR', ['process', 'reject'], ['submit'], gets=['status'], name='offline batches', idem=True)
res('OFF', 'events', 'offline/events', 'offline_events', 'LR', name='offline events')
res('OFF', 'conflicts', 'offline/conflicts', 'sync_conflicts', 'LR', ['review', 'resolve', 'escalate'], name='synchronization conflicts')
res('DGV', 'exports', 'data/exports', 'data_exports', 'LCR', ['approve'], igets=['download'], name='data exports', idem=True)
res('DGV', 'erasures', 'data/erasure-requests', 'erasure_requests', 'LCR', ['approve', 'reject', 'cancel', 'execute'], igets=['certificate'], name='erasure requests', idem=True)
res('DGV', 'restores', 'platform/restore-requests', 'restore_requests', 'LCR', ['approve', 'run', 'release'], name='tenant restore requests', idem=True)
res('DGV', 'retention', 'data/retention-policies', 'retention_policies', 'LRU', name='retention policies')
res('DGV', 'isolation', 'platform/isolation-checks', 'tenants', '', cacts=['run'], gets=['report'], name='tenant isolation checks')
res('DEV', 'api_keys', 'developer/api-keys', 'api_keys', 'LCR', ['rotate', 'revoke'], name='API keys')
res('DEV', 'webhook_endpoints', 'developer/webhook-endpoints', 'webhook_endpoints', 'LCRUD', ['test', 'enable'], name='webhook endpoints')
res('DEV', 'webhook_deliveries', 'developer/webhook-deliveries', 'webhook_deliveries', 'LR', ['retry'], name='webhook deliveries')

ACTION_DESC = {
 'lookup': 'Resolve a workspace address to a display name and sign-in methods. Unknown addresses get a neutral answer.',
 'register': 'Submit the request and record the accepted terms or enrolment choice.',
 'confirm_email': 'Confirm the contact e-mail with the single-use token.',
 'change_plan': 'Upgrade now with proration, or schedule a downgrade for the period end.',
 'suspend': 'Suspend with reason. A tenant suspension waits for the next trading cutoff.',
 'restrict': 'Make back-office settings read-only while selling continues.',
 'verify_chain': 'Recalculate the hash chain and report the first broken row.',
 'rollout': 'Set the pilot list or the percentage of tenants.',
 'process': 'Apply uploaded offline events in device order, once each.',
 'release': 'Release the held, reserved or verified record to its next step.',
 'execute': 'Erase data after the waiting period and create the certificate.',
}
ROLES = [tuple(r) for r in B['roles']] + [
 ('OWN', 'Tenant owner', "Client's business owner. Manages the company profile, subscription, security policy, support approvals and data export of one company."),
 ('PADM', 'Platform administrator', 'Operator staff. Provisions companies, manages plans, flags and platform users. Has no access to client sales data.'),
 ('PSUP', 'Support agent', 'Operator staff. Handles tickets and views a workspace only under a client-approved, read-only grant.'),
 ('PFIN', 'Platform billing officer', 'Operator staff. Issues subscription invoices, confirms payments and prepares credit notes.'),
 ('POPS', 'Platform operations engineer', 'Operator staff. Watches health, manages incidents and runs approved restores and isolation checks.'),
]
MATRIX = {k: dict(v) for k, v in B['matrix'].items()}
MATRIX['ADM'].update(TEN='VUM', PLN='V', AUT='VCUM', PAD='VCM', OFF='VCUM', DEV='VCUM')
MATRIX['CASH'].update(OFF='VCM'); MATRIX['LEAD'].update(OFF='VM', PAD='VC'); MATRIX['FIN'].update(SUB='V'); MATRIX['AUD'].update(AUT='V', PAD='V')
MATRIX['SYS'].update({m: 'VCM' for m in 'TEN PLN SUB AUT PAD OFF DGV DEV'.split()})
MATRIX['OWN'] = dict(IAM='VCUM', RPT='V', TEN='VCUDM', PLN='V', SUB='VCUM', AUT='VCUM', PAD='VCM', OFF='VCUM', DGV='VCUM', DEV='VCUDM')
MATRIX['PADM'] = dict(TEN='VCUDM', PLN='VCUDM', SUB='V', PAD='VCUDM', DGV='VCM')
MATRIX['PSUP'] = dict(TEN='V', PLN='V', PAD='VCUM')
MATRIX['PFIN'] = dict(TEN='V', PLN='V', SUB='VCUM', PAD='V')
MATRIX['POPS'] = dict(TEN='V', PAD='VCUM', OFF='V', DGV='VCM')
