from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class AuthRequest(BaseModel):
    telegram_id: int
    first_name: str = "User"
    username: str | None = None


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    telegram_id: int
    first_name: str
    username: str | None = None
    balance: float
    created_at: datetime


class TopUpRequest(BaseModel):
    telegram_id: int
    amount: float = Field(default=10.0, gt=0, le=1000)


class BuyRequest(BaseModel):
    telegram_id: int
    country_code: str
    service_code: str


class CountryOut(BaseModel):
    code: str
    name: str
    flag: str
    prefix: str


class ServiceOut(BaseModel):
    code: str
    name: str
    icon: str
    price: float
    available: int


class CatalogOut(BaseModel):
    countries: list[CountryOut]
    services: list[ServiceOut]
    markup: float


class OrderOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    telegram_id: int
    country_code: str
    service_code: str
    phone: str
    price: float
    status: str
    created_at: datetime
    expires_at: datetime
    sms_code: str | None = None
    sms_received_at: datetime | None = None
    time_left: int = 0
    sms_status: str = "waiting"
    refunded: float = 0.0


class AdRequestIn(BaseModel):
    telegram_id: int
    contact: str = Field(min_length=2, max_length=255)
    message: str = Field(min_length=3, max_length=2000)


class AdRequestOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    telegram_id: int
    contact: str
    message: str
    created_at: datetime
    notified: bool = False


class OkOut(BaseModel):
    ok: bool = True
    message: str = ""
