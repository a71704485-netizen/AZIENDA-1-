import assert from "node:assert/strict";
import test from "node:test";
import { createMonthlyExpenseReportPdf } from "./monthlyExpenseReportPdf.mjs";

test("monthly expense PDF contains all requested category sections and totals", async () => {
  const pdf = await createMonthlyExpenseReportPdf([
    { date: "2026-11-02", category: "Factory Expenses", description: "Factory repair", reference: "INV-4", amount: 1250 },
    { date: "2026-11-03", category: "Diesel", description: "Generator", amount: 300 },
    { date: "2026-11-04", category: "Personal Car", description: "Service", amount: 100 },
    { date: "2026-11-05", category: "Home", description: "Electricity", amount: 50 },
    { date: "2026-11-06", category: "Salaries", description: "Cleaner", amount: 250 },
    { date: "2026-11-07", category: "Maintenance", description: "Repair", amount: 25 },
    { date: "2026-11-08", category: "Fuel", description: "Vehicle", amount: 75 },
    { date: "2026-11-09", category: "General", description: "Stationery", amount: 20 },
  ], "2026-11");
  const content = pdf.output();

  for (const text of [
    "MONTHLY EXPENSES REPORT",
    "November 2026",
    "FACTORY EXPENSES : *",
    "DIESEL : *",
    "GENERAL : *",
    "PERSONAL CAR : *",
    "HOME : *",
    "SALARIES : *",
    "MAINTENANCE : *",
    "FUEL : *",
    "Factory repair | INV-4",
    "TOTAL OF LISTED CATEGORIES",
    "R 2,070.00",
  ]) {
    assert.ok(content.includes(text), `Expected PDF to contain "${text}"`);
  }
  assert.ok(pdf.getNumberOfPages() >= 1);
});

test("monthly expense PDF rejects a missing or invalid month", async () => {
  await assert.rejects(createMonthlyExpenseReportPdf([], ""), /Select a valid report month/);
  await assert.rejects(createMonthlyExpenseReportPdf([], "2026-13"), /Select a valid report month/);
});
