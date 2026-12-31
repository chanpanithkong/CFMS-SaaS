<<LOCALIZATION>>
### 9.2 Localization and currency

| ID | Requirement |
|---|---|
| LOC-01 | Support English and Khmer names, modifier labels, station instructions and guest receipts. Preserve original Unicode spelling. |
| LOC-02 | Record UTC instants. Render outlet-local pickup time and trading date using Asia/Phnom_Penh by default. |
| LOC-03 | Support USD and KHR with explicit tender currency, conversion direction and rate version. Keep cash drawers separate. |
| LOC-04 | Store recipe units and purchase packs separately. Display grams, milliliters and each counts with the appropriate precision. |
| LOC-05 | Configure tax, service charges and rounding by outlet and effective date. The 10% tax exercise is an example for review. |
| LOC-06 | Each company sets its default language, zone and currencies. Each user can choose English or Khmer. |
| LOC-07 | Platform invoices, overdue notices, support requests and offline messages use the recipient's language. |
| LOC-08 | Platform invoices are in USD. The KHR amount is shown with the rate and date used and does not change the amount due. |

<<DB_101>>
### 10.1 Ownership and common fields

- **Tenant tables** (kinds master, config, doc, line and ledger) belong to one company. They have tenant_id, a unique key (tenant_id, id) and a forced row policy.
- **Global tables** (kind global) hold plans, platform users and similar operator data. The tenant application role has no direct right to them. Client screens read allowed values through limited views.
- **Exceptions:** signup_requests before provisioning and incidents have a null tenant_id. Only the control-plane role can read them.
- **Identifiers:** use UUID primary keys. Foreign keys between tenant tables include tenant_id.
- **History:** posted cash, usage, stock, points, audit and lifecycle records are append-only.
- **Amounts:** store amounts, currencies and rates with exact numeric types. Store the version of menu, recipe, offer, tax and plan used by each transaction.

The first specification used TEXT for many short values. The build may use VARCHAR with a length check for these columns.

<<DB_103>>
### 10.3 Constraints and indexes

Enforce unique active sessions by table, active shifts by terminal and currency, ticket keys by order, station and revision, provider keys by merchant and provider event, and stock issues by preparation attempt, component and lot. Use a unique event key for receipt issuance and loyalty awards. Maintain indexes for station and work state, outlet and trading day, pickup code and service date, ingredient and lot expiry, and provider reference.

In every unique key above, tenant_id is the first column. Login names are unique by (tenant_id, lower(login_name)). Workspace host names are unique across all companies. One live subscription exists per company. Indexes for lists start with tenant_id.

### 10.3.1 Quantity conservation

For an active order line, the quantity allocated to leaf checks plus any remaining allocation must equal the current billable quantity. A split parent contributes zero incremental revenue. A remake has a separate production reference and can have zero guest charge. A menu substitution changes effective ingredients before lot allocation. A reversal always references its original issue.

### 10.3.2 Row-level security pattern

```sql
ALTER TABLE orders ENABLE ROW LEVEL SECURITY;
ALTER TABLE orders FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_only ON orders
  USING (tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid)
  WITH CHECK (tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid);
-- at the start of each transaction, with the value from the verified session
SELECT set_config('app.tenant_id', :tenant_id, true);
```

A missing setting gives null, so no row matches. The setting ends with the transaction, which makes it safe with a transaction connection pool. Outlet scope is checked in the application after this rule.

<<DB_104>>
### 10.4 Transaction boundaries

On submit, lock the order version, validate selected options, freeze the route and recipe, create a unique ticket revision and enqueue its device job in one commit. A background worker may retry delivery using the same logical key.
At first preparation start, lock eligible lot balances in stable ingredient and lot order. Resolve substitutions first and additions second. Apply all component issues or keep the item pending as an exception. An authorized substitute or recount may resolve a shortage. The customer charge cannot silently change.
When a payment arrives, lock the check, verify remaining balance, append tender evidence and post any applicable cash movement. Final settlement triggers one receipt and eligible points. A captured amount from a stale checkout remains visible in the exception queue. A receipt print timeout does not reopen a check.

- **Plan limit:** lock the usage counter, compare it with the entitlement, create the resource and increase the counter in one transaction.
- **Subscription payment:** lock the invoice, add the payment, recalculate the balance and queue reactivation in one transaction.
- **Offline batch:** apply events in device order. Each event has its own savepoint, so one conflict does not remove earlier valid sales.
- **Provisioning:** each step commits with its result. A retry reads the last completed step.

