import { useEffect, useRef, useState } from "react";
import { ApiError, api } from "../api";
import { formatPrice, RUB_RATE, t, type Lang } from "../i18n";
import { hapticImpact, hapticNotification, openLink } from "../telegram";
import type { TopupCreateResponse, TopupStatusResponse } from "../types";

interface TopUpModalProps {
  open: boolean;
  onClose: () => void;
  lang: Lang;
  userId: number;
  username: string | null;
  /** Called when a payment is confirmed as paid so the balance can refresh. */
  onPaid?: () => void;
}

const QUICK_AMOUNTS = [100, 300, 500, 1000];
const MIN_AMOUNT = 100;
const MAX_AMOUNT = 10000;

type Phase = "form" | "creating" | "invoice";

const ERROR_MESSAGES: Record<string, { ru: string; en: string }> = {
  "Онлайн-оплата временно недоступна. Напишите в поддержку.": {
    ru: "Онлайн-оплата временно недоступна. Напишите в поддержку.",
    en: "Online payment is temporarily unavailable. Contact support.",
  },
  "Минимальная сумма пополнения — 100 ₽": {
    ru: "Минимальная сумма пополнения — 100 ₽",
    en: "Minimum top-up amount is 100 RUB",
  },
  "Максимальная сумма одного платежа — 10000 ₽": {
    ru: "Максимальная сумма одного платежа — 10 000 ₽",
    en: "Maximum single payment is 10,000 RUB",
  },
  "Укажите корректную сумму пополнения": {
    ru: "Укажите корректную сумму пополнения",
    en: "Enter a valid top-up amount",
  },
};

function localizeError(lang: Lang, message: string): string {
  const mapped = ERROR_MESSAGES[message];
  if (mapped) return mapped[lang === "RU" ? "ru" : "en"];
  return message;
}

