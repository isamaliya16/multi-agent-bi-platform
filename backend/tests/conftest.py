"""Tests run against a real PostgreSQL database that is migrated with Alembic."""
import os
import subprocess
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
os.environ["DATABASE_URL"] = os.environ.get("TEST_DATABASE_URL", "postgresql+psycopg://app:app@localhost:5432/bi_test")
os.environ["JWT_SECRET"] = "test-secret-0123456789-0123456789-abcdef"
os.environ["SEARCH_PROVIDER"] = ""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.core.config import get_settings
from app.core.security import login_limiter
from app.database.db import engine, new_session


@pytest.fixture(scope="session", autouse=True)
def schema(tmp_path_factory):
    os.environ["STORAGE_DIR"] = str(tmp_path_factory.mktemp("storage"))
    get_settings.cache_clear()
    with engine().begin() as c:
        c.execute(text("drop schema public cascade; create schema public"))
    subprocess.run([sys.executable, "-m", "alembic", "upgrade", "head"], cwd=BACKEND, check=True)


@pytest.fixture(autouse=True)
def clean(schema):
    with engine().begin() as c:
        names = c.execute(text("select tablename from pg_tables where schemaname='public' "
                               "and tablename not in ('alembic_version','checkpoint_migrations')")).scalars().all()
        c.execute(text(f"truncate {','.join(names)} cascade"))
    login_limiter.hits.clear()


@pytest.fixture
def client():
    from app.main import create_app
    with TestClient(create_app(), raise_server_exceptions=False) as c:
        yield c


@pytest.fixture
def db():
    with new_session() as s:
        yield s


PASSWORD = "correct-horse-battery"


def auth(token):
    return {"Authorization": f"Bearer {token}"}


def register(client, org="Acme", email="admin@acme.test"):
    r = client.post("/api/auth/register", json={"organization": org, "email": email, "password": PASSWORD})
    assert r.status_code == 201, r.text
    return auth(r.json()["data"]["token"])


def add_user(client, admin, email, role, department=None):
    r = client.post("/api/users", headers=admin,
                    json={"email": email, "password": PASSWORD, "role": role, "department": department})
    assert r.status_code == 201, r.text
    r = client.post("/api/auth/login", json={"email": email, "password": PASSWORD})
    return auth(r.json()["data"]["token"])
