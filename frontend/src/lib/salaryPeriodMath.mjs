export function monthSalaryWeeks(month) {
  if (!/^\d{4}-\d{2}$/.test(String(month || ""))) return [];

  const [year, monthNumber] = month.split("-").map(Number);
  if (monthNumber < 1 || monthNumber > 12) return [];

  const monthStart = new Date(0);
  monthStart.setUTCFullYear(year, monthNumber - 1, 1);
  const monthEnd = new Date(0);
  monthEnd.setUTCFullYear(year, monthNumber, 0);
  if (!Number.isFinite(monthStart.getTime()) || !Number.isFinite(monthEnd.getTime())) return [];

  const firstMonday = new Date(monthStart);
  const mondayOffset = (firstMonday.getUTCDay() + 6) % 7;
  if (mondayOffset !== 0) {
    firstMonday.setUTCDate(firstMonday.getUTCDate() - mondayOffset);
  }
  const firstSaturday = new Date(firstMonday);
  firstSaturday.setUTCDate(firstSaturday.getUTCDate() + 5);
  if (firstSaturday < monthStart) {
    firstMonday.setUTCDate(firstMonday.getUTCDate() + 7);
  }

  const weeks = [];
  for (let monday = new Date(firstMonday); monday <= monthEnd;) {
    const saturday = new Date(monday);
    saturday.setUTCDate(saturday.getUTCDate() + 5);
    weeks.push({
      start: monday.toISOString().slice(0, 10),
      end: saturday.toISOString().slice(0, 10),
    });
    monday.setUTCDate(monday.getUTCDate() + 7);
  }
  return weeks;
}

export function adjacentSalaryWeek(month, currentStart, direction) {
  if (direction !== -1 && direction !== 1) return null;

  const weeks = monthSalaryWeeks(month);
  const currentIndex = weeks.findIndex((week) => week.start === currentStart);
  if (currentIndex < 0) return null;

  const adjacentIndex = currentIndex + direction;
  if (adjacentIndex >= 0 && adjacentIndex < weeks.length) {
    return { month, index: adjacentIndex };
  }

  const [year, monthNumber] = month.split("-").map(Number);
  const adjacentMonthDate = new Date(0);
  adjacentMonthDate.setUTCFullYear(year, monthNumber - 1 + direction, 1);
  const adjacentMonth = [
    adjacentMonthDate.getUTCFullYear().toString().padStart(4, "0"),
    (adjacentMonthDate.getUTCMonth() + 1).toString().padStart(2, "0"),
  ].join("-");
  const adjacentWeeks = monthSalaryWeeks(adjacentMonth);
  const index = direction > 0
    ? adjacentWeeks.findIndex((week) => week.start > currentStart)
    : adjacentWeeks.reduce(
      (lastIndex, week, weekIndex) => week.start < currentStart ? weekIndex : lastIndex,
      -1,
    );

  return index < 0 ? null : { month: adjacentMonth, index };
}
