<<APP_A>>
This blueprint is for development, staging and a dedicated installation. Shared production uses the same images on two or more hosts with a managed or replicated database. Keep secrets outside the source repository and pin image versions.

```yaml
services:
  gateway:
    image: ${GATEWAY_IMAGE}
    ports: ["443:443"]
    networks: [edge]
  web:
    image: ${WEB_IMAGE}
    networks: [edge]
  console:
    image: ${CONSOLE_IMAGE}
    networks: [edge]
  api:
    image: ${API_IMAGE}
    env_file: ./secrets/api.env
    networks: [edge, data, outbound]
  worker:
    image: ${WORKER_IMAGE}
    env_file: ./secrets/worker.env
    networks: [data, outbound]
  migrate:
    image: ${API_IMAGE}
    command: ["alembic", "upgrade", "head"]
    env_file: ./secrets/migrate.env
    networks: [data]
    profiles: ["release"]
  pgbouncer:
    image: ${PGBOUNCER_IMAGE}
    environment: {POOL_MODE: transaction}
    env_file: ./secrets/pgbouncer.env
    networks: [data]
  postgres:
    image: ${POSTGRES_IMAGE}
    env_file: ./secrets/postgres.env
    volumes: ["db:/var/lib/postgresql/data"]
    networks: [data]
  redis:
    image: ${REDIS_IMAGE}
    networks: [data]
  objectstore:
    image: ${MINIO_IMAGE}
    command: ["server", "/data"]
    env_file: ./secrets/storage.env
    volumes: ["media:/data"]
    networks: [data]
networks:
  edge: {}
  data: {internal: true}
  outbound: {}
volumes:
  db: {}
  media: {}
```

| Database role | Used by | Rights |
|---|---|---|
| fbpos_owner | Migration job only | Owns tables, used only during release |
| fbpos_app | Tenant API and tenant jobs | Read and write tenant tables under forced row policies |
| fbpos_control | Control-plane API and billing jobs | Global tables and the named tenant columns needed for operation |
| fbpos_backup | Backup job | Reads all rows for backup, no sign-in from application hosts |

<<APP_G>>
Use internal UUIDs, a guest-friendly pickup reference unique within the outlet trading day, and a separate receipt series. Example PP01-RCP-2026-000017 identifies a receipt. A017 identifies a pickup. A station slip adds destination and send revision. An amended slip carries the original reference and a visible change marker. Do not reuse an issued receipt number after void or refund.

Numbers are unique within one company, so two companies may both have PP01-RCP-2026-000017. Platform documents have their own series, unique across the platform.

| Document | Pattern | Example |
|---|---|---|
| Platform invoice | INV-YYYY-NNNNNN | INV-2027-000042 |
| Platform credit note | CRN-YYYY-NNNNNN | CRN-2027-000003 |
| Support ticket | TCK-YYYY-NNNNN | TCK-2027-00031 |
| Offline receipt | Outlet-terminal-OF-number | PP01-T1-OF-001001 |

The wireframes and rules shorten offline receipts to their number, for example 1001. The acceptability of a separate offline series needs confirmation by the tax adviser.

<<APP_I>>
**Companies used in examples**

| Company | Address | Plan | Outlets | Use |
|---|---|---|---|---|
| BKK Coffee | bkkcoffee.pos.example | Growth | 5, including PP01 and SR01 | Main examples |
| Riverside Tea | rivertea.pos.example | Starter, trial | 1 (RT01) | Isolation tests |
| Mekong Bakery | mekongbk.pos.example | Growth | 3 | Short payment example |

**Trading day at BKK Coffee**

The names, menu amounts, tax examples and order references are fictional. At PP01, cashier Chan Lina opens a USD drawer with USD 50. Order A017 contains two USD 3 large iced lattes, one USD 0.50 extra shot on the first latte and one USD 4.50 sandwich. A promotion deducts USD 1. The baseline uses zero service and tax. Additional scenarios use independent test resets.

| Fixture | Calculation | Verified target |
|---|---|---|
| Bill | 2 × USD 3 + USD 0.50 + USD 4.50 − USD 1 | USD 10 due |
| Tender | USD 4 cash + USD 6 verified QR | USD 10 settled, zero outstanding |
| Coffee | 2 × 18 g + 9 g for one extra shot | 45 g issued, 1955 g remain from 2000 g |
| Milk | 2 × 180 ml | 360 ml dairy, or 180 ml dairy and 180 ml oat if one substitute is selected |
| Coffee cost | USD 24 / 2000 g × 45 g | USD 0.54 for the coffee component alone |
| Three guests | USD 3.33 + 3.33 + 3.34 | USD 10 allocated exactly |
| Charge exercise | USD 10 + USD 0.50 service, then example 10% tax on USD 10.50 | USD 1.05 tax and USD 11.55 payable |
| Foreign tender | USD 10 × 4000 KHR/USD | KHR 40000 |
| Drawer | USD 50 + 4 − 2 | USD 52 expected, USD 51 counted, USD 1 shortage |
| Batch yield | USD 4.50 divided by 900 ml | USD 0.005 per ml, so a 20 ml portion costs USD 0.10 |

