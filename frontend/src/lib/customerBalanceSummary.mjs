const toCents = (amount) => {
  const value = Number(amount);
  return Number.isFinite(value) ? Math.round(value * 100) : 0;
};

export const calculateCustomerCombinedBalanceCents = (
  customer,
  standardInvoices,
  expressInvoices,
) => {
  const customerId = customer?.id;
  const invoiceBalanceCents = [...(standardInvoices || []), ...(expressInvoices || [])].reduce(
    (total, invoice) => !customerId
      || invoice.customer_id !== customerId
      || ["void", "draft"].includes(invoice.status)
      ? total
      : total + toCents(invoice.outstanding),
    0,
  );
  return invoiceBalanceCents + toCents(customer?.other_balance);
};

export const buildCustomerBalanceRows = (customers, invoices) => {
  const balances = {};
  (invoices || []).forEach((invoice) => {
    if (!["void", "draft"].includes(invoice.status) && invoice.customer_id) {
      balances[invoice.customer_id] = (balances[invoice.customer_id] || 0) + toCents(invoice.outstanding);
    }
  });
  (customers || []).forEach((customer) => {
    balances[customer.id] = (balances[customer.id] || 0) + toCents(customer.other_balance);
  });

  return (customers || [])
    .map((customer) => ({ customer, balanceCents: balances[customer.id] || 0 }))
    .sort((first, second) => (
      Number(first.balanceCents === 0) - Number(second.balanceCents === 0)
      || String(first.customer.name || "").localeCompare(
        String(second.customer.name || ""),
        undefined,
        { sensitivity: "base" },
      )
    ));
};
