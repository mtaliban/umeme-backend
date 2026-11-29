"""Majaribio ya mtiririko kamili wa API."""

import os

os.environ.setdefault("MONGO_URL", "mongodb://localhost:27017")
os.environ["DB_NAME"] = "ummu_ayman_test"
os.environ["JWT_SECRET"] = "test-secret-ndefu-sana-kwa-majaribio"

from datetime import date, timedelta  # noqa: E402

import pytest  # noqa: E402
from httpx import ASGITransport, AsyncClient  # noqa: E402

from app import auth as auth_mod  # noqa: E402
from app.auth import hash_pin  # noqa: E402
from app.db import create_indexes, db  # noqa: E402
from app.main import app  # noqa: E402
from app.tz import DAY_NAMES, DAY_SHORT, now, today  # noqa: E402


@pytest.fixture(autouse=True)
async def fresh():
    await db.client.drop_database(db.name)
    await create_indexes()
    auth_mod.reset_attempts()
    await db.shops.insert_one(
        {
            "name": "UMMU AYMAN OUTFITS",
            "phone": "0621 340 044",
            "email": "kambilatifah@gmail.com",
            "pin_hash": hash_pin("1234"),
            "receipt_seq": 0,
            "settings": {"low_stock_threshold": 2, "close_day_reminder": "21:00"},
            "created_at": now(),
        }
    )
    yield


@pytest.fixture
async def client():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        yield c


@pytest.fixture
async def token(client):
    res = await client.post("/auth/pin", json={"pin": "1234"})
    assert res.status_code == 200, res.text
    return res.json()["token"]


@pytest.fixture
def headers(token):
    return {"Authorization": f"Bearer {token}"}


async def make_kanzu(client, headers):
    res = await client.post("/products", json={"name": "Kanzu", "has_types": True}, headers=headers)
    assert res.status_code == 200, res.text
    product = res.json()
    alfurqan = (
        await client.post(
            f"/products/{product['id']}/variants",
            json={"name": "Alfurqan Kanzu", "qty": 6, "buying": 50000, "selling": 65000},
            headers=headers,
        )
    ).json()
    oman = (
        await client.post(
            f"/products/{product['id']}/variants",
            json={"name": "Kanzu ya Oman", "qty": 6, "buying": 30000, "selling": 40000},
            headers=headers,
        )
    ).json()
    return product, alfurqan, oman


async def stock_qty(client, headers, product_id, variant_id):
    products = (await client.get("/products", headers=headers)).json()
    for product in products:
        if product["id"] != product_id:
            continue
        for variant in product["variants"]:
            if variant["id"] == variant_id:
                return variant["qty"]
    return None


async def test_health(client):
    res = await client.get("/health")
    assert res.status_code == 200
    assert res.json() == {"ok": True}


async def test_pin_login_and_rate_limit(client):
    ok = await client.post("/auth/pin", json={"pin": "1234"})
    assert ok.status_code == 200
    assert ok.json()["token"]
    assert ok.json()["shop"]["name"] == "UMMU AYMAN OUTFITS"

    no_token = await client.get("/me")
    assert no_token.status_code == 401
    assert no_token.json()["detail"] == "Ingia tena"

    bad = await client.post("/auth/pin", json={"pin": "9999"})
    assert bad.status_code == 400
    assert bad.json()["detail"] == "PIN si sahihi"

    for _ in range(4):
        assert (await client.post("/auth/pin", json={"pin": "9999"})).status_code == 400

    blocked = await client.post("/auth/pin", json={"pin": "1234"})
    assert blocked.status_code == 429
    assert blocked.json()["detail"] == "Subiri dakika 10"


async def test_udi_single_variant_and_duplicate_name(client, headers):
    res = await client.post(
        "/products",
        json={"name": "Udi", "has_types": False, "qty": 4, "buying": 10000, "selling": 15000},
        headers=headers,
    )
    assert res.status_code == 200, res.text
    product = res.json()
    assert product["has_types"] is False
    assert len(product["variants"]) == 1
    assert product["variants"][0]["qty"] == 4

    duplicate = await client.post(
        "/products",
        json={"name": "udi", "has_types": False, "qty": 1, "buying": 1, "selling": 2},
        headers=headers,
    )
    assert duplicate.status_code == 409


