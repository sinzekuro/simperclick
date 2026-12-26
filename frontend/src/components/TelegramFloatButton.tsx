import { hapticImpact } from "../telegram";

const CHANNEL_URL = import.meta.env.VITE_CHANNEL_URL || "https://t.me/simperclick";

export default function TelegramFloatButton({ raised }: { raised: boolean }) {
  const handleClick = () => {
    hapticImpact(window.Telegram?.WebApp ?? null, "light");
    const url = CHANNEL_URL;
    if (window.Telegram?.WebApp?.openTelegramLink) {
      window.Telegram.WebApp.openTelegramLink(url);
    } else {
      window.open(url, "_blank", "noopener,noreferrer");
    }
  };

  return (
    <button
      type="button"
      onClick={handleClick}
      aria-label="Наш канал в Telegram"
      className={`pointer-events-auto absolute bottom-full right-4 flex h-12 w-12 items-center justify-center rounded-full bg-[#2AABEE] text-white shadow-[0_4px_20px_rgba(42,171,238,0.45)] transition hover:bg-[#229ED9] active:scale-95 ${
        raised ? "mb-[22px]" : "mb-4"
      }`}
    >
      <svg viewBox="0 0 24 24" className="-ml-0.5 h-6 w-6" aria-hidden="true">
        <path
          fill="#ffffff"
          d="M21.7 4.4 18.6 19.6c-.2 1-.9 1.3-1.8.8l-5-3.7-2.4 2.3c-.3.3-.5.5-1 .5l.4-5.1 9.3-8.4c.4-.4-.1-.6-.6-.2L6.4 12.4l-4.9-1.5c-1.1-.3-1.1-1.1.2-1.6L20.2 3c.9-.3 1.7.2 1.5 1.4Z"
        />
      </svg>
    </button>
  );
}
