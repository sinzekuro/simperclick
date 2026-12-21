import type {
  AdRequestResponse,
  Catalog,
  OkResponse,
  Order,
  SubscriptionStatus,
  TelegramUser,
  User,
} from "./types";

const API_URL = (import.meta.env.VITE_API_URL || "/api").replace(/\/$/, "");

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const { headers, ...rest } = options;
  const response = await fetch(`${API_URL}${path}`, {
    ...rest,
    headers: {
      "Content-Type": "application/json",
      ...headers,
    },
  });

  let data: { detail?: string } | null = null;
  try {
    data = (await response.json()) as { detail?: string };
  } catch {
    data = null;
  }

  if (!response.ok) {
    throw new Error(data?.detail || `Ошибка сервера (${response.status})`);
  }
  return data as T;
}

export const api = {
  auth: (user: TelegramUser): Promise<User> =>
    request<User>("/auth", {
      method: "POST",
      body: JSON.stringify({
        telegram_id: user.id,
        first_name: user.first_name,
        username: user.username,
      }),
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

  topup: (telegramId: number, amount: number): Promise<User> =>
    request<User>("/topup", {
      method: "POST",
      body: JSON.stringify({ telegram_id: telegramId, amount }),
    }),
};
