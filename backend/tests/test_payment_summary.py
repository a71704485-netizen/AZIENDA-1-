import asyncio

import pytest
from fastapi import HTTPException

import server


class FakeCursor:
    def __init__(self, records):
        self.records = records

    async def to_list(self, length):
        return self.records


class FakeInvoices:
    def __init__(self):
        self.records = [
            {"id": "standard-invoice", "number": "INV-1", "customer_name": "Standard Client"},
            {"id": "express-invoice", "number": "EXP-1", "customer_name": "Express Client", "invoice_type": "express"},
            {"id": "archived-invoice", "number": "INV-2", "customer_name": "Archived Client", "archived": True},
        ]

    def find(self, query, projection=None):
        invoice_ids = set(query["id"]["$in"])
        return FakeCursor([
            invoice for invoice in self.records
            if invoice["id"] in invoice_ids
            and (
                "invoice_type" not in query
                or query["invoice_type"] == invoice.get("invoice_type")
                or (
                    query["invoice_type"] == {"$ne": "express"}
                    and invoice.get("invoice_type") != "express"
                )
            )
        ])


class FakeDatabase:
    invoices = FakeInvoices()


def test_payment_summary_lists_standard_invoice_and_other_balance_payments(monkeypatch):
    payments = [
        {
            "id": "standard-payment", "invoice_id": "standard-invoice",
            "invoice_number": "INV-1", "amount": 100, "date": "2026-11-06",
        },
        {
            "id": "standard-other-balance", "other_balance_payment": True,
            "customer_name": "Old Balance Client", "amount": 25, "date": "2026-11-06",
        },
        {
            "id": "advance-payment", "advance_payment": True,
            "customer_name": "Advance Client", "amount": 50, "date": "2026-11-06",
        },
        {
            "id": "advance-allocation", "advance_allocation": True,
            "invoice_id": "standard-invoice", "amount": 50, "date": "2026-11-06",
        },
        {"id": "express-payment", "invoice_id": "express-invoice", "amount": 50},
        {"id": "archived-payment", "invoice_id": "archived-invoice", "amount": 10},
        {"id": "orphan-payment", "invoice_id": "missing-invoice", "express": False, "amount": 12},
        {"id": "express-other-balance", "other_balance_payment": True, "express": True, "amount": 8},
    ]

    async def daily_records(collection, selected_date, conditions, sort_field):
        assert collection == "payments"
        assert selected_date == "2026-11-06"
        assert conditions["reversed"] == {"$ne": True}
        assert sort_field == "created_at"
        return payments

    monkeypatch.setattr(server, "daily_report_records", daily_records)
    monkeypatch.setattr(server, "db", FakeDatabase())

    result = asyncio.run(server.get_payments_summary("2026-11-06", user={}))

    assert [payment["id"] for payment in result] == [
        "standard-other-balance", "advance-payment", "standard-payment",
        "archived-payment", "orphan-payment",
    ]
    assert result[1]["customer_name"] == "Advance Client"
    assert result[1]["invoice_number"] == "Advance payment"
    assert result[2]["customer_name"] == "Standard Client"
    assert result[2]["invoice_number"] == "INV-1"
    assert result[3]["archived_invoice"] is True
    assert result[4]["invoice_missing"] is True
    assert sum(payment["amount"] for payment in result) == 197


def test_payment_summary_rejects_invalid_date():
    with pytest.raises(HTTPException) as error:
        asyncio.run(server.get_payments_summary("2026-02-30", user={}))

    assert error.value.status_code == 422


