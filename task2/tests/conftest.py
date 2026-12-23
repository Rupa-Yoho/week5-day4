import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db, seed_users
from app.llm import LLMError, get_llm
from app.main import app

KEYS = {"alice": "test-alice-key", "bob": "test-bob-key"}


class FakeLLM:
    def __init__(self):
        self.fail = False
        self.calls = []

    def reply(self, messages):
        self.calls.append(messages)
        if self.fail:
            raise LLMError("boom")
        return "mocked reply"


@pytest.fixture(autouse=True)
def env(monkeypatch):
    monkeypatch.setenv("API_KEYS", ",".join(f"{n}:{k}" for n, k in KEYS.items()))
    monkeypatch.delenv("LLM_API_KEY", raising=False)


@pytest.fixture
def session_factory():
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    factory = sessionmaker(engine)
    with factory() as db:
        seed_users(db, KEYS)
    yield factory
    engine.dispose()


@pytest.fixture
def fake_llm():
    return FakeLLM()


@pytest.fixture
def client(session_factory, fake_llm):
    def override_db():
        with session_factory() as db:
            yield db

    app.dependency_overrides[get_db] = override_db
    app.dependency_overrides[get_llm] = lambda: fake_llm
    yield TestClient(app)
    app.dependency_overrides.clear()


@pytest.fixture
def alice():
    return {"x-api-key": KEYS["alice"]}


@pytest.fixture
def bob():
    return {"x-api-key": KEYS["bob"]}