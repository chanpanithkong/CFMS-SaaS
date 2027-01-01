/** What a plan can contain, in the words of the screens. */
export const LIMIT_NAMES: Record<string, { label: string }> = {
  max_outlets: { label: "Outlets" },
  max_terminals: { label: "Registers" },
  max_users: { label: "Staff accounts" },
  terminals_per_outlet: { label: "Registers per outlet" },
  users_per_outlet: { label: "Staff accounts per outlet" },
  advised_orders_month: { label: "Orders a month (advice)" },
};

export const MODULE_NAMES: Record<string, { label: string }> = {
  IAM: { label: "Outlets & Staff" }, MNU: { label: "Menu & Modifiers" }, PRC: { label: "Pricing & Promotions" }, FLR: { label: "Floor & Tables" }, ORD: { label: "Orders & Service" },
  KDS: { label: "Kitchen & Bar" }, BIL: { label: "Billing & Receipts" }, PAY: { label: "Payments & Currency" }, FIN: { label: "Cashier & Accounting" }, RPT: { label: "Reports & Audit" },
  REC: { label: "Recipes & Prep" }, INV: { label: "Inventory & Stock" }, PUR: { label: "Purchasing & Transfers" }, CNT: { label: "Waste & Stock Counts" }, CRM: { label: "Customers & Loyalty" },
  DLV: { label: "Pickup & Delivery" }, DEV: { label: "Developer access" },
};

export const FEATURE_NAMES: Record<string, { label: string }> = { offline_mode: { label: "Work without internet" }, single_sign_on: { label: "Single sign-on" }, "module.DEV": MODULE_NAMES.DEV };

export const featureName = (code: string) => (LIMIT_NAMES[code] || FEATURE_NAMES[code] || MODULE_NAMES[code.replace("module.", "")] || { label: code }).label;

export const SEVERITIES = [
  { value: "critical", label: "Critical: we cannot sell" },
  { value: "high", label: "High: an important part does not work" },
  { value: "normal", label: "Normal" },
  { value: "low", label: "Low: a question or a wish" },
];

export const SEVERITY_TONES: Record<string, "danger" | "warning" | "info" | "neutral"> = { critical: "danger", high: "warning", normal: "info", low: "neutral" };
