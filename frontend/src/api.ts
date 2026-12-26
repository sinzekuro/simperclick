import { getInitData } from "./telegram";
import type {
  AdRequestResponse,
  Catalog,
  OkResponse,
  Order,
  SubscriptionStatus,
  TelegramUser,
  TopupCreateResponse,
  TopupStatusResponse,
  User,
} from "./types";

const API_URL = (import.meta.env.VITE_API_URL || "/api").replace(/\/$/, "");

/**
 * Thrown when the server rejects the request with 401 Unauthorized
 * (missing / invalid / expired Telegram WebApp initData signature).
 */
export class AuthError extends Error {
  readonly status: number;
  constructor(message: string) {
    super(message);
    this.name = "AuthError";
    this.status = 401;
  }
}

interface ApiErrorPayload {
  detail?: string | { msg?: string }[];
  configured?: boolean;
  support_url?: string;
  support_username?: string;
}

export class ApiError extends Error {
  readonly status: number;
  readonly configured: boolean | undefined;
  readonly supportUrl: string | undefined;
  readonly supportUsername: string | undefined;
  constructor(status: number, message: string, payload?: ApiErrorPayload) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.configured = payload?.configured;
    this.supportUrl = payload?.support_url;
    this.supportUsername = payload?.support_username;
  }
}

function detailToText(detail: ApiErrorPayload["detail"]): string | null {
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) {
    const first = detail[0]?.msg;
    return typeof first === "string" ? first : null;
  }
  return null;
}

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const { headers, ...rest } = options;
  const initData = getInitData();
  const controller = new AbortController();
  const timeout = window.setTimeout(() => controller.abort(), 45_000);
  let response: Response;
  let data: ApiErrorPayload | null = null;
  try {
    response = await fetch(`${API_URL}${path}`, {
      ...rest,
      signal: controller.signal,
      headers: {
        "Content-Type": "application/json",
        ...(initData ? { "X-Telegram-Init-Data": initData } : {}),
        ...headers,
      },
    });
    try {
      data = (await response.json()) as ApiErrorPayload;
    } catch (error) {
      if (controller.signal.aborted) throw error;
      // An HTML response from a proxy can still carry a useful HTTP status.
    }
  } catch {
    if (controller.signal.aborted) {
      throw new ApiError(0, "Сервер не ответил вовремя. Проверьте состояние операции.");
    }
    throw new ApiError(0, "Нет связи с сервером. Проверьте интернет и попробуйте снова.");
  } finally {
    window.clearTimeout(timeout);
  }

  if (response.status === 401) {
    throw new AuthError(detailToText(data?.detail) || "Требуется авторизация Telegram");
  }
  if (!response.ok) {
    throw new ApiError(
      response.status,
      detailToText(data?.detail) || `Ошибка сервера (${response.status})`,
      data ?? undefined
    );
  }
  if (!data || typeof data !== "object") {
    throw new ApiError(response.status, "Сервер вернул некорректный ответ.");
  }
  return data as T;
}

export const api = {
  /**
   * Identity comes exclusively from the verified X-Telegram-Init-Data header;
   * the body is only a convenience mirror and is ignored by the backend.
   */
  auth: (user?: TelegramUser): Promise<User> =>
    request<User>("/auth", {
      method: "POST",
      body: JSON.stringify(
        user
          ? { telegram_id: user.id, first_name: user.first_name, username: user.username }
          : {}
      ),
    }),

  subscription: (telegramId: number): Promise<SubscriptionStatus> =>
    request<SubscriptionStatus>(`/subscription/${telegramId}`),

  getServices: (country: string): Promise<Catalog> =>
    request<Catalog>(`/services?country=${encodeURIComponent(country)}`),

  buy: (telegramId: number, countryCode: string, serviceCode: string): Promise<Order> =>
    request<Order>("/buy", {
      method: "POST",
      body: JSON.stringify({
        telegram_id: telegramId,
        country_code: countryCode,
        service_code: serviceCode,
      }),
    }),

  getOrders: (telegramId: number): Promise<Order[]> =>
    request<Order[]>(`/orders/${telegramId}`),

  checkSms: (orderId: number): Promise<Order> =>
    request<Order>(`/check-sms/${orderId}`),

  cancel: (orderId: number): Promise<Order> =>
    request<Order>(`/cancel/${orderId}`, { method: "POST" }),

  resend: (orderId: number): Promise<OkResponse> =>
    request<OkResponse>(`/resend/${orderId}`, { method: "POST" }),

  sendAdRequest: (
    telegramId: number,
    contact: string,
    message: string
  ): Promise<AdRequestResponse> =>
    request<AdRequestResponse>("/ad-request", {
      method: "POST",
      body: JSON.stringify({
        telegram_id: telegramId,
        contact,
        message,
      }),
    }),

  /** Creates a real Coinso invoice (POST https://coinso.io/api/payment/create server-side). */
  createTopup: (amountRub: number, username?: string | null): Promise<TopupCreateResponse> =>
    request<TopupCreateResponse>("/payment/coinso/create", {
      method: "POST",
      body: JSON.stringify({
        amount_rub: amountRub,
        ...(username ? { username } : {}),
      }),
    }),

  /** Asks Coinso GET /payment/status for the invoice and credits once if paid. */
  getTopupStatus: (orderId: string): Promise<TopupStatusResponse> =>
    request<TopupStatusResponse>(
      `/payment/coinso/status?order_id=${encodeURIComponent(orderId)}`
    ),
};