<<ARCH>>
The service is a modular monolith with two planes. The tenant plane contains the POS. The control plane contains companies, plans, billing and support. They share code and deployment but use different addresses, tokens and database roles.

### 12.1 Client applications

Next.js, TypeScript, Tailwind CSS and shadcn/ui provide fast menu selection, a floor view, kitchen and bar queues, and the management back office. A public pickup view subscribes only to sanitized pickup codes. The POS shows payment, preparation and handoff as separate states. The platform console is a separate web application. The public status page runs on separate hosting.

### 12.2 Tenant context

1. The gateway resolves the host name to a tenant.
2. The API verifies the token and compares its tenant with the address.
3. The API opens a transaction and sets app.tenant_id.
4. PostgreSQL returns only rows of this tenant.
5. The application checks outlet, role, plan and record state.

Background jobs carry the tenant ID in the job record and follow steps 3 to 5. A job for all companies runs once per company, never as one mixed query.

### 12.3 Durable delivery and shared services

Use a database outbox with stable source keys, per-destination acknowledgment and a retry count. Redis accelerates the menu and work queues. On reconnect the client reloads current state and resumes from the last acknowledged sequence. MinIO or S3-compatible private storage holds receipts and controlled exports. Cache keys, live channels and object paths start with the tenant ID. Worker queues limit the share of one company so that a large import does not delay kitchen tickets of others.

### 12.4 Failure behavior

The API may recover a committed sale from the original operation key. Reconciliation queries the PSP using the original merchant reference. A printer fallback retains the station ticket identity and prints a duplicate marker on requested reprints. Human reconciliation records any manually prepared items before resending. During an internet outage, terminals with a valid lease sell for cash under Section 7 (M22) and synchronize later.

### 12.5 Deployment

- **Shared production:** two or more web and API instances, two workers, PostgreSQL with a standby in another zone, Redis, object storage and encrypted backups in a separate account.
- **Environments:** development, staging with at least two test companies, and production. Client data is not copied to development or staging.
- **Release:** automatic tests, isolation tests, staging, pilot companies by feature flag, then all companies.
- **Dedicated option:** the same images with deployment_mode set to dedicated.

<<UI_141>>
### 14.1 Navigation and interaction

Keep outlet, active employee, service mode, table or pickup number and running total visible while taking an order. Indicate unresolved required choices before submission. Show the next action by state, including Send round, Start, Ready, Collect and Settle. A financial success message must be distinct from a production-ready message. Each station line displays its exact size, substitutions, notes, elapsed time and amendment marker.

**SaaS states.** Show a clear banner for trial days left, overdue payment, restriction, offline mode and active support access. The banner says what happened, what still works and what to do next. The client's own company name is always visible. A module outside the plan is not shown in the menu.

<<UI_SIDEBAR>> 

<<API_INTRO>>
### 15.1 Contract conventions

- All addresses begin with /api/v1. Paths starting with /platform belong to the control plane and accept only platform tokens on the platform address.
- The tenant comes from the verified session. A tenant ID in a query or body is ignored on the tenant plane and recorded as a security signal.
- Use row_version on commands that change a record. Lists use bounded pages with a stable ID as the last sort field.
- Require an Idempotency-Key for order firing, preparation start, payment, refund, stock posting, receipt, invoice, provisioning and offline upload. Bind it to tenant, operation and content. An identical retry returns the stored result. Changed content returns 409.
- Every failure returns a safe message and a correlation ID. A record of another company always returns 404.
- Standard limit is 300 requests per minute for each API key and a separate limit for each company.

### 15.1.1 Real-time station contract

Each station event carries event ID, outlet, station, ticket reference, source revision, item quantity and preparation text. Each device acknowledges the last durable sequence it displayed. A gap triggers a full station refresh. A later amendment supersedes an unstarted revision, while started items require a reasoned disposition. Discard stale transitions without decrementing inventory again.

<<API_EXAMPLES>>
### 15.26 Worked transactions

**Pickup A017 in one company.** The following examples abbreviate internal IDs. PP01 sells two large lattes with one extra shot and a sandwich. A completed electronic payment unlocks preparation in the proposed prepay flow.

