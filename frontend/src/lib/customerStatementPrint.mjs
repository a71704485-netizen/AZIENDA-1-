import {
  statementAddressLines,
  statementCompanyLines,
  statementDate,
  statementFileName,
  statementMoney,
  statementPeriodText,
} from "./customerStatement.mjs";

const escapeHtml = (value) => String(value ?? "").replace(/[&<>"']/g, (character) => ({
  "&": "&amp;",
  "<": "&lt;",
  ">": "&gt;",
  '"': "&quot;",
  "'": "&#39;",
}[character]));

const STYLES = `
  @page { size: A4 portrait; margin: 12mm; }
  * { box-sizing: border-box; }
  body { margin: 0; font-family: Helvetica, Arial, sans-serif; font-size: 9.5pt; color: #1e293b; -webkit-print-color-adjust: exact; print-color-adjust: exact; }
  .band { display: flex; justify-content: space-between; align-items: center; background: #111827; border-bottom: 1mm solid #eab308; padding: 6mm 6mm; }
  .band .company { color: #fff; font-size: 15pt; font-weight: 700; }
  .band .title { color: #eab308; font-size: 18pt; font-weight: 700; letter-spacing: .5pt; }
  .meta { display: flex; justify-content: space-between; gap: 8mm; margin-top: 5mm; color: #64748b; font-size: 8.5pt; line-height: 1.45; }
  .meta dl { margin: 0; display: grid; grid-template-columns: auto auto; gap: 1mm 6mm; align-content: start; }
  .meta dt { color: #64748b; }
  .meta dd { margin: 0; color: #1e293b; font-weight: 700; text-align: right; }
  .customer { margin-top: 4mm; padding-top: 3mm; border-top: .2mm solid #cbd5e1; color: #64748b; font-size: 8.5pt; line-height: 1.45; }
  .customer small { display: block; font-size: 7pt; font-weight: 700; letter-spacing: .6pt; }
  .customer strong { display: block; font-size: 11pt; color: #1e293b; margin: 1mm 0; }
  .summary { display: grid; grid-template-columns: repeat(4, 1fr); border: .25mm solid #cbd5e1; margin-top: 5mm; }
  .summary div { padding: 2.5mm 3mm; border-left: .25mm solid #cbd5e1; }
  .summary div:first-child { border-left: 0; }
  .summary div:last-child { background: #fef9e7; }
  .summary span { display: block; font-size: 6.8pt; color: #64748b; letter-spacing: .3pt; }
  .summary b { display: block; font-size: 11pt; margin-top: 1mm; white-space: nowrap; }
  .note { margin: 2mm 0 0; font-size: 7.5pt; font-style: italic; color: #64748b; }
  table { width: 100%; border-collapse: collapse; margin-top: 5mm; table-layout: fixed; }
  thead { display: table-header-group; }
  th { background: #111827; color: #fff; font-size: 7pt; letter-spacing: .3pt; text-align: left; padding: 2mm; }
  td { padding: 1.7mm 2mm; border-bottom: .15mm solid #cbd5e1; font-size: 8pt; vertical-align: top; overflow-wrap: anywhere; }
  tr { page-break-inside: avoid; }
  tbody tr:nth-child(even) td { background: #f8fafc; }
  .num { text-align: right; white-space: nowrap; }
  .opening td { font-weight: 700; }
  .closing { page-break-inside: avoid; margin: 5mm 0 0 auto; width: 84mm; background: #111827; border-left: 1.2mm solid #eab308; padding: 2.5mm 4mm; display: flex; justify-content: space-between; align-items: center; color: #fff; }
  .closing span { color: #eab308; font-size: 7.5pt; font-weight: 700; display: block; }
  .closing small { color: #cbd5e1; font-size: 7pt; }
  .closing b { font-size: 13pt; white-space: nowrap; }
  .empty td { text-align: center; color: #64748b; padding: 6mm; }
  .footer { margin-top: 6mm; padding-top: 2mm; border-top: .2mm solid #cbd5e1; font-size: 7pt; color: #64748b; }
`;

