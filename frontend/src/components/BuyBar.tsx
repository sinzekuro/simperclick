import { t, type Lang } from "../i18n";

interface BuyBarProps {
  visible: boolean;
  label: string;
  buyLabel: string;
  lang: Lang;
  busy: boolean;
  onBuy: () => void;
  onReset: () => void;
}

export default function BuyBar({
  visible,
  label,
  buyLabel,
  lang,
  busy,
  onBuy,
  onReset,
}: BuyBarProps) {
  return (
    <div
      aria-hidden={!visible}
      className={`pointer-events-none fixed inset-x-0 bottom-[88px] z-30 transition-all duration-300 ease-out ${
        visible ? "translate-y-0 opacity-100" : "translate-y-full opacity-0"
      }`}
    >
      <div className={`mx-auto max-w-md px-4 ${visible ? "pointer-events-auto" : "pointer-events-none"}`}>
        <div className="relative rounded-2xl border border-cyan-500/20 bg-[#161618]/95 p-2 shadow-2xl backdrop-blur-md">
          <button
            type="button"
            disabled={!visible || busy}
            onClick={onReset}
            aria-label={t(lang, "close")}
            className="absolute -top-2 right-3 z-10 flex h-6 w-6 items-center justify-center rounded-full border border-white/10 bg-[#1C1C1E] text-xs text-white/60 hover:text-white"
          >
            ×
          </button>
          <button
            type="button"
            disabled={!visible || busy}
            onClick={onBuy}
            className="flex w-full items-center justify-between rounded-2xl bg-cyan-400 px-5 py-3.5 font-bold text-[#09090B] shadow-[0_0_25px_rgba(34,211,238,0.35)] transition hover:bg-cyan-300 active:scale-[0.98] disabled:opacity-60"
          >
            <span className="min-w-0 truncate text-sm">{label}</span>
            <span className="ml-3 shrink-0 text-sm">{buyLabel} →</span>
          </button>
        </div>
      </div>
    </div>
  );
}