export default function TopUpModal({ open, onClose, lang, userId, username, onPaid }: TopUpModalProps) {
  const [amount, setAmount] = useState("300");
  const [phase, setPhase] = useState<Phase>("form");
  const [invoice, setInvoice] = useState<TopupCreateResponse | null>(null);
  const [checkState, setCheckState] = useState<"idle" | "checking" | "paid" | "pending" | "failed" | "unavailable">("idle");
  const [error, setError] = useState("");
  const [supportUrl, setSupportUrl] = useState("");
  const paidRef = useRef(false);
  const webApp = window.Telegram?.WebApp ?? null;

  useEffect(() => {
    if (!open) return;
    // Reset the sheet every time it is opened.
    setPhase(invoice ? "invoice" : "form");
    setCheckState("idle");
    setError("");
    paidRef.current = false;
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [open]);

  if (!open) return null;

  const value = Number(amount || 0);
  const valid = Number.isFinite(value) && value >= MIN_AMOUNT && value <= MAX_AMOUNT;
  const usd = valid ? value / RUB_RATE : 0;
  const creating = phase === "creating";

  const handleCreate = async () => {
    if (!valid || creating) return;
    setError("");
    setSupportUrl("");
    setCheckState("idle");
    hapticImpact(webApp, "light");
    setPhase("creating");
    try {
      const created = await api.createTopup(value, username);
      setInvoice(created);
      setPhase("invoice");
      hapticNotification(webApp, "success");
      if (created.payment_url) openLink(webApp, created.payment_url);
    } catch (err) {
      setPhase("form");
      hapticNotification(webApp, "error");
      if (err instanceof ApiError) {
        if (err.supportUrl) setSupportUrl(err.supportUrl);
        setError(
          err.status === 503
            ? t(lang, "topUpUnavailable")
            : localizeError(lang, err.message) || t(lang, "topUpError")
        );
      } else {
        setError(err instanceof Error ? err.message : t(lang, "topUpError"));
      }
    }
  };

  const handleOpenPay = () => {
    if (!invoice?.payment_url) return;
    hapticImpact(webApp, "light");
    openLink(webApp, invoice.payment_url);
  };

  const handleCheck = async () => {
    if (!invoice || checkState === "checking" || checkState === "paid") return;
    hapticImpact(webApp, "light");
    setCheckState("checking");
    try {
      const result: TopupStatusResponse = await api.getTopupStatus(invoice.order_id);
      if (result.status === "paid") {
        setCheckState("paid");
        hapticNotification(webApp, "success");
        if (!paidRef.current) {
          paidRef.current = true;
          onPaid?.();
        }
        return;
      }
      if (result.status === "failed") {
        setCheckState("failed");
        hapticNotification(webApp, "error");
        return;
      }
      // pending locally — a remote paid status would already have been reconciled
      setCheckState("pending");
    } catch (err) {
      if (err instanceof ApiError && err.status === 404) {
        setCheckState("failed");
        return;
      }
      setCheckState("unavailable");
    }
  };

  const handleNewAmount = () => {
    hapticImpact(webApp, "light");
    setInvoice(null);
    setPhase("form");
    setCheckState("idle");
    setError("");
    paidRef.current = false;
  };

  const statusText = (() => {
    if (checkState === "paid") return { text: t(lang, "topUpPaid"), tone: "text-emerald-400" };
    if (checkState === "failed") return { text: t(lang, "topUpFailed"), tone: "text-rose-400" };
    if (checkState === "pending") return { text: t(lang, "topUpPending"), tone: "text-amber-400" };
    if (checkState === "unavailable") return { text: t(lang, "topUpPending"), tone: "text-amber-400" };
    if (checkState === "checking") return { text: t(lang, "topUpChecking"), tone: "text-tg-hint" };
    return null;
  })();

  return (
    <div
      className="fade-in fixed inset-0 z-40 flex items-end justify-center bg-black/60"
      onClick={onClose}
    >
      <div
        className="w-full max-w-md rounded-t-3xl border-t border-cyan-500/20 bg-tg-bg p-5"
        style={{ paddingBottom: "calc(env(safe-area-inset-bottom, 0px) + 24px)" }}
        onClick={(event) => event.stopPropagation()}
      >
        <div className="mx-auto mb-4 h-1 w-10 rounded-full bg-tg-hint opacity-40" />
        <h2 className="text-lg font-extrabold text-tg-text">{t(lang, "topUpTitle")}</h2>
        <p className="mt-1 text-sm text-tg-hint">{t(lang, "topUpSubtitle")}</p>

        {phase !== "invoice" && (
          <>
            <label className="mt-5 block text-xs font-semibold uppercase tracking-wider text-tg-hint">
              {t(lang, "topUpAmount")}
            </label>
            <div
              className={`mt-2 flex items-center rounded-xl border bg-tg-secondary px-4 transition-colors focus-within:border-cyan-400 ${
                valid ? "border-white/10" : "border-tg-danger/60"
              }`}
            >
              <input
                type="text"
                inputMode="numeric"
                value={amount}
                disabled={creating}
                onChange={(event) => {
                  setAmount(event.target.value.replace(/[^\d]/g, "").slice(0, 5));
                  setError("");
                }}
                aria-label={t(lang, "topUpAmount")}
                className="w-full bg-transparent py-3.5 text-lg font-bold text-tg-text outline-none placeholder:text-tg-hint disabled:opacity-60"
                placeholder="300"
              />
              <span className="ml-2 shrink-0 text-base font-bold text-cyan-400">₽</span>
            </div>

            <div className="mt-3 grid grid-cols-4 gap-2">
              {QUICK_AMOUNTS.map((item) => (
                <button
                  key={item}
                  type="button"
                  disabled={creating}
                  onClick={() => {
                    setAmount(String(item));
                    setError("");
                  }}
                  aria-pressed={value === item}
                  className={`rounded-xl border px-1 py-2.5 text-xs font-bold transition active:scale-[0.97] disabled:opacity-60 ${
                    value === item
                      ? "border-cyan-400 bg-cyan-500/15 text-cyan-400"
                      : "border-white/10 bg-tg-secondary text-tg-text hover:border-cyan-400/50"
                  }`}
                >
                  {item} ₽
                </button>
              ))}
            </div>

            <p className="mt-2 text-xs text-tg-hint">
              {valid
                ? `≈ ${formatPrice(usd, "USD")} · ${t(lang, "topUpRate")}`
                : `${t(lang, "topUpMin")} · ${MIN_AMOUNT}–${MAX_AMOUNT.toLocaleString("ru-RU")} ₽`}
            </p>

            <div className="mt-4 rounded-xl border border-cyan-500/20 bg-cyan-500/[0.06] p-3">
              <p className="text-[10px] font-semibold uppercase tracking-wider text-cyan-400/80">
                {t(lang, "topUpPreview")}
              </p>
              <p className="mt-1 text-base font-extrabold text-tg-text">
                {valid ? `${value.toLocaleString("ru-RU")} ₽` : "— ₽"}
              </p>
              <p className="mt-0.5 text-[11px] leading-relaxed text-tg-hint">{t(lang, "topUpRateHint")}</p>
            </div>

            <button
              type="button"
              disabled={!valid || creating}
              onClick={() => void handleCreate()}
              className="mt-4 w-full rounded-xl bg-gradient-to-r from-[#22D3EE] to-[#14B8A6] px-4 py-4 text-base font-bold text-[#03211d] shadow-[0_10px_30px_rgba(34,211,238,0.16)] transition active:scale-[0.99] disabled:opacity-50"
            >
              {creating ? t(lang, "topUpCreating") : `${t(lang, "topUpPay")} →`}
            </button>

            {error && (
              <div className="mt-3 rounded-xl border border-rose-500/30 bg-rose-500/10 px-3 py-2 text-xs leading-relaxed text-rose-300">
                {error}
                {supportUrl && (
                  <button
                    type="button"
                    onClick={() => openLink(webApp, supportUrl)}
                    className="mt-1 block font-bold text-cyan-400 underline"
                  >
                    {t(lang, "support")} →
                  </button>
                )}
              </div>
            )}

            <p className="mt-3 text-center text-[11px] text-tg-hint">
              ID {userId}
              {username ? ` · @${username}` : ""}
            </p>
          </>
        )}

        {phase === "invoice" && invoice && (
          <>
            <div className="mt-4 rounded-xl border border-cyan-500/20 bg-cyan-500/[0.06] p-3">
              <p className="text-[10px] font-semibold uppercase tracking-wider text-cyan-400/80">
                {t(lang, "topUpPreview")}
              </p>
              <p className="mt-1 text-2xl font-extrabold text-tg-text">
                {invoice.amount_rub.toLocaleString("ru-RU")} ₽
              </p>
              <p className="mt-0.5 text-[11px] text-tg-hint">
                ≈ {formatPrice(invoice.amount_usd, "USD")} · {t(lang, "topUpRate")}
              </p>
              <p className="mt-2 break-all text-[10px] text-tg-hint">
                {t(lang, "topUpOrder")}: {invoice.order_id}
              </p>
            </div>

            {!invoice.payment_url && (
              <p className="mt-3 text-xs leading-relaxed text-amber-400">{t(lang, "topUpPending")}</p>
            )}

            <button
              type="button"
              disabled={!invoice.payment_url}
              onClick={handleOpenPay}
              className="mt-4 w-full rounded-xl bg-gradient-to-r from-[#22D3EE] to-[#14B8A6] px-4 py-4 text-base font-bold text-[#03211d] shadow-[0_10px_30px_rgba(34,211,238,0.16)] transition active:scale-[0.99] disabled:opacity-50"
            >
              {t(lang, "topUpPay")} →
            </button>
            <button
              type="button"
              disabled={checkState === "checking" || checkState === "paid"}
              onClick={() => void handleCheck()}
              className="mt-3 w-full rounded-xl border border-cyan-500/40 px-4 py-3.5 text-sm font-bold text-cyan-400 transition active:scale-[0.99] disabled:opacity-50"
            >
              {checkState === "checking" ? t(lang, "topUpChecking") : t(lang, "topUpCheck")}
            </button>

            {statusText && (
              <p className={`mt-3 text-center text-xs leading-relaxed ${statusText.tone}`}>
                {statusText.text}
              </p>
            )}

            <button
              type="button"
              onClick={handleNewAmount}
              className="mt-3 w-full rounded-xl bg-tg-secondary px-4 py-3 text-sm font-semibold text-tg-text"
            >
              {t(lang, "topUpNewAmount")}
            </button>
          </>
        )}

        <button
          type="button"
          onClick={onClose}
          className="mt-3 w-full rounded-xl bg-tg-secondary px-4 py-3 text-sm font-semibold text-tg-text"
        >
          {t(lang, "close")}
        </button>
      </div>
    </div>
  );
}