export const buildCustomerStatementHtml = (statement, company) => {
  const { summary, customer, period, transactions } = statement;
  const closing = Number(summary.closing_balance) || 0;
  const companyLines = statementCompanyLines(company).map(escapeHtml).join("<br>");
  const customerLines = [
    ...statementAddressLines(customer),
    customer.phone ? `Tel: ${customer.phone}` : "",
    customer.email,
  ].filter(Boolean).map(escapeHtml).join("<br>");
  const metaRows = [
    ["Statement date", statementDate(statement.generated_on)],
    ["Period", statementPeriodText(period)],
    ...(customer.client_number ? [["Account no.", customer.client_number]] : []),
  ].map(([label, value]) => `<dt>${escapeHtml(label)}</dt><dd>${escapeHtml(value)}</dd>`).join("");
  const rows = [
    { opening: true, description: "Opening balance", balance: summary.opening_balance },
    ...transactions,
  ].map((row) => `
    <tr${row.opening ? ' class="opening"' : ""}>
      <td>${row.opening ? "" : escapeHtml(statementDate(row.date))}</td>
      <td>${escapeHtml(row.type)}</td>
      <td>${escapeHtml(row.reference)}</td>
      <td>${escapeHtml(row.description)}</td>
      <td class="num">${row.debit ? escapeHtml(statementMoney(row.debit)) : ""}</td>
      <td class="num">${row.credit ? escapeHtml(statementMoney(row.credit)) : ""}</td>
      <td class="num"><b>${escapeHtml(statementMoney(row.balance))}</b></td>
    </tr>`).join("");
  const emptyRow = transactions.length === 0
    ? '<tr class="empty"><td colspan="7">No transactions in this period.</td></tr>'
    : "";

  return `<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<title>${escapeHtml(statementFileName(statement, "pdf").replace(/\.pdf$/, ""))}</title>
<style>${STYLES}</style></head>
<body>
  <div class="band"><span class="company">${escapeHtml(company.name)}</span><span class="title">STATEMENT</span></div>
  <div class="meta"><div>${companyLines}</div><dl>${metaRows}</dl></div>
  <div class="customer"><small>STATEMENT FOR</small><strong>${escapeHtml(customer.name)}</strong>${customerLines}</div>
  <div class="summary">
    <div><span>OPENING BALANCE</span><b>${escapeHtml(statementMoney(summary.opening_balance))}</b></div>
    <div><span>TOTAL INVOICES</span><b>${escapeHtml(statementMoney(summary.total_invoices))}</b></div>
    <div><span>PAYMENTS RECEIVED</span><b>${escapeHtml(statementMoney(summary.total_payments))}</b></div>
    <div><span>CLOSING BALANCE</span><b>${escapeHtml(statementMoney(closing))}</b></div>
  </div>
  ${summary.other_balance > 0 ? `<p class="note">Other balance held on this account (not itemised, not included above): ${escapeHtml(statementMoney(summary.other_balance))}</p>` : ""}
  <table>
    <colgroup><col style="width:11%"><col style="width:12%"><col style="width:13%"><col style="width:22%"><col style="width:13%"><col style="width:13%"><col style="width:16%"></colgroup>
    <thead><tr><th>DATE</th><th>TYPE</th><th>REFERENCE</th><th>DESCRIPTION</th><th class="num">DEBIT</th><th class="num">CREDIT</th><th class="num">BALANCE</th></tr></thead>
    <tbody>${rows}${emptyRow}</tbody>
  </table>
  <div class="closing">
    <div><span>${closing < 0 ? "CLOSING BALANCE (CREDIT)" : "OUTSTANDING BALANCE"}</span><small>as at ${escapeHtml(statementDate(period.end_date))}</small></div>
    <b>${escapeHtml(statementMoney(closing))}</b>
  </div>
  <div class="footer">Generated ${escapeHtml(statementDate(statement.generated_on))} - ${escapeHtml(company.name)}</div>
</body></html>`;
};

export const printCustomerStatement = (statement, company) => new Promise((resolve, reject) => {
  const frame = document.createElement("iframe");
  frame.setAttribute("aria-hidden", "true");
  frame.style.cssText = "position:fixed;right:0;bottom:0;width:0;height:0;border:0;visibility:hidden";
  const cleanup = () => window.setTimeout(() => frame.remove(), 1000);
  frame.onload = () => {
    try {
      const printWindow = frame.contentWindow;
      printWindow.addEventListener("afterprint", cleanup);
      printWindow.focus();
      printWindow.print();
      resolve();
    } catch (error) {
      cleanup();
      reject(error);
    }
  };
  frame.srcdoc = buildCustomerStatementHtml(statement, company);
  document.body.appendChild(frame);
  // Browsers that never fire afterprint (e.g. cancelled dialogs) still release the frame.
  window.setTimeout(() => frame.remove(), 600000);
});
