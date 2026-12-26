from datetime import timedelta
import html
import logging

import httpx
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import Integer, cast, func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from ..auth import current_user
from ..config import settings
from ..database import get_session
from ..models import AdRequest, Order, User, utcnow
from ..schemas import (
    AdRequestIn,
    AdRequestOut,
    BuyRequest,
    CatalogOut,
    OkOut,
    OrderOut,
    UserOut,
)
from ..services.catalog import get_catalog, get_price
from ..services.sms_provider import (
    EXCLUDED_COUNTRY_MESSAGE,
    ProviderError,
    is_excluded_country,
    sms_provider,
)

router = APIRouter()
logger = logging.getLogger(__name__)
BALANCE_SCALE = 10_000


def serialize_order(order: Order) -> OrderOut:
    result = OrderOut.model_validate(order)
    result.time_left = max(0, int((order.expires_at - utcnow()).total_seconds()))
    if order.sms_code:
        result.sms_status = "received"
    elif order.status == "cancelled":
        result.sms_status = "cancelled"
    elif order.status == "expired":
        result.sms_status = "expired"
    else:
        result.sms_status = "waiting"
    return result


async def _ensure_user(
    session: AsyncSession, telegram_id: int, first_name: str | None, username: str | None
) -> User:
    user = await session.get(User, telegram_id)
    if user is None:
        initial_units = round(settings.initial_balance * BALANCE_SCALE)
        user = User(
            telegram_id=telegram_id,
            first_name=(first_name or "User")[:255],
            username=username,
            balance=initial_units / BALANCE_SCALE,
            balance_micro=initial_units,
            created_at=utcnow(),
        )
        session.add(user)
        try:
            await session.commit()
            return user
        except IntegrityError:
            # The bot or a concurrent first launch may have inserted this user.
            await session.rollback()
            user = await session.get(User, telegram_id)
            if user is None:
                raise
    user.first_name = (first_name or "").strip()[:255] or user.first_name
    user.username = username
    await session.commit()
    await session.refresh(user)
    return user


async def _change_balance(session: AsyncSession, telegram_id: int, delta: float) -> bool:
    """Apply a delta to the current database balance in the order transaction."""
    units = cast(func.round(User.balance * BALANCE_SCALE), Integer)
    new_units = units + round(delta * BALANCE_SCALE)
    result = await session.execute(
        update(User)
        .where(User.telegram_id == telegram_id, new_units >= 0)
        .values(balance_micro=new_units, balance=new_units / float(BALANCE_SCALE))
        .execution_options(synchronize_session=False)
    )
    return result.rowcount == 1


async def _finish_order(session: AsyncSession, order_id: int, status: str, **fields) -> bool:
    """Only the first transition out of active may settle an order."""
    result = await session.execute(
        update(Order)
        .where(Order.id == order_id, Order.status == "active")
        .values(status=status, **fields)
        .execution_options(synchronize_session=False)
    )
    return result.rowcount == 1


@router.get("/health")
async def health() -> dict:
    return {
        "status": "ok",
        "provider": "herosms",
        "api_key_configured": bool(settings.sms_api_key.strip()),
    }


@router.get("/subscription/{telegram_id}")
async def subscription(telegram_id: int, user: dict = Depends(current_user)) -> dict:
    if int(user["id"]) != telegram_id:
        raise HTTPException(status_code=403, detail="Доступ запрещён")
    channel_url = settings.channel_url
    if not settings.bot_token:
        # Without a configured bot token there is no way to verify the channel
        # membership; do not silently pretend the user is subscribed.
        return {"subscribed": False, "channel_url": channel_url}

    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.get(
                f"https://api.telegram.org/bot{settings.bot_token}/getChatMember",
                params={"chat_id": settings.channel_username, "user_id": telegram_id},
            )
    except httpx.HTTPError:
        return {"subscribed": False, "channel_url": channel_url}

    if response.status_code != 200:
        return {"subscribed": False, "channel_url": channel_url}

    data = response.json()
    status = data.get("result", {}).get("status", "")
    subscribed = status in {"member", "administrator", "creator", "restricted"}
    return {"subscribed": subscribed, "channel_url": channel_url}


