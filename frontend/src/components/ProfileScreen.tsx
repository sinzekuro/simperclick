import { formatPrice, t, type Currency, type Lang } from "../i18n";
import type { TelegramUser, User } from "../types";

interface ProfileScreenProps {
  user: TelegramUser;
  profile: User | null;
  lang: Lang;
  onLangChange: (lang: Lang) => void;
  currency: Currency;
  onCurrencyChange: (currency: Currency) => void;
  totalOrders: number;
  activeOrders: number;
  onTopUp: () => void;
  onAdRequest: () => void;
}

function Segmented<T extends string>({
  value,
  options,
  onChange,
}: {
  value: T;
  options: Array<{ value: T; label: string }>;
  onChange: (value: T) => void;
}) {
  return (
    <div className="flex rounded-xl border border-white/5 bg-[#0c0c0e] p-1">
      {options.map((option) => (
        <button
          key={option.value}
          type="button"
          onClick={() => onChange(option.value)}
          className={`rounded-lg px-3 py-1.5 text-xs font-bold transition ${
            option.value === value
              ? "bg-white text-[#09090B]"
              : "text-white/40 hover:text-white/70"
          }`}
        >
          {option.label}
        </button>
      ))}
    </div>
  );
}

export default function ProfileScreen({
  user,
  profile,
  lang,
  onLangChange,
  currency,
  onCurrencyChange,
  totalOrders,
  activeOrders,
  onTopUp,
  onAdRequest,
}: ProfileScreenProps) {
  const name = profile?.first_name || user.first_name || "User";
  const initial = name.trim().charAt(0).toUpperCase() || "U";
  const username = user.username || profile?.username || "user";

  return (
    <div className="space-y-4">
      {/* Карточка профиля: /profile-bg.png поверх тёмно-бирюзового градиента */}
      <div className="relative overflow-hidden rounded-2xl border border-cyan-500/20 bg-gradient-to-br from-[#0B191E] via-[#161618] to-[#09090B] p-6 text-center">
        <img
          src="/profile-bg.png"
          alt=""
          onError={(event) => {
            event.currentTarget.style.display = "none";
          }}
          className="absolute inset-0 h-full w-full object-cover object-bottom"
        />

        <div className="relative">
          <div className="mx-auto flex h-20 w-20 items-center justify-center rounded-full border border-cyan-400/30 bg-[#0c0c0e]/80 text-3xl font-bold text-white shadow-lg">
            {initial}
          </div>
          <p className="mt-3 text-lg font-bold text-white drop-shadow-md">@{username}</p>
          <p className="text-xs text-white/40">{name}</p>
        </div>
      </div>

      {/* Статистика */}
      <div className="grid grid-cols-2 gap-3">
        <div className="rounded-2xl border border-white/5 bg-[#161618] p-4 text-center">
          <p className="text-xs text-white/40">{t(lang, "totalOrders")}</p>
          <p className="mt-1 text-2xl font-extrabold text-white">{totalOrders}</p>
        </div>
        <div className="rounded-2xl border border-white/5 bg-[#161618] p-4 text-center">
          <p className="text-xs text-white/40">{t(lang, "activeLabel")}</p>
          <p className="mt-1 text-2xl font-extrabold text-cyan-400">{activeOrders}</p>
        </div>
      </div>

      <button
        type="button"
        onClick={onTopUp}
        className="w-full rounded-xl bg-gradient-to-r from-[#06B6D4] to-[#14B8A6] py-3.5 text-sm font-bold text-[#04211D] active:scale-[0.99]"
      >
        {t(lang, "topUp")} · {formatPrice(profile?.balance ?? 0, currency)}
      </button>

      {/* Настройки */}
      <div>
        <h2 className="mb-2 px-1 text-sm font-bold text-white">{t(lang, "settings")}</h2>
        <div className="space-y-2">
          <div className="flex items-center justify-between rounded-2xl border border-white/5 bg-[#161618] p-4">
            <div>
              <p className="text-sm font-bold text-white">{t(lang, "currency")}</p>
              <p className="text-xs text-white/40">{t(lang, "currencyHint")}</p>
            </div>
            <Segmented
              value={currency}
              onChange={onCurrencyChange}
              options={[
                { value: "RUB" as Currency, label: "₽" },
                { value: "USD" as Currency, label: "$" },
              ]}
            />
          </div>

          <div className="flex items-center justify-between rounded-2xl border border-white/5 bg-[#161618] p-4">
            <div>
              <p className="text-sm font-bold text-white">{t(lang, "language")}</p>
              <p className="text-xs text-white/40">Русский / English</p>
            </div>
            <Segmented
              value={lang}
              onChange={onLangChange}
              options={[
                { value: "RU" as Lang, label: "RU" },
                { value: "EN" as Lang, label: "EN" },
              ]}
            />
          </div>

          <div className="flex items-center justify-between rounded-2xl border border-white/5 bg-[#161618] p-4">
            <div>
              <p className="text-sm font-bold text-white">{t(lang, "api")}</p>
              <p className="text-xs text-white/40">{t(lang, "apiHint")}</p>
            </div>
            <span className="text-lg text-white/25">›</span>
          </div>

          <button
            type="button"
            onClick={onAdRequest}
            className="flex w-full items-center justify-between rounded-2xl border border-white/5 bg-[#161618] p-4 text-left active:scale-[0.99]"
          >
            <div>
              <p className="text-sm font-bold text-cyan-400">{t(lang, "adButton")}</p>
              <p className="text-xs text-white/40">{t(lang, "adHint")}</p>
            </div>
            <span className="text-lg text-cyan-400/70">›</span>
          </button>
        </div>
      </div>

      <p className="pt-2 text-center text-xs text-cyan-200/60">@r3ntnums_bot</p>
    </div>
  );
}
