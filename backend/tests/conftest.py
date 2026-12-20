import os
import sys
from pathlib import Path

# Configure isolated test environment BEFORE importing app modules (skip for explicit `-m live` runs)
_RUNNING_LIVE_TESTS = any(arg == "live" for arg in sys.argv)
if not _RUNNING_LIVE_TESTS:
    os.environ["ENVIRONMENT"] = "test"
    os.environ["DATABASE_URL"] = "sqlite+aiosqlite:///:memory:"
    os.environ["CLERK_JWK_URL"] = "https://example.clerk.test/.well-known/jwks.json"
    os.environ["CLERK_ISSUER"] = "https://example.clerk.test"
    os.environ["LIVEKIT_API_KEY"] = "test-livekit-api-key"
    os.environ["LIVEKIT_API_SECRET"] = "test-livekit-api-secret-at-least-32-chars-long"
    os.environ["LIVEKIT_URL"] = "wss://example.livekit.test"
    os.environ["STT_PROVIDER"] = "deepgram"
    os.environ["LLM_PROVIDER"] = "gemini"
    os.environ["GEMINI_MODEL"] = "gemini-3.5-flash-lite"
    os.environ["TTS_PROVIDER"] = "cartesia"
    os.environ["TTS_FALLBACK_PROVIDER"] = "deepgram"

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

import pytest  # noqa: E402
import pytest_asyncio  # noqa: E402
from httpx import ASGITransport, AsyncClient  # noqa: E402
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402

import app.models  # noqa: F401, E402
from app.api.deps import get_current_user, get_db_session  # noqa: E402
from app.core.config import get_settings  # noqa: E402
from app.db.base import Base  # noqa: E402
from app.models.user import User  # noqa: E402
from app.schemas.user import UserRead  # noqa: E402
from main import app  # noqa: E402

get_settings.cache_clear()


@pytest_asyncio.fixture
async def db_session():
    """Fresh in-memory SQLite DB per test — never touches backend/MockMate.db."""
    engine = create_async_engine("sqlite+aiosqlite:///:memory:", future=True)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    session_factory = sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    async with session_factory() as session:
        yield session

    await engine.dispose()


@pytest_asyncio.fixture
async def api_client(db_session: AsyncSession):
    async def override_db():
        yield db_session

    app.dependency_overrides[get_db_session] = override_db
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
        yield client
    app.dependency_overrides.clear()


@pytest.fixture
def set_auth_user():
    def _setter(user: User | UserRead | None):
        if user is None:
            app.dependency_overrides.pop(get_current_user, None)
            return
        user_read = user if isinstance(user, UserRead) else UserRead.model_validate(user)

        async def _override():
            return user_read

        app.dependency_overrides[get_current_user] = _override

    return _setter


@pytest_asyncio.fixture
async def seeded_users(db_session: AsyncSession):
    rec_a = User(id="rec-a", clerk_id="clerk-rec-a", email="rec.a@example.com", first_name="Rec", last_name="A", role="recruiter")
    rec_b = User(id="rec-b", clerk_id="clerk-rec-b", email="rec.b@example.com", first_name="Rec", last_name="B", role="recruiter")
    cand_a = User(id="cand-a", clerk_id="clerk-cand-a", email="cand.a@example.com", first_name="Cand", last_name="A", role="candidate")
    cand_b = User(id="cand-b", clerk_id="clerk-cand-b", email="cand.b@example.com", first_name="Cand", last_name="B", role="candidate")
    db_session.add_all([rec_a, rec_b, cand_a, cand_b])
    await db_session.commit()
    return {"rec_a": rec_a, "rec_b": rec_b, "cand_a": cand_a, "cand_b": cand_b}
