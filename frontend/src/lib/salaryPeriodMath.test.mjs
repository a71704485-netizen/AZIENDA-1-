import test from "node:test";
import assert from "node:assert/strict";
import { adjacentSalaryWeek, monthSalaryWeeks } from "./salaryPeriodMath.mjs";

test("month salary weeks include every full Monday-Saturday period touching the month", () => {
  assert.deepEqual(monthSalaryWeeks("2026-11"), [
    { start: "2026-11-02", end: "2026-11-07" },
    { start: "2026-11-09", end: "2026-11-14" },
    { start: "2026-11-16", end: "2026-11-21" },
    { start: "2026-11-23", end: "2026-11-28" },
    { start: "2026-11-30", end: "2026-12-05" },
  ]);
});

test("month salary weeks cover a month starting on Monday", () => {
  assert.deepEqual(monthSalaryWeeks("2026-06"), [
    { start: "2026-06-01", end: "2026-06-06" },
    { start: "2026-06-08", end: "2026-06-13" },
    { start: "2026-06-15", end: "2026-06-20" },
    { start: "2026-06-22", end: "2026-06-27" },
    { start: "2026-06-29", end: "2026-07-04" },
  ]);
});

test("cross-month salary periods remain consecutive in both month selectors", () => {
  const novemberWeeks = monthSalaryWeeks("2026-11");
  const decemberWeeks = monthSalaryWeeks("2026-12");

  assert.deepEqual(novemberWeeks.slice(-2), [
    { start: "2026-11-23", end: "2026-11-28" },
    { start: "2026-11-30", end: "2026-12-05" },
  ]);
  assert.deepEqual(decemberWeeks.slice(0, 3), [
    { start: "2026-11-30", end: "2026-12-05" },
    { start: "2026-12-07", end: "2026-12-12" },
    { start: "2026-12-14", end: "2026-12-19" },
  ]);
});

test("previous and next navigation do not repeat cross-month periods", () => {
  let month = "2026-11";
  let currentStart = "2026-11-23";
  const visited = [currentStart];

  for (let count = 0; count < 3; count += 1) {
    const next = adjacentSalaryWeek(month, currentStart, 1);
    assert.ok(next);
    month = next.month;
    currentStart = monthSalaryWeeks(month)[next.index].start;
    visited.push(currentStart);
  }

  assert.deepEqual(visited, [
    "2026-11-23",
    "2026-11-30",
    "2026-12-07",
    "2026-12-14",
  ]);
  assert.deepEqual(adjacentSalaryWeek("2026-12", "2026-11-30", -1), {
    month: "2026-11",
    index: 3,
  });
});

test("December-January periods remain full, consecutive and exclude Sundays", () => {
  const decemberWeeks = monthSalaryWeeks("2026-12");
  const januaryWeeks = monthSalaryWeeks("2027-01");

  assert.deepEqual(decemberWeeks.slice(-1), [
    { start: "2026-12-28", end: "2027-01-02" },
  ]);
  assert.deepEqual(januaryWeeks.slice(0, 2), [
    { start: "2026-12-28", end: "2027-01-02" },
    { start: "2027-01-04", end: "2027-01-09" },
  ]);
  assert.deepEqual(adjacentSalaryWeek("2026-12", "2026-12-28", 1), {
    month: "2027-01",
    index: 1,
  });

  for (const weeks of [decemberWeeks, januaryWeeks]) {
    assert.equal(new Set(weeks.map((week) => week.start)).size, weeks.length);
    for (const week of weeks) {
      assert.equal(new Date(`${week.start}T00:00:00Z`).getUTCDay(), 1);
      assert.equal(new Date(`${week.end}T00:00:00Z`).getUTCDay(), 6);
      assert.equal(
        (Date.parse(`${week.end}T00:00:00Z`) - Date.parse(`${week.start}T00:00:00Z`)) / 86400000,
        5,
      );
    }
  }
});

test("week boundaries remain calendar dates in the Johannesburg timezone", () => {
  assert.deepEqual(monthSalaryWeeks("2026-12").slice(0, 2), [
    { start: "2026-11-30", end: "2026-12-05" },
    { start: "2026-12-07", end: "2026-12-12" },
  ]);
});

test("invalid months do not normalize into another year", () => {
  assert.deepEqual(monthSalaryWeeks("2026-00"), []);
  assert.deepEqual(monthSalaryWeeks("2026-13"), []);
});