async def test_kanzu_with_two_variants(client, headers):
    product, alfurqan, oman = await make_kanzu(client, headers)
    assert product["has_types"] is True
    assert alfurqan["qty"] == 6 and oman["qty"] == 6
    listed = (await client.get("/products", headers=headers)).json()
    kanzu = next(p for p in listed if p["id"] == product["id"])
    assert len(kanzu["variants"]) == 2


async def test_restock_variant(client, headers):
    product, alfurqan, _ = await make_kanzu(client, headers)
    res = await client.patch(
        f"/variants/{alfurqan['id']}", json={"add_qty": 10}, headers=headers
    )
    assert res.status_code == 200, res.text
    assert res.json()["qty"] == 16
    movement = await db.stock_movements.find_one(
        {"variant_id": __import__("bson").ObjectId(alfurqan["id"]), "reason": "restock"}
    )
    assert movement is not None and movement["delta"] == 10
    assert "line_id" in movement


async def test_receipt_number_totals_and_stock(client, headers):
    product, alfurqan, oman = await make_kanzu(client, headers)
    res = await client.post(
        "/receipts",
        json={
            "customer": {"name": "Said Hamad", "phone": "0712 445 900"},
            "items": [
                {"variant_id": alfurqan["id"], "qty": 2, "price": 65000, "discount": 5000},
                {"variant_id": oman["id"], "qty": 1, "price": 22000, "discount": 0},
            ],
        },
        headers=headers,
    )
    assert res.status_code == 200, res.text
    receipt = res.json()
    assert receipt["number"] == "0001"
    assert receipt["gross"] == 152000
    assert receipt["discount"] == 10000
    assert receipt["paid"] == 142000
    assert receipt["items"][0]["amount"] == 120000
    assert receipt["customer"]["name"] == "Said Hamad"
    assert receipt["shop"]["name"] == "UMMU AYMAN OUTFITS"
    assert await stock_qty(client, headers, product["id"], alfurqan["id"]) == 4
    assert await stock_qty(client, headers, product["id"], oman["id"]) == 5


async def test_receipt_with_short_stock_takes_what_exists(client, headers):
    product, alfurqan, _ = await make_kanzu(client, headers)
    shop_before = await db.shops.find_one({})
    res = await client.post(
        "/receipts",
        json={
            "customer": {"name": "Said Hamad", "phone": "0712 445 900"},
            "items": [{"variant_id": alfurqan["id"], "qty": 99, "price": 65000, "discount": 0}],
        },
        headers=headers,
    )
    assert res.status_code == 200, res.text
    from bson import ObjectId

    item = res.json()["items"][0]
    assert item["qty"] == 99
    saved = await db.receipts.find_one({"_id": ObjectId(res.json()["id"])})
    assert saved["items"][0]["stock_taken"] == 6
    assert await stock_qty(client, headers, product["id"], alfurqan["id"]) == 0
    shop_after = await db.shops.find_one({})
    assert shop_after["receipt_seq"] == shop_before["receipt_seq"] + 1
    assert await db.receipts.count_documents({}) == 1


async def test_daily_shows_receipt_lines(client, headers):
    _, alfurqan, _ = await make_kanzu(client, headers)
    await client.post(
        "/receipts",
        json={
            "customer": {"name": "Said Hamad", "phone": "0712 445 900"},
            "items": [{"variant_id": alfurqan["id"], "qty": 1, "price": 65000, "discount": 5000}],
        },
        headers=headers,
    )
    res = await client.get(f"/daily/{today().isoformat()}", headers=headers)
    assert res.status_code == 200, res.text
    data = res.json()
    assert len(data["receipt_lines"]) == 1
    assert data["receipt_lines"][0]["receipt_no"] == "0001"
    assert data["receipt_lines"][0]["selling"] == 60000
    assert data["saved_at"] is None


async def test_daily_delta_and_revert(client, headers):
    product, alfurqan, oman = await make_kanzu(client, headers)
    third = (
        await client.post(
            "/products",
            json={"name": "Udi", "has_types": False, "qty": 6, "buying": 10000, "selling": 15000},
            headers=headers,
        )
    ).json()
    day = today().isoformat()

    first = await client.put(
        f"/daily/{day}",
        json={
            "lines": [
                {"variant_id": alfurqan["id"], "qty": 2, "selling": 65000},
                {"variant_id": oman["id"], "qty": 3, "selling": 40000},
            ],
            "expenses": [],
        },
        headers=headers,
    )
    assert first.status_code == 200, first.text
    assert await stock_qty(client, headers, product["id"], alfurqan["id"]) == 4
    assert await stock_qty(client, headers, product["id"], oman["id"]) == 3
    assert await stock_qty(client, headers, third["id"], third["variants"][0]["id"]) == 6
    assert first.json()["saved_at"] is not None

    second = await client.put(
        f"/daily/{day}",
        json={"lines": [{"variant_id": alfurqan["id"], "qty": 2, "selling": 65000}], "expenses": []},
        headers=headers,
    )
    assert second.status_code == 200, second.text
    assert await stock_qty(client, headers, product["id"], alfurqan["id"]) == 4
    assert await stock_qty(client, headers, product["id"], oman["id"]) == 6


