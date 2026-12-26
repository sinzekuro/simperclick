"""SPC | SimPerClick — Telegram bot + lightweight moderation HTTP layer.

One process, three jobs that run concurrently inside the same asyncio loop:

1. aiogram long-polling for the Telegram bot (Start, menus, documents).
2. aiohttp HTTP server on 0.0.0.0:$PORT (standalone mode):
      GET  /            -> built Mini App (frontend/dist/index.html, SPA fallback)
      GET  /assets/...  -> static files from frontend/dist/assets
      GET  /health      -> 200 "Alive"
      GET  /ping        -> 200 "Alive"
      POST /webhook/coinso  (alias /api/webhook/coinso) -> Coinso webhook
      POST /api/payment/coinso/create -> creates a Coinso invoice
      GET  /api/payment/coinso/status  -> invoice status from Coinso
   The webhook is HMAC-SHA256 verified, confirmed through Coinso
   GET /payment/status and idempotent per transaction/event (SQLite).
   When embedded in the FastAPI backend (BOT_EMBEDDED=1) the backend serves
   the Mini App and /health itself and only delegates the Coinso endpoints here.
3. Background self-ping every KEEP_ALIVE_INTERVAL (240 s) to APP_URL + /health
   (or RENDER_EXTERNAL_URL when APP_URL is empty) so free hosting never
   sleeps. The pinger never touches the Mini App routes.

All money operations use SQLite (WAL) as the single source of truth:
amounts are stored as INTEGER micro-units (1e-4) to avoid float drift and
every state change runs inside ``BEGIN IMMEDIATE``.
"""

from __future__ import annotations

import asyncio
import hashlib
import hmac
import json
import logging
import math
import os
import sqlite3
import uuid
from contextlib import asynccontextmanager
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from aiohttp import ClientSession, ClientTimeout, web
from aiogram import Bot, Dispatcher, F
from aiogram.exceptions import TelegramAPIError
from aiogram.filters import Command, CommandStart
from aiogram.types import (
    CallbackQuery,
    FSInputFile,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Message,
    WebAppInfo,
)
from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(PROJECT_ROOT / ".env")


def _env(name: str, default: str = "") -> str:
    return (os.getenv(name) or "").strip() or default


def _env_int(name: str, default: int) -> int:
    raw = _env(name, str(default))
    try:
        return int(raw)
    except ValueError:
        return default


def _resolve_frontend_dist() -> Path:
    """Directory of the built Mini App (index.html + assets), same as the API."""
    raw = _env("FRONTEND_DIST_DIR")
    if raw:
        candidate = Path(raw)
        if not candidate.is_absolute():
            candidate = PROJECT_ROOT / candidate
        return candidate
    return PROJECT_ROOT / "frontend" / "dist"


FRONTEND_DIST = _resolve_frontend_dist()
FRONTEND_INDEX = FRONTEND_DIST / "index.html"
# Content types for the few static files that may live outside /assets.
_MEDIA_TYPES = {
    ".html": "text/html; charset=utf-8",
    ".js": "application/javascript; charset=utf-8",
    ".mjs": "application/javascript; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".json": "application/json; charset=utf-8",
    ".map": "application/json; charset=utf-8",
    ".svg": "image/svg+xml",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".gif": "image/gif",
    ".webp": "image/webp",
    ".ico": "image/x-icon",
    ".woff": "font/woff",
    ".woff2": "font/woff2",
    ".ttf": "font/ttf",
    ".txt": "text/plain; charset=utf-8",
}
# Never served as static files / never fall back to index.html.
_RESERVED_PREFIXES = ("api/", "webhook/")


logger = logging.getLogger(__name__)

BOT_TOKEN = _env("BOT_TOKEN")
WEBAPP_URL = _env("WEBAPP_URL", "https://simperclick.onrender.com/")
CHANNEL_USERNAME = _env("CHANNEL_USERNAME", "@simperclick")
# Канал проекта: явный URL из CHANNEL_URL или ссылка из CHANNEL_USERNAME
CHANNEL_URL = _env("CHANNEL_URL") or f"https://t.me/{CHANNEL_USERNAME.strip().lstrip('@')}"
SUPPORT_USERNAME = _env("SUPPORT_USERNAME", "maniaceveryday").lstrip("@") or "maniaceveryday"
SUPPORT_URL = f"https://t.me/{SUPPORT_USERNAME}"
SUPPORT_HOURS = _env("SUPPORT_HOURS", "ежедневно с 09:00 до 23:00 (МСК)")
WELCOME_PHOTO = Path(__file__).resolve().parent / "welcome.png"
WELCOME_CAPTION = (
    "Добро пожаловать в SPC | SimPerClick — виртуальные номера для получения SMS.\n\n"
    "• Номера из разных стран мира\n"
    "• Быстрое получение SMS-кодов\n"
    "• Удобное пополнение баланса\n"
    "• Доступ 24/7"
)

PORT = _env_int("PORT", 8080)
# Hosting platforms (Render, Railway, Koyeb, ...) expose the public URL as
# RENDER_EXTERNAL_URL / PUBLIC_URL; APP_URL has the highest priority.
APP_URL = _env("APP_URL") or _env("RENDER_EXTERNAL_URL") or _env("PUBLIC_URL")
KEEP_ALIVE_INTERVAL = max(30, _env_int("KEEP_ALIVE_INTERVAL", 240))
PAGE_SIZE = 3800
TELEGRAM_TEXT_LIMIT = 4096
BACK_TO_MENU_LABEL = "← В меню"

# ---------------------------------------------------------------------------
# Coinso payment settings (Secret Key only; never the public API Key)
# ---------------------------------------------------------------------------
COINSO_PROJECT_ID = _env("COINSO_PROJECT_ID") or _env("COINSO_PROJECTID")
COINSO_SECRET_KEY = _env("COINSO_SECRET_KEY")
COINSO_API_URL = _env("COINSO_API_URL", "https://coinso.io/api").rstrip("/")
COINSO_WEBHOOK_URL = _env("COINSO_WEBHOOK_URL")
COINSO_CURRENCY = _env("COINSO_CURRENCY", "RUB").upper()
RUB_PER_USD = float(_env("RUB_PER_USD", "83.46") or "83.46")
MIN_TOPUP_RUB = float(_env("MIN_TOPUP_RUB", "50") or "50")
MAX_TOPUP_RUB = float(_env("MAX_TOPUP_RUB", "10000") or "10000")
COINSO_WEBHOOK_MAX_BODY = 256 * 1024
COINSO_CONFIRM_TIMEOUT = float(_env("COINSO_CONFIRM_TIMEOUT", "15") or "15")

if not COINSO_SECRET_KEY:
    logger.warning("COINSO_SECRET_KEY is not set — online top-ups are disabled")

# SQLite is the single source of truth for balances. By default the bot writes
# to the SAME file the FastAPI backend uses (DATABASE_URL -> sqlite path, or
# backend/sms_app.db), otherwise a Coinso top-up would be invisible in the
# Mini App. BOT_DB_PATH overrides this explicitly (used by tests / standalone).
def _default_bot_db_path() -> Path:
    raw = _env("DATABASE_URL")
    if raw.startswith("sqlite") and ":///" in raw:
        candidate = Path(raw.split(":///", 1)[1])
        if not candidate.is_absolute():
            candidate = (PROJECT_ROOT / candidate).resolve()
        return candidate
    return PROJECT_ROOT / "backend" / "sms_app.db"


DEFAULT_BOT_DB = _default_bot_db_path()
BOT_DB_PATH = Path(_env("BOT_DB_PATH", str(DEFAULT_BOT_DB))).expanduser()

# Startup mode:
#   auto (default) — if the FastAPI backend runs in the same process (it sets
#                    BOT_EMBEDDED=1 before importing this module) the backend
#                    starts polling itself and this module only provides handlers/APIs.
#   true / 1       — always start an aiohttp keep-alive server + polling.
#   false / 0      — never start a server or polling (tests / imports).
RUN_STANDALONE = _env("BOT_STANDALONE", "auto").lower() in {"1", "true", "yes", "on"}
BOT_EMBEDDED = os.getenv("BOT_EMBEDDED", "").strip() == "1"

SUBSCRIBED_STATUSES = {"member", "administrator", "creator", "restricted"}

APP_TITLE = "SPC | SimPerClick"
APP_SITE = "https://simperclick.onrender.com"
DOCS_REVISION = "25.12.2026"

# ---------------------------------------------------------------------------
# Legal documents (shown inside Telegram with inline pagination)
# Each entry: key, button label, title, list of pages (each page <= 4096).
# ---------------------------------------------------------------------------

