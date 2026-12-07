export function attendanceStatusMatchesFilter(status, filter) {
  if (filter === "present") return ["Present", "Half Day"].includes(status);
  if (filter === "absent") return status === "Absent";
  return true;
}
