"""Workflows WF-01..WF-15 from the v1.0 baseline and WF-16 onward for SaaS."""
from api_spec import B
W = []
def wf(code, name, actors, pre, trigger, main, alt, exc, statuses, gates, db, acct, fr, audit, ac, diagram=None):
    W.append(dict(code=code, name=name, actors=actors, pre=pre, trigger=trigger, main=main, alt=alt, exc=exc, statuses=statuses, gates=gates, db=db, acct=acct, fr=fr, audit=audit, ac=ac, diagram=diagram))
for w in B['wf']: wf(**w)
wf('WF-16', 'Client company lifecycle', 'Tenant owner, platform administrator, billing officer', 'A plan is published', 'A company wants to use the POS',
 ['Create the workspace (WF-17)', 'Trade during the 14-day trial', 'Subscribe and pay (WF-18)', 'Renew each period', 'Change plan when the business grows (WF-19)', 'Cancel, export data and close (WF-24)', 'Erase the workspace after 90 days'],
 ['An overdue client follows WF-20 and returns to active after payment'], ['A closed workspace can be reopened before erasure by two platform users'],
 'tenants: provisioning → trial → active → closing → closed → erased', 'Provisioning, credit notes and erasure', 'tenants, subscriptions, platform_invoices, lifecycle_events', 'Subscription revenue belongs to the platform operator and never appears in client books',
 'ten.tenants.create,sub.subscriptions.create,sub.subscriptions.activate,sub.subscriptions.cancel,ten.tenants.close', 'One lifecycle event per status change', 'Each status change is dated, has a reason and can be explained from stored events.', 'tenant_life')
wf('WF-17', 'Create and set up a workspace', 'Platform administrator, tenant owner', 'Company details and plan are known', 'An approved request or a signed order form',
 ['Enter company, workspace address, plan, first outlet and owner e-mail', 'Run the seven provisioning steps', 'Owner accepts the invitation and enrols a second factor', 'Owner enters the company profile', 'Owner loads the menu from a template or import', 'Pair the first terminal', 'Make a test order and first close', 'Mark the workspace live'],
 ['The owner requests the workspace online and confirms the e-mail address'], ['A failed step is retried from the same step', 'A used or reserved address is refused before the run starts'],
 'provisioning_runs: queued → running → completed; running → failed → running', 'Go-live needs all mandatory tasks', 'tenants, tenant_domains, outlets, terminals, staff_invitations, subscriptions, onboarding_tasks', 'Trial starts, no charge',
 'ten.provisioning.create,ten.provisioning.retry,aut.invitations.accept,ten.workspace.configure,ten.onboarding.complete', 'Record the actor, each step and each retry', 'The workspace is ready within 60 seconds and contains no vendor details.', 'provision')
wf('WF-18', 'Subscribe and pay', 'Tenant owner, billing officer', 'The trial or period is close to its end', 'The owner chooses Growth with five outlets',
 ['Show USD 90.00 plus example tax USD 9.00', 'Owner confirms billing details', 'Issue the invoice', 'Owner pays by bank transfer or KHQR and attaches the slip', 'Billing officer compares amount and reference', 'Confirm the payment and activate the subscription'],
 ['A verified provider event confirms the payment without manual work'], ['A short payment leaves the invoice partially paid', 'A mismatch goes to the review list'],
 'platform_invoices: draft → issued → paid; platform_payments: pending → confirmed', 'Payment confirmation by a billing officer or verified provider', 'subscriptions, platform_invoices, platform_payments', 'Receivable USD 99.00 is settled',
 'sub.platform_invoices.generate,sub.platform_payments.confirm,sub.platform_payments.ingest,sub.subscriptions.activate', 'Keep evidence, confirmer and time', 'USD 99.00 is applied once and the subscription is active.')
wf('WF-19', 'Change plan', 'Tenant owner', 'An active Starter subscription with 15 of 30 days left', 'The client opens a second outlet',
 ['Owner selects Growth', 'Show the preview of USD 17.50 plus example tax USD 1.75', 'Owner confirms', 'Raise limits immediately', 'Issue the change invoice of USD 19.25', 'Create the second outlet'],
 ['A downgrade is scheduled for the period end'], ['A downgrade is refused while three outlets exceed a limit of one'],
 'subscriptions: active; platform_invoices: draft → issued → paid', 'Owner confirmation of the exact price', 'subscriptions, platform_invoices, platform_invoice_lines, usage_counters', 'Net charge USD 17.50 before tax',
 'sub.subscriptions.preview,sub.subscriptions.change_plan,pln.entitlements.current', 'Record old plan, new plan, price shown and actor', 'The invoice equals the preview and new limits apply at once.')
