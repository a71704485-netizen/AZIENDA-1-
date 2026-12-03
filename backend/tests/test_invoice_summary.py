import asyncio

import pytest
from fastapi import HTTPException

import server


def matches(record, query):
    for key, expected in query.items():
        if key == "$and":
            if not all(matches(record, clause) for clause in expected):
                return False
            continue
        if key == "$or":
            if not any(matches(record, clause) for clause in expected):
                return False
            continue
        value = record.get(key)
        if isinstance(expected, dict):
            if "$in" in expected and value not in expected["$in"]:
                return False
            if "$ne" in expected and value == expected["$ne"]:
                return False
            if "$nin" in expected and value in expected["$nin"]:
                return False
            try:
                if "$gte" in expected and (value is None or value < expected["$gte"]):
                    return False
                if "$lt" in expected and (value is None or value >= expected["$lt"]):
                    return False
                if "$lte" in expected and (value is None or value > expected["$lte"]):
                    return False
            except TypeError:
                return False
        elif value != expected:
            return False
    return True


class InvoiceCursor:
    def __init__(self, records):
        self.records = records

    def sort(self, fields, direction=None):
        if isinstance(fields, str):
            fields = [(fields, direction or 1)]
        for field, direction in reversed(fields):
            self.records.sort(
                key=lambda record: record.get(field) or "",
                reverse=direction < 0,
            )
        return self

    async def to_list(self, _length):
        return self.records


class InvoiceCollection:
    def __init__(self, records):
        self.records = records

    def find(self, query, _projection=None):
        return InvoiceCursor([
            record for record in self.records if matches(record, query)
        ])


class InvoiceDatabase:
    def __init__(self, records):
        self.invoices = InvoiceCollection(records)

    def __getitem__(self, name):
        return getattr(self, name)


class InvoiceClient:
    def __init__(self, database):
        self.database = database

    def __getitem__(self, _name):
        return self.database


def test_invoice_summary_includes_full_inclusive_range_and_is_company_scoped(monkeypatch):
    company_ids = [
        "superiqfoam",
        "iqfoam-manufactoring",
        "iqfoam-whole-sallers",
        "imraan-plastics",
    ]
    records = [
        {
            "id": f"invoice-{company_id}",
            "company_id": company_id,
            "invoice_type": "standard",
            "date": "2026-12-01",
            "number": f"INV-{index}",
            "customer_name": company_id,
            "total": 100 + index,
            "status": "issued",
        }
        for index, company_id in enumerate(company_ids)
    ]
    records.extend(
        {
            "id": f"extra-{index}",
            "company_id": "superiqfoam",
            "invoice_type": "standard",
            "date": "2026-11-01",
            "number": f"EXTRA-{index}",
            "total": 1,
            "status": "issued",
        }
        for index in range(55)
    )
    records.extend([
        {
            "id": "outside-range", "company_id": "superiqfoam",
            "invoice_type": "standard", "date": "2026-12-02",
            "total": 900, "status": "issued",
        },
        {
            "id": "draft", "company_id": "superiqfoam",
            "invoice_type": "standard", "date": "2026-11-15",
            "total": 900, "status": "draft",
        },
        {
            "id": "void", "company_id": "superiqfoam",
            "invoice_type": "standard", "date": "2026-11-15",
            "total": 900, "status": "void",
        },
        {
            "id": "archived", "company_id": "superiqfoam",
            "invoice_type": "standard", "date": "2026-11-15",
            "total": 900, "status": "issued", "archived": True,
        },
        {
            "id": "express", "company_id": "superiqfoam",
            "invoice_type": "express", "date": "2026-11-15",
            "total": 900, "status": "issued",
        },
    ])
    database = InvoiceDatabase(records)
    monkeypatch.setattr(
        server,
        "db",
        server.ScopedDatabase(InvoiceClient(database), database),
    )

    for index, company_id in enumerate(company_ids):
        company_context = server.active_company_id.set(company_id)
        try:
            result = asyncio.run(server.get_invoice_summary(
                start_date="2026-11-01",
                end_date="2026-12-01",
                user={"_active_company_id": company_id},
            ))
        finally:
            server.active_company_id.reset(company_context)

        assert result["currency"] == "ZAR"
        assert result["status"] == "complete"
        assert result["total_value"] == (155 + index if company_id == "superiqfoam" else 100 + index)
        assert result["invoice_count"] == (56 if company_id == "superiqfoam" else 1)
        assert all(invoice["id"].startswith("invoice-") or invoice["id"].startswith("extra-")
                   for invoice in result["invoices"])
        if company_id != "superiqfoam":
            assert [invoice["id"] for invoice in result["invoices"]] == [
                f"invoice-{company_id}",
            ]


def test_invoice_summary_marks_missing_totals_incomplete(monkeypatch):
    database = InvoiceDatabase([
        {
            "id": "valid", "company_id": "superiqfoam",
            "date": "2026-11-01", "total": 100, "status": "issued",
        },
        {
            "id": "missing", "company_id": "superiqfoam",
            "date": "2026-11-30", "status": "issued",
        },
    ])
    monkeypatch.setattr(
        server,
        "db",
        server.ScopedDatabase(InvoiceClient(database), database),
    )
    company_context = server.active_company_id.set("superiqfoam")
    try:
        result = asyncio.run(server.get_invoice_summary(
            start_date="2026-11-01",
            end_date="2026-11-30",
            user={},
        ))
    finally:
        server.active_company_id.reset(company_context)

    assert result["status"] == "incomplete"
    assert result["total_value"] is None
    assert result["missing_total_count"] == 1
    assert result["invoices"][1]["total"] is None