**SaaS calculations**

| Fixture | Calculation | Verified target |
|---|---|---|
| Trial | 1 March 2027 + 14 days | 15 March 2027 |
| Growth, five outlets | 60 + (5 − 3) × 15, then 10% example tax | USD 90.00 + 9.00 = 99.00 |
| Upgrade | 60 × 15/30 − 25 × 15/30, then 10% example tax | USD 17.50 + 1.75 = 19.25 |
| Short payment | Growth with three outlets 66.00 − 40.00 received | USD 26.00 due |
| Service credit | 5% of 90.00, then 10% example tax | USD 4.50 + 0.45 = 4.95 |
| Overdue dates | 8 March 2027 + 15, 30 and 90 days | 23 March, 7 April and 6 June 2027 |
| Erasure | 6 June 2027 + 90 days | 4 September 2027 |
| Offline sales | 12 receipts, uploaded twice | 12 receipts, USD 84.00 |
| Stock conflict | 45 g needed − 30 g available | 15 g shortage |

<<APP_J>>
| Setting | Proposed example | Implementation control |
|---|---|---|
| DEFAULT_ZONE | Asia/Phnom_Penh | Derive outlet-local calendar and reporting date. |
| TRADING_CUTOFF | 04:00 | Version changes without reopening a prior day. |
| STATION_ACK_SECONDS | 30 | Escalate missed delivery to the expediter. |
| SERVICE_MODE | Counter prepay, table postpay | Apply configured release and settlement sequence. |
| PROVIDER_KEY_ID | Secret alias | Verify callbacks and retain key versions. |
| DATABASE_URL / REDIS_URL | Private service references | Separate API and worker privileges. |
| OUTPUT_PROFILE | Outlet-specific device pairing | Bind KDS, guest print, kitchen fallback and register. |
| BASE_DOMAIN | pos.example | Workspace addresses are created below this name. |
| PLATFORM_HOST | console.example | Control plane is refused on every other host. |
| DEPLOYMENT_MODE | shared | dedicated allows one company only. |
| TENANT_DB_ROLE | fbpos_app | Start-up fails if this role owns tables or can bypass row security. |
| TRIAL_DAYS | 14 | Applies to new trials only. |
| DUNNING_DAYS | 1, 3, 7, 15, 30, 90 | Reminder, restriction, suspension and closure steps. |
| ERASURE_WAIT_DAYS | 90 | Counted from closure. |
| SUPPORT_GRANT_MAX_HOURS | 4 | Upper limit for every grant. |
| OFFLINE_DEFAULTS | 8 hours, USD 500.00, 200 receipts | Used when an outlet policy is created. |
| DEMO_DATA | false | Start-up fails if true in shared production. |

Company values such as name, tax number and receipt text are database records of the tenant, never environment settings or code defaults.

<<APP_K>>
The guest receipt includes outlet, business date, unique reference, item and size, priced options, discounts, service charge, tax, currency, tender and change. Kitchen slips show destination, order, table or pickup, timestamp, edited quantities, options, preparation instructions and revision. Use a conspicuous change or cancellation label for amendments. A public pickup notice uses only the pickup code and counter. Closing sheets identify opening cash, paid-in and paid-out amounts, refunds, drops, expected and counted sums, variance and reviewer.

**Platform invoice.** Operator name and tax details, client billing name and tax number, invoice number, issue and due date, period, plan, quantity, lines, tax rate and amount, total in USD, reference KHR amount with rate, payment instructions and status.

**Overdue notice.** Company, invoice, amount, days overdue, next step with date, what still works, and how to pay or contact billing.

**Offline receipt.** Normal receipt content plus the offline number and the words "Issued offline" in English and Khmer.

**Erasure certificate.** Company code, request, execution time, table names with row counts, backup expiry date and approvers. It contains no personal data.

<<APP_L>>
### L.1 New client data