DOCUMENTS: list[dict] = [
    {
        "key": "terms",
        "label": "Пользовательское соглашение (Оферта)",
        "title": "Пользовательское соглашение (Публичная оферта)",
        "pages": [
            (
                "1. Общие положения\n\n"
                "1.1. Настоящее Пользовательское соглашение (далее — «Оферта») является публичной офертой "
                "и определяет условия использования сервиса SPC | SimPerClick (далее — «Сервис»), "
                "предоставляющего платные услуги по временному предоставлению (аренде) виртуальных "
                "телефонных номеров для получения одноразовых SMS-кодов подтверждения.\n\n"
                "1.2. Сервис доступен через Telegram-бота и Telegram Mini App (веб-приложение внутри "
                "Telegram). Оплата услуг производится в рублях РФ (₽) через платёжного партнёра — "
                "платёжный сервис Coinso (coinso.io).\n\n"
                "1.3. К Оферте применяются нормы Гражданского кодекса РФ о публичной оферте (ст. 435, 437 ГК РФ) "
                "и о возмездном оказании услуг (гл. 39 ГК РФ), а в части обработки персональных данных — "
                "Федеральный закон РФ № 152-ФЗ «О персональных данных».\n\n"
                "1.4. Акцептом Оферты признаётся любое из действий: нажатие кнопки «Начать» или команды "
                "/start в боте, запуск Mini App, пополнение баланса, оформление заказа или использование "
                "любого функционала Сервиса. С момента акцепта пользователь (далее — «Пользователь») "
                "считается согласившимся с Офертой и обязан её соблюдать."
            ),
            (
                "2. Предмет договора\n\n"
                "2.1. Сервис обязуется по заданию Пользователя оказать услугу по предоставлению "
                "временного виртуального номера для получения SMS-кода от выбранного Пользователем "
                "сервиса, а Пользователь обязуется оплатить её в размере и порядке, установленных Офертой.\n\n"
                "2.2. Услуга носит разовый характер: каждая активация (заказ) оплачивается отдельно. "
                "Количество доступных активаций, перечень стран, сервисов и цены формируются каталогом "
                "Сервиса на момент оформления заказа.\n\n"
                "2.3. Услуга оказывается в формате «как есть». Сервис не является оператором связи и не "
                "гарантирует, что сторонняя платформа (сервис, для которого запрашивается код) примет "
                "виртуальный номер или пришлёт SMS: это зависит от правил и антифрод-систем третьих лиц, "
                "на которые Сервис не может повлиять.\n\n"
                "2.4. Сервис вправе привлекать третьих лиц (провайдеров SMS-активаций, платёжных "
                "провайдеров) для исполнения обязательств перед Пользователем. Ответственность Сервиса "
                "ограничена объёмом, установленным разделом 7 Оферты."
            ),
            (
                "3. Регистрация и учётная запись\n\n"
                "3.1. Для использования Сервиса Пользователю присваивается учётная запись, привязанная к его "
                "Telegram-аккаунту и идентификатору Telegram ID. Учётная запись создаётся автоматически "
                "при первом обращении к боту (команда /start) или Mini App.\n\n"
                "3.2. Пользователь обязан использовать только свой Telegram-аккаунт и не передавать "
                "доступ к учётной записи третьим лицам. Все действия, совершённые с использованием "
                "учётной записи, считаются совершёнными Пользователем.\n\n"
                "3.3. Пользователь подтверждает, что достиг возраста, необходимого для совершения "
                "действий, предусмотренных Офертой, и обладает достаточной дееспособностью.\n\n"
                "3.4. Сервис вправе ограничить, заблокировать учётную запись или отказать в обслуживании "
                "в случае нарушения Оферты, подозрения на мошенничество, злоупотребление, создание "
                "нескольких учётных записей для обхода лимитов, а также при наличии законного требования "
                "уполномоченных органов."
            ),
            (
                "4. Баланс, цены и порядок оплаты\n\n"
                "4.1. Пополнение внутреннего баланса (далее — «Баланс») производится в рублях РФ (₽) через "
                "платёжный сервис Coinso. Баланс учитывается в долларах США (USD) по внутреннему курсу "
                "Сервиса на момент зачисления (по умолчанию 1 USD = 83,46 ₽; актуальный курс отображается "
                "в приложении). Цены на услуги в каталоге указываются в долларах США и при необходимости "
                "отображаются в рублях по тому же курсу.\n\n"
                "4.2. Минимальная сумма одного пополнения — 50 ₽, максимальная — 10 000 ₽ (значения "
                "могут быть изменены, актуальные лимиты отображаются при пополнении). Платёж считается "
                "совершённым только после подтверждения платёжного сервиса Coinso и зачисления "
                "на Баланс в интерфейсе Сервиса.\n\n"
                "4.3. Цена услуги фиксируется в момент создания заказа. Сервис вправе изменять цены, "
                "курс и тарифы без предварительного уведомления; изменения не распространяются на "
                "уже оплаченные заказы.\n\n"
                "4.4. Стоимость услуги списывается с Баланса в момент оформления заказа. При отмене "
                "заказа до получения SMS-кода или при неполучении кода в срок аренды средства "
                "возвращаются на Баланс в порядке, предусмотренном Политикой возврата.\n\n"
                "4.5. Баланс не является электронным средством платежа: он используется только для "
                "оплаты услуг внутри Сервиса, не может быть передан другому Пользователю и не "
                "подлежит выводу на банковские карты, кошельки, криптовалютные адреса или иные "
                "внешние реквизиты, за исключением случаев, указанных в Политике возврата.\n\n"
                "4.6. Если денежные средства были зачислены на Баланс ошибочно или повторно (например, "
                "из-за технической ошибки или двойной оплаты одного и того же заказа/пополнения), "
                "Пользователь вправе потребовать возврат таких средств на исходный способ оплаты "
                "в порядке, предусмотренном Политикой возврата. Если ошибочно зачисленные средства "
                "были использованы для оплаты услуг, они возвращаются за вычетом стоимости фактически "
                "оказанных услуг."
            ),
            (
                "5. Порядок оказания услуг\n\n"
                "5.1. После оформления и оплаты заказа Сервис предоставляет Пользователю виртуальный "
                "номер и карточку заказа с ограниченным сроком ожидания SMS (по умолчанию — 20 минут; "
                "фактический срок отображается в карточке).\n\n"
                "5.2. Пользователь самостоятельно выбирает страну и сервис из доступного каталога. "
                "Каталог, цены и наличие номеров носят справочный характер и могут меняться без "
                "предварительного уведомления.\n\n"
                "5.3. Доступные действия по заказу: ожидание SMS, повторный запрос кода (если это "
                "поддерживает провайдер), отмена до получения кода с возвратом стоимости на Баланс.\n\n"
                "5.4. Услуга считается оказанной в полном объёме с момента отображения SMS-кода в "
                "карточке заказа. Если SMS-код не поступил до истечения срока аренды, заказ "
                "завершается со статусом «истёк», а стоимость автоматически возвращается на Баланс.\n\n"
                "5.5. Пользователь обязан самостоятельно проверять номер и выбранный сервис до "
                "оплаты заказа. Ввод неверных данных третьей стороной не является недостатком услуги."
            ),
            (
                "6. Правила и ограничения использования (запрет противоправного использования)\n\n"
                "6.1. Запрещается использовать Сервис для: мошенничества и обмана третьих лиц; "
                "регистрации аккаунтов с противоправными целями; обхода блокировок, санкционных "
                "ограничений и антифрод-систем; распространения противоправного контента; взлома "
                "чужих аккаунтов; нарушения прав интеллектуальной собственности; совершения любых "
                "действий, противоречащих законодательству РФ или страны Пользователя.\n\n"
                "6.2. Запрещается: массовая автоматизация, скриптинг, создание нескольких "
                "аккаунтов для обхода лимитов, перепродажа доступа к Сервису без согласия Сервиса, "
                "вмешательство в работу Сервиса и попытки обхода технических ограничений.\n\n"
                "6.3. Пользователь самостоятельно несёт ответственность за цели и способы "
                "использования полученных номеров и SMS-кодов. Сервис не является владельцем "
                "сторонних платформ и не отвечает за их правила регистрации.\n\n"
                "6.4. При выявлении противоправного использования Сервис вправе незамедлительно "
                "заблокировать Пользователя без возврата средств (в той части, в которой расходы "
                "уже понесены), а также передать информацию в правоохранительные органы по "
                "официальному запросу в порядке, установленном законом."
            ),
            (
                "7. Ответственность сторон и обстоятельства непреодолимой силы\n\n"
                "7.1. Сервис не отвечает за задержки, потерю или искажение SMS, если они вызваны "
                "действиями оператора связи, провайдера SMS-активаций, стороннего сервиса или "
                "иными обстоятельствами вне разумного контроля Сервиса, а также за отказ сторонней "
                "платформы регистрировать номер или принимать код.\n\n"
                "7.2. Максимальная ответственность Сервиса ограничена стоимостью конкретного "
                "оплаченного заказа, по которому возник спор. Косвенные убытки (упущенная выгода, "
                "репутационный вред и т.п.) возмещению не подлежат.\n\n"
                "7.3. Пользователь обязан возместить убытки, возникшие у Сервиса вследствие "
                "нарушения Оферты, включая расходы на блокировки, штрафы и претензии третьих лиц.\n\n"
                "7.4. Сервис вправе проводить плановые работы и приостанавливать доступ к Сервису; "
                "при этом обязательства по уже оплаченным, но не оказанным услугам исполняются "
                "либо средства возвращаются на Баланс.\n\n"
                "7.5. Стороны освобождаются от ответственности за неисполнение обязательств "
                "вследствие обстоятельств непреодолимой силы (стихийные бедствия, военные действия, "
                "забастовки, сбои сетей связи и энергоснабжения, действия органов власти и т.п.), "
                "если такие обстоятельства возникли после заключения договора и не связаны с волей сторон."
            ),
            (
                "8. Срок действия, изменение условий и прочие положения\n\n"
                "8.1. Оферта вступает в силу с момента акцепта и действует бессрочно до прекращения "
                "использования Сервиса Пользователем.\n\n"
                "8.2. Сервис вправе изменять Оферту и тарифы, публикуя новую редакцию в боте "
                "(раздел «Документы») и/или Mini App. Существенные изменения вступают в силу с "
                "момента публикации для новых заказов и пополнений.\n\n"
                "8.3. Продолжение использования Сервиса после публикации изменений означает "
                "согласие Пользователя с новой редакцией Оферты.\n\n"
                "8.4. Прекращение использования Сервиса Пользователем не отменяет обязательств по "
                "уже совершённым операциям и не влечёт автоматический возврат неизрасходованного "
                "Баланса (порядок возврата описан в Политике возврата).\n\n"
                "8.5. Недействительность отдельного положения Оферты не влечёт недействительность "
                "Оферты в целом. Бездействие Сервиса при нарушении Оферты не является отказом от "
                "права требовать его исправления.\n\n"
                "8.6. Споры разрешаются путём переписки с поддержкой; при невозможности — в порядке, "
                "установленном применимым законодательством РФ."
            ),
            (
                "9. Контакты и реквизиты\n\n"
                "По вопросам исполнения Оферты, оплаты и работы Сервиса: кнопка «Поддержка» в меню "
                f"бота (@{SUPPORT_USERNAME}, {SUPPORT_HOURS}).\n\n"
                "Официальный канал Сервиса: " + CHANNEL_URL + ".\n\n"
                f"Редакция от {DOCS_REVISION}."
            ),
        ],
    },
    {
        "key": "privacy",
        "label": "Политика конфиденциальности",
        "title": "Политика конфиденциальности",
        "pages": [
            (
                "1. Общие положения\n\n"
                "1.1. Настоящая Политика описывает, какие персональные данные собирает сервис "
                "SPC | SimPerClick (Telegram-бот и Mini App), в каких целях, как хранит и защищает их, "
                "а также какие права есть у Пользователя. Политика "
                "применяется ко всем Пользователям Сервиса и является неотъемлемой частью "
                "Пользовательского соглашения.\n\n"
                "1.2. Политика составлена с учётом требований Федерального закона РФ № 152-ФЗ "
                "«О персональных данных», а также правил платформы Telegram.\n\n"
                "1.3. Используя Сервис, Пользователь подтверждает согласие со сбором и обработкой "
                "данных в объёме и целях, описанных ниже, для оказания услуг."
            ),
            (
                "2. Какие данные собираются\n\n"
                "2.1. Данные Telegram: числовой Telegram ID, имя (first_name), username. Они нужны "
                "для идентификации профиля, уведомлений и предотвращения злоупотреблений.\n\n"
                "2.2. История транзакций и заказов: сведения о заказах (страна, сервис, выданный "
                "номер, стоимость, статус, полученный код — если он был доставлен), дата и время, "
                "пополнения баланса (сумма, идентификатор транзакции платёжного сервиса Coinso, "
                "статус), отмены и возвраты.\n\n"
                "2.3. Платёжные данные: сумма пополнения в рублях РФ (₽), идентификатор транзакции "
                "и инвойса платёжного сервиса Coinso, выбранный способ оплаты, язык платёжной страницы. "
                "Реквизиты банковских карт, криптокошельков и иных платёжных инструментов Сервис "
                "не получает и не хранит — их обрабатывает платёжный сервис Coinso непосредственно "
                "на странице оплаты.\n\n"
                "2.4. Технические данные: обезличенные служебные журналы ошибок и запросов, "
                "IP-адрес и сведения о браузере в объёме, необходимом для безопасности и "
                "стабильности Сервиса.\n\n"
                "2.5. Сервис не запрашивает специальные категории персональных данных (раса, "
                "религия, состояние здоровья и т.п.) и данные несовершеннолетних."
            ),
            (
                "3. Цели обработки\n\n"
                "3.1. Исполнение заказа: выдача виртуальных номеров, проверка статуса SMS, отмена "
                "заказа, возврат средств на Баланс, отображение истории заказов.\n\n"
                "3.2. Платежи и сверки: создание платежей через Coinso, приём и проверка вебхуков "
                "о платежах, зачисление средств на Баланс, формирование финансовой отчётности и "
                "сверка операций.\n\n"
                "3.3. Поддержка пользователей: рассмотрение обращений, диагностика проблем, "
                "уведомление о статусе платежа или заказа.\n\n"
                "3.4. Безопасность и противодействие злоупотреблениям: выявление мошенничества, "
                "ограничение подозрительной активности, защита Сервиса от атак и взлома.\n\n"
                "3.5. Соблюдение требований закона: хранение сведений об операциях в случаях, "
                "предусмотренных законодательством РФ."
            ),
            (
                "4. Правовые основания и передача третьим лицам\n\n"
                "4.1. Обработка данных осуществляется на основании исполнения договора (Оферты) "
                "(п. 5 ч. 1 ст. 6 152-ФЗ), а также согласия Пользователя на обработку данных.\n\n"
                "4.2. Данные могут передаваться: провайдеру SMS-активаций (в объёме, необходимом "
                "для выдачи номера), платёжному сервису Coinso (для проведения платежа, приёма "
                "оплаты и сверки транзакций), а также уполномоченным органам — по официальному "
                "запросу в порядке, установленном законом.\n\n"
                "4.3. Сервис не продаёт данные и не передаёт их для сторонней рекламы. Агрегированная "
                "обезличенная статистика не позволяет идентифицировать Пользователя.\n\n"
                "4.4. Передача данных за пределы РФ возможна только в объёме, необходимом для "
                "исполнения услуги (провайдеры связи и платежей), при условии соблюдения требований "
                "152-ФЗ и адекватных мер защиты получателем данных."
            ),
            (
                "5. Условия хранения и защиты\n\n"
                "5.1. Данные профиля хранятся, пока Пользователь использует Сервис.\n\n"
                "5.2. История заказов, транзакций и пополнений хранится, пока это необходимо для "
                "бухгалтерского, налогового и антифрод-учёта, но не менее сроков, установленных "
                "законом (в том числе 5 лет для документов бухгалтерского учёта согласно 402-ФЗ).\n\n"
                "5.3. Сервис применяет организационные и технические меры защиты: ограничение "
                "доступа к данным, шифрование соединений (HTTPS/TLS), резервное копирование, "
                "сегментацию доступа, проверку подлинности платёжных уведомлений (HMAC-подпись "
                "вебхуков Coinso), регулярный аудит прав доступа.\n\n"
                "5.4. Сервис не может гарантировать абсолютную защиту от всех угроз; Пользователь "
                "также обязан беречь доступ к своему Telegram-аккаунту и не передавать его третьим "
                "лицам.\n\n"
                "5.5. По истечении сроков хранения данные удаляются или обезличиваются. При удалении "
                "учётной записи по запросу Пользователя некоторые сведения могут сохраняться до "
                "окончания обязательных сроков хранения, установленных законом."
            ),
            (
                "6. Права пользователя и контакты\n\n"
                "6.1. Пользователь вправе запросить сведения об обработке своих данных, их уточнение "
                "или удаление, а также отозвать согласие на обработку — через поддержку (кнопка "
                "«Поддержка» в меню бота).\n\n"
                "6.2. Отзыв согласия или удаление данных может сделать невозможным использование "
                "Сервиса; незавершённые заказы при этом не возвращаются сверх правил Политики "
                "возврата, а обязательные к хранению сведения сохраняются.\n\n"
                "6.3. Вопросы по персональным данным: кнопка «Поддержка» в меню бота "
                f"(@{SUPPORT_USERNAME}, {SUPPORT_HOURS}).\n\n"
                "6.4. Политика может обновляться; актуальная редакция всегда доступна в разделе "
                "«Документы». Дата последней редакции указана ниже.\n\n"
                f"Редакция от {DOCS_REVISION}."
            ),
        ],
    },
    {
        "key": "refund",
        "label": "Политика возврата",
        "title": "Политика возврата",
        "pages": [
            (
                "1. Общие правила\n\n"
                "1.1. Настоящая Политика определяет порядок возврата денежных средств за услуги "
                "аренды виртуальных номеров в SPC | SimPerClick и является частью Пользовательского "
                "соглашения.\n\n"
                "1.2. Основной формой возврата является зачисление средств на внутренний Баланс "
                "Пользователя в долларах США (USD) в размере полной стоимости заказа.\n\n"
                "1.3. Зачисленные на Баланс средства являются авансом за будущие услуги и "
                "используются только внутри Сервиса. Вывод средств с Баланса на банковские карты, "
                "электронные кошельки, криптокошельки и иные внешние реквизиты не производится, "
                "за исключением случаев, прямо указанных в разделе 4."
            ),
            (
                "2. Автоматический возврат на внутренний баланс\n\n"
                "2.1. Если SMS-код не поступил до истечения срока аренды (по умолчанию 20 минут; "
                "фактический срок отображается в карточке заказа), заказ завершается со статусом "
                "«истёк», а его стоимость автоматически возвращается на Баланс.\n\n"
                "2.2. Если Пользователь отменил заказ до получения SMS-кода, стоимость заказа "
                "автоматически возвращается на Баланс.\n\n"
                "2.3. Если номер не был выдан из-за отсутствия номеров у провайдера или "
                "технической ошибки, деньги не списываются либо возвращаются на Баланс.\n\n"
                "2.4. Возврат инициируется автоматически, без отдельного обращения. Задержка в "
                "отображении Баланса может быть связана с обновлением данных — в спорных случаях "
                "обратитесь в поддержку."
            ),
            (
                "3. Случаи, когда возврат не производится\n\n"
                "3.1. SMS-код получен и отображён в карточке заказа.\n\n"
                "3.2. Сторонняя платформа отклонила номер или код после успешной доставки SMS — "
                "это ограничение стороннего сервиса, а не ошибка оказания услуги.\n\n"
                "3.3. Нарушение Оферты: мошенничество, обход ограничений, запрещённое использование, "
                "многократные попытки обмана.\n\n"
                "3.4. Пользователь выбрал неверный номер или сервис, и код уже получен.\n\n"
                "3.5. Истёк срок давности по претензии — 70 дней с момента операции.\n\n"
                "3.6. Заказ оплачен за счёт ранее зачисленного Баланса, и по нему уже получен "
                "код либо заказ завершён."
            ),
            (
                "4. Возврат денежных средств на исходный способ оплаты (карта/кошелёк)\n\n"
                "4.1. Как правило, пополнения возвращаются на Баланс Сервиса. Возврат на банковскую "
                "карту, кошелёк или криптоадрес, с которого была совершена оплата, возможен в "
                "исключительных случаях: ошибочное списание, двойной платёж, технический сбой при "
                "пополнении, подтверждённый платёжным сервисом Coinso.\n\n"
                "4.2. Такой возврат производится по решению Сервиса и через платёжного партнёра "
                "Coinso, через которого была произведена оплата. Возврат возможен только на тот же "
                "платёжный метод, которым была совершена оплата; наличными и на третьих лиц "
                "средства не возвращаются.\n\n"
                "4.3. Для рассмотрения возврата Пользователю необходимо написать в поддержку и "
                "приложить: Telegram ID, дату и сумму платежа, идентификатор транзакции/инвойса, "
                "чек или подтверждение оплаты.\n\n"
                "4.4. Срок рассмотрения — до 10 рабочих дней; срок зачисления зависит от банка и "
                "платёжного сервиса Coinso. Комиссии платёжных систем при возврате могут "
                "удерживаться согласно их правилам.\n\n"
                "4.5. Требования о возврате на исходный способ оплаты рассматриваются только при "
                "наличии корректного и полного пакета сведений, указанного в п. 4.3.\n\n"
                "4.6. Сумма возврата на исходный способ оплаты рассчитывается в рублях РФ (₽) "
                "исходя из суммы и курса, фактически применённых при пополнении, и не превышает "
                "сумму такого пополнения. Если часть ошибочно зачисленных средств уже израсходована "
                "на услуги, возврат производится за вычетом стоимости оказанных услуг."
            ),
            (
                "5. Порядок обращения и рассмотрения претензий\n\n"
                "5.1. Обратитесь в поддержку кнопкой «Поддержка» в меню бота "
                f"(@{SUPPORT_USERNAME}, {SUPPORT_HOURS}).\n\n"
                "5.2. Укажите: Telegram ID, номер заказа/транзакции, дату, сумму, суть проблемы и "
                "ожидаемый результат.\n\n"
                "5.3. В кейсах с карточными платежами Сервис может запросить дополнительные сведения "
                "для проверки через платёжного партнёра Coinso.\n\n"
                "5.4. Решение сообщается в чате поддержки. Подозрительные массовые обращения могут "
                "рассматриваться с привлечением платёжного партнёра."
            ),
            (
                "6. Заключительные положения\n\n"
                "6.1. Политика возврата может обновляться; актуальная редакция доступна в разделе "
                "«Документы».\n\n"
                "6.2. Споры по возвратам рассматриваются в порядке, предусмотренном Пользовательским "
                "соглашением.\n\n"
                f"Редакция от {DOCS_REVISION}."
            ),
        ],
    },
]


