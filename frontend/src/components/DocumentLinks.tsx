import { t, type Lang } from "../i18n";
import { openLink } from "../telegram";

export const PRIVACY_URL = "https://telegra.ph/Politiki-konfidencialnosti-12-24";
export const TERMS_URL = "https://telegra.ph/Polzovatelskogo-soglasheniya-12-24";

interface DocumentLinksProps {
  lang: Lang;
  className?: string;
}

export default function DocumentLinks({ lang, className = "" }: DocumentLinksProps) {
  const handleOpen = (url: string) => {
    openLink(window.Telegram?.WebApp ?? null, url);
  };

  return (
    <div className={`flex flex-wrap items-center justify-center gap-x-4 gap-y-1 ${className}`}>
      <button
        type="button"
        onClick={() => handleOpen(PRIVACY_URL)}
        className="underline decoration-white/25 underline-offset-2 transition hover:text-cyan-300"
      >
        {t(lang, "privacy")}
      </button>
      <button
        type="button"
        onClick={() => handleOpen(TERMS_URL)}
        className="underline decoration-white/25 underline-offset-2 transition hover:text-cyan-300"
      >
        {t(lang, "terms")}
      </button>
    </div>
  );
}
