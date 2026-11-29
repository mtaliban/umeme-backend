"""Thibitisha mkataba wa API dhidi ya /openapi.json ya server halisi.

Inalinganisha majina ya fields yanayosomwa na app na yaliyo kwenye OpenAPI,
pamoja na uwepo wa njia (paths), mbinu (methods) na aina za majibu (200).

Matumizi:
    python scripts/verify_app_brief.py [base_url]
"""
from __future__ import annotations

import json
import sys
import urllib.request

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://13.60.24.131"


def load_spec() -> dict:
    with urllib.request.urlopen(f"{BASE}/openapi.json", timeout=30) as r:
        return json.load(r)


def resolve(spec: dict, node: dict) -> dict:
    """Fungua $ref moja hadi kwenye schema halisi."""
    seen = 0
    while "$ref" in node and seen < 10:
        name = node["$ref"].rsplit("/", 1)[-1]
        node = spec["components"]["schemas"][name]
        seen += 1
    return node


def props(spec: dict, schema: dict) -> set[str]:
    schema = resolve(spec, schema or {})
    if "properties" in schema:
        return set(schema["properties"])
    for key in ("anyOf", "oneOf", "allOf"):
        for part in schema.get(key, []):
            part = resolve(spec, part)
            if "properties" in part:
                return set(part["properties"])
    return set()


def items_schema(spec: dict, schema: dict) -> dict:
    schema = resolve(spec, schema or {})
    if "$ref" in schema.get("items", {}):
        return resolve(spec, schema["items"])
    for key in ("anyOf", "oneOf", "allOf"):
        for part in schema.get(key, []):
            part = resolve(spec, part)
            if part.get("type") == "array":
                return resolve(spec, part.get("items", {}))
    return {}


def ok_response(spec: dict, path: str, method: str) -> dict:
    return spec["paths"][path][method]["responses"]["200"].get("content", {}).get(
        "application/json", {}
    ).get("schema", {})


fails: list[str] = []
passes: list[str] = []


def check(label: str, cond: bool, detail: str = "") -> None:
    if cond:
        passes.append(label)
    else:
        fails.append(f"{label}{(' — ' + detail) if detail else ''}")