def test_payment_summary_lists_all_payments_inclusive_of_selected_date_range(monkeypatch):
    payments = [
        {
            "id": "range-start", "invoice_id": "standard-invoice",
            "date": "2026-11-01", "amount": 10,
        },
        {
            "id": "range-end", "invoice_id": "standard-invoice",
            "date": "2026-12-01T10:00:00+02:00", "amount": 20,
        },
        {
            "id": "outside-range", "invoice_id": "standard-invoice",
            "date": "2026-12-02", "amount": 999,
        },
        {
            "id": "advance-allocation", "invoice_id": "standard-invoice",
            "date": "2026-11-15", "amount": 500, "advance_allocation": True,
        },
        {
            "id": "reversed-payment", "invoice_id": "standard-invoice",
            "date": "2026-11-15", "amount": 800, "reversed": True,
        },
    ]

    class RangeCursor:
        def __init__(self, records):
            self.records = records

        def sort(self, _field, _direction):
            return self

        async def to_list(self, _length):
            return self.records

    class RangePayments:
        def find(self, query, _projection=None):
            assert query["$and"][1] == {
                "archived": {"$ne": True},
                "reversed": {"$ne": True},
            }
            return RangeCursor([
                payment for payment in payments
                if not payment.get("reversed")
            ])

    class RangeDatabase(FakeDatabase):
        payments = RangePayments()

    monkeypatch.setattr(server, "db", RangeDatabase())
    result = asyncio.run(server.get_payments_summary(
        start_date="2026-11-01",
        end_date="2026-12-01",
        user={},
    ))

    assert [payment["id"] for payment in result] == ["range-start", "range-end"]
    assert sum(payment["amount"] for payment in result) == 30


@pytest.mark.parametrize(
    ("payment_date", "start_date", "end_date"),
    [
        (None, "2026-11-02", None),
        (None, "2026-12-01", "2026-11-01"),
        ("2026-11-01", "2026-11-01", "2026-12-01"),
        (None, "2026-02-30", "2026-03-01"),
    ],
)
def test_payment_summary_rejects_invalid_or_ambiguous_periods(
    payment_date, start_date, end_date,
):
    with pytest.raises(HTTPException) as error:
        server.payment_summary_period(payment_date, start_date, end_date)

    assert error.value.status_code == 422


def test_daily_report_uses_payment_date_not_record_creation_date(monkeypatch):
    payments = [
        {
            "id": "backdated-payment",
            "date": "2026-11-27",
            "created_at": "2026-11-30T10:00:00+00:00",
        },
        {
            "id": "today-payment",
            "date": "2026-11-30",
            "created_at": "2026-11-30T11:00:00+00:00",
        },
    ]

    class Cursor:
        def sort(self, field, direction):
            assert field == "created_at"
            assert direction == 1
            return self

        async def to_list(self, length):
            return payments

    class PaymentCollection:
        def find(self, query, projection=None):
            return Cursor()

    class DB:
        payments = PaymentCollection()

        def __getitem__(self, collection):
            assert collection == "payments"
            return self.payments

    monkeypatch.setattr(server, "db", DB())
    result = asyncio.run(server.daily_report_records(
        "payments", "2026-11-27", sort_field="created_at",
    ))

    assert [payment["id"] for payment in result] == ["backdated-payment"]


def test_daily_report_excludes_reversed_payments(monkeypatch):
    payments = [
        {
            "id": "active-payment", "invoice_id": "standard-invoice",
            "date": "2026-11-06", "amount": 100,
        },
        {
            "id": "reversed-payment", "invoice_id": "standard-invoice",
            "date": "2026-11-06", "amount": 40, "reversed": True,
        },
    ]

    async def daily_records(collection, selected_date, conditions=None, sort_field="date"):
        if collection == "payments":
            assert selected_date == "2026-11-06"
            assert conditions == {
                "archived": {"$ne": True},
                "reversed": {"$ne": True},
                "excluded_from_daily_report": {"$ne": True},
            }
            return [
                payment for payment in payments
                if not payment.get("archived") and not payment.get("reversed")
            ]
        return []

    class DailyReportDatabase(FakeDatabase):
        def __getitem__(self, collection):
            assert collection == "invoices"
            return self.invoices

    monkeypatch.setattr(server, "daily_report_records", daily_records)
    monkeypatch.setattr(server, "db", DailyReportDatabase())

    result = asyncio.run(server.get_daily_report("2026-11-06", user={}))

    assert [payment["id"] for payment in result["payments"]] == ["active-payment"]
    assert result["totals"]["received"] == 100