async def test_daily_expenses_and_net(client, headers):
    _, alfurqan, _ = await make_kanzu(client, headers)
    day = today().isoformat()
    res = await client.put(
        f"/daily/{day}",
        json={
            "lines": [{"variant_id": alfurqan["id"], "qty": 1, "selling": 65000}],
            "expenses": [
                {"name": "Usafirishaji", "amount": 2000},
                {"name": "Bando", "amount": 1000, "mtandao": "Vodacom"},
            ],
        },
        headers=headers,
    )
    assert res.status_code == 200, res.text
    data = res.json()
    assert data["expenses"][1]["mtandao"] == "Vodacom"
    summary = data["summary"]
    assert summary["sales"] == 65000
    assert summary["capital"] == 50000
    assert summary["expenses"] == 3000
    assert summary["net"] == summary["sales"] - summary["capital"] - summary["expenses"]


async def test_home_sold_today(client, headers):
    _, alfurqan, _ = await make_kanzu(client, headers)
    day = today().isoformat()
    await client.post(
        "/receipts",
        json={
            "customer": {"name": "Said Hamad"},
            "items": [{"variant_id": alfurqan["id"], "qty": 2, "price": 65000, "discount": 5000}],
        },
        headers=headers,
    )
    await client.put(
        f"/daily/{day}",
        json={"lines": [{"variant_id": alfurqan["id"], "qty": 1, "selling": 65000}], "expenses": []},
        headers=headers,
    )
    res = await client.get("/home", headers=headers)
    assert res.status_code == 200, res.text
    data = res.json()
    assert data["day"] == day
    assert data["summary"]["sales"] == 185000
    top = data["top"]
    assert len(top) == 1
    assert top[0]["name"] == "Alfurqan Kanzu"
    assert top[0]["qty"] == 3
    assert top[0]["sales"] == 185000
    assert top[0]["profit"] == 35000


async def test_cancel_receipt_returns_stock(client, headers):
    product, alfurqan, _ = await make_kanzu(client, headers)
    receipt = (
        await client.post(
            "/receipts",
            json={
                "customer": {"name": "Said Hamad"},
                "items": [{"variant_id": alfurqan["id"], "qty": 2, "price": 65000, "discount": 0}],
            },
            headers=headers,
        )
    ).json()
    assert await stock_qty(client, headers, product["id"], alfurqan["id"]) == 4

    res = await client.post(f"/receipts/{receipt['id']}/cancel", headers=headers)
    assert res.status_code == 200 and res.json()["ok"] is True
    assert await stock_qty(client, headers, product["id"], alfurqan["id"]) == 6
    assert (await client.get("/receipts", headers=headers)).json()["receipts"] == []
    assert (await client.get(f"/reports/day/{today().isoformat()}", headers=headers)).json()["summary"]["sales"] == 0


async def test_delete_receipt_returns_stock(client, headers):
    """DELETE /receipts/{id} — kufuta mauzo kama stock, jibu {"ok": true}."""
    product, alfurqan, _ = await make_kanzu(client, headers)
    receipt = (
        await client.post(
            "/receipts",
            json={
                "customer": {"name": "Said Hamad"},
                "items": [{"variant_id": alfurqan["id"], "qty": 2, "price": 65000, "discount": 0}],
            },
            headers=headers,
        )
    ).json()
    assert await stock_qty(client, headers, product["id"], alfurqan["id"]) == 4

    res = await client.delete(f"/receipts/{receipt['id']}", headers=headers)
    assert res.status_code == 200 and res.json()["ok"] is True
    assert await stock_qty(client, headers, product["id"], alfurqan["id"]) == 6
    assert (await client.get("/receipts", headers=headers)).json()["receipts"] == []

    again = await client.delete(f"/receipts/{receipt['id']}", headers=headers)
    assert again.status_code == 400 and again.json()["detail"] == "Risiti imekwisha kufutwa"
    missing = await client.delete("/receipts/507f1f77bcf86cd799439011", headers=headers)
    assert missing.status_code == 404


