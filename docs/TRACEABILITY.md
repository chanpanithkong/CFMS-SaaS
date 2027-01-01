# Traceability: SaaS SRS v1.0

Scope so far: **phase 1, SaaS foundation; phase 2, selling and operator tools; phase 3, subscription billing; from phase 4, offline trading (M22)** (section 24). `done` = works and has a test. `partial` = the note says what is missing. `open` = not built.
FR-001 to FR-136 come from the single-company product. Their acceptance tests (`test_ac_*.py`) run inside a company.

## Phase 1 exit gate

| Gate | Evidence |
|---|---|
| Two companies pass all isolation tests | `test_companies.py`, `test_isolation_sweep.py` (every endpoint except sign-in and the customer screen, which have their own tests), `test_postgres_isolation.py` |
| No vendor data in a new workspace | `test_new_workspace_is_complete_and_empty`; create forms show examples as hints and are no longer pre-filled |

## Phase 2 exit gate

| Gate | Evidence |
|---|---|
| One test company completes a trading day | `test_trading_day.py`: new company, checklist, two registers, table, order, kitchen, payment, stock, shift close, report |
| Support works only with approval | `test_support.py`, also seen in the browser: request, approval by the owner, view-only visit with hidden contact details, end, list of opened pages |

## Phase 3 exit gate

| Gate | Evidence |
|---|---|
| Two or three real cafés trade for one full month and pay one invoice | **Open.** Only real clients can show it. `test_billing.py` plays the calendar for AC-154 to AC-167 (TS-107 to TS-117): trial, order, renewal, change of plan, payment, overdue schedule, credit note |

## Requirements