def test_daily_report_excludes_payments_removed_from_the_report(monkeypatch):
    payments = [
        {
            "id": "included-payment", "invoice_id": "standard-invoice",
            "date": "2026-11-06", "amount": 100,
        },
        {
            "id": "excluded-payment", "invoice_id": "standard-invoice",
            "date": "2026-11-06", "amount": 40,
            "excluded_from_daily_report": True,
        },
    ]

    async def daily_records(collection, selected_date, conditions=None, sort_field="date"):
        if collection == "payments":
            return [
                payment for payment in payments
                if not payment.get("excluded_from_daily_report")
            ]
        return []

    class DailyReportDatabase(FakeDatabase):
        def __getitem__(self, collection):
            assert collection == "invoices"
            return self.invoices

    monkeypatch.setattr(server, "daily_report_records", daily_records)
    monkeypatch.setattr(server, "db", DailyReportDatabase())

    result = asyncio.run(server.get_daily_report("2026-11-06", user={}))

    assert [payment["id"] for payment in result["payments"]] == ["included-payment"]
    assert result["totals"]["received"] == 100


def test_global_owner_can_exclude_a_payment_from_todays_report(monkeypatch):
    payment = {
        "id": "payment-1",
        "date": "2026-12-07",
        "amount": 100,
    }

    class Payments:
        async def find_one(self, query, _projection=None):
            return payment.copy() if query["id"] == payment["id"] else None

        async def find_one_and_update(self, query, update, **_kwargs):
            if query["id"] != payment["id"] or payment.get("excluded_from_daily_report"):
                return None
            payment.update(update["$set"])
            return payment.copy()

    class Database:
        payments = Payments()

    async def daily_report(_report_date, _user):
        return {"payments": [{"id": payment["id"]}]}

    audits = []

    async def log_audit(*args, **kwargs):
        audits.append((args, kwargs))

    monkeypatch.setattr(server, "db", Database())
    monkeypatch.setattr(server, "today_str", lambda: "2026-12-07")
    monkeypatch.setattr(server, "get_daily_report", daily_report)
    monkeypatch.setattr(server, "log_audit", log_audit)
    monkeypatch.setattr(server, "require_global_owner", lambda _user: None)

    result = asyncio.run(server.exclude_payment_from_daily_report(
        "payment-1", user={"_active_company_id": "superiqfoam"},
    ))

    assert result == {"id": "payment-1", "excluded_from_daily_report": True}
    assert payment["excluded_from_daily_report"] is True
    assert audits[0][0][2] == "excluded_from_daily_report"


def test_payment_exclusion_rejects_non_superiqfoam_profile(monkeypatch):
    monkeypatch.setattr(server, "require_global_owner", lambda _user: None)
    monkeypatch.setattr(server, "today_str", lambda: "2026-12-07")

    with pytest.raises(HTTPException) as error:
        asyncio.run(server.exclude_payment_from_daily_report(
            "payment-1", user={"_active_company_id": "iqfoam-manufactoring"},
        ))

    assert error.value.status_code == 403


def test_payment_exclusion_rejects_a_payment_from_another_day(monkeypatch):
    class Payments:
        async def find_one(self, _query, _projection=None):
            return {"id": "payment-1", "date": "2026-12-06"}

    class Database:
        payments = Payments()

    monkeypatch.setattr(server, "db", Database())
    monkeypatch.setattr(server, "require_global_owner", lambda _user: None)
    monkeypatch.setattr(server, "today_str", lambda: "2026-12-07")

    with pytest.raises(HTTPException) as error:
        asyncio.run(server.exclude_payment_from_daily_report(
            "payment-1", user={"_active_company_id": "superiqfoam"},
        ))

    assert error.value.status_code == 409


