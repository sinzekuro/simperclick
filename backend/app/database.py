from collections.abc import AsyncGenerator

from sqlalchemy import inspect
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase

from .config import settings

engine = create_async_engine(settings.database_url, echo=False)
SessionLocal = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


async def init_db() -> None:
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
        # create_all does not add columns to databases created before the bot
        # shared the users table. Leave existing monetary values untouched.
        if connection.dialect.name == "sqlite":
            columns = await connection.run_sync(lambda conn: inspect(conn).get_columns("users"))
            if not any(column["name"] == "balance_micro" for column in columns):
                await connection.exec_driver_sql("ALTER TABLE users ADD COLUMN balance_micro INTEGER")


async def get_session() -> AsyncGenerator[AsyncSession, None]:
    async with SessionLocal() as session:
        try:
            yield session
        except Exception:
            await session.rollback()
            raise