async def test_week_report(client, headers):
    _, alfurqan, _ = await make_kanzu(client, headers)
    await client.post(
        "/receipts",
        json={
            "customer": {"name": "Said Hamad"},
            "items": [{"variant_id": alfurqan["id"], "qty": 2, "price": 65000, "discount": 5000}],
        },
        headers=headers,
    )
    res = await client.get("/reports/week", headers=headers)
    assert res.status_code == 200, res.text
    data = res.json()
    assert data["period"] == "week"
    assert data["summary"]["sales"] == 120000
    assert data["summary"]["net"] == 20000
    assert len(data["bars"]) == 7
    bar = next(b for b in data["bars"] if b["key"] == today().isoformat())
    assert bar["label"] == DAY_SHORT[today().weekday()]
    assert bar["net"] == 20000
    assert data["top"][0]["name"] == "Alfurqan Kanzu"


async def test_month_and_year_rows(client, headers):
    month = (await client.get("/reports/month", headers=headers)).json()
    assert month["period"] == "month"
    assert month["bars"][0]["label"].startswith("1")
    assert month["bars"][0]["key"] == f"{today().year}-{today().month:02d}-01"
    assert "weeks" not in month

    year = (await client.get("/reports/year", headers=headers)).json()
    assert year["period"] == "year"
    assert len(year["bars"]) == 12
    assert year["bars"][today().month - 1]["key"] == f"{today().year}-{today().month:02d}-01"
    assert all(bar["net"] is None for bar in year["bars"][today().month:])


async def test_day_report(client, headers):
    _, alfurqan, _ = await make_kanzu(client, headers)
    day = today().isoformat()
    await client.post(
        "/receipts",
        json={
            "customer": {"name": "Said Hamad"},
            "items": [{"variant_id": alfurqan["id"], "qty": 1, "price": 65000, "discount": 5000}],
        },
        headers=headers,
    )
    home = (await client.get("/home", headers=headers)).json()
    report = (await client.get(f"/reports/day/{day}", headers=headers)).json()
    assert report["summary"] == home["summary"]
    assert report["date"] == day
    assert report["label"].startswith(DAY_NAMES[today().weekday()])
    assert report["products"][0]["name"] == "Alfurqan Kanzu"
    assert report["products"][0]["profit"] == 10000
    assert report["totals"]["qty"] == 1
    assert report["has_next"] is False
    assert "receipts" not in report


async def test_delete_last_variant_deletes_product(client, headers):
    product = (
        await client.post("/products", json={"name": "Kanzu", "has_types": True}, headers=headers)
    ).json()
    variant = (
        await client.post(
            f"/products/{product['id']}/variants",
            json={"name": "Alfurqan Kanzu", "qty": 1, "buying": 50000, "selling": 65000},
            headers=headers,
        )
    ).json()
    res = await client.delete(f"/variants/{variant['id']}", headers=headers)
    assert res.status_code == 204
    assert (await client.get("/products", headers=headers)).json() == []


async def test_add_variant_converts_single_variant_product(client, headers):
    product = (
        await client.post(
            "/products",
            json={"name": "Udi", "has_types": False, "qty": 2, "buying": 10000, "selling": 15000},
            headers=headers,
        )
    ).json()
    res = await client.post(
        f"/products/{product['id']}/variants",
        json={"name": "Udi nyeupe", "qty": 3, "buying": 12000, "selling": 18000},
        headers=headers,
    )
    # Njia ya zamani (/products/{id}/variants) haijabadilishwa — inabaki 201.
    assert res.status_code == 201, res.text
    listed = (await client.get("/products", headers=headers)).json()
    udi = next(p for p in listed if p["id"] == product["id"])
    assert udi["has_types"] is True
    assert [v["name"] for v in udi["variants"]] == ["Udi", "Udi nyeupe"]


async def test_variant_search_matches_word_starts(client, headers):
    product = (
        await client.post("/products", json={"name": "Kanzu", "has_types": True}, headers=headers)
    ).json()
    await client.post(
        f"/products/{product['id']}/variants",
        json={"name": "Abaya nyeusi", "qty": 4, "buying": 20000, "selling": 30000},
        headers=headers,
    )
    found = (await client.get("/variants/search", params={"q": "aba ny"}, headers=headers)).json()
    assert len(found) == 1 and found[0]["name"] == "Abaya nyeusi"
    partial = (await client.get("/variants/search", params={"q": "nyeu"}, headers=headers)).json()
    assert partial[0]["name"] == "Abaya nyeusi"
    none = (await client.get("/variants/search", params={"q": "baya"}, headers=headers)).json()
    assert none == []


