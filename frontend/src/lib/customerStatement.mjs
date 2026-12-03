const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

export const STATEMENT_PERIODS = [
  ["this_month", "This month"],
  ["previous_month", "Previous month"],
  ["last_3_months", "Last 3 months"],
  ["last_6_months", "Last 6 months"],
  ["this_year", "This year"],
  ["custom", "Custom date range"],
];

export const statementMoney = (value) => {
  const amount = Number(value) || 0;
  const text = Math.abs(amount).toLocaleString("en-US", {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  });
  return amount < 0 ? `-R ${text}` : `R ${text}`;
};

export const statementDate = (iso) => {
  const match = /^(\d{4})-(\d{2})-(\d{2})/.exec(String(iso || ""));
  return match ? `${match[3]} ${MONTHS[Number(match[2]) - 1] || match[2]} ${match[1]}` : String(iso || "");
};

export const statementPeriodText = (period) => (
  `${statementDate(period?.start_date)} - ${statementDate(period?.end_date)}`
);

export const statementAddressLines = (customer) => (
  [customer?.address, customer?.city].map((line) => String(line || "").trim()).filter(Boolean)
);

export const statementCompanyLines = (company) => [
  company?.address,
  company?.telephone ? `Tel: ${company.telephone}` : "",
  company?.email,
  company?.tax_number ? `VAT No: ${company.tax_number}` : "",
].map((line) => String(line || "").trim()).filter(Boolean);

export const statementFileName = (statement, extension) => {
  const safe = (value) => String(value || "")
    .normalize("NFKD")
    .replace(/[\u0300-\u036f]/g, "")
    .replace(/[^A-Za-z0-9]+/g, "_")
    .replace(/^_+|_+$/g, "");
  return [
    "Statement",
    safe(statement.customer?.name) || "Customer",
    statement.period?.start_date,
    statement.period?.end_date,
  ].filter(Boolean).join("_") + `.${extension}`;
};
