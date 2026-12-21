import { t, type Lang } from "../i18n";

interface TopUpModalProps {
  open: boolean;
  onClose: () => void;
  onTopUp: (amount: number) => void;
  busy: boolean;
  lang: Lang;
}

export default function TopUpModal({ open, onClose, onTopUp, busy, lang }: TopUpModalProps) {
  if (!open) return null;

  return (
    <div
      className="fade-in fixed inset-0 z-40 flex items-end justify-center bg-black/60"
      onClick={onClose}
    >
      <div
        className="w-full max-w-md rounded-t-3xl bg-tg-bg p-5"
        style={{ paddingBottom: "calc(env(safe-area-inset-bottom, 0px) + 24px)" }}
        onClick={(event) => event.stopPropagation()}
      >
        <div className="mx-auto mb-4 h-1 w-10 rounded-full bg-tg-hint opacity-40" />
        <h2 className="text-lg font-extrabold">{t(lang, "topUpTitle")}</h2>
        <p className="mt-1 text-sm text-tg-hint">SPC | SimPerClick · Demo</p>

        <button
          type="button"
          disabled={busy}
          onClick={() => onTopUp(10)}
          className="mt-5 w-full rounded-xl bg-gradient-to-r from-[#22D3EE] to-[#14B8A6] px-4 py-4 text-base font-bold text-[#03211d] shadow-[0_10px_30px_rgba(34,211,238,0.16)] disabled:opacity-50 active:scale-[0.99]"
        >
          {t(lang, "testTopUp")}
        </button>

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
