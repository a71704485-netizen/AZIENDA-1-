import test from "node:test";
import assert from "node:assert/strict";

import { attendanceStatusMatchesFilter } from "./attendanceFilters.mjs";

test("present filter includes full and half days only", () => {
  assert.equal(attendanceStatusMatchesFilter("Present", "present"), true);
  assert.equal(attendanceStatusMatchesFilter("Half Day", "present"), true);
  assert.equal(attendanceStatusMatchesFilter("Absent", "present"), false);
  assert.equal(attendanceStatusMatchesFilter(undefined, "present"), false);
});

test("absent filter includes only employees marked absent", () => {
  assert.equal(attendanceStatusMatchesFilter("Absent", "absent"), true);
  assert.equal(attendanceStatusMatchesFilter("Present", "absent"), false);
  assert.equal(attendanceStatusMatchesFilter(undefined, "absent"), false);
});

test("all filter keeps employees with any attendance status", () => {
  assert.equal(attendanceStatusMatchesFilter(undefined, "all"), true);
});
