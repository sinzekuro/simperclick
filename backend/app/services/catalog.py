from ..config import settings
from ..schemas import CatalogOut, CountryOut, ServiceOut
from .sms_provider import is_excluded_country, retail_price

COUNTRIES = [
    {"code": "us", "name": "США", "flag": "🇺🇸", "prefix": "+1", "price_factor": 1.0, "availability": 1.0},
    {"code": "nl", "name": "Нидерланды", "flag": "🇳🇱", "prefix": "+31", "price_factor": 1.20, "availability": 0.6},
    {"code": "de", "name": "Германия", "flag": "🇩🇪", "prefix": "+49", "price_factor": 1.15, "availability": 0.8},
    {"code": "gb", "name": "Великобритания", "flag": "🇬🇧", "prefix": "+44", "price_factor": 1.25, "availability": 0.7},
    {"code": "id", "name": "Индонезия", "flag": "🇮🇩", "prefix": "+62", "price_factor": 0.80, "availability": 0.9},
]

# HeroSMS service codes from handler_api.php. Base prices are the provider's
# starting prices in USD; the final price is base_price * country factor * markup,
# where markup = 1 + PRICE_MARKUP_PERCENT / 100 (4.0 by default).
SERVICES = [
    {"code": "full", "name": "Полная аренда", "icon": "📱", "base_price": 0.8551, "available": 12},
    {"code": "go", "name": "Google, YouTube, Gmail", "icon": "🔍", "base_price": 0.0098, "available": 58},
    {"code": "lf", "name": "TikTok / Douyin", "icon": "🎵", "base_price": 0.0059, "available": 40},
    {"code": "tg", "name": "Telegram", "icon": "✈️", "base_price": 0.0195, "available": 42},
    {"code": "fb", "name": "Facebook", "icon": "📘", "base_price": 0.0075, "available": 51},
    {"code": "wa", "name": "WhatsApp", "icon": "💬", "base_price": 0.025, "available": 36},
    {"code": "dr", "name": "OpenAI / ChatGPT", "icon": "🤖", "base_price": 0.03, "available": 14},
    {"code": "ig", "name": "Instagram + Threads", "icon": "📷", "base_price": 0.015, "available": 33},
    {"code": "ds", "name": "Discord", "icon": "🎮", "base_price": 0.012, "available": 27},
    {"code": "vk", "name": "ВКонтакте / vk.com", "icon": "🔵", "base_price": 0.02, "available": 29},
    {"code": "ts", "name": "PayPal", "icon": "💳", "base_price": 0.03, "available": 18},
    {"code": "am", "name": "Amazon", "icon": "📦", "base_price": 0.015, "available": 24},
    {"code": "wb", "name": "WeChat", "icon": "💚", "base_price": 0.04, "available": 16},
    {"code": "yw", "name": "Grindr", "icon": "🌈", "base_price": 0.015, "available": 20},
    {"code": "nf", "name": "Netflix", "icon": "🎬", "base_price": 0.02, "available": 22},
    {"code": "vi", "name": "Viber", "icon": "💜", "base_price": 0.015, "available": 26},
    {"code": "tw", "name": "Twitter / X", "icon": "𝕏", "base_price": 0.012, "available": 19},
    {"code": "mb", "name": "Yahoo", "icon": "📨", "base_price": 0.01, "available": 31},
    {"code": "tn", "name": "LinkedIn", "icon": "💼", "base_price": 0.015, "available": 21},
    {"code": "mm", "name": "Microsoft", "icon": "🪟", "base_price": 0.01, "available": 35},
    {"code": "yy", "name": "Venmo", "icon": "💵", "base_price": 0.03, "available": 13},
    {"code": "fu", "name": "Snapchat", "icon": "👻", "base_price": 0.015, "available": 28},
    {"code": "bw", "name": "Signal", "icon": "🔒", "base_price": 0.02, "available": 17},
    {"code": "ew", "name": "Nike", "icon": "👟", "base_price": 0.015, "available": 15},
    {"code": "dh", "name": "eBay", "icon": "🛒", "base_price": 0.015, "available": 23},
    {"code": "ot", "name": "Mobile Legends / Любой другой", "icon": "🎯", "base_price": 0.02, "available": 48},
]


# Only allowed countries are exposed in the catalog. The static list above
# already excludes Russia/Ukraine; this also guards against dynamic additions.
ALLOWED_COUNTRIES = [
    country
    for country in COUNTRIES
    if not is_excluded_country(country["code"])
    and not is_excluded_country(country["name"])
]


def find_country(code: str) -> dict | None:
    normalized = code.strip().lower()
    if is_excluded_country(normalized):
        return None
    for country in ALLOWED_COUNTRIES:
        if country["code"] == normalized:
            return country
    return None


def find_service(code: str) -> dict | None:
    normalized = code.strip().lower()
    for service in SERVICES:
        if service["code"] == normalized:
            return service
    return None


def price_for(country: dict, service: dict) -> float:
    return retail_price(service["base_price"] * country["price_factor"])


def get_price(country_code: str, service_code: str) -> float | None:
    country = find_country(country_code)
    service = find_service(service_code)
    if country is None or service is None:
        return None
    return price_for(country, service)


def get_catalog(country_code: str | None = None) -> CatalogOut:
    countries = [
        CountryOut(
            code=country["code"],
            name=country["name"],
            flag=country["flag"],
            prefix=country["prefix"],
        )
        for country in ALLOWED_COUNTRIES
    ]

    services: list[ServiceOut] = []
    for service in SERVICES:
        for country in ALLOWED_COUNTRIES:
            if country_code and country["code"] != country_code.lower():
                continue
            services.append(
                ServiceOut(
                    code=service["code"],
                    name=service["name"],
                    icon=service["icon"],
                    price=price_for(country, service),
                    available=max(1, round(service["available"] * country["availability"])),
                )
            )

    return CatalogOut(
        countries=countries,
        services=services,
        markup=settings.price_markup_multiplier,
    )
