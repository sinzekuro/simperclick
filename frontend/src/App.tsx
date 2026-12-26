import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import AuthErrorScreen from "./components/AuthErrorScreen";
import AdRequestModal from "./components/AdRequestModal";
import BottomNav from "./components/BottomNav";
import BuyBar from "./components/BuyBar";
import CountryPicker, { DEFAULT_COUNTRY, isExcludedCountry } from "./components/CountryPicker";
import DocumentLinks from "./components/DocumentLinks";
import Header from "./components/Header";
import OrderCard from "./components/OrderCard";
import PopularServices from "./components/PopularServices";
import ProfileScreen from "./components/ProfileScreen";
import PromoBanner from "./components/PromoBanner";
import ServicePicker from "./components/ServicePicker";
import SubscriptionGate from "./components/SubscriptionGate";
import Toast from "./components/Toast";
import TelegramFloatButton from "./components/TelegramFloatButton";
import TopUpModal from "./components/TopUpModal";
import { AuthError, api } from "./api";
import { formatPrice, interpolate, t, type Currency, type Lang } from "./i18n";
import {
  getTelegramUser,
  getWebApp,
  hapticImpact,
  hapticNotification,
  openLink,
  showToast,
  type TelegramWebApp,
} from "./telegram";
import type {
  Catalog,
  Order,
  SubscriptionStatus,
  Tab,
  TelegramUser,
  User,
} from "./types";

const CHANNEL_URL = import.meta.env.VITE_CHANNEL_URL || "https://t.me/simperclick";

function usePreference<T extends string>(key: string, fallback: T, alternative: T) {
  const [value, setValue] = useState<T>(() => {
    try {
      return localStorage.getItem(key) === alternative ? alternative : fallback;
    } catch {
      return fallback;
    }
  });
  useEffect(() => {
    try {
      localStorage.setItem(key, value);
    } catch {
      // Some WebViews restrict storage; preferences still work for this session.
    }
  }, [key, value]);
  return [value, setValue] as const;
}

