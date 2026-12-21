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

  return (
    <div className="space-y-5">
      <div className="relative overflow-hidden rounded-3xl border border-tg-border bg-tg-secondary p-5 text-center">
        <div
          className="absolute inset-0 opacity-30"
          style={{
            background: "radial-gradient(circle at 50% 0%, rgba(255,107,0,0.45), transparent 60%)",
          }}
        />
        <div className="relative">
          <div className="mx-auto flex h-20 w-20 items-center justify-center rounded-full bg-tg-accent text-3xl font-extrabold text-white shadow-lg">
            {initial}
          </div>
          <p className="mt-3 text-base font-bold text-tg-text">@{user.username || "user"}</p>
          <p className="text-xs text-tg-hint">{name}</p>
        </div>
      </div>

      <div className="grid grid-cols-2 gap-3">
        <div className="rounded-2xl bg-tg-secondary p-4 text-center">
          <p className="text-xs text-tg-hint">{t(lang, "totalOrders")}</p>
          <p className="mt-1 text-2xl font-extrabold text-tg-text">{totalOrders}</p>
        </div>
        <div className="rounded-2xl bg-tg-secondary p-4 text-center">
          <p className="text-xs text-tg-hint">{t(lang, "activeLabel")}</p>
          <p className="mt-1 text-2xl font-extrabold text-tg-accent">{activeOrders}</p>
        </div>
      </div>

      <button
        type="button"
        onClick={onTopUp}
        className="w-full rounded-xl bg-tg-accent py-3.5 text-sm font-bold text-white active:scale-[0.99]"
      >
        {t(lang, "topUp")} · {formatPrice(profile?.balance ?? 0, currency)}
      </button>

      <div>
        <h2 className="mb-2 px-1 text-sm font-bold text-tg-text">{t(lang, "settings")}</h2>
        <div className="space-y-2">
          <div className="rounded-2xl bg-tg-secondary p-4">
            <div className="flex items-center justify-between">
              <div>
                <p className="text-sm font-bold text-tg-text">{t(lang, "currency")}</p>
                <p className="text-xs text-tg-hint">{t(lang, "currencyHint")}</p>
              </div>
              <div className="flex rounded-xl bg-tg-bg p-1">
                {(["RUB", "USD"] as Currency[]).map((item) => (
                  <button
                    key={item}
                    type="button"
                    onClick={() => onCurrencyChange(item)}
                    className={`rounded-lg px-3 py-1.5 text-xs font-bold ${
                      currency === item ? "bg-tg-accent text-white" : "text-tg-hint"
                    }`}
                  >
                    {item === "RUB" ? "₽" : "$"}
                  </button>
                ))}
              </div>
            </div>
          </div>

          <div className="rounded-2xl bg-tg-secondary p-4">
            <div className="flex items-center justify-between">
              <div>
                <p className="text-sm font-bold text-tg-text">{t(lang, "language")}</p>
                <p className="text-xs text-tg-hint">Русский / English</p>
              </div>
              <div className="flex rounded-xl bg-tg-bg p-1">
                {(["RU", "EN"] as Lang[]).map((item) => (
                  <button
                    key={item}
                    type="button"
                    onClick={() => onLangChange(item)}
                    className={`rounded-lg px-3 py-1.5 text-xs font-bold ${
                      lang === item ? "bg-tg-accent text-white" : "text-tg-hint"
                    }`}
                  >
                    {item}
                  </button>
                ))}
              </div>
            </div>
          </div>

          <div className="flex items-center justify-between rounded-2xl bg-tg-secondary p-4">
            <div>
              <p className="text-sm font-bold text-tg-text">{t(lang, "api")}</p>
              <p className="text-xs text-tg-hint">{t(lang, "apiHint")}</p>
            </div>
            <span className="text-lg text-tg-hint">›</span>
          </div>

          <button
            type="button"
            onClick={onAdRequest}
            className="flex w-full items-center justify-between rounded-2xl bg-tg-secondary p-4 text-left active:scale-[0.99]"
          >
            <div>
              <p className="text-sm font-bold text-tg-accent">{t(lang, "adButton")}</p>
              <p className="text-xs text-tg-hint">{t(lang, "adHint")}</p>
            </div>
            <span className="text-lg text-tg-accent">›</span>
          </button>
        </div>
      </div>
    </div>
  );
}
