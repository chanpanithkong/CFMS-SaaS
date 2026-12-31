import json, os, sys
_B = json.load(open(os.path.join(os.path.abspath(sys.argv[1]), 'pos_baseline.json'), encoding='utf-8'))
BRAND = 'BKK Coffee · POS'
MENU = ['Menu', 'Tables', 'Orders', 'Kitchen', 'Checks', 'Payments', 'Recipes', 'Stock', 'Purchasing', 'Counts', 'Pickup', 'Shift close', 'Reports', 'Company', 'Subscription', 'Security', 'Offline trading', 'Help']
_T = '<span class="pill">Outlet: PP01 ▾</span><span class="search">Search…</span><span class="pill">EN | ខ្មែរ</span><span class="pill">Chan Lina ▾</span>'
_P = '<span class="pill">PLATFORM CONSOLE</span><span class="search">Search company…</span><span class="pill">EN | ខ្មែរ</span><span class="pill">Platform admin ▾</span>'
_G = {'MNU': 'Menu', 'FLR': 'Tables', 'ORD': 'Orders', 'KDS': 'Kitchen', 'BIL': 'Checks', 'PAY': 'Payments', 'REC': 'Recipes', 'PUR': 'Purchasing', 'CNT': 'Counts', 'FIN': 'Shift close', 'DLV': 'Pickup'}
W = {}
def _use(platform):
    globals()['TOPBAR'] = _P if platform else _T
    globals()['BRAND'] = 'FBPOS SaaS' if platform else 'BKK Coffee · POS'
_PM = ['Health', 'Companies', 'Sign-up requests', 'Plans', 'Add-ons', 'Exceptions', 'Billing', 'Overdue accounts', 'Credit notes', 'Support desk', 'Notices and incidents', 'Feature releases', 'Restores', 'Isolation checks', 'Platform users', 'Platform audit']
_TM = MENU
_use(False)
for _t, _id, _rows in _B['wires']:
    _r = [x for x in _rows if not x[0].startswith('**')]; _a = [x[1].strip('*') for x in _rows if x[0].startswith('**')]
    W[_id.lower().replace('-', '_')] = shell(_G[_id[3:6]], _id, _t, _a, '<div class="card" style="max-width:760px"><div style="font-size:15px">' + tbl(['Field', 'Value'], _r) + '</div></div>')
