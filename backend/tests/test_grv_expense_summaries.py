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
            if "$ne" in expected and value == expected["$ne"]:
                return False
            if "$gte" in expected or "$lt" in expected:
                try:
                    if "$gte" in expected and (value is None or value < expected["$gte"]):
                        return False
                    if "$lt" in expected and (value is None or value >= expected["$lt"]):
                        return False
                except TypeError:
                    continue
        elif value != expected:
            return False
    return True


class Cursor:
    def __init__(self, records):
        self.records = records

    async def to_list(self, length):
        assert length is None
        return self.records


class Collection:
    def __init__(self, records):
        self.records = records

    def find(self, query, _projection=None):
        return Cursor([
            record for record in self.records if matches(record, query)
        ])


class Database:
    def __init__(self, collections):
        self.collections = {
            name: Collection(records) for name, records in collections.items()
        }

    def __getitem__(self, name):
        return self.collections[name]


class Client:
    def __getitem__(self, _name):
        return None


COMPANY_IDS = [
    "superiqfoam",
    "iqfoam-manufactoring",
    "iqfoam-whole-sallers",
    "imraan-plastics",
]


@pytest.mark.parametrize(("company_id", "index"), list(zip(COMPANY_IDS, range(4))))
def test_expense_summary_is_inclusive_and_company_scoped(monkeypatch, company_id, index):
    records = []
    for company_index, tenant_id in enumerate(COMPANY_IDS):
        records.extend([
            {
                "id": f"{tenant_id}-start",
                "company_id": tenant_id,
                "date": "2026-11-01",
                "description": "First expense",
                "amount": 100 + company_index,
            },
            {
                "id": f"{tenant_id}-end",
                "company_id": tenant_id,
                "date": "2026-12-01",
                "description": "Last expense",
                "amount": 20,
            },
            {
                "id": f"{tenant_id}-void",
                "company_id": tenant_id,
                "date": "2026-11-15",
                "amount": 900,
                "voided": True,
            },
            {
                "id": f"{tenant_id}-archived",
                "company_id": tenant_id,
                "date": "2026-11-15",
                "amount": 800,
                "archived": True,
            },
            {
                "id": f"{tenant_id}-outside",
                "company_id": tenant_id,
                "date": "2026-12-02",
                "amount": 700,
            },
        ])
    database = Database({"expenses": records})
    monkeypatch.setattr(
        server,
        "db",
        server.ScopedDatabase(Client(), database),
    )
    company_context = server.active_company_id.set(company_id)
    try:
        result = asyncio.run(server.get_expense_summary(
            start_date="2026-11-01",
            end_date="2026-12-01",
            user={"_active_company_id": company_id},
        ))
    finally:
        server.active_company_id.reset(company_context)

    assert result["status"] == "complete"
    assert result["expense_count"] == 2
    assert result["total_value"] == 120 + index
    assert {expense["id"] for expense in result["expenses"]} == {
        f"{company_id}-start",
        f"{company_id}-end",
    }


def test_expense_summary_does_not_truncate_at_default_list_limit(monkeypatch):
    records = [
        {
            "id": f"expense-{index}",
            "company_id": "superiqfoam",
            "date": "2026-11-15",
            "amount": 1,
        }
        for index in range(5005)
    ]
    database = Database({"expenses": records})
    monkeypatch.setattr(
        server,
        "db",
        server.ScopedDatabase(Client(), database),
    )
    company_context = server.active_company_id.set("superiqfoam")
    try:
        result = asyncio.run(server.get_expense_summary(
            start_date="2026-11-01",
            end_date="2026-11-30",
            user={},
        ))
    finally:
        server.active_company_id.reset(company_context)

    assert result["expense_count"] == 5005
    assert result["total_value"] == 5005


