import json
import random
import time
import uuid
from dataclasses import dataclass

import httpx

from ..config import settings


class ProviderError(Exception):
    pass


def retail_price(base_price: float) -> float:
    """Convert any wholesale provider price into the retail price shown to users.

    markup = 1 + PRICE_MARKUP_PERCENT / 100 (4.0 at the default 300%).
    """
    return round(float(base_price) * settings.price_markup_multiplier, 4)


@dataclass
class ProviderNumber:
    provider_order_id: str
    phone: str


@dataclass
class ProviderSms:
    status: str
    code: str | None = None


class SmsProviderService:
    def __init__(self) -> None:
        self.api_key = settings.sms_api_key.strip()
        self.base_url = settings.sms_provider_base_url.rstrip("/")
        self.mock_mode = settings.sms_mock_mode
        self.mock_delay = settings.sms_mock_delay
        self._mock_orders: dict[str, dict] = {}

    @property
    def endpoint(self) -> str:
        return self.base_url if self.base_url.endswith(".php") else f"{self.base_url}/handler_api.php"

    async def _request(self, params: dict) -> str:
        async with httpx.AsyncClient(timeout=15.0) as client:
            response = await client.get(self.endpoint, params=params)
        response.raise_for_status()
        return response.text.strip()

    def _mock_phone(self, country: str) -> str:
        prefixes = {
            "us": "+1",
            "nl": "+31",
            "de": "+49",
            "gb": "+44",
            "id": "+62",
        }
        prefix = prefixes.get(country.lower(), "+1")
        first = random.choice("23456789")
        return prefix + first + "".join(random.choice("0123456789") for _ in range(9))

    async def get_prices(
        self, country: str | None = None, service: str | None = None
    ) -> dict[str, dict[str, float]]:
        """Fetch real wholesale prices (`getPrices`) and return RETAIL prices.

        HeroSMS / SMS-Activate answer with
        {"<country>": {"<service>": {"price": <wholesale>, "count": <n>}, ...}, ...}.
        Every wholesale price is converted with retail_price(), i.e. multiplied by
        1 + PRICE_MARKUP_PERCENT / 100, so the result can be displayed and charged
        as-is. Mock mode has no real prices and returns an empty mapping.
        """
        if self.mock_mode:
            return {}

        params: dict = {"api_key": self.api_key, "action": "getPrices"}
        if country:
            params["country"] = country.upper()
        if service:
            params["service"] = service.lower()

        try:
            response = await self._request(params)
        except httpx.HTTPError as exc:
            raise ProviderError(f"сетевая ошибка: {exc}") from exc

        try:
            raw = json.loads(response)
        except ValueError as exc:
            raise ProviderError(response or "пустой ответ провайдера") from exc
        if not isinstance(raw, dict):
            raise ProviderError("неожиданный формат ответа getPrices")

        result: dict[str, dict[str, float]] = {}
        for country_code, services in raw.items():
            if not isinstance(services, dict):
                continue
            prices: dict[str, float] = {}
            for service_code, info in services.items():
                base = info.get("price") if isinstance(info, dict) else info
                try:
                    wholesale = float(base)
                except (TypeError, ValueError):
                    continue
                prices[str(service_code).lower()] = retail_price(wholesale)
            if prices:
                result[str(country_code).lower()] = prices
        return result

    async def get_number(self, country: str, service: str) -> ProviderNumber:
        if self.mock_mode:
            provider_order_id = f"mock-{uuid.uuid4().hex[:12]}"
            now = time.time()
            self._mock_orders[provider_order_id] = {
                "phone": self._mock_phone(country),
                "created_at": now,
                "sms_at": now + self.mock_delay,
                "code": f"{random.randint(100000, 999999)}",
                "status": "active",
                "country": country,
                "service": service,
            }
            return ProviderNumber(provider_order_id, self._mock_orders[provider_order_id]["phone"])

        params = {
            "api_key": self.api_key,
            "action": "getNumber",
            "country": country.upper(),
            "service": service.lower(),
        }
        try:
            response = await self._request(params)
        except httpx.HTTPError as exc:
            raise ProviderError(f"сетевая ошибка: {exc}") from exc

        parts = response.split(":")
        if len(parts) == 3 and parts[0] == "ACCESS_NUMBER":
            return ProviderNumber(provider_order_id=parts[1], phone=parts[2])
        raise ProviderError(response or "пустой ответ провайдера")

    async def check_sms(self, provider_order_id: str) -> ProviderSms:
        if self.mock_mode:
            order = self._mock_orders.get(provider_order_id)
            if order is None or order["status"] != "active":
                return ProviderSms("expired")
            now = time.time()
            if now >= order["sms_at"]:
                return ProviderSms("received", order["code"])
            if now - order["created_at"] >= settings.activation_ttl_seconds:
                order["status"] = "expired"
                return ProviderSms("expired")
            return ProviderSms("waiting")

        params = {
            "api_key": self.api_key,
            "action": "getStatus",
            "id": provider_order_id,
        }
        try:
            response = await self._request(params)
        except httpx.HTTPError as exc:
            raise ProviderError(f"сетевая ошибка: {exc}") from exc

        parts = response.split(":")
        if len(parts) >= 2 and parts[0] == "STATUS":
            if parts[1] == "1":
                return ProviderSms("received", parts[2] if len(parts) > 2 else None)
            if parts[1] == "0":
                return ProviderSms("waiting")
            return ProviderSms("expired")
        raise ProviderError(response or "пустой ответ провайдера")

    async def cancel(self, provider_order_id: str) -> None:
        if self.mock_mode:
            order = self._mock_orders.get(provider_order_id)
            if order is not None:
                order["status"] = "cancelled"
            return

        params = {
            "api_key": self.api_key,
            "action": "setStatus",
            "id": provider_order_id,
            "status": 8,
        }
        try:
            response = await self._request(params)
        except httpx.HTTPError as exc:
            raise ProviderError(f"сетевая ошибка: {exc}") from exc
        if response.upper() not in {"SUCCESS", "OK", "ACCESS_CANCEL"}:
            raise ProviderError(response or "пустой ответ провайдера")

    async def resend_sms(self, provider_order_id: str) -> None:
        if self.mock_mode:
            order = self._mock_orders.get(provider_order_id)
            if order is None or order["status"] != "active":
                return
            order["sms_at"] = time.time() + 5
            return

        params = {
            "api_key": self.api_key,
            "action": "setStatus",
            "id": provider_order_id,
            "status": 3,
        }
        try:
            response = await self._request(params)
        except httpx.HTTPError as exc:
            raise ProviderError(f"сетевая ошибка: {exc}") from exc
        if response.upper() not in {"SUCCESS", "OK"}:
            raise ProviderError(response or "пустой ответ провайдера")


sms_provider = SmsProviderService()
