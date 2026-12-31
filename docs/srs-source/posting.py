from decimal import Decimal as D
COA = [('101','Cash','Asset','DR',False),('102','QR clearing','Asset','DR',False),('103','Partner receivable','Asset','DR',False),('130','Inventory','Asset','DR',False),('201','Supplier payable','Liability','CR',False),('400','Menu sales','Income','CR',False),('501','Food and beverage cost','Expense','DR',False),('502','Platform fee','Expense','DR',False),('503','Waste','Expense','DR',False),
 ('P102','Operator bank','Asset','DR',False),('P110','Subscription receivable','Asset','DR',False),('P210','Output tax payable','Liability','CR',False),('P220','Deferred subscription revenue','Liability','CR',False),('P400','Subscription revenue','Income','CR',False)]
NAME = {c[0]: c[1] for c in COA}
P = [
 ('EX-01','Coffee receipt','Client book: two accepted bags',[('Dr','130','24.00'),('Cr','201','24.00')],'2000 g at USD 0.012 per gram.'),
 ('EX-02','Guest sale','Client book: A017 settled',[('Dr','101','4.00'),('Dr','102','6.00'),('Cr','400','10.00')],'Zero-tax example after USD 1 promotion.'),
 ('EX-03','Coffee issue','Client book: preparation starts',[('Dr','501','0.54'),('Cr','130','0.54')],'Coffee portion of 45 g only. Other components post independently.'),
 ('EX-04','Refund','Client book: USD 4 cash refund confirmed',[('Dr','400','4.00'),('Cr','101','4.00')],'A prepared item retains its original usage.'),
 ('EX-05','Partner order','Client book: recognize sale and platform fee',[('Dr','103','17.00'),('Dr','502','3.00'),('Cr','400','20.00')],'Net receivable is USD 17.'),
 ('EX-06','Unissued stock loss','Client book: 10 g at USD 0.012',[('Dr','503','0.12'),('Cr','130','0.12')],'Separate count example after independent approval.'),
 ('EX-07','Growth renewal invoice','Operator book: invoice issued',[('Dr','P110','99.00'),('Cr','P220','90.00'),('Cr','P210','9.00')],'Five outlets, example tax 10%.'),
 ('EX-08','Subscription payment','Operator book: transfer confirmed',[('Dr','P102','99.00'),('Cr','P110','99.00')],'Settles EX-07.'),
 ('EX-09','Monthly recognition','Operator book: service month completed',[('Dr','P220','90.00'),('Cr','P400','90.00')],'Releases the deferred amount of EX-07.'),
 ('EX-10','Annual Growth plan','Operator book: annual invoice issued',[('Dr','P110','660.00'),('Cr','P220','600.00'),('Cr','P210','60.00')],'USD 600 for 12 months, recognized at USD 50 per month.'),
 ('EX-11','Service credit','Operator book: credit note issued',[('Dr','P400','4.50'),('Dr','P210','0.45'),('Cr','P110','4.95')],'5% of USD 90.00 with example tax.'),
]
def check():
    out = []
    for code, name, trig, lines, note in P:
        dr = sum(D(a) for s, _, a in lines if s == 'Dr'); cr = sum(D(a) for s, _, a in lines if s == 'Cr')
        out.append((code, dr, cr, dr == cr and all(x in NAME for _, x, _ in lines)))
    return out