| ID | Requirement | State | Where, and what is missing |
|---|---|---|---|
| FR-137 | Provision a workspace from one command | done | `services/provisioning.py`, `/platform/new` |
| FR-138 | Resume a failed run | done | `test_failed_run_goes_on_where_it_stopped` |
| FR-139 | Empty company profile, required before the first receipt | done | `PROFILE_INCOMPLETE`, `/settings` |
| FR-140 | Workspace from its address | done | `core/tenancy.py` |
| FR-141 | Own address of a client | open | Only `<workspace>.BASE_DOMAIN` |
| FR-142 | Status changes along allowed ways | done | `services/company.py` |
| FR-143 | Restriction and suspension wait for the trading cutoff | done | `test_suspension_waits_for_the_end_of_the_day` |
| FR-144 | Go-live checklist | done | `/company/onboarding` |
| FR-145 | Platform staff search tenants | done | Name, code, address, status and plan; usage on the page of the company. AC-145: `test_company_search.py`, 1,000 companies on PostgreSQL, median 74 ms, 95th percentile 188 ms, limit 1 second |
| FR-146 | Self sign-up (optional) | open | Phase 5 |
| FR-147 | Versioned plans | done | `/platform/plans`, `test_new_price_is_a_new_version` |
| FR-148 | Limits and modules of a plan | done | `test_starter_has_the_limits_of_the_srs` |
| FR-149 | Limits enforced on the server | done | Counter row locked in the same transaction; two requests for the last register on PostgreSQL give exactly one |
| FR-150 | Modules outside the plan | done | `FEATURE_NOT_IN_PLAN`, hidden in the menu |
| FR-151 | A sale is never blocked | done | `test_order_volume_is_only_advice` |
| FR-152 | Usage against limits | done | `/subscription/usage`. No notice for a limit of one that is used once: a single outlet is "full" from the first day |
| FR-153 | Exception until a date | done | Two people, `test_exception_needs_two_people_and_an_end` |
| FR-154 | Extras | done | Bought and removed by the owner, count at once, one line on the next invoice. The days before that invoice are not billed |
| FR-155 | Trial | done | Notices 7, 3 and 1 day before the end; then no new sales from the next cutoff, data kept 30 days. A second trial only by a billing officer with a reason |
| FR-156 | Convert a trial | done | `/subscription`. The plan starts when the first invoice is paid; the trial days are not lost |
| FR-157, FR-158 | Renewal invoice, one for each period | done | Draft 7 days before, issued on the first day. A unique index and a lock on the subscription; five runs at once on PostgreSQL give one invoice |
| FR-159 | Upgrade at once with a share of the price | done | Preview and invoice come from the same function; the server refuses another total (`PRICE_CHANGED`) |
| FR-160 | Downgrade at the end of the period | done | Refused while more is in use than the smaller plan allows |
| FR-161 | Payment with evidence, confirmed by a billing officer | done | `/subscription/invoices`, `/platform/billing`. Part payments |
| FR-162 | Signed confirmation of a provider | done | `POST /billing/payments/ingest`, tested with signed test events. **No real provider is connected** |
| FR-163 | Reminders, restriction, suspension, closing | partial | All steps once on their day, pause by a billing officer. Reminders appear in the application; **e-mail to the owner (INT-10) does not exist yet** |
| FR-164 | Works again after the payment | done | In the same transaction as the confirmation |
| FR-165 | Credit note | done | Two billing officers. What is left lowers the next invoice |
| FR-166 | Cancel and resume online | done | Full service until the end of the paid period |
| FR-167 | Plan, invoices and PDF for the owner | done | Another company gets 404 |
| FR-168, FR-169 | Sign-in and session of one workspace | done | `test_token_of_one_company_is_refused_at_the_other` |
| FR-170 | Neutral sign-in failure | done | |
| FR-171 | Refresh token rotation | done | Existed before; now also bound to the company |
| FR-172 | Second factor for owner, administrator, finance, platform users | done | The demo company is exempt so it can be tried out |
| FR-173 | Password reset by e-mail | open | An administrator gives a temporary password, or `app.set_password` |
| FR-174 | Invite staff | partial | Only the owner's invitation. Staff get accounts with a temporary password |
| FR-175 | Stricter security policy per company | partial | Idle lock and two-factor rule; the platform minimum cannot be lowered. No password or session rules |
| FR-176 | End sessions remotely | done | Existed before |
| FR-177 | Single sign-on (optional) | open | |
| FR-178 | Platform staff apart from client staff | done | Own table, address, key and sign-in |
| FR-179 | Support access needs approval | done | `/help/access`, `services/support_session.py` |
| FR-180 | Support access is limited | done | View only, contact details hidden in every answer, files refused, banner, at most 4 hours (SEC-39) |
| FR-181 | The client sees each visit | done | `test_the_company_sees_every_page` |
| FR-182 | Support tickets | done | `/help/tickets`, `/platform/tickets`. PNG, JPG, WebP and PDF up to 5 MB, 20 for each ticket |
| FR-183 | Health of companies | partial | Failed requests, registers, last order, every minute. Uploads that are not posted yet and tablets that reported sales are counted. Requests are counted in the memory of one server process |
| FR-184 | Notices and status page | done | `/platform/notices`; `/status/` is served by nginx alone and was opened with the application switched off |
| FR-185 | Gradual feature releases | done | `/platform/releases`. No feature of the product is behind a switch yet |
| FR-186 | Audit of platform actions | done | `test_every_operator_change_is_in_the_chain` |
| FR-187 | Limits for selling offline | done | `/offline/settings`; off until the risk note is accepted; 8 hours and USD 500.00 to start with |
| FR-188 | Signed lease for each register | done | `services/offline.py`, `frontoffice/src/lib/offline/`. Renewed every two minutes; one tablet for each register |
| FR-189 | Cash sales offline | partial | Sales, receipts and station slips work and were tried in Chrome with the connection cut, also after a reload. The slips come out of the printer of the register: there is no service yet that sends them over the local network to printers in the kitchen |
| FR-190 | No unsafe actions offline | done | KHQR and card are shown as closed with the reason; refunds, points, price changes and shift approval are not on the offline screen |
| FR-191 | Upload once and in order | done | The reserved receipt number is the identity of a sale. 20 simulated cuts in `test_offline.py`; a lost answer also tried in Chrome |
| FR-192 | The price charged offline stays | done | `test_offline_pricing.py`: 3,000 random bills, tablet and server agree to the cent |
| FR-193 | Differences for a supervisor | done | `/offline/conflicts` |
| FR-194 | No shift close with unsynchronised sales | done | Also refused while the tablet has been silent for five minutes, until a supervisor ends its lease |
| FR-195 | Isolation in the database | done | `core/rls.py`, `/platform/audit` > Check Separation |
| FR-196 to FR-200 | Export, deletion and retention per tenant | open | |
| FR-201 | Files, cache and jobs by tenant | done | Object paths and jobs carry the company. There is no Redis |

## Security

