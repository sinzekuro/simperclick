import asyncio
import os
from pathlib import Path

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

BOT_TOKEN = os.getenv("BOT_TOKEN", "")
WEBAPP_URL = os.getenv("WEBAPP_URL", "https://simperclick.onrender.com/")
CHANNEL_USERNAME = os.getenv("CHANNEL_USERNAME", "@simperclick")
CHANNEL_URL = f"https://t.me/{CHANNEL_USERNAME.strip().lstrip('@')}"
SUPPORT_URL = os.getenv("SUPPORT_URL", "https://t.me/maniaceveryday")
WELCOME_PHOTO = Path(__file__).resolve().parent / "welcome.png"
WELCOME_CAPTION = (
    "Добро пожаловать в SPC | SimPerClick — виртуальные номера для получения SMS.\n\n"
    "• Номера из разных стран мира\n"
    "• Быстрое получение SMS-кодов\n"
    "• Удобное пополнение баланса\n"
    "• Доступ 24/7"
)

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


def main_menu_keyboard() -> InlineKeyboardMarkup:
    # model_construct guarantees icon_custom_emoji_id / style are kept in the
    # serialized JSON even when the installed aiogram schema does not declare them.
    cabinet_button = InlineKeyboardButton.model_construct(
        text="Кабинет",
        web_app=WebAppInfo(url=WEBAPP_URL),
        icon_custom_emoji_id="5465213874045199656",
        style="primary",
    )
    support_button = InlineKeyboardButton.model_construct(
        text="Поддержка",
        url=SUPPORT_URL,
        icon_custom_emoji_id="5465171688876416140",
    )
    channel_button = InlineKeyboardButton(
        text="Наш канал",
        url="https://t.me/simperclick",
    )
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [cabinet_button],
            [support_button, channel_button],
            [
                InlineKeyboardButton(
                    text="Политика конфиденциальности",
                    url="https://telegra.ph/Politiki-konfidencialnosti-12-24",
                )
            ],
            [
                InlineKeyboardButton(
                    text="Пользовательское соглашение",
                    url="https://telegra.ph/Polzovatelskogo-soglasheniya-12-24",
                )
            ],
        ]
    )


# Log the final keyboard JSON at startup so we can verify custom emoji icons
# really reach the Telegram Bot API request.
keyboard = main_menu_keyboard()
print(keyboard.model_dump(exclude_none=True))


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
    # One message: banner + welcome caption + inline keyboard.
    if WELCOME_PHOTO.is_file():
        await bot.send_photo(
            chat_id=user_id,
            photo=FSInputFile(WELCOME_PHOTO),
            caption=WELCOME_CAPTION,
            reply_markup=main_menu_keyboard(),
        )
        return
    await bot.send_message(user_id, WELCOME_CAPTION, reply_markup=main_menu_keyboard())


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
    await message.answer("Открыть панель:", reply_markup=main_menu_keyboard())


@dp.callback_query(F.data == "check_sub")
async def check_subscription(callback: CallbackQuery) -> None:
    subscribed, reason = await subscription_state(callback.from_user.id)
    if subscribed:
        await callback.answer("Подписка подтверждена")
        await send_menu(callback.from_user.id)
        return
    await callback.answer(reason, show_alert=True)


async def main() -> None:
    if not BOT_TOKEN:
        raise RuntimeError("Укажите BOT_TOKEN в .env в корне проекта")
    if not WEBAPP_URL.startswith("https://"):
        raise RuntimeError("WEBAPP_URL должен быть HTTPS-адресом")
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
