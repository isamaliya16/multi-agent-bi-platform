import subprocess
import sys

from conftest import BACKEND, PASSWORD, add_user, register


def test_migrations_match_models():
    r = subprocess.run([sys.executable, "-m", "alembic", "check"], cwd=BACKEND, capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr


def test_health(client):
    assert client.get("/health").json() == {"data": {"status": "ok"}}


def test_register_login_logout(client):
    headers = register(client)
    me = client.get("/api/auth/me", headers=headers).json()["data"]
    assert me["roles"] == ["admin"]
    assert client.post("/api/auth/logout", headers=headers).status_code == 200
    assert client.get("/api/auth/me", headers=headers).status_code == 401  # token revoked


def test_bad_credentials_and_weak_password(client):
    register(client)
    assert client.post("/api/auth/login", json={"email": "admin@acme.test", "password": "wrong"}).status_code == 401
    r = client.post("/api/auth/register",
                    json={"organization": "B", "email": "x@b.test", "password": "short-pw"})
    assert r.status_code == 422 and "short-pw" not in r.text


def test_login_is_rate_limited(client):
    register(client)
    codes = [client.post("/api/auth/login", json={"email": "admin@acme.test", "password": "nope"}).status_code
             for _ in range(12)]
    assert codes[0] == 401 and codes[-1] == 429


def test_roles_are_enforced(client):
    admin = register(client)
    employee = add_user(client, admin, "emp@acme.test", "employee", "Sales")
    r = client.post("/api/users", headers=employee,
                    json={"email": "z@acme.test", "password": PASSWORD, "role": "admin"})
    assert r.status_code == 403
    assert client.get("/api/users", headers=employee).status_code == 403
    assert client.get("/api/users").status_code == 401


def test_user_list_is_tenant_scoped(client):
    a = register(client)
    b = register(client, "Other", "admin@other.test")
    emails = [u["email"] for u in client.get("/api/users", headers=b).json()["data"]]
    assert emails == ["admin@other.test"]
    assert client.get("/api/users", headers=a).json()["meta"]["total"] == 1
