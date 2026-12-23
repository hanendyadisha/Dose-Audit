import pytest

from app import create_app
from app.models import db


@pytest.fixture
def app(tmp_path, monkeypatch):
    monkeypatch.delenv("ADMIN_PASSWORD", raising=False)
    monkeypatch.delenv("DATA_DEMO", raising=False)
    app = create_app({"TESTING": True, "SQLALCHEMY_DATABASE_URI": f"sqlite:///{tmp_path/'t.sqlite3'}"})
    yield app
    with app.app_context():
        db.session.remove()


def csrf(client):
    client.get("/login")
    with client.session_transaction() as s:
        return s["csrf"]


def login(client, username, password):
    tok = csrf(client)
    return client.post("/login", data={"csrf_token": tok, "username": username, "password": password})


@pytest.fixture
def anon(app):
    return app.test_client()


@pytest.fixture
def client(app):
    c = app.test_client()
    login(c, "admin", "admin")
    return c
