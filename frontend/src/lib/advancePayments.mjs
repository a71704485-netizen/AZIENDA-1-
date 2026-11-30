export const availableAdvancePayment = (payments, express) => {
  const total = (Array.isArray(payments) ? payments : []).reduce((sum, payment) => {
    if (
      !payment.advance_payment
      || Boolean(payment.express) !== Boolean(express)
      || payment.reversed
      || payment.archived
    ) return sum;
    const available = Number(payment.available_amount);
    return Number.isFinite(available) && available > 0 ? sum + available : sum;
  }, 0);

  return Math.round(total * 100) / 100;
};
