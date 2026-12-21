import asyncio
import os
from pathlib import Path

from aiogram import Bot, Dispatcher, F
from aiogram.exceptions import TelegramAPIError
from aiogram.filters import Command, CommandStart
from aiogram.types import (
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    KeyboardButton,
    Message,
    ReplyKeyboardMarkup,
    WebAppInfo,
)
from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(PROJECT_ROOT / ".env")

BOT_TOKEN = os.getenv("BOT_TOKEN", "")
WEBAPP_URL = os.getenv("WEBAPP_URL", "https://simperclick.onrender.com/")
CHANNEL_USERNAME = os.getenv("CHANNEL_USERNAME", "@simperclick")
CHANNEL_URL = f"https://t.me/{CHANNEL_USERNAME.strip().lstrip('@')}"

SUBSCRIBED_STATUSES = {"member", "administrator", "creator", "restricted"}

bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()


async def subscription_state(user_id: int) -> tuple[bool, str]:
    try:
        member = await bot.get_chat_member(chat_id=CHANNEL_USERNAME, user_id=user_id)
    except TelegramAPIError:
        return (
            False,
            "Не удалось проверить подписку. Убедитесь, что бот добавлен администратором в канал @simperclick.",
        )
    if member.status in SUBSCRIBED_STATUSES:
        return True, ""
    return False, "Вы ещё не подписаны на канал @simperclick"


async def is_subscribed(user_id: int) -> bool:
    subscribed, _ = await subscription_state(user_id)
    return subscribed


def cabinet_keyboard() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [
                KeyboardButton(
                    text="🖥 Кабинет",
                    web_app=WebAppInfo(url=WEBAPP_URL),
                )
            ]
        ],
        resize_keyboard=True,
    )


def main_menu() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="Кабинет",
                    web_app=WebAppInfo(url=WEBAPP_URL),
                    icon_custom_emoji_id="5465213874045199656",
                    style="primary",
                )
            ],
            [
                InlineKeyboardButton(
                    text="Поддержка",
                    url=CHANNEL_URL,
                    icon_custom_emoji_id="5465171688876416140",
                )
            ],
            [
                InlineKeyboardButton(
                    text="Политика конфиденциальности",
                    callback_data="policy",
                )
            ],
            [
                InlineKeyboardButton(
                    text="Пользовательское соглашение",
                    callback_data="terms",
                )
            ],
        ]
    )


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


async def send_menu(user_id: int) -> None:
    await bot.send_message(
        user_id,
        "Добро пожаловать в SPC | SimPerClick — виртуальные номера для получения SMS.\n\n"
        "• Номера из разных стран мира\n"
        "• Быстрое получение SMS-кодов\n"
        "• Удобное пополнение баланса\n"
        "• Доступ 24/7",
        reply_markup=cabinet_keyboard(),
    )
    await bot.send_message(
        user_id,
        "Дополнительные разделы:",
        reply_markup=main_menu(),
    )


async def require_subscription(message: Message) -> bool:
    if await is_subscribed(message.from_user.id):
        return True
    await message.answer(
        "Для использования бота подпишитесь на официальный канал @simperclick.\n"
        "После подписки нажмите кнопку проверки.",
        reply_markup=subscription_keyboard(),
    )
    return False


@dp.message(CommandStart())
async def command_start(message: Message) -> None:
    if not await require_subscription(message):
        return
    await send_menu(message.from_user.id)


@dp.message(Command("webapp"))
async def command_webapp(message: Message) -> None:
    if not await require_subscription(message):
        return
    await message.answer("Открыть панель:", reply_markup=main_menu())


@dp.callback_query(F.data == "check_sub")
async def check_subscription(callback: CallbackQuery) -> None:
    subscribed, reason = await subscription_state(callback.from_user.id)
    if subscribed:
        await callback.answer("Подписка подтверждена")
        await send_menu(callback.from_user.id)
        return
    await callback.answer(reason, show_alert=True)


@dp.callback_query(F.data == "policy")
async def show_policy(callback: CallbackQuery) -> None:
    await callback.answer()
    await bot.send_message(
        callback.from_user.id,
        "Политика конфиденциальности: бот хранит только Telegram ID, имя и историю "
        "активаций для работы сервиса. Данные не передаются третьим лицам, кроме "
        "поставщика номеров.",
    )


@dp.callback_query(F.data == "terms")
async def show_terms(callback: CallbackQuery) -> None:
    await callback.answer()
    await bot.send_message(
        callback.from_user.id,
        "Пользовательское соглашение: номера предоставляются временно, средства "
        "возвращаются при отмене до получения SMS. Сервис предоставляется как есть.",
    )


async def main() -> None:
    if not BOT_TOKEN:
        raise RuntimeError("Укажите BOT_TOKEN в bot/.env")
    if not WEBAPP_URL.startswith("https://"):
        raise RuntimeError("WEBAPP_URL должен быть HTTPS-адресом")
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
