import { useState } from "react";
import { formatPrice, interpolate, RUB_RATE, t, type Lang } from "../i18n";
import { hapticImpact } from "../telegram";

interface TopUpModalProps {
  open: boolean;
  onClose: () => void;
  lang: Lang;
  userId: number;
  username: string | null;
}

const SUPPORT_CHAT = "https://t.me/simperclick";
const QUICK_AMOUNTS = [100, 300, 500, 1000];
const MIN_AMOUNT = 100;
const MAX_AMOUNT = 50000;

function copyText(text: string): boolean {
  try {
    if (navigator.clipboard?.writeText) {
      void navigator.clipboard.writeText(text);
      return true;
    }
  } catch {
    // fallback below
  }
  try {
    const textarea = document.createElement("textarea");
    textarea.value = text;
    textarea.style.position = "fixed";
    textarea.style.opacity = "0";
    document.body.appendChild(textarea);
    textarea.select();
    const ok = document.execCommand("copy");
    textarea.remove();
    return ok;
  } catch {
    return false;
  }
}

function openSupportChat(): void {
  const webApp = window.Telegram?.WebApp ?? null;
  try {
    if (webApp?.openTelegramLink) {
      webApp.openTelegramLink(SUPPORT_CHAT);
      return;
    }
  } catch {
    // fallback below
  }
  window.open(SUPPORT_CHAT, "_blank", "noopener,noreferrer");
}

export default function TopUpModal({ open, onClose, lang, userId, username }: TopUpModalProps) {
  const [amount, setAmount] = useState("300");
  const [copied, setCopied] = useState(false);

  if (!open) return null;

  const value = Number(amount || 0);
  const valid = Number.isFinite(value) && value >= MIN_AMOUNT && value <= MAX_AMOUNT;
  const usd = valid ? value / RUB_RATE : 0;
  const identity = `${userId}${username ? ` (@${username})` : ""}`;
  const requestText = interpolate(t(lang, "topUpRequest"), {
    amount: valid ? value.toLocaleString("ru-RU") : "0",
    id: identity,
  });

  const handlePay = () => {
    if (!valid) return;
    hapticImpact(window.Telegram?.WebApp ?? null, "light");
    setCopied(copyText(requestText));
    openSupportChat();
  };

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
            onChange={(event) => {
              setAmount(event.target.value.replace(/[^\d]/g, "").slice(0, 6));
              setCopied(false);
            }}
            aria-label={t(lang, "topUpAmount")}
            className="w-full bg-transparent py-3.5 text-lg font-bold text-tg-text outline-none placeholder:text-tg-hint"
            placeholder="300"
          />
          <span className="ml-2 shrink-0 text-base font-bold text-cyan-400">₽</span>
        </div>

        <div className="mt-3 grid grid-cols-4 gap-2">
          {QUICK_AMOUNTS.map((item) => (
            <button
              key={item}
              type="button"
              onClick={() => {
                setAmount(String(item));
                setCopied(false);
              }}
              aria-pressed={value === item}
              className={`rounded-xl border px-1 py-2.5 text-xs font-bold transition active:scale-[0.97] ${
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
          <p className="mt-1 text-xs leading-relaxed text-tg-text">{requestText}</p>
        </div>

        <button
          type="button"
          disabled={!valid}
          onClick={handlePay}
          className="mt-4 w-full rounded-xl bg-gradient-to-r from-[#22D3EE] to-[#14B8A6] px-4 py-4 text-base font-bold text-[#03211d] shadow-[0_10px_30px_rgba(34,211,238,0.16)] transition active:scale-[0.99] disabled:opacity-50"
        >
          {t(lang, "topUpPay")} →
        </button>
        {copied && (
          <p className="mt-2 text-center text-xs text-cyan-400">{t(lang, "topUpCopied")}</p>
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
