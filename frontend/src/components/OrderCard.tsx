import { memo } from "react";
import { countryFlag, countryName, formatDate, formatTimer, parseDate, serviceName } from "../format";
import {
  formatPrice,
  interpolate,
  t,
  type Currency,
  type Lang,
} from "../i18n";
import type { Country, Order, Service } from "../types";

interface OrderCardProps {
  order: Order;
  countries: Country[];
  services: Service[];
  now: number;
  busy: boolean;
  lang: Lang;
  currency: Currency;
  onCopy: (text: string, label: string) => void;
  onCancel: (order: Order) => void;
  onResend: (order: Order) => void;
}

function OrderCard({
  order,
  countries,
  services,
  now,
  busy,
  lang,
  currency,
  onCopy,
  onCancel,
  onResend,
}: OrderCardProps) {
  const expires = parseDate(order.expires_at);
  const created = parseDate(order.created_at);
  const duration = expires && created ? Math.max(0, Math.round((expires.getTime() - created.getTime()) / 1000)) : 0;
  const remaining = expires ? Math.max(0, Math.ceil((expires.getTime() - now) / 1000)) : 0;
  const progress = duration ? Math.min(100, (remaining / duration) * 100) : 0;
  const isActive = order.status === "active" && remaining > 0;

  let statusText = t(lang, "completed");
  let statusTone = "text-tg-hint";
  if (order.sms_code) {
    statusText = t(lang, "codeReceived");
    statusTone = "text-tg-success";
  } else if (isActive) {
    statusText = t(lang, "waitingSms");
    statusTone = "text-tg-accent";
  } else if (order.status === "cancelled") {
    statusText = t(lang, "cancelled");
  } else if (order.status === "expired" || order.status === "active") {
    statusText = t(lang, "expired");
    statusTone = "text-tg-danger";
  }

  return (
    <article className="rounded-2xl border border-tg-border bg-tg-secondary p-4">
      <div className="flex items-start justify-between gap-3">
        <div className="flex min-w-0 items-center gap-2">
          <span className="text-2xl">{countryFlag(order.country_code, countries)}</span>
          <div className="min-w-0">
            <p className="truncate text-sm font-bold text-tg-text">
              {serviceName(order.service_code, services)} · {countryName(order.country_code, countries)}
            </p>
            <p className="text-xs text-tg-hint">
              №{order.id} · {formatDate(order.created_at)} · {formatPrice(order.price, currency)}
            </p>
          </div>
        </div>
        <span className={`shrink-0 text-xs font-semibold ${statusTone}`}>{statusText}</span>
      </div>

      <button
        type="button"
        onClick={() => onCopy(order.phone, t(lang, "phone"))}
        className="mt-4 w-full rounded-xl bg-tg-bg px-3 py-3 text-left active:scale-[0.99]"
      >
        <span className="block text-[11px] text-tg-hint">{t(lang, "phoneCopy")}</span>
        <span className="mt-1 block truncate text-2xl font-extrabold tracking-wide text-tg-text">
          {order.phone}
        </span>
      </button>

      {isActive && !order.sms_code && (
        <div className="mt-4">
          <div className="flex items-center justify-between text-xs">
            <span className="text-tg-hint">{formatTimer(duration)}</span>
            <span className="font-bold tabular-nums text-tg-text">{formatTimer(remaining)}</span>
          </div>
          <div className="mt-2 h-1.5 overflow-hidden rounded-full bg-tg-bg">
            <div
              className="h-full rounded-full bg-tg-accent transition-[width] duration-1000"
              style={{ width: `${progress}%` }}
            />
          </div>
        </div>
      )}

      {!isActive && !order.sms_code && (
        <p className="mt-4 text-sm text-tg-hint">{t(lang, "orderClosed")}</p>
      )}

      {order.sms_code && (
        <button
          type="button"
          onClick={() => onCopy(order.sms_code as string, t(lang, "code"))}
          className="code-box mt-4 w-full rounded-xl px-4 py-4 text-center active:scale-[0.99]"
        >
          <span className="block text-[11px] text-tg-hint">{t(lang, "codeCopy")}</span>
          <span className="mt-1 block text-4xl font-extrabold tracking-[0.3em] text-tg-accent">
            {order.sms_code}
          </span>
        </button>
      )}

      {order.refunded > 0 && (
        <p className="mt-3 text-xs text-tg-success">
          {interpolate(t(lang, "refund"), {
            amount: formatPrice(order.refunded, currency),
          })}
        </p>
      )}

      {isActive && (
        <div className="mt-4 grid grid-cols-2 gap-2">
          <button
            type="button"
            disabled={busy}
            onClick={() => onResend(order)}
            className="rounded-xl bg-tg-bg py-2.5 text-xs font-bold text-tg-text disabled:opacity-50"
          >
            {t(lang, "resend")}
          </button>
          <button
            type="button"
            disabled={busy}
            onClick={() => onCancel(order)}
            className="rounded-xl bg-tg-bg py-2.5 text-xs font-bold text-tg-danger disabled:opacity-50"
          >
            {t(lang, "cancel")}
          </button>
        </div>
      )}
    </article>
  );
}

export default memo(OrderCard);
