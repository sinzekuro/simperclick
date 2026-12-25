# SPC | SimPerClick — Telegram Mini App

Полнофункциональный Web App для аренды виртуальных номеров и приёма SMS, который
открывается внутри Telegram через кнопку меню бота или inline-кнопку.

- **Фронтенд:** React + TypeScript + Vite + Tailwind CSS
- **Бэкенд:** FastAPI + SQLite (`aiosqlite`), сам раздаёт собранную статику
- **Бот:** aiogram 3, команда `/start` с обязательной подпиской на `@simperclick`
- **Платежи:** Coinso (coinso.io) — создание счёта, вебхук с HMAC-подписью и
  серверной перепроверкой `GET /payment/status`, пополнение в Mini App (в меню бота кнопки пополнения нет)
- **Окружение:** один корневой файл `.env`, виртуальное окружение не используется

> 🔐 **Авторизация только через Telegram.** Все запросы к `/api/*` требуют заголовок
> `X-Telegram-Init-Data` с валидной HMAC-подписью `initData` (ключ — `BOT_TOKEN`).
> Без подписи сервер отвечает `401 Unauthorized`. `DEV_USER` удалён — анонимного
> или «дев-режимного» входа нет ни на сервере, ни в Mini App.

## Структура проекта

```
.
├── .env                        # единственный файл со всеми настройками (не в git)
├── .env.example                # шаблон без секретов
├── backend/
│   ├── app/
│   │   ├── main.py             # FastAPI, CORS, /health /ping /healthz, Coinso-эндпоинты, раздача фронтенда
│   │   ├── auth.py             # проверка X-Telegram-Init-Data (401 без подписи), владелец ресурса
│   │   ├── initdata.py         # HMAC-SHA256 проверка Telegram WebApp initData
│   │   ├── config.py           # читает корневой .env
│   │   ├── database.py         # SQLAlchemy async + aiosqlite
│   │   ├── models.py           # users, orders
│   │   ├── schemas.py
│   │   ├── routers/api.py
│   │   └── services/
│   │       ├── catalog.py      # страны, сервисы, цены +300%
│   │       └── sms_provider.py # HeroSMS handler_api.php (только реальный API)
│   ├── requirements.txt
│   └── Dockerfile
├── bot/
│   ├── bot.py                  # aiogram 3: меню, документы, Coinso-API, раздача Mini App, /health + keep-alive
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── components/
│   │   │   ├── Header.tsx
│   │   │   ├── CountryPicker.tsx
│   │   │   ├── ServicePicker.tsx
│   │   │   ├── OrderCard.tsx
│   │   │   ├── BottomNav.tsx
│   │   │   ├── PromoBanner.tsx
│   │   │   ├── ProfileScreen.tsx
│   │   │   ├── SubscriptionGate.tsx
│   │   │   ├── AuthErrorScreen.tsx   # экран 401 / открытие вне Telegram
│   │   │   ├── TopUpModal.tsx        # реальное пополнение через Coinso
│   │   │   └── Toast.tsx
│   │   ├── api.ts
│   │   ├── telegram.ts         # ready/expand, MainButton, BackButton, Haptic
│   │   ├── i18n.ts             # RU/EN, ₽/$
│   │   ├── format.ts
│   │   ├── types.ts
│   │   ├── App.tsx
│   │   ├── main.tsx
│   │   └── index.css
│   ├── index.html              # telegram-web-app.js
│   ├── package.json
│   ├── tsconfig.json
│   ├── vite.config.ts
│   ├── tailwind.config.js
│   └── postcss.config.js
├── docker-compose.yml
└── README.md
```

## Единственный `.env`

Все переменные для бэкенда, бота и фронтенда лежат в корневом `.env`:

