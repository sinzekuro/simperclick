# SPC | SimPerClick — Telegram Mini App

Полнофункциональный Web App для аренды виртуальных номеров и приёма SMS, который
открывается внутри Telegram через кнопку меню бота или inline-кнопку.

- **Фронтенд:** React + TypeScript + Vite + Tailwind CSS
- **Бэкенд:** FastAPI + SQLite (`aiosqlite`), сам раздаёт собранную статику
- **Бот:** aiogram 3, команда `/start` с обязательной подпиской на `@simperclick`
- **Окружение:** один корневой файл `.env`, виртуальное окружение не используется

> ⚠️ `initData` не проверяется криптографически (по заданию): пользователь берётся
> из `initDataUnsafe.user.id`.

## Структура проекта

```
.
├── .env                        # единственный файл со всеми настройками (не в git)
├── .env.example                # шаблон без секретов
├── backend/
│   ├── app/
│   │   ├── main.py             # FastAPI, CORS, раздача фронтенда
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
│   ├── bot.py                  # aiogram 3: /start, /webapp, подписка, WebAppInfo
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
│   │   │   ├── TopUpModal.tsx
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
WEBAPP_URL=https://sms.example.com/
ADMIN_TELEGRAM_IDS=8283177982,6850811217

VITE_API_URL=/api
VITE_BACKEND_URL=http://localhost:8000

CORS_ORIGINS=*
```

| Переменная | Назначение |
| --- | --- |
| `DATABASE_URL` | SQLite-база, создаётся автоматически |
| `INITIAL_BALANCE` | Стартовый баланс, `$0.00` |
| `PRICE_MARKUP_PERCENT` | Наценка на закупочную цену; `300.0` → множитель `4.0` |
| `ACTIVATION_TTL_SECONDS` | Время жизни номера, 20 минут |
| `FRONTEND_DIST_DIR` | Папка со сборкой фронтенда |
| `SMS_API_KEY` | Ключ HeroSMS (обязателен в проде; задаётся в Render) |
| `SMS_PROVIDER_BASE_URL` | `https://hero-sms.com/stubs/handler_api.php` |
| `BOT_TOKEN` | Токен бота: и для бота, и для проверки подписки в API |
| `CHANNEL_USERNAME` | Канал обязательной подписки |
| `WEBAPP_URL` | HTTPS-адрес Mini App для `WebAppInfo` и BotFather |
| `ADMIN_TELEGRAM_IDS` | Админы, которым приходят заявки на рекламу |
| `VITE_API_URL` | Базовый путь API (`/api`) |
| `VITE_BACKEND_URL` | Цель прокси Vite в dev-режиме |
| `CORS_ORIGINS` | Разрешённые origins, `*` для теста |

Если `BOT_TOKEN` пуст, бэкенд пропускает проверку подписки внутри Web App (для локальной
разработки). Сам бот проверяет подписку всегда. Скопируйте `.env.example` в `.env`
и заполните токен и URL. Файл `.env` в `.gitignore` и не попадёт в GitHub.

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

В обычном браузере используется `DevUser` (`id: 999999`), проверка подписки
пропускается, покупка доступна через обычную кнопку вместо `MainButton`.

### 3. Бот

```bash
pip install -r bot/requirements.txt
python bot/bot.py
```

Бот читает тот же корневой `.env`. `/start` сначала проверяет подписку на
`@simperclick` через `getChatMember`. **Добавьте бота администратором в канал**,
иначе проверка не сработает. Без подписки бот присылает кнопки «Подписаться на канал»
и «Я подписался — проверить». После успеха — «🖥 Кабинет», «💬 Поддержка»,
«Политика конфиденциальности», «Пользовательское соглашение».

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
- Пополнение: сумма в ₽ с быстрым выбором, заявка с Telegram ID уходит в чат `@simperclick`.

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

| Метод | Путь | Описание |
| --- | --- | --- |
| `GET` | `/api/health` | Состояние, провайдер, наличие `SMS_API_KEY` |
| `GET` | `/api/subscription/{telegram_id}` | Проверка подписки |
| `POST` | `/api/auth` | Профиль по `telegram_id` |
| `GET` | `/api/services?country=us` | Каталог, цены +300% (×4.0), остатки |
| `POST` | `/api/buy` | Покупка номера |
| `GET` | `/api/orders/{telegram_id}` | Заказы |
| `GET` | `/api/check-sms/{order_id}` | Статус и код |
| `POST` | `/api/cancel/{order_id}` | Отмена и возврат |
| `POST` | `/api/resend/{order_id}` | Повтор кода |
| `POST` | `/api/ad-request` | Заявка на баннерную рекламу + уведомление админам |

## Деплой

### Render (готовый вариант)

Репозиторий содержит `requirements.txt`, `Procfile` и `runtime.txt` в корне, а также
собранную папку `frontend/dist`, поэтому Render запускает приложение без сборки Node:

- **Build Command:** `pip install -r requirements.txt`
- **Start Command:** `python -m uvicorn app.main:app --app-dir backend --host 0.0.0.0 --port $PORT`
- **Python Version:** `3.12.8` (берётся из `runtime.txt`)

В Environment Variables Render задайте `SMS_API_KEY` (ключ HeroSMS, обязателен),
`BOT_TOKEN`, `CHANNEL_USERNAME=@simperclick`, `INITIAL_BALANCE=0.0`,
`PRICE_MARKUP_PERCENT=300.0`, `ADMIN_TELEGRAM_IDS=8283177982,6850811217`,
`CORS_ORIGINS=https://ваш-домен.onrender.com`, `WEBAPP_URL=https://ваш-домен.onrender.com/`.
Если `BOT_TOKEN` не задан, проверка подписки внутри Web App пропускается и polling не стартует.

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
