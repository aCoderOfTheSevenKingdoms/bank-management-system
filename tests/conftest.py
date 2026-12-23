from collections.abc import AsyncGenerator

import pytest_asyncio
import pytest
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from httpx import ASGITransport, AsyncClient

from app.api.deps import get_db_session
from app.core.config import settings
from app.db.base import Base
from app.main import app

@pytest_asyncio.fixture(scope="session")
async def engine():
    if not settings.test_database_url:
        raise RuntimeError(
            "TEST_DATABASE_URL must be set to run database tests."
        )
    test_engine = create_async_engine(settings.test_database_url, echo=False)
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    try:
        yield test_engine
    finally:
        async with test_engine.begin() as conn:
            await conn.run_sync(Base.metadata.drop_all)
        await test_engine.dispose()            


@pytest_asyncio.fixture
async def db_session(engine) -> AsyncGenerator[AsyncSession, None]:
    async with engine.connect() as conn:
        outer = await conn.begin()
        session = AsyncSession(
            bind = conn,
            join_transaction_mode = "create_savepoint",
            expire_on_commit=False,
        )
        try:
            yield session
        finally:
            await session.close()
            await outer.rollback() # undo everything the test did

@pytest_asyncio.fixture
async def client(db_session: AsyncSession) -> AsyncGenerator[AsyncClient, None]:
    async def override():
        yield db_session

    app.dependency_overrides[get_db_session] = override
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        yield c
    app.dependency_overrides.clear()            

@pytest.fixture    
def admin_headers():
    return {"X-Admin-Key": settings.admin_api_key.get_secret_value()}