```env
DATABASE_URL=sqlite+aiosqlite:///./sms_app.db
INITIAL_BALANCE=0.0
PRICE_MARKUP_PERCENT=300.0
ACTIVATION_TTL_SECONDS=1200
FRONTEND_DIST_DIR=frontend/dist

SMS_API_KEY=
SMS_PROVIDER_BASE_URL=https://hero-sms.com/stubs/handler_api.php

BOT_TOKEN=
CHANNEL_USERNAME=@simperclick
CHANNEL_URL=https://t.me/simperclick
SUPPORT_USERNAME=maniaceveryday
SUPPORT_HOURS=ежедневно с 09:00 до 23:00 (МСК)
SUPPORT_URL=https://t.me/maniaceveryday
WEBAPP_URL=https://sms.example.com/
APP_URL=https://sms.example.com
PORT=8080
KEEP_ALIVE_INTERVAL=240
ADMIN_TELEGRAM_IDS=8283177982,6850811217

COINSO_PROJECT_ID=
COINSO_SECRET_KEY=
COINSO_WEBHOOK_URL=https://sms.example.com/webhook/coinso
COINSO_API_URL=https://coinso.io/api
COINSO_CURRENCY=RUB
RUB_PER_USD=83.46
MIN_TOPUP_RUB=50
MAX_TOPUP_RUB=10000
COINSO_CONFIRM_TIMEOUT=15

VITE_API_URL=/api
VITE_BACKEND_URL=http://localhost:8000
VITE_CHANNEL_URL=https://t.me/simperclick
VITE_BOT_URL=https://t.me/simperclick_bot

CORS_ORIGINS=*
```

| Переменная | Назначение |
| --- | --- |
| `DATABASE_URL` | SQLite-база, создаётся автоматически; относительный путь считается от корня проекта |
| `INITIAL_BALANCE` | Стартовый баланс, `$0.00` |
| `PRICE_MARKUP_PERCENT` | Наценка на закупочную цену; `300.0` → множитель `4.0` |
| `ACTIVATION_TTL_SECONDS` | Время жизни номера, 20 минут |
| `FRONTEND_DIST_DIR` | Папка со сборкой фронтенда |
| `SMS_API_KEY` | Ключ HeroSMS (обязателен в проде; задаётся в Render) |
| `SMS_PROVIDER_BASE_URL` | `https://hero-sms.com/stubs/handler_api.php` |
| `BOT_TOKEN` | Токен бота: polling + проверка подписки + проверка подписи `initData` |
| `CHANNEL_USERNAME` | Канал обязательной подписки |
| `CHANNEL_URL` | Ссылка на канал (кнопка «Наш канал» в меню бота) |
| `SUPPORT_USERNAME` | Ник поддержки без `@` (кнопка «Поддержка» в боте) |
| `SUPPORT_HOURS` | График работы поддержки в тексте кнопки |
| `SUPPORT_URL` | Ссылка на поддержку (запасной вариант) |
| `WEBAPP_URL` | HTTPS-адрес Mini App для `WebAppInfo` и BotFather |
| `APP_URL` / `RENDER_EXTERNAL_URL` | Внешний URL для keep-alive самопинга каждые `KEEP_ALIVE_INTERVAL` с |
| `PORT` | Порт aiohttp/FastAPI-сервера, по умолчанию `8080` |
| `KEEP_ALIVE_INTERVAL` | Интервал самопинга, минимум 30 с, по умолчанию `240` |
| `ADMIN_TELEGRAM_IDS` | Админы, которым приходят заявки на рекламу |
| `COINSO_PROJECT_ID` | `project_id` из кабинета Coinso (обязателен для оплаты) |
| `COINSO_SECRET_KEY` | Secret Key Coinso: `Authorization: Bearer …` и ключ проверки `X-Signature` |
| `COINSO_WEBHOOK_URL` | URL вебхука, указывается в кабинете Coinso (`/webhook/coinso`) |
| `COINSO_API_URL` | База API Coinso, по умолчанию `https://coinso.io/api` |
| `COINSO_CURRENCY` | Валюта счёта, `RUB` |
| `RUB_PER_USD` | Курс зачисления, `83.46` |
| `MIN_TOPUP_RUB` / `MAX_TOPUP_RUB` | Лимиты суммы пополнения, `50` / `10000` |
| `COINSO_CONFIRM_TIMEOUT` | Таймаут подтверждения платежа через `GET /payment/status`, с |
| `BOT_DB_PATH` | Путь к SQLite бота; **по умолчанию совпадает с файлом из `DATABASE_URL`** (один и тот же файл у API и бота — пополнение сразу видно в Mini App) |
| `BOT_STANDALONE` | `false` — работать внутри FastAPI; `true` — отдельный aiohttp-сервер |
| `LOG_LEVEL` | Уровень логирования, `INFO` |
| `VITE_API_URL` | Базовый путь API (`/api`) |
| `VITE_BACKEND_URL` | Цель прокси Vite в dev-режиме |
| `VITE_CHANNEL_URL` | Ссылка на канал для плавающей кнопки Mini App |
| `VITE_BOT_URL` | Ссылка на бота для экрана ошибки авторизации |
| `CORS_ORIGINS` | Разрешённые origins, `*` для теста |