@router.post("/auth", response_model=UserOut)
async def auth(user: dict = Depends(current_user), session: AsyncSession = Depends(get_session)) -> User:
    """Authenticate the Mini App user from VERIFIED initData (401 without it)."""
    telegram_id = int(user["id"])
    username = user.get("username")
    if isinstance(username, str):
        username = username.strip().lstrip("@")[:64] or None
    else:
        username = None
    first_name = user.get("first_name")
    first_name = first_name if isinstance(first_name, str) else "User"
    return await _ensure_user(session, telegram_id, first_name, username)


@router.get("/services", response_model=CatalogOut)
async def services(country: str | None = None, user: dict = Depends(current_user)) -> CatalogOut:
    return get_catalog(country)


@router.post("/buy", response_model=OrderOut)
async def buy(
    payload: BuyRequest,
    user: dict = Depends(current_user),
    session: AsyncSession = Depends(get_session),
) -> OrderOut:
    if payload.telegram_id != int(user["id"]):
        raise HTTPException(status_code=403, detail="Доступ запрещён")
    # Reject Russian/Ukrainian numbers before any provider call or balance debit.
    if is_excluded_country(payload.country_code):
        raise HTTPException(status_code=400, detail=EXCLUDED_COUNTRY_MESSAGE)

    balance = await session.scalar(select(User.balance).where(User.telegram_id == payload.telegram_id))
    if balance is None:
        raise HTTPException(status_code=404, detail="Профиль не найден. Сначала авторизуйтесь заново")

    # get_price returns the retail price (base * country factor * markup),
    # so the user is charged exactly the amount shown in the catalog.
    price = get_price(payload.country_code, payload.service_code)
    if price is None:
        raise HTTPException(status_code=400, detail="Неизвестная страна или сервис")

    if balance < price:
        raise HTTPException(status_code=400, detail="Недостаточно средств на балансе")

    # The provider is called BEFORE any debit: on NO_NUMBERS / NO_BALANCE / network
    # errors the user keeps their balance and sees the Russian ProviderError text.
    try:
        number = await sms_provider.get_number(payload.country_code, payload.service_code)
    except ProviderError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc

    # A top-up or a second purchase may have completed during the provider call.
    if not await _change_balance(session, payload.telegram_id, -price):
        await session.rollback()
        try:
            await sms_provider.cancel(number.provider_order_id)
        except ProviderError:
            logger.error("Could not release unpaid provider order %s", number.provider_order_id)
        raise HTTPException(status_code=400, detail="Недостаточно средств на балансе")

    created_at = utcnow()
    order = Order(
        telegram_id=payload.telegram_id,
        country_code=payload.country_code.lower(),
        service_code=payload.service_code.lower(),
        phone=number.phone,
        price=price,
        provider_order_id=number.provider_order_id,
        status="active",
        created_at=created_at,
        expires_at=created_at + timedelta(seconds=settings.activation_ttl_seconds),
        sms_code=None,
        sms_received_at=None,
    )
    session.add(order)
    await session.commit()
    await session.refresh(order)
    return serialize_order(order)


@router.get("/orders/{telegram_id}", response_model=list[OrderOut])
async def orders(
    telegram_id: int,
    user: dict = Depends(current_user),
    session: AsyncSession = Depends(get_session),
) -> list[OrderOut]:
    if telegram_id != int(user["id"]):
        raise HTTPException(status_code=403, detail="Доступ запрещён")
    result = await session.execute(
        select(Order)
        .where(Order.telegram_id == telegram_id)
        .order_by(Order.created_at.desc(), Order.id.desc())
    )
    return [serialize_order(order) for order in result.scalars().all()]


@router.get("/check-sms/{order_id}", response_model=OrderOut)
async def check_sms(
    order_id: int,
    user: dict = Depends(current_user),
    session: AsyncSession = Depends(get_session),
) -> OrderOut:
    order = await session.get(Order, order_id)
    if order is None:
        raise HTTPException(status_code=404, detail="Заказ не найден")
    if order.telegram_id != int(user["id"]):
        raise HTTPException(status_code=403, detail="Доступ запрещён")

    if order.status != "active":
        return serialize_order(order)

    if (order.expires_at - utcnow()).total_seconds() <= 0:
        await _finish_order(session, order.id, "expired")
        await session.commit()
        await session.refresh(order)
        return serialize_order(order)

    try:
        sms = await sms_provider.check_sms(order.provider_order_id)
    except ProviderError as exc:
        raise HTTPException(status_code=502, detail=f"Провайдер SMS недоступен: {exc}") from exc

    if sms.status == "received" and sms.code:
        await _finish_order(session, order.id, "completed", sms_code=sms.code, sms_received_at=utcnow())
    elif sms.status == "expired":
        await _finish_order(session, order.id, "expired")

    await session.commit()
    await session.refresh(order)
    return serialize_order(order)


