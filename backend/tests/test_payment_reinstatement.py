import asyncio
from copy import deepcopy
from types import SimpleNamespace

import pytest
from fastapi import HTTPException

import server


class PaymentCollection:
    def __init__(self, payment):
        self.payment = payment

    async def find_one(self, query, projection=None):
        if query.get("id") != self.payment["id"]:
            return None
        if query.get("reversed") is True and not self.payment.get("reversed"):
            return None
        if query.get("archived") == {"$ne": True} and self.payment.get("archived"):
            return None
        return deepcopy(self.payment)

    async def find_one_and_update(self, query, update, **kwargs):
        if query.get("id") != self.payment["id"] or not self.payment.get("reversed"):
            return None
        if self.payment.get("archived"):
            return None
        if query.get("invoice_id") != self.payment.get("invoice_id"):
            return None
        self.payment.update(deepcopy(update.get("$set", {})))
        for key, value in update.get("$push", {}).items():
            self.payment.setdefault(key, []).append(deepcopy(value))
        return deepcopy(self.payment)


class InvoiceCollection:
    def __init__(self, invoice):
        self.invoice = invoice

    async def find_one(self, query, projection=None):
        return deepcopy(self.invoice) if query.get("id") == self.invoice["id"] else None

    async def find_one_and_update(self, query, update, **kwargs):
        if query.get("id") != self.invoice["id"] or self.invoice.get("payment_lock"):
            return None
        self.invoice.update(deepcopy(update.get("$set", {})))
        return deepcopy(self.invoice)

    async def update_one(self, query, update):
        if "$unset" in update:
            for field in update["$unset"]:
                self.invoice.pop(field, None)


def setup_reinstatement(monkeypatch, outstanding=100):
    payment = {
        "id": "payment-1", "invoice_id": "invoice-1", "customer_id": "customer-1",
        "amount": 40, "method": "Bank transfer", "date": "2026-11-20",
        "reference": "REF-1", "reversed": True, "reversed_reason": "Entered twice",
        "reversed_at": "2026-11-21T10:00:00+00:00", "reversed_by": "old-user",
        "idempotency_key": "payment-key-1",
    }
    invoice = {"id": "invoice-1", "status": "issued", "total": 100, "payment_lock": False}
    db = SimpleNamespace(
        payments=PaymentCollection(payment),
        invoices=InvoiceCollection(invoice),
    )
    monkeypatch.setattr(server, "db", db)
    authorizations = []
    audits = []
    events = []
    recalculations = []

    async def consume(auth_id, invoice_id, action, user, target_id=None):
        authorizations.append((auth_id, invoice_id, action, target_id))
        if auth_id != "approved":
            raise HTTPException(403, "Supervisor approval is required for this action")

    async def recalculate(invoice_id):
        recalculations.append(invoice_id)
        return {"outstanding": outstanding}

    async def audit(*args, **kwargs):
        audits.append((args, kwargs))

    async def event(*args):
        events.append(args)

    monkeypatch.setattr(server, "consume_invoice_action_authorization", consume)
    monkeypatch.setattr(server, "recalc_invoice_payments", recalculate)
    monkeypatch.setattr(server, "log_audit", audit)
    monkeypatch.setattr(server, "emit_workflow_event", event)
    return payment, invoice, authorizations, audits, events, recalculations


def test_reinstate_payment_restores_same_record_and_audits(monkeypatch):
    payment, invoice, auth, audits, events, recalculations = setup_reinstatement(monkeypatch)
    result = asyncio.run(server.reinstate_payment(
        "payment-1",
        server.ReasonIn(reason="Customer confirmed the original receipt", supervisor_authorization="approved"),
        user={"id": "user-1", "email": "user@example.com", "_active_company_id": "superiqfoam"},
    ))

    assert result["id"] == "payment-1"
    assert (result["invoice_id"], result["amount"], result["method"], result["date"]) == (
        "invoice-1", 40, "Bank transfer", "2026-11-20",
    )
    assert result["idempotency_key"] == "payment-key-1"
    assert result["reversed"] is False
    assert result["reversed_reason"] == "Entered twice"
    assert result["reinstated_reason"] == "Customer confirmed the original receipt"
    assert len(result["reinstatement_history"]) == 1
    assert auth == [("approved", "invoice-1", "reinstate_payment", "payment-1")]
    assert recalculations == ["invoice-1", "invoice-1"]
    assert audits[0][0][:3] == ("payment", "payment-1", "reinstated")
    assert events[0][0] == "payment.reinstated"
    assert "payment_lock" not in invoice

    # Retrying after a lost response does not create another history entry/event.
    retry = asyncio.run(server.reinstate_payment(
        "payment-1", server.ReasonIn(reason="Retry"),
        user={"id": "user-1", "email": "user@example.com", "_active_company_id": "superiqfoam"},
    ))
    assert retry["id"] == "payment-1"
    assert len(payment["reinstatement_history"]) == 1
    assert len(audits) == 1


def test_reinstate_payment_rejects_an_overpayment_without_mutation(monkeypatch):
    payment, invoice, auth, audits, events, _ = setup_reinstatement(monkeypatch, outstanding=20)
    with pytest.raises(HTTPException) as error:
        asyncio.run(server.reinstate_payment(
            "payment-1",
            server.ReasonIn(reason="Restore", supervisor_authorization="approved"),
            user={"id": "user-1", "email": "user@example.com", "_active_company_id": "superiqfoam"},
        ))

    assert error.value.status_code == 409
    assert payment["reversed"] is True
    assert "reinstatement_history" not in payment
    assert auth == []
    assert audits == []
    assert events == []
    assert "payment_lock" not in invoice


def test_reinstate_is_supervisor_authorized_and_worker_payment_write_is_update(monkeypatch):
    calls = []

    async def create(iid, action, password, user, target_id=None):
        calls.append((iid, action, target_id))
        return {"authorization_id": "auth-1"}

    monkeypatch.setattr(server, "create_invoice_action_authorization", create)
    result = asyncio.run(server.authorize_invoice_action(
        "invoice-1",
        server.InvoiceActionAuthorizationIn(
            password="secret", action="reinstate_payment", target_id="payment-1",
        ),
        user={"_active_company_id": "superiqfoam"},
    ))
    assert result["authorization_id"] == "auth-1"
    assert calls == [("invoice-1", "reinstate_payment", "payment-1")]
    assert server.worker_write_scope(
        "/api/payments/payment-1/reinstate", "POST",
        {"worker_allowed_sections": ["client-payments"]},
    ) == ("client-payments", "update")


def test_reinstatement_is_limited_to_superiqfoam_profile(monkeypatch):
    payment, _, auth, _, _, _ = setup_reinstatement(monkeypatch)
    with pytest.raises(HTTPException) as error:
        asyncio.run(server.reinstate_payment(
            "payment-1",
            server.ReasonIn(reason="Restore"),
            user={"id": "user-1", "_active_company_id": "imraan-plastics"},
        ))
    assert error.value.status_code == 403
    assert payment["reversed"] is True
    assert auth == []

    with pytest.raises(HTTPException) as error:
        asyncio.run(server.authorize_invoice_action(
            "invoice-1",
            server.InvoiceActionAuthorizationIn(
                password="secret", action="reinstate_payment", target_id="payment-1",
            ),
            user={"_active_company_id": "iqfoam-manufactoring"},
        ))
    assert error.value.status_code == 403
