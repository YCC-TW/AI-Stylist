from collections.abc import Generator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from app.db.base import Base
from app.db.session import build_engine, get_db
from app.main import create_app
from app.services.image_storage import ImageStorage, get_image_storage


@pytest.fixture(autouse=True)
def forbid_live_openai(monkeypatch):
    """Paid network calls require an explicit smoke test, never normal pytest."""
    def forbidden(*args, **kwargs):
        raise AssertionError("Mock the OpenAI client boundary in automated tests.")
    monkeypatch.setattr("app.services.ai_interpreter.OpenAI", forbidden)
    monkeypatch.setattr("app.services.ai_explainer.OpenAI", forbidden)


@pytest.fixture
def db_engine(tmp_path: Path) -> Generator[Engine, None, None]:
    database_url = f"sqlite:///{(tmp_path / 'test.db').as_posix()}"
    test_engine = build_engine(database_url)
    Base.metadata.create_all(test_engine)
    yield test_engine
    Base.metadata.drop_all(test_engine)
    test_engine.dispose()


@pytest.fixture
def db_session(db_engine: Engine) -> Generator[Session, None, None]:
    testing_session = sessionmaker(
        bind=db_engine,
        autoflush=False,
        expire_on_commit=False,
    )
    with testing_session() as session:
        yield session
        session.rollback()


@pytest.fixture
def upload_directory(tmp_path: Path) -> Path:
    return tmp_path / "uploads"


@pytest.fixture
def image_storage(upload_directory: Path) -> ImageStorage:
    return ImageStorage(upload_directory, max_size_bytes=10 * 1024 * 1024)


@pytest.fixture
def client(
    db_engine: Engine,
    image_storage: ImageStorage,
) -> Generator[TestClient, None, None]:
    testing_session = sessionmaker(
        bind=db_engine,
        autoflush=False,
        expire_on_commit=False,
    )

    def override_get_db() -> Generator[Session, None, None]:
        with testing_session() as session:
            yield session

    application = create_app()
    application.dependency_overrides[get_db] = override_get_db
    application.dependency_overrides[get_image_storage] = lambda: image_storage

    with TestClient(application) as test_client:
        yield test_client

    application.dependency_overrides.clear()
