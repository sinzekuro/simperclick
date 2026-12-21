import type { TelegramUser } from "./types";

export type ImpactType = "light" | "medium" | "heavy" | "rigid" | "soft";
export type NotificationType = "error" | "success" | "warning";

export interface WebAppBackButton {
  show(): void;
  hide(): void;
  onClick(callback: () => void): void;
  offClick(callback: () => void): void;
}

export interface TelegramWebApp {
  ready(): void;
  expand(): void;
  close(): void;
  MainButton?: { hide(): void };
  BackButton: WebAppBackButton;
  HapticFeedback: {
    impactOccurred(type: ImpactType): void;
    notificationOccurred(type: NotificationType): void;
    selectionChanged(): void;
  };
  showAlert(message: string, callback?: () => void): void;
  showToast?(message: string): void;
  openLink?(url: string): void;
  openTelegramLink?(url: string): void;
  initDataUnsafe?: {
    user?: {
      id: number;
      first_name?: string;
      username?: string;
    };
  };
}

declare global {
  interface Window {
    Telegram?: { WebApp?: TelegramWebApp };
  }
}

export const DEV_USER: TelegramUser = {
  id: 999999,
  first_name: "DevUser",
  username: "devuser",
};

export function getWebApp(): TelegramWebApp | null {
  // The native MainButton is never used by this UI - keep it hidden at all times.
  try {
    window.Telegram?.WebApp?.MainButton?.hide();
  } catch {
    // ignore SDK errors
  }
  const webApp = window.Telegram?.WebApp ?? null;
  if (webApp) {
    webApp.ready();
    webApp.expand();
  }
  return webApp;
}

export function inTelegram(): boolean {
  return Boolean(window.Telegram?.WebApp?.initDataUnsafe?.user?.id);
}

export function getTelegramUser(): TelegramUser {
  const raw = window.Telegram?.WebApp?.initDataUnsafe?.user;
  if (raw?.id) {
    return {
      id: raw.id,
      first_name: raw.first_name || "User",
      username: raw.username || null,
    };
  }
  return { ...DEV_USER };
}

export function hapticImpact(webApp: TelegramWebApp | null, type: ImpactType = "light"): void {
  try {
    webApp?.HapticFeedback?.impactOccurred?.(type);
  } catch {
    return;
  }
}

export function hapticNotification(
  webApp: TelegramWebApp | null,
  type: NotificationType
): void {
  try {
    webApp?.HapticFeedback?.notificationOccurred?.(type);
  } catch {
    return;
  }
}

export function showToast(webApp: TelegramWebApp | null, message: string): void {
  try {
    webApp?.showToast?.(message);
  } catch {
    return;
  }
}

export function showAlert(webApp: TelegramWebApp | null, message: string): void {
  try {
    if (webApp?.showAlert) {
      webApp.showAlert(message);
    } else {
      window.alert(message);
    }
  } catch {
    window.alert(message);
  }
}

export function openLink(webApp: TelegramWebApp | null, url: string): void {
  try {
    if (webApp?.openLink) {
      webApp.openLink(url);
      return;
    }
  } catch {
    return;
  }
  window.open(url, "_blank", "noopener,noreferrer");
}

export function applyBrowserTheme(dark: boolean): void {
  document.documentElement.dataset.theme = dark ? "dark" : "light";
  document
    .querySelector('meta[name="theme-color"]')
    ?.setAttribute("content", dark ? "#17212b" : "#ffffff");
}

export function initBrowserTheme(): boolean {
  const saved = localStorage.getItem("sms-app-theme");
  const dark = saved
    ? saved === "dark"
    : Boolean(window.matchMedia?.("(prefers-color-scheme: dark)").matches);
  applyBrowserTheme(dark);
  return dark;
}

export function toggleBrowserTheme(current: boolean): boolean {
  const next = !current;
  localStorage.setItem("sms-app-theme", next ? "dark" : "light");
  applyBrowserTheme(next);
  return next;
}