DOC_BY_KEY = {doc["key"]: doc for doc in DOCUMENTS}
DOCS_MENU_TEXT = (
    "Правовые документы сервиса SPC | SimPerClick.\n\n"
    "Выберите документ — текст откроется прямо в боте, с постраничной навигацией."
)


def _split_text(text: str, limit: int = PAGE_SIZE) -> list[str]:
    """Split text into logical pages no longer than ``limit`` characters."""
    text = text.strip()
    if len(text) <= limit:
        return [text]
    chunks: list[str] = []
    while text:
        if len(text) <= limit:
            chunks.append(text)
            break
        cut = text.rfind("\n\n", 0, limit)
        if cut < limit // 3:
            cut = text.rfind("\n", 0, limit)
        if cut == -1:
            cut = text.rfind(" ", 0, limit)
        if cut == -1:
            cut = limit
        chunks.append(text[:cut].strip())
        text = text[cut:].strip()
    return chunks


def _document_pages(doc: dict) -> list[str]:
    """Return pages for a document, guaranteeing every page <= PAGE_SIZE.

    Small pages are merged while the result stays within the limit; pages
    that are still too long are split on paragraph boundaries.
    """
    merged: list[str] = []
    buffer = ""
    for page in doc.get("pages", []):
        page = (page or "").strip()
        if not page:
            continue
        for part in _split_text(page, PAGE_SIZE):
            candidate = f"{buffer}\n\n{part}" if buffer else part
            if len(candidate) <= PAGE_SIZE:
                buffer = candidate
            else:
                if buffer:
                    merged.append(buffer)
                buffer = part
    if buffer:
        merged.append(buffer)
    return merged or [""]


@dataclass
class DocView:
    title: str
    page_text: str
    page: int
    pages_count: int

    @property
    def body(self) -> str:
        """Full Telegram message text, guaranteed <= 4096 characters."""
        body = f"{self.title}\n\n{self.page_text}\n\nСтраница {self.page + 1} из {self.pages_count}"
        if len(body) > TELEGRAM_TEXT_LIMIT:
            body = body[: TELEGRAM_TEXT_LIMIT - 1].rstrip() + "…"
        return body


def build_doc_view(doc: dict, page: int) -> DocView:
    pages = _document_pages(doc)
    safe_page = max(0, min(int(page), len(pages) - 1))
    return DocView(
        title=doc.get("title") or doc.get("label") or "Документ",
        page_text=pages[safe_page],
        page=safe_page,
        pages_count=len(pages),
    )


# ---------------------------------------------------------------------------
# Coinso payment storage + helpers
# ---------------------------------------------------------------------------
_SQLITE_MICRO = 10_000  # 1 unit of money = 10 000 micro-units (4 decimal places)


def _to_micro(value: float) -> int:
    return int(round(float(value) * _SQLITE_MICRO))


def _from_micro(value: int | None) -> float:
    return round((int(value or 0)) / _SQLITE_MICRO, 4)


def _db_path() -> Path:
    path = BOT_DB_PATH
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


class _Connection(sqlite3.Connection):
    """sqlite3.Connection that closes itself on ``with`` exit."""

    def __exit__(self, exc_type, exc, tb) -> bool:
        try:
            return super().__exit__(exc_type, exc, tb)
        finally:
            self.close()


def _db_connect() -> sqlite3.Connection:
    conn = sqlite3.connect(str(_db_path()), timeout=20.0, isolation_level=None, factory=_Connection)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA busy_timeout=15000")
    return conn


@asynccontextmanager
async def _db_write():
    """Serialised write transaction (BEGIN IMMEDIATE) — never blocks the loop."""
    conn = await asyncio.to_thread(_db_connect)
    try:
        await asyncio.to_thread(conn.execute, "BEGIN IMMEDIATE")
        try:
            yield conn
        except BaseException:
            await asyncio.to_thread(conn.execute, "ROLLBACK")
            raise
        else:
            await asyncio.to_thread(conn.execute, "COMMIT")
    finally:
        await asyncio.to_thread(conn.close)


