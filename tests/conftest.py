import asyncio
import os

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import AsyncSession

# Test database URL (use in-memory SQLite for speed)
TEST_DATABASE_URL = "sqlite+aiosqlite:///:memory:"
os.environ["DATABASE_URL"] = TEST_DATABASE_URL
os.environ.setdefault("SECRET_KEY", "test-secret")

from app.main import app  # noqa: E402
from app.database import get_db, engine as app_engine, AsyncSessionLocal
from app.models import Base


@pytest.fixture()
def client():
    """FastAPI test client backed by an isolated SQLite database."""
    async def prepare():
        async with app_engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)

    async def cleanup():
        async with app_engine.begin() as conn:
            await conn.run_sync(Base.metadata.drop_all)

    async def override_get_db():
        async with AsyncSessionLocal() as session:
            yield session

    asyncio.run(prepare())
    app.dependency_overrides[get_db] = override_get_db

    with TestClient(app) as test_client:
        yield test_client

    app.dependency_overrides.clear()
    asyncio.run(cleanup())
