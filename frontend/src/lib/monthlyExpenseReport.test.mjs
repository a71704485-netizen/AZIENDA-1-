import test from "node:test";
import assert from "node:assert/strict";
import { buildMonthlyExpenseReport } from "./monthlyExpenseReport.mjs";

test("monthly expense report groups selected categories and totals in cents", () => {
  const report = buildMonthlyExpenseReport([
    { date: "2026-11-02", category: "Factory Expenses", description: "Repairs", amount: 10.1 },
    { date: "2026-11-01", category: "Factory Expenses", description: "Cleaning", amount: 5.2 },
    { date: "2026-11-14", category: "Diesel", description: "Generator", amount: 3.335 },
    { date: "2026-10-31", category: "Diesel", description: "Previous month", amount: 90 },
    { date: "2026-11-20", category: "General", description: "Voided", amount: 50, voided: true },
    { date: "2026-11-21", category: "Home", description: "Archived", amount: 60, archived: true },
    { date: "2026-11-22", category: "Rent", description: "Not requested", amount: 70 },
  ], "2026-11");

  assert.deepEqual(report.groups[0], {
    category: "Factory Expenses",
    rows: [
      { date: "2026-11-01", category: "Factory Expenses", description: "Cleaning", amount: 5.2, amountCents: 520 },
      { date: "2026-11-02", category: "Factory Expenses", description: "Repairs", amount: 10.1, amountCents: 1010 },
    ],
    totalCents: 1530,
  });
  assert.equal(report.groups[1].totalCents, 334);
  assert.equal(report.groups[2].totalCents, 0);
  assert.equal(report.groups.find((group) => group.category === "Home").totalCents, 0);
  assert.equal(report.totalCents, 1864);
});

test("monthly expense report is empty when no month is selected", () => {
  const report = buildMonthlyExpenseReport([
    { date: "2026-11-02", category: "Factory Expenses", description: "Repairs", amount: 10 },
  ], "");

  assert.equal(report.totalCents, 0);
  assert.ok(report.groups.every((group) => group.rows.length === 0));
});
