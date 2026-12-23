from datetime import timedelta
import html

import httpx
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..config import settings
from ..database import get_session
from ..models import AdRequest, Order, User, utcnow
from ..schemas import (
    AdRequestIn,
    AdRequestOut,
    AuthRequest,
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


@router.get("/health")
async def health() -> dict:
    return {
        "status": "ok",
        "provider": "herosms",
        "api_key_configured": bool(settings.sms_api_key.strip()),
    }


@router.get("/subscription/{telegram_id}")
async def subscription(telegram_id: int) -> dict:
    channel_url = settings.channel_url
    if not settings.bot_token:
        return {"subscribed": True, "channel_url": channel_url, "mock": True}

    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.get(
                f"https://api.telegram.org/bot{settings.bot_token}/getChatMember",
                params={"chat_id": settings.channel_username, "user_id": telegram_id},
            )
    except httpx.HTTPError:
        return {"subscribed": False, "channel_url": channel_url, "mock": False}

    if response.status_code != 200:
        return {"subscribed": False, "channel_url": channel_url, "mock": False}

    data = response.json()
    status = data.get("result", {}).get("status", "")
    subscribed = status in {"member", "administrator", "creator", "restricted"}
    return {"subscribed": subscribed, "channel_url": channel_url, "mock": False}


@router.post("/auth", response_model=UserOut)
async def auth(payload: AuthRequest, session: AsyncSession = Depends(get_session)) -> User:
    user = await session.get(User, payload.telegram_id)
    if user is None:
        user = User(
            telegram_id=payload.telegram_id,
            first_name=payload.first_name or "User",
            username=payload.username,
            balance=settings.initial_balance,
            created_at=utcnow(),
        )
        session.add(user)
    else:
        user.first_name = payload.first_name or user.first_name
        user.username = payload.username
    await session.commit()
    await session.refresh(user)
    return user


@router.get("/services", response_model=CatalogOut)
async def services(country: str | None = None) -> CatalogOut:
    return get_catalog(country)


@router.post("/buy", response_model=OrderOut)
async def buy(payload: BuyRequest, session: AsyncSession = Depends(get_session)) -> OrderOut:
    # Reject Russian/Ukrainian numbers before any provider call or balance debit.
    if is_excluded_country(payload.country_code):
        raise HTTPException(status_code=400, detail=EXCLUDED_COUNTRY_MESSAGE)

    user = await session.get(User, payload.telegram_id)
    if user is None:
        raise HTTPException(status_code=404, detail="Профиль не найден. Сначала вызовите /api/auth")

    # get_price returns the retail price (base * country factor * markup),
    # so the user is charged exactly the amount shown in the catalog.
    price = get_price(payload.country_code, payload.service_code)
    if price is None:
        raise HTTPException(status_code=400, detail="Неизвестная страна или сервис")

    if user.balance < price:
        raise HTTPException(status_code=400, detail="Недостаточно средств на балансе")

    # The provider is called BEFORE any debit: on NO_NUMBERS / NO_BALANCE / network
    # errors the user keeps their balance and sees the Russian ProviderError text.
    try:
        number = await sms_provider.get_number(payload.country_code, payload.service_code)
    except ProviderError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc

    order = Order(
        telegram_id=user.telegram_id,
        country_code=payload.country_code.lower(),
        service_code=payload.service_code.lower(),
        phone=number.phone,
        price=price,
        provider_order_id=number.provider_order_id,
        status="active",
        created_at=utcnow(),
        expires_at=utcnow() + timedelta(seconds=settings.activation_ttl_seconds),
        sms_code=None,
        sms_received_at=None,
    )
    user.balance = round(user.balance - price, 2)
    session.add(order)
    await session.commit()
    await session.refresh(order)
    await session.refresh(user)
    return serialize_order(order)


@router.get("/orders/{telegram_id}", response_model=list[OrderOut])
async def orders(telegram_id: int, session: AsyncSession = Depends(get_session)) -> list[OrderOut]:
    result = await session.execute(
        select(Order)
        .where(Order.telegram_id == telegram_id)
        .order_by(Order.created_at.desc(), Order.id.desc())
    )
    return [serialize_order(order) for order in result.scalars().all()]


@router.get("/check-sms/{order_id}", response_model=OrderOut)
async def check_sms(order_id: int, session: AsyncSession = Depends(get_session)) -> OrderOut:
    order = await session.get(Order, order_id)
    if order is None:
        raise HTTPException(status_code=404, detail="Заказ не найден")

    if order.status != "active":
        return serialize_order(order)

    if (order.expires_at - utcnow()).total_seconds() <= 0:
        order.status = "expired"
        await session.commit()
        await session.refresh(order)
        return serialize_order(order)

    try:
        sms = await sms_provider.check_sms(order.provider_order_id)
    except ProviderError as exc:
        raise HTTPException(status_code=502, detail=f"Провайдер SMS недоступен: {exc}") from exc

    if sms.status == "received" and sms.code:
        order.sms_code = sms.code
        order.sms_received_at = utcnow()
        order.status = "completed"
    elif sms.status == "expired":
        order.status = "expired"

    await session.commit()
    await session.refresh(order)
    return serialize_order(order)


@router.post("/cancel/{order_id}", response_model=OrderOut)
async def cancel(order_id: int, session: AsyncSession = Depends(get_session)) -> OrderOut:
    order = await session.get(Order, order_id)
    if order is None:
        raise HTTPException(status_code=404, detail="Заказ не найден")
    if order.status != "active":
        raise HTTPException(status_code=400, detail="Активация уже завершена")

    try:
        await sms_provider.cancel(order.provider_order_id)
    except ProviderError as exc:
        raise HTTPException(status_code=502, detail=f"Не удалось отменить у провайдера: {exc}") from exc

    refunded = 0.0
    if not order.sms_code:
        refunded = order.price
        user = await session.get(User, order.telegram_id)
        if user is not None:
            user.balance = round(user.balance + refunded, 2)

    order.status = "cancelled"
    await session.commit()
    await session.refresh(order)
    result = serialize_order(order)
    result.refunded = refunded
    return result


@router.post("/resend/{order_id}", response_model=OkOut)
async def resend(order_id: int, session: AsyncSession = Depends(get_session)) -> OkOut:
    order = await session.get(Order, order_id)
    if order is None:
        raise HTTPException(status_code=404, detail="Заказ не найден")
    if order.status != "active":
        raise HTTPException(status_code=400, detail="Активация уже завершена")

    try:
        await sms_provider.resend_sms(order.provider_order_id)
    except ProviderError as exc:
        raise HTTPException(status_code=502, detail=f"Не удалось запросить SMS: {exc}") from exc
    return OkOut(message="Повторный запрос SMS отправлен")


@router.post("/ad-request", response_model=AdRequestOut)
async def create_ad_request(
    payload: AdRequestIn, session: AsyncSession = Depends(get_session)
) -> AdRequestOut:
    user = await session.get(User, payload.telegram_id)
    item = AdRequest(
        telegram_id=payload.telegram_id,
        username=user.username if user else None,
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
