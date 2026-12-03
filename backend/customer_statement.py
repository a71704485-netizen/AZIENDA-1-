"""Read-only customer statement calculations.

The statement is derived from existing invoice and payment records and never
writes to them. A customer's ledger is: invoices (debit) minus payments received
(credit). Payments that were applied from an advance payment are not counted a
second time: the advance payment itself is the credit.
"""
from calendar import monthrange
from datetime import date, datetime, timezone
from decimal import Decimal, ROUND_HALF_UP
from zoneinfo import ZoneInfo

PERIODS = ("this_month", "previous_month", "last_3_months", "last_6_months", "this_year", "custom")
PERIOD_LABELS = {
    "this_month": "This month",
    "previous_month": "Previous month",
    "last_3_months": "Last 3 months",
    "last_6_months": "Last 6 months",
    "this_year": "This year",
    "custom": "Custom range",
}
CENT = Decimal("0.01")
EXCLUDED_INVOICE_STATUSES = ("void", "draft")
LEDGER_TIMEZONE = ZoneInfo("Africa/Johannesburg")


def _money(value):
    return Decimal(str(value or 0)).quantize(CENT, rounding=ROUND_HALF_UP)


def _shift_months(day, months):
    index = day.year * 12 + day.month - 1 + months
    year, month = divmod(index, 12)
    return date(year, month + 1, 1)


def resolve_period(period, today, start_date=None, end_date=None):
    """Return (start, end) inclusive dates for a statement period."""
    if period not in PERIODS:
        raise ValueError("Select a valid statement period")
    first_of_month = today.replace(day=1)
    if period == "this_month":
        return first_of_month, today
    if period == "previous_month":
        start = _shift_months(first_of_month, -1)
        return start, start.replace(day=monthrange(start.year, start.month)[1])
    if period == "last_3_months":
        return _shift_months(first_of_month, -2), today
    if period == "last_6_months":
        return _shift_months(first_of_month, -5), today
    if period == "this_year":
        return date(today.year, 1, 1), today
    if not start_date or not end_date:
        raise ValueError("Select both a start date and an end date")
    try:
        start, end = date.fromisoformat(start_date), date.fromisoformat(end_date)
    except ValueError:
        raise ValueError("Dates must use the YYYY-MM-DD format")
    if end < start:
        raise ValueError("The end date cannot be before the start date")
    return start, end


def record_date(value, fallback=None):
    """Normalise a stored date (ISO string or datetime) to a local YYYY-MM-DD string."""
    for candidate in (value, fallback):
        if isinstance(candidate, datetime):
            moment = candidate if candidate.tzinfo else candidate.replace(tzinfo=timezone.utc)
            return moment.astimezone(LEDGER_TIMEZONE).date().isoformat()
        if isinstance(candidate, str) and candidate.strip():
            text = candidate.strip()
            if len(text) > 10:
                try:
                    moment = datetime.fromisoformat(text.replace("Z", "+00:00"))
                    if moment.tzinfo:
                        return moment.astimezone(LEDGER_TIMEZONE).date().isoformat()
                except ValueError:
                    pass
            try:
                return date.fromisoformat(text[:10]).isoformat()
            except ValueError:
                continue
    return ""


def _invoice_description(invoice):
    if invoice.get("opening_balance"):
        return "Balance brought forward"
    if invoice.get("reference"):
        return str(invoice["reference"])
    parts = []
    for item in invoice.get("items") or []:
        label = " ".join(
            str(item.get(key)).strip() for key in ("category", "size") if item.get(key)
        ) or str(item.get("description") or "").strip()
        if label:
            quantity = item.get("qty")
            quantity = int(quantity) if isinstance(quantity, (int, float)) and float(quantity).is_integer() else quantity
            parts.append(f"{quantity} x {label}" if quantity else label)
    if not parts:
        return "Invoice"
    text = "; ".join(parts[:2])
    return f"{text}; +{len(parts) - 2} more" if len(parts) > 2 else text


