import test from "node:test";
import assert from "node:assert/strict";

import {
  formatQuotationDate,
  quotationAvailabilityStatus,
  quotationValidUntil,
} from "./quotationMath.mjs";

test("quotation validity expires seven calendar days after the issue date", () => {
  assert.equal(quotationValidUntil("2026-11-21"), "2026-11-28");
  assert.equal(quotationValidUntil("2026-12-28"), "2027-01-04");
});

test("quotation dates use the day/month/year layout shown on the printed form", () => {
  assert.equal(formatQuotationDate("2026-11-21"), "21/11/2026");
  assert.equal(formatQuotationDate(""), "");
  assert.equal(quotationValidUntil("2026-02-30"), "");
});

test("quotation is available through its valid-until date and expires the next day", () => {
  assert.equal(quotationAvailabilityStatus("2026-12-04", "2026-11-27", "2026-12-04"), "available");
  assert.equal(quotationAvailabilityStatus("2026-12-04", "2026-11-27", "2026-12-05"), "expired");
});

test("extending the quotation validity changes its status back to available", () => {
  assert.equal(quotationAvailabilityStatus("2026-12-12", "2026-11-27", "2026-12-05"), "available");
});

test("quotation status falls back to the default validity and expires if no valid date exists", () => {
  assert.equal(quotationAvailabilityStatus("", "2026-11-27", "2026-12-04"), "available");
  assert.equal(quotationAvailabilityStatus("", "", "2026-12-04"), "expired");
});