| Command | Request evidence | Expected effect |
|---|---|---|
| POST /api/v1/orders/open | Terminal, takeaway channel, business date and request key | Return the open order and pickup code A017. |
| POST /api/v1/order-lines/add | Order, variant, quantity, selected options, expected version | Save the selected drink and its options. Separate the customized drink from the standard drink. |
| POST /api/v1/checks/{id}/calculate | Check version and promotion eligibility | USD 11 subtotal, USD 1 discount, USD 10 due. |
| POST /api/v1/tenders/{id}/post | USD 4 cash, active shift, original tender key | USD 6 due and USD 4 added to the drawer. |
| POST /api/v1/payment-events/ingest | Verified USD 6 event with merchant reference | Mark matched tender once and queue receipt. |
| POST /api/v1/orders/{id}/submit | Order revision and stable send key | Bar receives two drinks and Kitchen receives one sandwich. |
| POST /api/v1/ticket-items/{id}/start | Current revision and preparation attempt key | First latte consumes 27 g of beans, second consumes 18 g. |
| POST /api/v1/handoffs/{id}/complete | Ready order, active user and pickup confirmation | One completed guest collection. |

**Look up a workspace**

```json
POST /api/v1/workspace-lookup/lookup
{"host": "bkkcoffee.pos.example"}

200
{"display_name": "BKK Coffee", "sign_in_methods": ["password"], "languages": ["en", "km"]}
```

**Preview an upgrade**

```json
GET /api/v1/billing/subscriptions/{id}/preview?plan=GROWTH&cycle=monthly

200
{"currency": "USD", "days_left": 15, "days_in_period": 30,
 "charge": "30.00", "credit": "-12.50", "net": "17.50",
 "tax_rate": "0.1000", "tax": "1.75", "total": "19.25", "expires_in_seconds": 600}
```

**Plan limit reached**

```json
409
{"code": "PLAN_LIMIT_REACHED", "entitlement": "max_terminals", "limit": 2, "used": 2,
 "message": "Your plan includes 2 terminals.", "correlation_id": "c-7f31"}
```

**Upload an offline batch**

```json
POST /api/v1/offline/batches/submit
Idempotency-Key: T1-lease-88-seq-1-12
{"lease_id": "…", "first_sequence": 1, "last_sequence": 12, "event_count": 12,
 "cash_total": "84.00", "payload_hash": "sha256:…", "events": ["…"]}

202
{"batch_status": "validating", "accepted_through_sequence": 12}
```

<<RBAC_EXTRA>>
### 16.3 Realm, company and outlet scope

| Level | Question | Applies to |
|---|---|---|
| 1 Realm | Is this a client or a platform account? | Every request |
| 2 Company | Does the token's company equal the address? | Tenant plane |
| 3 Plan | Is the module included and the limit free? | Tenant plane |
| 4 Role and outlet | Does an active grant allow this action here? | Tenant plane |
| 5 Record | Do state, owner, shift and approval limit allow it? | Every command |

V permits reading, C creation, U changes to editable fields and M named commands. A module grant alone never authorizes a restricted action. Require the corresponding outlet, role, state and station assignment. Servers may change their active orders. Cashiers may collect on their own shifts. Bar and kitchen principals may update assigned tickets without seeing payer details. Managers approve only within configured limits.

### 16.4 Independent decisions

A cashier requests a restricted discount or refund. A different authorized supervisor records approval against the current amount and original transaction. Finance reconciles the provider outcome. The initial stock observer cannot independently resolve a material variance. An administrator cannot use configuration authority to bypass a cash or inventory review. On the platform, plan exceptions, credit notes, restores, tenant erasure and immediate suspension need two different platform users.

### 16.5 Workers and connected devices

A provider adapter may record authenticated external events. A display may acknowledge its assigned ticket. A printer agent may retrieve and update assigned jobs. None can create a discretionary refund. Expired pairing credentials prevent new work without deleting previous events.

### 16.6 Tenant-plane and control-plane resources

The module matrix gives an upper limit. The resource list below decides which realm may use a resource.

| Plane | Resources | Who |
|---|---|---|
| Control plane only | tenants, provisioning, sign-up review, lifecycle, plans, plan features, add-on maintenance, exceptions, invoice issue, payment confirmation, credit notes, overdue schedule, platform users, flags, incidents, health, platform audit, restores, isolation checks | PADM, PSUP, PFIN, POPS |
| Tenant plane only | company profile, addresses, onboarding, invitations, sessions, security rules, offline trading, data export, API keys, all M01–M16 resources | Client roles |
| Both, with own part | support tickets, support access grants, subscription, own invoices, usage, erasure requests | Client sees own company. Platform sees only fields needed for the task |

No platform role can be granted in a client workspace. No client role opens the platform console. Support access uses the platform identity with an approved grant and never becomes a client user.

