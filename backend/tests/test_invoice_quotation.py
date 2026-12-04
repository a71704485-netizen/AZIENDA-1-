import asyncio

import pytest
from fastapi import HTTPException

import server


def test_invoice_list_document_type_filter_excludes_quotations_by_default():
    assert server.invoice_document_type_query("invoice") == {
        "document_type": {"$ne": "quotation"},
    }


def test_invoice_list_document_type_filter_can_show_only_quotations():
    assert server.invoice_document_type_query("quotation") == {
        "document_type": "quotation",
    }


def test_quotation_is_saved_as_draft_without_invoice_side_effects(monkeypatch):
    stored = []
    linked_orders = []
    workflow_events = []

    async def prepare_invoice(body, user=None, existing=None):
        return {
            "status": body.status,
            "document_type": body.document_type,
            "invoice_type": body.invoice_type,
            "date": body.date,
            "idempotency_key": body.idempotency_key,
            "order_ids": body.order_ids,
        }

    async def insert_record(_collection, record):
        saved = {**record, "id": "quotation-1"}
        stored.append(saved)
        return saved

    async def emit_event(event, _record):
        workflow_events.append(event)

    monkeypatch.setattr(server, "validate_invoice_item_price_edits", lambda *_args: asyncio.sleep(0))
    monkeypatch.setattr(server, "_prepare_invoice", prepare_invoice)
    monkeypatch.setattr(server, "previous_invoice_balances", lambda *_args: asyncio.sleep(0, result=[]))
    monkeypatch.setattr(server, "customer_balance_before_invoice", lambda *_args: asyncio.sleep(0, result=0))
    monkeypatch.setattr(server, "insert", insert_record)
    monkeypatch.setattr(server, "link_invoice_orders", lambda record, _user: asyncio.sleep(0, result=linked_orders.append(record)))
    monkeypatch.setattr(server, "emit_workflow_event", emit_event)
    monkeypatch.setattr(server, "log_audit", lambda *_args, **_kwargs: asyncio.sleep(0))
    monkeypatch.setattr(server, "invoice_for_user", lambda record, _user: record)

    body = server.InvoiceIn(
        customer_name="Example Customer",
        made_by="Test User",
        document_type="quotation",
        status="issued",
        order_ids=["delivery-note-1"],
    )
    result = asyncio.run(server.create_invoice(body, user={"email": "test@example.com", "role": "admin"}))

    assert result["document_type"] == "quotation"
    assert result["status"] == "draft"
    assert result["number"] is None
    assert result["order_ids"] == []
    assert linked_orders == []
    assert workflow_events == []
    assert stored[0]["document_type"] == "quotation"


def test_quotation_cannot_be_issued(monkeypatch):
    class Invoices:
        async def find_one(self, *_args, **_kwargs):
            return {"id": "quotation-1", "document_type": "quotation", "status": "draft"}

    class Database:
        invoices = Invoices()

    monkeypatch.setattr(server, "db", Database())

    with pytest.raises(HTTPException) as error:
        asyncio.run(server.issue_invoice("quotation-1", user={"email": "test@example.com"}))

    assert error.value.status_code == 409
    assert error.value.detail == "A quotation cannot be issued as an invoice"
