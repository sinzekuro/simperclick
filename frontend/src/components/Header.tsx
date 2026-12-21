import { formatPrice, t, type Currency, type Lang } from "../i18n";

interface HeaderProps {
  lang: Lang;
  currency: Currency;
  balanceUsd: number;
  onTopUp: () => void;
  showBack: boolean;
  onBack: () => void;
  showBalance: boolean;
  isTelegram: boolean;
  dark: boolean;
  onThemeToggle: () => void;
}

function WalletIcon() {
  return (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" className="h-4 w-4">
      <rect x="3" y="6" width="18" height="13" rx="3" />
      <path d="M3 10h18M16 14h2" strokeLinecap="round" />
    </svg>
  );
}

export default function Header({
  lang,
  currency,
  balanceUsd,
  onTopUp,
  showBack,
  onBack,
  showBalance,
  isTelegram,
  dark,
  onThemeToggle,
}: HeaderProps) {
  return (
    <header className="sticky top-0 z-20 bg-tg-bg">
      <div
        className="flex items-center justify-between gap-3 px-4 pb-3"
        style={{ paddingTop: "calc(env(safe-area-inset-top, 0px) + 14px)" }}
      >
        <div className="flex min-w-0 items-center gap-2">
          {showBack && (
            <button
              type="button"
              onClick={onBack}
              aria-label="Back"
              className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full text-xl text-tg-text"
            >
              ←
            </button>
          )}
          <h1 className="truncate text-xl font-extrabold tracking-tight text-tg-text">
            {t(lang, "appName")}
          </h1>
        </div>

        <div className="flex shrink-0 items-center gap-2">
          {showBalance && (
            <button
              type="button"
              onClick={onTopUp}
              className="flex items-center gap-2 rounded-xl bg-tg-secondary px-3 py-2 text-sm font-bold text-tg-text active:scale-95"
            >
              <WalletIcon />
              {formatPrice(balanceUsd, currency)}
            </button>
          )}
          {!isTelegram && (
            <button
              type="button"
              onClick={onThemeToggle}
              aria-label="Toggle theme"
              className="flex h-9 w-9 items-center justify-center rounded-xl bg-tg-secondary text-base"
            >
              {dark ? "☀️" : "🌙"}
            </button>
          )}
        </div>
      </div>
    </header>
  );
}