def _init_sync(conn: sqlite3.Connection) -> None:
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS users (
            telegram_id INTEGER PRIMARY KEY,
            first_name TEXT NOT NULL DEFAULT 'User',
            username TEXT,
            balance REAL NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL DEFAULT (datetime('now'))
        )
        """
    )
    # New columns on the existing (backend-created) users table.
    user_cols = {row["name"] for row in conn.execute("PRAGMA table_info(users)")}
    if "balance_micro" not in user_cols:
        conn.execute("ALTER TABLE users ADD COLUMN balance_micro INTEGER")
    conn.execute(
        "UPDATE users SET balance_micro = CAST(ROUND(COALESCE(balance, 0) * 10000) AS INTEGER) "
        "WHERE balance_micro IS NULL"
    )
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS coinso_payments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            order_id TEXT NOT NULL UNIQUE,
            invoice_id TEXT,
            transaction_id TEXT,
            telegram_id INTEGER NOT NULL,
            amount_rub REAL NOT NULL,
            credited_usd REAL NOT NULL DEFAULT 0,
            status TEXT NOT NULL DEFAULT 'pending',
            payment_url TEXT,
            description TEXT,
            created_at TEXT NOT NULL DEFAULT (datetime('now')),
            paid_at TEXT
        )
        """
    )
    for column, ddl in (
        ("credited_micro", "INTEGER NOT NULL DEFAULT 0"),
        ("payment_method", "TEXT"),
        ("updated_at", "TEXT"),
        ("test_mode", "INTEGER NOT NULL DEFAULT 0"),
    ):
        cols = {row["name"] for row in conn.execute("PRAGMA table_info(coinso_payments)")}
        if column not in cols:
            conn.execute(f"ALTER TABLE coinso_payments ADD COLUMN {column} {ddl}")
    conn.execute(
        "CREATE UNIQUE INDEX IF NOT EXISTS idx_coinso_payments_invoice "
        "ON coinso_payments(invoice_id) WHERE invoice_id IS NOT NULL"
    )
    conn.execute(
        "CREATE UNIQUE INDEX IF NOT EXISTS idx_coinso_payments_tx "
        "ON coinso_payments(transaction_id) WHERE transaction_id IS NOT NULL"
    )
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS coinso_webhook_events (
            key TEXT PRIMARY KEY,
            received_at TEXT NOT NULL DEFAULT (datetime('now'))
        )
        """
    )


def init_payment_db() -> None:
    """Create payment tables (idempotent) and upgrade existing ones."""
    conn = _db_connect()
    try:
        conn.execute("BEGIN IMMEDIATE")
        try:
            _init_sync(conn)
        except BaseException:
            conn.execute("ROLLBACK")
            raise
        conn.execute("COMMIT")
    finally:
        conn.close()


def _utc_now_naive() -> str:
    """Timestamp in SQLAlchemy DateTime('YYYY-MM-DD HH:MM:SS') format (UTC)."""
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


def ensure_user(telegram_id: int, first_name: str | None = None, username: str | None = None) -> None:
    """Insert/update a user row; safe for empty/default fields."""
    safe_id = int(telegram_id)
    raw_first = (first_name or "").strip()
    if raw_first.lower() == "none":
        raw_first = ""
    raw_username = (username or "").strip() or None
    if raw_username:
        raw_username = raw_username.lstrip("@")[:255] or None
    conn = _db_connect()
    try:
        conn.execute("BEGIN IMMEDIATE")
        _init_sync(conn)
        row = conn.execute(
            "SELECT telegram_id, first_name FROM users WHERE telegram_id = ?", (safe_id,)
        ).fetchone()
        if row is None:
            conn.execute(
                "INSERT INTO users (telegram_id, first_name, username, balance, balance_micro, created_at) "
                "VALUES (?, ?, ?, 0, 0, ?)",
                (safe_id, raw_first[:255] or "User", raw_username, _utc_now_naive()),
            )
        else:
            # Never overwrite a real name with the default placeholder.
            new_name = raw_first[:255] or (row["first_name"] or "User")
            conn.execute(
                "UPDATE users SET first_name = ?, username = ? WHERE telegram_id = ?",
                (new_name, raw_username, safe_id),
            )
        conn.execute("COMMIT")
    except BaseException:
        try:
            conn.execute("ROLLBACK")
        except sqlite3.Error:
            pass
        raise
    finally:
        conn.close()


def get_user_balance(telegram_id: int) -> float:
    conn = _db_connect()
    try:
        _init_sync(conn)
        row = conn.execute(
            "SELECT balance FROM users WHERE telegram_id = ?", (int(telegram_id),)
        ).fetchone()
        return _from_micro(_to_micro(row["balance"])) if row else 0.0
    finally:
        conn.close()


def _credit_balance(conn: sqlite3.Connection, telegram_id: int, usd: float) -> float:
    """Credit the user's balance inside an open write transaction."""
    delta = _to_micro(usd)
    if delta < 0:
        raise ValueError("negative credit")
    row = conn.execute(
        "SELECT balance FROM users WHERE telegram_id = ?", (int(telegram_id),)
    ).fetchone()
    if row is None:
        new_micro = delta
        conn.execute(
            "INSERT INTO users (telegram_id, first_name, username, balance, balance_micro, created_at) "
            "VALUES (?, 'User', NULL, ?, ?, ?)",
            (int(telegram_id), _from_micro(new_micro), new_micro, _utc_now_naive()),
        )
    else:
        # Older API releases only updated balance on purchases and refunds.
        # Start from the amount visible to the user and repair its integer mirror.
        new_micro = _to_micro(row["balance"]) + delta
        conn.execute(
            "UPDATE users SET balance_micro = ?, balance = ? WHERE telegram_id = ?",
            (new_micro, _from_micro(new_micro), int(telegram_id)),
        )
    return _from_micro(new_micro)


def rub_to_usd(amount_rub: float) -> float:
    return round(float(amount_rub) / RUB_PER_USD, 4)


def record_payment_created(
    order_id: str,
    telegram_id: int,
    amount_rub: float,
    payment_url: str,
    description: str,
    test_mode: bool = False,
) -> None:
    conn = _db_connect()
    try:
        conn.execute("BEGIN IMMEDIATE")
        _init_sync(conn)
        conn.execute(
            "INSERT INTO coinso_payments "
            "(order_id, telegram_id, amount_rub, status, payment_url, description, test_mode) "
            "VALUES (?, ?, ?, 'pending', ?, ?, ?)",
            (order_id, int(telegram_id), float(amount_rub), payment_url, description, 1 if test_mode else 0),
        )
        conn.execute("COMMIT")
    except BaseException:
        conn.execute("ROLLBACK")
        raise
    finally:
        conn.close()


def update_payment_invoice(order_id: str, invoice_id: str | None, test_mode: bool | None = None) -> None:
    if not invoice_id:
        return
    conn = _db_connect()
    try:
        conn.execute("BEGIN IMMEDIATE")
        conn.execute(
            "UPDATE coinso_payments SET invoice_id = ?, test_mode = CASE WHEN ? = 1 THEN 1 ELSE test_mode END "
            "WHERE order_id = ?",
            (invoice_id, 1 if test_mode else 0, order_id),
        )
        conn.execute("UPDATE coinso_payments SET updated_at = datetime('now') WHERE order_id = ?", (order_id,))
        conn.execute("COMMIT")
    except BaseException:
        conn.execute("ROLLBACK")
        raise
    finally:
        conn.close()


def get_payment_by_order(order_id: str) -> dict[str, Any] | None:
    conn = _db_connect()
    try:
        _init_sync(conn)
        row = conn.execute(
            "SELECT * FROM coinso_payments WHERE order_id = ?", (order_id,)
        ).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def mark_payment_failed(order_id: str) -> None:
    conn = _db_connect()
    try:
        conn.execute("BEGIN IMMEDIATE")
        conn.execute(
            "UPDATE coinso_payments SET status = 'failed', updated_at = datetime('now') "
            "WHERE order_id = ? AND status = 'pending'",
            (order_id,),
        )
        conn.execute("COMMIT")
    except BaseException:
        conn.execute("ROLLBACK")
        raise
    finally:
        conn.close()


@dataclass
class PaymentApplyResult:
    ok: bool
    duplicate: bool = False
    credited_usd: float = 0.0
    new_balance: float | None = None
    telegram_id: int | None = None
    amount_rub: float = 0.0
    invoice_id: str | None = None
    order_id: str | None = None
    reason: str = ""


def _event_key(payload: dict[str, Any]) -> str | None:
    event = str(payload.get("event") or "").strip()
    invoice_id = str(payload.get("invoice_id") or "").strip()
    transaction_id = payload.get("transaction_id")
    tx = str(transaction_id).strip() if transaction_id is not None else ""
    custom = str(payload.get("custom") or "").strip()
    if tx:
        return f"{tx}:{event or 'event'}"
    if invoice_id:
        return f"{invoice_id}:{event or 'event'}"
    if custom:
        return f"{custom}:{event or 'event'}"
    return None


def apply_coinso_payment(
    payload: dict[str, Any],
    *,
    event_key: str | None = None,
    status_override: str | None = None,
) -> PaymentApplyResult:
    """Idempotently credit a confirmed Coinso payment to the user's balance.

    Runs inside one ``BEGIN IMMEDIATE`` transaction, so a retry that arrives
    concurrently sees the row already marked ``paid`` and never credits twice.

    ``status_override`` is the status confirmed by Coinso
    (``GET /payment/status`` -> ``paid``); when omitted the webhook event name
    is used.  ``ok=False, duplicate=True`` means the delivery was already
    processed — the caller must still answer Coinso with HTTP 200.
    """
    event = str(payload.get("event") or "").strip()
    invoice_id = str(payload.get("invoice_id") or "").strip()
    transaction_id = payload.get("transaction_id")
    tx_str = str(transaction_id).strip() if transaction_id is not None else ""
    order_id = str(payload.get("custom") or "").strip()
    try:
        amount = float(payload.get("amount") or 0)
    except (TypeError, ValueError):
        amount = 0.0

    success = status_override == "paid" or (status_override is None and (not event or event == "payment.success"))
    # Hard guard: a test-mode payment must never credit real balance.
    if success and payload.get("test_mode") is True:
        logger.info("Coinso test payment ignored (test_mode=true): order=%r invoice=%r", order_id, invoice_id)
        return PaymentApplyResult(ok=False, telegram_id=None, invoice_id=invoice_id, order_id=order_id, reason="test_mode")
    key = event_key or _event_key(payload)

    conn = _db_connect()
    try:
        conn.execute("BEGIN IMMEDIATE")
        try:
            _init_sync(conn)
            row = None
            if order_id:
                row = conn.execute(
                    "SELECT * FROM coinso_payments WHERE order_id = ?", (order_id,)
                ).fetchone()
            if row is None and invoice_id:
                row = conn.execute(
                    "SELECT * FROM coinso_payments WHERE invoice_id = ?", (invoice_id,)
                ).fetchone()
            if row is None and tx_str:
                row = conn.execute(
                    "SELECT * FROM coinso_payments WHERE transaction_id = ?", (tx_str,)
                ).fetchone()

            if row is None:
                conn.execute("ROLLBACK")
                logger.warning(
                    "Coinso webhook for unknown payment: custom=%r invoice=%r txn=%r",
                    order_id, invoice_id, tx_str,
                )
                return PaymentApplyResult(ok=False, reason="payment not found")

            if not success:
                if row["status"] == "pending":
                    conn.execute(
                        "UPDATE coinso_payments SET status = 'failed', updated_at = datetime('now') "
                        "WHERE order_id = ?",
                        (row["order_id"],),
                    )
                conn.execute("COMMIT")
                return PaymentApplyResult(
                    ok=False,
                    telegram_id=int(row["telegram_id"]),
                    invoice_id=row["invoice_id"],
                    order_id=row["order_id"],
                    reason=f"non-success event {event}",
                )

            if row["status"] == "paid":
                conn.execute("ROLLBACK")
                return PaymentApplyResult(
                    ok=False,
                    duplicate=True,
                    telegram_id=int(row["telegram_id"]),
                    amount_rub=float(row["amount_rub"]),
                    invoice_id=row["invoice_id"],
                    order_id=row["order_id"],
                    reason="already paid",
                )

            if key:
                exists = conn.execute(
                    "SELECT 1 FROM coinso_webhook_events WHERE key = ?", (key,)
                ).fetchone()
                if exists:
                    if row["status"] != "paid":
                        conn.execute(
                            "UPDATE coinso_payments SET status = 'paid', paid_at = COALESCE(paid_at, datetime('now')), "
                            "transaction_id = COALESCE(transaction_id, ?), invoice_id = COALESCE(invoice_id, ?) "
                            "WHERE order_id = ? AND status != 'paid'",
                            (tx_str or None, invoice_id or None, row["order_id"]),
                        )
                    conn.execute("COMMIT")
                    return PaymentApplyResult(
                        ok=False,
                        duplicate=True,
                        telegram_id=int(row["telegram_id"]),
                        invoice_id=row["invoice_id"],
                        order_id=row["order_id"],
                        reason="event already processed",
                    )

            telegram_id = int(row["telegram_id"])
            expected_rub = float(row["amount_rub"])
            raw_amount = amount
            # Trust the invoice amount when Coinso reports only a zero value.
            if raw_amount <= 0:
                raw_amount = expected_rub
            credited_usd = rub_to_usd(expected_rub)
            delta_micro = _to_micro(credited_usd)
            if delta_micro <= 0:
                conn.execute("ROLLBACK")
                return PaymentApplyResult(
                    ok=False,
                    telegram_id=int(row["telegram_id"]),
                    invoice_id=row["invoice_id"],
                    order_id=row["order_id"],
                    reason="zero amount",
                )

            # Atomic claim: only the writer that moves the row out of
            # 'pending' may credit the balance. BEGIN IMMEDIATE + this guarded
            # UPDATE guarantee that concurrent retries never credit twice.
            cur = conn.execute(
                "UPDATE coinso_payments SET status = 'paid', transaction_id = ?, "
                "invoice_id = COALESCE(invoice_id, ?), payment_method = COALESCE(payment_method, ?), "
                "credited_usd = ?, credited_micro = ?, paid_at = datetime('now'), "
                "updated_at = datetime('now') "
                "WHERE order_id = ? AND status = 'pending'",
                (
                    tx_str or None,
                    invoice_id or None,
                    payload.get("payment_method"),
                    credited_usd,
                    delta_micro,
                    row["order_id"],
                ),
            )
            if cur.rowcount != 1:  # defensive: another writer won the race
                conn.execute("ROLLBACK")
                return PaymentApplyResult(
                    ok=False,
                    duplicate=True,
                    telegram_id=telegram_id,
                    invoice_id=row["invoice_id"],
                    order_id=row["order_id"],
                    reason="race lost",
                )
            new_balance = _credit_balance(conn, telegram_id, credited_usd)
            if key:
                conn.execute("INSERT INTO coinso_webhook_events (key) VALUES (?)", (key,))
            conn.execute("COMMIT")
            return PaymentApplyResult(
                ok=True,
                credited_usd=credited_usd,
                new_balance=new_balance,
                telegram_id=telegram_id,
                amount_rub=expected_rub,
                invoice_id=invoice_id or row["invoice_id"],
                order_id=row["order_id"],
            )
        except BaseException:
            try:
                conn.execute("ROLLBACK")
            except sqlite3.Error:
                pass
            raise
    finally:
        conn.close()


