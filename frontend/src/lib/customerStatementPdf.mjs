import {
  statementAddressLines,
  statementCompanyLines,
  statementDate,
  statementFileName,
  statementMoney,
  statementPeriodText,
} from "./customerStatement.mjs";

const PAGE_WIDTH = 210;
const MARGIN = 14;
const CONTENT_WIDTH = PAGE_WIDTH - MARGIN * 2;
const CONTENT_BOTTOM = 278;
const FOOTER_LINE = 285;
const DARK = [17, 24, 39];
const GOLD = [234, 179, 8];
const GOLD_TINT = [254, 249, 231];
const TEXT = [30, 41, 59];
const MUTED = [100, 116, 139];
const BORDER = [203, 213, 225];
const STRIPE = [248, 250, 252];
const RED = [185, 28, 28];
const TABLE_HEADER_HEIGHT = 7;
const CLOSING_HEIGHT = 20;
const COLUMNS = [
  { key: "date", label: "DATE", width: 20 },
  { key: "type", label: "TYPE", width: 22 },
  { key: "reference", label: "REFERENCE", width: 24 },
  { key: "description", label: "DESCRIPTION", width: 40 },
  { key: "debit", label: "DEBIT", width: 24, right: true },
  { key: "credit", label: "CREDIT", width: 24, right: true },
  { key: "balance", label: "BALANCE", width: 28, right: true },
];

const fitText = (pdf, value, maxWidth) => {
  let text = String(value ?? "");
  if (pdf.getTextWidth(text) <= maxWidth) return text;
  while (text.length > 1 && pdf.getTextWidth(`${text}...`) > maxWidth) text = text.slice(0, -1);
  return `${text}...`;
};

const drawAmount = (pdf, text, x, y, maxWidth, size = 8, align = "right") => {
  let fontSize = size;
  pdf.setFontSize(fontSize);
  while (fontSize > 5.5 && pdf.getTextWidth(text) > maxWidth) {
    fontSize -= 0.5;
    pdf.setFontSize(fontSize);
  }
  pdf.text(text, x, y, { align });
  pdf.setFontSize(size);
};

const drawContinuationHeader = (pdf, statement, company) => {
  pdf.setFillColor(...DARK);
  pdf.rect(MARGIN, 10, CONTENT_WIDTH, 11, "F");
  pdf.setFillColor(...GOLD);
  pdf.rect(MARGIN, 21, CONTENT_WIDTH, 0.8, "F");
  pdf.setFont("helvetica", "bold");
  pdf.setFontSize(10);
  pdf.setTextColor(255, 255, 255);
  pdf.text(fitText(pdf, company.name, 80), MARGIN + 4, 17);
  pdf.setTextColor(...GOLD);
  pdf.setFontSize(8.5);
  pdf.text(
    fitText(pdf, `STATEMENT - ${statement.customer.name}`, 85),
    PAGE_WIDTH - MARGIN - 4,
    17,
    { align: "right" },
  );
  return 28;
};

const drawTableHeader = (pdf, y) => {
  pdf.setFillColor(...DARK);
  pdf.rect(MARGIN, y, CONTENT_WIDTH, TABLE_HEADER_HEIGHT, "F");
  pdf.setFont("helvetica", "bold");
  pdf.setFontSize(7);
  pdf.setTextColor(255, 255, 255);
  let x = MARGIN;
  COLUMNS.forEach((column) => {
    if (column.right) pdf.text(column.label, x + column.width - 2, y + 4.6, { align: "right" });
    else pdf.text(column.label, x + 2, y + 4.6);
    x += column.width;
  });
  return y + TABLE_HEADER_HEIGHT;
};

