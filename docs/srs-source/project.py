"""Project configuration: FBPOS SaaS edition. M01-M16 keep the identifiers of the v1.0 POS specification."""
from api_spec import B
SYSTEM_NAME = 'Café and Food & Beverage POS, SaaS Edition'
ACRONYM = 'FBPOS-SaaS'
ORG = 'ICT BMC'
DOC_ID = 'ICTBMC-FBPOS-SAAS-SRS-2026-001'
DOC_DATE = '31 December 2026'
AUTHOR = 'ICT BMC Enterprise Software Engineering Division'
KEYWORDS = 'FBPOS, SaaS, multi-tenant, POS, café, restaurant, SRS, ISO/IEC/IEEE 29148, Cambodia'
HEADER_TEXT = 'ICT BMC | Café and Food & Beverage POS, SaaS Edition — Software Requirements Specification'
FOOTER_PREFIX = f'Confidential — Property of ICT BMC (Cambodia) | Doc ID: {DOC_ID} | Page '
COVER_BANNER = 'ICT BMC — ENTERPRISE SOFTWARE ENGINEERING DIVISION'
COVER_TITLE = 'Café and Food & Beverage POS (SaaS Edition)'
COVER_SUBTITLE_LOCAL = 'ប្រព័ន្ធលក់សម្រាប់ហាងកាហ្វេ និងភោជនីយដ្ឋាន (សេវាតាមអ៊ីនធឺណិត)'
COVER_TAGLINE = 'One shared platform for many independent café and restaurant companies in Cambodia. Each company has its own workspace, branches, staff, menu, stock, sales and subscription.'
COVER_META = [('Document Identifier', DOC_ID), ('Project Name', SYSTEM_NAME), ('Acronym', ACRONYM), ('Developing Organization', 'ICT BMC'), ('Division', 'Enterprise Software Engineering Division'),
 ('Target Market', 'Cafés, beverage shops and restaurants in Cambodia'), ('Target Users', 'Client owners, managers, cashiers, servers, kitchen, stock and finance staff; platform operator staff'),
 ('System Type', 'Multi-tenant web application (SaaS)'), ('Based on', 'ICTBMC-FBPOS-SRS-2026-001, version 1.0'), ('Document Version', 'Version 1.0'), ('Document Status', 'Draft for Stakeholder Review'), ('Document Date', DOC_DATE), ('Standard', 'ISO/IEC/IEEE 29148:2018'), ('Languages', 'English and Khmer')]
