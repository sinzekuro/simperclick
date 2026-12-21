import { formatPrice, t, type Currency, type Lang } from "../i18n";
import type { Service } from "../types";

interface ServicePickerProps {
  services: Service[];
  value: string;
  onChange: (code: string) => void;
  query: string;
  onQueryChange: (query: string) => void;
  loading: boolean;
  lang: Lang;
  currency: Currency;
}

function SearchIcon() {
  return (
    <svg
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.8"
      strokeLinecap="round"
      className="h-[18px] w-[18px]"
      aria-hidden="true"
    >
      <circle cx="11" cy="11" r="6.5" />
      <path d="m16 16 4 4" />
    </svg>
  );
}

function ChevronIcon() {
  return (
    <svg
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.9"
      strokeLinecap="round"
      strokeLinejoin="round"
      className="h-4 w-4"
      aria-hidden="true"
    >
      <path d="m9 6 6 6-6 6" />
    </svg>
  );
}

function TelegramGlyph() {
  return (
    <svg viewBox="0 0 24 24" className="h-[22px] w-[22px]" fill="currentColor" aria-hidden="true">
      <path d="M21.7 4.4 18.6 19.6c-.2 1-.9 1.3-1.8.8l-5-3.7-2.4 2.3c-.3.3-.5.5-1 .5l.4-5.1 9.3-8.4c.4-.4-.1-.6-.6-.2L6.4 12.4l-4.9-1.5c-1.1-.3-1.1-1.1.2-1.6L20.2 3c.9-.3 1.7.2 1.5 1.4Z" />
    </svg>
  );
}

function WhatsAppGlyph() {
  return (
    <svg viewBox="0 0 24 24" className="h-[22px] w-[22px]" aria-hidden="true">
      <path
        d="M12 3.2a8.7 8.7 0 0 0-7.5 13.1L3.3 20.7l4.5-1.2A8.7 8.7 0 1 0 12 3.2Z"
        fill="#ffffff"
      />
      <path
        d="M9.1 7.3c.2-.4.7-.4.9 0l.8 1.6c.1.2 0 .5-.2.7l-.6.5c.5 1 1.2 1.7 2.2 2.2l.5-.6c.2-.2.5-.3.7-.2l1.6.8c.4.2.5.7.2 1-.6.7-1.4 1-2.2.9-2.3-.4-4.1-2.2-4.5-4.5-.2-.8.1-1.7.6-2.4Z"
        fill="#1FAF5A"
      />
    </svg>
  );
}

function GoogleGlyph() {
  return (
    <svg viewBox="0 0 24 24" className="h-[22px] w-[22px]" aria-hidden="true">
      <defs>
        <linearGradient id="spc-google-g" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0%" stopColor="#4285F4" />
          <stop offset="38%" stopColor="#EA4335" />
          <stop offset="68%" stopColor="#FBBC05" />
          <stop offset="100%" stopColor="#34A853" />
        </linearGradient>
      </defs>
      <text
        x="12"
        y="16.8"
        textAnchor="middle"
        fontSize="15.5"
        fontWeight="700"
        fill="url(#spc-google-g)"
        fontFamily="-apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif"
      >
        G
      </text>
    </svg>
  );
}

function OpenAIGlyph() {
  return (
    <svg
      viewBox="0 0 24 24"
      className="h-[22px] w-[22px]"
      fill="none"
      stroke="currentColor"
      strokeWidth="2.1"
      strokeLinecap="round"
      aria-hidden="true"
    >
      <path d="M12 4.6v14.8" />
      <path d="M5.6 8.3l12.8 7.4" />
      <path d="M18.4 8.3 5.6 15.7" />
    </svg>
  );
}

function DiscordGlyph() {
  return (
    <svg viewBox="0 0 24 24" className="h-[22px] w-[22px]" aria-hidden="true">
      <path
        d="M8.3 6.3c1.9-.7 5.5-.7 7.4 0 .5.2 1 .6 1.3 1.1l1.5 2.6c.9 1.6 1.3 3.8 1.1 6-.1.8-.8 1.3-1.5 1.1l-1.9-.6c-1.5.4-3.4.4-4.9 0l-1.9.6c-.7.2-1.4-.3-1.5-1.1-.2-2.2.2-4.4 1.1-6l1.5-2.6c.3-.5.8-.9 1.3-1.1Z"
        fill="currentColor"
      />
      <circle cx="9.6" cy="12.7" r="1.15" fill="rgba(0,0,0,0.45)" />
      <circle cx="14.4" cy="12.7" r="1.15" fill="rgba(0,0,0,0.45)" />
    </svg>
  );
}

function FallbackGlyph({ name }: { name: string }) {
  return (
    <span className="text-[15px] font-bold leading-none text-white">
      {(name.trim().charAt(0) || "?").toUpperCase()}
    </span>
  );
}

