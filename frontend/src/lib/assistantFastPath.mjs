function normalizeText(value) {
  return String(value || "")
    .toLocaleLowerCase("it-IT")
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .replace(/\s+/g, " ")
    .trim();
}

function isGreeting(query) {
  return /^(ciao|salve|buongiorno|buonasera|buonanotte|hi|hello|hey)[.!?]*$/.test(query);
}

function parseExpense(query) {
  const marker = /(?:metti|registra|aggiungi|crea|inserisci)\s+(?:in\s+)?(?:un(?:a)?\s+)?(?:expense|spesa)\b|(?:record|add|create)\s+(?:an?\s+)?expense\b/i;
  const match = marker.exec(query);
  if (!match) return null;

  const remainder = query.slice(match.index + match[0].length).trim();
  const amountPattern = /(?<![\w.])(?:\d{1,3}(?:,\d{3})+(?:\.\d{1,2})?|\d+(?:[.,]\d{1,2})?)(?!\w)/g;
  const amounts = [...remainder.matchAll(amountPattern)];
  const amountMatch = amounts.at(-1);
  if (!amountMatch) return null;

  const rawAmount = amountMatch[0];
  let normalizedAmount = rawAmount;
  if (rawAmount.includes(",") && rawAmount.includes(".")) {
    normalizedAmount = rawAmount.replaceAll(",", "");
  } else if (rawAmount.includes(",")) {
    const decimalDigits = rawAmount.length - rawAmount.lastIndexOf(",") - 1;
    normalizedAmount = decimalDigits === 3
      ? rawAmount.replaceAll(",", "")
      : rawAmount.replace(",", ".");
  }
  const amount = Number(normalizedAmount);
  if (!Number.isFinite(amount) || amount <= 0) return null;
  const description = remainder.slice(0, amountMatch.index).replace(/[\s,;:.-]+$/, "").trim();
  if (!description) return null;
  return { type: "create_expense", arguments: { description, amount } };
}

function parseRecord(query) {
  const request = /\b(mostra|mostrami|visualizza|show|display|latest|last|ultimo|ultima|tutte|tutti|all)\b/.test(query);
  if (!request) return null;

  const today = /\b(oggi|today)\b/.test(query);
  const expense = /\b(expense|expenses|spesa|spese)\b/.test(query);
  const invoice = /\b(invoice|invoices|fattura|fatture)\b/.test(query);
  const payment = /\b(payment|payments|pagamento|pagamenti|incasso|incassi)\b/.test(query);
  const order = /\b(order|orders|ordine|ordini)\b/.test(query);
  const grv = /\bgrv\b/.test(query);
  const salary = /\b(salary|stipendio|stipendi|salario|salari)\b/.test(query);

  if (today && expense && invoice) {
    return { type: "show_record", arguments: { resource: "today_financial_records" }, label: "le spese, fatture e i pagamenti di oggi" };
  }
  if (today && expense) {
    return { type: "show_record", arguments: { resource: "expenses_today" }, label: "le spese di oggi" };
  }
  if (today && invoice) {
    return { type: "show_record", arguments: { resource: "invoices_today" }, label: "le fatture di oggi" };
  }
  if (today && payment) {
    return { type: "show_record", arguments: { resource: "payments_today" }, label: "i pagamenti di oggi" };
  }

  if (salary) {
    const employee = query.match(/\b(?:salary|stipendio|salario)\s+(?:di|for|per)\s+(.+?)(?:\s+(?:oggi|today|questa settimana|this week))?[.!?]*$/);
    if (!employee?.[1]) return null;
    return {
      type: "show_record",
      arguments: { resource: "employee_salary", employee_name: employee[1].trim() },
      label: `lo stipendio di ${employee[1].trim()}`,
    };
  }

  if (expense) return { type: "show_record", arguments: { resource: "expense" }, label: "l'ultimo expense" };
  if (invoice && !/\b\d{3,}\b/.test(query)) return { type: "show_record", arguments: { resource: "invoice" }, label: "l'ultima invoice" };
  if (order) return { type: "show_record", arguments: { resource: "order" }, label: "l'ultimo ordine" };
  if (grv) return { type: "show_record", arguments: { resource: "grv" }, label: "l'ultimo GRV" };
  if (payment) return { type: "show_record", arguments: { resource: "latest_payment" }, label: "l'ultimo pagamento" };
  return null;
}

