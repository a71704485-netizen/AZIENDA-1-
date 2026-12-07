import asyncio
from copy import deepcopy
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest
from fastapi import HTTPException

import server


class Orders:
    def __init__(self, rows):
        self.rows = {row["id"]: deepcopy(row) for row in rows}

    async def find_one(self, query, *_args, **_kwargs):
        row = self.rows.get(query["id"])
        return deepcopy(row) if row else None

    async def update_one(self, query, update):
        row = self.rows.get(query["id"])
        if not row:
            return SimpleNamespace(matched_count=0)
        if row.get("invoice_id") and row["invoice_id"] != query["$or"][1]["invoice_id"]:
            return SimpleNamespace(matched_count=0)
        row.update(deepcopy(update["$set"]))
        return SimpleNamespace(matched_count=1)


def test_validate_invoice_order_ids_accepts_unlinked_order_for_customer(monkeypatch):
    orders = Orders([{
        "id": "order-1",
        "customer_id": "customer-1",
        "customer_name": "Customer",
        "status": "To Send",
    }])
    monkeypatch.setattr(server, "db", SimpleNamespace(orders=orders))

    result = asyncio.run(server.validate_invoice_order_ids(
        [" order-1 "], "customer-1", "Customer",
    ))

    assert result == ["order-1"]


def test_validate_invoice_order_ids_rejects_order_already_invoiced(monkeypatch):
    orders = Orders([{
        "id": "order-1",
        "customer_id": "customer-1",
        "invoice_id": "invoice-1",
    }])
    monkeypatch.setattr(server, "db", SimpleNamespace(orders=orders))

    with pytest.raises(HTTPException) as error:
        asyncio.run(server.validate_invoice_order_ids(
            ["order-1"], "customer-1", "Customer",
        ))

    assert error.value.status_code == 409


def test_link_invoice_orders_marks_order_as_invoiced(monkeypatch):
    orders = Orders([{"id": "order-1"}])
    monkeypatch.setattr(server, "db", SimpleNamespace(orders=orders))
    monkeypatch.setattr(server, "now_iso", lambda: "2026-11-09T10:00:00+00:00")
    monkeypatch.setattr(server, "log_audit", lambda *_args, **_kwargs: asyncio.sleep(0))
    monkeypatch.setattr(server, "emit_workflow_event", lambda *_args: asyncio.sleep(0))

    asyncio.run(server.link_invoice_orders({
        "id": "invoice-1",
        "number": "INV-101",
        "created_at": "2026-11-08T09:00:00+00:00",
        "order_ids": ["order-1"],
    }))

    assert orders.rows["order-1"]["invoice_id"] == "invoice-1"
    assert orders.rows["order-1"]["invoice_number"] == "INV-101"
    assert orders.rows["order-1"]["invoiced_at"] == "2026-11-08T09:00:00+00:00"
    assert orders.rows["order-1"]["updated_at"] == "2026-11-09T10:00:00+00:00"


def test_purge_expired_invoiced_delivery_notes_only_deletes_after_seven_days(monkeypatch):
    now = datetime(2026, 12, 7, 12, 0, tzinfo=timezone.utc)
    old_date = (now - timedelta(days=8)).isoformat()
    cutoff_date = (now - timedelta(days=7)).isoformat()
    recent_date = (now - timedelta(days=6)).isoformat()
    orders = [
        {"id": "old-invoiced", "invoice_id": "invoice-1", "invoiced_at": old_date},
        {"id": "cutoff-invoiced", "invoice_id": "invoice-2", "invoiced_at": cutoff_date},
        {"id": "recent-invoiced", "invoice_id": "invoice-3", "invoiced_at": recent_date},
        {"id": "legacy-invoiced", "invoice_id": "invoice-4", "archived_at": old_date},
        {"id": "not-invoiced", "invoice_id": "", "invoiced_at": old_date},
    ]
    audit_actions = []
    deleted_events = []

    class Cursor:
        def __init__(self, documents):
            self.documents = documents

        async def to_list(self, _length):
            return deepcopy(self.documents)

    class CleanupOrders:
        def find(self, query, _projection=None):
            assert query == {
                "invoice_id": {"$exists": True, "$nin": [None, ""]},
            }
            return Cursor([
                order for order in orders
                if order.get("invoice_id") not in (None, "")
            ])

        async def delete_one(self, query):
            for index, order in enumerate(orders):
                if order["id"] == query["id"] and order["invoice_id"] == query["invoice_id"]:
                    orders.pop(index)
                    return SimpleNamespace(deleted_count=1)
            return SimpleNamespace(deleted_count=0)

    async def record_audit(_entity, _entity_id, action, *_args, **_kwargs):
        audit_actions.append(action)

    async def emit_event(event, order):
        deleted_events.append((event, order["id"]))

    monkeypatch.setattr(server, "db", SimpleNamespace(orders=CleanupOrders()))
    monkeypatch.setattr(server, "log_audit", record_audit)
    monkeypatch.setattr(server, "emit_workflow_event", emit_event)

    deleted_count = asyncio.run(server.purge_expired_invoiced_delivery_notes(now))

    assert deleted_count == 3
    assert {order["id"] for order in orders} == {"recent-invoiced", "not-invoiced"}
    assert audit_actions == ["automatically_deleted_after_invoice_retention"] * 3
    assert set(deleted_events) == {
        ("order.deleted", "old-invoiced"),
        ("order.deleted", "cutoff-invoiced"),
        ("order.deleted", "legacy-invoiced"),
    }