async def notify_user_topup(result: PaymentApplyResult) -> None:
    if not result.ok or not result.telegram_id:
        return
    text = "✅ Платёж получен! Баланс пополнен.\n\n"
    text += f"Сумма: {result.amount_rub:g} ₽\n"
    text += f"Зачислено: ${result.credited_usd:.4f}\n"
    if result.new_balance is not None:
        text += f"Баланс: ${result.new_balance:.4f}"
    try:
        await bot.send_message(result.telegram_id, text)
    except Exception as exc:  # noqa: BLE001
        logger.warning("topup notification failed: %s", exc)


# ---------------------------------------------------------------------------
# Coinso API client
# ---------------------------------------------------------------------------
def coinso_setup_missing() -> list[str]:
    missing = []
    if not COINSO_PROJECT_ID:
        missing.append("COINSO_PROJECT_ID")
    if not COINSO_SECRET_KEY:
        missing.append("COINSO_SECRET_KEY")
    return missing


def _build_coinso_create_request(
    telegram_id: int,
    amount_rub: float,
    *,
    username: str | None = None,
    description: str | None = None,
    client_ip: str | None = None,
    user_agent: str | None = None,
    accept_language: str | None = None,
) -> tuple[str, dict[str, str], dict[str, Any]]:
    """Build the Coinso POST /payment/create request (headers + JSON body)."""
    if coinso_setup_missing():
        raise RuntimeError("Coinso is not configured: " + ", ".join(coinso_setup_missing()))
    project_id: Any = COINSO_PROJECT_ID
    if str(COINSO_PROJECT_ID).isdigit():
        project_id = int(COINSO_PROJECT_ID)
    order_id = f"order-{uuid.uuid4().hex[:16]}-user-{telegram_id}"
    desc = description or f"Пополнение баланса SPC | SimPerClick на {amount_rub:g} ₽"
    body: dict[str, Any] = {
        "project_id": project_id,
        "amount": round(float(amount_rub), 2),
        "amount_currency": COINSO_CURRENCY,
        "description": desc[:255],
        "custom": order_id,
        "client_telegram_id": str(telegram_id),
        "client_user_id": f"tg:{int(telegram_id)}",
    }
    if username:
        body["client_telegram_username"] = f"@{username.lstrip('@')}"
    if client_ip:
        body["client_ip"] = client_ip
    if user_agent:
        body["client_user_agent"] = user_agent[:400]
    if accept_language:
        body["client_language"] = accept_language[:100]
    headers = {
        "Authorization": f"Bearer {COINSO_SECRET_KEY}",
        "Content-Type": "application/json",
        "Accept": "application/json",
    }
    return order_id, headers, body


async def coinso_create_payment(
    telegram_id: int,
    amount_rub: float,
    *,
    username: str | None = None,
    description: str | None = None,
    client_ip: str | None = None,
    user_agent: str | None = None,
    accept_language: str | None = None,
) -> dict[str, Any]:
    """Create a Coinso invoice. Requires COINSO_PROJECT_ID + COINSO_SECRET_KEY."""
    order_id, headers, body = _build_coinso_create_request(
        telegram_id,
        amount_rub,
        username=username,
        description=description,
        client_ip=client_ip,
        user_agent=user_agent,
        accept_language=accept_language,
    )
    payload = json.dumps(body, ensure_ascii=False).encode("utf-8")
    timeout = ClientTimeout(total=45)  # Coinso h2h/SBP may take up to ~30 s
    try:
        async with ClientSession(timeout=timeout) as session:
            async with session.post(
                f"{COINSO_API_URL}/payment/create", data=payload, headers=headers
            ) as response:
                try:
                    data = await response.json(content_type=None)
                except ValueError:
                    data = {}
                if not isinstance(data, dict):
                    data = {}
                if response.status != 200 or data.get("success") is not True:
                    error = (
                        data.get("message")
                        or data.get("error_description")
                        or data.get("error_description_en")
                        or data.get("error_code")
                        or f"HTTP {response.status}"
                    )
                    raise RuntimeError(f"Coinso: {error}")
                data["_order_id"] = order_id
                return data
    except RuntimeError:
        raise
    except asyncio.TimeoutError as exc:
        raise RuntimeError("Coinso: превышено время ожидания ответа") from exc
    except Exception as exc:  # noqa: BLE001
        raise RuntimeError(f"Coinso: нет соединения с платёжным сервисом ({exc})") from exc


async def coinso_get_status(invoice_id: str) -> dict[str, Any]:
    """GET /payment/status?uuid=<invoice_id> — authoritative invoice status."""
    if not invoice_id:
        raise RuntimeError("Coinso: пустой invoice_id")
    timeout = ClientTimeout(total=COINSO_CONFIRM_TIMEOUT)
    url = f"{COINSO_API_URL}/payment/status"
    try:
        async with ClientSession(timeout=timeout) as session:
            async with session.get(url, params={"uuid": invoice_id}) as response:
                try:
                    data = await response.json(content_type=None)
                except ValueError:
                    data = {}
                if response.status != 200 or not isinstance(data, dict) or data.get("success") is not True:
                    message = data.get("message") if isinstance(data, dict) else ""
                    raise RuntimeError(f"Coinso status HTTP {response.status}: {message or 'invalid response'}")
                return data
    except RuntimeError:
        raise
    except asyncio.TimeoutError as exc:
        raise RuntimeError("Coinso status: timeout") from exc
    except Exception as exc:  # noqa: BLE001
        raise RuntimeError(f"Coinso status: {exc}") from exc


async def confirm_payment_with_coinso(payload: dict[str, Any]) -> bool | None:
    """Ask Coinso whether the invoice is really paid.

    Returns True (paid, live), False (not paid / failed / test mode) or None
    when Coinso could not be reached (the caller may then trust the signed
    webhook as a fallback).
    """
    invoice_id = str(payload.get("invoice_id") or "").strip()
    if not invoice_id:
        return None
    try:
        status = await coinso_get_status(invoice_id)
    except RuntimeError as exc:
        logger.warning("Coinso status check failed for %s: %s", invoice_id, exc)
        return None
    if str(status.get("status") or "").lower() != "paid":
        return False
    if status.get("test_mode") is True:
        return False
    return True


def _verify_miniapp_init_data(request: web.Request) -> dict[str, Any] | None:
    """Validate Telegram WebApp initData from the request headers.

    Accepts ``X-Telegram-Init-Data: <raw initData>`` or
    ``Authorization: tma <raw initData>``; the HMAC-SHA256 signature is checked
    against BOT_TOKEN. Returns the verified Telegram user dict or None.
    (Mirrors backend/app/initdata.py so the standalone aiohttp server enforces
    the same rule as the FastAPI deployment.)
    """
    raw = (request.headers.get("X-Telegram-Init-Data") or "").strip()
    if not raw:
        auth = (request.headers.get("Authorization") or "").strip()
        scheme, _, value = auth.partition(" ")
        if scheme.lower() == "tma" and value.strip():
            raw = value.strip()
    if not raw or not BOT_TOKEN:
        return None
    try:
        from urllib.parse import parse_qsl  # noqa: PLC0415

        pairs = parse_qsl(raw, keep_blank_values=True, strict_parsing=True)
    except ValueError:
        return None
    data: dict[str, str] = {}
    for key, value in pairs:
        if key in data:  # duplicated key -> forged / malformed
            return None
        data[key] = value
    received_hash = data.pop("hash", "")
    if not received_hash:
        return None
    check_string = "\n".join(f"{k}={data[k]}" for k in sorted(data))
    secret = hmac.new(b"WebAppData", BOT_TOKEN.encode("utf-8"), hashlib.sha256).digest()
    expected = hmac.new(secret, check_string.encode("utf-8"), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected, received_hash.lower()):
        return None
    try:
        auth_date = int(data.get("auth_date", ""))
    except ValueError:
        return None
    now_ts = int(datetime.now(timezone.utc).timestamp())
    if auth_date <= 0 or auth_date > now_ts + 300 or now_ts - auth_date > 24 * 60 * 60:
        return None
    try:
        user = json.loads(data.get("user", ""))
    except (TypeError, ValueError):
        return None
    if not isinstance(user, dict) or not isinstance(user.get("id"), int):
        return None
    return user


def _extract_create_payload(body: dict[str, Any]) -> tuple[int, float, str | None, str | None]:
    """Accept both API-style (telegram_id/amount_rub/username) and Coinso-style fields."""
    raw_telegram = body.get("telegram_id")
    if raw_telegram is None:
        raw_telegram = body.get("client_telegram_id")
    if raw_telegram is None:
        raise ValueError("telegram_id is required")
    telegram_id = int(raw_telegram)
    if telegram_id <= 0:
        raise ValueError("telegram_id must be positive")

    raw_amount = body.get("amount_rub")
    if raw_amount is None:
        raw_amount = body.get("amount")
    if raw_amount is None:
        raise ValueError("amount is required")
    amount_rub = float(raw_amount)
    if not math.isfinite(amount_rub) or amount_rub <= 0:
        raise ValueError("Некорректная сумма")

    username = None
    raw_username = body.get("username") or body.get("client_telegram_username")
    if isinstance(raw_username, str) and raw_username.strip():
        username = raw_username.strip().lstrip("@")[:64]

    description = body.get("description")
    if isinstance(description, str):
        description = description.strip()[:255] or None
    return telegram_id, amount_rub, username, description