def test_expense_summary_marks_invalid_amount_incomplete(monkeypatch):
    database = Database({"expenses": [
        {
            "id": "valid",
            "company_id": "superiqfoam",
            "date": "2026-11-01",
            "amount": 100,
        },
        {
            "id": "invalid",
            "company_id": "superiqfoam",
            "date": "2026-11-30",
            "amount": "invalid",
        },
    ]})
    monkeypatch.setattr(
        server,
        "db",
        server.ScopedDatabase(Client(), database),
    )
    company_context = server.active_company_id.set("superiqfoam")
    try:
        result = asyncio.run(server.get_expense_summary(
            start_date="2026-11-01",
            end_date="2026-11-30",
            user={},
        ))
    finally:
        server.active_company_id.reset(company_context)

    assert result["status"] == "incomplete"
    assert result["total_value"] is None
    assert result["missing_amount_count"] == 1
    assert result["expenses"][1]["amount"] is None


def test_grv_summary_includes_only_confirmed_records_and_flags_manual_review(monkeypatch):
    database = Database({"grvs": [
        {
            "id": "completed",
            "company_id": "superiqfoam",
            "received_date": "2026-11-01",
            "grv_number": "GRV-1",
            "supplier_name": "Supplier",
            "status": "completed",
            "total_including_vat": "125.50",
        },
        {
            "id": "partial",
            "company_id": "superiqfoam",
            "received_date": "2026-12-01",
            "grv_number": "GRV-2",
            "status": "partially_received",
            "purpose": "raw_material",
            "total_including_vat": 20,
        },
        {
            "id": "review",
            "company_id": "superiqfoam",
            "received_date": "2026-11-15",
            "grv_number": "GRV-3",
            "status": "discrepancy",
        },
        {
            "id": "draft",
            "company_id": "superiqfoam",
            "received_date": "2026-11-15",
            "status": "draft",
            "total_including_vat": 900,
        },
        {
            "id": "cancelled",
            "company_id": "superiqfoam",
            "received_date": "2026-11-15",
            "status": "cancelled",
            "total_including_vat": 800,
        },
        {
            "id": "outside",
            "company_id": "superiqfoam",
            "received_date": "2026-12-02",
            "status": "completed",
            "total_including_vat": 700,
        },
    ]})
    monkeypatch.setattr(
        server,
        "db",
        server.ScopedDatabase(Client(), database),
    )
    company_context = server.active_company_id.set("superiqfoam")
    try:
        result = asyncio.run(server.get_grv_summary(
            start_date="2026-11-01",
            end_date="2026-12-01",
            user={},
        ))
    finally:
        server.active_company_id.reset(company_context)

    assert result["status"] == "incomplete"
    assert result["period_record_count"] == 5
    assert result["grv_count"] == 3
    assert result["excluded_status_count"] == 2
    assert result["manual_review_count"] == 1
    assert result["total_value"] is None
    assert [grv["id"] for grv in result["grvs"]] == ["completed", "review", "partial"]
    assert result["grvs"][1]["manual_review_required"] is True


def test_grv_summary_is_company_scoped_for_all_profiles(monkeypatch):
    records = [
        {
            "id": company_id,
            "company_id": company_id,
            "received_date": "2026-11-15",
            "status": "completed",
            "total_including_vat": 100 + index,
        }
        for index, company_id in enumerate(COMPANY_IDS)
    ]
    database = Database({"grvs": records})
    monkeypatch.setattr(
        server,
        "db",
        server.ScopedDatabase(Client(), database),
    )

    for index, company_id in enumerate(COMPANY_IDS):
        company_context = server.active_company_id.set(company_id)
        try:
            result = asyncio.run(server.get_grv_summary(
                start_date="2026-11-01",
                end_date="2026-11-30",
                user={"_active_company_id": company_id},
            ))
        finally:
            server.active_company_id.reset(company_context)

        assert result["grv_count"] == 1
        assert result["total_value"] == 100 + index
        assert [grv["id"] for grv in result["grvs"]] == [company_id]


@pytest.mark.parametrize(
    ("summary", "kwargs"),
    [
        ("expense", {"start_date": "2026-02-30", "end_date": "2026-03-01"}),
        ("grv", {"start_date": "2026-12-01", "end_date": "2026-11-01"}),
    ],
)
def test_summaries_reject_invalid_periods(summary, kwargs):
    handler = server.get_expense_summary if summary == "expense" else server.get_grv_summary
    with pytest.raises(HTTPException) as error:
        asyncio.run(handler(**kwargs, user={}))

    assert error.value.status_code == 422
