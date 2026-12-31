<<DOC_CONTROL>>
### 2.1 Ownership and intended use

ICT BMC Enterprise Software Engineering Division maintains this proposed baseline. It describes one shared service used by many café and restaurant companies. Client representatives, product, development, test, finance and support teams use it.

### 2.2 Approval register

| Decision owner | Responsibility | Status |
|---|---|---|
| Business owner | SaaS model, plans, prices, contract terms and launch | Pending |
| Product owner | Module scope, offline policy and phase order | Pending |
| Finance lead and tax adviser | Subscription invoices, tax, revenue recognition and payment methods | Pending |
| Technology lead | Tenant isolation, hosting, recovery and release process | Pending |
| Privacy and legal lead | Data ownership, support access, retention and erasure | Pending |
| Support lead | Response targets and support access procedure | Pending |
| Pilot client representatives | Usability, Khmer texts and trading workflow | Pending |

### 2.3 Change control

Each change request names the affected requirement IDs, effect on client data separation, effect on existing subscriptions, and the acceptance tests. A change to tenant isolation needs approval by the technology lead and a second reviewer.

### 2.4 Relationship to the first specification

This document is based on ICTBMC-FBPOS-SRS-2026-001 version 1.0, which describes one company with several branches. Requirements FR-001 to FR-136, NFR-01 to NFR-45, SEC-01 to SEC-30, workflows WF-01 to WF-15, reports RPT-01 to RPT-18 and test scenarios TS-001 to TS-086 keep their numbers. SaaS requirements follow after them. The first specification stays valid for the single-company product.

<<REVISION>>
| Version | Date | Change | Status |
|---|---|---|---|
| 1.0 | 31 December 2026 | First SaaS edition: baseline POS modules M01–M16 plus SaaS modules M17–M24 | Draft |

<<INTRO>>
### 5.1 Purpose

This specification defines a POS service that ICT BMC operates for many independent café and restaurant companies. It states how each company gets a workspace, how its data stays separate, how it pays for the service, and how it continues to sell during an internet outage.

### 5.2 Scope

**Included:** all POS functions of the first specification (menu, orders, kitchen, checks, payments, recipes, stock, purchasing, counts, loyalty, delivery intake, shift close and reports), and eight SaaS modules: tenant onboarding, plans, subscription billing, workspace sign-in, platform administration and support, offline continuity, data governance, and an optional public API.

**Not included:** a consumer delivery marketplace, payroll, route optimization, full accounting, direct guest self-ordering, resale by partners under their own brand, and moving guest payments through ICT BMC accounts. Guest payments go directly to each client's own payment provider account.

### 5.3 Terms

| Term | Meaning |
|---|---|
| Tenant | One client company in the system. All its branches, staff and data belong to it. |
| Workspace | The tenant's private area, opened at its own web address. |
| Outlet or branch | One shop of a tenant. A tenant can have many outlets. |
| Platform operator | ICT BMC, which runs the service. |
| Tenant plane | Functions used by client staff inside one workspace. |
| Control plane | Functions used by the platform operator to run the service. |
| Realm | Separate group of accounts and tokens. Client staff and platform staff have different realms. |
| Entitlement | A limit or module that a tenant may use under its plan. |
| Row-level security | PostgreSQL rule that lets a query see only rows of the current tenant. |
| Offline lease | Signed permission for one terminal to sell for cash without internet for a limited time. |
| Trading cutoff | Local time at which one business day ends, for example 04:00. |
| Order | The guest request and its revision history across service rounds. |
| Check | The financial allocation of some or all ordered quantities. A check may have multiple tenders. |
| Station ticket | Work assigned to one destination for a specific send revision, such as Bar or Kitchen. |
| Fire | Release approved order lines to their assigned preparation station. |
| KDS | Kitchen display system used at the bar, hot kitchen or expediting counter. |
| Recipe issue | Signed stock movement for the ingredients used in one actual preparation. |
| Comp | An authorized complimentary charge adjustment that retains the production record. |
| Trading date | Outlet reporting date determined by the local cutoff, independently of calendar midnight. |

### 5.4 References

| Reference | Use |
|---|---|
| ICTBMC-FBPOS-SRS-2026-001, version 1.0 | Functional baseline for M01–M16 |
| ISO/IEC/IEEE 29148:2018 | Structure and quality of requirements |
| OWASP ASVS 5.0 | Security verification checklist |
| Applicable Cambodian tax, e-commerce and data rules | To be confirmed by qualified advisers (Appendix M) |

<<OVERALL_INTRO>>
### 6.1 Product perspective

ICT BMC runs one shared application and one shared database. Each company opens its own address, for example bkkcoffee.pos.example, and sees only its own data. ICT BMC staff use a separate platform console that shows company status and technical health but no client sales or guest data. A large client can use a dedicated installation of the same version.

**Main design decisions**

| Decision | Choice | Reason |
|---|---|---|
| Data separation | Shared tables with tenant_id and forced PostgreSQL row-level security | One schema to maintain, with a second barrier if application code has an error |
| Company selection | Workspace address before sign-in | Two companies can use the same login name safely |
| Staff accounts | One account per company, no account shared between companies | Simple responsibility and simple removal |
| Unpaid subscription | Selling stops last, and only at a trading cutoff | A restaurant must be able to finish its service |
| Internet outage | Limited cash sales from the terminal, synchronized later | A cloud POS that stops during an outage is not acceptable to a café |
| Support | Read-only access after client approval | Clients keep control of their business data |

<<OVERALL_REST>>
### 6.3 User classes

<<USER_CLASSES>> 

### 6.4 Operating environment

- **Client side:** current Chrome or Edge on Windows, Android tablets and iPads. Approved receipt printers and cash drawers connect through the outlet's local bridge.
- **Offline trading:** needs an installed web application on an approved terminal and the local bridge for printing.
- **Server side:** Linux containers, PostgreSQL, Redis and S3-compatible storage in one hosting region with a standby zone. The region is an open decision.
- **Addresses:** client workspaces, platform console, public site and status page each have a separate host name.

### 6.5 Constraints

- All shared companies use the same software version. No client gets a private code branch.
- Card and QR payments need an internet connection and are refused offline.
- An outlet without offline trading uses numbered manual slips during an outage, as in the first specification.
- The platform never holds guest payment money.
- Tax rates are settings with an effective date. The 10% rate in this document is an example.

### 6.6 Assumptions

- ICT BMC provides support during the trading hours promised in the contract.
- Each client names one owner who accepts the terms and approves support access.
- Clients supply their own menu, recipes, prices, tax settings and payment provider account.
- The first clients pay by bank transfer or KHQR and are confirmed by a billing officer.

<<FR_INTRO>>
Requirements for M01 to M16 are taken from the first specification and now apply separately inside each company. Requirements for M17 to M24 are new. M marks a mandatory requirement and O an optional one. Section 22 gives the measurable result for each requirement.

