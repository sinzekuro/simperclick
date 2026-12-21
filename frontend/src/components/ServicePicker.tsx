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

const BRANDS: Record<string, { glyph: string; color: string }> = {
  telegram: { glyph: "✈", color: "#2AABEE" },
  whatsapp: { glyph: "💬", color: "#25D366" },
  google: { glyph: "G", color: "#FFFFFF" },
  openai: { glyph: "✳", color: "#10A37F" },
  discord: { glyph: "🎮", color: "#5865F2" },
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
        <span className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-tg-hint">
          🔍
        </span>
        <input
          value={query}
          onChange={(event) => onQueryChange(event.target.value)}
          placeholder={t(lang, "searchService")}
          className="w-full rounded-2xl bg-tg-secondary py-3 pl-10 pr-4 text-sm text-tg-text outline-none placeholder:text-tg-hint"
        />
      </div>

      <div className="mt-3 space-y-2.5">
        {filtered.map((service) => {
          const selected = service.code === value;
          const brand = BRANDS[service.code] ?? { glyph: "•", color: "#ff6b00" };
          return (
            <button
              key={service.code}
              type="button"
              onClick={() => onChange(service.code)}
              className={`flex w-full items-center gap-3 rounded-2xl border px-3 py-3 text-left transition active:scale-[0.99] ${
                selected
                  ? "border-tg-accent bg-tg-secondary"
                  : "border-transparent bg-tg-secondary"
              }`}
            >
              <span
                className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl text-lg font-bold"
                style={{
                  backgroundColor: brand.color,
                  color: service.code === "google" ? "#17212b" : "#ffffff",
                }}
              >
                {brand.glyph}
              </span>
              <span className="min-w-0 flex-1">
                <span className="block truncate text-sm font-bold text-tg-text">
                  {service.name}
                </span>
                <span className="block text-xs text-tg-hint">
                  {t(lang, "from")} {formatPrice(service.price, currency)}
                </span>
              </span>
              <span className="text-lg text-tg-hint">›</span>
            </button>
          );
        })}

        {loading && <p className="py-3 text-center text-sm text-tg-hint">{t(lang, "loading")}</p>}
        {!loading && filtered.length === 0 && (
          <p className="py-3 text-center text-sm text-tg-hint">{t(lang, "serviceNotFound")}</p>
        )}
      </div>
    </section>
  );
}