Inventory legacy outlet codes, menu variants, ingredient units, recipes, opening lots, outstanding checks, customer points and unsettled provider references. Import in dependency order into staging and retain source-to-target keys. Reject orphan components, conflicting prices, ambiguous units and duplicate provider IDs. Verify ten representative recipes and reconcile opening stock, point balances, cash and unpaid orders by outlet. Freeze legacy posting, apply the final delta, rehearse a real device workflow with test funds and obtain separate stock and finance sign-off. Preserve a rollback snapshot and reconcile any external activity before resuming on either system. Import always runs inside one company and refuses a file that names another company.

### L.2 Moving the existing single-company system

The existing CFMS-BMC application already stores tenant_id and filters signed-in reads by company and outlet. A code check on 31 December 2026 found the gaps below. They must be closed before a second company is added.

| Finding | Required change | Requirement area |
|---|---|---|
| Login searches the name or e-mail across all companies and takes the first match | Resolve the workspace first, then search inside it | BR-AUT-01 |
| An unknown login name is recorded under the first company in the table | Record it under the resolved workspace, or in platform security logs when unknown | BR-AUT-01 |
| PostgreSQL row-level security is not installed (listed as partial in the project's traceability file) | Add forced policies, separate roles and transaction context | BR-TEN-05 |
| The company table has ICT BMC values as defaults for tax number, phone, e-mail, address and receipt text | Remove defaults and require client entry | BR-TEN-02 |
| A company is created only by the demonstration seed | Add provisioning | BR-TEN-01 |
| No automated test with a second company was found | Add two-company tests for all endpoints and jobs | BR-TEN-05 |

**Steps**

1. Back up and restore a copy for rehearsal.
2. Add composite keys and check that no row lacks tenant_id.
3. Add workspace addresses and give the existing company its own address.
4. Install row policies on the copy and compare all report totals before and after.
5. Create a second test company and run the isolation tests.
6. Repeat on production at a trading cutoff, with the backup kept for rollback.

<<APP_M>>
| Decision | Proposed baseline | Owner and status |
|---|---|---|
| SaaS model | Shared application and database for most clients, dedicated installation as an exception | Business owner, pending |
| Plans and prices | Starter USD 25, Growth USD 60 with three outlets, extra outlet USD 15, annual price equals ten months | Business owner, pending |
| Trial | 14 days without a payment method | Business owner, pending |
| Overdue policy | Reminders at 1, 3 and 7 days, restriction at 15, suspension at 30, closure at 90 | Billing and legal leads, pending |
| Offline trading | Cash only, 8 hours, USD 500.00 per terminal, off by default | Product owner and pilot clients, pending |
| Offline receipt series | Separate reserved numbers | Tax adviser, pending |
| Subscription tax and invoices | Example 10% tax, separate operator invoice series | Licensed tax adviser, pending |
| Hosting region and provider | One region with two zones, backups in a separate account | Technology lead, pending |
| Data rules and contract | Terms, privacy notice, data-processing terms, erasure after 90 days | Legal adviser, pending |
| Service target | 99.9% per month and 5% credit when missed | Business and operations leads, pending |
| Subscription payment provider | Manual confirmation in the pilot, provider selected before phase 4 | Finance lead, pending |
| Support hours | Response targets of NFR-64 during contracted hours | Support lead, pending |
| Product name and domain | Placeholder pos.example is used | Business owner, pending |
| Scope | ICT BMC, Cambodia. Multi-outlet cafés and restaurants with dine-in, takeaway and delivery partner intake | Business owner, pending |
| Service policy | Counter payment before firing, dine-in payment after service, explicit pickup readiness, 04:00 trading cutoff | Outlet manager, pending |
| Production and stock | Issue ingredients at preparation start. Verify actual recipes, yields, lot allocation, shortages, remakes and waste policy | Bar and kitchen leads, pending |
| Commercial policy | Approve discounts, loyalty earning, comp limits, refund rules, fees and allocation rounding | Finance lead, pending |
| Localization | English and Khmer, USD and KHR, Asia/Phnom_Penh. Confirm applicable tax, service charges, receipts and exchange source | Local adviser and finance lead, pending |
| Vendors | Select supported payment and QR providers, delivery integration, printer models, display terminals and messaging providers | Integration lead, pending |
| Continuity | Confirm on-premises or cloud topology, manual outage process, acceptable downtime and recovery tests | Operations lead, pending |
| Technology | Next.js, TypeScript, Tailwind CSS, shadcn/ui, FastAPI, Pydantic, SQLAlchemy 2, PostgreSQL RLS, Redis, MinIO/S3, Docker Compose, JWT and RBAC | Technical lead, pending |
| Personal data | Define customer contact and delivery retention, export approval and disposal holds | Privacy lead, pending |
