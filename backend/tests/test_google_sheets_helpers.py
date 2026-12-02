import pytest

from google_sheets import (
    GoogleSheetsError,
    _service_account,
    contains_formula,
    map_sheet_row,
    normalize_spreadsheet_id,
    parse_sheet_values,
)


def test_normalize_spreadsheet_id_accepts_id_and_url():
    spreadsheet_id = "1Abcdefghijklmnopqrstuvwx_123456"

    assert normalize_spreadsheet_id(spreadsheet_id) == spreadsheet_id
    assert normalize_spreadsheet_id(
        f"https://docs.google.com/spreadsheets/d/{spreadsheet_id}/edit#gid=0"
    ) == spreadsheet_id


def test_normalize_spreadsheet_id_rejects_non_sheet_urls():
    with pytest.raises(ValueError):
        normalize_spreadsheet_id("https://example.com/not-a-spreadsheet")


def test_service_account_rejects_non_object_credentials(monkeypatch):
    monkeypatch.setenv("GOOGLE_SHEETS_SERVICE_ACCOUNT_JSON", "[]")

    with pytest.raises(GoogleSheetsError, match="configuration is invalid"):
        _service_account()


def test_parse_and_map_sheet_rows_ignores_blank_rows_and_reports_unknown_headers():
    headers, rows = parse_sheet_values([
        ["ID", "Name", "Balance"],
        ["customer-1", "Test Customer", "1800"],
        ["", "", ""],
    ])

    mapped, unknown = map_sheet_row(headers, rows[0][1], {"id", "name"})

    assert rows[0][0] == 2
    assert mapped == {"id": "customer-1", "name": "Test Customer"}
    assert unknown == ["Balance"]


def test_parse_sheet_values_enforces_the_import_row_limit():
    rows = [["ID"], *[[str(index)] for index in range(5000)]]

    _, parsed = parse_sheet_values(rows)
    assert len(parsed) == 5000

    with pytest.raises(ValueError, match="at most 5,000"):
        parse_sheet_values([*rows, ["5000"]])


def test_formula_cells_are_detected_without_treating_literal_values_as_formulas():
    assert contains_formula(["=SUM(A1:A2)", "text"])
    assert not contains_formula(["R1,800.00", "text"])