const drawFirstPageHeader = (pdf, statement, company) => {
  pdf.setFillColor(...DARK);
  pdf.rect(MARGIN, 10, CONTENT_WIDTH, 24, "F");
  pdf.setFillColor(...GOLD);
  pdf.rect(MARGIN, 34, CONTENT_WIDTH, 1, "F");
  pdf.setFont("helvetica", "bold");
  pdf.setFontSize(15);
  pdf.setTextColor(255, 255, 255);
  pdf.text(fitText(pdf, company.name, 105), MARGIN + 6, 24);
  pdf.setFontSize(18);
  pdf.setTextColor(...GOLD);
  pdf.text("STATEMENT", PAGE_WIDTH - MARGIN - 6, 24, { align: "right" });

  let y = 43;
  const leftTop = y;
  pdf.setFont("helvetica", "normal");
  pdf.setFontSize(8.5);
  pdf.setTextColor(...MUTED);
  statementCompanyLines(company).forEach((line) => {
    pdf.text(fitText(pdf, line, 95), MARGIN, y);
    y += 4.2;
  });

  const metaRows = [
    ["Statement date", statementDate(statement.generated_on)],
    ["Period", statementPeriodText(statement.period)],
  ];
  if (statement.customer.client_number) metaRows.push(["Account no.", statement.customer.client_number]);
  let metaY = leftTop;
  metaRows.forEach(([label, value]) => {
    pdf.setFont("helvetica", "normal");
    pdf.setTextColor(...MUTED);
    pdf.setFontSize(8);
    pdf.text(label, PAGE_WIDTH - MARGIN - 52, metaY);
    pdf.setFont("helvetica", "bold");
    pdf.setTextColor(...TEXT);
    pdf.text(fitText(pdf, value, 50), PAGE_WIDTH - MARGIN, metaY, { align: "right" });
    metaY += 5;
  });

  y = Math.max(y, metaY) + 5;
  pdf.setDrawColor(...BORDER);
  pdf.setLineWidth(0.2);
  pdf.line(MARGIN, y - 2.5, PAGE_WIDTH - MARGIN, y - 2.5);
  pdf.setFont("helvetica", "bold");
  pdf.setFontSize(7);
  pdf.setTextColor(...MUTED);
  pdf.text("STATEMENT FOR", MARGIN, y + 1);
  y += 6;
  pdf.setFontSize(11);
  pdf.setTextColor(...TEXT);
  pdf.text(fitText(pdf, statement.customer.name, CONTENT_WIDTH), MARGIN, y);
  y += 5;
  pdf.setFont("helvetica", "normal");
  pdf.setFontSize(8.5);
  pdf.setTextColor(...MUTED);
  [
    ...statementAddressLines(statement.customer),
    statement.customer.phone ? `Tel: ${statement.customer.phone}` : "",
    statement.customer.email,
  ].filter(Boolean).forEach((line) => {
    pdf.text(fitText(pdf, line, CONTENT_WIDTH), MARGIN, y);
    y += 4.2;
  });
  return y + 3;
};

const drawSummary = (pdf, summary, y) => {
  const height = 15;
  const columnWidth = CONTENT_WIDTH / 4;
  const cells = [
    ["OPENING BALANCE", summary.opening_balance],
    ["TOTAL INVOICES", summary.total_invoices],
    ["PAYMENTS RECEIVED", summary.total_payments],
    ["CLOSING BALANCE", summary.closing_balance],
  ];
  pdf.setFillColor(...GOLD_TINT);
  pdf.rect(MARGIN + columnWidth * 3, y, columnWidth, height, "F");
  pdf.setDrawColor(...BORDER);
  pdf.setLineWidth(0.25);
  pdf.rect(MARGIN, y, CONTENT_WIDTH, height);
  cells.forEach(([label, value], index) => {
    const x = MARGIN + columnWidth * index;
    if (index > 0) pdf.line(x, y, x, y + height);
    pdf.setFont("helvetica", "normal");
    pdf.setFontSize(6.8);
    pdf.setTextColor(...MUTED);
    pdf.text(label, x + 3, y + 5);
    pdf.setFont("helvetica", "bold");
    pdf.setTextColor(...TEXT);
    drawAmount(pdf, statementMoney(value), x + 3, y + 11.3, columnWidth - 6, 11, "left");
  });
  return y + height;
};

