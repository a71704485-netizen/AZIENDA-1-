import asyncio
import server


def test_payment_search_uses_authorized_read_helpers(monkeypatch):
    user = {"id": "worker", "is_worker": True}
    calls = []

    async def get_invoices(*, express, user):
        calls.append(("invoices", express, user))
        invoice = {"id": "express-1", "number": "E-1", "customer_name": "Acme"}
        return [invoice] if express else [{"id": "standard-1", "number": "S-1"}]

    async def get_payments(*, user):
        calls.append(("payments", user))
        return [
            {"invoice_id": "express-1", "amount": 20, "method": "cash", "date": "2026-01-01"},
            {"invoice_id": "standard-1", "amount": 30, "method": "cash", "date": "2026-01-02"},
            {"invoice_id": "missing", "amount": 40, "method": "cash"},
            {"invoice_id": "express-1", "amount": 50, "method": "cash", "archived": True},
        ]

    class ForbiddenDatabase:
        def __getattr__(self, name):
            raise AssertionError(f"direct database access: {name}")

    monkeypatch.setattr(server, "get_invoices", get_invoices)
    monkeypatch.setattr(server, "get_payments", get_payments)
    monkeypatch.setattr(server, "db", ForbiddenDatabase())

    result = asyncio.run(server._assistant_search_payments("", "express", user))

    assert result["items"] == [{
        "date": "2026-01-01",
        "customer_name": "Acme",
        "invoice_number": "E-1",
        "amount": 20,
        "method": "cash",
        "reference": None,
    }]
    assert calls == [("invoices", True, user), ("payments", user)]
