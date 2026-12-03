import { test } from "node:test";
import assert from "node:assert/strict";
import { buildFinancialReportPdfData } from "./financialReportPdf.js";

test("financial report PDF data uses the selected company's actual period totals", () => {
  const data = buildFinancialReportPdfData({
    company_name: "SUPER IQ-FOAM",
    period: "monthly",
    start: "2026-10-01",
    end: "2026-10-31",
    generated_at: "2026-11-01T10:00:00Z",
    summary: {
      total_invoices: 1000,
      payments_received: 600,
      pending_payments: 750,
      expenses: 300,
      total_expenses: 475,
      stock_value_zone2: 900,
      stock_value_zone2_status: "available",
      stock_value_zone2_unpriced_count: 0,
      chemical_stock_value: null,
      chemical_stock_value_status: "not_configured",
      chemical_stock_value_unvalued_count: 2,
      buyings: 50,
      salaries: 100,
      grv: 25,
      final_profit: 125,
      profit_margin: 12.5,
    },
    transactions: {
      expenses: [
        { category: "Diesel", amount: 80 },
        { category: "Rent", amount: 220 },
      ],
    },
    diesel_usage: [{ vehicle: "Hino 500", records: 2, amount: 80 }],
    accounting_notes: ["Actual report note"],
  });

  assert.equal(data.title, "Monthly Performance Report — October 2026");
  assert.equal(data.metrics[2].value, "R 750,00");
  assert.equal(data.metrics[4].value, "R 900,00");
  assert.equal(data.metrics[5].value, "Not configured");
  assert.equal(data.metrics[6].value, "R 125,00");
  assert.equal(data.metrics[7].value, "12,5%");
  assert.equal(data.chart.find((row) => row.label === "Total Expenses").value, 475);
  assert.deepEqual(data.expenses, [
    { category: "Diesel", amount: 80 },
    { category: "Rent", amount: 220 },
  ]);
  assert.deepEqual(data.diesel, [{ vehicle: "Hino 500", records: 2, amount: 80 }]);
  assert.match(data.overview[0].label, /standard \+ Express/);
  assert.equal(data.overview.at(-1).amount, 125);
  assert.equal(data.overview.at(-2).amountText, "Not configured");
});

test("financial report PDF rejects missing report data instead of creating empty totals", () => {
  assert.throws(() => buildFinancialReportPdfData(null), /data is not available/);
});

test("financial report PDF keeps unavailable sales and profit out of zero-valued chart bars", () => {
  const data = buildFinancialReportPdfData({
    start: "2026-10-01",
    end: "2026-10-31",
    summary: {
      total_invoices: null,
      payments_received: 0,
      pending_payments: null,
      total_expenses: 10,
      actual_profit: null,
      profit_margin: null,
      stock_value_zone2: null,
      stock_value_zone2_status: "restricted",
    },
    transactions: {},
  });

  assert.equal(data.chart.find((row) => row.label === "Total Sales").value, null);
  assert.equal(data.chart.find((row) => row.label === "Owner-Defined Actual Profit").value, null);
  assert.equal(data.metrics[0].value, "Unavailable");
  assert.equal(data.metrics[6].value, "Unavailable");
});
