import fakeredis.aioredis
import pytest
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.db.redis_client import RedisStore
from app.db.seed import seed_database
from app.db.session import Base


@pytest.fixture
async def db_session() -> AsyncSession:
    engine = create_async_engine("sqlite+aiosqlite:///:memory:", echo=False)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    session_maker = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)
    async with session_maker() as session:
        yield session
    await engine.dispose()


@pytest.fixture
async def fake_redis() -> RedisStore:
    client = fakeredis.aioredis.FakeRedis(decode_responses=True)
    store = RedisStore(client=client)
    yield store
    await store.close()


@pytest.fixture
async def seeded_env(db_session: AsyncSession, fake_redis: RedisStore):
    await seed_database(db_session, fake_redis)
    return db_session, fake_redis
