import re

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import current_user, page, require
from app.api.util import ok, paginate
from app.core.config import get_settings
from app.core.security import create_token, hash_password, login_limiter, verify_password
from app.database import models as m
from app.database.db import get_db
from app.services.common import audit

router = APIRouter(tags=["authentication"])


class Credentials(BaseModel):
    email: str = Field(max_length=254)
    password: str = Field(max_length=200)

    @field_validator("email")
    @classmethod
    def normalise(cls, v: str) -> str:
        v = v.strip().lower()
        if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", v):
            raise ValueError("not a valid email address")
        return v


class NewPassword(Credentials):
    password: str = Field(min_length=10, max_length=200)


class Register(NewPassword):
    organization: str = Field(min_length=2, max_length=120)


class NewUser(NewPassword):
    role: str = Field(pattern="^(employee|manager|admin)$")
    department: str | None = Field(default=None, max_length=120)


def public(u: m.User) -> dict:
    return {"id": u.id, "email": u.email, "org_id": u.org_id, "department_id": u.department_id,
            "active": u.active, "roles": u.role_names, "permissions": sorted(u.permissions)}


def _role(db: Session, name: str) -> m.Role:
    return db.scalars(select(m.Role).where(m.Role.name == name)).one()


def _ensure_free(db: Session, email: str):
    if db.scalar(select(m.User.id).where(m.User.email == email)):
        raise HTTPException(409, "That email is already registered")


@router.post("/auth/register", status_code=201)
def register(body: Register, request: Request, db: Session = Depends(get_db)):
    if not get_settings().allow_org_signup:
        raise HTTPException(403, "Self-registration is disabled")
    if not login_limiter.allow(f"register:{request.client.host}", 5):
        raise HTTPException(429, "Too many attempts, try again in a minute")
    _ensure_free(db, body.email)
    if db.scalar(select(m.Organization.id).where(m.Organization.name == body.organization)):
        raise HTTPException(409, "That organisation name is taken")
    org = m.Organization(name=body.organization)
    db.add(org)
    db.flush()
    user = m.User(org_id=org.id, email=body.email, password_hash=hash_password(body.password),
                  roles=[_role(db, "admin")])
    db.add(user)
    db.flush()
    audit(db, org.id, user.id, "organization.registered", org.id)
    db.commit()
    return ok({"token": create_token(user.id, 0), "user": public(user)})


@router.post("/auth/login")
def login(body: Credentials, request: Request, db: Session = Depends(get_db)):
    limit = get_settings().login_attempts_per_minute
    if not login_limiter.allow(f"login:{request.client.host}:{body.email}", limit):
        raise HTTPException(429, "Too many attempts, try again in a minute")
    user = db.scalars(select(m.User).where(m.User.email == body.email)).first()
    if not user or not user.active or not verify_password(body.password, user.password_hash):
        if user:
            audit(db, user.org_id, user.id, "auth.login_failed")
            db.commit()
        raise HTTPException(401, "Wrong email or password")
    audit(db, user.org_id, user.id, "auth.login")
    db.commit()
    return ok({"token": create_token(user.id, user.token_version), "user": public(user)})


@router.post("/auth/logout")
def logout(user: m.User = Depends(current_user), db: Session = Depends(get_db)):
    user.token_version += 1  # invalidates every token issued before now
    audit(db, user.org_id, user.id, "auth.logout")
    db.commit()
    return ok(True)


@router.get("/auth/me")
def me(user: m.User = Depends(current_user)):
    return ok(public(user))


@router.post("/users", status_code=201)
def create_user(body: NewUser, admin: m.User = Depends(require("user:manage")), db: Session = Depends(get_db)):
    _ensure_free(db, body.email)
    department_id = None
    if body.department:
        dept = db.scalars(select(m.Department).where(
            m.Department.org_id == admin.org_id, m.Department.name == body.department)).first()
        if not dept:
            dept = m.Department(org_id=admin.org_id, name=body.department)
            db.add(dept)
            db.flush()
        department_id = dept.id
    user = m.User(org_id=admin.org_id, department_id=department_id, email=body.email,
                  password_hash=hash_password(body.password), roles=[_role(db, body.role)])
    db.add(user)
    db.flush()
    audit(db, admin.org_id, admin.id, "user.created", user.id, role=body.role)
    db.commit()
    return ok(public(user))


@router.get("/users")
def list_users(admin: m.User = Depends(require("user:manage")), db: Session = Depends(get_db),
               paging=Depends(page)):
    query = select(m.User).where(m.User.org_id == admin.org_id)
    return paginate(db, query, m.User.created_at, paging, public)