Если `BOT_TOKEN` пуст, бэкенд **отклоняет** все запросы Mini App с `401`
(проверять подпись нечем) и не запускает polling. Сам бот проверяет подписку всегда.
Скопируйте `.env.example` в `.env` и заполните токен, URL и ключи Coinso. Файл `.env`
в `.gitignore` и не попадёт в GitHub.

## Локальный запуск (без venv)

### 1. Зависимости и сервер

```bash
cd E:/ываававы
pip install -r backend/requirements.txt
python -m uvicorn app.main:app --app-dir backend --host 0.0.0.0 --port 8000
```

После сборки фронтенда этот же адрес отдаёт и интерфейс, и API:
<http://localhost:8000/>, документация — <http://localhost:8000/docs>.

### 2. Фронтенд

```bash
cd frontend
npm install
npm run dev        # http://localhost:5173, /api проксируется на :8000
npm run build      # сборка в frontend/dist для бэкенда
```

В обычном браузере Mini App не работает: без подписи Telegram `initData` сервер отвечает
`401 Unauthorized`, и приложение показывает экран «Требуется авторизация». Для отладки
открывайте его через Telegram Web App.

### 3. Бот

```bash
pip install -r bot/requirements.txt
python bot/bot.py
```

Бот читает тот же корневой `.env`. `/start` сначала проверяет подписку на
`@simperclick` через `getChatMember`. **Добавьте бота администратором в канал**,
иначе проверка не сработает. Без подписки бот присылает кнопки «Подписаться на канал»
и «Я подписался — проверить». После успеха — главное меню: «Кабинет» (Mini App),
«Поддержка» (ник из `SUPPORT_USERNAME`, график из `SUPPORT_HOURS`), «Наш канал»
(`CHANNEL_URL`), «Документы» (Оферта, Политика конфиденциальности, Политика возврата —
постранично, если текст длиннее 4096 символов).

Пополнение баланса — **только в Mini App**: откройте «Кабинет» и нажмите «Пополнить»
(раздел/кнопка пополнения в профиле). В меню бота кнопки «Пополнить баланс» нет;
устаревшие команда `/topup` и старые inline-кнопки `menu:topup` / `topup:amt:*` теперь
просто открывают кабинет. Кнопка «Проверить оплату» (`topup:check:*`) в старых
сообщениях продолжает работать — она только подтверждает платёж и зачисляет баланс.

Если кнопка «Я подписался — проверить» не даёт ответа, проверьте два условия:
бот запущен (на Render — в одном процессе с FastAPI, см. раздел деплоя) и бот
назначен администратором канала `@simperclick`. Иначе `getChatMember` вернёт ошибку
и бот покажет предупреждение.

## Интерфейс SPC | SimPerClick

- Главная: промо-баннер, вкладки «Номер / Почта», поиск сервиса, выбор страны,
  карточки сервисов, нативная `MainButton` «Купить за …».
- Заказы: пустое состояние с кнопкой «Выбрать номер →», таймер 20 минут, крупный
  номер и код, кнопки «Запросить еще код» и «Отменить (возврат)».