export const drawCustomerStatementPdf = (pdf, statement, company) => {
  const { summary, transactions } = statement;
  let y = drawFirstPageHeader(pdf, statement, company);
  const summaryTop = y;
  drawSummary(pdf, summary, summaryTop);
  y = summaryTop + 15;
  if (summary.other_balance > 0) {
    pdf.setFont("helvetica", "italic");
    pdf.setFontSize(7.5);
    pdf.setTextColor(...MUTED);
    pdf.text(
      `Other balance held on this account (not itemised, not included above): ${statementMoney(summary.other_balance)}`,
      MARGIN,
      y + 4,
    );
    y += 5;
  }
  y += 6;

  y = drawTableHeader(pdf, y);
  const rows = [
    {
      date: statement.period.start_date,
      type: "",
      reference: "",
      description: "Opening balance",
      debit: 0,
      credit: 0,
      balance: summary.opening_balance,
      opening: true,
    },
    ...transactions,
    ...(transactions.length ? [] : [{ empty: true, description: "No transactions in this period." }]),
  ];

  const descriptionWidth = COLUMNS[3].width - 4;
  rows.forEach((row, index) => {
    pdf.setFont("helvetica", "normal");
    pdf.setFontSize(8);
    let lines = pdf.splitTextToSize(String(row.description || ""), descriptionWidth);
    if (lines.length > 2) lines = [lines[0], fitText(pdf, lines.slice(1).join(" "), descriptionWidth)];
    const height = 6.4 + (Math.max(lines.length, 1) - 1) * 3.5;
    const isLast = index === rows.length - 1;
    if (y + height + (isLast ? CLOSING_HEIGHT : 0) > CONTENT_BOTTOM) {
      pdf.addPage("a4", "portrait");
      y = drawTableHeader(pdf, drawContinuationHeader(pdf, statement, company));
    }
    if (index % 2 === 1) {
      pdf.setFillColor(...STRIPE);
      pdf.rect(MARGIN, y, CONTENT_WIDTH, height, "F");
    }
    pdf.setDrawColor(...BORDER);
    pdf.setLineWidth(0.15);
    pdf.line(MARGIN, y + height, PAGE_WIDTH - MARGIN, y + height);

    const textY = y + 4.4;
    pdf.setFontSize(8);
    if (row.empty) {
      pdf.setFont("helvetica", "italic");
      pdf.setTextColor(...MUTED);
      pdf.text(row.description, MARGIN + 2, textY);
      y += height;
      return;
    }
    let x = MARGIN;
    COLUMNS.forEach((column) => {
      const cellWidth = column.width - 4;
      pdf.setFont("helvetica", row.opening && column.key === "description" ? "bold" : "normal");
      pdf.setTextColor(...TEXT);
      if (column.key === "date") {
        pdf.text(row.opening ? "" : statementDate(row.date), x + 2, textY);
      } else if (column.key === "description") {
        pdf.text(lines, x + 2, textY);
      } else if (column.key === "type" || column.key === "reference") {
        pdf.text(fitText(pdf, row[column.key], cellWidth), x + 2, textY);
      } else {
        const value = Number(row[column.key]) || 0;
        if (column.key === "balance") {
          pdf.setFont("helvetica", "bold");
          drawAmount(pdf, statementMoney(value), x + column.width - 2, textY, cellWidth);
        } else if (value !== 0) {
          drawAmount(pdf, statementMoney(value), x + column.width - 2, textY, cellWidth);
        }
      }
      x += column.width;
    });
    y += height;
  });

  y += 6;
  const closing = Number(summary.closing_balance) || 0;
  const boxWidth = 84;
  const boxX = PAGE_WIDTH - MARGIN - boxWidth;
  pdf.setFillColor(...DARK);
  pdf.rect(boxX, y, boxWidth, 13, "F");
  pdf.setFillColor(...GOLD);
  pdf.rect(boxX, y, 1.2, 13, "F");
  pdf.setFont("helvetica", "bold");
  pdf.setFontSize(7.5);
  pdf.setTextColor(...GOLD);
  pdf.text(closing < 0 ? "CLOSING BALANCE (CREDIT)" : "OUTSTANDING BALANCE", boxX + 5, y + 5.2);
  pdf.setFontSize(7);
  pdf.setTextColor(203, 213, 225);
  pdf.setFont("helvetica", "normal");
  pdf.text(`as at ${statementDate(statement.period.end_date)}`, boxX + 5, y + 10);
  pdf.setTextColor(255, 255, 255);
  pdf.setFont("helvetica", "bold");
  drawAmount(pdf, statementMoney(closing), boxX + boxWidth - 4, y + 8.6, boxWidth - 52, 13);

  const pageCount = pdf.getNumberOfPages();
  for (let page = 1; page <= pageCount; page += 1) {
    pdf.setPage(page);
    pdf.setDrawColor(...BORDER);
    pdf.setLineWidth(0.2);
    pdf.line(MARGIN, FOOTER_LINE, PAGE_WIDTH - MARGIN, FOOTER_LINE);
    pdf.setFont("helvetica", "normal");
    pdf.setFontSize(7);
    pdf.setTextColor(...MUTED);
    pdf.text(
      `Generated ${statementDate(statement.generated_on)} - ${company.name}`,
      MARGIN,
      FOOTER_LINE + 4.5,
    );
    pdf.text(`Page ${page} of ${pageCount}`, PAGE_WIDTH - MARGIN, FOOTER_LINE + 4.5, { align: "right" });
  }
  return pdf;
};

export async function downloadCustomerStatementPdf(statement, company) {
  const { jsPDF } = await import("jspdf");
  const pdf = new jsPDF({ orientation: "portrait", unit: "mm", format: "a4" });
  drawCustomerStatementPdf(pdf, statement, company);
  pdf.save(statementFileName(statement, "pdf"));
}
