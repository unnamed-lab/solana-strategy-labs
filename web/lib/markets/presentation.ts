export function formatMarketPrice(value: number, currency: string | null): string {
  const digits = value < 0.01 ? 8 : value < 1 ? 5 : 2;
  if (currency !== null && /^[A-Z]{3}$/.test(currency)) {
    return new Intl.NumberFormat("en-GB", { style: "currency", currency, maximumFractionDigits: digits }).format(value);
  }
  return `${new Intl.NumberFormat("en-GB", { maximumFractionDigits: digits }).format(value)}${currency ? ` ${currency}` : ""}`;
}

export function formatMarketTime(timestamp: number): string {
  return `${new Intl.DateTimeFormat("en-GB", { timeZone: "UTC", day: "2-digit", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit", hourCycle: "h23" }).format(new Date(timestamp * 1000))} UTC`;
}