@router.post("/cancel/{order_id}", response_model=OrderOut)
async def cancel(
    order_id: int,
    user: dict = Depends(current_user),
    session: AsyncSession = Depends(get_session),
) -> OrderOut:
    order = await session.get(Order, order_id)
    if order is None:
        raise HTTPException(status_code=404, detail="Заказ не найден")
    if order.telegram_id != int(user["id"]):
        raise HTTPException(status_code=403, detail="Доступ запрещён")
    if order.status != "active":
        raise HTTPException(status_code=400, detail="Активация уже завершена")

    try:
        await sms_provider.cancel(order.provider_order_id)
    except ProviderError as exc:
        raise HTTPException(status_code=502, detail=f"Не удалось отменить у провайдера: {exc}") from exc

    if not await _finish_order(session, order.id, "cancelled"):
        raise HTTPException(status_code=400, detail="Активация уже завершена")
    refunded = 0.0 if order.sms_code else order.price
    if refunded and not await _change_balance(session, order.telegram_id, refunded):
        raise HTTPException(status_code=409, detail="Не удалось зачислить возврат. Обратитесь в поддержку")
    await session.commit()
    await session.refresh(order)
    result = serialize_order(order)
    result.refunded = refunded
    return result


@router.post("/resend/{order_id}", response_model=OkOut)
async def resend(
    order_id: int,
    user: dict = Depends(current_user),
    session: AsyncSession = Depends(get_session),
) -> OkOut:
    order = await session.get(Order, order_id)
    if order is None:
        raise HTTPException(status_code=404, detail="Заказ не найден")
    if order.telegram_id != int(user["id"]):
        raise HTTPException(status_code=403, detail="Доступ запрещён")
    if order.status != "active":
        raise HTTPException(status_code=400, detail="Активация уже завершена")

    try:
        await sms_provider.resend_sms(order.provider_order_id)
    except ProviderError as exc:
        raise HTTPException(status_code=502, detail=f"Не удалось запросить SMS: {exc}") from exc
    return OkOut(message="Повторный запрос SMS отправлен")


@router.post("/ad-request", response_model=AdRequestOut)
async def create_ad_request(
    payload: AdRequestIn,
    user: dict = Depends(current_user),
    session: AsyncSession = Depends(get_session),
) -> AdRequestOut:
    if payload.telegram_id != int(user["id"]):
        raise HTTPException(status_code=403, detail="Доступ запрещён")
    db_user = await session.get(User, payload.telegram_id)
    item = AdRequest(
        telegram_id=payload.telegram_id,
        username=db_user.username if db_user else None,
        contact=payload.contact.strip(),
        message=payload.message.strip(),
        created_at=utcnow(),
    )
    session.add(item)
    await session.commit()
    await session.refresh(item)

    notified = False
    if settings.bot_token:
        username = f"@{item.username}" if item.username else "не указан"
        text = (
            "📢 Новая заявка на баннерную рекламу\n\n"
            f"Заявка №{item.id}\n"
            f"Telegram ID: {item.telegram_id}\n"
            f"Username: {html.escape(username)}\n"
            f"Контакт: {html.escape(item.contact)}\n"
            f"Сообщение: {html.escape(item.message)}"
        )
        async with httpx.AsyncClient(timeout=10.0) as client:
            for admin_id in settings.admin_id_list:
                try:
                    response = await client.post(
                        f"https://api.telegram.org/bot{settings.bot_token}/sendMessage",
                        json={
                            "chat_id": admin_id,
                            "text": text,
                            "parse_mode": "HTML",
                            "disable_web_page_preview": True,
                        },
                    )
                    if response.status_code == 200:
                        notified = True
                except httpx.HTTPError:
                    continue

    result = AdRequestOut.model_validate(item)
    result.notified = notified
    return result