- Профиль: аватар, статистика, переключатели ₽/USD (курс 83,46) и RU/EN, пополнение.
- «Реклама в SPC | SimPerClick»: форма заявки на баннер (контакт и описание). Заявка сохраняется
  в БД и уходит в Telegram админам из `ADMIN_TELEGRAM_IDS` через Bot API.
- `ready()` + `expand()`, нативные цвета Telegram, `HapticFeedback`,
  `showToast`, `BackButton`, уведомление `success` при приходе кода.
- Поллинг `/api/check-sms/{order_id}` каждые 3 секунды; статус и код приходят из HeroSMS.
- Пополнение: сумма в ₽ (100–10 000 ₽) → `POST /api/payment/coinso/create` создаёт
  реальный счёт Coinso → кнопка «Оплатить» открывает форму оплаты, «Проверить оплату»
  запрашивает `GET /api/payment/coinso/status` и зачисляет баланс при `paid`.

## Безопасность платежей Coinso

- `POST /webhook/coinso` (а также `/api/webhook/coinso`, `/api/coinso/webhook`):
  подпись `X-Signature` = `HMAC-SHA256(raw_body, COINSO_SECRET_KEY)`, сравнивается
  за постоянное время. Неверная подпись → `401`.
- Перед зачислением баланса вебхук **обязательно** перепроверяет платёж через
  `GET /payment/status?uuid=<invoice_id>`; баланс начисляется только при `status=paid`.
  Если Coinso недоступен — вебхук возвращает `200 OK` без зачисления; статус будет
  досчитан кнопкой «Проверить оплату» / `GET /api/payment/coinso/status`.
- `test_mode: true` (в теле вебхука, в ответе `/payment/status` или в счёте) —
  жёсткий запрет: баланс не начисляется, событие логируется как тестовое, ответ `200 OK`.
- Идемпотентность: таблица `coinso_payments` с уникальными `order_id`, `invoice_id`,
  `transaction_id`, таблица событий `coinso_webhook_events`, атомарная транзакция
  `BEGIN IMMEDIATE` + `UPDATE … WHERE order_id = ? AND status = 'pending'`. Два
  одновременных одинаковых POST никогда не дадут двойного начисления.

## Кнопки `/start`

Главное меню после подписки: **Кабинет** (Mini App), **Поддержка** и **Наш канал**,
**Документы**. Кнопки пополнения в меню бота нет — пополнение делается в Mini App.
В приветствии нет упоминаний платёжных систем и кодовых слов — только описание сервиса.

## HTTPS и BotFather

Telegram принимает только HTTPS. Для теста:

```bash
cloudflared tunnel --url http://localhost:8000
# или
ngrok http 8000
```

Полученный `https://…` вставьте:

1. в корневой `.env` → `WEBAPP_URL=https://ваш-адрес/`;
2. в `@BotFather` → `/newapp` или `/mybots` → **Bot Settings → Menu Button**;
3. перезапустите бота и нажмите `/start` в чате с ним.

## REST API

Все `/api/*`, кроме `/api/health`, требуют заголовок `X-Telegram-Init-Data`
(или `Authorization: tma <initData>`). Без валидной подписи — `401 Unauthorized`.
Доступ к чужим заказам/подписке — `403`.

