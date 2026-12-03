import assert from "node:assert/strict";
import test from "node:test";
import { jsPDF } from "jspdf";
import { drawCustomerStatementPdf } from "./customerStatementPdf.mjs";
import { buildCustomerStatementHtml } from "./customerStatementPrint.mjs";
import { statementDate, statementFileName, statementMoney } from "./customerStatement.mjs";

const company = {
  name: "SUPERIQFOAM",
  address: "Rocky Ridge Farm, Kokstad",
  telephone: "0659279036",
  email: "",
  tax_number: "123",
};

const makeStatement = (transactionCount = 2, overrides = {}) => {
  let balance = 100;
  const transactions = Array.from({ length: transactionCount }, (_, index) => {
    const isInvoice = index % 2 === 0;
    balance += isInvoice ? 250.5 : -100;
    return {
      date: "2026-03-05",
      type: isInvoice ? "Invoice" : "Payment",
      reference: isInvoice ? `INV-${index}` : `INV-${index - 1}`,
      description: isInvoice ? "2 x Simple 760x50; 4 x Simple 910x75; +3 more items on the invoice" : "Payment received - Cash",
      debit: isInvoice ? 250.5 : 0,
      credit: isInvoice ? 0 : 100,
      balance,
    };
  });
  return {
    customer: {
      id: "c1", name: "Acme <Traders> & Sons", client_number: "A-77", phone: "0821234567",
      email: "acme@example.com", address: "1 Main Road", city: "Durban",
    },
    company,
    period: { key: "custom", label: "Custom range", start_date: "2026-03-01", end_date: "2026-03-31" },
    generated_on: "2026-04-02",
    summary: {
      opening_balance: 100, total_invoices: 250.5, total_payments: 100,
      closing_balance: balance, other_balance: 0,
    },
    transactions,
    warnings: [],
    ...overrides,
  };
};

const render = (statement) => {
  const pdf = new jsPDF({ orientation: "portrait", unit: "mm", format: "a4" });
  drawCustomerStatementPdf(pdf, statement, company);
  return pdf;
};

test("statement formatting helpers", () => {
  assert.equal(statementMoney(1234.5), "R 1,234.50");
  assert.equal(statementMoney(-5), "-R 5.00");
  assert.equal(statementDate("2026-03-05"), "05 Mar 2026");
  assert.equal(
    statementFileName(makeStatement(), "pdf"),
    "Statement_Acme_Traders_Sons_2026-03-01_2026-03-31.pdf",
  );
});

test("a short statement is a single PDF page with every required section", () => {
  const pdf = render(makeStatement());
  assert.equal(pdf.getNumberOfPages(), 1);
  const content = pdf.output();
  for (const text of [
    "STATEMENT", "SUPERIQFOAM", "Rocky Ridge Farm, Kokstad", "VAT No: 123", "02 Apr 2026",
    "01 Mar 2026 - 31 Mar 2026", "A-77", "Acme <Traders> & Sons", "1 Main Road", "0821234567",
    "OPENING BALANCE", "TOTAL INVOICES", "PAYMENTS RECEIVED", "CLOSING BALANCE",
    "DATE", "TYPE", "REFERENCE", "DESCRIPTION", "DEBIT", "CREDIT", "BALANCE",
    "Opening balance", "INV-0", "R 250.50", "R 100.00", "OUTSTANDING BALANCE", "R 250.50", "Page 1 of 1",
  ]) {
    assert.ok(content.includes(text), `missing ${text}`);
  }
});

test("a long statement paginates with repeated headers and the closing balance on the last page", () => {
  const statement = makeStatement(120);
  const pdf = render(statement);
  const pages = pdf.getNumberOfPages();
  assert.ok(pages > 1 && pages <= 6, `unexpected page count ${pages}`);
  const content = pdf.output();
  assert.equal((content.match(/OUTSTANDING BALANCE/g) || []).length, 1);
  assert.ok(content.includes(`Page ${pages} of ${pages}`));
  assert.ok((content.match(/REFERENCE/g) || []).length >= pages);
});

test("an empty statement shows the opening balance and a no-transactions message", () => {
  const empty = makeStatement(0, {
    summary: { opening_balance: 0, total_invoices: 0, total_payments: 0, closing_balance: 0, other_balance: 0 },
  });
  const pdf = render(empty);
  assert.equal(pdf.getNumberOfPages(), 1);
  assert.ok(pdf.output().includes("R 0.00"));
  assert.ok(pdf.output().includes("No transactions in this period."));
});

test("credit balances are labelled as credit", () => {
  const credit = makeStatement(0, {
    summary: { opening_balance: -50, total_invoices: 0, total_payments: 0, closing_balance: -50, other_balance: 0 },
  });
  assert.ok(render(credit).output().includes("CLOSING BALANCE \\(CREDIT\\)"));
  assert.ok(buildCustomerStatementHtml(credit, company).includes("CLOSING BALANCE (CREDIT)"));
});

test("print HTML escapes customer text and includes summary, rows and outstanding balance", () => {
  const html = buildCustomerStatementHtml(makeStatement(), company);
  assert.ok(html.includes("Acme &lt;Traders&gt; &amp; Sons"));
  assert.ok(!html.includes("<Traders>"));
  for (const text of ["OPENING BALANCE", "TOTAL INVOICES", "PAYMENTS RECEIVED", "OUTSTANDING BALANCE",
    "INV-0", "05 Mar 2026", "R 250.50", "@page"]) {
    assert.ok(html.includes(text), `missing ${text}`);
  }
});
