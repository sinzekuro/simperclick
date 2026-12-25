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

export default function App() {
  const user = useMemo<TelegramUser | null>(() => getTelegramUser(), []);
  const webAppRef = useRef<TelegramWebApp | null>(null);
  const pendingRef = useRef<Set<number>>(new Set());
  const knownCodesRef = useRef<Set<number>>(new Set());
  const toastTimerRef = useRef<number | null>(null);

  const [lang, setLang] = useState<Lang>(() =>
    localStorage.getItem("sms-app-lang") === "EN" ? "EN" : "RU"
  );
  const [currency, setCurrency] = useState<Currency>(() =>
    localStorage.getItem("sms-app-currency") === "USD" ? "USD" : "RUB"
  );
  const [subscription, setSubscription] = useState<SubscriptionStatus | null>(null);
  const [checkingSub, setCheckingSub] = useState(false);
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

  const selectedService = catalog.services.find((item) => item.code === service) ?? null;
  const activeCount = orders.filter((order) => order.status === "active").length;
  const gateActive = subscription?.subscribed === false;
  const buyBarVisible =
    !gateActive &&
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

  const checkSubscription = useCallback(async () => {
    if (!user) return;
    setCheckingSub(true);
    try {
      setSubscription(await api.subscription(user.id));
    } catch (error) {
      if (handleAuthFailure(error)) return;
      notify(error instanceof Error ? error.message : "Ошибка проверки подписки", true);
      setSubscription({
        subscribed: false,
        channel_url: CHANNEL_URL,
      });
    } finally {
      setCheckingSub(false);
    }
  }, [user, notify, handleAuthFailure]);

  useEffect(() => {
    if (user) void checkSubscription();
  }, [checkSubscription, user]);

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
    webAppRef.current = getWebApp();
    let cancelled = false;

    async function bootstrap() {
      if (!user) return;
      try {
        const [profileData, ordersData] = await Promise.all([
          api.auth(user),
          api.getOrders(user.id),
        ]);
        if (cancelled) return;
        setAuthError("");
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
        notify(message, true);
      }
    }

    void bootstrap();
    return () => {
      cancelled = true;
      if (toastTimerRef.current !== null) clearTimeout(toastTimerRef.current);
    };
  }, [user, notify, bootTick, handleAuthFailure]);

  useEffect(() => {
    if (!user) return;
    let cancelled = false;
    setLoadingCatalog(true);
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
        notify(error instanceof Error ? error.message : "Ошибка каталога", true);
      });
    return () => {
      cancelled = true;
    };
  }, [country, notify, user, handleAuthFailure]);

  useEffect(() => {
    const timer = window.setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(timer);
  }, []);

  const activeKey = orders
    .filter((order) => order.status === "active")
    .map((order) => order.id)
    .join(",");

  useEffect(() => {
    if (!activeKey || !user) return;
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
            showToast(webAppRef.current, interpolate(t(lang, "codeArrived"), { code: updated.sms_code as string }));
            notify(interpolate(t(lang, "codeArrived"), { code: updated.sms_code as string }));
          }
          setOrders((previous) =>
            previous.map((order) => (order.id === id ? updated : order))
          );
        } catch (error) {
          if (handleAuthFailure(error)) return;
          setNow(Date.now());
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
  }, [activeKey, lang, notify, user, handleAuthFailure]);

  const handleBuy = useCallback(async () => {
    if (!user) return;
    if (isExcludedCountry(country)) return;
    if (!profile) return;
    setBusy(true);
    hapticImpact(webAppRef.current, "medium");
    try {
      const order = await api.buy(user.id, country, service);
      setOrders((previous) => [order, ...previous]);
      setProfile(await api.auth(user));
      setTab("orders");
      setService("");
      hapticNotification(webAppRef.current, "success");
      notify(t(lang, "bought"));
    } catch (error) {
      if (handleAuthFailure(error)) return;
      hapticNotification(webAppRef.current, "error");
      const message = error instanceof Error ? error.message : "Ошибка покупки";
      notify(message, true);
      if (message.includes("баланс")) setTopUpOpen(true);
    } finally {
      setBusy(false);
    }
  }, [profile, user, country, service, lang, notify, handleAuthFailure]);

  const handleSelectService = useCallback((code: string) => {
    hapticImpact(webAppRef.current, "light");
    setService((current) => (current === code ? "" : code));
  }, []);

  const handleBuyClick = useCallback(() => {
    hapticImpact(webAppRef.current, "light");
    void handleBuy();
  }, [handleBuy]);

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
      else if (service) setService("");
      else if (tab !== "home") setTab("home");
    };

    if (!gateActive && (adOpen || topUpOpen || service || tab !== "home")) button.show();
    else button.hide();
    button.onClick(handler);
    return () => button.offClick(handler);
  }, [tab, topUpOpen, adOpen, gateActive, service]);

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
        document.body.appendChild(textarea);
        textarea.select();
        document.execCommand("copy");
        textarea.remove();
      }
      const message = interpolate(t(lang, "copied"), { label });
      showToast(webAppRef.current, message);
      notify(message);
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
        setProfile(await api.auth(user));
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
    [user, lang, currency, notify, handleAuthFailure]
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

  const handleLangChange = (next: Lang) => {
    localStorage.setItem("sms-app-lang", next);
    setLang(next);
  };

  const handleCurrencyChange = (next: Currency) => {
    localStorage.setItem("sms-app-currency", next);
    setCurrency(next);
  };

  if (!user) {
    return <AuthErrorScreen lang={lang} detail="Telegram WebApp initData не найден" />;
  }

  if (authError) {
    return (
      <AuthErrorScreen
        lang={lang}
        detail={authError}
        onRetry={() => {
          setAuthError("");
          setBootTick((tick) => tick + 1);
        }}
      />
    );
  }

  if (subscription === null) {
    return <div className="min-h-screen bg-tg-bg" />;
  }

  if (gateActive) {
    return (
      <SubscriptionGate
        channelUrl={subscription.channel_url}
        lang={lang}
        busy={checkingSub}
        onOpen={() => openLink(webAppRef.current, subscription.channel_url)}
        onCheck={() => void checkSubscription()}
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
          <div className="mb-4 rounded-xl border border-tg-danger px-4 py-3 text-sm text-tg-danger">
            {bootError}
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
                onChange={setCountry}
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
                    now={now}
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
            onLangChange={handleLangChange}
            currency={currency}
            onCurrencyChange={handleCurrencyChange}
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
      <TelegramFloatButton raised={buyBarVisible} />
      <BuyBar
        visible={buyBarVisible}
        label={`${selectedService?.name ?? ""} · ${countryName}`}
        buyLabel={`${t(lang, "buyFor")} ${formatPrice(selectedService?.price ?? 0, currency)}`}
        lang={lang}
        busy={busy}
        onBuy={handleBuyClick}
        onReset={handleResetSelection}
      />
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
