import test from "node:test";
import assert from "node:assert/strict";
import { detectAssistantFastPath, formatAssistantFastRecord } from "./assistantFastPath.mjs";

test("short greetings bypass local model inference", () => {
  assert.deepEqual(detectAssistantFastPath("Ciao!"), { type: "greeting" });
});

test("expense fast path parses description and amount for confirmation", () => {
  assert.deepEqual(
    detectAssistantFastPath("metti in expense build mart 500"),
    {
      type: "create_expense",
      arguments: { description: "build mart", amount: 500 },
    },
  );
  assert.equal(
    detectAssistantFastPath("registra spesa build mart"),
    null,
  );
});

test("expense fast path handles decimal and grouped Rand amounts", () => {
  assert.deepEqual(
    detectAssistantFastPath("registra spesa materiali 500,50"),
    {
      type: "create_expense",
      arguments: { description: "materiali", amount: 500.5 },
    },
  );
  assert.deepEqual(
    detectAssistantFastPath("registra spesa materiali 1,500"),
    {
      type: "create_expense",
      arguments: { description: "materiali", amount: 1500 },
    },
  );
});

test("latest ERP record phrases are routed to the matching record tool", () => {
  assert.deepEqual(detectAssistantFastPath("mostrami l'ultimo expense"), {
    type: "show_record",
    arguments: { resource: "expense" },
    label: "l'ultimo expense",
  });
  assert.deepEqual(detectAssistantFastPath("show latest order"), {
    type: "show_record",
    arguments: { resource: "order" },
    label: "l'ultimo ordine",
  });
});

test("today's expenses and invoices use the combined ERP lookup", () => {
  assert.equal(
    detectAssistantFastPath("mostrami tutte le spese e fatture di oggi").arguments.resource,
    "today_financial_records",
  );
});

test("fast record responses include verified ERP values", () => {
  assert.match(
    formatAssistantFastRecord({
      record: {
        resource: "expense",
        record: { description: "Fuel", amount: 500, date: "2026-12-11" },
      },
    }),
    /Fuel.*R\s?500/,
  );
});
