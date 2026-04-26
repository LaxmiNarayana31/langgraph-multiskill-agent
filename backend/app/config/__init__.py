"""
Central config — re-exports Settings, engine, session factory, Base, get_db.
"""

from collections.abc import AsyncGenerator

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase

from app.config.settings import settings

# ==== Build connect_args for cloud providers (Aiven, Supabase) ====
_connect_args: dict = {}
_url_lower = settings.async_database_url.lower()
if "supabase" in _url_lower or "aivencloud" in _url_lower:
    _connect_args = {"ssl": "require"}

engine = create_async_engine(
    settings.async_database_url,
    echo=False,
    pool_pre_ping=True,
    pool_size=5,
    max_overflow=10,
    connect_args=_connect_args,
)

AsyncSessionLocal = async_sessionmaker(engine, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    async with AsyncSessionLocal() as session:
        yield session