<<VALIDATION>>
Require positive order quantities, valid menu size, all mandatory modifier cardinalities and compatible units. Reject an unavailable option and present a substitute for explicit approval. A dine-in order requires an active table session, takeaway needs a unique pickup reference and delivery requires authorized fulfillment details. Reject inconsistent child totals, zero batch yield, invalid exchange rates and tenders beyond the remaining amount except explicit cash change.

| ID | Field or action | Rule |
|---|---|---|
| VR-01 | Workspace address | 3–40 characters, a–z, 0–9 and hyphen, no hyphen at the start or end, not reserved, unique |
| VR-02 | Company profile | Legal name, phone, address and receipt text are required before the first receipt |
| VR-03 | Owner e-mail | Valid address, confirmed by a link before the owner account is active |
| VR-04 | Plan price | Zero or more, two decimals, currency required |
| VR-05 | Plan change | Preview not older than 10 minutes and use within the new limits |
| VR-06 | Subscription payment | Amount above zero, invoice currency, evidence or verified event |
| VR-07 | Support access | Ticket, named agent, reason of at least 10 characters, at most 4 hours |
| VR-08 | Offline policy | 1–24 hours, cash limit zero or more, block of 50–1,000 receipts |
| VR-09 | Offline event | Valid lease and signature, next device sequence, receipt number inside the reserved range |
| VR-10 | Webhook address | HTTPS and a public network address |

<<ERRORS>>
| Condition | System response | Staff action |
|---|---|---|
| Stale table or check | 409 with current revision | Reload, review the intervening round and retry only the intended change. |
| Missing modifier | 422 with affected group | Select one valid option before firing. |
| Station acknowledgment missing | Retain durable job and show warning | Check the destination, use the approved fallback and acknowledge the original order. |
| Ingredient shortage | Block the affected production start | Review physical availability, substitute with consent or cancel the affected line. |
| Payment uncertain | Keep unresolved tender reference | Use provider inquiry before requesting another payment. |
| Receipt output failed | Keep the posted receipt | Reprint using the same document reference. |
| Unknown workspace address | Neutral 404 page | Check the address with the owner. |
| Token of another company | 401 and security event | Sign in at the correct address. |
| Record of another company | 404 without detail | None. The event is reviewed by operations. |
| Plan limit reached | 409 PLAN_LIMIT_REACHED with limit and use | Upgrade, add an extra or free one place. |
| Module not in plan | 403 FEATURE_NOT_IN_PLAN | Owner reviews the plan. |
| Company profile incomplete | 409 PROFILE_INCOMPLETE with missing fields | Owner completes the profile. |
| Workspace restricted | 403 WORKSPACE_RESTRICTED for settings only | Continue selling. Owner pays the open invoice. |
| Workspace suspended | 403 WORKSPACE_SUSPENDED for new sales | Owner signs in to pay or export. |
| Offline limit reached | Terminal stops new offline sales | Restore the connection or use manual slips. |
| Unsynced events at close | 409 UNSYNCED_EVENTS with terminal | Reconnect the terminal and retry. |

<<SEC_INTRO>>
The most serious risk of this product is showing one company's data to another. SEC-01 and SEC-31 to SEC-35 address this risk and are release-blocking. Verify isolation with at least two companies, several outlets, separate staff sessions, support access, files, caches, live channels, exports and jobs.

<<RPT_INTRO>>
Client reports RPT-01 to RPT-18 cover one company. They state outlet scope, trading date, cutoff, zone, channel and currency. RPT-19 to RPT-22, RPT-24, RPT-26 and RPT-28 are operator reports without client sales or guest data. RPT-23, RPT-25 and RPT-27 are available to the client for its own company. No report combines sales of different companies.