async def test_expense_names_returns_list(client, headers):
    await client.put(
        f"/daily/{today().isoformat()}",
        json={"lines": [], "expenses": [{"name": "Bando", "amount": 1000}]},
        headers=headers,
    )
    names = (await client.get("/expenses/names", headers=headers)).json()
    assert isinstance(names, list)
    assert names[0] == "Bando"
    assert "Usafirishaji" in names


async def test_extra_fields_are_preserved(client, headers):
    product = (
        await client.post(
            "/products",
            json={
                "name": "Kanzu",
                "has_types": False,
                "qty": 2,
                "buying": 1000,
                "selling": 2000,
                "supplier": "Dubai",
            },
            headers=headers,
        )
    ).json()
    assert product["supplier"] == "Dubai"
    variant = product["variants"][0]
    receipt = (
        await client.post(
            "/receipts",
            json={
                "customer": {"name": "Said", "note": "mteja wa kudumu"},
                "items": [{"variant_id": variant["id"], "qty": 1, "price": 2000, "discount": 0}],
            },
            headers=headers,
        )
    ).json()
    assert receipt["customer"]["note"] == "mteja wa kudumu"
    saved = (await client.get(f"/receipts/{receipt['id']}", headers=headers)).json()
    assert saved["customer"]["note"] == "mteja wa kudumu"


async def test_validation_error_detail_is_string(client, headers):
    res = await client.post("/products", json={"has_types": False}, headers=headers)
    assert res.status_code == 422
    assert isinstance(res.json()["detail"], str)
    assert res.json()["detail"] == "Jaza jina"


async def test_stock_shortfall_is_recorded(client, headers):
    product, alfurqan, _ = await make_kanzu(client, headers)
    day = today().isoformat()
    res = await client.put(
        f"/daily/{day}",
        json={"lines": [{"variant_id": alfurqan["id"], "qty": 9, "selling": 65000}], "expenses": []},
        headers=headers,
    )
    assert res.status_code == 200, res.text
    assert await stock_qty(client, headers, product["id"], alfurqan["id"]) == 0
    sheet = await db.daily_sheets.find_one({})
    assert sheet is not None
    assert sheet["lines"][0]["qty"] == 9
    assert sheet["lines"][0]["stock_taken"] == 6


async def make_receipt(client, headers, alfurqan, oman=None, day=None, customer="Said Hamad"):
    body = {
        "customer": {"name": customer},
        "items": [{"variant_id": alfurqan, "qty": 2, "price": 65000, "discount": 5000}],
    }
    if oman:
        body["items"].append({"variant_id": oman, "qty": 1, "price": 22000, "discount": 0})
    if day:
        body["date"] = day
    res = await client.post("/receipts", json=body, headers=headers)
    assert res.status_code == 200, res.text
    return res.json()


async def test_edit_receipt_item_qty_and_price(client, headers):
    """PATCH /receipts/{id}/items/{item} — kubadilisha bidhaa kwenye risiti."""
    product, alfurqan, oman = await make_kanzu(client, headers)
    receipt = await make_receipt(client, headers, alfurqan["id"], oman["id"])
    assert await stock_qty(client, headers, product["id"], alfurqan["id"]) == 4

    item_id = receipt["items"][0]["id"]
    res = await client.patch(
        f"/receipts/{receipt['id']}/items/{item_id}",
        json={"qty": 3, "price": 60000},
        headers=headers,
    )
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["items"][0]["id"] == item_id
    assert body["items"][0]["qty"] == 3
    assert body["items"][0]["amount"] == 3 * (60000 - 5000)
    assert body["gross"] == 3 * 60000 + 22000
    assert body["discount"] == 3 * 5000
    assert body["paid"] == body["gross"] - body["discount"]
    assert await stock_qty(client, headers, product["id"], alfurqan["id"]) == 3

    # Kupunguza qty (kwa namba ya nafasi) hurudisha stock.
    less = await client.patch(
        f"/receipts/{receipt['id']}/items/0", json={"qty": 1}, headers=headers
    )
    assert less.status_code == 200, less.text
    assert await stock_qty(client, headers, product["id"], alfurqan["id"]) == 5
    listed = (await client.get("/receipts", headers=headers)).json()
    assert listed["receipts"][0]["paid"] == (60000 - 5000) + 22000

    bad = await client.patch(
        f"/receipts/{receipt['id']}/items/0", json={"qty": 0}, headers=headers
    )
    assert bad.status_code == 422 and bad.json()["detail"] == "Jaza idadi"
    missing = await client.patch(
        f"/receipts/{receipt['id']}/items/9", json={"qty": 1}, headers=headers
    )
    assert missing.status_code == 404