export default function App() {
  const user = useMemo<TelegramUser | null>(() => getTelegramUser(), []);
  const webAppRef = useRef<TelegramWebApp | null>(null);
  const pendingRef = useRef<Set<number>>(new Set());
  const knownCodesRef = useRef<Set<number>>(new Set());
  const toastTimerRef = useRef<number | null>(null);

  const [lang, setLang] = usePreference<Lang>("sms-app-lang", "RU", "EN");
  const [currency, setCurrency] = usePreference<Currency>("sms-app-currency", "RUB", "USD");
  const [subscription, setSubscription] = useState<SubscriptionStatus | null>(null);
  const [checkingSub, setCheckingSub] = useState(false);
  const [subscriptionError, setSubscriptionError] = useState(false);
  const [profile, setProfile] = useState<User | null>(null);
  const [catalog, setCatalog] = useState<Catalog>({
    countries: [],
    services: [],
    markup: 4.0,
  });
  const [country, setCountry] = useState(DEFAULT_COUNTRY);
  const [service, setService] = useState("");
  const [countryQuery, setCountryQuery] = useState("");
  const [serviceQuery, setServiceQuery] = useState("");
  const [orders, setOrders] = useState<Order[]>([]);
  const [tab, setTab] = useState<Tab>("home");
  const [loadingCatalog, setLoadingCatalog] = useState(true);
  const [catalogError, setCatalogError] = useState(false);
  const [catalogTick, setCatalogTick] = useState(0);
  const [busy, setBusy] = useState(false);
  const [busyOrderId, setBusyOrderId] = useState<number | null>(null);
  const [topUpOpen, setTopUpOpen] = useState(false);
  const [adOpen, setAdOpen] = useState(false);
  const [adBusy, setAdBusy] = useState(false);
  const [toast, setToast] = useState({ message: "", error: false });
  const [now, setNow] = useState(Date.now());
  const [bootError, setBootError] = useState("");
  const [authError, setAuthError] = useState("");
  const [bootTick, setBootTick] = useState(0);

  const selectedService = catalog.services.find((item) => item.code === service);
  const activeCount = orders.filter((order) => order.status === "active").length;
  const ready = subscription?.subscribed === true && !authError;
  const buyBarVisible =
    ready &&
    Boolean(profile) &&
    !loadingCatalog &&
    !catalogError &&
    tab === "home" &&
    !topUpOpen &&
    !adOpen &&
    Boolean(selectedService);
  const countryName =
    catalog.countries.find((item) => item.code === country)?.name ?? country.toUpperCase();

  const notify = useCallback((message: string, error = false) => {
    setToast({ message, error });
    showToast(webAppRef.current, message);
    if (toastTimerRef.current !== null) clearTimeout(toastTimerRef.current);
    toastTimerRef.current = window.setTimeout(() => {
      setToast({ message: "", error: false });
    }, 3200);
  }, []);

  const handleAuthFailure = useCallback((error: unknown) => {
    if (error instanceof AuthError) {
      setAuthError(error.message || "Требуется авторизация Telegram");
      return true;
    }
    return false;
  }, []);

  useEffect(() => {
    document.documentElement.lang = lang.toLowerCase();
  }, [lang]);

  useEffect(() => {
    webAppRef.current = getWebApp();
    return () => {
      if (toastTimerRef.current !== null) clearTimeout(toastTimerRef.current);
    };
  }, []);

  useEffect(() => {
    if (!user) return;
    let cancelled = false;
    setCheckingSub(true);
    setSubscriptionError(false);
    api.subscription(user.id)
      .then((status) => {
        if (!cancelled) setSubscription(status);
      })
      .catch((error: unknown) => {
        if (cancelled || handleAuthFailure(error)) return;
        setSubscriptionError(true);
        setSubscription({ subscribed: false, channel_url: CHANNEL_URL });
      })
      .finally(() => {
        if (!cancelled) setCheckingSub(false);
      });
    return () => {
      cancelled = true;
    };
  }, [user, bootTick, handleAuthFailure]);

  const refreshOrders = useCallback(async () => {
    if (!user) return;
    try {
      setOrders(await api.getOrders(user.id));
    } catch (error) {
      if (handleAuthFailure(error)) return;
      notify(error instanceof Error ? error.message : "Ошибка загрузки", true);
    }
  }, [user, notify, handleAuthFailure]);

  const refreshProfile = useCallback(async () => {
    if (!user) return;
    try {
      setProfile(await api.auth(user));
    } catch (error) {
      if (handleAuthFailure(error)) return;
      // Balance refresh is best-effort; keep the previous value.
    }
  }, [user, handleAuthFailure]);

  useEffect(() => {
    if (!ready) return;
    let cancelled = false;
    setBootError("");

    async function bootstrap() {
      if (!user) return;
      try {
        const [profileData, ordersData] = await Promise.all([
          api.auth(user),
          api.getOrders(user.id),
        ]);
        if (cancelled) return;
        setProfile(profileData);
        setOrders(ordersData);
        ordersData.forEach((order) => {
          if (order.sms_code) knownCodesRef.current.add(order.id);
        });
      } catch (error) {
        if (cancelled) return;
        if (handleAuthFailure(error)) return;
        const message = error instanceof Error ? error.message : "Ошибка подключения";
        setBootError(message);
      }
    }

    void bootstrap();
    return () => {
      cancelled = true;
    };
  }, [user, ready, bootTick, handleAuthFailure]);

  useEffect(() => {
    if (!ready) return;
    let cancelled = false;
    setLoadingCatalog(true);
    setCatalogError(false);
    setCatalog((current) => ({ ...current, services: [] }));
    api
      .getServices(country)
      .then((data) => {
        if (cancelled) return;
        const allowedCountries = data.countries.filter(
          (item) => !isExcludedCountry(item.code) && !isExcludedCountry(item.name)
        );
        const fallback = allowedCountries[0]?.code;
        if (!allowedCountries.some((item) => item.code === country) && fallback) {
          setCountry(fallback);
          return;
        }
        setCatalog({ ...data, countries: allowedCountries });
        setLoadingCatalog(false);
      })
      .catch((error: unknown) => {
        if (cancelled) return;
        setLoadingCatalog(false);
        if (handleAuthFailure(error)) return;
        setCatalogError(true);
      });
    return () => {
      cancelled = true;
    };
  }, [country, ready, catalogTick, handleAuthFailure]);

  useEffect(() => {
    if (!ready || tab !== "orders" || activeCount === 0) return;
    setNow(Date.now());
    const timer = window.setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(timer);
  }, [tab, activeCount, ready]);

  const activeKey = orders
    .filter((order) => order.status === "active")
    .map((order) => order.id)
    .join(",");

  useEffect(() => {
    if (!activeKey || !ready) return;
    const ids = activeKey.split(",").map(Number);
    let stopped = false;

    async function poll() {
      for (const id of ids) {
        if (stopped || pendingRef.current.has(id)) continue;
        pendingRef.current.add(id);
        try {
          const updated = await api.checkSms(id);
          if (stopped) continue;
          if (updated.sms_code && !knownCodesRef.current.has(id)) {
            knownCodesRef.current.add(id);
            hapticNotification(webAppRef.current, "success");
            notify(interpolate(t(lang, "codeArrived"), { code: updated.sms_code }));
          }
          setOrders((previous) =>
            previous.map((order) => (order.id === id && order.status === "active" ? updated : order))
          );
        } catch (error) {
          if (stopped || handleAuthFailure(error)) return;
        } finally {
          pendingRef.current.delete(id);
        }
      }
    }

    const timer = window.setInterval(() => {
      void poll();
    }, 3000);
    return () => {
      stopped = true;
      clearInterval(timer);
    };
  }, [activeKey, lang, notify, ready, handleAuthFailure]);

  const handleBuy = useCallback(async () => {
    if (!user || !buyBarVisible || busy || isExcludedCountry(country)) return;
    setBusy(true);
    hapticImpact(webAppRef.current, "medium");
    try {
      const order = await api.buy(user.id, country, service);
      setOrders((previous) => [order, ...previous]);
      setTab("orders");
      setService("");
      hapticNotification(webAppRef.current, "success");
      notify(t(lang, "bought"));
      void refreshProfile();
    } catch (error) {
      if (handleAuthFailure(error)) return;
      hapticNotification(webAppRef.current, "error");
      const message = error instanceof Error ? error.message : "Ошибка покупки";
      notify(message, true);
      if (message.includes("баланс")) setTopUpOpen(true);
    } finally {
      setBusy(false);
    }
  }, [user, buyBarVisible, busy, country, service, lang, notify, handleAuthFailure, refreshProfile]);

  const handleSelectService = useCallback((code: string) => {
    hapticImpact(webAppRef.current, "light");
    setService((current) => (current === code ? "" : code));
  }, []);

  const handleResetSelection = useCallback(() => {
    hapticImpact(webAppRef.current, "light");
    setService("");
  }, []);

  useEffect(() => {
    const button = webAppRef.current?.BackButton;
    if (!button) return;

    const handler = () => {
      hapticImpact(webAppRef.current, "light");
      if (adOpen) setAdOpen(false);
      else if (topUpOpen) setTopUpOpen(false);
      else if (tab !== "home") setTab("home");
      else if (service) setService("");
    };

    if (ready && (adOpen || topUpOpen || service || tab !== "home")) button.show();
    else button.hide();
    button.onClick(handler);
    return () => button.offClick(handler);
  }, [tab, topUpOpen, adOpen, ready, service]);

  const handleCopy = useCallback(
    async (text: string, label: string) => {
      hapticImpact(webAppRef.current, "light");
      try {
        if (!navigator.clipboard?.writeText) throw new Error("clipboard unavailable");
        await navigator.clipboard.writeText(text);
      } catch {
        const textarea = document.createElement("textarea");
        textarea.value = text;
        textarea.style.position = "fixed";
        textarea.style.opacity = "0";
        try {
          document.body.appendChild(textarea);
          textarea.select();
          if (!document.execCommand("copy")) throw new Error("copy unavailable");
        } catch {
          notify(t(lang, "copyError"), true);
          return;
        } finally {
          textarea.remove();
        }
      }
      notify(interpolate(t(lang, "copied"), { label }));
    },
    [lang, notify]
  );

  const handleCancel = useCallback(
    async (order: Order) => {
      if (!user) return;
      setBusyOrderId(order.id);
      hapticImpact(webAppRef.current, "light");
      try {
        const updated = await api.cancel(order.id);
        setOrders((previous) =>
          previous.map((item) => (item.id === order.id ? updated : item))
        );
        void refreshProfile();
        notify(
          updated.refunded > 0
            ? interpolate(t(lang, "refund"), {
                amount: formatPrice(updated.refunded, currency),
              })
            : t(lang, "cancelled")
        );
      } catch (error) {
        if (handleAuthFailure(error)) return;
        notify(error instanceof Error ? error.message : "Ошибка отмены", true);
      } finally {
        setBusyOrderId(null);
      }
    },
    [user, lang, currency, notify, handleAuthFailure, refreshProfile]
  );

  const handleResend = useCallback(
    async (order: Order) => {
      setBusyOrderId(order.id);
      hapticImpact(webAppRef.current, "light");
      try {
        await api.resend(order.id);
        notify(t(lang, "resend"));
      } catch (error) {
        if (handleAuthFailure(error)) return;
        notify(error instanceof Error ? error.message : "Ошибка запроса", true);
      } finally {
        setBusyOrderId(null);
      }
    },
    [lang, notify, handleAuthFailure]
  );

  const handleAdRequest = useCallback(
    async (contact: string, message: string) => {
      if (!user) return;
      setAdBusy(true);
      hapticImpact(webAppRef.current, "medium");
      try {
        await api.sendAdRequest(user.id, contact, message);
        setAdOpen(false);
        hapticNotification(webAppRef.current, "success");
        notify(t(lang, "adSuccess"));
      } catch (error) {
        if (handleAuthFailure(error)) return;
        hapticNotification(webAppRef.current, "error");
        notify(error instanceof Error ? error.message : t(lang, "adError"), true);
      } finally {
        setAdBusy(false);
      }
    },
    [user, lang, notify, handleAuthFailure]
  );

  const switchTab = useCallback(
    (next: Tab) => {
      setTab(next);
      hapticImpact(webAppRef.current, "light");
      if (next === "orders") void refreshOrders();
    },
    [refreshOrders]
  );

  const retryBoot = () => {
    setSubscription(null);
    setAuthError("");
    setBootTick((tick) => tick + 1);
  };

  if (!user) {
    return <AuthErrorScreen lang={lang} detail="Telegram WebApp initData не найден" />;
  }

  if (authError) {
    return <AuthErrorScreen lang={lang} detail={authError} onRetry={retryBoot} />;
  }

  if (subscription === null) {
    return (
      <div role="status" className="grid min-h-screen place-items-center bg-tg-bg text-sm text-tg-hint">
        {t(lang, "checking")}
      </div>
    );
  }

  if (!subscription.subscribed) {
    return (
      <SubscriptionGate
        channelUrl={subscription.channel_url}
        lang={lang}
        busy={checkingSub}
        error={subscriptionError}
        onOpen={() => openLink(webAppRef.current, subscription.channel_url)}
        onCheck={() => setBootTick((tick) => tick + 1)}
      />
    );
  }

  return (
    <div className="min-h-screen bg-tg-bg">
      <Header
        currency={currency}
        balanceUsd={profile?.balance ?? 0}
        onTopUp={() => setTopUpOpen(true)}
        showBack={tab !== "home"}
        onBack={() => switchTab("home")}
        showBalance={tab !== "orders"}
      />

      <main
        className="mx-auto w-full max-w-md px-4 pt-4 pb-24"
        style={
          buyBarVisible
            ? { paddingBottom: "calc(env(safe-area-inset-bottom, 0px) + 180px)" }
            : undefined
        }
      >
        {bootError && (
          <div role="alert" className="mb-4 rounded-xl border border-tg-danger px-4 py-3 text-sm text-tg-danger">
            {bootError}
            <button type="button" onClick={retryBoot} className="ml-2 font-semibold text-tg-accent">
              {t(lang, "authErrorRetry")}
            </button>
          </div>
        )}

        {tab === "home" && (
          <div className="space-y-4">
            <PromoBanner onOpenProfile={() => setTab("profile")} />

            <div className="space-y-4">
              {serviceQuery.trim().length === 0 && (
                <PopularServices
                  services={catalog.services}
                  value={service}
                  lang={lang}
                  currency={currency}
                  onSelect={handleSelectService}
                />
              )}
              <CountryPicker
                countries={catalog.countries}
                value={country}
                onChange={(next) => {
                  if (next === country) return;
                  setLoadingCatalog(true);
                  setCountry(next);
                }}
                query={countryQuery}
                onQueryChange={setCountryQuery}
                lang={lang}
              />
              <ServicePicker
                services={catalog.services}
                value={service}
                onChange={handleSelectService}
                query={serviceQuery}
                onQueryChange={setServiceQuery}
                loading={loadingCatalog}
                error={catalogError}
                onRetry={() => setCatalogTick((tick) => tick + 1)}
                lang={lang}
                currency={currency}
              />
              <p className="px-2 text-center text-[11px] leading-relaxed text-tg-hint">
                {t(lang, "purchaseHint")}
              </p>
            </div>

            <footer className="pt-4 text-center text-[11px] text-tg-hint">
              <DocumentLinks lang={lang} />
            </footer>
          </div>
        )}

        {tab === "orders" && (
          <div className="space-y-4">
            {orders.length === 0 ? (
              <div className="flex flex-col items-center px-6 py-20 text-center">
                <div className="flex h-16 w-16 items-center justify-center rounded-full border border-white/5 bg-[#161618] text-3xl text-cyan-400">
                  ◷
                </div>
                <p className="mt-6 text-lg font-bold text-white">{t(lang, "noOrders")}</p>
                <button
                  type="button"
                  onClick={() => switchTab("home")}
                  className="mt-6 rounded-xl bg-white px-6 py-3 text-sm font-bold text-black active:scale-95"
                >
                  {t(lang, "chooseNumber")} →
                </button>
              </div>
            ) : (
              <>
                <div className="flex items-center justify-between">
                  <p className="text-xs text-tg-hint">
                    {activeCount > 0 ? `${activeCount} ${t(lang, "activeLabel")}` : ""}
                  </p>
                  <button
                    type="button"
                    onClick={() => void refreshOrders()}
                    className="rounded-lg bg-tg-secondary px-3 py-1.5 text-xs font-semibold text-tg-text"
                  >
                    {t(lang, "refresh")}
                  </button>
                </div>
                {orders.map((order) => (
                  <OrderCard
                    key={order.id}
                    order={order}
                    countries={catalog.countries}
                    services={catalog.services}
                    now={order.status === "active" ? now : 0}
                    busy={busyOrderId === order.id}
                    lang={lang}
                    currency={currency}
                    onCopy={handleCopy}
                    onCancel={handleCancel}
                    onResend={handleResend}
                  />
                ))}
              </>
            )}
          </div>
        )}

        {tab === "profile" && (
          <ProfileScreen
            user={user}
            profile={profile}
            lang={lang}
            onLangChange={setLang}
            currency={currency}
            onCurrencyChange={setCurrency}
            totalOrders={orders.length}
            activeOrders={activeCount}
            onTopUp={() => setTopUpOpen(true)}
            onAdRequest={() => {
              hapticImpact(webAppRef.current, "light");
              setAdOpen(true);
            }}
          />
        )}
      </main>

      <BottomNav value={tab} onChange={switchTab} activeCount={activeCount} lang={lang} />
      {/* Move both controls together, even while the purchase panel is animating. */}
      <div
        className={`pointer-events-none fixed inset-x-0 bottom-[88px] z-30 transition-transform duration-300 ease-out motion-reduce:transition-none ${
          buyBarVisible ? "translate-y-0" : "translate-y-full"
        }`}
      >
        <TelegramFloatButton raised={buyBarVisible} />
        <BuyBar
          visible={buyBarVisible}
          label={`${selectedService?.name ?? ""} · ${countryName}`}
          buyLabel={`${t(lang, "buyFor")} ${formatPrice(selectedService?.price ?? 0, currency)}`}
          lang={lang}
          busy={busy}
          onBuy={handleBuy}
          onReset={handleResetSelection}
        />
      </div>
      <TopUpModal
        open={topUpOpen}
        onClose={() => setTopUpOpen(false)}
        lang={lang}
        userId={user.id}
        username={user.username}
        onPaid={() => {
          void refreshProfile();
        }}
      />
      <AdRequestModal
        open={adOpen}
        lang={lang}
        initialContact={user.username ? `@${user.username}` : `ID ${user.id}`}
        busy={adBusy}
        onClose={() => setAdOpen(false)}
        onSubmit={handleAdRequest}
      />
      <Toast message={toast.message} error={toast.error} />
    </div>
  );
}
