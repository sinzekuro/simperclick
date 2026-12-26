"""Order and bot accounting against a disposable SQLite file, without network calls."""

import asyncio
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from backend.app import database
from backend.app.models import Order, User
from backend.app.routers import api
from backend.app.schemas import BuyRequest
from backend.app.services.sms_provider import ProviderError, ProviderNumber

with patch.dict(os.environ, BOT_TOKEN="12345:test"), patch("dotenv.load_dotenv"):
    from bot import bot


class BalanceTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        path = Path(directory.name) / "test.db"
        self.engine = create_async_engine(f"sqlite+aiosqlite:///{path}")
        self.addAsyncCleanup(self.engine.dispose)
        self.sessions = async_sessionmaker(self.engine, expire_on_commit=False)
        self.enterContext(patch.object(database, "engine", self.engine))
        self.enterContext(patch.object(bot, "BOT_DB_PATH", path))
        self.enterContext(patch.object(bot, "RUB_PER_USD", 100))
        self.enterContext(patch.object(api, "get_price", return_value=0.0392))
        self.provider = self.enterContext(patch.object(api, "sms_provider", new_callable=AsyncMock))
        self.provider.get_number.return_value = ProviderNumber("test-order", "000")
        await database.init_db()
        bot.init_payment_db()
        self.user = {"id": 42}
        self.payload = BuyRequest(telegram_id=42, country_code="us", service_code="test")
        async with self.sessions.begin() as session:
            session.add(User(telegram_id=42, balance=1, balance_micro=10000))

    async def buy(self):
        async with self.sessions() as session:
            return await api.buy(self.payload, self.user, session)

    async def cancel(self, order_id):
        async with self.sessions() as session:
            return await api.cancel(order_id, self.user, session)

    async def assert_balance(self, expected):
        async with self.sessions() as session:
            user = await session.get(User, 42)
            self.assertEqual(user.balance, expected)
            self.assertEqual(user.balance_micro, round(expected * 10000))
        self.assertEqual(bot.get_user_balance(42), expected)

    def credit(self):
        bot.record_payment_created("test", 42, 100, "", "test")
        event = {"event": "payment.success", "custom": "test", "invoice_id": "invoice"}
        self.assertTrue(bot.apply_coinso_payment(event).ok)
        self.assertTrue(bot.apply_coinso_payment(event).duplicate)

    async def test_purchase_topup_refund_preserve_four_decimals(self):
        order = await self.buy()
        await self.assert_balance(0.9608)
        self.credit()
        await self.assert_balance(1.9608)
        self.assertEqual((await self.cancel(order.id)).refunded, 0.0392)
        await self.assert_balance(2)

    async def test_legacy_integer_mirror_does_not_restore_spent_money(self):
        async with self.sessions.begin() as session:
            user = await session.get(User, 42)
            user.balance = 0.75
        self.assertEqual(bot.get_user_balance(42), 0.75)
        self.credit()
        await self.assert_balance(1.75)

    async def test_upgrade_legacy_users_table_preserves_balance(self):
        async with self.engine.begin() as conn:
            await conn.exec_driver_sql("ALTER TABLE users DROP COLUMN balance_micro")
        await database.init_db()
        await database.init_db()
        await self.buy()
        await self.assert_balance(0.9608)

    async def test_concurrent_first_launch_creates_one_profile(self):
        async def first_launch():
            async with self.sessions() as session:
                return await api.auth({"id": 43, "first_name": "Test"}, session)

        with patch.object(api.settings, "initial_balance", 0.1234):
            users = await asyncio.gather(first_launch(), first_launch())
        for user in users:
            self.assertEqual(user.balance, 0.1234)
            self.assertEqual(user.balance_micro, 1234)

    async def test_topup_while_purchase_pending(self):
        async def purchase(*_):
            self.credit()
            return ProviderNumber("test-order", "000")

        self.provider.get_number.side_effect = purchase
        await self.buy()
        await self.assert_balance(1.9608)

    async def test_provider_failure_does_not_charge(self):
        self.provider.get_number.side_effect = ProviderError("offline")
        with self.assertRaises(HTTPException) as caught:
            await self.buy()
        self.assertEqual(caught.exception.status_code, 502)
        await self.assert_balance(1)

    async def test_parallel_purchases_do_not_overdraw(self):
        barrier = asyncio.Barrier(2)

        async def purchase(*_):
            index = await asyncio.wait_for(barrier.wait(), 3)
            return ProviderNumber(str(index), "000")

        self.provider.get_number.side_effect = purchase
        api.get_price.return_value = 0.8
        results = await asyncio.gather(self.buy(), self.buy(), return_exceptions=True)
        self.assertCountEqual([getattr(item, "status_code", None) for item in results], [400, None])
        self.provider.cancel.assert_awaited_once()
        async with self.sessions() as session:
            self.assertEqual(await session.scalar(select(func.count()).select_from(Order)), 1)
        await self.assert_balance(0.2)

    async def test_parallel_cancellations_refund_once(self):
        order = await self.buy()
        barrier = asyncio.Barrier(2)

        async def cancel(*_):
            await asyncio.wait_for(barrier.wait(), 3)

        self.provider.cancel.side_effect = cancel
        results = await asyncio.gather(self.cancel(order.id), self.cancel(order.id), return_exceptions=True)
        self.assertCountEqual([getattr(item, "status_code", None) for item in results], [400, None])
        await self.assert_balance(1)
