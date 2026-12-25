"""Telegram initData authentication for the Mini App API.

Every API call must present the ``X-Telegram-Init-Data`` header (or
``Authorization: tma <initData>``) containing the raw initData string that
Telegram passes to the WebApp.  The signature is verified server-side with
the bot token; requests without a valid signature are rejected with
401 Unauthorized.  No demo/dev bypass exists.
"""

from __future__ import annotations

from typing import Any

from fastapi import Depends, Header, HTTPException, Request

from .config import settings
from .initdata import validate_init_data


def _extract_init_data(
    request: Request,
    x_telegram_init_data: str | None,
    authorization: str | None,
) -> str:
    if x_telegram_init_data:
        return x_telegram_init_data.strip()
    if authorization:
        scheme, _, value = authorization.partition(" ")
        if scheme.lower() == "tma" and value.strip():
            return value.strip()
    return ""


async def current_user(
    request: Request,
    x_telegram_init_data: str | None = Header(default=None, alias="X-Telegram-Init-Data"),
    authorization: str | None = Header(default=None),
) -> dict[str, Any]:
    """FastAPI dependency: returns the verified Telegram user or raises 401."""
    if not settings.bot_token:
        raise HTTPException(status_code=401, detail="Авторизация недоступна: не настроен BOT_TOKEN")
    init_data = _extract_init_data(request, x_telegram_init_data, authorization)
    if not init_data:
        raise HTTPException(status_code=401, detail="Требуется авторизация Telegram (initData)")
    parsed = validate_init_data(init_data, settings.bot_token)
    if parsed is None:
        raise HTTPException(status_code=401, detail="Недействительная подпись initData")
    return parsed["user"]


async def current_telegram_id(user: dict[str, Any] = Depends(current_user)) -> int:
    return int(user["id"])
