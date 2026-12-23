"""Production HeroSMS client (handler_api.php).

No mock/stub simulation: every request goes to the real provider endpoint.
"""

import json
import logging
import re
from dataclasses import dataclass

import httpx

from ..config import settings

logger = logging.getLogger(__name__)

# Hard blacklist of countries unavailable in this service.
# HeroSMS country IDs: "0" = Russia, "1" = Ukraine. Also block any code or
# name variants (case-insensitive) coming from getCountries / getPrices / buy.
EXCLUDED_COUNTRY_IDS = frozenset({"0", "1"})
EXCLUDED_COUNTRY_CODES = frozenset({
    "ru", "rus", "rf", "russia", "russian", "россия", "российская", "российская федерация",
    "ua", "ukr", "ukraine", "украина",
})
EXCLUDED_COUNTRY_FRAGMENTS = ("russia", "ukraine", "росси", "украин")
EXCLUDED_COUNTRY_MESSAGE = "Номера этой страны недоступны в сервисе"


def is_excluded_country(value: object) -> bool:
    """True for Russian/Ukrainian IDs, codes, or names in any register."""
    if value is None:
        return False
    text = str(value).strip().casefold()
    if not text:
        return False
    if text in EXCLUDED_COUNTRY_IDS or text in EXCLUDED_COUNTRY_CODES:
        return True
    if any(fragment in text for fragment in EXCLUDED_COUNTRY_FRAGMENTS):
        return True
    tokens = re.split(r"[^0-9a-zа-яё]+", text)
    return any(
        token in EXCLUDED_COUNTRY_IDS or token in EXCLUDED_COUNTRY_CODES
        for token in tokens
        if token
    )

# handler_api.php status codes -> clear Russian messages for the frontend.
PROVIDER_ERROR_MESSAGES: dict[str, str] = {
    "NO_NUMBERS": "Нет свободных номеров для этой страны, выберите другую",
    "NO_BALANCE": "Временно недоступно",
    "BAD_KEY": "Временно недоступно",
    "BAD_ACTION": "Временно недоступно",
    "BAD_SERVICE": "Сервис временно недоступен, выберите другой",
    "BAD_STATUS": "Временно недоступно",
    "BANNED": "Временно недоступно",
    "ERROR_SQL": "Временно недоступно",
    "NO_ACTIVATION": "Активация не найдена",
    "WRONG_ACTIVATION_ID": "Активация не найдена",
    "WRONG_EXCEPTION_PHONE": "Временно недоступно",
}


class ProviderError(Exception):
    """Provider failure with a message that is safe to show to the user."""


def retail_price(base_price: float) -> float:
    """Convert any wholesale provider price into the retail price shown to users.

    markup = 1 + PRICE_MARKUP_PERCENT / 100 (4.0 at the default 300%).
    """
    return round(float(base_price) * settings.price_markup_multiplier, 4)


