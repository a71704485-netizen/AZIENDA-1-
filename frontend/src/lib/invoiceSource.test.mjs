import test from "node:test";
import assert from "node:assert/strict";

import { invoiceOrderIdsFromSource } from "./invoiceSource.mjs";

test("invoice source selection sends the raw delivery note order ID", () => {
  assert.deepEqual(invoiceOrderIdsFromSource("delivery-note:order-123"), ["order-123"]);
});

test("invoice source selection does not link quotations as orders", () => {
  assert.deepEqual(invoiceOrderIdsFromSource("quotation:quote-123"), []);
});

test("invoice source selection ignores empty and invalid values", () => {
  assert.deepEqual(invoiceOrderIdsFromSource(""), []);
  assert.deepEqual(invoiceOrderIdsFromSource("delivery-note:"), []);
});
