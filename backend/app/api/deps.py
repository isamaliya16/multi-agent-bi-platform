import jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.security import decode_token
from app.database.db import get_db
from app.database.models import User

bearer = HTTPBearer(auto_error=False)


def current_user(cred: HTTPAuthorizationCredentials | None = Depends(bearer),
                 db: Session = Depends(get_db)) -> User:
    denied = HTTPException(401, "Not authenticated")
    if cred is None:
        raise denied
    try:
        claims = decode_token(cred.credentials)
    except jwt.PyJWTError:
        raise denied
    user = db.get(User, claims["sub"])
    if not user or not user.active or user.token_version != claims["ver"]:
        raise denied
    return user


def require(permission: str):
    def check(user: User = Depends(current_user)) -> User:
        if permission not in user.permissions:
            raise HTTPException(403, "You do not have permission to do this")
        return user
    return check


def page(limit: int = 20, offset: int = 0) -> tuple[int, int]:
    return max(1, min(limit, 100)), max(0, offset)