def _validate_topup_amount(amount_rub: float) -> str | None:
    """Return a Russian error message for an amount outside the limits."""
    if not math.isfinite(amount_rub) or amount_rub <= 0:
        return "Укажите корректную сумму пополнения"
    if amount_rub < MIN_TOPUP_RUB:
        return f"Минимальная сумма пополнения — {MIN_TOPUP_RUB:g} ₽"
    if amount_rub > MAX_TOPUP_RUB:
        return f"Максимальная сумма одного платежа — {MAX_TOPUP_RUB:g} ₽"
    return None


async def _handle_coinso_create(request: web.Request) -> web.Response:
    """POST /api/payment/coinso/create -> creates invoice and returns payment_url.

    Mini App endpoint: requires a valid Telegram WebApp initData signature
    (X-Telegram-Init-Data header). The payer identity is taken from the
    verified initData, never from the request body.
    """
    tg_user = _verify_miniapp_init_data(request)
    if tg_user is None:
        return web.json_response(
            {"ok": False, "detail": "Требуется авторизация Telegram (initData)"}, status=401
        )
    try:
        telegram_id = int(tg_user["id"])
    except (KeyError, TypeError, ValueError):
        return web.json_response({"ok": False, "detail": "Требуется авторизация Telegram (initData)"}, status=401)
    if telegram_id <= 0:
        return web.json_response({"ok": False, "detail": "Требуется авторизация Telegram (initData)"}, status=401)

    try:
        body = await request.json()
    except Exception:  # noqa: BLE001
        return web.json_response({"ok": False, "detail": "Некорректный JSON"}, status=400)
    if not isinstance(body, dict):
        return web.json_response({"ok": False, "detail": "Ожидается JSON-объект"}, status=400)

    raw_amount = body.get("amount_rub")
    if raw_amount is None:
        raw_amount = body.get("amount")
    if raw_amount is None:
        return web.json_response(
            {"ok": False, "detail": "Укажите корректную сумму amount_rub"}, status=400
        )
    try:
        amount_rub = float(raw_amount)
    except (TypeError, ValueError):
        return web.json_response(
            {"ok": False, "detail": "Укажите корректную сумму amount_rub"}, status=400
        )

    username = tg_user.get("username")
    if not isinstance(username, str) or not username.strip():
        username = None
    else:
        username = username.strip().lstrip("@")[:64]
    description = body.get("description")
    if isinstance(description, str):
        description = description.strip()[:255] or None
    else:
        description = None

    amount_error = _validate_topup_amount(amount_rub)
    if amount_error:
        return web.json_response({"ok": False, "detail": amount_error}, status=400)

    missing = coinso_setup_missing()
    if missing:
        # No stub/demo top-ups: report the misconfiguration honestly.
        logger.error("Coinso top-up requested but not configured: %s", ", ".join(missing))
        return web.json_response(
            {
                "ok": False,
                "configured": False,
                "detail": "Онлайн-оплата временно недоступна. Напишите в поддержку.",
                "support_url": SUPPORT_URL,
                "support_username": SUPPORT_USERNAME,
            },
            status=503,
        )

    await asyncio.to_thread(ensure_user, telegram_id, None, username)
    desc = description or f"Пополнение баланса SPC | SimPerClick на {amount_rub:g} ₽"
    client_ip = request.headers.get("X-Real-IP") or request.headers.get("X-Forwarded-For") or request.remote
    if client_ip and "," in client_ip:
        client_ip = client_ip.split(",")[0].strip()
    try:
        data = await coinso_create_payment(
            telegram_id,
            amount_rub,
            username=username,
            description=desc,
            client_ip=client_ip,
            user_agent=request.headers.get("User-Agent"),
            accept_language=request.headers.get("Accept-Language"),
        )
    except Exception as exc:  # noqa: BLE001
        logger.warning("Coinso create failed: %s", exc)
        return web.json_response({"ok": False, "detail": f"Не удалось создать платёж: {exc}"}, status=502)

    order_id = data.get("_order_id") or ""
    payment_url = data.get("payment_url") or data.get("nspk_link") or data.get("stars_link") or ""
    if not order_id or not data.get("invoice_id"):
        logger.error("Coinso create returned no invoice: %s", sorted(data.keys()))
        return web.json_response({"ok": False, "detail": "Платёжный сервис вернул некорректный ответ"}, status=502)
    is_test_invoice = data.get("test_mode") is True
    await asyncio.to_thread(
        record_payment_created, order_id, telegram_id, amount_rub, payment_url, desc, is_test_invoice
    )
    await asyncio.to_thread(update_payment_invoice, order_id, data.get("invoice_id"), is_test_invoice)
    logger.info(
        "Coinso payment created: order=%s invoice=%s test_mode=%s",
        order_id, data.get("invoice_id"), is_test_invoice,
    )
    return web.json_response(
        {
            "ok": True,
            "order_id": order_id,
            "invoice_id": data.get("invoice_id"),
            "payment_url": payment_url,
            "amount_rub": amount_rub,
            "amount_usd": rub_to_usd(amount_rub),
        }
    )


async def _handle_coinso_status(request: web.Request) -> web.Response:
    """GET /api/payment/coinso/status?order_id=... -> current invoice state.

    Mini App endpoint: requires a valid Telegram WebApp initData signature and
    only returns invoices owned by the verified Telegram user.
    """
    tg_user = _verify_miniapp_init_data(request)
    if tg_user is None:
        return web.json_response(
            {"ok": False, "detail": "Требуется авторизация Telegram (initData)"}, status=401
        )
    try:
        caller_id = int(tg_user["id"])
    except (KeyError, TypeError, ValueError):
        return web.json_response(
            {"ok": False, "detail": "Требуется авторизация Telegram (initData)"}, status=401
        )
    order_id = (request.query.get("order_id") or "").strip()
    if not order_id:
        return web.json_response({"ok": False, "detail": "Укажите order_id"}, status=400)
    row = await asyncio.to_thread(get_payment_by_order, order_id)
    if row is None:
        return web.json_response({"ok": False, "detail": "Заказ не найден"}, status=404)
    if int(row["telegram_id"]) != caller_id:
        return web.json_response({"ok": False, "detail": "Доступ запрещён"}, status=403)
    remote_status = None
    if row["status"] != "paid" and row.get("invoice_id") and not coinso_setup_missing():
        try:
            remote = await coinso_get_status(row["invoice_id"])
            remote_status = remote.get("status")
            if str(remote_status).lower() == "paid":
                state = await check_topup_order(order_id)
                row = await asyncio.to_thread(get_payment_by_order, order_id) or row
                if state == "paid":
                    return web.json_response(
                        {
                            "ok": True,
                            "order_id": row["order_id"],
                            "invoice_id": row["invoice_id"],
                            "status": row["status"],
                            "amount_rub": row["amount_rub"],
                            "credited_usd": row["credited_usd"],
                            "payment_url": row["payment_url"],
                            "remote_status": remote_status,
                        }
                    )
        except Exception as exc:  # noqa: BLE001
            logger.warning("coinso status proxy failed: %s", exc)
    return web.json_response(
        {
            "ok": True,
            "order_id": row["order_id"],
            "invoice_id": row["invoice_id"],
            "status": row["status"],
            "amount_rub": row["amount_rub"],
            "credited_usd": row["credited_usd"],
            "payment_url": row["payment_url"],
            "remote_status": remote_status,
        }
    )


def _verify_coinso_signature(raw_body: bytes, signature: str) -> bool:
    """HMAC-SHA256(raw body, COINSO_SECRET_KEY) — per Coinso docs (X-Signature)."""
    if not COINSO_SECRET_KEY or not signature:
        return False
    expected = hmac.new(COINSO_SECRET_KEY.encode("utf-8"), raw_body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected.lower(), signature.strip().lower().removeprefix("sha256="))


async def _handle_coinso_webhook(request: web.Request) -> web.Response:
    """POST /webhook/coinso (+ /api/webhook/coinso) — verifies HMAC and credits balance."""
    raw_body = await request.read()
    if len(raw_body) > COINSO_WEBHOOK_MAX_BODY:
        return web.Response(text="payload too large", status=413)
    signature = (
        request.headers.get("X-Signature")
        or request.headers.get("X-Webhook-Signature")
        or ""
    )
    if not _verify_coinso_signature(raw_body, signature):
        logger.warning("Coinso webhook: invalid signature")
        return web.Response(text="invalid signature", status=401)
    try:
        payload = json.loads(raw_body.decode("utf-8") or "{}")
    except (UnicodeDecodeError, ValueError):
        return web.Response(text="invalid json", status=400)
    if not isinstance(payload, dict):
        return web.Response(text="invalid payload", status=400)

    event = str(payload.get("event") or "").strip()
    invoice_id = str(payload.get("invoice_id") or "").strip()
    transaction_id = payload.get("transaction_id")
    tx_str = str(transaction_id).strip() if transaction_id is not None else ""
    custom = str(payload.get("custom") or "").strip()

    if event != "payment.success" and event != "payment.failed" and event:
        return web.json_response({"ok": True, "ignored": True, "reason": "unsupported event"})

    if event == "payment.success" or not event:
        if payload.get("test_mode") is True:
            logger.info("Coinso webhook: test payment ignored invoice=%s", invoice_id)
            return web.json_response({"ok": True, "ignored": True, "reason": "test_mode"})
        # Coinso docs: the webhook may not arrive or arrive more than once;
        # confirm the payment through GET /payment/status before releasing
        # goods. The balance is credited ONLY when the Coinso API confirms
        # status == "paid" and test_mode is not true.
        confirmed = await confirm_payment_with_coinso(payload)
        if confirmed is not True:
            logger.warning(
                "Coinso webhook payment.success is not confirmed by /payment/status "
                "(invoice=%s, confirmed=%r) — balance NOT credited",
                invoice_id, confirmed,
            )
            # 200 OK so Coinso does not hammer us with retries; the status
            # endpoint / "Проверить оплату" will reconcile later if needed.
            return web.json_response(
                {"ok": True, "ignored": True, "reason": "not confirmed" if confirmed is False else "status unavailable"}
            )

    event_key = _event_key(payload) or None
    try:
        result = await asyncio.to_thread(
            apply_coinso_payment,
            payload,
            event_key=event_key,
            status_override="paid" if (event == "payment.success" or not event) else "failed",
        )
    except Exception as exc:  # noqa: BLE001
        logger.exception("Coinso webhook processing failed: %s", exc)
        return web.Response(text="processing error", status=500)

    if result.duplicate:
        return web.json_response({"ok": True, "duplicate": True})
    if not result.ok:
        if event and event != "payment.success":
            return web.json_response({"ok": True, "ignored": True})
        # Unknown order: acknowledge so Coinso stops retrying.
        logger.warning("Coinso webhook ignored: %s", result.reason)
        return web.json_response({"ok": True, "ignored": True})

    asyncio.create_task(notify_user_topup(result))
    logger.info(
        "Coinso payment paid: order=%s invoice=%s txn=%s user=%s credited=$%.4f",
        result.order_id, invoice_id, tx_str, result.telegram_id, result.credited_usd,
    )
    return web.json_response({"ok": True})


# ---------------------------------------------------------------------------
# Telegram bot setup
# ---------------------------------------------------------------------------
bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()


def _normalize_support_username() -> str:
    return SUPPORT_USERNAME.strip().lstrip("@")


def main_menu_keyboard() -> InlineKeyboardMarkup:
    # model_construct guarantees icon_custom_emoji_id / style are kept in the
    # serialized JSON even when the installed aiogram schema does not declare them.
    cabinet_button = InlineKeyboardButton.model_construct(
        text="Кабинет",
        web_app=WebAppInfo(url=WEBAPP_URL),
        icon_custom_emoji_id="5465213874045199656",
        style="primary",
    )
    # Пополнение баланса живёт только в Mini App (кнопка в кабинете/профиле):
    # отдельной кнопки/команды «Пополнить баланс» в меню бота намеренно нет.
    support_button = InlineKeyboardButton(
        text="Поддержка",
        callback_data="menu:support",
    )
    channel_button = InlineKeyboardButton(
        text="Наш канал",
        url=CHANNEL_URL,
    )
    documents_button = InlineKeyboardButton(
        text="Документы",
        callback_data="menu:docs",
    )
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [cabinet_button],
            [support_button, channel_button],
            [documents_button],
        ]
    )


