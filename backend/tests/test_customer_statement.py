import asyncio
from datetime import date, datetime, timezone

import pytest
from fastapi import HTTPException

import server
from customer_statement import build_statement, resolve_period

CUSTOMER = {"id": "c1", "name": "Acme", "client_number": "A-1", "other_balance": 0}


def invoice(iid, number, day, total, paid=0, **extra):
    return {
        "id": iid, "number": number, "date": day, "total": total, "amount_paid": paid,
        "status": "issued", "created_at": f"{day}T08:00:00+00:00",
        "items": [{"qty": 2, "category": "Simple", "size": "760x50"}], **extra,
    }


def payment(pid, day, amount, invoice_id=None, number=None, **extra):
    return {
        "id": pid, "date": day, "amount": amount, "method": "Cash", "invoice_id": invoice_id,
        "invoice_number": number, "created_at": f"{day}T10:00:00+00:00", **extra,
    }


def statement(invoices, payments, start, end, customer=CUSTOMER):
    return build_statement(customer, invoices, payments, date.fromisoformat(start), date.fromisoformat(end))


def test_period_presets():
    today = date(2026, 5, 17)
    assert resolve_period("this_month", today) == (date(2026, 5, 1), today)
    assert resolve_period("previous_month", today) == (date(2026, 4, 1), date(2026, 4, 30))
    assert resolve_period("last_3_months", today) == (date(2026, 3, 1), today)
    assert resolve_period("last_6_months", today) == (date(2025, 12, 1), today)
    assert resolve_period("this_year", today) == (date(2026, 1, 1), today)
    assert resolve_period("previous_month", date(2026, 1, 9)) == (date(2025, 12, 1), date(2025, 12, 31))
    assert resolve_period("custom", today, "2026-02-01", "2026-02-10") == (date(2026, 2, 1), date(2026, 2, 10))
    for bad in (("custom", None, None), ("custom", "2026-03-01", "2026-02-01"), ("custom", "x", "y")):
        with pytest.raises(ValueError):
            resolve_period(bad[0], today, bad[1], bad[2])


def test_multiple_invoices_partial_payment_and_opening_balance():
    invoices = [
        invoice("i1", "INV-1", "2026-01-10", 1000, 400),
        invoice("i2", "INV-2", "2026-02-05", 500, 0),
        invoice("i3", "INV-3", "2026-02-20", 250.5, 0),
    ]
    payments = [payment("p1", "2026-01-20", 400, "i1", "INV-1")]
    result = statement(invoices, payments, "2026-02-01", "2026-02-28")
    assert result["summary"] == {
        "opening_balance": 600.0, "total_invoices": 750.5, "total_payments": 0.0,
        "closing_balance": 1350.5, "other_balance": 0,
    }
    assert [(t["reference"], t["debit"], t["balance"]) for t in result["transactions"]] == [
        ("INV-2", 500.0, 1100.0), ("INV-3", 250.5, 1350.5),
    ]
    assert result["warnings"] == []


def test_partial_payment_inside_period_is_counted_once():
    invoices = [invoice("i1", "INV-1", "2026-03-02", 1000, 300)]
    payments = [payment("p1", "2026-03-05", 300, "i1", "INV-1")]
    result = statement(invoices, payments, "2026-03-01", "2026-03-31")
    assert result["summary"]["total_payments"] == 300.0
    assert result["summary"]["closing_balance"] == 700.0
    assert [t["type"] for t in result["transactions"]] == ["Invoice", "Payment"]
    assert result["transactions"][-1]["credit"] == 300.0


def test_zero_balance_and_no_transactions():
    paid = statement(
        [invoice("i1", "INV-1", "2026-03-02", 100, 100)],
        [payment("p1", "2026-03-03", 100, "i1", "INV-1")],
        "2026-03-01", "2026-03-31",
    )
    assert paid["summary"]["closing_balance"] == 0.0
    empty = statement([], [], "2026-03-01", "2026-03-31")
    assert empty["transactions"] == []
    assert empty["summary"]["opening_balance"] == empty["summary"]["closing_balance"] == 0.0


def test_excludes_void_draft_archived_reversed_and_other_balance_records():
    invoices = [
        invoice("ok", "INV-1", "2026-03-02", 100, 0),
        {**invoice("v", "INV-2", "2026-03-02", 999), "status": "void"},
        {**invoice("d", "", "2026-03-02", 999), "status": "draft"},
        {**invoice("a", "INV-4", "2026-03-02", 999), "archived": True},
    ]
    payments = [
        payment("p-void", "2026-03-03", 999, "v", "INV-2"),
        payment("p-rev", "2026-03-03", 50, "ok", "INV-1", reversed=True),
        payment("p-ob", "2026-03-03", 70, None, None, other_balance_payment=True),
        payment("p-arch", "2026-03-03", 80, "ok", "INV-1", archived=True),
    ]
    result = statement(invoices, payments, "2026-03-01", "2026-03-31")
    assert result["summary"]["closing_balance"] == 100.0
    assert len(result["transactions"]) == 1


def test_advance_payment_is_credit_and_its_allocation_is_not_counted_twice():
    invoices = [invoice("i1", "INV-1", "2026-03-02", 500, 200)]
    payments = [
        payment("adv", "2026-03-01", 300, advance_payment=True, available_amount=100),
        payment("alloc", "2026-03-04", 200, "i1", "INV-1", advance_allocation=True, advance_payment_id="adv"),
    ]
    result = statement(invoices, payments, "2026-03-01", "2026-03-31")
    assert result["summary"]["total_payments"] == 300.0
    assert result["summary"]["closing_balance"] == 200.0
    assert result["warnings"] == []