export function detectAssistantFastPath(message) {
  const query = normalizeText(message);
  if (isGreeting(query)) return { type: "greeting" };
  return parseExpense(query) || parseRecord(query);
}

function money(value) {
  const amount = Number(value);
  return Number.isFinite(amount)
    ? new Intl.NumberFormat("en-ZA", { style: "currency", currency: "ZAR" }).format(amount)
    : "amount unavailable";
}

function dateLabel(value) {
  if (!value) return "";
  const parsed = new Date(value);
  return Number.isNaN(parsed.getTime()) ? String(value) : parsed.toLocaleDateString("en-ZA");
}

function formatOneRecord(resource, record) {
  if (!record || typeof record !== "object") return "";
  if (resource === "expense") {
    return `Latest expense: ${record.description || "Expense"} — ${money(record.amount)}${record.date ? `, ${dateLabel(record.date)}` : ""}${record.payment_method ? `, ${record.payment_method}` : ""}.`;
  }
  if (resource === "invoice") {
    return `Invoice ${record.number || ""}${record.customer_name ? ` for ${record.customer_name}` : ""}: ${money(record.total)}${record.status ? `, ${record.status}` : ""}${record.date ? `, ${dateLabel(record.date)}` : ""}.`;
  }
  if (resource === "order") {
    return `Order ${record.reference || ""}${record.customer_name ? ` for ${record.customer_name}` : ""}${record.status ? `, ${record.status}` : ""}${record.expected_ship_date ? `, expected ${dateLabel(record.expected_ship_date)}` : ""}.`;
  }
  if (resource === "grv") {
    return `Latest GRV ${record.grv_number || ""}${record.supplier_name ? ` from ${record.supplier_name}` : ""}: ${money(record.total_including_vat)}${record.status ? `, ${record.status}` : ""}.`;
  }
  if (resource === "employee_salary") {
    return `${record.name || "Employee"}: net salary ${money(record.net_salary)} for ${dateLabel(record.period_start)}–${dateLabel(record.period_end)}.`;
  }
  return "";
}

export function formatAssistantFastRecord(result) {
  const payload = result?.record;
  if (!payload) return "";
  if (payload.resource === "today_financial_records") {
    return (payload.record?.sections || [])
      .map((section) => formatAssistantFastRecord({ record: section }))
      .filter(Boolean)
      .join("\n");
  }
  const record = payload.record;
  if (Array.isArray(record?.records)) {
    const resource = payload.resource;
    if (!record.records.length) return `No ${resource.replaceAll("_", " ")} found for ${dateLabel(record.date)}.`;
    const rows = record.records.slice(0, 10).map((item) => {
      if (resource === "payments_today" || resource === "latest_payment") {
        return `• ${item.customer_name || "Payment"}: ${money(item.amount)}${item.invoice_number ? ` (${item.invoice_number})` : ""}${item.method ? `, ${item.method}` : ""}`;
      }
      if (resource === "invoices_today") {
        return `• ${item.number || "Invoice"}${item.customer_name ? ` — ${item.customer_name}` : ""}: ${money(item.total)}`;
      }
      return `• ${item.description || "Expense"}: ${money(item.amount)}`;
    });
    const title = resource.replaceAll("_", " ");
    const total = record.total_amount == null ? "" : ` Total: ${money(record.total_amount)}.`;
    return `${title} (${record.records.length})${total}\n${rows.join("\n")}`;
  }
  return formatOneRecord(payload.resource, record);
}