def _payment_description(payment):
    description = "Advance payment received" if payment.get("advance_payment") else "Payment received"
    if payment.get("method"):
        description += f" - {payment['method']}"
    if payment.get("reference"):
        description += f" (Ref: {payment['reference']})"
    return description


def build_statement(customer, invoices, payments, start, end):
    """Build a statement for [start, end] from the customer's existing records."""
    start_text, end_text = start.isoformat(), end.isoformat()
    entries = []
    invoice_ids = set()
    paid_per_invoice = {}
    for invoice in invoices:
        if invoice.get("status") in EXCLUDED_INVOICE_STATUSES or invoice.get("archived"):
            continue
        invoice_ids.add(invoice.get("id"))
        entries.append({
            "date": record_date(invoice.get("date"), invoice.get("created_at")),
            "order": 0,
            "created": str(invoice.get("created_at") or ""),
            "type": "Opening Balance" if invoice.get("opening_balance") else (
                "Express Invoice" if invoice.get("invoice_type") == "express" else "Invoice"
            ),
            "reference": invoice.get("number") or "",
            "description": _invoice_description(invoice),
            "debit": _money(invoice.get("total")),
            "credit": Decimal("0"),
        })

    for payment in payments:
        if (
            payment.get("reversed") or payment.get("archived")
            or payment.get("other_balance_payment")
        ):
            continue
        invoice_id = payment.get("invoice_id")
        if invoice_id:
            if invoice_id not in invoice_ids:
                continue
            paid_per_invoice[invoice_id] = (
                paid_per_invoice.get(invoice_id, Decimal("0")) + _money(payment.get("amount"))
            )
        if payment.get("advance_allocation"):
            continue
        amount = _money(payment.get("amount"))
        if amount <= 0:
            continue
        entries.append({
            "date": record_date(payment.get("date"), payment.get("created_at")),
            "order": 1,
            "created": str(payment.get("created_at") or ""),
            "type": "Advance Payment" if payment.get("advance_payment") else "Payment",
            "reference": payment.get("invoice_number") or payment.get("reference") or "",
            "description": _payment_description(payment),
            "debit": Decimal("0"),
            "credit": amount,
        })

    entries = [entry for entry in entries if entry["date"]]
    entries.sort(key=lambda entry: (entry["date"], entry["order"], entry["created"], entry["reference"]))

    opening = sum(
        (entry["debit"] - entry["credit"] for entry in entries if entry["date"] < start_text),
        Decimal("0"),
    )
    running = opening
    transactions = []
    total_invoices = total_payments = Decimal("0")
    for entry in entries:
        if not start_text <= entry["date"] <= end_text:
            continue
        running += entry["debit"] - entry["credit"]
        total_invoices += entry["debit"]
        total_payments += entry["credit"]
        transactions.append({
            "date": entry["date"],
            "type": entry["type"],
            "reference": entry["reference"],
            "description": entry["description"],
            "debit": float(entry["debit"]),
            "credit": float(entry["credit"]),
            "balance": float(running),
        })

    warnings = []
    mismatched = sorted(
        str(invoice.get("number") or invoice.get("id"))
        for invoice in invoices
        if invoice.get("id") in invoice_ids
        and _money(invoice.get("amount_paid")) != paid_per_invoice.get(invoice.get("id"), Decimal("0"))
    )
    if mismatched:
        warnings.append(
            "Payments recorded against these invoices do not match the invoice paid amount: "
            + ", ".join(mismatched[:10])
        )

    other_balance = _money(customer.get("other_balance"))
    return {
        "customer": {
            key: customer.get(key) or ""
            for key in ("id", "name", "client_number", "phone", "email", "address", "city")
        },
        "summary": {
            "opening_balance": float(opening),
            "total_invoices": float(total_invoices),
            "total_payments": float(total_payments),
            "closing_balance": float(running),
            "other_balance": float(other_balance) if other_balance > 0 else 0,
        },
        "transactions": transactions,
        "warnings": warnings,
    }
