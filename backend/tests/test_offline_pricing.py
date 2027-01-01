"""The tablet counts a bill by itself while the internet is down. It must come to the same cents as the server."""
from datetime import datetime, timedelta, timezone
from decimal import Decimal
import json
from pathlib import Path
import random
import shutil
import subprocess

import pytest

from app.services.pricing import BillLine, ChargeRule, OfferRule, price_bill
from app.services.common import q_money

TABLET = Path(__file__).parents[2] / "frontoffice/src/lib/offline/pricing.ts"
RUN = "import { readFileSync } from 'node:fs'; const { priceBill } = await import(process.argv[1]); console.log(JSON.stringify(JSON.parse(readFileSync(0, 'utf8')).map((b) => priceBill(b.lines, b.offers, b.charges, b.channel, Date.parse(b.at)))));"


def _bill(dice: random.Random, now: datetime) -> dict:
    def price(top: int) -> str:
        return f"{dice.randint(0, top) / 100:.2f}00" if dice.random() < 0.8 else f"{dice.randint(0, top * 100) / 10000:.4f}"

    def offer(n: int) -> dict:
        rules: dict = {}
        if dice.random() < 0.4:
            rules["channels"] = dice.sample(["takeaway", "dine_in"], 1)
        if dice.random() < 0.4:
            rules["categories"] = dice.sample(["coffee", "FOOD", "Tea"], dice.randint(1, 2))
        if dice.random() < 0.4:
            rules["min_qty"] = dice.randint(1, 4)
        if dice.random() < 0.5:
            rules["discount_type"] = "percent"
        start = now + timedelta(minutes=dice.randint(-90, 5))
        return {"code": f"O{n}", "amount": price(3000), "stacking_code": dice.choice(["EXCLUSIVE", "STACKABLE"]), "eligibility": rules, "starts_at": start.isoformat(), "ends_at": (start + timedelta(minutes=dice.choice([10, 60, 600]))).isoformat()}

    def charge() -> dict:
        kind = dice.choice(["service", "tax", "tax"])
        return {"charge_type": kind, "rate": dice.choice(["0.10000000", "0.05000000", "0.07250000", "0.03333333", "0E-8"]).replace("0E-8", "0.00000000"), "basis": dice.choice(["discounted_base", "net_plus_service"]), "tax_mode": dice.choice(["exclusive", "inclusive"])}

    return {
        "lines": [{"prices": [price(2500), *(price(100) for _ in range(dice.randint(0, 2)))], "quantity": dice.choice([1, 1, 2, 3, 7]), "category": dice.choice(["Coffee", "Food", "Bakery"])} for _ in range(dice.randint(1, 6))],
        "offers": [offer(n) for n in range(dice.randint(0, 3))], "charges": [charge() for _ in range(dice.randint(0, 3))], "channel": dice.choice(["takeaway", "dine_in"]), "at": now.isoformat(),
    }


@pytest.mark.skipif(shutil.which("node") is None or not TABLET.exists(), reason="needs Node and the front office source")
def test_tablet_and_server_agree_on_every_bill():
    dice, now = random.Random(192), datetime(2027, 1, 5, 9, 30, tzinfo=timezone.utc)
    bills = [_bill(dice, now) for _ in range(3000)]
    done = subprocess.run(["node", "--input-type=module", "-e", RUN, TABLET.as_uri()], input=json.dumps(bills), capture_output=True, text=True, encoding="utf-8")
    assert done.returncode == 0, done.stderr
    for bill, tablet in zip(bills, json.loads(done.stdout), strict=True):
        lines = [BillLine(q_money(sum((Decimal(p) for p in ln["prices"]), Decimal(0)) * ln["quantity"]), Decimal(ln["quantity"]), ln["category"]) for ln in bill["lines"]]
        offers = [OfferRule(o["code"], Decimal(o["amount"]), o["stacking_code"], o["eligibility"], datetime.fromisoformat(o["starts_at"]), datetime.fromisoformat(o["ends_at"])) for o in bill["offers"]]
        server = price_bill(lines, offers, [ChargeRule(c["charge_type"], Decimal(c["rate"]), c["basis"], c["tax_mode"]) for c in bill["charges"]], bill["channel"], now)
        nets = [str(ln.gross - d) for ln, d in zip(lines, server.line_discounts)]
        assert tablet == {"subtotal": str(q_money(server.subtotal)), "discount": str(q_money(server.discount)), "service": str(q_money(server.service)), "tax": str(server.tax), "total": str(server.total), "nets": nets}, bill