def test_invoice_summary_keeps_express_invoices_separate_and_reports_real_zero(monkeypatch):
    database = InvoiceDatabase([
        {
            "id": "standard", "company_id": "superiqfoam",
            "invoice_type": "standard", "date": "2026-11-01",
            "total": 25, "status": "issued",
        },
        {
            "id": "express", "company_id": "superiqfoam",
            "invoice_type": "express", "date": "2026-11-01",
            "total": 50, "status": "issued",
        },
    ])
    monkeypatch.setattr(
        server,
        "db",
        server.ScopedDatabase(InvoiceClient(database), database),
    )
    company_context = server.active_company_id.set("superiqfoam")
    try:
        express_result = asyncio.run(server.get_invoice_summary(
            start_date="2026-11-01",
            end_date="2026-11-30",
            express=True,
            user={},
        ))
        empty_result = asyncio.run(server.get_invoice_summary(
            start_date="2026-12-01",
            end_date="2026-12-31",
            user={},
        ))
    finally:
        server.active_company_id.reset(company_context)

    assert [invoice["id"] for invoice in express_result["invoices"]] == ["express"]
    assert express_result["total_value"] == 50
    assert empty_result["status"] == "complete"
    assert empty_result["invoice_count"] == 0
    assert empty_result["total_value"] == 0


def test_daily_invoice_items_group_issued_quantities_and_exclude_inactive_invoices(monkeypatch):
    database = InvoiceDatabase([
        {
            "id": "standard-1", "company_id": "superiqfoam",
            "invoice_type": "standard", "date": "2026-12-03", "status": "issued",
            "items": [
                {"qty": 2, "description": "Foam product", "category": "Standard", "size": "100x200"},
                {"qty": 3, "description": "Foam product", "category": "Standard", "size": "100x200"},
                {"qty": 1, "category": "Candy", "size": "760"},
                {"qty": 10, "description": "Opening balance"},
            ],
        },
        {
            "id": "standard-2", "company_id": "superiqfoam",
            "invoice_type": "standard", "date": "2026-12-03", "status": "paid",
            "items": [{"qty": 1.5, "description": "Foam product", "category": "Standard", "size": "100x200"}],
        },
        {
            "id": "draft", "company_id": "superiqfoam",
            "invoice_type": "standard", "date": "2026-12-03", "status": "draft",
            "items": [{"qty": 20, "category": "Draft", "size": "1"}],
        },
        {
            "id": "void", "company_id": "superiqfoam",
            "invoice_type": "standard", "date": "2026-12-03", "status": "void",
            "items": [{"qty": 20, "category": "Void", "size": "1"}],
        },
        {
            "id": "archived", "company_id": "superiqfoam",
            "invoice_type": "standard", "date": "2026-12-03", "status": "issued", "archived": True,
            "items": [{"qty": 20, "category": "Archived", "size": "1"}],
        },
        {
            "id": "yesterday", "company_id": "superiqfoam",
            "invoice_type": "standard", "date": "2026-12-02", "status": "issued",
            "items": [{"qty": 20, "category": "Yesterday", "size": "1"}],
        },
        {
            "id": "express", "company_id": "superiqfoam",
            "invoice_type": "express", "date": "2026-12-03", "status": "issued",
            "items": [{"qty": 7, "category": "Express", "size": "2"}],
        },
    ])
    monkeypatch.setattr(
        server,
        "db",
        server.ScopedDatabase(InvoiceClient(database), database),
    )
    company_context = server.active_company_id.set("superiqfoam")
    try:
        standard = asyncio.run(server.get_daily_invoice_items(
            report_date="2026-12-03",
            user={},
        ))
        express = asyncio.run(server.get_daily_invoice_items(
            report_date="2026-12-03",
            express=True,
            user={},
        ))
    finally:
        server.active_company_id.reset(company_context)

    assert standard["total_quantity"] == 7.5
    assert standard["items"] == [
        {"product": "Candy", "category": "Candy", "size": "760", "quantity": 1},
        {"product": "Foam product", "category": "Standard", "size": "100x200", "quantity": 6.5},
    ]
    assert express["total_quantity"] == 7
    assert express["items"] == [
        {"product": "Express", "category": "Express", "size": "2", "quantity": 7},
    ]


@pytest.mark.parametrize(
    ("start_date", "end_date"),
    [
        ("2026-02-30", "2026-03-01"),
        ("2026-11-02", "2026-11-01"),
        ("2026-11-01T00:00:00", "2026-11-30"),
    ],
)
def test_invoice_summary_rejects_invalid_date_ranges(start_date, end_date):
    with pytest.raises(HTTPException) as error:
        server.invoice_summary_period(start_date, end_date)

    assert error.value.status_code == 422
