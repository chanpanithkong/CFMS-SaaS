"""Exit gate of phase 2: a company made by the console sets itself up, trades for a day on the Starter plan, and closes."""
from decimal import Decimal

from tests.staff import Team
from tests.test_companies import two  # noqa: F401


async def test_a_new_company_completes_a_trading_day(two):  # noqa: F811
    team = Team(two.client, two.owner["base"], two.owner["headers"])
    for role in ("MENU", "CASH", "WAIT", "COOK", "LEAD", "FIN", "STOCK", "CHEF"):
        await team.hire(role)

    # ── The profile, the menu, the room and the stock
    await team.call("PATCH", "/settings/profile", "owner", body={
        "legal_name": "Lotus Coffee Co., Ltd.", "phone": "012 000 111", "address": "Phnom Penh", "receipt_footer_en": "Thank you", "tax_status": "not_registered",
    })
    stations = await team.get("/stations", "cook")
    station = stations[0] if stations else await team.post("/stations", "cook", code="BAR", name="Bar", name_km="បារ")
    item = await team.post("/menu-items", "menu", sku="LATTE", label_en="Latte", label_km="ឡាតេ", station_id=station["id"], category="Coffee")
    variants = await team.get(f"/variants?item_id={item['id']}", "menu")
    size = variants[0] if variants else await team.post("/variants", "menu", item_id=item["id"], size_code="STD", price="2.50", currency="USD")
    await team.call("PATCH", f"/variants/{size['id']}", "menu", body={"price": "2.50"})
    await team.post(f"/menu-items/{item['id']}/publish", "menu")
    if not await team.get("/fx-rates", "fin"):
        await team.post("/fx-rates", "fin", from_currency="USD", to_currency="KHR", rate="4000")
    area = await team.post("/areas", "wait", name="Garden", name_km="សួន")
    table = await team.post("/dining-tables", "wait", area_id=area["id"], label="G1", seats=4)

    milk = await team.post("/ingredients", "stock", sku="MILK", name="Milk", name_km="ទឹកដោះគោ", base_unit="ml", purchase_unit="carton", purchase_pack=1000, average_cost="0.002")
    places = await team.get("/locations", "stock")
    place = places[0] if places else await team.post("/locations", "stock", location_code="BAR", name="Bar shelf", location_type="store")
    lot = await team.post("/lots", "stock", ingredient_id=milk["id"], location_id=place["id"], lot_code="M1", quantity=0, unit_cost="0.002")
    await team.post(f"/lots/{lot['id']}/receive", "stock", packs=2)
    recipe = await team.post("/recipes", "chef", variant_id=size["id"], name="Latte", servings=1)
    await team.post("/components", "chef", recipe_id=recipe["id"], ingredient_id=milk["id"], quantity=200, unit_code="ml")
    await team.post(f"/recipes/{recipe['id']}/publish", "chef")

    # ── The day begins
    terminal = (await team.get("/terminals", "owner"))[0]
    await team.post(f"/terminals/{terminal['id']}/pair", "owner")
    drawer = await team.post("/shifts/start", "cash", terminal_id=terminal["id"], currency="USD", float_amount="20.00")

    # A guest at the counter pays cash
    order = await team.post("/orders/open", "cash", channel="takeaway", terminal_id=terminal["id"])
    await team.post("/order-lines/add", "cash", order_id=order["id"], variant_id=size["id"], quantity=2, option_ids=[])
    check = await team.post(f"/checks/{order['check']['id']}/calculate", "cash", apply_offers=True)
    assert Decimal(str(check["balance_due"])) == Decimal("5.00")
    await team.post("/tenders", "cash", check_id=check["id"], method="cash", currency="USD", received="10.00", auto_post=True)
    await team.post(f"/orders/{order['id']}/submit", "cash")

    # Two guests at a table order, eat and pay
    session = await team.post(f"/dining-tables/{table['id']}/seat", "wait", guests=2)
    dinner = await team.post("/orders/open", "wait", channel="dine_in", session_id=session["id"], terminal_id=terminal["id"])
    await team.post("/order-lines/add", "wait", order_id=dinner["id"], variant_id=size["id"], quantity=1, option_ids=[])
    await team.post(f"/orders/{dinner['id']}/submit", "wait")

    for o in (order, dinner):
        for ticket in (await team.get(f"/orders/{o['id']}", "wait"))["tickets"]:
            await team.post(f"/tickets/{ticket['id']}/acknowledge", "cook")
            for line in (await team.get(f"/tickets/{ticket['id']}", "cook"))["items"]:
                await team.post(f"/ticket-items/{line['id']}/start", "cook")
                await team.post(f"/ticket-items/{line['id']}/finish", "cook")
            await team.post(f"/tickets/{ticket['id']}/ready", "cook")

    bill = await team.post(f"/checks/{dinner['check']['id']}/calculate", "cash", apply_offers=True)
    await team.post("/tenders", "cash", check_id=bill["id"], method="cash", currency="USD", received="2.50", auto_post=True)
    paid = await team.get(f"/checks/{bill['id']}", "cash")
    assert Decimal(str(paid["balance_due"])) == 0
    assert (await team.get("/receipts", "cash")), "the guests got receipts"

    left = next(i for i in await team.get("/ingredients", "stock") if i["sku"] == "MILK")
    assert Decimal(str(left["available_qty"])) == 1400, "three lattes used 600 ml"

    # ── The day ends: the cashier counts, somebody else reviews
    await team.refuse("GET", "/customers", "lead", 403, "FEATURE_NOT_IN_PLAN")
    closed = await team.post(f"/shifts/{drawer['id']}/close", "cash", counted="27.50")
    assert closed["status"] in {"closed", "counted"}, closed
    closing = next(c for c in await team.get("/closings", "fin") if c["shift_id"] == drawer["id"])
    assert (Decimal(str(closing["expected"])), Decimal(str(closing["difference"]))) == (Decimal("27.50"), 0), closing
    for closing in await team.get("/closings", "fin"):
        await team.post(f"/closings/{closing['id']}/review", "fin", disposition_note="Counted, no difference")
    tasks = await team.get("/workspace/onboarding-tasks", "owner")
    for task in tasks:
        await team.post(f"/workspace/onboarding-tasks/{task['id']}/complete", "owner")
    assert (await team.post("/workspace/go-live", "owner"))["live_at"]