wf('WF-20', 'Follow up an unpaid invoice', 'Billing job, billing officer, tenant owner', 'An invoice due on 8 March 2027 is unpaid', 'The daily billing job',
 ['Send reminders on 9, 11 and 15 March', 'Restrict back-office changes on 23 March', 'Suspend new sales on 7 April from the trading cutoff', 'Close the workspace on 6 June'],
 ['The billing officer pauses the schedule with a reason and an end date'], ['Payment at any step returns the workspace to active within five minutes', 'Open checks at suspension are settled before sales stop'],
 'tenants: active → past_due → restricted → suspended → closed', 'Pause needs a billing officer', 'dunning_events, tenants, lifecycle_events', 'The unpaid USD 99.00 stays in receivables',
 'sub.dunning.run,ten.tenants.restrict,ten.tenants.suspend,ten.tenants.reactivate', 'One event per step with delivery result', 'Each step runs once and no open check is lost.', 'overdue')
wf('WF-21', 'Give approved support access', 'Support agent, tenant owner', 'A ticket is open and the agent is identified', 'The agent cannot reproduce the problem',
 ['Agent requests access with ticket and reason', 'Owner sees agent, reason and end time', 'Owner approves', 'Agent opens the workspace in read-only mode with a banner', 'Mask guest contact details', 'Access ends by the agent, the client or the time limit', 'Owner reviews the opened pages'],
 ['The owner shares a screenshot instead and rejects the request'], ['A write attempt returns 403 and is shown to the client'],
 'support_grants: requested → approved → active → ended', 'Client owner or administrator approval', 'support_grants, support_tickets, audit_events', 'None',
 'pad.support_grants.create,pad.support_grants.approve,pad.support_grants.end', 'Record both identities, each page and each refused action', 'No client data is visible before approval or after the end time.', 'support')
wf('WF-22', 'Trade without internet and synchronize', 'Cashier, station staff, outlet supervisor', 'Offline trading is enabled and terminal T1 has a valid lease', 'The internet connection fails during service',
 ['Terminal shows the offline banner and the remaining time', 'Sell for cash with snapshot prices and reserved receipt numbers', 'Print station slips over the local network', 'Connection returns', 'Upload events in device order', 'Post each sale once with its original price and time', 'Supervisor resolves conflicts', 'Close the shift'],
 ['If offline trading is disabled, use the numbered manual slips of the baseline outage procedure'], ['At 8 hours or USD 500.00 cash the terminal stops new offline sales', 'A shortage of 15 g opens a conflict and the sale stays posted'],
 'offline_batches: received → validating → applied; sync_conflicts: open → in_review → resolved', 'Supervisor resolves each conflict', 'offline_leases, offline_batches, offline_events, sync_conflicts, checks, receipts, cash_entries', '12 sales and USD 84.00 cash are posted to the original shift',
 'off.leases.renew,off.batches.submit,off.batches.process,off.conflicts.resolve,fin.shifts.close', 'Keep device sequence, device time and server time', 'No sale is lost or doubled and receipts equal the printed ones.', 'offline')
wf('WF-23', 'Restore one company', 'Two platform operations engineers, tenant owner', 'Backups cover the requested time', 'A client import damaged its own menu data',
 ['Record the request and target time', 'Second engineer approves', 'Restore into an isolated copy', 'Compare row counts', 'Check that other companies have zero changed rows', 'Client confirms the result', 'Release at the trading cutoff'],
 ['Export the lost records and import them instead of a full restore'], ['Release is refused if another company would change'],
 'restore_requests: requested → approved → restoring → verified → released', 'Second engineer and client confirmation', 'restore_requests', 'Sales after the target time are listed for the client before release',
 'dgv.restores.create,dgv.restores.approve,dgv.restores.run,dgv.restores.release', 'Record both engineers, checksums and row counts', 'Only the requested company changes.')
wf('WF-24', 'Cancel, export and erase', 'Tenant owner, platform administrator', 'An active or suspended subscription', 'The client leaves the service',
 ['Owner cancels with effect at period end', 'Owner requests the export', 'Download the archive and check the checksum', 'Close the workspace', 'Wait 90 days', 'Erase the data', 'Send the certificate'],
 ['The owner resumes before the period end'], ['A legal hold stops erasure of the named records'],
 'data_exports: requested → approved → building → ready; erasure_requests: requested → approved → scheduled → executed', 'Erasure needs owner request or closure plus platform approval', 'subscriptions, data_exports, erasure_requests, tenants', 'Open balances stay payable',
 'sub.subscriptions.cancel,dgv.exports.create,dgv.erasures.execute,ten.tenants.close', 'Keep the certificate without personal data', 'Closure on 6 June 2027 allows erasure from 4 September 2027 with zero remaining rows.')
wf('WF-25', 'Sign in to the right company', 'Any staff user', 'The user has an account in the workspace', 'The user opens the workspace address',
 ['Resolve the address to one company', 'Show that company name and logo', 'Search the login name only in that company', 'Check password and second factor', 'Issue a token with company and realm', 'Set the company context in each database transaction'],
 ['A paired register uses PIN sign-in after the first full sign-in'], ['An unknown address, name or password gives the same neutral message'],
 'None', 'Second factor for privileged roles', 'auth_sessions, sign_in_events', 'None', 'aut.workspaces.lookup,iam.auth.login,iam.auth.challenge,aut.sessions.revoke', 'Record result, address and time inside the resolved company', 'Two users named admin in two companies never reach each other.', 'signin')
