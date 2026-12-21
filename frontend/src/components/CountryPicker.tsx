import { t, type Lang } from "../i18n";
import type { Country } from "../types";

interface CountryPickerProps {
  countries: Country[];
  value: string;
  onChange: (code: string) => void;
  query: string;
  onQueryChange: (query: string) => void;
  lang: Lang;
}

export default function CountryPicker({
  countries,
  value,
  onChange,
  query,
  onQueryChange,
  lang,
}: CountryPickerProps) {
  const normalized = query.trim().toLowerCase();
  const filtered = countries.filter(
    (country) =>
      country.name.toLowerCase().includes(normalized) ||
      country.code.includes(normalized)
  );

  return (
    <section>
      <div className="mb-2 flex items-center justify-between">
        <p className="text-xs font-semibold uppercase tracking-wide text-tg-hint">
          {t(lang, "country")}
        </p>
        <span className="text-[11px] text-tg-hint">
          {countries.length} {t(lang, "countriesCount")}
        </span>
      </div>
      <input
        value={query}
        onChange={(event) => onQueryChange(event.target.value)}
        placeholder={t(lang, "country")}
        className="mb-2 w-full rounded-xl bg-tg-secondary px-3 py-2 text-xs text-tg-text outline-none placeholder:text-tg-hint"
      />

      <div className="flex gap-2 overflow-x-auto pb-1">
        {filtered.map((country) => {
          const selected = country.code === value;
          return (
            <button
              key={country.code}
              type="button"
              onClick={() => onChange(country.code)}
              className={`flex shrink-0 items-center gap-1.5 rounded-full border px-3 py-2 text-sm ${
                selected
                  ? "border-[#22D3EE] bg-[#22D3EE] font-bold text-[#04211d]"
                  : "border-tg-border bg-tg-secondary text-tg-text"
              }`}
            >
              <span>{country.flag}</span>
              {country.name}
            </button>
          );
        })}
        {filtered.length === 0 && (
          <p className="w-full py-2 text-center text-sm text-tg-hint">
            {t(lang, "countryNotFound")}
          </p>
        )}
      </div>
    </section>
  );
}