COVER_NOTE = ('This is a draft. No approval or review is claimed. Prices, plan limits, company names and tax rates are examples for decision (Appendix M). Tax treatment needs confirmation by a licensed Cambodian tax adviser. The Khmer subtitle is a proposed translation for native-speaker review.')
MODULES = [tuple(m) for m in B['modules']]
MODULES[0] = ('M01', 'IAM', 'Outlet administration', 'outlets, terminals, users, grants', 'M17 Tenant provisioning, M20 Workspace sign-in', 1, False)
MODULES += [
 ('M17', 'TEN', 'Tenant onboarding and lifecycle', 'workspace provisioning, addresses, company profile, go-live checklist, status changes', 'PLN, AUT', 1, False),
 ('M18', 'PLN', 'Plans and entitlements', 'plan versions, limits, module switches, add-ons, usage, exceptions', 'TEN', 2, False),
 ('M19', 'SUB', 'Subscriptions and billing', 'trials, renewals, plan changes, platform invoices, payments, overdue follow-up, credit notes', 'TEN, PLN', 3, False),
 ('M20', 'AUT', 'Workspace sign-in and security', 'workspace lookup, sessions, second factor, invitations, password reset, security rules, single sign-on', 'TEN, IAM', 1, False),
 ('M21', 'PAD', 'Platform administration and support', 'platform users, support tickets, approved access, health, notices, incidents, feature release, audit', 'TEN, AUT', 2, False),
 ('M22', 'OFF', 'Offline continuity', 'offline limits, leases, local cash sales, synchronization, conflicts', 'ORD, BIL, PAY, FIN', 3, False),
 ('M23', 'DGV', 'Tenant data governance', 'isolation, export, erasure, retention, one-company restore', 'TEN, all data modules', 1, False),
 ('M24', 'DEV', 'Public API and webhooks', 'API keys, request limits, signed event notifications', 'AUT, PLN', 5, True),
]
LINE_PARENT = {'platform_invoice_lines': 'platform_invoices'}
STATUS = dict(B['status'])
STATUS.update({
 'tenants': 'provisioning → trial → active; provisioning → active; trial → suspended; active → past_due → restricted → suspended → closed; past_due/restricted/suspended → active; active → closing → closed; closing → active; closed → erased',
 'signup_requests': 'submitted → email_confirmed → approved → provisioned; email_confirmed → rejected; submitted → expired',
 'provisioning_runs': 'queued → running → completed; running → failed → running',
 'subscriptions': 'trialing → active; trialing → expired; expired → active; active → past_due → active; past_due → cancelled; active → cancelling → cancelled; cancelling → active',
 'platform_invoices': 'draft → issued → partially_paid → paid; issued → paid; issued → overdue → paid; partially_paid → overdue; draft → voided; issued → voided (no payment)',
 'platform_payments': 'pending → confirmed; pending → rejected; pending → review → confirmed; review → rejected',
 'credit_notes': 'draft → approved → issued',
 'support_grants': 'requested → approved → active → ended; requested → rejected; requested/approved/active → expired; active → revoked',
 'support_tickets': 'open → in_progress → waiting_client → in_progress → resolved → closed; resolved → in_progress',
 'incidents': 'investigating → identified → monitoring → resolved; investigating → resolved',
 'offline_batches': 'received → validating → applied; validating → partially_applied → applied; validating → rejected',
 'sync_conflicts': 'open → in_review → resolved; in_review → escalated → resolved',
 'data_exports': 'requested → approved → building → ready → expired; building → failed → building',
 'erasure_requests': 'requested → approved → scheduled → executed; requested → rejected; scheduled → cancelled',
 'restore_requests': 'requested → approved → restoring → verified → released; restoring → failed',
})
STATE_DIAGRAMS = [('order_state', 'orders'), ('ticket_state', 'tickets'), ('check_state', 'checks'), ('st_tenant', 'tenants'), ('st_inv', 'platform_invoices'), ('st_grant', 'support_grants')]
STDCOLS = dict(B['stdcols'])
STDCOLS.update({
 'global': 'UUID id unless a natural key is listed, created_at, created_by, updated_at, updated_by, row_version. A listed tenant_id is a reference, not a row-policy key. Readable only through the control-plane database role or an approved view',
 'config': 'UUID id, tenant_id, created_at, created_by, updated_at, updated_by, row_version',
 'line': 'UUID id, tenant_id, parent_id (FK→{parent}), line_no, created_at, created_by',
})
DATA_DICT_NOTE = 'Every tenant table has tenant_id, a forced row policy and a unique key (tenant_id, id). Where a table lists tenant_id again, the row states its extra foreign key or index. Current balances can be rebuilt from posted movements.'
_g = {}
for m in B['modules']: _g[m[1]] = [t for t in B['tabs']]
_extra = {'ORD': 'variants recipes table_sessions customers terminals', 'KDS': 'orders order_lines users outlets', 'BIL': 'orders order_lines', 'PAY': 'checks shifts users', 'REC': 'variants ingredients lots ticket_items', 'INV': 'outlets', 'PUR': 'locations ingredients outlets', 'CNT': 'locations ingredients lots', 'CRM': 'orders', 'DLV': 'orders outlets', 'FIN': 'terminals users outlets', 'RPT': 'users terminals stations', 'IAM': '', 'MNU': 'stations', 'PRC': 'outlets order_lines users', 'FLR': 'outlets users order_lines'}
import os, re
_own = {}
for _l in open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'db_spec.txt'), encoding='utf-8'):
    if _l.startswith('T '):
        _p = [x.strip() for x in _l[2:].split('|')]; _own.setdefault(_p[2], []).append(_p[0])
