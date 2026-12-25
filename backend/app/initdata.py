"""Telegram Mini App initData validation (HMAC-SHA256).

https://core.telegram.org/bots/webapps#validating-data-received-via-the-mini-app

``data_check_string`` is built from every field except ``hash`` (sorted by
key, ``key=value`` lines joined with ``\\n``), ``secret_key`` is
HMAC_SHA256(key="WebAppData", msg=bot_token) and the signature is
HMAC_SHA256(key=secret_key, msg=data_check_string).
"""

from __future__ import annotations

import hashlib
import hmac
import json
import time
from typing import Any
from urllib.parse import parse_qsl

# Telegram initData is short-lived; allow a small clock skew.
DEFAULT_MAX_AGE_SECONDS = 24 * 60 * 60


def _secret_key(bot_token: str) -> bytes:
    return hmac.new(b"WebAppData", bot_token.encode("utf-8"), hashlib.sha256).digest()


def validate_init_data(
    init_data: str,
    bot_token: str,
    *,
    max_age_seconds: int = DEFAULT_MAX_AGE_SECONDS,
    now: float | None = None,
) -> dict[str, Any] | None:
    """Return parsed initData (``user`` decoded) when the signature is valid.

    Returns ``None`` for any malformed, unsigned, expired or forged input.
    """
    if not init_data or not bot_token:
        return None
    try:
        pairs = parse_qsl(init_data, keep_blank_values=True, strict_parsing=True)
    except ValueError:
        return None
    if not pairs:
        return None
    data: dict[str, str] = {}
    for key, value in pairs:
        if key in data:  # duplicated key -> forged / malformed
            return None
        data[key] = value
    received_hash = data.pop("hash", "")
    if not received_hash:
        return None
    check_string = "\n".join(f"{key}={data[key]}" for key in sorted(data))
    expected = hmac.new(
        _secret_key(bot_token), check_string.encode("utf-8"), hashlib.sha256
    ).hexdigest()
    if not hmac.compare_digest(expected, received_hash.lower()):
        return None
    auth_date_raw = data.get("auth_date", "")
    try:
        auth_date = int(auth_date_raw)
    except ValueError:
        return None
    current = int(now if now is not None else time.time())
    if auth_date <= 0 or auth_date > current + 300:
        return None
    if max_age_seconds and current - auth_date > max_age_seconds:
        return None
    try:
        user = json.loads(data.get("user", ""))
    except (TypeError, ValueError):
        return None
    if not isinstance(user, dict) or not isinstance(user.get("id"), int):
        return None
    return {"user": user, "auth_date": auth_date, "raw": data}