async def test_delete_receipt_item_returns_stock(client, headers):
    """DELETE /receipts/{id}/items/{item} — kufuta bidhaa moja, risiti inabaki."""
    product, alfurqan, oman = await make_kanzu(client, headers)
    receipt = await make_receipt(client, headers, alfurqan["id"], oman["id"])
    assert await stock_qty(client, headers, product["id"], oman["id"]) == 5

    res = await client.delete(
        f"/receipts/{receipt['id']}/items/{receipt['items'][1]['id']}", headers=headers
    )
    assert res.status_code == 200, res.text
    body = res.json()
    assert len(body["items"]) == 1
    assert body["total_qty"] == 2
    assert body["paid"] == 2 * (65000 - 5000)
    assert await stock_qty(client, headers, product["id"], oman["id"]) == 6

    last = await client.delete(f"/receipts/{receipt['id']}/items/0", headers=headers)
    assert last.status_code == 400
    assert last.json()["detail"] == "Bidhaa ya mwisho — futa risiti yote"

    assert (await client.delete(f"/receipts/{receipt['id']}", headers=headers)).status_code == 200
    blocked = await client.patch(
        f"/receipts/{receipt['id']}/items/0", json={"qty": 1}, headers=headers
    )
    assert blocked.status_code == 400
    assert blocked.json()["detail"] == "Risiti imekwisha kufutwa"


async def test_patch_receipt_customer_and_date(client, headers):
    """PATCH /receipts/{id} — kubadilisha mteja au kuhamisha tarehe ya mauzo."""
    _, alfurqan, _ = await make_kanzu(client, headers)
    receipt = await make_receipt(client, headers, alfurqan["id"])
    past = (today() - timedelta(days=2)).isoformat()

    res = await client.patch(
        f"/receipts/{receipt['id']}",
        json={"customer": {"name": "Amina Hassan", "address": "Mwanza"}, "date": past},
        headers=headers,
    )
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["customer"]["name"] == "Amina Hassan"
    assert body["customer"]["address"] == "Mwanza"
    assert body["customer"]["location"] == "Mwanza"
    assert body["date"] == past
    assert (await client.get("/receipts", headers=headers)).json()["count"] == 0
    moved = (await client.get("/receipts", params={"date": past}, headers=headers)).json()
    assert moved["count"] == 1 and moved["total"] == 120000

    future = (today() + timedelta(days=1)).isoformat()
    bad = await client.patch(
        f"/receipts/{receipt['id']}", json={"date": future}, headers=headers
    )
    assert bad.status_code == 400 and bad.json()["detail"] == "Huwezi kuandika siku ijayo"


async def test_home_can_show_past_date(client, headers):
    """GET /home?date= — home page iweze ku-switch tarehe kama ukurasa wa mauzo."""
    _, alfurqan, _ = await make_kanzu(client, headers)
    past = (today() - timedelta(days=3)).isoformat()
    await make_receipt(client, headers, alfurqan["id"], day=past)

    res = await client.get("/home", params={"date": past}, headers=headers)
    assert res.status_code == 200, res.text
    data = res.json()
    assert data["day"] == past and data["date"] == past
    assert data["today"] == today().isoformat()
    assert data["summary"]["sales"] == 120000
    assert data["top"][0]["name"] == "Alfurqan Kanzu"
    assert data["top"][0]["qty"] == 2

    empty = (
        await client.get(
            "/home", params={"date": (today() - timedelta(days=1)).isoformat()}, headers=headers
        )
    ).json()
    assert empty["summary"]["sales"] == 0 and empty["top"] == []

    latest = (await client.get("/home", headers=headers)).json()
    assert latest["day"] == past

    bad = await client.get("/home", params={"date": "31-12-2026"}, headers=headers)
    assert bad.status_code == 422 and bad.json()["detail"] == "Tarehe si sahihi"
