export type Tab = "home" | "orders" | "profile";

export interface TelegramUser {
  id: number;
  first_name: string;
  username: string | null;
}

export interface User {
  telegram_id: number;
  first_name: string;
  username: string | null;
  balance: number;
  created_at: string;
}

export interface Country {
  code: string;
  name: string;
  flag: string;
  prefix: string;
}

export interface Service {
  code: string;
  name: string;
  icon: string;
  price: number;
  available: number;
}

export interface Catalog {
  countries: Country[];
  services: Service[];
  markup: number;
}

export interface Order {
  id: number;
  telegram_id: number;
  country_code: string;
  service_code: string;
  phone: string;
  price: number;
  status: string;
  created_at: string;
  expires_at: string;
  sms_code: string | null;
  sms_received_at: string | null;
  time_left: number;
  sms_status: string;
  refunded: number;
}

export interface SubscriptionStatus {
  subscribed: boolean;
  channel_url: string;
}

export interface AdRequestResponse {
  id: number;
  telegram_id: number;
  contact: string;
  message: string;
  created_at: string;
  notified: boolean;
}

export interface OkResponse {
  ok: boolean;
  message: string;
}

export interface TopupCreateResponse {
  ok: boolean;
  order_id: string;
  invoice_id: string | null;
  payment_url: string;
  amount_rub: number;
  amount_usd: number;
}

export interface TopupStatusResponse {
  ok: boolean;
  order_id: string;
  invoice_id: string | null;
  /** Local state: pending | paid | failed */
  status: string;
  amount_rub: number;
  credited_usd: number;
  payment_url: string;
  /** Status reported by Coinso GET /payment/status (if reachable). */
  remote_status: string | null;
}
