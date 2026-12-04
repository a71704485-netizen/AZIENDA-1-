export function quotationValidUntil(date) {
  const match = /^(\d{4})-(\d{2})-(\d{2})$/.exec(String(date || ""));
  if (!match) return "";

  const [, year, month, day] = match;
  const issuedDate = new Date(Date.UTC(Number(year), Number(month) - 1, Number(day)));
  if (issuedDate.toISOString().slice(0, 10) !== date) return "";

  issuedDate.setUTCDate(issuedDate.getUTCDate() + 7);
  return issuedDate.toISOString().slice(0, 10);
}

export function quotationAvailabilityStatus(validUntil, issueDate, currentDate) {
  const expiryDate = validUntil || quotationValidUntil(issueDate);
  if (!expiryDate || !quotationValidUntil(expiryDate) || !quotationValidUntil(currentDate)) return "expired";
  return expiryDate < currentDate ? "expired" : "available";
}

export const QUOTATION_STATUS_META = {
  available: { label: "Available", cls: "bg-emerald-50 text-emerald-700 border-emerald-200" },
  expired: { label: "Change Validity Date", cls: "bg-red-50 text-red-700 border-red-200" },
};

export function formatQuotationDate(date) {
  const match = /^(\d{4})-(\d{2})-(\d{2})$/.exec(String(date || ""));
  return match ? `${match[3]}/${match[2]}/${match[1]}` : "";
}