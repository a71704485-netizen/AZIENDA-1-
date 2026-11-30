import { buildMonthlyExpenseReport } from "./monthlyExpenseReport.mjs";
import { documentFilename, fmtMoney } from "./format.js";

const MARGIN = 12;
const ROW_FONT_SIZE = 8;
const ROW_LINE_HEIGHT = 3.8;
const BOTTOM_MARGIN = 14;

const monthLabel = (month) => {
  const [year, monthNumber] = month.split("-").map(Number);
  return new Date(Date.UTC(year, monthNumber - 1, 1)).toLocaleDateString("en-ZA", {
    month: "long",
    year: "numeric",
    timeZone: "UTC",
  });
};

export async function createMonthlyExpenseReportPdf(expenses, month) {
  if (!/^\d{4}-(0[1-9]|1[0-2])$/.test(month || "")) {
    throw new Error("Select a valid report month");
  }
  const { jsPDF } = await import("jspdf");
  const pdf = new jsPDF({ orientation: "portrait", unit: "mm", format: "a4" });
  const report = buildMonthlyExpenseReport(expenses, month);
  const pageWidth = pdf.internal.pageSize.getWidth();
  const pageHeight = pdf.internal.pageSize.getHeight();
  const tableWidth = pageWidth - MARGIN * 2;
  const columns = [
    { label: "DATE", width: 27 },
    { label: "EXPENSE / REFERENCE", width: tableWidth - 27 - 36 },
    { label: "AMOUNT", width: 36 },
  ];
  let y = 0;

  const drawPageHeader = () => {
    pdf.setFillColor(30, 65, 53);
    pdf.rect(0, 0, pageWidth, 24, "F");
    pdf.setTextColor(255, 255, 255);
    pdf.setFont("helvetica", "bold");
    pdf.setFontSize(15);
    pdf.text("MONTHLY EXPENSES REPORT", MARGIN, 10);
    pdf.setFont("helvetica", "normal");
    pdf.setFontSize(9);
    pdf.text(monthLabel(month), MARGIN, 18);
    y = 31;
  };

  const drawCategoryTitle = (category) => {
    pdf.setFillColor(232, 237, 233);
    pdf.setDrawColor(180, 190, 182);
    pdf.rect(MARGIN, y, tableWidth, 9, "FD");
    pdf.setTextColor(20, 35, 25);
    pdf.setFont("helvetica", "bold");
    pdf.setFontSize(11);
    pdf.text(`${category.toUpperCase()} : *`, MARGIN + 3, y + 6);
    y += 9;
  };

  const drawTableHeader = () => {
    let x = MARGIN;
    pdf.setFont("helvetica", "bold");
    pdf.setFontSize(7);
    columns.forEach((column, index) => {
      pdf.setFillColor(242, 244, 242);
      pdf.setDrawColor(190, 196, 191);
      pdf.rect(x, y, column.width, 7, "FD");
      pdf.setTextColor(55, 65, 58);
      const align = index === 2 ? "right" : "left";
      pdf.text(column.label, x + (index === 2 ? column.width - 2 : 2), y + 4.7, { align });
      x += column.width;
    });
    y += 7;
  };

  const drawExpenseRow = (expense) => {
    const description = [expense.description || "—", expense.reference]
      .filter(Boolean)
      .join(" | ");
    const descriptionLines = pdf.splitTextToSize(description, columns[1].width - 4);
    const rowHeight = Math.max(7, descriptionLines.length * ROW_LINE_HEIGHT + 3);
    if (y + rowHeight > pageHeight - BOTTOM_MARGIN) {
      pdf.addPage("a4", "portrait");
      drawPageHeader();
      drawCategoryTitle(expense.category);
      drawTableHeader();
    }

    let x = MARGIN;
    const values = [
      expense.date || "—",
      descriptionLines,
      expense.amountCents == null ? "" : fmtMoney(expense.amountCents / 100),
    ];
    pdf.setFont("helvetica", "normal");
    pdf.setFontSize(ROW_FONT_SIZE);
    pdf.setTextColor(45, 50, 46);
    columns.forEach((column, index) => {
      pdf.setDrawColor(215, 219, 216);
      pdf.rect(x, y, column.width, rowHeight);
      const options = index === 2 ? { align: "right" } : {};
      const textX = index === 2 ? x + column.width - 2 : x + 2;
      pdf.text(values[index], textX, y + 4.5, { ...options, lineHeightFactor: 1.1 });
      x += column.width;
    });
    y += rowHeight;
  };

  drawPageHeader();
  for (const group of report.groups) {
    if (y + 23 > pageHeight - BOTTOM_MARGIN) {
      pdf.addPage("a4", "portrait");
      drawPageHeader();
    }
    drawCategoryTitle(group.category);
    drawTableHeader();
    if (group.rows.length) {
      group.rows.forEach(drawExpenseRow);
    } else {
      const emptyExpense = {
        category: group.category,
        date: "",
        description: "No expenses recorded.",
        reference: "",
        amountCents: null,
      };
      drawExpenseRow(emptyExpense);
    }

    if (y + 8 > pageHeight - BOTTOM_MARGIN) {
      pdf.addPage("a4", "portrait");
      drawPageHeader();
      drawCategoryTitle(group.category);
      drawTableHeader();
    }
    pdf.setFont("helvetica", "bold");
    pdf.setFontSize(8);
    pdf.setTextColor(25, 35, 28);
    pdf.setFillColor(247, 248, 247);
    pdf.setDrawColor(190, 196, 191);
    pdf.rect(MARGIN, y, tableWidth, 8, "FD");
    pdf.text(`TOTAL ${group.category.toUpperCase()}`, MARGIN + 2, y + 5.2);
    pdf.text(fmtMoney(group.totalCents / 100), pageWidth - MARGIN - 2, y + 5.2, { align: "right" });
    y += 11;
  }

  if (y + 10 > pageHeight - BOTTOM_MARGIN) {
    pdf.addPage("a4", "portrait");
    drawPageHeader();
  }
  pdf.setFillColor(30, 65, 53);
  pdf.rect(MARGIN, y, tableWidth, 10, "F");
  pdf.setTextColor(255, 255, 255);
  pdf.setFont("helvetica", "bold");
  pdf.setFontSize(9);
  pdf.text("TOTAL OF LISTED CATEGORIES", MARGIN + 3, y + 6.5);
  pdf.text(fmtMoney(report.totalCents / 100), pageWidth - MARGIN - 3, y + 6.5, { align: "right" });

  for (let page = 1; page <= pdf.getNumberOfPages(); page += 1) {
    pdf.setPage(page);
    pdf.setFont("helvetica", "normal");
    pdf.setFontSize(7);
    pdf.setTextColor(110, 115, 111);
    pdf.text(`Page ${page} of ${pdf.getNumberOfPages()}`, pageWidth - MARGIN, pageHeight - 6, { align: "right" });
  }
  return pdf;
}

export async function downloadMonthlyExpenseReportPdf(expenses, month) {
  const pdf = await createMonthlyExpenseReportPdf(expenses, month);
  pdf.save(`${documentFilename("monthly-expenses-report", month)}.pdf`);
}
