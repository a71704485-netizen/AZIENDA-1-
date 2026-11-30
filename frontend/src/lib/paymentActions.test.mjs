import test from "node:test";
import assert from "node:assert/strict";
import { canReinstateInvoicePayment, invoicePaymentActionPath } from "./paymentActions.mjs";

test("only reversed, active invoice payments can be reinstated", () => {
  assert.equal(canReinstateInvoicePayment({ id: "p1", invoice_id: "i1", reversed: true }, "superiqfoam"), true);
  assert.equal(canReinstateInvoicePayment({ id: "p1", invoice_id: "i1", reversed: true }, "imraan-plastics"), false);
  for (const payment of [
    { invoice_id: "i1", reversed: false },
    { invoice_id: "i1", reversed: true, archived: true },
    { invoice_id: "i1", reversed: true, advance_payment: true },
    { invoice_id: "i1", reversed: true, advance_allocation: true },
    { invoice_id: "i1", reversed: true, other_balance_payment: true },
    { reversed: true },
  ]) assert.equal(canReinstateInvoicePayment(payment, "superiqfoam"), false);
});

test("payment history actions use the matching endpoint", () => {
  assert.equal(invoicePaymentActionPath("p1", "reinstate_payment"), "/payments/p1/reinstate");
  assert.equal(invoicePaymentActionPath("p1", "reverse_payment"), "/payments/p1/reverse");
});