ERD_GROUPS = [(m[2], ' '.join(dict.fromkeys(_own[m[1]] + _extra.get(m[1], '').split()))) for m in MODULES[:16]]
ERD_GROUPS += [
 ('Tenant onboarding and lifecycle', ' '.join(_own['TEN']) + ' plans users platform_users'),
 ('Plans and entitlements', ' '.join(_own['PLN']) + ' tenants currencies platform_users subscriptions'),
 ('Subscriptions and billing', ' '.join(_own['SUB']) + ' tenants plans addons platform_users'),
 ('Workspace sign-in and security', ' '.join(_own['AUT']) + ' users terminals outlets'),
 ('Platform administration and support', ' '.join(_own['PAD']) + ' tenants users'),
 ('Offline continuity', ' '.join(_own['OFF']) + ' terminals outlets shifts receipts users'),
 ('Tenant data governance', ' '.join(_own['DGV']) + ' tenants users customers platform_users'),
 ('Public API and webhooks', ' '.join(_own['DEV'])),
]
CORE = 'tenants tenant_domains plans subscriptions platform_invoices support_grants users outlets terminals orders order_lines tickets checks tenders receipts lots movements offline_leases offline_batches'
PUBLIC = {'iam.auth.login': 'credential challenge', 'iam.auth.challenge': 'credential challenge', 'iam.auth.refresh': 'refresh cookie', 'aut.workspaces.lookup': 'rate limited', 'aut.passwords.forgot': 'rate limited', 'aut.passwords.reset': 'single-use token',
 'aut.invitations.accept': 'single-use token', 'ten.signups.register': 'rate limited', 'ten.signups.confirm_email': 'single-use token', 'pln.plans.catalogue': '', 'sub.platform_payments.ingest': 'provider signature', 'pad.incidents.status': ''}
AUTHONLY = ['iam.auth.logout', 'aut.passwords.change', 'pad.announcements.active', 'ten.onboarding.list']
IDEM_ACTIONS = B['idem'] + ['generate', 'confirm', 'process', 'activate', 'change_plan', 'suspend', 'restrict', 'reactivate', 'run', 'execute']
REASON_ACTIONS = B['reason'] + ['suspend', 'restrict', 'close', 'pause', 'escalate']
JOB_ACTIONS = B['jobs'] + ['retry', 'execute']
EXTRA_ACTION_ERRORS = dict(B['errs'])
EXTRA_ACTION_ERRORS.update({'PLAN_LIMIT_REACHED': ['change_plan', 'pair']})
PERM_EXAMPLES = ['bil.checks:V', 'pay.refunds:M', 'ten.tenants:M', 'sub.platform_payments:M', 'pad.support_grants:M', 'dgv.exports:C']
PERMISSION_INTRO = 'Module grants set upper limits. Realm, company, outlet, shift, ownership, approval limits and resource rules in this section restrict commands further. Letters: V view, C create, U change, D delete unused, M named command.'
TXN_NOTE = 'The transaction below shows how a sale can be settled before preparation while keeping production and stock evidence independent. All steps run inside one company context.'
WF_IMPACT_LABEL = 'Operational and financial effect'
EXTRA_WF_FIGS = {}
UI_INTRO = 'The application uses Next.js, TypeScript, Tailwind CSS and shadcn/ui. It has three separate faces: the client workspace, the platform console on its own address, and the public site.'
WIRES = [('login', 'Workspace sign-in (UI-AUT-01)'), ('companies', 'Companies (UI-TEN-04)'), ('provision', 'New company (UI-TEN-05)'), ('subscription', 'Subscription (UI-SUB-01)'), ('upgrade', 'Plan change preview (UI-SUB-01)'), ('billing', 'Payment confirmation (UI-SUB-03)'), ('support_access', 'Support access approval (UI-PAD-07)'), ('offline', 'Offline synchronization (UI-OFF-02)')]
WIRES += [(w[1].lower().replace('-', '_'), f'{w[0]} ({w[1]})') for w in B['wires']]
POSTING_LABEL = 'journal examples'
APPF_TITLE = 'Accounting Export and Control Accounts'
APPF_INTRO = "Two separate books exist. Accounts 101 to 503 belong to each client's own sales and stock. Accounts starting with P belong to the platform operator's subscription income. They are never mixed in one export. Finance approves recognition timing and account codes."
APPF_COA_LABEL = 'Proposed export accounts'
APPF_CONTROLS = 'Export each source event once per currency and retain its event ID on replay. Use a linked reversal to correct posted errors.'