const BRANDS: Record<string, { bg: string; glyph: React.ReactNode }> = {
  telegram: {
    bg: "linear-gradient(140deg, #37b6f0 0%, #0e8fd6 100%)",
    glyph: <TelegramGlyph />,
  },
  whatsapp: {
    bg: "linear-gradient(140deg, #3be077 0%, #128c7e 100%)",
    glyph: <WhatsAppGlyph />,
  },
  google: {
    bg: "linear-gradient(140deg, #ffffff 0%, #e9ebee 100%)",
    glyph: <GoogleGlyph />,
  },
  openai: {
    bg: "linear-gradient(140deg, #19c39a 0%, #0a6b55 100%)",
    glyph: <OpenAIGlyph />,
  },
  discord: {
    bg: "linear-gradient(140deg, #7a85ff 0%, #4752c4 100%)",
    glyph: <DiscordGlyph />,
  },
};

const FALLBACK_BRAND = {
  bg: "linear-gradient(140deg, #06b6d4 0%, #0e7490 100%)",
};

export default function ServicePicker({
  services,
  value,
  onChange,
  query,
  onQueryChange,
  loading,
  lang,
  currency,
}: ServicePickerProps) {
  const normalized = query.trim().toLowerCase();
  const filtered = services.filter((service) =>
    service.name.toLowerCase().includes(normalized)
  );

  return (
    <section>
      <div className="relative">
        <span className="pointer-events-none absolute left-3.5 top-1/2 -translate-y-1/2 text-white/30">
          <SearchIcon />
        </span>
        <input
          value={query}
          onChange={(event) => onQueryChange(event.target.value)}
          placeholder={t(lang, "searchService")}
          className="h-11 w-full rounded-2xl border border-white/[0.06] bg-[#161618] pl-10 pr-10 text-sm text-white outline-none transition-colors duration-200 placeholder:text-white/30 focus:border-[#22D3EE]/40 focus:bg-[#19191c]"
          aria-label={t(lang, "searchService")}
        />
        {query && (
          <button
            type="button"
            onClick={() => onQueryChange("")}
            aria-label={t(lang, "close")}
            className="absolute right-2 top-1/2 flex h-7 w-7 -translate-y-1/2 items-center justify-center rounded-full text-white/40 transition hover:bg-white/[0.06] hover:text-white/70"
          >
            <svg
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              strokeWidth="2"
              strokeLinecap="round"
              className="h-3.5 w-3.5"
              aria-hidden="true"
            >
              <path d="m7 7 10 10M17 7 7 17" />
            </svg>
          </button>
        )}
      </div>

      <div className="mt-3 space-y-2.5">
        {filtered.map((service) => {
          const selected = service.code === value;
          const brand = BRANDS[service.code] ?? FALLBACK_BRAND;
          return (
            <button
              key={service.code}
              type="button"
              onClick={() => onChange(service.code)}
              aria-pressed={selected}
              className={`group flex w-full items-center gap-3 rounded-2xl border p-3 text-left transition-all duration-200 active:scale-[0.99] ${
                selected
                  ? "border-[#22D3EE]/50 bg-[#161618] shadow-[0_0_0_1px_rgba(34,211,238,0.12),0_10px_30px_rgba(34,211,238,0.08)]"
                  : "border-white/[0.06] bg-[#161618] hover:border-white/[0.12]"
              }`}
            >
              <span
                className="flex h-11 w-11 shrink-0 items-center justify-center rounded-[14px] text-white shadow-[inset_0_1px_0_rgba(255,255,255,0.28),0_4px_14px_rgba(0,0,0,0.4)] ring-1 ring-white/10"
                style={{ backgroundImage: brand.bg }}
              >
                {brand.glyph ?? <FallbackGlyph name={service.name} />}
              </span>

              <span className="min-w-0 flex-1">
                <span className="block truncate text-sm font-semibold text-white">
                  {service.name}
                </span>
                <span className="mt-0.5 block text-xs text-white/40">
                  {t(lang, "from")} {formatPrice(service.price, currency)}
                </span>
              </span>

              <span
                className={`shrink-0 transition-colors duration-200 ${
                  selected
                    ? "text-[#22D3EE]"
                    : "text-white/25 group-hover:text-white/50"
                }`}
              >
                <ChevronIcon />
              </span>
            </button>
          );
        })}

        {loading && (
          <p className="py-6 text-center text-sm text-white/35">{t(lang, "loading")}</p>
        )}
        {!loading && filtered.length === 0 && (
          <p className="py-6 text-center text-sm text-white/35">
            {t(lang, "serviceNotFound")}
          </p>
        )}
      </div>
    </section>
  );
}