def provider_error(response: str, fallback: str = "Временно недоступно") -> ProviderError:
    code = (response or "").strip().upper()
    return ProviderError(PROVIDER_ERROR_MESSAGES.get(code, fallback))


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
        if not self.api_key:
            logger.warning("SMS_API_KEY is empty - HeroSMS requests will be rejected")

    @property
    def endpoint(self) -> str:
        return self.base_url if self.base_url.endswith(".php") else f"{self.base_url}/handler_api.php"

    async def _request(self, params: dict) -> str:
        async with httpx.AsyncClient(timeout=15.0) as client:
            response = await client.get(self.endpoint, params=params)
        response.raise_for_status()
        return response.text.strip()

    async def get_countries(self) -> dict[str, str]:
        """Fetch countries (`getCountries`) with Russia/Ukraine blacklisted."""
        params = {"api_key": self.api_key, "action": "getCountries"}
        try:
            response = await self._request(params)
        except httpx.HTTPError as exc:
            logger.warning("HeroSMS getCountries failed: %s", exc)
            raise ProviderError("Список стран провайдера временно недоступен") from exc

        try:
            raw = json.loads(response)
        except ValueError as exc:
            raise provider_error(response, "Список стран провайдера временно недоступен") from exc
        if not isinstance(raw, dict):
            raise ProviderError("Список стран провайдера временно недоступен")

        return {
            str(country_id).lower(): str(name)
            for country_id, name in raw.items()
            if not is_excluded_country(country_id) and not is_excluded_country(name)
        }

    async def get_prices(
        self, country: str | None = None, service: str | None = None
    ) -> dict[str, dict[str, float]]:
        """Fetch real wholesale prices (`getPrices`) and return RETAIL prices.

        HeroSMS / SMS-Activate answer with
        {"<country>": {"<service>": {"price": <wholesale>, "count": <n>}, ...}, ...}.
        Every wholesale price is converted with retail_price(), i.e. multiplied by
        1 + PRICE_MARKUP_PERCENT / 100 (4.0 by default).
        Excluded Russian/Ukrainian country IDs and codes are never returned.
        """
        if country and is_excluded_country(country):
            return {}

        params: dict = {"api_key": self.api_key, "action": "getPrices"}
        if country:
            params["country"] = country.upper()
        if service:
            params["service"] = service.lower()

        try:
            response = await self._request(params)
        except httpx.HTTPError as exc:
            logger.warning("HeroSMS getPrices failed: %s", exc)
            raise ProviderError("Цены провайдера временно недоступны") from exc

        try:
            raw = json.loads(response)
        except ValueError as exc:
            raise provider_error(response, "Цены провайдера временно недоступны") from exc
        if not isinstance(raw, dict):
            raise ProviderError("Цены провайдера временно недоступны")

        result: dict[str, dict[str, float]] = {}
        for country_code, services in raw.items():
            if is_excluded_country(country_code):
                continue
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
        if is_excluded_country(country):
            raise ProviderError(EXCLUDED_COUNTRY_MESSAGE)
        params = {
            "api_key": self.api_key,
            "action": "getNumber",
            "country": country.upper(),
            "service": service.lower(),
        }
        try:
            response = await self._request(params)
        except httpx.HTTPError as exc:
            logger.warning("HeroSMS getNumber failed for %s/%s: %s", country, service, exc)
            raise ProviderError("Провайдер номеров временно недоступен, попробуйте позже") from exc

        parts = response.split(":")
        if len(parts) == 3 and parts[0] == "ACCESS_NUMBER":
            return ProviderNumber(provider_order_id=parts[1], phone=parts[2])

        logger.warning("HeroSMS getNumber for %s/%s: %s", country, service, response or "<empty>")
        raise provider_error(response)

    async def check_sms(self, provider_order_id: str) -> ProviderSms:
        params = {
            "api_key": self.api_key,
            "action": "getStatus",
            "id": provider_order_id,
        }
        try:
            response = await self._request(params)
        except httpx.HTTPError as exc:
            logger.warning("HeroSMS getStatus failed for %s: %s", provider_order_id, exc)
            raise ProviderError("Не удалось проверить статус активации") from exc

        # Modern handler_api.php answers.
        if response.startswith("STATUS_OK:"):
            return ProviderSms("received", response.split(":", 1)[1])
        if response in {"STATUS_WAIT_CODE", "STATUS_WAIT_RESEND"}:
            return ProviderSms("waiting")
        if response in {"STATUS_CANCEL", "STATUS_EXPIRED"}:
            return ProviderSms("expired")

        # Legacy STATUS:1:code / STATUS:0 answers.
        parts = response.split(":")
        if parts[0] == "STATUS":
            if parts[1] == "1":
                return ProviderSms("received", parts[2] if len(parts) > 2 else None)
            if parts[1] == "0":
                return ProviderSms("waiting")
            return ProviderSms("expired")

        raise provider_error(response, "Не удалось проверить статус активации")

    async def cancel(self, provider_order_id: str) -> None:
        params = {
            "api_key": self.api_key,
            "action": "setStatus",
            "id": provider_order_id,
            "status": 8,
        }
        try:
            response = await self._request(params)
        except httpx.HTTPError as exc:
            logger.warning("HeroSMS setStatus(8) failed for %s: %s", provider_order_id, exc)
            raise ProviderError("Не удалось отменить активацию, попробуйте позже") from exc
        if response.upper() not in {"ACCESS_CANCEL", "SUCCESS", "OK"}:
            raise provider_error(response, "Не удалось отменить активацию, попробуйте позже")

    async def resend_sms(self, provider_order_id: str) -> None:
        params = {
            "api_key": self.api_key,
            "action": "setStatus",
            "id": provider_order_id,
            "status": 3,
        }
        try:
            response = await self._request(params)
        except httpx.HTTPError as exc:
            logger.warning("HeroSMS setStatus(3) failed for %s: %s", provider_order_id, exc)
            raise ProviderError("Не удалось запросить SMS, попробуйте позже") from exc
        if response.upper() not in {"ACCESS_RETRY_GET", "ACCESS_READY", "SUCCESS", "OK"}:
            raise provider_error(response, "Не удалось запросить SMS, попробуйте позже")


sms_provider = SmsProviderService()
