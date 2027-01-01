export const money = (currency: string, amount: number | string) => `${currency} ${Number(amount).toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;

/** Billing days have no time and no zone. `shift` = -1 shows the last day of a period instead of the first day after it. */
export function day(iso: string | null | undefined, shift = 0): string {
  if (!iso) return "—";
  const [y, m, d] = iso.slice(0, 10).split("-").map(Number);
  return new Date(Date.UTC(y, m - 1, d + shift)).toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric", timeZone: "UTC" });
}

export const percent = (rate: number | string) => `${+(Number(rate) * 100).toFixed(2)}%`;

export const METHODS = [
  { value: "bank_transfer", label: "Bank transfer" },
  { value: "khqr", label: "KHQR" },
  { value: "card", label: "Card" },
];

export const CYCLES = [
  { value: "monthly", label: "Every month" },
  { value: "annual", label: "Every year (10 months' price)" },
];

export const STEP_NAMES: Record<string, { label: string }> = {
  remind_1: { label: "First reminder" }, remind_3: { label: "Second reminder" }, remind_7: { label: "Third reminder" },
  restrict: { label: "Settings become read-only" }, suspend: { label: "New sales stop" }, close: { label: "The workspace closes" },
};

export const CREDIT_REASONS = [
  { value: "service_credit", label: "Service was not available" },
  { value: "billing_error", label: "Error on the invoice" },
  { value: "goodwill", label: "Goodwill" },
];
