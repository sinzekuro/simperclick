from ..schemas import CatalogOut, CountryOut, ServiceOut

MARKUP = 1.30

COUNTRIES = [
    {"code": "us", "name": "США", "flag": "🇺🇸", "prefix": "+1", "price_factor": 1.0, "availability": 1.0},
    {"code": "nl", "name": "Нидерланды", "flag": "🇳🇱", "prefix": "+31", "price_factor": 1.20, "availability": 0.6},
    {"code": "de", "name": "Германия", "flag": "🇩🇪", "prefix": "+49", "price_factor": 1.15, "availability": 0.8},
    {"code": "gb", "name": "Великобритания", "flag": "🇬🇧", "prefix": "+44", "price_factor": 1.25, "availability": 0.7},
    {"code": "id", "name": "Индонезия", "flag": "🇮🇩", "prefix": "+62", "price_factor": 0.80, "availability": 0.9},
]

SERVICES = [
    {"code": "telegram", "name": "Telegram", "icon": "✈️", "base_price": 0.35, "available": 42},
    {"code": "whatsapp", "name": "WhatsApp", "icon": "💬", "base_price": 0.45, "available": 36},
    {"code": "google", "name": "Google", "icon": "🔍", "base_price": 0.28, "available": 58},
    {"code": "openai", "name": "OpenAI", "icon": "🤖", "base_price": 0.85, "available": 14},
    {"code": "discord", "name": "Discord", "icon": "🎮", "base_price": 0.40, "available": 27},
]


def find_country(code: str) -> dict | None:
    normalized = code.strip().lower()
    for country in COUNTRIES:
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
    return round(service["base_price"] * country["price_factor"] * MARKUP, 2)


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
        for country in COUNTRIES
    ]

    services: list[ServiceOut] = []
    for service in SERVICES:
        for country in COUNTRIES:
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

    return CatalogOut(countries=countries, services=services, markup=MARKUP)
