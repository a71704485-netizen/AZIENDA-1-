export const canReinstateInvoicePayment = (payment, companyId) => Boolean(
  companyId === "superiqfoam"
  && payment?.reversed
  && !payment.archived
  && !payment.advance_payment
  && !payment.advance_allocation
  && !payment.other_balance_payment
  && payment.invoice_id,
);

export const invoicePaymentActionPath = (paymentId, action) =>
  `/payments/${paymentId}/${action === "reinstate_payment" ? "reinstate" : "reverse"}`;
