# Traceability: SaaS SRS v1.0

Scope so far: **phase 1, SaaS foundation** (section 24). `done` = works and has a test. `partial` = the note says what is missing. `open` = not built.
FR-001 to FR-136 come from the single-company product. Their acceptance tests (`test_ac_*.py`) run inside a company.

## Phase 1 exit gate

| Gate | Evidence |
|---|---|
| Two companies pass all isolation tests | `test_companies.py`, `test_isolation_sweep.py` (every endpoint except sign-in and the customer screen, which have their own tests), `test_postgres_isolation.py` |
| No vendor data in a new workspace | `test_new_workspace_is_complete_and_empty`; create forms show examples as hints and are no longer pre-filled |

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
| FR-145 | Platform staff search tenants | partial | Name, code, address and status. No filter by plan, no usage figures |
| FR-146 | Self sign-up (optional) | open | Phase 5 |
| FR-147 to FR-154 | Plans and entitlements | open | Three plans with the prices proposed in the SRS exist; no limit is enforced |
| FR-155 | Trial | partial | 14 days are recorded. No reminders, and nothing happens when the trial ends |
| FR-156 to FR-167 | Subscriptions and billing | open | |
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
| FR-179 to FR-186 | Support access, platform operations | open | There is no way into a client's workspace, so nothing hidden either (SEC-39) |
| FR-187 to FR-194 | Offline continuity | open | |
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
| SEC-44 | partial | Webhooks refuse loopback and link-local addresses. Private networks are still allowed |
| SEC-45 | open | Needs an outside tester |

## Decisions taken where the SRS leaves room

- The owner's invitation link is shown once to the platform administrator, who passes it on, because the platform has no e-mail sender yet.
- An invitation carries the owner role; the owner also gets the menu manager role, so one person can finish the checklist's menu step. Taking orders and closing a shift need staff accounts.
- A company that is `trial` can be activated or suspended by hand. `restricted` follows `past_due`, which only billing can set, so it cannot be reached yet.
- A backup holds all companies. Restoring one alone belongs to phase 4.
