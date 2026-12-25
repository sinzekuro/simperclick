import { t, type Lang } from "../i18n";

interface AuthErrorScreenProps {
  lang: Lang;
  detail?: string;
  onRetry?: () => void;
}

const BOT_URL = (import.meta.env.VITE_BOT_URL as string | undefined) || "https://t.me/simperclick_bot";

/**
 * Shown when the Mini App is opened outside Telegram or initData fails the
 * server-side signature check (401 Unauthorized). There is no DEV_USER
 * fallback: without a valid Telegram signature no data is loaded at all.
 */
export default function AuthErrorScreen({ lang, detail, onRetry }: AuthErrorScreenProps) {
  const openBot = () => {
    const webApp = window.Telegram?.WebApp ?? null;
    try {
      if (webApp?.openTelegramLink) {
        webApp.openTelegramLink(BOT_URL);
        return;
      }
    } catch {
      // fall through
    }
    window.open(BOT_URL, "_blank", "noopener,noreferrer");
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-tg-bg px-6">
      <div className="w-full max-w-sm rounded-3xl border border-tg-border bg-tg-secondary p-6 text-center">
        <div className="mx-auto flex h-16 w-16 items-center justify-center rounded-2xl border border-rose-400/25 bg-rose-500/10 text-3xl text-rose-400">
          ⚠
        </div>
        <h1 className="mt-5 text-xl font-extrabold text-tg-text">{t(lang, "authErrorTitle")}</h1>
        <h2 className="mt-2 text-sm font-semibold text-tg-text">{t(lang, "authErrorSubtitle")}</h2>
        <p className="mt-2 text-sm leading-relaxed text-tg-hint">{t(lang, "authErrorText")}</p>
        {detail && (
          <p className="mt-3 break-words rounded-xl bg-tg-bg px-3 py-2 text-[11px] text-tg-hint">
            {detail}
          </p>
        )}
        <button
          type="button"
          onClick={openBot}
          className="mt-6 w-full rounded-xl bg-gradient-to-r from-[#22D3EE] to-[#14B8A6] py-3.5 text-sm font-bold text-[#03211d] shadow-[0_10px_30px_rgba(34,211,238,0.16)] active:scale-[0.99]"
        >
          {t(lang, "authErrorBotButton")}
        </button>
        {onRetry && (
          <button
            type="button"
            onClick={onRetry}
            className="mt-3 w-full rounded-xl border border-tg-accent py-3.5 text-sm font-bold text-tg-accent active:scale-[0.99]"
          >
            {t(lang, "authErrorRetry")}
          </button>
        )}
      </div>
    </div>
  );
}
