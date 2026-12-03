import math
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP


def grv_line_total_quantity(line, accepted=None):
    accepted_quantity = float(line.get("accepted_quantity", 0) if accepted is None else accepted)
    container_count = float(line.get("container_count") or accepted_quantity)
    container_capacity = float(line.get("container_capacity") or 0)
    unit = str(line.get("unit") or "").strip().casefold()
    price_basis = line.get("price_basis")
    # KGR is the ERP's explicit per-kilogram unit, including legacy records
    # that were incorrectly saved with price_basis="per_container".
    if unit == "kgr" and container_capacity > 0:
        return container_count * container_capacity
    if price_basis == "per_unit":
        return container_count * container_capacity
    if price_basis == "per_container":
        return container_count
    return accepted_quantity


def grv_line_total_value(line):
    return Decimal(str(recalculate_grv_line(line)["total_value"]))

def raw_material_line_total_value(line):
    accepted = _grv_decimal(line.get("accepted_quantity"), "accepted quantity")
    unit_cost = _grv_decimal(line.get("unit_cost"), "unit cost")
    value = (accepted * unit_cost).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    return _grv_float(value, "line total")

def _grv_decimal(value, name):
    try:
        result = Decimal(str(value or 0))
    except (InvalidOperation, TypeError, ValueError) as error:
        raise ValueError(f"GRV {name} must be a valid number") from error
    if not result.is_finite() or result < 0:
        raise ValueError(f"GRV {name} must be finite and non-negative")
    return result


def _grv_float(value, name):
    try:
        result = float(value)
    except (OverflowError, TypeError, ValueError) as error:
        raise ValueError(f"GRV {name} is outside the supported range") from error
    if not math.isfinite(result):
        raise ValueError(f"GRV {name} is outside the supported range")
    return result


def recalculate_grv_line(line):
    accepted = _grv_decimal(line.get("accepted_quantity"), "accepted quantity")
    count = _grv_decimal(line.get("container_count") or accepted, "container count")
    unit = str(line.get("unit") or "").strip().casefold()
    price_basis = line.get("price_basis")
    capacity = _grv_decimal(line.get("container_capacity"), "container capacity")
    unit_capacity = unit in {
        "kg", "kgs", "kgr", "kilogram", "kilograms",
        "l", "liter", "liters", "litre", "litres",
    }
    if capacity == 0 and (price_basis == "per_unit" or unit_capacity):
        size = line.get("size")
        if size not in (None, ""):
            capacity = _grv_decimal(size, "container capacity")

    if unit == "kgr":
        price_basis = "per_unit"
    elif price_basis not in {"per_unit", "per_container"}:
        price_basis = "per_unit" if unit_capacity and capacity > 0 else "per_container"

    if price_basis == "per_unit":
        stored_quantity = _grv_decimal(line.get("total_quantity"), "total quantity")
        quantity = count * capacity if capacity > 0 else stored_quantity or accepted
    else:
        quantity = count
    unit_cost = _grv_decimal(line.get("unit_cost"), "unit cost")
    total_value = (quantity * unit_cost).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    return {
        **line,
        "container_count": _grv_float(count, "container count"),
        "container_capacity": _grv_float(capacity, "container capacity"),
        "price_basis": price_basis,
        "total_quantity": _grv_float(quantity, "total quantity"),
        "total_value": _grv_float(total_value, "line total"),
    }


def recalculate_grv_totals(grv):
    raw_nonchemical = (
        grv.get("purpose") == "raw_material"
        and not grv.get("is_chemical")
    )
    lines = [
        {
            **line,
            "total_value": raw_material_line_total_value(line),
        }
        if raw_nonchemical
        and str(line.get("category") or "").strip().casefold() != "chemical"
        else recalculate_grv_line(line)
        for line in grv.get("items", [])
    ]
    subtotal = sum(
        (Decimal(str(line["total_value"])) for line in lines),
        Decimal("0"),
    ).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    freight = _grv_decimal(grv.get("freight_cost"), "freight cost")
    vat_rate = _grv_decimal(grv.get("vat_rate"), "VAT rate")
    if vat_rate > 100:
        raise ValueError("GRV VAT rate cannot exceed 100%")
    taxable_subtotal = subtotal + freight
    vat_amount = (taxable_subtotal * vat_rate / Decimal("100")).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP,
    )
    calculated_total = taxable_subtotal + vat_amount
    override = grv.get("total_including_vat_override")
    total = (
        _grv_decimal(override, "total including VAT override").quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP,
        )
        if override is not None else calculated_total
    )
    result = {
        "items": lines,
        "subtotal_accepted_value": _grv_float(subtotal, "accepted subtotal"),
        "taxable_subtotal": _grv_float(taxable_subtotal, "taxable subtotal"),
        "vat_amount": _grv_float(vat_amount, "VAT amount"),
        "freight_cost": _grv_float(freight, "freight cost"),
        "total_including_vat": _grv_float(total, "total including VAT"),
    }
    if override is not None:
        result["total_including_vat_override"] = _grv_float(
            total, "total including VAT override",
        )
    return result


