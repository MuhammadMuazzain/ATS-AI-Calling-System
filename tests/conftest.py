"""Pytest fixtures and test configuration."""

import asyncio
import os

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient

# Set test env before importing app
os.environ.setdefault("DATABASE_URL", "postgresql+asyncpg://postgres:postgres@localhost:5432/ats_calls_test")
os.environ.setdefault("DEEPGRAM_API_KEY", "test-dg")
os.environ.setdefault("GOOGLE_GEMINI_API_KEY", "test-gemini")
os.environ.setdefault("OPENAI_API_KEY", "test-openai")

from app.main import app


@pytest.fixture(scope="session")
def event_loop():
    loop = asyncio.get_event_loop_policy().new_event_loop()
    yield loop
    loop.close()


@pytest_asyncio.fixture
async def client():
    """HTTP client for API tests. Uses app with default get_db (test DB from env)."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac
