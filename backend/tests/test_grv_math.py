import asyncio

import pytest

from grv_math import (
    aggregate_accepted_stock_lines,
    grv_confirmation_status,
    recalculate_grv_totals,
    raw_material_line_total_value,
    validate_grv_line_quantities,
)


def test_grv_accepts_received_goods_when_nothing_is_rejected():
    result = validate_grv_line_quantities({
        "actual_received_quantity": 10, "accepted_quantity": 0,
        "rejected_quantity": 0, "damaged_quantity": 0, "unit_cost": 5,
    })
    assert result["accepted_quantity"] == 10
    assert result["total_value"] == 50

    fully_rejected = validate_grv_line_quantities({
        "actual_received_quantity": 10, "accepted_quantity": 0,
        "rejected_quantity": 10, "damaged_quantity": 0,
    })
    assert fully_rejected["accepted_quantity"] == 0


def test_grv_rejects_accepted_and_rejected_quantity_over_actual():
    with pytest.raises(ValueError, match="cannot exceed actual"):
        validate_grv_line_quantities({
            "actual_received_quantity": 5,
            "accepted_quantity": 4,
            "rejected_quantity": 2,
            "damaged_quantity": 0,
            "unit_cost": 10,
        })


def test_grv_rejects_damaged_quantity_above_rejected_quantity():
    with pytest.raises(ValueError, match="cannot exceed rejected"):
        validate_grv_line_quantities({
            "actual_received_quantity": 5,
            "accepted_quantity": 3,
            "rejected_quantity": 2,
            "damaged_quantity": 3,
            "unit_cost": 10,
        })


def test_grv_calculates_accepted_value_and_limits_po_receipt():
    result = validate_grv_line_quantities({
        "actual_received_quantity": 5,
        "accepted_quantity": 3,
        "rejected_quantity": 2,
        "damaged_quantity": 1,
        "unit_cost": 12.5,
    }, remaining=5)

    assert result["total_value"] == 37.5

    with pytest.raises(ValueError, match="remaining quantity"):
        validate_grv_line_quantities({
            "actual_received_quantity": 6,
            "accepted_quantity": 6,
            "rejected_quantity": 0,
            "damaged_quantity": 0,
            "unit_cost": 12.5,
        }, remaining=5)


def test_confirmed_grv_creates_one_stock_group_per_unique_stock_id():
    movements = aggregate_accepted_stock_lines([
        {"stock_id": "foam-910", "product": "Simple", "size": "910x100",
         "accepted_quantity": 2, "unit_cost": 100},
        {"stock_id": "foam-910", "product": "Simple", "size": "910x100",
         "accepted_quantity": 3, "unit_cost": 120},
        {"stock_id": "foam-1200", "product": "Simple", "size": "1200x100",
         "accepted_quantity": 1, "unit_cost": 150},
        {"stock_id": "foam-rejected", "product": "Simple", "size": "Rejected",
         "accepted_quantity": 0, "unit_cost": 90},
    ])

    assert len(movements) == 2
    assert movements[0]["stock_id"] == "foam-910"
    assert movements[0]["quantity"] == 5
    assert movements[0]["unit_cost"] == 112
    assert movements[1]["stock_id"] == "foam-1200"


def test_grv_status_tracks_discrepancies_and_partial_orders():
    lines = [{
        "rejected_quantity": 0,
        "damaged_quantity": 0,
    }]
    assert grv_confirmation_status(lines, purchase_order_complete=False) == "partially_received"
    assert grv_confirmation_status(lines, purchase_order_complete=True) == "completed"
    assert grv_confirmation_status(
        [{**lines[0], "rejected_quantity": 1}], purchase_order_complete=True,
    ) == "discrepancy"


def test_legacy_purchase_order_receiving_endpoint_is_disabled_without_database_writes():
    from fastapi import HTTPException
    from server import receive_purchase_order

    with pytest.raises(HTTPException) as error:
        asyncio.run(receive_purchase_order("po-legacy", user={"email": "worker@example.test"}))

    assert error.value.status_code == 409
    assert "Create and confirm a GRV" in error.value.detail



