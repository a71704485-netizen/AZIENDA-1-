import test from "node:test";
import assert from "node:assert/strict";
import { getBlockCuttingReportRows } from "./blockCuttingReport.mjs";

test("daily block cutting report includes only the selected date", () => {
  const rows = getBlockCuttingReportRows([
    { block: "White", size: "900x100", date: "2026-11-30", pieces_recovered: 12 },
    { block: "White", size: "900x100", date: "2026-11-29", pieces_recovered: 99 },
    { block: "Black", size: "900x100", date: "2026-11-30", pieces_recovered: 4 },
    { block: "White", size: "900x100", date: "2026-11-30", pieces_recovered: 5, archived: true },
    { block: "White", size: "900x100", created_at: "2026-11-30T10:00:00Z", pieces_recovered: 3 },
  ], "2026-11-30");

  assert.deepEqual(rows, [
    { block: "Black", size: "900x100", quantity: 4 },
    { block: "White", size: "900x100", quantity: 15 },
  ]);
});

test("daily block cutting report uses recovered sheet pieces", () => {
  const rows = getBlockCuttingReportRows([
    {
      block: "White",
      date: "2026-11-30",
      has_sheet: true,
      sheet_mm: 120,
      sheet_pieces_recovered: 8,
      pieces_recovered: 2,
    },
  ], "2026-11-30");

  assert.deepEqual(rows, [
    { block: "White", size: "Sheet 120 mm", quantity: 8 },
  ]);
});