def support_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text=f"Написать в поддержку (@{_normalize_support_username()})",
                    url=SUPPORT_URL,
                )
            ],
            [InlineKeyboardButton(text=BACK_TO_MENU_LABEL, callback_data="menu:main")],
        ]
    )


SUPPORT_MESSAGE_TEXT = (
    "Служба поддержки SPC | SimPerClick.\n\n"
    f"График работы: {SUPPORT_HOURS}.\n"
    f"Контакт: @{_normalize_support_username()}.\n\n"
    "Опишите проблему и укажите Telegram ID или номер заказа — мы поможем."
)


def documents_keyboard() -> InlineKeyboardMarkup:
    rows = [
        [InlineKeyboardButton(text=doc["label"], callback_data=f"doc:{doc['key']}:0")]
        for doc in DOCUMENTS
    ]
    rows.append([InlineKeyboardButton(text=BACK_TO_MENU_LABEL, callback_data="menu:main")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def doc_page_keyboard(doc: dict, page: int, pages: list[str] | int) -> InlineKeyboardMarkup:
    pages_count = pages if isinstance(pages, int) else len(pages)
    nav: list[InlineKeyboardButton] = []
    if page > 0:
        nav.append(
            InlineKeyboardButton(text="← Назад", callback_data=f"doc:{doc['key']}:{page - 1}")
        )
    if page < pages_count - 1:
        nav.append(
            InlineKeyboardButton(text="Вперёд →", callback_data=f"doc:{doc['key']}:{page + 1}")
        )
    rows: list[list[InlineKeyboardButton]] = []
    if nav:
        rows.append(nav)
    rows.append([InlineKeyboardButton(text="← К документам", callback_data="menu:docs")])
    rows.append([InlineKeyboardButton(text=BACK_TO_MENU_LABEL, callback_data="menu:main")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def doc_text(doc: dict, page: int, pages: list[str] | int) -> str:
    if isinstance(pages, int):
        view = build_doc_view(doc, page)
    else:
        safe_page = max(0, min(page, len(pages) - 1))
        view = DocView(
            title=doc["title"],
            page_text=pages[safe_page],
            page=safe_page,
            pages_count=len(pages),
        )
    return view.body


TOPUP_PRESET_AMOUNTS = (100, 300, 500, 1000, 2500)
# telegram_id -> chat_id/message_id of a refund/confirmation screen (safe edits)
_TOPUP_MESSAGE: dict[int, tuple[int, int]] = {}


TOPUP_IN_CABINET_TEXT = (
    "💳 Пополнение баланса происходит в личном кабинете (Mini App).\n\n"
    "Откройте кабинет, нажмите «Пополнить» — выберите сумму, оплатите через Coinso, "
    "баланс пополнится автоматически.\n\n"
    f"Сумма пополнения от {MIN_TOPUP_RUB:g} до {MAX_TOPUP_RUB:g} ₽, "
    f"курс зачисления: 1 USD = {RUB_PER_USD:g} ₽."
)


def cabinet_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="Открыть кабинет",
                    web_app=WebAppInfo(url=WEBAPP_URL),
                )
            ],
            [InlineKeyboardButton(text=BACK_TO_MENU_LABEL, callback_data="menu:main")],
        ]
    )


def topup_keyboard() -> InlineKeyboardMarkup:
    """Kept for backward compatibility; top-up is only available in the Mini App."""
    return cabinet_keyboard()


def topup_pay_keyboard(order_id: str, payment_url: str) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = []
    if payment_url:
        rows.append([InlineKeyboardButton(text="Оплатить", url=payment_url)])
    rows.append(
        [InlineKeyboardButton(text="Проверить оплату", callback_data=f"topup:check:{order_id}")]
    )
    rows.append([InlineKeyboardButton(text=BACK_TO_MENU_LABEL, callback_data="menu:main")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


async def _show_topup_screen(bot_obj, user_id: int, text: str, markup: InlineKeyboardMarkup) -> None:
    """Edit the confirmation screen message in place, or send a new one."""
    ref = _TOPUP_MESSAGE.get(user_id)
    if ref is not None:
        try:
            await bot_obj.edit_message_text(
                chat_id=ref[0], message_id=ref[1], text=text, reply_markup=markup
            )
            return
        except Exception:  # noqa: BLE001
            _TOPUP_MESSAGE.pop(user_id, None)
    sent = await bot_obj.send_message(user_id, text, reply_markup=markup)
    try:
        _TOPUP_MESSAGE[user_id] = (int(sent.chat.id), int(sent.message_id))
    except Exception:  # noqa: BLE001
        pass


async def check_topup_order(order_id: str) -> str:
    """Reconcile one invoice through Coinso GET /payment/status.

    Returns one of: "paid", "pending", "failed", "not_found", "unavailable".
    """
    row = await asyncio.to_thread(get_payment_by_order, order_id)
    if row is None:
        return "not_found"
    if row["status"] == "paid":
        return "paid"
    invoice_id = row.get("invoice_id")
    if not invoice_id:
        return "unavailable"
    try:
        remote = await coinso_get_status(invoice_id)
    except Exception as exc:  # noqa: BLE001
        logger.warning("coinso status check failed for %s: %s", invoice_id, exc)
        return "unavailable"
    status = str(remote.get("status") or "").lower()
    if status == "paid":
        if remote.get("test_mode") is True or row.get("test_mode"):
            logger.info("Coinso invoice %s is a test payment — not credited", invoice_id)
            return "failed"
        result = await asyncio.to_thread(
            apply_coinso_payment,
            {
                "event": "payment.success",
                "invoice_id": invoice_id,
                "transaction_id": remote.get("transaction_id"),
                "custom": row["order_id"],
                "amount": remote.get("amount") or row["amount_rub"],
                "payment_method": remote.get("payment_method"),
            },
            status_override="paid",
        )
        if result.ok:
            _spawn(notify_user_topup(result), "topup-notify")
            return "paid"
        if result.duplicate:
            return "paid"
        return "pending"
    if status in {"failed", "canceled", "cancelled", "expired", "error"}:
        await asyncio.to_thread(mark_payment_failed, row["order_id"])
        return "failed"
    return "pending"

BOT_COMMANDS = [
    ("start", "Главное меню"),
    ("webapp", "Открыть кабинет"),
    ("documents", "Правовые документы"),
    ("support", "Поддержка"),
]


def subscription_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="Подписаться на канал", url=CHANNEL_URL)],
            [
                InlineKeyboardButton(
                    text="Я подписался — проверить",
                    callback_data="check_sub",
                )
            ],
        ]
    )


async def edit_or_send(
    callback: CallbackQuery, text: str, keyboard: InlineKeyboardMarkup
) -> None:
    message = callback.message
    if isinstance(message, Message):
        try:
            if message.photo:
                await message.edit_caption(caption=text, reply_markup=keyboard)
            else:
                await message.edit_text(text=text, reply_markup=keyboard)
        except TelegramAPIError:
            # Message was deleted or has no text; send fresh one.
            await callback.bot.send_message(callback.from_user.id, text, reply_markup=keyboard)
    await callback.answer()


MENU_PHOTO = WELCOME_PHOTO


async def send_menu(user_id: int) -> None:
    # One message: banner + welcome caption + inline keyboard.
    if MENU_PHOTO.is_file():
        await bot.send_photo(
            chat_id=user_id,
            photo=FSInputFile(MENU_PHOTO),
            caption=WELCOME_CAPTION,
            reply_markup=main_menu_keyboard(),
        )
        return
    await bot.send_message(user_id, WELCOME_CAPTION, reply_markup=main_menu_keyboard())


async def subscription_state(user_id: int) -> tuple[bool, str]:
    try:
        member = await bot.get_chat_member(chat_id=CHANNEL_USERNAME, user_id=user_id)
    except TelegramAPIError as exc:
        logger.warning("get_chat_member failed: %s", exc)
        return (
            False,
            "Не удалось проверить подписку. Убедитесь, что бот добавлен администратором в канал "
            f"{CHANNEL_USERNAME}.",
        )
    if member.status in SUBSCRIBED_STATUSES:
        return True, ""
    return False, f"Вы ещё не подписаны на канал {CHANNEL_USERNAME}"


async def is_subscribed(user_id: int) -> bool:
    subscribed, _ = await subscription_state(user_id)
    return subscribed


def _sync_user_from_message(message: Message) -> None:
    """Best-effort local SQLite registration of the Telegram user (sync)."""
    from_user = getattr(message, "from_user", None)
    if from_user is None:
        return
    first_name = getattr(from_user, "first_name", None) or getattr(from_user, "full_name", None)
    try:
        ensure_user(int(from_user.id), first_name, getattr(from_user, "username", None))
    except Exception as exc:  # noqa: BLE001
        logger.warning("local user sync failed: %s", exc)


async def _remote_user_sync(message: Message) -> None:
    """Best-effort backend /api/auth sync — never raises, never blocks /start."""
    try:
        from_user = getattr(message, "from_user", None)
        if from_user is None:
            return
        timeout = ClientTimeout(total=2.0)
        async with ClientSession(timeout=timeout) as session:
            base = WEBAPP_URL.rstrip("/")
            async with session.post(
                f"{base}/api/auth",
                json={
                    "telegram_id": int(from_user.id),
                    "first_name": getattr(from_user, "first_name", None) or "User",
                    "username": getattr(from_user, "username", None),
                },
            ) as response:
                await response.read()
    except Exception as exc:  # noqa: BLE001
        logger.debug("remote auth sync failed: %s", exc)


def _spawn(coro, name: str) -> asyncio.Task:
    task = asyncio.create_task(coro, name=name)
    task.add_done_callback(lambda t: _task_done(t, name))
    return task


def _task_done(task: asyncio.Task, name: str) -> None:
    if task.cancelled():
        return
    exc = task.exception()
    if exc is not None:
        logger.warning("background task %s failed: %s", name, exc)


def touch_user_async(message: Message) -> None:
    """Fire-and-forget registration: local SQLite in a worker thread + backend."""
    _spawn(asyncio.to_thread(_sync_user_from_message, message), "local-user-sync")
    _spawn(_remote_user_sync(message), "remote-auth-sync")


async def require_subscription(message: Message) -> bool:
    try:
        from_user = getattr(message, "from_user", None)
        if from_user is None:
            return True
        if await is_subscribed(from_user.id):
            return True
    except Exception as exc:  # noqa: BLE001
        logger.warning("subscription check failed: %s", exc)
        return True
    await message.answer(
        f"Для использования бота подпишитесь на официальный канал {CHANNEL_USERNAME}.\n"
        "После подписки нажмите кнопку проверки.",
        reply_markup=subscription_keyboard(),
    )
    return False


@dp.message(CommandStart())
async def command_start(message: Message) -> None:
    # 1) Registration is fire-and-forget: /start must answer instantly and
    #    never fail because of empty/default user fields or DB latency.
    touch_user_async(message)
    # 2) Subscription gate never blocks the first reply on transient errors.
    try:
        if not await require_subscription(message):
            return
    except Exception as exc:  # noqa: BLE001
        logger.warning("require_subscription failed: %s", exc)
    try:
        await send_menu(message.from_user.id)
    except Exception as exc:  # noqa: BLE001
        logger.warning("send_menu failed: %s", exc)
        await message.answer(WELCOME_CAPTION, reply_markup=main_menu_keyboard())


@dp.message(Command("webapp"))
async def command_webapp(message: Message) -> None:
    if not await require_subscription(message):
        return
    await message.answer("Открыть кабинет:", reply_markup=main_menu_keyboard())