<<INTEGRATION>>
| ID | Interface | Contract and fallback |
|---|---|---|
| INT-01 | Payment service or QR adapter | Verify callbacks, support transaction lookup and reconcile refunds by original merchant reference. |
| INT-02 | Kitchen and bar displays | Deliver ordered revisions with per-device acknowledgment and replay protection. |
| INT-03 | Thermal printers and cash drawers | Pair by outlet. Print original references, record retries and restrict drawer opening to permitted activity. |
| INT-04 | Delivery partner | Map external item codes, option codes, promise time, idempotent order IDs and remittance statements. |
| INT-05 | Customer messaging | Check purpose and recipient permission before dispatch, record delivery outcome and prevent duplicate messages. |
| INT-06 | Accounting export | Balance receipts, fees, tax, inventory and reversal events by currency and source reference. |
| INT-07 | Private artifact storage | Store checksums and authorize receipt reprints and report downloads using current permissions. |
| INT-08 | Client payment accounts | Each company stores its own provider credentials in the secret store. Callbacks identify the company by a unique callback address and verified merchant reference. |
| INT-09 | Subscription payments | Bank transfer or KHQR with manual confirmation first. A hosted card or KHQR provider follows after vendor selection. |
| INT-10 | E-mail delivery | Send invitations, resets, invoices and overdue notices. Record delivery and use a second provider after repeated failure. |
| INT-11 | DNS and certificates | Create certificates for workspace addresses automatically and warn 21 days before expiry. |
| INT-12 | Enterprise identity provider | OpenID Connect with issuer, audience, nonce and verified domain checks. |
| INT-13 | Client webhooks | Signed, at-least-once delivery with event ID, eight attempts and a delivery log. |
| INT-14 | Outlet local bridge | Paired service for printers, drawer and station slips. Works on the local network during an internet outage. |
| INT-15 | Monitoring and status page | Metrics, logs and alerts with tenant ID. The status page does not depend on the main application. |

<<AC_INTRO>>
Use fictional data and at least two companies, BKK Coffee and Riverside Tea. For each test record the action, visible result, stored records and, where relevant, proof that the second company did not change. All tests for tenant isolation must pass before any shared production use.

<<TS_INTRO>>
Use independent clients for concurrency tests, a controllable clock, known stock balances and two companies with overlapping names and numbers. The scenarios describe checks to perform. They are not evidence that the checks have been done.

<<PHASES>>
The phase order puts data separation first and automatic sales last. No duration is stated because team size and pilot dates are open decisions.

| Phase | Scope | Exit gate |
|---|---|---|
| 1 SaaS foundation | Workspace sign-in, forced row-level security, provisioning, company profile, outlets, menu, prices and recipes | Two companies pass all isolation tests and no vendor data appears in a new workspace |
| 2 Selling and operator tools | Tables, orders, kitchen, checks, payments, stock, shift close, plans and limits, platform console and support access | One test company completes a trading day, and support works only with approval |
| 3 Pilot | Purchasing, counts, loyalty, delivery, offline trading, subscription invoices with manual payment confirmation | Two or three real cafés trade for one full month and pay one invoice |
| 4 Reports and scale | Reporting, migration, provider payments for subscriptions, load, recovery and penetration tests | Service targets, one-company restore and independent test pass |
| 5 Growth | Online sign-up, single sign-on, public API and webhooks | Ten new companies start without help from the development team |

**Before phase 1:** decide plans and prices, offline policy, hosting region, legal terms and the pilot clients.

<<RISKS>>
| Risk | Control and verification | Owner |
|---|---|---|
| One company sees another company's data | Two barriers (application and forced row policies), two-company tests on each release, independent penetration test | Technology lead |
| Internet outage stops sales | Offline cash trading, local printing and exercises with the connection cut | Product owner |
| One large client slows others | Limits per company, fair queues and load tests | Operations lead |
| One failure affects all clients | Standby database, gradual release, feature flags and a separate status page | Operations lead |
| Suspension harms a client during service | Delay to trading cutoff, open checks can finish, billing officer can pause | Billing lead |
| Support staff misuse access | Client approval, read-only, time limit and client-visible history | Support lead |
| Prices do not cover cost | Track hosting and support cost per company during the pilot and review plans | Business owner |
| Legal or tax requirements are missed | Written review of terms, invoices and data handling before the paid launch | Legal and finance leads |
| Client-specific requests split the product | One version rule, settings and flags, paid dedicated installation without code changes | Product owner |
| Duplicate kitchen order | Race two sends with one original revision and inspect station jobs. | Service lead |
| Wrong drink due to amendment | Preserve original instructions and require acknowledgment for a changed prepared item. | Bar lead |
| Duplicate stock consumption | Link preparation, waste and remakes by attempt ID. Reconcile lot issues. | Inventory lead |
| Two payments for one check | Use replay keys and provider inquiry after timeouts. | Finance lead |
| Unclear pickup or missed food | Aggregate readiness for every destination and test partial handoff. | Expediter |
| Outage during peak service | Rehearse controlled manual order numbering, print fallback and recovery. | Outlet supervisor |
| Mismatched delivery revenue | Reconcile gross sales, platform fees and received amounts separately. | Finance lead |