def test_opening_balance_invoice_and_same_day_ordering():
    invoices = [
        invoice("ob", "INV-0", "2026-01-01", 800, 0, opening_balance=True),
        invoice("i1", "INV-1", "2026-03-02", 100, 100),
    ]
    payments = [payment("p1", "2026-03-02", 100, "i1", "INV-1")]
    result = statement(invoices, payments, "2026-03-01", "2026-03-31")
    assert result["summary"]["opening_balance"] == 800.0
    assert [t["type"] for t in result["transactions"]] == ["Invoice", "Payment"]
    assert [t["balance"] for t in result["transactions"]] == [900.0, 800.0]
    before = statement(invoices, payments, "2026-01-01", "2026-01-31")
    assert before["transactions"][0]["type"] == "Opening Balance"
    assert before["summary"]["closing_balance"] == 800.0


def test_datetime_payment_dates_and_mismatch_warning():
    invoices = [invoice("i1", "INV-1", "2026-03-02", 100, 60)]
    payments = [payment("p1", datetime(2026, 3, 3, 12, tzinfo=timezone.utc), 40, "i1", "INV-1")]
    result = statement(invoices, payments, "2026-03-01", "2026-03-31")
    assert result["transactions"][1]["date"] == "2026-03-03"
    assert "INV-1" in result["warnings"][0]


def test_statement_does_not_mutate_inputs():
    invoices = [invoice("i1", "INV-1", "2026-03-02", 100, 0)]
    payments = [payment("p1", "2026-03-03", 40, "i1", "INV-1")]
    before = (repr(invoices), repr(payments), repr(CUSTOMER))
    statement(invoices, payments, "2026-03-01", "2026-03-31")
    assert (repr(invoices), repr(payments), repr(CUSTOMER)) == before


class Cursor:
    def __init__(self, docs):
        self.docs = docs

    async def to_list(self, _length):
        return [dict(doc) for doc in self.docs]


class Collection:
    """Mimics the tenant wrapper: only the active company's documents are visible."""

    def __init__(self, docs, company, writes):
        self.docs, self.company, self.writes = docs, company, writes

    def _visible(self):
        return [d for d in self.docs if d["company_id"] == self.company]

    async def find_one(self, query, projection=None):
        return next((dict(d) for d in self._visible() if d.get("id") == query.get("id")), None)

    def find(self, query, projection=None):
        docs = self._visible()
        if "customer_id" in query:
            docs = [d for d in docs if d.get("customer_id") == query["customer_id"]]
        elif "$or" in query:
            ids = set(query["$or"][1]["invoice_id"]["$in"])
            docs = [
                d for d in docs
                if d.get("customer_id") == query["$or"][0]["customer_id"] or d.get("invoice_id") in ids
            ]
        return Cursor(docs)

    def __getattr__(self, name):
        if name in {"insert_one", "update_one", "update_many", "delete_one", "delete_many"}:
            async def write(*args, **kwargs):
                self.writes.append(name)
            return write
        raise AttributeError(name)


def fake_db(company, writes):
    data = {
        "customers": [
            {"id": "c1", "company_id": "A", "name": "Acme A"},
            {"id": "c2", "company_id": "B", "name": "Acme B"},
        ],
        "invoices": [
            {**invoice("i1", "INV-A", "2026-03-02", 100), "customer_id": "c1", "company_id": "A"},
            {**invoice("i2", "INV-B", "2026-03-02", 777), "customer_id": "c2", "company_id": "B"},
        ],
        "payments": [
            {**payment("p1", "2026-03-03", 30, "i1", "INV-A"), "customer_id": "c1", "company_id": "A"},
        ],
        "settings": [{"id": "singleton", "company_id": "A", "company_name": "Company A"}],
    }

    class DB:
        pass

    db = DB()
    for name, docs in data.items():
        setattr(db, name, Collection(docs, company, writes))
    return db


def call_statement(monkeypatch, company, cid, writes):
    monkeypatch.setattr(server, "db", fake_db(company, writes))
    return asyncio.run(server.customer_statement(
        cid, period="custom", start_date="2026-03-01", end_date="2026-03-31", user={},
    ))


def test_endpoint_returns_company_details_and_is_read_only(monkeypatch):
    writes = []
    result = call_statement(monkeypatch, "A", "c1", writes)
    assert result["company"]["name"] == "Company A"
    assert result["summary"]["closing_balance"] == 70.0
    assert result["period"]["start_date"] == "2026-03-01"
    assert writes == []


def test_endpoint_hides_other_company_customers(monkeypatch):
    with pytest.raises(HTTPException) as error:
        call_statement(monkeypatch, "A", "c2", [])
    assert error.value.status_code == 404
    with pytest.raises(HTTPException) as error:
        call_statement(monkeypatch, "B", "c1", [])
    assert error.value.status_code == 404


def test_endpoint_rejects_invalid_period(monkeypatch):
    monkeypatch.setattr(server, "db", fake_db("A", []))
    with pytest.raises(HTTPException) as error:
        asyncio.run(server.customer_statement(
            "c1", period="custom", start_date="2026-04-01", end_date="2026-03-01", user={},
        ))
    assert error.value.status_code == 400
