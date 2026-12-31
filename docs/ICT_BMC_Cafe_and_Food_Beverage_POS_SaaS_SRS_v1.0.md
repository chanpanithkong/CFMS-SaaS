# 2. Document Control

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

# 3. Revision History

| Version | Date | Change | Status |
|---|---|---|---|
| 1.0 | 31 December 2026 | First SaaS edition: baseline POS modules M01–M16 plus SaaS modules M17–M24 | Draft |

[[TOC]]
# 5. Introduction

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

# 6. Overall Description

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

[[FIG:context|System context of the Café and Food & Beverage POS, SaaS Edition]]
### 6.2 Product Functions Summary

The FBPOS-SaaS consists of 24 modules. The dependency column lists modules whose services or data the module requires; the phase column refers to Section 24.

| Module ID | Module Name | Required Capabilities | Depends on | Phase | Type | FRs |
|---|---|---|---|---|---|---|
| M01 | Outlet administration | outlets, terminals, users, grants | M17 Tenant provisioning, M20 Workspace sign-in | 1 | Core | 8 |
| M02 | Menu and modifiers | menu items, variants, modifier groups, options | IAM and outlet scope | 1 | Core | 10 |
| M03 | Prices, deals and charges | price books, offers, charges, overrides | IAM and outlet scope | 1 | Core | 8 |
| M04 | Tables and guest service | areas, dining tables, table sessions, seat allocations | IAM and outlet scope | 2 | Core | 8 |
| M05 | Order entry and fulfillment | orders, order lines, line options, handoffs | IAM and outlet scope | 2 | Core | 10 |
| M06 | Kitchen and barista display | stations, tickets, ticket items, remakes | IAM and outlet scope | 2 | Core | 10 |
| M07 | Checks, splitting and receipts | checks, check lines, splits, receipts | IAM and outlet scope | 2 | Core | 10 |
| M08 | Payments and refunds | tenders, payment events, refunds, fx rates | IAM and outlet scope | 2 | Core | 8 |
| M09 | Recipes and batch preparation | recipes, components, prep batches, usage events | IAM and outlet scope | 1 | Core | 8 |
| M10 | Ingredients and outlet stock | ingredients, lots, movements, locations | IAM and outlet scope | 2 | Core | 8 |
| M11 | Purchasing and branch transfers | suppliers, purchase orders, goods receipts, transfers | IAM and outlet scope | 3 | Core | 8 |
| M12 | Waste and stock counts | waste, counts, count lines, adjustments | IAM and outlet scope | 3 | Core | 8 |
| M13 | Customers and loyalty | customers, loyalty rules, point events, consents | IAM and outlet scope | 3 | Core | 8 |
| M14 | Pickup and delivery | channel orders, pickup queue, dispatches, partner settlements | IAM and outlet scope | 3 | Core | 8 |
| M15 | Shift close and accounting | shifts, cash entries, closings, journals | IAM and outlet scope | 2 | Core | 8 |
| M16 | Reporting and audit | report runs, audit events, imports, device jobs | IAM and outlet scope | 4 | Core | 8 |
| M17 | Tenant onboarding and lifecycle | workspace provisioning, addresses, company profile, go-live checklist, status changes | PLN, AUT | 1 | Core | 10 |
| M18 | Plans and entitlements | plan versions, limits, module switches, add-ons, usage, exceptions | TEN | 2 | Core | 8 |
| M19 | Subscriptions and billing | trials, renewals, plan changes, platform invoices, payments, overdue follow-up, credit notes | TEN, PLN | 3 | Core | 13 |
| M20 | Workspace sign-in and security | workspace lookup, sessions, second factor, invitations, password reset, security rules, single sign-on | TEN, IAM | 1 | Core | 10 |
| M21 | Platform administration and support | platform users, support tickets, approved access, health, notices, incidents, feature release, audit | TEN, AUT | 2 | Core | 9 |
| M22 | Offline continuity | offline limits, leases, local cash sales, synchronization, conflicts | ORD, BIL, PAY, FIN | 3 | Core | 8 |
| M23 | Tenant data governance | isolation, export, erasure, retention, one-company restore | TEN, all data modules | 1 | Core | 7 |
| M24 | Public API and webhooks | API keys, request limits, signed event notifications | AUT, PLN | 5 | Optional | 4 |

[[FIG:modules|Module dependency map]]
### 6.3 User classes

| Role code | User class (role) | Characteristics and typical use | Main modules |
|---|---|---|---|
| ADM | Administrator | Assigned duties in outlet administration. | IAM, TEN, PLN, AUT, PAD, OFF, DEV |
| MENU | Menu manager | Assigned duties in menu and modifiers, prices, deals and charges. | MNU, PRC |
| WAIT | Server | Assigned duties in tables and guest service, pickup and delivery, menu and modifiers, order entry and fulfillment, checks, splitting and receipts, kitchen and barista display. | MNU, FLR, ORD, KDS, BIL, DLV |
| CASH | Cashier | Assigned duties in order entry and fulfillment, checks, splitting and receipts, menu and modifiers, tables and guest service, kitchen and barista display, payments and refunds, shift close and accounting, customers and loyalty, pickup and delivery, reporting and audit. | MNU, FLR, ORD, KDS, BIL, PAY, CRM, DLV, FIN, RPT, OFF |
| COOK | Station operator | Assigned duties in kitchen and barista display, order entry and fulfillment, recipes and batch preparation, waste and stock counts. | ORD, KDS, REC, CNT |
| FIN | Finance officer | Assigned duties in payments and refunds, shift close and accounting, checks, splitting and receipts, reporting and audit, pickup and delivery. | BIL, PAY, DLV, FIN, RPT, SUB |
| CHEF | Recipe manager | Assigned duties in recipes and batch preparation, menu and modifiers, ingredients and outlet stock, waste and stock counts, kitchen and barista display. | MNU, KDS, REC, INV, CNT |
| STOCK | Stock controller | Assigned duties in ingredients and outlet stock, waste and stock counts, purchasing and branch transfers, recipes and batch preparation. | REC, INV, PUR, CNT |
| BUY | Purchasing officer | Assigned duties in purchasing and branch transfers, ingredients and outlet stock. | INV, PUR |
| LEAD | Outlet supervisor | Assigned duties in customers and loyalty, prices, deals and charges, order entry and fulfillment, checks, splitting and receipts, payments and refunds, shift close and accounting, waste and stock counts, kitchen and barista display, purchasing and branch transfers, reporting and audit. | PRC, ORD, KDS, BIL, PAY, PUR, CNT, CRM, FIN, RPT, PAD, OFF |
| AUD | Business auditor | Assigned duties in reporting and audit, checks, splitting and receipts, shift close and accounting, ingredients and outlet stock, payments and refunds, kitchen and barista display. | KDS, BIL, PAY, INV, FIN, RPT, AUT, PAD |
| SYS | Service worker | Assigned duties in outlet administration, menu and modifiers, prices, deals and charges, tables and guest service, order entry and fulfillment, kitchen and barista display, checks, splitting and receipts, payments and refunds, recipes and batch preparation, ingredients and outlet stock, purchasing and branch transfers, waste and stock counts, customers and loyalty, pickup and delivery, shift close and accounting, reporting and audit. | IAM, MNU, PRC, FLR, ORD, KDS, BIL, PAY, REC, INV, PUR, CNT, CRM, DLV, FIN, RPT, TEN, PLN, SUB, AUT, PAD, OFF, DGV, DEV |
| OWN | Tenant owner | Client's business owner. Manages the company profile, subscription, security policy, support approvals and data export of one company. | IAM, RPT, TEN, PLN, SUB, AUT, PAD, OFF, DGV, DEV |
| PADM | Platform administrator | Operator staff. Provisions companies, manages plans, flags and platform users. Has no access to client sales data. | TEN, PLN, SUB, PAD, DGV |
| PSUP | Support agent | Operator staff. Handles tickets and views a workspace only under a client-approved, read-only grant. | TEN, PLN, PAD |
| PFIN | Platform billing officer | Operator staff. Issues subscription invoices, confirms payments and prepares credit notes. | TEN, PLN, SUB, PAD |
| POPS | Platform operations engineer | Operator staff. Watches health, manages incidents and runs approved restores and isolation checks. | TEN, PAD, OFF, DGV |
 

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

# 7. Functional Requirements

Requirements for M01 to M16 are taken from the first specification and now apply separately inside each company. Requirements for M17 to M24 are new. M marks a mandatory requirement and O an optional one. Section 22 gives the measurable result for each requirement.


### 7.0 Requirement Summary by Module

| Module | Mandatory (M) | Optional (O) | Total | FR range |
|---|---|---|---|---|
| M01 Outlet administration | 8 | 0 | 8 | FR-001 – FR-008 |
| M02 Menu and modifiers | 10 | 0 | 10 | FR-009 – FR-018 |
| M03 Prices, deals and charges | 8 | 0 | 8 | FR-019 – FR-026 |
| M04 Tables and guest service | 8 | 0 | 8 | FR-027 – FR-034 |
| M05 Order entry and fulfillment | 10 | 0 | 10 | FR-035 – FR-044 |
| M06 Kitchen and barista display | 10 | 0 | 10 | FR-045 – FR-054 |
| M07 Checks, splitting and receipts | 10 | 0 | 10 | FR-055 – FR-064 |
| M08 Payments and refunds | 8 | 0 | 8 | FR-065 – FR-072 |
| M09 Recipes and batch preparation | 8 | 0 | 8 | FR-073 – FR-080 |
| M10 Ingredients and outlet stock | 8 | 0 | 8 | FR-081 – FR-088 |
| M11 Purchasing and branch transfers | 8 | 0 | 8 | FR-089 – FR-096 |
| M12 Waste and stock counts | 8 | 0 | 8 | FR-097 – FR-104 |
| M13 Customers and loyalty | 8 | 0 | 8 | FR-105 – FR-112 |
| M14 Pickup and delivery | 8 | 0 | 8 | FR-113 – FR-120 |
| M15 Shift close and accounting | 8 | 0 | 8 | FR-121 – FR-128 |
| M16 Reporting and audit | 8 | 0 | 8 | FR-129 – FR-136 |
| M17 Tenant onboarding and lifecycle | 9 | 1 | 10 | FR-137 – FR-146 |
| M18 Plans and entitlements | 8 | 0 | 8 | FR-147 – FR-154 |
| M19 Subscriptions and billing | 13 | 0 | 13 | FR-155 – FR-167 |
| M20 Workspace sign-in and security | 9 | 1 | 10 | FR-168 – FR-177 |
| M21 Platform administration and support | 9 | 0 | 9 | FR-178 – FR-186 |
| M22 Offline continuity | 8 | 0 | 8 | FR-187 – FR-194 |
| M23 Tenant data governance | 7 | 0 | 7 | FR-195 – FR-201 |
| M24 Public API and webhooks | 0 | 4 | 4 | FR-202 – FR-205 |
| Total | 199 | 6 | 205 |  |

### 7.1 M01 Outlet administration

*Capabilities:* outlets, terminals, users, grants. *Depends on:* M17 Tenant provisioning, M20 Workspace sign-in.

| Req ID | Prio | Requirement Title | Detailed Functional Specification |
|---|---|---|---|
| FR-001 | M | Assign each outlet its own trading-day cutoff and time zone | The system shall assign each outlet its own trading-day cutoff and time zone. **Acceptance:** AC-001 (Section 22). **Trace:** Rules: BR-IAM-01; Tables: outlets; API: API-IAM-005; UI: UI-IAM-01 |
| FR-002 | M | Protect the historical outlet identity on receipts | The system shall protect the historical outlet identity on receipts. **Acceptance:** AC-002 (Section 22). **Trace:** Rules: BR-IAM-01; Tables: outlets; API: API-IAM-003; UI: UI-IAM-01 |
| FR-003 | M | Pair a register to one approved outlet | The system shall pair a register to one approved outlet. **Acceptance:** AC-003 (Section 22). **Trace:** Rules: BR-IAM-02; Tables: terminals; API: API-IAM-011; UI: UI-IAM-02 |
| FR-004 | M | Invalidate a retired terminal's active access | The system shall invalidate a retired terminal's active access. **Acceptance:** AC-004 (Section 22). **Trace:** Rules: BR-IAM-02; Tables: terminals; API: API-IAM-012; UI: UI-IAM-02 |
| FR-005 | M | Disable active staff sessions after account suspension | The system shall disable active staff sessions after account suspension. **Acceptance:** AC-005 (Section 22). **Trace:** Tables: users; API: API-IAM-018; UI: UI-IAM-03 |
| FR-006 | M | Require a second factor for administrative work | The system shall require a second factor for administrative work. **Acceptance:** AC-006 (Section 22). **Trace:** Tables: users; API: API-IAM-016; UI: UI-IAM-03 |
| FR-007 | M | Restrict staff duties by active outlet and role | The system shall restrict staff duties by active outlet and role. **Acceptance:** AC-007 (Section 22). **Trace:** Tables: grants; API: API-IAM-024; UI: UI-IAM-04 |
| FR-008 | M | Expire temporary cover at the configured instant | The system shall expire temporary cover at the configured instant. **Acceptance:** AC-008 (Section 22). **Trace:** Tables: grants; API: API-IAM-025; UI: UI-IAM-04 |

### 7.2 M02 Menu and modifiers

*Capabilities:* menu items, variants, modifier groups, options. *Depends on:* IAM and outlet scope.

| Req ID | Prio | Requirement Title | Detailed Functional Specification |
|---|---|---|---|
| FR-009 | M | Publish bilingual menu names and a preparation destination | The system shall publish bilingual menu names and a preparation destination. **Acceptance:** AC-009 (Section 22). **Trace:** Rules: BR-MNU-01; Tables: menu_items; API: API-MNU-005; UI: UI-MNU-01 |
| FR-010 | M | Keep retired dishes on historical checks | The system shall keep retired dishes on historical checks. **Acceptance:** AC-010 (Section 22). **Trace:** Rules: BR-MNU-01; Tables: menu_items; API: API-MNU-006; UI: UI-MNU-01 |
| FR-011 | M | Resolve the price and recipe for the selected size | The system shall resolve the price and recipe for the selected size. **Acceptance:** AC-011 (Section 22). **Trace:** Rules: BR-MNU-02; Tables: variants; API: API-MNU-012; UI: UI-MNU-02 |
| FR-012 | M | Prevent accidental substitutions between sizes | The system shall prevent accidental substitutions between sizes. **Acceptance:** AC-012 (Section 22). **Trace:** Rules: BR-MNU-02; Tables: variants; API: API-MNU-010; UI: UI-MNU-02 |
| FR-013 | M | Enforce minimum and maximum option counts before sending | The system shall enforce minimum and maximum option counts before sending. **Acceptance:** AC-013 (Section 22). **Trace:** Tables: modifier_groups; API: API-MNU-018; UI: UI-MNU-03 |
| FR-014 | M | Preserve display order for fast counter entry | The system shall preserve display order for fast counter entry. **Acceptance:** AC-014 (Section 22). **Trace:** Tables: modifier_groups; API: API-MNU-016; UI: UI-MNU-03 |
| FR-015 | M | Carry the charged option and its ingredient changes into preparation | The system shall carry the charged option and its ingredient changes into preparation. **Acceptance:** AC-015 (Section 22). **Trace:** Rules: BR-MNU-04; Tables: options; API: API-MNU-024; UI: UI-MNU-04, UI-ORD-05 |
| FR-016 | M | Replace the default ingredient when an alternative is selected | The system shall replace the default ingredient when an alternative is selected. **Acceptance:** AC-016 (Section 22). **Trace:** Rules: BR-MNU-04; Tables: options; API: API-MNU-022; UI: UI-MNU-04, UI-ORD-05 |
| FR-017 | M | Channel availability | The system shall filter menu items and size choices by outlet, channel and scheduled availability before accepting an order. **Acceptance:** AC-017 (Section 22). **Trace:** Tables: menu_items, variants; API: API-MNU-003, API-MNU-010; UI: UI-MNU-01, UI-MNU-02 |
| FR-018 | M | Meal deal routing | The system shall expand a configured combo into separately routed preparation components and a single agreed guest price. **Acceptance:** AC-018 (Section 22). **Trace:** Tables: menu_items, order_lines, ticket_items; API: API-MNU-005, API-ORD-003; UI: UI-MNU-01, UI-ORD-01, UI-ORD-05 |

### 7.3 M03 Prices, deals and charges

*Capabilities:* price books, offers, charges, overrides. *Depends on:* IAM and outlet scope.

| Req ID | Prio | Requirement Title | Detailed Functional Specification |
|---|---|---|---|
| FR-019 | M | Resolve a single effective price book by channel, outlet and time | The system shall resolve a single effective price book by channel, outlet and time. **Acceptance:** AC-019 (Section 22). **Trace:** Rules: BR-PRC-01; Tables: price_books; API: API-PRC-005; UI: UI-PRC-01 |
| FR-020 | M | Reject overlapping rules with identical priority | The system shall reject overlapping rules with identical priority. **Acceptance:** AC-020 (Section 22). **Trace:** Rules: BR-PRC-01; Tables: price_books; API: API-PRC-003; UI: UI-PRC-01 |
| FR-021 | M | Apply one eligible offer to qualifying quantities under a declared stacking policy | The system shall apply one eligible offer to qualifying quantities under a declared stacking policy. **Acceptance:** AC-021 (Section 22). **Trace:** Rules: BR-PRC-02; Tables: offers; API: API-PRC-011; UI: UI-PRC-02 |
| FR-022 | M | Use a half-open promotional window | The system shall use a half-open promotional window. **Acceptance:** AC-022 (Section 22). **Trace:** Rules: BR-PRC-02; Tables: offers; API: API-PRC-012; UI: UI-PRC-02 |
| FR-023 | M | Calculate service charges using the configured discounted base | The system shall calculate service charges using the configured discounted base. **Acceptance:** AC-023 (Section 22). **Trace:** Tables: charges; API: API-PRC-018; UI: UI-PRC-03 |
| FR-024 | M | Separate inclusive tax from additional tax | The system shall separate inclusive tax from additional tax. **Acceptance:** AC-024 (Section 22). **Trace:** Tables: charges; API: API-PRC-016; UI: UI-PRC-03 |
| FR-025 | M | Require independent approval above the cashier's discount ceiling | The system shall require independent approval above the cashier's discount ceiling. **Acceptance:** AC-025 (Section 22). **Trace:** Tables: overrides; API: API-PRC-024; UI: UI-PRC-04 |
| FR-026 | M | Retain the exact before-and-after amounts | The system shall retain the exact before-and-after amounts. **Acceptance:** AC-026 (Section 22). **Trace:** Tables: overrides; API: API-PRC-025; UI: UI-PRC-04 |

### 7.4 M04 Tables and guest service

*Capabilities:* areas, dining tables, table sessions, seat allocations. *Depends on:* IAM and outlet scope.

| Req ID | Prio | Requirement Title | Detailed Functional Specification |
|---|---|---|---|
| FR-027 | M | Group tables by outlet and service area | The system shall group tables by outlet and service area. **Acceptance:** AC-027 (Section 22). **Trace:** Rules: BR-FLR-01; Tables: areas; API: API-FLR-005; UI: UI-FLR-01 |
| FR-028 | M | Retire an empty area without removing table history | The system shall retire an empty area without removing table history. **Acceptance:** AC-028 (Section 22). **Trace:** Rules: BR-FLR-01; Tables: areas; API: API-FLR-003; UI: UI-FLR-01 |
| FR-029 | M | Serialize opening a table session across serving devices | The system shall serialize opening a table session across serving devices. **Acceptance:** AC-029 (Section 22). **Trace:** Rules: BR-FLR-02; Tables: dining_tables; API: API-FLR-011; UI: UI-FLR-02 |
| FR-030 | M | Warn before seating more guests than configured capacity | The system shall warn before seating more guests than configured capacity. **Acceptance:** AC-030 (Section 22). **Trace:** Rules: BR-FLR-02; Tables: dining_tables; API: API-FLR-012; UI: UI-FLR-02 |
| FR-031 | M | Transfer an open party without reissuing sent food | The system shall transfer an open party without reissuing sent food. **Acceptance:** AC-031 (Section 22). **Trace:** Tables: table_sessions; API: API-FLR-018; UI: UI-FLR-03 |
| FR-032 | M | Combine compatible open sessions while preserving origin references | The system shall combine compatible open sessions while preserving origin references. **Acceptance:** AC-032 (Section 22). **Trace:** Tables: table_sessions; API: API-FLR-019; UI: UI-FLR-03 |
| FR-033 | M | Assign individual items to guest seats for bill splitting | The system shall assign individual items to guest seats for bill splitting. **Acceptance:** AC-033 (Section 22). **Trace:** Tables: seat_allocations; API: API-FLR-025; UI: UI-FLR-04 |
| FR-034 | M | Retain unassigned shared items until explicitly allocated | The system shall retain unassigned shared items until explicitly allocated. **Acceptance:** AC-034 (Section 22). **Trace:** Tables: seat_allocations; API: API-FLR-023; UI: UI-FLR-04 |

### 7.5 M05 Order entry and fulfillment

*Capabilities:* orders, order lines, line options, handoffs. *Depends on:* IAM and outlet scope.

| Req ID | Prio | Requirement Title | Detailed Functional Specification |
|---|---|---|---|
| FR-035 | M | Support dine-in, takeaway and delivery with channel-specific required fields | The system shall support dine-in, takeaway and delivery with channel-specific required fields. **Acceptance:** AC-035 (Section 22). **Trace:** Rules: BR-ORD-01; Tables: orders; API: API-ORD-005; UI: UI-ORD-01, UI-ORD-05 |
| FR-036 | M | Send only unsent changes on the next submission | The system shall send only unsent changes on the next submission. **Acceptance:** AC-036 (Section 22). **Trace:** Rules: BR-ORD-01; Tables: orders; API: API-ORD-003; UI: UI-ORD-01, UI-ORD-05 |
| FR-037 | M | Snapshot price, route and requested preparation for each order line | The system shall snapshot price, route and requested preparation for each order line. **Acceptance:** AC-037 (Section 22). **Trace:** Rules: BR-ORD-02; Tables: order_lines; API: API-ORD-011; UI: UI-ORD-02, UI-ORD-05 |
| FR-038 | M | Preserve the original revision when editing sent food | The system shall preserve the original revision when editing sent food. **Acceptance:** AC-038 (Section 22). **Trace:** Rules: BR-ORD-02; Tables: order_lines; API: API-ORD-009; UI: UI-ORD-02, UI-ORD-05 |
| FR-039 | M | Persist each option separately from free-text instructions | The system shall persist each option separately from free-text instructions. **Acceptance:** AC-039 (Section 22). **Trace:** Tables: line_options; API: API-ORD-017; UI: UI-ORD-03 |
| FR-040 | M | Reject options belonging to another menu item | The system shall reject options belonging to another menu item. **Acceptance:** AC-040 (Section 22). **Trace:** Tables: line_options; API: API-ORD-015; UI: UI-ORD-03 |
| FR-041 | M | Show completed and outstanding station items before handoff | The system shall show completed and outstanding station items before handoff. **Acceptance:** AC-041 (Section 22). **Trace:** Tables: handoffs; API: API-ORD-023; UI: UI-ORD-04, UI-KDS-05 |
| FR-042 | M | Record the person and time responsible for release | The system shall record the person and time responsible for release. **Acceptance:** AC-042 (Section 22). **Trace:** Tables: handoffs; API: API-ORD-021; UI: UI-ORD-04, UI-KDS-05 |
| FR-043 | M | Payment and release sequence | The system shall require confirmed payment before releasing a prepay order and allow authorized table rounds before final settlement. **Acceptance:** AC-043 (Section 22). **Trace:** Tables: orders, tenders, tickets; API: API-ORD-003, API-PAY-006; UI: UI-ORD-01, UI-ORD-05, UI-BIL-05, UI-PAY-01 |
| FR-044 | M | Special preparation notes | The system shall preserve a guest-reported dietary request verbatim and require station acknowledgment if the request is flagged for review. **Acceptance:** AC-044 (Section 22). **Trace:** Tables: order_lines, tickets; API: API-ORD-009, API-KDS-011; UI: UI-ORD-02, UI-ORD-05, UI-KDS-02, UI-KDS-05 |

### 7.6 M06 Kitchen and barista display

*Capabilities:* stations, tickets, ticket items, remakes. *Depends on:* IAM and outlet scope.

| Req ID | Prio | Requirement Title | Detailed Functional Specification |
|---|---|---|---|
| FR-045 | M | Route drinks and hot food to distinct assigned preparation stations | The system shall route drinks and hot food to distinct assigned preparation stations. **Acceptance:** AC-045 (Section 22). **Trace:** Rules: BR-KDS-01; Tables: stations; API: API-KDS-005; UI: UI-KDS-01 |
| FR-046 | M | Use an approved fallback route when the display is unavailable | The system shall use an approved fallback route when the display is unavailable. **Acceptance:** AC-046 (Section 22). **Trace:** Rules: BR-KDS-01; Tables: stations; API: API-KDS-003; UI: UI-KDS-01 |
| FR-047 | M | Deduplicate ticket dispatch by order, station and send revision | The system shall deduplicate ticket dispatch by order, station and send revision. **Acceptance:** AC-047 (Section 22). **Trace:** Rules: BR-KDS-02; Tables: tickets; API: API-KDS-011; UI: UI-KDS-02, UI-KDS-05 |
| FR-048 | M | Retain elapsed preparation time across screen refresh | The system shall retain elapsed preparation time across screen refresh. **Acceptance:** AC-048 (Section 22). **Trace:** Rules: BR-KDS-02; Tables: tickets; API: API-KDS-013; UI: UI-KDS-02, UI-KDS-05 |
| FR-049 | M | Commit one preparation start and one ingredient issue per item revision | The system shall commit one preparation start and one ingredient issue per item revision. **Acceptance:** AC-049 (Section 22). **Trace:** Rules: BR-KDS-03; Tables: ticket_items; API: API-KDS-019; UI: UI-KDS-03, UI-KDS-05 |
| FR-050 | M | Distinguish cancellation before preparation from disposal after start | The system shall distinguish cancellation before preparation from disposal after start. **Acceptance:** AC-050 (Section 22). **Trace:** Rules: BR-KDS-03; Tables: ticket_items; API: API-KDS-017; UI: UI-KDS-03, UI-KDS-05 |
| FR-051 | M | Link a replacement to its original preparation item and reason | The system shall link a replacement to its original preparation item and reason. **Acceptance:** AC-051 (Section 22). **Trace:** Tables: remakes; API: API-KDS-025; UI: UI-KDS-04 |
| FR-052 | M | Charge inventory for actual replacement consumption | The system shall charge inventory for actual replacement consumption. **Acceptance:** AC-052 (Section 22). **Trace:** Tables: remakes; API: API-KDS-023; UI: UI-KDS-04 |
| FR-053 | M | Prep delay escalation | The system shall expose queue age separately from active preparation time and alert the expeditor when the station target expires. **Acceptance:** AC-053 (Section 22). **Trace:** Tables: tickets; API: API-KDS-009; UI: UI-KDS-02, UI-KDS-05 |
| FR-054 | M | Recover missed station work | The system shall reconcile pending jobs and acknowledged ticket revisions after a station reconnects. **Acceptance:** AC-054 (Section 22). **Trace:** Tables: device_jobs, tickets; API: API-RPT-018, API-KDS-011; UI: UI-RPT-04, UI-KDS-02, UI-KDS-05 |

### 7.7 M07 Checks, splitting and receipts

*Capabilities:* checks, check lines, splits, receipts. *Depends on:* IAM and outlet scope.

| Req ID | Prio | Requirement Title | Detailed Functional Specification |
|---|---|---|---|
| FR-055 | M | Recalculate amounts from server-side line and pricing snapshots | The system shall recalculate amounts from server-side line and pricing snapshots. **Acceptance:** AC-055 (Section 22). **Trace:** Rules: BR-BIL-01; Tables: checks; API: API-BIL-005; UI: UI-ORD-05, UI-BIL-01 |
| FR-056 | M | Block closure while any unapplied balance remains | The system shall block closure while any unapplied balance remains. **Acceptance:** AC-056 (Section 22). **Trace:** Rules: BR-BIL-01; Tables: checks; API: API-BIL-006; UI: UI-ORD-05, UI-BIL-01 |
| FR-057 | M | Allocate each ordered quantity once across active checks | The system shall allocate each ordered quantity once across active checks. **Acceptance:** AC-057 (Section 22). **Trace:** Rules: BR-BIL-02; Tables: check_lines; API: API-BIL-012; UI: UI-BIL-02, UI-BIL-05 |
| FR-058 | M | Distribute order discounts without losing the final minor unit | The system shall distribute order discounts without losing the final minor unit. **Acceptance:** AC-058 (Section 22). **Trace:** Rules: BR-BIL-02; Tables: check_lines; API: API-BIL-010; UI: UI-BIL-02, UI-BIL-05 |
| FR-059 | M | Split an open check by guest, selected item or amount | The system shall split an open check by guest, selected item or amount. **Acceptance:** AC-059 (Section 22). **Trace:** Rules: BR-BIL-03; Tables: splits; API: API-BIL-018; UI: UI-BIL-03, UI-BIL-05 |
| FR-060 | M | Protect paid portions from reassignment | The system shall protect paid portions from reassignment. **Acceptance:** AC-060 (Section 22). **Trace:** Rules: BR-BIL-03; Tables: splits; API: API-BIL-019; UI: UI-BIL-03, UI-BIL-05 |
| FR-061 | M | Generate one numbered final receipt for each settled check | The system shall generate one numbered final receipt for each settled check. **Acceptance:** AC-061 (Section 22). **Trace:** Tables: receipts; API: API-BIL-025; UI: UI-BIL-04, UI-BIL-05 |
| FR-062 | M | Reprint a historical receipt without posting another tender | The system shall reprint a historical receipt without posting another tender. **Acceptance:** AC-062 (Section 22). **Trace:** Tables: receipts; API: API-BIL-026; UI: UI-BIL-04, UI-BIL-05 |
| FR-063 | M | Complimentary item | The system shall retain the charged amount, approved comp and actual preparation history when a supervisor waives a charge. **Acceptance:** AC-063 (Section 22). **Trace:** Tables: overrides, checks, usage_events; API: API-PRC-024, API-BIL-005; UI: UI-PRC-04, UI-ORD-05, UI-BIL-01 |
| FR-064 | M | Close split parents | The system shall exclude split parents from revenue and close a parent only after every child balance is resolved. **Acceptance:** AC-064 (Section 22). **Trace:** Tables: checks, splits, table_sessions; API: API-BIL-018, API-BIL-006; UI: UI-BIL-03, UI-BIL-05, UI-ORD-05, UI-BIL-01 |

### 7.8 M08 Payments and refunds

*Capabilities:* tenders, payment events, refunds, fx rates. *Depends on:* IAM and outlet scope.

| Req ID | Prio | Requirement Title | Detailed Functional Specification |
|---|---|---|---|
| FR-065 | M | Settle a check using a combination of verified tenders | The system shall settle a check using a combination of verified tenders. **Acceptance:** AC-065 (Section 22). **Trace:** Rules: BR-PAY-01; Tables: tenders; API: API-PAY-005; UI: UI-BIL-05, UI-PAY-01 |
| FR-066 | M | Separate cash received from cash applied | The system shall separate cash received from cash applied. **Acceptance:** AC-066 (Section 22). **Trace:** Rules: BR-PAY-01; Tables: tenders; API: API-PAY-006; UI: UI-BIL-05, UI-PAY-01 |
| FR-067 | M | Authenticate provider events and match merchant, amount and currency | The system shall authenticate provider events and match merchant, amount and currency. **Acceptance:** AC-067 (Section 22). **Trace:** Rules: BR-PAY-02; Tables: payment_events; API: API-PAY-011; UI: UI-PAY-02 |
| FR-068 | M | Record a successful callback only once | The system shall record a successful callback only once. **Acceptance:** AC-068 (Section 22). **Trace:** Rules: BR-PAY-02; Tables: payment_events; API: API-PAY-010; UI: UI-PAY-02 |
| FR-069 | M | Cap approved refunds by the remaining captured amount | The system shall cap approved refunds by the remaining captured amount. **Acceptance:** AC-069 (Section 22). **Trace:** Rules: BR-PAY-03; Tables: refunds; API: API-PAY-016; UI: UI-PAY-03 |
| FR-070 | M | Keep financial refunds independent of ingredient returns | The system shall keep financial refunds independent of ingredient returns. **Acceptance:** AC-070 (Section 22). **Trace:** Rules: BR-PAY-03; Tables: refunds; API: API-PAY-017; UI: UI-PAY-03 |
| FR-071 | M | Snapshot the authorized conversion rate with each foreign tender | The system shall snapshot the authorized conversion rate with each foreign tender. **Acceptance:** AC-071 (Section 22). **Trace:** Tables: fx_rates; API: API-PAY-024; UI: UI-PAY-04 |
| FR-072 | M | Preserve transaction rate after subsequent currency changes | The system shall preserve transaction rate after subsequent currency changes. **Acceptance:** AC-072 (Section 22). **Trace:** Tables: fx_rates; API: API-PAY-022; UI: UI-PAY-04 |

### 7.9 M09 Recipes and batch preparation

*Capabilities:* recipes, components, prep batches, usage events. *Depends on:* IAM and outlet scope.

| Req ID | Prio | Requirement Title | Detailed Functional Specification |
|---|---|---|---|
| FR-073 | M | Version recipes before changing their ingredient requirements | The system shall version recipes before changing their ingredient requirements. **Acceptance:** AC-073 (Section 22). **Trace:** Rules: BR-REC-01; Tables: recipes; API: API-REC-005; UI: UI-REC-01 |
| FR-074 | M | Prevent two effective recipes for the same variant and preparation time | The system shall prevent two effective recipes for the same variant and preparation time. **Acceptance:** AC-074 (Section 22). **Trace:** Rules: BR-REC-01; Tables: recipes; API: API-REC-006; UI: UI-REC-01 |
| FR-075 | M | Convert each recipe component to the ingredient's base unit | The system shall convert each recipe component to the ingredient's base unit. **Acceptance:** AC-075 (Section 22). **Trace:** Rules: BR-REC-02; Tables: components; API: API-REC-012; UI: UI-REC-02 |
| FR-076 | M | Reject an incompatible unit without an approved conversion | The system shall reject an incompatible unit without an approved conversion. **Acceptance:** AC-076 (Section 22). **Trace:** Rules: BR-REC-02; Tables: components; API: API-REC-010; UI: UI-REC-02 |
| FR-077 | M | Consume source lots and create the actual prepared yield together | The system shall consume source lots and create the actual prepared yield together. **Acceptance:** AC-077 (Section 22). **Trace:** Tables: prep_batches; API: API-REC-018; UI: UI-REC-03 |
| FR-078 | M | Use actual yield to calculate the prepared unit cost | The system shall use actual yield to calculate the prepared unit cost. **Acceptance:** AC-078 (Section 22). **Trace:** Tables: prep_batches; API: API-REC-019; UI: UI-REC-03 |
| FR-079 | M | Apply the frozen recipe and selected substitutions at preparation start | The system shall apply the frozen recipe and selected substitutions at preparation start. **Acceptance:** AC-079 (Section 22). **Trace:** Rules: BR-REC-04; Tables: usage_events; API: API-REC-023; UI: UI-REC-04 |
| FR-080 | M | Reverse only an authorized unconsumed issue | The system shall reverse only an authorized unconsumed issue. **Acceptance:** AC-080 (Section 22). **Trace:** Rules: BR-REC-04; Tables: usage_events; API: API-REC-024; UI: UI-REC-04 |

### 7.10 M10 Ingredients and outlet stock

*Capabilities:* ingredients, lots, movements, locations. *Depends on:* IAM and outlet scope.

| Req ID | Prio | Requirement Title | Detailed Functional Specification |
|---|---|---|---|
| FR-081 | M | Track each ingredient in its designated base unit and purchase pack size | The system shall track each ingredient in its designated base unit and purchase pack size. **Acceptance:** AC-081 (Section 22). **Trace:** Rules: BR-INV-01; Tables: ingredients; API: API-INV-005; UI: UI-INV-01, UI-INV-05 |
| FR-082 | M | Flag available stock at or below its configured reorder point | The system shall flag available stock at or below its configured reorder point. **Acceptance:** AC-082 (Section 22). **Trace:** Rules: BR-INV-01; Tables: ingredients; API: API-INV-003; UI: UI-INV-01, UI-INV-05 |
| FR-083 | M | Allocate eligible lots in earliest-expiry order with a stable tie-breaker | The system shall allocate eligible lots in earliest-expiry order with a stable tie-breaker. **Acceptance:** AC-083 (Section 22). **Trace:** Rules: BR-INV-02; Tables: lots; API: API-INV-011; UI: UI-INV-02, UI-INV-05 |
| FR-084 | M | Exclude quarantined or expired lots from allocation | The system shall exclude quarantined or expired lots from allocation. **Acceptance:** AC-084 (Section 22). **Trace:** Rules: BR-INV-02; Tables: lots; API: API-INV-012; UI: UI-INV-02, UI-INV-05 |
| FR-085 | M | Append signed movements for receipts, usage, transfer, waste and approved adjustments | The system shall append signed movements for receipts, usage, transfer, waste and approved adjustments. **Acceptance:** AC-085 (Section 22). **Trace:** Tables: movements; API: API-INV-016; UI: UI-INV-03 |
| FR-086 | M | Preserve original movements when correcting an error | The system shall preserve original movements when correcting an error. **Acceptance:** AC-086 (Section 22). **Trace:** Tables: movements; API: API-INV-015; UI: UI-INV-03 |
| FR-087 | M | Separate store, prep, quarantine and transit balances | The system shall separate store, prep, quarantine and transit balances. **Acceptance:** AC-087 (Section 22). **Trace:** Tables: locations; API: API-INV-021; UI: UI-INV-04 |
| FR-088 | M | Prevent retirement while any ingredient balance remains | The system shall prevent retirement while any ingredient balance remains. **Acceptance:** AC-088 (Section 22). **Trace:** Tables: locations; API: API-INV-019; UI: UI-INV-04 |

### 7.11 M11 Purchasing and branch transfers

*Capabilities:* suppliers, purchase orders, goods receipts, transfers. *Depends on:* IAM and outlet scope.

| Req ID | Prio | Requirement Title | Detailed Functional Specification |
|---|---|---|---|
| FR-089 | M | Require an approved supplier for new purchase commitments | The system shall require an approved supplier for new purchase commitments. **Acceptance:** AC-089 (Section 22). **Trace:** Rules: BR-PUR-01; Tables: suppliers; API: API-PUR-005; UI: UI-PUR-01 |
| FR-090 | M | Retain historic delivery references after suspension | The system shall retain historic delivery references after suspension. **Acceptance:** AC-090 (Section 22). **Trace:** Rules: BR-PUR-01; Tables: suppliers; API: API-PUR-006; UI: UI-PUR-01 |
| FR-091 | M | Authorize order quantities and prices before receiving | The system shall authorize order quantities and prices before receiving. **Acceptance:** AC-091 (Section 22). **Trace:** Rules: BR-PUR-02; Tables: purchase_orders; API: API-PUR-012; UI: UI-INV-05, UI-PUR-02 |
| FR-092 | M | Track outstanding quantities after partial receipt | The system shall track outstanding quantities after partial receipt. **Acceptance:** AC-092 (Section 22). **Trace:** Rules: BR-PUR-02; Tables: purchase_orders; API: API-PUR-013; UI: UI-INV-05, UI-PUR-02 |
| FR-093 | M | Post received ingredients and cost by accepted quantity and pack conversion | The system shall post received ingredients and cost by accepted quantity and pack conversion. **Acceptance:** AC-093 (Section 22). **Trace:** Tables: goods_receipts; API: API-PUR-020; UI: UI-PUR-03 |
| FR-094 | M | Deduplicate supplier delivery references within a merchant | The system shall deduplicate supplier delivery references within a merchant. **Acceptance:** AC-094 (Section 22). **Trace:** Tables: goods_receipts; API: API-PUR-021; UI: UI-PUR-03 |
| FR-095 | M | Track stock between dispatch and destination acceptance | The system shall track stock between dispatch and destination acceptance. **Acceptance:** AC-095 (Section 22). **Trace:** Tables: transfers; API: API-PUR-027; UI: UI-PUR-04 |
| FR-096 | M | Keep unresolved differences visible at the destination | The system shall keep unresolved differences visible at the destination. **Acceptance:** AC-096 (Section 22). **Trace:** Tables: transfers; API: API-PUR-028; UI: UI-PUR-04 |

### 7.12 M12 Waste and stock counts

*Capabilities:* waste, counts, count lines, adjustments. *Depends on:* IAM and outlet scope.

| Req ID | Prio | Requirement Title | Detailed Functional Specification |
|---|---|---|---|
| FR-097 | M | Distinguish unissued stock waste from ingredients already consumed in preparation | The system shall distinguish unissued stock waste from ingredients already consumed in preparation. **Acceptance:** AC-097 (Section 22). **Trace:** Rules: BR-CNT-01; Tables: waste; API: API-CNT-004; UI: UI-CNT-01 |
| FR-098 | M | Require a reason and unit for spoilage | The system shall require a reason and unit for spoilage. **Acceptance:** AC-098 (Section 22). **Trace:** Rules: BR-CNT-01; Tables: waste; API: API-CNT-003; UI: UI-CNT-01 |
| FR-099 | M | Preserve a count snapshot and isolate movements after its cutoff | The system shall preserve a count snapshot and isolate movements after its cutoff. **Acceptance:** AC-099 (Section 22). **Trace:** Rules: BR-CNT-02; Tables: counts; API: API-CNT-010; UI: UI-CNT-02 |
| FR-100 | M | Hide expected quantities from blind counters | The system shall hide expected quantities from blind counters. **Acceptance:** AC-100 (Section 22). **Trace:** Rules: BR-CNT-02; Tables: counts; API: API-CNT-011; UI: UI-CNT-02 |
| FR-101 | M | Calculate variance as observed less expected in the base unit | The system shall calculate variance as observed less expected in the base unit. **Acceptance:** AC-101 (Section 22). **Trace:** Tables: count_lines; API: API-CNT-016; UI: UI-CNT-03 |
| FR-102 | M | Track a second observation separately from the original | The system shall track a second observation separately from the original. **Acceptance:** AC-102 (Section 22). **Trace:** Tables: count_lines; API: API-CNT-015; UI: UI-CNT-03 |
| FR-103 | M | Require independent authorization for a stock correction | The system shall require independent authorization for a stock correction. **Acceptance:** AC-103 (Section 22). **Trace:** Tables: adjustments; API: API-CNT-022; UI: UI-CNT-04 |
| FR-104 | M | Post one adjustment against an approved variance | The system shall post one adjustment against an approved variance. **Acceptance:** AC-104 (Section 22). **Trace:** Tables: adjustments; API: API-CNT-023; UI: UI-CNT-04 |

### 7.13 M13 Customers and loyalty

*Capabilities:* customers, loyalty rules, point events, consents. *Depends on:* IAM and outlet scope.

| Req ID | Prio | Requirement Title | Detailed Functional Specification |
|---|---|---|---|
| FR-105 | M | Allow anonymous sales without forcing loyalty enrollment | The system shall allow anonymous sales without forcing loyalty enrollment. **Acceptance:** AC-105 (Section 22). **Trace:** Rules: BR-CRM-01; Tables: customers; API: API-CRM-004; UI: UI-CRM-01 |
| FR-106 | M | Review possible duplicates before merging customer profiles | The system shall review possible duplicates before merging customer profiles. **Acceptance:** AC-106 (Section 22). **Trace:** Rules: BR-CRM-01; Tables: customers; API: API-CRM-003; UI: UI-CRM-01 |
| FR-107 | M | Define eligible net spend and award rounding by program version | The system shall define eligible net spend and award rounding by program version. **Acceptance:** AC-107 (Section 22). **Trace:** Rules: BR-CRM-02; Tables: loyalty_rules; API: API-CRM-010; UI: UI-CRM-02 |
| FR-108 | M | Exclude service charge and tax when the program specifies net food value | The system shall exclude service charge and tax when the program specifies net food value. **Acceptance:** AC-108 (Section 22). **Trace:** Rules: BR-CRM-02; Tables: loyalty_rules; API: API-CRM-008; UI: UI-CRM-02 |
| FR-109 | M | Record award and redemption events once per business reference | The system shall record award and redemption events once per business reference. **Acceptance:** AC-109 (Section 22). **Trace:** Tables: point_events; API: API-CRM-014; UI: UI-CRM-03 |
| FR-110 | M | Reverse the appropriate points after a partial refund | The system shall reverse the appropriate points after a partial refund. **Acceptance:** AC-110 (Section 22). **Trace:** Tables: point_events; API: API-CRM-015; UI: UI-CRM-03 |
| FR-111 | M | Separate pickup notices from promotional opt-ins | The system shall separate pickup notices from promotional opt-ins. **Acceptance:** AC-111 (Section 22). **Trace:** Tables: consents; API: API-CRM-021; UI: UI-CRM-04 |
| FR-112 | M | Verify current permission at dispatch | The system shall verify current permission at dispatch. **Acceptance:** AC-112 (Section 22). **Trace:** Tables: consents; API: API-CRM-019; UI: UI-CRM-04 |

### 7.14 M14 Pickup and delivery

*Capabilities:* channel orders, pickup queue, dispatches, partner settlements. *Depends on:* IAM and outlet scope.

| Req ID | Prio | Requirement Title | Detailed Functional Specification |
|---|---|---|---|
| FR-113 | M | Deduplicate external orders using outlet, channel and partner reference | The system shall deduplicate external orders using outlet, channel and partner reference. **Acceptance:** AC-113 (Section 22). **Trace:** Rules: BR-DLV-01; Tables: channel_orders; API: API-DLV-005; UI: UI-DLV-01 |
| FR-114 | M | Confirm availability and totals before accepting partner fulfillment | The system shall confirm availability and totals before accepting partner fulfillment. **Acceptance:** AC-114 (Section 22). **Trace:** Rules: BR-DLV-01; Tables: channel_orders; API: API-DLV-006; UI: UI-DLV-01 |
| FR-115 | M | Show a pickup reference without exposing guest details | The system shall show a pickup reference without exposing guest details. **Acceptance:** AC-115 (Section 22). **Trace:** Rules: BR-DLV-02; Tables: pickup_queue; API: API-DLV-012; UI: UI-DLV-02 |
| FR-116 | M | Remove collected orders promptly from the ready list | The system shall remove collected orders promptly from the ready list. **Acceptance:** AC-116 (Section 22). **Trace:** Rules: BR-DLV-02; Tables: pickup_queue; API: API-DLV-013; UI: UI-DLV-02 |
| FR-117 | M | Record courier handoff separately from delivery completion | The system shall record courier handoff separately from delivery completion. **Acceptance:** AC-117 (Section 22). **Trace:** Tables: dispatches; API: API-DLV-019; UI: UI-DLV-03 |
| FR-118 | M | Limit address visibility to authorized delivery staff | The system shall limit address visibility to authorized delivery staff. **Acceptance:** AC-118 (Section 22). **Trace:** Tables: dispatches; API: API-DLV-020; UI: UI-DLV-03 |
| FR-119 | M | Record platform fees separately from gross food sales | The system shall record platform fees separately from gross food sales. **Acceptance:** AC-119 (Section 22). **Trace:** Rules: BR-DLV-04; Tables: partner_settlements; API: API-DLV-026; UI: UI-DLV-04 |
| FR-120 | M | Flag missing or short provider settlement | The system shall flag missing or short provider settlement. **Acceptance:** AC-120 (Section 22). **Trace:** Rules: BR-DLV-04; Tables: partner_settlements; API: API-DLV-024; UI: UI-DLV-04 |

### 7.15 M15 Shift close and accounting

*Capabilities:* shifts, cash entries, closings, journals. *Depends on:* IAM and outlet scope.

| Req ID | Prio | Requirement Title | Detailed Functional Specification |
|---|---|---|---|
| FR-121 | M | Restrict a register and currency to one open drawer session | The system shall restrict a register and currency to one open drawer session. **Acceptance:** AC-121 (Section 22). **Trace:** Rules: BR-FIN-01; Tables: shifts; API: API-FIN-004; UI: UI-FIN-01, UI-FIN-05 |
| FR-122 | M | Preserve outlet trading date across a midnight shift | The system shall preserve outlet trading date across a midnight shift. **Acceptance:** AC-122 (Section 22). **Trace:** Rules: BR-FIN-01; Tables: shifts; API: API-FIN-003; UI: UI-FIN-01, UI-FIN-05 |
| FR-123 | M | Post signed movements for cash sales, refunds, payouts and drops | The system shall post signed movements for cash sales, refunds, payouts and drops. **Acceptance:** AC-123 (Section 22). **Trace:** Rules: BR-FIN-02; Tables: cash_entries; API: API-FIN-009; UI: UI-FIN-02, UI-FIN-05 |
| FR-124 | M | Exclude verified QR tenders from physical drawer amounts | The system shall exclude verified QR tenders from physical drawer amounts. **Acceptance:** AC-124 (Section 22). **Trace:** Rules: BR-FIN-02; Tables: cash_entries; API: API-FIN-008; UI: UI-FIN-02, UI-FIN-05 |
| FR-125 | M | Calculate drawer difference using cash movements and opening float | The system shall calculate drawer difference using cash movements and opening float. **Acceptance:** AC-125 (Section 22). **Trace:** Rules: BR-FIN-03; Tables: closings; API: API-FIN-014; UI: UI-FIN-03, UI-FIN-05 |
| FR-126 | M | Keep unexplained differences open for review | The system shall keep unexplained differences open for review. **Acceptance:** AC-126 (Section 22). **Trace:** Rules: BR-FIN-03; Tables: closings; API: API-FIN-012; UI: UI-FIN-03, UI-FIN-05 |
| FR-127 | M | Balance each accounting export event within one currency | The system shall balance each accounting export event within one currency. **Acceptance:** AC-127 (Section 22). **Trace:** Tables: journals; API: API-FIN-018; UI: UI-FIN-04 |
| FR-128 | M | Preserve event identifiers on repeated exports | The system shall preserve event identifiers on repeated exports. **Acceptance:** AC-128 (Section 22). **Trace:** Tables: journals; API: API-FIN-017; UI: UI-FIN-04 |

### 7.16 M16 Reporting and audit

*Capabilities:* report runs, audit events, imports, device jobs. *Depends on:* IAM and outlet scope.

| Req ID | Prio | Requirement Title | Detailed Functional Specification |
|---|---|---|---|
| FR-129 | M | Apply the assigned outlet and cost-visibility policy to reports | The system shall apply the assigned outlet and cost-visibility policy to reports. **Acceptance:** AC-129 (Section 22). **Trace:** Rules: BR-RPT-01; Tables: report_runs; API: API-RPT-003; UI: UI-RPT-01 |
| FR-130 | M | Retain filter and cutoff evidence for a saved report | The system shall retain filter and cutoff evidence for a saved report. **Acceptance:** AC-130 (Section 22). **Trace:** Rules: BR-RPT-01; Tables: report_runs; API: API-RPT-002; UI: UI-RPT-01 |
| FR-131 | M | Log changes to prices, recipes, comps, voids, refunds and approvals | The system shall log changes to prices, recipes, comps, voids, refunds and approvals. **Acceptance:** AC-131 (Section 22). **Trace:** Rules: BR-RPT-02; Tables: audit_events; API: API-RPT-007; UI: UI-RPT-02 |
| FR-132 | M | Avoid storing payment credentials in audit detail | The system shall avoid storing payment credentials in audit detail. **Acceptance:** AC-132 (Section 22). **Trace:** Rules: BR-RPT-02; Tables: audit_events; API: API-RPT-006; UI: UI-RPT-02 |
| FR-133 | M | Stage menu, recipe and opening inventory data before live activation | The system shall stage menu, recipe and opening inventory data before live activation. **Acceptance:** AC-133 (Section 22). **Trace:** Tables: imports; API: API-RPT-012; UI: UI-RPT-03 |
| FR-134 | M | Preserve stable source keys on replay | The system shall preserve stable source keys on replay. **Acceptance:** AC-134 (Section 22). **Trace:** Tables: imports; API: API-RPT-013; UI: UI-RPT-03 |
| FR-135 | M | Queue station and receipt output durably alongside the source transaction | The system shall queue station and receipt output durably alongside the source transaction. **Acceptance:** AC-135 (Section 22). **Trace:** Tables: device_jobs; API: API-RPT-017; UI: UI-RPT-04 |
| FR-136 | M | Retry output without repeating a business event | The system shall retry output without repeating a business event. **Acceptance:** AC-136 (Section 22). **Trace:** Tables: device_jobs; API: API-RPT-018; UI: UI-RPT-04 |

### 7.17 M17 Tenant onboarding and lifecycle

*Capabilities:* workspace provisioning, addresses, company profile, go-live checklist, status changes. *Depends on:* PLN, AUT.

| Req ID | Prio | Requirement Title | Detailed Functional Specification |
|---|---|---|---|
| FR-137 | M | Provision a workspace from one command | The system shall create a tenant, its default roles, first outlet, first terminal, owner invitation and trial subscription in one repeatable provisioning run. **Acceptance:** AC-137 (Section 22). **Trace:** Rules: BR-TEN-01; Tables: provisioning_runs, tenants, outlets, terminals, staff_invitations, subscriptions; API: API-TEN-013, API-TEN-002; UI: UI-TEN-05, UI-TEN-04 |
| FR-138 | M | Resume a failed provisioning run | The system shall resume a failed provisioning run at the failed step without duplicating completed records. **Acceptance:** AC-138 (Section 22). **Trace:** Rules: BR-TEN-01; Tables: provisioning_runs; API: API-TEN-015, API-TEN-016; UI: UI-TEN-05 |
| FR-139 | M | Start with an empty company profile | The system shall require the client's own legal name, phone, address, receipt text and tax number status before the first receipt, with no vendor values pre-filled. **Acceptance:** AC-139 (Section 22). **Trace:** Rules: BR-TEN-02; Tables: tenants; API: API-TEN-030, API-TEN-029; UI: UI-TEN-01 |
| FR-140 | M | Resolve the workspace from its address | The system shall resolve each request to one tenant from a verified host name before authentication. **Acceptance:** AC-140 (Section 22). **Trace:** Rules: BR-AUT-01; Tables: tenant_domains; API: API-TEN-023, API-TEN-024, API-AUT-001; UI: UI-TEN-03, UI-AUT-01 |
| FR-141 | M | Verify a custom address | The system shall serve a client-owned host name only after DNS ownership is verified and a certificate is active. **Acceptance:** AC-141 (Section 22). **Trace:** Tables: tenant_domains; API: API-TEN-028; UI: UI-TEN-03 |
| FR-142 | M | Control tenant status changes | The system shall change tenant status only through the allowed transitions and record each change with reason and effective time. **Acceptance:** AC-142 (Section 22). **Trace:** Rules: BR-TEN-03; Tables: tenants, lifecycle_events; API: API-TEN-007, API-TEN-006, API-TEN-008, API-TEN-009, API-TEN-034; UI: UI-TEN-04 |
| FR-143 | M | Protect open service during a status change | The system shall delay a restriction or suspension until the outlet's next trading-day cutoff. **Acceptance:** AC-143 (Section 22). **Trace:** Rules: BR-TEN-03; Tables: tenants, lifecycle_events, shifts; API: API-TEN-007; UI: UI-TEN-04 |
| FR-144 | M | Guide the owner to go live | The system shall show a go-live checklist and mark the workspace live only after all mandatory tasks are complete. **Acceptance:** AC-144 (Section 22). **Trace:** Tables: onboarding_tasks; API: API-TEN-031, API-TEN-033; UI: UI-TEN-02 |
| FR-145 | M | List tenants for platform staff | The system shall let platform staff search tenants by name, code, status and plan without exposing sales or guest data. **Acceptance:** AC-145 (Section 22). **Trace:** Rules: BR-PAD-02; Tables: tenants, usage_counters; API: API-TEN-001, API-TEN-003, API-TEN-010; UI: UI-TEN-04 |
| FR-146 | O | Self sign-up | The system shall let a company request a workspace online, confirm its e-mail address and accept the current terms before provisioning. **Acceptance:** AC-146 (Section 22). **Trace:** Rules: BR-TEN-04; Tables: signup_requests; API: API-TEN-021, API-TEN-022, API-TEN-019, API-TEN-020; UI: UI-TEN-07, UI-TEN-06 |

### 7.18 M18 Plans and entitlements

*Capabilities:* plan versions, limits, module switches, add-ons, usage, exceptions. *Depends on:* TEN.

| Req ID | Prio | Requirement Title | Detailed Functional Specification |
|---|---|---|---|
| FR-147 | M | Publish versioned plans | The system shall publish plans as immutable versions with price, currency, included outlets and extra outlet price. **Acceptance:** AC-147 (Section 22). **Trace:** Rules: BR-PLN-01; Tables: plans; API: API-PLN-002, API-PLN-005, API-PLN-006, API-PLN-007; UI: UI-PLN-01, UI-TEN-07 |
| FR-148 | M | Attach limits and features to a plan | The system shall define numeric limits and module switches for each plan version. **Acceptance:** AC-148 (Section 22). **Trace:** Rules: BR-PLN-02; Tables: plan_features; API: API-PLN-009, API-PLN-011, API-PLN-008; UI: UI-PLN-01 |
| FR-149 | M | Enforce limits on the server | The system shall check each limited creation against the effective entitlement in the same transaction as the creation. **Acceptance:** AC-149 (Section 22). **Trace:** Rules: BR-PLN-02; Tables: usage_counters, plan_features; API: API-PLN-023, API-IAM-008, API-IAM-002; UI: UI-PLN-04, UI-IAM-02, UI-IAM-01 |
| FR-150 | M | Hide and refuse modules outside the plan | The system shall hide the screens of a disabled module and refuse its API commands. **Acceptance:** AC-150 (Section 22). **Trace:** Rules: BR-PLN-02; Tables: plan_features; API: API-PLN-023; UI: UI-PLN-04 |
| FR-151 | M | Never block a sale for a plan limit | The system shall accept orders, payments and shift closing regardless of plan usage. **Acceptance:** AC-151 (Section 22). **Trace:** Rules: BR-PLN-03; Tables: usage_counters, orders; API: API-PLN-025, API-ORD-003; UI: UI-PLN-04, UI-ORD-01, UI-ORD-05 |
| FR-152 | M | Show usage against limits | The system shall show current and peak use for each limit and warn the owner at 80% and 100%. **Acceptance:** AC-152 (Section 22). **Trace:** Tables: usage_counters; API: API-PLN-025, API-PLN-024; UI: UI-PLN-04 |
| FR-153 | M | Grant a time-limited exception | The system shall let a platform user propose and a second platform user approve an exception that ends on a stated date. **Acceptance:** AC-153 (Section 22). **Trace:** Rules: BR-PLN-04; Tables: entitlement_overrides; API: API-PLN-019, API-PLN-021, API-PLN-022; UI: UI-PLN-03 |
| FR-154 | M | Sell add-ons | The system shall let an owner add or remove an add-on and apply its entitlement at once. **Acceptance:** AC-154 (Section 22). **Trace:** Tables: addons, subscription_addons; API: API-PLN-013, API-PLN-014, API-SUB-011; UI: UI-PLN-02, UI-SUB-01 |

### 7.19 M19 Subscriptions and billing

*Capabilities:* trials, renewals, plan changes, platform invoices, payments, overdue follow-up, credit notes. *Depends on:* TEN, PLN.

| Req ID | Prio | Requirement Title | Detailed Functional Specification |
|---|---|---|---|
| FR-155 | M | Run a trial | The system shall start one 14-day trial per company without a payment method and notify the owner 7, 3 and 1 days before it ends. **Acceptance:** AC-155 (Section 22). **Trace:** Rules: BR-SUB-01; Tables: subscriptions; API: API-SUB-002, API-SUB-003; UI: UI-SUB-01 |
| FR-156 | M | Convert a trial to a paid subscription | The system shall activate the chosen plan and keep all trial data when the owner subscribes. **Acceptance:** AC-156 (Section 22). **Trace:** Rules: BR-SUB-01; Tables: subscriptions; API: API-SUB-004; UI: UI-SUB-01 |
| FR-157 | M | Calculate the renewal invoice | The system shall calculate each renewal from the plan version, billed outlets, add-ons and tax rate in force. **Acceptance:** AC-157 (Section 22). **Trace:** Rules: BR-SUB-02; Tables: platform_invoices, platform_invoice_lines, subscriptions; API: API-SUB-023, API-SUB-019; UI: UI-SUB-03, UI-SUB-02 |
| FR-158 | M | Create one invoice per period | The system shall create at most one renewal invoice per subscription and period. **Acceptance:** AC-158 (Section 22). **Trace:** Rules: BR-SUB-02; Tables: platform_invoices; API: API-SUB-023; UI: UI-SUB-03 |
| FR-159 | M | Change plan with a price preview | The system shall show the exact charge before an upgrade and apply the upgrade immediately with day-based proration. **Acceptance:** AC-159 (Section 22). **Trace:** Rules: BR-SUB-03; Tables: subscriptions, platform_invoices; API: API-SUB-008, API-SUB-005; UI: UI-SUB-01 |
| FR-160 | M | Apply a downgrade at period end | The system shall schedule a downgrade for the period end and refuse it while use exceeds the new limits. **Acceptance:** AC-160 (Section 22). **Trace:** Rules: BR-SUB-03; Tables: subscriptions, usage_counters; API: API-SUB-005; UI: UI-SUB-01 |
| FR-161 | M | Record a manual payment | The system shall let a billing officer confirm a bank transfer or KHQR payment with evidence. **Acceptance:** AC-161 (Section 22). **Trace:** Rules: BR-SUB-04; Tables: platform_payments, platform_invoices; API: API-SUB-026, API-SUB-028; UI: UI-SUB-02, UI-SUB-03 |
| FR-162 | M | Accept verified provider payments | The system shall apply a provider payment only after verifying signature, tenant reference, amount, currency and unique event. **Acceptance:** AC-162 (Section 22). **Trace:** Rules: BR-SUB-04; Tables: platform_payments; API: API-SUB-030; UI: UI-SUB-03 |
| FR-163 | M | Follow up unpaid invoices | The system shall run the reminder, restriction, suspension and closure steps once each on their scheduled day. **Acceptance:** AC-163 (Section 22). **Trace:** Rules: BR-SUB-05; Tables: dunning_events, platform_invoices, tenants; API: API-SUB-040, API-SUB-037; UI: UI-SUB-05 |
| FR-164 | M | Restore service after payment | The system shall return a restricted or suspended tenant to active within five minutes after the overdue balance is confirmed as paid. **Acceptance:** AC-164 (Section 22). **Trace:** Rules: BR-SUB-05; Tables: tenants, lifecycle_events, platform_payments; API: API-SUB-028, API-TEN-008; UI: UI-SUB-03, UI-TEN-04 |
| FR-165 | M | Issue credit notes | The system shall correct an issued invoice only through an approved credit note. **Acceptance:** AC-165 (Section 22). **Trace:** Rules: BR-SUB-06; Tables: credit_notes; API: API-SUB-032, API-SUB-034, API-SUB-035; UI: UI-SUB-04 |
| FR-166 | M | Cancel without a sales call | The system shall let the owner cancel online with effect at period end and resume before that date. **Acceptance:** AC-166 (Section 22). **Trace:** Tables: subscriptions; API: API-SUB-006, API-SUB-007; UI: UI-SUB-01 |
| FR-167 | M | Show billing to the client | The system shall show the owner the plan, next invoice, invoice history and PDF invoices of their own company only. **Acceptance:** AC-167 (Section 22). **Trace:** Rules: BR-TEN-05; Tables: platform_invoices, billing_profiles; API: API-SUB-017, API-SUB-024, API-SUB-016; UI: UI-SUB-02, UI-SUB-03 |

### 7.20 M20 Workspace sign-in and security

*Capabilities:* workspace lookup, sessions, second factor, invitations, password reset, security rules, single sign-on. *Depends on:* TEN, IAM.

| Req ID | Prio | Requirement Title | Detailed Functional Specification |
|---|---|---|---|
| FR-168 | M | Sign in within one workspace | The system shall search a login name only within the workspace resolved from the request address. **Acceptance:** AC-168 (Section 22). **Trace:** Rules: BR-AUT-01; Tables: users, tenant_domains, auth_sessions; API: API-IAM-027, API-AUT-001; UI: UI-AUT-01 |
| FR-169 | M | Bind each session to one tenant | The system shall place the tenant identity in the signed token and reject it on another workspace address. **Acceptance:** AC-169 (Section 22). **Trace:** Rules: BR-AUT-02; Tables: auth_sessions; API: API-IAM-029, API-AUT-002; UI: UI-AUT-01, UI-ACC-01 |
| FR-170 | M | Return a neutral sign-in failure | The system shall return the same message and similar timing for an unknown name, a wrong password and an unknown workspace. **Acceptance:** AC-170 (Section 22). **Trace:** Tables: sign_in_events; API: API-IAM-027, API-AUT-027; UI: UI-AUT-01, UI-ACC-05 |
| FR-171 | M | Rotate refresh tokens | The system shall rotate the refresh token on each use and revoke the whole family when an old token is reused. **Acceptance:** AC-171 (Section 22). **Trace:** Tables: auth_sessions; API: API-IAM-029, API-AUT-003; UI: UI-AUT-01, UI-ACC-01 |
| FR-172 | M | Require a second factor | The system shall require a second factor for owner, administrator and finance roles and all platform users. **Acceptance:** AC-172 (Section 22). **Trace:** Rules: BR-AUT-03; Tables: mfa_factors, access_policies; API: API-AUT-006, API-AUT-007, API-IAM-028; UI: UI-ACC-02, UI-AUT-01 |
| FR-173 | M | Reset a password safely | The system shall send a single-use, 30-minute reset link for the named workspace and end existing sessions after use. **Acceptance:** AC-173 (Section 22). **Trace:** Tables: password_resets, auth_sessions; API: API-AUT-009, API-AUT-010; UI: UI-AUT-01, UI-AUT-02 |
| FR-174 | M | Invite staff | The system shall let an administrator invite a person by e-mail with one tenant role and outlet scope. **Acceptance:** AC-174 (Section 22). **Trace:** Rules: BR-AUT-04; Tables: staff_invitations, grants; API: API-AUT-013, API-AUT-016, API-AUT-015; UI: UI-ACC-03, UI-ACC-06 |
| FR-175 | M | Tighten security policy | The system shall let an owner make password, session and lock rules stricter than the platform minimum but not weaker. **Acceptance:** AC-175 (Section 22). **Trace:** Rules: BR-AUT-03; Tables: access_policies; API: API-AUT-017, API-AUT-019; UI: UI-ACC-04 |
| FR-176 | M | End sessions remotely | The system shall let users and administrators see and end active sessions. **Acceptance:** AC-176 (Section 22). **Trace:** Tables: auth_sessions; API: API-AUT-002, API-AUT-003, API-AUT-004; UI: UI-ACC-01 |
| FR-177 | O | Enterprise single sign-on | The system shall support OpenID Connect sign-in for a verified company domain on eligible plans. **Acceptance:** AC-177 (Section 22). **Trace:** Tables: identity_providers; API: API-AUT-021, API-AUT-024, API-AUT-025; UI: UI-ACC-04 |

### 7.21 M21 Platform administration and support

*Capabilities:* platform users, support tickets, approved access, health, notices, incidents, feature release, audit. *Depends on:* TEN, AUT.

| Req ID | Prio | Requirement Title | Detailed Functional Specification |
|---|---|---|---|
| FR-178 | M | Separate platform staff from client staff | The system shall keep platform users in a separate realm, address and table from tenant users. **Acceptance:** AC-178 (Section 22). **Trace:** Rules: BR-PAD-01; Tables: platform_users; API: API-PAD-002, API-PAD-005; UI: UI-PAD-03 |
| FR-179 | M | Require client approval for support access | The system shall let a named support agent open a client workspace only after that client's owner or administrator approves. **Acceptance:** AC-179 (Section 22). **Trace:** Rules: BR-PAD-02; Tables: support_grants, support_tickets; API: API-PAD-008, API-PAD-010, API-PAD-011; UI: UI-PAD-02, UI-PAD-07 |
| FR-180 | M | Limit support access | The system shall make support access read-only, mask guest contact details, show a banner and end it after at most four hours. **Acceptance:** AC-180 (Section 22). **Trace:** Rules: BR-PAD-02; Tables: support_grants; API: API-PAD-014, API-PAD-013; UI: UI-PAD-07, UI-PAD-02 |
| FR-181 | M | Show support access to the client | The system shall show the client each support access with agent, reason, start, end and pages opened. **Acceptance:** AC-181 (Section 22). **Trace:** Rules: BR-PAD-02; Tables: support_grants, audit_events; API: API-PAD-007, API-PAD-015; UI: UI-PAD-07 |
| FR-182 | M | Manage support tickets | The system shall record client tickets with severity, response target, owner and status. **Acceptance:** AC-182 (Section 22). **Trace:** Tables: support_tickets; API: API-PAD-017, API-PAD-021, API-PAD-022; UI: UI-PAD-02, UI-PAD-08 |
| FR-183 | M | Monitor tenant health | The system shall show active terminals, error rate, unsynced batches and last order time per tenant. **Acceptance:** AC-183 (Section 22). **Trace:** Tables: tenant_health; API: API-PAD-046, API-PAD-045; UI: UI-PAD-01 |
| FR-184 | M | Announce changes and incidents | The system shall publish bilingual notices in the workspace and a public status page that works during an outage of the main application. **Acceptance:** AC-184 (Section 22). **Trace:** Tables: announcements, incidents; API: API-PAD-029, API-PAD-039, API-PAD-044, API-PAD-043; UI: UI-PAD-05, UI-PAD-09 |
| FR-185 | M | Release features gradually | The system shall enable a feature for named pilot tenants or a stable percentage of tenants. **Acceptance:** AC-185 (Section 22). **Trace:** Tables: feature_flags; API: API-PAD-033, API-PAD-037; UI: UI-PAD-04 |
| FR-186 | M | Audit platform actions | The system shall record every control-plane change in an append-only, hash-chained trail. **Acceptance:** AC-186 (Section 22). **Trace:** Rules: BR-PAD-01; Tables: platform_audit_events; API: API-PAD-047, API-PAD-049; UI: UI-PAD-06 |

### 7.22 M22 Offline continuity

*Capabilities:* offline limits, leases, local cash sales, synchronization, conflicts. *Depends on:* ORD, BIL, PAY, FIN.

| Req ID | Prio | Requirement Title | Detailed Functional Specification |
|---|---|---|---|
| FR-187 | M | Set offline limits | The system shall let the owner enable offline trading per outlet with time and cash limits. **Acceptance:** AC-187 (Section 22). **Trace:** Rules: BR-OFF-01; Tables: offline_policies; API: API-OFF-002, API-OFF-004; UI: UI-OFF-01 |
| FR-188 | M | Prepare each terminal in advance | The system shall give an open register a signed lease with a price snapshot and a reserved receipt range, and renew it while online. **Acceptance:** AC-188 (Section 22). **Trace:** Rules: BR-OFF-02; Tables: offline_leases; API: API-OFF-006, API-OFF-008; UI: UI-OFF-02 |
| FR-189 | M | Continue cash sales offline | The system shall accept cash orders, print receipts and send station slips over the local network while the internet is down. **Acceptance:** AC-189 (Section 22). **Trace:** Rules: BR-OFF-01; Tables: offline_events, offline_leases; API: API-OFF-014, API-OFF-007; UI: UI-OFF-02 |
| FR-190 | M | Refuse unsafe offline actions | The system shall refuse QR and card payment, refunds, loyalty redemption, price changes and shift approval while offline. **Acceptance:** AC-190 (Section 22). **Trace:** Rules: BR-OFF-01; Tables: offline_policies; API: API-OFF-003; UI: UI-OFF-01 |
| FR-191 | M | Synchronize once and in order | The system shall apply uploaded events in device order and ignore events already applied. **Acceptance:** AC-191 (Section 22). **Trace:** Rules: BR-OFF-02; Tables: offline_batches, offline_events, receipts, cash_entries; API: API-OFF-014, API-OFF-012; UI: UI-OFF-02 |
| FR-192 | M | Keep the price charged offline | The system shall keep the price, tax and offer of the signed snapshot when it posts an offline sale. **Acceptance:** AC-192 (Section 22). **Trace:** Rules: BR-OFF-02; Tables: offline_events, checks; API: API-OFF-012; UI: UI-OFF-02 |
| FR-193 | M | Send differences to a supervisor | The system shall accept the completed sale and open a conflict for negative stock, a closed table or a limit breach. **Acceptance:** AC-193 (Section 22). **Trace:** Rules: BR-OFF-03; Tables: sync_conflicts, movements; API: API-OFF-018, API-OFF-021, API-OFF-022; UI: UI-OFF-03 |
| FR-194 | M | Stop shift close with unsynced sales | The system shall refuse to close a shift while its terminal has unsynced events. **Acceptance:** AC-194 (Section 22). **Trace:** Rules: BR-OFF-03; Tables: offline_batches, closings; API: API-OFF-015, API-FIN-003; UI: UI-OFF-02, UI-FIN-01, UI-FIN-05 |

### 7.23 M23 Tenant data governance

*Capabilities:* isolation, export, erasure, retention, one-company restore. *Depends on:* TEN, all data modules.

| Req ID | Prio | Requirement Title | Detailed Functional Specification |
|---|---|---|---|
| FR-195 | M | Enforce tenant isolation in the database | The system shall apply forced row-level security to every tenant table using a database role that cannot bypass it. **Acceptance:** AC-195 (Section 22). **Trace:** Rules: BR-TEN-05; Tables: tenants; API: API-DGV-024; UI: UI-DGV-04 |
| FR-196 | M | Export all client data | The system shall let the owner request a complete copy of their company data without help from the platform. **Acceptance:** AC-196 (Section 22). **Trace:** Rules: BR-DGV-01; Tables: data_exports; API: API-DGV-002, API-DGV-005; UI: UI-DGV-01 |
| FR-197 | M | Erase a closed workspace | The system shall erase the data of a closed tenant after the waiting period and produce a certificate. **Acceptance:** AC-197 (Section 22). **Trace:** Rules: BR-DGV-02; Tables: erasure_requests, lifecycle_events; API: API-DGV-007, API-DGV-009, API-DGV-012, API-DGV-011; UI: UI-DGV-02 |
| FR-198 | M | Erase one guest | The system shall anonymize a guest's personal data on a valid request while keeping financial totals. **Acceptance:** AC-198 (Section 22). **Trace:** Rules: BR-DGV-02; Tables: erasure_requests, customers; API: API-DGV-007, API-DGV-012; UI: UI-DGV-02 |
| FR-199 | M | Restore one tenant only | The system shall restore one tenant to a point in time without changing any other tenant. **Acceptance:** AC-199 (Section 22). **Trace:** Rules: BR-DGV-03; Tables: restore_requests; API: API-DGV-015, API-DGV-017, API-DGV-018, API-DGV-019; UI: UI-DGV-03 |
| FR-200 | M | Apply retention periods | The system shall delete or anonymize records after their configured period unless a legal hold is active. **Acceptance:** AC-200 (Section 22). **Trace:** Rules: BR-DGV-02; Tables: retention_policies; API: API-DGV-020, API-DGV-022; UI: UI-DGV-02 |
| FR-201 | M | Separate files, cache and jobs by tenant | The system shall include the tenant identity in each object path, cache key, live channel and background job. **Acceptance:** AC-201 (Section 22). **Trace:** Rules: BR-TEN-05; Tables: tenants, report_runs, device_jobs; API: API-DGV-024; UI: UI-DGV-04 |

### 7.24 M24 Public API and webhooks

*Capabilities:* API keys, request limits, signed event notifications. *Depends on:* AUT, PLN. *Optional module enabled by feature flag.*

| Req ID | Prio | Requirement Title | Detailed Functional Specification |
|---|---|---|---|
| FR-202 | O | Issue scoped API keys | The system shall let an owner create, rotate and revoke API keys with limited permissions and an end date. **Acceptance:** AC-202 (Section 22). **Trace:** Rules: BR-DEV-01; Tables: api_keys; API: API-DEV-002, API-DEV-004, API-DEV-005; UI: UI-DEV-01 |
| FR-203 | O | Limit API use fairly | The system shall limit API requests per tenant so that one client cannot slow others. **Acceptance:** AC-203 (Section 22). **Trace:** Rules: BR-DEV-01; Tables: api_keys; API: API-DEV-001; UI: UI-DEV-01 |
| FR-204 | O | Send signed webhooks | The system shall send signed event notifications and retry failed deliveries with increasing delays. **Acceptance:** AC-204 (Section 22). **Trace:** Rules: BR-DEV-02; Tables: webhook_endpoints, webhook_deliveries; API: API-DEV-007, API-DEV-011, API-DEV-015, API-DEV-013; UI: UI-DEV-02 |
| FR-205 | O | Refuse unsafe webhook addresses | The system shall refuse webhook addresses that use plain HTTP or resolve to a private network. **Acceptance:** AC-205 (Section 22). **Trace:** Rules: BR-DEV-02; Tables: webhook_endpoints; API: API-DEV-007, API-DEV-009; UI: UI-DEV-02 |

# 8. Business Rules

Rules for M01 to M16 apply inside every client company. Rules for M17 to M24 govern the platform and the boundary between companies. Examples use fictional prices and names.

### 8.1 Business Rule Register


| Rule ID | Rule Name | Mandatory Specification | Exceptions and Governance |
|---|---|---|---|
| BR-IAM-01 | Outlets | Assign each outlet its own trading-day cutoff and time zone. With a 04:00 cutoff a 01:30 sale belongs to the preceding trading date. | Protect the historical outlet identity on receipts. Changing the branch display name leaves the last signed-off daily report intact. |
| BR-IAM-02 | Terminals | Pair a register to one approved outlet. A terminal paired to PP01 cannot open a drawer at SR01. | Invalidate a retired terminal's active access. Its next authenticated posting request is denied. |
| BR-MNU-01 | Menu items | Publish bilingual menu names and a preparation destination. A published latte appears in English and Khmer with the same item ID. | Keep retired dishes on historical checks. Retiring a sandwich removes it from new orders and preserves past receipts. |
| BR-MNU-02 | Variants | Resolve the price and recipe for the selected size. Selecting a large latte displays USD 3.00 and the large-cup recipe. | Prevent accidental substitutions between sizes. A sold-out large variant leaves the available regular variant selectable. |
| BR-MNU-04 | Options | Carry the charged option and its ingredient changes into preparation. One extra shot adds USD 0.50 and 9 g of coffee to the selected drink. | Replace the default ingredient when an alternative is selected. Oat substitution removes 180 ml dairy and adds 180 ml oat drink. |
| BR-PRC-01 | Price books | Resolve a single effective price book by channel, outlet and time. An 11:00 dine-in order cannot inherit a delivery-only price. | Reject overlapping rules with identical priority. Two live USD counter books for the same period cannot both publish. |
| BR-PRC-02 | Offers | Apply one eligible offer to qualifying quantities under a declared stacking policy. Two eligible drinks trigger one USD 1 basket discount. | Use a half-open promotional window. An offer ending at 11:00 is excluded at exactly 11:00. |
| BR-FLR-01 | Areas | Group tables by outlet and service area. The terrace filter shows only tables assigned to that terrace. | Retire an empty area without removing table history. A former terrace check still identifies its original area. |
| BR-FLR-02 | Dining tables | Serialize opening a table session across serving devices. Two simultaneous starts on table T04 create one active service session. | Warn before seating more guests than configured capacity. A party of five at a four-seat table requires acknowledgment. |
| BR-ORD-01 | Orders | Support dine-in, takeaway and delivery with channel-specific required fields. A takeaway order receives a pickup reference without requiring a dining table. | Send only unsent changes on the next submission. Adding one cake to two previously sent drinks releases exactly one new preparation item. |
| BR-ORD-02 | Order lines | Snapshot price, route and requested preparation for each order line. Changing tomorrow's latte price leaves today's sent line at USD 3.00. | Preserve the original revision when editing sent food. Changing one sent drink creates a linked amendment requiring station acknowledgment. |
| BR-KDS-01 | Stations | Route drinks and hot food to distinct assigned preparation stations. A latte reaches Bar and a sandwich reaches Kitchen with the same order number. | Use an approved fallback route when the display is unavailable. One failed display delivery queues a single fallback print or supervisor alert. |
| BR-KDS-02 | Tickets | Deduplicate ticket dispatch by order, station and send revision. Repeating the same send three times leaves one logical ticket per station. | Retain elapsed preparation time across screen refresh. A ticket started at 10:00 and finished at 10:06 shows six minutes. |
| BR-KDS-03 | Ticket items | Commit one preparation start and one ingredient issue per item revision. Two devices starting the same latte deduct its ingredients once. | Distinguish cancellation before preparation from disposal after start. An untouched cancelled drink has zero issue and a started discarded drink has one recorded loss. |
| BR-BIL-01 | Checks | Recalculate amounts from server-side line and pricing snapshots. Two USD 3 lattes, one USD 0.50 extra shot and one USD 4.50 sandwich total USD 11 before discount. | Block closure while any unapplied balance remains. A USD 10 bill with USD 4 settled remains open for USD 6. |
| BR-BIL-02 | Check lines | Allocate each ordered quantity once across active checks. A line for two drinks split one each cannot support a third allocation. | Distribute order discounts without losing the final minor unit. Three shares of USD 1 discount sum exactly to USD 1. |
| BR-BIL-03 | Splits | Split an open check by guest, selected item or amount. Splitting USD 10 equally three ways yields USD 3.33, USD 3.33 and USD 3.34. | Protect paid portions from reassignment. A settled child check cannot be merged into another open balance. |
| BR-PAY-01 | Tenders | Settle a check using a combination of verified tenders. USD 4 cash and USD 6 verified QR settle USD 10 with no balance. | Separate cash received from cash applied. USD 12 tendered on a USD 10 bill returns USD 2 change. |
| BR-PAY-02 | Payment events | Authenticate provider events and match merchant, amount and currency. A verified USD 5 event cannot complete a USD 6 QR intent. | Record a successful callback only once. Three identical callbacks post one applied amount and one settlement reference. |
| BR-PAY-03 | Refunds | Cap approved refunds by the remaining captured amount. A USD 6 tender with a prior USD 2 refund has USD 4 available. | Keep financial refunds independent of ingredient returns. Refunding a served latte creates no positive milk or bean movement. |
| BR-REC-01 | Recipes | Version recipes before changing their ingredient requirements. A sent latte using revision 1 retains its 18 g requirement after revision 2 is published. | Prevent two effective recipes for the same variant and preparation time. Overlapping live recipe versions cannot publish. |
| BR-REC-02 | Components | Convert each recipe component to the ingredient's base unit. A component recorded as 0.180 L deducts 180 ml per serving. | Reject an incompatible unit without an approved conversion. A milk recipe cannot silently convert grams to ml. |
| BR-REC-04 | Usage events | Apply the frozen recipe and selected substitutions at preparation start. Two 18 g lattes plus one 9 g extra shot consume 45 g of beans. | Reverse only an authorized unconsumed issue. A proven duplicate manual issue of 18 g is corrected by one linked positive 18 g movement. |
| BR-INV-01 | Ingredients | Track each ingredient in its designated base unit and purchase pack size. Receiving two 1 kg coffee bags creates 2000 g of beans. | Flag available stock at or below its configured reorder point. At 1955 g available and a 2000 g threshold the ingredient appears for replenishment. |
| BR-INV-02 | Lots | Allocate eligible lots in earliest-expiry order with a stable tie-breaker. A 20 g issue uses the earlier eligible lot before a later one. | Exclude quarantined or expired lots from allocation. A quarantined 500 g bag contributes zero available grams. |
| BR-PUR-01 | Suppliers | Require an approved supplier for new purchase commitments. A suspended supplier is excluded from new orders. | Retain historic delivery references after suspension. An existing receipt still displays the supplier used when accepted. |
| BR-PUR-02 | Purchase orders | Authorize order quantities and prices before receiving. An unapproved order cannot receive stock. | Track outstanding quantities after partial receipt. Ten coffee bags ordered and six accepted leave four outstanding. |
| BR-CNT-01 | Waste | Distinguish unissued stock waste from ingredients already consumed in preparation. Logging a discarded prepared latte records loss without issuing its ingredients twice. | Require a reason and unit for spoilage. A 50 ml milk write-off missing a reason cannot post. |
| BR-CNT-02 | Counts | Preserve a count snapshot and isolate movements after its cutoff. A transfer received after cutoff is absent from the original book balance. | Hide expected quantities from blind counters. A counting clerk cannot see expected grams before submission. |
| BR-CRM-01 | Customers | Allow anonymous sales without forcing loyalty enrollment. A guest check completes without a customer ID. | Review possible duplicates before merging customer profiles. Two matching phone numbers never trigger automatic point transfers. |
| BR-CRM-02 | Loyalty rules | Define eligible net spend and award rounding by program version. An illustrative one point per whole USD on USD 10 eligible spend earns 10 points. | Exclude service charge and tax when the program specifies net food value. A USD 10 food bill plus USD 0.50 service still earns 10 fixture points. |
| BR-DLV-01 | Channel orders | Deduplicate external orders using outlet, channel and partner reference. Two arrivals of EXT17 create one internal order. | Confirm availability and totals before accepting partner fulfillment. An unmapped menu code enters review without firing a ticket. |
| BR-DLV-02 | Pickup queue | Show a pickup reference without exposing guest details. The public board shows A017 and no phone number or full name. | Remove collected orders promptly from the ready list. Completing pickup A017 leaves zero active announcements for that order. |
| BR-DLV-04 | Partner settlements | Record platform fees separately from gross food sales. USD 20 gross less USD 3 platform fee yields USD 17 expected remittance. | Flag missing or short provider settlement. USD 16 received against USD 17 expected opens a USD 1 exception. |
| BR-FIN-01 | Shifts | Restrict a register and currency to one open drawer session. Two simultaneous shift starts for the same USD till produce one open shift. | Preserve outlet trading date across a midnight shift. A 01:30 transaction remains on the designated prior business date. |
| BR-FIN-02 | Cash entries | Post signed movements for cash sales, refunds, payouts and drops. A USD 4 cash portion increases expected cash by USD 4. | Exclude verified QR tenders from physical drawer amounts. The USD 6 QR portion has zero effect on counted notes. |
| BR-FIN-03 | Closings | Calculate drawer difference using cash movements and opening float. USD 50 opening plus USD 4 cash less USD 2 payout gives USD 52 expected and USD 51 counted gives minus USD 1. | Keep unexplained differences open for review. A cashier cannot close their own unresolved shortage without the required disposition. |
| BR-RPT-01 | Report runs | Apply the assigned outlet and cost-visibility policy to reports. A single-branch viewer cannot include another outlet's sales. | Retain filter and cutoff evidence for a saved report. A later refund changes a new run while the earlier snapshot remains reproducible. |
| BR-RPT-02 | Audit events | Log changes to prices, recipes, comps, voids, refunds and approvals. One supervisor comp records initiator, approver, amount and reason. | Avoid storing payment credentials in audit detail. A test export contains zero full payment secrets or reusable tokens. |
| BR-TEN-01 | Workspace provisioning | Provisioning is a job with a unique operation key and seven ordered steps. Retrying a run that stopped at step three completes steps three to seven and keeps one tenant. | Only a platform administrator or an approved sign-up may start a run. A half-created workspace cannot be opened by the client. |
| BR-TEN-02 | Client identity | The company profile starts empty and is owned by the client. A receipt shows only the client's own name, address and tax number. | Vendor or demonstration values in a live workspace are a release-blocking defect. Demonstration data is allowed only in a workspace marked as demo. |
| BR-TEN-03 | Service-safe status change | Restriction and suspension apply at the outlet's next trading cutoff. A suspension ordered at 19:30 with a 04:00 cutoff applies 8 hours 30 minutes later. | An immediate stop is allowed only for proven abuse or a security threat and needs two platform users. |
| BR-TEN-04 | Workspace address | A workspace address is unique, 3 to 40 characters, and not on the reserved list. Requests for admin, api or www are refused. | An address is not given to another company for 12 months after closure. |
| BR-TEN-05 | Company data isolation | Every read and write belongs to exactly one tenant and is checked in the application and again in PostgreSQL. A request from tenant A for a record of tenant B returns 404 and reveals nothing. | No report, export, cache, file, job or support tool is exempt. Any proven cross-tenant exposure is a critical incident. |
| BR-PLN-01 | Plan versions | A published plan version is never edited. Growth version 1 at USD 60 stays USD 60 for its subscribers after version 2 is published. | Moving clients to a new version needs the notice period agreed in the terms. |
| BR-PLN-02 | Entitlement check | The effective limit is the approved exception if active, otherwise plan limit plus add-ons. Starter with 2 terminals and one extra-terminal add-on allows 3. | Reducing a limit never deletes records. Extra records become read-only until use is within the limit. |
| BR-PLN-03 | Selling is never metered off | Orders, payments, printing and shift close are never refused because of a plan limit. A client at 130% of advised volume continues to sell. | Repeated high use leads to a commercial discussion, not a technical block. |
| BR-PLN-04 | Exceptions | An exception has a reason, an end date and a second approver. An exception ending on 30 April 2027 is inactive on 1 May 2027. | The proposer cannot approve. Open-ended exceptions are refused. |
| BR-SUB-01 | Trial | A trial lasts 14 days from activation. A trial started on 1 March 2027 ends on 15 March 2027. | At trial end without a plan, new sales stop at the next cutoff and data is kept for 30 days. |
| BR-SUB-02 | Renewal amount | Amount = base price + extra outlets × extra outlet price + add-ons, then tax. Growth with five outlets is 60 + (5 − 3) × 15 = USD 90.00, plus example tax 10% USD 9.00, total USD 99.00. | One renewal invoice per subscription and period. Tax treatment needs confirmation by a licensed Cambodian tax adviser. |
| BR-SUB-03 | Plan change | Upgrade: charge new price × days left ÷ days in period, less the same share of the old price. With 15 of 30 days left, 60 × 15/30 − 25 × 15/30 = 30.00 − 12.50 = USD 17.50. | A downgrade applies at period end without refund. It is refused while use exceeds the new limits. |
| BR-SUB-04 | Payment application | A payment counts only when confirmed by a billing officer with evidence or by a verified provider event. USD 60.00 confirmed on a USD 99.00 invoice leaves USD 39.00. | The same provider event is applied once. A mismatch in amount or currency goes to review. |
| BR-SUB-05 | Overdue schedule | Reminders at 1, 3 and 7 days overdue, restriction at 15, suspension at 30 and closure at 90. For a due date of 8 March 2027 these fall on 9, 11, 15 and 23 March, 7 April and 6 June 2027. | Restricted clients can still sell. Suspended owners can still sign in to pay and export. A billing officer may pause the schedule with a reason. |
| BR-SUB-06 | Credit notes | Issued invoices are never edited. A 5% credit on USD 90.00 is USD 4.50 plus example tax USD 0.45, total USD 4.95. | The requester cannot approve. Total credits cannot exceed the invoice total. |
| BR-AUT-01 | Workspace first | The workspace is resolved before the login name is searched. The name admin may exist once in each workspace. | An installed terminal remembers its workspace. No screen lists other workspaces. |
| BR-AUT-02 | Token scope | A token carries one realm and one tenant. A tenant A token used at tenant B is refused. | A person who works for two companies has two separate accounts. |
| BR-AUT-03 | Security minimum | The platform sets a minimum of 12 characters for passwords and a second factor for owner, administrator, finance and platform users. | Clients may choose stricter rules. A request for weaker rules is refused. PIN sign-in is limited to paired registers. |
| BR-AUT-04 | Invitations | An invitation is for one address, one workspace and one tenant role, for seven days. | An administrator cannot grant a role with more rights than their own. |
| BR-PAD-01 | Separate control plane | Platform users, addresses, tokens and permissions are separate from tenant ones. | Platform access is reached only through the platform address with a second factor and network restriction. |
| BR-PAD-02 | Support access | Support staff see no client data without an approved grant. A grant is for one agent, one ticket, read-only and at most four hours. | The client can end access at any time. Database access by engineers follows the incident procedure and is audited. |
| BR-OFF-01 | Offline scope | Only cash sales, receipts and station slips work offline, for at most 8 hours or USD 500.00 cash per terminal by default. | The first limit reached stops new offline sales. Clients accept the risk note before enabling. |
| BR-OFF-02 | Offline identity | Each offline event has a lease, a device sequence and a reserved receipt number. Uploading receipts 1001–1012 twice creates 12 receipts. | Reserved numbers that are not used are reported as unused and are never reissued. |
| BR-OFF-03 | Completed sales stand | A completed offline sale is always posted. A recipe needing 45 g when 30 g remains creates a shortage of 15 g for review. | A supervisor resolves the difference by recount or linked adjustment before the shift is closed. |
| BR-DGV-01 | Client data ownership | The client may export all its data during the subscription, while suspended and until erasure. | Export contains no password hash, token or platform-internal note. |
| BR-DGV-02 | Erasure | A closed workspace is erased 90 days after closure. Closure on 6 June 2027 gives 4 September 2027. | Records under legal hold stay. Backups expire within their own retention period, and a restored backup repeats completed erasures. |
| BR-DGV-03 | Single-tenant restore | Restore is prepared in an isolated copy, compared and then released for one tenant. | Two platform users are required. Release is refused if any row of another tenant would change. |
| BR-DEV-01 | API keys | A key belongs to one tenant, has listed permissions and ends within 12 months. | Keys cannot approve refunds, change roles or manage billing. |
| BR-DEV-02 | Webhooks | Each event is signed, has a stable ID and is sent at least once. | The receiver must ignore repeated IDs. Private network addresses are refused at saving and at sending. |

### 8.2 Pricing order and stock examples

Extend each variant and its charged options by quantity. Apply eligible item promotions first, distribute basket discounts over remaining eligible amounts, then calculate configured charges and tax. Round once at the approved currency boundary. Resolve any minor-unit residual by stable line order. Preserve allocated amounts on the receipt and reuse them in refund calculations.
Two USD 3 lattes with a single USD 0.50 shot and a USD 4.50 sandwich total USD 11. The USD 1 promotion gives USD 10 due. In a separate service exercise, add USD 0.50 service and USD 1.05 tax for USD 11.55. The untaxed base case uses USD 4 cash and USD 6 electronic tender.
At production start, a standard latte uses 18 g and an extra-shot latte uses 27 g, giving 45 g total. The coffee issue costs USD 0.54 at the accepted lot cost of USD 0.012 per gram. An already issued discard is classified as waste without a second deduction. A replacement drink receives its own preparation ID.

### 8.3 Subscription examples

Proposed plans, for decision in Appendix M:

| Plan | Monthly price | Annual price | Outlets | Terminals | Staff | Modules |
|---|---|---|---|---|---|---|
| Starter | USD 25.00 | USD 250.00 | 1 | 2 | 10 | M01–M10, M15, M16 |
| Growth | USD 60.00 | USD 600.00 | 3 included, up to 10 at USD 15.00 each | 5 per outlet | 25 per outlet | All except single sign-on and M24 |
| Enterprise | By quotation | By quotation | By contract | By contract | By contract | All, dedicated installation possible |

- **Renewal:** Growth with five outlets is 60 + 2 × 15 = USD 90.00. Example tax 10% is USD 9.00. Total USD 99.00. At 4,000 KHR per USD this is KHR 396,000.
- **Upgrade:** 15 of 30 days left from Starter to Growth. Charge 30.00, credit 12.50, net USD 17.50, example tax 1.75, total USD 19.25.
- **Annual:** the annual price equals ten monthly prices. Growth is USD 600.00, plus example tax USD 60.00, total USD 660.00.
- **Rounding:** calculate each line to the cent, half away from zero, add the lines, then calculate tax once on the subtotal.

# 9. Non-Functional Requirements

Non-functional requirements are measurable. Targets marked "Proposed" are ICT BMC proposals pending stakeholder confirmation (Appendix M). The reference workload for performance targets is defined in NFR rows "Concurrent users" and "Large dataset handling". Security requirements are specified separately in Section 19.

### 9.1 Quality Attribute Requirements

| NFR ID | Category | Attribute | Measurable Requirement Specification |
|---|---|---|---|
| NFR-01 | Performance | Concurrent users | Proposed pilot load is 30 active tills, 20 service tablets and 20 station screens across five outlets for 30 minutes, with fewer than 1% server errors. |
| NFR-02 | Performance | Large dataset handling | With 2 million historical checks and 10 million order lines, exact receipt lookup completes within 1 second at p95. |
| NFR-03 | Performance | Menu browsing | Load a cached 300-item outlet menu within 1.5 seconds at p95 on the approved terminal. |
| NFR-04 | Performance | Basket totals | Recalculate 25 lines with options, offers and service charges within 500 ms at p95. |
| NFR-05 | Performance | Station delivery | Display a committed send on every connected destination within 2 seconds at p95 under pilot load. |
| NFR-06 | Performance | Cash checkout | Commit a ten-line cash transaction within 2 seconds at p95, excluding paper output. |
| NFR-07 | Performance | Close report | Calculate a 1,000-entry register summary within 5 seconds at p95. |
| NFR-08 | Availability | Trading availability | Proposed monthly availability is 99.5% for ordering, preparation acknowledgment and settlement during scheduled trading hours. |
| NFR-09 | Availability | Printer fault | A disconnected printer shall leave every posted receipt retrievable throughout a 30-minute fault drill. |
| NFR-10 | Reliability | Kitchen replay | One hundred identical submit retries produce one logical ticket per required station and revision. |
| NFR-11 | Reliability | Concurrent editing | In 50 simultaneous line-edit pairs, preserve one valid revision and show a conflict for each stale write. |
| NFR-12 | Reliability | Prep event replay | One hundred replays of the same production start yield one set of component issues. |
| NFR-13 | Reliability | Callback replay | Repeated delivery of one payment success 100 times yields one posted tender. |
| NFR-14 | Reliability | Open shift recovery | Recover pending checks and their current station status within 60 seconds after terminal reconnection on the pilot network. |
| NFR-15 | Reliability | Partial payment | Across 20 injected disconnects between tenders, recover each previously applied amount and the exact unpaid remainder. |
| NFR-16 | Scalability | Peak ordering | At twice the reference ordering load with extra workers, station delivery stays below 4 seconds at p95. |
| NFR-17 | Maintainability | Menu revisions | Run fixed-price, modifier, combo, recipe substitution and historical reprint fixtures on every price-engine release. |
| NFR-18 | Maintainability | Schema upgrades | Rehearse forward migration and roll back to a compatible recovery point using a prior-release copy before launch. |
| NFR-19 | Usability | Counter speed | Four of five trained cashiers enter two modified drinks and a sandwich and settle cash within 60 seconds. |
| NFR-20 | Usability | Bar task | Five pilot baristas can identify the extra-shot drink and its milk selection in ten mixed tickets without opening the financial check. |
| NFR-21 | Usability | Table service | Four of five trained servers move a party and add one round within 45 seconds without resending the first round. |
| NFR-22 | Accessibility | Keyboard | Complete menu search, modifier choice, payment and reprint using keyboard navigation alone. |
| NFR-23 | Accessibility | Status | Display text labels alongside color for pending, preparing, ready, late and cancelled items. |
| NFR-24 | Accessibility | Touch controls | Use a proposed minimum 44 by 44 CSS pixel target for primary station and checkout actions on supported touch screens. |
| NFR-25 | Compatibility | Browser matrix | Verify checkout and shift close on the approved desktop browsers and service tablet configuration before release. |
| NFR-26 | Compatibility | Output devices | Print ten bilingual test receipts and ten station slips without clipping modifier text or totals on each approved paper width. |
| NFR-27 | Localization | Khmer display | A native reviewer verifies 30 menu labels, ten preparation notes and three bilingual receipt examples. |
| NFR-28 | Localization | Business date | Apply the outlet cutoff correctly to tests one second before, exactly at and one second after local rollover. |
| NFR-29 | Localization | Currencies | Reproduce both tender and settlement amounts with the stored rate on all dual-currency fixtures. |
| NFR-30 | Data | Unit arithmetic | One thousand 0.001 kg inputs yield exactly 1000 g in an ingredient measured in grams. |
| NFR-31 | Data | Rounding | All three-way split fixtures reconcile child amounts to the source check with zero unassigned minor units. |
| NFR-32 | Data | Recipe lineage | Resolve each of 50 sampled issues to the frozen recipe or the corresponding batch, plus its consumed lot. |
| NFR-33 | Data | Import replay | Reprocessing 5,000 unchanged menu and inventory records adds zero duplicate master records. |
| NFR-34 | Privacy | Kitchen projection | All kitchen responses exclude addresses, contact numbers, loyalty balances and payment credentials. |
| NFR-35 | Privacy | Public pickup | In all pilot pickup fixtures expose only the public code and operational collection state. |
| NFR-36 | Auditability | Exceptions | Trace each of 30 sampled voids, remakes and restricted discounts to an actor, reason and source revision. |
| NFR-37 | Auditability | Tender evidence | Link every submitted refund in the acceptance dataset to a verified source tender and remaining refundable balance. |
| NFR-38 | Operability | Station backlog | Alert the expediter when an online destination has failed to acknowledge a send for the proposed 30-second threshold. |
| NFR-39 | Operability | Payment uncertainty | Alert finance within five minutes after the agreed pending-payment age threshold is exceeded. |
| NFR-40 | Operability | Stock drift | Rebuild balances daily from signed stock entries and report every discrepancy by outlet and lot. |
| NFR-41 | Backup | Recovery point | Proposed recovery point is at most 15 minutes of database changes, tested with an isolated recovery exercise. |
| NFR-42 | Backup | Recovery time | Restore open orders, prior checks and private receipt artifacts within four hours in the pilot exercise. |
| NFR-43 | Deployment | Branch readiness | Require one test order for each active route, one refund, one interrupted print and one till close before live sales. |
| NFR-44 | Portability | On-premises test | Install on a clean approved Docker host and complete a local-network counter-to-kitchen transaction. |
| NFR-45 | Supportability | Trace lookup | Locate a disputed check, its ticket revisions and payment references within five minutes using a receipt identifier. |
| NFR-46 | Performance | Many companies | Proposed: with 200 companies, 500 outlets and 1,500 active terminals, order submission stays below 1 second and menu loading below 1.5 seconds at p95 for 60 minutes. |
| NFR-47 | Performance | Fair sharing | When one company sends ten times its normal load, the p95 order time of all other companies rises by no more than 10%. |
| NFR-48 | Performance | Row security cost | Row-level security adds no more than 10% to the p95 time of the 20 most-used queries, measured with 200 companies. |
| NFR-49 | Availability | Service target | Proposed monthly availability is 99.9% for sign-in, ordering and settlement. That allows 43.2 minutes in a 30-day month. NFR-08 remains the pilot target. |
| NFR-50 | Availability | Release without closing | A normal release causes no failed order request during a 30-minute test with constant load. |
| NFR-51 | Reliability | Offline trading | In 20 random internet cuts between 1 minute and 8 hours, 100% of completed offline sales are posted exactly once. |
| NFR-52 | Scalability | Growth | Adding API and worker instances doubles order throughput by at least 1.7 times without a code change. |
| NFR-53 | Scalability | New company | Creating company number 1,000 takes no longer than 60 seconds and needs no database schema change. |
| NFR-54 | Maintainability | One version | All shared companies run the same version. Client differences use settings, plans and feature flags, never separate source code. |
| NFR-55 | Maintainability | Schema change | Each migration works with the previous and the new application version and holds no table lock longer than 5 seconds on the reference dataset. |
| NFR-56 | Data | Tenant key coverage | An automatic check fails the build if a tenant table lacks tenant_id, a composite tenant key or a forced row policy. |
| NFR-57 | Privacy | Platform view | All platform console responses exclude guest names, phone numbers, addresses and sales detail. |
| NFR-58 | Auditability | Invoice evidence | For 30 sampled platform invoices, recalculation from stored plan version, quantity and tax rate gives the same total to the cent. |
| NFR-59 | Operability | Company-level tracing | Each log line, metric and trace has the tenant ID, and an operator can filter one company within 10 seconds. |
| NFR-60 | Operability | Early warning | Alert within five minutes when a company with open shifts has no successful order request for 15 minutes. |
| NFR-61 | Backup | One-company restore | A quarterly exercise restores one company within 4 hours with zero changed rows in other companies. |
| NFR-62 | Deployment | Dedicated option | The same images run as a dedicated installation for one company by configuration only. |
| NFR-63 | Localization | SaaS texts | All sign-up, billing, restriction, offline and support texts are available in English and Khmer and reviewed by a native reader. |
| NFR-64 | Supportability | Response targets | Proposed first response: critical 1 hour, high 4 hours, normal 1 business day, low 3 business days. |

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

# 10. Database Design

### 10.1 Ownership and common fields

- **Tenant tables** (kinds master, config, doc, line and ledger) belong to one company. They have tenant_id, a unique key (tenant_id, id) and a forced row policy.
- **Global tables** (kind global) hold plans, platform users and similar operator data. The tenant application role has no direct right to them. Client screens read allowed values through limited views.
- **Exceptions:** signup_requests before provisioning and incidents have a null tenant_id. Only the control-plane role can read them.
- **Identifiers:** use UUID primary keys. Foreign keys between tenant tables include tenant_id.
- **History:** posted cash, usage, stock, points, audit and lifecycle records are append-only.
- **Amounts:** store amounts, currencies and rates with exact numeric types. Store the version of menu, recipe, offer, tax and plan used by each transaction.

The first specification used TEXT for many short values. The build may use VARCHAR with a length check for these columns.

### 10.2 Normalized PostgreSQL Table Specifications

The data dictionary defines 111 tables. Each table lists its standard columns followed by table-specific columns; audit and versioning columns follow the kind definitions in Section 10.1. Every tenant table has tenant_id, a forced row policy and a unique key (tenant_id, id). Where a table lists tenant_id again, the row states its extra foreign key or index. Current balances can be rebuilt from posted movements.

#### 10.2.1 outlets

Branches of one client company, each with its own trading day and time zone. Module: M01 Outlet administration. Kind: master.

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "master": UUID id, tenant_id, created_at, created_by, outlet scope as applicable; updated_at, updated_by, row_version. |
| code | TEXT | - | N | - | Code. |
| name | TEXT | - | N | - | Name. |
| zone | TEXT | - | N | - | Zone. |
| trading_cutoff | TEXT | - | N | - | Trading cutoff. |
| base_currency | TEXT | - | N | - | Base currency. |

#### 10.2.2 terminals

Registers and tablets paired to one branch. Module: M01 Outlet administration. Kind: master.

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "master": UUID id, tenant_id, created_at, created_by, outlet scope as applicable; updated_at, updated_by, row_version. |
| outlet_id | UUID | FK→outlets; IDX | N | - | Reference to outlets in this merchant. |
| terminal_code | TEXT | IDX | N | - | Terminal code. |
| printer_profile | TEXT | - | N | - | Printer profile. |
| enabled | BOOLEAN | - | N | - | Enabled. |

#### 10.2.3 users

Staff accounts of one client company. The login name is unique within that company only. Module: M01 Outlet administration. Kind: master.

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "master": UUID id, tenant_id, created_at, created_by, outlet scope as applicable; updated_at, updated_by, row_version. |
| login_name | TEXT | - | N | - | Login name. |
| enabled | BOOLEAN | - | N | - | Enabled. |
| mfa_enabled | BOOLEAN | - | N | - | Mfa enabled. |

#### 10.2.4 grants

Role assignments of a user, by branch and period. Module: M01 Outlet administration. Kind: master.

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "master": UUID id, tenant_id, created_at, created_by, outlet scope as applicable; updated_at, updated_by, row_version. |
| user_id | UUID | FK→users; IDX | N | - | Reference to users in this merchant. |
| outlet_id | UUID | FK→outlets; IDX | N | - | Reference to outlets in this merchant. |
| role_code | TEXT | IDX | N | - | Role code. |
| valid_from | TIMESTAMPTZ | - | N | - | Valid from. UTC instant. |
| valid_until | TIMESTAMPTZ | - | Y | - | Valid until. UTC instant. |

#### 10.2.5 menu_items

Sellable food and drink items with English and Khmer names. Module: M02 Menu and modifiers. Kind: master.

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "master": UUID id, tenant_id, created_at, created_by, outlet scope as applicable; updated_at, updated_by, row_version. |
| sku | TEXT | - | N | - | Sku. |
| category | TEXT | - | N | - | Category. |
| label_en | TEXT | - | N | - | Label en. |
| label_km | TEXT | - | N | - | Label km. |
| station_id | UUID | FK→stations; IDX | N | - | Reference to stations in this merchant. |
| active | BOOLEAN | - | N | - | Active. |
| category_sort | INTEGER | - | N | - | Category sort. |
| availability | JSONB | - | N | - | Availability. |

#### 10.2.6 variants

Sizes or versions of a menu item with their own price and recipe. Module: M02 Menu and modifiers. Kind: master.

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "master": UUID id, tenant_id, created_at, created_by, outlet scope as applicable; updated_at, updated_by, row_version. |
| item_id | UUID | FK→menu_items; IDX | N | - | Reference to menu items in this merchant. |
| size_code | TEXT | IDX | N | - | Size code. |
| price | NUMERIC(18,4) | - | N | - | Price. In document currency. |
| currency | TEXT | - | N | - | Currency. |
| barcode | TEXT | - | Y | - | Barcode. |
| available | BOOLEAN | - | N | - | Available. |

#### 10.2.7 modifier_groups

Sets of choices offered for an item, with minimum and maximum selections. Module: M02 Menu and modifiers. Kind: master.

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "master": UUID id, tenant_id, created_at, created_by, outlet scope as applicable; updated_at, updated_by, row_version. |
| item_id | UUID | FK→menu_items; IDX | N | - | Reference to menu items in this merchant. |
| group_name | TEXT | - | N | - | Group name. |
| min_choices | INTEGER | - | N | - | Min choices. |
| max_choices | INTEGER | - | N | - | Max choices. |
| sort_order | INTEGER | - | N | - | Sort order. |

#### 10.2.8 options

Single choices in a modifier group, with price and ingredient change. Module: M02 Menu and modifiers. Kind: master.

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "master": UUID id, tenant_id, created_at, created_by, outlet scope as applicable; updated_at, updated_by, row_version. |
| group_id | UUID | FK→modifier_groups; IDX | N | - | Reference to modifier groups in this merchant. |
| option_code | TEXT | IDX | N | - | Option code. |
| price_delta | NUMERIC(18,4) | - | N | - | Price delta. In document currency. |
| ingredient_delta | JSONB | - | N | - | Ingredient delta. |
| active | BOOLEAN | - | N | - | Active. |

#### 10.2.9 price_books

Dated price lists by channel and branch. Module: M03 Prices, deals and charges. Kind: master.

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "master": UUID id, tenant_id, created_at, created_by, outlet scope as applicable; updated_at, updated_by, row_version. |
| outlet_id | UUID | FK→outlets; IDX | N | - | Reference to outlets in this merchant. |
| channel | TEXT | - | N | - | Channel. |
| currency | TEXT | - | N | - | Currency. |
| valid_from | TIMESTAMPTZ | - | N | - | Valid from. UTC instant. |
| valid_until | TIMESTAMPTZ | - | Y | - | Valid until. UTC instant. |
| priority | INTEGER | - | N | - | Priority. |
| prices | JSONB | - | N | - | Prices. |

#### 10.2.10 offers

Promotions with period, eligibility and stacking policy. Module: M03 Prices, deals and charges. Kind: master.

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "master": UUID id, tenant_id, created_at, created_by, outlet scope as applicable; updated_at, updated_by, row_version. |
| code | TEXT | - | N | - | Code. |
| starts_at | TIMESTAMPTZ | IDX | N | - | Starts at. UTC instant. |
| ends_at | TIMESTAMPTZ | IDX | N | - | Ends at. UTC instant. |
| eligibility | JSONB | - | N | - | Eligibility. |
| amount | NUMERIC(18,4) | - | N | - | Amount. In document currency. |
| stacking_code | TEXT | IDX | N | - | Stacking code. |

#### 10.2.11 charges

Service charge and tax rules by branch and effective date. Module: M03 Prices, deals and charges. Kind: master.

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "master": UUID id, tenant_id, created_at, created_by, outlet scope as applicable; updated_at, updated_by, row_version. |
| outlet_id | UUID | FK→outlets; IDX | N | - | Reference to outlets in this merchant. |
| charge_type | TEXT | - | N | - | Charge type. |
| basis | TEXT | - | N | - | Basis. |
| rate | NUMERIC(18,8) | - | N | - | Rate. Store exact rate at event time. |
| tax_mode | TEXT | - | N | - | Tax mode. |

#### 10.2.12 overrides

Approved exceptions to a line price or discount. Module: M03 Prices, deals and charges. Kind: master.

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "master": UUID id, tenant_id, created_at, created_by, outlet scope as applicable; updated_at, updated_by, row_version. |
| line_id | UUID | FK→order_lines; IDX | N | - | Reference to order lines in this merchant. |
| requested_by | UUID | FK→users; IDX | N | - | Reference to users in this merchant. |
| approved_by | UUID | FK→users; IDX | Y | - | Reference to users in this merchant. |
| reason | TEXT | - | N | - | Reason. |
| amount | NUMERIC(18,4) | - | N | - | Amount. In document currency. |

#### 10.2.13 areas

Service areas of a branch, such as Main room or Terrace. Module: M04 Tables and guest service. Kind: master.

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "master": UUID id, tenant_id, created_at, created_by, outlet scope as applicable; updated_at, updated_by, row_version. |
| outlet_id | UUID | FK→outlets; IDX | N | - | Reference to outlets in this merchant. |
| name | TEXT | - | N | - | Name. |
| display_order | INTEGER | - | N | - | Display order. |

#### 10.2.14 dining_tables

Tables with capacity and area. Module: M04 Tables and guest service. Kind: master.

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "master": UUID id, tenant_id, created_at, created_by, outlet scope as applicable; updated_at, updated_by, row_version. |
| area_id | UUID | FK→areas; IDX | N | - | Reference to areas in this merchant. |
| label | TEXT | - | N | - | Label. |
| seats | INTEGER | - | N | - | Seats. |
| map_position | JSONB | - | N | - | Map position. |

#### 10.2.15 table_sessions

One party's stay at a table, from seating to close. Module: M04 Tables and guest service. Kind: doc. Status transitions: Appendix H.

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "doc": UUID id, tenant_id, created_at, created_by, outlet scope as applicable; updated_at, updated_by, row_version, doc_no and status. |
| table_id | UUID | FK→dining_tables; IDX | N | - | Reference to dining tables in this merchant. |
| server_id | UUID | FK→users; IDX | N | - | Reference to users in this merchant. |
| guests | INTEGER | - | N | - | Guests. |
| opened_at | TIMESTAMPTZ | IDX | N | - | Opened at. UTC instant. |
| prior_session_id | UUID | FK→table_sessions; IDX | Y | - | Reference to table sessions in this merchant. |

#### 10.2.16 seat_allocations

Link between ordered items and seats for splitting. Module: M04 Tables and guest service. Kind: master.

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "master": UUID id, tenant_id, created_at, created_by, outlet scope as applicable; updated_at, updated_by, row_version. |
| session_id | UUID | FK→table_sessions; IDX | N | - | Reference to table sessions in this merchant. |
| line_id | UUID | FK→order_lines; IDX | N | - | Reference to order lines in this merchant. |
| seat_no | INTEGER | IDX | N | - | Seat no. |
| quantity | NUMERIC(18,6) | - | N | - | Quantity. Record source precision and unit. |

#### 10.2.17 orders

Guest requests with channel, revision and status. Module: M05 Order entry and fulfillment. Kind: doc. Status transitions: Appendix H.

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "doc": UUID id, tenant_id, created_at, created_by, outlet scope as applicable; updated_at, updated_by, row_version, doc_no and status. |
| terminal_id | UUID | FK→terminals; IDX | N | - | Reference to terminals in this merchant. |
| session_id | UUID | FK→table_sessions; IDX | Y | - | Reference to table sessions in this merchant. |
| channel | TEXT | - | N | - | Channel. |
| pickup_no | TEXT | IDX | Y | - | Pickup no. |
| business_date | DATE | - | N | - | Business date. |
| customer_id | UUID | FK→customers; IDX | Y | - | Reference to customers in this merchant. |
| order_version | INTEGER | - | N | - | Order version. |
| service_policy | TEXT | - | N | - | Service policy. |
| send_revision | INTEGER | - | N | - | Send revision. |

#### 10.2.18 order_lines

Ordered items with frozen price, route and recipe version. Module: M05 Order entry and fulfillment. Kind: master.

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "master": UUID id, tenant_id, created_at, created_by, outlet scope as applicable; updated_at, updated_by, row_version. |
| order_id | UUID | FK→orders; IDX | N | - | Reference to orders in this merchant. |
| variant_id | UUID | FK→variants; IDX | N | - | Reference to variants in this merchant. |
| quantity | NUMERIC(18,6) | - | N | - | Quantity. Record source precision and unit. |
| unit_price | NUMERIC(18,4) | - | N | - | Unit price. In document currency. |
| recipe_id | UUID | FK→recipes; IDX | Y | - | Reference to recipes in this merchant. |
| note | TEXT | - | Y | - | Note. |
| revision | INTEGER | - | N | - | Revision. |
| option_snapshot | JSONB | - | N | - | Option snapshot. |
| route_snapshot | JSONB | - | N | - | Route snapshot. |
| billable_qty | NUMERIC(18,6) | - | N | - | Billable qty. Record source precision and unit. |

#### 10.2.19 line_options

Options chosen for an order line with frozen price. Module: M05 Order entry and fulfillment. Kind: master.

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "master": UUID id, tenant_id, created_at, created_by, outlet scope as applicable; updated_at, updated_by, row_version. |
| line_id | UUID | FK→order_lines; IDX | N | - | Reference to order lines in this merchant. |
| option_id | UUID | FK→options; IDX | N | - | Reference to options in this merchant. |
| quantity | NUMERIC(18,6) | - | N | - | Quantity. Record source precision and unit. |
| price_delta | NUMERIC(18,4) | - | N | - | Price delta. In document currency. |
| preparation_text | TEXT | - | N | - | Preparation text. |

#### 10.2.20 handoffs

Delivery of finished items to the guest or courier. Module: M05 Order entry and fulfillment. Kind: master.

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "master": UUID id, tenant_id, created_at, created_by, outlet scope as applicable; updated_at, updated_by, row_version. |
| order_id | UUID | FK→orders; IDX | N | - | Reference to orders in this merchant. |
| actor_id | UUID | FK→users; IDX | N | - | Reference to users in this merchant. |
| handoff_type | TEXT | - | N | - | Handoff type. |
| confirmed_at | TIMESTAMPTZ | IDX | N | - | Confirmed at. UTC instant. |
| recipient_ref | TEXT | IDX | Y | - | Recipient ref. |
| item_refs | JSONB | - | N | - | Item refs. |

#### 10.2.21 stations

Preparation destinations such as Bar and Kitchen. Module: M06 Kitchen and barista display. Kind: master.

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "master": UUID id, tenant_id, created_at, created_by, outlet scope as applicable; updated_at, updated_by, row_version. |
| outlet_id | UUID | FK→outlets; IDX | N | - | Reference to outlets in this merchant. |
| name | TEXT | - | N | - | Name. |
| device_profile | TEXT | - | N | - | Device profile. |
| fallback_printer | TEXT | - | Y | - | Fallback printer. |

#### 10.2.22 tickets

Work sent to one station for one order revision. Module: M06 Kitchen and barista display. Kind: doc. Status transitions: Appendix H.

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "doc": UUID id, tenant_id, created_at, created_by, outlet scope as applicable; updated_at, updated_by, row_version, doc_no and status. |
| station_id | UUID | FK→stations; IDX | N | - | Reference to stations in this merchant. |
| order_id | UUID | FK→orders; IDX | N | - | Reference to orders in this merchant. |
| send_key | TEXT | - | N | - | Send key. |
| sent_at | TIMESTAMPTZ | IDX | N | - | Sent at. UTC instant. |
| acknowledged_at | TIMESTAMPTZ | IDX | Y | - | Acknowledged at. UTC instant. |
| started_at | TIMESTAMPTZ | IDX | Y | - | Started at. UTC instant. |
| ready_at | TIMESTAMPTZ | IDX | Y | - | Ready at. UTC instant. |

#### 10.2.23 ticket_items

Single preparation tasks with start and finish time. Module: M06 Kitchen and barista display. Kind: master.

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "master": UUID id, tenant_id, created_at, created_by, outlet scope as applicable; updated_at, updated_by, row_version. |
| ticket_id | UUID | FK→tickets; IDX | N | - | Reference to tickets in this merchant. |
| line_id | UUID | FK→order_lines; IDX | N | - | Reference to order lines in this merchant. |
| line_revision | INTEGER | - | N | - | Line revision. |
| quantity | NUMERIC(18,6) | - | N | - | Quantity. Record source precision and unit. |
| state_code | TEXT | IDX | N | - | State code. |
| attempt_key | TEXT | - | N | - | Attempt key. |
| started_at | TIMESTAMPTZ | IDX | Y | - | Started at. UTC instant. |
| ready_at | TIMESTAMPTZ | IDX | Y | - | Ready at. UTC instant. |

#### 10.2.24 remakes

Replacement preparations with reason and approver. Module: M06 Kitchen and barista display. Kind: master.

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "master": UUID id, tenant_id, created_at, created_by, outlet scope as applicable; updated_at, updated_by, row_version. |
| ticket_item_id | UUID | FK→ticket_items; IDX | N | - | Reference to ticket items in this merchant. |
| reason | TEXT | - | N | - | Reason. |
| approved_by | UUID | FK→users; IDX | N | - | Reference to users in this merchant. |
| replacement_id | UUID | FK→ticket_items; IDX | Y | - | Reference to ticket items in this merchant. |
| requested_by | UUID | FK→users; IDX | N | - | Reference to users in this merchant. |

#### 10.2.25 checks

Amounts to be paid for all or part of an order. Module: M07 Checks, splitting and receipts. Kind: doc. Status transitions: Appendix H.

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "doc": UUID id, tenant_id, created_at, created_by, outlet scope as applicable; updated_at, updated_by, row_version, doc_no and status. |
| order_id | UUID | FK→orders; IDX | N | - | Reference to orders in this merchant. |
| currency | TEXT | - | N | - | Currency. |
| subtotal | NUMERIC(18,4) | - | N | - | Subtotal. In document currency. |
| discount | NUMERIC(18,4) | - | N | - | Discount. In document currency. |
| service | NUMERIC(18,4) | - | N | - | Service. In document currency. |
| tax | NUMERIC(18,4) | - | N | - | Tax. In document currency. |
| total | NUMERIC(18,4) | - | N | - | Total. In document currency. |
| parent_id | UUID | FK→checks; IDX | Y | - | Reference to checks in this merchant. |
| pricing_snapshot | JSONB | - | N | - | Pricing snapshot. |

#### 10.2.26 check_lines

Quantities and amounts allocated to a check. Module: M07 Checks, splitting and receipts. Kind: master.

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "master": UUID id, tenant_id, created_at, created_by, outlet scope as applicable; updated_at, updated_by, row_version. |
| check_id | UUID | FK→checks; IDX | N | - | Reference to checks in this merchant. |
| line_id | UUID | FK→order_lines; IDX | N | - | Reference to order lines in this merchant. |
| quantity | NUMERIC(18,6) | - | N | - | Quantity. Record source precision and unit. |
| net | NUMERIC(18,4) | - | N | - | Net. In document currency. |
| allocated_discount | NUMERIC(18,4) | - | N | - | Allocated discount. In document currency. |

#### 10.2.27 splits

Links between a parent check and its divided checks. Module: M07 Checks, splitting and receipts. Kind: master.

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "master": UUID id, tenant_id, created_at, created_by, outlet scope as applicable; updated_at, updated_by, row_version. |
| source_id | UUID | FK→checks; IDX | N | - | Reference to checks in this merchant. |
| target_id | UUID | FK→checks; IDX | N | - | Reference to checks in this merchant. |
| split_method | TEXT | - | N | - | Split method. |
| amount | NUMERIC(18,4) | - | N | - | Amount. In document currency. |

#### 10.2.28 receipts

Issued guest receipts with their permanent number. Module: M07 Checks, splitting and receipts. Kind: master.

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "master": UUID id, tenant_id, created_at, created_by, outlet scope as applicable; updated_at, updated_by, row_version. |
| check_id | UUID | FK→checks; IDX | N | - | Reference to checks in this merchant. |
| receipt_no | TEXT | IDX | N | - | Receipt no. |
| snapshot | JSONB | - | N | - | Snapshot. |
| locale | TEXT | - | N | - | Locale. |
| issued_at | TIMESTAMPTZ | IDX | N | - | Issued at. UTC instant. |
| template_version | INTEGER | - | N | - | Template version. |

#### 10.2.29 tenders

Payments applied to a check by method and currency. Module: M08 Payments and refunds. Kind: doc. Status transitions: Appendix H.

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "doc": UUID id, tenant_id, created_at, created_by, outlet scope as applicable; updated_at, updated_by, row_version, doc_no and status. |
| check_id | UUID | FK→checks; IDX | N | - | Reference to checks in this merchant. |
| shift_id | UUID | FK→shifts; IDX | N | - | Reference to shifts in this merchant. |
| method | TEXT | - | N | - | Method. |
| currency | TEXT | - | N | - | Currency. |
| received | NUMERIC(18,4) | - | N | - | Received. In document currency. |
| applied | NUMERIC(18,4) | - | N | - | Applied. In document currency. |
| change_amount | NUMERIC(18,4) | - | N | - | Change amount. In document currency. |
| operation_key | TEXT | - | N | - | Operation key. |
| fx_id | UUID | FK→fx_rates; IDX | Y | - | Reference to fx rates in this merchant. |
| provider_ref | TEXT | IDX | Y | - | Provider ref. |

#### 10.2.30 payment_events

Verified messages from a payment provider. Module: M08 Payments and refunds. Kind: ledger.

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "ledger": UUID id, tenant_id, created_at, created_by, outlet scope as applicable; immutable event. |
| tender_id | UUID | FK→tenders; IDX | Y | - | Reference to tenders in this merchant. |
| provider_ref | TEXT | IDX | N | - | Provider ref. |
| event_key | TEXT | - | N | - | Event key. |
| amount | NUMERIC(18,4) | - | N | - | Amount. In document currency. |
| currency | TEXT | - | N | - | Currency. |
| outcome | TEXT | - | N | - | Outcome. |
| received_at | TIMESTAMPTZ | IDX | N | - | Received at. UTC instant. |
| resolution_code | TEXT | IDX | Y | - | Resolution code. |

#### 10.2.31 refunds

Returns of captured money linked to the original tender. Module: M08 Payments and refunds. Kind: doc. Status transitions: Appendix H.

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "doc": UUID id, tenant_id, created_at, created_by, outlet scope as applicable; updated_at, updated_by, row_version, doc_no and status. |
| tender_id | UUID | FK→tenders; IDX | N | - | Reference to tenders in this merchant. |
| requested_by | UUID | FK→users; IDX | N | - | Reference to users in this merchant. |
| approved_by | UUID | FK→users; IDX | Y | - | Reference to users in this merchant. |
| amount | NUMERIC(18,4) | - | N | - | Amount. In document currency. |
| reason | TEXT | - | N | - | Reason. |
| operation_key | TEXT | - | N | - | Operation key. |
| provider_ref | TEXT | IDX | Y | - | Provider ref. |
| check_id | UUID | FK→checks; IDX | N | - | Reference to checks in this merchant. |

#### 10.2.32 fx_rates

Dated exchange rates used for a second currency. Module: M08 Payments and refunds. Kind: master.

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "master": UUID id, tenant_id, created_at, created_by, outlet scope as applicable; updated_at, updated_by, row_version. |
| from_currency | TEXT | - | N | - | From currency. |
| to_currency | TEXT | - | N | - | To currency. |
| rate | NUMERIC(18,8) | - | N | - | Rate. Store exact rate at event time. |
| effective_at | TIMESTAMPTZ | IDX | N | - | Effective at. UTC instant. |

#### 10.2.33 recipes

Versioned ingredient requirements of a variant or batch. Module: M09 Recipes and batch preparation. Kind: master.

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "master": UUID id, tenant_id, created_at, created_by, outlet scope as applicable; updated_at, updated_by, row_version. |
| variant_id | UUID | FK→variants; IDX | N | - | Reference to variants in this merchant. |
| revision | INTEGER | - | N | - | Revision. |
| servings | NUMERIC(18,6) | - | N | - | Servings. Record source precision and unit. |
| valid_from | TIMESTAMPTZ | - | N | - | Valid from. UTC instant. |
| yield_unit | TEXT | - | N | - | Yield unit. |

#### 10.2.34 components

Ingredient quantities of a recipe. Module: M09 Recipes and batch preparation. Kind: master.

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "master": UUID id, tenant_id, created_at, created_by, outlet scope as applicable; updated_at, updated_by, row_version. |
| recipe_id | UUID | FK→recipes; IDX | N | - | Reference to recipes in this merchant. |
| ingredient_id | UUID | FK→ingredients; IDX | N | - | Reference to ingredients in this merchant. |
| quantity | NUMERIC(18,6) | - | N | - | Quantity. Record source precision and unit. |
| unit_code | TEXT | IDX | N | - | Unit code. |
| loss_factor | NUMERIC(18,8) | - | N | - | Loss factor. Store exact rate at event time. |

#### 10.2.35 prep_batches

Production of a prepared item such as syrup. Module: M09 Recipes and batch preparation. Kind: doc. Status transitions: Appendix H.

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "doc": UUID id, tenant_id, created_at, created_by, outlet scope as applicable; updated_at, updated_by, row_version, doc_no and status. |
| recipe_id | UUID | FK→recipes; IDX | N | - | Reference to recipes in this merchant. |
| output_lot_id | UUID | FK→lots; IDX | Y | - | Reference to lots in this merchant. |
| planned_yield | NUMERIC(18,6) | - | N | - | Planned yield. Record source precision and unit. |
| actual_yield | NUMERIC(18,6) | - | N | - | Actual yield. Record source precision and unit. |
| total_cost | NUMERIC(18,6) | - | N | - | Total cost. Historical cost basis. |

#### 10.2.36 usage_events

Ingredient use recorded at preparation start. Module: M09 Recipes and batch preparation. Kind: ledger.

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "ledger": UUID id, tenant_id, created_at, created_by, outlet scope as applicable; immutable event. |
| ticket_item_id | UUID | FK→ticket_items; IDX | Y | - | Reference to ticket items in this merchant. |
| batch_id | UUID | FK→prep_batches; IDX | Y | - | Reference to prep batches in this merchant. |
| ingredient_id | UUID | FK→ingredients; IDX | N | - | Reference to ingredients in this merchant. |
| lot_id | UUID | FK→lots; IDX | N | - | Reference to lots in this merchant. |
| quantity | NUMERIC(18,6) | - | N | - | Quantity. Record source precision and unit. |
| event_key | TEXT | - | N | - | Event key. |
| component_id | UUID | FK→components; IDX | Y | - | Reference to components in this merchant. |
| movement_id | UUID | FK→movements; IDX | N | - | Reference to movements in this merchant. |

#### 10.2.37 ingredients

Stock items with base unit, pack size and reorder point. Module: M10 Ingredients and outlet stock. Kind: master.

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "master": UUID id, tenant_id, created_at, created_by, outlet scope as applicable; updated_at, updated_by, row_version. |
| sku | TEXT | - | N | - | Sku. |
| name | TEXT | - | N | - | Name. |
| base_unit | TEXT | - | N | - | Base unit. |
| reorder_level | NUMERIC(18,6) | - | N | - | Reorder level. Record source precision and unit. |
| average_cost | NUMERIC(18,6) | - | N | - | Average cost. Historical cost basis. |
| purchase_pack | NUMERIC(18,6) | - | N | - | Purchase pack. Record source precision and unit. |

#### 10.2.38 lots

Received quantities with cost and expiry date. Module: M10 Ingredients and outlet stock. Kind: master.

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "master": UUID id, tenant_id, created_at, created_by, outlet scope as applicable; updated_at, updated_by, row_version. |
| ingredient_id | UUID | FK→ingredients; IDX | N | - | Reference to ingredients in this merchant. |
| location_id | UUID | FK→locations; IDX | N | - | Reference to locations in this merchant. |
| lot_code | TEXT | IDX | N | - | Lot code. |
| expiry | DATE | - | Y | - | Expiry. |
| received_at | TIMESTAMPTZ | IDX | N | - | Received at. UTC instant. |
| state_code | TEXT | IDX | N | - | State code. |
| unit_cost | NUMERIC(18,6) | - | N | - | Unit cost. Historical cost basis. |
| eligible_from | TIMESTAMPTZ | - | N | - | Eligible from. UTC instant. |

#### 10.2.39 movements

Signed stock changes. The balance is their sum. Module: M10 Ingredients and outlet stock. Kind: ledger.

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "ledger": UUID id, tenant_id, created_at, created_by, outlet scope as applicable; immutable event. |
| lot_id | UUID | FK→lots; IDX | N | - | Reference to lots in this merchant. |
| signed_qty | NUMERIC(18,6) | - | N | - | Signed qty. Record source precision and unit. |
| source_ref | TEXT | IDX | N | - | Source ref. |
| event_type | TEXT | - | N | - | Event type. |
| occurred_at | TIMESTAMPTZ | IDX | N | - | Occurred at. UTC instant. |
| reversal_id | UUID | FK→movements; IDX | Y | - | Reference to movements in this merchant. |

#### 10.2.40 locations

Storage places of a branch. Module: M10 Ingredients and outlet stock. Kind: master.

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "master": UUID id, tenant_id, created_at, created_by, outlet scope as applicable; updated_at, updated_by, row_version. |
| outlet_id | UUID | FK→outlets; IDX | N | - | Reference to outlets in this merchant. |
| location_code | TEXT | IDX | N | - | Location code. |
| location_type | TEXT | - | N | - | Location type. |

#### 10.2.41 suppliers

Companies that supply ingredients. Module: M11 Purchasing and branch transfers. Kind: master.

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "master": UUID id, tenant_id, created_at, created_by, outlet scope as applicable; updated_at, updated_by, row_version. |
| supplier_code | TEXT | IDX | N | - | Supplier code. |
| name | TEXT | - | N | - | Name. |
| currency | TEXT | - | N | - | Currency. |
| approved | BOOLEAN | - | N | - | Approved. |

#### 10.2.42 purchase_orders

Approved orders to a supplier. Module: M11 Purchasing and branch transfers. Kind: doc. Status transitions: Appendix H.

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "doc": UUID id, tenant_id, created_at, created_by, outlet scope as applicable; updated_at, updated_by, row_version, doc_no and status. |
| supplier_id | UUID | FK→suppliers; IDX | N | - | Reference to suppliers in this merchant. |
| outlet_id | UUID | FK→outlets; IDX | N | - | Reference to outlets in this merchant. |
| expected_at | TIMESTAMPTZ | IDX | N | - | Expected at. UTC instant. |
| ordered_lines | JSONB | - | N | - | Ordered lines. |
| currency | TEXT | - | N | - | Currency. |

#### 10.2.43 goods_receipts

Accepted deliveries that create lots. Module: M11 Purchasing and branch transfers. Kind: doc. Status transitions: Appendix H.

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "doc": UUID id, tenant_id, created_at, created_by, outlet scope as applicable; updated_at, updated_by, row_version, doc_no and status. |
| purchase_id | UUID | FK→purchase_orders; IDX | N | - | Reference to purchase orders in this merchant. |
| supplier_ref | TEXT | IDX | N | - | Supplier ref. |
| accepted_lines | JSONB | - | N | - | Accepted lines. |
| total | NUMERIC(18,4) | - | N | - | Total. In document currency. |

#### 10.2.44 transfers

Stock sent from one branch to another. Module: M11 Purchasing and branch transfers. Kind: doc. Status transitions: Appendix H.

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "doc": UUID id, tenant_id, created_at, created_by, outlet scope as applicable; updated_at, updated_by, row_version, doc_no and status. |
| from_id | UUID | FK→locations; IDX | N | - | Reference to locations in this merchant. |
| to_id | UUID | FK→locations; IDX | N | - | Reference to locations in this merchant. |
| dispatched_by | UUID | FK→users; IDX | N | - | Reference to users in this merchant. |
| received_by | UUID | FK→users; IDX | Y | - | Reference to users in this merchant. |
| lines | JSONB | - | N | - | Lines. |
| received_lines | JSONB | - | Y | - | Received lines. |

#### 10.2.45 waste

Recorded loss with reason and approver. Module: M12 Waste and stock counts. Kind: master.

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "master": UUID id, tenant_id, created_at, created_by, outlet scope as applicable; updated_at, updated_by, row_version. |
| lot_id | UUID | FK→lots; IDX | N | - | Reference to lots in this merchant. |
| ticket_item_id | UUID | FK→ticket_items; IDX | Y | - | Reference to ticket items in this merchant. |
| quantity | NUMERIC(18,6) | - | N | - | Quantity. Record source precision and unit. |
| reason_code | TEXT | IDX | N | - | Reason code. |
| already_issued | BOOLEAN | - | N | - | Already issued. |

#### 10.2.46 counts

Stock counts with a frozen starting balance. Module: M12 Waste and stock counts. Kind: doc. Status transitions: Appendix H.

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "doc": UUID id, tenant_id, created_at, created_by, outlet scope as applicable; updated_at, updated_by, row_version, doc_no and status. |
| location_id | UUID | FK→locations; IDX | N | - | Reference to locations in this merchant. |
| cutoff_at | TIMESTAMPTZ | IDX | N | - | Cutoff at. UTC instant. |
| counted_by | UUID | FK→users; IDX | N | - | Reference to users in this merchant. |
| scope_code | TEXT | IDX | N | - | Scope code. |

#### 10.2.47 count_lines

Counted quantity for one ingredient and lot. Module: M12 Waste and stock counts. Kind: master.

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "master": UUID id, tenant_id, created_at, created_by, outlet scope as applicable; updated_at, updated_by, row_version. |
| count_id | UUID | FK→counts; IDX | N | - | Reference to counts in this merchant. |
| ingredient_id | UUID | FK→ingredients; IDX | N | - | Reference to ingredients in this merchant. |
| counted_qty | NUMERIC(18,6) | - | N | - | Counted qty. Record source precision and unit. |
| expected_qty | NUMERIC(18,6) | - | N | - | Expected qty. Record source precision and unit. |
| pass_no | INTEGER | IDX | N | - | Pass no. |
| observer_id | UUID | FK→users; IDX | N | - | Reference to users in this merchant. |

#### 10.2.48 adjustments

Approved corrections resulting from a count. Module: M12 Waste and stock counts. Kind: doc. Status transitions: Appendix H.

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "doc": UUID id, tenant_id, created_at, created_by, outlet scope as applicable; updated_at, updated_by, row_version, doc_no and status. |
| line_id | UUID | FK→count_lines; IDX | N | - | Reference to count lines in this merchant. |
| requested_by | UUID | FK→users; IDX | N | - | Reference to users in this merchant. |
| approved_by | UUID | FK→users; IDX | Y | - | Reference to users in this merchant. |
| delta | NUMERIC(18,6) | - | N | - | Delta. Record source precision and unit. |
| reason_code | TEXT | IDX | N | - | Reason code. |
| movement_ref | TEXT | IDX | Y | - | Movement ref. |

#### 10.2.49 customers

Guests who agreed to a customer record. Module: M13 Customers and loyalty. Kind: master.

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "master": UUID id, tenant_id, created_at, created_by, outlet scope as applicable; updated_at, updated_by, row_version. |
| customer_no | TEXT | IDX | N | - | Customer no. |
| name | TEXT | - | N | - | Name. |
| phone | TEXT | - | Y | - | Phone. |
| locale | TEXT | - | N | - | Locale. |
| merged_to | UUID | FK→customers; IDX | Y | - | Reference to customers in this merchant. |

#### 10.2.50 loyalty_rules

Versioned rules for earning and using points. Module: M13 Customers and loyalty. Kind: master.

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "master": UUID id, tenant_id, created_at, created_by, outlet scope as applicable; updated_at, updated_by, row_version. |
| points_per_unit | NUMERIC(18,8) | - | N | - | Points per unit. Store exact rate at event time. |
| minimum_spend | NUMERIC(18,4) | - | N | - | Minimum spend. In document currency. |
| version | INTEGER | - | N | - | Version. |
| effective_at | TIMESTAMPTZ | IDX | N | - | Effective at. UTC instant. |

#### 10.2.51 point_events

Signed changes of loyalty points. Module: M13 Customers and loyalty. Kind: ledger.

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "ledger": UUID id, tenant_id, created_at, created_by, outlet scope as applicable; immutable event. |
| customer_id | UUID | FK→customers; IDX | N | - | Reference to customers in this merchant. |
| check_id | UUID | FK→checks; IDX | N | - | Reference to checks in this merchant. |
| points | INTEGER | - | N | - | Points. |
| event_type | TEXT | - | N | - | Event type. |
| event_key | TEXT | - | N | - | Event key. |
| rule_id | UUID | FK→loyalty_rules; IDX | N | - | Reference to loyalty rules in this merchant. |

#### 10.2.52 consents

Contact permissions by purpose. Module: M13 Customers and loyalty. Kind: master.

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "master": UUID id, tenant_id, created_at, created_by, outlet scope as applicable; updated_at, updated_by, row_version. |
| customer_id | UUID | FK→customers; IDX | N | - | Reference to customers in this merchant. |
| purpose | TEXT | - | N | - | Purpose. |
| channel | TEXT | - | N | - | Channel. |
| allowed | BOOLEAN | - | N | - | Allowed. |
| changed_at | TIMESTAMPTZ | IDX | N | - | Changed at. UTC instant. |
| recorded_by | UUID | FK→users; IDX | N | - | Reference to users in this merchant. |

#### 10.2.53 channel_orders

Orders received from a delivery partner. Module: M14 Pickup and delivery. Kind: master.

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "master": UUID id, tenant_id, created_at, created_by, outlet scope as applicable; updated_at, updated_by, row_version. |
| order_id | UUID | FK→orders; IDX | N | - | Reference to orders in this merchant. |
| partner_code | TEXT | IDX | N | - | Partner code. |
| external_ref | TEXT | IDX | N | - | External ref. |
| promised_at | TIMESTAMPTZ | IDX | N | - | Promised at. UTC instant. |

#### 10.2.54 pickup_queue

Public pickup codes and collection state. Module: M14 Pickup and delivery. Kind: master.

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "master": UUID id, tenant_id, created_at, created_by, outlet scope as applicable; updated_at, updated_by, row_version. |
| order_id | UUID | FK→orders; IDX | N | - | Reference to orders in this merchant. |
| public_code | TEXT | IDX | N | - | Public code. |
| ready_at | TIMESTAMPTZ | IDX | Y | - | Ready at. UTC instant. |
| collected_at | TIMESTAMPTZ | IDX | Y | - | Collected at. UTC instant. |

#### 10.2.55 dispatches

Handover of an order to a courier. Module: M14 Pickup and delivery. Kind: doc. Status transitions: Appendix H.

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "doc": UUID id, tenant_id, created_at, created_by, outlet scope as applicable; updated_at, updated_by, row_version, doc_no and status. |
| order_id | UUID | FK→orders; IDX | N | - | Reference to orders in this merchant. |
| courier_ref | TEXT | IDX | N | - | Courier ref. |
| delivery_address | TEXT | - | N | - | Delivery address. |
| promised_at | TIMESTAMPTZ | IDX | N | - | Promised at. UTC instant. |
| proof_ref | TEXT | IDX | Y | - | Proof ref. |

#### 10.2.56 partner_settlements

Expected and received partner payments. Module: M14 Pickup and delivery. Kind: master.

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "master": UUID id, tenant_id, created_at, created_by, outlet scope as applicable; updated_at, updated_by, row_version. |
| channel_order_id | UUID | FK→channel_orders; IDX | N | - | Reference to channel orders in this merchant. |
| gross | NUMERIC(18,4) | - | N | - | Gross. In document currency. |
| fee | NUMERIC(18,4) | - | N | - | Fee. In document currency. |
| net | NUMERIC(18,4) | - | N | - | Net. In document currency. |
| currency | TEXT | - | N | - | Currency. |
| received | NUMERIC(18,4) | - | Y | - | Received. In document currency. |

#### 10.2.57 shifts

Cash drawer sessions by terminal and currency. Module: M15 Shift close and accounting. Kind: doc. Status transitions: Appendix H.

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "doc": UUID id, tenant_id, created_at, created_by, outlet scope as applicable; updated_at, updated_by, row_version, doc_no and status. |
| terminal_id | UUID | FK→terminals; IDX | N | - | Reference to terminals in this merchant. |
| cashier_id | UUID | FK→users; IDX | N | - | Reference to users in this merchant. |
| opened_at | TIMESTAMPTZ | IDX | N | - | Opened at. UTC instant. |
| currency | TEXT | - | N | - | Currency. |
| float_amount | NUMERIC(18,4) | - | N | - | Float amount. In document currency. |
| business_date | DATE | - | N | - | Business date. |

#### 10.2.58 cash_entries

Signed cash movements in a shift. Module: M15 Shift close and accounting. Kind: ledger.

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "ledger": UUID id, tenant_id, created_at, created_by, outlet scope as applicable; immutable event. |
| shift_id | UUID | FK→shifts; IDX | N | - | Reference to shifts in this merchant. |
| tender_id | UUID | FK→tenders; IDX | Y | - | Reference to tenders in this merchant. |
| signed_amount | NUMERIC(18,4) | - | N | - | Signed amount. In document currency. |
| reason_code | TEXT | IDX | N | - | Reason code. |
| event_ref | TEXT | IDX | N | - | Event ref. |

#### 10.2.59 closings

Counted cash, expected cash and difference. Module: M15 Shift close and accounting. Kind: master.

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "master": UUID id, tenant_id, created_at, created_by, outlet scope as applicable; updated_at, updated_by, row_version. |
| shift_id | UUID | FK→shifts; IDX | N | - | Reference to shifts in this merchant. |
| expected | NUMERIC(18,4) | - | N | - | Expected. In document currency. |
| counted | NUMERIC(18,4) | - | N | - | Counted. In document currency. |
| difference | NUMERIC(18,4) | - | N | - | Difference. In document currency. |
| reviewed_by | UUID | FK→users; IDX | Y | - | Reference to users in this merchant. |

#### 10.2.60 journals

Accounting export entries. Module: M15 Shift close and accounting. Kind: ledger.

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "ledger": UUID id, tenant_id, created_at, created_by, outlet scope as applicable; immutable event. |
| event_ref | TEXT | IDX | N | - | Event ref. |
| account_code | TEXT | IDX | N | - | Account code. |
| debit | NUMERIC(18,4) | - | N | - | Debit. In document currency. |
| credit | NUMERIC(18,4) | - | N | - | Credit. In document currency. |
| currency | TEXT | - | N | - | Currency. |
| posting_date | DATE | - | N | - | Posting date. |

#### 10.2.61 report_runs

Saved report requests with filters and cutoff. Module: M16 Reporting and audit. Kind: master.

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "master": UUID id, tenant_id, created_at, created_by, outlet scope as applicable; updated_at, updated_by, row_version. |
| requested_by | UUID | FK→users; IDX | N | - | Reference to users in this merchant. |
| report_code | TEXT | IDX | N | - | Report code. |
| filters | JSONB | - | N | - | Filters. |
| cutoff_at | TIMESTAMPTZ | IDX | N | - | Cutoff at. UTC instant. |

#### 10.2.62 audit_events

Append-only record of sensitive actions inside one company. Module: M16 Reporting and audit. Kind: ledger.

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "ledger": UUID id, tenant_id, created_at, created_by, outlet scope as applicable; immutable event. |
| actor_ref | TEXT | IDX | N | - | Actor ref. |
| action_code | TEXT | IDX | N | - | Action code. |
| source_ref | TEXT | IDX | N | - | Source ref. |
| occurred_at | TIMESTAMPTZ | IDX | N | - | Occurred at. UTC instant. |
| before_after | JSONB | - | N | - | Before after. |

#### 10.2.63 imports

Uploaded data files with checking and commit status. Module: M16 Reporting and audit. Kind: doc. Status transitions: Appendix H.

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "doc": UUID id, tenant_id, created_at, created_by, outlet scope as applicable; updated_at, updated_by, row_version, doc_no and status. |
| source_digest | TEXT | - | N | - | Source digest. |
| batch_type | TEXT | - | N | - | Batch type. |
| row_count | INTEGER | - | N | - | Row count. |
| errors | INTEGER | - | N | - | Errors. |

#### 10.2.64 device_jobs

Print, display and drawer jobs for paired devices. Module: M16 Reporting and audit. Kind: master.

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "master": UUID id, tenant_id, created_at, created_by, outlet scope as applicable; updated_at, updated_by, row_version. |
| terminal_id | UUID | FK→terminals; IDX | Y | - | Reference to terminals in this merchant. |
| station_id | UUID | FK→stations; IDX | Y | - | Reference to stations in this merchant. |
| source_ref | TEXT | IDX | N | - | Source ref. |
| job_type | TEXT | - | N | - | Job type. |
| operation_key | TEXT | - | N | - | Operation key. |
| outcome | TEXT | - | N | - | Outcome. |
| attempt_count | INTEGER | - | N | - | Attempt count. |
| acknowledged_at | TIMESTAMPTZ | IDX | Y | - | Acknowledged at. UTC instant. |

#### 10.2.65 tenants

One row per client company (workspace). Holds identity, lifecycle status and locale defaults. No other table may default to another company's profile. Module: M17 Tenant onboarding and lifecycle. Kind: global. Status transitions: Appendix H.

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "global": UUID id unless a natural key is listed, created_at, created_by, updated_at, updated_by, row_version. A listed tenant_id is a reference, not a row-policy key. Readable only through the control-plane database role or an approved view. |
| code | VARCHAR(32) | UQ | N | — | Immutable short code, for example BKKCOFFEE. |
| legal_name | VARCHAR(200) | — | N | — | Registered company name entered during onboarding. |
| display_name_km | VARCHAR(200) | — | Y | — | Khmer display name. |
| tax_id | VARCHAR(64) | — | Y | NULL | Client tax number. Never pre-filled with a vendor value. |
| status | VARCHAR(20) | IDX | N | provisioning | CHECK per Appendix H. |
| default_zone | VARCHAR(64) | — | N | Asia/Phnom_Penh | IANA zone for new outlets. |
| base_currency | CHAR(3) | FK→currencies | N | USD | Default reporting currency. |
| deployment_mode | VARCHAR(16) | — | N | shared | CHECK shared or dedicated. |
| status_effective_at | TIMESTAMPTZ | — | N | now() | Instant at which the current status took effect. |

#### 10.2.66 currencies

Reference list of supported currencies and their minor units. Module: M17 Tenant onboarding and lifecycle. Kind: global.

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | — | N | — | created_at, updated_at (natural key code). |
| code | CHAR(3) | PK | N | — | USD or KHR in the first release. |
| minor_units | SMALLINT | — | N | — | 2 for USD and 0 for KHR. |

#### 10.2.67 tenant_domains

Workspace addresses that resolve a request to one tenant before sign-in. Module: M17 Tenant onboarding and lifecycle. Kind: master.

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "master": UUID id, tenant_id, created_at, created_by, outlet scope as applicable; updated_at, updated_by, row_version. |
| tenant_id | UUID | FK→tenants; IDX | N | — | Owning tenant. |
| hostname | VARCHAR(253) | UQ (global) | N | — | Lower-case host, for example bkkcoffee.pos.example. |
| domain_type | VARCHAR(16) | — | N | subdomain | CHECK subdomain or custom. |
| verified_at | TIMESTAMPTZ | — | Y | NULL | A custom host serves traffic only after DNS verification. |
| is_primary | BOOLEAN | UQ partial | N | false | One primary host per tenant. |

#### 10.2.68 signup_requests

Request for a new workspace, before a tenant exists. The standard tenant_id stays null until provisioning. Module: M17 Tenant onboarding and lifecycle. Kind: doc. Status transitions: Appendix H.

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "doc": UUID id, tenant_id, created_at, created_by, outlet scope as applicable; updated_at, updated_by, row_version, doc_no and status. |
| tenant_id | UUID | FK→tenants; IDX | Y | NULL | Set when provisioning creates the tenant. |
| company_name | VARCHAR(200) | — | N | — | Requested company name. |
| requested_slug | VARCHAR(40) | IDX | N | — | Requested workspace address, 3 to 40 lower-case letters, digits or hyphens. |
| contact_email | VARCHAR(254) | IDX | N | — | Address to be confirmed. |
| plan_id | UUID | FK→plans | N | — | Plan chosen at sign-up. |
| confirm_token_hash | VARCHAR(64) | UQ | Y | NULL | SHA-256 hash of the single-use confirmation token. |
| terms_version | VARCHAR(16) | — | N | — | Accepted terms version. |
| terms_accepted_at | TIMESTAMPTZ | — | N | — | Acceptance instant. |

#### 10.2.69 provisioning_runs

Repeatable job that creates a workspace and its starting records. Module: M17 Tenant onboarding and lifecycle. Kind: doc. Status transitions: Appendix H.

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "doc": UUID id, tenant_id, created_at, created_by, outlet scope as applicable; updated_at, updated_by, row_version, doc_no and status. |
| tenant_id | UUID | FK→tenants; IDX | N | — | Tenant being created. |
| operation_key | VARCHAR(64) | UQ | N | — | Replays resume the same run. |
| current_step | VARCHAR(40) | — | N | tenant | tenant, roles, outlet, terminal, owner, subscription or finish. |
| template_code | VARCHAR(32) | — | N | blank | Starter menu template chosen by the client. |
| attempt_count | INTEGER | — | N | 0 | Number of attempts. |
| last_error_code | VARCHAR(40) | — | Y | NULL | Safe error code of the last failure. |

#### 10.2.70 onboarding_tasks

Go-live checklist shown to the tenant owner. Module: M17 Tenant onboarding and lifecycle. Kind: master.

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "master": UUID id, tenant_id, created_at, created_by, outlet scope as applicable; updated_at, updated_by, row_version. |
| tenant_id | UUID | FK→tenants; IDX | N | — | Owning tenant. |
| task_code | VARCHAR(40) | UQ with tenant | N | — | company_profile, first_menu, pair_terminal, test_order or first_close. |
| is_mandatory | BOOLEAN | — | N | true | Mandatory tasks block the go-live mark. |
| completed_at | TIMESTAMPTZ | — | Y | NULL | Completion instant. |
| completed_by | UUID | FK→users | Y | NULL | User who completed the task. |

#### 10.2.71 lifecycle_events

Append-only history of tenant status changes. Module: M17 Tenant onboarding and lifecycle. Kind: ledger.

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "ledger": UUID id, tenant_id, created_at, created_by, outlet scope as applicable; immutable event. |
| tenant_id | UUID | FK→tenants; IDX | N | — | Affected tenant. |
| from_status | VARCHAR(20) | — | Y | NULL | Previous status. |
| to_status | VARCHAR(20) | — | N | — | New status. |
| reason_code | VARCHAR(40) | — | N | — | payment, client_request, abuse, trial_end or support. |
| platform_user_id | UUID | FK→platform_users | Y | NULL | Platform actor. Null for a scheduled job. |
| effective_at | TIMESTAMPTZ | — | N | — | Instant at which the change applies. |

#### 10.2.72 plans

Versioned commercial plan offered to clients. Module: M18 Plans and entitlements. Kind: global.

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "global": UUID id unless a natural key is listed, created_at, created_by, updated_at, updated_by, row_version. A listed tenant_id is a reference, not a row-policy key. Readable only through the control-plane database role or an approved view. |
| code | VARCHAR(24) | UQ with version | N | — | STARTER, GROWTH or ENTERPRISE. |
| version | INTEGER | UQ with code | N | 1 | A published version never changes. |
| monthly_price | NUMERIC(12,2) | — | N | — | Monthly price before tax. |
| annual_price | NUMERIC(12,2) | — | N | — | Annual price before tax. |
| currency | CHAR(3) | FK→currencies | N | USD | Price currency. |
| included_outlets | INTEGER | — | N | 1 | Outlets covered by the base price. |
| extra_outlet_price | NUMERIC(12,2) | — | N | 0 | Monthly price of each additional outlet. |
| published_at | TIMESTAMPTZ | — | Y | NULL | Null while in draft. |
| retired_at | TIMESTAMPTZ | — | Y | NULL | A retired plan accepts no new subscribers. |

#### 10.2.73 plan_features

Limit or feature switch attached to a plan version. Module: M18 Plans and entitlements. Kind: global.

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "global": UUID id unless a natural key is listed, created_at, created_by, updated_at, updated_by, row_version. A listed tenant_id is a reference, not a row-policy key. Readable only through the control-plane database role or an approved view. |
| plan_id | UUID | FK→plans; IDX | N | — | Plan version. |
| feature_code | VARCHAR(48) | UQ with plan | N | — | For example max_outlets, max_terminals, module.CRM or offline_mode. |
| limit_value | INTEGER | — | Y | NULL | Numeric limit. Null means unlimited. |
| is_enabled | BOOLEAN | — | N | true | Switch for a feature without a number. |

#### 10.2.74 addons

Optional extra sold on top of a plan. Module: M18 Plans and entitlements. Kind: global.

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "global": UUID id unless a natural key is listed, created_at, created_by, updated_at, updated_by, row_version. A listed tenant_id is a reference, not a row-policy key. Readable only through the control-plane database role or an approved view. |
| code | VARCHAR(32) | UQ | N | — | For example EXTRA_TERMINAL. |
| monthly_price | NUMERIC(12,2) | — | N | — | Monthly price before tax. |
| currency | CHAR(3) | FK→currencies | N | USD | Price currency. |
| feature_code | VARCHAR(48) | — | N | — | Entitlement raised by the add-on. |
| quantity_step | INTEGER | — | N | 1 | Units added per purchase. |

#### 10.2.75 entitlement_overrides

Approved, time-limited exception to a plan limit for one tenant. Module: M18 Plans and entitlements. Kind: master.

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "master": UUID id, tenant_id, created_at, created_by, outlet scope as applicable; updated_at, updated_by, row_version. |
| tenant_id | UUID | FK→tenants; IDX | N | — | Tenant receiving the exception. |
| feature_code | VARCHAR(48) | IDX | N | — | Overridden entitlement. |
| limit_value | INTEGER | — | Y | NULL | Replacement limit. |
| expires_at | TIMESTAMPTZ | — | N | — | An exception always ends. |
| approved_by | UUID | FK→platform_users | Y | NULL | Second platform user. |
| reason | VARCHAR(300) | — | N | — | Business reason. |

#### 10.2.76 usage_counters

Current use of each limited resource, updated in the same transaction as the resource. Module: M18 Plans and entitlements. Kind: master.

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "master": UUID id, tenant_id, created_at, created_by, outlet scope as applicable; updated_at, updated_by, row_version. |
| tenant_id | UUID | FK→tenants; IDX | N | — | Measured tenant. |
| feature_code | VARCHAR(48) | UQ with tenant and period | N | — | Measured entitlement. |
| period_start | DATE | — | N | — | First day of the billing period. |
| used_value | INTEGER | CHECK ≥ 0 | N | 0 | Current use. |
| peak_value | INTEGER | — | N | 0 | Highest use in the period. |

#### 10.2.77 subscriptions

Commercial agreement between the platform and one tenant. Module: M19 Subscriptions and billing. Kind: doc. Status transitions: Appendix H.

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "doc": UUID id, tenant_id, created_at, created_by, outlet scope as applicable; updated_at, updated_by, row_version, doc_no and status. |
| tenant_id | UUID | FK→tenants; UQ partial | N | — | One live subscription per tenant. |
| plan_id | UUID | FK→plans | N | — | Subscribed plan version. |
| billing_cycle | VARCHAR(8) | — | N | monthly | CHECK monthly or annual. |
| outlet_quantity | INTEGER | CHECK ≥ 1 | N | 1 | Billed outlets. |
| trial_ends_at | TIMESTAMPTZ | — | Y | NULL | End of trial. |
| period_start | DATE | — | N | — | Start of the current period. |
| period_end | DATE | IDX | N | — | Exclusive end of the current period. |
| pending_plan_id | UUID | FK→plans | Y | NULL | Downgrade that applies at period end. |

#### 10.2.78 subscription_addons

Add-ons attached to a subscription. Module: M19 Subscriptions and billing. Kind: master.

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "master": UUID id, tenant_id, created_at, created_by, outlet scope as applicable; updated_at, updated_by, row_version. |
| subscription_id | UUID | FK→subscriptions; IDX | N | — | Parent subscription. |
| addon_id | UUID | FK→addons | N | — | Purchased add-on. |
| quantity | INTEGER | CHECK ≥ 1 | N | 1 | Purchased steps. |
| ends_on | DATE | — | Y | NULL | Removal date. |

#### 10.2.79 billing_profiles

Client details printed on platform invoices. Module: M19 Subscriptions and billing. Kind: master.

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "master": UUID id, tenant_id, created_at, created_by, outlet scope as applicable; updated_at, updated_by, row_version. |
| tenant_id | UUID | FK→tenants; UQ | N | — | Billed tenant. |
| billing_name | VARCHAR(200) | — | N | — | Name on the invoice. |
| billing_email | VARCHAR(254) | — | N | — | Invoice recipient. |
| tax_id | VARCHAR(64) | — | Y | NULL | Client tax number. |
| preferred_method | VARCHAR(16) | — | N | bank_transfer | bank_transfer, khqr or card. |
| provider_customer_ref | VARCHAR(120) | — | Y | NULL | Token issued by the hosted payment provider. No card data is stored. |

#### 10.2.80 platform_invoices

Invoice from the platform operator to a client. Separate from guest receipts. Module: M19 Subscriptions and billing. Kind: doc. Status transitions: Appendix H.

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "doc": UUID id, tenant_id, created_at, created_by, outlet scope as applicable; updated_at, updated_by, row_version, doc_no and status. |
| tenant_id | UUID | FK→tenants; IDX | N | — | Billed tenant. |
| subscription_id | UUID | FK→subscriptions; IDX | N | — | Source subscription. |
| period_start | DATE | UQ with subscription and type | N | — | First billed day. |
| period_end | DATE | — | N | — | Exclusive end of the billed period. |
| invoice_type | VARCHAR(12) | — | N | renewal | renewal, change or manual. |
| subtotal | NUMERIC(12,2) | — | N | 0 | Sum of lines before tax. |
| tax_rate | NUMERIC(6,4) | — | N | — | Rate in force at issue. |
| tax_amount | NUMERIC(12,2) | — | N | 0 | Calculated tax. |
| total | NUMERIC(12,2) | — | N | 0 | Subtotal plus tax. |
| amount_paid | NUMERIC(12,2) | — | N | 0 | Confirmed payments and applied credits. |
| due_on | DATE | IDX | Y | NULL | Set at issue. |

#### 10.2.81 platform_invoice_lines

Charge or credit line of a platform invoice. Module: M19 Subscriptions and billing. Kind: line.

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "line": UUID id, tenant_id, parent_id (FK→platform_invoices), line_no, created_at, created_by. |
| description | VARCHAR(200) | — | N | — | Printed line text. |
| quantity | NUMERIC(12,4) | — | N | 1 | Billed units. |
| unit_price | NUMERIC(12,2) | — | N | — | Price per unit. |
| line_total | NUMERIC(12,2) | — | N | — | Signed amount. Negative for an unused-time credit. |

#### 10.2.82 platform_payments

Money received from a client against platform invoices. Module: M19 Subscriptions and billing. Kind: doc. Status transitions: Appendix H.

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "doc": UUID id, tenant_id, created_at, created_by, outlet scope as applicable; updated_at, updated_by, row_version, doc_no and status. |
| tenant_id | UUID | FK→tenants; IDX | N | — | Paying tenant. |
| invoice_id | UUID | FK→platform_invoices; IDX | N | — | Settled invoice. |
| method | VARCHAR(16) | — | N | — | bank_transfer, khqr or card. |
| amount | NUMERIC(12,2) | CHECK > 0 | N | — | Received amount in invoice currency. |
| provider_event_key | VARCHAR(120) | UQ | Y | NULL | Unique provider event for replay protection. |
| evidence_ref | VARCHAR(300) | — | Y | NULL | Private object key of the transfer slip. |
| confirmed_by | UUID | FK→platform_users | Y | NULL | Billing officer. Null for a verified provider event. |

#### 10.2.83 credit_notes

Reduction of an issued platform invoice. Module: M19 Subscriptions and billing. Kind: doc. Status transitions: Appendix H.

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "doc": UUID id, tenant_id, created_at, created_by, outlet scope as applicable; updated_at, updated_by, row_version, doc_no and status. |
| tenant_id | UUID | FK→tenants; IDX | N | — | Credited tenant. |
| invoice_id | UUID | FK→platform_invoices; IDX | N | — | Source invoice. |
| reason_code | VARCHAR(32) | — | N | — | service_credit, billing_error or goodwill. |
| net_amount | NUMERIC(12,2) | — | N | — | Credit before tax. |
| tax_amount | NUMERIC(12,2) | — | N | — | Reversed tax. |
| approved_by | UUID | FK→platform_users | Y | NULL | Approver, different from the requester. |

#### 10.2.84 dunning_events

Append-only record of each reminder and status step for an unpaid invoice. Module: M19 Subscriptions and billing. Kind: ledger.

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "ledger": UUID id, tenant_id, created_at, created_by, outlet scope as applicable; immutable event. |
| tenant_id | UUID | FK→tenants; IDX | N | — | Affected tenant. |
| invoice_id | UUID | FK→platform_invoices; IDX | N | — | Overdue invoice. |
| step_code | VARCHAR(20) | UQ with invoice | N | — | remind_1, remind_3, remind_7, restrict, suspend or close. |
| days_overdue | INTEGER | — | N | — | Whole days after the due date. |
| delivery_status | VARCHAR(16) | — | N | queued | Message delivery result. |

#### 10.2.85 auth_sessions

Signed-in session bound to one tenant and one realm. Module: M20 Workspace sign-in and security. Kind: master.

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "master": UUID id, tenant_id, created_at, created_by, outlet scope as applicable; updated_at, updated_by, row_version. |
| user_id | UUID | FK→users; IDX | N | — | Signed-in staff user. |
| refresh_hash | VARCHAR(64) | UQ | N | — | SHA-256 hash of the rotating refresh token. |
| family_id | UUID | IDX | N | — | Reuse of an old token revokes the family. |
| terminal_id | UUID | FK→terminals | Y | NULL | Register when the session is on a paired device. |
| mfa_verified_at | TIMESTAMPTZ | — | Y | NULL | Second-factor instant. |
| expires_at | TIMESTAMPTZ | IDX | N | — | Absolute expiry. |
| revoked_at | TIMESTAMPTZ | — | Y | NULL | Revocation instant. |

#### 10.2.86 mfa_factors

Second factor enrolled by a user. Module: M20 Workspace sign-in and security. Kind: master.

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "master": UUID id, tenant_id, created_at, created_by, outlet scope as applicable; updated_at, updated_by, row_version. |
| user_id | UUID | FK→users; IDX | N | — | Owner of the factor. |
| factor_type | VARCHAR(16) | — | N | totp | totp or recovery_code. |
| secret_ciphertext | TEXT | — | N | — | Encrypted with a key held outside the database. |
| verified_at | TIMESTAMPTZ | — | Y | NULL | Null until the first valid code. |

#### 10.2.87 password_resets

Single-use reset token for one user in one workspace. Module: M20 Workspace sign-in and security. Kind: master.

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "master": UUID id, tenant_id, created_at, created_by, outlet scope as applicable; updated_at, updated_by, row_version. |
| user_id | UUID | FK→users; IDX | N | — | Target user. |
| token_hash | VARCHAR(64) | UQ | N | — | SHA-256 hash. |
| expires_at | TIMESTAMPTZ | — | N | — | Thirty minutes after issue. |
| used_at | TIMESTAMPTZ | — | Y | NULL | Second use is refused. |

#### 10.2.88 staff_invitations

Invitation for a person to join one workspace. Module: M20 Workspace sign-in and security. Kind: master.

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "master": UUID id, tenant_id, created_at, created_by, outlet scope as applicable; updated_at, updated_by, row_version. |
| email | VARCHAR(254) | UQ partial with tenant | N | — | One open invitation per address and tenant. |
| role_code | VARCHAR(16) | — | N | — | Tenant role to grant. Platform roles are refused. |
| outlet_id | UUID | FK→outlets | Y | NULL | Outlet scope of the grant. |
| token_hash | VARCHAR(64) | UQ | N | — | SHA-256 hash. |
| expires_at | TIMESTAMPTZ | — | N | — | Seven days after issue. |
| accepted_user_id | UUID | FK→users | Y | NULL | User created or linked on acceptance. |

#### 10.2.89 identity_providers

Enterprise single sign-on connection of one tenant. Module: M20 Workspace sign-in and security. Kind: config.

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "config": UUID id, tenant_id, created_at, created_by, updated_at, updated_by, row_version. |
| protocol | VARCHAR(8) | — | N | oidc | OpenID Connect in the first release. |
| issuer_url | VARCHAR(300) | — | N | — | HTTPS issuer. |
| client_ref | VARCHAR(200) | — | N | — | Client identifier. |
| secret_alias | VARCHAR(120) | — | N | — | Reference to the secret store. |
| allowed_domain | VARCHAR(253) | — | N | — | Verified e-mail domain. |
| is_enabled | BOOLEAN | — | N | false | Enabled only after a successful test. |

#### 10.2.90 access_policies

Tenant security settings that may tighten, never weaken, the platform minimum. Module: M20 Workspace sign-in and security. Kind: config.

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "config": UUID id, tenant_id, created_at, created_by, updated_at, updated_by, row_version. |
| password_min_length | SMALLINT | CHECK ≥ 12 | N | 12 | Minimum length. |
| mfa_required_roles | JSONB | — | N | ["OWN","ADM","FIN"] | Roles that need a second factor. |
| idle_lock_minutes | SMALLINT | CHECK 1–30 | N | 10 | Register lock time. |
| session_hours | SMALLINT | CHECK 1–24 | N | 12 | Absolute session length. |

#### 10.2.91 sign_in_events

Append-only record of sign-in attempts within a resolved workspace. Module: M20 Workspace sign-in and security. Kind: ledger.

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "ledger": UUID id, tenant_id, created_at, created_by, outlet scope as applicable; immutable event. |
| user_id | UUID | FK→users; IDX | Y | NULL | Null when the login name is unknown in this workspace. |
| login_name_hash | VARCHAR(64) | IDX | N | — | Hash of the attempted name. |
| outcome | VARCHAR(24) | — | N | — | success, bad_credentials, locked, mfa_failed or tenant_suspended. |
| ip_address | INET | — | N | — | Client address. |

#### 10.2.92 platform_users

Member of the platform operator's own team. Never a row in users. Module: M21 Platform administration and support. Kind: global.

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "global": UUID id unless a natural key is listed, created_at, created_by, updated_at, updated_by, row_version. A listed tenant_id is a reference, not a row-policy key. Readable only through the control-plane database role or an approved view. |
| email | VARCHAR(254) | UQ | N | — | Sign-in name in the platform realm. |
| full_name | VARCHAR(160) | — | N | — | Name shown in audit records. |
| role_code | VARCHAR(8) | — | N | — | PADM, PSUP, PFIN or POPS. |
| mfa_enrolled_at | TIMESTAMPTZ | — | Y | NULL | Access is refused until enrolment. |
| is_active | BOOLEAN | — | N | true | Inactive users have no sessions. |

#### 10.2.93 support_grants

Client-approved, time-limited permission for a support agent to view one workspace. Module: M21 Platform administration and support. Kind: doc. Status transitions: Appendix H.

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "doc": UUID id, tenant_id, created_at, created_by, outlet scope as applicable; updated_at, updated_by, row_version, doc_no and status. |
| tenant_id | UUID | FK→tenants; IDX | N | — | Workspace to be viewed. |
| ticket_id | UUID | FK→support_tickets | N | — | Reason for access. |
| platform_user_id | UUID | FK→platform_users; IDX | N | — | Named agent. Grants are not shared. |
| approved_by_user_id | UUID | FK→users | Y | NULL | Tenant owner or administrator who approved. |
| access_level | VARCHAR(12) | — | N | read_only | CHECK read_only. Write access is out of scope. |
| starts_at | TIMESTAMPTZ | — | Y | NULL | First use. |
| expires_at | TIMESTAMPTZ | IDX | Y | NULL | At most four hours after approval. |

#### 10.2.94 support_tickets

Client request for help. Module: M21 Platform administration and support. Kind: doc. Status transitions: Appendix H.

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "doc": UUID id, tenant_id, created_at, created_by, outlet scope as applicable; updated_at, updated_by, row_version, doc_no and status. |
| tenant_id | UUID | FK→tenants; IDX | N | — | Requesting tenant. |
| requester_id | UUID | FK→users | N | — | Requesting user. |
| assigned_to | UUID | FK→platform_users | Y | NULL | Responsible agent. |
| severity | VARCHAR(8) | IDX | N | normal | critical, high, normal or low. |
| subject | VARCHAR(200) | — | N | — | Short summary. |
| first_response_due_at | TIMESTAMPTZ | IDX | N | — | Calculated from severity and plan. |
| resolved_at | TIMESTAMPTZ | — | Y | NULL | Resolution instant. |

#### 10.2.95 announcements

Notice shown in client workspaces. Module: M21 Platform administration and support. Kind: global.

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "global": UUID id unless a natural key is listed, created_at, created_by, updated_at, updated_by, row_version. A listed tenant_id is a reference, not a row-policy key. Readable only through the control-plane database role or an approved view. |
| title_en | VARCHAR(160) | — | N | — | English title. |
| title_km | VARCHAR(160) | — | N | — | Khmer title. |
| audience | JSONB | — | N | {"all":true} | Plans or tenants that see the notice. |
| starts_at | TIMESTAMPTZ | — | N | — | First display. |
| ends_at | TIMESTAMPTZ | — | N | — | Last display. |

#### 10.2.96 feature_flags

Gradual release switch. Module: M21 Platform administration and support. Kind: global.

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "global": UUID id unless a natural key is listed, created_at, created_by, updated_at, updated_by, row_version. A listed tenant_id is a reference, not a row-policy key. Readable only through the control-plane database role or an approved view. |
| code | VARCHAR(48) | UQ | N | — | Flag name used by the application. |
| rollout_percent | SMALLINT | CHECK 0–100 | N | 0 | Share of tenants, chosen by a stable hash. |
| tenant_allowlist | JSONB | — | N | [] | Pilot tenants. |
| removal_due_on | DATE | — | N | — | Date by which the flag must be deleted. |

#### 10.2.97 incidents

Platform incident shown on the public status page. The standard tenant_id is null. Module: M21 Platform administration and support. Kind: doc. Status transitions: Appendix H.

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "doc": UUID id, tenant_id, created_at, created_by, outlet scope as applicable; updated_at, updated_by, row_version, doc_no and status. |
| severity | VARCHAR(8) | — | N | — | critical, major or minor. |
| component | VARCHAR(40) | IDX | N | — | ordering, payments, kitchen, reporting or sign_in. |
| public_message_en | TEXT | — | N | — | Published English text. |
| public_message_km | TEXT | — | N | — | Published Khmer text. |
| started_at | TIMESTAMPTZ | — | N | — | Start of impact. |
| resolved_at | TIMESTAMPTZ | — | Y | NULL | End of impact. |

#### 10.2.98 tenant_health

Hourly health snapshot per tenant without guest or sales detail. Module: M21 Platform administration and support. Kind: global.

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "global": UUID id unless a natural key is listed, created_at, created_by, updated_at, updated_by, row_version. A listed tenant_id is a reference, not a row-policy key. Readable only through the control-plane database role or an approved view. |
| tenant_id | UUID | FK→tenants; IDX | N | — | Measured tenant. |
| measured_at | TIMESTAMPTZ | UQ with tenant | N | — | Snapshot hour. |
| active_terminals | INTEGER | — | N | 0 | Terminals seen in the last hour. |
| error_rate | NUMERIC(6,4) | — | N | 0 | Failed requests divided by all requests. |
| unsynced_batches | INTEGER | — | N | 0 | Offline batches not yet applied. |
| last_order_at | TIMESTAMPTZ | — | Y | NULL | Last accepted order. |

#### 10.2.99 platform_audit_events

Append-only audit trail of control-plane actions. Module: M21 Platform administration and support. Kind: global.

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "global": UUID id unless a natural key is listed, created_at, created_by, updated_at, updated_by, row_version. A listed tenant_id is a reference, not a row-policy key. Readable only through the control-plane database role or an approved view. |
| platform_user_id | UUID | FK→platform_users; IDX | Y | NULL | Actor. Null for a job. |
| tenant_id | UUID | FK→tenants; IDX | Y | NULL | Affected tenant when applicable. |
| action_code | VARCHAR(64) | IDX | N | — | For example TENANT_SUSPENDED. |
| detail | JSONB | — | N | {} | Changed values with secrets removed. |
| previous_hash | VARCHAR(64) | — | N | — | Hash chain for tamper evidence. |

#### 10.2.100 offline_policies

Limits for trading while an outlet cannot reach the platform. Module: M22 Offline continuity. Kind: config.

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "config": UUID id, tenant_id, created_at, created_by, updated_at, updated_by, row_version. |
| outlet_id | UUID | FK→outlets; UQ | N | — | Governed outlet. |
| is_enabled | BOOLEAN | — | N | false | Off until the owner accepts the risk note. |
| max_offline_hours | SMALLINT | CHECK 1–24 | N | 8 | Maximum continuous offline time. |
| max_offline_cash | NUMERIC(12,2) | — | N | 500.00 | Cash ceiling per terminal in base currency. |
| receipt_block_size | INTEGER | CHECK 50–1000 | N | 200 | Receipt numbers reserved per lease. |

#### 10.2.101 offline_leases

Signed permission for one terminal to trade offline. Module: M22 Offline continuity. Kind: master.

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "master": UUID id, tenant_id, created_at, created_by, outlet scope as applicable; updated_at, updated_by, row_version. |
| terminal_id | UUID | FK→terminals; IDX | N | — | Leased terminal. |
| shift_id | UUID | FK→shifts | N | — | Open shift that receives the cash. |
| receipt_from | INTEGER | — | N | — | First reserved number. |
| receipt_to | INTEGER | — | N | — | Last reserved number. |
| snapshot_version | VARCHAR(64) | — | N | — | Menu, price, tax and offer snapshot. |
| expires_at | TIMESTAMPTZ | IDX | N | — | Policy limit after the last renewal. |
| revoked_at | TIMESTAMPTZ | — | Y | NULL | Early end. |

#### 10.2.102 offline_batches

Ordered set of offline events uploaded by one terminal. Module: M22 Offline continuity. Kind: doc. Status transitions: Appendix H.

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "doc": UUID id, tenant_id, created_at, created_by, outlet scope as applicable; updated_at, updated_by, row_version, doc_no and status. |
| lease_id | UUID | FK→offline_leases; IDX | N | — | Lease under which the events were made. |
| terminal_id | UUID | FK→terminals; IDX | N | — | Source terminal. |
| first_sequence | BIGINT | UQ with lease | N | — | First device sequence. |
| last_sequence | BIGINT | — | N | — | Last device sequence. |
| event_count | INTEGER | — | N | — | Declared number of events. |
| cash_total | NUMERIC(12,2) | — | N | — | Declared cash total. |
| payload_hash | VARCHAR(64) | — | N | — | SHA-256 of the uploaded payload. |

#### 10.2.103 offline_events

One sale or stock event recorded offline. Module: M22 Offline continuity. Kind: ledger.

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "ledger": UUID id, tenant_id, created_at, created_by, outlet scope as applicable; immutable event. |
| batch_id | UUID | FK→offline_batches; IDX | N | — | Upload batch. |
| device_sequence | BIGINT | UQ with terminal | N | — | Monotonic sequence of the device. |
| terminal_id | UUID | FK→terminals; IDX | N | — | Source terminal. |
| event_type | VARCHAR(24) | — | N | — | order, cash_tender, receipt or preparation. |
| occurred_at | TIMESTAMPTZ | — | N | — | Device time corrected by the last known server offset. |
| receipt_id | UUID | FK→receipts | Y | NULL | Receipt created on the server. |

#### 10.2.104 sync_conflicts

Difference that needs a human decision after synchronization. Module: M22 Offline continuity. Kind: doc. Status transitions: Appendix H.

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "doc": UUID id, tenant_id, created_at, created_by, outlet scope as applicable; updated_at, updated_by, row_version, doc_no and status. |
| batch_id | UUID | FK→offline_batches; IDX | N | — | Source batch. |
| event_id | UUID | FK→offline_events | N | — | Source event. |
| conflict_type | VARCHAR(24) | — | N | — | negative_stock, closed_table, price_changed or cash_over_limit. |
| resolution_code | VARCHAR(24) | — | Y | NULL | accept_sale, stock_recount or linked_adjustment. |
| resolved_by | UUID | FK→users | Y | NULL | Deciding supervisor. |

#### 10.2.105 data_exports

Complete, portable copy of one tenant's data. Module: M23 Tenant data governance. Kind: doc. Status transitions: Appendix H.

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "doc": UUID id, tenant_id, created_at, created_by, outlet scope as applicable; updated_at, updated_by, row_version, doc_no and status. |
| tenant_id | UUID | FK→tenants; IDX | N | — | Exported tenant. |
| requested_by | UUID | FK→users | N | — | Tenant owner. |
| format | VARCHAR(8) | — | N | csv_zip | CSV files, a manifest and stored documents. |
| object_key | VARCHAR(300) | — | Y | NULL | Private file location under the tenant prefix. |
| sha256 | VARCHAR(64) | — | Y | NULL | File checksum. |
| expires_at | TIMESTAMPTZ | — | Y | NULL | Seven days after completion. |

#### 10.2.106 erasure_requests

Request to delete a closed tenant's data or one guest's personal data. Module: M23 Tenant data governance. Kind: doc. Status transitions: Appendix H.

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "doc": UUID id, tenant_id, created_at, created_by, outlet scope as applicable; updated_at, updated_by, row_version, doc_no and status. |
| tenant_id | UUID | FK→tenants; IDX | N | — | Affected tenant. |
| scope | VARCHAR(12) | — | N | — | tenant or customer. |
| customer_id | UUID | FK→customers | Y | NULL | Required for customer scope. |
| execute_after | DATE | IDX | Y | NULL | End of the waiting period. |
| certificate_key | VARCHAR(300) | — | Y | NULL | Deletion certificate with row counts per table. |

#### 10.2.107 restore_requests

Recovery of one tenant to a point in time without changing other tenants. Module: M23 Tenant data governance. Kind: doc. Status transitions: Appendix H.

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "doc": UUID id, tenant_id, created_at, created_by, outlet scope as applicable; updated_at, updated_by, row_version, doc_no and status. |
| tenant_id | UUID | FK→tenants; IDX | N | — | Restored tenant. |
| target_time | TIMESTAMPTZ | — | N | — | Requested recovery point. |
| requested_by | UUID | FK→platform_users | N | — | Requesting operator. |
| approved_by | UUID | FK→platform_users | Y | NULL | Second operator. |
| row_count_check | JSONB | — | Y | NULL | Row counts of source and restored data. |
| other_tenant_changes | INTEGER | CHECK = 0 at release | Y | NULL | Changed rows of other tenants. Must be zero. |

#### 10.2.108 retention_policies

Retention period per record class. Module: M23 Tenant data governance. Kind: config.

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "config": UUID id, tenant_id, created_at, created_by, updated_at, updated_by, row_version. |
| record_class | VARCHAR(32) | UQ with tenant | N | — | financial, customer, sign_in, audit or offline_payload. |
| keep_months | INTEGER | — | N | — | Retention period. |
| legal_hold | BOOLEAN | — | N | false | Stops deletion while true. |

#### 10.2.109 api_keys

Credential for a client's own integration. Module: M24 Public API and webhooks. Kind: master.

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "master": UUID id, tenant_id, created_at, created_by, outlet scope as applicable; updated_at, updated_by, row_version. |
| name | VARCHAR(80) | — | N | — | Label. |
| key_prefix | VARCHAR(12) | UQ | N | — | Visible prefix for identification. |
| secret_hash | VARCHAR(128) | — | N | — | Hash. The secret is shown once. |
| scopes | JSONB | — | N | [] | Permission codes, limited to the creator's own. |
| expires_at | TIMESTAMPTZ | — | N | — | At most twelve months. |
| revoked_at | TIMESTAMPTZ | — | Y | NULL | Revocation instant. |

#### 10.2.110 webhook_endpoints

Client address that receives event notifications. Module: M24 Public API and webhooks. Kind: config.

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "config": UUID id, tenant_id, created_at, created_by, updated_at, updated_by, row_version. |
| api_key_id | UUID | FK→api_keys | Y | NULL | Related integration. |
| url | VARCHAR(500) | — | N | — | HTTPS address. Private network ranges are refused. |
| event_types | JSONB | — | N | [] | Subscribed events. |
| signing_secret_alias | VARCHAR(120) | — | N | — | Secret-store reference. |
| is_enabled | BOOLEAN | — | N | true | Disabled after repeated failure. |

#### 10.2.111 webhook_deliveries

One attempt series for one event and endpoint. Module: M24 Public API and webhooks. Kind: ledger.

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "ledger": UUID id, tenant_id, created_at, created_by, outlet scope as applicable; immutable event. |
| endpoint_id | UUID | FK→webhook_endpoints; IDX | N | — | Target. |
| event_id | UUID | UQ with endpoint | N | — | Stable event identity for the receiver. |
| attempt_count | SMALLINT | — | N | 0 | Attempts made. |
| last_status_code | INTEGER | — | Y | NULL | Last HTTP result. |
| next_attempt_at | TIMESTAMPTZ | IDX | Y | NULL | Next try. Null when finished. |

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

### 10.4 Transaction boundaries

On submit, lock the order version, validate selected options, freeze the route and recipe, create a unique ticket revision and enqueue its device job in one commit. A background worker may retry delivery using the same logical key.
At first preparation start, lock eligible lot balances in stable ingredient and lot order. Resolve substitutions first and additions second. Apply all component issues or keep the item pending as an exception. An authorized substitute or recount may resolve a shortage. The customer charge cannot silently change.
When a payment arrives, lock the check, verify remaining balance, append tender evidence and post any applicable cash movement. Final settlement triggers one receipt and eligible points. A captured amount from a stale checkout remains visible in the exception queue. A receipt print timeout does not reopen a check.

- **Plan limit:** lock the usage counter, compare it with the entitlement, create the resource and increase the counter in one transaction.
- **Subscription payment:** lock the invoice, add the payment, recalculate the balance and queue reactivation in one transaction.
- **Offline batch:** apply events in device order. Each event has its own savepoint, so one conflict does not remove earlier valid sales.
- **Provisioning:** each step commits with its result. A retry reads the last completed step.

# 11. Entity Relationship Diagram (ERD)

The ERDs are generated from the foreign keys of the data dictionary, so cardinalities always match Section 10.2: `||--o{` mandatory parent with zero or more children; `|o--o{` optional parent; `||--|{` header with one or more lines. Standard ownership references (tenant, branch, created_by) are omitted from the drawings for legibility. The first diagram is a conceptual overview of core entities; the following diagrams cover each functional area.

### 11.1 Conceptual Overview

[[FIG:erd_core|Conceptual ERD of core entities]]
### 11.2 Outlet administration

[[FIG:erd_02|ERD — Outlet administration]]
### 11.3 Menu and modifiers

[[FIG:erd_03|ERD — Menu and modifiers]]
### 11.4 Prices, deals and charges

[[FIG:erd_04|ERD — Prices, deals and charges]]
Tables in this area without foreign-key relationships to other tables of the area (they relate only through standard ownership columns such as tenant_id or created_by): `offers`.

### 11.5 Tables and guest service

[[FIG:erd_05|ERD — Tables and guest service]]
### 11.6 Order entry and fulfillment

[[FIG:erd_06|ERD — Order entry and fulfillment]]
### 11.7 Kitchen and barista display

[[FIG:erd_07|ERD — Kitchen and barista display]]
### 11.8 Checks, splitting and receipts

[[FIG:erd_08|ERD — Checks, splitting and receipts]]
### 11.9 Payments and refunds

[[FIG:erd_09|ERD — Payments and refunds]]
### 11.10 Recipes and batch preparation

[[FIG:erd_10|ERD — Recipes and batch preparation]]
### 11.11 Ingredients and outlet stock

[[FIG:erd_11|ERD — Ingredients and outlet stock]]
### 11.12 Purchasing and branch transfers

[[FIG:erd_12|ERD — Purchasing and branch transfers]]
Tables in this area without foreign-key relationships to other tables of the area (they relate only through standard ownership columns such as tenant_id or created_by): `ingredients`.

### 11.13 Waste and stock counts

[[FIG:erd_13|ERD — Waste and stock counts]]
### 11.14 Customers and loyalty

[[FIG:erd_14|ERD — Customers and loyalty]]
### 11.15 Pickup and delivery

[[FIG:erd_15|ERD — Pickup and delivery]]
Tables in this area without foreign-key relationships to other tables of the area (they relate only through standard ownership columns such as tenant_id or created_by): `outlets`.

### 11.16 Shift close and accounting

[[FIG:erd_16|ERD — Shift close and accounting]]
Tables in this area without foreign-key relationships to other tables of the area (they relate only through standard ownership columns such as tenant_id or created_by): `journals`.

### 11.17 Reporting and audit

[[FIG:erd_17|ERD — Reporting and audit]]
Tables in this area without foreign-key relationships to other tables of the area (they relate only through standard ownership columns such as tenant_id or created_by): `audit_events`, `imports`.

### 11.18 Tenant onboarding and lifecycle

[[FIG:erd_18|ERD — Tenant onboarding and lifecycle]]
### 11.19 Plans and entitlements

[[FIG:erd_19|ERD — Plans and entitlements]]
### 11.20 Subscriptions and billing

[[FIG:erd_20|ERD — Subscriptions and billing]]
### 11.21 Workspace sign-in and security

[[FIG:erd_21|ERD — Workspace sign-in and security]]
Tables in this area without foreign-key relationships to other tables of the area (they relate only through standard ownership columns such as tenant_id or created_by): `identity_providers`, `access_policies`.

### 11.22 Platform administration and support

[[FIG:erd_22|ERD — Platform administration and support]]
Tables in this area without foreign-key relationships to other tables of the area (they relate only through standard ownership columns such as tenant_id or created_by): `announcements`, `feature_flags`, `incidents`.

### 11.23 Offline continuity

[[FIG:erd_23|ERD — Offline continuity]]
### 11.24 Tenant data governance

[[FIG:erd_24|ERD — Tenant data governance]]
Tables in this area without foreign-key relationships to other tables of the area (they relate only through standard ownership columns such as tenant_id or created_by): `retention_policies`.

### 11.25 Public API and webhooks

[[FIG:erd_25|ERD — Public API and webhooks]]
# 12. System Architecture

The service is a modular monolith with two planes. The tenant plane contains the POS. The control plane contains companies, plans, billing and support. They share code and deployment but use different addresses, tokens and database roles.


[[FIG:three_tier|Three-tier architecture with modular monolith backend]]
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

[[FIG:deploy|Docker deployment architecture]]
**Authentication flow.** The sequence below shows login, MFA and token use; see the identity and access requirements in Section 7 and Section 19.

[[FIG:auth|Authentication and token sequence]]
The transaction below shows how a sale can be settled before preparation while keeping production and stock evidence independent. All steps run inside one company context.

[[FIG:posting|From order to receipt]]
# 13. System Workflows

This section specifies 25 end-to-end business workflows. Each workflow lists actors, preconditions, trigger, main and alternative flows, exceptions, document statuses, approval gates, database changes, accounting impact, related functional requirements, audit requirements and acceptance criteria. Diagrams are provided for the critical workflows; document state machines are in Appendix H.

### 13.1 WF-01 Counter order to shift close

| Element | Specification |
|---|---|
| Actors | Cashier, barista, cook, expediter, finance |
| Preconditions | PP01 has an open USD till, published menu and available stock |
| Trigger | A guest orders two large iced lattes and a sandwich |
| Main flow | (1) Enter one extra shot and a no-ice note on the first drink (2) Apply the two-drink promotion (3) Collect USD 4 cash and verify USD 6 QR (4) Release separate bar and kitchen tickets (5) Post each recipe on actual preparation start (6) Check both stations and announce A017 (7) Record collection and reconcile the shift |
| Alternative flows | (A1) For dine-in, accept post-service payment under the approved channel policy |
| Exceptions | (E1) A late QR response enters reconciliation before staff request another payment |
| Document statuses | orders: open → submitted → fulfilled → closed; open → cancelled; submitted → cancelled; checks: open → partially_paid → settled; open → settled; open → split → closed; tenders: pending → verified → applied; pending → failed; pending → uncertain; uncertain → verified; tickets: queued → acknowledged → preparing → ready → handed_over; queued → cancelled |
| Approval gates | A late QR response enters reconciliation before staff request another payment |
| Database changes | orders, checks, tenders, tickets, usage_events, handoffs, closings |
| Operational and financial effect | One USD 10 check, USD 4 drawer impact, two station tickets and 45 g coffee usage |
| Related functional requirements | FR-025, FR-035, FR-038, FR-041, FR-044, FR-047, FR-054, FR-055, FR-063, FR-065, FR-079, FR-125, FR-136 |
| Audit requirements | Retain the source document, branch, user, decision time and operation key for each transition. |
| Acceptance criteria | One USD 10 check, USD 4 drawer impact, two station tickets and 45 g coffee usage. A late QR response enters reconciliation before staff request another payment. |

### 13.2 WF-02 Publish a menu revision

| Element | Specification |
|---|---|
| Actors | Menu manager, chef |
| Preconditions | Active ingredients, recipe versions and station routing exist |
| Trigger | The outlet launches a large latte |
| Main flow | (1) Define size and price (2) Select milk choices and extra shot (3) Link station and component deltas (4) Test channel availability (5) Publish a dated revision |
| Alternative flows | (A1) Schedule a future promotion separately |
| Exceptions | (E1) An orphan recipe or unavailable station blocks activation unless an approved fallback exists |
| Document statuses | Append a dated event and reconcile the source balance. |
| Approval gates | An orphan recipe or unavailable station blocks activation unless an approved fallback exists |
| Database changes | menu_items, variants, modifier_groups, options, recipes |
| Operational and financial effect | Historical receipts and sent orders retain their agreed versions |
| Related functional requirements | FR-009, FR-011, FR-013, FR-015, FR-018, FR-036, FR-043, FR-073, FR-151 |
| Audit requirements | Retain the source document, branch, user, decision time and operation key for each transition. |
| Acceptance criteria | Historical receipts and sent orders retain their agreed versions. An orphan recipe or unavailable station blocks activation unless an approved fallback exists. |

### 13.3 WF-03 Dine-in rounds and table transfer

| Element | Specification |
|---|---|
| Actors | Server, cashier |
| Preconditions | T04 is available and a server is assigned |
| Trigger | A party opens a table and orders in two rounds |
| Main flow | (1) Open T04 for three guests (2) Send the first round (3) Move the party to free T08 (4) Add one dessert (5) Submit only the dessert (6) Settle outstanding checks and release T08 |
| Alternative flows | (A1) Merge two compatible unpaid sessions after review |
| Exceptions | (E1) An occupied target or stale table version leaves the original session intact |
| Document statuses | table_sessions: open → settled → closed; open → merged; orders: open → submitted → fulfilled → closed; open → cancelled; submitted → cancelled; checks: open → partially_paid → settled; open → settled; open → split → closed |
| Approval gates | An occupied target or stale table version leaves the original session intact |
| Database changes | dining_tables, table_sessions, orders, order_lines, checks |
| Operational and financial effect | No duplicate station ticket or additional charge arises from a move |
| Related functional requirements | FR-025, FR-029, FR-031, FR-035, FR-037, FR-055, FR-063 |
| Audit requirements | Retain the source document, branch, user, decision time and operation key for each transition. |
| Acceptance criteria | No duplicate station ticket or additional charge arises from a move. An occupied target or stale table version leaves the original session intact. |

### 13.4 WF-04 Adjust a sent item

| Element | Specification |
|---|---|
| Actors | Server, station operator, supervisor |
| Preconditions | The bar has acknowledged a drink line |
| Trigger | Guest changes the milk selection |
| Main flow | (1) Read latest ticket state (2) Identify affected revision (3) Send linked amendment (4) Await bar acknowledgment (5) Reprice any approved difference (6) Update readiness |
| Alternative flows | (A1) Before preparation, replace the pending instruction without issuing ingredients |
| Exceptions | (E1) After preparation starts, require a disposition and any authorized replacement |
| Document statuses | Append a dated event and reconcile the source balance. |
| Approval gates | After preparation starts, require a disposition and any authorized replacement |
| Database changes | order_lines, line_options, ticket_items, remakes |
| Operational and financial effect | No original consumption is silently reversed; a new preparation has its own issue key |
| Related functional requirements | FR-037, FR-039, FR-049, FR-051 |
| Audit requirements | Retain the source document, branch, user, decision time and operation key for each transition. |
| Acceptance criteria | No original consumption is silently reversed; a new preparation has its own issue key. After preparation starts, require a disposition and any authorized replacement. |

### 13.5 WF-05 Coordinate drink and food pickup

| Element | Specification |
|---|---|
| Actors | Barista, cook, expediter |
| Preconditions | Two active station tickets share one order |
| Trigger | The bar finishes first |
| Main flow | (1) Mark both drinks ready (2) Show one station outstanding (3) Wait for sandwich completion (4) Verify all active quantities (5) Announce A017 (6) Confirm collection |
| Alternative flows | (A1) Permit an explicitly recorded partial handoff if authorized |
| Exceptions | (E1) Cancel a pending announcement if a missing item is reopened |
| Document statuses | tickets: queued → acknowledged → preparing → ready → handed_over; queued → cancelled |
| Approval gates | Cancel a pending announcement if a missing item is reopened |
| Database changes | tickets, ticket_items, pickup_queue, handoffs |
| Operational and financial effect | One order can have several production tickets but one final handoff |
| Related functional requirements | FR-038, FR-041, FR-044, FR-047, FR-049, FR-054, FR-115, FR-136 |
| Audit requirements | Retain the source document, branch, user, decision time and operation key for each transition. |
| Acceptance criteria | One order can have several production tickets but one final handoff. Cancel a pending announcement if a missing item is reopened. |

### 13.6 WF-06 Split a dine-in check

| Element | Specification |
|---|---|
| Actors | Server, cashier |
| Preconditions | Three guests share a USD 10 balance |
| Trigger | The party requests equal portions |
| Main flow | (1) Lock source allocations (2) Allocate USD 3.33, 3.33 and 3.34 (3) Settle each child separately (4) Reconcile child totals (5) Close the source and table |
| Alternative flows | (A1) Split by item or seat when requested |
| Exceptions | (E1) A paid child cannot be mutated and duplicate allocations are rejected |
| Document statuses | tenders: pending → verified → applied; pending → failed; pending → uncertain; uncertain → verified |
| Approval gates | A paid child cannot be mutated and duplicate allocations are rejected |
| Database changes | seat_allocations, check_lines, splits, tenders, receipts |
| Operational and financial effect | Three child receipts total USD 10 without duplicate sales or points |
| Related functional requirements | FR-033, FR-056, FR-057, FR-059, FR-061, FR-064, FR-065 |
| Audit requirements | Retain the source document, branch, user, decision time and operation key for each transition. |
| Acceptance criteria | Three child receipts total USD 10 without duplicate sales or points. A paid child cannot be mutated and duplicate allocations are rejected. |

### 13.7 WF-07 Recover a delayed QR payment

| Element | Specification |
|---|---|
| Actors | Cashier, finance officer |
| Preconditions | A USD 6 payment has an unresolved provider reference |
| Trigger | The checkout browser times out |
| Main flow | (1) Keep the intent pending (2) Query the original reference (3) Verify merchant, currency and amount (4) Deduplicate the provider event (5) Apply to an open authorized check or flag the capture (6) Retrieve the receipt |
| Alternative flows | (A1) Allow another tender only after the old attempt has a known disposition |
| Exceptions | (E1) A callback received after closure goes into an unapplied-funds case |
| Document statuses | tenders: pending → verified → applied; pending → failed; pending → uncertain; uncertain → verified; checks: open → partially_paid → settled; open → settled; open → split → closed |
| Approval gates | A callback received after closure goes into an unapplied-funds case |
| Database changes | payment_events, tenders, checks, receipts |
| Operational and financial effect | At most USD 6 is applied once to the source balance |
| Related functional requirements | FR-025, FR-055, FR-061, FR-063, FR-065, FR-067 |
| Audit requirements | Retain the source document, branch, user, decision time and operation key for each transition. |
| Acceptance criteria | At most USD 6 is applied once to the source balance. A callback received after closure goes into an unapplied-funds case. |

### 13.8 WF-08 Void or remake a drink

| Element | Specification |
|---|---|
| Actors | Supervisor, barista |
| Preconditions | The order has an active station item |
| Trigger | The barista reports a preparation error |
| Main flow | (1) Inspect whether work started (2) Record reason and supervisor decision (3) Link waste to the original preparation (4) Fire the replacement once (5) Reconcile guest balance and production cost |
| Alternative flows | (A1) An untouched cancelled line has zero ingredient issue |
| Exceptions | (E1) A discarded prepared drink cannot generate a second consumption for the same beans |
| Document statuses | Append a dated event and reconcile the source balance. |
| Approval gates | A discarded prepared drink cannot generate a second consumption for the same beans |
| Database changes | ticket_items, remakes, waste, usage_events |
| Operational and financial effect | Two prepared regular lattes use 36 g, while a free remake leaves one guest charge |
| Related functional requirements | FR-049, FR-051, FR-079, FR-097 |
| Audit requirements | Retain the source document, branch, user, decision time and operation key for each transition. |
| Acceptance criteria | Two prepared regular lattes use 36 g, while a free remake leaves one guest charge. A discarded prepared drink cannot generate a second consumption for the same beans. |

### 13.9 WF-09 Receive and transfer ingredients

| Element | Specification |
|---|---|
| Actors | Buyer, receiver, stock controller |
| Preconditions | An approved purchase specifies two 1 kg coffee bags |
| Trigger | The delivery note arrives |
| Main flow | (1) Match purchase and delivery reference (2) Record accepted units and lot dates (3) Normalize to grams (4) Post receipt and cost (5) Dispatch 1000 g to another outlet (6) Accept destination quantity |
| Alternative flows | (A1) Receive a partial quantity and retain the order balance |
| Exceptions | (E1) A 950 g receipt against 1000 g sent leaves 50 g under investigation |
| Document statuses | purchase_orders: draft → submitted → approved → received → closed; goods_receipts: draft → posted → reversed; transfers: draft → dispatched → received; dispatched → disputed; disputed → received |
| Approval gates | A 950 g receipt against 1000 g sent leaves 50 g under investigation |
| Database changes | purchase_orders, goods_receipts, lots, transfers |
| Operational and financial effect | USD 24 received for 2000 g, with network quantity preserved during transit |
| Related functional requirements | FR-083, FR-091, FR-093, FR-095 |
| Audit requirements | Retain the source document, branch, user, decision time and operation key for each transition. |
| Acceptance criteria | USD 24 received for 2000 g, with network quantity preserved during transit. A 950 g receipt against 1000 g sent leaves 50 g under investigation. |

### 13.10 WF-10 Prepare a batch of syrup

| Element | Specification |
|---|---|
| Actors | Chef, stock controller |
| Preconditions | An approved batch recipe and eligible source lots exist |
| Trigger | The team records actual batch yield |
| Main flow | (1) Lock input lots (2) Record actual input costs (3) Measure usable output (4) Create the prepared lot (5) Issue inputs and receive output together (6) Use the output lot in drink recipes |
| Alternative flows | (A1) Record a variance from planned yield with reason |
| Exceptions | (E1) Zero output cannot create a sellable batch or a division by zero |
| Document statuses | prep_batches: draft → posted → reversed |
| Approval gates | Zero output cannot create a sellable batch or a division by zero |
| Database changes | recipes, components, prep_batches, movements |
| Operational and financial effect | USD 4.50 divided by 900 ml yields USD 0.005 per ml |
| Related functional requirements | FR-073, FR-075, FR-077, FR-085 |
| Audit requirements | Retain the source document, branch, user, decision time and operation key for each transition. |
| Acceptance criteria | USD 4.50 divided by 900 ml yields USD 0.005 per ml. Zero output cannot create a sellable batch or a division by zero. |

### 13.11 WF-11 Count and reconcile the bar

| Element | Specification |
|---|---|
| Actors | Stock controller, supervisor |
| Preconditions | The bar has 1955 g of coffee according to stock history |
| Trigger | An end-of-day blind count starts |
| Main flow | (1) Freeze the location (2) Enter 1945 g (3) Compare with the cutoff balance (4) Request independent recount (5) Approve a minus 10 g correction (6) Post and release the location |
| Alternative flows | (A1) Reconcile intervening movements explicitly for an open-area count |
| Exceptions | (E1) An observer cannot approve their own shortage |
| Document statuses | counts: planned → frozen → counted → reviewed → closed; adjustments: requested → approved → posted |
| Approval gates | An observer cannot approve their own shortage |
| Database changes | counts, count_lines, adjustments, movements |
| Operational and financial effect | 1945 g on hand after one approved correction |
| Related functional requirements | FR-085, FR-099, FR-101, FR-103 |
| Audit requirements | Retain the source document, branch, user, decision time and operation key for each transition. |
| Acceptance criteria | 1945 g on hand after one approved correction. An observer cannot approve their own shortage. |

### 13.12 WF-12 Refund a loyalty purchase

| Element | Specification |
|---|---|
| Actors | Cashier, supervisor, finance |
| Preconditions | A member earned ten points on USD 10 eligible spend |
| Trigger | An approved USD 4 partial refund is requested |
| Main flow | (1) Select the original paid items (2) Verify refundable balance (3) Obtain approval (4) Submit the original tender reference (5) Confirm provider result (6) Post the credit and reverse eligible points |
| Alternative flows | (A1) Keep unresolved refunds in the provider inquiry queue |
| Exceptions | (E1) A financial refund alone cannot return prepared ingredients to stock |
| Document statuses | refunds: requested → approved → submitted → confirmed; submitted → uncertain; uncertain → confirmed; tenders: pending → verified → applied; pending → failed; pending → uncertain; uncertain → verified |
| Approval gates | A financial refund alone cannot return prepared ingredients to stock |
| Database changes | refunds, point_events, tenders, receipts |
| Operational and financial effect | USD 6 retained and six fixture points remain |
| Related functional requirements | FR-061, FR-065, FR-069, FR-109 |
| Audit requirements | Retain the source document, branch, user, decision time and operation key for each transition. |
| Acceptance criteria | USD 6 retained and six fixture points remain. A financial refund alone cannot return prepared ingredients to stock. |

### 13.13 WF-13 Fulfill a delivery order

| Element | Specification |
|---|---|
| Actors | Server, kitchen, courier coordinator, finance |
| Preconditions | A configured partner sends a unique order |
| Trigger | EXT17 arrives with mapped item and option codes |
| Main flow | (1) Validate channel menu and promise (2) Accept once (3) Release station tasks (4) Confirm pickup with courier (5) Record delivery evidence (6) Match platform remittance |
| Alternative flows | (A1) Review unmapped orders before acceptance |
| Exceptions | (E1) A repeated partner reference returns its existing order without refiring |
| Document statuses | tickets: queued → acknowledged → preparing → ready → handed_over; queued → cancelled; dispatches: ready → dispatched → delivered |
| Approval gates | A repeated partner reference returns its existing order without refiring |
| Database changes | channel_orders, tickets, dispatches, partner_settlements |
| Operational and financial effect | USD 20 sale less USD 3 platform fee produces USD 17 expected cash clearing |
| Related functional requirements | FR-038, FR-044, FR-047, FR-054, FR-113, FR-117, FR-119, FR-136 |
| Audit requirements | Retain the source document, branch, user, decision time and operation key for each transition. |
| Acceptance criteria | USD 20 sale less USD 3 platform fee produces USD 17 expected cash clearing. A repeated partner reference returns its existing order without refiring. |

### 13.14 WF-14 Close a trading day

| Element | Specification |
|---|---|
| Actors | Cashier, supervisor, finance officer |
| Preconditions | Open orders and pending payments are listed by register |
| Trigger | The outgoing team requests close |
| Main flow | (1) Resolve or transfer open checks (2) Freeze drawer movement (3) Count cash by currency (4) Compare expected cash (5) Investigate shortage (6) Approve close and export events |
| Alternative flows | (A1) Pass an active table to an authorized next shift with a recorded handoff |
| Exceptions | (E1) An unresolved variance prevents unreviewed close |
| Document statuses | shifts: open → counted → closed |
| Approval gates | An unresolved variance prevents unreviewed close |
| Database changes | shifts, cash_entries, closings, journals |
| Operational and financial effect | USD 50 opening plus USD 4 receipt less USD 2 payout gives USD 52 expected; USD 51 counted leaves a USD 1 shortage |
| Related functional requirements | FR-121, FR-123, FR-125, FR-127 |
| Audit requirements | Retain the source document, branch, user, decision time and operation key for each transition. |
| Acceptance criteria | USD 50 opening plus USD 4 receipt less USD 2 payout gives USD 52 expected; USD 51 counted leaves a USD 1 shortage. An unresolved variance prevents unreviewed close. |

### 13.15 WF-15 Recover a station outage

| Element | Specification |
|---|---|
| Actors | Expediter, station operator, supervisor |
| Preconditions | A kitchen display has stopped acknowledging new work |
| Trigger | An order reaches the affected station |
| Main flow | (1) Retain the original send key (2) Try the assigned fallback printer (3) Verify physical receipt (4) Record manual acknowledgment (5) Reconcile outstanding revisions when the display reconnects |
| Alternative flows | (A1) A supervisor can move the same job to another approved printer |
| Exceptions | (E1) A device retry cannot create a second prep start or meal |
| Document statuses | tickets: queued → acknowledged → preparing → ready → handed_over; queued → cancelled |
| Approval gates | A device retry cannot create a second prep start or meal |
| Database changes | stations, tickets, device_jobs, usage_events |
| Operational and financial effect | One logical order item, one actual production start and one ingredient issue |
| Related functional requirements | FR-038, FR-044, FR-045, FR-047, FR-054, FR-079, FR-135, FR-136 |
| Audit requirements | Retain the source document, branch, user, decision time and operation key for each transition. |
| Acceptance criteria | One logical order item, one actual production start and one ingredient issue. A device retry cannot create a second prep start or meal. |

### 13.16 WF-16 Client company lifecycle

| Element | Specification |
|---|---|
| Actors | Tenant owner, platform administrator, billing officer |
| Preconditions | A plan is published |
| Trigger | A company wants to use the POS |
| Main flow | (1) Create the workspace (WF-17) (2) Trade during the 14-day trial (3) Subscribe and pay (WF-18) (4) Renew each period (5) Change plan when the business grows (WF-19) (6) Cancel, export data and close (WF-24) (7) Erase the workspace after 90 days |
| Alternative flows | (A1) An overdue client follows WF-20 and returns to active after payment |
| Exceptions | (E1) A closed workspace can be reopened before erasure by two platform users |
| Document statuses | tenants: provisioning → trial → active → closing → closed → erased |
| Approval gates | Provisioning, credit notes and erasure |
| Database changes | tenants, subscriptions, platform_invoices, lifecycle_events |
| Operational and financial effect | Subscription revenue belongs to the platform operator and never appears in client books |
| Related functional requirements | FR-137, FR-142, FR-155, FR-156, FR-166 |
| Audit requirements | One lifecycle event per status change |
| Acceptance criteria | Each status change is dated, has a reason and can be explained from stored events. |

[[FIG:wf_tenant_life|Client company lifecycle]]
### 13.17 WF-17 Create and set up a workspace

| Element | Specification |
|---|---|
| Actors | Platform administrator, tenant owner |
| Preconditions | Company details and plan are known |
| Trigger | An approved request or a signed order form |
| Main flow | (1) Enter company, workspace address, plan, first outlet and owner e-mail (2) Run the seven provisioning steps (3) Owner accepts the invitation and enrols a second factor (4) Owner enters the company profile (5) Owner loads the menu from a template or import (6) Pair the first terminal (7) Make a test order and first close (8) Mark the workspace live |
| Alternative flows | (A1) The owner requests the workspace online and confirms the e-mail address |
| Exceptions | (E1) A failed step is retried from the same step (E2) A used or reserved address is refused before the run starts |
| Document statuses | provisioning_runs: queued → running → completed; running → failed → running |
| Approval gates | Go-live needs all mandatory tasks |
| Database changes | tenants, tenant_domains, outlets, terminals, staff_invitations, subscriptions, onboarding_tasks |
| Operational and financial effect | Trial starts, no charge |
| Related functional requirements | FR-137, FR-138, FR-139, FR-144, FR-174 |
| Audit requirements | Record the actor, each step and each retry |
| Acceptance criteria | The workspace is ready within 60 seconds and contains no vendor details. |

[[FIG:wf_provision|Workspace provisioning]]
### 13.18 WF-18 Subscribe and pay

| Element | Specification |
|---|---|
| Actors | Tenant owner, billing officer |
| Preconditions | The trial or period is close to its end |
| Trigger | The owner chooses Growth with five outlets |
| Main flow | (1) Show USD 90.00 plus example tax USD 9.00 (2) Owner confirms billing details (3) Issue the invoice (4) Owner pays by bank transfer or KHQR and attaches the slip (5) Billing officer compares amount and reference (6) Confirm the payment and activate the subscription |
| Alternative flows | (A1) A verified provider event confirms the payment without manual work |
| Exceptions | (E1) A short payment leaves the invoice partially paid (E2) A mismatch goes to the review list |
| Document statuses | platform_invoices: draft → issued → paid; platform_payments: pending → confirmed |
| Approval gates | Payment confirmation by a billing officer or verified provider |
| Database changes | subscriptions, platform_invoices, platform_payments |
| Operational and financial effect | Receivable USD 99.00 is settled |
| Related functional requirements | FR-156, FR-157, FR-158, FR-161, FR-162, FR-164 |
| Audit requirements | Keep evidence, confirmer and time |
| Acceptance criteria | USD 99.00 is applied once and the subscription is active. |

### 13.19 WF-19 Change plan

| Element | Specification |
|---|---|
| Actors | Tenant owner |
| Preconditions | An active Starter subscription with 15 of 30 days left |
| Trigger | The client opens a second outlet |
| Main flow | (1) Owner selects Growth (2) Show the preview of USD 17.50 plus example tax USD 1.75 (3) Owner confirms (4) Raise limits immediately (5) Issue the change invoice of USD 19.25 (6) Create the second outlet |
| Alternative flows | (A1) A downgrade is scheduled for the period end |
| Exceptions | (E1) A downgrade is refused while three outlets exceed a limit of one |
| Document statuses | subscriptions: active; platform_invoices: draft → issued → paid |
| Approval gates | Owner confirmation of the exact price |
| Database changes | subscriptions, platform_invoices, platform_invoice_lines, usage_counters |
| Operational and financial effect | Net charge USD 17.50 before tax |
| Related functional requirements | FR-149, FR-150, FR-159, FR-160 |
| Audit requirements | Record old plan, new plan, price shown and actor |
| Acceptance criteria | The invoice equals the preview and new limits apply at once. |

### 13.20 WF-20 Follow up an unpaid invoice

| Element | Specification |
|---|---|
| Actors | Billing job, billing officer, tenant owner |
| Preconditions | An invoice due on 8 March 2027 is unpaid |
| Trigger | The daily billing job |
| Main flow | (1) Send reminders on 9, 11 and 15 March (2) Restrict back-office changes on 23 March (3) Suspend new sales on 7 April from the trading cutoff (4) Close the workspace on 6 June |
| Alternative flows | (A1) The billing officer pauses the schedule with a reason and an end date |
| Exceptions | (E1) Payment at any step returns the workspace to active within five minutes (E2) Open checks at suspension are settled before sales stop |
| Document statuses | tenants: active → past_due → restricted → suspended → closed |
| Approval gates | Pause needs a billing officer |
| Database changes | dunning_events, tenants, lifecycle_events |
| Operational and financial effect | The unpaid USD 99.00 stays in receivables |
| Related functional requirements | FR-142, FR-143, FR-163, FR-164 |
| Audit requirements | One event per step with delivery result |
| Acceptance criteria | Each step runs once and no open check is lost. |

[[FIG:wf_overdue|Overdue schedule for a due date of 8 March 2027]]
### 13.21 WF-21 Give approved support access

| Element | Specification |
|---|---|
| Actors | Support agent, tenant owner |
| Preconditions | A ticket is open and the agent is identified |
| Trigger | The agent cannot reproduce the problem |
| Main flow | (1) Agent requests access with ticket and reason (2) Owner sees agent, reason and end time (3) Owner approves (4) Agent opens the workspace in read-only mode with a banner (5) Mask guest contact details (6) Access ends by the agent, the client or the time limit (7) Owner reviews the opened pages |
| Alternative flows | (A1) The owner shares a screenshot instead and rejects the request |
| Exceptions | (E1) A write attempt returns 403 and is shown to the client |
| Document statuses | support_grants: requested → approved → active → ended |
| Approval gates | Client owner or administrator approval |
| Database changes | support_grants, support_tickets, audit_events |
| Operational and financial effect | None |
| Related functional requirements | FR-179, FR-180 |
| Audit requirements | Record both identities, each page and each refused action |
| Acceptance criteria | No client data is visible before approval or after the end time. |

[[FIG:wf_support|Client-approved support access]]
### 13.22 WF-22 Trade without internet and synchronize

| Element | Specification |
|---|---|
| Actors | Cashier, station staff, outlet supervisor |
| Preconditions | Offline trading is enabled and terminal T1 has a valid lease |
| Trigger | The internet connection fails during service |
| Main flow | (1) Terminal shows the offline banner and the remaining time (2) Sell for cash with snapshot prices and reserved receipt numbers (3) Print station slips over the local network (4) Connection returns (5) Upload events in device order (6) Post each sale once with its original price and time (7) Supervisor resolves conflicts (8) Close the shift |
| Alternative flows | (A1) If offline trading is disabled, use the numbered manual slips of the baseline outage procedure |
| Exceptions | (E1) At 8 hours or USD 500.00 cash the terminal stops new offline sales (E2) A shortage of 15 g opens a conflict and the sale stays posted |
| Document statuses | offline_batches: received → validating → applied; sync_conflicts: open → in_review → resolved |
| Approval gates | Supervisor resolves each conflict |
| Database changes | offline_leases, offline_batches, offline_events, sync_conflicts, checks, receipts, cash_entries |
| Operational and financial effect | 12 sales and USD 84.00 cash are posted to the original shift |
| Related functional requirements | FR-122, FR-188, FR-189, FR-191, FR-192, FR-193, FR-194 |
| Audit requirements | Keep device sequence, device time and server time |
| Acceptance criteria | No sale is lost or doubled and receipts equal the printed ones. |

[[FIG:wf_offline|Offline sale and synchronization]]
### 13.23 WF-23 Restore one company

| Element | Specification |
|---|---|
| Actors | Two platform operations engineers, tenant owner |
| Preconditions | Backups cover the requested time |
| Trigger | A client import damaged its own menu data |
| Main flow | (1) Record the request and target time (2) Second engineer approves (3) Restore into an isolated copy (4) Compare row counts (5) Check that other companies have zero changed rows (6) Client confirms the result (7) Release at the trading cutoff |
| Alternative flows | (A1) Export the lost records and import them instead of a full restore |
| Exceptions | (E1) Release is refused if another company would change |
| Document statuses | restore_requests: requested → approved → restoring → verified → released |
| Approval gates | Second engineer and client confirmation |
| Database changes | restore_requests |
| Operational and financial effect | Sales after the target time are listed for the client before release |
| Related functional requirements | FR-199 |
| Audit requirements | Record both engineers, checksums and row counts |
| Acceptance criteria | Only the requested company changes. |

### 13.24 WF-24 Cancel, export and erase

| Element | Specification |
|---|---|
| Actors | Tenant owner, platform administrator |
| Preconditions | An active or suspended subscription |
| Trigger | The client leaves the service |
| Main flow | (1) Owner cancels with effect at period end (2) Owner requests the export (3) Download the archive and check the checksum (4) Close the workspace (5) Wait 90 days (6) Erase the data (7) Send the certificate |
| Alternative flows | (A1) The owner resumes before the period end |
| Exceptions | (E1) A legal hold stops erasure of the named records |
| Document statuses | data_exports: requested → approved → building → ready; erasure_requests: requested → approved → scheduled → executed |
| Approval gates | Erasure needs owner request or closure plus platform approval |
| Database changes | subscriptions, data_exports, erasure_requests, tenants |
| Operational and financial effect | Open balances stay payable |
| Related functional requirements | FR-142, FR-166, FR-196, FR-197, FR-198 |
| Audit requirements | Keep the certificate without personal data |
| Acceptance criteria | Closure on 6 June 2027 allows erasure from 4 September 2027 with zero remaining rows. |

### 13.25 WF-25 Sign in to the right company

| Element | Specification |
|---|---|
| Actors | Any staff user |
| Preconditions | The user has an account in the workspace |
| Trigger | The user opens the workspace address |
| Main flow | (1) Resolve the address to one company (2) Show that company name and logo (3) Search the login name only in that company (4) Check password and second factor (5) Issue a token with company and realm (6) Set the company context in each database transaction |
| Alternative flows | (A1) A paired register uses PIN sign-in after the first full sign-in |
| Exceptions | (E1) An unknown address, name or password gives the same neutral message |
| Document statuses | None |
| Approval gates | Second factor for privileged roles |
| Database changes | auth_sessions, sign_in_events |
| Operational and financial effect | None |
| Related functional requirements | FR-140, FR-168, FR-170, FR-171, FR-172, FR-176 |
| Audit requirements | Record result, address and time inside the resolved company |
| Acceptance criteria | Two users named admin in two companies never reach each other. |

[[FIG:wf_signin|Workspace sign-in decision]]
# 14. User Interface Requirements

The application uses Next.js, TypeScript, Tailwind CSS and shadcn/ui. It has three separate faces: the client workspace, the platform console on its own address, and the public site. Every screen in this section maps to authorized backend endpoints (Section 14.4); controls for actions the user is not permitted to perform are hidden, and the backend enforces the same permissions.

### 14.1 Navigation and interaction

Keep outlet, active employee, service mode, table or pickup number and running total visible while taking an order. Indicate unresolved required choices before submission. Show the next action by state, including Send round, Start, Ready, Collect and Settle. A financial success message must be distinct from a production-ready message. Each station line displays its exact size, substitutions, notes, elapsed time and amendment marker.

**SaaS states.** Show a clear banner for trial days left, overdue payment, restriction, offline mode and active support access. The banner says what happened, what still works and what to do next. The client's own company name is always visible. A module outside the plan is not shown in the menu.

- **Outlet administration**: Outlets (UI-IAM-01); Terminals (UI-IAM-02); Users (UI-IAM-03); Grants (UI-IAM-04)
- **Menu and modifiers**: Menu items (UI-MNU-01); Variants (UI-MNU-02); Modifier groups (UI-MNU-03); Options (UI-MNU-04)
- **Prices, deals and charges**: Price books (UI-PRC-01); Offers (UI-PRC-02); Charges (UI-PRC-03); Overrides (UI-PRC-04)
- **Tables and guest service**: Areas (UI-FLR-01); Dining tables (UI-FLR-02); Table sessions (UI-FLR-03); Seat allocations (UI-FLR-04)
- **Order entry and fulfillment**: Orders (UI-ORD-01); Order lines (UI-ORD-02); Line options (UI-ORD-03); Handoffs (UI-ORD-04); Quick sale (UI-ORD-05)
- **Kitchen and barista display**: Stations (UI-KDS-01); Tickets (UI-KDS-02); Ticket items (UI-KDS-03); Remakes (UI-KDS-04); Expediter view (UI-KDS-05)
- **Checks, splitting and receipts**: Checks (UI-BIL-01); Check lines (UI-BIL-02); Splits (UI-BIL-03); Receipts (UI-BIL-04); Split and settle (UI-BIL-05)
- **Payments and refunds**: Tenders (UI-PAY-01); Payment events (UI-PAY-02); Refunds (UI-PAY-03); Fx rates (UI-PAY-04)
- **Recipes and batch preparation**: Recipes (UI-REC-01); Components (UI-REC-02); Prep batches (UI-REC-03); Usage events (UI-REC-04)
- **Ingredients and outlet stock**: Ingredients (UI-INV-01); Lots (UI-INV-02); Movements (UI-INV-03); Locations (UI-INV-04); Replenishment (UI-INV-05)
- **Purchasing and branch transfers**: Suppliers (UI-PUR-01); Purchase orders (UI-PUR-02); Goods receipts (UI-PUR-03); Transfers (UI-PUR-04)
- **Waste and stock counts**: Waste (UI-CNT-01); Counts (UI-CNT-02); Count lines (UI-CNT-03); Adjustments (UI-CNT-04)
- **Customers and loyalty**: Customers (UI-CRM-01); Loyalty rules (UI-CRM-02); Point events (UI-CRM-03); Consents (UI-CRM-04)
- **Pickup and delivery**: Channel orders (UI-DLV-01); Pickup queue (UI-DLV-02); Dispatches (UI-DLV-03); Partner settlements (UI-DLV-04)
- **Shift close and accounting**: Shifts (UI-FIN-01); Cash entries (UI-FIN-02); Closings (UI-FIN-03); Journals (UI-FIN-04); Close register (UI-FIN-05)
- **Reporting and audit**: Report runs (UI-RPT-01); Audit events (UI-RPT-02); Imports (UI-RPT-03); Device jobs (UI-RPT-04)
- **Company**: Company profile (UI-TEN-01); Go-live checklist (UI-TEN-02); Workspace address (UI-TEN-03); Data export (UI-DGV-01); Privacy and erasure (UI-DGV-02)
- **Platform console**: Companies (UI-TEN-04); New company (UI-TEN-05); Sign-up requests (UI-TEN-06); Plans (UI-PLN-01); Add-ons (UI-PLN-02); Exceptions (UI-PLN-03); Billing (UI-SUB-03); Credit notes (UI-SUB-04); Overdue accounts (UI-SUB-05); Health (UI-PAD-01); Support desk (UI-PAD-02); Platform users (UI-PAD-03); Feature releases (UI-PAD-04); Notices and incidents (UI-PAD-05); Platform audit (UI-PAD-06); Restores (UI-DGV-03); Isolation checks (UI-DGV-04)
- **Public site**: Sign up (UI-TEN-07); Accept invitation (UI-ACC-06); Service status (UI-PAD-09)
- **Subscription**: Usage and limits (UI-PLN-04); Plan (UI-SUB-01); Invoices (UI-SUB-02)
- **Security**: Sessions (UI-ACC-01); Second factor (UI-ACC-02); Invitations (UI-ACC-03); Security rules (UI-ACC-04); Sign-in history (UI-ACC-05)
- **Help**: Support access (UI-PAD-07); My tickets (UI-PAD-08)
- **Offline trading**: Offline settings (UI-OFF-01); Terminals and sync (UI-OFF-02); Sync conflicts (UI-OFF-03)
- **Integrations**: API keys (UI-DEV-01); Webhooks (UI-DEV-02)
 

[[FIG:nav|Application navigation map (top-level sidebar groups)]]
**Representative wireframes.** The wireframes below are low-fidelity layouts for key screens; final visual design follows the component library and ICT BMC branding.

[[FIG:wire_login|Wireframe — Workspace sign-in (UI-AUT-01)]]
[[FIG:wire_companies|Wireframe — Companies (UI-TEN-04)]]
[[FIG:wire_provision|Wireframe — New company (UI-TEN-05)]]
[[FIG:wire_subscription|Wireframe — Subscription (UI-SUB-01)]]
[[FIG:wire_upgrade|Wireframe — Plan change preview (UI-SUB-01)]]
[[FIG:wire_billing|Wireframe — Payment confirmation (UI-SUB-03)]]
[[FIG:wire_support_access|Wireframe — Support access approval (UI-PAD-07)]]
[[FIG:wire_offline|Wireframe — Offline synchronization (UI-OFF-02)]]
[[FIG:wire_ui_mnu_01|Wireframe — Menu editor (UI-MNU-01)]]
[[FIG:wire_ui_flr_02|Wireframe — Dining room (UI-FLR-02)]]
[[FIG:wire_ui_ord_01|Wireframe — Counter order · A017 (UI-ORD-01)]]
[[FIG:wire_ui_kds_02|Wireframe — Bar queue · A017 (UI-KDS-02)]]
[[FIG:wire_ui_kds_03|Wireframe — Kitchen queue · A017 (UI-KDS-03)]]
[[FIG:wire_ui_bil_01|Wireframe — Review check · A017 (UI-BIL-01)]]
[[FIG:wire_ui_pay_01|Wireframe — Split tender · A017 (UI-PAY-01)]]
[[FIG:wire_ui_dlv_02|Wireframe — Customer pickup board (UI-DLV-02)]]
[[FIG:wire_ui_rec_01|Wireframe — Recipe · Large iced latte (UI-REC-01)]]
[[FIG:wire_ui_pur_03|Wireframe — Receive a purchase (UI-PUR-03)]]
[[FIG:wire_ui_cnt_03|Wireframe — Count review · Bar (UI-CNT-03)]]
[[FIG:wire_ui_fin_03|Wireframe — Cash drawer · PP01 (UI-FIN-03)]]
[[FIG:wire_ui_dlv_03|Wireframe — Delivery handoff (UI-DLV-03)]]
### 14.2 Module-by-Module UI Specifications

#### 14.2.1 M01 Outlet administration

| Screen ID | Sidebar Screen | URL Route | Page Purpose | Layout, Table Columns and Forms | Search, Filters and Actions | API Mapping |
|---|---|---|---|---|---|---|
| UI-IAM-01 | Outlet administration › Outlets | /iam/outlets | Assign each outlet its own trading-day cutoff and time zone. | List and record detail. Show code, name, zone, trading cutoff, base currency. | Filter, Inspect, activate | iam.outlets: API-IAM-001–006 |
| UI-IAM-02 | Outlet administration › Terminals | /iam/terminals | Pair a register to one approved outlet. | List and record detail. Show outlet id, terminal code, printer profile, enabled. | Filter, Inspect, pair, revoke | iam.terminals: API-IAM-007–013 |
| UI-IAM-03 | Outlet administration › Users | /iam/users | Disable active staff sessions after account suspension. | List and record detail. Show login name, enabled, mfa enabled. | Filter, Inspect, disable | iam.users: API-IAM-014–019 |
| UI-IAM-04 | Outlet administration › Grants | /iam/grants | Restrict staff duties by active outlet and role. | List and record detail. Show user id, outlet id, role code, valid from, valid until. | Filter, Inspect, assign, revoke | iam.grants: API-IAM-020–026 |

#### 14.2.2 M02 Menu and modifiers

| Screen ID | Sidebar Screen | URL Route | Page Purpose | Layout, Table Columns and Forms | Search, Filters and Actions | API Mapping |
|---|---|---|---|---|---|---|
| UI-MNU-01 | Menu and modifiers › Menu items | /mnu/menu-items | Publish bilingual menu names and a preparation destination. | List and record detail. Show sku, category, label en, label km, station id, active. | Filter, Inspect, publish, retire | mnu.menu_items: API-MNU-001–007 |
| UI-MNU-02 | Menu and modifiers › Variants | /mnu/variants | Resolve the price and recipe for the selected size. | List and record detail. Show item id, size code, price, currency, barcode, available. | Filter, Inspect, activate | mnu.variants: API-MNU-008–013 |
| UI-MNU-03 | Menu and modifiers › Modifier groups | /mnu/modifier-groups | Enforce minimum and maximum option counts before sending. | List and record detail. Show item id, group name, min choices, max choices, sort order. | Filter, Inspect, publish | mnu.modifier_groups: API-MNU-014–019 |
| UI-MNU-04 | Menu and modifiers › Options | /mnu/options | Carry the charged option and its ingredient changes into preparation. | List and record detail. Show group id, option code, price delta, ingredient delta, active. | Filter, Inspect, activate | mnu.options: API-MNU-020–025 |

#### 14.2.3 M03 Prices, deals and charges

| Screen ID | Sidebar Screen | URL Route | Page Purpose | Layout, Table Columns and Forms | Search, Filters and Actions | API Mapping |
|---|---|---|---|---|---|---|
| UI-PRC-01 | Prices, deals and charges › Price books | /prc/price-books | Resolve a single effective price book by channel, outlet and time. | List and record detail. Show outlet id, channel, currency, valid from, valid until, priority. | Filter, Inspect, publish | prc.price_books: API-PRC-001–006 |
| UI-PRC-02 | Prices, deals and charges › Offers | /prc/offers | Apply one eligible offer to qualifying quantities under a declared stacking policy. | List and record detail. Show code, starts at, ends at, eligibility, amount, stacking code. | Filter, Inspect, activate, pause | prc.offers: API-PRC-007–013 |
| UI-PRC-03 | Prices, deals and charges › Charges | /prc/charges | Calculate service charges using the configured discounted base. | List and record detail. Show outlet id, charge type, basis, rate, tax mode. | Filter, Inspect, publish | prc.charges: API-PRC-014–019 |
| UI-PRC-04 | Prices, deals and charges › Overrides | /prc/overrides | Require independent approval above the cashier's discount ceiling. | List and record detail. Show line id, requested by, approved by, reason, amount. | Filter, Inspect, approve, reject | prc.overrides: API-PRC-020–026 |

#### 14.2.4 M04 Tables and guest service

| Screen ID | Sidebar Screen | URL Route | Page Purpose | Layout, Table Columns and Forms | Search, Filters and Actions | API Mapping |
|---|---|---|---|---|---|---|
| UI-FLR-01 | Tables and guest service › Areas | /flr/areas | Group tables by outlet and service area. | List and record detail. Show outlet id, name, display order. | Filter, Inspect, activate | flr.areas: API-FLR-001–006 |
| UI-FLR-02 | Tables and guest service › Dining tables | /flr/dining-tables | Serialize opening a table session across serving devices. | List and record detail. Show area id, label, seats, map position. | Filter, Inspect, seat, release | flr.dining_tables: API-FLR-007–013 |
| UI-FLR-03 | Tables and guest service › Table sessions | /flr/table-sessions | Transfer an open party without reissuing sent food. | List and record detail. Show table id, server id, guests, opened at, prior session id. | Filter, Inspect, move, merge | flr.table_sessions: API-FLR-014–020 |
| UI-FLR-04 | Tables and guest service › Seat allocations | /flr/seat-allocations | Assign individual items to guest seats for bill splitting. | List and record detail. Show session id, line id, seat no, quantity. | Filter, Inspect, assign | flr.seat_allocations: API-FLR-021–026 |

#### 14.2.5 M05 Order entry and fulfillment

| Screen ID | Sidebar Screen | URL Route | Page Purpose | Layout, Table Columns and Forms | Search, Filters and Actions | API Mapping |
|---|---|---|---|---|---|---|
| UI-ORD-01 | Order entry and fulfillment › Orders | /ord/orders | Support dine-in, takeaway and delivery with channel-specific required fields. | List and record detail. Show terminal id, session id, channel, pickup no, business date, customer id. | Filter, Inspect, open, submit, cancel | ord.orders: API-ORD-001–006 |
| UI-ORD-02 | Order entry and fulfillment › Order lines | /ord/order-lines | Snapshot price, route and requested preparation for each order line. | List and record detail. Show order id, variant id, quantity, unit price, recipe id, note. | Filter, Inspect, add, amend, void | ord.order_lines: API-ORD-007–012 |
| UI-ORD-03 | Order entry and fulfillment › Line options | /ord/line-options | Persist each option separately from free-text instructions. | List and record detail. Show line id, option id, quantity, price delta, preparation text. | Filter, Inspect, apply | ord.line_options: API-ORD-013–018 |
| UI-ORD-04 | Order entry and fulfillment › Handoffs | /ord/handoffs | Show completed and outstanding station items before handoff. | List and record detail. Show order id, actor id, handoff type, confirmed at, recipient ref, item refs. | Filter, Inspect, complete | ord.handoffs: API-ORD-019–024 |
| UI-ORD-05 | Order entry and fulfillment › Quick sale | /ord/workspace | Quick sale across linked records. | Outlet, employee, source document, amount or quantity, current state and authorized actions. | Review source, confirm action and reconcile result | ord.orders: API-ORD-001–006; ord.order_lines: API-ORD-007–012; mnu.options: API-MNU-020–025; bil.checks: API-BIL-001–007 |

#### 14.2.6 M06 Kitchen and barista display

| Screen ID | Sidebar Screen | URL Route | Page Purpose | Layout, Table Columns and Forms | Search, Filters and Actions | API Mapping |
|---|---|---|---|---|---|---|
| UI-KDS-01 | Kitchen and barista display › Stations | /kds/stations | Route drinks and hot food to distinct assigned preparation stations. | List and record detail. Show outlet id, name, device profile, fallback printer. | Filter, Inspect, activate | kds.stations: API-KDS-001–006 |
| UI-KDS-02 | Kitchen and barista display › Tickets | /kds/tickets | Deduplicate ticket dispatch by order, station and send revision. | List and record detail. Show station id, order id, send key, sent at, acknowledged at, started at. | Filter, Inspect, acknowledge, start, ready | kds.tickets: API-KDS-007–014 |
| UI-KDS-03 | Kitchen and barista display › Ticket items | /kds/ticket-items | Commit one preparation start and one ingredient issue per item revision. | List and record detail. Show ticket id, line id, line revision, quantity, state code, attempt key. | Filter, Inspect, start, finish, cancel | kds.ticket_items: API-KDS-015–020 |
| UI-KDS-04 | Kitchen and barista display › Remakes | /kds/remakes | Link a replacement to its original preparation item and reason. | List and record detail. Show ticket item id, reason, approved by, replacement id, requested by. | Filter, Inspect, authorize | kds.remakes: API-KDS-021–026 |
| UI-KDS-05 | Kitchen and barista display › Expediter view | /kds/workspace | Expediter view across linked records. | Outlet, employee, source document, amount or quantity, current state and authorized actions. | Review source, confirm action and reconcile result | kds.tickets: API-KDS-007–014; kds.ticket_items: API-KDS-015–020; ord.handoffs: API-ORD-019–024 |

#### 14.2.7 M07 Checks, splitting and receipts

| Screen ID | Sidebar Screen | URL Route | Page Purpose | Layout, Table Columns and Forms | Search, Filters and Actions | API Mapping |
|---|---|---|---|---|---|---|
| UI-BIL-01 | Checks, splitting and receipts › Checks | /bil/checks | Recalculate amounts from server-side line and pricing snapshots. | List and record detail. Show order id, currency, subtotal, discount, service, tax. | Filter, Inspect, calculate, close | bil.checks: API-BIL-001–007 |
| UI-BIL-02 | Checks, splitting and receipts › Check lines | /bil/check-lines | Allocate each ordered quantity once across active checks. | List and record detail. Show check id, line id, quantity, net, allocated discount. | Filter, Inspect, allocate | bil.check_lines: API-BIL-008–013 |
| UI-BIL-03 | Checks, splitting and receipts › Splits | /bil/splits | Split an open check by guest, selected item or amount. | List and record detail. Show source id, target id, split method, amount. | Filter, Inspect, commit, reverse | bil.splits: API-BIL-014–020 |
| UI-BIL-04 | Checks, splitting and receipts › Receipts | /bil/receipts | Generate one numbered final receipt for each settled check. | List and record detail. Show check id, receipt no, snapshot, locale, issued at, template version. | Filter, Inspect, issue, reprint | bil.receipts: API-BIL-021–027 |
| UI-BIL-05 | Checks, splitting and receipts › Split and settle | /bil/workspace | Split and settle across linked records. | Outlet, employee, source document, amount or quantity, current state and authorized actions. | Review source, confirm action and reconcile result | bil.splits: API-BIL-014–020; bil.check_lines: API-BIL-008–013; pay.tenders: API-PAY-001–007; bil.receipts: API-BIL-021–027 |

#### 14.2.8 M08 Payments and refunds

| Screen ID | Sidebar Screen | URL Route | Page Purpose | Layout, Table Columns and Forms | Search, Filters and Actions | API Mapping |
|---|---|---|---|---|---|---|
| UI-PAY-01 | Payments and refunds › Tenders | /pay/tenders | Settle a check using a combination of verified tenders. | List and record detail. Show check id, shift id, method, currency, received, applied. | Filter, Inspect, authorize, post | pay.tenders: API-PAY-001–007 |
| UI-PAY-02 | Payments and refunds › Payment events | /pay/payment-events | Authenticate provider events and match merchant, amount and currency. | List and record detail. Show tender id, provider ref, event key, amount, currency, outcome. | Filter, Inspect, ingest, reconcile | pay.payment_events: API-PAY-008–011 |
| UI-PAY-03 | Payments and refunds › Refunds | /pay/refunds | Cap approved refunds by the remaining captured amount. | List and record detail. Show tender id, requested by, approved by, amount, reason, operation key. | Filter, Inspect, approve, submit, reconcile | pay.refunds: API-PAY-012–019 |
| UI-PAY-04 | Payments and refunds › Fx rates | /pay/fx-rates | Snapshot the authorized conversion rate with each foreign tender. | List and record detail. Show from currency, to currency, rate, effective at. | Filter, Inspect, publish | pay.fx_rates: API-PAY-020–025 |

#### 14.2.9 M09 Recipes and batch preparation

| Screen ID | Sidebar Screen | URL Route | Page Purpose | Layout, Table Columns and Forms | Search, Filters and Actions | API Mapping |
|---|---|---|---|---|---|---|
| UI-REC-01 | Recipes and batch preparation › Recipes | /rec/recipes | Version recipes before changing their ingredient requirements. | List and record detail. Show variant id, revision, servings, valid from, yield unit. | Filter, Inspect, publish, retire | rec.recipes: API-REC-001–007 |
| UI-REC-02 | Recipes and batch preparation › Components | /rec/components | Convert each recipe component to the ingredient's base unit. | List and record detail. Show recipe id, ingredient id, quantity, unit code, loss factor. | Filter, Inspect, validate | rec.components: API-REC-008–013 |
| UI-REC-03 | Recipes and batch preparation › Prep batches | /rec/prep-batches | Consume source lots and create the actual prepared yield together. | List and record detail. Show recipe id, output lot id, planned yield, actual yield, total cost. | Filter, Inspect, post, reverse | rec.prep_batches: API-REC-014–020 |
| UI-REC-04 | Recipes and batch preparation › Usage events | /rec/usage-events | Apply the frozen recipe and selected substitutions at preparation start. | List and record detail. Show ticket item id, batch id, ingredient id, lot id, quantity, event key. | Filter, Inspect, post, reverse | rec.usage_events: API-REC-021–024 |

#### 14.2.10 M10 Ingredients and outlet stock

| Screen ID | Sidebar Screen | URL Route | Page Purpose | Layout, Table Columns and Forms | Search, Filters and Actions | API Mapping |
|---|---|---|---|---|---|---|
| UI-INV-01 | Ingredients and outlet stock › Ingredients | /inv/ingredients | Track each ingredient in its designated base unit and purchase pack size. | List and record detail. Show sku, name, base unit, reorder level, average cost, purchase pack. | Filter, Inspect, activate | inv.ingredients: API-INV-001–006 |
| UI-INV-02 | Ingredients and outlet stock › Lots | /inv/lots | Allocate eligible lots in earliest-expiry order with a stable tie-breaker. | List and record detail. Show ingredient id, location id, lot code, expiry, received at, state code. | Filter, Inspect, receive, quarantine | inv.lots: API-INV-007–013 |
| UI-INV-03 | Ingredients and outlet stock › Movements | /inv/movements | Append signed movements for receipts, usage, transfer, waste and approved adjustments. | List and record detail. Show lot id, signed qty, source ref, event type, occurred at, reversal id. | Filter, Inspect, reverse | inv.movements: API-INV-014–016 |
| UI-INV-04 | Ingredients and outlet stock › Locations | /inv/locations | Separate store, prep, quarantine and transit balances. | List and record detail. Show outlet id, location code, location type. | Filter, Inspect, activate | inv.locations: API-INV-017–022 |
| UI-INV-05 | Ingredients and outlet stock › Replenishment | /inv/workspace | Replenishment across linked records. | Outlet, employee, source document, amount or quantity, current state and authorized actions. | Review source, confirm action and reconcile result | inv.ingredients: API-INV-001–006; inv.lots: API-INV-007–013; pur.purchase_orders: API-PUR-008–015 |

#### 14.2.11 M11 Purchasing and branch transfers

| Screen ID | Sidebar Screen | URL Route | Page Purpose | Layout, Table Columns and Forms | Search, Filters and Actions | API Mapping |
|---|---|---|---|---|---|---|
| UI-PUR-01 | Purchasing and branch transfers › Suppliers | /pur/suppliers | Require an approved supplier for new purchase commitments. | List and record detail. Show supplier code, name, currency, approved. | Filter, Inspect, approve, suspend | pur.suppliers: API-PUR-001–007 |
| UI-PUR-02 | Purchasing and branch transfers › Purchase orders | /pur/purchase-orders | Authorize order quantities and prices before receiving. | List and record detail. Show supplier id, outlet id, expected at, ordered lines, currency. | Filter, Inspect, submit, approve, close | pur.purchase_orders: API-PUR-008–015 |
| UI-PUR-03 | Purchasing and branch transfers › Goods receipts | /pur/goods-receipts | Post received ingredients and cost by accepted quantity and pack conversion. | List and record detail. Show purchase id, supplier ref, accepted lines, total. | Filter, Inspect, post, reverse | pur.goods_receipts: API-PUR-016–022 |
| UI-PUR-04 | Purchasing and branch transfers › Transfers | /pur/transfers | Track stock between dispatch and destination acceptance. | List and record detail. Show from id, to id, dispatched by, received by, lines, received lines. | Filter, Inspect, dispatch, receive, dispute | pur.transfers: API-PUR-023–030 |

#### 14.2.12 M12 Waste and stock counts

| Screen ID | Sidebar Screen | URL Route | Page Purpose | Layout, Table Columns and Forms | Search, Filters and Actions | API Mapping |
|---|---|---|---|---|---|---|
| UI-CNT-01 | Waste and stock counts › Waste | /cnt/waste | Distinguish unissued stock waste from ingredients already consumed in preparation. | List and record detail. Show lot id, ticket item id, quantity, reason code, already issued. | Filter, Inspect, record, approve | cnt.waste: API-CNT-001–005 |
| UI-CNT-02 | Waste and stock counts › Counts | /cnt/counts | Preserve a count snapshot and isolate movements after its cutoff. | List and record detail. Show location id, cutoff at, counted by, scope code. | Filter, Inspect, freeze, close | cnt.counts: API-CNT-006–012 |
| UI-CNT-03 | Waste and stock counts › Count lines | /cnt/count-lines | Calculate variance as observed less expected in the base unit. | List and record detail. Show count id, ingredient id, counted qty, expected qty, pass no, observer id. | Filter, Inspect, record, recount | cnt.count_lines: API-CNT-013–017 |
| UI-CNT-04 | Waste and stock counts › Adjustments | /cnt/adjustments | Require independent authorization for a stock correction. | List and record detail. Show line id, requested by, approved by, delta, reason code, movement ref. | Filter, Inspect, approve, post | cnt.adjustments: API-CNT-018–024 |

#### 14.2.13 M13 Customers and loyalty

| Screen ID | Sidebar Screen | URL Route | Page Purpose | Layout, Table Columns and Forms | Search, Filters and Actions | API Mapping |
|---|---|---|---|---|---|---|
| UI-CRM-01 | Customers and loyalty › Customers | /crm/customers | Allow anonymous sales without forcing loyalty enrollment. | List and record detail. Show customer no, name, phone, locale, merged to. | Filter, Inspect, register, merge | crm.customers: API-CRM-001–005 |
| UI-CRM-02 | Customers and loyalty › Loyalty rules | /crm/loyalty-rules | Define eligible net spend and award rounding by program version. | List and record detail. Show points per unit, minimum spend, version, effective at. | Filter, Inspect, publish | crm.loyalty_rules: API-CRM-006–011 |
| UI-CRM-03 | Customers and loyalty › Point events | /crm/point-events | Record award and redemption events once per business reference. | List and record detail. Show customer id, check id, points, event type, event key, rule id. | Filter, Inspect, award, redeem, reverse | crm.point_events: API-CRM-012–016 |
| UI-CRM-04 | Customers and loyalty › Consents | /crm/consents | Separate pickup notices from promotional opt-ins. | List and record detail. Show customer id, purpose, channel, allowed, changed at, recorded by. | Filter, Inspect, withdraw | crm.consents: API-CRM-017–022 |

#### 14.2.14 M14 Pickup and delivery

| Screen ID | Sidebar Screen | URL Route | Page Purpose | Layout, Table Columns and Forms | Search, Filters and Actions | API Mapping |
|---|---|---|---|---|---|---|
| UI-DLV-01 | Pickup and delivery › Channel orders | /dlv/channel-orders | Deduplicate external orders using outlet, channel and partner reference. | List and record detail. Show order id, partner code, external ref, promised at. | Filter, Inspect, accept, reject | dlv.channel_orders: API-DLV-001–007 |
| UI-DLV-02 | Pickup and delivery › Pickup queue | /dlv/pickup-queue | Show a pickup reference without exposing guest details. | List and record detail. Show order id, public code, ready at, collected at. | Filter, Inspect, announce, collect | dlv.pickup_queue: API-DLV-008–014 |
| UI-DLV-03 | Pickup and delivery › Dispatches | /dlv/dispatches | Record courier handoff separately from delivery completion. | List and record detail. Show order id, courier ref, delivery address, promised at, proof ref. | Filter, Inspect, release, complete | dlv.dispatches: API-DLV-015–021 |
| UI-DLV-04 | Pickup and delivery › Partner settlements | /dlv/partner-settlements | Record platform fees separately from gross food sales. | List and record detail. Show channel order id, gross, fee, net, currency, received. | Filter, Inspect, reconcile | dlv.partner_settlements: API-DLV-022–027 |

#### 14.2.15 M15 Shift close and accounting

| Screen ID | Sidebar Screen | URL Route | Page Purpose | Layout, Table Columns and Forms | Search, Filters and Actions | API Mapping |
|---|---|---|---|---|---|---|
| UI-FIN-01 | Shift close and accounting › Shifts | /fin/shifts | Restrict a register and currency to one open drawer session. | List and record detail. Show terminal id, cashier id, opened at, currency, float amount, business date. | Filter, Inspect, start, close | fin.shifts: API-FIN-001–005 |
| UI-FIN-02 | Shift close and accounting › Cash entries | /fin/cash-entries | Post signed movements for cash sales, refunds, payouts and drops. | List and record detail. Show shift id, tender id, signed amount, reason code, event ref. | Filter, Inspect, record, reverse | fin.cash_entries: API-FIN-006–009 |
| UI-FIN-03 | Shift close and accounting › Closings | /fin/closings | Calculate drawer difference using cash movements and opening float. | List and record detail. Show shift id, expected, counted, difference, reviewed by. | Filter, Inspect, review | fin.closings: API-FIN-010–015 |
| UI-FIN-04 | Shift close and accounting › Journals | /fin/journals | Balance each accounting export event within one currency. | List and record detail. Show event ref, account code, debit, credit, currency, posting date. | Filter, Inspect, export | fin.journals: API-FIN-016–018 |
| UI-FIN-05 | Shift close and accounting › Close register | /fin/workspace | Close register across linked records. | Outlet, employee, source document, amount or quantity, current state and authorized actions. | Review source, confirm action and reconcile result | fin.shifts: API-FIN-001–005; fin.cash_entries: API-FIN-006–009; fin.closings: API-FIN-010–015 |

#### 14.2.16 M16 Reporting and audit

| Screen ID | Sidebar Screen | URL Route | Page Purpose | Layout, Table Columns and Forms | Search, Filters and Actions | API Mapping |
|---|---|---|---|---|---|---|
| UI-RPT-01 | Reporting and audit › Report runs | /rpt/report-runs | Apply the assigned outlet and cost-visibility policy to reports. | List and record detail. Show requested by, report code, filters, cutoff at. | Filter, Inspect, run | rpt.report_runs: API-RPT-001–004 |
| UI-RPT-02 | Reporting and audit › Audit events | /rpt/audit-events | Log changes to prices, recipes, comps, voids, refunds and approvals. | List and record detail. Show actor ref, action code, source ref, occurred at, before after. | Filter, Inspect, review | rpt.audit_events: API-RPT-005–007 |
| UI-RPT-03 | Reporting and audit › Imports | /rpt/imports | Stage menu, recipe and opening inventory data before live activation. | List and record detail. Show source digest, batch type, row count, errors. | Filter, Inspect, validate, commit | rpt.imports: API-RPT-008–014 |
| UI-RPT-04 | Reporting and audit › Device jobs | /rpt/device-jobs | Queue station and receipt output durably alongside the source transaction. | List and record detail. Show terminal id, station id, source ref, job type, operation key, outcome. | Filter, Inspect, dispatch, retry | rpt.device_jobs: API-RPT-015–019 |

#### 14.2.17 M17 Tenant onboarding and lifecycle

| Screen ID | Sidebar Screen | URL Route | Page Purpose | Layout, Table Columns and Forms | Search, Filters and Actions | API Mapping |
|---|---|---|---|---|---|---|
| UI-TEN-01 | Company › Company profile | /company/profile | Enter the client's own legal and receipt details. | Names in English and Khmer, tax number, phone, address, receipt text, logo, currency and zone; receipt preview. | Save, preview receipt | ten.workspace: API-TEN-029–030 |
| UI-TEN-02 | Company › Go-live checklist | /company/onboarding | Lead the owner through the first setup. | Five tasks with status, short help and direct link; progress bar. | Open task, mark complete, go live | ten.onboarding: API-TEN-031–033 |
| UI-TEN-03 | Company › Workspace address | /company/domains | Manage the workspace address. | Table: host, type, verified, primary; DNS record to copy. | Add, verify, set primary, delete | ten.domains: API-TEN-023–028 |
| UI-TEN-04 | Platform console › Companies | /platform/tenants | Find and manage client companies. | Table: code, name, status, plan, outlets, last active, health. No sales or guest data. | Search, open, restrict, suspend, reactivate, close | ten.tenants: API-TEN-001–011; ten.lifecycle: API-TEN-034–035 |
| UI-TEN-05 | Platform console › New company | /platform/tenants/new | Create a workspace in one form. | Company, address, plan, owner e-mail, first outlet, template; seven-step progress with errors. | Create, retry failed step | ten.provisioning: API-TEN-012–016; ten.tenants: API-TEN-002 |
| UI-TEN-06 | Platform console › Sign-up requests | /platform/signups | Review online sign-up requests. | Table: company, requested address, e-mail confirmed, plan, age. | Approve, reject | ten.signups: API-TEN-017–020 |
| UI-TEN-07 | Public site › Sign up | /signup | Let a company request a workspace. | Plan cards, company, address check, contact e-mail, terms with version. | Check address, submit, confirm e-mail | ten.signups: API-TEN-021–022; pln.plans: API-PLN-007 |

#### 14.2.18 M18 Plans and entitlements

| Screen ID | Sidebar Screen | URL Route | Page Purpose | Layout, Table Columns and Forms | Search, Filters and Actions | API Mapping |
|---|---|---|---|---|---|---|
| UI-PLN-01 | Platform console › Plans | /platform/plans | Maintain plan versions, limits and prices. | Plan version list; prices, included outlets, limits table, module switches; subscriber count. | New version, publish, retire | pln.plans: API-PLN-001–007; pln.features: API-PLN-008–012 |
| UI-PLN-02 | Platform console › Add-ons | /platform/addons | Maintain extras. | Table: code, entitlement, step, price. | New, edit, retire | pln.addons: API-PLN-013–017 |
| UI-PLN-03 | Platform console › Exceptions | /platform/exceptions | Propose and approve time-limited exceptions. | Table: company, entitlement, value, reason, end date, proposer, approver. | Propose, approve, revoke | pln.overrides: API-PLN-018–022 |
| UI-PLN-04 | Subscription › Usage and limits | /subscription/usage | Show the owner use against plan limits. | Meter per limit with current, peak and maximum; list of modules in the plan. | Upgrade, add extra | pln.usage: API-PLN-024–025; pln.entitlements: API-PLN-023 |

#### 14.2.19 M19 Subscriptions and billing

| Screen ID | Sidebar Screen | URL Route | Page Purpose | Layout, Table Columns and Forms | Search, Filters and Actions | API Mapping |
|---|---|---|---|---|---|---|
| UI-SUB-01 | Subscription › Plan | /subscription | See and change the subscription. | Current plan, renewal date, next amount; plan comparison; exact price preview. | Preview, change plan, cancel, resume | sub.subscriptions: API-SUB-001–009; sub.subscription_addons: API-SUB-010–013 |
| UI-SUB-02 | Subscription › Invoices | /subscription/invoices | See and pay platform invoices. | Table: number, period, total, paid, due, status; billing details. | Download PDF, pay, upload transfer slip | sub.platform_invoices: API-SUB-017–024; sub.platform_payments: API-SUB-026; sub.billing_profiles: API-SUB-014–016 |
| UI-SUB-03 | Platform console › Billing | /platform/billing | Issue invoices and confirm payments. | Tabs: due to issue, awaiting payment, to confirm, mismatches; transfer slip viewer. | Generate, issue, confirm, reject, void | sub.platform_invoices: API-SUB-017–024; sub.platform_payments: API-SUB-025–030 |
| UI-SUB-04 | Platform console › Credit notes | /platform/credit-notes | Prepare and approve credits. | Table: number, invoice, reason, net, tax, requester, approver. | New, approve, issue, PDF | sub.credit_notes: API-SUB-031–036 |
| UI-SUB-05 | Platform console › Overdue accounts | /platform/overdue | Follow the overdue schedule. | Table: company, invoice, days overdue, last step, next step and date. | Pause with reason, contact | sub.dunning: API-SUB-037–040 |

#### 14.2.20 M20 Workspace sign-in and security

| Screen ID | Sidebar Screen | URL Route | Page Purpose | Layout, Table Columns and Forms | Search, Filters and Actions | API Mapping |
|---|---|---|---|---|---|---|
| UI-ACC-01 | Security › Sessions | /security/sessions | See and end active sessions. | Table: user, device, address, started, last seen. | End one, end all | aut.sessions: API-AUT-002–004 |
| UI-ACC-02 | Security › Second factor | /security/mfa | Enrol an authenticator. | QR code, code entry, recovery codes shown once. | Enrol, verify, disable | aut.mfa: API-AUT-005–008; aut.passwords: API-AUT-011 |
| UI-ACC-03 | Security › Invitations | /security/invitations | Invite staff to the workspace. | Table: e-mail, role, outlet, sent, expires, status. | Invite, resend, revoke | aut.invitations: API-AUT-012–015 |
| UI-ACC-04 | Security › Security rules | /security/policy | Set password, session and lock rules and single sign-on. | Fields with the platform minimum beside each value; sign-on connection form. | Save, test connection, enable | aut.access_policies: API-AUT-017–019; aut.identity_providers: API-AUT-020–026 |
| UI-ACC-05 | Security › Sign-in history | /security/sign-ins | Review sign-in attempts of this workspace. | Table: time, user, result, address. | Filter, export | aut.sign_in_events: API-AUT-027–028 |
| UI-ACC-06 | Public site › Accept invitation | /invite | Join a workspace. | Company name, role, password and second factor setup. | Accept | aut.invitations: API-AUT-016 |

#### 14.2.21 M21 Platform administration and support

| Screen ID | Sidebar Screen | URL Route | Page Purpose | Layout, Table Columns and Forms | Search, Filters and Actions | API Mapping |
|---|---|---|---|---|---|---|
| UI-PAD-01 | Platform console › Health | /platform | See the state of all companies. | Counters, companies with errors first, unsynced batches, open incidents. | Filter, open company | pad.tenant_health: API-PAD-045–046 |
| UI-PAD-02 | Platform console › Support desk | /platform/tickets | Work on client tickets. | Queue by severity and response time; ticket with conversation and access request. | Assign, request access, resolve | pad.support_tickets: API-PAD-016–024; pad.support_grants: API-PAD-008–013 |
| UI-PAD-03 | Platform console › Platform users | /platform/users | Manage the operator team. | Table: name, role, second factor, last sign-in, status. | Invite, change role, suspend | pad.platform_users: API-PAD-001–006 |
| UI-PAD-04 | Platform console › Feature releases | /platform/flags | Control gradual release. | Table: flag, pilot companies, percentage, removal date. | Set rollout, delete | pad.feature_flags: API-PAD-032–037 |
| UI-PAD-05 | Platform console › Notices and incidents | /platform/notices | Publish bilingual notices and incidents. | English and Khmer text, audience, dates; incident timeline. | Publish, retire, resolve | pad.announcements: API-PAD-025–031; pad.incidents: API-PAD-038–044 |
| UI-PAD-06 | Platform console › Platform audit | /platform/audit | Review control-plane actions. | Table: time, actor, action, company, detail; chain status. | Filter, verify chain, export | pad.platform_audit: API-PAD-047–050 |
| UI-PAD-07 | Help › Support access | /help/access | Approve and review support access. | Request with agent, ticket, reason and end time; history with opened pages. | Approve, reject, end now | pad.support_grants: API-PAD-007–015 |
| UI-PAD-08 | Help › My tickets | /help/tickets | Ask for help and follow answers. | Ticket list and form with severity, screen and attachment. | New ticket, reply, reopen | pad.support_tickets: API-PAD-016–022; pad.announcements: API-PAD-031 |
| UI-PAD-09 | Public site › Service status | /status | Show service status without sign-in. | Status per component, current incident and 90-day history. | Change language | pad.incidents: API-PAD-044 |

#### 14.2.22 M22 Offline continuity

| Screen ID | Sidebar Screen | URL Route | Page Purpose | Layout, Table Columns and Forms | Search, Filters and Actions | API Mapping |
|---|---|---|---|---|---|---|
| UI-OFF-01 | Offline trading › Offline settings | /offline/settings | Enable offline trading per outlet. | Switch, hours, cash limit, receipt block, risk note. | Accept, save | off.policies: API-OFF-001–004 |
| UI-OFF-02 | Offline trading › Terminals and sync | /offline/sync | See lease and synchronization status. | Table: terminal, lease end, receipts left, unsynced events, last upload. | Renew, revoke, retry | off.leases: API-OFF-005–009; off.batches: API-OFF-010–015; off.events: API-OFF-016–017 |
| UI-OFF-03 | Offline trading › Sync conflicts | /offline/conflicts | Resolve differences after an outage. | Table: receipt, type, difference, age; suggested action. | Accept, recount, adjust, escalate | off.conflicts: API-OFF-018–022 |

#### 14.2.23 M23 Tenant data governance

| Screen ID | Sidebar Screen | URL Route | Page Purpose | Layout, Table Columns and Forms | Search, Filters and Actions | API Mapping |
|---|---|---|---|---|---|---|
| UI-DGV-01 | Company › Data export | /company/export | Request and download all company data. | Request list with size, checksum and expiry. | Request, download | dgv.exports: API-DGV-001–005 |
| UI-DGV-02 | Company › Privacy and erasure | /company/privacy | Manage retention and erasure requests. | Retention table; guest and workspace erasure with dates and certificate. | Request, cancel, download certificate | dgv.erasures: API-DGV-006–013; dgv.retention: API-DGV-020–022 |
| UI-DGV-03 | Platform console › Restores | /platform/restores | Restore one company safely. | Request, target time, row comparison, changes to other companies. | Request, approve, run, release | dgv.restores: API-DGV-014–019 |
| UI-DGV-04 | Platform console › Isolation checks | /platform/isolation | Prove database, file and job separation. | Coverage per table, failed checks, last run. | Run now, open detail | dgv.isolation: API-DGV-023–024 |

#### 14.2.24 M24 Public API and webhooks

| Screen ID | Sidebar Screen | URL Route | Page Purpose | Layout, Table Columns and Forms | Search, Filters and Actions | API Mapping |
|---|---|---|---|---|---|---|
| UI-DEV-01 | Integrations › API keys | /integrations/keys | Manage API keys. | Table: name, prefix, permissions, last used, expiry. | Create, rotate, revoke | dev.api_keys: API-DEV-001–005 |
| UI-DEV-02 | Integrations › Webhooks | /integrations/webhooks | Manage event notifications. | Endpoints and delivery log with result codes. | Add, test, enable, retry | dev.webhook_endpoints: API-DEV-006–012; dev.webhook_deliveries: API-DEV-013–015 |

#### 14.2.25 Authentication

| Screen ID | Sidebar Screen | URL Route | Page Purpose | Layout, Table Columns and Forms | Search, Filters and Actions | API Mapping |
|---|---|---|---|---|---|---|
| UI-AUT-01 | Login | /login | Sign in to the workspace named in the address, then choose an authorized branch. | Client's own name and logo from the workspace address; login name, password, second factor, branch and register. No list of other companies. | Sign in, verify, sign out, forgot password | iam.auth: API-IAM-027–030; aut.workspaces: API-AUT-001; aut.passwords: API-AUT-009 |
| UI-AUT-02 | Reset password | /reset-password | Set a new password from a 30-minute link. | New password, confirmation, rule list. | Save password | aut.passwords: API-AUT-010 |

### 14.3 Screen Inventory and Application Sitemap

The application has 111 screens. Routes are prefixed by the locale (`/en`, `/km`). Detail routes follow `/<list route>/[id]` and creation routes `/<list route>/new`.

| Screen ID | Module | Sidebar path | Route |
|---|---|---|---|
| UI-IAM-01 | M01 Outlet administration | Outlet administration › Outlets | /iam/outlets |
| UI-IAM-02 | M01 Outlet administration | Outlet administration › Terminals | /iam/terminals |
| UI-IAM-03 | M01 Outlet administration | Outlet administration › Users | /iam/users |
| UI-IAM-04 | M01 Outlet administration | Outlet administration › Grants | /iam/grants |
| UI-MNU-01 | M02 Menu and modifiers | Menu and modifiers › Menu items | /mnu/menu-items |
| UI-MNU-02 | M02 Menu and modifiers | Menu and modifiers › Variants | /mnu/variants |
| UI-MNU-03 | M02 Menu and modifiers | Menu and modifiers › Modifier groups | /mnu/modifier-groups |
| UI-MNU-04 | M02 Menu and modifiers | Menu and modifiers › Options | /mnu/options |
| UI-PRC-01 | M03 Prices, deals and charges | Prices, deals and charges › Price books | /prc/price-books |
| UI-PRC-02 | M03 Prices, deals and charges | Prices, deals and charges › Offers | /prc/offers |
| UI-PRC-03 | M03 Prices, deals and charges | Prices, deals and charges › Charges | /prc/charges |
| UI-PRC-04 | M03 Prices, deals and charges | Prices, deals and charges › Overrides | /prc/overrides |
| UI-FLR-01 | M04 Tables and guest service | Tables and guest service › Areas | /flr/areas |
| UI-FLR-02 | M04 Tables and guest service | Tables and guest service › Dining tables | /flr/dining-tables |
| UI-FLR-03 | M04 Tables and guest service | Tables and guest service › Table sessions | /flr/table-sessions |
| UI-FLR-04 | M04 Tables and guest service | Tables and guest service › Seat allocations | /flr/seat-allocations |
| UI-ORD-01 | M05 Order entry and fulfillment | Order entry and fulfillment › Orders | /ord/orders |
| UI-ORD-02 | M05 Order entry and fulfillment | Order entry and fulfillment › Order lines | /ord/order-lines |
| UI-ORD-03 | M05 Order entry and fulfillment | Order entry and fulfillment › Line options | /ord/line-options |
| UI-ORD-04 | M05 Order entry and fulfillment | Order entry and fulfillment › Handoffs | /ord/handoffs |
| UI-ORD-05 | M05 Order entry and fulfillment | Order entry and fulfillment › Quick sale | /ord/workspace |
| UI-KDS-01 | M06 Kitchen and barista display | Kitchen and barista display › Stations | /kds/stations |
| UI-KDS-02 | M06 Kitchen and barista display | Kitchen and barista display › Tickets | /kds/tickets |
| UI-KDS-03 | M06 Kitchen and barista display | Kitchen and barista display › Ticket items | /kds/ticket-items |
| UI-KDS-04 | M06 Kitchen and barista display | Kitchen and barista display › Remakes | /kds/remakes |
| UI-KDS-05 | M06 Kitchen and barista display | Kitchen and barista display › Expediter view | /kds/workspace |
| UI-BIL-01 | M07 Checks, splitting and receipts | Checks, splitting and receipts › Checks | /bil/checks |
| UI-BIL-02 | M07 Checks, splitting and receipts | Checks, splitting and receipts › Check lines | /bil/check-lines |
| UI-BIL-03 | M07 Checks, splitting and receipts | Checks, splitting and receipts › Splits | /bil/splits |
| UI-BIL-04 | M07 Checks, splitting and receipts | Checks, splitting and receipts › Receipts | /bil/receipts |
| UI-BIL-05 | M07 Checks, splitting and receipts | Checks, splitting and receipts › Split and settle | /bil/workspace |
| UI-PAY-01 | M08 Payments and refunds | Payments and refunds › Tenders | /pay/tenders |
| UI-PAY-02 | M08 Payments and refunds | Payments and refunds › Payment events | /pay/payment-events |
| UI-PAY-03 | M08 Payments and refunds | Payments and refunds › Refunds | /pay/refunds |
| UI-PAY-04 | M08 Payments and refunds | Payments and refunds › Fx rates | /pay/fx-rates |
| UI-REC-01 | M09 Recipes and batch preparation | Recipes and batch preparation › Recipes | /rec/recipes |
| UI-REC-02 | M09 Recipes and batch preparation | Recipes and batch preparation › Components | /rec/components |
| UI-REC-03 | M09 Recipes and batch preparation | Recipes and batch preparation › Prep batches | /rec/prep-batches |
| UI-REC-04 | M09 Recipes and batch preparation | Recipes and batch preparation › Usage events | /rec/usage-events |
| UI-INV-01 | M10 Ingredients and outlet stock | Ingredients and outlet stock › Ingredients | /inv/ingredients |
| UI-INV-02 | M10 Ingredients and outlet stock | Ingredients and outlet stock › Lots | /inv/lots |
| UI-INV-03 | M10 Ingredients and outlet stock | Ingredients and outlet stock › Movements | /inv/movements |
| UI-INV-04 | M10 Ingredients and outlet stock | Ingredients and outlet stock › Locations | /inv/locations |
| UI-INV-05 | M10 Ingredients and outlet stock | Ingredients and outlet stock › Replenishment | /inv/workspace |
| UI-PUR-01 | M11 Purchasing and branch transfers | Purchasing and branch transfers › Suppliers | /pur/suppliers |
| UI-PUR-02 | M11 Purchasing and branch transfers | Purchasing and branch transfers › Purchase orders | /pur/purchase-orders |
| UI-PUR-03 | M11 Purchasing and branch transfers | Purchasing and branch transfers › Goods receipts | /pur/goods-receipts |
| UI-PUR-04 | M11 Purchasing and branch transfers | Purchasing and branch transfers › Transfers | /pur/transfers |
| UI-CNT-01 | M12 Waste and stock counts | Waste and stock counts › Waste | /cnt/waste |
| UI-CNT-02 | M12 Waste and stock counts | Waste and stock counts › Counts | /cnt/counts |
| UI-CNT-03 | M12 Waste and stock counts | Waste and stock counts › Count lines | /cnt/count-lines |
| UI-CNT-04 | M12 Waste and stock counts | Waste and stock counts › Adjustments | /cnt/adjustments |
| UI-CRM-01 | M13 Customers and loyalty | Customers and loyalty › Customers | /crm/customers |
| UI-CRM-02 | M13 Customers and loyalty | Customers and loyalty › Loyalty rules | /crm/loyalty-rules |
| UI-CRM-03 | M13 Customers and loyalty | Customers and loyalty › Point events | /crm/point-events |
| UI-CRM-04 | M13 Customers and loyalty | Customers and loyalty › Consents | /crm/consents |
| UI-DLV-01 | M14 Pickup and delivery | Pickup and delivery › Channel orders | /dlv/channel-orders |
| UI-DLV-02 | M14 Pickup and delivery | Pickup and delivery › Pickup queue | /dlv/pickup-queue |
| UI-DLV-03 | M14 Pickup and delivery | Pickup and delivery › Dispatches | /dlv/dispatches |
| UI-DLV-04 | M14 Pickup and delivery | Pickup and delivery › Partner settlements | /dlv/partner-settlements |
| UI-FIN-01 | M15 Shift close and accounting | Shift close and accounting › Shifts | /fin/shifts |
| UI-FIN-02 | M15 Shift close and accounting | Shift close and accounting › Cash entries | /fin/cash-entries |
| UI-FIN-03 | M15 Shift close and accounting | Shift close and accounting › Closings | /fin/closings |
| UI-FIN-04 | M15 Shift close and accounting | Shift close and accounting › Journals | /fin/journals |
| UI-FIN-05 | M15 Shift close and accounting | Shift close and accounting › Close register | /fin/workspace |
| UI-RPT-01 | M16 Reporting and audit | Reporting and audit › Report runs | /rpt/report-runs |
| UI-RPT-02 | M16 Reporting and audit | Reporting and audit › Audit events | /rpt/audit-events |
| UI-RPT-03 | M16 Reporting and audit | Reporting and audit › Imports | /rpt/imports |
| UI-RPT-04 | M16 Reporting and audit | Reporting and audit › Device jobs | /rpt/device-jobs |
| UI-AUT-01 | M01 Outlet administration | Login | /login |
| UI-AUT-02 | M01 Outlet administration | Reset password | /reset-password |
| UI-TEN-01 | M17 Tenant onboarding and lifecycle | Company › Company profile | /company/profile |
| UI-TEN-02 | M17 Tenant onboarding and lifecycle | Company › Go-live checklist | /company/onboarding |
| UI-TEN-03 | M17 Tenant onboarding and lifecycle | Company › Workspace address | /company/domains |
| UI-TEN-04 | M17 Tenant onboarding and lifecycle | Platform console › Companies | /platform/tenants |
| UI-TEN-05 | M17 Tenant onboarding and lifecycle | Platform console › New company | /platform/tenants/new |
| UI-TEN-06 | M17 Tenant onboarding and lifecycle | Platform console › Sign-up requests | /platform/signups |
| UI-TEN-07 | M17 Tenant onboarding and lifecycle | Public site › Sign up | /signup |
| UI-PLN-01 | M18 Plans and entitlements | Platform console › Plans | /platform/plans |
| UI-PLN-02 | M18 Plans and entitlements | Platform console › Add-ons | /platform/addons |
| UI-PLN-03 | M18 Plans and entitlements | Platform console › Exceptions | /platform/exceptions |
| UI-PLN-04 | M18 Plans and entitlements | Subscription › Usage and limits | /subscription/usage |
| UI-SUB-01 | M19 Subscriptions and billing | Subscription › Plan | /subscription |
| UI-SUB-02 | M19 Subscriptions and billing | Subscription › Invoices | /subscription/invoices |
| UI-SUB-03 | M19 Subscriptions and billing | Platform console › Billing | /platform/billing |
| UI-SUB-04 | M19 Subscriptions and billing | Platform console › Credit notes | /platform/credit-notes |
| UI-SUB-05 | M19 Subscriptions and billing | Platform console › Overdue accounts | /platform/overdue |
| UI-ACC-01 | M20 Workspace sign-in and security | Security › Sessions | /security/sessions |
| UI-ACC-02 | M20 Workspace sign-in and security | Security › Second factor | /security/mfa |
| UI-ACC-03 | M20 Workspace sign-in and security | Security › Invitations | /security/invitations |
| UI-ACC-04 | M20 Workspace sign-in and security | Security › Security rules | /security/policy |
| UI-ACC-05 | M20 Workspace sign-in and security | Security › Sign-in history | /security/sign-ins |
| UI-ACC-06 | M20 Workspace sign-in and security | Public site › Accept invitation | /invite |
| UI-PAD-01 | M21 Platform administration and support | Platform console › Health | /platform |
| UI-PAD-02 | M21 Platform administration and support | Platform console › Support desk | /platform/tickets |
| UI-PAD-03 | M21 Platform administration and support | Platform console › Platform users | /platform/users |
| UI-PAD-04 | M21 Platform administration and support | Platform console › Feature releases | /platform/flags |
| UI-PAD-05 | M21 Platform administration and support | Platform console › Notices and incidents | /platform/notices |
| UI-PAD-06 | M21 Platform administration and support | Platform console › Platform audit | /platform/audit |
| UI-PAD-07 | M21 Platform administration and support | Help › Support access | /help/access |
| UI-PAD-08 | M21 Platform administration and support | Help › My tickets | /help/tickets |
| UI-PAD-09 | M21 Platform administration and support | Public site › Service status | /status |
| UI-OFF-01 | M22 Offline continuity | Offline trading › Offline settings | /offline/settings |
| UI-OFF-02 | M22 Offline continuity | Offline trading › Terminals and sync | /offline/sync |
| UI-OFF-03 | M22 Offline continuity | Offline trading › Sync conflicts | /offline/conflicts |
| UI-DGV-01 | M23 Tenant data governance | Company › Data export | /company/export |
| UI-DGV-02 | M23 Tenant data governance | Company › Privacy and erasure | /company/privacy |
| UI-DGV-03 | M23 Tenant data governance | Platform console › Restores | /platform/restores |
| UI-DGV-04 | M23 Tenant data governance | Platform console › Isolation checks | /platform/isolation |
| UI-DEV-01 | M24 Public API and webhooks | Integrations › API keys | /integrations/keys |
| UI-DEV-02 | M24 Public API and webhooks | Integrations › Webhooks | /integrations/webhooks |

### 14.4 UI and API Mapping

Every functional requirement that has a user interface is mapped to its screens; requirements without a screen are backend-only behaviours (listed in Appendix N). Each screen action invokes the endpoints listed for that screen in Section 14.2, and each endpoint carries the permission code shown in Section 15.

| Screen ID | Functional requirements implemented | Endpoints (count) |
|---|---|---|
| UI-IAM-01 | FR-001, FR-002, FR-149 | 6 |
| UI-IAM-02 | FR-003, FR-004, FR-149 | 7 |
| UI-IAM-03 | FR-005, FR-006 | 6 |
| UI-IAM-04 | FR-007, FR-008 | 7 |
| UI-MNU-01 | FR-009, FR-010, FR-017, FR-018 | 7 |
| UI-MNU-02 | FR-011, FR-012, FR-017 | 6 |
| UI-MNU-03 | FR-013, FR-014 | 6 |
| UI-MNU-04 | FR-015, FR-016 | 6 |
| UI-PRC-01 | FR-019, FR-020 | 6 |
| UI-PRC-02 | FR-021, FR-022 | 7 |
| UI-PRC-03 | FR-023, FR-024 | 6 |
| UI-PRC-04 | FR-025, FR-026, FR-063 | 7 |
| UI-FLR-01 | FR-027, FR-028 | 6 |
| UI-FLR-02 | FR-029, FR-030 | 7 |
| UI-FLR-03 | FR-031, FR-032 | 7 |
| UI-FLR-04 | FR-033, FR-034 | 6 |
| UI-ORD-01 | FR-018, FR-035, FR-036, FR-043, FR-151 | 6 |
| UI-ORD-02 | FR-037, FR-038, FR-044 | 6 |
| UI-ORD-03 | FR-039, FR-040 | 6 |
| UI-ORD-04 | FR-041, FR-042 | 6 |
| UI-ORD-05 | FR-015, FR-016, FR-018, FR-035, FR-036, FR-037, FR-038, FR-043, FR-044, FR-055, FR-056, FR-063, FR-064, FR-151 | 25 |
| UI-KDS-01 | FR-045, FR-046 | 6 |
| UI-KDS-02 | FR-044, FR-047, FR-048, FR-053, FR-054 | 8 |
| UI-KDS-03 | FR-049, FR-050 | 6 |
| UI-KDS-04 | FR-051, FR-052 | 6 |
| UI-KDS-05 | FR-041, FR-042, FR-044, FR-047, FR-048, FR-049, FR-050, FR-053, FR-054 | 20 |
| UI-BIL-01 | FR-055, FR-056, FR-063, FR-064 | 7 |
| UI-BIL-02 | FR-057, FR-058 | 6 |
| UI-BIL-03 | FR-059, FR-060, FR-064 | 7 |
| UI-BIL-04 | FR-061, FR-062 | 7 |
| UI-BIL-05 | FR-043, FR-057, FR-058, FR-059, FR-060, FR-061, FR-062, FR-064, FR-065, FR-066 | 27 |
| UI-PAY-01 | FR-043, FR-065, FR-066 | 7 |
| UI-PAY-02 | FR-067, FR-068 | 4 |
| UI-PAY-03 | FR-069, FR-070 | 8 |
| UI-PAY-04 | FR-071, FR-072 | 6 |
| UI-REC-01 | FR-073, FR-074 | 7 |
| UI-REC-02 | FR-075, FR-076 | 6 |
| UI-REC-03 | FR-077, FR-078 | 7 |
| UI-REC-04 | FR-079, FR-080 | 4 |
| UI-INV-01 | FR-081, FR-082 | 6 |
| UI-INV-02 | FR-083, FR-084 | 7 |
| UI-INV-03 | FR-085, FR-086 | 3 |
| UI-INV-04 | FR-087, FR-088 | 6 |
| UI-INV-05 | FR-081, FR-082, FR-083, FR-084, FR-091, FR-092 | 21 |
| UI-PUR-01 | FR-089, FR-090 | 7 |
| UI-PUR-02 | FR-091, FR-092 | 8 |
| UI-PUR-03 | FR-093, FR-094 | 7 |
| UI-PUR-04 | FR-095, FR-096 | 8 |
| UI-CNT-01 | FR-097, FR-098 | 5 |
| UI-CNT-02 | FR-099, FR-100 | 7 |
| UI-CNT-03 | FR-101, FR-102 | 5 |
| UI-CNT-04 | FR-103, FR-104 | 7 |
| UI-CRM-01 | FR-105, FR-106 | 5 |
| UI-CRM-02 | FR-107, FR-108 | 6 |
| UI-CRM-03 | FR-109, FR-110 | 5 |
| UI-CRM-04 | FR-111, FR-112 | 6 |
| UI-DLV-01 | FR-113, FR-114 | 7 |
| UI-DLV-02 | FR-115, FR-116 | 7 |
| UI-DLV-03 | FR-117, FR-118 | 7 |
| UI-DLV-04 | FR-119, FR-120 | 6 |
| UI-FIN-01 | FR-121, FR-122, FR-194 | 5 |
| UI-FIN-02 | FR-123, FR-124 | 4 |
| UI-FIN-03 | FR-125, FR-126 | 6 |
| UI-FIN-04 | FR-127, FR-128 | 3 |
| UI-FIN-05 | FR-121, FR-122, FR-123, FR-124, FR-125, FR-126, FR-194 | 15 |
| UI-RPT-01 | FR-129, FR-130 | 4 |
| UI-RPT-02 | FR-131, FR-132 | 3 |
| UI-RPT-03 | FR-133, FR-134 | 7 |
| UI-RPT-04 | FR-054, FR-135, FR-136 | 5 |
| UI-AUT-01 | FR-140, FR-168, FR-169, FR-170, FR-171, FR-172, FR-173 | 6 |
| UI-AUT-02 | FR-173 | 1 |
| UI-TEN-01 | FR-139 | 2 |
| UI-TEN-02 | FR-144 | 3 |
| UI-TEN-03 | FR-140, FR-141 | 6 |
| UI-TEN-04 | FR-137, FR-142, FR-143, FR-145, FR-164 | 13 |
| UI-TEN-05 | FR-137, FR-138 | 6 |
| UI-TEN-06 | FR-146 | 4 |
| UI-TEN-07 | FR-146, FR-147 | 3 |
| UI-PLN-01 | FR-147, FR-148 | 12 |
| UI-PLN-02 | FR-154 | 5 |
| UI-PLN-03 | FR-153 | 5 |
| UI-PLN-04 | FR-149, FR-150, FR-151, FR-152 | 3 |
| UI-SUB-01 | FR-154, FR-155, FR-156, FR-159, FR-160, FR-166 | 13 |
| UI-SUB-02 | FR-157, FR-161, FR-167 | 7 |
| UI-SUB-03 | FR-157, FR-158, FR-161, FR-162, FR-164, FR-167 | 14 |
| UI-SUB-04 | FR-165 | 6 |
| UI-SUB-05 | FR-163 | 4 |
| UI-ACC-01 | FR-169, FR-171, FR-176 | 3 |
| UI-ACC-02 | FR-172 | 5 |
| UI-ACC-03 | FR-174 | 4 |
| UI-ACC-04 | FR-175, FR-177 | 10 |
| UI-ACC-05 | FR-170 | 2 |
| UI-ACC-06 | FR-174 | 1 |
| UI-PAD-01 | FR-183 | 2 |
| UI-PAD-02 | FR-179, FR-180, FR-182 | 12 |
| UI-PAD-03 | FR-178 | 6 |
| UI-PAD-04 | FR-185 | 6 |
| UI-PAD-05 | FR-184 | 14 |
| UI-PAD-06 | FR-186 | 4 |
| UI-PAD-07 | FR-179, FR-180, FR-181 | 6 |
| UI-PAD-08 | FR-182 | 5 |
| UI-PAD-09 | FR-184 | 1 |
| UI-OFF-01 | FR-187, FR-190 | 4 |
| UI-OFF-02 | FR-188, FR-189, FR-191, FR-192, FR-194 | 13 |
| UI-OFF-03 | FR-193 | 5 |
| UI-DGV-01 | FR-196 | 5 |
| UI-DGV-02 | FR-197, FR-198, FR-200 | 11 |
| UI-DGV-03 | FR-199 | 6 |
| UI-DGV-04 | FR-195, FR-201 | 2 |
| UI-DEV-01 | FR-202, FR-203 | 5 |
| UI-DEV-02 | FR-204, FR-205 | 10 |

# 15. API Specifications

### 15.1 Contract conventions

- All addresses begin with /api/v1. Paths starting with /platform belong to the control plane and accept only platform tokens on the platform address.
- The tenant comes from the verified session. A tenant ID in a query or body is ignored on the tenant plane and recorded as a security signal.
- Use row_version on commands that change a record. Lists use bounded pages with a stable ID as the last sort field.
- Require an Idempotency-Key for order firing, preparation start, payment, refund, stock posting, receipt, invoice, provisioning and offline upload. Bind it to tenant, operation and content. An identical retry returns the stored result. Changed content returns 409.
- Every failure returns a safe message and a correlation ID. A record of another company always returns 404.
- Standard limit is 300 requests per minute for each API key and a separate limit for each company.

### 15.1.1 Real-time station contract

Each station event carries event ID, outlet, station, ticket reference, source revision, item quantity and preparation text. Each device acknowledges the last durable sequence it displayed. A gap triggers a full station refresh. A later amendment supersedes an unstarted revision, while started items require a reasoned disposition. Discard stale transitions without decrementing inventory again.

### 15.2 M01 Outlet administration Endpoints

| API ID | Method | Endpoint URL | Description | Permission | Request / Response and Status Codes |
|---|---|---|---|---|---|
| API-IAM-001 | GET | /api/v1/outlets | List outlets (paged, filtered, sorted, scoped). | iam.outlets:V | Query: page, page_size, sort, filter, q → 200 Page[OutletListItem]; 401/403/422. |
| API-IAM-002 | POST | /api/v1/outlets | Create outlets (draft for documents). | iam.outlets:C | OutletCreate → 201 OutletRead; 409 DUPLICATE_*, 422. |
| API-IAM-003 | GET | /api/v1/outlets/{id} | Get one outlets with lines and links. | iam.outlets:V | → 200 OutletRead; 404. |
| API-IAM-004 | PATCH | /api/v1/outlets/{id} | Update outlets (draft/editable fields only). | iam.outlets:U | OutletUpdate + row_version → 200; 409 STALE_VERSION/INVALID_STATE, 422. |
| API-IAM-005 | POST | /api/v1/outlets/{id}/activate | Activate action on outlets. | iam.outlets:M | ActivateRequest (row_version, parameters) → 200 OutletRead; 409 INVALID_STATE, 422. |
| API-IAM-006 | GET | /api/v1/outlets/{id}/history | Read-only view "history" of outlets. | iam.outlets:V | Query parameters → 200 HistoryResponse. |
| API-IAM-007 | GET | /api/v1/terminals | List terminals (paged, filtered, sorted, scoped). | iam.terminals:V | Query: page, page_size, sort, filter, q → 200 Page[TerminalListItem]; 401/403/422. |
| API-IAM-008 | POST | /api/v1/terminals | Create terminals (draft for documents). | iam.terminals:C | TerminalCreate → 201 TerminalRead; 409 DUPLICATE_*, 422. |
| API-IAM-009 | GET | /api/v1/terminals/{id} | Get one terminals with lines and links. | iam.terminals:V | → 200 TerminalRead; 404. |
| API-IAM-010 | PATCH | /api/v1/terminals/{id} | Update terminals (draft/editable fields only). | iam.terminals:U | TerminalUpdate + row_version → 200; 409 STALE_VERSION/INVALID_STATE, 422. |
| API-IAM-011 | POST | /api/v1/terminals/{id}/pair | Pair action on terminals. | iam.terminals:M | PairRequest (row_version, parameters) → 200 TerminalRead; 409 INVALID_STATE / PLAN_LIMIT_REACHED, 422. |
| API-IAM-012 | POST | /api/v1/terminals/{id}/revoke | Revoke action on terminals. | iam.terminals:M | RevokeRequest (row_version, reason) → 200 TerminalRead; 409 INVALID_STATE, 422. |
| API-IAM-013 | GET | /api/v1/terminals/{id}/history | Read-only view "history" of terminals. | iam.terminals:V | Query parameters → 200 HistoryResponse. |
| API-IAM-014 | GET | /api/v1/users | List users (paged, filtered, sorted, scoped). | iam.users:V | Query: page, page_size, sort, filter, q → 200 Page[UserListItem]; 401/403/422. |
| API-IAM-015 | POST | /api/v1/users | Create users (draft for documents). | iam.users:C | UserCreate → 201 UserRead; 409 DUPLICATE_*, 422. |
| API-IAM-016 | GET | /api/v1/users/{id} | Get one users with lines and links. | iam.users:V | → 200 UserRead; 404. |
| API-IAM-017 | PATCH | /api/v1/users/{id} | Update users (draft/editable fields only). | iam.users:U | UserUpdate + row_version → 200; 409 STALE_VERSION/INVALID_STATE, 422. |
| API-IAM-018 | POST | /api/v1/users/{id}/disable | Disable action on users. | iam.users:M | DisableRequest (row_version, reason) → 200 UserRead; 409 INVALID_STATE, 422. |
| API-IAM-019 | GET | /api/v1/users/{id}/history | Read-only view "history" of users. | iam.users:V | Query parameters → 200 HistoryResponse. |
| API-IAM-020 | GET | /api/v1/grants | List grants (paged, filtered, sorted, scoped). | iam.grants:V | Query: page, page_size, sort, filter, q → 200 Page[GrantListItem]; 401/403/422. |
| API-IAM-021 | POST | /api/v1/grants | Create grants (draft for documents). | iam.grants:C | GrantCreate → 201 GrantRead; 409 DUPLICATE_*, 422. |
| API-IAM-022 | GET | /api/v1/grants/{id} | Get one grants with lines and links. | iam.grants:V | → 200 GrantRead; 404. |
| API-IAM-023 | PATCH | /api/v1/grants/{id} | Update grants (draft/editable fields only). | iam.grants:U | GrantUpdate + row_version → 200; 409 STALE_VERSION/INVALID_STATE, 422. |
| API-IAM-024 | POST | /api/v1/grants/{id}/assign | Assign action on grants. | iam.grants:M | AssignRequest (row_version, parameters) → 200 GrantRead; 409 INVALID_STATE, 422. |
| API-IAM-025 | POST | /api/v1/grants/{id}/revoke | Revoke action on grants. | iam.grants:M | RevokeRequest (row_version, reason) → 200 GrantRead; 409 INVALID_STATE, 422. |
| API-IAM-026 | GET | /api/v1/grants/{id}/history | Read-only view "history" of grants. | iam.grants:V | Query parameters → 200 HistoryResponse. |
| API-IAM-027 | POST | /api/v1/auth/login | Login action on staff session. | Public (credential challenge) | LoginRequest (row_version, parameters) → 200 AuthRead; 409 INVALID_STATE, 422. |
| API-IAM-028 | POST | /api/v1/auth/challenge | Challenge action on staff session. | Public (credential challenge) | ChallengeRequest (row_version, parameters) → 200 AuthRead; 409 INVALID_STATE, 422. |
| API-IAM-029 | POST | /api/v1/auth/refresh | Refresh action on staff session. | Public (refresh cookie) | RefreshRequest (row_version, parameters) → 200 AuthRead; 409 INVALID_STATE, 422. |
| API-IAM-030 | POST | /api/v1/auth/logout | Logout action on staff session. | Authenticated user (own data) | LogoutRequest (row_version, parameters) → 200 AuthRead; 409 INVALID_STATE, 422. |

### 15.3 M02 Menu and modifiers Endpoints

| API ID | Method | Endpoint URL | Description | Permission | Request / Response and Status Codes |
|---|---|---|---|---|---|
| API-MNU-001 | GET | /api/v1/menu-items | List menu items (paged, filtered, sorted, scoped). | mnu.menu_items:V | Query: page, page_size, sort, filter, q → 200 Page[MenuItemListItem]; 401/403/422. |
| API-MNU-002 | POST | /api/v1/menu-items | Create menu items (draft for documents). | mnu.menu_items:C | MenuItemCreate → 201 MenuItemRead; 409 DUPLICATE_*, 422. |
| API-MNU-003 | GET | /api/v1/menu-items/{id} | Get one menu items with lines and links. | mnu.menu_items:V | → 200 MenuItemRead; 404. |
| API-MNU-004 | PATCH | /api/v1/menu-items/{id} | Update menu items (draft/editable fields only). | mnu.menu_items:U | MenuItemUpdate + row_version → 200; 409 STALE_VERSION/INVALID_STATE, 422. |
| API-MNU-005 | POST | /api/v1/menu-items/{id}/publish | Publish action on menu items. | mnu.menu_items:M | PublishRequest (row_version, parameters) → 200 MenuItemRead; 409 INVALID_STATE, 422. |
| API-MNU-006 | POST | /api/v1/menu-items/{id}/retire | Retire action on menu items. | mnu.menu_items:M | RetireRequest (row_version, parameters) → 200 MenuItemRead; 409 INVALID_STATE, 422. |
| API-MNU-007 | GET | /api/v1/menu-items/{id}/history | Read-only view "history" of menu items. | mnu.menu_items:V | Query parameters → 200 HistoryResponse. |
| API-MNU-008 | GET | /api/v1/variants | List variants (paged, filtered, sorted, scoped). | mnu.variants:V | Query: page, page_size, sort, filter, q → 200 Page[VariantListItem]; 401/403/422. |
| API-MNU-009 | POST | /api/v1/variants | Create variants (draft for documents). | mnu.variants:C | VariantCreate → 201 VariantRead; 409 DUPLICATE_*, 422. |
| API-MNU-010 | GET | /api/v1/variants/{id} | Get one variants with lines and links. | mnu.variants:V | → 200 VariantRead; 404. |
| API-MNU-011 | PATCH | /api/v1/variants/{id} | Update variants (draft/editable fields only). | mnu.variants:U | VariantUpdate + row_version → 200; 409 STALE_VERSION/INVALID_STATE, 422. |
| API-MNU-012 | POST | /api/v1/variants/{id}/activate | Activate action on variants. | mnu.variants:M | ActivateRequest (row_version, parameters) → 200 VariantRead; 409 INVALID_STATE, 422. |
| API-MNU-013 | GET | /api/v1/variants/{id}/history | Read-only view "history" of variants. | mnu.variants:V | Query parameters → 200 HistoryResponse. |
| API-MNU-014 | GET | /api/v1/modifier-groups | List modifier groups (paged, filtered, sorted, scoped). | mnu.modifier_groups:V | Query: page, page_size, sort, filter, q → 200 Page[ModifierGroupListItem]; 401/403/422. |
| API-MNU-015 | POST | /api/v1/modifier-groups | Create modifier groups (draft for documents). | mnu.modifier_groups:C | ModifierGroupCreate → 201 ModifierGroupRead; 409 DUPLICATE_*, 422. |
| API-MNU-016 | GET | /api/v1/modifier-groups/{id} | Get one modifier groups with lines and links. | mnu.modifier_groups:V | → 200 ModifierGroupRead; 404. |
| API-MNU-017 | PATCH | /api/v1/modifier-groups/{id} | Update modifier groups (draft/editable fields only). | mnu.modifier_groups:U | ModifierGroupUpdate + row_version → 200; 409 STALE_VERSION/INVALID_STATE, 422. |
| API-MNU-018 | POST | /api/v1/modifier-groups/{id}/publish | Publish action on modifier groups. | mnu.modifier_groups:M | PublishRequest (row_version, parameters) → 200 ModifierGroupRead; 409 INVALID_STATE, 422. |
| API-MNU-019 | GET | /api/v1/modifier-groups/{id}/history | Read-only view "history" of modifier groups. | mnu.modifier_groups:V | Query parameters → 200 HistoryResponse. |
| API-MNU-020 | GET | /api/v1/options | List options (paged, filtered, sorted, scoped). | mnu.options:V | Query: page, page_size, sort, filter, q → 200 Page[OptionListItem]; 401/403/422. |
| API-MNU-021 | POST | /api/v1/options | Create options (draft for documents). | mnu.options:C | OptionCreate → 201 OptionRead; 409 DUPLICATE_*, 422. |
| API-MNU-022 | GET | /api/v1/options/{id} | Get one options with lines and links. | mnu.options:V | → 200 OptionRead; 404. |
| API-MNU-023 | PATCH | /api/v1/options/{id} | Update options (draft/editable fields only). | mnu.options:U | OptionUpdate + row_version → 200; 409 STALE_VERSION/INVALID_STATE, 422. |
| API-MNU-024 | POST | /api/v1/options/{id}/activate | Activate action on options. | mnu.options:M | ActivateRequest (row_version, parameters) → 200 OptionRead; 409 INVALID_STATE, 422. |
| API-MNU-025 | GET | /api/v1/options/{id}/history | Read-only view "history" of options. | mnu.options:V | Query parameters → 200 HistoryResponse. |

### 15.4 M03 Prices, deals and charges Endpoints

| API ID | Method | Endpoint URL | Description | Permission | Request / Response and Status Codes |
|---|---|---|---|---|---|
| API-PRC-001 | GET | /api/v1/price-books | List price books (paged, filtered, sorted, scoped). | prc.price_books:V | Query: page, page_size, sort, filter, q → 200 Page[PriceBookListItem]; 401/403/422. |
| API-PRC-002 | POST | /api/v1/price-books | Create price books (draft for documents). | prc.price_books:C | PriceBookCreate → 201 PriceBookRead; 409 DUPLICATE_*, 422. |
| API-PRC-003 | GET | /api/v1/price-books/{id} | Get one price books with lines and links. | prc.price_books:V | → 200 PriceBookRead; 404. |
| API-PRC-004 | PATCH | /api/v1/price-books/{id} | Update price books (draft/editable fields only). | prc.price_books:U | PriceBookUpdate + row_version → 200; 409 STALE_VERSION/INVALID_STATE, 422. |
| API-PRC-005 | POST | /api/v1/price-books/{id}/publish | Publish action on price books. | prc.price_books:M | PublishRequest (row_version, parameters) → 200 PriceBookRead; 409 INVALID_STATE, 422. |
| API-PRC-006 | GET | /api/v1/price-books/{id}/history | Read-only view "history" of price books. | prc.price_books:V | Query parameters → 200 HistoryResponse. |
| API-PRC-007 | GET | /api/v1/offers | List offers (paged, filtered, sorted, scoped). | prc.offers:V | Query: page, page_size, sort, filter, q → 200 Page[OfferListItem]; 401/403/422. |
| API-PRC-008 | POST | /api/v1/offers | Create offers (draft for documents). | prc.offers:C | OfferCreate → 201 OfferRead; 409 DUPLICATE_*, 422. |
| API-PRC-009 | GET | /api/v1/offers/{id} | Get one offers with lines and links. | prc.offers:V | → 200 OfferRead; 404. |
| API-PRC-010 | PATCH | /api/v1/offers/{id} | Update offers (draft/editable fields only). | prc.offers:U | OfferUpdate + row_version → 200; 409 STALE_VERSION/INVALID_STATE, 422. |
| API-PRC-011 | POST | /api/v1/offers/{id}/activate | Activate action on offers. | prc.offers:M | ActivateRequest (row_version, parameters) → 200 OfferRead; 409 INVALID_STATE, 422. |
| API-PRC-012 | POST | /api/v1/offers/{id}/pause | Pause action on offers. | prc.offers:M | PauseRequest (row_version, reason) → 200 OfferRead; 409 INVALID_STATE, 422. |
| API-PRC-013 | GET | /api/v1/offers/{id}/history | Read-only view "history" of offers. | prc.offers:V | Query parameters → 200 HistoryResponse. |
| API-PRC-014 | GET | /api/v1/charges | List charges (paged, filtered, sorted, scoped). | prc.charges:V | Query: page, page_size, sort, filter, q → 200 Page[ChargeListItem]; 401/403/422. |
| API-PRC-015 | POST | /api/v1/charges | Create charges (draft for documents). | prc.charges:C | ChargeCreate → 201 ChargeRead; 409 DUPLICATE_*, 422. |
| API-PRC-016 | GET | /api/v1/charges/{id} | Get one charges with lines and links. | prc.charges:V | → 200 ChargeRead; 404. |
| API-PRC-017 | PATCH | /api/v1/charges/{id} | Update charges (draft/editable fields only). | prc.charges:U | ChargeUpdate + row_version → 200; 409 STALE_VERSION/INVALID_STATE, 422. |
| API-PRC-018 | POST | /api/v1/charges/{id}/publish | Publish action on charges. | prc.charges:M | PublishRequest (row_version, parameters) → 200 ChargeRead; 409 INVALID_STATE, 422. |
| API-PRC-019 | GET | /api/v1/charges/{id}/history | Read-only view "history" of charges. | prc.charges:V | Query parameters → 200 HistoryResponse. |
| API-PRC-020 | GET | /api/v1/overrides | List overrides (paged, filtered, sorted, scoped). | prc.overrides:V | Query: page, page_size, sort, filter, q → 200 Page[OverrideListItem]; 401/403/422. |
| API-PRC-021 | POST | /api/v1/overrides | Create overrides (draft for documents). | prc.overrides:C | OverrideCreate → 201 OverrideRead; 409 DUPLICATE_*, 422. |
| API-PRC-022 | GET | /api/v1/overrides/{id} | Get one overrides with lines and links. | prc.overrides:V | → 200 OverrideRead; 404. |
| API-PRC-023 | PATCH | /api/v1/overrides/{id} | Update overrides (draft/editable fields only). | prc.overrides:U | OverrideUpdate + row_version → 200; 409 STALE_VERSION/INVALID_STATE, 422. |
| API-PRC-024 | POST | /api/v1/overrides/{id}/approve | Approve action on overrides. | prc.overrides:M | ApproveRequest (row_version, parameters) → 200 OverrideRead; 409 INVALID_STATE, 422. Idempotency-Key. |
| API-PRC-025 | POST | /api/v1/overrides/{id}/reject | Reject action on overrides. | prc.overrides:M | RejectRequest (row_version, reason) → 200 OverrideRead; 409 INVALID_STATE, 422. |
| API-PRC-026 | GET | /api/v1/overrides/{id}/history | Read-only view "history" of overrides. | prc.overrides:V | Query parameters → 200 HistoryResponse. |

### 15.5 M04 Tables and guest service Endpoints

| API ID | Method | Endpoint URL | Description | Permission | Request / Response and Status Codes |
|---|---|---|---|---|---|
| API-FLR-001 | GET | /api/v1/areas | List areas (paged, filtered, sorted, scoped). | flr.areas:V | Query: page, page_size, sort, filter, q → 200 Page[AreaListItem]; 401/403/422. |
| API-FLR-002 | POST | /api/v1/areas | Create areas (draft for documents). | flr.areas:C | AreaCreate → 201 AreaRead; 409 DUPLICATE_*, 422. |
| API-FLR-003 | GET | /api/v1/areas/{id} | Get one areas with lines and links. | flr.areas:V | → 200 AreaRead; 404. |
| API-FLR-004 | PATCH | /api/v1/areas/{id} | Update areas (draft/editable fields only). | flr.areas:U | AreaUpdate + row_version → 200; 409 STALE_VERSION/INVALID_STATE, 422. |
| API-FLR-005 | POST | /api/v1/areas/{id}/activate | Activate action on areas. | flr.areas:M | ActivateRequest (row_version, parameters) → 200 AreaRead; 409 INVALID_STATE, 422. |
| API-FLR-006 | GET | /api/v1/areas/{id}/history | Read-only view "history" of areas. | flr.areas:V | Query parameters → 200 HistoryResponse. |
| API-FLR-007 | GET | /api/v1/dining-tables | List dining tables (paged, filtered, sorted, scoped). | flr.dining_tables:V | Query: page, page_size, sort, filter, q → 200 Page[DiningTableListItem]; 401/403/422. |
| API-FLR-008 | POST | /api/v1/dining-tables | Create dining tables (draft for documents). | flr.dining_tables:C | DiningTableCreate → 201 DiningTableRead; 409 DUPLICATE_*, 422. |
| API-FLR-009 | GET | /api/v1/dining-tables/{id} | Get one dining tables with lines and links. | flr.dining_tables:V | → 200 DiningTableRead; 404. |
| API-FLR-010 | PATCH | /api/v1/dining-tables/{id} | Update dining tables (draft/editable fields only). | flr.dining_tables:U | DiningTableUpdate + row_version → 200; 409 STALE_VERSION/INVALID_STATE, 422. |
| API-FLR-011 | POST | /api/v1/dining-tables/{id}/seat | Seat action on dining tables. | flr.dining_tables:M | SeatRequest (row_version, parameters) → 200 DiningTableRead; 409 INVALID_STATE, 422. |
| API-FLR-012 | POST | /api/v1/dining-tables/{id}/release | Release the held, reserved or verified record to its next step. | flr.dining_tables:M | ReleaseRequest (row_version, parameters) → 200 DiningTableRead; 409 INVALID_STATE, 422. Idempotency-Key. |
| API-FLR-013 | GET | /api/v1/dining-tables/{id}/history | Read-only view "history" of dining tables. | flr.dining_tables:V | Query parameters → 200 HistoryResponse. |
| API-FLR-014 | GET | /api/v1/table-sessions | List table sessions (paged, filtered, sorted, scoped). | flr.table_sessions:V | Query: page, page_size, sort, filter, q → 200 Page[TableSessionListItem]; 401/403/422. |
| API-FLR-015 | POST | /api/v1/table-sessions | Create table sessions (draft for documents). | flr.table_sessions:C | TableSessionCreate → 201 TableSessionRead; 409 DUPLICATE_*, 422. |
| API-FLR-016 | GET | /api/v1/table-sessions/{id} | Get one table sessions with lines and links. | flr.table_sessions:V | → 200 TableSessionRead; 404. |
| API-FLR-017 | PATCH | /api/v1/table-sessions/{id} | Update table sessions (draft/editable fields only). | flr.table_sessions:U | TableSessionUpdate + row_version → 200; 409 STALE_VERSION/INVALID_STATE, 422. |
| API-FLR-018 | POST | /api/v1/table-sessions/{id}/move | Move action on table sessions. | flr.table_sessions:M | MoveRequest (row_version, parameters) → 200 TableSessionRead; 409 INVALID_STATE, 422. |
| API-FLR-019 | POST | /api/v1/table-sessions/{id}/merge | Merge action on table sessions. | flr.table_sessions:M | MergeRequest (row_version, parameters) → 200 TableSessionRead; 409 INVALID_STATE, 422. |
| API-FLR-020 | GET | /api/v1/table-sessions/{id}/history | Read-only view "history" of table sessions. | flr.table_sessions:V | Query parameters → 200 HistoryResponse. |
| API-FLR-021 | GET | /api/v1/seat-allocations | List seat allocations (paged, filtered, sorted, scoped). | flr.seat_allocations:V | Query: page, page_size, sort, filter, q → 200 Page[SeatAllocationListItem]; 401/403/422. |
| API-FLR-022 | POST | /api/v1/seat-allocations | Create seat allocations (draft for documents). | flr.seat_allocations:C | SeatAllocationCreate → 201 SeatAllocationRead; 409 DUPLICATE_*, 422. |
| API-FLR-023 | GET | /api/v1/seat-allocations/{id} | Get one seat allocations with lines and links. | flr.seat_allocations:V | → 200 SeatAllocationRead; 404. |
| API-FLR-024 | PATCH | /api/v1/seat-allocations/{id} | Update seat allocations (draft/editable fields only). | flr.seat_allocations:U | SeatAllocationUpdate + row_version → 200; 409 STALE_VERSION/INVALID_STATE, 422. |
| API-FLR-025 | POST | /api/v1/seat-allocations/{id}/assign | Assign action on seat allocations. | flr.seat_allocations:M | AssignRequest (row_version, parameters) → 200 SeatAllocationRead; 409 INVALID_STATE, 422. |
| API-FLR-026 | GET | /api/v1/seat-allocations/{id}/history | Read-only view "history" of seat allocations. | flr.seat_allocations:V | Query parameters → 200 HistoryResponse. |

### 15.6 M05 Order entry and fulfillment Endpoints

| API ID | Method | Endpoint URL | Description | Permission | Request / Response and Status Codes |
|---|---|---|---|---|---|
| API-ORD-001 | GET | /api/v1/orders | List orders (paged, filtered, sorted, scoped). | ord.orders:V | Query: page, page_size, sort, filter, q → 200 Page[OrderListItem]; 401/403/422. |
| API-ORD-002 | GET | /api/v1/orders/{id} | Get one orders with lines and links. | ord.orders:V | → 200 OrderRead; 404. |
| API-ORD-003 | POST | /api/v1/orders/{id}/submit | Submit action on orders. | ord.orders:M | SubmitRequest (row_version, parameters) → 200 OrderRead; 409 INVALID_STATE / STALE_VERSION, 422. Idempotency-Key. |
| API-ORD-004 | POST | /api/v1/orders/{id}/cancel | Cancel action on orders. | ord.orders:M | CancelRequest (row_version, reason) → 200 OrderRead; 409 INVALID_STATE, 422. |
| API-ORD-005 | POST | /api/v1/orders/open | Open action on orders. | ord.orders:M | OpenRequest (row_version, parameters) → 200 OrderRead; 409 INVALID_STATE, 422. Idempotency-Key. |
| API-ORD-006 | GET | /api/v1/orders/{id}/history | Read-only view "history" of orders. | ord.orders:V | Query parameters → 200 HistoryResponse. |
| API-ORD-007 | GET | /api/v1/order-lines | List order lines (paged, filtered, sorted, scoped). | ord.order_lines:V | Query: page, page_size, sort, filter, q → 200 Page[OrderLineListItem]; 401/403/422. |
| API-ORD-008 | GET | /api/v1/order-lines/{id} | Get one order lines with lines and links. | ord.order_lines:V | → 200 OrderLineRead; 404. |
| API-ORD-009 | POST | /api/v1/order-lines/{id}/amend | Amend action on order lines. | ord.order_lines:M | AmendRequest (row_version, parameters) → 200 OrderLineRead; 409 INVALID_STATE, 422. |
| API-ORD-010 | POST | /api/v1/order-lines/{id}/void | Void action on order lines. | ord.order_lines:M | VoidRequest (row_version, reason) → 200 OrderLineRead; 409 INVALID_STATE, 422. |
| API-ORD-011 | POST | /api/v1/order-lines/add | Add action on order lines. | ord.order_lines:M | AddRequest (row_version, parameters) → 200 OrderLineRead; 409 INVALID_STATE, 422. |
| API-ORD-012 | GET | /api/v1/order-lines/{id}/history | Read-only view "history" of order lines. | ord.order_lines:V | Query parameters → 200 HistoryResponse. |
| API-ORD-013 | GET | /api/v1/line-options | List line options (paged, filtered, sorted, scoped). | ord.line_options:V | Query: page, page_size, sort, filter, q → 200 Page[LineOptionListItem]; 401/403/422. |
| API-ORD-014 | POST | /api/v1/line-options | Create line options (draft for documents). | ord.line_options:C | LineOptionCreate → 201 LineOptionRead; 409 DUPLICATE_*, 422. |
| API-ORD-015 | GET | /api/v1/line-options/{id} | Get one line options with lines and links. | ord.line_options:V | → 200 LineOptionRead; 404. |
| API-ORD-016 | PATCH | /api/v1/line-options/{id} | Update line options (draft/editable fields only). | ord.line_options:U | LineOptionUpdate + row_version → 200; 409 STALE_VERSION/INVALID_STATE, 422. |
| API-ORD-017 | POST | /api/v1/line-options/{id}/apply | Apply action on line options. | ord.line_options:M | ApplyRequest (row_version, parameters) → 200 LineOptionRead; 409 INVALID_STATE, 422. |
| API-ORD-018 | GET | /api/v1/line-options/{id}/history | Read-only view "history" of line options. | ord.line_options:V | Query parameters → 200 HistoryResponse. |
| API-ORD-019 | GET | /api/v1/handoffs | List handoffs (paged, filtered, sorted, scoped). | ord.handoffs:V | Query: page, page_size, sort, filter, q → 200 Page[HandoffListItem]; 401/403/422. |
| API-ORD-020 | POST | /api/v1/handoffs | Create handoffs (draft for documents). | ord.handoffs:C | HandoffCreate → 201 HandoffRead; 409 DUPLICATE_*, 422. |
| API-ORD-021 | GET | /api/v1/handoffs/{id} | Get one handoffs with lines and links. | ord.handoffs:V | → 200 HandoffRead; 404. |
| API-ORD-022 | PATCH | /api/v1/handoffs/{id} | Update handoffs (draft/editable fields only). | ord.handoffs:U | HandoffUpdate + row_version → 200; 409 STALE_VERSION/INVALID_STATE, 422. |
| API-ORD-023 | POST | /api/v1/handoffs/{id}/complete | Complete action on handoffs. | ord.handoffs:M | CompleteRequest (row_version, parameters) → 200 HandoffRead; 409 INVALID_STATE, 422. Idempotency-Key. |
| API-ORD-024 | GET | /api/v1/handoffs/{id}/history | Read-only view "history" of handoffs. | ord.handoffs:V | Query parameters → 200 HistoryResponse. |

### 15.7 M06 Kitchen and barista display Endpoints

| API ID | Method | Endpoint URL | Description | Permission | Request / Response and Status Codes |
|---|---|---|---|---|---|
| API-KDS-001 | GET | /api/v1/stations | List stations (paged, filtered, sorted, scoped). | kds.stations:V | Query: page, page_size, sort, filter, q → 200 Page[StationListItem]; 401/403/422. |
| API-KDS-002 | POST | /api/v1/stations | Create stations (draft for documents). | kds.stations:C | StationCreate → 201 StationRead; 409 DUPLICATE_*, 422. |
| API-KDS-003 | GET | /api/v1/stations/{id} | Get one stations with lines and links. | kds.stations:V | → 200 StationRead; 404. |
| API-KDS-004 | PATCH | /api/v1/stations/{id} | Update stations (draft/editable fields only). | kds.stations:U | StationUpdate + row_version → 200; 409 STALE_VERSION/INVALID_STATE, 422. |
| API-KDS-005 | POST | /api/v1/stations/{id}/activate | Activate action on stations. | kds.stations:M | ActivateRequest (row_version, parameters) → 200 StationRead; 409 INVALID_STATE, 422. |
| API-KDS-006 | GET | /api/v1/stations/{id}/history | Read-only view "history" of stations. | kds.stations:V | Query parameters → 200 HistoryResponse. |
| API-KDS-007 | GET | /api/v1/tickets | List tickets (paged, filtered, sorted, scoped). | kds.tickets:V | Query: page, page_size, sort, filter, q → 200 Page[TicketListItem]; 401/403/422. |
| API-KDS-008 | POST | /api/v1/tickets | Create tickets (draft for documents). | kds.tickets:C | TicketCreate → 201 TicketRead; 409 DUPLICATE_*, 422. |
| API-KDS-009 | GET | /api/v1/tickets/{id} | Get one tickets with lines and links. | kds.tickets:V | → 200 TicketRead; 404. |
| API-KDS-010 | PATCH | /api/v1/tickets/{id} | Update tickets (draft/editable fields only). | kds.tickets:U | TicketUpdate + row_version → 200; 409 STALE_VERSION/INVALID_STATE, 422. |
| API-KDS-011 | POST | /api/v1/tickets/{id}/acknowledge | Acknowledge action on tickets. | kds.tickets:M | AcknowledgeRequest (row_version, parameters) → 200 TicketRead; 409 INVALID_STATE, 422. |
| API-KDS-012 | POST | /api/v1/tickets/{id}/ready | Ready action on tickets. | kds.tickets:M | ReadyRequest (row_version, parameters) → 200 TicketRead; 409 INVALID_STATE, 422. |
| API-KDS-013 | POST | /api/v1/tickets/start | Start action on tickets. | kds.tickets:M | StartRequest (row_version, parameters) → 200 TicketRead; 409 INVALID_STATE / STALE_VERSION, 422. Idempotency-Key. |
| API-KDS-014 | GET | /api/v1/tickets/{id}/history | Read-only view "history" of tickets. | kds.tickets:V | Query parameters → 200 HistoryResponse. |
| API-KDS-015 | GET | /api/v1/ticket-items | List ticket items (paged, filtered, sorted, scoped). | kds.ticket_items:V | Query: page, page_size, sort, filter, q → 200 Page[TicketItemListItem]; 401/403/422. |
| API-KDS-016 | GET | /api/v1/ticket-items/{id} | Get one ticket items with lines and links. | kds.ticket_items:V | → 200 TicketItemRead; 404. |
| API-KDS-017 | POST | /api/v1/ticket-items/{id}/finish | Finish action on ticket items. | kds.ticket_items:M | FinishRequest (row_version, parameters) → 200 TicketItemRead; 409 INVALID_STATE, 422. |
| API-KDS-018 | POST | /api/v1/ticket-items/{id}/cancel | Cancel action on ticket items. | kds.ticket_items:M | CancelRequest (row_version, reason) → 200 TicketItemRead; 409 INVALID_STATE, 422. |
| API-KDS-019 | POST | /api/v1/ticket-items/start | Start action on ticket items. | kds.ticket_items:M | StartRequest (row_version, parameters) → 200 TicketItemRead; 409 INVALID_STATE / STALE_VERSION, 422. Idempotency-Key. |
| API-KDS-020 | GET | /api/v1/ticket-items/{id}/history | Read-only view "history" of ticket items. | kds.ticket_items:V | Query parameters → 200 HistoryResponse. |
| API-KDS-021 | GET | /api/v1/remakes | List remakes (paged, filtered, sorted, scoped). | kds.remakes:V | Query: page, page_size, sort, filter, q → 200 Page[RemakeListItem]; 401/403/422. |
| API-KDS-022 | POST | /api/v1/remakes | Create remakes (draft for documents). | kds.remakes:C | RemakeCreate → 201 RemakeRead; 409 DUPLICATE_*, 422. |
| API-KDS-023 | GET | /api/v1/remakes/{id} | Get one remakes with lines and links. | kds.remakes:V | → 200 RemakeRead; 404. |
| API-KDS-024 | PATCH | /api/v1/remakes/{id} | Update remakes (draft/editable fields only). | kds.remakes:U | RemakeUpdate + row_version → 200; 409 STALE_VERSION/INVALID_STATE, 422. |
| API-KDS-025 | POST | /api/v1/remakes/{id}/authorize | Authorize action on remakes. | kds.remakes:M | AuthorizeRequest (row_version, parameters) → 200 RemakeRead; 409 INVALID_STATE, 422. Idempotency-Key. |
| API-KDS-026 | GET | /api/v1/remakes/{id}/history | Read-only view "history" of remakes. | kds.remakes:V | Query parameters → 200 HistoryResponse. |

### 15.8 M07 Checks, splitting and receipts Endpoints

| API ID | Method | Endpoint URL | Description | Permission | Request / Response and Status Codes |
|---|---|---|---|---|---|
| API-BIL-001 | GET | /api/v1/checks | List checks (paged, filtered, sorted, scoped). | bil.checks:V | Query: page, page_size, sort, filter, q → 200 Page[CheckListItem]; 401/403/422. |
| API-BIL-002 | POST | /api/v1/checks | Create checks (draft for documents). | bil.checks:C | CheckCreate → 201 CheckRead; 409 DUPLICATE_*, 422. |
| API-BIL-003 | GET | /api/v1/checks/{id} | Get one checks with lines and links. | bil.checks:V | → 200 CheckRead; 404. |
| API-BIL-004 | PATCH | /api/v1/checks/{id} | Update checks (draft/editable fields only). | bil.checks:U | CheckUpdate + row_version → 200; 409 STALE_VERSION/INVALID_STATE, 422. |
| API-BIL-005 | POST | /api/v1/checks/{id}/calculate | Calculate action on checks. | bil.checks:M | CalculateRequest (row_version, parameters) → 200 CheckRead; 409 INVALID_STATE, 422. |
| API-BIL-006 | POST | /api/v1/checks/{id}/close | Close action on checks. | bil.checks:M | CloseRequest (row_version, reason) → 200 CheckRead; 409 INVALID_STATE, 422. Idempotency-Key. |
| API-BIL-007 | GET | /api/v1/checks/{id}/history | Read-only view "history" of checks. | bil.checks:V | Query parameters → 200 HistoryResponse. |
| API-BIL-008 | GET | /api/v1/check-lines | List check lines (paged, filtered, sorted, scoped). | bil.check_lines:V | Query: page, page_size, sort, filter, q → 200 Page[CheckLineListItem]; 401/403/422. |
| API-BIL-009 | POST | /api/v1/check-lines | Create check lines (draft for documents). | bil.check_lines:C | CheckLineCreate → 201 CheckLineRead; 409 DUPLICATE_*, 422. |
| API-BIL-010 | GET | /api/v1/check-lines/{id} | Get one check lines with lines and links. | bil.check_lines:V | → 200 CheckLineRead; 404. |
| API-BIL-011 | PATCH | /api/v1/check-lines/{id} | Update check lines (draft/editable fields only). | bil.check_lines:U | CheckLineUpdate + row_version → 200; 409 STALE_VERSION/INVALID_STATE, 422. |
| API-BIL-012 | POST | /api/v1/check-lines/{id}/allocate | Allocate action on check lines. | bil.check_lines:M | AllocateRequest (row_version, parameters) → 200 CheckLineRead; 409 INVALID_STATE, 422. |
| API-BIL-013 | GET | /api/v1/check-lines/{id}/history | Read-only view "history" of check lines. | bil.check_lines:V | Query parameters → 200 HistoryResponse. |
| API-BIL-014 | GET | /api/v1/splits | List splits (paged, filtered, sorted, scoped). | bil.splits:V | Query: page, page_size, sort, filter, q → 200 Page[SplitListItem]; 401/403/422. |
| API-BIL-015 | POST | /api/v1/splits | Create splits (draft for documents). | bil.splits:C | SplitCreate → 201 SplitRead; 409 DUPLICATE_*, 422. |
| API-BIL-016 | GET | /api/v1/splits/{id} | Get one splits with lines and links. | bil.splits:V | → 200 SplitRead; 404. |
| API-BIL-017 | PATCH | /api/v1/splits/{id} | Update splits (draft/editable fields only). | bil.splits:U | SplitUpdate + row_version → 200; 409 STALE_VERSION/INVALID_STATE, 422. |
| API-BIL-018 | POST | /api/v1/splits/{id}/commit | Commit action on splits. | bil.splits:M | CommitRequest (row_version, parameters) → 200 SplitRead; 409 INVALID_STATE / STALE_VERSION, 422. Idempotency-Key. |
| API-BIL-019 | POST | /api/v1/splits/{id}/reverse | Reverse action on splits. | bil.splits:M | ReverseRequest (row_version, reason) → 200 SplitRead; 409 INVALID_STATE, 422. Idempotency-Key. |
| API-BIL-020 | GET | /api/v1/splits/{id}/history | Read-only view "history" of splits. | bil.splits:V | Query parameters → 200 HistoryResponse. |
| API-BIL-021 | GET | /api/v1/receipts | List receipts (paged, filtered, sorted, scoped). | bil.receipts:V | Query: page, page_size, sort, filter, q → 200 Page[ReceiptListItem]; 401/403/422. |
| API-BIL-022 | POST | /api/v1/receipts | Create receipts (draft for documents). | bil.receipts:C | ReceiptCreate → 201 ReceiptRead; 409 DUPLICATE_*, 422. |
| API-BIL-023 | GET | /api/v1/receipts/{id} | Get one receipts with lines and links. | bil.receipts:V | → 200 ReceiptRead; 404. |
| API-BIL-024 | PATCH | /api/v1/receipts/{id} | Update receipts (draft/editable fields only). | bil.receipts:U | ReceiptUpdate + row_version → 200; 409 STALE_VERSION/INVALID_STATE, 422. |
| API-BIL-025 | POST | /api/v1/receipts/{id}/issue | Issue action on receipts. | bil.receipts:M | IssueRequest (row_version, parameters) → 200 ReceiptRead; 409 INVALID_STATE, 422. Idempotency-Key. |
| API-BIL-026 | POST | /api/v1/receipts/{id}/reprint | Reprint action on receipts. | bil.receipts:M | ReprintRequest (row_version, parameters) → 200 ReceiptRead; 409 INVALID_STATE, 422. |
| API-BIL-027 | GET | /api/v1/receipts/{id}/history | Read-only view "history" of receipts. | bil.receipts:V | Query parameters → 200 HistoryResponse. |

### 15.9 M08 Payments and refunds Endpoints

| API ID | Method | Endpoint URL | Description | Permission | Request / Response and Status Codes |
|---|---|---|---|---|---|
| API-PAY-001 | GET | /api/v1/tenders | List tenders (paged, filtered, sorted, scoped). | pay.tenders:V | Query: page, page_size, sort, filter, q → 200 Page[TenderListItem]; 401/403/422. |
| API-PAY-002 | POST | /api/v1/tenders | Create tenders (draft for documents). | pay.tenders:C | TenderCreate → 201 TenderRead; 409 DUPLICATE_*, 422. |
| API-PAY-003 | GET | /api/v1/tenders/{id} | Get one tenders with lines and links. | pay.tenders:V | → 200 TenderRead; 404. |
| API-PAY-004 | PATCH | /api/v1/tenders/{id} | Update tenders (draft/editable fields only). | pay.tenders:U | TenderUpdate + row_version → 200; 409 STALE_VERSION/INVALID_STATE, 422. |
| API-PAY-005 | POST | /api/v1/tenders/{id}/authorize | Authorize action on tenders. | pay.tenders:M | AuthorizeRequest (row_version, parameters) → 200 TenderRead; 409 INVALID_STATE, 422. Idempotency-Key. |
| API-PAY-006 | POST | /api/v1/tenders/{id}/post | Post action on tenders. | pay.tenders:M | PostRequest (row_version, parameters) → 200 TenderRead; 409 INVALID_STATE / APPROVAL_REQUIRED, 422. Idempotency-Key. |
| API-PAY-007 | GET | /api/v1/tenders/{id}/history | Read-only view "history" of tenders. | pay.tenders:V | Query parameters → 200 HistoryResponse. |
| API-PAY-008 | GET | /api/v1/payment-events | List payment events (paged, filtered, sorted, scoped). | pay.payment_events:V | Query: page, page_size, sort, filter, q → 200 Page[PaymentEventListItem]; 401/403/422. |
| API-PAY-009 | GET | /api/v1/payment-events/{id} | Get one payment events with lines and links. | pay.payment_events:V | → 200 PaymentEventRead; 404. |
| API-PAY-010 | POST | /api/v1/payment-events/{id}/reconcile | Reconcile action on payment events. | pay.payment_events:M | ReconcileRequest (row_version, parameters) → 200 PaymentEventRead; 409 INVALID_STATE, 422. |
| API-PAY-011 | POST | /api/v1/payment-events/ingest | Ingest action on payment events. | pay.payment_events:M | IngestRequest (row_version, parameters) → 200 PaymentEventRead; 409 INVALID_STATE, 422. Idempotency-Key. |
| API-PAY-012 | GET | /api/v1/refunds | List refunds (paged, filtered, sorted, scoped). | pay.refunds:V | Query: page, page_size, sort, filter, q → 200 Page[RefundListItem]; 401/403/422. |
| API-PAY-013 | POST | /api/v1/refunds | Create refunds (draft for documents). | pay.refunds:C | RefundCreate → 201 RefundRead; 409 DUPLICATE_*, 422. |
| API-PAY-014 | GET | /api/v1/refunds/{id} | Get one refunds with lines and links. | pay.refunds:V | → 200 RefundRead; 404. |
| API-PAY-015 | PATCH | /api/v1/refunds/{id} | Update refunds (draft/editable fields only). | pay.refunds:U | RefundUpdate + row_version → 200; 409 STALE_VERSION/INVALID_STATE, 422. |
| API-PAY-016 | POST | /api/v1/refunds/{id}/approve | Approve action on refunds. | pay.refunds:M | ApproveRequest (row_version, parameters) → 200 RefundRead; 409 INVALID_STATE, 422. Idempotency-Key. |
| API-PAY-017 | POST | /api/v1/refunds/{id}/submit | Submit action on refunds. | pay.refunds:M | SubmitRequest (row_version, parameters) → 200 RefundRead; 409 INVALID_STATE / STALE_VERSION, 422. Idempotency-Key. |
| API-PAY-018 | POST | /api/v1/refunds/{id}/reconcile | Reconcile action on refunds. | pay.refunds:M | ReconcileRequest (row_version, parameters) → 200 RefundRead; 409 INVALID_STATE, 422. |
| API-PAY-019 | GET | /api/v1/refunds/{id}/history | Read-only view "history" of refunds. | pay.refunds:V | Query parameters → 200 HistoryResponse. |
| API-PAY-020 | GET | /api/v1/fx-rates | List fx rates (paged, filtered, sorted, scoped). | pay.fx_rates:V | Query: page, page_size, sort, filter, q → 200 Page[FxRateListItem]; 401/403/422. |
| API-PAY-021 | POST | /api/v1/fx-rates | Create fx rates (draft for documents). | pay.fx_rates:C | FxRateCreate → 201 FxRateRead; 409 DUPLICATE_*, 422. |
| API-PAY-022 | GET | /api/v1/fx-rates/{id} | Get one fx rates with lines and links. | pay.fx_rates:V | → 200 FxRateRead; 404. |
| API-PAY-023 | PATCH | /api/v1/fx-rates/{id} | Update fx rates (draft/editable fields only). | pay.fx_rates:U | FxRateUpdate + row_version → 200; 409 STALE_VERSION/INVALID_STATE, 422. |
| API-PAY-024 | POST | /api/v1/fx-rates/{id}/publish | Publish action on fx rates. | pay.fx_rates:M | PublishRequest (row_version, parameters) → 200 FxRateRead; 409 INVALID_STATE, 422. |
| API-PAY-025 | GET | /api/v1/fx-rates/{id}/history | Read-only view "history" of fx rates. | pay.fx_rates:V | Query parameters → 200 HistoryResponse. |

### 15.10 M09 Recipes and batch preparation Endpoints

| API ID | Method | Endpoint URL | Description | Permission | Request / Response and Status Codes |
|---|---|---|---|---|---|
| API-REC-001 | GET | /api/v1/recipes | List recipes (paged, filtered, sorted, scoped). | rec.recipes:V | Query: page, page_size, sort, filter, q → 200 Page[RecipeListItem]; 401/403/422. |
| API-REC-002 | POST | /api/v1/recipes | Create recipes (draft for documents). | rec.recipes:C | RecipeCreate → 201 RecipeRead; 409 DUPLICATE_*, 422. |
| API-REC-003 | GET | /api/v1/recipes/{id} | Get one recipes with lines and links. | rec.recipes:V | → 200 RecipeRead; 404. |
| API-REC-004 | PATCH | /api/v1/recipes/{id} | Update recipes (draft/editable fields only). | rec.recipes:U | RecipeUpdate + row_version → 200; 409 STALE_VERSION/INVALID_STATE, 422. |
| API-REC-005 | POST | /api/v1/recipes/{id}/publish | Publish action on recipes. | rec.recipes:M | PublishRequest (row_version, parameters) → 200 RecipeRead; 409 INVALID_STATE, 422. |
| API-REC-006 | POST | /api/v1/recipes/{id}/retire | Retire action on recipes. | rec.recipes:M | RetireRequest (row_version, parameters) → 200 RecipeRead; 409 INVALID_STATE, 422. |
| API-REC-007 | GET | /api/v1/recipes/{id}/history | Read-only view "history" of recipes. | rec.recipes:V | Query parameters → 200 HistoryResponse. |
| API-REC-008 | GET | /api/v1/components | List components (paged, filtered, sorted, scoped). | rec.components:V | Query: page, page_size, sort, filter, q → 200 Page[ComponentListItem]; 401/403/422. |
| API-REC-009 | POST | /api/v1/components | Create components (draft for documents). | rec.components:C | ComponentCreate → 201 ComponentRead; 409 DUPLICATE_*, 422. |
| API-REC-010 | GET | /api/v1/components/{id} | Get one components with lines and links. | rec.components:V | → 200 ComponentRead; 404. |
| API-REC-011 | PATCH | /api/v1/components/{id} | Update components (draft/editable fields only). | rec.components:U | ComponentUpdate + row_version → 200; 409 STALE_VERSION/INVALID_STATE, 422. |
| API-REC-012 | POST | /api/v1/components/{id}/validate | Validate action on components. | rec.components:M | ValidateRequest (row_version, parameters) → 200 ComponentRead; 409 INVALID_STATE, 422. |
| API-REC-013 | GET | /api/v1/components/{id}/history | Read-only view "history" of components. | rec.components:V | Query parameters → 200 HistoryResponse. |
| API-REC-014 | GET | /api/v1/prep-batches | List prep batches (paged, filtered, sorted, scoped). | rec.prep_batches:V | Query: page, page_size, sort, filter, q → 200 Page[PrepBatcheListItem]; 401/403/422. |
| API-REC-015 | POST | /api/v1/prep-batches | Create prep batches (draft for documents). | rec.prep_batches:C | PrepBatcheCreate → 201 PrepBatcheRead; 409 DUPLICATE_*, 422. |
| API-REC-016 | GET | /api/v1/prep-batches/{id} | Get one prep batches with lines and links. | rec.prep_batches:V | → 200 PrepBatcheRead; 404. |
| API-REC-017 | PATCH | /api/v1/prep-batches/{id} | Update prep batches (draft/editable fields only). | rec.prep_batches:U | PrepBatcheUpdate + row_version → 200; 409 STALE_VERSION/INVALID_STATE, 422. |
| API-REC-018 | POST | /api/v1/prep-batches/{id}/post | Post action on prep batches. | rec.prep_batches:M | PostRequest (row_version, parameters) → 200 PrepBatcheRead; 409 INVALID_STATE / APPROVAL_REQUIRED, 422. Idempotency-Key. |
| API-REC-019 | POST | /api/v1/prep-batches/{id}/reverse | Reverse action on prep batches. | rec.prep_batches:M | ReverseRequest (row_version, reason) → 200 PrepBatcheRead; 409 INVALID_STATE, 422. Idempotency-Key. |
| API-REC-020 | GET | /api/v1/prep-batches/{id}/history | Read-only view "history" of prep batches. | rec.prep_batches:V | Query parameters → 200 HistoryResponse. |
| API-REC-021 | GET | /api/v1/usage-events | List usage events (paged, filtered, sorted, scoped). | rec.usage_events:V | Query: page, page_size, sort, filter, q → 200 Page[UsageEventListItem]; 401/403/422. |
| API-REC-022 | GET | /api/v1/usage-events/{id} | Get one usage events with lines and links. | rec.usage_events:V | → 200 UsageEventRead; 404. |
| API-REC-023 | POST | /api/v1/usage-events/{id}/post | Post action on usage events. | rec.usage_events:M | PostRequest (row_version, parameters) → 200 UsageEventRead; 409 INVALID_STATE / APPROVAL_REQUIRED, 422. Idempotency-Key. |
| API-REC-024 | POST | /api/v1/usage-events/{id}/reverse | Reverse action on usage events. | rec.usage_events:M | ReverseRequest (row_version, reason) → 200 UsageEventRead; 409 INVALID_STATE, 422. Idempotency-Key. |

### 15.11 M10 Ingredients and outlet stock Endpoints

| API ID | Method | Endpoint URL | Description | Permission | Request / Response and Status Codes |
|---|---|---|---|---|---|
| API-INV-001 | GET | /api/v1/ingredients | List ingredients (paged, filtered, sorted, scoped). | inv.ingredients:V | Query: page, page_size, sort, filter, q → 200 Page[IngredientListItem]; 401/403/422. |
| API-INV-002 | POST | /api/v1/ingredients | Create ingredients (draft for documents). | inv.ingredients:C | IngredientCreate → 201 IngredientRead; 409 DUPLICATE_*, 422. |
| API-INV-003 | GET | /api/v1/ingredients/{id} | Get one ingredients with lines and links. | inv.ingredients:V | → 200 IngredientRead; 404. |
| API-INV-004 | PATCH | /api/v1/ingredients/{id} | Update ingredients (draft/editable fields only). | inv.ingredients:U | IngredientUpdate + row_version → 200; 409 STALE_VERSION/INVALID_STATE, 422. |
| API-INV-005 | POST | /api/v1/ingredients/{id}/activate | Activate action on ingredients. | inv.ingredients:M | ActivateRequest (row_version, parameters) → 200 IngredientRead; 409 INVALID_STATE, 422. |
| API-INV-006 | GET | /api/v1/ingredients/{id}/history | Read-only view "history" of ingredients. | inv.ingredients:V | Query parameters → 200 HistoryResponse. |
| API-INV-007 | GET | /api/v1/lots | List lots (paged, filtered, sorted, scoped). | inv.lots:V | Query: page, page_size, sort, filter, q → 200 Page[LotListItem]; 401/403/422. |
| API-INV-008 | POST | /api/v1/lots | Create lots (draft for documents). | inv.lots:C | LotCreate → 201 LotRead; 409 DUPLICATE_*, 422. |
| API-INV-009 | GET | /api/v1/lots/{id} | Get one lots with lines and links. | inv.lots:V | → 200 LotRead; 404. |
| API-INV-010 | PATCH | /api/v1/lots/{id} | Update lots (draft/editable fields only). | inv.lots:U | LotUpdate + row_version → 200; 409 STALE_VERSION/INVALID_STATE, 422. |
| API-INV-011 | POST | /api/v1/lots/{id}/receive | Receive action on lots. | inv.lots:M | ReceiveRequest (row_version, parameters) → 200 LotRead; 409 INVALID_STATE, 422. Idempotency-Key. |
| API-INV-012 | POST | /api/v1/lots/{id}/quarantine | Quarantine action on lots. | inv.lots:M | QuarantineRequest (row_version, parameters) → 200 LotRead; 409 INVALID_STATE, 422. |
| API-INV-013 | GET | /api/v1/lots/{id}/history | Read-only view "history" of lots. | inv.lots:V | Query parameters → 200 HistoryResponse. |
| API-INV-014 | GET | /api/v1/movements | List movements (paged, filtered, sorted, scoped). | inv.movements:V | Query: page, page_size, sort, filter, q → 200 Page[MovementListItem]; 401/403/422. |
| API-INV-015 | GET | /api/v1/movements/{id} | Get one movements with lines and links. | inv.movements:V | → 200 MovementRead; 404. |
| API-INV-016 | POST | /api/v1/movements/{id}/reverse | Reverse action on movements. | inv.movements:M | ReverseRequest (row_version, reason) → 200 MovementRead; 409 INVALID_STATE, 422. Idempotency-Key. |
| API-INV-017 | GET | /api/v1/locations | List locations (paged, filtered, sorted, scoped). | inv.locations:V | Query: page, page_size, sort, filter, q → 200 Page[LocationListItem]; 401/403/422. |
| API-INV-018 | POST | /api/v1/locations | Create locations (draft for documents). | inv.locations:C | LocationCreate → 201 LocationRead; 409 DUPLICATE_*, 422. |
| API-INV-019 | GET | /api/v1/locations/{id} | Get one locations with lines and links. | inv.locations:V | → 200 LocationRead; 404. |
| API-INV-020 | PATCH | /api/v1/locations/{id} | Update locations (draft/editable fields only). | inv.locations:U | LocationUpdate + row_version → 200; 409 STALE_VERSION/INVALID_STATE, 422. |
| API-INV-021 | POST | /api/v1/locations/{id}/activate | Activate action on locations. | inv.locations:M | ActivateRequest (row_version, parameters) → 200 LocationRead; 409 INVALID_STATE, 422. |
| API-INV-022 | GET | /api/v1/locations/{id}/history | Read-only view "history" of locations. | inv.locations:V | Query parameters → 200 HistoryResponse. |

### 15.12 M11 Purchasing and branch transfers Endpoints

| API ID | Method | Endpoint URL | Description | Permission | Request / Response and Status Codes |
|---|---|---|---|---|---|
| API-PUR-001 | GET | /api/v1/suppliers | List suppliers (paged, filtered, sorted, scoped). | pur.suppliers:V | Query: page, page_size, sort, filter, q → 200 Page[SupplierListItem]; 401/403/422. |
| API-PUR-002 | POST | /api/v1/suppliers | Create suppliers (draft for documents). | pur.suppliers:C | SupplierCreate → 201 SupplierRead; 409 DUPLICATE_*, 422. |
| API-PUR-003 | GET | /api/v1/suppliers/{id} | Get one suppliers with lines and links. | pur.suppliers:V | → 200 SupplierRead; 404. |
| API-PUR-004 | PATCH | /api/v1/suppliers/{id} | Update suppliers (draft/editable fields only). | pur.suppliers:U | SupplierUpdate + row_version → 200; 409 STALE_VERSION/INVALID_STATE, 422. |
| API-PUR-005 | POST | /api/v1/suppliers/{id}/approve | Approve action on suppliers. | pur.suppliers:M | ApproveRequest (row_version, parameters) → 200 SupplierRead; 409 INVALID_STATE, 422. Idempotency-Key. |
| API-PUR-006 | POST | /api/v1/suppliers/{id}/suspend | Suspend with reason. A tenant suspension waits for the next trading cutoff. | pur.suppliers:M | SuspendRequest (row_version, reason) → 200 SupplierRead; 409 INVALID_STATE, 422. Idempotency-Key. |
| API-PUR-007 | GET | /api/v1/suppliers/{id}/history | Read-only view "history" of suppliers. | pur.suppliers:V | Query parameters → 200 HistoryResponse. |
| API-PUR-008 | GET | /api/v1/purchase-orders | List purchase orders (paged, filtered, sorted, scoped). | pur.purchase_orders:V | Query: page, page_size, sort, filter, q → 200 Page[PurchaseOrderListItem]; 401/403/422. |
| API-PUR-009 | POST | /api/v1/purchase-orders | Create purchase orders (draft for documents). | pur.purchase_orders:C | PurchaseOrderCreate → 201 PurchaseOrderRead; 409 DUPLICATE_*, 422. |
| API-PUR-010 | GET | /api/v1/purchase-orders/{id} | Get one purchase orders with lines and links. | pur.purchase_orders:V | → 200 PurchaseOrderRead; 404. |
| API-PUR-011 | PATCH | /api/v1/purchase-orders/{id} | Update purchase orders (draft/editable fields only). | pur.purchase_orders:U | PurchaseOrderUpdate + row_version → 200; 409 STALE_VERSION/INVALID_STATE, 422. |
| API-PUR-012 | POST | /api/v1/purchase-orders/{id}/submit | Submit action on purchase orders. | pur.purchase_orders:M | SubmitRequest (row_version, parameters) → 200 PurchaseOrderRead; 409 INVALID_STATE / STALE_VERSION, 422. Idempotency-Key. |
| API-PUR-013 | POST | /api/v1/purchase-orders/{id}/approve | Approve action on purchase orders. | pur.purchase_orders:M | ApproveRequest (row_version, parameters) → 200 PurchaseOrderRead; 409 INVALID_STATE, 422. Idempotency-Key. |
| API-PUR-014 | POST | /api/v1/purchase-orders/{id}/close | Close action on purchase orders. | pur.purchase_orders:M | CloseRequest (row_version, reason) → 200 PurchaseOrderRead; 409 INVALID_STATE, 422. Idempotency-Key. |
| API-PUR-015 | GET | /api/v1/purchase-orders/{id}/history | Read-only view "history" of purchase orders. | pur.purchase_orders:V | Query parameters → 200 HistoryResponse. |
| API-PUR-016 | GET | /api/v1/goods-receipts | List goods receipts (paged, filtered, sorted, scoped). | pur.goods_receipts:V | Query: page, page_size, sort, filter, q → 200 Page[GoodsReceiptListItem]; 401/403/422. |
| API-PUR-017 | POST | /api/v1/goods-receipts | Create goods receipts (draft for documents). | pur.goods_receipts:C | GoodsReceiptCreate → 201 GoodsReceiptRead; 409 DUPLICATE_*, 422. |
| API-PUR-018 | GET | /api/v1/goods-receipts/{id} | Get one goods receipts with lines and links. | pur.goods_receipts:V | → 200 GoodsReceiptRead; 404. |
| API-PUR-019 | PATCH | /api/v1/goods-receipts/{id} | Update goods receipts (draft/editable fields only). | pur.goods_receipts:U | GoodsReceiptUpdate + row_version → 200; 409 STALE_VERSION/INVALID_STATE, 422. |
| API-PUR-020 | POST | /api/v1/goods-receipts/{id}/post | Post action on goods receipts. | pur.goods_receipts:M | PostRequest (row_version, parameters) → 200 GoodsReceiptRead; 409 INVALID_STATE / APPROVAL_REQUIRED, 422. Idempotency-Key. |
| API-PUR-021 | POST | /api/v1/goods-receipts/{id}/reverse | Reverse action on goods receipts. | pur.goods_receipts:M | ReverseRequest (row_version, reason) → 200 GoodsReceiptRead; 409 INVALID_STATE, 422. Idempotency-Key. |
| API-PUR-022 | GET | /api/v1/goods-receipts/{id}/history | Read-only view "history" of goods receipts. | pur.goods_receipts:V | Query parameters → 200 HistoryResponse. |
| API-PUR-023 | GET | /api/v1/transfers | List transfers (paged, filtered, sorted, scoped). | pur.transfers:V | Query: page, page_size, sort, filter, q → 200 Page[TransferListItem]; 401/403/422. |
| API-PUR-024 | POST | /api/v1/transfers | Create transfers (draft for documents). | pur.transfers:C | TransferCreate → 201 TransferRead; 409 DUPLICATE_*, 422. |
| API-PUR-025 | GET | /api/v1/transfers/{id} | Get one transfers with lines and links. | pur.transfers:V | → 200 TransferRead; 404. |
| API-PUR-026 | PATCH | /api/v1/transfers/{id} | Update transfers (draft/editable fields only). | pur.transfers:U | TransferUpdate + row_version → 200; 409 STALE_VERSION/INVALID_STATE, 422. |
| API-PUR-027 | POST | /api/v1/transfers/{id}/dispatch | Dispatch action on transfers. | pur.transfers:M | DispatchRequest (row_version, parameters) → 200 TransferRead; 409 INVALID_STATE / APPROVAL_REQUIRED, 422. Idempotency-Key. |
| API-PUR-028 | POST | /api/v1/transfers/{id}/receive | Receive action on transfers. | pur.transfers:M | ReceiveRequest (row_version, parameters) → 200 TransferRead; 409 INVALID_STATE, 422. Idempotency-Key. |
| API-PUR-029 | POST | /api/v1/transfers/{id}/dispute | Dispute action on transfers. | pur.transfers:M | DisputeRequest (row_version, reason) → 200 TransferRead; 409 INVALID_STATE, 422. |
| API-PUR-030 | GET | /api/v1/transfers/{id}/history | Read-only view "history" of transfers. | pur.transfers:V | Query parameters → 200 HistoryResponse. |

### 15.13 M12 Waste and stock counts Endpoints

| API ID | Method | Endpoint URL | Description | Permission | Request / Response and Status Codes |
|---|---|---|---|---|---|
| API-CNT-001 | GET | /api/v1/waste | List waste (paged, filtered, sorted, scoped). | cnt.waste:V | Query: page, page_size, sort, filter, q → 200 Page[WasteListItem]; 401/403/422. |
| API-CNT-002 | GET | /api/v1/waste/{id} | Get one waste with lines and links. | cnt.waste:V | → 200 WasteRead; 404. |
| API-CNT-003 | POST | /api/v1/waste/{id}/approve | Approve action on waste. | cnt.waste:M | ApproveRequest (row_version, parameters) → 200 WasteRead; 409 INVALID_STATE, 422. Idempotency-Key. |
| API-CNT-004 | POST | /api/v1/waste/record | Record action on waste. | cnt.waste:M | RecordRequest (row_version, parameters) → 200 WasteRead; 409 INVALID_STATE, 422. Idempotency-Key. |
| API-CNT-005 | GET | /api/v1/waste/{id}/history | Read-only view "history" of waste. | cnt.waste:V | Query parameters → 200 HistoryResponse. |
| API-CNT-006 | GET | /api/v1/counts | List counts (paged, filtered, sorted, scoped). | cnt.counts:V | Query: page, page_size, sort, filter, q → 200 Page[CountListItem]; 401/403/422. |
| API-CNT-007 | POST | /api/v1/counts | Create counts (draft for documents). | cnt.counts:C | CountCreate → 201 CountRead; 409 DUPLICATE_*, 422. |
| API-CNT-008 | GET | /api/v1/counts/{id} | Get one counts with lines and links. | cnt.counts:V | → 200 CountRead; 404. |
| API-CNT-009 | PATCH | /api/v1/counts/{id} | Update counts (draft/editable fields only). | cnt.counts:U | CountUpdate + row_version → 200; 409 STALE_VERSION/INVALID_STATE, 422. |
| API-CNT-010 | POST | /api/v1/counts/{id}/freeze | Freeze action on counts. | cnt.counts:M | FreezeRequest (row_version, parameters) → 200 CountRead; 409 INVALID_STATE, 422. |
| API-CNT-011 | POST | /api/v1/counts/{id}/close | Close action on counts. | cnt.counts:M | CloseRequest (row_version, reason) → 200 CountRead; 409 INVALID_STATE, 422. Idempotency-Key. |
| API-CNT-012 | GET | /api/v1/counts/{id}/history | Read-only view "history" of counts. | cnt.counts:V | Query parameters → 200 HistoryResponse. |
| API-CNT-013 | GET | /api/v1/count-lines | List count lines (paged, filtered, sorted, scoped). | cnt.count_lines:V | Query: page, page_size, sort, filter, q → 200 Page[CountLineListItem]; 401/403/422. |
| API-CNT-014 | GET | /api/v1/count-lines/{id} | Get one count lines with lines and links. | cnt.count_lines:V | → 200 CountLineRead; 404. |
| API-CNT-015 | POST | /api/v1/count-lines/{id}/recount | Recount action on count lines. | cnt.count_lines:M | RecountRequest (row_version, parameters) → 200 CountLineRead; 409 INVALID_STATE, 422. |
| API-CNT-016 | POST | /api/v1/count-lines/record | Record action on count lines. | cnt.count_lines:M | RecordRequest (row_version, parameters) → 200 CountLineRead; 409 INVALID_STATE, 422. Idempotency-Key. |
| API-CNT-017 | GET | /api/v1/count-lines/{id}/history | Read-only view "history" of count lines. | cnt.count_lines:V | Query parameters → 200 HistoryResponse. |
| API-CNT-018 | GET | /api/v1/adjustments | List adjustments (paged, filtered, sorted, scoped). | cnt.adjustments:V | Query: page, page_size, sort, filter, q → 200 Page[AdjustmentListItem]; 401/403/422. |
| API-CNT-019 | POST | /api/v1/adjustments | Create adjustments (draft for documents). | cnt.adjustments:C | AdjustmentCreate → 201 AdjustmentRead; 409 DUPLICATE_*, 422. |
| API-CNT-020 | GET | /api/v1/adjustments/{id} | Get one adjustments with lines and links. | cnt.adjustments:V | → 200 AdjustmentRead; 404. |
| API-CNT-021 | PATCH | /api/v1/adjustments/{id} | Update adjustments (draft/editable fields only). | cnt.adjustments:U | AdjustmentUpdate + row_version → 200; 409 STALE_VERSION/INVALID_STATE, 422. |
| API-CNT-022 | POST | /api/v1/adjustments/{id}/approve | Approve action on adjustments. | cnt.adjustments:M | ApproveRequest (row_version, parameters) → 200 AdjustmentRead; 409 INVALID_STATE, 422. Idempotency-Key. |
| API-CNT-023 | POST | /api/v1/adjustments/{id}/post | Post action on adjustments. | cnt.adjustments:M | PostRequest (row_version, parameters) → 200 AdjustmentRead; 409 INVALID_STATE / APPROVAL_REQUIRED, 422. Idempotency-Key. |
| API-CNT-024 | GET | /api/v1/adjustments/{id}/history | Read-only view "history" of adjustments. | cnt.adjustments:V | Query parameters → 200 HistoryResponse. |

### 15.14 M13 Customers and loyalty Endpoints

| API ID | Method | Endpoint URL | Description | Permission | Request / Response and Status Codes |
|---|---|---|---|---|---|
| API-CRM-001 | GET | /api/v1/customers | List customers (paged, filtered, sorted, scoped). | crm.customers:V | Query: page, page_size, sort, filter, q → 200 Page[CustomerListItem]; 401/403/422. |
| API-CRM-002 | GET | /api/v1/customers/{id} | Get one customers with lines and links. | crm.customers:V | → 200 CustomerRead; 404. |
| API-CRM-003 | POST | /api/v1/customers/{id}/merge | Merge action on customers. | crm.customers:M | MergeRequest (row_version, parameters) → 200 CustomerRead; 409 INVALID_STATE, 422. |
| API-CRM-004 | POST | /api/v1/customers/register | Submit the request and record the accepted terms or enrolment choice. | crm.customers:M | RegisterRequest (row_version, parameters) → 200 CustomerRead; 409 INVALID_STATE, 422. Idempotency-Key. |
| API-CRM-005 | GET | /api/v1/customers/{id}/history | Read-only view "history" of customers. | crm.customers:V | Query parameters → 200 HistoryResponse. |
| API-CRM-006 | GET | /api/v1/loyalty-rules | List loyalty rules (paged, filtered, sorted, scoped). | crm.loyalty_rules:V | Query: page, page_size, sort, filter, q → 200 Page[LoyaltyRuleListItem]; 401/403/422. |
| API-CRM-007 | POST | /api/v1/loyalty-rules | Create loyalty rules (draft for documents). | crm.loyalty_rules:C | LoyaltyRuleCreate → 201 LoyaltyRuleRead; 409 DUPLICATE_*, 422. |
| API-CRM-008 | GET | /api/v1/loyalty-rules/{id} | Get one loyalty rules with lines and links. | crm.loyalty_rules:V | → 200 LoyaltyRuleRead; 404. |
| API-CRM-009 | PATCH | /api/v1/loyalty-rules/{id} | Update loyalty rules (draft/editable fields only). | crm.loyalty_rules:U | LoyaltyRuleUpdate + row_version → 200; 409 STALE_VERSION/INVALID_STATE, 422. |
| API-CRM-010 | POST | /api/v1/loyalty-rules/{id}/publish | Publish action on loyalty rules. | crm.loyalty_rules:M | PublishRequest (row_version, parameters) → 200 LoyaltyRuleRead; 409 INVALID_STATE, 422. |
| API-CRM-011 | GET | /api/v1/loyalty-rules/{id}/history | Read-only view "history" of loyalty rules. | crm.loyalty_rules:V | Query parameters → 200 HistoryResponse. |
| API-CRM-012 | GET | /api/v1/point-events | List point events (paged, filtered, sorted, scoped). | crm.point_events:V | Query: page, page_size, sort, filter, q → 200 Page[PointEventListItem]; 401/403/422. |
| API-CRM-013 | GET | /api/v1/point-events/{id} | Get one point events with lines and links. | crm.point_events:V | → 200 PointEventRead; 404. |
| API-CRM-014 | POST | /api/v1/point-events/{id}/award | Award action on point events. | crm.point_events:M | AwardRequest (row_version, parameters) → 200 PointEventRead; 409 INVALID_STATE, 422. Idempotency-Key. |
| API-CRM-015 | POST | /api/v1/point-events/{id}/redeem | Redeem action on point events. | crm.point_events:M | RedeemRequest (row_version, parameters) → 200 PointEventRead; 409 INVALID_STATE, 422. Idempotency-Key. |
| API-CRM-016 | POST | /api/v1/point-events/{id}/reverse | Reverse action on point events. | crm.point_events:M | ReverseRequest (row_version, reason) → 200 PointEventRead; 409 INVALID_STATE, 422. Idempotency-Key. |
| API-CRM-017 | GET | /api/v1/consents | List consents (paged, filtered, sorted, scoped). | crm.consents:V | Query: page, page_size, sort, filter, q → 200 Page[ConsentListItem]; 401/403/422. |
| API-CRM-018 | POST | /api/v1/consents | Create consents (draft for documents). | crm.consents:C | ConsentCreate → 201 ConsentRead; 409 DUPLICATE_*, 422. |
| API-CRM-019 | GET | /api/v1/consents/{id} | Get one consents with lines and links. | crm.consents:V | → 200 ConsentRead; 404. |
| API-CRM-020 | PATCH | /api/v1/consents/{id} | Update consents (draft/editable fields only). | crm.consents:U | ConsentUpdate + row_version → 200; 409 STALE_VERSION/INVALID_STATE, 422. |
| API-CRM-021 | POST | /api/v1/consents/{id}/withdraw | Withdraw action on consents. | crm.consents:M | WithdrawRequest (row_version, parameters) → 200 ConsentRead; 409 INVALID_STATE, 422. |
| API-CRM-022 | GET | /api/v1/consents/{id}/history | Read-only view "history" of consents. | crm.consents:V | Query parameters → 200 HistoryResponse. |

### 15.15 M14 Pickup and delivery Endpoints

| API ID | Method | Endpoint URL | Description | Permission | Request / Response and Status Codes |
|---|---|---|---|---|---|
| API-DLV-001 | GET | /api/v1/channel-orders | List channel orders (paged, filtered, sorted, scoped). | dlv.channel_orders:V | Query: page, page_size, sort, filter, q → 200 Page[ChannelOrderListItem]; 401/403/422. |
| API-DLV-002 | POST | /api/v1/channel-orders | Create channel orders (draft for documents). | dlv.channel_orders:C | ChannelOrderCreate → 201 ChannelOrderRead; 409 DUPLICATE_*, 422. |
| API-DLV-003 | GET | /api/v1/channel-orders/{id} | Get one channel orders with lines and links. | dlv.channel_orders:V | → 200 ChannelOrderRead; 404. |
| API-DLV-004 | PATCH | /api/v1/channel-orders/{id} | Update channel orders (draft/editable fields only). | dlv.channel_orders:U | ChannelOrderUpdate + row_version → 200; 409 STALE_VERSION/INVALID_STATE, 422. |
| API-DLV-005 | POST | /api/v1/channel-orders/{id}/accept | Accept action on channel orders. | dlv.channel_orders:M | AcceptRequest (row_version, parameters) → 200 ChannelOrderRead; 409 INVALID_STATE, 422. Idempotency-Key. |
| API-DLV-006 | POST | /api/v1/channel-orders/{id}/reject | Reject action on channel orders. | dlv.channel_orders:M | RejectRequest (row_version, reason) → 200 ChannelOrderRead; 409 INVALID_STATE, 422. |
| API-DLV-007 | GET | /api/v1/channel-orders/{id}/history | Read-only view "history" of channel orders. | dlv.channel_orders:V | Query parameters → 200 HistoryResponse. |
| API-DLV-008 | GET | /api/v1/pickup-queue | List pickup queue (paged, filtered, sorted, scoped). | dlv.pickup_queue:V | Query: page, page_size, sort, filter, q → 200 Page[PickupQueueListItem]; 401/403/422. |
| API-DLV-009 | POST | /api/v1/pickup-queue | Create pickup queue (draft for documents). | dlv.pickup_queue:C | PickupQueueCreate → 201 PickupQueueRead; 409 DUPLICATE_*, 422. |
| API-DLV-010 | GET | /api/v1/pickup-queue/{id} | Get one pickup queue with lines and links. | dlv.pickup_queue:V | → 200 PickupQueueRead; 404. |
| API-DLV-011 | PATCH | /api/v1/pickup-queue/{id} | Update pickup queue (draft/editable fields only). | dlv.pickup_queue:U | PickupQueueUpdate + row_version → 200; 409 STALE_VERSION/INVALID_STATE, 422. |
| API-DLV-012 | POST | /api/v1/pickup-queue/{id}/announce | Announce action on pickup queue. | dlv.pickup_queue:M | AnnounceRequest (row_version, parameters) → 200 PickupQueueRead; 409 INVALID_STATE, 422. |
| API-DLV-013 | POST | /api/v1/pickup-queue/{id}/collect | Collect action on pickup queue. | dlv.pickup_queue:M | CollectRequest (row_version, parameters) → 200 PickupQueueRead; 409 INVALID_STATE, 422. |
| API-DLV-014 | GET | /api/v1/pickup-queue/{id}/history | Read-only view "history" of pickup queue. | dlv.pickup_queue:V | Query parameters → 200 HistoryResponse. |
| API-DLV-015 | GET | /api/v1/dispatches | List dispatches (paged, filtered, sorted, scoped). | dlv.dispatches:V | Query: page, page_size, sort, filter, q → 200 Page[DispatcheListItem]; 401/403/422. |
| API-DLV-016 | POST | /api/v1/dispatches | Create dispatches (draft for documents). | dlv.dispatches:C | DispatcheCreate → 201 DispatcheRead; 409 DUPLICATE_*, 422. |
| API-DLV-017 | GET | /api/v1/dispatches/{id} | Get one dispatches with lines and links. | dlv.dispatches:V | → 200 DispatcheRead; 404. |
| API-DLV-018 | PATCH | /api/v1/dispatches/{id} | Update dispatches (draft/editable fields only). | dlv.dispatches:U | DispatcheUpdate + row_version → 200; 409 STALE_VERSION/INVALID_STATE, 422. |
| API-DLV-019 | POST | /api/v1/dispatches/{id}/release | Release the held, reserved or verified record to its next step. | dlv.dispatches:M | ReleaseRequest (row_version, parameters) → 200 DispatcheRead; 409 INVALID_STATE, 422. Idempotency-Key. |
| API-DLV-020 | POST | /api/v1/dispatches/{id}/complete | Complete action on dispatches. | dlv.dispatches:M | CompleteRequest (row_version, parameters) → 200 DispatcheRead; 409 INVALID_STATE, 422. Idempotency-Key. |
| API-DLV-021 | GET | /api/v1/dispatches/{id}/history | Read-only view "history" of dispatches. | dlv.dispatches:V | Query parameters → 200 HistoryResponse. |
| API-DLV-022 | GET | /api/v1/partner-settlements | List partner settlements (paged, filtered, sorted, scoped). | dlv.partner_settlements:V | Query: page, page_size, sort, filter, q → 200 Page[PartnerSettlementListItem]; 401/403/422. |
| API-DLV-023 | POST | /api/v1/partner-settlements | Create partner settlements (draft for documents). | dlv.partner_settlements:C | PartnerSettlementCreate → 201 PartnerSettlementRead; 409 DUPLICATE_*, 422. |
| API-DLV-024 | GET | /api/v1/partner-settlements/{id} | Get one partner settlements with lines and links. | dlv.partner_settlements:V | → 200 PartnerSettlementRead; 404. |
| API-DLV-025 | PATCH | /api/v1/partner-settlements/{id} | Update partner settlements (draft/editable fields only). | dlv.partner_settlements:U | PartnerSettlementUpdate + row_version → 200; 409 STALE_VERSION/INVALID_STATE, 422. |
| API-DLV-026 | POST | /api/v1/partner-settlements/{id}/reconcile | Reconcile action on partner settlements. | dlv.partner_settlements:M | ReconcileRequest (row_version, parameters) → 200 PartnerSettlementRead; 409 INVALID_STATE, 422. |
| API-DLV-027 | GET | /api/v1/partner-settlements/{id}/history | Read-only view "history" of partner settlements. | dlv.partner_settlements:V | Query parameters → 200 HistoryResponse. |

### 15.16 M15 Shift close and accounting Endpoints

| API ID | Method | Endpoint URL | Description | Permission | Request / Response and Status Codes |
|---|---|---|---|---|---|
| API-FIN-001 | GET | /api/v1/shifts | List shifts (paged, filtered, sorted, scoped). | fin.shifts:V | Query: page, page_size, sort, filter, q → 200 Page[ShiftListItem]; 401/403/422. |
| API-FIN-002 | GET | /api/v1/shifts/{id} | Get one shifts with lines and links. | fin.shifts:V | → 200 ShiftRead; 404. |
| API-FIN-003 | POST | /api/v1/shifts/{id}/close | Close action on shifts. | fin.shifts:M | CloseRequest (row_version, reason) → 200 ShiftRead; 409 INVALID_STATE, 422. Idempotency-Key. |
| API-FIN-004 | POST | /api/v1/shifts/start | Start action on shifts. | fin.shifts:M | StartRequest (row_version, parameters) → 200 ShiftRead; 409 INVALID_STATE / STALE_VERSION, 422. Idempotency-Key. |
| API-FIN-005 | GET | /api/v1/shifts/{id}/history | Read-only view "history" of shifts. | fin.shifts:V | Query parameters → 200 HistoryResponse. |
| API-FIN-006 | GET | /api/v1/cash-entries | List cash entries (paged, filtered, sorted, scoped). | fin.cash_entries:V | Query: page, page_size, sort, filter, q → 200 Page[CashEntrieListItem]; 401/403/422. |
| API-FIN-007 | GET | /api/v1/cash-entries/{id} | Get one cash entries with lines and links. | fin.cash_entries:V | → 200 CashEntrieRead; 404. |
| API-FIN-008 | POST | /api/v1/cash-entries/{id}/reverse | Reverse action on cash entries. | fin.cash_entries:M | ReverseRequest (row_version, reason) → 200 CashEntrieRead; 409 INVALID_STATE, 422. Idempotency-Key. |
| API-FIN-009 | POST | /api/v1/cash-entries/record | Record action on cash entries. | fin.cash_entries:M | RecordRequest (row_version, parameters) → 200 CashEntrieRead; 409 INVALID_STATE, 422. Idempotency-Key. |
| API-FIN-010 | GET | /api/v1/closings | List closings (paged, filtered, sorted, scoped). | fin.closings:V | Query: page, page_size, sort, filter, q → 200 Page[ClosingListItem]; 401/403/422. |
| API-FIN-011 | POST | /api/v1/closings | Create closings (draft for documents). | fin.closings:C | ClosingCreate → 201 ClosingRead; 409 DUPLICATE_*, 422. |
| API-FIN-012 | GET | /api/v1/closings/{id} | Get one closings with lines and links. | fin.closings:V | → 200 ClosingRead; 404. |
| API-FIN-013 | PATCH | /api/v1/closings/{id} | Update closings (draft/editable fields only). | fin.closings:U | ClosingUpdate + row_version → 200; 409 STALE_VERSION/INVALID_STATE, 422. |
| API-FIN-014 | POST | /api/v1/closings/{id}/review | Review action on closings. | fin.closings:M | ReviewRequest (row_version, parameters) → 200 ClosingRead; 409 INVALID_STATE, 422. |
| API-FIN-015 | GET | /api/v1/closings/{id}/history | Read-only view "history" of closings. | fin.closings:V | Query parameters → 200 HistoryResponse. |
| API-FIN-016 | GET | /api/v1/journals | List journals (paged, filtered, sorted, scoped). | fin.journals:V | Query: page, page_size, sort, filter, q → 200 Page[JournalListItem]; 401/403/422. |
| API-FIN-017 | GET | /api/v1/journals/{id} | Get one journals with lines and links. | fin.journals:V | → 200 JournalRead; 404. |
| API-FIN-018 | POST | /api/v1/journals/{id}/export | Export action on journals. | fin.journals:M | ExportRequest (row_version, parameters) → 200 JournalRead / 202 job; 409 INVALID_STATE, 422. |

### 15.17 M16 Reporting and audit Endpoints

| API ID | Method | Endpoint URL | Description | Permission | Request / Response and Status Codes |
|---|---|---|---|---|---|
| API-RPT-001 | GET | /api/v1/report-runs | List report runs (paged, filtered, sorted, scoped). | rpt.report_runs:V | Query: page, page_size, sort, filter, q → 200 Page[ReportRunListItem]; 401/403/422. |
| API-RPT-002 | GET | /api/v1/report-runs/{id} | Get one report runs with lines and links. | rpt.report_runs:V | → 200 ReportRunRead; 404. |
| API-RPT-003 | POST | /api/v1/report-runs/run | Run action on report runs. | rpt.report_runs:M | RunRequest (row_version, parameters) → 200 ReportRunRead / 202 job; 409 INVALID_STATE, 422. |
| API-RPT-004 | GET | /api/v1/report-runs/{id}/history | Read-only view "history" of report runs. | rpt.report_runs:V | Query parameters → 200 HistoryResponse. |
| API-RPT-005 | GET | /api/v1/audit-events | List audit events (paged, filtered, sorted, scoped). | rpt.audit_events:V | Query: page, page_size, sort, filter, q → 200 Page[AuditEventListItem]; 401/403/422. |
| API-RPT-006 | GET | /api/v1/audit-events/{id} | Get one audit events with lines and links. | rpt.audit_events:V | → 200 AuditEventRead; 404. |
| API-RPT-007 | POST | /api/v1/audit-events/{id}/review | Review action on audit events. | rpt.audit_events:M | ReviewRequest (row_version, parameters) → 200 AuditEventRead; 409 INVALID_STATE, 422. |
| API-RPT-008 | GET | /api/v1/imports | List imports (paged, filtered, sorted, scoped). | rpt.imports:V | Query: page, page_size, sort, filter, q → 200 Page[ImportListItem]; 401/403/422. |
| API-RPT-009 | POST | /api/v1/imports | Create imports (draft for documents). | rpt.imports:C | ImportCreate → 201 ImportRead; 409 DUPLICATE_*, 422. |
| API-RPT-010 | GET | /api/v1/imports/{id} | Get one imports with lines and links. | rpt.imports:V | → 200 ImportRead; 404. |
| API-RPT-011 | PATCH | /api/v1/imports/{id} | Update imports (draft/editable fields only). | rpt.imports:U | ImportUpdate + row_version → 200; 409 STALE_VERSION/INVALID_STATE, 422. |
| API-RPT-012 | POST | /api/v1/imports/{id}/validate | Validate action on imports. | rpt.imports:M | ValidateRequest (row_version, parameters) → 200 ImportRead; 409 INVALID_STATE, 422. |
| API-RPT-013 | POST | /api/v1/imports/{id}/commit | Commit action on imports. | rpt.imports:M | CommitRequest (row_version, parameters) → 200 ImportRead; 409 INVALID_STATE / STALE_VERSION, 422. Idempotency-Key. |
| API-RPT-014 | GET | /api/v1/imports/{id}/history | Read-only view "history" of imports. | rpt.imports:V | Query parameters → 200 HistoryResponse. |
| API-RPT-015 | GET | /api/v1/device-jobs | List device jobs (paged, filtered, sorted, scoped). | rpt.device_jobs:V | Query: page, page_size, sort, filter, q → 200 Page[DeviceJobListItem]; 401/403/422. |
| API-RPT-016 | GET | /api/v1/device-jobs/{id} | Get one device jobs with lines and links. | rpt.device_jobs:V | → 200 DeviceJobRead; 404. |
| API-RPT-017 | POST | /api/v1/device-jobs/{id}/dispatch | Dispatch action on device jobs. | rpt.device_jobs:M | DispatchRequest (row_version, parameters) → 200 DeviceJobRead; 409 INVALID_STATE / APPROVAL_REQUIRED, 422. Idempotency-Key. |
| API-RPT-018 | POST | /api/v1/device-jobs/{id}/retry | Retry action on device jobs. | rpt.device_jobs:M | RetryRequest (row_version, parameters) → 200 DeviceJobRead / 202 job; 409 INVALID_STATE, 422. Idempotency-Key. |
| API-RPT-019 | GET | /api/v1/device-jobs/{id}/history | Read-only view "history" of device jobs. | rpt.device_jobs:V | Query parameters → 200 HistoryResponse. |

### 15.18 M17 Tenant onboarding and lifecycle Endpoints

| API ID | Method | Endpoint URL | Description | Permission | Request / Response and Status Codes |
|---|---|---|---|---|---|
| API-TEN-001 | GET | /api/v1/platform/tenants | List tenants (paged, filtered, sorted, scoped). | ten.tenants:V | Query: page, page_size, sort, filter, q → 200 Page[TenantListItem]; 401/403/422. |
| API-TEN-002 | POST | /api/v1/platform/tenants | Create tenants (draft for documents). | ten.tenants:C | TenantCreate → 201 TenantRead; 409 DUPLICATE_*, 422. |
| API-TEN-003 | GET | /api/v1/platform/tenants/{id} | Get one tenants with lines and links. | ten.tenants:V | → 200 TenantRead; 404. |
| API-TEN-004 | PATCH | /api/v1/platform/tenants/{id} | Update tenants (draft/editable fields only). | ten.tenants:U | TenantUpdate + row_version → 200; 409 STALE_VERSION/INVALID_STATE, 422. |
| API-TEN-005 | POST | /api/v1/platform/tenants/{id}/activate | Activate action on tenants. | ten.tenants:M | ActivateRequest (row_version, parameters) → 200 TenantRead; 409 INVALID_STATE, 422. Idempotency-Key. |
| API-TEN-006 | POST | /api/v1/platform/tenants/{id}/restrict | Make back-office settings read-only while selling continues. | ten.tenants:M | RestrictRequest (row_version, reason) → 200 TenantRead; 409 INVALID_STATE, 422. Idempotency-Key. |
| API-TEN-007 | POST | /api/v1/platform/tenants/{id}/suspend | Suspend with reason. A tenant suspension waits for the next trading cutoff. | ten.tenants:M | SuspendRequest (row_version, reason) → 200 TenantRead; 409 INVALID_STATE, 422. Idempotency-Key. |
| API-TEN-008 | POST | /api/v1/platform/tenants/{id}/reactivate | Reactivate action on tenants. | ten.tenants:M | ReactivateRequest (row_version, parameters) → 200 TenantRead; 409 INVALID_STATE, 422. Idempotency-Key. |
| API-TEN-009 | POST | /api/v1/platform/tenants/{id}/close | Close action on tenants. | ten.tenants:M | CloseRequest (row_version, reason) → 200 TenantRead; 409 INVALID_STATE, 422. Idempotency-Key. |
| API-TEN-010 | GET | /api/v1/platform/tenants/{id}/usage | Read-only view "usage" of tenants. | ten.tenants:V | Query parameters → 200 UsageResponse. |
| API-TEN-011 | GET | /api/v1/platform/tenants/{id}/history | Read-only view "history" of tenants. | ten.tenants:V | Query parameters → 200 HistoryResponse. |
| API-TEN-012 | GET | /api/v1/platform/provisioning-runs | List provisioning runs (paged, filtered, sorted, scoped). | ten.provisioning:V | Query: page, page_size, sort, filter, q → 200 Page[ProvisioningListItem]; 401/403/422. |
| API-TEN-013 | POST | /api/v1/platform/provisioning-runs | Create provisioning runs (draft for documents). | ten.provisioning:C | ProvisioningCreate → 201 ProvisioningRead; 409 DUPLICATE_*, 422. |
| API-TEN-014 | GET | /api/v1/platform/provisioning-runs/{id} | Get one provisioning runs with lines and links. | ten.provisioning:V | → 200 ProvisioningRead; 404. |
| API-TEN-015 | POST | /api/v1/platform/provisioning-runs/{id}/retry | Retry action on provisioning runs. | ten.provisioning:M | RetryRequest (row_version, parameters) → 200 ProvisioningRead / 202 job; 409 INVALID_STATE, 422. Idempotency-Key. |
| API-TEN-016 | GET | /api/v1/platform/provisioning-runs/{id}/steps | Read-only view "steps" of provisioning runs. | ten.provisioning:V | Query parameters → 200 StepsResponse. |
| API-TEN-017 | GET | /api/v1/signups | List sign-up requests (paged, filtered, sorted, scoped). | ten.signups:V | Query: page, page_size, sort, filter, q → 200 Page[SignupListItem]; 401/403/422. |
| API-TEN-018 | GET | /api/v1/signups/{id} | Get one sign-up requests with lines and links. | ten.signups:V | → 200 SignupRead; 404. |
| API-TEN-019 | POST | /api/v1/signups/{id}/approve | Approve action on sign-up requests. | ten.signups:M | ApproveRequest (row_version, parameters) → 200 SignupRead; 409 INVALID_STATE, 422. Idempotency-Key. |
| API-TEN-020 | POST | /api/v1/signups/{id}/reject | Reject action on sign-up requests. | ten.signups:M | RejectRequest (row_version, reason) → 200 SignupRead; 409 INVALID_STATE, 422. |
| API-TEN-021 | POST | /api/v1/signups/register | Submit the request and record the accepted terms or enrolment choice. | Public (rate limited) | RegisterRequest (row_version, parameters) → 200 SignupRead; 409 INVALID_STATE, 422. Idempotency-Key. |
| API-TEN-022 | POST | /api/v1/signups/confirm-email | Confirm the contact e-mail with the single-use token. | Public (single-use token) | ConfirmEmailRequest (row_version, parameters) → 200 SignupRead; 409 INVALID_STATE, 422. |
| API-TEN-023 | GET | /api/v1/workspace/domains | List workspace addresses (paged, filtered, sorted, scoped). | ten.domains:V | Query: page, page_size, sort, filter, q → 200 Page[DomainListItem]; 401/403/422. |
| API-TEN-024 | POST | /api/v1/workspace/domains | Create workspace addresses (draft for documents). | ten.domains:C | DomainCreate → 201 DomainRead; 409 DUPLICATE_*, 422. |
| API-TEN-025 | GET | /api/v1/workspace/domains/{id} | Get one workspace addresses with lines and links. | ten.domains:V | → 200 DomainRead; 404. |
| API-TEN-026 | PATCH | /api/v1/workspace/domains/{id} | Update workspace addresses (draft/editable fields only). | ten.domains:U | DomainUpdate + row_version → 200; 409 STALE_VERSION/INVALID_STATE, 422. |
| API-TEN-027 | DELETE | /api/v1/workspace/domains/{id} | Delete draft or unused workspace addresses. | ten.domains:M | → 204; 409 INVALID_STATE/IN_USE. |
| API-TEN-028 | POST | /api/v1/workspace/domains/{id}/verify | Verify action on workspace addresses. | ten.domains:M | VerifyRequest (row_version, parameters) → 200 DomainRead; 409 INVALID_STATE, 422. |
| API-TEN-029 | POST | /api/v1/workspace/configure | Configure action on own company profile. | ten.workspace:M | ConfigureRequest (row_version, parameters) → 200 WorkspaceRead; 409 INVALID_STATE, 422. |
| API-TEN-030 | GET | /api/v1/workspace/current | Read-only view "current" of own company profile. | ten.workspace:V | Query parameters → 200 CurrentResponse. |
| API-TEN-031 | GET | /api/v1/workspace/onboarding-tasks | List onboarding tasks (paged, filtered, sorted, scoped). | Authenticated user (own data) | Query: page, page_size, sort, filter, q → 200 Page[OnboardingListItem]; 401/403/422. |
| API-TEN-032 | GET | /api/v1/workspace/onboarding-tasks/{id} | Get one onboarding tasks with lines and links. | ten.onboarding:V | → 200 OnboardingRead; 404. |
| API-TEN-033 | POST | /api/v1/workspace/onboarding-tasks/{id}/complete | Complete action on onboarding tasks. | ten.onboarding:M | CompleteRequest (row_version, parameters) → 200 OnboardingRead; 409 INVALID_STATE, 422. |
| API-TEN-034 | GET | /api/v1/platform/lifecycle-events | List lifecycle events (paged, filtered, sorted, scoped). | ten.lifecycle:V | Query: page, page_size, sort, filter, q → 200 Page[LifecycleListItem]; 401/403/422. |
| API-TEN-035 | GET | /api/v1/platform/lifecycle-events/{id} | Get one lifecycle events with lines and links. | ten.lifecycle:V | → 200 LifecycleRead; 404. |

### 15.19 M18 Plans and entitlements Endpoints

| API ID | Method | Endpoint URL | Description | Permission | Request / Response and Status Codes |
|---|---|---|---|---|---|
| API-PLN-001 | GET | /api/v1/platform/plans | List plans (paged, filtered, sorted, scoped). | pln.plans:V | Query: page, page_size, sort, filter, q → 200 Page[PlanListItem]; 401/403/422. |
| API-PLN-002 | POST | /api/v1/platform/plans | Create plans (draft for documents). | pln.plans:C | PlanCreate → 201 PlanRead; 409 DUPLICATE_*, 422. |
| API-PLN-003 | GET | /api/v1/platform/plans/{id} | Get one plans with lines and links. | pln.plans:V | → 200 PlanRead; 404. |
| API-PLN-004 | PATCH | /api/v1/platform/plans/{id} | Update plans (draft/editable fields only). | pln.plans:U | PlanUpdate + row_version → 200; 409 STALE_VERSION/INVALID_STATE, 422. |
| API-PLN-005 | POST | /api/v1/platform/plans/{id}/publish | Publish action on plans. | pln.plans:M | PublishRequest (row_version, parameters) → 200 PlanRead; 409 INVALID_STATE, 422. |
| API-PLN-006 | POST | /api/v1/platform/plans/{id}/retire | Retire action on plans. | pln.plans:M | RetireRequest (row_version, parameters) → 200 PlanRead; 409 INVALID_STATE, 422. |
| API-PLN-007 | GET | /api/v1/platform/plans/catalogue | Read-only view "catalogue" of plans. | Public | Query parameters → 200 CatalogueResponse. |
| API-PLN-008 | GET | /api/v1/platform/plan-features | List plan features (paged, filtered, sorted, scoped). | pln.features:V | Query: page, page_size, sort, filter, q → 200 Page[FeatureListItem]; 401/403/422. |
| API-PLN-009 | POST | /api/v1/platform/plan-features | Create plan features (draft for documents). | pln.features:C | FeatureCreate → 201 FeatureRead; 409 DUPLICATE_*, 422. |
| API-PLN-010 | GET | /api/v1/platform/plan-features/{id} | Get one plan features with lines and links. | pln.features:V | → 200 FeatureRead; 404. |
| API-PLN-011 | PATCH | /api/v1/platform/plan-features/{id} | Update plan features (draft/editable fields only). | pln.features:U | FeatureUpdate + row_version → 200; 409 STALE_VERSION/INVALID_STATE, 422. |
| API-PLN-012 | DELETE | /api/v1/platform/plan-features/{id} | Delete draft or unused plan features. | pln.features:M | → 204; 409 INVALID_STATE/IN_USE. |
| API-PLN-013 | GET | /api/v1/platform/addons | List add-ons (paged, filtered, sorted, scoped). | pln.addons:V | Query: page, page_size, sort, filter, q → 200 Page[AddonListItem]; 401/403/422. |
| API-PLN-014 | POST | /api/v1/platform/addons | Create add-ons (draft for documents). | pln.addons:C | AddonCreate → 201 AddonRead; 409 DUPLICATE_*, 422. |
| API-PLN-015 | GET | /api/v1/platform/addons/{id} | Get one add-ons with lines and links. | pln.addons:V | → 200 AddonRead; 404. |
| API-PLN-016 | PATCH | /api/v1/platform/addons/{id} | Update add-ons (draft/editable fields only). | pln.addons:U | AddonUpdate + row_version → 200; 409 STALE_VERSION/INVALID_STATE, 422. |
| API-PLN-017 | POST | /api/v1/platform/addons/{id}/retire | Retire action on add-ons. | pln.addons:M | RetireRequest (row_version, parameters) → 200 AddonRead; 409 INVALID_STATE, 422. |
| API-PLN-018 | GET | /api/v1/platform/entitlement-overrides | List entitlement exceptions (paged, filtered, sorted, scoped). | pln.overrides:V | Query: page, page_size, sort, filter, q → 200 Page[OverrideListItem]; 401/403/422. |
| API-PLN-019 | POST | /api/v1/platform/entitlement-overrides | Create entitlement exceptions (draft for documents). | pln.overrides:C | OverrideCreate → 201 OverrideRead; 409 DUPLICATE_*, 422. |
| API-PLN-020 | GET | /api/v1/platform/entitlement-overrides/{id} | Get one entitlement exceptions with lines and links. | pln.overrides:V | → 200 OverrideRead; 404. |
| API-PLN-021 | POST | /api/v1/platform/entitlement-overrides/{id}/approve | Approve action on entitlement exceptions. | pln.overrides:M | ApproveRequest (row_version, parameters) → 200 OverrideRead; 409 INVALID_STATE, 422. |
| API-PLN-022 | POST | /api/v1/platform/entitlement-overrides/{id}/revoke | Revoke action on entitlement exceptions. | pln.overrides:M | RevokeRequest (row_version, reason) → 200 OverrideRead; 409 INVALID_STATE, 422. |
| API-PLN-023 | GET | /api/v1/workspace/entitlements/current | Read-only view "current" of effective entitlements. | pln.entitlements:V | Query parameters → 200 CurrentResponse. |
| API-PLN-024 | GET | /api/v1/workspace/usage | List usage counters (paged, filtered, sorted, scoped). | pln.usage:V | Query: page, page_size, sort, filter, q → 200 Page[UsageListItem]; 401/403/422. |
| API-PLN-025 | GET | /api/v1/workspace/usage/summary | Read-only view "summary" of usage counters. | pln.usage:V | Query parameters → 200 SummaryResponse. |

### 15.20 M19 Subscriptions and billing Endpoints

| API ID | Method | Endpoint URL | Description | Permission | Request / Response and Status Codes |
|---|---|---|---|---|---|
| API-SUB-001 | GET | /api/v1/billing/subscriptions | List subscriptions (paged, filtered, sorted, scoped). | sub.subscriptions:V | Query: page, page_size, sort, filter, q → 200 Page[SubscriptionListItem]; 401/403/422. |
| API-SUB-002 | POST | /api/v1/billing/subscriptions | Create subscriptions (draft for documents). | sub.subscriptions:C | SubscriptionCreate → 201 SubscriptionRead; 409 DUPLICATE_*, 422. |
| API-SUB-003 | GET | /api/v1/billing/subscriptions/{id} | Get one subscriptions with lines and links. | sub.subscriptions:V | → 200 SubscriptionRead; 404. |
| API-SUB-004 | POST | /api/v1/billing/subscriptions/{id}/activate | Activate action on subscriptions. | sub.subscriptions:M | ActivateRequest (row_version, parameters) → 200 SubscriptionRead; 409 INVALID_STATE, 422. Idempotency-Key. |
| API-SUB-005 | POST | /api/v1/billing/subscriptions/{id}/change-plan | Upgrade now with proration, or schedule a downgrade for the period end. | sub.subscriptions:M | ChangePlanRequest (row_version, parameters) → 200 SubscriptionRead; 409 INVALID_STATE / PLAN_LIMIT_REACHED, 422. Idempotency-Key. |
| API-SUB-006 | POST | /api/v1/billing/subscriptions/{id}/cancel | Cancel action on subscriptions. | sub.subscriptions:M | CancelRequest (row_version, reason) → 200 SubscriptionRead; 409 INVALID_STATE, 422. |
| API-SUB-007 | POST | /api/v1/billing/subscriptions/{id}/resume | Resume action on subscriptions. | sub.subscriptions:M | ResumeRequest (row_version, parameters) → 200 SubscriptionRead; 409 INVALID_STATE, 422. |
| API-SUB-008 | GET | /api/v1/billing/subscriptions/{id}/preview | Read-only view "preview" of subscriptions. | sub.subscriptions:V | Query parameters → 200 PreviewResponse. |
| API-SUB-009 | GET | /api/v1/billing/subscriptions/{id}/history | Read-only view "history" of subscriptions. | sub.subscriptions:V | Query parameters → 200 HistoryResponse. |
| API-SUB-010 | GET | /api/v1/billing/subscription-addons | List subscription add-ons (paged, filtered, sorted, scoped). | sub.subscription_addons:V | Query: page, page_size, sort, filter, q → 200 Page[SubscriptionAddonListItem]; 401/403/422. |
| API-SUB-011 | POST | /api/v1/billing/subscription-addons | Create subscription add-ons (draft for documents). | sub.subscription_addons:C | SubscriptionAddonCreate → 201 SubscriptionAddonRead; 409 DUPLICATE_*, 422. |
| API-SUB-012 | GET | /api/v1/billing/subscription-addons/{id} | Get one subscription add-ons with lines and links. | sub.subscription_addons:V | → 200 SubscriptionAddonRead; 404. |
| API-SUB-013 | POST | /api/v1/billing/subscription-addons/{id}/cancel | Cancel action on subscription add-ons. | sub.subscription_addons:M | CancelRequest (row_version, reason) → 200 SubscriptionAddonRead; 409 INVALID_STATE, 422. |
| API-SUB-014 | GET | /api/v1/billing/profiles | List billing profiles (paged, filtered, sorted, scoped). | sub.billing_profiles:V | Query: page, page_size, sort, filter, q → 200 Page[BillingProfileListItem]; 401/403/422. |
| API-SUB-015 | GET | /api/v1/billing/profiles/{id} | Get one billing profiles with lines and links. | sub.billing_profiles:V | → 200 BillingProfileRead; 404. |
| API-SUB-016 | PATCH | /api/v1/billing/profiles/{id} | Update billing profiles (draft/editable fields only). | sub.billing_profiles:U | BillingProfileUpdate + row_version → 200; 409 STALE_VERSION/INVALID_STATE, 422. |
| API-SUB-017 | GET | /api/v1/billing/invoices | List platform invoices (paged, filtered, sorted, scoped). | sub.platform_invoices:V | Query: page, page_size, sort, filter, q → 200 Page[PlatformInvoiceListItem]; 401/403/422. |
| API-SUB-018 | POST | /api/v1/billing/invoices | Create platform invoices (draft for documents). | sub.platform_invoices:C | PlatformInvoiceCreate → 201 PlatformInvoiceRead; 409 DUPLICATE_*, 422. |
| API-SUB-019 | GET | /api/v1/billing/invoices/{id} | Get one platform invoices with lines and links. | sub.platform_invoices:V | → 200 PlatformInvoiceRead; 404. |
| API-SUB-020 | PATCH | /api/v1/billing/invoices/{id} | Update platform invoices (draft/editable fields only). | sub.platform_invoices:U | PlatformInvoiceUpdate + row_version → 200; 409 STALE_VERSION/INVALID_STATE, 422. |
| API-SUB-021 | POST | /api/v1/billing/invoices/{id}/issue | Issue action on platform invoices. | sub.platform_invoices:M | IssueRequest (row_version, parameters) → 200 PlatformInvoiceRead; 409 INVALID_STATE, 422. Idempotency-Key. |
| API-SUB-022 | POST | /api/v1/billing/invoices/{id}/void | Void action on platform invoices. | sub.platform_invoices:M | VoidRequest (row_version, reason) → 200 PlatformInvoiceRead; 409 INVALID_STATE, 422. |
| API-SUB-023 | POST | /api/v1/billing/invoices/generate | Generate action on platform invoices. | sub.platform_invoices:M | GenerateRequest (row_version, parameters) → 200 PlatformInvoiceRead; 409 INVALID_STATE, 422. Idempotency-Key. |
| API-SUB-024 | GET | /api/v1/billing/invoices/{id}/pdf | Read-only view "pdf" of platform invoices. | sub.platform_invoices:V | Query parameters → 200 PdfResponse. |
| API-SUB-025 | GET | /api/v1/billing/payments | List platform payments (paged, filtered, sorted, scoped). | sub.platform_payments:V | Query: page, page_size, sort, filter, q → 200 Page[PlatformPaymentListItem]; 401/403/422. |
| API-SUB-026 | POST | /api/v1/billing/payments | Create platform payments (draft for documents). | sub.platform_payments:C | PlatformPaymentCreate → 201 PlatformPaymentRead; 409 DUPLICATE_*, 422. |
| API-SUB-027 | GET | /api/v1/billing/payments/{id} | Get one platform payments with lines and links. | sub.platform_payments:V | → 200 PlatformPaymentRead; 404. |
| API-SUB-028 | POST | /api/v1/billing/payments/{id}/confirm | Confirm action on platform payments. | sub.platform_payments:M | ConfirmRequest (row_version, parameters) → 200 PlatformPaymentRead; 409 INVALID_STATE, 422. Idempotency-Key. |
| API-SUB-029 | POST | /api/v1/billing/payments/{id}/reject | Reject action on platform payments. | sub.platform_payments:M | RejectRequest (row_version, reason) → 200 PlatformPaymentRead; 409 INVALID_STATE, 422. |
| API-SUB-030 | POST | /api/v1/billing/payments/ingest | Ingest action on platform payments. | Public (provider signature) | IngestRequest (row_version, parameters) → 200 PlatformPaymentRead; 409 INVALID_STATE, 422. Idempotency-Key. |
| API-SUB-031 | GET | /api/v1/billing/credit-notes | List credit notes (paged, filtered, sorted, scoped). | sub.credit_notes:V | Query: page, page_size, sort, filter, q → 200 Page[CreditNoteListItem]; 401/403/422. |
| API-SUB-032 | POST | /api/v1/billing/credit-notes | Create credit notes (draft for documents). | sub.credit_notes:C | CreditNoteCreate → 201 CreditNoteRead; 409 DUPLICATE_*, 422. |
| API-SUB-033 | GET | /api/v1/billing/credit-notes/{id} | Get one credit notes with lines and links. | sub.credit_notes:V | → 200 CreditNoteRead; 404. |
| API-SUB-034 | POST | /api/v1/billing/credit-notes/{id}/approve | Approve action on credit notes. | sub.credit_notes:M | ApproveRequest (row_version, parameters) → 200 CreditNoteRead; 409 INVALID_STATE, 422. Idempotency-Key. |
| API-SUB-035 | POST | /api/v1/billing/credit-notes/{id}/issue | Issue action on credit notes. | sub.credit_notes:M | IssueRequest (row_version, parameters) → 200 CreditNoteRead; 409 INVALID_STATE, 422. Idempotency-Key. |
| API-SUB-036 | GET | /api/v1/billing/credit-notes/{id}/pdf | Read-only view "pdf" of credit notes. | sub.credit_notes:V | Query parameters → 200 PdfResponse. |
| API-SUB-037 | GET | /api/v1/billing/dunning-events | List overdue follow-up events (paged, filtered, sorted, scoped). | sub.dunning:V | Query: page, page_size, sort, filter, q → 200 Page[DunningListItem]; 401/403/422. |
| API-SUB-038 | GET | /api/v1/billing/dunning-events/{id} | Get one overdue follow-up events with lines and links. | sub.dunning:V | → 200 DunningRead; 404. |
| API-SUB-039 | POST | /api/v1/billing/dunning-events/{id}/pause | Pause action on overdue follow-up events. | sub.dunning:M | PauseRequest (row_version, reason) → 200 DunningRead; 409 INVALID_STATE, 422. |
| API-SUB-040 | POST | /api/v1/billing/dunning-events/run | Run action on overdue follow-up events. | sub.dunning:M | RunRequest (row_version, parameters) → 200 DunningRead / 202 job; 409 INVALID_STATE, 422. Idempotency-Key. |

### 15.21 M20 Workspace sign-in and security Endpoints

| API ID | Method | Endpoint URL | Description | Permission | Request / Response and Status Codes |
|---|---|---|---|---|---|
| API-AUT-001 | POST | /api/v1/workspace-lookup/lookup | Resolve a workspace address to a display name and sign-in methods. Unknown addresses get a neutral answer. | Public (rate limited) | LookupRequest (row_version, parameters) → 200 WorkspaceRead; 409 INVALID_STATE, 422. |
| API-AUT-002 | GET | /api/v1/security/sessions | List active sessions (paged, filtered, sorted, scoped). | aut.sessions:V | Query: page, page_size, sort, filter, q → 200 Page[SessionListItem]; 401/403/422. |
| API-AUT-003 | POST | /api/v1/security/sessions/{id}/revoke | Revoke action on active sessions. | aut.sessions:M | RevokeRequest (row_version, reason) → 200 SessionRead; 409 INVALID_STATE, 422. |
| API-AUT-004 | POST | /api/v1/security/sessions/revoke-all | Revoke all action on active sessions. | aut.sessions:M | RevokeAllRequest (row_version, parameters) → 200 SessionRead; 409 INVALID_STATE, 422. |
| API-AUT-005 | GET | /api/v1/security/mfa-factors | List second factors (paged, filtered, sorted, scoped). | aut.mfa:V | Query: page, page_size, sort, filter, q → 200 Page[MfaListItem]; 401/403/422. |
| API-AUT-006 | POST | /api/v1/security/mfa-factors | Create second factors (draft for documents). | aut.mfa:C | MfaCreate → 201 MfaRead; 409 DUPLICATE_*, 422. |
| API-AUT-007 | POST | /api/v1/security/mfa-factors/{id}/verify | Verify action on second factors. | aut.mfa:M | VerifyRequest (row_version, parameters) → 200 MfaRead; 409 INVALID_STATE, 422. |
| API-AUT-008 | POST | /api/v1/security/mfa-factors/{id}/disable | Disable action on second factors. | aut.mfa:M | DisableRequest (row_version, reason) → 200 MfaRead; 409 INVALID_STATE, 422. |
| API-AUT-009 | POST | /api/v1/security/passwords/forgot | Forgot action on passwords. | Public (rate limited) | ForgotRequest (row_version, parameters) → 200 PasswordRead; 409 INVALID_STATE, 422. |
| API-AUT-010 | POST | /api/v1/security/passwords/reset | Reset action on passwords. | Public (single-use token) | ResetRequest (row_version, parameters) → 200 PasswordRead; 409 INVALID_STATE, 422. |
| API-AUT-011 | POST | /api/v1/security/passwords/change | Change action on passwords. | Authenticated user (own data) | ChangeRequest (row_version, parameters) → 200 PasswordRead; 409 INVALID_STATE, 422. |
| API-AUT-012 | GET | /api/v1/security/invitations | List staff invitations (paged, filtered, sorted, scoped). | aut.invitations:V | Query: page, page_size, sort, filter, q → 200 Page[InvitationListItem]; 401/403/422. |
| API-AUT-013 | POST | /api/v1/security/invitations | Create staff invitations (draft for documents). | aut.invitations:C | InvitationCreate → 201 InvitationRead; 409 DUPLICATE_*, 422. |
| API-AUT-014 | POST | /api/v1/security/invitations/{id}/resend | Resend action on staff invitations. | aut.invitations:M | ResendRequest (row_version, parameters) → 200 InvitationRead; 409 INVALID_STATE, 422. |
| API-AUT-015 | POST | /api/v1/security/invitations/{id}/revoke | Revoke action on staff invitations. | aut.invitations:M | RevokeRequest (row_version, reason) → 200 InvitationRead; 409 INVALID_STATE, 422. |
| API-AUT-016 | POST | /api/v1/security/invitations/accept | Accept action on staff invitations. | Public (single-use token) | AcceptRequest (row_version, parameters) → 200 InvitationRead; 409 INVALID_STATE, 422. |
| API-AUT-017 | GET | /api/v1/security/access-policies | List access policies (paged, filtered, sorted, scoped). | aut.access_policies:V | Query: page, page_size, sort, filter, q → 200 Page[AccessPolicieListItem]; 401/403/422. |
| API-AUT-018 | GET | /api/v1/security/access-policies/{id} | Get one access policies with lines and links. | aut.access_policies:V | → 200 AccessPolicieRead; 404. |
| API-AUT-019 | PATCH | /api/v1/security/access-policies/{id} | Update access policies (draft/editable fields only). | aut.access_policies:U | AccessPolicieUpdate + row_version → 200; 409 STALE_VERSION/INVALID_STATE, 422. |
| API-AUT-020 | GET | /api/v1/security/identity-providers | List identity providers (paged, filtered, sorted, scoped). | aut.identity_providers:V | Query: page, page_size, sort, filter, q → 200 Page[IdentityProviderListItem]; 401/403/422. |
| API-AUT-021 | POST | /api/v1/security/identity-providers | Create identity providers (draft for documents). | aut.identity_providers:C | IdentityProviderCreate → 201 IdentityProviderRead; 409 DUPLICATE_*, 422. |
| API-AUT-022 | GET | /api/v1/security/identity-providers/{id} | Get one identity providers with lines and links. | aut.identity_providers:V | → 200 IdentityProviderRead; 404. |
| API-AUT-023 | PATCH | /api/v1/security/identity-providers/{id} | Update identity providers (draft/editable fields only). | aut.identity_providers:U | IdentityProviderUpdate + row_version → 200; 409 STALE_VERSION/INVALID_STATE, 422. |
| API-AUT-024 | POST | /api/v1/security/identity-providers/{id}/test | Test action on identity providers. | aut.identity_providers:M | TestRequest (row_version, parameters) → 200 IdentityProviderRead; 409 INVALID_STATE, 422. |
| API-AUT-025 | POST | /api/v1/security/identity-providers/{id}/enable | Enable action on identity providers. | aut.identity_providers:M | EnableRequest (row_version, parameters) → 200 IdentityProviderRead; 409 INVALID_STATE, 422. |
| API-AUT-026 | POST | /api/v1/security/identity-providers/{id}/disable | Disable action on identity providers. | aut.identity_providers:M | DisableRequest (row_version, reason) → 200 IdentityProviderRead; 409 INVALID_STATE, 422. |
| API-AUT-027 | GET | /api/v1/security/sign-in-events | List sign-in events (paged, filtered, sorted, scoped). | aut.sign_in_events:V | Query: page, page_size, sort, filter, q → 200 Page[SignInEventListItem]; 401/403/422. |
| API-AUT-028 | POST | /api/v1/security/sign-in-events/export | Export action on sign-in events. | aut.sign_in_events:M | ExportRequest (row_version, parameters) → 200 SignInEventRead / 202 job; 409 INVALID_STATE, 422. |

### 15.22 M21 Platform administration and support Endpoints

| API ID | Method | Endpoint URL | Description | Permission | Request / Response and Status Codes |
|---|---|---|---|---|---|
| API-PAD-001 | GET | /api/v1/platform/users | List platform users (paged, filtered, sorted, scoped). | pad.platform_users:V | Query: page, page_size, sort, filter, q → 200 Page[PlatformUserListItem]; 401/403/422. |
| API-PAD-002 | POST | /api/v1/platform/users | Create platform users (draft for documents). | pad.platform_users:C | PlatformUserCreate → 201 PlatformUserRead; 409 DUPLICATE_*, 422. |
| API-PAD-003 | GET | /api/v1/platform/users/{id} | Get one platform users with lines and links. | pad.platform_users:V | → 200 PlatformUserRead; 404. |
| API-PAD-004 | PATCH | /api/v1/platform/users/{id} | Update platform users (draft/editable fields only). | pad.platform_users:U | PlatformUserUpdate + row_version → 200; 409 STALE_VERSION/INVALID_STATE, 422. |
| API-PAD-005 | POST | /api/v1/platform/users/{id}/suspend | Suspend with reason. A tenant suspension waits for the next trading cutoff. | pad.platform_users:M | SuspendRequest (row_version, reason) → 200 PlatformUserRead; 409 INVALID_STATE, 422. |
| API-PAD-006 | POST | /api/v1/platform/users/{id}/reactivate | Reactivate action on platform users. | pad.platform_users:M | ReactivateRequest (row_version, parameters) → 200 PlatformUserRead; 409 INVALID_STATE, 422. |
| API-PAD-007 | GET | /api/v1/support/access-grants | List support access grants (paged, filtered, sorted, scoped). | pad.support_grants:V | Query: page, page_size, sort, filter, q → 200 Page[SupportGrantListItem]; 401/403/422. |
| API-PAD-008 | POST | /api/v1/support/access-grants | Create support access grants (draft for documents). | pad.support_grants:C | SupportGrantCreate → 201 SupportGrantRead; 409 DUPLICATE_*, 422. |
| API-PAD-009 | GET | /api/v1/support/access-grants/{id} | Get one support access grants with lines and links. | pad.support_grants:V | → 200 SupportGrantRead; 404. |
| API-PAD-010 | POST | /api/v1/support/access-grants/{id}/approve | Approve action on support access grants. | pad.support_grants:M | ApproveRequest (row_version, parameters) → 200 SupportGrantRead; 409 INVALID_STATE, 422. Idempotency-Key. |
| API-PAD-011 | POST | /api/v1/support/access-grants/{id}/reject | Reject action on support access grants. | pad.support_grants:M | RejectRequest (row_version, reason) → 200 SupportGrantRead; 409 INVALID_STATE, 422. |
| API-PAD-012 | POST | /api/v1/support/access-grants/{id}/start | Start action on support access grants. | pad.support_grants:M | StartRequest (row_version, parameters) → 200 SupportGrantRead; 409 INVALID_STATE / STALE_VERSION, 422. Idempotency-Key. |
| API-PAD-013 | POST | /api/v1/support/access-grants/{id}/end | End action on support access grants. | pad.support_grants:M | EndRequest (row_version, parameters) → 200 SupportGrantRead; 409 INVALID_STATE, 422. |
| API-PAD-014 | POST | /api/v1/support/access-grants/{id}/revoke | Revoke action on support access grants. | pad.support_grants:M | RevokeRequest (row_version, reason) → 200 SupportGrantRead; 409 INVALID_STATE, 422. |
| API-PAD-015 | GET | /api/v1/support/access-grants/{id}/history | Read-only view "history" of support access grants. | pad.support_grants:V | Query parameters → 200 HistoryResponse. |
| API-PAD-016 | GET | /api/v1/support/tickets | List support tickets (paged, filtered, sorted, scoped). | pad.support_tickets:V | Query: page, page_size, sort, filter, q → 200 Page[SupportTicketListItem]; 401/403/422. |
| API-PAD-017 | POST | /api/v1/support/tickets | Create support tickets (draft for documents). | pad.support_tickets:C | SupportTicketCreate → 201 SupportTicketRead; 409 DUPLICATE_*, 422. |
| API-PAD-018 | GET | /api/v1/support/tickets/{id} | Get one support tickets with lines and links. | pad.support_tickets:V | → 200 SupportTicketRead; 404. |
| API-PAD-019 | PATCH | /api/v1/support/tickets/{id} | Update support tickets (draft/editable fields only). | pad.support_tickets:U | SupportTicketUpdate + row_version → 200; 409 STALE_VERSION/INVALID_STATE, 422. |
| API-PAD-020 | POST | /api/v1/support/tickets/{id}/assign | Assign action on support tickets. | pad.support_tickets:M | AssignRequest (row_version, parameters) → 200 SupportTicketRead; 409 INVALID_STATE, 422. |
| API-PAD-021 | POST | /api/v1/support/tickets/{id}/resolve | Resolve action on support tickets. | pad.support_tickets:M | ResolveRequest (row_version, parameters) → 200 SupportTicketRead; 409 INVALID_STATE, 422. |
| API-PAD-022 | POST | /api/v1/support/tickets/{id}/reopen | Reopen action on support tickets. | pad.support_tickets:M | ReopenRequest (row_version, parameters) → 200 SupportTicketRead; 409 INVALID_STATE, 422. |
| API-PAD-023 | POST | /api/v1/support/tickets/{id}/close | Close action on support tickets. | pad.support_tickets:M | CloseRequest (row_version, reason) → 200 SupportTicketRead; 409 INVALID_STATE, 422. |
| API-PAD-024 | GET | /api/v1/support/tickets/{id}/history | Read-only view "history" of support tickets. | pad.support_tickets:V | Query parameters → 200 HistoryResponse. |
| API-PAD-025 | GET | /api/v1/platform/announcements | List announcements (paged, filtered, sorted, scoped). | pad.announcements:V | Query: page, page_size, sort, filter, q → 200 Page[AnnouncementListItem]; 401/403/422. |
| API-PAD-026 | POST | /api/v1/platform/announcements | Create announcements (draft for documents). | pad.announcements:C | AnnouncementCreate → 201 AnnouncementRead; 409 DUPLICATE_*, 422. |
| API-PAD-027 | GET | /api/v1/platform/announcements/{id} | Get one announcements with lines and links. | pad.announcements:V | → 200 AnnouncementRead; 404. |
| API-PAD-028 | PATCH | /api/v1/platform/announcements/{id} | Update announcements (draft/editable fields only). | pad.announcements:U | AnnouncementUpdate + row_version → 200; 409 STALE_VERSION/INVALID_STATE, 422. |
| API-PAD-029 | POST | /api/v1/platform/announcements/{id}/publish | Publish action on announcements. | pad.announcements:M | PublishRequest (row_version, parameters) → 200 AnnouncementRead; 409 INVALID_STATE, 422. |
| API-PAD-030 | POST | /api/v1/platform/announcements/{id}/retire | Retire action on announcements. | pad.announcements:M | RetireRequest (row_version, parameters) → 200 AnnouncementRead; 409 INVALID_STATE, 422. |
| API-PAD-031 | GET | /api/v1/platform/announcements/active | Read-only view "active" of announcements. | Authenticated user (own data) | Query parameters → 200 ActiveResponse. |
| API-PAD-032 | GET | /api/v1/platform/feature-flags | List feature flags (paged, filtered, sorted, scoped). | pad.feature_flags:V | Query: page, page_size, sort, filter, q → 200 Page[FeatureFlagListItem]; 401/403/422. |
| API-PAD-033 | POST | /api/v1/platform/feature-flags | Create feature flags (draft for documents). | pad.feature_flags:C | FeatureFlagCreate → 201 FeatureFlagRead; 409 DUPLICATE_*, 422. |
| API-PAD-034 | GET | /api/v1/platform/feature-flags/{id} | Get one feature flags with lines and links. | pad.feature_flags:V | → 200 FeatureFlagRead; 404. |
| API-PAD-035 | PATCH | /api/v1/platform/feature-flags/{id} | Update feature flags (draft/editable fields only). | pad.feature_flags:U | FeatureFlagUpdate + row_version → 200; 409 STALE_VERSION/INVALID_STATE, 422. |
| API-PAD-036 | DELETE | /api/v1/platform/feature-flags/{id} | Delete draft or unused feature flags. | pad.feature_flags:M | → 204; 409 INVALID_STATE/IN_USE. |
| API-PAD-037 | POST | /api/v1/platform/feature-flags/{id}/rollout | Set the pilot list or the percentage of tenants. | pad.feature_flags:M | RolloutRequest (row_version, parameters) → 200 FeatureFlagRead; 409 INVALID_STATE, 422. |
| API-PAD-038 | GET | /api/v1/platform/incidents | List incidents (paged, filtered, sorted, scoped). | pad.incidents:V | Query: page, page_size, sort, filter, q → 200 Page[IncidentListItem]; 401/403/422. |
| API-PAD-039 | POST | /api/v1/platform/incidents | Create incidents (draft for documents). | pad.incidents:C | IncidentCreate → 201 IncidentRead; 409 DUPLICATE_*, 422. |
| API-PAD-040 | GET | /api/v1/platform/incidents/{id} | Get one incidents with lines and links. | pad.incidents:V | → 200 IncidentRead; 404. |
| API-PAD-041 | PATCH | /api/v1/platform/incidents/{id} | Update incidents (draft/editable fields only). | pad.incidents:U | IncidentUpdate + row_version → 200; 409 STALE_VERSION/INVALID_STATE, 422. |
| API-PAD-042 | POST | /api/v1/platform/incidents/{id}/publish | Publish action on incidents. | pad.incidents:M | PublishRequest (row_version, parameters) → 200 IncidentRead; 409 INVALID_STATE, 422. |
| API-PAD-043 | POST | /api/v1/platform/incidents/{id}/resolve | Resolve action on incidents. | pad.incidents:M | ResolveRequest (row_version, parameters) → 200 IncidentRead; 409 INVALID_STATE, 422. |
| API-PAD-044 | GET | /api/v1/platform/incidents/status | Read-only view "status" of incidents. | Public | Query parameters → 200 StatusResponse. |
| API-PAD-045 | GET | /api/v1/platform/tenant-health | List tenant health (paged, filtered, sorted, scoped). | pad.tenant_health:V | Query: page, page_size, sort, filter, q → 200 Page[TenantHealthListItem]; 401/403/422. |
| API-PAD-046 | GET | /api/v1/platform/tenant-health/dashboard | Read-only view "dashboard" of tenant health. | pad.tenant_health:V | Query parameters → 200 DashboardResponse. |
| API-PAD-047 | GET | /api/v1/platform/audit-events | List platform audit events (paged, filtered, sorted, scoped). | pad.platform_audit:V | Query: page, page_size, sort, filter, q → 200 Page[PlatformAuditListItem]; 401/403/422. |
| API-PAD-048 | GET | /api/v1/platform/audit-events/{id} | Get one platform audit events with lines and links. | pad.platform_audit:V | → 200 PlatformAuditRead; 404. |
| API-PAD-049 | POST | /api/v1/platform/audit-events/verify-chain | Recalculate the hash chain and report the first broken row. | pad.platform_audit:M | VerifyChainRequest (row_version, parameters) → 200 PlatformAuditRead; 409 INVALID_STATE, 422. |
| API-PAD-050 | POST | /api/v1/platform/audit-events/export | Export action on platform audit events. | pad.platform_audit:M | ExportRequest (row_version, parameters) → 200 PlatformAuditRead / 202 job; 409 INVALID_STATE, 422. |

### 15.23 M22 Offline continuity Endpoints

| API ID | Method | Endpoint URL | Description | Permission | Request / Response and Status Codes |
|---|---|---|---|---|---|
| API-OFF-001 | GET | /api/v1/offline/policies | List offline policies (paged, filtered, sorted, scoped). | off.policies:V | Query: page, page_size, sort, filter, q → 200 Page[PolicieListItem]; 401/403/422. |
| API-OFF-002 | POST | /api/v1/offline/policies | Create offline policies (draft for documents). | off.policies:C | PolicieCreate → 201 PolicieRead; 409 DUPLICATE_*, 422. |
| API-OFF-003 | GET | /api/v1/offline/policies/{id} | Get one offline policies with lines and links. | off.policies:V | → 200 PolicieRead; 404. |
| API-OFF-004 | PATCH | /api/v1/offline/policies/{id} | Update offline policies (draft/editable fields only). | off.policies:U | PolicieUpdate + row_version → 200; 409 STALE_VERSION/INVALID_STATE, 422. |
| API-OFF-005 | GET | /api/v1/offline/leases | List offline leases (paged, filtered, sorted, scoped). | off.leases:V | Query: page, page_size, sort, filter, q → 200 Page[LeaseListItem]; 401/403/422. |
| API-OFF-006 | POST | /api/v1/offline/leases | Create offline leases (draft for documents). | off.leases:C | LeaseCreate → 201 LeaseRead; 409 DUPLICATE_*, 422. |
| API-OFF-007 | GET | /api/v1/offline/leases/{id} | Get one offline leases with lines and links. | off.leases:V | → 200 LeaseRead; 404. |
| API-OFF-008 | POST | /api/v1/offline/leases/{id}/renew | Renew action on offline leases. | off.leases:M | RenewRequest (row_version, parameters) → 200 LeaseRead; 409 INVALID_STATE, 422. |
| API-OFF-009 | POST | /api/v1/offline/leases/{id}/revoke | Revoke action on offline leases. | off.leases:M | RevokeRequest (row_version, reason) → 200 LeaseRead; 409 INVALID_STATE, 422. |
| API-OFF-010 | GET | /api/v1/offline/batches | List offline batches (paged, filtered, sorted, scoped). | off.batches:V | Query: page, page_size, sort, filter, q → 200 Page[BatcheListItem]; 401/403/422. |
| API-OFF-011 | GET | /api/v1/offline/batches/{id} | Get one offline batches with lines and links. | off.batches:V | → 200 BatcheRead; 404. |
| API-OFF-012 | POST | /api/v1/offline/batches/{id}/process | Apply uploaded offline events in device order, once each. | off.batches:M | ProcessRequest (row_version, parameters) → 200 BatcheRead; 409 INVALID_STATE, 422. Idempotency-Key. |
| API-OFF-013 | POST | /api/v1/offline/batches/{id}/reject | Reject action on offline batches. | off.batches:M | RejectRequest (row_version, reason) → 200 BatcheRead; 409 INVALID_STATE, 422. |
| API-OFF-014 | POST | /api/v1/offline/batches/submit | Submit action on offline batches. | off.batches:M | SubmitRequest (row_version, parameters) → 200 BatcheRead; 409 INVALID_STATE / STALE_VERSION, 422. Idempotency-Key. |
| API-OFF-015 | GET | /api/v1/offline/batches/status | Read-only view "status" of offline batches. | off.batches:V | Query parameters → 200 StatusResponse. |
| API-OFF-016 | GET | /api/v1/offline/events | List offline events (paged, filtered, sorted, scoped). | off.events:V | Query: page, page_size, sort, filter, q → 200 Page[EventListItem]; 401/403/422. |
| API-OFF-017 | GET | /api/v1/offline/events/{id} | Get one offline events with lines and links. | off.events:V | → 200 EventRead; 404. |
| API-OFF-018 | GET | /api/v1/offline/conflicts | List synchronization conflicts (paged, filtered, sorted, scoped). | off.conflicts:V | Query: page, page_size, sort, filter, q → 200 Page[ConflictListItem]; 401/403/422. |
| API-OFF-019 | GET | /api/v1/offline/conflicts/{id} | Get one synchronization conflicts with lines and links. | off.conflicts:V | → 200 ConflictRead; 404. |
| API-OFF-020 | POST | /api/v1/offline/conflicts/{id}/review | Review action on synchronization conflicts. | off.conflicts:M | ReviewRequest (row_version, parameters) → 200 ConflictRead; 409 INVALID_STATE, 422. |
| API-OFF-021 | POST | /api/v1/offline/conflicts/{id}/resolve | Resolve action on synchronization conflicts. | off.conflicts:M | ResolveRequest (row_version, parameters) → 200 ConflictRead; 409 INVALID_STATE, 422. |
| API-OFF-022 | POST | /api/v1/offline/conflicts/{id}/escalate | Escalate action on synchronization conflicts. | off.conflicts:M | EscalateRequest (row_version, reason) → 200 ConflictRead; 409 INVALID_STATE, 422. |

### 15.24 M23 Tenant data governance Endpoints

| API ID | Method | Endpoint URL | Description | Permission | Request / Response and Status Codes |
|---|---|---|---|---|---|
| API-DGV-001 | GET | /api/v1/data/exports | List data exports (paged, filtered, sorted, scoped). | dgv.exports:V | Query: page, page_size, sort, filter, q → 200 Page[ExportListItem]; 401/403/422. |
| API-DGV-002 | POST | /api/v1/data/exports | Create data exports (draft for documents). | dgv.exports:C | ExportCreate → 201 ExportRead; 409 DUPLICATE_*, 422. |
| API-DGV-003 | GET | /api/v1/data/exports/{id} | Get one data exports with lines and links. | dgv.exports:V | → 200 ExportRead; 404. |
| API-DGV-004 | POST | /api/v1/data/exports/{id}/approve | Approve action on data exports. | dgv.exports:M | ApproveRequest (row_version, parameters) → 200 ExportRead; 409 INVALID_STATE, 422. Idempotency-Key. |
| API-DGV-005 | GET | /api/v1/data/exports/{id}/download | Read-only view "download" of data exports. | dgv.exports:V | Query parameters → 200 DownloadResponse. |
| API-DGV-006 | GET | /api/v1/data/erasure-requests | List erasure requests (paged, filtered, sorted, scoped). | dgv.erasures:V | Query: page, page_size, sort, filter, q → 200 Page[ErasureListItem]; 401/403/422. |
| API-DGV-007 | POST | /api/v1/data/erasure-requests | Create erasure requests (draft for documents). | dgv.erasures:C | ErasureCreate → 201 ErasureRead; 409 DUPLICATE_*, 422. |
| API-DGV-008 | GET | /api/v1/data/erasure-requests/{id} | Get one erasure requests with lines and links. | dgv.erasures:V | → 200 ErasureRead; 404. |
| API-DGV-009 | POST | /api/v1/data/erasure-requests/{id}/approve | Approve action on erasure requests. | dgv.erasures:M | ApproveRequest (row_version, parameters) → 200 ErasureRead; 409 INVALID_STATE, 422. Idempotency-Key. |
| API-DGV-010 | POST | /api/v1/data/erasure-requests/{id}/reject | Reject action on erasure requests. | dgv.erasures:M | RejectRequest (row_version, reason) → 200 ErasureRead; 409 INVALID_STATE, 422. |
| API-DGV-011 | POST | /api/v1/data/erasure-requests/{id}/cancel | Cancel action on erasure requests. | dgv.erasures:M | CancelRequest (row_version, reason) → 200 ErasureRead; 409 INVALID_STATE, 422. |
| API-DGV-012 | POST | /api/v1/data/erasure-requests/{id}/execute | Erase data after the waiting period and create the certificate. | dgv.erasures:M | ExecuteRequest (row_version, parameters) → 200 ErasureRead / 202 job; 409 INVALID_STATE, 422. Idempotency-Key. |
| API-DGV-013 | GET | /api/v1/data/erasure-requests/{id}/certificate | Read-only view "certificate" of erasure requests. | dgv.erasures:V | Query parameters → 200 CertificateResponse. |
| API-DGV-014 | GET | /api/v1/platform/restore-requests | List tenant restore requests (paged, filtered, sorted, scoped). | dgv.restores:V | Query: page, page_size, sort, filter, q → 200 Page[RestoreListItem]; 401/403/422. |
| API-DGV-015 | POST | /api/v1/platform/restore-requests | Create tenant restore requests (draft for documents). | dgv.restores:C | RestoreCreate → 201 RestoreRead; 409 DUPLICATE_*, 422. |
| API-DGV-016 | GET | /api/v1/platform/restore-requests/{id} | Get one tenant restore requests with lines and links. | dgv.restores:V | → 200 RestoreRead; 404. |
| API-DGV-017 | POST | /api/v1/platform/restore-requests/{id}/approve | Approve action on tenant restore requests. | dgv.restores:M | ApproveRequest (row_version, parameters) → 200 RestoreRead; 409 INVALID_STATE, 422. Idempotency-Key. |
| API-DGV-018 | POST | /api/v1/platform/restore-requests/{id}/run | Run action on tenant restore requests. | dgv.restores:M | RunRequest (row_version, parameters) → 200 RestoreRead / 202 job; 409 INVALID_STATE, 422. Idempotency-Key. |
| API-DGV-019 | POST | /api/v1/platform/restore-requests/{id}/release | Release the held, reserved or verified record to its next step. | dgv.restores:M | ReleaseRequest (row_version, parameters) → 200 RestoreRead; 409 INVALID_STATE, 422. Idempotency-Key. |
| API-DGV-020 | GET | /api/v1/data/retention-policies | List retention policies (paged, filtered, sorted, scoped). | dgv.retention:V | Query: page, page_size, sort, filter, q → 200 Page[RetentionListItem]; 401/403/422. |
| API-DGV-021 | GET | /api/v1/data/retention-policies/{id} | Get one retention policies with lines and links. | dgv.retention:V | → 200 RetentionRead; 404. |
| API-DGV-022 | PATCH | /api/v1/data/retention-policies/{id} | Update retention policies (draft/editable fields only). | dgv.retention:U | RetentionUpdate + row_version → 200; 409 STALE_VERSION/INVALID_STATE, 422. |
| API-DGV-023 | POST | /api/v1/platform/isolation-checks/run | Run action on tenant isolation checks. | dgv.isolation:M | RunRequest (row_version, parameters) → 200 IsolationRead / 202 job; 409 INVALID_STATE, 422. |
| API-DGV-024 | GET | /api/v1/platform/isolation-checks/report | Read-only view "report" of tenant isolation checks. | dgv.isolation:V | Query parameters → 200 ReportResponse. |

### 15.25 M24 Public API and webhooks Endpoints

| API ID | Method | Endpoint URL | Description | Permission | Request / Response and Status Codes |
|---|---|---|---|---|---|
| API-DEV-001 | GET | /api/v1/developer/api-keys | List API keys (paged, filtered, sorted, scoped). | dev.api_keys:V | Query: page, page_size, sort, filter, q → 200 Page[ApiKeyListItem]; 401/403/422. |
| API-DEV-002 | POST | /api/v1/developer/api-keys | Create API keys (draft for documents). | dev.api_keys:C | ApiKeyCreate → 201 ApiKeyRead; 409 DUPLICATE_*, 422. |
| API-DEV-003 | GET | /api/v1/developer/api-keys/{id} | Get one API keys with lines and links. | dev.api_keys:V | → 200 ApiKeyRead; 404. |
| API-DEV-004 | POST | /api/v1/developer/api-keys/{id}/rotate | Rotate action on API keys. | dev.api_keys:M | RotateRequest (row_version, parameters) → 200 ApiKeyRead; 409 INVALID_STATE, 422. |
| API-DEV-005 | POST | /api/v1/developer/api-keys/{id}/revoke | Revoke action on API keys. | dev.api_keys:M | RevokeRequest (row_version, reason) → 200 ApiKeyRead; 409 INVALID_STATE, 422. |
| API-DEV-006 | GET | /api/v1/developer/webhook-endpoints | List webhook endpoints (paged, filtered, sorted, scoped). | dev.webhook_endpoints:V | Query: page, page_size, sort, filter, q → 200 Page[WebhookEndpointListItem]; 401/403/422. |
| API-DEV-007 | POST | /api/v1/developer/webhook-endpoints | Create webhook endpoints (draft for documents). | dev.webhook_endpoints:C | WebhookEndpointCreate → 201 WebhookEndpointRead; 409 DUPLICATE_*, 422. |
| API-DEV-008 | GET | /api/v1/developer/webhook-endpoints/{id} | Get one webhook endpoints with lines and links. | dev.webhook_endpoints:V | → 200 WebhookEndpointRead; 404. |
| API-DEV-009 | PATCH | /api/v1/developer/webhook-endpoints/{id} | Update webhook endpoints (draft/editable fields only). | dev.webhook_endpoints:U | WebhookEndpointUpdate + row_version → 200; 409 STALE_VERSION/INVALID_STATE, 422. |
| API-DEV-010 | DELETE | /api/v1/developer/webhook-endpoints/{id} | Delete draft or unused webhook endpoints. | dev.webhook_endpoints:M | → 204; 409 INVALID_STATE/IN_USE. |
| API-DEV-011 | POST | /api/v1/developer/webhook-endpoints/{id}/test | Test action on webhook endpoints. | dev.webhook_endpoints:M | TestRequest (row_version, parameters) → 200 WebhookEndpointRead; 409 INVALID_STATE, 422. |
| API-DEV-012 | POST | /api/v1/developer/webhook-endpoints/{id}/enable | Enable action on webhook endpoints. | dev.webhook_endpoints:M | EnableRequest (row_version, parameters) → 200 WebhookEndpointRead; 409 INVALID_STATE, 422. |
| API-DEV-013 | GET | /api/v1/developer/webhook-deliveries | List webhook deliveries (paged, filtered, sorted, scoped). | dev.webhook_deliveries:V | Query: page, page_size, sort, filter, q → 200 Page[WebhookDeliverieListItem]; 401/403/422. |
| API-DEV-014 | GET | /api/v1/developer/webhook-deliveries/{id} | Get one webhook deliveries with lines and links. | dev.webhook_deliveries:V | → 200 WebhookDeliverieRead; 404. |
| API-DEV-015 | POST | /api/v1/developer/webhook-deliveries/{id}/retry | Retry action on webhook deliveries. | dev.webhook_deliveries:M | RetryRequest (row_version, parameters) → 200 WebhookDeliverieRead / 202 job; 409 INVALID_STATE, 422. |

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

# 16. Role and Permission Matrix

Module grants set upper limits. Realm, company, outlet, shift, ownership, approval limits and resource rules in this section restrict commands further. Letters: V view, C create, U change, D delete unused, M named command.

### 16.1 Roles

| Code | Role | Description |
|---|---|---|
| ADM | Administrator | Assigned duties in outlet administration. |
| MENU | Menu manager | Assigned duties in menu and modifiers, prices, deals and charges. |
| WAIT | Server | Assigned duties in tables and guest service, pickup and delivery, menu and modifiers, order entry and fulfillment, checks, splitting and receipts, kitchen and barista display. |
| CASH | Cashier | Assigned duties in order entry and fulfillment, checks, splitting and receipts, menu and modifiers, tables and guest service, kitchen and barista display, payments and refunds, shift close and accounting, customers and loyalty, pickup and delivery, reporting and audit. |
| COOK | Station operator | Assigned duties in kitchen and barista display, order entry and fulfillment, recipes and batch preparation, waste and stock counts. |
| FIN | Finance officer | Assigned duties in payments and refunds, shift close and accounting, checks, splitting and receipts, reporting and audit, pickup and delivery. |
| CHEF | Recipe manager | Assigned duties in recipes and batch preparation, menu and modifiers, ingredients and outlet stock, waste and stock counts, kitchen and barista display. |
| STOCK | Stock controller | Assigned duties in ingredients and outlet stock, waste and stock counts, purchasing and branch transfers, recipes and batch preparation. |
| BUY | Purchasing officer | Assigned duties in purchasing and branch transfers, ingredients and outlet stock. |
| LEAD | Outlet supervisor | Assigned duties in customers and loyalty, prices, deals and charges, order entry and fulfillment, checks, splitting and receipts, payments and refunds, shift close and accounting, waste and stock counts, kitchen and barista display, purchasing and branch transfers, reporting and audit. |
| AUD | Business auditor | Assigned duties in reporting and audit, checks, splitting and receipts, shift close and accounting, ingredients and outlet stock, payments and refunds, kitchen and barista display. |
| SYS | Service worker | Assigned duties in outlet administration, menu and modifiers, prices, deals and charges, tables and guest service, order entry and fulfillment, kitchen and barista display, checks, splitting and receipts, payments and refunds, recipes and batch preparation, ingredients and outlet stock, purchasing and branch transfers, waste and stock counts, customers and loyalty, pickup and delivery, shift close and accounting, reporting and audit. |
| OWN | Tenant owner | Client's business owner. Manages the company profile, subscription, security policy, support approvals and data export of one company. |
| PADM | Platform administrator | Operator staff. Provisions companies, manages plans, flags and platform users. Has no access to client sales data. |
| PSUP | Support agent | Operator staff. Handles tickets and views a workspace only under a client-approved, read-only grant. |
| PFIN | Platform billing officer | Operator staff. Issues subscription invoices, confirms payments and prepares credit notes. |
| POPS | Platform operations engineer | Operator staff. Watches health, manages incidents and runs approved restores and isolation checks. |

### 16.2 Role-by-Module Permission Matrix

[[LANDSCAPE_START]]
| Role | IAM | MNU | PRC | FLR | ORD | KDS | BIL | PAY | REC | INV | PUR | CNT | CRM | DLV | FIN | RPT | TEN | PLN | SUB | AUT | PAD | OFF | DGV | DEV |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Administrator | VCUM | — | — | — | — | — | — | — | — | — | — | — | — | — | — | — | VUM | V | — | VCUM | VCM | VCUM | — | VCUM |
| Menu manager | — | VCUM | VCUM | — | — | — | — | — | — | — | — | — | — | — | — | — | — | — | — | — | — | — | — | — |
| Server | — | V | — | VCUM | VCUM | V | VM | — | — | — | — | — | — | VCUM | — | — | — | — | — | — | — | — | — | — |
| Cashier | — | V | — | VM | VCUM | V | VCUM | VCM | — | — | — | — | VM | VM | VM | VM | — | — | — | — | — | VCM | — | — |
| Station operator | — | — | — | — | V | VCUM | — | — | VM | — | — | VM | — | — | — | — | — | — | — | — | — | — | — | — |
| Finance officer | — | — | — | — | — | — | V | VCUM | — | — | — | — | — | V | VCUM | VM | — | — | V | — | — | — | — | — |
| Recipe manager | — | V | — | — | — | VM | — | — | VCUM | VM | — | VM | — | — | — | — | — | — | — | — | — | — | — | — |
| Stock controller | — | — | — | — | — | — | — | — | V | VCUM | VM | VCUM | — | — | — | — | — | — | — | — | — | — | — | — |
| Purchasing officer | — | — | — | — | — | — | — | — | — | V | VCUM | — | — | — | — | — | — | — | — | — | — | — | — | — |
| Outlet supervisor | — | — | VM | — | VM | VM | VM | VM | — | — | VM | VM | VCUM | — | VM | VM | — | — | — | — | VC | VM | — | — |
| Business auditor | — | — | — | — | — | V | V | V | — | V | — | — | — | — | V | VCUM | — | — | — | V | V | — | — | — |
| Service worker | V | V | V | V | V | VM | V | VM | VM | V | V | V | VM | V | V | VM | VCM | VCM | VCM | VCM | VCM | VCM | VCM | VCM |
| Tenant owner | VCUM | — | — | — | — | — | — | — | — | — | — | — | — | — | — | V | VCUDM | V | VCUM | VCUM | VCM | VCUM | VCUM | VCUDM |
| Platform administrator | — | — | — | — | — | — | — | — | — | — | — | — | — | — | — | — | VCUDM | VCUDM | V | — | VCUDM | — | VCM | — |
| Support agent | — | — | — | — | — | — | — | — | — | — | — | — | — | — | — | — | V | V | — | — | VCUM | — | — | — |
| Platform billing officer | — | — | — | — | — | — | — | — | — | — | — | — | — | — | — | — | V | V | VCUM | — | V | — | — | — |
| Platform operations engineer | — | — | — | — | — | — | — | — | — | — | — | — | — | — | — | — | V | — | — | — | VCUM | V | VCM | — |

[[LANDSCAPE_END]]
**Permission catalogue.** The backend defines 354 permission codes (one per resource and action letter used by an endpoint). Examples: `bil.checks:V`, `pay.refunds:M`, `ten.tenants:M`, `sub.platform_payments:M`, `pad.support_grants:M`, `dgv.exports:C`. The full list is generated from the API inventory (Appendix D) and seeded by migration.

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

# 17. Data Validation Rules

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

# 18. Error Handling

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

# 19. Security Requirements

The most serious risk of this product is showing one company's data to another. SEC-01 and SEC-31 to SEC-35 address this risk and are release-blocking. Verify isolation with at least two companies, several outlets, separate staff sessions, support access, files, caches, live channels, exports and jobs.

| SEC ID | Category | Attribute | Measurable Requirement Specification |
|---|---|---|---|
| SEC-01 | Authorization | Tenant boundary | Enforce merchant isolation in both database row policies and application authorization. |
| SEC-02 | Authorization | Outlet duty | Check active membership and outlet context before exposing checks, staff or stock records. |
| SEC-03 | Authorization | Drawer assignment | Require the correct terminal, open shift and currency before posting cash. |
| SEC-04 | Authorization | Station scope | Allow kitchen staff to see their assigned station items and preparation instructions only. |
| SEC-05 | Authorization | Approval separation | Enforce independent review for restricted refunds, price exceptions, material adjustments and till variances. |
| SEC-06 | Authorization | Cost masking | Exclude ingredient costs and margins from cashier and guest projections unless separately authorized. |
| SEC-07 | Authorization | Service identities | Limit each job worker to its event type and tenant and deny interactive override privileges. |
| SEC-08 | Authentication | Individual accounts | Attribute each staff action to one enrolled identity, including changes made at a shared terminal. |
| SEC-09 | Authentication | Elevated access | Require a second factor for privileged configuration, role changes and finance export administration. |
| SEC-10 | Authentication | Inactive terminal | Lock the unattended till after the configured idle time while preserving its server-side check. |
| SEC-11 | Authentication | Revocation | Invalidate active staff and device access after account suspension or device revocation. |
| SEC-12 | Integrity | Version checks | Reject stale order, recipe and check updates before writing downstream changes. |
| SEC-13 | Integrity | Operation keys | For each idempotent command reject reuse of the same key with altered business content. |
| SEC-14 | Integrity | Stock postings | Restrict changes to posted stock entries to linked compensating transactions. |
| SEC-15 | Integrity | Ticket source | Verify outlet, station assignment, source line and revision before starting or completing preparation. |
| SEC-16 | Integrity | Guest totals | Resolve authoritative prices, permitted discounts and taxes at the API boundary before payment. |
| SEC-17 | Payment | Provider authentication | Verify the origin, merchant, reference, amount, currency and unique provider event before application. |
| SEC-18 | Payment | Payment privacy | Keep sensitive payment credentials in the approved hosted payment environment. |
| SEC-19 | Payment | Uncertain outcomes | Require reference-based reconciliation before retrying a collection or refund of uncertain status. |
| SEC-20 | Payment | Refund eligibility | Protect the captured remainder under an atomic check including unresolved prior refunds. |
| SEC-21 | Privacy | Customer opt-in | Recheck the approved purpose and current contact preference before dispatching a promotion. |
| SEC-22 | Privacy | Delivery details | Expose delivery address and contact only to assigned staff while fulfilling the authorized purpose. |
| SEC-23 | Privacy | Pickup board | Publish no personal name or receipt secret on the public-facing ready screen. |
| SEC-24 | Storage | Private outputs | Authorize receipt and report retrieval on every request and expire temporary download grants. |
| SEC-25 | Storage | Retention | Apply approved retention periods by record class and preserve evidence under an active dispute. |
| SEC-26 | Operations | Connection security | Use authenticated encrypted transport for terminals, services and provider events. |
| SEC-27 | Operations | Credential handling | Inject secrets from the approved secret store and rehearse rotation before rollout. |
| SEC-28 | Operations | Log controls | Omit authentication secrets, reusable payment credentials and full customer contact details from system logs. |
| SEC-29 | Operations | Audit access | Log restricted report retrieval with staff, branch filters, event time and row count. |
| SEC-30 | Operations | Restore isolation | Prevent recovery drills from sending genuine payment requests, kitchen orders or customer notifications. |
| SEC-31 | Tenant isolation | Database role | The application connects with a role that owns no table and has no BYPASSRLS right. Every tenant table uses ENABLE and FORCE ROW LEVEL SECURITY. |
| SEC-32 | Tenant isolation | Transaction context | Set the tenant with a transaction-local setting at the start of each transaction. A missing setting returns zero rows and never falls back to a default tenant. |
| SEC-33 | Tenant isolation | Composite keys | Foreign keys between tenant tables include tenant_id so that a row cannot reference another company. |
| SEC-34 | Tenant isolation | Release gate | Two-company tests cover every endpoint, export, file link, live channel and job. One failure stops the release. |
| SEC-35 | Tenant isolation | Shared services | Redis keys, object paths, search filters and live channels start with the tenant ID, which is taken from the verified session and never from client input. |
| SEC-36 | Authentication | Realm separation | Tenant and platform tokens use different issuers, audiences and signing keys. |
| SEC-37 | Authentication | Attack limits | Limit sign-in by account, address and workspace. Ten failures in 15 minutes lock the account for 15 minutes without locking the whole workspace. |
| SEC-38 | Authentication | Token storage | Browser refresh tokens use HttpOnly, Secure, SameSite cookies limited to one workspace host. |
| SEC-39 | Platform access | No hidden access | There is no shared administrator password, no silent impersonation and no support route without an approved grant. |
| SEC-40 | Platform access | Two people | Plan exceptions, credit notes, restores, tenant erasure and immediate suspension need two different platform users. |
| SEC-41 | Payment | Subscription cards | Card details for subscriptions are entered only on the hosted page of the payment provider. The platform stores a token reference. |
| SEC-42 | Storage | Encryption | Encrypt databases, backups and files at rest. Encrypt second-factor and integration secrets with a key outside the database. |
| SEC-43 | Operations | Offline device | Encrypt offline data on the terminal, sign the price snapshot and lease, and erase local data after confirmed synchronization or revocation. |
| SEC-44 | Operations | Outgoing requests | Webhook delivery blocks private, loopback and metadata addresses after DNS resolution on every attempt. |
| SEC-45 | Operations | Independent test | An independent penetration test with at least two companies is passed before the first shared production launch and once a year. |

# 20. Reporting Requirements

Client reports RPT-01 to RPT-18 cover one company. They state outlet scope, trading date, cutoff, zone, channel and currency. RPT-19 to RPT-22, RPT-24, RPT-26 and RPT-28 are operator reports without client sales or guest data. RPT-23, RPT-25 and RPT-27 are available to the client for its own company. No report combines sales of different companies.

### 20.1 Report Catalogue

| Report ID | Report Title | Domain | Mandatory Parameters | Output Columns and Aggregations |
|---|---|---|---|---|
| RPT-01 | Daily outlet sales | Checks, splitting and receipts | Authorized branches, local date interval and cutoff | outlet, trading date, channel, net sales, tax, service |
| RPT-02 | Menu mix | Order entry and fulfillment | Authorized branches, local date interval and cutoff | item, size, units, net proceeds, share |
| RPT-03 | Modifier uptake | Order entry and fulfillment | Authorized branches, local date interval and cutoff | option, eligible units, selected units, revenue |
| RPT-04 | Table turnover | Tables and guest service | Authorized branches, local date interval and cutoff | area, occupied minutes, completed parties, covers |
| RPT-05 | Station preparation time | Kitchen and barista display | Authorized branches, local date interval and cutoff | station, daypart, quantity, elapsed seconds |
| RPT-06 | Void and remake log | Kitchen and barista display | Authorized branches, local date interval and cutoff | station, reason, original, replacement, approver |
| RPT-07 | Tender reconciliation | Payments and refunds | Authorized branches, local date interval and cutoff | method, currency, applied, returned, unmatched |
| RPT-08 | Drawer variance | Shift close and accounting | Authorized branches, local date interval and cutoff | terminal, cashier, currency, expected, counted, variance |
| RPT-09 | Ingredient inventory | Ingredients and outlet stock | Authorized branches, local date interval and cutoff | ingredient, location, base unit, physical, available |
| RPT-10 | Reorder list | Ingredients and outlet stock | Authorized branches, local date interval and cutoff | stock code, base units, available, threshold |
| RPT-11 | Recipe cost and margin | Recipes and batch preparation | Authorized branches, local date interval and cutoff | variant, recognized sales, actual input cost, contribution |
| RPT-12 | Waste analysis | Waste and stock counts | Authorized branches, local date interval and cutoff | ingredient, station, reason, quantity, cost |
| RPT-13 | Count variance | Waste and stock counts | Authorized branches, local date interval and cutoff | location, ingredient, expected, counted, variance |
| RPT-14 | Purchase fulfillment | Purchasing and branch transfers | Authorized branches, local date interval and cutoff | supplier, order, ordered, delivered, pending |
| RPT-15 | Delivery remittance | Pickup and delivery | Authorized branches, local date interval and cutoff | partner, order, gross, fees, expected, received |
| RPT-16 | Loyalty movement | Customers and loyalty | Authorized branches, local date interval and cutoff | member, earned, redeemed, reversed, current balance |
| RPT-17 | Transfer discrepancies | Purchasing and branch transfers | Authorized branches, local date interval and cutoff | source, destination, ingredient, sent, received, in transit |
| RPT-18 | Manager exceptions | Reporting and audit | Authorized branches, local date interval and cutoff | action, source, initiator, approver, result |
| RPT-19 | Recurring revenue | Subscriptions and billing | Month, plan | plan, active companies, billed outlets, monthly recurring amount |
| RPT-20 | Overdue accounts | Subscriptions and billing | As-of date | company, invoice, due date, days overdue, balance, next step |
| RPT-21 | Trials and conversion | Tenant onboarding | Trial start interval | started, converted, expired, conversion rate, median days |
| RPT-22 | Client losses | Tenant onboarding | Month | opening companies, closed, reason, loss rate |
| RPT-23 | Usage and limits | Plans and entitlements | Period, company | company, entitlement, used, peak, limit, percent |
| RPT-24 | Support performance | Platform administration | Date interval | severity, tickets, response on time, median resolution |
| RPT-25 | Support access log | Platform administration | Company, date interval | agent, ticket, approver, start, end, pages, refused actions |
| RPT-26 | Service availability | Platform administration | Month, component | component, scheduled minutes, down minutes, availability |
| RPT-27 | Offline trading | Offline continuity | Outlet, date interval | terminal, offline minutes, receipts, cash, conflicts, unused numbers |
| RPT-28 | Tenant isolation evidence | Data governance | Release or run date | table, row policy, forced, test result, last run |

### 20.2 Report Logic, Sources, Permissions and Currency Treatment

| Report ID | Formulas and logic | Source tables | Permission | Grouping and totals | Currency treatment |
|---|---|---|---|---|---|
| RPT-01 | Sum settled leaf checks less confirmed refunds. Exclude closed split parents and previews. | checks, check_lines, refunds | bil.checks:V | By branch and listed dimensions | Separate monetary columns by currency; display quantities in their base units. |
| RPT-02 | Group fulfilled paid quantities by variant and channel. Show free remakes separately. | orders, order_lines, variants | ord.orders:V | By branch and listed dimensions | Separate monetary columns by currency; display quantities in their base units. |
| RPT-03 | Divide distinct eligible drink units with a selected option by eligible units. Return unavailable for zero denominator. | line_options, order_lines | ord.line_options:V | By branch and listed dimensions | Separate monetary columns by currency; display quantities in their base units. |
| RPT-04 | Count completed parties and total guest covers by area. Preserve session lineage across moves. | table_sessions, dining_tables | flr.table_sessions:V | By branch and listed dimensions | Separate monetary columns by currency; display quantities in their base units. |
| RPT-05 | Measure start-to-ready seconds for completed items. Exclude queued cancellations and show p50 and p95. | tickets, ticket_items | kds.tickets:V | By branch and listed dimensions | Separate monetary columns by currency; display quantities in their base units. |
| RPT-06 | Group one root item and its replacement chain by reason. Count actual starts separately from customer charges. | ticket_items, remakes, waste | kds.ticket_items:V | By branch and listed dimensions | Separate monetary columns by currency; display quantities in their base units. |
| RPT-07 | Aggregate matched captures and confirmed refunds independently by provider reference before joining. | tenders, payment_events, refunds | pay.tenders:V | By branch and listed dimensions | Separate monetary columns by currency; display quantities in their base units. |
| RPT-08 | Opening float plus signed cash entries yields expected. Counted less expected gives difference. | cash_entries, shifts, closings | fin.cash_entries:V | By branch and listed dimensions | Separate monetary columns by currency; display quantities in their base units. |
| RPT-09 | Sum signed movements to cutoff by lot, excluding blocked lots from available quantity. | ingredients, lots, movements | inv.ingredients:V | By branch and listed dimensions | Separate monetary columns by currency; display quantities in their base units. |
| RPT-10 | Compare eligible balances with base-unit minimums and show open supply separately. | ingredients, lots, movements | inv.ingredients:V | By branch and listed dimensions | Separate monetary columns by currency; display quantities in their base units. |
| RPT-11 | Aggregate historical lot issues per sold item before joining net proceeds. Divide contribution by net proceeds when positive. | usage_events, lots, check_lines | rec.usage_events:V | By branch and listed dimensions | Separate monetary columns by currency; display quantities in their base units. |
| RPT-12 | Value lost material at posted lot cost; distinguish already issued waste from new inventory deductions. | waste, lots, ticket_items | cnt.waste:V | By branch and listed dimensions | Separate monetary columns by currency; display quantities in their base units. |
| RPT-13 | Compare the final accepted pass to cutoff, showing applied and pending corrections separately. | counts, count_lines, adjustments | cnt.counts:V | By branch and listed dimensions | Separate monetary columns by currency; display quantities in their base units. |
| RPT-14 | Compare approved quantities with accepted and reversed receipt rows in one unit per ingredient. | purchase_orders, goods_receipts | pur.purchase_orders:V | By branch and listed dimensions | Separate monetary columns by currency; display quantities in their base units. |
| RPT-15 | Compare gross less fees and confirmed credits with actual receipt. Flag unmatched references separately. | channel_orders, partner_settlements | dlv.channel_orders:V | By branch and listed dimensions | Separate monetary columns by currency; display quantities in their base units. |
| RPT-16 | Sum signed point events by customer across authorized outlets using unique event IDs. | point_events, customers | crm.point_events:V | By branch and listed dimensions | Separate monetary columns by currency; display quantities in their base units. |
| RPT-17 | Compare each outgoing line to confirmed arrival and unresolved quantity by transfer reference. | transfers, movements | pur.transfers:V | By branch and listed dimensions | Separate monetary columns by currency; display quantities in their base units. |
| RPT-18 | Group approvals by source event and actor, with separate counts of rejected and applied decisions. | audit_events, overrides, refunds | rpt.audit_events:V | By branch and listed dimensions | Separate monetary columns by currency; display quantities in their base units. |
| RPT-19 | Sum monthly price; annual contracts count annual price divided by 12. Growth annual USD 600 counts USD 50. Trials count zero. | subscriptions, plans, subscription_addons | sub.platform_invoices:V | By plan and month | Invoice currency; no conversion between currencies. |
| RPT-20 | Balance = total less confirmed payments and issued credits. Bands 1–14, 15–29, 30–89 and 90+ days. | platform_invoices, platform_payments, credit_notes, dunning_events | sub.dunning:V | By band | Invoice currency; no conversion between currencies. |
| RPT-21 | Converted trials divided by trials whose end date has passed. | subscriptions, tenants | ten.tenants:V | By month and plan | No money values. |
| RPT-22 | Closed companies divided by paying companies at the start of the month. | lifecycle_events, subscriptions | ten.lifecycle:V | By reason | No money values. |
| RPT-23 | Peak divided by effective limit. Unlimited shows no percentage. | usage_counters, plan_features, entitlement_overrides | pln.usage:V | By company | No money values. |
| RPT-24 | First responses within target divided by all tickets with a target. | support_tickets | pad.support_tickets:V | By severity and plan | No money values. |
| RPT-25 | One row per grant with counts from audit events. | support_grants, audit_events | pad.support_grants:V | By company | No money values. |
| RPT-26 | Scheduled less down minutes, divided by scheduled. 43.2 of 43,200 minutes down gives 99.90%. | incidents | pad.incidents:V | By component | No money values. |
| RPT-27 | Applied events by lease; unused numbers are reserved less used. | offline_leases, offline_batches, offline_events, sync_conflicts | off.batches:V | By outlet and terminal | Separate column by currency. |
| RPT-28 | Tables with forced policy and passed test divided by all tenant tables. Target is 100%. | tenants | dgv.isolation:V | By module | No money values. |

# 21. Integration Requirements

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

# 22. Acceptance Criteria

Use fictional data and at least two companies, BKK Coffee and Riverside Tea. For each test record the action, visible result, stored records and, where relevant, proof that the second company did not change. All tests for tenant isolation must pass before any shared production use.

### 22.1 Functional Acceptance Criteria

| AC ID | Capability | Traces To | Measurable Acceptance Criterion |
|---|---|---|---|
| AC-001 | Assign each outlet its own trading-day cutoff and time zone | FR-001; BR-IAM-01 | With a 04:00 cutoff a 01:30 sale belongs to the preceding trading date. |
| AC-002 | Protect the historical outlet identity on receipts | FR-002; BR-IAM-01 | Changing the branch display name leaves the last signed-off daily report intact. |
| AC-003 | Pair a register to one approved outlet | FR-003; BR-IAM-02 | A terminal paired to PP01 cannot open a drawer at SR01. |
| AC-004 | Invalidate a retired terminal's active access | FR-004; BR-IAM-02 | Its next authenticated posting request is denied. |
| AC-005 | Disable active staff sessions after account suspension | FR-005 | The suspended cashier's next operation fails on both terminals. |
| AC-006 | Require a second factor for administrative work | FR-006 | Password-only access cannot change the outlet permissions. |
| AC-007 | Restrict staff duties by active outlet and role | FR-007 | A PP01 barista cannot read SR01 payment records. |
| AC-008 | Expire temporary cover at the configured instant | FR-008 | A cover period ending at 18:00 denies a request at exactly 18:00. |
| AC-009 | Publish bilingual menu names and a preparation destination | FR-009; BR-MNU-01 | A published latte appears in English and Khmer with the same item ID. |
| AC-010 | Keep retired dishes on historical checks | FR-010; BR-MNU-01 | Retiring a sandwich removes it from new orders and preserves past receipts. |
| AC-011 | Resolve the price and recipe for the selected size | FR-011; BR-MNU-02 | Selecting a large latte displays USD 3.00 and the large-cup recipe. |
| AC-012 | Prevent accidental substitutions between sizes | FR-012; BR-MNU-02 | A sold-out large variant leaves the available regular variant selectable. |
| AC-013 | Enforce minimum and maximum option counts before sending | FR-013 | A required one-of-one milk group rejects both zero and two selections. |
| AC-014 | Preserve display order for fast counter entry | FR-014 | The configured milk group appears before optional extras. |
| AC-015 | Carry the charged option and its ingredient changes into preparation | FR-015; BR-MNU-04 | One extra shot adds USD 0.50 and 9 g of coffee to the selected drink. |
| AC-016 | Replace the default ingredient when an alternative is selected | FR-016; BR-MNU-04 | Oat substitution removes 180 ml dairy and adds 180 ml oat drink. |
| AC-017 | Channel availability | FR-017 | A breakfast-only product is absent after its end time and a stale tablet cannot submit it. |
| AC-018 | Meal deal routing | FR-018 | A coffee and sandwich combo at USD 7 produces two station items, one USD 7 charge and one issue per prepared component. |
| AC-019 | Resolve a single effective price book by channel, outlet and time | FR-019; BR-PRC-01 | An 11:00 dine-in order cannot inherit a delivery-only price. |
| AC-020 | Reject overlapping rules with identical priority | FR-020; BR-PRC-01 | Two live USD counter books for the same period cannot both publish. |
| AC-021 | Apply one eligible offer to qualifying quantities under a declared stacking policy | FR-021; BR-PRC-02 | Two eligible drinks trigger one USD 1 basket discount. |
| AC-022 | Use a half-open promotional window | FR-022; BR-PRC-02 | An offer ending at 11:00 is excluded at exactly 11:00. |
| AC-023 | Calculate service charges using the configured discounted base | FR-023 | An illustrative 5% service charge on USD 10 is USD 0.50. |
| AC-024 | Separate inclusive tax from additional tax | FR-024 | An illustrative USD 11 tax-inclusive total at 10% yields USD 10 net and USD 1 tax. |
| AC-025 | Require independent approval above the cashier's discount ceiling | FR-025 | A USD 2 override with a USD 1 limit stays pending until approved. |
| AC-026 | Retain the exact before-and-after amounts | FR-026 | A USD 4 line reduced to USD 3 retains the USD 1 adjustment and its author. |
| AC-027 | Group tables by outlet and service area | FR-027; BR-FLR-01 | The terrace filter shows only tables assigned to that terrace. |
| AC-028 | Retire an empty area without removing table history | FR-028; BR-FLR-01 | A former terrace check still identifies its original area. |
| AC-029 | Serialize opening a table session across serving devices | FR-029; BR-FLR-02 | Two simultaneous starts on table T04 create one active service session. |
| AC-030 | Warn before seating more guests than configured capacity | FR-030; BR-FLR-02 | A party of five at a four-seat table requires acknowledgment. |
| AC-031 | Transfer an open party without reissuing sent food | FR-031 | Moving T04 to T08 preserves its lines and creates zero new kitchen tickets. |
| AC-032 | Combine compatible open sessions while preserving origin references | FR-032 | Merging two unpaid tables keeps both original session IDs in the history. |
| AC-033 | Assign individual items to guest seats for bill splitting | FR-033 | Moving one of two identical drinks to seat 2 leaves one drink on seat 1. |
| AC-034 | Retain unassigned shared items until explicitly allocated | FR-034 | A table cannot finish splitting while a shared dessert remains unallocated. |
| AC-035 | Support dine-in, takeaway and delivery with channel-specific required fields | FR-035; BR-ORD-01 | A takeaway order receives a pickup reference without requiring a dining table. |
| AC-036 | Send only unsent changes on the next submission | FR-036; BR-ORD-01 | Adding one cake to two previously sent drinks releases exactly one new preparation item. |
| AC-037 | Snapshot price, route and requested preparation for each order line | FR-037; BR-ORD-02 | Changing tomorrow's latte price leaves today's sent line at USD 3.00. |
| AC-038 | Preserve the original revision when editing sent food | FR-038; BR-ORD-02 | Changing one sent drink creates a linked amendment requiring station acknowledgment. |
| AC-039 | Persist each option separately from free-text instructions | FR-039 | An extra shot and a no-ice note appear distinctly on the station ticket. |
| AC-040 | Reject options belonging to another menu item | FR-040 | An espresso-only option cannot be attached to a sandwich. |
| AC-041 | Show completed and outstanding station items before handoff | FR-041 | One ready drink and one cooking sandwich show a partially ready order. |
| AC-042 | Record the person and time responsible for release | FR-042 | Repeating the same pickup confirmation leaves one completed handoff. |
| AC-043 | Payment and release sequence | FR-043 | A USD 10 prepay order with only USD 4 applied releases zero tickets. The matched USD 6 completion permits one release. |
| AC-044 | Special preparation notes | FR-044 | A flagged note appears on the assigned station revision and remains pending until acknowledged by a staff member. |
| AC-045 | Route drinks and hot food to distinct assigned preparation stations | FR-045; BR-KDS-01 | A latte reaches Bar and a sandwich reaches Kitchen with the same order number. |
| AC-046 | Use an approved fallback route when the display is unavailable | FR-046; BR-KDS-01 | One failed display delivery queues a single fallback print or supervisor alert. |
| AC-047 | Deduplicate ticket dispatch by order, station and send revision | FR-047; BR-KDS-02 | Repeating the same send three times leaves one logical ticket per station. |
| AC-048 | Retain elapsed preparation time across screen refresh | FR-048; BR-KDS-02 | A ticket started at 10:00 and finished at 10:06 shows six minutes. |
| AC-049 | Commit one preparation start and one ingredient issue per item revision | FR-049; BR-KDS-03 | Two devices starting the same latte deduct its ingredients once. |
| AC-050 | Distinguish cancellation before preparation from disposal after start | FR-050; BR-KDS-03 | An untouched cancelled drink has zero issue and a started discarded drink has one recorded loss. |
| AC-051 | Link a replacement to its original preparation item and reason | FR-051 | A remake creates one replacement ticket item and no new customer charge. |
| AC-052 | Charge inventory for actual replacement consumption | FR-052 | Two completed preparations of an 18 g drink consume 36 g in total. |
| AC-053 | Prep delay escalation | FR-053 | A 10:00 send acknowledged at 10:02 and ready at 10:08 shows two minutes to acknowledgment and eight minutes total. |
| AC-054 | Recover missed station work | FR-054 | After a fallback print is acknowledged, reconnecting the screen preserves the original send reference and does not create a second order. |
| AC-055 | Recalculate amounts from server-side line and pricing snapshots | FR-055; BR-BIL-01 | Two USD 3 lattes, one USD 0.50 extra shot and one USD 4.50 sandwich total USD 11 before discount. |
| AC-056 | Block closure while any unapplied balance remains | FR-056; BR-BIL-01 | A USD 10 bill with USD 4 settled remains open for USD 6. |
| AC-057 | Allocate each ordered quantity once across active checks | FR-057; BR-BIL-02 | A line for two drinks split one each cannot support a third allocation. |
| AC-058 | Distribute order discounts without losing the final minor unit | FR-058; BR-BIL-02 | Three shares of USD 1 discount sum exactly to USD 1. |
| AC-059 | Split an open check by guest, selected item or amount | FR-059; BR-BIL-03 | Splitting USD 10 equally three ways yields USD 3.33, USD 3.33 and USD 3.34. |
| AC-060 | Protect paid portions from reassignment | FR-060; BR-BIL-03 | A settled child check cannot be merged into another open balance. |
| AC-061 | Generate one numbered final receipt for each settled check | FR-061 | A receipt preview cannot consume a final receipt number. |
| AC-062 | Reprint a historical receipt without posting another tender | FR-062 | Two reprints retain the same number and zero additional cash movements. |
| AC-063 | Complimentary item | FR-063 | A fully comped USD 3 latte contributes zero guest proceeds but retains its 18 g coffee issue. |
| AC-064 | Close split parents | FR-064 | Three child payments of USD 3.33, 3.33 and 3.34 report USD 10 once and release the shared table. |
| AC-065 | Settle a check using a combination of verified tenders | FR-065; BR-PAY-01 | USD 4 cash and USD 6 verified QR settle USD 10 with no balance. |
| AC-066 | Separate cash received from cash applied | FR-066; BR-PAY-01 | USD 12 tendered on a USD 10 bill returns USD 2 change. |
| AC-067 | Authenticate provider events and match merchant, amount and currency | FR-067; BR-PAY-02 | A verified USD 5 event cannot complete a USD 6 QR intent. |
| AC-068 | Record a successful callback only once | FR-068; BR-PAY-02 | Three identical callbacks post one applied amount and one settlement reference. |
| AC-069 | Cap approved refunds by the remaining captured amount | FR-069; BR-PAY-03 | A USD 6 tender with a prior USD 2 refund has USD 4 available. |
| AC-070 | Keep financial refunds independent of ingredient returns | FR-070; BR-PAY-03 | Refunding a served latte creates no positive milk or bean movement. |
| AC-071 | Snapshot the authorized conversion rate with each foreign tender | FR-071 | USD 10 at illustrative KHR 4000 per USD is KHR 40000. |
| AC-072 | Preserve transaction rate after subsequent currency changes | FR-072 | An updated rate of 4100 leaves the original KHR 40000 receipt unchanged. |
| AC-073 | Version recipes before changing their ingredient requirements | FR-073; BR-REC-01 | A sent latte using revision 1 retains its 18 g requirement after revision 2 is published. |
| AC-074 | Prevent two effective recipes for the same variant and preparation time | FR-074; BR-REC-01 | Overlapping live recipe versions cannot publish. |
| AC-075 | Convert each recipe component to the ingredient's base unit | FR-075; BR-REC-02 | A component recorded as 0.180 L deducts 180 ml per serving. |
| AC-076 | Reject an incompatible unit without an approved conversion | FR-076; BR-REC-02 | A milk recipe cannot silently convert grams to ml. |
| AC-077 | Consume source lots and create the actual prepared yield together | FR-077 | A syrup batch yielding 900 ml creates exactly 900 ml available for use. |
| AC-078 | Use actual yield to calculate the prepared unit cost | FR-078 | USD 4.50 total cost over 900 ml produces USD 0.005 per ml. |
| AC-079 | Apply the frozen recipe and selected substitutions at preparation start | FR-079; BR-REC-04 | Two 18 g lattes plus one 9 g extra shot consume 45 g of beans. |
| AC-080 | Reverse only an authorized unconsumed issue | FR-080; BR-REC-04 | A proven duplicate manual issue of 18 g is corrected by one linked positive 18 g movement. |
| AC-081 | Track each ingredient in its designated base unit and purchase pack size | FR-081; BR-INV-01 | Receiving two 1 kg coffee bags creates 2000 g of beans. |
| AC-082 | Flag available stock at or below its configured reorder point | FR-082; BR-INV-01 | At 1955 g available and a 2000 g threshold the ingredient appears for replenishment. |
| AC-083 | Allocate eligible lots in earliest-expiry order with a stable tie-breaker | FR-083; BR-INV-02 | A 20 g issue uses the earlier eligible lot before a later one. |
| AC-084 | Exclude quarantined or expired lots from allocation | FR-084; BR-INV-02 | A quarantined 500 g bag contributes zero available grams. |
| AC-085 | Append signed movements for receipts, usage, transfer, waste and approved adjustments | FR-085 | A 2000 g receipt less 45 g usage leaves 1955 g before other movements. |
| AC-086 | Preserve original movements when correcting an error | FR-086 | Reversal of a mistaken 5 g issue retains both entries and restores 5 g. |
| AC-087 | Separate store, prep, quarantine and transit balances | FR-087 | A stockroom receipt leaves the bar bin unchanged until transfer. |
| AC-088 | Prevent retirement while any ingredient balance remains | FR-088 | A location with 1 ml remaining cannot be retired. |
| AC-089 | Require an approved supplier for new purchase commitments | FR-089; BR-PUR-01 | A suspended supplier is excluded from new orders. |
| AC-090 | Retain historic delivery references after suspension | FR-090; BR-PUR-01 | An existing receipt still displays the supplier used when accepted. |
| AC-091 | Authorize order quantities and prices before receiving | FR-091; BR-PUR-02 | An unapproved order cannot receive stock. |
| AC-092 | Track outstanding quantities after partial receipt | FR-092; BR-PUR-02 | Ten coffee bags ordered and six accepted leave four outstanding. |
| AC-093 | Post received ingredients and cost by accepted quantity and pack conversion | FR-093 | Two accepted USD 12 bags of 1 kg each create 2000 g valued at USD 24. |
| AC-094 | Deduplicate supplier delivery references within a merchant | FR-094 | Replaying one delivery note cannot create a second stock receipt. |
| AC-095 | Track stock between dispatch and destination acceptance | FR-095 | Sending 1000 g decreases the origin by 1000 g and increases transit by 1000 g. |
| AC-096 | Keep unresolved differences visible at the destination | FR-096 | Receiving 950 g from 1000 g leaves a 50 g discrepancy for investigation. |
| AC-097 | Distinguish unissued stock waste from ingredients already consumed in preparation | FR-097; BR-CNT-01 | Logging a discarded prepared latte records loss without issuing its ingredients twice. |
| AC-098 | Require a reason and unit for spoilage | FR-098; BR-CNT-01 | A 50 ml milk write-off missing a reason cannot post. |
| AC-099 | Preserve a count snapshot and isolate movements after its cutoff | FR-099; BR-CNT-02 | A transfer received after cutoff is absent from the original book balance. |
| AC-100 | Hide expected quantities from blind counters | FR-100; BR-CNT-02 | A counting clerk cannot see expected grams before submission. |
| AC-101 | Calculate variance as observed less expected in the base unit | FR-101 | 1945 g counted against 1955 g expected produces a minus 10 g variance. |
| AC-102 | Track a second observation separately from the original | FR-102 | A recount creates pass 2 and keeps pass 1 visible to the reviewer. |
| AC-103 | Require independent authorization for a stock correction | FR-103 | A requester cannot approve their own minus 10 g correction. |
| AC-104 | Post one adjustment against an approved variance | FR-104 | Replaying the correction leaves the final balance at 1945 g. |
| AC-105 | Allow anonymous sales without forcing loyalty enrollment | FR-105; BR-CRM-01 | A guest check completes without a customer ID. |
| AC-106 | Review possible duplicates before merging customer profiles | FR-106; BR-CRM-01 | Two matching phone numbers never trigger automatic point transfers. |
| AC-107 | Define eligible net spend and award rounding by program version | FR-107; BR-CRM-02 | An illustrative one point per whole USD on USD 10 eligible spend earns 10 points. |
| AC-108 | Exclude service charge and tax when the program specifies net food value | FR-108; BR-CRM-02 | A USD 10 food bill plus USD 0.50 service still earns 10 fixture points. |
| AC-109 | Record award and redemption events once per business reference | FR-109 | Two settlement notifications for one eligible USD 10 check yield 10 points total. |
| AC-110 | Reverse the appropriate points after a partial refund | FR-110 | Refunding USD 4 of the example eligible USD 10 reverses four points. |
| AC-111 | Separate pickup notices from promotional opt-ins | FR-111 | A marketing opt-out leaves an independently requested pickup notice eligible. |
| AC-112 | Verify current permission at dispatch | FR-112 | A queued promotional message is suppressed if consent was withdrawn. |
| AC-113 | Deduplicate external orders using outlet, channel and partner reference | FR-113; BR-DLV-01 | Two arrivals of EXT17 create one internal order. |
| AC-114 | Confirm availability and totals before accepting partner fulfillment | FR-114; BR-DLV-01 | An unmapped menu code enters review without firing a ticket. |
| AC-115 | Show a pickup reference without exposing guest details | FR-115; BR-DLV-02 | The public board shows A017 and no phone number or full name. |
| AC-116 | Remove collected orders promptly from the ready list | FR-116; BR-DLV-02 | Completing pickup A017 leaves zero active announcements for that order. |
| AC-117 | Record courier handoff separately from delivery completion | FR-117 | One courier pickup changes the order to dispatched and delivery proof closes it. |
| AC-118 | Limit address visibility to authorized delivery staff | FR-118 | A kitchen station response omits address and phone fields. |
| AC-119 | Record platform fees separately from gross food sales | FR-119; BR-DLV-04 | USD 20 gross less USD 3 platform fee yields USD 17 expected remittance. |
| AC-120 | Flag missing or short provider settlement | FR-120; BR-DLV-04 | USD 16 received against USD 17 expected opens a USD 1 exception. |
| AC-121 | Restrict a register and currency to one open drawer session | FR-121; BR-FIN-01 | Two simultaneous shift starts for the same USD till produce one open shift. |
| AC-122 | Preserve outlet trading date across a midnight shift | FR-122; BR-FIN-01 | A 01:30 transaction remains on the designated prior business date. |
| AC-123 | Post signed movements for cash sales, refunds, payouts and drops | FR-123; BR-FIN-02 | A USD 4 cash portion increases expected cash by USD 4. |
| AC-124 | Exclude verified QR tenders from physical drawer amounts | FR-124; BR-FIN-02 | The USD 6 QR portion has zero effect on counted notes. |
| AC-125 | Calculate drawer difference using cash movements and opening float | FR-125; BR-FIN-03 | USD 50 opening plus USD 4 cash less USD 2 payout gives USD 52 expected and USD 51 counted gives minus USD 1. |
| AC-126 | Keep unexplained differences open for review | FR-126; BR-FIN-03 | A cashier cannot close their own unresolved shortage without the required disposition. |
| AC-127 | Balance each accounting export event within one currency | FR-127 | A USD 10 sale posts USD 4 drawer cash and USD 6 clearing against USD 10 sales. |
| AC-128 | Preserve event identifiers on repeated exports | FR-128 | Re-exporting a trading day retains all original journal IDs. |
| AC-129 | Apply the assigned outlet and cost-visibility policy to reports | FR-129; BR-RPT-01 | A single-branch viewer cannot include another outlet's sales. |
| AC-130 | Retain filter and cutoff evidence for a saved report | FR-130; BR-RPT-01 | A later refund changes a new run while the earlier snapshot remains reproducible. |
| AC-131 | Log changes to prices, recipes, comps, voids, refunds and approvals | FR-131; BR-RPT-02 | One supervisor comp records initiator, approver, amount and reason. |
| AC-132 | Avoid storing payment credentials in audit detail | FR-132; BR-RPT-02 | A test export contains zero full payment secrets or reusable tokens. |
| AC-133 | Stage menu, recipe and opening inventory data before live activation | FR-133 | A recipe with a missing ingredient blocks its affected import batch. |
| AC-134 | Preserve stable source keys on replay | FR-134 | Reimporting ten identical menu records adds zero duplicates. |
| AC-135 | Queue station and receipt output durably alongside the source transaction | FR-135 | A printer outage leaves a recoverable job for a completed sale. |
| AC-136 | Retry output without repeating a business event | FR-136 | Reprinting a station ticket creates no new recipe issue or charge. |
| AC-137 | Provision a workspace from one command | FR-137; BR-TEN-01 | A platform administrator submits one form and all seven steps complete within 60 seconds; the owner receives one invitation. |
| AC-138 | Resume a failed provisioning run | FR-138; BR-TEN-01 | A run stopped at the outlet step and retried three times leaves one tenant, one outlet and one owner invitation. |
| AC-139 | Start with an empty company profile | FR-139; BR-TEN-02 | A new workspace shows empty profile fields; posting a receipt before completion returns 409 PROFILE_INCOMPLETE; no field contains ICT BMC data. |
| AC-140 | Resolve the workspace from its address | FR-140; BR-AUT-01 | bkkcoffee.pos.example opens only the BKK Coffee workspace; an unknown host returns a neutral 404 page. |
| AC-141 | Verify a custom address | FR-141 | An unverified host is refused; verification with the published DNS record activates it within 10 minutes. |
| AC-142 | Control tenant status changes | FR-142; BR-TEN-03 | A direct change from closed to active returns 409 INVALID_STATE; each accepted change adds one lifecycle event. |
| AC-143 | Protect open service during a status change | FR-143; BR-TEN-03 | A suspension ordered at 19:30 takes effect at 04:00; checks open at 19:30 can be settled and the shift closed. |
| AC-144 | Guide the owner to go live | FR-144 | With four of five mandatory tasks complete the live mark is refused and the missing task is named. |
| AC-145 | List tenants for platform staff | FR-145; BR-PAD-02 | A search over 1,000 tenants returns within 1 second at p95; the response has no sales total, guest name or phone. |
| AC-146 | Self sign-up (optional feature) | FR-146; BR-TEN-04 | An unconfirmed request expires after 48 hours; a reserved or used workspace address is refused; ten requests per hour per address is the limit. |
| AC-147 | Publish versioned plans | FR-147; BR-PLN-01 | Changing Growth from USD 60 creates version 2; a client on version 1 still renews at USD 60. |
| AC-148 | Attach limits and features to a plan | FR-148; BR-PLN-02 | Starter has max_outlets 1 and max_terminals 2; a feature without a row is treated as disabled. |
| AC-149 | Enforce limits on the server | FR-149; BR-PLN-02 | Two simultaneous requests for the last terminal create one terminal; the other returns 409 PLAN_LIMIT_REACHED. |
| AC-150 | Hide and refuse modules outside the plan | FR-150; BR-PLN-02 | A Starter user does not see Customers and loyalty; a direct API call returns 403 FEATURE_NOT_IN_PLAN. |
| AC-151 | Never block a sale for a plan limit | FR-151; BR-PLN-03 | At 130% of the plan's advised order volume every order is accepted and the owner sees one usage notice. |
| AC-152 | Show usage against limits | FR-152 | Four of five staff places used shows 80% and one warning; the warning is not repeated in the same period. |
| AC-153 | Grant a time-limited exception | FR-153; BR-PLN-04 | The proposer cannot approve; after the end date the plan limit applies again without manual action. |
| AC-154 | Sell add-ons | FR-154 | One EXTRA_TERMINAL raises the terminal limit from 2 to 3 immediately and adds one line to the next invoice. |
| AC-155 | Run a trial | FR-155; BR-SUB-01 | A trial started on 1 March 2027 ends on 15 March 2027; a second trial for the same company needs platform approval. |
| AC-156 | Convert a trial to a paid subscription | FR-156; BR-SUB-01 | Menu items, orders and staff counts are equal before and after conversion. |
| AC-157 | Calculate the renewal invoice | FR-157; BR-SUB-02 | Growth with five outlets is USD 90.00 plus example tax 10% USD 9.00, total USD 99.00. |
| AC-158 | Create one invoice per period | FR-158; BR-SUB-02 | Running the billing job five times for March 2027 creates one renewal invoice. |
| AC-159 | Change plan with a price preview | FR-159; BR-SUB-03 | With 15 of 30 days left, Starter to Growth shows USD 17.50 plus example tax USD 1.75, total USD 19.25. |
| AC-160 | Apply a downgrade at period end | FR-160; BR-SUB-03 | A client with three outlets cannot move to Starter; the message names the outlets limit of 1. |
| AC-161 | Record a manual payment | FR-161; BR-SUB-04 | A USD 99.00 transfer changes the invoice from issued to paid; a USD 60.00 transfer leaves USD 39.00 due. |
| AC-162 | Accept verified provider payments | FR-162; BR-SUB-04 | Five copies of one event apply USD 99.00 once; an event for USD 90.00 on a USD 99.00 invoice goes to review. |
| AC-163 | Follow up unpaid invoices | FR-163; BR-SUB-05 | For an invoice due 8 March 2027, restriction is scheduled for 23 March, suspension for 7 April and closure for 6 June. |
| AC-164 | Restore service after payment | FR-164; BR-SUB-05 | A suspended owner pays USD 99.00; the workspace accepts a new order within five minutes and no data is lost. |
| AC-165 | Issue credit notes | FR-165; BR-SUB-06 | A 5% service credit on USD 90.00 is USD 4.50 plus example tax USD 0.45, total USD 4.95; the invoice stays unchanged. |
| AC-166 | Cancel without a sales call | FR-166 | Cancelling on 10 March for a period ending 1 April keeps full service until 1 April. |
| AC-167 | Show billing to the client | FR-167; BR-TEN-05 | Owner of tenant A requesting an invoice of tenant B receives 404. |
| AC-168 | Sign in within one workspace | FR-168; BR-AUT-01 | Two companies each have a user named admin; each password opens only its own workspace. |
| AC-169 | Bind each session to one tenant | FR-169; BR-AUT-02 | A token from tenant A sent to tenant B returns 401 and creates a security event. |
| AC-170 | Return a neutral sign-in failure | FR-170 | Median response times of 200 unknown-name and 200 wrong-password attempts differ by less than 50 ms. |
| AC-171 | Rotate refresh tokens | FR-171 | Reusing a replaced token ends all sessions in that family. |
| AC-172 | Require a second factor | FR-172; BR-AUT-03 | An owner without a verified factor can reach only the enrolment page. |
| AC-173 | Reset a password safely | FR-173 | A second use and a use after 31 minutes are both refused. |
| AC-174 | Invite staff | FR-174; BR-AUT-04 | The invitation expires after seven days and cannot grant a platform role. |
| AC-175 | Tighten security policy | FR-175; BR-AUT-03 | A minimum length of 14 is saved; a value of 8 returns 422. |
| AC-176 | End sessions remotely | FR-176 | A revoked session fails on its next request, within 60 seconds at most. |
| AC-177 | Enterprise single sign-on (optional feature) | FR-177 | A test sign-in must pass before enabling; one owner keeps a password for emergency access. |
| AC-178 | Separate platform staff from client staff | FR-178; BR-PAD-01 | A platform token is refused by every tenant endpoint and a tenant token by every platform endpoint. |
| AC-179 | Require client approval for support access | FR-179; BR-PAD-02 | Without approval the agent receives 403; the approval names the agent, ticket and end time. |
| AC-180 | Limit support access | FR-180; BR-PAD-02 | A write command returns 403; phone 012 345 678 is shown as 012 *** 678; access ends at the stated time. |
| AC-181 | Show support access to the client | FR-181; BR-PAD-02 | After a 25-minute access the owner sees one entry with all opened pages. |
| AC-182 | Manage support tickets | FR-182 | A critical ticket on Growth shows a first-response target of one hour; a missed target alerts the support lead. |
| AC-183 | Monitor tenant health | FR-183 | A tenant with an error rate above 2% for 10 minutes appears at the top of the list. |
| AC-184 | Announce changes and incidents | FR-184 | With the API stopped, the status page still loads and shows the current incident. |
| AC-185 | Release features gradually | FR-185 | At 10% the same tenants stay selected after restart; setting 0% disables the feature within 60 seconds. |
| AC-186 | Audit platform actions | FR-186; BR-PAD-01 | Changing one stored row makes the chain check fail at that row. |
| AC-187 | Set offline limits | FR-187; BR-OFF-01 | Default limits are 8 hours and USD 500.00 per terminal; the setting is off until the owner accepts the risk note. |
| AC-188 | Prepare each terminal in advance | FR-188; BR-OFF-02 | Terminal T1 holds numbers 1001–1200 and a snapshot not older than 15 minutes. |
| AC-189 | Continue cash sales offline | FR-189; BR-OFF-01 | With the internet disconnected for two hours, 12 cash sales totalling USD 84.00 complete with 12 different receipt numbers. |
| AC-190 | Refuse unsafe offline actions | FR-190; BR-OFF-01 | Each refused action shows its reason in English and Khmer; no pending tender is created. |
| AC-191 | Synchronize once and in order | FR-191; BR-OFF-02 | Uploading the same 12 receipts twice leaves 12 receipts and USD 84.00 cash. |
| AC-192 | Keep the price charged offline | FR-192; BR-OFF-02 | A latte sold offline at USD 3.00 stays USD 3.00 although the price became USD 3.20 during the outage. |
| AC-193 | Send differences to a supervisor | FR-193; BR-OFF-03 | A sale that needs 45 g when 30 g remains is posted and one negative-stock conflict of 15 g is opened. |
| AC-194 | Stop shift close with unsynced sales | FR-194; BR-OFF-03 | Closing with two unsynced receipts returns 409 UNSYNCED_EVENTS and names the terminal. |
| AC-195 | Enforce tenant isolation in the database | FR-195; BR-TEN-05 | A query without tenant context returns zero rows; an insert for another tenant fails; the catalogue check covers 100% of tenant tables. |
| AC-196 | Export all client data | FR-196; BR-DGV-01 | The archive has one CSV per table, stored files, row counts and checksums, and is ready within 4 hours for 5 GB. |
| AC-197 | Erase a closed workspace | FR-197; BR-DGV-02 | A tenant closed on 6 June 2027 is erased from 4 September 2027; the certificate lists row counts and zero remaining rows. |
| AC-198 | Erase one guest | FR-198; BR-DGV-02 | Name, phone and address become empty; the sales total for the day is unchanged. |
| AC-199 | Restore one tenant only | FR-199; BR-DGV-03 | A restore of tenant A finishes within 4 hours; checksums of tenant B are identical before and after. |
| AC-200 | Apply retention periods | FR-200; BR-DGV-02 | Sign-in records older than 12 months are removed by the monthly job; held records stay. |
| AC-201 | Separate files, cache and jobs by tenant | FR-201; BR-TEN-05 | A signed file link of tenant A changed to a tenant B path is refused; a job without a tenant identity does not run. |
| AC-202 | Issue scoped API keys (optional feature) | FR-202; BR-DEV-01 | The secret is shown once; a revoked key fails within 60 seconds; a key cannot hold a permission its creator lacks. |
| AC-203 | Limit API use fairly (optional feature) | FR-203; BR-DEV-01 | Above 300 requests per minute the key receives 429 with Retry-After; counter sales of all tenants stay within target. |
| AC-204 | Send signed webhooks (optional feature) | FR-204; BR-DEV-02 | A receiver that fails twice gets the event on the third attempt with the same event ID; after 8 failures the owner is alerted. |
| AC-205 | Refuse unsafe webhook addresses (optional feature) | FR-205; BR-DEV-02 | http://shop.example and https://10.0.0.5 both return 422; the address is checked again at each delivery. |

### 22.2 Non-Functional and Security Acceptance Criteria

| AC ID | Capability | Traces To | Measurable Acceptance Criterion |
|---|---|---|---|
| AC-NFR-01 | Performance: Concurrent users | NFR-01 | Proposed pilot load is 30 active tills, 20 service tablets and 20 station screens across five outlets for 30 minutes, with fewer than 1% server errors. Verified by: Load test (k6/Locust) on the reference dataset; results recorded per endpoint. |
| AC-NFR-02 | Performance: Large dataset handling | NFR-02 | With 2 million historical checks and 10 million order lines, exact receipt lookup completes within 1 second at p95. Verified by: Load test (k6/Locust) on the reference dataset; results recorded per endpoint. |
| AC-NFR-03 | Performance: Menu browsing | NFR-03 | Load a cached 300-item outlet menu within 1.5 seconds at p95 on the approved terminal. Verified by: Load test (k6/Locust) on the reference dataset; results recorded per endpoint. |
| AC-NFR-04 | Performance: Basket totals | NFR-04 | Recalculate 25 lines with options, offers and service charges within 500 ms at p95. Verified by: Load test (k6/Locust) on the reference dataset; results recorded per endpoint. |
| AC-NFR-05 | Performance: Station delivery | NFR-05 | Display a committed send on every connected destination within 2 seconds at p95 under pilot load. Verified by: Load test (k6/Locust) on the reference dataset; results recorded per endpoint. |
| AC-NFR-06 | Performance: Cash checkout | NFR-06 | Commit a ten-line cash transaction within 2 seconds at p95, excluding paper output. Verified by: Load test (k6/Locust) on the reference dataset; results recorded per endpoint. |
| AC-NFR-07 | Performance: Close report | NFR-07 | Calculate a 1,000-entry register summary within 5 seconds at p95. Verified by: Load test (k6/Locust) on the reference dataset; results recorded per endpoint. |
| AC-NFR-08 | Availability: Trading availability | NFR-08 | Proposed monthly availability is 99.5% for ordering, preparation acknowledgment and settlement during scheduled trading hours. Verified by: Monitoring report over a 30-day pilot. |
| AC-NFR-09 | Availability: Printer fault | NFR-09 | A disconnected printer shall leave every posted receipt retrievable throughout a 30-minute fault drill. Verified by: Monitoring report over a 30-day pilot. |
| AC-NFR-10 | Reliability: Kitchen replay | NFR-10 | One hundred identical submit retries produce one logical ticket per required station and revision. Verified by: Fault-injection and restore tests. |
| AC-NFR-11 | Reliability: Concurrent editing | NFR-11 | In 50 simultaneous line-edit pairs, preserve one valid revision and show a conflict for each stale write. Verified by: Fault-injection and restore tests. |
| AC-NFR-12 | Reliability: Prep event replay | NFR-12 | One hundred replays of the same production start yield one set of component issues. Verified by: Fault-injection and restore tests. |
| AC-NFR-13 | Reliability: Callback replay | NFR-13 | Repeated delivery of one payment success 100 times yields one posted tender. Verified by: Fault-injection and restore tests. |
| AC-NFR-14 | Reliability: Open shift recovery | NFR-14 | Recover pending checks and their current station status within 60 seconds after terminal reconnection on the pilot network. Verified by: Fault-injection and restore tests. |
| AC-NFR-15 | Reliability: Partial payment | NFR-15 | Across 20 injected disconnects between tenders, recover each previously applied amount and the exact unpaid remainder. Verified by: Fault-injection and restore tests. |
| AC-NFR-16 | Scalability: Peak ordering | NFR-16 | At twice the reference ordering load with extra workers, station delivery stays below 4 seconds at p95. Verified by: Scale-out test adding API replicas. |
| AC-NFR-17 | Maintainability: Menu revisions | NFR-17 | Run fixed-price, modifier, combo, recipe substitution and historical reprint fixtures on every price-engine release. Verified by: CI quality gates and code review checklist. |
| AC-NFR-18 | Maintainability: Schema upgrades | NFR-18 | Rehearse forward migration and roll back to a compatible recovery point using a prior-release copy before launch. Verified by: CI quality gates and code review checklist. |
| AC-NFR-19 | Usability: Counter speed | NFR-19 | Four of five trained cashiers enter two modified drinks and a sandwich and settle cash within 60 seconds. Verified by: UAT timed tasks with 5 trained users. |
| AC-NFR-20 | Usability: Bar task | NFR-20 | Five pilot baristas can identify the extra-shot drink and its milk selection in ten mixed tickets without opening the financial check. Verified by: UAT timed tasks with 5 trained users. |
| AC-NFR-21 | Usability: Table service | NFR-21 | Four of five trained servers move a party and add one round within 45 seconds without resending the first round. Verified by: UAT timed tasks with 5 trained users. |
| AC-NFR-22 | Accessibility: Keyboard | NFR-22 | Complete menu search, modifier choice, payment and reprint using keyboard navigation alone. Verified by: axe automated scan and manual keyboard review. |
| AC-NFR-23 | Accessibility: Status | NFR-23 | Display text labels alongside color for pending, preparing, ready, late and cancelled items. Verified by: axe automated scan and manual keyboard review. |
| AC-NFR-24 | Accessibility: Touch controls | NFR-24 | Use a proposed minimum 44 by 44 CSS pixel target for primary station and checkout actions on supported touch screens. Verified by: axe automated scan and manual keyboard review. |
| AC-NFR-25 | Compatibility: Browser matrix | NFR-25 | Verify checkout and shift close on the approved desktop browsers and service tablet configuration before release. Verified by: Cross-browser and device test matrix. |
| AC-NFR-26 | Compatibility: Output devices | NFR-26 | Print ten bilingual test receipts and ten station slips without clipping modifier text or totals on each approved paper width. Verified by: Cross-browser and device test matrix. |
| AC-NFR-27 | Localization: Khmer display | NFR-27 | A native reviewer verifies 30 menu labels, ten preparation notes and three bilingual receipt examples. Verified by: Visual regression with Khmer sample set; native review. |
| AC-NFR-28 | Localization: Business date | NFR-28 | Apply the outlet cutoff correctly to tests one second before, exactly at and one second after local rollover. Verified by: Visual regression with Khmer sample set; native review. |
| AC-NFR-29 | Localization: Currencies | NFR-29 | Reproduce both tender and settlement amounts with the stored rate on all dual-currency fixtures. Verified by: Visual regression with Khmer sample set; native review. |
| AC-NFR-30 | Data: Unit arithmetic | NFR-30 | One thousand 0.001 kg inputs yield exactly 1000 g in an ingredient measured in grams. Verified by: Schema CI check and unit tests. |
| AC-NFR-31 | Data: Rounding | NFR-31 | All three-way split fixtures reconcile child amounts to the source check with zero unassigned minor units. Verified by: Schema CI check and unit tests. |
| AC-NFR-32 | Data: Recipe lineage | NFR-32 | Resolve each of 50 sampled issues to the frozen recipe or the corresponding batch, plus its consumed lot. Verified by: Schema CI check and unit tests. |
| AC-NFR-33 | Data: Import replay | NFR-33 | Reprocessing 5,000 unchanged menu and inventory records adds zero duplicate master records. Verified by: Schema CI check and unit tests. |
| AC-NFR-34 | Privacy: Kitchen projection | NFR-34 | All kitchen responses exclude addresses, contact numbers, loyalty balances and payment credentials. Verified by: Access review and log inspection. |
| AC-NFR-35 | Privacy: Public pickup | NFR-35 | In all pilot pickup fixtures expose only the public code and operational collection state. Verified by: Access review and log inspection. |
| AC-NFR-36 | Auditability: Exceptions | NFR-36 | Trace each of 30 sampled voids, remakes and restricted discounts to an actor, reason and source revision. Verified by: Audit coverage test per event type. |
| AC-NFR-37 | Auditability: Tender evidence | NFR-37 | Link every submitted refund in the acceptance dataset to a verified source tender and remaining refundable balance. Verified by: Audit coverage test per event type. |
| AC-NFR-38 | Operability: Station backlog | NFR-38 | Alert the expediter when an online destination has failed to acknowledge a send for the proposed 30-second threshold. Verified by: Dashboard and alert test. |
| AC-NFR-39 | Operability: Payment uncertainty | NFR-39 | Alert finance within five minutes after the agreed pending-payment age threshold is exceeded. Verified by: Dashboard and alert test. |
| AC-NFR-40 | Operability: Stock drift | NFR-40 | Rebuild balances daily from signed stock entries and report every discrepancy by outlet and lot. Verified by: Dashboard and alert test. |
| AC-NFR-41 | Backup: Recovery point | NFR-41 | Proposed recovery point is at most 15 minutes of database changes, tested with an isolated recovery exercise. Verified by: Monthly restore test record. |
| AC-NFR-42 | Backup: Recovery time | NFR-42 | Restore open orders, prior checks and private receipt artifacts within four hours in the pilot exercise. Verified by: Monthly restore test record. |
| AC-NFR-43 | Deployment: Branch readiness | NFR-43 | Require one test order for each active route, one refund, one interrupted print and one till close before live sales. Verified by: Image scan and deployment rehearsal. |
| AC-NFR-44 | Portability: On-premises test | NFR-44 | Install on a clean approved Docker host and complete a local-network counter-to-kitchen transaction. Verified by: On-premises install rehearsal. |
| AC-NFR-45 | Supportability: Trace lookup | NFR-45 | Locate a disputed check, its ticket revisions and payment references within five minutes using a receipt identifier. Verified by: Error trace exercise. |
| AC-NFR-46 | Performance: Many companies | NFR-46 | Proposed: with 200 companies, 500 outlets and 1,500 active terminals, order submission stays below 1 second and menu loading below 1.5 seconds at p95 for 60 minutes. Verified by: Load test (k6/Locust) on the reference dataset; results recorded per endpoint. |
| AC-NFR-47 | Performance: Fair sharing | NFR-47 | When one company sends ten times its normal load, the p95 order time of all other companies rises by no more than 10%. Verified by: Load test (k6/Locust) on the reference dataset; results recorded per endpoint. |
| AC-NFR-48 | Performance: Row security cost | NFR-48 | Row-level security adds no more than 10% to the p95 time of the 20 most-used queries, measured with 200 companies. Verified by: Load test (k6/Locust) on the reference dataset; results recorded per endpoint. |
| AC-NFR-49 | Availability: Service target | NFR-49 | Proposed monthly availability is 99.9% for sign-in, ordering and settlement. That allows 43.2 minutes in a 30-day month. NFR-08 remains the pilot target. Verified by: Monitoring report over a 30-day pilot. |
| AC-NFR-50 | Availability: Release without closing | NFR-50 | A normal release causes no failed order request during a 30-minute test with constant load. Verified by: Monitoring report over a 30-day pilot. |
| AC-NFR-51 | Reliability: Offline trading | NFR-51 | In 20 random internet cuts between 1 minute and 8 hours, 100% of completed offline sales are posted exactly once. Verified by: Fault-injection and restore tests. |
| AC-NFR-52 | Scalability: Growth | NFR-52 | Adding API and worker instances doubles order throughput by at least 1.7 times without a code change. Verified by: Scale-out test adding API replicas. |
| AC-NFR-53 | Scalability: New company | NFR-53 | Creating company number 1,000 takes no longer than 60 seconds and needs no database schema change. Verified by: Scale-out test adding API replicas. |
| AC-NFR-54 | Maintainability: One version | NFR-54 | All shared companies run the same version. Client differences use settings, plans and feature flags, never separate source code. Verified by: CI quality gates and code review checklist. |
| AC-NFR-55 | Maintainability: Schema change | NFR-55 | Each migration works with the previous and the new application version and holds no table lock longer than 5 seconds on the reference dataset. Verified by: CI quality gates and code review checklist. |
| AC-NFR-56 | Data: Tenant key coverage | NFR-56 | An automatic check fails the build if a tenant table lacks tenant_id, a composite tenant key or a forced row policy. Verified by: Schema CI check and unit tests. |
| AC-NFR-57 | Privacy: Platform view | NFR-57 | All platform console responses exclude guest names, phone numbers, addresses and sales detail. Verified by: Access review and log inspection. |
| AC-NFR-58 | Auditability: Invoice evidence | NFR-58 | For 30 sampled platform invoices, recalculation from stored plan version, quantity and tax rate gives the same total to the cent. Verified by: Audit coverage test per event type. |
| AC-NFR-59 | Operability: Company-level tracing | NFR-59 | Each log line, metric and trace has the tenant ID, and an operator can filter one company within 10 seconds. Verified by: Dashboard and alert test. |
| AC-NFR-60 | Operability: Early warning | NFR-60 | Alert within five minutes when a company with open shifts has no successful order request for 15 minutes. Verified by: Dashboard and alert test. |
| AC-NFR-61 | Backup: One-company restore | NFR-61 | A quarterly exercise restores one company within 4 hours with zero changed rows in other companies. Verified by: Monthly restore test record. |
| AC-NFR-62 | Deployment: Dedicated option | NFR-62 | The same images run as a dedicated installation for one company by configuration only. Verified by: Image scan and deployment rehearsal. |
| AC-NFR-63 | Localization: SaaS texts | NFR-63 | All sign-up, billing, restriction, offline and support texts are available in English and Khmer and reviewed by a native reader. Verified by: Visual regression with Khmer sample set; native review. |
| AC-NFR-64 | Supportability: Response targets | NFR-64 | Proposed first response: critical 1 hour, high 4 hours, normal 1 business day, low 3 business days. Verified by: Error trace exercise. |
| AC-SEC-01 | Authorization: Tenant boundary | SEC-01 | Enforce merchant isolation in both database row policies and application authorization. Verified by: ASVS 5.0 L2 checklist item review, automated security tests and penetration test report. |
| AC-SEC-02 | Authorization: Outlet duty | SEC-02 | Check active membership and outlet context before exposing checks, staff or stock records. Verified by: ASVS 5.0 L2 checklist item review, automated security tests and penetration test report. |
| AC-SEC-03 | Authorization: Drawer assignment | SEC-03 | Require the correct terminal, open shift and currency before posting cash. Verified by: ASVS 5.0 L2 checklist item review, automated security tests and penetration test report. |
| AC-SEC-04 | Authorization: Station scope | SEC-04 | Allow kitchen staff to see their assigned station items and preparation instructions only. Verified by: ASVS 5.0 L2 checklist item review, automated security tests and penetration test report. |
| AC-SEC-05 | Authorization: Approval separation | SEC-05 | Enforce independent review for restricted refunds, price exceptions, material adjustments and till variances. Verified by: ASVS 5.0 L2 checklist item review, automated security tests and penetration test report. |
| AC-SEC-06 | Authorization: Cost masking | SEC-06 | Exclude ingredient costs and margins from cashier and guest projections unless separately authorized. Verified by: ASVS 5.0 L2 checklist item review, automated security tests and penetration test report. |
| AC-SEC-07 | Authorization: Service identities | SEC-07 | Limit each job worker to its event type and tenant and deny interactive override privileges. Verified by: ASVS 5.0 L2 checklist item review, automated security tests and penetration test report. |
| AC-SEC-08 | Authentication: Individual accounts | SEC-08 | Attribute each staff action to one enrolled identity, including changes made at a shared terminal. Verified by: ASVS 5.0 L2 checklist item review, automated security tests and penetration test report. |
| AC-SEC-09 | Authentication: Elevated access | SEC-09 | Require a second factor for privileged configuration, role changes and finance export administration. Verified by: ASVS 5.0 L2 checklist item review, automated security tests and penetration test report. |
| AC-SEC-10 | Authentication: Inactive terminal | SEC-10 | Lock the unattended till after the configured idle time while preserving its server-side check. Verified by: ASVS 5.0 L2 checklist item review, automated security tests and penetration test report. |
| AC-SEC-11 | Authentication: Revocation | SEC-11 | Invalidate active staff and device access after account suspension or device revocation. Verified by: ASVS 5.0 L2 checklist item review, automated security tests and penetration test report. |
| AC-SEC-12 | Integrity: Version checks | SEC-12 | Reject stale order, recipe and check updates before writing downstream changes. Verified by: ASVS 5.0 L2 checklist item review, automated security tests and penetration test report. |
| AC-SEC-13 | Integrity: Operation keys | SEC-13 | For each idempotent command reject reuse of the same key with altered business content. Verified by: ASVS 5.0 L2 checklist item review, automated security tests and penetration test report. |
| AC-SEC-14 | Integrity: Stock postings | SEC-14 | Restrict changes to posted stock entries to linked compensating transactions. Verified by: ASVS 5.0 L2 checklist item review, automated security tests and penetration test report. |
| AC-SEC-15 | Integrity: Ticket source | SEC-15 | Verify outlet, station assignment, source line and revision before starting or completing preparation. Verified by: ASVS 5.0 L2 checklist item review, automated security tests and penetration test report. |
| AC-SEC-16 | Integrity: Guest totals | SEC-16 | Resolve authoritative prices, permitted discounts and taxes at the API boundary before payment. Verified by: ASVS 5.0 L2 checklist item review, automated security tests and penetration test report. |
| AC-SEC-17 | Payment: Provider authentication | SEC-17 | Verify the origin, merchant, reference, amount, currency and unique provider event before application. Verified by: ASVS 5.0 L2 checklist item review, automated security tests and penetration test report. |
| AC-SEC-18 | Payment: Payment privacy | SEC-18 | Keep sensitive payment credentials in the approved hosted payment environment. Verified by: ASVS 5.0 L2 checklist item review, automated security tests and penetration test report. |
| AC-SEC-19 | Payment: Uncertain outcomes | SEC-19 | Require reference-based reconciliation before retrying a collection or refund of uncertain status. Verified by: ASVS 5.0 L2 checklist item review, automated security tests and penetration test report. |
| AC-SEC-20 | Payment: Refund eligibility | SEC-20 | Protect the captured remainder under an atomic check including unresolved prior refunds. Verified by: ASVS 5.0 L2 checklist item review, automated security tests and penetration test report. |
| AC-SEC-21 | Privacy: Customer opt-in | SEC-21 | Recheck the approved purpose and current contact preference before dispatching a promotion. Verified by: ASVS 5.0 L2 checklist item review, automated security tests and penetration test report. |
| AC-SEC-22 | Privacy: Delivery details | SEC-22 | Expose delivery address and contact only to assigned staff while fulfilling the authorized purpose. Verified by: ASVS 5.0 L2 checklist item review, automated security tests and penetration test report. |
| AC-SEC-23 | Privacy: Pickup board | SEC-23 | Publish no personal name or receipt secret on the public-facing ready screen. Verified by: ASVS 5.0 L2 checklist item review, automated security tests and penetration test report. |
| AC-SEC-24 | Storage: Private outputs | SEC-24 | Authorize receipt and report retrieval on every request and expire temporary download grants. Verified by: ASVS 5.0 L2 checklist item review, automated security tests and penetration test report. |
| AC-SEC-25 | Storage: Retention | SEC-25 | Apply approved retention periods by record class and preserve evidence under an active dispute. Verified by: ASVS 5.0 L2 checklist item review, automated security tests and penetration test report. |
| AC-SEC-26 | Operations: Connection security | SEC-26 | Use authenticated encrypted transport for terminals, services and provider events. Verified by: ASVS 5.0 L2 checklist item review, automated security tests and penetration test report. |
| AC-SEC-27 | Operations: Credential handling | SEC-27 | Inject secrets from the approved secret store and rehearse rotation before rollout. Verified by: ASVS 5.0 L2 checklist item review, automated security tests and penetration test report. |
| AC-SEC-28 | Operations: Log controls | SEC-28 | Omit authentication secrets, reusable payment credentials and full customer contact details from system logs. Verified by: ASVS 5.0 L2 checklist item review, automated security tests and penetration test report. |
| AC-SEC-29 | Operations: Audit access | SEC-29 | Log restricted report retrieval with staff, branch filters, event time and row count. Verified by: ASVS 5.0 L2 checklist item review, automated security tests and penetration test report. |
| AC-SEC-30 | Operations: Restore isolation | SEC-30 | Prevent recovery drills from sending genuine payment requests, kitchen orders or customer notifications. Verified by: ASVS 5.0 L2 checklist item review, automated security tests and penetration test report. |
| AC-SEC-31 | Tenant isolation: Database role | SEC-31 | The application connects with a role that owns no table and has no BYPASSRLS right. Every tenant table uses ENABLE and FORCE ROW LEVEL SECURITY. Verified by: ASVS 5.0 L2 checklist item review, automated security tests and penetration test report. |
| AC-SEC-32 | Tenant isolation: Transaction context | SEC-32 | Set the tenant with a transaction-local setting at the start of each transaction. A missing setting returns zero rows and never falls back to a default tenant. Verified by: ASVS 5.0 L2 checklist item review, automated security tests and penetration test report. |
| AC-SEC-33 | Tenant isolation: Composite keys | SEC-33 | Foreign keys between tenant tables include tenant_id so that a row cannot reference another company. Verified by: ASVS 5.0 L2 checklist item review, automated security tests and penetration test report. |
| AC-SEC-34 | Tenant isolation: Release gate | SEC-34 | Two-company tests cover every endpoint, export, file link, live channel and job. One failure stops the release. Verified by: ASVS 5.0 L2 checklist item review, automated security tests and penetration test report. |
| AC-SEC-35 | Tenant isolation: Shared services | SEC-35 | Redis keys, object paths, search filters and live channels start with the tenant ID, which is taken from the verified session and never from client input. Verified by: ASVS 5.0 L2 checklist item review, automated security tests and penetration test report. |
| AC-SEC-36 | Authentication: Realm separation | SEC-36 | Tenant and platform tokens use different issuers, audiences and signing keys. Verified by: ASVS 5.0 L2 checklist item review, automated security tests and penetration test report. |
| AC-SEC-37 | Authentication: Attack limits | SEC-37 | Limit sign-in by account, address and workspace. Ten failures in 15 minutes lock the account for 15 minutes without locking the whole workspace. Verified by: ASVS 5.0 L2 checklist item review, automated security tests and penetration test report. |
| AC-SEC-38 | Authentication: Token storage | SEC-38 | Browser refresh tokens use HttpOnly, Secure, SameSite cookies limited to one workspace host. Verified by: ASVS 5.0 L2 checklist item review, automated security tests and penetration test report. |
| AC-SEC-39 | Platform access: No hidden access | SEC-39 | There is no shared administrator password, no silent impersonation and no support route without an approved grant. Verified by: ASVS 5.0 L2 checklist item review, automated security tests and penetration test report. |
| AC-SEC-40 | Platform access: Two people | SEC-40 | Plan exceptions, credit notes, restores, tenant erasure and immediate suspension need two different platform users. Verified by: ASVS 5.0 L2 checklist item review, automated security tests and penetration test report. |
| AC-SEC-41 | Payment: Subscription cards | SEC-41 | Card details for subscriptions are entered only on the hosted page of the payment provider. The platform stores a token reference. Verified by: ASVS 5.0 L2 checklist item review, automated security tests and penetration test report. |
| AC-SEC-42 | Storage: Encryption | SEC-42 | Encrypt databases, backups and files at rest. Encrypt second-factor and integration secrets with a key outside the database. Verified by: ASVS 5.0 L2 checklist item review, automated security tests and penetration test report. |
| AC-SEC-43 | Operations: Offline device | SEC-43 | Encrypt offline data on the terminal, sign the price snapshot and lease, and erase local data after confirmed synchronization or revocation. Verified by: ASVS 5.0 L2 checklist item review, automated security tests and penetration test report. |
| AC-SEC-44 | Operations: Outgoing requests | SEC-44 | Webhook delivery blocks private, loopback and metadata addresses after DNS resolution on every attempt. Verified by: ASVS 5.0 L2 checklist item review, automated security tests and penetration test report. |
| AC-SEC-45 | Operations: Independent test | SEC-45 | An independent penetration test with at least two companies is passed before the first shared production launch and once a year. Verified by: ASVS 5.0 L2 checklist item review, automated security tests and penetration test report. |

# 23. Test Scenarios (Given-When-Then)

Use independent clients for concurrency tests, a controllable clock, known stock balances and two companies with overlapping names and numbers. The scenarios describe checks to perform. They are not evidence that the checks have been done.

In addition to the scenarios below, every acceptance criterion in Section 22 is executed as an acceptance test case with ID AT-NNN equal to its AC number (e.g. AT-045 verifies AC-045 and FR-045); the traceability matrix lists both.

### 23.1 Outlet administration

**TS-001 — Assign each outlet its own trading-day cutoff and time zone** (Positive; traces: FR-001; BR-IAM-01)

GIVEN the administrator is assigned to PP01 and the relevant outlets records are in scope,  
WHEN the user attempts to assign each outlet its own trading-day cutoff and time zone,  
THEN with a 04:00 cutoff a 01:30 sale belongs to the preceding trading date.

**TS-002 — Pair a register to one approved outlet** (Negative; traces: FR-003; BR-IAM-02)

GIVEN the administrator is assigned to PP01 and the relevant terminals records are in scope,  
WHEN the user attempts to pair a register to one approved outlet,  
THEN a terminal paired to PP01 cannot open a drawer at SR01.

**TS-003 — Disable active staff sessions after account suspension** (Negative; traces: FR-005; no rule)

GIVEN the administrator is assigned to PP01 and the relevant users records are in scope,  
WHEN the user attempts to disable active staff sessions after account suspension,  
THEN the suspended cashier's next operation fails on both terminals.

**TS-004 — Restrict staff duties by active outlet and role** (Negative; traces: FR-007; no rule)

GIVEN the administrator is assigned to PP01 and the relevant grants records are in scope,  
WHEN the user attempts to restrict staff duties by active outlet and role,  
THEN a PP01 barista cannot read SR01 payment records.

### 23.2 Menu and modifiers

**TS-005 — Publish bilingual menu names and a preparation destination** (Positive; traces: FR-009, FR-018, FR-036, FR-043, FR-151; BR-MNU-01)

GIVEN the menu manager is assigned to PP01 and the relevant menu items records are in scope,  
WHEN the user attempts to publish bilingual menu names and a preparation destination,  
THEN a published latte appears in English and Khmer with the same item ID.

**TS-006 — Resolve the price and recipe for the selected size** (Calculation; traces: FR-011; BR-MNU-02)

GIVEN the menu manager is assigned to PP01 and the relevant variants records are in scope,  
WHEN the user attempts to resolve the price and recipe for the selected size,  
THEN selecting a large latte displays USD 3.00 and the large-cup recipe.

**TS-007 — Enforce minimum and maximum option counts before sending** (Negative; traces: FR-013; no rule)

GIVEN the menu manager is assigned to PP01 and the relevant modifier groups records are in scope,  
WHEN the user attempts to enforce minimum and maximum option counts before sending,  
THEN a required one-of-one milk group rejects both zero and two selections.

**TS-008 — Carry the charged option and its ingredient changes into preparation** (Calculation; traces: FR-015; BR-MNU-04)

GIVEN the menu manager is assigned to PP01 and the relevant options records are in scope,  
WHEN the user attempts to carry the charged option and its ingredient changes into preparation,  
THEN one extra shot adds USD 0.50 and 9 g of coffee to the selected drink.

### 23.3 Prices, deals and charges

**TS-009 — Resolve a single effective price book by channel, outlet and time** (Negative; traces: FR-019; BR-PRC-01)

GIVEN the menu manager is assigned to PP01 and the relevant price books records are in scope,  
WHEN the user attempts to resolve a single effective price book by channel, outlet and time,  
THEN an 11:00 dine-in order cannot inherit a delivery-only price.

**TS-010 — Apply one eligible offer to qualifying quantities under a declared stacking policy** (Calculation; traces: FR-021; BR-PRC-02)

GIVEN the menu manager is assigned to PP01 and the relevant offers records are in scope,  
WHEN the user attempts to apply one eligible offer to qualifying quantities under a declared stacking policy,  
THEN two eligible drinks trigger one USD 1 basket discount.

**TS-011 — Calculate service charges using the configured discounted base** (Calculation; traces: FR-023; no rule)

GIVEN the menu manager is assigned to PP01 and the relevant charges records are in scope,  
WHEN the user attempts to calculate service charges using the configured discounted base,  
THEN an illustrative 5% service charge on USD 10 is USD 0.50.

**TS-012 — Require independent approval above the cashier's discount ceiling** (Calculation; traces: FR-025, FR-055, FR-063; no rule)

GIVEN the menu manager is assigned to PP01 and the relevant overrides records are in scope,  
WHEN the user attempts to require independent approval above the cashier's discount ceiling,  
THEN a USD 2 override with a USD 1 limit stays pending until approved.

### 23.4 Tables and guest service

**TS-013 — Group tables by outlet and service area** (Positive; traces: FR-027; BR-FLR-01)

GIVEN the server is assigned to PP01 and the relevant areas records are in scope,  
WHEN the user attempts to group tables by outlet and service area,  
THEN the terrace filter shows only tables assigned to that terrace.

**TS-014 — Serialize opening a table session across serving devices** (Positive; traces: FR-029; BR-FLR-02)

GIVEN the server is assigned to PP01 and the relevant dining tables records are in scope,  
WHEN the user attempts to serialize opening a table session across serving devices,  
THEN two simultaneous starts on table T04 create one active service session.

**TS-015 — Transfer an open party without reissuing sent food** (Negative; traces: FR-031; no rule)

GIVEN the server is assigned to PP01 and the relevant table sessions records are in scope,  
WHEN the user attempts to transfer an open party without reissuing sent food,  
THEN Moving T04 to T08 preserves its lines and creates zero new kitchen tickets.

**TS-016 — Assign individual items to guest seats for bill splitting** (Positive; traces: FR-033; no rule)

GIVEN the server is assigned to PP01 and the relevant seat allocations records are in scope,  
WHEN the user attempts to assign individual items to guest seats for bill splitting,  
THEN Moving one of two identical drinks to seat 2 leaves one drink on seat 1.

### 23.5 Order entry and fulfillment

**TS-017 — Support dine-in, takeaway and delivery with channel-specific required fields** (Positive; traces: FR-035; BR-ORD-01)

GIVEN the cashier is assigned to PP01 and the relevant orders records are in scope,  
WHEN the user attempts to support dine-in, takeaway and delivery with channel-specific required fields,  
THEN a takeaway order receives a pickup reference without requiring a dining table.

**TS-018 — Snapshot price, route and requested preparation for each order line** (Calculation; traces: FR-037; BR-ORD-02)

GIVEN the cashier is assigned to PP01 and the relevant order lines records are in scope,  
WHEN the user attempts to snapshot price, route and requested preparation for each order line,  
THEN changing tomorrow's latte price leaves today's sent line at USD 3.00.

**TS-019 — Persist each option separately from free-text instructions** (Positive; traces: FR-039; no rule)

GIVEN the cashier is assigned to PP01 and the relevant line options records are in scope,  
WHEN the user attempts to persist each option separately from free-text instructions,  
THEN an extra shot and a no-ice note appear distinctly on the station ticket.

**TS-020 — Show completed and outstanding station items before handoff** (Positive; traces: FR-041; no rule)

GIVEN the cashier is assigned to PP01 and the relevant handoffs records are in scope,  
WHEN the user attempts to show completed and outstanding station items before handoff,  
THEN one ready drink and one cooking sandwich show a partially ready order.

### 23.6 Kitchen and barista display

**TS-021 — Route drinks and hot food to distinct assigned preparation stations** (Positive; traces: FR-045; BR-KDS-01)

GIVEN the station operator is assigned to PP01 and the relevant stations records are in scope,  
WHEN the user attempts to route drinks and hot food to distinct assigned preparation stations,  
THEN a latte reaches Bar and a sandwich reaches Kitchen with the same order number.

**TS-022 — Deduplicate ticket dispatch by order, station and send revision** (Positive; traces: FR-038, FR-044, FR-047, FR-054, FR-136; BR-KDS-02)

GIVEN the station operator is assigned to PP01 and the relevant tickets records are in scope,  
WHEN the user attempts to deduplicate ticket dispatch by order, station and send revision,  
THEN repeating the same send three times leaves one logical ticket per station.

**TS-023 — Commit one preparation start and one ingredient issue per item revision** (Positive; traces: FR-049; BR-KDS-03)

GIVEN the station operator is assigned to PP01 and the relevant ticket items records are in scope,  
WHEN the user attempts to commit one preparation start and one ingredient issue per item revision,  
THEN two devices starting the same latte deduct its ingredients once.

**TS-024 — Link a replacement to its original preparation item and reason** (Positive; traces: FR-051; no rule)

GIVEN the station operator is assigned to PP01 and the relevant remakes records are in scope,  
WHEN the user attempts to link a replacement to its original preparation item and reason,  
THEN a remake creates one replacement ticket item and no new customer charge.

### 23.7 Checks, splitting and receipts

**TS-025 — Recalculate amounts from server-side line and pricing snapshots** (Calculation; traces: FR-025, FR-055, FR-063; BR-BIL-01)

GIVEN the cashier is assigned to PP01 and the relevant checks records are in scope,  
WHEN the user attempts to recalculate amounts from server-side line and pricing snapshots,  
THEN two USD 3 lattes, one USD 0.50 extra shot and one USD 4.50 sandwich total USD 11 before discount.

**TS-026 — Allocate each ordered quantity once across active checks** (Negative; traces: FR-057; BR-BIL-02)

GIVEN the cashier is assigned to PP01 and the relevant check lines records are in scope,  
WHEN the user attempts to allocate each ordered quantity once across active checks,  
THEN a line for two drinks split one each cannot support a third allocation.

**TS-027 — Split an open check by guest, selected item or amount** (Calculation; traces: FR-056, FR-059, FR-064; BR-BIL-03)

GIVEN the cashier is assigned to PP01 and the relevant splits records are in scope,  
WHEN the user attempts to split an open check by guest, selected item or amount,  
THEN splitting USD 10 equally three ways yields USD 3.33, USD 3.33 and USD 3.34.

**TS-028 — Generate one numbered final receipt for each settled check** (Negative; traces: FR-061; no rule)

GIVEN the cashier is assigned to PP01 and the relevant receipts records are in scope,  
WHEN the user attempts to generate one numbered final receipt for each settled check,  
THEN a receipt preview cannot consume a final receipt number.

### 23.8 Payments and refunds

**TS-029 — Settle a check using a combination of verified tenders** (Calculation; traces: FR-065; BR-PAY-01)

GIVEN the finance officer is assigned to PP01 and the relevant tenders records are in scope,  
WHEN the user attempts to settle a check using a combination of verified tenders,  
THEN USD 4 cash and USD 6 verified QR settle USD 10 with no balance.

**TS-030 — Authenticate provider events and match merchant, amount and currency** (Calculation; traces: FR-067; BR-PAY-02)

GIVEN the finance officer is assigned to PP01 and the relevant payment events records are in scope,  
WHEN the user attempts to authenticate provider events and match merchant, amount and currency,  
THEN a verified USD 5 event cannot complete a USD 6 QR intent.

**TS-031 — Cap approved refunds by the remaining captured amount** (Calculation; traces: FR-069; BR-PAY-03)

GIVEN the finance officer is assigned to PP01 and the relevant refunds records are in scope,  
WHEN the user attempts to cap approved refunds by the remaining captured amount,  
THEN a USD 6 tender with a prior USD 2 refund has USD 4 available.

**TS-032 — Snapshot the authorized conversion rate with each foreign tender** (Calculation; traces: FR-071; no rule)

GIVEN the finance officer is assigned to PP01 and the relevant fx rates records are in scope,  
WHEN the user attempts to snapshot the authorized conversion rate with each foreign tender,  
THEN USD 10 at illustrative KHR 4000 per USD is KHR 40000.

### 23.9 Recipes and batch preparation

**TS-033 — Version recipes before changing their ingredient requirements** (Calculation; traces: FR-073; BR-REC-01)

GIVEN the recipe manager is assigned to PP01 and the relevant recipes records are in scope,  
WHEN the user attempts to version recipes before changing their ingredient requirements,  
THEN a sent latte using revision 1 retains its 18 g requirement after revision 2 is published.

**TS-034 — Convert each recipe component to the ingredient's base unit** (Positive; traces: FR-075; BR-REC-02)

GIVEN the recipe manager is assigned to PP01 and the relevant components records are in scope,  
WHEN the user attempts to convert each recipe component to the ingredient's base unit,  
THEN a component recorded as 0.180 L deducts 180 ml per serving.

**TS-035 — Consume source lots and create the actual prepared yield together** (Positive; traces: FR-077; no rule)

GIVEN the recipe manager is assigned to PP01 and the relevant prep batches records are in scope,  
WHEN the user attempts to consume source lots and create the actual prepared yield together,  
THEN a syrup batch yielding 900 ml creates exactly 900 ml available for use.

**TS-036 — Apply the frozen recipe and selected substitutions at preparation start** (Calculation; traces: FR-079; BR-REC-04)

GIVEN the recipe manager is assigned to PP01 and the relevant usage events records are in scope,  
WHEN the user attempts to apply the frozen recipe and selected substitutions at preparation start,  
THEN two 18 g lattes plus one 9 g extra shot consume 45 g of beans.

### 23.10 Ingredients and outlet stock

**TS-037 — Track each ingredient in its designated base unit and purchase pack size** (Calculation; traces: FR-081; BR-INV-01)

GIVEN the stock controller is assigned to PP01 and the relevant ingredients records are in scope,  
WHEN the user attempts to track each ingredient in its designated base unit and purchase pack size,  
THEN Receiving two 1 kg coffee bags creates 2000 g of beans.

**TS-038 — Allocate eligible lots in earliest-expiry order with a stable tie-breaker** (Calculation; traces: FR-083; BR-INV-02)

GIVEN the stock controller is assigned to PP01 and the relevant lots records are in scope,  
WHEN the user attempts to allocate eligible lots in earliest-expiry order with a stable tie-breaker,  
THEN a 20 g issue uses the earlier eligible lot before a later one.

**TS-039 — Append signed movements for receipts, usage, transfer, waste and approved adjustments** (Calculation; traces: FR-085; no rule)

GIVEN the stock controller is assigned to PP01 and the relevant movements records are in scope,  
WHEN the user attempts to append signed movements for receipts, usage, transfer, waste and approved adjustments,  
THEN a 2000 g receipt less 45 g usage leaves 1955 g before other movements.

**TS-040 — Separate store, prep, quarantine and transit balances** (Positive; traces: FR-087; no rule)

GIVEN the stock controller is assigned to PP01 and the relevant locations records are in scope,  
WHEN the user attempts to separate store, prep, quarantine and transit balances,  
THEN a stockroom receipt leaves the bar bin unchanged until transfer.

### 23.11 Purchasing and branch transfers

**TS-041 — Require an approved supplier for new purchase commitments** (Positive; traces: FR-089; BR-PUR-01)

GIVEN the purchasing officer is assigned to PP01 and the relevant suppliers records are in scope,  
WHEN the user attempts to require an approved supplier for new purchase commitments,  
THEN a suspended supplier is excluded from new orders.

**TS-042 — Authorize order quantities and prices before receiving** (Negative; traces: FR-091; BR-PUR-02)

GIVEN the purchasing officer is assigned to PP01 and the relevant purchase orders records are in scope,  
WHEN the user attempts to authorize order quantities and prices before receiving,  
THEN an unapproved order cannot receive stock.

**TS-043 — Post received ingredients and cost by accepted quantity and pack conversion** (Calculation; traces: FR-093; no rule)

GIVEN the purchasing officer is assigned to PP01 and the relevant goods receipts records are in scope,  
WHEN the user attempts to post received ingredients and cost by accepted quantity and pack conversion,  
THEN two accepted USD 12 bags of 1 kg each create 2000 g valued at USD 24.

**TS-044 — Track stock between dispatch and destination acceptance** (Calculation; traces: FR-095; no rule)

GIVEN the purchasing officer is assigned to PP01 and the relevant transfers records are in scope,  
WHEN the user attempts to track stock between dispatch and destination acceptance,  
THEN Sending 1000 g decreases the origin by 1000 g and increases transit by 1000 g.

### 23.12 Waste and stock counts

**TS-045 — Distinguish unissued stock waste from ingredients already consumed in preparation** (Positive; traces: FR-097; BR-CNT-01)

GIVEN the stock controller is assigned to PP01 and the relevant waste records are in scope,  
WHEN the user attempts to distinguish unissued stock waste from ingredients already consumed in preparation,  
THEN logging a discarded prepared latte records loss without issuing its ingredients twice.

**TS-046 — Preserve a count snapshot and isolate movements after its cutoff** (Positive; traces: FR-099; BR-CNT-02)

GIVEN the stock controller is assigned to PP01 and the relevant counts records are in scope,  
WHEN the user attempts to preserve a count snapshot and isolate movements after its cutoff,  
THEN a transfer received after cutoff is absent from the original book balance.

**TS-047 — Calculate variance as observed less expected in the base unit** (Calculation; traces: FR-101; no rule)

GIVEN the stock controller is assigned to PP01 and the relevant count lines records are in scope,  
WHEN the user attempts to calculate variance as observed less expected in the base unit,  
THEN 1945 g counted against 1955 g expected produces a minus 10 g variance.

**TS-048 — Require independent authorization for a stock correction** (Calculation; traces: FR-103; no rule)

GIVEN the stock controller is assigned to PP01 and the relevant adjustments records are in scope,  
WHEN the user attempts to require independent authorization for a stock correction,  
THEN a requester cannot approve their own minus 10 g correction.

### 23.13 Customers and loyalty

**TS-049 — Allow anonymous sales without forcing loyalty enrollment** (Positive; traces: FR-105; BR-CRM-01)

GIVEN the outlet supervisor is assigned to PP01 and the relevant customers records are in scope,  
WHEN the user attempts to allow anonymous sales without forcing loyalty enrollment,  
THEN a guest check completes without a customer ID.

**TS-050 — Define eligible net spend and award rounding by program version** (Calculation; traces: FR-107; BR-CRM-02)

GIVEN the outlet supervisor is assigned to PP01 and the relevant loyalty rules records are in scope,  
WHEN the user attempts to define eligible net spend and award rounding by program version,  
THEN an illustrative one point per whole USD on USD 10 eligible spend earns 10 points.

**TS-051 — Record award and redemption events once per business reference** (Calculation; traces: FR-109; no rule)

GIVEN the outlet supervisor is assigned to PP01 and the relevant point events records are in scope,  
WHEN the user attempts to record award and redemption events once per business reference,  
THEN two settlement notifications for one eligible USD 10 check yield 10 points total.

**TS-052 — Separate pickup notices from promotional opt-ins** (Positive; traces: FR-111; no rule)

GIVEN the outlet supervisor is assigned to PP01 and the relevant consents records are in scope,  
WHEN the user attempts to separate pickup notices from promotional opt-ins,  
THEN a marketing opt-out leaves an independently requested pickup notice eligible.

### 23.14 Pickup and delivery

**TS-053 — Deduplicate external orders using outlet, channel and partner reference** (Positive; traces: FR-113; BR-DLV-01)

GIVEN the server is assigned to PP01 and the relevant channel orders records are in scope,  
WHEN the user attempts to deduplicate external orders using outlet, channel and partner reference,  
THEN two arrivals of EXT17 create one internal order.

**TS-054 — Show a pickup reference without exposing guest details** (Positive; traces: FR-115; BR-DLV-02)

GIVEN the server is assigned to PP01 and the relevant pickup queue records are in scope,  
WHEN the user attempts to show a pickup reference without exposing guest details,  
THEN the public board shows A017 and no phone number or full name.

**TS-055 — Record courier handoff separately from delivery completion** (Positive; traces: FR-117; no rule)

GIVEN the server is assigned to PP01 and the relevant dispatches records are in scope,  
WHEN the user attempts to record courier handoff separately from delivery completion,  
THEN one courier pickup changes the order to dispatched and delivery proof closes it.

**TS-056 — Record platform fees separately from gross food sales** (Calculation; traces: FR-119; BR-DLV-04)

GIVEN the server is assigned to PP01 and the relevant partner settlements records are in scope,  
WHEN the user attempts to record platform fees separately from gross food sales,  
THEN USD 20 gross less USD 3 platform fee yields USD 17 expected remittance.

### 23.15 Shift close and accounting

**TS-057 — Restrict a register and currency to one open drawer session** (Calculation; traces: FR-121; BR-FIN-01)

GIVEN the finance officer is assigned to PP01 and the relevant shifts records are in scope,  
WHEN the user attempts to restrict a register and currency to one open drawer session,  
THEN two simultaneous shift starts for the same USD till produce one open shift.

**TS-058 — Post signed movements for cash sales, refunds, payouts and drops** (Calculation; traces: FR-123; BR-FIN-02)

GIVEN the finance officer is assigned to PP01 and the relevant cash entries records are in scope,  
WHEN the user attempts to post signed movements for cash sales, refunds, payouts and drops,  
THEN a USD 4 cash portion increases expected cash by USD 4.

**TS-059 — Calculate drawer difference using cash movements and opening float** (Calculation; traces: FR-125; BR-FIN-03)

GIVEN the finance officer is assigned to PP01 and the relevant closings records are in scope,  
WHEN the user attempts to calculate drawer difference using cash movements and opening float,  
THEN USD 50 opening plus USD 4 cash less USD 2 payout gives USD 52 expected and USD 51 counted gives minus USD 1.

**TS-060 — Balance each accounting export event within one currency** (Calculation; traces: FR-127; no rule)

GIVEN the finance officer is assigned to PP01 and the relevant journals records are in scope,  
WHEN the user attempts to balance each accounting export event within one currency,  
THEN a USD 10 sale posts USD 4 drawer cash and USD 6 clearing against USD 10 sales.

### 23.16 Reporting and audit

**TS-061 — Apply the assigned outlet and cost-visibility policy to reports** (Negative; traces: FR-129; BR-RPT-01)

GIVEN the business auditor is assigned to PP01 and the relevant report runs records are in scope,  
WHEN the user attempts to apply the assigned outlet and cost-visibility policy to reports,  
THEN a single-branch viewer cannot include another outlet's sales.

**TS-062 — Log changes to prices, recipes, comps, voids, refunds and approvals** (Positive; traces: FR-131; BR-RPT-02)

GIVEN the business auditor is assigned to PP01 and the relevant audit events records are in scope,  
WHEN the user attempts to log changes to prices, recipes, comps, voids, refunds and approvals,  
THEN one supervisor comp records initiator, approver, amount and reason.

**TS-063 — Stage menu, recipe and opening inventory data before live activation** (Positive; traces: FR-133; no rule)

GIVEN the business auditor is assigned to PP01 and the relevant imports records are in scope,  
WHEN the user attempts to stage menu, recipe and opening inventory data before live activation,  
THEN a recipe with a missing ingredient blocks its affected import batch.

**TS-064 — Queue station and receipt output durably alongside the source transaction** (Positive; traces: FR-135; no rule)

GIVEN the business auditor is assigned to PP01 and the relevant device jobs records are in scope,  
WHEN the user attempts to queue station and receipt output durably alongside the source transaction,  
THEN a printer outage leaves a recoverable job for a completed sale.

### 23.17 Cross-module acceptance

**TS-065 — Competing table starts** (Concurrency; traces: FR-029, FR-031; no rule)

GIVEN T04 is free,  
WHEN two servers open it simultaneously,  
THEN one active session is returned and the loser sees the existing party.

**TS-066 — Duplicate round submission** (Concurrency; traces: FR-035, FR-038, FR-044, FR-047, FR-054, FR-136; no rule)

GIVEN a mixed order has two drinks and one sandwich,  
WHEN the same send key arrives twice,  
THEN Bar receives two drinks and Kitchen one sandwich under two logical tickets.

**TS-067 — Changed milk before start** (Positive; traces: FR-039, FR-049, FR-079; no rule)

GIVEN a latte is acknowledged but unstarted,  
WHEN the guest changes dairy to oat and the bar confirms,  
THEN one 180 ml oat issue occurs and dairy usage stays zero.

**TS-068 — Changed milk after start** (Edge; traces: FR-051, FR-079, FR-097; no rule)

GIVEN a dairy latte has started,  
WHEN a replacement oat latte is approved after disposal,  
THEN the original issue stays, its loss is linked and one new preparation consumes oat drink.

**TS-069 — Duplicate issue protection** (Concurrency; traces: FR-049, FR-079; no rule)

GIVEN an extra-shot latte needs 27 g beans,  
WHEN two screens request start for the same revision,  
THEN the ledger records 27 g once.

**TS-070 — Partial readiness** (Negative; traces: FR-038, FR-041, FR-044, FR-047, FR-054, FR-136; no rule)

GIVEN two drinks are ready but food is pending,  
WHEN staff request final handoff,  
THEN the system identifies the pending sandwich and withholds full completion.

**TS-071 — Delayed QR result** (Edge; traces: FR-065, FR-067; no rule)

GIVEN USD 4 cash is applied to the USD 10 check,  
WHEN a delayed USD 6 success arrives after terminal recovery,  
THEN one USD 6 tender closes the check without another payment request.

**TS-072 — Duplicate platform order** (Concurrency; traces: FR-038, FR-044, FR-047, FR-054, FR-113, FR-136; no rule)

GIVEN two EXT17 messages arrive together,  
WHEN workers process the same partner business key,  
THEN exactly one internal order is created.

**TS-073 — Wrong outlet device** (Negative; traces: FR-003, FR-045; no rule)

GIVEN a paired display belongs to SR01,  
WHEN it requests a PP01 ticket,  
THEN the display receives no ticket contents.

**TS-074 — Rounding remainder** (Calculation; traces: FR-056, FR-057, FR-059, FR-064; no rule)

GIVEN three diners split USD 10 equally,  
WHEN the cashier commits the split,  
THEN the last allocated check receives USD 3.34 and the others receive USD 3.33.

**TS-075 — After-midnight cutoff** (Edge; traces: FR-001, FR-121; no rule)

GIVEN the local cutoff is 04:00,  
WHEN sales post at 03:59:59 and 04:00:00,  
THEN the sales fall on consecutive trading dates.

**TS-076 — Price and tax** (Calculation; traces: FR-023, FR-025, FR-055, FR-063; no rule)

GIVEN a USD 10 check uses illustrative 5% service and 10% exclusive tax on the service-inclusive base,  
WHEN the server computes charges,  
THEN the total is USD 11.55 with USD 0.50 service and USD 1.05 tax.

**TS-077 — Batch issue and cost** (Calculation; traces: FR-077, FR-079; no rule)

GIVEN a USD 4.50 syrup batch produces 900 ml,  
WHEN a recipe uses 20 ml,  
THEN the batch retains 880 ml and the portion costs USD 0.10.

**TS-078 — Refund without restocking** (Negative; traces: FR-069, FR-079; no rule)

GIVEN a prepared latte is refunded for service quality,  
WHEN the verified refund posts,  
THEN the cash or provider credit is recorded and the consumed beans remain issued.

**TS-079 — Free remake accounting** (Calculation; traces: FR-051, FR-079; no rule)

GIVEN a standard latte consumes 18 g of beans,  
WHEN one free replacement is also prepared,  
THEN the combined 36 g issue supports a single charged drink.

**TS-080 — Stock shortfall** (Edge; traces: FR-049, FR-083; no rule)

GIVEN only 15 g of eligible coffee remains for an 18 g recipe,  
WHEN the station requests start,  
THEN all component postings are rolled back and the shortage appears for review.

**TS-081 — Delivery remittance variance** (Calculation; traces: FR-113, FR-119; no rule)

GIVEN gross sales are USD 20 with a USD 3 fee,  
WHEN the partner sends USD 16,  
THEN one USD 1 shortage is shown.

**TS-082 — Printer retry after settlement** (Edge; traces: FR-061, FR-135; no rule)

GIVEN the printer times out after settlement,  
WHEN the cashier retries the output job,  
THEN one original receipt number exists and no extra drawer movement appears.

**TS-083 — Frozen buy price** (Positive; traces: FR-079, FR-083; no rule)

GIVEN the order consumed 45 g at USD 0.012 per gram,  
WHEN a later receipt arrives at a higher unit cost,  
THEN the original coffee cost remains USD 0.54.

**TS-084 — Independent count control** (Negative; traces: FR-099, FR-103; no rule)

GIVEN the observer counted 1945 g against 1955 g,  
WHEN the same person attempts to approve the correction,  
THEN the adjustment stays unposted until an independent decision.

**TS-085 — Point reversal** (Calculation; traces: FR-069, FR-109; no rule)

GIVEN a USD 10 eligible sale earned ten fixture points,  
WHEN USD 4 is refunded against it,  
THEN six net points remain on the sale.

**TS-086 — Closed check correction** (Negative; traces: FR-025, FR-037, FR-055, FR-063; no rule)

GIVEN a check has a final receipt,  
WHEN a cashier attempts to alter its original price,  
THEN the sale stays intact and correction requires a linked approved adjustment.

### 23.18 Tenant isolation and sign-in

**TS-087 — Same login name in two companies** (Positive; traces: FR-140, FR-168, FR-170; BR-AUT-01)

GIVEN BKK Coffee and Riverside Tea each have a user named admin with different passwords,  
WHEN each user signs in at their own workspace address,  
THEN each session opens only its own company.

**TS-088 — Password of another company** (Negative; traces: FR-168, FR-170; BR-AUT-01)

GIVEN the Riverside Tea password for admin is known,  
WHEN it is entered at the BKK Coffee address,  
THEN sign-in fails with the neutral message and one failed event is stored for BKK Coffee.

**TS-089 — Token used at another workspace** (Negative; traces: FR-169, FR-171, FR-176; BR-AUT-02)

GIVEN a valid BKK Coffee token exists,  
WHEN it is sent to the Riverside Tea address,  
THEN the API returns 401 and raises a security event.

**TS-090 — Record of another company by ID** (Negative; traces: FR-167; BR-TEN-05)

GIVEN the ID of a Riverside Tea record is known,  
WHEN a BKK Coffee owner requests it on every endpoint that accepts an ID,  
THEN each response is 404 and no field of the record is returned.

**TS-091 — Query without tenant context** (Negative; traces: FR-195, FR-201; BR-TEN-05)

GIVEN the application role is connected without a tenant setting,  
WHEN it selects from each tenant table,  
THEN zero rows are returned from every table.

**TS-092 — Pooled connection reuse** (Concurrency; traces: FR-195, FR-201; BR-TEN-05)

GIVEN one pooled connection serves two companies in turn,  
WHEN 10,000 mixed requests run with 50 parallel clients,  
THEN no response contains a row of the other company.

**TS-093 — File link changed to another company** (Negative; traces: FR-195, FR-201; BR-TEN-05)

GIVEN a signed receipt link of BKK Coffee exists,  
WHEN its path is changed to the Riverside Tea prefix,  
THEN storage refuses the request.

**TS-094 — Owner without second factor** (Negative; traces: FR-172; BR-AUT-03)

GIVEN an owner has not enrolled a second factor,  
WHEN the owner signs in with a correct password,  
THEN only the enrolment page is available.

**TS-095 — Weaker password rule** (Negative; traces: FR-175; BR-AUT-03)

GIVEN the platform minimum length is 12,  
WHEN an owner saves 8,  
THEN the API returns 422 and keeps 12.

**TS-096 — Invitation to a platform role** (Negative; traces: FR-174; BR-AUT-04)

GIVEN a client administrator edits the request to role PADM,  
WHEN the invitation is submitted,  
THEN the API returns 422 and no invitation is created.

### 23.19 Onboarding and plans

**TS-097 — Provision a new company** (Positive; traces: FR-137; BR-TEN-01)

GIVEN a platform administrator has the BKK Coffee details,  
WHEN one provisioning run is started,  
THEN one tenant, one outlet, one terminal, one trial and one owner invitation exist within 60 seconds.

**TS-098 — Retry after a failed step** (Edge; traces: FR-138; BR-TEN-01)

GIVEN the run failed at the outlet step,  
WHEN the run is retried three times,  
THEN all steps are complete and no record is duplicated.

**TS-099 — No vendor details on a new receipt** (Negative; traces: FR-139; BR-TEN-02)

GIVEN the company profile is empty,  
WHEN a cashier tries to issue the first receipt,  
THEN the API returns 409 PROFILE_INCOMPLETE and no ICT BMC value is shown.

**TS-100 — Reserved workspace address** (Negative; traces: FR-146; BR-TEN-04)

GIVEN the address admin is reserved,  
WHEN a company requests it,  
THEN the request is refused with other suggestions.

**TS-101 — Last terminal requested twice** (Concurrency; traces: FR-149, FR-150; BR-PLN-02)

GIVEN a Starter client has one of two terminals,  
WHEN two new terminals are requested at the same time,  
THEN one is created and the other returns 409 PLAN_LIMIT_REACHED.

**TS-102 — Add-on raises a limit** (Calculation; traces: FR-154; BR-PLN-02)

GIVEN a Starter client uses 2 of 2 terminals,  
WHEN one extra-terminal add-on is bought,  
THEN the limit is 3 and a third terminal can be paired.

**TS-103 — Module outside the plan** (Negative; traces: FR-149, FR-150; BR-PLN-02)

GIVEN loyalty is not in the Starter plan,  
WHEN a Starter user calls the customers API directly,  
THEN the API returns 403 FEATURE_NOT_IN_PLAN.

**TS-104 — Sale above advised volume** (Edge; traces: FR-018, FR-036, FR-043, FR-151, FR-152; BR-PLN-03)

GIVEN a client is at 130% of advised order volume,  
WHEN a cashier submits an order,  
THEN the order is accepted.

**TS-105 — Expired exception** (Edge; traces: FR-153; BR-PLN-04)

GIVEN an exception ended on 30 April 2027,  
WHEN a new outlet is requested on 1 May 2027,  
THEN the normal plan limit applies.

**TS-106 — Published plan price change** (Edge; traces: FR-147; BR-PLN-01)

GIVEN a client subscribed to Growth version 1 at USD 60,  
WHEN version 2 is published at another price,  
THEN the client's next renewal still uses USD 60.

### 23.20 Subscription billing

**TS-107 — Trial dates** (Calculation; traces: FR-155; BR-SUB-01)

GIVEN a trial is activated on 1 March 2027,  
WHEN the end date is calculated,  
THEN the trial ends on 15 March 2027.

**TS-108 — Growth renewal with five outlets** (Calculation; traces: FR-157, FR-158; BR-SUB-02)

GIVEN Growth includes three outlets and the client bills five,  
WHEN the March invoice is generated with the example 10% tax,  
THEN subtotal is USD 90.00, tax USD 9.00 and total USD 99.00.

**TS-109 — Billing job repeated** (Concurrency; traces: FR-157, FR-158; BR-SUB-02)

GIVEN the March 2027 period is due,  
WHEN five workers run the job together,  
THEN one renewal invoice exists.

**TS-110 — Upgrade halfway through the month** (Calculation; traces: FR-159, FR-160; BR-SUB-03)

GIVEN 15 of 30 days remain on Starter at USD 25,  
WHEN the owner upgrades to Growth at USD 60,  
THEN the net charge is USD 17.50, tax USD 1.75 and total USD 19.25.

**TS-111 — Downgrade above the new limit** (Negative; traces: FR-159, FR-160; BR-SUB-03)

GIVEN the client has three active outlets,  
WHEN the owner requests Starter,  
THEN the request is refused and names the limit of one outlet.

**TS-112 — Partial bank transfer** (Calculation; traces: FR-161, FR-164; BR-SUB-04)

GIVEN an invoice of USD 99.00 is issued,  
WHEN a USD 60.00 transfer is confirmed,  
THEN the invoice is partially paid and USD 39.00 remains.

**TS-113 — Provider event repeated** (Concurrency; traces: FR-162; BR-SUB-04)

GIVEN a verified USD 99.00 event exists,  
WHEN the provider sends it five times,  
THEN one payment of USD 99.00 is applied.

**TS-114 — Overdue schedule** (Calculation; traces: FR-163; BR-SUB-05)

GIVEN an unpaid invoice was due on 8 March 2027,  
WHEN the daily job runs until 6 June 2027,  
THEN restriction is dated 23 March, suspension 7 April and closure 6 June.

**TS-115 — Suspension during dinner service** (Edge; traces: FR-142, FR-143; BR-TEN-03)

GIVEN six checks are open at 19:30 and the cutoff is 04:00,  
WHEN the tenant is suspended,  
THEN all six checks can be settled and new orders stop at 04:00.

**TS-116 — Payment after suspension** (Positive; traces: FR-142, FR-161, FR-164; BR-SUB-05)

GIVEN a suspended client owes USD 99.00,  
WHEN the full payment is confirmed,  
THEN the workspace is active within five minutes with all data present.

**TS-117 — Service credit** (Calculation; traces: FR-165; BR-SUB-06)

GIVEN an invoice subtotal is USD 90.00,  
WHEN a 5% service credit is approved,  
THEN the credit note is USD 4.50 plus tax USD 0.45, total USD 4.95.

### 23.21 Platform support

**TS-118 — Support without approval** (Negative; traces: FR-179; BR-PAD-02)

GIVEN a support agent has a ticket but no approved grant,  
WHEN the agent opens the client workspace,  
THEN the API returns 403.

**TS-119 — Support access is read-only** (Negative; traces: FR-180; BR-PAD-02)

GIVEN an approved grant is active,  
WHEN the agent tries to change a menu price,  
THEN the API returns 403 and the attempt is in the client's access list.

**TS-120 — Platform token on a client endpoint** (Negative; traces: FR-178; BR-PAD-01)

GIVEN a platform administrator is signed in,  
WHEN the token is sent to the orders API,  
THEN the API returns 401.

**TS-121 — Audit chain broken** (Negative; traces: FR-186; BR-PAD-01)

GIVEN one stored platform audit row is changed directly,  
WHEN the chain check runs,  
THEN the check fails and names that row.

### 23.22 Offline trading

**TS-122 — Two hours without internet** (Positive; traces: FR-189, FR-191; BR-OFF-01)

GIVEN terminal T1 has a valid lease and the internet is disconnected,  
WHEN 12 cash sales totalling USD 84.00 are made,  
THEN 12 receipts print with different reserved numbers.

**TS-123 — Same batch uploaded twice** (Concurrency; traces: FR-191, FR-192; BR-OFF-02)

GIVEN receipts 1001 to 1012 total USD 84.00,  
WHEN the batch is uploaded twice,  
THEN 12 receipts and USD 84.00 cash exist.

**TS-124 — Price changed during the outage** (Edge; traces: FR-191, FR-192; BR-OFF-02)

GIVEN a latte is USD 3.00 in the snapshot and USD 3.20 online,  
WHEN an offline latte sale is synchronized,  
THEN the posted price is USD 3.00.

**TS-125 — Ingredient shortage after sync** (Calculation; traces: FR-193; BR-OFF-03)

GIVEN 30 g of beans remain online,  
WHEN an offline sale that used 45 g is synchronized,  
THEN the sale is posted and a shortage of 15 g is opened.

**TS-126 — QR payment while offline** (Negative; traces: FR-190; BR-OFF-01)

GIVEN the outlet is offline,  
WHEN a cashier selects QR payment,  
THEN the option is refused with a reason and no tender is created.

**TS-127 — Shift close with unsynced sales** (Negative; traces: FR-122, FR-194; BR-OFF-03)

GIVEN two receipts are still on terminal T1,  
WHEN the cashier closes the shift,  
THEN the API returns 409 UNSYNCED_EVENTS.

### 23.23 Data governance

**TS-128 — Complete client export** (Positive; traces: FR-196; BR-DGV-01)

GIVEN a suspended client has 5 GB of data,  
WHEN the owner requests an export,  
THEN the archive is ready within 4 hours and its row counts match the database.

**TS-129 — Erasure date** (Calculation; traces: FR-197, FR-198; BR-DGV-02)

GIVEN a workspace closed on 6 June 2027,  
WHEN the 90-day period is applied,  
THEN erasure may run from 4 September 2027 and leaves zero rows.

**TS-130 — Restore one company** (Edge; traces: FR-199; BR-DGV-03)

GIVEN BKK Coffee asks for yesterday's 14:00 state,  
WHEN the restore is released,  
THEN BKK Coffee data matches 14:00 and Riverside Tea checksums are unchanged.

**TS-131 — Restore approved by the requester** (Negative; traces: FR-199; BR-DGV-03)

GIVEN one operator requested the restore,  
WHEN the same operator approves it,  
THEN the API returns 403 and the request stays open.

### 23.24 Public API

**TS-132 — Revoked API key** (Negative; traces: FR-202; BR-DEV-01)

GIVEN an API key is revoked,  
WHEN a request uses it 60 seconds later,  
THEN the API returns 401.

**TS-133 — Webhook to a private address** (Negative; traces: FR-204, FR-205; BR-DEV-02)

GIVEN an owner enters https://10.0.0.5/hook,  
WHEN the endpoint is saved,  
THEN the API returns 422.

| Scenario type | Count |
|---|---|
| Positive | 33 |
| Negative | 36 |
| Calculation | 43 |
| Concurrency | 9 |
| Edge | 12 |
| Total | 133 |

# 24. Project Scope and Implementation Phases

The phase order puts data separation first and automatic sales last. No duration is stated because team size and pilot dates are open decisions.

| Phase | Scope | Exit gate |
|---|---|---|
| 1 SaaS foundation | Workspace sign-in, forced row-level security, provisioning, company profile, outlets, menu, prices and recipes | Two companies pass all isolation tests and no vendor data appears in a new workspace |
| 2 Selling and operator tools | Tables, orders, kitchen, checks, payments, stock, shift close, plans and limits, platform console and support access | One test company completes a trading day, and support works only with approval |
| 3 Pilot | Purchasing, counts, loyalty, delivery, offline trading, subscription invoices with manual payment confirmation | Two or three real cafés trade for one full month and pay one invoice |
| 4 Reports and scale | Reporting, migration, provider payments for subscriptions, load, recovery and penetration tests | Service targets, one-company restore and independent test pass |
| 5 Growth | Online sign-up, single sign-on, public API and webhooks | Ten new companies start without help from the development team |

**Before phase 1:** decide plans and prices, offline policy, hosting region, legal terms and the pilot clients.

# 25. Risks and Mitigation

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


# 26. Appendices

The appendices provide deployment, traceability, inventory and reference material. Appendices B, C, D, E and H are generated from the same requirement registry as Sections 7–23, so identifiers are consistent.

## Appendix A. Docker Compose Deployment Blueprint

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

## Appendix B. Requirements Traceability Matrix

Every mandatory functional requirement is mapped to business rules, database entities, API endpoints, UI screens, acceptance criteria, acceptance test cases and Given-When-Then scenarios. Optional requirements follow the same pattern when enabled.

[[LANDSCAPE_START]]
| Req ID | Title | Phase | Business rules | Database entities | API endpoints | UI screens | AC | Tests |
|---|---|---|---|---|---|---|---|---|
| FR-001 | Assign each outlet its own trading-day cutoff and time zone | 1 | BR-IAM-01 | outlets | API-IAM-005 | UI-IAM-01 | AC-001 | AT-001 ; TS-001, TS-075 |
| FR-002 | Protect the historical outlet identity on receipts | 1 | BR-IAM-01 | outlets | API-IAM-003 | UI-IAM-01 | AC-002 | AT-002 |
| FR-003 | Pair a register to one approved outlet | 1 | BR-IAM-02 | terminals | API-IAM-011 | UI-IAM-02 | AC-003 | AT-003 ; TS-002, TS-073 |
| FR-004 | Invalidate a retired terminal's active access | 1 | BR-IAM-02 | terminals | API-IAM-012 | UI-IAM-02 | AC-004 | AT-004 |
| FR-005 | Disable active staff sessions after account suspension | 1 | — | users | API-IAM-018 | UI-IAM-03 | AC-005 | AT-005 ; TS-003 |
| FR-006 | Require a second factor for administrative work | 1 | — | users | API-IAM-016 | UI-IAM-03 | AC-006 | AT-006 |
| FR-007 | Restrict staff duties by active outlet and role | 1 | — | grants | API-IAM-024 | UI-IAM-04 | AC-007 | AT-007 ; TS-004 |
| FR-008 | Expire temporary cover at the configured instant | 1 | — | grants | API-IAM-025 | UI-IAM-04 | AC-008 | AT-008 |
| FR-009 | Publish bilingual menu names and a preparation destination | 1 | BR-MNU-01 | menu_items | API-MNU-005 | UI-MNU-01 | AC-009 | AT-009 ; TS-005 |
| FR-010 | Keep retired dishes on historical checks | 1 | BR-MNU-01 | menu_items | API-MNU-006 | UI-MNU-01 | AC-010 | AT-010 |
| FR-011 | Resolve the price and recipe for the selected size | 1 | BR-MNU-02 | variants | API-MNU-012 | UI-MNU-02 | AC-011 | AT-011 ; TS-006 |
| FR-012 | Prevent accidental substitutions between sizes | 1 | BR-MNU-02 | variants | API-MNU-010 | UI-MNU-02 | AC-012 | AT-012 |
| FR-013 | Enforce minimum and maximum option counts before sending | 1 | — | modifier_groups | API-MNU-018 | UI-MNU-03 | AC-013 | AT-013 ; TS-007 |
| FR-014 | Preserve display order for fast counter entry | 1 | — | modifier_groups | API-MNU-016 | UI-MNU-03 | AC-014 | AT-014 |
| FR-015 | Carry the charged option and its ingredient changes into preparation | 1 | BR-MNU-04 | options | API-MNU-024 | UI-MNU-04, UI-ORD-05 | AC-015 | AT-015 ; TS-008 |
| FR-016 | Replace the default ingredient when an alternative is selected | 1 | BR-MNU-04 | options | API-MNU-022 | UI-MNU-04, UI-ORD-05 | AC-016 | AT-016 |
| FR-017 | Channel availability | 1 | — | menu_items, variants | API-MNU-003, API-MNU-010 | UI-MNU-01, UI-MNU-02 | AC-017 | AT-017 |
| FR-018 | Meal deal routing | 1 | — | menu_items, order_lines, ticket_items | API-MNU-005, API-ORD-003 | UI-MNU-01, UI-ORD-01, UI-ORD-05 | AC-018 | AT-018 ; TS-005, TS-104 |
| FR-019 | Resolve a single effective price book by channel, outlet and time | 1 | BR-PRC-01 | price_books | API-PRC-005 | UI-PRC-01 | AC-019 | AT-019 ; TS-009 |
| FR-020 | Reject overlapping rules with identical priority | 1 | BR-PRC-01 | price_books | API-PRC-003 | UI-PRC-01 | AC-020 | AT-020 |
| FR-021 | Apply one eligible offer to qualifying quantities under a declared stacking policy | 1 | BR-PRC-02 | offers | API-PRC-011 | UI-PRC-02 | AC-021 | AT-021 ; TS-010 |
| FR-022 | Use a half-open promotional window | 1 | BR-PRC-02 | offers | API-PRC-012 | UI-PRC-02 | AC-022 | AT-022 |
| FR-023 | Calculate service charges using the configured discounted base | 1 | — | charges | API-PRC-018 | UI-PRC-03 | AC-023 | AT-023 ; TS-011, TS-076 |
| FR-024 | Separate inclusive tax from additional tax | 1 | — | charges | API-PRC-016 | UI-PRC-03 | AC-024 | AT-024 |
| FR-025 | Require independent approval above the cashier's discount ceiling | 1 | — | overrides | API-PRC-024 | UI-PRC-04 | AC-025 | AT-025 ; TS-012, TS-025, TS-076, TS-086 |
| FR-026 | Retain the exact before-and-after amounts | 1 | — | overrides | API-PRC-025 | UI-PRC-04 | AC-026 | AT-026 |
| FR-027 | Group tables by outlet and service area | 2 | BR-FLR-01 | areas | API-FLR-005 | UI-FLR-01 | AC-027 | AT-027 ; TS-013 |
| FR-028 | Retire an empty area without removing table history | 2 | BR-FLR-01 | areas | API-FLR-003 | UI-FLR-01 | AC-028 | AT-028 |
| FR-029 | Serialize opening a table session across serving devices | 2 | BR-FLR-02 | dining_tables | API-FLR-011 | UI-FLR-02 | AC-029 | AT-029 ; TS-014, TS-065 |
| FR-030 | Warn before seating more guests than configured capacity | 2 | BR-FLR-02 | dining_tables | API-FLR-012 | UI-FLR-02 | AC-030 | AT-030 |
| FR-031 | Transfer an open party without reissuing sent food | 2 | — | table_sessions | API-FLR-018 | UI-FLR-03 | AC-031 | AT-031 ; TS-015, TS-065 |
| FR-032 | Combine compatible open sessions while preserving origin references | 2 | — | table_sessions | API-FLR-019 | UI-FLR-03 | AC-032 | AT-032 |
| FR-033 | Assign individual items to guest seats for bill splitting | 2 | — | seat_allocations | API-FLR-025 | UI-FLR-04 | AC-033 | AT-033 ; TS-016 |
| FR-034 | Retain unassigned shared items until explicitly allocated | 2 | — | seat_allocations | API-FLR-023 | UI-FLR-04 | AC-034 | AT-034 |
| FR-035 | Support dine-in, takeaway and delivery with channel-specific required fields | 2 | BR-ORD-01 | orders | API-ORD-005 | UI-ORD-01, UI-ORD-05 | AC-035 | AT-035 ; TS-017, TS-066 |
| FR-036 | Send only unsent changes on the next submission | 2 | BR-ORD-01 | orders | API-ORD-003 | UI-ORD-01, UI-ORD-05 | AC-036 | AT-036 ; TS-005, TS-104 |
| FR-037 | Snapshot price, route and requested preparation for each order line | 2 | BR-ORD-02 | order_lines | API-ORD-011 | UI-ORD-02, UI-ORD-05 | AC-037 | AT-037 ; TS-018, TS-086 |
| FR-038 | Preserve the original revision when editing sent food | 2 | BR-ORD-02 | order_lines | API-ORD-009 | UI-ORD-02, UI-ORD-05 | AC-038 | AT-038 ; TS-022, TS-066, TS-070, TS-072 |
| FR-039 | Persist each option separately from free-text instructions | 2 | — | line_options | API-ORD-017 | UI-ORD-03 | AC-039 | AT-039 ; TS-019, TS-067 |
| FR-040 | Reject options belonging to another menu item | 2 | — | line_options | API-ORD-015 | UI-ORD-03 | AC-040 | AT-040 |
| FR-041 | Show completed and outstanding station items before handoff | 2 | — | handoffs | API-ORD-023 | UI-ORD-04, UI-KDS-05 | AC-041 | AT-041 ; TS-020, TS-070 |
| FR-042 | Record the person and time responsible for release | 2 | — | handoffs | API-ORD-021 | UI-ORD-04, UI-KDS-05 | AC-042 | AT-042 |
| FR-043 | Payment and release sequence | 2 | — | orders, tenders, tickets | API-ORD-003, API-PAY-006 | UI-ORD-01, UI-ORD-05, UI-BIL-05, UI-PAY-01 | AC-043 | AT-043 ; TS-005, TS-104 |
| FR-044 | Special preparation notes | 2 | — | order_lines, tickets | API-ORD-009, API-KDS-011 | UI-ORD-02, UI-ORD-05, UI-KDS-02, UI-KDS-05 | AC-044 | AT-044 ; TS-022, TS-066, TS-070, TS-072 |
| FR-045 | Route drinks and hot food to distinct assigned preparation stations | 2 | BR-KDS-01 | stations | API-KDS-005 | UI-KDS-01 | AC-045 | AT-045 ; TS-021, TS-073 |
| FR-046 | Use an approved fallback route when the display is unavailable | 2 | BR-KDS-01 | stations | API-KDS-003 | UI-KDS-01 | AC-046 | AT-046 |
| FR-047 | Deduplicate ticket dispatch by order, station and send revision | 2 | BR-KDS-02 | tickets | API-KDS-011 | UI-KDS-02, UI-KDS-05 | AC-047 | AT-047 ; TS-022, TS-066, TS-070, TS-072 |
| FR-048 | Retain elapsed preparation time across screen refresh | 2 | BR-KDS-02 | tickets | API-KDS-013 | UI-KDS-02, UI-KDS-05 | AC-048 | AT-048 |
| FR-049 | Commit one preparation start and one ingredient issue per item revision | 2 | BR-KDS-03 | ticket_items | API-KDS-019 | UI-KDS-03, UI-KDS-05 | AC-049 | AT-049 ; TS-023, TS-067, TS-069, TS-080 |
| FR-050 | Distinguish cancellation before preparation from disposal after start | 2 | BR-KDS-03 | ticket_items | API-KDS-017 | UI-KDS-03, UI-KDS-05 | AC-050 | AT-050 |
| FR-051 | Link a replacement to its original preparation item and reason | 2 | — | remakes | API-KDS-025 | UI-KDS-04 | AC-051 | AT-051 ; TS-024, TS-068, TS-079 |
| FR-052 | Charge inventory for actual replacement consumption | 2 | — | remakes | API-KDS-023 | UI-KDS-04 | AC-052 | AT-052 |
| FR-053 | Prep delay escalation | 2 | — | tickets | API-KDS-009 | UI-KDS-02, UI-KDS-05 | AC-053 | AT-053 |
| FR-054 | Recover missed station work | 2 | — | device_jobs, tickets | API-RPT-018, API-KDS-011 | UI-RPT-04, UI-KDS-02, UI-KDS-05 | AC-054 | AT-054 ; TS-022, TS-066, TS-070, TS-072 |
| FR-055 | Recalculate amounts from server-side line and pricing snapshots | 2 | BR-BIL-01 | checks | API-BIL-005 | UI-ORD-05, UI-BIL-01 | AC-055 | AT-055 ; TS-012, TS-025, TS-076, TS-086 |
| FR-056 | Block closure while any unapplied balance remains | 2 | BR-BIL-01 | checks | API-BIL-006 | UI-ORD-05, UI-BIL-01 | AC-056 | AT-056 ; TS-027, TS-074 |
| FR-057 | Allocate each ordered quantity once across active checks | 2 | BR-BIL-02 | check_lines | API-BIL-012 | UI-BIL-02, UI-BIL-05 | AC-057 | AT-057 ; TS-026, TS-074 |
| FR-058 | Distribute order discounts without losing the final minor unit | 2 | BR-BIL-02 | check_lines | API-BIL-010 | UI-BIL-02, UI-BIL-05 | AC-058 | AT-058 |
| FR-059 | Split an open check by guest, selected item or amount | 2 | BR-BIL-03 | splits | API-BIL-018 | UI-BIL-03, UI-BIL-05 | AC-059 | AT-059 ; TS-027, TS-074 |
| FR-060 | Protect paid portions from reassignment | 2 | BR-BIL-03 | splits | API-BIL-019 | UI-BIL-03, UI-BIL-05 | AC-060 | AT-060 |
| FR-061 | Generate one numbered final receipt for each settled check | 2 | — | receipts | API-BIL-025 | UI-BIL-04, UI-BIL-05 | AC-061 | AT-061 ; TS-028, TS-082 |
| FR-062 | Reprint a historical receipt without posting another tender | 2 | — | receipts | API-BIL-026 | UI-BIL-04, UI-BIL-05 | AC-062 | AT-062 |
| FR-063 | Complimentary item | 2 | — | overrides, checks, usage_events | API-PRC-024, API-BIL-005 | UI-PRC-04, UI-ORD-05, UI-BIL-01 | AC-063 | AT-063 ; TS-012, TS-025, TS-076, TS-086 |
| FR-064 | Close split parents | 2 | — | checks, splits, table_sessions | API-BIL-018, API-BIL-006 | UI-BIL-03, UI-BIL-05, UI-ORD-05, UI-BIL-01 | AC-064 | AT-064 ; TS-027, TS-074 |
| FR-065 | Settle a check using a combination of verified tenders | 2 | BR-PAY-01 | tenders | API-PAY-005 | UI-BIL-05, UI-PAY-01 | AC-065 | AT-065 ; TS-029, TS-071 |
| FR-066 | Separate cash received from cash applied | 2 | BR-PAY-01 | tenders | API-PAY-006 | UI-BIL-05, UI-PAY-01 | AC-066 | AT-066 |
| FR-067 | Authenticate provider events and match merchant, amount and currency | 2 | BR-PAY-02 | payment_events | API-PAY-011 | UI-PAY-02 | AC-067 | AT-067 ; TS-030, TS-071 |
| FR-068 | Record a successful callback only once | 2 | BR-PAY-02 | payment_events | API-PAY-010 | UI-PAY-02 | AC-068 | AT-068 |
| FR-069 | Cap approved refunds by the remaining captured amount | 2 | BR-PAY-03 | refunds | API-PAY-016 | UI-PAY-03 | AC-069 | AT-069 ; TS-031, TS-078, TS-085 |
| FR-070 | Keep financial refunds independent of ingredient returns | 2 | BR-PAY-03 | refunds | API-PAY-017 | UI-PAY-03 | AC-070 | AT-070 |
| FR-071 | Snapshot the authorized conversion rate with each foreign tender | 2 | — | fx_rates | API-PAY-024 | UI-PAY-04 | AC-071 | AT-071 ; TS-032 |
| FR-072 | Preserve transaction rate after subsequent currency changes | 2 | — | fx_rates | API-PAY-022 | UI-PAY-04 | AC-072 | AT-072 |
| FR-073 | Version recipes before changing their ingredient requirements | 1 | BR-REC-01 | recipes | API-REC-005 | UI-REC-01 | AC-073 | AT-073 ; TS-033 |
| FR-074 | Prevent two effective recipes for the same variant and preparation time | 1 | BR-REC-01 | recipes | API-REC-006 | UI-REC-01 | AC-074 | AT-074 |
| FR-075 | Convert each recipe component to the ingredient's base unit | 1 | BR-REC-02 | components | API-REC-012 | UI-REC-02 | AC-075 | AT-075 ; TS-034 |
| FR-076 | Reject an incompatible unit without an approved conversion | 1 | BR-REC-02 | components | API-REC-010 | UI-REC-02 | AC-076 | AT-076 |
| FR-077 | Consume source lots and create the actual prepared yield together | 1 | — | prep_batches | API-REC-018 | UI-REC-03 | AC-077 | AT-077 ; TS-035, TS-077 |
| FR-078 | Use actual yield to calculate the prepared unit cost | 1 | — | prep_batches | API-REC-019 | UI-REC-03 | AC-078 | AT-078 |
| FR-079 | Apply the frozen recipe and selected substitutions at preparation start | 1 | BR-REC-04 | usage_events | API-REC-023 | UI-REC-04 | AC-079 | AT-079 ; TS-036, TS-067, TS-068, TS-069, TS-077, TS-078, TS-079, TS-083 |
| FR-080 | Reverse only an authorized unconsumed issue | 1 | BR-REC-04 | usage_events | API-REC-024 | UI-REC-04 | AC-080 | AT-080 |
| FR-081 | Track each ingredient in its designated base unit and purchase pack size | 2 | BR-INV-01 | ingredients | API-INV-005 | UI-INV-01, UI-INV-05 | AC-081 | AT-081 ; TS-037 |
| FR-082 | Flag available stock at or below its configured reorder point | 2 | BR-INV-01 | ingredients | API-INV-003 | UI-INV-01, UI-INV-05 | AC-082 | AT-082 |
| FR-083 | Allocate eligible lots in earliest-expiry order with a stable tie-breaker | 2 | BR-INV-02 | lots | API-INV-011 | UI-INV-02, UI-INV-05 | AC-083 | AT-083 ; TS-038, TS-080, TS-083 |
| FR-084 | Exclude quarantined or expired lots from allocation | 2 | BR-INV-02 | lots | API-INV-012 | UI-INV-02, UI-INV-05 | AC-084 | AT-084 |
| FR-085 | Append signed movements for receipts, usage, transfer, waste and approved adjustments | 2 | — | movements | API-INV-016 | UI-INV-03 | AC-085 | AT-085 ; TS-039 |
| FR-086 | Preserve original movements when correcting an error | 2 | — | movements | API-INV-015 | UI-INV-03 | AC-086 | AT-086 |
| FR-087 | Separate store, prep, quarantine and transit balances | 2 | — | locations | API-INV-021 | UI-INV-04 | AC-087 | AT-087 ; TS-040 |
| FR-088 | Prevent retirement while any ingredient balance remains | 2 | — | locations | API-INV-019 | UI-INV-04 | AC-088 | AT-088 |
| FR-089 | Require an approved supplier for new purchase commitments | 3 | BR-PUR-01 | suppliers | API-PUR-005 | UI-PUR-01 | AC-089 | AT-089 ; TS-041 |
| FR-090 | Retain historic delivery references after suspension | 3 | BR-PUR-01 | suppliers | API-PUR-006 | UI-PUR-01 | AC-090 | AT-090 |
| FR-091 | Authorize order quantities and prices before receiving | 3 | BR-PUR-02 | purchase_orders | API-PUR-012 | UI-INV-05, UI-PUR-02 | AC-091 | AT-091 ; TS-042 |
| FR-092 | Track outstanding quantities after partial receipt | 3 | BR-PUR-02 | purchase_orders | API-PUR-013 | UI-INV-05, UI-PUR-02 | AC-092 | AT-092 |
| FR-093 | Post received ingredients and cost by accepted quantity and pack conversion | 3 | — | goods_receipts | API-PUR-020 | UI-PUR-03 | AC-093 | AT-093 ; TS-043 |
| FR-094 | Deduplicate supplier delivery references within a merchant | 3 | — | goods_receipts | API-PUR-021 | UI-PUR-03 | AC-094 | AT-094 |
| FR-095 | Track stock between dispatch and destination acceptance | 3 | — | transfers | API-PUR-027 | UI-PUR-04 | AC-095 | AT-095 ; TS-044 |
| FR-096 | Keep unresolved differences visible at the destination | 3 | — | transfers | API-PUR-028 | UI-PUR-04 | AC-096 | AT-096 |
| FR-097 | Distinguish unissued stock waste from ingredients already consumed in preparation | 3 | BR-CNT-01 | waste | API-CNT-004 | UI-CNT-01 | AC-097 | AT-097 ; TS-045, TS-068 |
| FR-098 | Require a reason and unit for spoilage | 3 | BR-CNT-01 | waste | API-CNT-003 | UI-CNT-01 | AC-098 | AT-098 |
| FR-099 | Preserve a count snapshot and isolate movements after its cutoff | 3 | BR-CNT-02 | counts | API-CNT-010 | UI-CNT-02 | AC-099 | AT-099 ; TS-046, TS-084 |
| FR-100 | Hide expected quantities from blind counters | 3 | BR-CNT-02 | counts | API-CNT-011 | UI-CNT-02 | AC-100 | AT-100 |
| FR-101 | Calculate variance as observed less expected in the base unit | 3 | — | count_lines | API-CNT-016 | UI-CNT-03 | AC-101 | AT-101 ; TS-047 |
| FR-102 | Track a second observation separately from the original | 3 | — | count_lines | API-CNT-015 | UI-CNT-03 | AC-102 | AT-102 |
| FR-103 | Require independent authorization for a stock correction | 3 | — | adjustments | API-CNT-022 | UI-CNT-04 | AC-103 | AT-103 ; TS-048, TS-084 |
| FR-104 | Post one adjustment against an approved variance | 3 | — | adjustments | API-CNT-023 | UI-CNT-04 | AC-104 | AT-104 |
| FR-105 | Allow anonymous sales without forcing loyalty enrollment | 3 | BR-CRM-01 | customers | API-CRM-004 | UI-CRM-01 | AC-105 | AT-105 ; TS-049 |
| FR-106 | Review possible duplicates before merging customer profiles | 3 | BR-CRM-01 | customers | API-CRM-003 | UI-CRM-01 | AC-106 | AT-106 |
| FR-107 | Define eligible net spend and award rounding by program version | 3 | BR-CRM-02 | loyalty_rules | API-CRM-010 | UI-CRM-02 | AC-107 | AT-107 ; TS-050 |
| FR-108 | Exclude service charge and tax when the program specifies net food value | 3 | BR-CRM-02 | loyalty_rules | API-CRM-008 | UI-CRM-02 | AC-108 | AT-108 |
| FR-109 | Record award and redemption events once per business reference | 3 | — | point_events | API-CRM-014 | UI-CRM-03 | AC-109 | AT-109 ; TS-051, TS-085 |
| FR-110 | Reverse the appropriate points after a partial refund | 3 | — | point_events | API-CRM-015 | UI-CRM-03 | AC-110 | AT-110 |
| FR-111 | Separate pickup notices from promotional opt-ins | 3 | — | consents | API-CRM-021 | UI-CRM-04 | AC-111 | AT-111 ; TS-052 |
| FR-112 | Verify current permission at dispatch | 3 | — | consents | API-CRM-019 | UI-CRM-04 | AC-112 | AT-112 |
| FR-113 | Deduplicate external orders using outlet, channel and partner reference | 3 | BR-DLV-01 | channel_orders | API-DLV-005 | UI-DLV-01 | AC-113 | AT-113 ; TS-053, TS-072, TS-081 |
| FR-114 | Confirm availability and totals before accepting partner fulfillment | 3 | BR-DLV-01 | channel_orders | API-DLV-006 | UI-DLV-01 | AC-114 | AT-114 |
| FR-115 | Show a pickup reference without exposing guest details | 3 | BR-DLV-02 | pickup_queue | API-DLV-012 | UI-DLV-02 | AC-115 | AT-115 ; TS-054 |
| FR-116 | Remove collected orders promptly from the ready list | 3 | BR-DLV-02 | pickup_queue | API-DLV-013 | UI-DLV-02 | AC-116 | AT-116 |
| FR-117 | Record courier handoff separately from delivery completion | 3 | — | dispatches | API-DLV-019 | UI-DLV-03 | AC-117 | AT-117 ; TS-055 |
| FR-118 | Limit address visibility to authorized delivery staff | 3 | — | dispatches | API-DLV-020 | UI-DLV-03 | AC-118 | AT-118 |
| FR-119 | Record platform fees separately from gross food sales | 3 | BR-DLV-04 | partner_settlements | API-DLV-026 | UI-DLV-04 | AC-119 | AT-119 ; TS-056, TS-081 |
| FR-120 | Flag missing or short provider settlement | 3 | BR-DLV-04 | partner_settlements | API-DLV-024 | UI-DLV-04 | AC-120 | AT-120 |
| FR-121 | Restrict a register and currency to one open drawer session | 2 | BR-FIN-01 | shifts | API-FIN-004 | UI-FIN-01, UI-FIN-05 | AC-121 | AT-121 ; TS-057, TS-075 |
| FR-122 | Preserve outlet trading date across a midnight shift | 2 | BR-FIN-01 | shifts | API-FIN-003 | UI-FIN-01, UI-FIN-05 | AC-122 | AT-122 ; TS-127 |
| FR-123 | Post signed movements for cash sales, refunds, payouts and drops | 2 | BR-FIN-02 | cash_entries | API-FIN-009 | UI-FIN-02, UI-FIN-05 | AC-123 | AT-123 ; TS-058 |
| FR-124 | Exclude verified QR tenders from physical drawer amounts | 2 | BR-FIN-02 | cash_entries | API-FIN-008 | UI-FIN-02, UI-FIN-05 | AC-124 | AT-124 |
| FR-125 | Calculate drawer difference using cash movements and opening float | 2 | BR-FIN-03 | closings | API-FIN-014 | UI-FIN-03, UI-FIN-05 | AC-125 | AT-125 ; TS-059 |
| FR-126 | Keep unexplained differences open for review | 2 | BR-FIN-03 | closings | API-FIN-012 | UI-FIN-03, UI-FIN-05 | AC-126 | AT-126 |
| FR-127 | Balance each accounting export event within one currency | 2 | — | journals | API-FIN-018 | UI-FIN-04 | AC-127 | AT-127 ; TS-060 |
| FR-128 | Preserve event identifiers on repeated exports | 2 | — | journals | API-FIN-017 | UI-FIN-04 | AC-128 | AT-128 |
| FR-129 | Apply the assigned outlet and cost-visibility policy to reports | 4 | BR-RPT-01 | report_runs | API-RPT-003 | UI-RPT-01 | AC-129 | AT-129 ; TS-061 |
| FR-130 | Retain filter and cutoff evidence for a saved report | 4 | BR-RPT-01 | report_runs | API-RPT-002 | UI-RPT-01 | AC-130 | AT-130 |
| FR-131 | Log changes to prices, recipes, comps, voids, refunds and approvals | 4 | BR-RPT-02 | audit_events | API-RPT-007 | UI-RPT-02 | AC-131 | AT-131 ; TS-062 |
| FR-132 | Avoid storing payment credentials in audit detail | 4 | BR-RPT-02 | audit_events | API-RPT-006 | UI-RPT-02 | AC-132 | AT-132 |
| FR-133 | Stage menu, recipe and opening inventory data before live activation | 4 | — | imports | API-RPT-012 | UI-RPT-03 | AC-133 | AT-133 ; TS-063 |
| FR-134 | Preserve stable source keys on replay | 4 | — | imports | API-RPT-013 | UI-RPT-03 | AC-134 | AT-134 |
| FR-135 | Queue station and receipt output durably alongside the source transaction | 4 | — | device_jobs | API-RPT-017 | UI-RPT-04 | AC-135 | AT-135 ; TS-064, TS-082 |
| FR-136 | Retry output without repeating a business event | 4 | — | device_jobs | API-RPT-018 | UI-RPT-04 | AC-136 | AT-136 ; TS-022, TS-066, TS-070, TS-072 |
| FR-137 | Provision a workspace from one command | 1 | BR-TEN-01 | provisioning_runs, tenants, outlets, terminals, staff_invitations, subscriptions | API-TEN-013, API-TEN-002 | UI-TEN-05, UI-TEN-04 | AC-137 | AT-137 ; TS-097 |
| FR-138 | Resume a failed provisioning run | 1 | BR-TEN-01 | provisioning_runs | API-TEN-015, API-TEN-016 | UI-TEN-05 | AC-138 | AT-138 ; TS-098 |
| FR-139 | Start with an empty company profile | 1 | BR-TEN-02 | tenants | API-TEN-030, API-TEN-029 | UI-TEN-01 | AC-139 | AT-139 ; TS-099 |
| FR-140 | Resolve the workspace from its address | 1 | BR-AUT-01 | tenant_domains | API-TEN-023, API-TEN-024, API-AUT-001 | UI-TEN-03, UI-AUT-01 | AC-140 | AT-140 ; TS-087 |
| FR-141 | Verify a custom address | 1 | — | tenant_domains | API-TEN-028 | UI-TEN-03 | AC-141 | AT-141 |
| FR-142 | Control tenant status changes | 1 | BR-TEN-03 | tenants, lifecycle_events | API-TEN-007, API-TEN-006, API-TEN-008, API-TEN-009, API-TEN-034 | UI-TEN-04 | AC-142 | AT-142 ; TS-115, TS-116 |
| FR-143 | Protect open service during a status change | 1 | BR-TEN-03 | tenants, lifecycle_events, shifts | API-TEN-007 | UI-TEN-04 | AC-143 | AT-143 ; TS-115 |
| FR-144 | Guide the owner to go live | 1 | — | onboarding_tasks | API-TEN-031, API-TEN-033 | UI-TEN-02 | AC-144 | AT-144 |
| FR-145 | List tenants for platform staff | 1 | BR-PAD-02 | tenants, usage_counters | API-TEN-001, API-TEN-003, API-TEN-010 | UI-TEN-04 | AC-145 | AT-145 |
| FR-147 | Publish versioned plans | 2 | BR-PLN-01 | plans | API-PLN-002, API-PLN-005, API-PLN-006, API-PLN-007 | UI-PLN-01, UI-TEN-07 | AC-147 | AT-147 ; TS-106 |
| FR-148 | Attach limits and features to a plan | 2 | BR-PLN-02 | plan_features | API-PLN-009, API-PLN-011, API-PLN-008 | UI-PLN-01 | AC-148 | AT-148 |
| FR-149 | Enforce limits on the server | 2 | BR-PLN-02 | usage_counters, plan_features | API-PLN-023, API-IAM-008, API-IAM-002 | UI-PLN-04, UI-IAM-02, UI-IAM-01 | AC-149 | AT-149 ; TS-101, TS-103 |
| FR-150 | Hide and refuse modules outside the plan | 2 | BR-PLN-02 | plan_features | API-PLN-023 | UI-PLN-04 | AC-150 | AT-150 ; TS-101, TS-103 |
| FR-151 | Never block a sale for a plan limit | 2 | BR-PLN-03 | usage_counters, orders | API-PLN-025, API-ORD-003 | UI-PLN-04, UI-ORD-01, UI-ORD-05 | AC-151 | AT-151 ; TS-005, TS-104 |
| FR-152 | Show usage against limits | 2 | — | usage_counters | API-PLN-025, API-PLN-024 | UI-PLN-04 | AC-152 | AT-152 ; TS-104 |
| FR-153 | Grant a time-limited exception | 2 | BR-PLN-04 | entitlement_overrides | API-PLN-019, API-PLN-021, API-PLN-022 | UI-PLN-03 | AC-153 | AT-153 ; TS-105 |
| FR-154 | Sell add-ons | 2 | — | addons, subscription_addons | API-PLN-013, API-PLN-014, API-SUB-011 | UI-PLN-02, UI-SUB-01 | AC-154 | AT-154 ; TS-102 |
| FR-155 | Run a trial | 3 | BR-SUB-01 | subscriptions | API-SUB-002, API-SUB-003 | UI-SUB-01 | AC-155 | AT-155 ; TS-107 |
| FR-156 | Convert a trial to a paid subscription | 3 | BR-SUB-01 | subscriptions | API-SUB-004 | UI-SUB-01 | AC-156 | AT-156 |
| FR-157 | Calculate the renewal invoice | 3 | BR-SUB-02 | platform_invoices, platform_invoice_lines, subscriptions | API-SUB-023, API-SUB-019 | UI-SUB-03, UI-SUB-02 | AC-157 | AT-157 ; TS-108, TS-109 |
| FR-158 | Create one invoice per period | 3 | BR-SUB-02 | platform_invoices | API-SUB-023 | UI-SUB-03 | AC-158 | AT-158 ; TS-108, TS-109 |
| FR-159 | Change plan with a price preview | 3 | BR-SUB-03 | subscriptions, platform_invoices | API-SUB-008, API-SUB-005 | UI-SUB-01 | AC-159 | AT-159 ; TS-110, TS-111 |
| FR-160 | Apply a downgrade at period end | 3 | BR-SUB-03 | subscriptions, usage_counters | API-SUB-005 | UI-SUB-01 | AC-160 | AT-160 ; TS-110, TS-111 |
| FR-161 | Record a manual payment | 3 | BR-SUB-04 | platform_payments, platform_invoices | API-SUB-026, API-SUB-028 | UI-SUB-02, UI-SUB-03 | AC-161 | AT-161 ; TS-112, TS-116 |
| FR-162 | Accept verified provider payments | 3 | BR-SUB-04 | platform_payments | API-SUB-030 | UI-SUB-03 | AC-162 | AT-162 ; TS-113 |
| FR-163 | Follow up unpaid invoices | 3 | BR-SUB-05 | dunning_events, platform_invoices, tenants | API-SUB-040, API-SUB-037 | UI-SUB-05 | AC-163 | AT-163 ; TS-114 |
| FR-164 | Restore service after payment | 3 | BR-SUB-05 | tenants, lifecycle_events, platform_payments | API-SUB-028, API-TEN-008 | UI-SUB-03, UI-TEN-04 | AC-164 | AT-164 ; TS-112, TS-116 |
| FR-165 | Issue credit notes | 3 | BR-SUB-06 | credit_notes | API-SUB-032, API-SUB-034, API-SUB-035 | UI-SUB-04 | AC-165 | AT-165 ; TS-117 |
| FR-166 | Cancel without a sales call | 3 | — | subscriptions | API-SUB-006, API-SUB-007 | UI-SUB-01 | AC-166 | AT-166 |
| FR-167 | Show billing to the client | 3 | BR-TEN-05 | platform_invoices, billing_profiles | API-SUB-017, API-SUB-024, API-SUB-016 | UI-SUB-02, UI-SUB-03 | AC-167 | AT-167 ; TS-090 |
| FR-168 | Sign in within one workspace | 1 | BR-AUT-01 | users, tenant_domains, auth_sessions | API-IAM-027, API-AUT-001 | UI-AUT-01 | AC-168 | AT-168 ; TS-087, TS-088 |
| FR-169 | Bind each session to one tenant | 1 | BR-AUT-02 | auth_sessions | API-IAM-029, API-AUT-002 | UI-AUT-01, UI-ACC-01 | AC-169 | AT-169 ; TS-089 |
| FR-170 | Return a neutral sign-in failure | 1 | — | sign_in_events | API-IAM-027, API-AUT-027 | UI-AUT-01, UI-ACC-05 | AC-170 | AT-170 ; TS-087, TS-088 |
| FR-171 | Rotate refresh tokens | 1 | — | auth_sessions | API-IAM-029, API-AUT-003 | UI-AUT-01, UI-ACC-01 | AC-171 | AT-171 ; TS-089 |
| FR-172 | Require a second factor | 1 | BR-AUT-03 | mfa_factors, access_policies | API-AUT-006, API-AUT-007, API-IAM-028 | UI-ACC-02, UI-AUT-01 | AC-172 | AT-172 ; TS-094 |
| FR-173 | Reset a password safely | 1 | — | password_resets, auth_sessions | API-AUT-009, API-AUT-010 | UI-AUT-01, UI-AUT-02 | AC-173 | AT-173 |
| FR-174 | Invite staff | 1 | BR-AUT-04 | staff_invitations, grants | API-AUT-013, API-AUT-016, API-AUT-015 | UI-ACC-03, UI-ACC-06 | AC-174 | AT-174 ; TS-096 |
| FR-175 | Tighten security policy | 1 | BR-AUT-03 | access_policies | API-AUT-017, API-AUT-019 | UI-ACC-04 | AC-175 | AT-175 ; TS-095 |
| FR-176 | End sessions remotely | 1 | — | auth_sessions | API-AUT-002, API-AUT-003, API-AUT-004 | UI-ACC-01 | AC-176 | AT-176 ; TS-089 |
| FR-178 | Separate platform staff from client staff | 2 | BR-PAD-01 | platform_users | API-PAD-002, API-PAD-005 | UI-PAD-03 | AC-178 | AT-178 ; TS-120 |
| FR-179 | Require client approval for support access | 2 | BR-PAD-02 | support_grants, support_tickets | API-PAD-008, API-PAD-010, API-PAD-011 | UI-PAD-02, UI-PAD-07 | AC-179 | AT-179 ; TS-118 |
| FR-180 | Limit support access | 2 | BR-PAD-02 | support_grants | API-PAD-014, API-PAD-013 | UI-PAD-07, UI-PAD-02 | AC-180 | AT-180 ; TS-119 |
| FR-181 | Show support access to the client | 2 | BR-PAD-02 | support_grants, audit_events | API-PAD-007, API-PAD-015 | UI-PAD-07 | AC-181 | AT-181 |
| FR-182 | Manage support tickets | 2 | — | support_tickets | API-PAD-017, API-PAD-021, API-PAD-022 | UI-PAD-02, UI-PAD-08 | AC-182 | AT-182 |
| FR-183 | Monitor tenant health | 2 | — | tenant_health | API-PAD-046, API-PAD-045 | UI-PAD-01 | AC-183 | AT-183 |
| FR-184 | Announce changes and incidents | 2 | — | announcements, incidents | API-PAD-029, API-PAD-039, API-PAD-044, API-PAD-043 | UI-PAD-05, UI-PAD-09 | AC-184 | AT-184 |
| FR-185 | Release features gradually | 2 | — | feature_flags | API-PAD-033, API-PAD-037 | UI-PAD-04 | AC-185 | AT-185 |
| FR-186 | Audit platform actions | 2 | BR-PAD-01 | platform_audit_events | API-PAD-047, API-PAD-049 | UI-PAD-06 | AC-186 | AT-186 ; TS-121 |
| FR-187 | Set offline limits | 3 | BR-OFF-01 | offline_policies | API-OFF-002, API-OFF-004 | UI-OFF-01 | AC-187 | AT-187 |
| FR-188 | Prepare each terminal in advance | 3 | BR-OFF-02 | offline_leases | API-OFF-006, API-OFF-008 | UI-OFF-02 | AC-188 | AT-188 |
| FR-189 | Continue cash sales offline | 3 | BR-OFF-01 | offline_events, offline_leases | API-OFF-014, API-OFF-007 | UI-OFF-02 | AC-189 | AT-189 ; TS-122 |
| FR-190 | Refuse unsafe offline actions | 3 | BR-OFF-01 | offline_policies | API-OFF-003 | UI-OFF-01 | AC-190 | AT-190 ; TS-126 |
| FR-191 | Synchronize once and in order | 3 | BR-OFF-02 | offline_batches, offline_events, receipts, cash_entries | API-OFF-014, API-OFF-012 | UI-OFF-02 | AC-191 | AT-191 ; TS-122, TS-123, TS-124 |
| FR-192 | Keep the price charged offline | 3 | BR-OFF-02 | offline_events, checks | API-OFF-012 | UI-OFF-02 | AC-192 | AT-192 ; TS-123, TS-124 |
| FR-193 | Send differences to a supervisor | 3 | BR-OFF-03 | sync_conflicts, movements | API-OFF-018, API-OFF-021, API-OFF-022 | UI-OFF-03 | AC-193 | AT-193 ; TS-125 |
| FR-194 | Stop shift close with unsynced sales | 3 | BR-OFF-03 | offline_batches, closings | API-OFF-015, API-FIN-003 | UI-OFF-02, UI-FIN-01, UI-FIN-05 | AC-194 | AT-194 ; TS-127 |
| FR-195 | Enforce tenant isolation in the database | 1 | BR-TEN-05 | tenants | API-DGV-024 | UI-DGV-04 | AC-195 | AT-195 ; TS-091, TS-092, TS-093 |
| FR-196 | Export all client data | 1 | BR-DGV-01 | data_exports | API-DGV-002, API-DGV-005 | UI-DGV-01 | AC-196 | AT-196 ; TS-128 |
| FR-197 | Erase a closed workspace | 1 | BR-DGV-02 | erasure_requests, lifecycle_events | API-DGV-007, API-DGV-009, API-DGV-012, API-DGV-011 | UI-DGV-02 | AC-197 | AT-197 ; TS-129 |
| FR-198 | Erase one guest | 1 | BR-DGV-02 | erasure_requests, customers | API-DGV-007, API-DGV-012 | UI-DGV-02 | AC-198 | AT-198 ; TS-129 |
| FR-199 | Restore one tenant only | 1 | BR-DGV-03 | restore_requests | API-DGV-015, API-DGV-017, API-DGV-018, API-DGV-019 | UI-DGV-03 | AC-199 | AT-199 ; TS-130, TS-131 |
| FR-200 | Apply retention periods | 1 | BR-DGV-02 | retention_policies | API-DGV-020, API-DGV-022 | UI-DGV-02 | AC-200 | AT-200 |
| FR-201 | Separate files, cache and jobs by tenant | 1 | BR-TEN-05 | tenants, report_runs, device_jobs | API-DGV-024 | UI-DGV-04 | AC-201 | AT-201 ; TS-091, TS-092, TS-093 |

[[LANDSCAPE_END]]
## Appendix C. Database Data Dictionary Catalogue

The complete column-level data dictionary is Section 10.2 (111 tables). This catalogue indexes every table with its module, kind, column count and the number of the subsection that defines it.

| Table | Module | Kind | Specific columns | Defined in | Description |
|---|---|---|---|---|---|
| outlets | M01 Outlet administration | master | 5 | 10.2.1 | Branches of one client company, each with its own trading day and time zone. |
| terminals | M01 Outlet administration | master | 4 | 10.2.2 | Registers and tablets paired to one branch. |
| users | M01 Outlet administration | master | 3 | 10.2.3 | Staff accounts of one client company. The login name is unique within that company only. |
| grants | M01 Outlet administration | master | 5 | 10.2.4 | Role assignments of a user, by branch and period. |
| menu_items | M02 Menu and modifiers | master | 8 | 10.2.5 | Sellable food and drink items with English and Khmer names. |
| variants | M02 Menu and modifiers | master | 6 | 10.2.6 | Sizes or versions of a menu item with their own price and recipe. |
| modifier_groups | M02 Menu and modifiers | master | 5 | 10.2.7 | Sets of choices offered for an item, with minimum and maximum selections. |
| options | M02 Menu and modifiers | master | 5 | 10.2.8 | Single choices in a modifier group, with price and ingredient change. |
| price_books | M03 Prices, deals and charges | master | 7 | 10.2.9 | Dated price lists by channel and branch. |
| offers | M03 Prices, deals and charges | master | 6 | 10.2.10 | Promotions with period, eligibility and stacking policy. |
| charges | M03 Prices, deals and charges | master | 5 | 10.2.11 | Service charge and tax rules by branch and effective date. |
| overrides | M03 Prices, deals and charges | master | 5 | 10.2.12 | Approved exceptions to a line price or discount. |
| areas | M04 Tables and guest service | master | 3 | 10.2.13 | Service areas of a branch, such as Main room or Terrace. |
| dining_tables | M04 Tables and guest service | master | 4 | 10.2.14 | Tables with capacity and area. |
| table_sessions | M04 Tables and guest service | doc | 5 | 10.2.15 | One party's stay at a table, from seating to close. |
| seat_allocations | M04 Tables and guest service | master | 4 | 10.2.16 | Link between ordered items and seats for splitting. |
| orders | M05 Order entry and fulfillment | doc | 9 | 10.2.17 | Guest requests with channel, revision and status. |
| order_lines | M05 Order entry and fulfillment | master | 10 | 10.2.18 | Ordered items with frozen price, route and recipe version. |
| line_options | M05 Order entry and fulfillment | master | 5 | 10.2.19 | Options chosen for an order line with frozen price. |
| handoffs | M05 Order entry and fulfillment | master | 6 | 10.2.20 | Delivery of finished items to the guest or courier. |
| stations | M06 Kitchen and barista display | master | 4 | 10.2.21 | Preparation destinations such as Bar and Kitchen. |
| tickets | M06 Kitchen and barista display | doc | 7 | 10.2.22 | Work sent to one station for one order revision. |
| ticket_items | M06 Kitchen and barista display | master | 8 | 10.2.23 | Single preparation tasks with start and finish time. |
| remakes | M06 Kitchen and barista display | master | 5 | 10.2.24 | Replacement preparations with reason and approver. |
| checks | M07 Checks, splitting and receipts | doc | 9 | 10.2.25 | Amounts to be paid for all or part of an order. |
| check_lines | M07 Checks, splitting and receipts | master | 5 | 10.2.26 | Quantities and amounts allocated to a check. |
| splits | M07 Checks, splitting and receipts | master | 4 | 10.2.27 | Links between a parent check and its divided checks. |
| receipts | M07 Checks, splitting and receipts | master | 6 | 10.2.28 | Issued guest receipts with their permanent number. |
| tenders | M08 Payments and refunds | doc | 10 | 10.2.29 | Payments applied to a check by method and currency. |
| payment_events | M08 Payments and refunds | ledger | 8 | 10.2.30 | Verified messages from a payment provider. |
| refunds | M08 Payments and refunds | doc | 8 | 10.2.31 | Returns of captured money linked to the original tender. |
| fx_rates | M08 Payments and refunds | master | 4 | 10.2.32 | Dated exchange rates used for a second currency. |
| recipes | M09 Recipes and batch preparation | master | 5 | 10.2.33 | Versioned ingredient requirements of a variant or batch. |
| components | M09 Recipes and batch preparation | master | 5 | 10.2.34 | Ingredient quantities of a recipe. |
| prep_batches | M09 Recipes and batch preparation | doc | 5 | 10.2.35 | Production of a prepared item such as syrup. |
| usage_events | M09 Recipes and batch preparation | ledger | 8 | 10.2.36 | Ingredient use recorded at preparation start. |
| ingredients | M10 Ingredients and outlet stock | master | 6 | 10.2.37 | Stock items with base unit, pack size and reorder point. |
| lots | M10 Ingredients and outlet stock | master | 8 | 10.2.38 | Received quantities with cost and expiry date. |
| movements | M10 Ingredients and outlet stock | ledger | 6 | 10.2.39 | Signed stock changes. The balance is their sum. |
| locations | M10 Ingredients and outlet stock | master | 3 | 10.2.40 | Storage places of a branch. |
| suppliers | M11 Purchasing and branch transfers | master | 4 | 10.2.41 | Companies that supply ingredients. |
| purchase_orders | M11 Purchasing and branch transfers | doc | 5 | 10.2.42 | Approved orders to a supplier. |
| goods_receipts | M11 Purchasing and branch transfers | doc | 4 | 10.2.43 | Accepted deliveries that create lots. |
| transfers | M11 Purchasing and branch transfers | doc | 6 | 10.2.44 | Stock sent from one branch to another. |
| waste | M12 Waste and stock counts | master | 5 | 10.2.45 | Recorded loss with reason and approver. |
| counts | M12 Waste and stock counts | doc | 4 | 10.2.46 | Stock counts with a frozen starting balance. |
| count_lines | M12 Waste and stock counts | master | 6 | 10.2.47 | Counted quantity for one ingredient and lot. |
| adjustments | M12 Waste and stock counts | doc | 6 | 10.2.48 | Approved corrections resulting from a count. |
| customers | M13 Customers and loyalty | master | 5 | 10.2.49 | Guests who agreed to a customer record. |
| loyalty_rules | M13 Customers and loyalty | master | 4 | 10.2.50 | Versioned rules for earning and using points. |
| point_events | M13 Customers and loyalty | ledger | 6 | 10.2.51 | Signed changes of loyalty points. |
| consents | M13 Customers and loyalty | master | 6 | 10.2.52 | Contact permissions by purpose. |
| channel_orders | M14 Pickup and delivery | master | 4 | 10.2.53 | Orders received from a delivery partner. |
| pickup_queue | M14 Pickup and delivery | master | 4 | 10.2.54 | Public pickup codes and collection state. |
| dispatches | M14 Pickup and delivery | doc | 5 | 10.2.55 | Handover of an order to a courier. |
| partner_settlements | M14 Pickup and delivery | master | 6 | 10.2.56 | Expected and received partner payments. |
| shifts | M15 Shift close and accounting | doc | 6 | 10.2.57 | Cash drawer sessions by terminal and currency. |
| cash_entries | M15 Shift close and accounting | ledger | 5 | 10.2.58 | Signed cash movements in a shift. |
| closings | M15 Shift close and accounting | master | 5 | 10.2.59 | Counted cash, expected cash and difference. |
| journals | M15 Shift close and accounting | ledger | 6 | 10.2.60 | Accounting export entries. |
| report_runs | M16 Reporting and audit | master | 4 | 10.2.61 | Saved report requests with filters and cutoff. |
| audit_events | M16 Reporting and audit | ledger | 5 | 10.2.62 | Append-only record of sensitive actions inside one company. |
| imports | M16 Reporting and audit | doc | 4 | 10.2.63 | Uploaded data files with checking and commit status. |
| device_jobs | M16 Reporting and audit | master | 8 | 10.2.64 | Print, display and drawer jobs for paired devices. |
| tenants | M17 Tenant onboarding and lifecycle | global | 9 | 10.2.65 | One row per client company (workspace). Holds identity, lifecycle status and locale defaults. No other table may default to another company's profile. |
| currencies | M17 Tenant onboarding and lifecycle | global | 2 | 10.2.66 | Reference list of supported currencies and their minor units. |
| tenant_domains | M17 Tenant onboarding and lifecycle | master | 5 | 10.2.67 | Workspace addresses that resolve a request to one tenant before sign-in. |
| signup_requests | M17 Tenant onboarding and lifecycle | doc | 8 | 10.2.68 | Request for a new workspace, before a tenant exists. The standard tenant_id stays null until provisioning. |
| provisioning_runs | M17 Tenant onboarding and lifecycle | doc | 6 | 10.2.69 | Repeatable job that creates a workspace and its starting records. |
| onboarding_tasks | M17 Tenant onboarding and lifecycle | master | 5 | 10.2.70 | Go-live checklist shown to the tenant owner. |
| lifecycle_events | M17 Tenant onboarding and lifecycle | ledger | 6 | 10.2.71 | Append-only history of tenant status changes. |
| plans | M18 Plans and entitlements | global | 9 | 10.2.72 | Versioned commercial plan offered to clients. |
| plan_features | M18 Plans and entitlements | global | 4 | 10.2.73 | Limit or feature switch attached to a plan version. |
| addons | M18 Plans and entitlements | global | 5 | 10.2.74 | Optional extra sold on top of a plan. |
| entitlement_overrides | M18 Plans and entitlements | master | 6 | 10.2.75 | Approved, time-limited exception to a plan limit for one tenant. |
| usage_counters | M18 Plans and entitlements | master | 5 | 10.2.76 | Current use of each limited resource, updated in the same transaction as the resource. |
| subscriptions | M19 Subscriptions and billing | doc | 8 | 10.2.77 | Commercial agreement between the platform and one tenant. |
| subscription_addons | M19 Subscriptions and billing | master | 4 | 10.2.78 | Add-ons attached to a subscription. |
| billing_profiles | M19 Subscriptions and billing | master | 6 | 10.2.79 | Client details printed on platform invoices. |
| platform_invoices | M19 Subscriptions and billing | doc | 11 | 10.2.80 | Invoice from the platform operator to a client. Separate from guest receipts. |
| platform_invoice_lines | M19 Subscriptions and billing | line | 4 | 10.2.81 | Charge or credit line of a platform invoice. |
| platform_payments | M19 Subscriptions and billing | doc | 7 | 10.2.82 | Money received from a client against platform invoices. |
| credit_notes | M19 Subscriptions and billing | doc | 6 | 10.2.83 | Reduction of an issued platform invoice. |
| dunning_events | M19 Subscriptions and billing | ledger | 5 | 10.2.84 | Append-only record of each reminder and status step for an unpaid invoice. |
| auth_sessions | M20 Workspace sign-in and security | master | 7 | 10.2.85 | Signed-in session bound to one tenant and one realm. |
| mfa_factors | M20 Workspace sign-in and security | master | 4 | 10.2.86 | Second factor enrolled by a user. |
| password_resets | M20 Workspace sign-in and security | master | 4 | 10.2.87 | Single-use reset token for one user in one workspace. |
| staff_invitations | M20 Workspace sign-in and security | master | 6 | 10.2.88 | Invitation for a person to join one workspace. |
| identity_providers | M20 Workspace sign-in and security | config | 6 | 10.2.89 | Enterprise single sign-on connection of one tenant. |
| access_policies | M20 Workspace sign-in and security | config | 4 | 10.2.90 | Tenant security settings that may tighten, never weaken, the platform minimum. |
| sign_in_events | M20 Workspace sign-in and security | ledger | 4 | 10.2.91 | Append-only record of sign-in attempts within a resolved workspace. |
| platform_users | M21 Platform administration and support | global | 5 | 10.2.92 | Member of the platform operator's own team. Never a row in users. |
| support_grants | M21 Platform administration and support | doc | 7 | 10.2.93 | Client-approved, time-limited permission for a support agent to view one workspace. |
| support_tickets | M21 Platform administration and support | doc | 7 | 10.2.94 | Client request for help. |
| announcements | M21 Platform administration and support | global | 5 | 10.2.95 | Notice shown in client workspaces. |
| feature_flags | M21 Platform administration and support | global | 4 | 10.2.96 | Gradual release switch. |
| incidents | M21 Platform administration and support | doc | 6 | 10.2.97 | Platform incident shown on the public status page. The standard tenant_id is null. |
| tenant_health | M21 Platform administration and support | global | 6 | 10.2.98 | Hourly health snapshot per tenant without guest or sales detail. |
| platform_audit_events | M21 Platform administration and support | global | 5 | 10.2.99 | Append-only audit trail of control-plane actions. |
| offline_policies | M22 Offline continuity | config | 5 | 10.2.100 | Limits for trading while an outlet cannot reach the platform. |
| offline_leases | M22 Offline continuity | master | 7 | 10.2.101 | Signed permission for one terminal to trade offline. |
| offline_batches | M22 Offline continuity | doc | 7 | 10.2.102 | Ordered set of offline events uploaded by one terminal. |
| offline_events | M22 Offline continuity | ledger | 6 | 10.2.103 | One sale or stock event recorded offline. |
| sync_conflicts | M22 Offline continuity | doc | 5 | 10.2.104 | Difference that needs a human decision after synchronization. |
| data_exports | M23 Tenant data governance | doc | 6 | 10.2.105 | Complete, portable copy of one tenant's data. |
| erasure_requests | M23 Tenant data governance | doc | 5 | 10.2.106 | Request to delete a closed tenant's data or one guest's personal data. |
| restore_requests | M23 Tenant data governance | doc | 6 | 10.2.107 | Recovery of one tenant to a point in time without changing other tenants. |
| retention_policies | M23 Tenant data governance | config | 3 | 10.2.108 | Retention period per record class. |
| api_keys | M24 Public API and webhooks | master | 6 | 10.2.109 | Credential for a client's own integration. |
| webhook_endpoints | M24 Public API and webhooks | config | 5 | 10.2.110 | Client address that receives event notifications. |
| webhook_deliveries | M24 Public API and webhooks | ledger | 5 | 10.2.111 | One attempt series for one event and endpoint. |

## Appendix D. API Endpoint Inventory

The API exposes 634 endpoints across 114 resources. The table summarizes endpoints per module; full specifications are in Section 15.

| Module | Resources | Endpoints | ID range | Idempotent endpoints |
|---|---|---|---|---|
| M01 Outlet administration | outlets, terminals, users, grants, auth | 30 | API-IAM-001 – API-IAM-030 | 0 |
| M02 Menu and modifiers | menu_items, variants, modifier_groups, options | 25 | API-MNU-001 – API-MNU-025 | 0 |
| M03 Prices, deals and charges | price_books, offers, charges, overrides | 26 | API-PRC-001 – API-PRC-026 | 1 |
| M04 Tables and guest service | areas, dining_tables, table_sessions, seat_allocations | 26 | API-FLR-001 – API-FLR-026 | 1 |
| M05 Order entry and fulfillment | orders, order_lines, line_options, handoffs | 24 | API-ORD-001 – API-ORD-024 | 3 |
| M06 Kitchen and barista display | stations, tickets, ticket_items, remakes | 26 | API-KDS-001 – API-KDS-026 | 3 |
| M07 Checks, splitting and receipts | checks, check_lines, splits, receipts | 27 | API-BIL-001 – API-BIL-027 | 4 |
| M08 Payments and refunds | tenders, payment_events, refunds, fx_rates | 25 | API-PAY-001 – API-PAY-025 | 5 |
| M09 Recipes and batch preparation | recipes, components, prep_batches, usage_events | 24 | API-REC-001 – API-REC-024 | 4 |
| M10 Ingredients and outlet stock | ingredients, lots, movements, locations | 22 | API-INV-001 – API-INV-022 | 2 |
| M11 Purchasing and branch transfers | suppliers, purchase_orders, goods_receipts, transfers | 30 | API-PUR-001 – API-PUR-030 | 9 |
| M12 Waste and stock counts | waste, counts, count_lines, adjustments | 24 | API-CNT-001 – API-CNT-024 | 6 |
| M13 Customers and loyalty | customers, loyalty_rules, point_events, consents | 22 | API-CRM-001 – API-CRM-022 | 4 |
| M14 Pickup and delivery | channel_orders, pickup_queue, dispatches, partner_settlements | 27 | API-DLV-001 – API-DLV-027 | 3 |
| M15 Shift close and accounting | shifts, cash_entries, closings, journals | 18 | API-FIN-001 – API-FIN-018 | 4 |
| M16 Reporting and audit | report_runs, audit_events, imports, device_jobs | 19 | API-RPT-001 – API-RPT-019 | 3 |
| M17 Tenant onboarding and lifecycle | tenants, provisioning, signups, domains, workspace, onboarding, lifecycle | 35 | API-TEN-001 – API-TEN-035 | 8 |
| M18 Plans and entitlements | plans, features, addons, overrides, entitlements, usage | 25 | API-PLN-001 – API-PLN-025 | 0 |
| M19 Subscriptions and billing | subscriptions, subscription_addons, billing_profiles, platform_invoices, platform_payments, credit_notes, dunning | 40 | API-SUB-001 – API-SUB-040 | 9 |
| M20 Workspace sign-in and security | workspaces, sessions, mfa, passwords, invitations, access_policies, identity_providers, sign_in_events | 28 | API-AUT-001 – API-AUT-028 | 0 |
| M21 Platform administration and support | platform_users, support_grants, support_tickets, announcements, feature_flags, incidents, tenant_health, platform_audit | 50 | API-PAD-001 – API-PAD-050 | 2 |
| M22 Offline continuity | policies, leases, batches, events, conflicts | 22 | API-OFF-001 – API-OFF-022 | 2 |
| M23 Tenant data governance | exports, erasures, restores, retention, isolation | 24 | API-DGV-001 – API-DGV-024 | 6 |
| M24 Public API and webhooks | api_keys, webhook_endpoints, webhook_deliveries | 15 | API-DEV-001 – API-DEV-015 | 0 |

## Appendix E. UI Screen Inventory and Navigation Map

The sidebar hierarchy, screen inventory and routes are specified in Sections 14.1 and 14.3. The table below groups screens by top-level navigation entry.

| Navigation group | Screens |
|---|---|
| Outlet administration | Outlets (UI-IAM-01); Terminals (UI-IAM-02); Users (UI-IAM-03); Grants (UI-IAM-04) |
| Menu and modifiers | Menu items (UI-MNU-01); Variants (UI-MNU-02); Modifier groups (UI-MNU-03); Options (UI-MNU-04) |
| Prices, deals and charges | Price books (UI-PRC-01); Offers (UI-PRC-02); Charges (UI-PRC-03); Overrides (UI-PRC-04) |
| Tables and guest service | Areas (UI-FLR-01); Dining tables (UI-FLR-02); Table sessions (UI-FLR-03); Seat allocations (UI-FLR-04) |
| Order entry and fulfillment | Orders (UI-ORD-01); Order lines (UI-ORD-02); Line options (UI-ORD-03); Handoffs (UI-ORD-04); Quick sale (UI-ORD-05) |
| Kitchen and barista display | Stations (UI-KDS-01); Tickets (UI-KDS-02); Ticket items (UI-KDS-03); Remakes (UI-KDS-04); Expediter view (UI-KDS-05) |
| Checks, splitting and receipts | Checks (UI-BIL-01); Check lines (UI-BIL-02); Splits (UI-BIL-03); Receipts (UI-BIL-04); Split and settle (UI-BIL-05) |
| Payments and refunds | Tenders (UI-PAY-01); Payment events (UI-PAY-02); Refunds (UI-PAY-03); Fx rates (UI-PAY-04) |
| Recipes and batch preparation | Recipes (UI-REC-01); Components (UI-REC-02); Prep batches (UI-REC-03); Usage events (UI-REC-04) |
| Ingredients and outlet stock | Ingredients (UI-INV-01); Lots (UI-INV-02); Movements (UI-INV-03); Locations (UI-INV-04); Replenishment (UI-INV-05) |
| Purchasing and branch transfers | Suppliers (UI-PUR-01); Purchase orders (UI-PUR-02); Goods receipts (UI-PUR-03); Transfers (UI-PUR-04) |
| Waste and stock counts | Waste (UI-CNT-01); Counts (UI-CNT-02); Count lines (UI-CNT-03); Adjustments (UI-CNT-04) |
| Customers and loyalty | Customers (UI-CRM-01); Loyalty rules (UI-CRM-02); Point events (UI-CRM-03); Consents (UI-CRM-04) |
| Pickup and delivery | Channel orders (UI-DLV-01); Pickup queue (UI-DLV-02); Dispatches (UI-DLV-03); Partner settlements (UI-DLV-04) |
| Shift close and accounting | Shifts (UI-FIN-01); Cash entries (UI-FIN-02); Closings (UI-FIN-03); Journals (UI-FIN-04); Close register (UI-FIN-05) |
| Reporting and audit | Report runs (UI-RPT-01); Audit events (UI-RPT-02); Imports (UI-RPT-03); Device jobs (UI-RPT-04) |
| Login | Login (UI-AUT-01) |
| Reset password | Reset password (UI-AUT-02) |
| Company | Company profile (UI-TEN-01); Go-live checklist (UI-TEN-02); Workspace address (UI-TEN-03); Data export (UI-DGV-01); Privacy and erasure (UI-DGV-02) |
| Platform console | Companies (UI-TEN-04); New company (UI-TEN-05); Sign-up requests (UI-TEN-06); Plans (UI-PLN-01); Add-ons (UI-PLN-02); Exceptions (UI-PLN-03); Billing (UI-SUB-03); Credit notes (UI-SUB-04); Overdue accounts (UI-SUB-05); Health (UI-PAD-01); Support desk (UI-PAD-02); Platform users (UI-PAD-03); Feature releases (UI-PAD-04); Notices and incidents (UI-PAD-05); Platform audit (UI-PAD-06); Restores (UI-DGV-03); Isolation checks (UI-DGV-04) |
| Public site | Sign up (UI-TEN-07); Accept invitation (UI-ACC-06); Service status (UI-PAD-09) |
| Subscription | Usage and limits (UI-PLN-04); Plan (UI-SUB-01); Invoices (UI-SUB-02) |
| Security | Sessions (UI-ACC-01); Second factor (UI-ACC-02); Invitations (UI-ACC-03); Security rules (UI-ACC-04); Sign-in history (UI-ACC-05) |
| Help | Support access (UI-PAD-07); My tickets (UI-PAD-08) |
| Offline trading | Offline settings (UI-OFF-01); Terminals and sync (UI-OFF-02); Sync conflicts (UI-OFF-03) |
| Integrations | API keys (UI-DEV-01); Webhooks (UI-DEV-02) |

## Appendix F. Accounting Export and Control Accounts

Two separate books exist. Accounts 101 to 503 belong to each client's own sales and stock. Accounts starting with P belong to the platform operator's subscription income. They are never mixed in one export. Finance approves recognition timing and account codes.

**Proposed export accounts**

| Code | Account | Type | Normal balance | Group |
|---|---|---|---|---|
| 101 | Cash | Asset | DR | No |
| 102 | QR clearing | Asset | DR | No |
| 103 | Partner receivable | Asset | DR | No |
| 130 | Inventory | Asset | DR | No |
| 201 | Supplier payable | Liability | CR | No |
| 400 | Menu sales | Income | CR | No |
| 501 | Food and beverage cost | Expense | DR | No |
| 502 | Platform fee | Expense | DR | No |
| 503 | Waste | Expense | DR | No |
| P102 | Operator bank | Asset | DR | No |
| P110 | Subscription receivable | Asset | DR | No |
| P210 | Output tax payable | Liability | CR | No |
| P220 | Deferred subscription revenue | Liability | CR | No |
| P400 | Subscription revenue | Income | CR | No |

| Example | Transaction | Trigger and transaction boundary | Debit | Credit | Balanced | Notes |
|---|---|---|---|---|---|---|
| EX-01 | Coffee receipt | Client book: two accepted bags | 130 Inventory 24.00 | 201 Supplier payable 24.00 | Yes | 2000 g at USD 0.012 per gram. |
| EX-02 | Guest sale | Client book: A017 settled | 101 Cash 4.00; 102 QR clearing 6.00 | 400 Menu sales 10.00 | Yes | Zero-tax example after USD 1 promotion. |
| EX-03 | Coffee issue | Client book: preparation starts | 501 Food and beverage cost 0.54 | 130 Inventory 0.54 | Yes | Coffee portion of 45 g only. Other components post independently. |
| EX-04 | Refund | Client book: USD 4 cash refund confirmed | 400 Menu sales 4.00 | 101 Cash 4.00 | Yes | A prepared item retains its original usage. |
| EX-05 | Partner order | Client book: recognize sale and platform fee | 103 Partner receivable 17.00; 502 Platform fee 3.00 | 400 Menu sales 20.00 | Yes | Net receivable is USD 17. |
| EX-06 | Unissued stock loss | Client book: 10 g at USD 0.012 | 503 Waste 0.12 | 130 Inventory 0.12 | Yes | Separate count example after independent approval. |
| EX-07 | Growth renewal invoice | Operator book: invoice issued | P110 Subscription receivable 99.00 | P220 Deferred subscription revenue 90.00; P210 Output tax payable 9.00 | Yes | Five outlets, example tax 10%. |
| EX-08 | Subscription payment | Operator book: transfer confirmed | P102 Operator bank 99.00 | P110 Subscription receivable 99.00 | Yes | Settles EX-07. |
| EX-09 | Monthly recognition | Operator book: service month completed | P220 Deferred subscription revenue 90.00 | P400 Subscription revenue 90.00 | Yes | Releases the deferred amount of EX-07. |
| EX-10 | Annual Growth plan | Operator book: annual invoice issued | P110 Subscription receivable 660.00 | P220 Deferred subscription revenue 600.00; P210 Output tax payable 60.00 | Yes | USD 600 for 12 months, recognized at USD 50 per month. |
| EX-11 | Service credit | Operator book: credit note issued | P400 Subscription revenue 4.50; P210 Output tax payable 0.45 | P110 Subscription receivable 4.95 | Yes | 5% of USD 90.00 with example tax. |

Export each source event once per currency and retain its event ID on replay. Use a linked reversal to correct posted errors.

## Appendix G. Document Numbering Conventions

Use internal UUIDs, a guest-friendly pickup reference unique within the outlet trading day, and a separate receipt series. Example PP01-RCP-2026-000017 identifies a receipt. A017 identifies a pickup. A station slip adds destination and send revision. An amended slip carries the original reference and a visible change marker. Do not reuse an issued receipt number after void or refund.

Numbers are unique within one company, so two companies may both have PP01-RCP-2026-000017. Platform documents have their own series, unique across the platform.

| Document | Pattern | Example |
|---|---|---|
| Platform invoice | INV-YYYY-NNNNNN | INV-2027-000042 |
| Platform credit note | CRN-YYYY-NNNNNN | CRN-2027-000003 |
| Support ticket | TCK-YYYY-NNNNN | TCK-2027-00031 |
| Offline receipt | Outlet-terminal-OF-number | PP01-T1-OF-001001 |

The wireframes and rules shorten offline receipts to their number, for example 1001. The acceptability of a separate offline series needs confirmation by the tax adviser.

## Appendix H. Business Document Status Transitions

Allowed transitions for every document table. Any other transition returns 409 INVALID_STATE. The `status` CHECK constraint of each table lists exactly these states.

| Document table | Module | Allowed transitions |
|---|---|---|
| table_sessions | M04 Tables and guest service | open → settled → closed; open → merged |
| orders | M05 Order entry and fulfillment | open → submitted → fulfilled → closed; open → cancelled; submitted → cancelled |
| tickets | M06 Kitchen and barista display | queued → acknowledged → preparing → ready → handed_over; queued → cancelled |
| checks | M07 Checks, splitting and receipts | open → partially_paid → settled; open → settled; open → split → closed |
| tenders | M08 Payments and refunds | pending → verified → applied; pending → failed; pending → uncertain; uncertain → verified |
| refunds | M08 Payments and refunds | requested → approved → submitted → confirmed; submitted → uncertain; uncertain → confirmed |
| prep_batches | M09 Recipes and batch preparation | draft → posted → reversed |
| purchase_orders | M11 Purchasing and branch transfers | draft → submitted → approved → received → closed |
| goods_receipts | M11 Purchasing and branch transfers | draft → posted → reversed |
| transfers | M11 Purchasing and branch transfers | draft → dispatched → received; dispatched → disputed; disputed → received |
| counts | M12 Waste and stock counts | planned → frozen → counted → reviewed → closed |
| adjustments | M12 Waste and stock counts | requested → approved → posted |
| dispatches | M14 Pickup and delivery | ready → dispatched → delivered |
| shifts | M15 Shift close and accounting | open → counted → closed |
| imports | M16 Reporting and audit | staged → validated → committed; staged → rejected |
| signup_requests | M17 Tenant onboarding and lifecycle | submitted → email_confirmed → approved → provisioned; email_confirmed → rejected; submitted → expired |
| provisioning_runs | M17 Tenant onboarding and lifecycle | queued → running → completed; running → failed → running |
| subscriptions | M19 Subscriptions and billing | trialing → active; trialing → expired; expired → active; active → past_due → active; past_due → cancelled; active → cancelling → cancelled; cancelling → active |
| platform_invoices | M19 Subscriptions and billing | draft → issued → partially_paid → paid; issued → paid; issued → overdue → paid; partially_paid → overdue; draft → voided; issued → voided (no payment) |
| platform_payments | M19 Subscriptions and billing | pending → confirmed; pending → rejected; pending → review → confirmed; review → rejected |
| credit_notes | M19 Subscriptions and billing | draft → approved → issued |
| support_grants | M21 Platform administration and support | requested → approved → active → ended; requested → rejected; requested/approved/active → expired; active → revoked |
| support_tickets | M21 Platform administration and support | open → in_progress → waiting_client → in_progress → resolved → closed; resolved → in_progress |
| incidents | M21 Platform administration and support | investigating → identified → monitoring → resolved; investigating → resolved |
| offline_batches | M22 Offline continuity | received → validating → applied; validating → partially_applied → applied; validating → rejected |
| sync_conflicts | M22 Offline continuity | open → in_review → resolved; in_review → escalated → resolved |
| data_exports | M23 Tenant data governance | requested → approved → building → ready → expired; building → failed → building |
| erasure_requests | M23 Tenant data governance | requested → approved → scheduled → executed; requested → rejected; scheduled → cancelled |
| restore_requests | M23 Tenant data governance | requested → approved → restoring → verified → released; restoring → failed |

[[FIG:order_state|Orders lifecycle]]
[[FIG:ticket_state|Tickets lifecycle]]
[[FIG:check_state|Checks lifecycle]]
[[FIG:st_tenant|Tenant lifecycle]]
[[FIG:st_inv|Platform invoice lifecycle]]
[[FIG:st_grant|Support access lifecycle]]
## Appendix I. Sample Business Data and Transaction Scenarios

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

## Appendix J. Environment Variable and Configuration Specifications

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

## Appendix K. Business Document Templates

The guest receipt includes outlet, business date, unique reference, item and size, priced options, discounts, service charge, tax, currency, tender and change. Kitchen slips show destination, order, table or pickup, timestamp, edited quantities, options, preparation instructions and revision. Use a conspicuous change or cancellation label for amendments. A public pickup notice uses only the pickup code and counter. Closing sheets identify opening cash, paid-in and paid-out amounts, refunds, drops, expected and counted sums, variance and reviewer.

**Platform invoice.** Operator name and tax details, client billing name and tax number, invoice number, issue and due date, period, plan, quantity, lines, tax rate and amount, total in USD, reference KHR amount with rate, payment instructions and status.

**Overdue notice.** Company, invoice, amount, days overdue, next step with date, what still works, and how to pay or contact billing.

**Offline receipt.** Normal receipt content plus the offline number and the words "Issued offline" in English and Khmer.

**Erasure certificate.** Company code, request, execution time, table names with row counts, backup expiry date and approvers. It contains no personal data.

## Appendix L. Data Migration and Reconciliation Plan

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

## Appendix M. Outstanding Stakeholder Decisions and Assumptions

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

## Appendix N. Requirements Coverage Summary and Quality Control Report

### N.1 Coverage Summary (actual counts generated from the registry)

| Item | Count |
|---|---|
| Modules | 24 |
| Functional requirements (total) | 205 |
| — Mandatory | 199 |
| — Optional | 6 |
| Business rules | 68 |
| Non-functional requirements | 64 |
| Security requirements | 45 |
| Localization requirements | 8 |
| Database tables | 111 |
| Database columns (table-specific) | 624 |
| API resources | 114 |
| API endpoints | 634 |
| Permission codes | 354 |
| Roles | 17 |
| UI screens | 111 |
| Wireframes | 21 |
| Business workflows | 25 |
| Reports | 28 |
| Acceptance criteria (FR + NFR + SEC) | 314 |
| Given-When-Then test scenarios | 133 |
| Acceptance test cases (AT, one per FR) | 205 |
| Journal examples (all balanced) | 11 |
| Integration requirements | 15 |
| Diagrams (rendered) | 69 |
| Mandatory FRs with explicit GWT scenarios | 123 |
| Mandatory FRs without a UI screen (backend-only) | 0 |

### N.2 Internal Consistency Checks

The checks below were executed automatically by the document generator before export. "FAIL" items, if any, are listed with detail and are tracked in Appendix M.

| Check | Result | Detail |
|---|---|---|
| Line parent defined | Pass |  |
| All foreign keys reference defined tables | Pass |  |
| No FLOAT/DOUBLE/REAL types in data dictionary | Pass |  |
| Monetary columns use exact NUMERIC types | Pass |  |
| Every document table has defined status transitions (Appendix H) | Pass |  |
| State diagram order_state uses only statuses defined for orders | Pass |  |
| State diagram ticket_state uses only statuses defined for tickets | Pass |  |
| State diagram check_state uses only statuses defined for checks | Pass |  |
| State diagram st_tenant uses only statuses defined for tenants | Pass |  |
| State diagram st_inv uses only statuses defined for platform_invoices | Pass |  |
| State diagram st_grant uses only statuses defined for support_grants | Pass |  |
| Resource table exists (114 items) | Pass |  |
| Every API permission code is granted to at least one role in the matrix | Pass |  |
| Business rule IDs unique | Pass | 68 rules |
| All API references in FRs resolve to defined endpoints | Pass | [] |
| All table references in FRs exist in the data dictionary | Pass | [] |
| All business-rule references in FRs exist | Pass | [] |
| FR IDs unique and sequential | Pass |  |
| All mandatory FRs use "The system shall" | Pass |  |
| All 24 modules have functional requirements | Pass |  |
| Every UI screen maps to at least one backend endpoint | Pass |  |
| All test-scenario traces resolve to endpoints or business rules | Pass | [] |
| Workflow WF-01 API references resolve | Pass |  |
| Workflow WF-01 traces to at least one FR | Pass |  |
| Workflow WF-02 API references resolve | Pass |  |
| Workflow WF-02 traces to at least one FR | Pass |  |
| Workflow WF-03 API references resolve | Pass |  |
| Workflow WF-03 traces to at least one FR | Pass |  |
| Workflow WF-04 API references resolve | Pass |  |
| Workflow WF-04 traces to at least one FR | Pass |  |
| Workflow WF-05 API references resolve | Pass |  |
| Workflow WF-05 traces to at least one FR | Pass |  |
| Workflow WF-06 API references resolve | Pass |  |
| Workflow WF-06 traces to at least one FR | Pass |  |
| Workflow WF-07 API references resolve | Pass |  |
| Workflow WF-07 traces to at least one FR | Pass |  |
| Workflow WF-08 API references resolve | Pass |  |
| Workflow WF-08 traces to at least one FR | Pass |  |
| Workflow WF-09 API references resolve | Pass |  |
| Workflow WF-09 traces to at least one FR | Pass |  |
| Workflow WF-10 API references resolve | Pass |  |
| Workflow WF-10 traces to at least one FR | Pass |  |
| Workflow WF-11 API references resolve | Pass |  |
| Workflow WF-11 traces to at least one FR | Pass |  |
| Workflow WF-12 API references resolve | Pass |  |
| Workflow WF-12 traces to at least one FR | Pass |  |
| Workflow WF-13 API references resolve | Pass |  |
| Workflow WF-13 traces to at least one FR | Pass |  |
| Workflow WF-14 API references resolve | Pass |  |
| Workflow WF-14 traces to at least one FR | Pass |  |
| Workflow WF-15 API references resolve | Pass |  |
| Workflow WF-15 traces to at least one FR | Pass |  |
| Workflow WF-16 API references resolve | Pass |  |
| Workflow WF-16 traces to at least one FR | Pass |  |
| Workflow WF-17 API references resolve | Pass |  |
| Workflow WF-17 traces to at least one FR | Pass |  |
| Workflow WF-18 API references resolve | Pass |  |
| Workflow WF-18 traces to at least one FR | Pass |  |
| Workflow WF-19 API references resolve | Pass |  |
| Workflow WF-19 traces to at least one FR | Pass |  |
| Workflow WF-20 API references resolve | Pass |  |
| Workflow WF-20 traces to at least one FR | Pass |  |
| Workflow WF-21 API references resolve | Pass |  |
| Workflow WF-21 traces to at least one FR | Pass |  |
| Workflow WF-22 API references resolve | Pass |  |
| Workflow WF-22 traces to at least one FR | Pass |  |
| Workflow WF-23 API references resolve | Pass |  |
| Workflow WF-23 traces to at least one FR | Pass |  |
| Workflow WF-24 API references resolve | Pass |  |
| Workflow WF-24 traces to at least one FR | Pass |  |
| Workflow WF-25 API references resolve | Pass |  |
| Workflow WF-25 traces to at least one FR | Pass |  |
| All journal examples are balanced (Σ debit = Σ credit) | Pass | 11 examples checked |
| Every table appears in at least one module ERD | Pass |  |
| All ERD entities are defined tables | Pass |  |
| Every table appears exactly once in Section 10.2 | Pass |  |
| All report source tables are defined | Pass | [] |
| Every mandatory FR has an acceptance criterion | Pass |  |
| Every mandatory FR has an acceptance test case (AT) in the RTM | Pass | 199 AT cases |
| Every business rule is referenced by at least one FR or test | Pass |  |
| Every FR ID referenced in the document exists | Pass |  |
| Every API ID referenced in the document exists | Pass |  |
| Every business rule ID referenced in the document exists | Pass |  |
| Every UI screen ID referenced exists | Pass |  |
| Every test scenario ID referenced exists | Pass |  |
| Declared coverage counts equal registry counts | Pass | FR 205, BR 68, tables 111, endpoints 634, screens 111, workflows 25, reports 28, TS 133 |

### N.3 Backend-Only Requirements

These mandatory requirements have no dedicated screen because they are enforced in the backend or by infrastructure; they are verified through API and integration tests: none, every mandatory requirement maps to at least one screen.

## Appendix O. Mermaid Diagram Source

The rendered figures in this document were produced from the Mermaid definitions below. Keep them under version control with the requirement registry and re-render when the specification changes. Wireframes are produced from HTML mock-ups and are not Mermaid diagrams.

### O.context — System context of the Café and Food & Beverage POS, SaaS Edition

```mermaid
flowchart TB
  subgraph CL["Client companies (each fully separate)"]
    A["Cashier, server, kitchen and bar"]
    O["Tenant owner and managers"]
  end
  subgraph OP["Platform operator team"]
    P["Administrator, support, billing, operations"]
  end
  S["FBPOS SaaS platform"]
  A --> S
  O --> S
  P --> S
  S --> G["Payment and KHQR providers"]
  S --> D["Delivery partners"]
  S --> M["E-mail and messaging"]
  S --> F["Client accounting export"]
  S --> H["Printers, drawers and displays"]
```

### O.modules — Module dependency map

```mermaid
flowchart TB
  subgraph CP["Control plane"]
    TEN["M17 Tenants"] --> PLN["M18 Plans"]
    PLN --> SUB["M19 Billing"]
    PAD["M21 Platform administration"]
    DGV["M23 Data governance"]
  end
  subgraph SH["Shared foundation"]
    AUT["M20 Workspace sign-in"] --> IAM["M01 Outlets, users, grants"]
  end
  subgraph TP["POS modules in each workspace"]
    MNU["M02–M03 Menu and prices"] --> ORD["M04–M06 Service and kitchen"]
    ORD --> BIL["M07–M08 Checks and payments"]
    ORD --> INV["M09–M12 Recipes and stock"]
    BIL --> FIN["M13–M16 Loyalty, delivery, close, reports"]
  end
  TEN --> AUT
  PLN --> IAM
  IAM --> MNU
  OFF["M22 Offline continuity"] --> ORD
  DEV["M24 Public API"] --> ORD
```

### O.erd_core — Conceptual ERD of core entities

```mermaid
erDiagram
    outlets ||--o{ terminals : ""
    terminals ||--o{ orders : ""
    orders ||--o{ order_lines : ""
    orders ||--o{ tickets : ""
    orders ||--o{ checks : ""
    checks ||--o{ receipts : ""
    checks ||--o{ tenders : ""
    lots ||--o{ movements : ""
    tenants ||--o{ tenant_domains : ""
    tenants ||--o{ subscriptions : ""
    plans ||--o{ subscriptions : ""
    plans |o--o{ subscriptions : ""
    tenants ||--o{ platform_invoices : ""
    subscriptions ||--o{ platform_invoices : ""
    tenants ||--o{ support_grants : ""
    users |o--o{ support_grants : ""
    terminals ||--o{ offline_leases : ""
    offline_leases ||--o{ offline_batches : ""
    terminals ||--o{ offline_batches : ""
```

### O.erd_02 — ERD — Outlet administration

```mermaid
erDiagram
    outlets ||--o{ terminals : ""
    users ||--o{ grants : ""
    outlets ||--o{ grants : ""
```

### O.erd_03 — ERD — Menu and modifiers

```mermaid
erDiagram
    stations ||--o{ menu_items : ""
    menu_items ||--o{ variants : ""
    menu_items ||--o{ modifier_groups : ""
    modifier_groups ||--o{ options : ""
```

### O.erd_04 — ERD — Prices, deals and charges

```mermaid
erDiagram
    outlets ||--o{ price_books : ""
    outlets ||--o{ charges : ""
    order_lines ||--o{ overrides : ""
    users ||--o{ overrides : ""
    users |o--o{ overrides : ""
```

### O.erd_05 — ERD — Tables and guest service

```mermaid
erDiagram
    outlets ||--o{ areas : ""
    areas ||--o{ dining_tables : ""
    dining_tables ||--o{ table_sessions : ""
    users ||--o{ table_sessions : ""
    table_sessions ||--o{ seat_allocations : ""
    order_lines ||--o{ seat_allocations : ""
```

### O.erd_06 — ERD — Order entry and fulfillment

```mermaid
erDiagram
    terminals ||--o{ orders : ""
    table_sessions |o--o{ orders : ""
    customers |o--o{ orders : ""
    orders ||--o{ order_lines : ""
    variants ||--o{ order_lines : ""
    recipes |o--o{ order_lines : ""
    order_lines ||--o{ line_options : ""
    orders ||--o{ handoffs : ""
    variants ||--o{ recipes : ""
```

### O.erd_07 — ERD — Kitchen and barista display

```mermaid
erDiagram
    orders ||--o{ order_lines : ""
    outlets ||--o{ stations : ""
    stations ||--o{ tickets : ""
    orders ||--o{ tickets : ""
    tickets ||--o{ ticket_items : ""
    order_lines ||--o{ ticket_items : ""
    ticket_items ||--o{ remakes : ""
    users ||--o{ remakes : ""
    ticket_items |o--o{ remakes : ""
    users ||--o{ remakes : ""
```

### O.erd_08 — ERD — Checks, splitting and receipts

```mermaid
erDiagram
    orders ||--o{ order_lines : ""
    orders ||--o{ checks : ""
    checks ||--o{ check_lines : ""
    order_lines ||--o{ check_lines : ""
    checks ||--o{ splits : ""
    checks ||--o{ splits : ""
    checks ||--o{ receipts : ""
```

### O.erd_09 — ERD — Payments and refunds

```mermaid
erDiagram
    checks ||--o{ tenders : ""
    shifts ||--o{ tenders : ""
    fx_rates |o--o{ tenders : ""
    tenders |o--o{ payment_events : ""
    tenders ||--o{ refunds : ""
    users ||--o{ refunds : ""
    users |o--o{ refunds : ""
    checks ||--o{ refunds : ""
    users ||--o{ shifts : ""
```

### O.erd_10 — ERD — Recipes and batch preparation

```mermaid
erDiagram
    variants ||--o{ recipes : ""
    recipes ||--o{ components : ""
    ingredients ||--o{ components : ""
    recipes ||--o{ prep_batches : ""
    lots |o--o{ prep_batches : ""
    ticket_items |o--o{ usage_events : ""
    prep_batches |o--o{ usage_events : ""
    ingredients ||--o{ usage_events : ""
    lots ||--o{ usage_events : ""
    components |o--o{ usage_events : ""
    ingredients ||--o{ lots : ""
```

### O.erd_11 — ERD — Ingredients and outlet stock

```mermaid
erDiagram
    ingredients ||--o{ lots : ""
    locations ||--o{ lots : ""
    lots ||--o{ movements : ""
    outlets ||--o{ locations : ""
```

### O.erd_12 — ERD — Purchasing and branch transfers

```mermaid
erDiagram
    outlets ||--o{ locations : ""
    suppliers ||--o{ purchase_orders : ""
    outlets ||--o{ purchase_orders : ""
    purchase_orders ||--o{ goods_receipts : ""
    locations ||--o{ transfers : ""
    locations ||--o{ transfers : ""
```

### O.erd_13 — ERD — Waste and stock counts

```mermaid
erDiagram
    ingredients ||--o{ lots : ""
    locations ||--o{ lots : ""
    lots ||--o{ waste : ""
    locations ||--o{ counts : ""
    counts ||--o{ count_lines : ""
    ingredients ||--o{ count_lines : ""
    count_lines ||--o{ adjustments : ""
```

### O.erd_14 — ERD — Customers and loyalty

```mermaid
erDiagram
    customers |o--o{ orders : ""
    customers ||--o{ point_events : ""
    loyalty_rules ||--o{ point_events : ""
    customers ||--o{ consents : ""
```

### O.erd_15 — ERD — Pickup and delivery

```mermaid
erDiagram
    orders ||--o{ channel_orders : ""
    orders ||--o{ pickup_queue : ""
    orders ||--o{ dispatches : ""
    channel_orders ||--o{ partner_settlements : ""
```

### O.erd_16 — ERD — Shift close and accounting

```mermaid
erDiagram
    outlets ||--o{ terminals : ""
    terminals ||--o{ shifts : ""
    users ||--o{ shifts : ""
    shifts ||--o{ cash_entries : ""
    shifts ||--o{ closings : ""
    users |o--o{ closings : ""
```

### O.erd_17 — ERD — Reporting and audit

```mermaid
erDiagram
    users ||--o{ report_runs : ""
    terminals |o--o{ device_jobs : ""
    stations |o--o{ device_jobs : ""
```

### O.erd_18 — ERD — Tenant onboarding and lifecycle

```mermaid
erDiagram
    currencies ||--o{ tenants : ""
    tenants ||--o{ tenant_domains : ""
    tenants |o--o{ signup_requests : ""
    plans ||--o{ signup_requests : ""
    tenants ||--o{ provisioning_runs : ""
    tenants ||--o{ onboarding_tasks : ""
    users |o--o{ onboarding_tasks : ""
    tenants ||--o{ lifecycle_events : ""
    platform_users |o--o{ lifecycle_events : ""
    currencies ||--o{ plans : ""
```

### O.erd_19 — ERD — Plans and entitlements

```mermaid
erDiagram
    currencies ||--o{ tenants : ""
    currencies ||--o{ plans : ""
    plans ||--o{ plan_features : ""
    currencies ||--o{ addons : ""
    tenants ||--o{ entitlement_overrides : ""
    platform_users |o--o{ entitlement_overrides : ""
    tenants ||--o{ usage_counters : ""
    tenants ||--o{ subscriptions : ""
    plans ||--o{ subscriptions : ""
    plans |o--o{ subscriptions : ""
```

### O.erd_20 — ERD — Subscriptions and billing

```mermaid
erDiagram
    tenants ||--o{ subscriptions : ""
    plans ||--o{ subscriptions : ""
    plans |o--o{ subscriptions : ""
    subscriptions ||--o{ subscription_addons : ""
    addons ||--o{ subscription_addons : ""
    tenants ||--o{ billing_profiles : ""
    tenants ||--o{ platform_invoices : ""
    subscriptions ||--o{ platform_invoices : ""
    platform_invoices ||--|{ platform_invoice_lines : "has lines"
    tenants ||--o{ platform_payments : ""
    platform_invoices ||--o{ platform_payments : ""
    platform_users |o--o{ platform_payments : ""
    tenants ||--o{ credit_notes : ""
    platform_invoices ||--o{ credit_notes : ""
    platform_users |o--o{ credit_notes : ""
    tenants ||--o{ dunning_events : ""
    platform_invoices ||--o{ dunning_events : ""
```

### O.erd_21 — ERD — Workspace sign-in and security

```mermaid
erDiagram
    outlets ||--o{ terminals : ""
    users ||--o{ auth_sessions : ""
    terminals |o--o{ auth_sessions : ""
    users ||--o{ mfa_factors : ""
    users ||--o{ password_resets : ""
    outlets |o--o{ staff_invitations : ""
    users |o--o{ staff_invitations : ""
    users |o--o{ sign_in_events : ""
```

### O.erd_22 — ERD — Platform administration and support

```mermaid
erDiagram
    tenants ||--o{ support_grants : ""
    support_tickets ||--o{ support_grants : ""
    platform_users ||--o{ support_grants : ""
    users |o--o{ support_grants : ""
    tenants ||--o{ support_tickets : ""
    users ||--o{ support_tickets : ""
    platform_users |o--o{ support_tickets : ""
    tenants ||--o{ tenant_health : ""
    platform_users |o--o{ platform_audit_events : ""
    tenants |o--o{ platform_audit_events : ""
```

### O.erd_23 — ERD — Offline continuity

```mermaid
erDiagram
    outlets ||--o{ terminals : ""
    terminals ||--o{ shifts : ""
    users ||--o{ shifts : ""
    outlets ||--o{ offline_policies : ""
    terminals ||--o{ offline_leases : ""
    shifts ||--o{ offline_leases : ""
    offline_leases ||--o{ offline_batches : ""
    terminals ||--o{ offline_batches : ""
    offline_batches ||--o{ offline_events : ""
    terminals ||--o{ offline_events : ""
    receipts |o--o{ offline_events : ""
    offline_batches ||--o{ sync_conflicts : ""
    offline_events ||--o{ sync_conflicts : ""
    users |o--o{ sync_conflicts : ""
```

### O.erd_24 — ERD — Tenant data governance

```mermaid
erDiagram
    tenants ||--o{ data_exports : ""
    users ||--o{ data_exports : ""
    tenants ||--o{ erasure_requests : ""
    customers |o--o{ erasure_requests : ""
    tenants ||--o{ restore_requests : ""
    platform_users ||--o{ restore_requests : ""
    platform_users |o--o{ restore_requests : ""
```

### O.erd_25 — ERD — Public API and webhooks

```mermaid
erDiagram
    api_keys |o--o{ webhook_endpoints : ""
    webhook_endpoints ||--o{ webhook_deliveries : ""
```

### O.three_tier — Three-tier architecture with modular monolith backend

```mermaid
flowchart TB
  B["Tenant web app and registers<br/>client.pos.example"] --> GW["Gateway: TLS, workspace lookup, rate limits"]
  K["Platform console<br/>separate address"] --> GW
  GW --> API["FastAPI modular monolith<br/>tenant plane and control plane"]
  API --> CTX["Transaction with tenant context"]
  CTX --> DB[("PostgreSQL with forced row security")]
  API --> R[("Redis, keys by tenant")]
  API --> ST[("Private files, paths by tenant")]
  DB --> W["Workers: outbox, billing, sync, exports"]
  W --> EX["Payment, message and webhook adapters"]
```

### O.deploy — Docker deployment architecture

```mermaid
flowchart TB
  N["Internet"] --> LB["Load balancer and firewall"]
  LB --> W1["Web × 2"]
  LB --> A1["API × 2 or more"]
  A1 --> PB["PgBouncer transaction pool"]
  PB --> P1[("PostgreSQL primary")]
  P1 --> P2[("Standby in another zone")]
  A1 --> RD[("Redis")]
  A1 --> OS[("Object storage")]
  WK["Workers × 2"] --> PB
  P1 --> BK[("Encrypted backups, separate account")]
  SP["Status page on separate hosting"]
  OUT["Outlet: registers, printers, local bridge"] --> LB
```

### O.auth — Authentication and token sequence

```mermaid
sequenceDiagram
  participant U as Staff user
  participant W as Workspace address
  participant A as API
  participant D as PostgreSQL
  U->>W: Open client.pos.example
  W->>A: Look up workspace
  A-->>U: Company name and sign-in methods
  U->>A: Login name and password
  A->>D: Set tenant context, find user in this tenant only
  D-->>A: User and grants
  A-->>U: Second factor request
  U->>A: Code
  A-->>U: Token with tenant and realm
  U->>A: Business request with token
  A->>A: Token tenant equals address tenant
  A->>D: Set tenant context and run query
  D-->>A: Rows of this tenant only
```

### O.posting — From order to receipt

```mermaid
flowchart TB
  N0["Order revision"]
  N1["Verify tenders"]
  N2["Settle check"]
  N3["Send tickets"]
  N4["Start item"]
  N5["Post ingredient issues"]
  N6["Receipt job"]
  N0 --> N1
  N1 --> N2
  N2 --> N3
  N3 --> N4
  N4 --> N5
  N2 --> N6
```

### O.wf_tenant_life — Client company lifecycle

```mermaid
flowchart TB
  A["Request or order form"] --> B["Provisioning"]
  B --> C["Trial, 14 days"]
  C --> D["Active"]
  D --> E{"Invoice paid?"}
  E -->|"Yes"| D
  E -->|"No"| F["Past due, restricted, suspended"]
  F -->|"Paid"| D
  F -->|"90 days overdue"| G["Closed"]
  D -->|"Client cancels"| G
  G --> H["Export available for 90 days"]
  H --> I["Erased with certificate"]
```

### O.wf_provision — Workspace provisioning

```mermaid
flowchart TB
  S["Start with operation key"] --> A["1 Tenant and address"]
  A --> B["2 Roles"]
  B --> C["3 Outlet"]
  C --> D["4 Terminal"]
  D --> E["5 Owner invitation"]
  E --> F["6 Trial subscription"]
  F --> G["7 Finish and open"]
  C -.->|"Failure: keep completed steps"| R["Retry from failed step"]
  R -.-> C
```

### O.wf_overdue — Overdue schedule for a due date of 8 March 2027

```mermaid
flowchart TB
  A["8 March: due"] --> B["9, 11 and 15 March: reminders"]
  B --> C["23 March: restricted<br/>selling continues"]
  C --> D["7 April: suspended<br/>from trading cutoff"]
  D --> E["6 June: closed"]
  E --> F["4 September: may be erased"]
  B --> P["Payment confirmed: active within 5 minutes"]
  C --> P
  D --> P
```

### O.wf_support — Client-approved support access

```mermaid
sequenceDiagram
  participant S as Support agent
  participant P as Platform
  participant O as Tenant owner
  S->>P: Request access with ticket and reason
  P->>O: Show agent, reason and end time
  O->>P: Approve
  P-->>S: Read-only access, at most 4 hours
  S->>P: Open pages, contact details masked
  P->>P: Record each page
  P-->>O: Access history
  Note over S,P: Access ends by agent, client or time limit
```

### O.wf_offline — Offline sale and synchronization

```mermaid
sequenceDiagram
  participant T as Terminal T1
  participant K as Local printer
  participant S as Platform
  participant V as Supervisor
  S-->>T: Lease, price snapshot, receipts 1001 to 1200
  Note over T,S: Internet connection lost
  T->>T: Sell for cash, store encrypted event
  T->>K: Receipt and station slip
  Note over T,S: Connection returns
  T->>S: Upload events in device order
  S->>S: Post each event once at snapshot price
  S-->>T: Confirm last sequence
  S->>V: Conflict, shortage 15 g
  V->>S: Resolve
  T->>S: Close shift
```

### O.wf_signin — Workspace sign-in decision

```mermaid
flowchart TB
  A["Open workspace address"] --> B{"Address known and verified?"}
  B -->|"No"| X["Neutral message"]
  B -->|"Yes"| C["Search user in this company only"]
  C --> D{"Password correct?"}
  D -->|"No"| X
  D -->|"Yes"| E{"Privileged role?"}
  E -->|"Yes"| F["Second factor"]
  E -->|"No"| G["Token for this company"]
  F --> G
```

### O.nav — Application navigation map (top-level sidebar groups)

```mermaid
flowchart LR
  APP["FBPOS-SaaS"]
  APP --> N0["Outlet administration"]
  APP --> N1["Menu and modifiers"]
  APP --> N2["Prices, deals and charges"]
  APP --> N3["Tables and guest service"]
  APP --> N4["Order entry and fulfillment"]
  APP --> N5["Kitchen and barista display"]
  APP --> N6["Checks, splitting and receipts"]
  APP --> N7["Payments and refunds"]
  APP --> N8["Recipes and batch preparation"]
  APP --> N9["Ingredients and outlet stock"]
  APP --> N10["Purchasing and branch transfers"]
  APP --> N11["Waste and stock counts"]
  APP --> N12["Customers and loyalty"]
  APP --> N13["Pickup and delivery"]
  APP --> N14["Shift close and accounting"]
  APP --> N15["Reporting and audit"]
  APP --> N18["Company"]
  APP --> N19["Platform console"]
  APP --> N20["Public site"]
  APP --> N21["Subscription"]
  APP --> N22["Security"]
  APP --> N23["Help"]
  APP --> N24["Offline trading"]
  APP --> N25["Integrations"]
```

### O.order_state — Orders lifecycle

```mermaid
stateDiagram-v2
  open --> submitted
  submitted --> fulfilled
  fulfilled --> closed
  open --> cancelled
  submitted --> cancelled
```

### O.ticket_state — Tickets lifecycle

```mermaid
stateDiagram-v2
  queued --> acknowledged
  acknowledged --> preparing
  preparing --> ready
  ready --> handed_over
  queued --> cancelled
```

### O.check_state — Checks lifecycle

```mermaid
stateDiagram-v2
  open --> partially_paid
  partially_paid --> settled
  open --> settled
  open --> split
  split --> closed
```

### O.st_tenant — Tenant lifecycle

```mermaid
stateDiagram-v2
  provisioning --> trial
  provisioning --> active
  trial --> active
  trial --> suspended
  active --> past_due
  past_due --> active
  past_due --> restricted
  restricted --> active
  restricted --> suspended
  suspended --> active
  suspended --> closed
  active --> closing
  closing --> active
  closing --> closed
  closed --> erased
```

### O.st_inv — Platform invoice lifecycle

```mermaid
stateDiagram-v2
  draft --> issued
  draft --> voided
  issued --> partially_paid
  issued --> paid
  issued --> overdue
  partially_paid --> paid
  partially_paid --> overdue
  overdue --> paid
  issued --> voided
```

### O.st_grant — Support access lifecycle

```mermaid
stateDiagram-v2
  requested --> approved
  requested --> rejected
  requested --> expired
  approved --> active
  approved --> expired
  active --> ended
  active --> revoked
  active --> expired
```
