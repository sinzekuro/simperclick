import { formatPrice, t, type Currency, type Lang } from "../i18n";
import type { Service } from "../types";

interface PopularServicesProps {
  services: Service[];
  value: string;
  lang: Lang;
  currency: Currency;
  onSelect: (code: string) => void;
}

const TOP_SERVICES = [
  { code: "tg", label: "Telegram" },
  { code: "vk", label: "ВКонтакте" },
  { code: "go", label: "YouTube" },
];

function TelegramLogo() {
  return (
    <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-gradient-to-br from-[#37b6f0] to-[#0e8fd6] text-white shadow-[inset_0_1px_0_rgba(255,255,255,0.28)] ring-1 ring-white/10">
      <svg viewBox="0 0 24 24" className="h-5 w-5" fill="currentColor" aria-hidden="true">
        <path d="M21.7 4.4 18.6 19.6c-.2 1-.9 1.3-1.8.8l-5-3.7-2.4 2.3c-.3.3-.5.5-1 .5l.4-5.1 9.3-8.4c.4-.4-.1-.6-.6-.2L6.4 12.4l-4.9-1.5c-1.1-.3-1.1-1.1.2-1.6L20.2 3c.9-.3 1.7.2 1.5 1.4Z" />
      </svg>
    </span>
  );
}

function VkLogo() {
  return (
    <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-gradient-to-br from-[#5c9dee] to-[#2a5885] text-[13px] font-extrabold text-white shadow-[inset_0_1px_0_rgba(255,255,255,0.28)] ring-1 ring-white/10">
      VK
    </span>
  );
}

function YouTubeLogo() {
  return (
    <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-gradient-to-br from-[#ff4b4b] to-[#c81e1e] shadow-[inset_0_1px_0_rgba(255,255,255,0.28)] ring-1 ring-white/10">
      <svg viewBox="0 0 28 20" className="h-6 w-6" aria-hidden="true">
        <rect x="1" y="1" width="26" height="18" rx="5" fill="#FF0033" />
        <path d="M11.5 5.8 18.5 10l-7 4.2V5.8Z" fill="#ffffff" />
      </svg>
    </span>
  );
}

const LOGOS: Record<string, React.ReactNode> = {
  tg: <TelegramLogo />,
  vk: <VkLogo />,
  go: <YouTubeLogo />,
};

export default function PopularServices({
  services,
  value,
  lang,
  currency,
  onSelect,
}: PopularServicesProps) {
  return (
    <section>
      <p className="mb-2.5 text-xs font-medium uppercase tracking-wider text-zinc-400">
        {t(lang, "popular")}
      </p>
      <div className="mb-5 grid grid-cols-3 gap-2.5">
        {TOP_SERVICES.map((item) => {
          const service = services.find((entry) => entry.code === item.code);
          const selected = value === item.code;
          return (
            <button
              key={item.code}
              type="button"
              disabled={!service}
              onClick={() => onSelect(item.code)}
              aria-pressed={selected}
              className={`relative flex flex-col items-center justify-center rounded-2xl border p-3 transition-colors duration-200 active:scale-[0.98] ${
                selected
                  ? "border-cyan-400 bg-cyan-500/10"
                  : "border-cyan-500/20 bg-gradient-to-b from-[#161618] via-[#161618] to-[#0B1E24] hover:border-cyan-400/50"
              }`}
            >
              <span className="absolute right-1.5 top-1.5 rounded bg-cyan-500/15 px-1.5 py-0.5 text-[10px] font-semibold text-cyan-400">
                TOP
              </span>
              {LOGOS[item.code]}
              <span className="mt-2 w-full truncate text-center text-xs font-semibold text-white">
                {item.label}
              </span>
              <span className="mt-0.5 text-[11px] font-medium text-cyan-400">
                {service ? `${t(lang, "from")} ${formatPrice(service.price, currency)}` : "—"}
              </span>
            </button>
          );
        })}
      </div>
    </section>
  );
}
