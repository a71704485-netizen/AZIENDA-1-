import test from "node:test";
import assert from "node:assert/strict";
import {
  detectAssistantFastPath,
  formatAssistantFastPathResult,
  formatAssistantFastRecord,
} from "./assistantFastPath.mjs";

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

test("price requests with an explicit size and zone bypass model inference", () => {
  assert.deepEqual(
    detectAssistantFastPath("mostrami prezzo foam plus 910 x 100 in entrambe le zone"),
    {
      type: "price_lookup",
      tool: "get_prices_both_zones",
      arguments: { category: "foam plus", size: "910x100" },
    },
  );
  assert.deepEqual(
    detectAssistantFastPath("prezzo foam 910x100 zona 2"),
    {
      type: "price_lookup",
      tool: "get_price",
      arguments: { category: "foam", size: "910x100", zone: 2 },
    },
  );
  assert.equal(detectAssistantFastPath("qual è il prezzo di foam"), null);
});

test("stock lookup and new product requests require a product size", () => {
  assert.deepEqual(
    detectAssistantFastPath("mostra stock foam plus 910x100"),
    {
      type: "stock_lookup",
      tool: "search_stock",
      arguments: { query: "foam plus 910x100" },
    },
  );
  assert.deepEqual(
    detectAssistantFastPath("aggiungi un nuovo prodotto foam plus 910x100"),
    {
      type: "create_stock",
      tool: "create_stock",
      arguments: { product: "foam plus", size: "910x100" },
    },
  );
  assert.deepEqual(
    detectAssistantFastPath("cambia quantità stock foam plus 910x100 a 5"),
    {
      type: "stock_target",
      arguments: { product: "foam plus", size: "910x100", target_quantity: 5 },
    },
  );
});

test("fast lookup results show both prices and stock quantity", () => {
  const prices = formatAssistantFastPathResult(
    {
      type: "price_lookup",
      tool: "get_prices_both_zones",
      arguments: { category: "foam", size: "910x100" },
    },
    {
      category: "foam",
      size: "910x100",
      zone_1: { found: true, price: 100 },
      zone_2: { found: true, price: 120 },
    },
  );
  assert.match(prices, /Zona 1.*100/);
  assert.match(prices, /Zona 2.*120/);
  assert.match(
    formatAssistantFastPathResult({ type: "stock_lookup" }, {
      stock: [{ product: "Foam", size: "910x100", current: 8, minimum: 5 }],
    }),
    /8 disponibili/,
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
