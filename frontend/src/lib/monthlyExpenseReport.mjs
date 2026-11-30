export const MONTHLY_EXPENSE_CATEGORIES = [
  "Factory Expenses",
  "Diesel",
  "General",
  "Personal Car",
  "Home",
  "Salaries",
  "Maintenance",
  "Fuel",
];

const toCents = (amount) => {
  const value = Number(amount);
  return Number.isFinite(value) ? Math.round(value * 100) : 0;
};

export function buildMonthlyExpenseReport(expenses, month) {
  const selectedExpenses = (expenses || []).filter((expense) => (
    !!month
    && (expense.date || "").startsWith(month)
    && !expense.voided
    && !expense.archived
  ));
  const groups = MONTHLY_EXPENSE_CATEGORIES.map((category) => {
    const rows = selectedExpenses
      .filter((expense) => expense.category === category)
      .sort((first, second) => (
        String(first.date || "").localeCompare(String(second.date || ""))
        || String(first.description || "").localeCompare(String(second.description || ""))
      ))
      .map((expense) => ({ ...expense, amountCents: toCents(expense.amount) }));
    return {
      category,
      rows,
      totalCents: rows.reduce((total, expense) => total + expense.amountCents, 0),
    };
  });

  return {
    groups,
    totalCents: groups.reduce((total, group) => total + group.totalCents, 0),
  };
}
