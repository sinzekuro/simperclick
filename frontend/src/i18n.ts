export type Lang = "RU" | "EN";
export type Currency = "RUB" | "USD";

export const RUB_RATE = 83.46;

const ru = {
  appName: "SPC | SimPerClick",
  searchService: "Найти сервис",
  popular: "Популярное",
  country: "Страна",
  numberTab: "Номер",
  mailTab: "Почта",
  from: "от",
  buyFor: "Купить за",
  homeTab: "Главная",
  ordersTab: "Заказы",
  profileTab: "Профиль",
  noOrders: "Пока нет заказов",
  chooseNumber: "Выбрать номер",
  activeLabel: "Активных",
  totalOrders: "Заказов",
  settings: "Настройки",
  currency: "Валюта",
  currencyHint: "1 USD = 83,46 ₽ · списание в USD",
  language: "Язык",
  topUp: "+ Пополнить",
  topUpTitle: "Пополнить баланс",
  testTopUp: "Тестовое пополнение +$10",
  close: "Закрыть",
  waitingSms: "Ожидаем SMS от сервиса...",
  codeReceived: "Код получен",
  phoneCopy: "Номер телефона · нажмите, чтобы скопировать",
  codeCopy: "Код подтверждения · нажмите, чтобы скопировать",
  resend: "Запросить еще код",
  cancel: "Отменить (возврат)",
  subscriptionTitle: "Подпишитесь на канал",
  subscriptionText:
    "Доступ к аренде виртуальных номеров открыт после подписки на официальный канал @simperclick.",
  subscribeButton: "Подписаться на канал",
  checkSubscription: "Я подписался — проверить",
  checking: "Проверяем...",
  mailSoon: "Раздел «Почта» скоро появится",
  promo1: "Прием SMS на временные номера",
  promo2: "Быстрый возврат средств",
  balance: "Баланс",
  refund: "Возврат {amount} на баланс выполнен",
  orderClosed: "Активация закрыта, код не поступил.",
  completed: "Завершён",
  expired: "Истёк",
  cancelled: "Отменён",
  loading: "Загрузка цен...",
  serviceNotFound: "Сервис не найден",
  countryNotFound: "Страна не найдена",
  refresh: "Обновить",
  available: "номеров доступно",
  perActivation: "за активацию",
  countriesCount: "стран",
  purchaseHint: "Средства списываются сразу. При отмене до получения кода деньги возвращаются.",
  bought: "Номер куплен. Ожидайте SMS",
  codeArrived: "Код получен: {code}",
  copied: "{label} скопирован",
  support: "Поддержка",
  privacy: "Политика конфиденциальности",
  terms: "Пользовательское соглашение",
  welcome:
    "Добро пожаловать в SPC | SimPerClick — виртуальные номера для получения SMS.",
  openCabinet: "Открыть кабинет",
  channelRequired: "Для использования бота подпишитесь на канал @simperclick",
  adButton: "Реклама в SPC | SimPerClick",
  adHint: "Разместите баннер — обсудим цену в личке",
  adTitle: "Заявка на рекламу",
  adContact: "Контакт в Telegram",
  adContactPlaceholder: "@username",
  adMessage: "Что хотите рекламировать?",
  adMessagePlaceholder: "Опишите проект, формат баннера и сроки",
  adSend: "Отправить заявку",
  adSending: "Отправляем...",
  adSuccess: "Заявка отправлена. Мы свяжемся с вами",
  adError: "Не удалось отправить заявку",
} as const;

const en: Record<keyof typeof ru, string> = {
  appName: "SPC | SimPerClick",
  searchService: "Search service",
  popular: "Popular",
  country: "Country",
  numberTab: "Number",
  mailTab: "Mail",
  from: "from",
  buyFor: "Buy for",
  homeTab: "Home",
  ordersTab: "Orders",
  profileTab: "Profile",
  noOrders: "No orders yet",
  chooseNumber: "Choose a number",
  activeLabel: "Active",
  totalOrders: "Orders",
  settings: "Settings",
  currency: "Currency",
  currencyHint: "1 USD = 83.46 RUB · charged in USD",
  language: "Language",
  topUp: "+ Top up",
  topUpTitle: "Top up balance",
  testTopUp: "Test top up +$10",
  close: "Close",
  waitingSms: "Waiting for SMS...",
  codeReceived: "Code received",
  phoneCopy: "Phone number · tap to copy",
  codeCopy: "Verification code · tap to copy",
  resend: "Resend code",
  cancel: "Cancel (refund)",
  subscriptionTitle: "Subscribe to the channel",
  subscriptionText:
    "Virtual number rental becomes available after subscribing to the official @simperclick channel.",
  subscribeButton: "Subscribe to channel",
  checkSubscription: "I subscribed — check",
  checking: "Checking...",
  mailSoon: "Mail section is coming soon",
  promo1: "Receive SMS on temporary numbers",
  promo2: "Fast refunds",
  balance: "Balance",
  refund: "Refund of {amount} added to balance",
  orderClosed: "Activation closed, no code received.",
  completed: "Completed",
  expired: "Expired",
  cancelled: "Cancelled",
  loading: "Loading prices...",
  serviceNotFound: "Service not found",
  countryNotFound: "Country not found",
  refresh: "Refresh",
  available: "numbers available",
  perActivation: "per activation",
  countriesCount: "countries",
  purchaseHint: "Funds are charged immediately. Cancel before receiving the code for a refund.",
  bought: "Number purchased. Waiting for SMS",
  codeArrived: "Code received: {code}",
  copied: "{label} copied",
  support: "Support",
  privacy: "Privacy policy",
  terms: "Terms of use",
  welcome: "Welcome to SPC | SimPerClick — virtual numbers for receiving SMS.",
  openCabinet: "Open cabinet",
  channelRequired: "Subscribe to @simperclick to use this bot",
  adButton: "Advertise on SPC | SimPerClick",
  adHint: "Place a banner — we will discuss the price in chat",
  adTitle: "Advertising request",
  adContact: "Telegram contact",
  adContactPlaceholder: "@username",
  adMessage: "What do you want to advertise?",
  adMessagePlaceholder: "Describe your project, banner format and timeline",
  adSend: "Send request",
  adSending: "Sending...",
  adSuccess: "Request sent. We will contact you",
  adError: "Failed to send request",
};

export type StringKey = keyof typeof ru;

export function t(lang: Lang, key: StringKey): string {
  return lang === "RU" ? ru[key] : en[key];
}

export function formatPrice(usd: number, currency: Currency): string {
  const value = Number(usd || 0);
  // Retail prices are rounded to 4 decimals by the backend (e.g. $0.0392 after
  // the 300% markup), so keep up to 4 digits instead of silently showing $0.04
  // while charging $0.0392. RUB conversion uses the same exact USD amount.
  if (currency === "USD") {
    return `$${value.toLocaleString("en-US", {
      minimumFractionDigits: 2,
      maximumFractionDigits: 4,
    })}`;
  }
  return `${(value * RUB_RATE).toLocaleString("ru-RU", {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  })} ₽`;
}

export function interpolate(template: string, values: Record<string, string>): string {
  return template.replace(/\{(\w+)\}/g, (_, key: string) => values[key] ?? "");
}