| ID | State | Note |
|---|---|---|
| SEC-31, SEC-32, SEC-33 | done | Roles `fbpos_app` and `fbpos_control`, forced policies, transaction-local setting, foreign keys with `tenant_id` |
| SEC-34 | done | `test_isolation_sweep.py` finds new endpoints by itself. Run it on PostgreSQL before a release |
| SEC-35, SEC-36 | done | |
| SEC-37 | partial | Limits are counted in the memory of one server process. Several processes need a shared counter |
| SEC-38 | open | Browser tokens are in local storage, separate per company address. HttpOnly cookies are not done |
| SEC-40 | open | Immediate suspension by two people does not exist; every suspension waits for the cutoff |
| SEC-42 | partial | Message keys are encrypted. Authenticator secrets, database, files and backups are not |
| SEC-43 | done | Signed grants; on the tablet AES-GCM with a key that the browser does not give out; erased after the upload once the lease ends or the person signs out |
| SEC-44 | partial | Webhooks refuse loopback and link-local addresses. Private networks are still allowed |
| SEC-45 | open | Needs an outside tester |

## Decisions taken where the SRS leaves room

- **Prices and targets to confirm:** extra register and ten extra staff accounts USD 5.00 a month each; advised orders 3,000 (Starter) and 15,000 (Growth) a month; first answer to a ticket within 1 hour (critical), 4 hours (high), 1 business day (normal), 3 business days (low).
- Companies from before phase 2 without a subscription are on Enterprise, so nothing they use disappears.
- Growth counts registers and staff per outlet, as in the price table of the SRS.
- The support interface has two sets of addresses, `/support/...` in the workspace and `/platform/support/...` in the console, because the two have separate sign-ins.
- The right `PAD` is split into smaller ones (tickets, notices, incidents, feature releases, users), so a support agent does not get the rights of an administrator.
- Some screens of the SRS share a page: notices with incidents, usage with extras, plans with extras and exceptions.
- The owner's invitation link is shown once to the platform administrator, who passes it on, because the platform has no e-mail sender yet.
- An invitation carries the owner role; the owner also gets the menu manager role, so one person can finish the checklist's menu step. Taking orders and closing a shift need staff accounts.
- A company that is `trial` can be activated or suspended by hand. `restricted` follows `past_due`, which only billing sets.
- **To confirm with a tax adviser before the first real invoice:** tax of 10 % (`SUBSCRIPTION_TAX_RATE`), the text of the invoice and the numbering `INV-YYYY-NNNNNN`. Only issued invoices take a number, so there are no gaps.
- Invoices are due 7 days after they are issued, and never before 7 days after the period has begun (`INVOICE_DUE_DAYS`).
- All billing days are those of `DEFAULT_ZONE`, whatever the time zone of the company.
- A yearly contract pays ten monthly prices, also for extra outlets and extras. Changing between monthly and yearly counts from the next period.
- Between the draft and the first day of a period an opened outlet is still added to the invoice; after that it counts from the next one.
- Enterprise has a price by agreement: the owner cannot order it, a billing officer writes the invoice by hand.
- A suspended or cancelled company: only the owner can sign in, sees everything, and can write only payments, plan and tickets. Everybody else is refused. Phase 2 refused the owner too.
- Months in which a company was suspended are not billed. After the payment the next period begins on that day.
- A payment does not lift a stop that was made for another reason, such as abuse.
- After a standstill of the server only the latest reminder is sent; the missed ones are recorded as `skipped`.
- The invoices have two sets of addresses, `/billing/...` in the workspace and `/platform/billing/...` in the console, for the same reason as support.
- PDF files join Khmer letters correctly since ReportLab 4.5 with HarfBuzz; this also holds for receipts and reports.
- **To confirm with a tax adviser before offline selling is used:** receipts sold offline have a series of their own for each register (`PP01-T1-OF-001001`), with gaps where reserved numbers were not used, and carry the words "Issued offline".
- Offline sales are posted to the drawer of the cashier who held the lease. Only that person can sell offline on the tablet; somebody else who is signed in can upload.
- Without internet the screen lock is opened with the PIN or password last used on that tablet, checked on the tablet itself, with five tries.
- A bill that was opened before the cut cannot be paid offline. A sale to an open table becomes a bill of its own.
- A backup holds all companies. Restoring one alone belongs to phase 4.
