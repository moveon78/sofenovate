"""Use real expiring sessions for HTTP tests; service-only tests need no credentials."""

from datetime import datetime, timedelta
import secrets
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from database import Base, User, get_db
from session_auth import AuthSession, COOKIE, digest


def login_fixture(client, db, uid):
    token = secrets.token_urlsafe(32)
    db.add(
        AuthSession(
            digest=digest(token),
            user_id=uid,
            expires=datetime.utcnow() + timedelta(hours=1),
        )
    )
    db.commit()
    client.cookies.set(COOKIE, token)


@pytest.fixture
def authenticated_client(monkeypatch):
    from main import app

    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine)
    monkeypatch.setattr("main.SessionLocal", factory)

    def test_db():
        with factory() as db:
            yield db

    app.dependency_overrides[get_db] = test_db
    client = TestClient(app)
    try:
        with factory() as db:
            user = User(
                username="stream-student",
                email="stream@example.org",
                hashed_password="unused",
            )
            db.add(user)
            db.flush()
            login_fixture(client, db, user.id)
        yield client
    finally:
        client.close()
        app.dependency_overrides.pop(get_db, None)
        engine.dispose()
