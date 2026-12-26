import type { Country, Service } from "./types";

export function parseDate(value: string | null): Date | null {
  if (!value) return null;
  const date = new Date(/(Z|[+-]\d{2}:\d{2})$/.test(value) ? value : `${value}Z`);
  return Number.isNaN(date.getTime()) ? null : date;
}

export function formatMoney(value: number | null | undefined): string {
  return `$${Number(value || 0).toFixed(2)}`;
}

export function formatTimer(seconds: number | null | undefined): string {
  const total = Math.max(0, Number(seconds || 0));
  const minutes = Math.floor(total / 60);
  const rest = total % 60;
  return `${String(minutes).padStart(2, "0")}:${String(rest).padStart(2, "0")}`;
}

export function formatDate(value: string): string {
  const date = parseDate(value);
  if (!date) return "";
  return date.toLocaleString("ru-RU", {
    day: "2-digit",
    month: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
  });
}

export function countryName(code: string, countries: Country[]): string {
  return countries.find((item) => item.code === code)?.name || code.toUpperCase();
}

export function countryFlag(code: string, countries: Country[]): string {
  return countries.find((item) => item.code === code)?.flag || "🌐";
}

export function serviceName(code: string, services: Service[]): string {
  return services.find((item) => item.code === code)?.name || code.toUpperCase();
}
