import test from "node:test";
import assert from "node:assert/strict";
import {
  buildCustomerBalanceRows,
  calculateCustomerCombinedBalanceCents,
} from "./customerBalanceSummary.mjs";

test("customer combined balance includes standard and Express invoices and other balance once", () => {
  const total = calculateCustomerCombinedBalanceCents(
    { id: "customer-1", other_balance: 20.1, other_balance_express: true },
    [
      { customer_id: "customer-1", status: "issued", outstanding: 100.25 },
      { customer_id: "customer-2", status: "issued", outstanding: 80 },
      { customer_id: "customer-1", status: "draft", outstanding: 50 },
    ],
    [
      { customer_id: "customer-1", status: "partially_paid", outstanding: 5.75 },
      { customer_id: "customer-1", status: "void", outstanding: 10 },
    ],
  );

  assert.equal(total, 12610);
});

test("customer balance rows include zero balances and sort them last", () => {
  const rows = buildCustomerBalanceRows([
    { id: "zero-b", name: "Beta" },
    { id: "balance", name: "Charlie", other_balance: 10 },
    { id: "zero-a", name: "Alpha" },
  ], [
    { customer_id: "balance", status: "issued", outstanding: 20.25 },
    { customer_id: "zero-a", status: "draft", outstanding: 50 },
    { customer_id: "zero-b", status: "void", outstanding: 100 },
  ]);

  assert.deepEqual(rows.map(({ customer, balanceCents }) => [customer.id, balanceCents]), [
    ["balance", 3025],
    ["zero-a", 0],
    ["zero-b", 0],
  ]);
});

test("all customer balances include extra balance even when assigned to express", () => {
  const [row] = buildCustomerBalanceRows([
    { id: "customer-1", name: "Customer", other_balance: 45, other_balance_express: true },
  ], []);

  assert.equal(row.balanceCents, 4500);
});