W['login'] = """<div style="width:1200px;height:740px;background:#0F172A;display:flex;align-items:center;justify-content:center"><div class="card" style="width:400px;padding:24px">
<div class="k">https://bkkcoffee.pos.example</div><div style="font-weight:700;font-size:22px;margin:4px 0 14px">BKK Coffee</div>
<div class="lbl">Login name</div><div class="f" style="margin-bottom:8px">admin</div><div class="lbl">Password</div><div class="f" style="margin-bottom:12px">••••••••••••</div>
<div class="btn" style="display:block;text-align:center;margin:0">Sign in</div><div class="k" style="text-align:center;margin-top:12px">English | ខ្មែរ · Forgot password?</div>
<hr style="margin:14px 0;border:none;border-top:1px solid #E2E8F0"><div class="lbl">Second factor (owner, administrator, finance)</div><div class="f">_ _ _ _ _ _</div></div></div>"""
_m = lambda n, u, l: f'<div class="card"><div class="k">{n}</div><div class="v">{u} of {l}</div><div style="background:#E2E8F0;height:8px;border-radius:4px;margin-top:6px"><div style="background:#0284C7;height:8px;border-radius:4px;width:{round(100*u/l)}%"></div></div></div>'
W['subscription'] = shell('Subscription', 'Subscription / Plan', 'Growth plan', ['Change plan', 'Cancel'], '<div class="grid" style="grid-template-columns:repeat(3,1fr);margin-bottom:12px">' + _m('Outlets', 5, 10) + _m('Terminals', 12, 25) + _m('Staff', 60, 125) + '</div><div class="card"><b>Next invoice · 1 April 2027</b>' + tbl(['Line', 'Quantity', 'Price', 'Amount'], [['Growth, 3 outlets included', '1', '60.00', '60.00'], ['Additional outlets', '2', '15.00', '30.00'], ['Tax (example 10%)', '', '', '9.00'], ['<b>Total USD</b>', '', '', '<b>99.00</b>']]) + '</div>')
W['upgrade'] = shell('Subscription', 'Subscription / Change plan', 'Starter to Growth', ['Confirm USD 19.25', 'Back'], '<div class="card" style="max-width:760px"><b>15 of 30 days left</b>' + tbl(['Line', 'Amount USD'], [['Growth, 15 days', '30.00'], ['Unused Starter, 15 days', '−12.50'], ['Net', '17.50'], ['Tax (example 10%)', '1.75'], ['<b>To pay now</b>', '<b>19.25</b>']]) + '<p>New limits apply immediately after you confirm.</p></div>')
W['support_access'] = shell('Help', 'Help / Support access', 'Support access request', ['Approve for 2 hours', 'Reject'], '<div class="grid" style="grid-template-columns:1fr 1fr;margin-bottom:12px">' + field('Agent', 'Support agent · S. Vanna') + field('Ticket', 'TCK-2027-00031 · Receipt total question') + field('Access', 'Read-only, guest contact details hidden') + field('Ends', '2 hours after approval') + '</div><div class="card"><b>Earlier access</b>' + tbl(['Date', 'Agent', 'Duration', 'Pages', 'Refused actions'], [['2 Mar 2027', 'S. Vanna', '25 min', '7', '0']]) + '</div>')
W['offline'] = shell('Offline trading', 'Offline trading / Terminals and sync', 'Terminals and sync', ['Retry upload'], '<div class="card" style="background:#FEF3C7;margin-bottom:10px"><b>PP01-T1 was offline for 2 hours.</b> 12 receipts, USD 84.00, are now synchronized.</div>' + tbl(['Terminal', 'Lease ends', 'Receipts used', 'Unsynced', 'Conflicts', 'Status'], [['PP01-T1', '18:00', '1001–1012', '0', '1', '<span class="badge">Synchronized</span>'], ['PP01-T2', '18:05', 'None', '0', '0', '<span class="badge">Online</span>']]) + '<br><div class="card"><b>Conflict</b>' + tbl(['Receipt', 'Type', 'Needed', 'Available', 'Shortage'], [['1012', 'Negative stock · Espresso beans', '45 g', '30 g', '15 g']]) + '</div>')
W['companies'] = ('P', 'Companies', 'Platform console / Companies', 'Companies', ['New company'], filters('Status: All ▾', 'Plan: All ▾', 'Health: All ▾') + tbl(['Code', 'Company', 'Status', 'Plan', 'Outlets', 'Last active', 'Health'], [['BKKCOFFEE', 'BKK Coffee', '<span class="badge">active</span>', 'Growth v1', '5', '1 min ago', 'Good'], ['RIVERTEA', 'Riverside Tea', '<span class="badge">trial</span>', 'Starter v1', '1', '4 min ago', 'Good'], ['MEKONGBK', 'Mekong Bakery', '<span class="badge">restricted</span>', 'Growth v1', '3', '20 min ago', '2 unsynced batches']]) + '<p class="k">Sales and guest data are not available in this console.</p>')
W['provision'] = ('P', 'Companies', 'Platform console / New company', 'Creating Riverside Tea', ['Retry failed step'], tbl(['Step', 'Result', 'Time'], [['1 Tenant and address', '✓ rivertea.pos.example', '1 s'], ['2 Roles', '✓ 13 tenant roles', '1 s'], ['3 Outlet', '✓ RT01', '2 s'], ['4 Terminal', '✓ RT01-T1', '1 s'], ['5 Owner invitation', '✓ Sent', '2 s'], ['6 Trial subscription', '✓ 1 to 15 March 2027', '1 s'], ['7 Finish', '✓ Ready', '1 s']]))
W['billing'] = ('P', 'Billing', 'Platform console / Billing', 'Payments to confirm', ['Confirm payment', 'Reject'], filters('Awaiting payment', 'To confirm (2)', 'Mismatches (1)') + tbl(['Invoice', 'Company', 'Total', 'Received', 'Method', 'Remaining'], [['INV-2027-000042', 'BKK Coffee', '99.00', '99.00', 'Bank transfer', '0.00'], ['INV-2027-000043', 'Mekong Bakery', '66.00', '40.00', 'KHQR', '26.00']]))
for _k, _v in list(W.items()):
    if isinstance(_v, tuple):
        MENU = _PM; _use(True)
        W[_k] = shell(*_v[1:])