def test_combined_payment_summary_counts_archived_and_orphan_payments_once(monkeypatch):
    payments = [
        {"id": "standard", "invoice_id": "standard-invoice", "express": False, "amount": 100},
        {"id": "express", "invoice_id": "express-invoice", "express": True, "amount": 30},
        {"id": "archived", "invoice_id": "archived-express-invoice", "amount": 15},
        {"id": "orphan-standard", "invoice_id": "missing-standard", "express": False, "amount": 5},
        {"id": "orphan-unclassified", "invoice_id": "missing-legacy", "amount": 7},
        {"id": "advance", "advance_payment": True, "express": True, "amount": 10},
        {"id": "allocation", "advance_allocation": True, "invoice_id": "standard-invoice", "express": False, "amount": 4},
    ]

    class Cursor:
        async def to_list(self, _length):
            return [
                {"id": "standard-invoice", "invoice_type": "standard"},
                {"id": "express-invoice", "invoice_type": "express"},
                {"id": "archived-express-invoice", "invoice_type": "express", "archived": True},
            ]

    class Invoices:
        def find(self, _query, _projection=None):
            return Cursor()

    class Database:
        invoices = Invoices()

    async def records_for_request(*_args):
        return payments

    monkeypatch.setattr(server, "payment_summary_records_for_request", records_for_request)
    monkeypatch.setattr(server, "db", Database())

    result = asyncio.run(server.get_combined_payment_summary(
        payment_date="2026-11-06", user={},
    ))

    assert result["total_value"] == 167
    assert result["status"] == "complete"
    assert result["breakdown_status"] == "incomplete"
    assert result["standard_total"] is None
    assert result["express_total"] is None
    assert result["unclassified_total"] == 7
    assert result["unclassified_count"] == 1
    assert result["archived_invoice_payment_count"] == 1
    assert result["excluded_advance_allocation_count"] == 1
    assert result["payment_count"] == 6


def test_combined_payment_summary_respects_worker_payment_scope(monkeypatch):
    payments = [
        {"id": "standard", "invoice_id": "standard-invoice", "amount": 100},
        {"id": "express", "invoice_id": "express-invoice", "amount": 30},
        {"id": "unknown", "invoice_id": "deleted-invoice", "amount": 8},
    ]

    class Cursor:
        async def to_list(self, _length):
            return [
                {"id": "standard-invoice", "invoice_type": "standard"},
                {"id": "express-invoice", "invoice_type": "express"},
            ]

    class Invoices:
        def find(self, _query, _projection=None):
            return Cursor()

    class Database:
        invoices = Invoices()

    async def records_for_request(*_args):
        return payments

    monkeypatch.setattr(server, "payment_summary_records_for_request", records_for_request)
    monkeypatch.setattr(server, "db", Database())

    result = asyncio.run(server.get_combined_payment_summary(
        payment_date="2026-11-06",
        user={
            "is_worker": True,
            "_active_role": "worker",
            "worker_allowed_sections": ["client-payments"],
        },
    ))

    assert result["status"] == "incomplete"
    assert result["standard_total"] is None
    assert result["express_total"] is None
    assert result["total_value"] is None
    assert result["can_view_standard"] is True
    assert result["can_view_express"] is False
    assert result["can_view_combined"] is False
    assert result["payment_count"] == 1
    assert result["unclassified_count"] == 1
    assert result["unclassified_payments"] == []


def test_combined_payment_summary_marks_missing_amount_incomplete(monkeypatch):
    class Cursor:
        async def to_list(self, _length):
            return [{"id": "standard-invoice", "invoice_type": "standard"}]

    class Invoices:
        def find(self, _query, _projection=None):
            return Cursor()

    class Database:
        invoices = Invoices()

    async def records_for_request(*_args):
        return [{"id": "missing-amount", "invoice_id": "standard-invoice"}]

    monkeypatch.setattr(server, "payment_summary_records_for_request", records_for_request)
    monkeypatch.setattr(server, "db", Database())

    result = asyncio.run(server.get_combined_payment_summary(
        payment_date="2026-11-06", user={},
    ))

    assert result["status"] == "incomplete"
    assert result["total_value"] is None
    assert result["invalid_amount_count"] == 1