def validate_grv_line_quantities(line, *, remaining=None):
    actual = float(line.get("actual_received_quantity", 0))
    accepted = float(line.get("accepted_quantity", 0))
    rejected = float(line.get("rejected_quantity", 0))
    damaged = float(line.get("damaged_quantity", 0))
    unit_cost = float(line.get("unit_cost", 0))
    values = (actual, accepted, rejected, damaged, unit_cost)
    if any(not math.isfinite(value) or value < 0 for value in values):
        raise ValueError("GRV quantities and unit cost must be finite and non-negative")
    actual_decimal = Decimal(str(actual))
    accepted_decimal = Decimal(str(accepted))
    rejected_decimal = Decimal(str(rejected))
    damaged_decimal = Decimal(str(damaged))
    unit_cost_decimal = Decimal(str(unit_cost))
    # Goods with no rejection recorded are accepted, otherwise they would never reach stock.
    if accepted_decimal == 0 and rejected_decimal == 0 and actual_decimal > 0:
        accepted = float(actual_decimal)
        accepted_decimal = actual_decimal
    if accepted_decimal + rejected_decimal > actual_decimal:
        raise ValueError("Accepted and rejected quantities cannot exceed actual received quantity")
    if damaged_decimal > rejected_decimal:
        raise ValueError("Damaged quantity cannot exceed rejected quantity")
    if remaining is not None and actual_decimal > Decimal(str(remaining)):
        raise ValueError(f"Actual received quantity cannot exceed the remaining quantity ({remaining:g})")
    container_count = float(line.get("container_count") or accepted)
    container_capacity = float(line.get("container_capacity") or 0)
    price_basis = line.get("price_basis")
    total_quantity = grv_line_total_quantity({
        **line,
        "accepted_quantity": accepted,
        "container_count": container_count,
        "container_capacity": container_capacity,
    }, accepted=accepted)
    total_quantity_decimal = Decimal(str(total_quantity if math.isfinite(total_quantity) else 0))
    total_value = (total_quantity_decimal * unit_cost_decimal).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP,
    )
    return {
        "actual_received_quantity": actual,
        "accepted_quantity": accepted,
        "rejected_quantity": rejected,
        "damaged_quantity": damaged,
        "unit_cost": unit_cost,
        "container_count": container_count,
        "container_capacity": container_capacity,
        "total_quantity": float(total_quantity_decimal),
        "price_basis": price_basis,
        "total_value": float(total_value),
    }


def aggregate_accepted_stock_lines(lines):
    grouped = {}
    for line in lines:
        quantity = float(line.get("accepted_quantity", 0))
        if quantity <= 0:
            continue
        stock_id = line["stock_id"]
        row = grouped.setdefault(stock_id, {
            "stock_id": stock_id,
            "product": line["product"],
            "size": line.get("size", ""),
            "quantity": 0.0,
            "total_value": 0.0,
        })
        row["quantity"] = round(row["quantity"] + quantity, 4)
        line_value = Decimal(str(line.get("total_value", quantity * float(line.get("unit_cost", 0))))).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP,
        )
        row["total_value"] = float(
            (Decimal(str(row["total_value"])) + line_value).quantize(
                 Decimal("0.01"), rounding=ROUND_HALF_UP,
             )
        )
    for row in grouped.values():
        row["unit_cost"] = (
            float(
                (Decimal(str(row["total_value"])) / Decimal(str(row["quantity"]))).quantize(
                    Decimal("0.0001"), rounding=ROUND_HALF_UP,
                )
            ) if row["quantity"] else 0
        )
    return list(grouped.values())


def grv_confirmation_status(lines, purchase_order_complete):
    has_discrepancy = any(
        line.get("rejected_quantity", 0) > 0
        or line.get("damaged_quantity", 0) > 0
        for line in lines
    )
    if has_discrepancy:
        return "discrepancy"
    return "completed" if purchase_order_complete else "partially_received"
