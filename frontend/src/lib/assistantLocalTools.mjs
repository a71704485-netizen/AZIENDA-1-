export function selectAssistantLocalTools(message, tools) {
  const query = String(message).toLocaleLowerCase("it-IT")
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "");
  const greeting = query.replace(/[.,!?;:]/g, "").trim();
  if (/^(ciao|salve|buongiorno|buonasera|buonanotte|hi|hello|hey)$/.test(greeting)) {
    return [];
  }

  const names = new Set();
  const add = (...items) => items.forEach((item) => names.add(item));
  const has = (...terms) => terms.some((term) => query.includes(term));
  const mutation = has(
    "crea", "creare", "registra", "aggiungi", "aggiungere",
    "modifica", "cambia", "cambiare", "aggiorna", "update", "change",
    "metti", "inserisci", "sposta", "rimuovi", "togli",
  );
  const invoice = has("invoice", "fattur", "quotation", "preventiv", "quote");
  const customer = has("customer", "client");
  const stock = has("stock", "magazzin", "prodot", "product", "quantit", "prezz", "price");
  const order = has("order", "ordin");
  const expense = has("expense", "spes");
  const grv = has("grv", "merce ricevuta", "goods received");
  const salary = has("salary", "stipend", "salari", "payroll", "employee", "dipendent");
  const payment = has("payment", "pagament", "incass");
  const audit = has("audit", "registro modifiche");
  const report = has("report", "rapporto", "pdf", "esport", "export");
  const metrics = has(
    "debito", "debit", "owe", "owed", "outstanding", "saldo", "fatturato",
    "profit", "utile", "totale", "total", "finanziar",
  ) || /\bquanto\b|\bquanti\b/.test(query);

  if (invoice) add("search_invoices", "get_invoice", "show_erp_record");
  if (customer) add("search_customers", "get_customer_summary");
  if (stock) add("search_stock", "get_price", "get_prices_both_zones");
  if (order) add("search_orders", "show_erp_record");
  if (expense || grv || payment || salary) add("show_erp_record");
  if (salary) add("calculate_salaries");
  if (metrics) add("get_business_metrics");
  if (audit) add("get_audit");
  if (report) add("export_report");

  if (mutation) {
    if (invoice) add("create_invoice", "create_quotation");
    if (customer) add("create_customer", "update_customer");
    if (stock) add("stock_movement", "create_stock", "update_stock");
    if (order) add("create_order");
    if (expense) add("create_expense");
  }

  if (names.size === 0) {
    add(
      "search_customers",
      "get_customer_summary",
      "search_invoices",
      "search_stock",
      "show_erp_record",
      "get_business_metrics",
      "calculate_salaries",
    );
  }
  return tools.filter((tool) => names.has(tool.function.name));
}