def test_kgr_always_uses_container_capacity_even_for_legacy_per_container_basis():
    result = validate_grv_line_quantities({
        "actual_received_quantity": 80,
        "accepted_quantity": 80,
        "rejected_quantity": 0,
        "damaged_quantity": 0,
        "container_count": 80,
        "container_capacity": 210,
        "unit": "KGR",
        "price_basis": "per_container",
        "unit_cost": 37.15,
        "total_value": 2972,
    })

    assert result["total_quantity"] == 16800
    assert result["total_value"] == 624120


@pytest.mark.parametrize("unit", ["kg", "KGR", "L", "pcs"])
def test_non_chemical_raw_material_value_uses_accepted_quantity_and_purchase_unit(unit):
    line = {
        "accepted_quantity": 20,
        "size": "20",
        "container_count": 20,
        "container_capacity": 20,
        "unit": unit,
        "unit_cost": 1050,
    }

    assert raw_material_line_total_value(line) == 21000
    result = recalculate_grv_totals({
        "purpose": "raw_material",
        "is_chemical": False,
        "items": [{**line, "total_value": 420000}],
        "total_including_vat": 500000,
    })
    assert result["items"][0]["total_value"] == 21000


def test_raw_material_value_rounds_to_cents_without_changing_quantity_or_unit_cost():
    line = {
        "accepted_quantity": 3,
        "actual_received_quantity": 4,
        "size": "20",
        "unit": "pcs",
        "unit_cost": 0.335,
    }

    assert raw_material_line_total_value(line) == 1.01
    result = recalculate_grv_totals({
        "purpose": "raw_material",
        "items": [{**line, "total_value": 1.02}],
    })
    saved = result["items"][0]
    assert saved["total_value"] == 1.01
    assert saved["actual_received_quantity"] == 4
    assert saved["accepted_quantity"] == 3
    assert saved["unit_cost"] == 0.335


def test_chemical_grv_value_keeps_existing_kgr_capacity_calculation():
    result = recalculate_grv_totals({
        "purpose": "raw_material",
        "is_chemical": True,
        "items": [{
            "accepted_quantity": 20,
            "container_count": 20,
            "container_capacity": 20,
            "unit": "KGR",
            "price_basis": "per_container",
            "unit_cost": 1050,
            "total_value": 21000,
        }],
    })

    assert result["items"][0]["total_value"] == 420000


def test_legacy_grv_recalculation_uses_container_size_freight_and_vat():
    totals = recalculate_grv_totals({
        "items": [{
            "accepted_quantity": 12,
            "container_count": 12,
            "size": "270",
            "unit": "KG",
            "unit_cost": 16,
            "total_value": 192,
        }],
        "freight_cost": 10500,
        "vat_rate": 15,
    })

    assert totals["items"][0]["total_value"] == 51840
    assert totals["subtotal_accepted_value"] == 51840
    assert totals["taxable_subtotal"] == 62340
    assert totals["vat_amount"] == 9351
    assert totals["total_including_vat"] == 71691


def test_legacy_grv_recalculation_keeps_per_container_basis_when_explicit():
    totals = recalculate_grv_totals({
        "items": [{
            "accepted_quantity": 12,
            "container_count": 12,
            "container_capacity": 270,
            "price_basis": "per_container",
            "unit": "KG",
            "unit_cost": 16,
        }],
        "vat_rate": 0,
    })

    assert totals["subtotal_accepted_value"] == 192
    assert totals["total_including_vat"] == 192


def test_grv_total_override_survives_recalculation_and_can_be_removed():
    grv = {
        "items": [{"accepted_quantity": 2, "unit_cost": 50}],
        "vat_rate": 15,
        "total_including_vat_override": 88552000,
    }

    totals = recalculate_grv_totals(grv)
    assert totals["subtotal_accepted_value"] == 100
    assert totals["vat_amount"] == 15
    assert totals["total_including_vat"] == 88552000
    assert totals["total_including_vat_override"] == 88552000
    assert recalculate_grv_totals({
        key: value for key, value in grv.items()
        if key != "total_including_vat_override"
    })["total_including_vat"] == 115
