import test from "node:test";
import assert from "node:assert/strict";
import { selectAssistantLocalTools } from "./assistantLocalTools.mjs";

const toolNames = [
  "search_customers",
  "get_customer_summary",
  "search_invoices",
  "get_invoice",
  "show_erp_record",
  "search_stock",
  "get_price",
  "get_prices_both_zones",
  "search_orders",
  "get_business_metrics",
  "calculate_salaries",
  "create_invoice",
  "create_expense",
  "stock_movement",
  "create_stock",
  "create_order",
];
const tools = toolNames.map((name) => ({ function: { name } }));

function namesFor(message) {
  return selectAssistantLocalTools(message, tools).map((tool) => tool.function.name);
}

test("simple greetings need no ERP tools", () => {
  assert.deepEqual(namesFor("Ciao!"), []);
});

test("stock lookups receive read tools without write actions", () => {
  assert.deepEqual(namesFor("qual è la quantità stock del foam"), [
    "search_stock",
    "get_price",
    "get_prices_both_zones",
  ]);
});

test("expense requests include the create action", () => {
  assert.deepEqual(namesFor("metti in expense build mart 500"), [
    "show_erp_record",
    "create_expense",
  ]);
});

test("unclassified questions get a limited read-only fallback", () => {
  const selected = namesFor("mi aiuti a capire una cosa?");
  assert.ok(selected.includes("search_customers"));
  assert.ok(selected.includes("get_business_metrics"));
  assert.ok(!selected.some((name) => ["create_invoice", "create_expense", "create_order"].includes(name)));
});