| Метод | Путь | Описание |
| --- | --- | --- |
| `GET` | `/` и любые SPA-маршруты (`/profile`, `/orders`, …) | Собранный Mini App: `frontend/dist/index.html` |
| `GET` | `/assets/*` | Статика фронтенда (`frontend/dist/assets`) |
| `GET` | `/health`, `/ping` | `200 OK` → текст `Alive` (только здесь; keep-alive / модерация) |
| `GET` | `/healthz` | JSON `{status, alive, coinso_configured}` |
| `GET` | `/api/health` | Состояние, провайдер, наличие `SMS_API_KEY` |
| `POST` | `/api/auth` | Профиль (пользователь создаётся из проверенного `initData`) |
| `GET` | `/api/subscription/{telegram_id}` | Проверка подписки (только свой id) |
| `GET` | `/api/services?country=us` | Каталог, цены +300% (×4.0), остатки |
| `POST` | `/api/buy` | Покупка номера |
| `GET` | `/api/orders/{telegram_id}` | Заказы (только свои) |
| `GET` | `/api/check-sms/{order_id}` | Статус и код |
| `POST` | `/api/cancel/{order_id}` | Отмена и возврат |
| `POST` | `/api/resend/{order_id}` | Повтор кода |
| `POST` | `/api/ad-request` | Заявка на баннерную рекламу + уведомление админам |
| `POST` | `/api/payment/coinso/create` | Создание счёта Coinso, возвращает `order_id` и `payment_url` |
| `GET` | `/api/payment/coinso/status?order_id=…` | Статус счёта, сверка через Coinso `GET /payment/status` |
| `POST` | `/webhook/coinso` | Вебхук Coinso: проверка подписи, `GET /payment/status`, зачисление |

## Деплой

### Render (готовый вариант)

Репозиторий содержит `requirements.txt`, `Procfile` и `runtime.txt` в корне, а также
собранную папку `frontend/dist`, поэтому Render запускает приложение без сборки Node:

- **Build Command:** `pip install -r requirements.txt`
- **Start Command:** `python -m uvicorn app.main:app --app-dir backend --host 0.0.0.0 --port $PORT`
- **Python Version:** `3.12.8` (берётся из `runtime.txt`)

В Environment Variables Render задайте `SMS_API_KEY` (ключ HeroSMS, обязателен),
`BOT_TOKEN`, `CHANNEL_USERNAME=@simperclick`, `CHANNEL_URL=https://t.me/simperclick`,
`SUPPORT_USERNAME=maniaceveryday`, `SUPPORT_HOURS=…`, `COINSO_PROJECT_ID`, `COINSO_SECRET_KEY`,
`COINSO_WEBHOOK_URL=https://ваш-домен.onrender.com/webhook/coinso`, `INITIAL_BALANCE=0.0`,
`PRICE_MARKUP_PERCENT=300.0`, `ADMIN_TELEGRAM_IDS=8283177982,6850811217`,
`CORS_ORIGINS=https://ваш-домен.onrender.com`, `WEBAPP_URL=https://ваш-домен.onrender.com/`,
`APP_URL=https://ваш-домен.onrender.com`.
Если `BOT_TOKEN` не задан, polling не стартует, а API Mini App отвечает `401` (подпись
`initData` проверить нечем).

При непустом `BOT_TOKEN` бот запускается в том же процессе, что и FastAPI: в `lifespan`
вызывается `delete_webhook(drop_pending_updates=True)`, затем `dp.start_polling(bot)`
в фоновой asyncio-задаче. При остановке сервера задача отменяется, сессия бота закрывается.
Отдельно запускать `python bot/bot.py` на Render не нужно.

### Docker Compose

```bash
cd frontend && npm install && npm run build && cd ..
docker compose up -d --build
```

`docker-compose.yml` передаёт корневой `.env` в контейнер; приложение доступно на
`http://SERVER_IP:8000`. Перед ним — reverse-proxy с TLS, тот же HTTPS-URL идёт в BotFather.

### systemd (без venv)

```bash
pip install -r backend/requirements.txt
```

`/etc/systemd/system/simhub.service`:

```ini
[Unit]
Description=SPC | SimPerClick Telegram Mini App
After=network.target

[Service]
Type=simple
User=www-data
WorkingDirectory=/opt/simhub
EnvironmentFile=/opt/simhub/.env
ExecStart=/usr/bin/python3 -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000
Restart=always

[Install]
WantedBy=multi-user.target
```

```bash
systemctl daemon-reload
systemctl enable --now simhub
```

nginx проксирует один домен на `127.0.0.1:8000`:

```nginx
server {
    listen 443 ssl http2;
    server_name sms.example.com;

    ssl_certificate     /etc/letsencrypt/live/sms.example.com/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/sms.example.com/privkey.pem;

    location / {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-Proto https;
    }
}
```