@dp.message(Command("documents", "docs"))
async def command_documents(message: Message) -> None:
    await message.answer(DOCS_MENU_TEXT, reply_markup=documents_keyboard())


@dp.message(Command("topup", "pay"))
async def command_topup(message: Message) -> None:
    # Top-up lives in the Mini App only. Old links / command lists that still
    # reference /topup get a clear pointer instead of a dead end.
    await message.answer(TOPUP_IN_CABINET_TEXT, reply_markup=cabinet_keyboard())


@dp.message(Command("support"))
async def command_support(message: Message) -> None:
    await message.answer(SUPPORT_MESSAGE_TEXT, reply_markup=support_keyboard())


@dp.callback_query(F.data == "check_sub")
async def check_subscription(callback: CallbackQuery) -> None:
    subscribed, reason = await subscription_state(callback.from_user.id)
    if subscribed:
        await callback.answer("Подписка подтверждена")
        # A photo message cannot be edited into a photo message — send a fresh menu.
        try:
            await callback.message.delete()  # type: ignore[union-attr]
        except Exception:  # noqa: BLE001
            pass
        await send_menu(callback.from_user.id)
        return
    await callback.answer(reason, show_alert=True)


@dp.callback_query(F.data == "menu:main")
async def menu_main(callback: CallbackQuery) -> None:
    await edit_or_send(callback, WELCOME_CAPTION, main_menu_keyboard())


@dp.callback_query(F.data == "menu:support")
async def menu_support(callback: CallbackQuery) -> None:
    await edit_or_send(callback, SUPPORT_MESSAGE_TEXT, support_keyboard())


@dp.callback_query(F.data == "menu:topup")
async def menu_topup(callback: CallbackQuery) -> None:
    # Kept for old inline keyboards still sitting in chat history: top-up moved
    # to the Mini App, so the old button now opens the cabinet instead.
    await edit_or_send(callback, TOPUP_IN_CABINET_TEXT, cabinet_keyboard())


@dp.callback_query(F.data.startswith("topup:amt:"))
async def topup_amount_chosen(callback: CallbackQuery) -> None:
    # Old amount buttons from previously sent messages: redirect to the Mini App.
    await callback.answer("Пополнение — в кабинете", show_alert=False)
    try:
        await callback.bot.send_message(
            callback.from_user.id, TOPUP_IN_CABINET_TEXT, reply_markup=cabinet_keyboard()
        )
    except Exception:  # noqa: BLE001
        pass


@dp.callback_query(F.data.startswith("topup:check:"))
async def topup_check(callback: CallbackQuery) -> None:
    # An invoice created earlier from a chat button can still be reconciled:
    # this only confirms payment and credits the balance, never creates one.
    order_id = (callback.data or "")[len("topup:check:"):].strip()
    if not order_id:
        await callback.answer("Некорректный заказ", show_alert=True)
        return
    row = await asyncio.to_thread(get_payment_by_order, order_id)
    if row is None:
        await callback.answer("Заказ не найден", show_alert=True)
        return
    if int(row["telegram_id"]) != int(callback.from_user.id):
        await callback.answer("Заказ принадлежит другому пользователю", show_alert=True)
        return
    try:
        await callback.answer("Проверяю оплату…")
    except Exception:  # noqa: BLE001
        pass
    state = await check_topup_order(order_id)
    if state == "paid":
        row = await asyncio.to_thread(get_payment_by_order, order_id) or row
        text = (
            "✅ Оплата получена, баланс пополнен.\n\n"
            f"Сумма: {float(row['amount_rub']):g} ₽\n"
            f"Зачислено: ${float(row['credited_usd'] or 0):.4f}\n\n"
            "Новые заказы и дальнейшее пополнение — в личном кабинете."
        )
        markup = InlineKeyboardMarkup(
            inline_keyboard=[
                [InlineKeyboardButton(text="Открыть кабинет", web_app=WebAppInfo(url=WEBAPP_URL))],
                [InlineKeyboardButton(text=BACK_TO_MENU_LABEL, callback_data="menu:main")],
            ]
        )
        try:
            await _show_topup_screen(
                callback.bot,
                callback.from_user.id,
                text,
                markup,
            )
        except Exception:  # noqa: BLE001
            pass
        return
    if state == "failed":
        alert = "Платёж отклонён или отменён. Создайте новый счёт в кабинете."
    elif state == "unavailable":
        alert = "Платёжный сервис не отвечает. Попробуйте через минуту."
    else:
        alert = "Оплата пока не подтверждена. Если вы только что оплатили — подождите минуту и нажмите ещё раз."
    markup = topup_pay_keyboard(order_id, str(row.get("payment_url") or ""))
    if state == "failed":
        markup = cabinet_keyboard()
    try:
        await _show_topup_screen(
            callback.bot,
            callback.from_user.id,
            alert,
            markup,
        )
    except Exception:  # noqa: BLE001
        pass


@dp.callback_query(F.data == "menu:docs")
async def menu_docs(callback: CallbackQuery) -> None:
    await edit_or_send(callback, DOCS_MENU_TEXT, documents_keyboard())


@dp.callback_query(F.data.startswith("doc:"))
async def doc_nav(callback: CallbackQuery) -> None:
    parts = (callback.data or "").split(":")
    if len(parts) != 3:
        await callback.answer("Некорректная страница", show_alert=True)
        return
    key, raw_page = parts[1], parts[2]
    doc = DOC_BY_KEY.get(key)
    if doc is None:
        await callback.answer("Документ не найден", show_alert=True)
        return
    try:
        page = int(raw_page)
    except ValueError:
        page = 0
    view = build_doc_view(doc, page)
    await edit_or_send(
        callback,
        view.body,
        doc_page_keyboard(doc, view.page, view.pages_count),
    )


# ---------------------------------------------------------------------------
# HTTP server + Mini App static hosting + self-ping task
# ---------------------------------------------------------------------------
async def _alive(_: web.Request) -> web.Response:
    """Liveness probe: strictly /health and /ping, never the Mini App routes."""
    return web.Response(text="Alive", status=200, content_type="text/plain")


async def _healthz(_: web.Request) -> web.Response:
    return web.json_response(
        {"status": "ok", "alive": True, "coinso_configured": not coinso_setup_missing()},
        status=200,
    )


def _frontend_available() -> bool:
    return FRONTEND_INDEX.is_file()


async def _serve_frontend(request: web.Request) -> web.Response:
    """Serve the built Mini App: real files from frontend/dist, SPA fallback otherwise.

    /api/..., /webhook/... and the health routes are never handled here, so the
    Coinso webhook and the payment API cannot be shadowed by the SPA catch-all.
    """
    rel = (request.match_info.get("tail") or "").lstrip("/")
    if any(rel.startswith(prefix) for prefix in _RESERVED_PREFIXES):
        return web.json_response({"ok": False, "detail": "Not found"}, status=404)
    # Hide dot-files / source maps from the catch-all: only real build output.
    if any(part.startswith(".") for part in rel.split("/") if part):
        return web.json_response({"ok": False, "detail": "Not found"}, status=404)
    if not _frontend_available():
        return web.Response(text="Frontend не собран", status=404, content_type="text/plain")

    dist_root = FRONTEND_DIST.resolve()
    if rel:
        target = (dist_root / rel).resolve()
        try:
            target.relative_to(dist_root)
        except ValueError:
            target = None
        if target is not None and target.is_file():
            ctype = _MEDIA_TYPES.get(target.suffix.lower())
            extra: dict[str, str] = {}
            if ctype:
                extra["Content-Type"] = ctype
            if rel.startswith("assets/"):
                extra["Cache-Control"] = "public, max-age=31536000, immutable"
            elif target.suffix.lower() == ".html":
                extra["Cache-Control"] = "no-store"
            # aiohttp's FileResponse has no content_type= kwarg: pass headers.
            return web.FileResponse(target, headers=extra)
    # SPA route (/, /orders, /profile, ...): index.html without long-term caching.
    return web.FileResponse(
        FRONTEND_INDEX,
        headers={"Content-Type": "text/html; charset=utf-8", "Cache-Control": "no-store"},
    )


async def _api_not_found(_: web.Request) -> web.Response:
    return web.json_response({"ok": False, "detail": "Not found"}, status=404)


def create_keepalive_app() -> web.Application:
    app = web.Application(client_max_size=512 * 1024)
    # Health probes — the ONLY routes that answer "Alive".
    app.router.add_get("/health", _alive)
    app.router.add_get("/ping", _alive)
    app.router.add_get("/healthz", _healthz)
    # Payment API + Coinso webhook live on the same lightweight aiohttp server
    # because the bot is deployed as a single service on hosting.
    app.router.add_post("/api/payment/coinso/create", _handle_coinso_create)
    app.router.add_get("/api/payment/coinso/status", _handle_coinso_status)
    app.router.add_post("/webhook/coinso", _handle_coinso_webhook)
    app.router.add_post("/api/webhook/coinso", _handle_coinso_webhook)
    app.router.add_post("/api/coinso/webhook", _handle_coinso_webhook)
    # /api/... paths that no explicit route matched -> JSON 404, never the SPA.
    app.router.add_route("*", "/api/{tail:.*}", _api_not_found)
    # Mini App: root + every SPA route -> frontend/dist/index.html, assets -> real files.
    # Registered last so explicit API/health routes always win.
    app.router.add_get("/", _serve_frontend)
    app.router.add_get("/{tail:.*}", _serve_frontend)
    return app


async def start_keepalive_server() -> web.AppRunner:
    app = create_keepalive_app()
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, "0.0.0.0", PORT)
    await site.start()
    logger.info("HTTP server (Mini App + API + health) listening on 0.0.0.0:%s", PORT)
    return runner


def _keep_alive_target() -> str:
    """Public URL of the liveness probe: {APP_URL}/health (never the Mini App)."""
    url = APP_URL.strip()
    if not url:
        return ""
    if not url.lower().startswith(("http://", "https://")):
        url = "https://" + url
    base = url.rstrip("/")
    if base.endswith("/health"):
        return base
    return f"{base}/health"


async def keep_alive() -> None:
    """Ping {APP_URL}/health every KEEP_ALIVE_INTERVAL seconds (240 s default)."""
    target = _keep_alive_target()
    if not target:
        logger.info("Keep-alive self-ping disabled: APP_URL / RENDER_EXTERNAL_URL not set")
        return
    timeout = ClientTimeout(total=15)
    async with ClientSession(timeout=timeout) as session:
        while True:
            try:
                async with session.get(target) as response:
                    logger.debug("keep_alive %s -> %s", target, response.status)
            except asyncio.CancelledError:
                raise
            except Exception as exc:  # noqa: BLE001
                logger.debug("keep_alive failed: %s", exc)
            await asyncio.sleep(KEEP_ALIVE_INTERVAL)


async def _setup_bot_commands() -> None:
    try:
        from aiogram.types import BotCommand

        await bot.set_my_commands([BotCommand(command=cmd, description=desc) for cmd, desc in BOT_COMMANDS])
    except Exception as exc:  # noqa: BLE001
        logger.warning("set_my_commands failed: %s", exc)


async def run_standalone() -> None:
    """Start the keep-alive server + self-ping + polling as parallel tasks."""
    if not BOT_TOKEN:
        raise RuntimeError("Укажите BOT_TOKEN в .env в корне проекта")
    if not WEBAPP_URL.startswith("https://"):
        raise RuntimeError("WEBAPP_URL должен быть HTTPS-адресом")

    await asyncio.to_thread(init_payment_db)
    runner = await start_keepalive_server()
    keepalive_task = _spawn(keep_alive(), "keep-alive")
    _spawn(_setup_bot_commands(), "bot-commands")

    try:
        await dp.start_polling(bot)
    finally:
        keepalive_task.cancel()
        try:
            await keepalive_task
        except asyncio.CancelledError:
            pass
        await runner.cleanup()
        try:
            await bot.session.close()
        except Exception:  # noqa: BLE001
            pass


async def main() -> None:
    logging.basicConfig(
        level=_env("LOG_LEVEL", "INFO").upper(),
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    await run_standalone()


if __name__ == "__main__":
    asyncio.run(main())
