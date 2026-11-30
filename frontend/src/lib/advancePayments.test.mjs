import { test } from "node:test";
import assert from "node:assert/strict";
import { availableAdvancePayment } from "./advancePayments.mjs";

test("available advance payment sums only usable credit for the invoice type", () => {
  const payments = [
    { advance_payment: true, express: false, available_amount: 25.25 },
    { advance_payment: true, express: false, available_amount: 4.75 },
    { advance_payment: true, express: true, available_amount: 100 },
    { advance_payment: true, express: false, available_amount: 50, reversed: true },
    { advance_payment: true, express: false, available_amount: 80, archived: true },
    { advance_payment: true, express: false, available_amount: 30 },
  ];

  assert.equal(availableAdvancePayment(payments, false), 60);
  assert.equal(availableAdvancePayment(payments, true), 100);
});

test("no advance credit is reported for missing or exhausted payments", () => {
  assert.equal(availableAdvancePayment(null, false), 0);
  assert.equal(availableAdvancePayment([
    { advance_payment: true, available_amount: 0 },
    { advance_payment: true, available_amount: "invalid" },
  ], false), 0);
});
