import { t, type Lang } from "../i18n";
import type { Country } from "../types";

// Hard blacklist of countries unavailable in this service:
// HeroSMS IDs "0" (Russia) and "1" (Ukraine), plus code/name variants in any case.
const EXCLUDED_IDS = new Set(["0", "1"]);
const EXCLUDED_TOKENS = new Set([
  "ru", "rus", "rf", "russia", "russian", "россия", "российская", "российская федерация",
  "ua", "ukr", "ukraine", "украина",
]);
const EXCLUDED_FRAGMENTS = ["russia", "ukraine", "росси", "украин"];

export const DEFAULT_COUNTRY = "us";

export function isExcludedCountry(value: string | null | undefined): boolean {
  if (!value) return false;
  const text = value.trim().toLowerCase();
  if (EXCLUDED_IDS.has(text) || EXCLUDED_TOKENS.has(text)) return true;
  if (EXCLUDED_FRAGMENTS.some((fragment) => text.includes(fragment))) return true;
  return text
    .split(/[^0-9a-zа-яё]+/)
    .some((token) => EXCLUDED_IDS.has(token) || EXCLUDED_TOKENS.has(token));
}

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
  const allowed = countries.filter(
    (country) =>
      !isExcludedCountry(country.code) && !isExcludedCountry(country.name)
  );
  const normalized = query.trim().toLowerCase();
  const filtered = allowed.filter(
    (country) =>
      country.name.toLowerCase().includes(normalized) ||
      country.code.toLowerCase().includes(normalized) ||
      country.prefix.includes(normalized)
  );

  return (
    <section>
      <div className="mb-2 flex items-center justify-between">
        <p className="text-xs font-semibold uppercase tracking-wide text-tg-hint">
          {t(lang, "country")}
        </p>
        <span className="text-[11px] text-tg-hint">
          {allowed.length} {t(lang, "countriesCount")}
        </span>
      </div>
      <input
        aria-label={t(lang, "country")}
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
              aria-pressed={selected}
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
