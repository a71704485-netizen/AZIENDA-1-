const DELIVERY_NOTE_SOURCE_PREFIX = "delivery-note:";

export function invoiceOrderIdsFromSource(sourceKey) {
  if (!sourceKey?.startsWith(DELIVERY_NOTE_SOURCE_PREFIX)) return [];
  const orderId = sourceKey.slice(DELIVERY_NOTE_SOURCE_PREFIX.length);
  return orderId ? [orderId] : [];
}