def main() -> int:
    spec = load_spec()

    # ---- njia zinazotumika (na zile za zamani) ----
    required_paths = {
        "GET /health": ("/health", "get"),
        "GET /me": ("/me", "get"),
        "GET /home": ("/home", "get"),
        "POST /auth/pin": ("/auth/pin", "post"),
        "PUT /auth/pin": ("/auth/pin", "put"),
        "POST /auth/logout": ("/auth/logout", "post"),
        "GET /stock": ("/stock", "get"),
        "POST /stock/products": ("/stock/products", "post"),
        "GET /stock/products/{product_id}": ("/stock/products/{product_id}", "get"),
        "POST /stock/products/{product_id}/variants": ("/stock/products/{product_id}/variants", "post"),
        "PATCH /stock/variants/{variant_id}": ("/stock/variants/{variant_id}", "patch"),
        "DELETE /stock/variants/{variant_id}": ("/stock/variants/{variant_id}", "delete"),
        "DELETE /stock/products/{product_id}": ("/stock/products/{product_id}", "delete"),
        "GET /daily/calendar": ("/daily/calendar", "get"),
        "GET /daily/{date}": ("/daily/{date}", "get"),
        "POST /daily/{date}/lines": ("/daily/{date}/lines", "post"),
        "PATCH /daily/{date}/lines/{line_id}": ("/daily/{date}/lines/{line_id}", "patch"),
        "POST /daily/{date}/expenses": ("/daily/{date}/expenses", "post"),
        "PATCH /daily/{date}/expenses/{expense_id}": ("/daily/{date}/expenses/{expense_id}", "patch"),
        "POST /daily/{date}/close": ("/daily/{date}/close", "post"),
        "POST /daily/{date}/reopen": ("/daily/{date}/reopen", "post"),
        "POST /daily/{date}/scan": ("/daily/{date}/scan", "post"),
        "GET /daily/history": ("/daily/history", "get"),
        "GET /products/search-list": ("/products/search-list", "get"),
        "GET /receipts": ("/receipts", "get"),
        "POST /receipts": ("/receipts", "post"),
        "GET /receipts/{receipt_id}": ("/receipts/{receipt_id}", "get"),
        "GET /receipts/history": ("/receipts/history", "get"),
        "PATCH /receipts/{receipt_id}": ("/receipts/{receipt_id}", "patch"),
        "DELETE /receipts/{receipt_id}": ("/receipts/{receipt_id}", "delete"),
        "PATCH /receipts/{receipt_id}/items/{item_id}": ("/receipts/{receipt_id}/items/{item_id}", "patch"),
        "DELETE /receipts/{receipt_id}/items/{item_id}": ("/receipts/{receipt_id}/items/{item_id}", "delete"),
        "GET /reports/day/{date}": ("/reports/day/{date}", "get"),
        "GET /reports/week": ("/reports/week", "get"),
        "GET /reports/month": ("/reports/month", "get"),
        "GET /reports/year": ("/reports/year", "get"),
        "GET/POST /products (zamani)": ("/products", "get"),
        "PATCH/DELETE /products/{id} (zamani)": ("/products/{product_id}", "patch"),
        "POST /products/{id}/variants (zamani)": ("/products/{product_id}/variants", "post"),
        "PATCH/DELETE /variants/{id} (zamani)": ("/variants/{variant_id}", "patch"),
        "GET /expenses/names (zamani)": ("/expenses/names", "get"),
        "POST /devices (zamani)": ("/devices", "post"),
        "DELETE /devices/{token} (zamani)": ("/devices/{token}", "delete"),
        "POST /receipts/{id}/cancel (zamani)": ("/receipts/{receipt_id}/cancel", "post"),
        "PUT /daily/{date} (zamani)": ("/daily/{date}", "put"),
    }
    for label, (path, method) in required_paths.items():
        check(f"path {label}", path in spec["paths"] and method in spec["paths"][path])

    # /daily/calendar lazima iwe imesajiliwa KABLA ya /daily/{date}
    order = list(spec["paths"])
    check(
        "/daily/calendar kabla ya /daily/{date}",
        order.index("/daily/calendar") < order.index("/daily/{date}"),
    )

    # ---- fields za majibu ----
    me = props(spec, ok_response(spec, "/me", "get"))
    check("MeOut.name", "name" in me, str(me))
    check(
        "MeOut nyingine",
        {"phone", "email", "signature_name"} <= me,
        str({"phone", "email", "signature_name"} - me),
    )

    home = props(spec, ok_response(spec, "/home", "get"))
    check("HomeOut.day", "day" in home, str(home))
    check("HomeOut.summary/top/expenses", {"summary", "top", "expenses"} <= home, str(home))
    check("HomeOut.date/today (kuswitch tarehe)", {"date", "today"} <= home, str(home))
    home_params = {
        p["name"] for p in spec["paths"]["/home"]["get"].get("parameters", [])
    }
    check("GET /home ina ?date=", "date" in home_params, str(home_params))
    home_schema = spec["components"]["schemas"][
        spec["paths"]["/home"]["get"]["responses"]["200"]["content"]["application/json"]["schema"]["$ref"].rsplit("/", 1)[-1]
    ]
    home_top = props(spec, items_schema(spec, home_schema["properties"]["top"]))
    check(
        "HomeOut.top[] fields",
        {"name", "qty", "selling", "sales", "capital", "profit", "out_of_stock"} <= home_top,
        str(home_top),
    )

    login = props(spec, ok_response(spec, "/auth/pin", "post"))
    check("POST /auth/pin → token+shop", {"token", "shop"} <= login, str(login))

    day = props(spec, ok_response(spec, "/daily/{date}", "get"))
    check(
        "DaySheet fields",
        {"date", "lines", "receipt_lines", "expenses", "saved_at", "summary"} <= day,
        str(day),
    )
    day_schema = spec["components"]["schemas"][
        spec["paths"]["/daily/{date}"]["get"]["responses"]["200"]["content"]["application/json"]["schema"]["$ref"].rsplit("/", 1)[-1]
    ]
    line = props(spec, items_schema(spec, day_schema["properties"]["lines"]))
    check(
        "Line fields",
        {"id", "variant_id", "name", "qty", "selling", "buying", "stock_selling"} <= line,
        str(line),
    )
    check("Line.receipt_no/receipt_id", {"receipt_no", "receipt_id"} <= line, str(line))
    expense = props(spec, items_schema(spec, day_schema["properties"]["expenses"]))
    check("Expense fields", {"id", "name", "amount"} <= expense, str(expense))
    summary = props(spec, day_schema["properties"]["summary"])
    check(
        "DaySheet.summary",
        {"sales", "capital", "expenses", "product_profit", "net"} <= summary,
        str(summary),
    )

    cal = props(spec, ok_response(spec, "/daily/calendar", "get"))
    check(
        "CalendarOut fields",
        {"month", "label", "today", "days", "has_prev", "has_next"} <= cal,
        str(cal),
    )

    hist = props(spec, ok_response(spec, "/daily/history", "get"))
    check("HistoryOut.months/next_before", {"months", "next_before"} <= hist, str(hist))

    search = items_schema(spec, ok_response(spec, "/products/search-list", "get"))
    search_p = props(spec, search)
    check(
        "SearchVariant fields",
        {"id", "variant_id", "product_id", "product_name", "name", "qty", "buying", "selling"}
        <= search_p,
        str(search_p),
    )

    stock = props(spec, ok_response(spec, "/stock", "get"))
    check("StockOut fields", {"summary", "products"} <= stock, str(stock))

    detail = props(spec, ok_response(spec, "/stock/products", "post"))
    check(
        "POST /stock/products → ProductDetail",
        {"id", "name", "has_variants", "summary", "variants"} <= detail,
        str(detail),
    )
    pd = spec["components"]["schemas"][
        spec["paths"]["/stock/products"]["post"]["responses"]["200"]["content"]["application/json"]["schema"]["$ref"].rsplit("/", 1)[-1]
    ]
    pd_summary = props(spec, pd["properties"]["summary"])
    check(
        "ProductDetail.summary",
        {"qty", "capital", "profit_if_sold"} <= pd_summary,
        str(pd_summary),
    )
    pv = props(spec, items_schema(spec, pd["properties"]["variants"]))
    check(
        "ProductDetail.variants[]",
        {"id", "name", "qty", "buying", "selling"} <= pv,
        str(pv),
    )

    rl = props(spec, ok_response(spec, "/receipts", "get"))
    check("ReceiptListOut fields", {"date", "receipts", "count", "total", "next_number"} <= rl, str(rl))
    rl_schema = spec["components"]["schemas"][
        spec["paths"]["/receipts"]["get"]["responses"]["200"]["content"]["application/json"]["schema"]["$ref"].rsplit("/", 1)[-1]
    ]
    rl_row = props(spec, items_schema(spec, rl_schema["properties"]["receipts"]))
    check(
        "ReceiptListOut.receipts[]",
        {"id", "number", "customer", "time", "paid"} <= rl_row,
        str(rl_row),
    )
    rl_row_schema = items_schema(spec, rl_schema["properties"]["receipts"])
    rl_customer = resolve(spec, rl_row_schema["properties"]["customer"])
    check(
        "Orodha: customer ni STRING",
        rl_customer.get("type") == "string"
        or any(resolve(spec, p).get("type") == "string" for p in rl_customer.get("anyOf", [])),
        str(rl_customer),
    )

    rc = props(spec, ok_response(spec, "/receipts/{receipt_id}", "get"))
    check(
        "Receipt fields",
        {"id", "number", "date", "time", "customer", "items", "shop"} <= rc,
        str(rc),
    )
    rc_schema = spec["components"]["schemas"][
        spec["paths"]["/receipts/{receipt_id}"]["get"]["responses"]["200"]["content"]["application/json"]["schema"]["$ref"].rsplit("/", 1)[-1]
    ]
    rc_item = props(spec, items_schema(spec, rc_schema["properties"]["items"]))
    check(
        "Receipt.items[] fields",
        {"id", "name", "category", "qty", "price", "discount", "amount"} <= rc_item,
        str(rc_item),
    )
    check(
        "Receipt.items[] HAINA variant_id/buying",
        not ({"variant_id", "buying"} & rc_item),
        str({"variant_id", "buying"} & rc_item),
    )
    rc_cust = props(spec, rc_schema["properties"]["customer"])
    check(
        "Receipt.customer fields",
        {"name", "phone", "address", "location"} <= rc_cust,
        str(rc_cust),
    )
    rc_shop = props(spec, rc_schema["properties"]["shop"])
    check(
        "Receipt.shop fields",
        {"name", "phone", "email", "signature_name"} <= rc_shop,
        str(rc_shop),
    )

    rh = props(spec, ok_response(spec, "/receipts/history", "get"))
    check("ReceiptHistoryOut fields", {"days", "next_before"} <= rh, str(rh))

    dr = props(spec, ok_response(spec, "/reports/day/{date}", "get"))
    check(
        "DayReport fields",
        {"period", "date", "label", "short_label", "has_prev", "has_next", "summary", "expenses", "products", "totals"}
        <= dr,
        str(dr),
    )
    wr = props(spec, ok_response(spec, "/reports/week", "get"))
    check(
        "WeekReport fields",
        {"period", "start", "end", "label", "short_label", "has_prev", "has_next", "summary", "bars", "top", "low", "unsold", "expense_list"}
        <= wr,
        str(wr),
    )
    mr = props(spec, ok_response(spec, "/reports/month", "get"))
    check(
        "MonthReport fields",
        {"period", "start", "end", "label", "short_label", "has_prev", "has_next", "summary", "bars", "top", "low", "unsold", "expense_groups"}
        <= mr,
        str(mr),
    )
    yr = props(spec, ok_response(spec, "/reports/year", "get"))
    check(
        "YearReport fields",
        {"period", "start", "end", "label", "bars"} <= yr,
        str(yr),
    )

    receipt_codes = spec["paths"]["/receipts"]["post"]["responses"]
    check(
        "POST /receipts → 200 (si 201)",
        "200" in receipt_codes and "201" not in receipt_codes,
        str(list(receipt_codes)),
    )
    cancel = props(spec, ok_response(spec, "/receipts/{receipt_id}/cancel", "post"))
    check("POST /receipts/{id}/cancel → {ok}", cancel == {"ok"}, str(cancel))

    # ---- miili ya maombi ----
    def body_props(path: str, method: str) -> set[str]:
        ref = spec["paths"][path][method].get("requestBody", {}).get("content", {}).get(
            "application/json", {}
        ).get("schema", {})
        return props(spec, ref)

    check(
        "POST /stock/products body",
        {"name", "has_variants", "qty", "buying", "selling"} <= body_props("/stock/products", "post"),
        str(body_props("/stock/products", "post")),
    )
    check(
        "POST /daily/{date}/lines body",
        {"variant_id", "name", "qty", "selling", "buying", "client_id"}
        <= body_props("/daily/{date}/lines", "post"),
        str(body_props("/daily/{date}/lines", "post")),
    )
    check(
        "PATCH /stock/variants body",
        {"qty", "buying", "selling"} <= body_props("/stock/variants/{variant_id}", "patch"),
        str(body_props("/stock/variants/{variant_id}", "patch")),
    )

    # ---- ripoti ----
    print(f"PASS {len(passes)} / {len(passes) + len(fails)}")
    if fails:
        print("\nFAILED:")
        for f in fails:
            print(" -", f)
        return 1
    print("Zote zimepita.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
