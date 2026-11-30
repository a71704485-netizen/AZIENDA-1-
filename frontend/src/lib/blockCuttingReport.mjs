function compareBlockCuttingSize(first, second) {
  const firstParts = String(first).match(/\d+(?:\.\d+)?/g)?.map(Number) || [];
  const secondParts = String(second).match(/\d+(?:\.\d+)?/g)?.map(Number) || [];
  for (let index = 0; index < Math.max(firstParts.length, secondParts.length); index += 1) {
    const difference = (firstParts[index] ?? 0) - (secondParts[index] ?? 0);
    if (difference) return difference;
  }
  return String(first).localeCompare(String(second));
}

export function getBlockCuttingReportRows(records = [], reportDate) {
  const totals = new Map();
  records.forEach((record) => {
    const recordDate = record.date || String(record.created_at || "").slice(0, 10);
    if (record.archived || recordDate !== reportDate) return;

    const block = String(record.block || "Uncategorized").trim() || "Uncategorized";
    const size = record.has_sheet
      ? (record.sheet_mm ? `Sheet ${record.sheet_mm} mm` : "Sheet")
      : String(record.size || "—").trim() || "—";
    const quantity = Number(record.has_sheet
      ? record.sheet_pieces_recovered || record.pieces_recovered || 0
      : record.pieces_recovered || 0);
    if (!Number.isFinite(quantity) || quantity <= 0) return;

    const key = `${block.toLocaleLowerCase()}|${size.toLocaleLowerCase()}`;
    totals.set(key, {
      block,
      size,
      quantity: (totals.get(key)?.quantity || 0) + quantity,
    });
  });

  return [...totals.values()].sort((first, second) =>
    first.block.localeCompare(second.block)
      || compareBlockCuttingSize(first.size, second.size));
}
