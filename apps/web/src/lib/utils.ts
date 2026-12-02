import { clsx, type ClassValue } from "clsx";
import { twMerge } from "tailwind-merge";

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}

export function formatCurrency(value: string | number): string {
  const num = typeof value === "string" ? parseFloat(value) : value;
  if (isNaN(num)) return "$0.00";
  return new Intl.NumberFormat("en-US", {
    style: "currency",
    currency: "USD",
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  }).format(num);
}

// API calendar dates have no timezone. Parsing them as ISO UTC dates shifts
// deadlines into the previous day for users west of UTC.
function displayDate(value: string | Date): Date {
  if (value instanceof Date) return value;
  return new Date(/^\d{4}-\d{2}-\d{2}$/.test(value) ? `${value}T00:00:00` : value);
}

export function formatDate(dateString: string | Date): string {
  const date = displayDate(dateString);
  return new Intl.DateTimeFormat("en-US", {
    month: "short",
    day: "numeric",
    year: "numeric",
  }).format(date);
}

export function formatDateShort(dateString: string | Date): string {
  const date = displayDate(dateString);
  return new Intl.DateTimeFormat("en-US", {
    month: "short",
    day: "numeric",
  }).format(date);
}

export function getStatusColor(status: string): string {
  const colors: Record<string, string> = {
    APPLIED: "bg-blue-100 text-blue-800 dark:bg-blue-900/30 dark:text-blue-400",
    PROPOSED: "bg-purple-100 text-purple-800 dark:bg-purple-900/30 dark:text-purple-400",
    ACCEPTED: "bg-indigo-100 text-indigo-800 dark:bg-indigo-900/30 dark:text-indigo-400",
    ACTIVE: "bg-emerald-100 text-emerald-800 dark:bg-emerald-900/30 dark:text-emerald-400",
    COMPLETED: "bg-teal-100 text-teal-800 dark:bg-teal-900/30 dark:text-teal-400",
    INVOICED: "bg-orange-100 text-orange-800 dark:bg-orange-900/30 dark:text-orange-400",
    PAID: "bg-green-100 text-green-800 dark:bg-green-900/30 dark:text-green-400",
    DENIED: "bg-red-100 text-red-800 dark:bg-red-900/30 dark:text-red-400",
    SENT: "bg-blue-100 text-blue-800 dark:bg-blue-900/30 dark:text-blue-400",
    PARTIAL: "bg-yellow-100 text-yellow-800 dark:bg-yellow-900/30 dark:text-yellow-400",
    OVERDUE: "bg-red-100 text-red-800 dark:bg-red-900/30 dark:text-red-400",
  };
  return colors[status] || "bg-gray-100 text-gray-800 dark:bg-gray-700 dark:text-gray-300";
}

export function getStatusLabel(status: string): string {
  const labels: Record<string, string> = {
    APPLIED: "Applied",
    PROPOSED: "Proposed",
    ACCEPTED: "Accepted",
    ACTIVE: "Active",
    COMPLETED: "Completed",
    INVOICED: "Invoiced",
    PAID: "Paid",
    DENIED: "Denied",
    SENT: "Sent",
    PARTIAL: "Partial",
    OVERDUE: "Overdue",
  };
  return labels[status] || status;
}
/** Client name plus city, so two clients with the same name stay distinguishable. */
export function clientLabel(name: string, city?: string | null): string {
  return city ? `${name} · ${city}` : name;
}
